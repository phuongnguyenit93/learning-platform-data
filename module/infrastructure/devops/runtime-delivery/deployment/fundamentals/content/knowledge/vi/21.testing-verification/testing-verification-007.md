# Kiểm tra luồng người dùng mà không tạo dữ liệu hoặc giao dịch ngoài ý muốn

Sau khi triển khai, nhóm vận hành cần xác minh ứng dụng có hoạt động qua đường truy cập mà người dùng thực sự sử dụng hay không. Một smoke test có thể mở trang, đăng nhập, tra cứu dữ liệu hoặc đi qua một luồng nghiệp vụ quan trọng. Tuy nhiên, nếu test vô tình tạo đơn hàng thật, gửi email/SMS, kích hoạt webhook, trừ tiền hoặc ghi dữ liệu vào hệ thống production, việc xác minh có thể trở thành một sự cố mới.

Vì vậy, kiểm tra sau triển khai cần được thiết kế để chứng minh đường đi và hành vi cần thiết trong khi kiểm soát side effect. Ưu tiên luồng đọc an toàn; khi cần kiểm tra thao tác ghi, phải dùng danh tính và dữ liệu thử được cô lập, dependency sandbox hoặc chế độ dry-run có bảo đảm, cùng cơ chế nhận diện và dọn dữ liệu. Không nên giả định một request là vô hại chỉ vì nó được gọi bởi pipeline.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này giúp thiết kế smoke test và synthetic transaction an toàn để xác minh DNS, TLS, gateway, ứng dụng, xác thực và dependency mà không tạo giao dịch kinh doanh ngoài dự kiến.

## 1. Mục tiêu của kiểm tra luồng người dùng

Một phép kiểm tra sau triển khai thường cần trả lời:

- Người dùng có truy cập được hostname và endpoint đúng không?
- TLS, xác thực và định tuyến có hoạt động không?
- Ứng dụng có trả đúng nội dung hoặc schema theo hợp đồng không?
- Phiên bản mới có thực sự nhận request không?
- Các dependency thiết yếu có phản hồi không?
- Luồng quan trọng có hoạt động trong điều kiện dữ liệu thử an toàn không?

Không phải phép kiểm tra nào cũng cần tạo dữ liệu. Với nhiều dịch vụ, có thể xác minh phần lớn đường đi bằng request đọc, endpoint health chuyên dụng, metadata release hoặc truy vấn trạng thái của một bản ghi thử đã được tạo trước.

Một phép thử tốt có phạm vi rõ ràng: nó kiểm tra điều gì, đi qua những lớp nào, dùng danh tính nào, có thể tạo side effect nào và điều kiện nào chứng minh thành công.

## 2. Phân loại request theo khả năng tạo side effect

Trước khi đưa một endpoint vào smoke test, hãy phân loại hành vi của nó.

| Loại request | Ví dụ | Rủi ro side effect |
| --- | --- | --- |
| Read-only | Xem health, trạng thái release, đọc catalog thử nghiệm | Thấp nếu endpoint tuân thủ đúng semantics |
| Read with audit | Xem hồ sơ, tải báo cáo | Có thể tạo audit event hoặc log truy cập |
| Idempotent write | Đặt cấu hình về một giá trị xác định | Có thể ghi dữ liệu, nhưng lặp lại cho cùng kết quả theo hợp đồng |
| Create/update | Tạo đơn hàng, cập nhật hồ sơ | Có thể tạo dữ liệu hoặc kích hoạt xử lý downstream |
| External transaction | Thanh toán, gửi SMS, email, webhook | Có thể gây tác động bên ngoài hoặc chi phí thật |
| Destructive | Xóa tài khoản, hoàn tiền, thu hồi quyền | Rủi ro cao và khó khôi phục |

HTTP định nghĩa GET, HEAD và OPTIONS là các method an toàn theo ngữ nghĩa giao thức, nghĩa là client không yêu cầu thay đổi trạng thái nghiệp vụ. Tuy nhiên, triển khai thực tế vẫn có thể ghi audit, cập nhật bộ đếm, tạo session hoặc mắc lỗi làm thay đổi dữ liệu. Cần xác minh hành vi endpoint thay vì chỉ dựa vào tên method.

POST, PUT, PATCH và DELETE thường có khả năng tạo thay đổi. Không dùng chúng trong smoke test production nếu chưa có thiết kế thử nghiệm rõ ràng.

## 3. Ưu tiên kiểm tra read-only

Luồng read-only thường đủ để xác minh nhiều thành phần:

1. Phân giải DNS của domain.
2. Thiết lập TLS và xác minh certificate.
3. Đi qua CDN/WAF, load balancer và gateway.
4. Xác thực bằng test identity nếu endpoint yêu cầu đăng nhập.
5. Gọi API đọc hoặc trang kiểm tra.
6. Kiểm tra status, schema, release ID và nội dung mong đợi.
7. Ghi nhận latency, trace ID và kết quả.

Ví dụ kiểm tra endpoint đọc:

~~~bash
curl --fail --show-error --silent \
  --output response.json \
  --write-out "status=%{http_code} time=%{time_total}\n" \
  https://api.example.com/health/ready
~~~

Đối với endpoint API nghiệp vụ, cần dùng path đọc có dữ liệu thử đã biết và kiểm tra response theo schema. Không chỉ xác nhận HTTP 200; response có thể là trang lỗi được trả với status thành công, dữ liệu rỗng ngoài dự kiến hoặc phiên bản cũ.

### Kiểm tra không đồng nghĩa với truy vấn mọi dữ liệu

Chỉ đọc dữ liệu cần thiết để xác minh. Tránh truy vấn hồ sơ khách hàng thật, thông tin thanh toán hoặc dữ liệu nhạy cảm chỉ để chứng minh API hoạt động. Dùng fixture đã được phê duyệt hoặc dữ liệu tổng hợp dành cho kiểm tra.

## 4. Thiết kế endpoint health và verification riêng

Endpoint health nên có mục đích rõ:

- Liveness: tiến trình còn hoạt động và không bị treo theo tiêu chí đã định.
- Readiness: instance có thể nhận request mới.
- Startup: ứng dụng đã hoàn tất giai đoạn khởi động.
- Verification endpoint: cung cấp metadata an toàn hoặc trạng thái cần thiết cho kiểm tra release.

Endpoint verification có thể trả release ID, build version hoặc config revision không nhạy cảm. Không trả secret, hostname nội bộ, stack trace, connection string hoặc dữ liệu người dùng.

Không nên biến health endpoint thành một bài kiểm tra nghiệp vụ phức tạp có thể gây tải hoặc side effect. Nếu cần xác minh dependency, chỉ kiểm tra những dependency thiết yếu và dùng request nhẹ, read-only, có timeout ngắn.

Một endpoint health trả 200 cũng không thay thế synthetic user journey. Health endpoint xác nhận một điều kiện kỹ thuật; luồng người dùng xác nhận nhiều lớp phối hợp đúng.

## 5. Dùng test identity và tenant riêng

Khi cần đi qua luồng có xác thực, hãy dùng danh tính kiểm thử được quản lý riêng:

- Tạo test account hoặc service identity có owner rõ ràng.
- Chỉ cấp quyền tối thiểu cần thiết cho luồng kiểm tra.
- Giới hạn tenant, project hoặc namespace vào vùng dữ liệu thử.
- Không dùng tài khoản quản trị hoặc tài khoản nhân viên thật.
- Không tái sử dụng token cá nhân trong pipeline.
- Dùng credential ngắn hạn và secret manager/workload identity.
- Đặt ngày hết hạn và quy trình thu hồi danh tính thử.

Test identity cần được nhận diện rõ trong audit log để phân biệt hoạt động kiểm tra với hành vi người dùng. Có thể gắn test run ID hoặc client ID riêng. Không nên dựa vào user agent tự khai báo làm bằng chứng duy nhất vì client bất kỳ cũng có thể gửi cùng giá trị.

### Tenant thử nghiệm

Nếu ứng dụng hỗ trợ multi-tenant, một tenant riêng giúp giới hạn dữ liệu và side effect. Tuy nhiên, cần xác nhận các dependency downstream cũng hiểu tenant thử nghiệm. Một service có thể phân vùng database theo tenant nhưng vẫn gửi email hoặc thanh toán qua provider dùng chung.

Do đó, test tenant cần kết hợp với cấu hình sandbox và chính sách chặn outbound phù hợp.

## 6. Khi cần ghi dữ liệu: dùng sandbox hoặc dry-run có bảo đảm

Một số luồng không thể xác minh đầy đủ bằng thao tác đọc. Ví dụ, cần kiểm tra tạo đơn hàng, đăng ký hoặc cập nhật trạng thái. Có ba cách phổ biến:

**Sandbox:** dependency bên ngoài cung cấp môi trường thử nghiệm tách biệt, ví dụ payment sandbox hoặc email test inbox. Request không được xử lý như giao dịch thật.

**Dry-run:** ứng dụng xác thực input và tính toán kết quả nhưng không commit thay đổi nghiệp vụ. Hợp đồng API phải xác định rõ dry-run không tạo side effect nào được bảo đảm.

**Isolated test data:** dùng tenant, account hoặc namespace dành riêng cho test, với quy trình cleanup và giới hạn quyền.

Không nên chỉ thêm một query parameter tên dryRun rồi cho rằng thao tác an toàn. Cần kiểm tra toàn bộ đường xử lý để bảo đảm không ghi database, phát message, gọi provider thật hoặc kích hoạt job downstream.

Ví dụ API có chế độ preview:

~~~http
POST /v1/orders/preview
Content-Type: application/json
Authorization: Bearer <short-lived-test-token>

{
  "testRunId": "postdeploy-9032",
  "items": [
    {"sku": "SAMPLE-01", "quantity": 1}
  ]
}
~~~

Endpoint preview cần được thiết kế để trả kết quả tính toán mà không tạo order thật, giữ hàng, trừ tiền hoặc gửi thông báo. Tên endpoint và payload chỉ là ví dụ; semantics phải được xác nhận trong hợp đồng API.

## 7. Chặn side effect ở nhiều lớp

Một cấu hình ở ứng dụng có thể bị bỏ sót hoặc bị override. Để kiểm soát tốt hơn, nên áp dụng nhiều lớp bảo vệ:

### Ở ứng dụng

- Dùng test mode được hỗ trợ chính thức.
- Không commit transaction trong dry-run.
- Chặn gọi chức năng gửi thông báo hoặc thanh toán thật.
- Gắn test run ID vào dữ liệu và trace.
- Kiểm tra tenant/test identity trước khi cho phép thao tác ghi.
- Dùng idempotency key cho endpoint tạo dữ liệu nếu hợp đồng hỗ trợ.

### Ở dependency

- Dùng payment sandbox, email sink, SMS test endpoint và webhook mock.
- Dùng bucket, queue, topic hoặc database dành riêng cho test.
- Chặn credential production trong test job.
- Cấu hình provider không gửi giao dịch thật từ test identity.

### Ở network và nền tảng

- Giới hạn egress đến các endpoint được phê duyệt.
- Chặn kết nối từ runner test đến payment/email provider production khi không cần.
- Dùng proxy hoặc service mesh policy để định tuyến đến mock/sandbox.
- Theo dõi và cảnh báo khi test runner gọi host ngoài allowlist.

Kết hợp các lớp này giúp giảm khả năng một lỗi cấu hình đơn lẻ tạo ra giao dịch thật.

## 8. Ngăn gửi email, SMS, webhook và thông báo thật

Các side effect thường bị quên trong smoke test là thông báo:

- Email xác nhận đăng ký hoặc đặt hàng.
- SMS OTP hoặc thông báo giao dịch.
- Push notification đến thiết bị người dùng.
- Webhook đến hệ thống đối tác.
- Ticket hoặc tác vụ trong hệ thống hỗ trợ.
- Event phát ra queue để downstream xử lý.

Trước khi chạy test, xác định mọi đường phát thông báo và cấu hình test mode. Có thể định tuyến email đến mailbox sink, SMS đến provider sandbox, webhook đến mock server và event đến topic riêng.

Nếu không thể cô lập các kênh này, hãy chọn luồng read-only hoặc không chạy thao tác ghi. Không dùng địa chỉ email hoặc số điện thoại của người thật làm dữ liệu thử.

## 9. Idempotency và chống tạo dữ liệu trùng

Khi một test tạo dữ liệu trong môi trường cô lập, retry có thể tạo nhiều bản ghi nếu request trước đã thành công nhưng client bị timeout.

Idempotency key giúp server nhận diện các lần gửi lại của cùng một thao tác. Ví dụ, mỗi synthetic run có thể tạo một key riêng:

~~~text
Idempotency-Key: postdeploy-9032-create-sample-order
~~~

Server cần lưu kết quả gắn với key và trả lại kết quả tương ứng khi nhận retry cùng key theo thời gian hiệu lực được quy định. Chỉ thêm header ở client không đủ; backend phải thực thi semantics idempotency.

Không tái sử dụng cùng key cho hai giao dịch khác nhau. Không dùng một key cố định mãi mãi cho mọi lần test vì server có thể trả lại kết quả cũ và làm phép thử không còn xác minh luồng mới.

Nếu API không hỗ trợ idempotency, test runner cần có cách đối chiếu trạng thái thao tác trước khi retry. Khi không xác định được request trước đã tạo dữ liệu hay chưa, dừng và reconcile thay vì gửi lại một cách mù quáng.

## 10. Quản lý dữ liệu thử và cleanup

Mọi dữ liệu do synthetic test tạo ra cần có cách nhận diện và vòng đời:

- Gắn test run ID hoặc marker riêng.
- Dùng tenant/account dành cho test.
- Chỉ tạo lượng dữ liệu nhỏ và giới hạn tần suất.
- Lưu resource ID được tạo để có thể truy vấn và cleanup.
- Đặt TTL hoặc lịch dọn dữ liệu nếu nền tảng hỗ trợ.
- Xác minh cleanup hoàn tất và không xóa dữ liệu ngoài phạm vi test.
- Giữ audit record của thao tác tạo và xóa.

Cleanup cần có scope rõ ràng. Không chạy lệnh xóa theo điều kiện rộng như xóa mọi bản ghi có tên bắt đầu bằng test nếu dữ liệu người dùng có thể trùng mẫu. Nên dùng ID chính xác do test run tạo và kiểm tra owner/tenant trước khi xóa.

Không nên dựa hoàn toàn vào cleanup để biến một test nguy hiểm thành an toàn. Giao dịch thanh toán thật, email đã gửi hoặc webhook đã đến đối tác không thể được thu hồi chỉ bằng cách xóa bản ghi local.

## 11. Xác minh luồng người dùng mà không cần giao dịch thật

Có thể chia một journey thành các điểm kiểm tra:

| Bước | Cách kiểm tra an toàn | Bằng chứng |
| --- | --- | --- |
| Mở trang | GET trang qua domain thật | Status, redirect, content marker |
| Tải asset | GET file có content hash | Status, content type và cache metadata |
| Đăng nhập | Dùng test identity hoặc token ngắn hạn | Session/test identity hợp lệ |
| Đọc dữ liệu | Truy vấn fixture trong tenant thử | Schema và dữ liệu mong đợi |
| Xem giỏ hàng | Đọc giỏ hàng thử đã chuẩn bị | Item và tổng tạm tính |
| Tính phí/thuế | Dùng preview hoặc quote endpoint | Kết quả tính toán, không commit |
| Thanh toán | Dùng provider sandbox | Sandbox transaction ID |
| Xác nhận | Đọc trạng thái giao dịch sandbox | Trạng thái và event tương ứng |

~~~mermaid
flowchart TD
    A["Xác định user journey"] --> B["Phân loại từng request"]
    B --> C{"Read-only?"}
    C -- "Có" --> D["Gọi qua domain thực và kiểm tra response"]
    C -- "Không" --> E{"Có test identity, tenant và sandbox/dry-run?"}
    E -- "Không" --> F["Dừng thao tác ghi; chọn phép thử an toàn khác"]
    E -- "Có" --> G["Giới hạn side effect và chạy synthetic test"]
    D --> H["Đối chiếu trace, release ID và telemetry"]
    G --> H
    H --> I["Cleanup dữ liệu thử theo ID chính xác"]
    I --> J["Lưu kết quả và bằng chứng"]
~~~

Không phải journey nào cũng cần thực hiện mọi bước. Nếu mục tiêu chỉ là xác minh ứng dụng phục vụ đúng phiên bản, một luồng đọc qua domain và release metadata có thể đủ. Nếu mục tiêu bao gồm tích hợp thanh toán, cần sandbox riêng và test case được provider hỗ trợ.

## 12. Kiểm thử xác thực và phân quyền an toàn

Kiểm tra đăng nhập và authorization có thể tạo session, token hoặc audit event. Cần:

- Dùng test user có quyền tối thiểu.
- Không thử brute force hoặc lặp đăng nhập sai trên production.
- Không khóa tài khoản thật để kiểm tra lockout.
- Không thay đổi role của người dùng thật.
- Kiểm tra quyền bằng fixture/tenant thử và endpoint read-only khi có thể.
- Thu hồi token hoặc session thử sau khi test nếu cần.
- Không ghi token, cookie hoặc password vào log.

Để xác minh từ chối truy cập, dùng một test identity không có quyền với resource thử. Không truy cập dữ liệu thật chỉ để chứng minh API trả 403.

## 13. Kiểm soát tải và tần suất synthetic test

Synthetic test có thể tạo tải không mong muốn nếu chạy quá thường xuyên hoặc đồng thời từ nhiều nơi.

Thiết kế tần suất dựa trên:

- Mức độ quan trọng của luồng.
- Khả năng chịu tải của endpoint.
- Chi phí dependency và quota của provider.
- Số region hoặc vantage point cần kiểm tra.
- Thời gian timeout và retry.
- Số lượng request mỗi lần chạy.

Dùng timeout hữu hạn, giới hạn concurrency và backoff có jitter. Không retry liên tục khi dịch vụ đang lỗi vì có thể làm tăng tải và che khuất tín hiệu sự cố.

Nếu test thất bại, lưu response metadata, trace ID và thời gian; tránh lặp lại giao dịch ghi để “xem có hết lỗi không”. Một phép thử đọc an toàn có thể được chạy lại theo policy; một thao tác tạo dữ liệu cần idempotency hoặc reconciliation.

## 14. Quan sát và phân biệt test traffic

Test traffic nên được nhận diện trong telemetry để đội vận hành không nhầm với hành vi người dùng thật.

Có thể dùng:

- Dedicated client ID hoặc service identity.
- Test tenant/account ID.
- Synthetic run ID.
- Trace attribute cho test name và environment.
- Header nội bộ được gateway xác thực hoặc chuẩn hóa.

Không chỉ tin header do client công khai tự gửi. Nếu cần dùng header để phân loại, gateway phải xác thực nguồn hoặc ghi đè giá trị theo danh tính đã biết.

Khi phân tích SLI/SLO, cần quyết định test traffic có được tính vào tổng request hay không. Với một số chỉ số, synthetic check nên được báo cáo riêng; với một số mục tiêu availability, nó là tín hiệu bổ sung từ góc nhìn người dùng. Không loại bỏ test traffic một cách vô điều kiện vì có thể che mất lỗi.

## 15. Ví dụ: xác minh orders API sau triển khai

Một release mới của orders API vừa được triển khai production. Nhóm muốn xác nhận người dùng có thể đăng nhập, xem catalog và tính phí đơn hàng.

Kế hoạch kiểm tra:

1. Dùng URL production và kiểm tra DNS/TLS.
2. Gọi endpoint release metadata để xác minh digest/release ID.
3. Đăng nhập bằng test identity có quyền đọc trong tenant synthetic.
4. Đọc catalog fixture và kiểm tra schema.
5. Gọi quote/preview endpoint với một mặt hàng thử.
6. Xác minh giá, thuế và phí vận chuyển trong response.
7. Không gọi endpoint tạo đơn hàng hoặc capture payment.
8. Đối chiếu trace để xác nhận request đi qua gateway và đến phiên bản mới.
9. Ghi test run ID, response status, latency và release ID.
10. Kết thúc session thử và kiểm tra không có giao dịch hoặc thông báo ngoài ý muốn.

Nếu yêu cầu xác minh cả luồng thanh toán, nhóm dùng payment sandbox và test account riêng, sau đó kiểm tra sandbox transaction ID. Không sử dụng phương thức thanh toán thật trong smoke test production.

## 16. Ví dụ cấu hình test an toàn

Đoạn cấu hình sau minh họa cách khai báo rõ môi trường và giới hạn side effect. Đây là pseudo-configuration, cần ánh xạ sang công cụ thực tế:

~~~yaml
syntheticTest:
  name: orders-post-deploy
  target:
    baseUrl: https://api.example.com
    expectedEnvironment: production
  identity:
    secretRef: secret-manager://synthetic/orders-readonly
    tenant: synthetic-orders
  safety:
    mode: read-only
    allowBusinessWrites: false
    allowExternalPayments: false
    allowEmailSms: false
    allowExternalWebhooks: false
  limits:
    maxRequests: 8
    concurrency: 1
    timeoutSeconds: 10
    retryReadOnly: 1
  assertions:
    expectedReleaseId: orders-api-prod-2026-12-02-021
    verifyTls: true
    verifyResponseSchema: true
~~~

Các cờ safety trong ví dụ chỉ có tác dụng nếu test runner, ứng dụng và dependency thực thi chúng. Cần kiểm thử rằng cấu hình read-only thực sự ngăn request ghi và outbound call; không coi file YAML tự nó là một ranh giới bảo mật.

## 17. Khi nào không nên chạy synthetic transaction trên production?

Không chạy thao tác ghi production nếu:

- Không có test identity hoặc tenant được cô lập.
- Không có sandbox cho payment hoặc dependency có side effect.
- Không biết request có phát event, email, SMS hoặc webhook hay không.
- API không có idempotency và trạng thái sau timeout không thể đối chiếu.
- Cleanup có thể ảnh hưởng dữ liệu thật.
- Thao tác có tính phá hủy hoặc không thể đảo ngược.
- Test có thể tạo chi phí, nghĩa vụ pháp lý hoặc thông báo đến khách hàng.
- Chưa có owner phê duyệt luồng thử và giới hạn vận hành.

Trong các trường hợp này, dùng read-only verification, test staging tương đương hoặc yêu cầu môi trường sandbox trước khi chạy. Mục tiêu kiểm tra cần được điều chỉnh theo khả năng kiểm soát side effect thực tế.

## 18. Những sai lầm thường gặp

**Cho rằng GET luôn không có side effect trong mọi ứng dụng:** semantics HTTP yêu cầu GET an toàn, nhưng triển khai có thể ghi audit, tạo session hoặc có lỗi nghiệp vụ. Xác minh endpoint trước khi dùng.

**Dùng tài khoản người thật để smoke test:** có thể làm thay đổi hồ sơ, gửi thông báo hoặc lộ dữ liệu. Dùng test identity riêng.

**Gọi API tạo đơn hàng thật để chứng minh checkout hoạt động:** có thể tạo đơn, giữ hàng và kích hoạt thanh toán. Dùng preview hoặc sandbox.

**Chỉ bật cờ dry-run ở client:** backend vẫn có thể commit hoặc gọi provider. Dry-run phải được thực thi và kiểm chứng ở server cùng dependency.

**Dùng email/SMS giả nhưng provider vẫn gửi thật:** cần email sink, SMS sandbox hoặc chặn outbound; không chỉ thay nội dung.

**Retry request ghi sau timeout:** request trước có thể đã thành công. Dùng idempotency key và reconciliation.

**Dọn dữ liệu bằng truy vấn rộng:** có thể xóa nhầm dữ liệu người dùng. Cleanup theo resource ID, tenant và test run cụ thể.

**Chạy synthetic test quá dày:** có thể gây tải và làm cạn quota. Giới hạn concurrency, tần suất và retry.

**Không phân biệt test traffic trong telemetry:** số liệu SLI/SLO có thể bị sai lệch. Gắn identity và test run ID đáng tin cậy.

**Coi HTTP 200 là đủ:** cần kiểm tra schema, nội dung, release ID, latency và side effect ngoài dự kiến.

## 19. Checklist kiểm tra luồng người dùng an toàn

- [ ] Mục tiêu, phạm vi và các bước của journey được xác định.
- [ ] Mỗi endpoint được phân loại theo khả năng tạo side effect.
- [ ] Ưu tiên read-only endpoint và fixture đã được phê duyệt.
- [ ] Test identity có owner, quyền tối thiểu và thời hạn.
- [ ] Tenant hoặc vùng dữ liệu thử được cô lập.
- [ ] Payment, email, SMS, webhook và queue được chuyển sang sandbox/mock hoặc bị chặn.
- [ ] Dry-run được xác minh ở server và dependency, không chỉ ở client.
- [ ] Request ghi có idempotency key hoặc cơ chế reconciliation.
- [ ] Dữ liệu tạo ra có test run ID và resource ID để cleanup chính xác.
- [ ] Cleanup được giới hạn theo tenant/owner và có audit.
- [ ] Tần suất, concurrency, timeout và retry được giới hạn.
- [ ] Test traffic được nhận diện trong log, metric và trace.
- [ ] Assertion kiểm tra status, schema, release ID và kết quả nghiệp vụ cần thiết.
- [ ] Không có secret hoặc dữ liệu cá nhân trong log.
- [ ] Có điều kiện dừng nếu không kiểm soát được side effect.

## Kết luận

Kiểm tra luồng người dùng sau triển khai cần xác minh đường truy cập và hành vi thực tế mà không tạo giao dịch ngoài ý muốn. Ưu tiên request read-only; khi cần thao tác ghi, dùng test identity, tenant cô lập, sandbox hoặc dry-run được bảo đảm, cùng idempotency và cleanup có phạm vi. Chặn các kênh thanh toán, email, SMS và webhook thật trong test. Khi test traffic được nhận diện, giới hạn tải và gắn với release ID, nhóm vận hành có thể xác minh bản phát hành một cách an toàn và có bằng chứng.
