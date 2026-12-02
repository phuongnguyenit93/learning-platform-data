# Kiểm tra nhanh chức năng thiết yếu bằng smoke test

Sau khi một phiên bản được triển khai, việc process chạy hoặc container chuyển sang trạng thái healthy chưa đủ để kết luận dịch vụ có thể phục vụ người dùng. Ứng dụng có thể mở cổng thành công nhưng không đọc được dữ liệu, xác thực sai, không ghi được transaction hoặc không kết nối được một dependency quan trọng. **Smoke test** kiểm tra nhanh một số luồng chức năng thiết yếu trên phiên bản vừa triển khai để phát hiện những lỗi nghiêm trọng trước khi mở rộng rollout hoặc tuyên bố release hoàn tất.

Smoke test là một phần của post-deployment verification trong DEVOPS_DEPLOYMENT_FUNDAMENTALS. Bộ kiểm tra cần ngắn, ổn định, có kết quả rõ ràng và chỉ thực hiện những thao tác cần thiết để xác nhận các chức năng cốt lõi đang hoạt động. Nó bổ sung cho health check và các bộ kiểm thử sâu hơn; không thay thế integration test, regression test, kiểm thử tải hoặc xác minh nghiệp vụ toàn diện.

## 1. Smoke test trả lời câu hỏi gì?

Smoke test trả lời câu hỏi: **phiên bản vừa triển khai có thực hiện được những chức năng tối thiểu mà dịch vụ phải cung cấp hay không?**

Một bộ smoke test thường xác nhận:

- Endpoint chính có thể được truy cập từ đúng network path.
- Ứng dụng chấp nhận xác thực và phân quyền cho một danh tính kiểm thử hợp lệ.
- Một hoặc vài thao tác nghiệp vụ quan trọng hoạt động đúng ở mức cơ bản.
- Dữ liệu cần thiết có thể được đọc; thao tác ghi an toàn có thể hoàn tất nếu đó là phần thiết yếu.
- Các dependency bắt buộc có thể được sử dụng qua đường đi thực tế của ứng dụng.
- Response có status, cấu trúc và ý nghĩa tối thiểu như hợp đồng đã định.
- Phiên bản được kiểm tra thực sự là phiên bản vừa triển khai.

Smoke test không cố gắng kiểm tra mọi nhánh logic, mọi loại dữ liệu, mọi trường hợp lỗi hoặc toàn bộ tổ hợp phiên bản. Phạm vi được giữ nhỏ để có thể chạy nhanh sau mỗi lần deploy và cho kết quả đủ tin cậy để quyết định tiếp tục hay dừng rollout.

## 2. Phân biệt smoke test với các loại kiểm tra khác

Các loại kiểm tra sau có mục tiêu khác nhau và nên được phối hợp:

| Loại kiểm tra | Câu hỏi chính | Phạm vi điển hình | Thời điểm |
|---|---|---|---|
| Liveness check | Process có còn sống và không bị kẹt theo điều kiện kiểm tra không? | Trạng thái nội bộ tối thiểu | Liên tục khi vận hành |
| Readiness check | Instance có đủ điều kiện nhận traffic mới không? | Khả năng phục vụ theo dependency bắt buộc | Khi startup và trong vận hành |
| Startup check | Ứng dụng đã hoàn tất giai đoạn khởi tạo chưa? | Tiến trình bootstrap | Khi khởi động |
| Smoke test | Luồng chức năng thiết yếu có hoạt động sau deploy không? | Một số request hoặc workflow đại diện | Sau deploy, trước khi mở rộng rollout |
| Sanity test | Một thay đổi hoặc khu vực cụ thể có hoạt động như dự kiến không? | Phạm vi hẹp liên quan đến thay đổi | Sau thay đổi hoặc sửa lỗi |
| Regression test | Các chức năng đã có còn hoạt động sau thay đổi không? | Bộ kiểm thử rộng theo rủi ro | CI, staging hoặc trước release |
| Load/performance test | Hệ thống hoạt động thế nào dưới tải xác định? | Throughput, latency và saturation | Môi trường kiểm thử phù hợp |

Readiness có thể thành công khi server và dependency chính đã sẵn sàng, nhưng một luồng nghiệp vụ vẫn lỗi do sai mapping hoặc thiếu quyền. Ngược lại, smoke test thất bại không nhất thiết có nghĩa process cần bị restart; có thể cần dừng rollout và điều tra lỗi chức năng. Không nên dùng một tín hiệu duy nhất cho cả liveness, readiness và quyết định phát hành.

## 3. Chọn các luồng chức năng thiết yếu

Một smoke test tốt tập trung vào những đường đi có giá trị cao đối với người dùng và có thể phát hiện sớm lỗi cấu hình hoặc tích hợp. Nên chọn dựa trên mức độ quan trọng nghiệp vụ, tần suất sử dụng và số thành phần cần đi qua.

Với một API đặt hàng, các luồng có thể gồm:

1. Xác thực một danh tính kiểm thử và truy cập endpoint được bảo vệ.
2. Đọc danh mục hoặc tài nguyên tham chiếu cần thiết.
3. Tạo một đơn hàng kiểm thử theo cách có thể nhận diện và dọn dẹp.
4. Đọc lại đơn hàng vừa tạo để xác minh dữ liệu đã được lưu.
5. Kiểm tra trạng thái cơ bản hoặc xác nhận sự kiện được phát đến dependency nếu đó là cam kết cốt lõi.

Không nhất thiết mọi service đều cần smoke test ghi dữ liệu. Với service chỉ đọc, một truy vấn đại diện có thể đủ. Với worker bất đồng bộ, smoke test có thể gửi một message kiểm thử vào queue riêng và xác minh kết quả được xử lý. Với dịch vụ có tác động tài chính hoặc bên ngoài, cần môi trường sandbox hoặc cơ chế mô phỏng được kiểm soát thay vì tạo giao dịch thật.

Nên chọn ít kiểm tra nhưng bao phủ đúng đường đi quan trọng. Nếu bộ smoke test kéo dài như một bộ regression, nhóm sẽ khó chạy sau mỗi rollout và tín hiệu nhanh mất đi ý nghĩa.

## 4. Thiết kế smoke test nhanh và đáng tin cậy

Một test case nên có cấu trúc rõ ràng:

- **Precondition:** môi trường, endpoint, version và danh tính kiểm thử cần có.
- **Action:** request hoặc thao tác được thực hiện.
- **Expected result:** status, response field, trạng thái dữ liệu hoặc kết quả nghiệp vụ cần đạt.
- **Timeout:** thời gian tối đa cho từng request và toàn bộ test.
- **Cleanup:** cách thu hồi dữ liệu hoặc tài nguyên được tạo nếu có.
- **Evidence:** request ID, release ID, thời điểm và kết quả đã được ghi nhận.

Mỗi test nên có assertion cụ thể. Chỉ kiểm tra HTTP 200 là chưa đủ nếu response chứa trạng thái nghiệp vụ sai hoặc dữ liệu rỗng ngoài dự kiến. Ngược lại, không nên kiểm tra quá nhiều chi tiết dễ thay đổi nội bộ khiến test trở nên mong manh.

Smoke test cần có timeout hữu hạn, không chờ vô thời hạn. Nếu một thao tác bất đồng bộ cần thời gian xử lý, dùng polling có deadline và khoảng chờ tăng hợp lý thay vì vòng lặp liên tục.

## 5. Xác minh đúng phiên bản vừa triển khai

Một smoke test có thể vô tình gọi nhầm stable backend hoặc môi trường khác nếu routing, DNS hoặc load balancer chưa cập nhật. Khi đó, test xanh nhưng không chứng minh phiên bản mới hoạt động.

Để xác định đúng đích:

- Ghi nhận environment ID, service, region và endpoint được kiểm tra.
- Dùng release ID, build ID hoặc version metadata được ứng dụng công bố an toàn.
- Khi có thể, gọi trực tiếp canary endpoint hoặc route test đã giới hạn quyền.
- Với traffic routing, xác nhận request thực sự đến backend/version mục tiêu qua trace hoặc response metadata đáng tin cậy.
- Tránh dựa vào header do client tự đặt nếu backend chỉ phản chiếu header đó mà không chứng minh version đang chạy.

Version endpoint cần tránh tiết lộ thông tin nhạy cảm như commit nội bộ, đường dẫn build hoặc cấu hình bí mật. Chỉ công bố định danh release ở mức đủ để vận hành xác minh.

## 6. Kiểm tra theo từng lớp chức năng

Smoke test có thể được tổ chức thành các lớp ngắn, từ khả năng truy cập đến một workflow đại diện:

### Kết nối và định tuyến

Kiểm tra DNS, TLS, gateway, hostname và route đến môi trường mong muốn. Một endpoint phản hồi từ staging không chứng minh production endpoint hoạt động đúng. Cần xác minh host, certificate và target ID phù hợp.

### Xác thực và phân quyền

Dùng một test identity có scope giới hạn. Xác nhận token hợp lệ được chấp nhận và chỉ truy cập tài nguyên được phép. Nếu quyền truy cập là một phần thiết yếu của service, có thể kiểm tra thêm một request không có quyền phải bị từ chối đúng cách.

### Đọc dữ liệu

Truy vấn một tài nguyên chuẩn bị sẵn hoặc dữ liệu tổng hợp có giá trị mong đợi. Kiểm tra ứng dụng có đọc được từ datastore đúng môi trường và trả về cấu trúc cần thiết.

### Ghi dữ liệu

Nếu thao tác ghi là chức năng cốt lõi, tạo dữ liệu tổng hợp có marker duy nhất, xác minh kết quả đã lưu và dọn dẹp theo chính sách. Dùng idempotency key để tránh tạo nhiều bản ghi khi test được retry.

### Dependency và xử lý bất đồng bộ

Chỉ kiểm tra dependency quan trọng đối với workflow đã chọn. Ví dụ, một đơn hàng mới cần được ghi database và phát event. Smoke test có thể xác minh event xuất hiện trong test channel hoặc trạng thái downstream hoàn tất trong thời hạn. Không nên chờ toàn bộ hệ sinh thái nếu điều đó vượt quá phạm vi smoke test.

## 7. Dữ liệu kiểm thử và tránh tác dụng phụ

Smoke test sau deploy thường chạy gần production, vì vậy dữ liệu và thao tác cần được thiết kế an toàn.

Các nguyên tắc nên áp dụng:

- Dùng tài khoản, tenant và dữ liệu tổng hợp dành riêng cho kiểm thử.
- Đánh dấu bản ghi bằng test run ID hoặc correlation ID để truy vết.
- Không sử dụng dữ liệu cá nhân hoặc bí mật thật làm fixture.
- Không gửi email, SMS, thanh toán, webhook hoặc lệnh đến hệ thống bên ngoài thật nếu chưa có sandbox hoặc cơ chế chặn tác dụng phụ.
- Giới hạn số bản ghi và tài nguyên được tạo.
- Dọn dẹp dữ liệu sau khi xác minh, hoặc dùng TTL/namespace riêng nếu cleanup trực tiếp không phù hợp.
- Nếu cleanup thất bại, ghi nhận và cảnh báo thay vì âm thầm bỏ qua.

Trong production, có thể dùng synthetic transaction được thiết kế để không ảnh hưởng khách hàng thật. Ví dụ, tạo đơn hàng có tenant test và payment provider sandbox. Nếu không thể bảo đảm thao tác an toàn, chọn một luồng đọc hoặc một endpoint kiểm tra không gây tác dụng phụ.

## 8. Tích hợp smoke test vào rollout

Smoke test thường chạy sau khi phiên bản mới được triển khai và vượt readiness, nhưng trước khi mở rộng traffic hoặc đánh dấu release hoàn tất.

Một trình tự phổ biến:

1. Triển khai artifact đến target hoặc canary pool.
2. Chờ instance startup và readiness đạt.
3. Xác minh endpoint, environment và release ID.
4. Chạy smoke test từ network path và identity gần với người dùng thực tế.
5. Thu thập kết quả, trace và metric liên quan.
6. Nếu đạt, cho phép bước rollout tiếp theo hoặc tăng traffic theo policy.
7. Nếu không đạt, dừng mở rộng, giữ traffic ở phiên bản ổn định và điều tra.
8. Sau khi hoàn tất rollout, chạy lại một tập smoke test phù hợp trên route production chính.

```mermaid
flowchart TD
    A[Deploy new version] --> B[Wait for readiness]
    B --> C[Verify environment and release identity]
    C --> D[Run essential smoke tests]
    D --> E{All critical checks pass?}
    E -->|Yes| F[Continue rollout or increase traffic]
    F --> G[Post-rollout monitoring]
    E -->|No| H[Stop rollout and preserve stable traffic]
    H --> I[Investigate, rollback or roll forward]
```

Với canary, smoke test cần xác minh chính canary backend. Khi rollout qua nhiều region hoặc cluster, có thể chạy smoke test tại từng target trước khi chuyển traffic tại target đó. Không nên chỉ chạy một lần từ một vị trí mạng nếu các region có cấu hình hoặc dependency khác nhau.

## 9. Đặt timeout, retry và tiêu chí thất bại

Smoke test cần nhanh nhưng không nên quá nhạy với dao động nhỏ. Cần xác định timeout dựa trên thời gian phản hồi bình thường và startup behavior đã đo.

Một số nguyên tắc:

- Mỗi request có timeout riêng và cả suite có deadline tổng.
- Retry có giới hạn cho lỗi tạm thời, kèm backoff và jitter.
- Không retry thao tác ghi nếu chưa có idempotency key hoặc cách xác định kết quả lần trước.
- Không retry liên tục để che giấu lỗi cấu hình, quyền hoặc contract.
- Phân biệt lỗi test harness, lỗi network tạm thời và lỗi chức năng của ứng dụng.
- Ghi rõ test nào thất bại, assertion nào không đạt và số lần thử.

Có thể yêu cầu tất cả critical checks phải pass, trong khi một số kiểm tra phụ có thể chỉ tạo warning theo policy. Các điều kiện này phải được xác định trước khi chạy, tránh điều chỉnh ngưỡng sau khi thấy kết quả không mong muốn.

Nếu test thất bại do môi trường kiểm thử hoặc test data lỗi, cần phân loại và chạy lại sau khi khắc phục. Không nên tự động đánh dấu release thành công chỉ vì lần retry cuối cùng xanh mà không giữ lại các lần thất bại ban đầu.

## 10. Smoke test trong CI, staging và production

Smoke test có thể chạy ở nhiều giai đoạn với phạm vi khác nhau:

| Giai đoạn | Mục tiêu | Ví dụ |
|---|---|---|
| Sau build/package | Xác nhận gói có thể khởi chạy trong môi trường kiểm tra | Process start, version endpoint, cấu hình tối thiểu |
| Test environment | Xác nhận đường đi chức năng với dependency kiểm thử | Xác thực, đọc dữ liệu, tạo bản ghi giả lập |
| Staging | Xác nhận cấu hình gần production và các tích hợp chính | Luồng nghiệp vụ đại diện, queue, database, routing |
| Production canary | Xác nhận phiên bản mới hoạt động trên một phần traffic | Synthetic request đến canary, so sánh health và metric |
| Sau rollout | Xác nhận route chính và chức năng thiết yếu | Smoke suite rút gọn qua production gateway |

Smoke test production nên thận trọng với thao tác ghi và giới hạn tần suất. Dữ liệu kiểm thử phải tách biệt và không được làm nhiễu metric nghiệp vụ hoặc báo cáo khách hàng.

## 11. Quan sát và lưu bằng chứng

Kết quả smoke test cần liên kết với lần triển khai để người vận hành có thể xác định release nào đã được kiểm tra, ở đâu và bằng cách nào.

Deployment record nên lưu:

- Release ID, artifact digest, environment và target ID.
- Test suite version và test run ID.
- Test case đã chạy, thời điểm bắt đầu/kết thúc và kết quả.
- Request/correlation ID và trace liên quan.
- Expected result, actual result và loại lỗi nếu thất bại.
- Số lần retry và lý do retry.
- Cleanup status đối với dữ liệu hoặc tài nguyên test.
- Quyết định tiếp tục, dừng, rollback hoặc roll-forward.

Các metric hữu ích gồm tỷ lệ smoke test pass theo release, thời gian hoàn tất suite, lỗi theo test case, tỷ lệ cleanup thất bại và thời gian từ deploy đến khi có kết quả. Có thể theo dõi thêm request rate, error rate, latency và dependency health trong cùng khoảng thời gian.

Không ghi access token, secret, dữ liệu cá nhân hoặc payload nhạy cảm vào log test. Khi cần giữ request/response để điều tra, hãy redact trường nhạy cảm và áp dụng thời hạn lưu trữ phù hợp.

## 12. Ví dụ: smoke test sau khi triển khai Orders API

Giả sử `orders-api` phiên bản `4.2.0` vừa được triển khai vào staging. Readiness đã thành công. Bộ smoke test có thể thực hiện các bước:

1. Gọi endpoint version/metadata và xác minh release ID là `4.2.0`.
2. Lấy token bằng test identity chỉ có quyền trên tenant kiểm thử.
3. Đọc một sản phẩm fixture và xác minh ID, trạng thái cùng giá trị mong đợi.
4. Tạo một đơn hàng tổng hợp với idempotency key duy nhất cho test run.
5. Đọc lại đơn hàng bằng ID trả về và xác minh trạng thái ban đầu.
6. Nếu luồng nghiệp vụ yêu cầu phát event, xác minh event có test correlation ID xuất hiện trong test channel.
7. Xóa hoặc đánh dấu dữ liệu kiểm thử theo chính sách cleanup.

Nếu bước tạo đơn hàng timeout, test harness không được gửi lại một request mới với key khác ngay lập tức. Nó cần tra cứu theo idempotency key hoặc kiểm tra trạng thái thao tác trước khi retry để tránh tạo đơn hàng trùng.

Nếu mọi critical checks đạt, pipeline có thể cho phép rollout tiếp tục. Nếu version endpoint trả về phiên bản cũ, test phải báo lỗi định tuyến dù các thao tác nghiệp vụ có thể vẫn thành công trên stable. Nếu database write thất bại, rollout cần dừng để điều tra cấu hình, quyền hoặc dependency.

## 13. Xử lý khi smoke test thất bại

Khi một critical smoke test không đạt, pipeline cần dừng promotion hoặc tăng traffic. Việc tiếp theo phụ thuộc vào loại lỗi:

- **Sai target hoặc version:** dừng ngay, xác minh routing và deployment identity trước khi chạy lại.
- **Startup/readiness chưa hoàn tất:** chờ trong deadline đã định; nếu vượt ngưỡng, điều tra startup thay vì lặp test vô hạn.
- **Authentication/authorization lỗi:** kiểm tra identity, scope và secret reference; không nới quyền rộng chỉ để test xanh.
- **Dependency không sẵn sàng:** kiểm tra DNS, TLS, credential, connection quota và health của dependency.
- **Assertion nghiệp vụ sai:** giữ lại evidence, dừng rollout và điều tra code, dữ liệu hoặc cấu hình.
- **Test harness/data lỗi:** phân loại là lỗi kiểm thử, sửa harness hoặc fixture rồi chạy lại có kiểm soát.
- **Cleanup thất bại:** ghi nhận tài nguyên còn lại, dọn theo quy trình và tránh đánh dấu suite hoàn tất sạch nếu còn tác dụng phụ.

Không phải mọi smoke test failure đều yêu cầu rollback ngay. Nếu canary chưa nhận traffic người dùng và lỗi có thể sửa bằng cấu hình an toàn, roll-forward có thể phù hợp. Nếu phiên bản mới đã ảnh hưởng người dùng hoặc dữ liệu và không đạt guardrail, cần dừng mở rộng và chọn rollback/roll-forward dựa trên trạng thái dữ liệu cùng khả năng tương thích.

## 14. Các lỗi thường gặp khi thiết kế smoke test

**Chỉ kiểm tra process hoặc HTTP 200:** test không xác minh nghiệp vụ hoặc dữ liệu. Thêm assertion cho một luồng thiết yếu.

**Test nhầm phiên bản:** request đi đến stable thay vì canary. Xác minh release identity và backend qua telemetry đáng tin cậy.

**Bộ test quá lớn:** suite chậm và khó phân biệt smoke với regression. Giữ lại các critical path, chuyển kiểm tra sâu sang stage phù hợp.

**Dùng dữ liệu production thật:** test tạo tác dụng phụ lên khách hàng hoặc báo cáo. Dùng synthetic identity, tenant và sandbox.

**Retry thao tác ghi không idempotent:** tạo dữ liệu trùng sau timeout. Dùng idempotency key và kiểm tra kết quả lần thử trước.

**Không dọn dữ liệu kiểm thử:** dữ liệu tích tụ và làm nhiễu vận hành. Có cleanup, TTL hoặc namespace riêng.

**Timeout không giới hạn:** pipeline bị treo và trì hoãn rollout. Đặt request timeout và suite deadline.

**Không phân biệt lỗi test với lỗi ứng dụng:** một sự cố harness làm release bị đánh giá sai hoặc lỗi ứng dụng bị bỏ qua. Ghi nhận nguyên nhân theo nhóm rõ ràng.

**Chỉ chạy từ một vị trí:** bỏ sót lỗi DNS, routing hoặc dependency ở region khác. Chạy tại các target quan trọng theo rollout plan.

## 15. Checklist trước khi đưa smoke test vào release gate

Trước khi tự động hóa smoke test, hãy xác nhận:

- Các critical user journey và chức năng thiết yếu đã được chọn rõ.
- Test suite ngắn, có assertion cụ thể và không trùng lặp với regression suite.
- Test xác minh đúng environment, target và release ID vừa triển khai.
- Readiness đạt trước khi chạy smoke test.
- Test identity có quyền tối thiểu và dữ liệu kiểm thử được cách ly.
- Thao tác ghi có idempotency key, giới hạn tác dụng phụ và cleanup.
- Không gửi giao dịch, thông báo hoặc webhook thật ngoài policy cho phép.
- Mỗi request và toàn bộ suite có timeout hữu hạn.
- Retry có giới hạn, backoff và không làm lặp tác dụng phụ.
- Critical failure chặn rollout hoặc tăng traffic theo policy.
- Kết quả được liên kết với release ID, artifact digest và target.
- Log/trace đã redact secrets và dữ liệu nhạy cảm.
- Có quy trình phân loại lỗi, dừng rollout và phục hồi.
- Smoke test được chạy ở các target/region cần thiết theo rollout plan.

Smoke test giúp xác minh nhanh rằng phiên bản vừa triển khai thực sự thực hiện được các chức năng cốt lõi. Khi bộ kiểm tra tập trung vào critical paths, dùng dữ liệu an toàn, xác minh đúng release, có timeout và assertion rõ ràng, kết quả có thể trở thành một cổng quyết định đáng tin cậy trước khi mở rộng traffic hoặc hoàn tất phát hành.
