# Thực hiện thay đổi theo từng bước có thể theo dõi

## 1. Vì sao cần chia thay đổi triển khai thành các bước?

Một lần triển khai thường thay đổi nhiều thành phần cùng lúc: phiên bản artifact, cấu hình, hạ tầng, dữ liệu, tiến trình ứng dụng và luồng lưu lượng. Nếu thực hiện tất cả bằng một lệnh lớn, nhóm vận hành khó biết chính xác bước nào đã hoàn tất, bước nào đang lỗi và hệ thống hiện ở trạng thái nào. Khi có sự cố, việc chạy lại toàn bộ quy trình có thể lặp thao tác đã thành công hoặc làm tình trạng phức tạp hơn.

Thực hiện thay đổi theo từng bước có thể theo dõi (stepwise, observable change execution) là cách chia một lần triển khai thành các đơn vị công việc có thứ tự, điều kiện bắt đầu, kết quả mong đợi và bằng chứng hoàn tất rõ ràng. Mỗi bước có trạng thái riêng. Hệ thống ghi lại ai hoặc thành phần nào thực hiện, tác động lên mục tiêu nào, dùng phiên bản nào, mất bao lâu và kết quả xác minh ra sao.

Ví dụ, khi phát hành phiên bản mới của một API, quy trình có thể kiểm tra artifact, xác minh cấu hình, kiểm tra database, triển khai một bản sao thử nghiệm, xác nhận readiness, tăng dần số bản sao, chuyển lưu lượng và theo dõi chỉ số sau phát hành. Nếu bản sao thử nghiệm không đạt readiness, quy trình dừng ở checkpoint đó. Nhóm vận hành có thể xem log và trạng thái để xác định nguyên nhân trước khi quyết định tiếp tục, sửa lỗi hoặc quay lại phiên bản ổn định.

Một thay đổi được chia bước tốt cần trả lời được năm câu hỏi:

- **Đang thay đổi điều gì?** Phạm vi dịch vụ, môi trường, artifact, cấu hình và tài nguyên bị tác động.
- **Điều kiện nào cho phép bắt đầu?** Quyền, phê duyệt, sức khỏe hệ thống, dung lượng và phụ thuộc cần thiết.
- **Bước này thực hiện hành động nào?** Lệnh hoặc thao tác cụ thể, mục tiêu và thứ tự phụ thuộc.
- **Làm sao biết bước đã thành công?** Kết quả mong đợi, health check, metric, log hoặc kiểm tra nghiệp vụ.
- **Nếu thất bại thì xử lý thế nào?** Dừng, retry an toàn, khôi phục bước trước hay chuyển sang phương án sửa tiến.

Việc theo dõi theo bước giúp giảm phạm vi ảnh hưởng của lỗi, hỗ trợ điều tra, kiểm toán và tiếp tục quy trình từ một trạng thái đã xác minh.

## 2. Mô hình một bước triển khai có thể quan sát

Một bước triển khai không nên chỉ là một câu lệnh. Nó cần mô tả đủ thông tin để hệ thống điều phối và người vận hành hiểu được ý định, điều kiện và kết quả.

| Thành phần | Nội dung cần xác định |
|---|---|
| Step ID | Mã duy nhất trong lần triển khai |
| Mục tiêu | Tài nguyên hoặc dịch vụ sẽ được thay đổi |
| Hành động | Lệnh, API hoặc thao tác cần thực hiện |
| Điều kiện trước (precondition) | Trạng thái phải đúng trước khi bắt đầu |
| Kết quả mong đợi (postcondition) | Trạng thái phải đạt sau khi hành động kết thúc |
| Timeout | Thời gian tối đa chờ bước hoàn tất |
| Retry policy | Điều kiện và số lần thử lại an toàn |
| Evidence | Log, metric, trạng thái hoặc kết quả kiểm tra làm bằng chứng |
| Owner | Nhóm hoặc danh tính chịu trách nhiệm |
| Failure action | Cách dừng, phục hồi hoặc chuyển xử lý khi thất bại |

Ví dụ, bước triển khai một bản sao API có thể có precondition là artifact đã được xác minh, cấu hình bắt buộc tồn tại và cụm còn đủ tài nguyên. Hành động là tạo bản sao mới từ digest đã chọn. Postcondition là bản sao khởi động thành công, đạt readiness và có thể kết nối database. Evidence có thể gồm mã triển khai, trạng thái workload, log startup và kết quả health endpoint.

Cần phân biệt **hành động hoàn tất** với **thay đổi đạt mục tiêu**. Lệnh tạo Pod trả về thành công chỉ chứng minh yêu cầu đã được API server chấp nhận; nó chưa chứng minh container đã chạy hoặc ứng dụng đã sẵn sàng. Một bước chỉ nên được đánh dấu thành công khi postcondition đã được kiểm tra.

### Điều kiện trước và điều kiện sau

Precondition bảo vệ hệ thống khỏi bắt đầu trong trạng thái không phù hợp. Ví dụ:

- Đúng môi trường và đúng phạm vi máy đích.
- Artifact tồn tại, đúng digest và được phép phát hành.
- Cấu hình và secret cần thiết có thể truy cập.
- Database và dịch vụ phụ thuộc đang ở trạng thái đáp ứng.
- Có đủ CPU, RAM, dung lượng và quota.
- Không có một lần triển khai xung đột đang thay đổi cùng mục tiêu.

Postcondition chứng minh hành động đạt kết quả dự kiến. Ví dụ:

- Phiên bản mới đang chạy trên đúng nhóm máy.
- Readiness và kiểm tra chức năng đạt yêu cầu.
- Kết nối đến dependency hoạt động.
- Số bản sao cũ/mới phù hợp với giai đoạn rollout.
- Lưu lượng được chuyển theo kế hoạch.
- Không vượt ngưỡng lỗi hoặc độ trễ đã đặt.

Nếu không thể đo postcondition tự động, quy trình cần chỉ rõ bằng chứng thủ công, người xác minh và cách ghi nhận. Không nên đánh dấu hoàn tất chỉ dựa trên việc không nhận được thông báo lỗi.

## 3. Lập kế hoạch thay đổi trước khi thực thi

Trước khi chạy pipeline, cần tạo một bản ghi thay đổi (change record) để thống nhất phạm vi và mục tiêu. Bản ghi nên có:

- Mã thay đổi duy nhất và liên kết đến yêu cầu hoặc bản phát hành.
- Dịch vụ, môi trường, khu vực và tài nguyên đích.
- Artifact version và digest.
- Phiên bản cấu hình hoặc định danh secret cần dùng.
- Người hoặc nhóm sở hữu, người phê duyệt và kênh liên lạc vận hành.
- Thời điểm dự kiến, thời lượng và giới hạn ảnh hưởng.
- Các phụ thuộc, thứ tự thực hiện và điều kiện chặn.
- Rủi ro đã biết, tiêu chí dừng và phương án phục hồi.
- Tiêu chí thành công sau phát hành.

Bản ghi thay đổi cần liên kết đến kế hoạch thực thi đã được phiên bản hóa. Nếu nội dung kế hoạch thay đổi sau phê duyệt, hệ thống nên ghi nhận khác biệt và yêu cầu phê duyệt lại theo chính sách. Điều này giúp tránh trường hợp nhóm thực thi một kế hoạch khác với kế hoạch đã được xem xét.

### Phân tích phụ thuộc và thứ tự

Một deployment workflow thường là đồ thị có hướng (DAG), không phải lúc nào cũng là danh sách tuyến tính. Một số bước cần chạy tuần tự; các bước độc lập có thể chạy song song.

Ví dụ:

- Xác minh artifact và kiểm tra quyền có thể chạy song song nếu không phụ thuộc lẫn nhau.
- Chuẩn bị database phải hoàn tất trước khi phiên bản ứng dụng mới dùng schema mới.
- Kiểm tra readiness phải diễn ra sau khi tiến trình khởi động.
- Chuyển lưu lượng chỉ được phép sau khi phiên bản mới đạt điều kiện phục vụ.
- Dọn phiên bản cũ chỉ thực hiện sau khi xác minh và hết thời gian quan sát.

Các bước song song cần có mục tiêu và tài nguyên tách biệt. Không nên chạy song song hai thao tác cùng sửa một cấu hình, cùng migration schema hoặc cùng một tài nguyên có trạng thái dùng chung nếu chưa có cơ chế điều phối.

~~~mermaid
flowchart TD
    A[Đăng ký change và xác nhận phạm vi] --> B[Kiểm tra artifact]
    A --> C[Kiểm tra quyền và môi trường]
    A --> D[Kiểm tra capacity và dependency]
    B --> E[Checkpoint preflight]
    C --> E
    D --> E
    E --> F[Triển khai nhóm đầu]
    F --> G[Kiểm tra tiến trình và nghiệp vụ]
    G --> H{Đạt ngưỡng?}
    H -->|Không| X[Dừng và chẩn đoán]
    H -->|Có| I[Triển khai các nhóm tiếp theo]
    I --> J[Chuyển lưu lượng]
    J --> K[Theo dõi sau phát hành]
    K --> L[Đóng change và lưu bằng chứng]
~~~

### Chia kích thước bước

Bước quá lớn khiến khó xác định nguyên nhân lỗi; bước quá nhỏ tạo nhiều overhead điều phối và log. Chọn kích thước theo ranh giới có thể xác minh và khả năng phục hồi. Ví dụ, triển khai từng nhóm 2 hoặc 3 máy có thể hợp lý hơn một bước thay toàn bộ cụm, nếu mỗi nhóm có health check độc lập. Với thay đổi cấu hình nhỏ và có thể xác minh tức thì, một bước có thể đủ.

Mỗi bước nên có một mục tiêu chính. Nếu bước vừa thay database, thay secret, cập nhật image và chuyển traffic, khi thất bại sẽ khó xác định yếu tố gây lỗi và khó hoàn tác một phần.

## 4. Các checkpoint trong vòng đời triển khai

Checkpoint là điểm kiểm tra mà workflow phải đánh giá trước khi chuyển sang giai đoạn tiếp theo. Checkpoint giúp ngăn một lỗi nhỏ lan thành sự cố trên toàn hệ thống.

### Checkpoint 1: Xác minh đầu vào

Trước khi thay đổi môi trường, xác minh:

- Artifact đúng tên, version, digest và nguồn build.
- Chữ ký hoặc provenance hợp lệ theo chính sách.
- Cấu hình đúng môi trường, đủ giá trị bắt buộc và không chứa secret sai.
- Kế hoạch migration tương thích với các phiên bản đang chạy.
- Mục tiêu triển khai đúng cluster, namespace, host hoặc region.
- Danh tính thực thi có quyền tối thiểu cần thiết.

Kết quả checkpoint nên ghi rõ từng phép kiểm tra, pass/fail, thời điểm và nguồn bằng chứng. Nếu một kiểm tra bắt buộc thất bại, workflow không được tự động chuyển sang triển khai.

### Checkpoint 2: Kiểm tra sức khỏe và capacity trước thay đổi

Ghi nhận baseline trước khi triển khai: tỷ lệ lỗi, độ trễ, số request, CPU, bộ nhớ, dung lượng đĩa, độ sâu hàng đợi và trạng thái các dependency quan trọng. Baseline cho biết hệ thống vốn đã có vấn đề hay sự cố xuất hiện sau thay đổi.

Kiểm tra capacity để bảo đảm hệ thống còn đủ tài nguyên cho giai đoạn chuyển tiếp. Trong rolling deployment, phiên bản cũ và mới có thể cùng tồn tại nên cần dung lượng cho cả hai. Nếu cụm đã gần đầy CPU hoặc RAM, việc tạo bản sao mới có thể làm các workload khác bị eviction hoặc giảm hiệu năng.

### Checkpoint 3: Xác minh sau mỗi nhóm triển khai

Sau mỗi batch, kiểm tra:

- Tiến trình mới đã khởi động và đạt readiness.
- Liveness ổn định, không liên tục restart.
- Các kết nối cần thiết hoạt động.
- Tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ không vượt ngưỡng.
- Số lượng bản sao sẵn sàng đáp ứng yêu cầu.
- Log không có lỗi khởi tạo hoặc lỗi cấu hình bất thường.

Chỉ tiếp tục batch tiếp theo khi các điều kiện đã đạt. Nếu cần thời gian ổn định, đặt observation window phù hợp với lưu lượng và chu kỳ xử lý của ứng dụng.

### Checkpoint 4: Xác minh chuyển lưu lượng

Sau khi phiên bản mới sẵn sàng, kiểm tra routing, load balancer, service discovery hoặc ingress. Xác nhận lưu lượng thực tế đến đúng phiên bản, không chỉ kiểm tra cấu hình đã được cập nhật. Có thể dùng synthetic request hoặc một giao dịch thử có kiểm soát để xác nhận luồng đầu cuối.

### Checkpoint 5: Xác minh sau phát hành

Sau khi hoàn tất rollout, tiếp tục theo dõi trong khoảng thời gian phù hợp. So sánh các chỉ số với baseline và tiêu chí phát hành. Xác nhận log, metrics, tracing, cảnh báo, dashboard và tài liệu vận hành đã phản ánh phiên bản mới. Chỉ đóng change khi các điều kiện sau phát hành được đáp ứng.

## 5. Theo dõi tiến độ bằng trạng thái và bằng chứng

Một workflow có thể sử dụng các trạng thái như sau:

| Trạng thái | Ý nghĩa |
|---|---|
| PLANNED | Kế hoạch đã được tạo |
| APPROVED | Đã đáp ứng yêu cầu phê duyệt |
| READY | Các điều kiện trước thực thi đã đạt |
| RUNNING | Đang thực hiện một hoặc nhiều bước |
| PAUSED | Đã tạm dừng tại checkpoint hoặc theo yêu cầu vận hành |
| FAILED | Có bước thất bại và cần xử lý |
| SUCCEEDED | Tất cả bước và xác minh cuối đã đạt |
| ROLLED_BACK | Đã thực hiện phương án phục hồi đã xác định |
| CANCELLED | Thay đổi bị hủy trước khi hoàn tất |

Tên trạng thái có thể khác nhau theo công cụ CI/CD hoặc nền tảng điều phối. Điều quan trọng là trạng thái phải phản ánh kết quả thực tế. Ví dụ, một workflow đã chạy xong nhưng còn bước xác minh chưa đạt không nên được đánh dấu SUCCEEDED.

### Nhật ký thực thi

Mỗi sự kiện nên có các trường:

- Change ID và Step ID.
- Service, environment, target và batch.
- Artifact version/digest hoặc configuration revision.
- Actor hoặc service identity thực hiện.
- Thời điểm bắt đầu, kết thúc và thời lượng.
- Trạng thái trước/sau, kết quả và mã lỗi.
- Liên kết đến log, metric, trace hoặc báo cáo kiểm tra.
- Retry count và lý do retry nếu có.

Không ghi secret, token hoặc dữ liệu nhạy cảm vào log. Dùng secret version ID hoặc key ID không nhạy cảm để liên kết sự kiện. Nhật ký cần có timestamp nhất quán và quyền sửa/xóa được kiểm soát để phục vụ audit.

### Tiến độ không chỉ là phần trăm

Phần trăm tiến độ chỉ hữu ích khi các bước có trọng số và điều kiện hoàn tất rõ ràng. Một workflow hiển thị 90% nhưng đang mắc ở bước chuyển traffic quan trọng có thể rủi ro hơn workflow mới đạt 50% nhưng các bước còn lại đều độc lập và ít ảnh hưởng.

Dashboard nên thể hiện:

- Bước hiện tại và các bước đã hoàn tất.
- Bước đang chờ điều kiện hoặc phê duyệt.
- Batch đã triển khai và số bản sao sẵn sàng.
- Checkpoint pass/fail và thời điểm kiểm tra.
- Lỗi gần nhất, retry count và người phụ trách.
- Metric quan trọng so với baseline và ngưỡng dừng.
- Trạng thái rollback hoặc bước phục hồi nếu đã kích hoạt.

## 6. Retry, idempotency và tiếp tục từ checkpoint

Một bước có thể thất bại do timeout, mất kết nối hoặc hệ thống đích phản hồi chậm. Không phải lúc nào cũng biết hành động đã được thực hiện hay chưa. Ví dụ, client gửi yêu cầu tạo tài nguyên, server đã tạo xong nhưng phản hồi bị mất. Nếu client gửi lại mà không kiểm tra trạng thái, có thể tạo tài nguyên trùng.

**Idempotency** là tính chất mà việc thực hiện cùng một thao tác nhiều lần tạo ra cùng trạng thái cuối như thực hiện một lần, trong phạm vi và điều kiện được định nghĩa. Ví dụ, khai báo trạng thái mong muốn của một deployment và để controller reconcile thường an toàn hơn việc gửi lệnh tạo thêm bản sao mỗi lần retry.

Đối với mỗi bước, cần xác định:

1. Hành động có idempotent không?
2. Nếu phản hồi bị mất, làm sao kiểm tra hành động đã xảy ra?
3. Có idempotency key hoặc step execution ID để chống lặp không?
4. Retry có tạo side effect, chi phí hoặc dữ liệu trùng không?
5. Có giới hạn số lần retry, timeout, backoff và jitter không?

Một số thao tác không idempotent theo mặc định, chẳng hạn tăng số dư, gửi thông báo, tạo đơn hàng, chạy migration dữ liệu hoặc phát hành một credential mới. Các bước này cần transaction, idempotency key, bảng ghi nhận đã xử lý, precondition hoặc cơ chế kiểm tra trạng thái trước khi chạy lại.

### Tiếp tục sau khi tạm dừng

Workflow cần lưu checkpoint bền vững sau mỗi bước đã xác minh. Khi tiếp tục, hệ thống đọc trạng thái thực tế của mục tiêu, so sánh với kết quả đã ghi nhận và chỉ chạy các bước còn thiếu. Không nên tin hoàn toàn vào trạng thái trong bộ nhớ của một runner đã bị mất.

Ví dụ, runner bị dừng sau khi tạo ba bản sao mới nhưng trước khi cập nhật nhật ký hoàn tất. Khi tiếp tục, workflow cần truy vấn trạng thái cụm, xác định ba bản sao đó đã tồn tại và đạt readiness chưa, rồi mới quyết định tiếp tục hay thực hiện lại. Cách reconcile này tránh tạo trùng tài nguyên và giúp trạng thái quy trình phản ánh hệ thống thật.

### Điều kiện retry

Retry phù hợp với lỗi tạm thời như timeout hoặc lỗi 503, nếu hành động có thể lặp an toàn hoặc đã có cơ chế xác định kết quả. Lỗi cấu hình, quyền 403, artifact không tồn tại hoặc checksum mismatch thường cần sửa nguyên nhân thay vì retry vô hạn.

Backoff tăng dần và jitter giúp giảm tình trạng nhiều runner cùng retry vào một thời điểm. Sau số lần thử tối đa, bước nên chuyển sang FAILED hoặc PAUSED và yêu cầu chẩn đoán theo chính sách.

## 7. Điều phối thay đổi đồng thời và kiểm soát phạm vi

Hai workflow cùng thay đổi một dịch vụ hoặc một tài nguyên có thể ghi đè trạng thái của nhau. Ví dụ, một pipeline cập nhật image trong khi pipeline khác thay cấu hình deployment. Kết quả có thể là phiên bản image mới chạy với cấu hình cũ, hoặc một lần triển khai sau vô tình ghi đè lần trước.

Cần kiểm soát đồng thời bằng một hoặc nhiều cơ chế:

- Lock theo dịch vụ, môi trường, namespace hoặc tài nguyên.
- Hàng đợi triển khai để tuần tự hóa thay đổi cùng mục tiêu.
- Optimistic concurrency/version check để phát hiện trạng thái đã đổi kể từ lúc lập kế hoạch.
- Lease có thời hạn và cơ chế gia hạn để tránh lock tồn tại vô hạn.
- Quy tắc phân tách các thay đổi độc lập để vẫn cho phép chạy song song khi an toàn.

Lock cần được giải phóng khi workflow kết thúc, thất bại hoặc bị hủy. Với runner mất kết nối, lease hoặc timeout giúp hệ thống phục hồi quyền điều phối. Tuy nhiên, trước khi cấp quyền cho workflow khác, cần kiểm tra tác vụ cũ có còn thực thi ở hệ thống đích hay không.

Phạm vi triển khai nên được giới hạn bằng danh sách mục tiêu rõ ràng hoặc selector đã được review. Tránh selector quá rộng, chẳng hạn mọi máy có nhãn chung chung, vì có thể tác động nhầm môi trường hoặc nhóm dịch vụ. Trước khi chạy, workflow nên hiển thị số lượng và danh sách mục tiêu dự kiến để phát hiện sai phạm vi.

## 8. Dừng, phục hồi và xử lý thất bại giữa chừng

Khi checkpoint thất bại, workflow cần chuyển sang trạng thái PAUSED hoặc FAILED theo mức độ. Không nên tiếp tục các bước phụ thuộc vào kết quả chưa đạt. Các bước độc lập có thể tiếp tục nếu không làm tăng rủi ro và chính sách cho phép.

Cần phân biệt ba cách xử lý:

- **Retry:** chạy lại cùng bước sau khi xác định lỗi tạm thời và tính an toàn của thao tác.
- **Compensation:** thực hiện hành động bù để đưa hệ thống về trạng thái chấp nhận được, ví dụ xóa một tài nguyên mới tạo chưa nhận traffic.
- **Rollback:** khôi phục phiên bản hoặc cấu hình trước đó theo một quy trình đã xác định.

Không phải mọi thay đổi đều có thể rollback hoàn toàn. Migration dữ liệu, gửi thông báo, tác động bên ngoài hoặc thay đổi quyền có thể không đảo ngược. Với các trường hợp này, cần có bước forward-fix hoặc hành động bù đã được thiết kế trước. Ví dụ, nếu schema đã mở rộng và phiên bản mới ghi dữ liệu theo định dạng mới, quay lại ứng dụng cũ chỉ an toàn khi schema vẫn tương thích với phiên bản cũ.

### Bản ghi phục hồi

Khi workflow dừng giữa chừng, bản ghi cần cho biết:

- Bước cuối cùng đã được xác minh thành công.
- Bước đang lỗi và hành động có thể đã xảy ra hay chưa.
- Những tài nguyên đã thay đổi và trạng thái hiện tại.
- Traffic đang hướng đến phiên bản nào.
- Những bước compensation hoặc rollback đã chạy.
- Rủi ro còn tồn tại và người chịu trách nhiệm.
- Điều kiện để tiếp tục hoặc đóng incident.

Trước khi rollback, xác minh trạng thái thực tế và phụ thuộc dữ liệu. Rollback không nên được kích hoạt chỉ vì pipeline có mã thoát khác 0; cần xác định liệu dịch vụ có bị ảnh hưởng, thay đổi nào đã áp dụng và phương án phục hồi nào an toàn.

## 9. Ví dụ: triển khai phiên bản API theo batch có checkpoint

Một nhóm cần phát hành orders-api phiên bản 2.5.0 lên cụm production gồm sáu bản sao hiện tại. Kế hoạch đặt batch size là hai bản sao. Artifact đã được kiểm thử và lưu trong registry theo digest; cấu hình production có version riêng.

| Bước | Hành động | Điều kiện hoàn tất |
|---|---|---|
| 1 | Xác minh change record, phê duyệt và phạm vi sáu bản sao | Đúng dịch vụ, môi trường và người chịu trách nhiệm |
| 2 | Kiểm tra artifact digest, chữ ký và cấu hình | Tất cả đầu vào hợp lệ |
| 3 | Kiểm tra baseline, capacity và dependency | Không có ngưỡng chặn; đủ tài nguyên cho batch |
| 4 | Triển khai hai bản sao đầu tiên | Hai bản sao mới khởi động và đạt readiness |
| 5 | Kiểm tra API và metric | Không tăng lỗi, độ trễ trong ngưỡng |
| 6 | Triển khai hai bản sao tiếp theo | Bốn bản sao mới đạt readiness |
| 7 | Lặp lại kiểm tra và triển khai hai bản sao cuối | Sáu bản sao mới sẵn sàng |
| 8 | Chuyển hoàn toàn traffic theo kế hoạch | Routing và synthetic request xác nhận phiên bản mới |
| 9 | Theo dõi sau phát hành | Chỉ số ổn định trong observation window |
| 10 | Đóng change và lưu evidence | Có đủ log, metric, digest và kết quả xác minh |

Nếu bước 4 thất bại, workflow dừng trước khi thay batch tiếp theo. Nhóm kiểm tra log startup, cấu hình và kết nối database. Nếu hai bản sao mới không nhận traffic và phiên bản cũ vẫn khỏe, nhóm có thể xóa hoặc giữ bản sao lỗi để chẩn đoán, sau đó sửa nguyên nhân và tiếp tục từ checkpoint đã xác minh. Nếu bước 8 làm tỷ lệ lỗi tăng, nhóm dừng chuyển traffic và kích hoạt phương án phục hồi đã định nghĩa.

Trong ví dụ này, trạng thái từng batch quan trọng hơn việc pipeline báo đang chạy bao nhiêu phần trăm. Người vận hành có thể thấy hai, bốn hay sáu bản sao đã đạt readiness và biết chính xác checkpoint tiếp theo.

## 10. Những lỗi thường gặp khi thiết kế workflow

| Vấn đề | Hậu quả | Cách cải thiện |
|---|---|---|
| Một bước thực hiện quá nhiều thay đổi | Khó tìm nguyên nhân và khó phục hồi một phần | Chia theo mục tiêu và ranh giới xác minh |
| Chỉ kiểm tra exit code | Lệnh thành công nhưng ứng dụng chưa sẵn sàng | Định nghĩa postcondition và health check |
| Không lưu checkpoint bền vững | Runner bị dừng khiến phải chạy lại toàn bộ | Lưu trạng thái từng bước và reconcile mục tiêu |
| Retry vô hạn | Tăng tải, lặp side effect hoặc che giấu lỗi | Giới hạn retry, backoff và phân loại lỗi |
| Hai pipeline sửa cùng tài nguyên | Ghi đè cấu hình hoặc triển khai không nhất quán | Lock, queue hoặc version check |
| Không có baseline | Khó biết lỗi đã tồn tại hay xuất hiện sau deploy | Thu thập metric trước thay đổi |
| Không xác minh traffic | Cấu hình routing đúng nhưng request vẫn vào phiên bản cũ | Synthetic request và kiểm tra backend thực tế |
| Đóng change quá sớm | Bỏ qua lỗi xuất hiện sau phát hành | Observation window và tiêu chí đóng rõ ràng |
| Log thiếu change/step ID | Khó nối sự kiện giữa pipeline và hệ thống đích | Structured log với correlation ID |
| Phạm vi selector quá rộng | Tác động nhầm máy hoặc môi trường | Preview mục tiêu và xác nhận số lượng trước chạy |

## 11. Checklist trước, trong và sau khi thực thi

**Trước khi chạy:**

- [ ] Change record xác định dịch vụ, môi trường, mục tiêu và người chịu trách nhiệm.
- [ ] Kế hoạch thực thi có version và đã được phê duyệt theo chính sách.
- [ ] Mỗi bước có precondition, action, postcondition, timeout và failure action.
- [ ] Phụ thuộc và thứ tự bước đã được xác định.
- [ ] Artifact, digest, cấu hình và secret được xác minh.
- [ ] Baseline, capacity và health của dependency đã được ghi nhận.
- [ ] Batch size, ngưỡng dừng và observation window đã được đặt.
- [ ] Lock hoặc cơ chế chống thay đổi đồng thời đã sẵn sàng.

**Trong khi chạy:**

- [ ] Mỗi bước ghi trạng thái, thời gian, actor và evidence.
- [ ] Checkpoint được kiểm tra trước khi chuyển bước.
- [ ] Retry chỉ áp dụng khi thao tác an toàn và lỗi có thể phục hồi.
- [ ] Workflow dừng khi điều kiện bắt buộc thất bại.
- [ ] Trạng thái mục tiêu được đối soát khi runner tiếp tục sau gián đoạn.
- [ ] Dashboard thể hiện batch, health, metric và lỗi gần nhất.
- [ ] Không có secret hoặc token trong log.

**Sau khi chạy:**

- [ ] Phiên bản và cấu hình thực tế khớp kế hoạch đã duyệt.
- [ ] Traffic đi đến đúng phiên bản và luồng nghiệp vụ quan trọng hoạt động.
- [ ] Metric sau phát hành đạt ngưỡng trong observation window.
- [ ] Không còn bước dọn dẹp hoặc phục hồi chưa được xử lý.
- [ ] Evidence và audit log được lưu cùng Change ID.
- [ ] Lock được giải phóng và trạng thái change được đóng chính xác.
- [ ] Bài học từ sự cố hoặc sai lệch được cập nhật vào runbook.

## 12. Kết nối với tự động hóa triển khai

Các công cụ CI/CD và hệ thống điều phối có thể thực hiện nhiều bước tự động: xác minh artifact, gọi API triển khai, chờ readiness, thu thập metrics, tạm dừng khi vượt ngưỡng và ghi nhận trạng thái. Tuy nhiên, tự động hóa chỉ đáng tin cậy khi mỗi bước có hợp đồng đầu vào/đầu ra rõ ràng, hành động có thể kiểm soát và bằng chứng xác minh.

Workflow có thể được mô tả bằng pipeline YAML, runbook, state machine hoặc DAG. Dù dùng công cụ nào, thiết kế vẫn cần quản lý danh tính, quyền tối thiểu, secret, timeout, retry, concurrency, checkpoint và audit. Với bước có tác động lớn hoặc khó đảo ngược, có thể cần phê duyệt thủ công tại checkpoint trước khi tiếp tục.

Khi thay đổi được chia thành các bước nhỏ có thể quan sát, nhóm vận hành biết hệ thống đang ở đâu, đã thay đổi điều gì và còn điều kiện nào chưa đạt. Khả năng dừng, đối soát và tiếp tục từ checkpoint đã xác minh giúp triển khai dễ kiểm soát hơn, giảm thao tác lặp và tạo bằng chứng rõ ràng cho việc đánh giá sau phát hành.
