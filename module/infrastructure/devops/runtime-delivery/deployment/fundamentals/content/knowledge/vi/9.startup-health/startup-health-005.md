# Giới hạn thời gian, ngưỡng lỗi và chu kỳ kiểm tra

Khi một ứng dụng khởi động hoặc đang phục vụ yêu cầu, nền tảng cần biết khi nào ứng dụng đã sẵn sàng nhận lưu lượng, khi nào ứng dụng không còn hoạt động bình thường và khi nào cần chờ thêm vì quá trình khởi động vẫn đang diễn ra. Các phép kiểm tra sức khỏe (health checks/probes) cung cấp tín hiệu đó. Tuy nhiên, một probe chỉ có ích khi được thiết kế với timeout, ngưỡng lỗi và chu kỳ kiểm tra phù hợp với hành vi thực tế của ứng dụng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, các giới hạn này là một phần của quá trình đưa artifact vào môi trường đích, xác minh sau triển khai và điều phối lưu lượng. Cấu hình quá nhạy có thể khiến ứng dụng bị restart liên tục hoặc bị loại khỏi lưu lượng dù chỉ gặp lỗi thoáng qua. Cấu hình quá lỏng có thể giữ một instance lỗi trong hệ thống quá lâu. Cần hiểu từng tham số, phân biệt mục tiêu của từng loại probe và đo thời gian khởi động thực tế trước khi chọn giá trị.

## 1. Ba câu hỏi khác nhau mà health check cần trả lời

Không phải mọi phép kiểm tra sức khỏe đều nhằm trả lời cùng một câu hỏi. Với một workload, cần phân biệt:

- **Ứng dụng đã khởi động xong chưa?** Runtime có thể cần nạp cấu hình, mở kết nối, nạp model, làm nóng cache hoặc thực hiện bước chuẩn bị trước khi phục vụ.
- **Ứng dụng có thể nhận yêu cầu ngay lúc này không?** Tiến trình có thể vẫn chạy nhưng chưa kết nối được dịch vụ thiết yếu hoặc đang quá tải.
- **Tiến trình có còn hoạt động và có khả năng tự phục hồi không?** Một deadlock hoặc trạng thái treo có thể khiến tiến trình không xử lý được công việc dù container vẫn tồn tại.

Ba câu hỏi này tương ứng với ba khái niệm thường gặp:

| Loại kiểm tra | Câu hỏi | Hành động điển hình khi thất bại |
|---|---|---|
| Startup probe | Ứng dụng đã hoàn tất khởi động chưa? | Chờ trong ngân sách khởi động; nếu vượt ngưỡng thì kết thúc/restart workload theo policy |
| Readiness probe | Ứng dụng đã sẵn sàng nhận lưu lượng chưa? | Đánh dấu không sẵn sàng và loại khỏi endpoint/định tuyến |
| Liveness probe | Tiến trình còn sống và có thể tiếp tục hoạt động không? | Restart container hoặc workload theo policy |

Một ứng dụng có thể đang sống nhưng chưa sẵn sàng. Ví dụ, tiến trình đã mở cổng HTTP nhưng vẫn đang tải dữ liệu ban đầu. Ngược lại, ứng dụng có thể từng sẵn sàng nhưng sau đó bị deadlock. Khi thiết kế probe, cần gắn từng tín hiệu với hành động phù hợp thay vì dùng một endpoint duy nhất cho mọi mục tiêu.

## 2. Vòng đời khởi động và ngân sách thời gian

Khởi động không phải lúc nào cũng kết thúc ngay sau khi container được tạo. Một ứng dụng có thể trải qua các bước:

1. Nền tảng tải image và tạo container.
2. Runtime khởi tạo tiến trình.
3. Ứng dụng đọc cấu hình và lấy secret cần thiết.
4. Ứng dụng nạp module, thư viện hoặc model.
5. Ứng dụng thiết lập kết nối đến database, queue, cache hoặc dịch vụ bắt buộc.
6. Ứng dụng chạy migration hoặc kiểm tra schema nếu quy trình cho phép.
7. Ứng dụng khởi tạo cache và tài nguyên dùng chung.
8. Ứng dụng báo trạng thái sẵn sàng.

Mỗi bước có thể có độ trễ khác nhau giữa máy phát triển, staging và production. Image lớn, cold start, tải model, DNS chậm, giới hạn CPU hoặc dịch vụ phụ trợ khởi động chậm đều có thể kéo dài startup.

Cần đo thời gian từ lúc workload bắt đầu đến lúc đạt readiness trong điều kiện thực tế. Đặt ngân sách khởi động theo phân vị phù hợp, chẳng hạn p95 hoặc p99 của nhiều lần khởi động đại diện, cộng thêm khoảng dự phòng hợp lý. Không chọn timeout chỉ dựa trên một lần chạy nhanh nhất.

Nếu thời gian khởi động thông thường là 25 giây nhưng startup probe chỉ cho phép khoảng 10 giây, nền tảng có thể restart workload trước khi ứng dụng có cơ hội hoàn tất. Nếu ngân sách quá lớn, một tiến trình thực sự bị treo có thể chiếm tài nguyên lâu trước khi bị phát hiện. Mục tiêu là cân bằng khả năng chịu biến động khởi động với tốc độ phát hiện lỗi thật.

## 3. Các tham số cơ bản của một probe

Các nền tảng có tên tham số khác nhau, nhưng thường có những khái niệm sau:

| Tham số | Ý nghĩa | Cần cân nhắc |
|---|---|---|
| Initial delay | Khoảng chờ trước lần kiểm tra đầu tiên | Thời gian ứng dụng cần trước khi có thể trả lời probe |
| Period / interval | Chu kỳ giữa các lần kiểm tra | Tần suất phát hiện lỗi và tải do probe tạo ra |
| Timeout | Thời gian tối đa chờ một lần kiểm tra | Probe phải đủ nhanh và có deadline rõ |
| Failure threshold | Số lần thất bại liên tiếp trước khi coi là lỗi | Chịu được lỗi thoáng qua hay phát hiện nhanh |
| Success threshold | Số lần thành công liên tiếp trước khi coi là phục hồi/sẵn sàng | Tránh dao động trạng thái khi readiness không ổn định |
| Grace period | Thời gian cho phép workload kết thúc khi bị dừng | Bảo vệ request đang xử lý và bước shutdown |
| Startup budget/deadline | Tổng thời gian tối đa dành cho khởi động | Phải phù hợp với startup thực tế và chính sách restart |

Các tham số tương tác với nhau. Chẳng hạn, period dài và failure threshold lớn sẽ làm tăng thời gian phát hiện lỗi. Timeout dài có thể khiến mỗi lần probe bị treo giữ worker kiểm tra lâu hơn. Initial delay chỉ trì hoãn lần kiểm tra đầu tiên; nó không nhất thiết thay thế startup probe vì không mô tả được ứng dụng đang tiến triển hay đã bị treo trong lúc khởi động.

### Công thức ước lượng thời gian phát hiện lỗi

Một ước lượng đơn giản cho thời gian từ lúc bắt đầu lỗi đến khi probe ghi nhận đủ số lần thất bại là:

\[
T_{\text{detect}} \approx (F - 1) \times P + T_{\text{last}}
\]

Trong đó:

- \(F\) là failure threshold.
- \(P\) là period giữa các lần kiểm tra.
- \(T_{\text{last}}\) là thời gian từ lần kiểm tra cuối bắt đầu đến khi kết quả thất bại được xác nhận, thường bị giới hạn bởi timeout.

Đây là ước lượng để suy nghĩ về độ trễ phát hiện, không phải công thức chính xác cho mọi scheduler. Lần probe đầu tiên có thể xảy ra lệch pha so với thời điểm lỗi; nền tảng cũng có thể có jitter, thời gian xếp hàng hoặc quy tắc timeout riêng. Cần dùng tài liệu của nền tảng và đo thực tế để xác định giới hạn.

Ví dụ, nếu period là 10 giây, timeout là 2 giây và failure threshold là 3, thời gian phát hiện sau khi lỗi xuất hiện thường vào khoảng vài chục giây, tùy thời điểm lỗi xảy ra so với chu kỳ. Không nên coi con số 22 giây là deadline tuyệt đối cho mọi trường hợp.

## 4. Startup probe: dành thời gian cho ứng dụng khởi động

Startup probe bảo vệ ứng dụng có thời gian khởi động dài khỏi việc bị liveness probe đánh giá quá sớm. Khi startup probe chưa thành công, nền tảng có thể tạm ngừng thực hiện liveness và readiness probe theo cơ chế của nó. Khi startup probe thành công, các probe còn lại bắt đầu hoạt động theo cấu hình.

Ngân sách startup có thể được ước lượng bằng period nhân với failure threshold. Ví dụ, period 5 giây và failure threshold 30 tạo ngân sách xấp xỉ 150 giây, chưa tính khác biệt lịch thực thi và timeout của từng lần probe. Cần kiểm tra cách nền tảng tính deadline và xử lý lần probe đầu tiên.

Startup probe nên xác minh ứng dụng đã hoàn tất những bước bắt buộc để chuyển sang giai đoạn hoạt động. Nó không nên chờ mọi dịch vụ tùy chọn hoặc mọi tác vụ nền hoàn tất nếu ứng dụng vẫn có thể phục vụ an toàn.

Ví dụ một API cần nạp cấu hình, khởi tạo router và mở kết nối đến database chính trước khi sẵn sàng. Nếu API mất 40 giây để khởi động trong điều kiện production, startup probe cần cho phép khoảng thời gian đó cùng dự phòng phù hợp.

## 5. Readiness probe: quyết định có nhận lưu lượng hay không

Readiness probe trả lời liệu một instance có thể nhận yêu cầu mới hay không. Khi readiness thất bại, nền tảng thường đánh dấu workload là không sẵn sàng và ngừng gửi lưu lượng mới đến instance đó. Tiến trình có thể vẫn chạy và tiếp tục thực hiện công việc nội bộ.

Readiness nên kiểm tra những điều kiện thiết yếu để xử lý loại request mà instance nhận. Ví dụ:

- HTTP server đã mở và router đã được khởi tạo.
- Cấu hình bắt buộc đã được nạp.
- Database chính có thể truy cập nếu request cần database đó.
- Bộ xử lý message đã khởi tạo nếu workload là consumer.
- Ứng dụng chưa vượt ngưỡng quá tải đã định nghĩa.
- Instance không ở trạng thái shutdown hoặc drain.

Không phải mọi dependency đều cần làm readiness fail. Nếu một dịch vụ phân tích tùy chọn tạm thời không hoạt động nhưng API vẫn có thể phục vụ các request chính, readiness có thể tiếp tục thành công. Nếu readiness phụ thuộc vào mọi dịch vụ bên ngoài, một sự cố chung ở dependency có thể khiến tất cả instance đồng loạt bị loại khỏi lưu lượng, làm outage nghiêm trọng hơn.

Cũng cần tránh để readiness check tạo tải nặng. Một probe được gọi liên tục không nên chạy truy vấn phức tạp, quét dữ liệu lớn hoặc gọi chuỗi API bên ngoài với timeout dài. Dùng trạng thái nội bộ được cập nhật có kiểm soát hoặc một kiểm tra nhẹ cho dependency thiết yếu.

## 6. Liveness probe: phát hiện tiến trình cần được khởi động lại

Liveness probe xác định tiến trình có còn ở trạng thái có thể tiếp tục hoạt động hay không. Khi thất bại đủ số lần liên tiếp, nền tảng có thể restart container.

Liveness phù hợp để phát hiện các tình huống như:

- Event loop bị treo hoặc deadlock.
- Worker chính không còn xử lý được công việc.
- Tiến trình rơi vào trạng thái nội bộ không thể tự phục hồi.
- HTTP server không còn phản hồi dù process vẫn tồn tại.

Không nên để liveness phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài. Nếu database gặp sự cố ngắn hạn và liveness của tất cả API đều kiểm tra database, nền tảng có thể restart đồng loạt các API. Điều này tăng tải khởi động, tạo connection storm và làm sự cố database trầm trọng hơn.

Một liveness check tốt thường kiểm tra khả năng phản hồi hoặc tiến triển nội bộ của tiến trình. Nếu một dependency quan trọng bị lỗi nhưng process vẫn khỏe, readiness có thể đánh dấu instance tạm thời không nhận request phù hợp; liveness không nhất thiết phải restart process.

## 7. Timeout của probe phải ngắn hơn khả năng phản hồi hợp lý

Timeout là thời gian tối đa mà một lần kiểm tra được phép chờ. Nếu timeout quá ngắn, một ứng dụng khỏe nhưng đang chịu tải có thể bị đánh dấu lỗi. Nếu quá dài, hệ thống mất nhiều thời gian để nhận ra một endpoint đã treo.

Thiết kế timeout theo các nguyên tắc:

- Probe endpoint phải nhẹ và có đường xử lý đơn giản.
- Timeout phải lớn hơn độ trễ bình thường của probe trong điều kiện tải dự kiến.
- Timeout cần nhỏ hơn period hoặc phù hợp với quy tắc scheduling của nền tảng để tránh các lần probe chồng lấn ngoài ý muốn.
- Không dùng timeout của health check để che giấu startup chậm hoặc dependency bị treo.
- Tách timeout của probe khỏi timeout xử lý request nghiệp vụ.
- Theo dõi độ trễ probe để phát hiện khi chính phép kiểm tra đang trở nên chậm.

Nếu một probe HTTP cần 8 giây để trả lời vì nó gọi nhiều dịch vụ, đó là dấu hiệu endpoint kiểm tra đang làm quá nhiều việc. Tối ưu cách xác định trạng thái thay vì chỉ tăng timeout.

## 8. Failure threshold và success threshold

Failure threshold xác định cần bao nhiêu lần kiểm tra thất bại liên tiếp trước khi nền tảng thực hiện hành động. Ngưỡng thấp phát hiện nhanh nhưng nhạy với nhiễu mạng hoặc tải đột biến. Ngưỡng cao giảm false positive nhưng kéo dài thời gian phát hiện lỗi.

Success threshold thường được dùng để xác định số lần thành công liên tiếp trước khi readiness được xem là phục hồi. Điều này giúp tránh một instance liên tục chuyển qua lại giữa Ready và NotReady khi dependency chập chờn.

Trong Kubernetes, startup và liveness probe yêu cầu successThreshold bằng 1; readiness probe có thể dùng successThreshold lớn hơn 1. Quy tắc cụ thể khác nhau giữa nền tảng, vì vậy cần kiểm tra schema cấu hình đang sử dụng.

Ví dụ, readiness cần hai lần thành công liên tiếp để đưa instance trở lại endpoint. Một lần trả lời tốt ngẫu nhiên sẽ chưa lập tức đưa instance vào nhận lưu lượng. Đổi lại, thời gian phục hồi sẽ dài hơn khoảng một chu kỳ probe hoặc hơn, tùy scheduler.

## 9. Ví dụ cấu hình probe trong Kubernetes

Kubernetes cung cấp startupProbe, readinessProbe và livenessProbe cho container. Ví dụ dưới đây minh họa một ứng dụng cần tối đa khoảng 150 giây cho startup, có readiness check nhẹ và liveness check cho tiến trình HTTP:

~~~yaml
containers:
  - name: api
    image: registry.example.com/api@sha256:REPLACE_WITH_DIGEST
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 15
      timeoutSeconds: 3
      failureThreshold: 3
~~~

Trong ví dụ này:

- Startup probe kiểm tra tối đa khoảng 150 giây theo cấu hình period và failure threshold.
- Readiness probe có thể loại instance khỏi lưu lượng sau ba lần thất bại liên tiếp; cần hai lần thành công liên tiếp trước khi đánh dấu sẵn sàng trở lại.
- Liveness probe có thể kích hoạt restart sau ba lần thất bại liên tiếp.
- Timeout của từng probe giới hạn thời gian chờ một lần kiểm tra.

Đây chỉ là cấu hình minh họa. Cần thay image digest và endpoint bằng giá trị của ứng dụng; kiểm tra thêm namespace, resource limits, termination grace period và cách Service định tuyến. Không sao chép nguyên các con số sang production nếu chưa đo startup và latency probe.

## 10. Thiết kế endpoint health có ý nghĩa

Một ứng dụng có thể cung cấp các endpoint riêng:

- **/health/startup:** thành công khi các bước khởi tạo bắt buộc đã hoàn tất.
- **/health/ready:** thành công khi instance có thể nhận loại lưu lượng được định tuyến đến nó.
- **/health/live:** thành công khi tiến trình còn phản hồi và không ở trạng thái nội bộ cần restart.

Tên endpoint chỉ là quy ước. Nền tảng có thể dùng TCP, command, gRPC health protocol hoặc cơ chế khác. Điều quan trọng là mỗi endpoint có hợp đồng rõ ràng và trả kết quả nhanh, ổn định.

Không nên trả HTTP 200 cho mọi trạng thái nếu mục đích của endpoint là giúp bộ điều phối phân biệt healthy và unhealthy. Ngược lại, không nên trả lỗi chỉ vì một dependency tùy chọn tạm thời gián đoạn. Ghi rõ điều kiện nào làm probe thành công, điều kiện nào làm thất bại và hành động của nền tảng khi nhận từng kết quả.

Health endpoint cũng không nên công khai thông tin nội bộ như biến môi trường, secret, địa chỉ database hoặc stack trace. Chỉ trả tín hiệu tối thiểu cần thiết cho bộ điều phối; thông tin chi tiết phục vụ chẩn đoán nên nằm trong log và telemetry có kiểm soát truy cập.

## 11. Probe, readiness và điều phối lưu lượng khi rollout

Trong quá trình rolling update hoặc canary, readiness là một cổng quan trọng để điều phối lưu lượng. Một instance mới chỉ nên nhận request sau khi hoàn tất startup và đạt readiness. Nếu readiness báo thành công quá sớm, người dùng có thể gửi request đến instance chưa khởi tạo xong. Nếu readiness quá khắt khe, rollout có thể bị chặn dù ứng dụng vẫn có thể phục vụ phần lớn chức năng.

Một trình tự thường gặp:

1. Controller tạo instance mới từ artifact mới.
2. Startup probe chờ quá trình khởi tạo hoàn tất.
3. Readiness probe xác nhận instance có thể nhận request.
4. Bộ định tuyến đưa instance vào endpoint hoặc tăng tỷ lệ lưu lượng.
5. Telemetry theo dõi lỗi, độ trễ và kết quả nghiệp vụ.
6. Nếu instance mới mất readiness, nó bị loại khỏi lưu lượng theo policy.
7. Nếu rollout không đạt điều kiện, controller hoặc pipeline dừng tăng lưu lượng và kích hoạt quy trình xử lý.

Cần phối hợp readiness với các tham số rollout như maxSurge, maxUnavailable, minReadySeconds và progress deadline nếu nền tảng hỗ trợ. Ví dụ, minReadySeconds yêu cầu pod duy trì trạng thái Ready trong một khoảng thời gian trước khi được xem là available. Điều này có thể giảm nguy cơ đưa instance vừa chớp Ready vào rollout quá sớm.

Readiness không thay thế smoke test hoặc kiểm thử nghiệp vụ. Một endpoint có thể khỏe nhưng chức năng thanh toán vẫn sai. Kết hợp probe với kiểm tra sau triển khai và theo dõi các metric nghiệp vụ.

## 12. Graceful shutdown và thời gian drain

Khi rollout thay thế instance hoặc nền tảng restart workload, ứng dụng cần thời gian kết thúc an toàn. Nếu tiến trình bị dừng ngay lập tức, request đang xử lý, message đang tiêu thụ hoặc transaction chưa commit có thể bị gián đoạn.

Một shutdown có kiểm soát thường gồm:

1. Đánh dấu instance không còn nhận request mới.
2. Chờ bộ định tuyến cập nhật và ngừng gửi lưu lượng mới.
3. Hoàn tất hoặc hủy an toàn request đang mở theo deadline.
4. Dừng nhận message mới từ queue.
5. Commit hoặc rollback transaction đang xử lý.
6. Đóng kết nối và giải phóng tài nguyên.
7. Kết thúc tiến trình trước khi hết grace period.

Readiness có thể được dùng để báo instance không còn sẵn sàng trong giai đoạn drain. Tuy nhiên, cần tính đến độ trễ truyền trạng thái qua endpoint controller và load balancer. Nếu grace period ngắn hơn thời gian request dài nhất, tiến trình có thể bị kết thúc trước khi hoàn tất công việc.

Termination grace period và probe timeout là hai khái niệm khác nhau. Probe timeout giới hạn một lần kiểm tra; grace period giới hạn thời gian kết thúc workload sau khi nhận tín hiệu dừng.

## 13. Ngưỡng lỗi không chỉ dựa trên một lần probe

Một lần probe thất bại có thể do mạng, CPU bị tranh chấp, scheduler trễ hoặc endpoint tạm thời quá tải. Nên dùng threshold và quan sát nhiều tín hiệu để tránh hành động quá mức.

Khi xác định ngưỡng, xem xét:

- Thời gian khởi động p95/p99 của các lần deploy gần đây.
- Độ trễ bình thường của endpoint health trong tải dự kiến.
- Mức biến động của mạng và dịch vụ phụ trợ.
- Thời gian tối đa chấp nhận được để phát hiện một tiến trình treo.
- Mức ảnh hưởng khi một replica bị loại khỏi lưu lượng.
- Số replica còn lại và năng lực dự phòng của cụm.
- Tỷ lệ lỗi và SLO của ứng dụng.
- Khả năng tự phục hồi của process mà không cần restart.

Không nên chọn threshold để làm cho dashboard luôn xanh. Mục tiêu là phân biệt lỗi thật với nhiễu ngắn hạn, đồng thời phát hiện đủ nhanh để bảo vệ người dùng.

Có thể kết hợp probe với các chỉ số khác như error rate, latency p95/p99, saturation, queue lag và tỷ lệ request thành công. Nếu tất cả instance cùng mất readiness do database bên ngoài ngừng hoạt động, vấn đề có thể nằm ở dependency chung chứ không phải từng process. Cần điều tra nguyên nhân gốc trước khi restart hàng loạt.

## 14. Cảnh báo và xử lý khi probe thất bại

Khi probe thất bại, cần lưu thông tin đủ để xác định nguyên nhân:

- Tên workload, container và revision.
- Loại probe bị lỗi.
- Thời điểm và số lần thất bại liên tiếp.
- Endpoint, port hoặc command đã kiểm tra.
- Timeout thực tế và latency probe.
- Event từ scheduler/controller.
- Log ứng dụng xung quanh thời điểm lỗi.
- Trạng thái dependency thiết yếu.
- Hành động mà nền tảng đã thực hiện, như mark NotReady hoặc restart.

Không nên tạo cảnh báo nghiêm trọng cho từng lần readiness thất bại ngắn nếu nền tảng đã tự loại instance khỏi lưu lượng và instance phục hồi ngay. Thay vào đó, cảnh báo theo xu hướng hoặc điều kiện kéo dài, chẳng hạn tỷ lệ instance NotReady vượt ngưỡng, số lần restart tăng bất thường, hoặc rollout không đạt tiến độ.

Các cảnh báo cần phân biệt:

- Startup kéo dài bất thường.
- Liveness thất bại và container restart.
- Readiness dao động hoặc không phục hồi.
- Nhiều instance cùng mất readiness.
- Rollout bị chặn vì không đủ replica available.
- Health endpoint phản hồi chậm hoặc không truy cập được.
- Probe cấu hình sai, ví dụ path/port không đúng hoặc command không tồn tại.

## 15. Ví dụ tính ngân sách probe

Giả sử ứng dụng có thời gian khởi động p95 là 42 giây và p99 là 58 giây. Nhóm quyết định dành ngân sách startup khoảng 90 giây để bao phủ biến động khởi động và thêm dự phòng. Có thể bắt đầu thử nghiệm với startup probe period 5 giây và failure threshold 18, tạo ngân sách xấp xỉ 90 giây.

Sau khi startup thành công, readiness probe chạy mỗi 10 giây, timeout 2 giây và failure threshold 3. Nếu instance tạm thời không sẵn sàng, nền tảng có thể cần vài chu kỳ để loại nó khỏi endpoint. Success threshold 2 giúp tránh đưa instance trở lại lưu lượng chỉ sau một phản hồi tốt ngẫu nhiên.

Liveness probe chạy mỗi 15 giây, timeout 3 giây và failure threshold 3. Cấu hình này cho phép một số lỗi ngắn trước khi restart. Tuy nhiên, nếu ứng dụng có request dài hoặc event loop có thể bận trong thời gian đáng kể, endpoint liveness phải được thiết kế để không bị chặn bởi xử lý nghiệp vụ thông thường.

Các giá trị trên chỉ là điểm bắt đầu. Sau khi triển khai staging, hãy thu thập startup duration, probe latency, restart count, readiness transition và rollout duration. Điều chỉnh ngưỡng theo dữ liệu quan sát thay vì giữ nguyên cấu hình mẫu.

## 16. Checklist cấu hình và xác minh

Trước khi phát hành:

- [ ] Đã phân biệt rõ startup, readiness và liveness.
- [ ] Đã đo thời gian khởi động trong điều kiện gần production.
- [ ] Startup budget bao phủ biến động p95/p99 và có dự phòng hợp lý.
- [ ] Probe endpoint hoặc command nhẹ, ổn định và không lộ dữ liệu nhạy cảm.
- [ ] Timeout phù hợp với latency bình thường và period.
- [ ] Failure threshold cân bằng tốc độ phát hiện với lỗi thoáng qua.
- [ ] Success threshold phù hợp với readiness và quy tắc nền tảng.
- [ ] Liveness không restart hàng loạt chỉ vì dependency bên ngoài gặp sự cố.
- [ ] Readiness phản ánh khả năng nhận lưu lượng thực tế.
- [ ] Graceful shutdown và termination grace period đã được kiểm tra.
- [ ] Rollout có tiêu chí dừng và đủ năng lực dự phòng.

Sau khi phát hành:

- [ ] Theo dõi startup duration và thời gian đạt Ready.
- [ ] Theo dõi probe failure, timeout và readiness transition.
- [ ] Theo dõi restart count và nguyên nhân restart.
- [ ] Kiểm tra replica mới chỉ nhận traffic sau khi Ready.
- [ ] Xác minh endpoint nghiệp vụ bằng smoke test.
- [ ] Theo dõi error rate, latency và queue lag.
- [ ] Xác nhận rollout hoàn tất và không còn instance ở revision ngoài dự kiến.
- [ ] Điều chỉnh threshold dựa trên dữ liệu vận hành và lưu lại thay đổi cấu hình.

## Kết luận

Timeout, failure threshold, success threshold và period quyết định tốc độ cũng như độ nhạy của health check. Startup probe dành thời gian cho ứng dụng khởi động; readiness probe quyết định instance có nhận lưu lượng hay không; liveness probe phát hiện tiến trình cần được khởi động lại. Cấu hình tốt phải dựa trên thời gian khởi động và latency đo được, hiểu rõ hành động của nền tảng, tránh phụ thuộc quá mức vào dịch vụ bên ngoài và phối hợp với rollout cùng graceful shutdown. Theo dõi các tín hiệu sau phát hành giúp nhóm điều chỉnh ngưỡng để phát hiện lỗi đủ nhanh mà không tạo ra restart hoặc loại instance không cần thiết.
