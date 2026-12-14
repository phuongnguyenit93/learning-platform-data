# Phụ thuộc bên trong, hệ thống bên ngoài và điểm tiếp xúc

**Chương:** Đối tượng và căn cứ  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **đối tượng kiểm thử** và phân biệt nó với **căn cứ kiểm thử** dùng để xác định hành vi mong đợi.
2. Nhận diện phụ thuộc bên trong, hệ thống bên ngoài và các điểm tiếp xúc giữa chúng trong một ứng dụng.
3. Phân tích ranh giới trách nhiệm, luồng dữ liệu và hợp đồng tại API, sự kiện, cơ sở dữ liệu, tệp, callback và các kênh tích hợp khác.
4. Chọn mức kiểm thử và phương pháp phù hợp: kiểm thử thành phần, integration, contract, system/end-to-end; dùng phụ thuộc thật, sandbox hay test double có chủ đích.
5. Thiết kế trường hợp kiểm thử cho lỗi giao tiếp, timeout, retry, dữ liệu sai, trùng lặp, sai thứ tự, thay đổi phiên bản và sự cố một phần.
6. Chuẩn bị môi trường, dữ liệu, quan sát và bằng chứng để đánh giá rủi ro tại các ranh giới hệ thống.

## 1. Vì sao phải hiểu phụ thuộc và điểm tiếp xúc?

Một chức năng hiếm khi hoạt động độc lập. Khi người mua xác nhận đơn hàng, ứng dụng có thể kiểm tra tồn kho, tính phí vận chuyển, áp dụng khuyến mãi, yêu cầu cổng thanh toán xử lý giao dịch, lưu đơn hàng và gửi thông báo. Mỗi thành phần có thể hoạt động tốt khi được kiểm tra riêng, nhưng toàn bộ luồng vẫn có thể thất bại khi các thành phần trao đổi dữ liệu với nhau.

Ví dụ:

- Dịch vụ đơn hàng gửi số tiền 200.000 nhưng cổng thanh toán hiểu trường này theo đơn vị nhỏ nhất của tiền tệ, dẫn đến số tiền bị nhân hoặc chia sai.
- Dịch vụ tồn kho trả lời chậm; hệ thống đơn hàng timeout rồi gửi lại yêu cầu giữ hàng, tạo nhiều reservation cho cùng một đơn.
- Một dịch vụ nội bộ phát sự kiện OrderPaid, nhưng dịch vụ hóa đơn vẫn chờ trường paymentStatus cũ; hai thành phần không còn hiểu cùng một hợp đồng.
- Nhà cung cấp email đã nhận yêu cầu gửi thư, nhưng phản hồi bị mất. Ứng dụng retry và gửi thông báo trùng lặp.

Các vấn đề này thường xuất hiện tại **điểm tiếp xúc**: nơi một thành phần gửi hoặc nhận dữ liệu, gọi thao tác, phát/tiêu thụ sự kiện, chia sẻ trạng thái hoặc dựa vào hành vi của thành phần khác.

Kiểm thử cần nhìn thấy cả thành phần được kiểm tra và mạng lưới phụ thuộc có thể làm thay đổi hành vi của nó. Khi ranh giới được xác định rõ, nhóm biết phải kiểm tra điều gì, dùng nguồn nào làm chuẩn, giả lập phần nào và cần bằng chứng ở đâu.

## 2. Đối tượng kiểm thử và căn cứ kiểm thử

Hai khái niệm này liên quan nhưng trả lời hai câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Test object — đối tượng kiểm thử** | Ta đang đánh giá sản phẩm, thành phần, giao diện hay tạo phẩm nào? | Dịch vụ đơn hàng, API thanh toán, bộ chuyển đổi cổng thanh toán, schema sự kiện, luồng đặt hàng đầu-cuối. |
| **Test basis — căn cứ kiểm thử** | Dựa vào thông tin nào để xác định điều kiện và kết quả mong đợi? | Yêu cầu nghiệp vụ đã duyệt, hợp đồng API, sơ đồ kiến trúc, quy tắc dữ liệu, tiêu chuẩn bảo mật, tiêu chí chấp nhận. |
| **Test condition — điều kiện kiểm thử** | Khía cạnh nào của đối tượng cần được đánh giá? | Đơn hàng chỉ được chuyển sang PAID khi xác nhận thanh toán hợp lệ. |
| **Test case — trường hợp kiểm thử** | Đầu vào, điều kiện, bước và kết quả cụ thể nào dùng để kiểm tra điều kiện đó? | Gửi phản hồi thanh toán hợp lệ; kiểm tra trạng thái đơn, giao dịch và sự kiện phát ra. |

### 2.1. Đối tượng kiểm thử có nhiều phạm vi

Tùy mục tiêu, đối tượng có thể là:

- **Một hàm hoặc lớp:** bộ tính phí, bộ kiểm tra quyền, bộ chuyển đổi dữ liệu.
- **Một thành phần hoặc dịch vụ:** dịch vụ đơn hàng, kho, danh tính, thông báo.
- **Một giao diện:** REST API, RPC, hàng đợi, webhook, giao diện người dùng hoặc định dạng tệp trao đổi.
- **Một nhóm thành phần tích hợp:** đơn hàng + tồn kho + thanh toán.
- **Toàn hệ thống hoặc hành trình:** từ người mua tạo giỏ hàng đến khi đơn được xác nhận và hiển thị trong lịch sử mua.
- **Tạo phẩm phi thực thi:** yêu cầu, thiết kế, schema, script triển khai, tài liệu vận hành.

Một test có thể đánh giá nhiều đối tượng cùng lúc. Ví dụ, kiểm thử end-to-end đi qua giao diện, API, cơ sở dữ liệu và nhà cung cấp thanh toán sandbox. Vì vậy, cần ghi rõ phạm vi để khi test thất bại, nhóm có thể khoanh vùng và xác định trách nhiệm phù hợp.

### 2.2. Căn cứ kiểm thử đến từ đâu?

Nguồn căn cứ phổ biến:

| Nguồn | Thông tin có thể rút ra | Ví dụ câu hỏi kiểm thử |
|---|---|---|
| Yêu cầu nghiệp vụ, user story, tiêu chí chấp nhận | Quy tắc và kết quả người dùng cần đạt | Khi nào đơn hàng được xem là đã thanh toán? |
| Sơ đồ kiến trúc, luồng dữ liệu, quyết định thiết kế | Thành phần, ranh giới, trình tự và phụ thuộc | Thành phần nào sở hữu trạng thái đơn hàng? |
| Hợp đồng API, schema, tài liệu SDK | Cấu trúc, kiểu dữ liệu, mã phản hồi, phiên bản | Trường amount có đơn vị và độ chính xác nào? |
| Hợp đồng sự kiện, queue/topic, quy tắc retry | Tên sự kiện, schema, thứ tự, khả năng gửi lặp | Consumer có chấp nhận sự kiện trùng không? |
| Mô hình dữ liệu, migration, ràng buộc DB | Kiểu dữ liệu, khóa, quan hệ và tính nhất quán | Có thể tồn tại hai giao dịch cùng idempotency key không? |
| Quy tắc bảo mật, quyền riêng tư, tiêu chuẩn | Xác thực, phân quyền, mã hóa và xử lý dữ liệu | Token có đúng scope và thời hạn không? |
| SLA/SLO, yêu cầu hiệu năng và vận hành | Ngưỡng thời gian, tải, tính sẵn sàng, phục hồi | Hệ thống phản hồi ra sao khi dependency chậm? |
| Log, metric, trace, báo cáo sự cố | Hành vi thực tế và kiểu lỗi từng xuất hiện | Timeout tập trung ở dịch vụ nào? |
| Phản hồi người dùng, quy trình hỗ trợ | Kỳ vọng và điểm đau trong sử dụng | Người mua có hiểu trạng thái “đang xác minh” không? |

Không phải nguồn nào cũng có cùng độ tin cậy. Khi yêu cầu, hợp đồng và hành vi hiện tại mâu thuẫn, người kiểm thử cần ghi nhận xung đột và làm rõ với chủ sở hữu nghiệp vụ/kỹ thuật. Không nên âm thầm chọn kết quả đang được mã nguồn trả về làm expected, vì chính mã nguồn có thể chứa defect.

**Căn cứ cần có phiên bản và nguồn gốc.** Hãy ghi mã/tên tài liệu, phiên bản hợp đồng, ngày hiệu lực hoặc commit liên quan. Nếu hợp đồng thay đổi, test case và kết quả cũ phải được đánh giá lại theo phiên bản phù hợp.

## 3. Phân loại phụ thuộc trong hệ thống

### 3.1. Phụ thuộc bên trong

Phụ thuộc bên trong là những thành phần thuộc phạm vi sản phẩm hoặc hệ sinh thái kỹ thuật do tổ chức kiểm soát trực tiếp. Ví dụ:

- **Module/thư viện:** hàm tính giá, bộ kiểm tra quyền, thư viện chuyển đổi ngày giờ.
- **Dịch vụ nội bộ:** đơn hàng gọi kho, hồ sơ người dùng, khuyến mãi, hóa đơn.
- **Cơ sở dữ liệu:** bảng đơn hàng, giao dịch, tồn kho, chỉ mục và ràng buộc.
- **Cache:** dữ liệu phiên, giá, quyền hoặc tồn kho tạm thời.
- **Message broker:** queue/topic nội bộ và consumer xử lý sự kiện.
- **Job nền/scheduler:** tác vụ hết hạn reservation, đối soát hoặc gửi thông báo.
- **Tệp và kho lưu trữ:** import/export, tài liệu đính kèm, báo cáo, object storage nội bộ.
- **Cấu hình và feature flag:** endpoint, giới hạn retry, ngưỡng tải, công tắc bật tính năng.

Phụ thuộc nội bộ thường có lợi thế là nhóm có thể xem mã, log, schema và thay đổi phiên bản. Tuy nhiên, quyền kiểm soát không loại bỏ rủi ro: dịch vụ có thể do nhóm khác sở hữu, triển khai ở thời điểm khác, có dữ liệu riêng hoặc duy trì hợp đồng cũ.

### 3.2. Hệ thống bên ngoài

Hệ thống bên ngoài nằm ngoài ranh giới triển khai hoặc quyền kiểm soát trực tiếp của nhóm đang kiểm thử. Ví dụ:

- Cổng thanh toán, ngân hàng, ví điện tử.
- Nhà cung cấp SMS, email, push notification.
- Dịch vụ đăng nhập liên kết (OAuth/OIDC), xác minh danh tính.
- API vận chuyển, bản đồ, định vị, tính thuế hoặc tỷ giá.
- Đối tác cung cấp dữ liệu, hệ thống ERP/CRM của khách hàng.
- Dịch vụ cloud, lưu trữ, phân tích hoặc chống gian lận do bên thứ ba vận hành.
- Thiết bị hoặc phần mềm của khách hàng kết nối qua giao thức công khai.

Với dependency bên ngoài, nhóm thường không thể sửa mã hoặc quyết định lịch triển khai. Chất lượng tích hợp phụ thuộc hợp đồng, giới hạn dịch vụ, môi trường sandbox, chính sách xác thực, quota, mạng và thông báo thay đổi từ nhà cung cấp.

**Bên ngoài không đồng nghĩa luôn không đáng tin.** Một dịch vụ có SLA tốt vẫn có thể timeout, giới hạn tốc độ, từ chối phiên bản cũ hoặc thay đổi dữ liệu. Hệ thống của ta phải xử lý các trạng thái đó theo yêu cầu đã thống nhất.

### 3.3. Phân loại theo cách phụ thuộc

Ngoài ranh giới sở hữu, hãy phân loại theo cơ chế:

| Kiểu phụ thuộc | Đặc điểm | Rủi ro cần xét |
|---|---|---|
| Đồng bộ request/response | Bên gọi chờ phản hồi ngay | Timeout, latency, lỗi HTTP/RPC, retry, giới hạn kết nối |
| Bất đồng bộ qua message/event | Bên gửi không nhất thiết chờ consumer hoàn tất | Trùng lặp, sai thứ tự, mất message, poison message, consumer chậm |
| Chia sẻ cơ sở dữ liệu | Nhiều thành phần đọc/ghi chung hoặc dựa vào schema | Cạnh tranh cập nhật, ràng buộc, migration, quyền truy cập, coupling |
| Trao đổi tệp/batch | Dữ liệu được chuyển theo lô hoặc lịch | Tệp thiếu/hỏng, schema lệch, mã hóa, bản ghi trùng, xử lý một phần |
| Callback/webhook | Hệ thống khác gọi ngược vào ứng dụng | Xác minh chữ ký, replay, sự kiện lặp, sai thứ tự, endpoint gián đoạn |
| Phụ thuộc cấu hình/hạ tầng | Hành vi dựa vào DNS, chứng thư, secret, feature flag, clock | Cấu hình sai, secret hết hạn, lệch giờ, khác biệt môi trường |

Một hệ thống có thể có nhiều kiểu phụ thuộc đồng thời. Ví dụ, cổng thanh toán được gọi đồng bộ để khởi tạo giao dịch, sau đó gửi webhook bất đồng bộ để thông báo kết quả cuối.

## 4. Điểm tiếp xúc: nơi hợp đồng được thực thi

**Điểm tiếp xúc (interface/boundary)** là nơi hai thành phần trao đổi thông tin hoặc dựa vào hành vi của nhau. Đây là vị trí có rủi ro cao vì mỗi phía có thể giả định khác nhau về dữ liệu, thời gian, trạng thái và trách nhiệm.

### 4.1. Các dạng điểm tiếp xúc thường gặp

| Điểm tiếp xúc | Điều cần xác định | Ví dụ kiểm thử |
|---|---|---|
| REST/HTTP API | Method, path, header, auth, schema, status code, timeout | Gửi dữ liệu hợp lệ, thiếu trường, sai kiểu, token hết hạn |
| RPC/gRPC | Service/method, protobuf schema, deadline, status, compatibility | Client cũ gọi server mới; deadline bị vượt |
| Event/message | Topic, event name, schema, key, ordering, delivery guarantee | Consumer nhận message lặp hoặc trường mới |
| Database | Schema, transaction, constraint, isolation, ownership | Ghi đồng thời, rollback, migration tương thích |
| File/batch | Định dạng, encoding, delimiter, tên file, checksum, lịch xử lý | Tệp rỗng, thiếu cột, dòng lỗi, gửi lại cùng batch |
| Webhook/callback | Endpoint, chữ ký, timestamp, replay protection, retry | Chữ ký sai, callback lặp, callback tới trước phản hồi đồng bộ |
| SDK/thư viện | Phiên bản, cách khởi tạo, exception, default và lifecycle | Nâng phiên bản thư viện và kiểm tra hành vi mặc định |
| Giao diện người dùng | Trạng thái, validation, định dạng và tương tác | API lỗi hoặc chậm; UI hiển thị trạng thái trung thực |

### 4.2. Hợp đồng không chỉ là cấu trúc JSON

Một hợp đồng tích hợp tốt thường bao gồm nhiều khía cạnh:

1. **Cấu trúc:** tên trường, kiểu dữ liệu, trường bắt buộc/tùy chọn, enum, schema version.
2. **Ngữ nghĩa:** trường biểu thị điều gì, đơn vị tiền tệ, múi giờ, quy tắc làm tròn, ý nghĩa của trạng thái.
3. **Giao thức:** method, header, mã phản hồi, định dạng lỗi, thứ tự trao đổi.
4. **Bảo mật:** xác thực, phân quyền, scope, chữ ký, mã hóa, giới hạn dữ liệu nhạy cảm.
5. **Thời gian:** timeout, deadline, SLA, thứ tự, thời điểm hết hạn và cửa sổ retry.
6. **Tính lặp an toàn:** idempotency, correlation ID, cách xử lý request/message trùng.
7. **Tương thích:** quy tắc thêm/bỏ trường, thay đổi enum, phiên bản client/server và thời gian chuyển đổi.
8. **Vận hành:** quota, rate limit, circuit breaker, retry policy, giám sát và cách xử lý sự cố.

Ví dụ, hai bên có thể thống nhất cùng schema có trường amount bằng số nguyên nhưng một bên hiểu là **200.000 đồng**, bên kia hiểu là **200.000 đơn vị nhỏ nhất của tiền tệ**. Kiểu dữ liệu và tên trường đều hợp lệ, nhưng ngữ nghĩa khác nhau dẫn đến sai lệch nghiêm trọng.

### 4.3. Xác định ranh giới sở hữu và trách nhiệm

Trong kiến trúc nhiều dịch vụ, không phải thành phần nào cũng có cùng người chịu trách nhiệm. Hãy ghi rõ:

- Ai sở hữu dữ liệu gốc (source of truth)?
- Thành phần nào có quyền tạo/cập nhật trạng thái?
- Bên gọi chịu trách nhiệm timeout/retry hay bên nhận?
- Ai phát hành schema và thông báo thay đổi hợp đồng?
- Khi dependency không phản hồi, ai quyết định fallback hoặc dừng luồng?
- Log, trace và mã tương quan được tạo ở đâu, chuyển qua ranh giới nào?

Ví dụ, dịch vụ đơn hàng có thể sở hữu trạng thái đơn, trong khi cổng thanh toán sở hữu trạng thái giao dịch ở phía nhà cung cấp. Không nên tự suy diễn rằng HTTP 200 đồng nghĩa đã thu tiền; cần dựa vào hợp đồng về phản hồi khởi tạo, webhook và bước đối soát.

## 5. Căn cứ kiểm thử cho các điểm tiếp xúc

Để tạo test case có expected đáng tin cậy, cần kết hợp nhiều căn cứ:

### 5.1. Căn cứ nghiệp vụ

Nêu mục đích và bất biến cần bảo vệ:

- Đơn chỉ được đánh dấu PAID khi giao dịch được xác nhận theo quy tắc.
- Không tạo hai giao dịch thu tiền cho cùng một thao tác nghiệp vụ.
- Không trừ tồn kho quá số lượng có thể bán.
- Người dùng chỉ xem được dữ liệu thuộc quyền của họ.
- Hóa đơn và đơn hàng phải nhất quán về mã đơn, số tiền, tiền tệ và trạng thái.

### 5.2. Căn cứ kỹ thuật

Gồm API spec, schema sự kiện, sơ đồ sequence, mô hình dữ liệu, cấu hình retry, deadline, quy tắc xác thực, tài liệu SDK và quyết định kiến trúc. Chúng giúp xác định chi tiết cách thành phần trao đổi.

### 5.3. Căn cứ chất lượng và vận hành

Gồm ngưỡng hiệu năng, SLO, chính sách bảo mật, quy trình phục hồi, runbook, log/metric/trace và các sự cố trước đây. Đây là nguồn quan trọng để chọn điều kiện lỗi và tiêu chí đo.

### 5.4. Giải quyết xung đột căn cứ

Giả sử:

- Yêu cầu nghiệp vụ nói đơn được xác nhận sau khi thanh toán thành công.
- API tài liệu cũ nói phản hồi PENDING cũng được xem là thành công.
- Mã hiện tại chuyển mọi phản hồi HTTP 2xx thành PAID.

Không thể chọn mã hiện tại làm chuẩn và tuyên bố test PASS. Cần xác định ý nghĩa chính xác của PENDING, phiên bản hợp đồng áp dụng, quy tắc xác nhận cuối và người có thẩm quyền quyết định. Trong lúc chưa rõ, ghi nhận **điểm mơ hồ của căn cứ** và tránh tự tạo expected có thể gây sai nghiệp vụ.

## 6. Những rủi ro đặc trưng tại ranh giới tích hợp

### 6.1. Lỗi giao tiếp và thời gian

- **Timeout:** bên gọi không nhận được phản hồi trước deadline. Không thể mặc định bên nhận chưa xử lý yêu cầu.
- **Latency tăng:** hệ thống vẫn phản hồi nhưng quá chậm, gây cạn thread, connection pool hoặc hàng đợi.
- **DNS/TLS/chứng thư:** tên miền không phân giải, chứng thư hết hạn hoặc hostname không khớp.
- **Mất kết nối giữa chừng:** kết nối bị đóng sau khi dữ liệu đã được gửi hoặc bên nhận đã xử lý.
- **Clock skew:** đồng hồ giữa các hệ thống lệch nhau, ảnh hưởng token, chữ ký, timestamp và xử lý sự kiện.

Test cần xác định deadline, thời điểm timeout, trạng thái giao dịch sau timeout và cách tra cứu kết quả. **Timeout không đồng nghĩa với thất bại nghiệp vụ**: có thể thao tác đã thành công ở phía kia nhưng phản hồi không về được.

### 6.2. Retry, trùng lặp và thứ tự

Retry giúp vượt qua lỗi tạm thời nhưng có thể tạo side effect lặp. Hãy kiểm tra:

- Retry có giới hạn số lần và thời gian backoff không?
- Chỉ retry lỗi tạm thời hay retry cả lỗi nghiệp vụ như “thẻ bị từ chối”?
- Cùng thao tác có giữ nguyên idempotency key không?
- Message có thể được giao nhiều lần? Consumer xử lý trùng an toàn không?
- Sự kiện đến sai thứ tự có làm trạng thái quay lùi không?
- Sau khi retry hết, có dead-letter queue, cảnh báo và cách xử lý thủ công không?

### 6.3. Dữ liệu và ngữ nghĩa

Kiểm tra trường bắt buộc, null/empty, encoding, độ chính xác số, đơn vị, múi giờ, định danh, enum lạ, dữ liệu quá dài, pagination và schema evolution. Cần phân biệt:

- **Validation:** dữ liệu có hợp lệ theo hợp đồng không?
- **Transformation/mapping:** dữ liệu được đổi tên, đổi đơn vị hoặc chuẩn hóa đúng không?
- **Persistence:** dữ liệu được lưu đúng và nhất quán không?
- **Presentation:** dữ liệu hiển thị có đúng ý nghĩa không?

Một API có thể trả 200 nhưng dữ liệu đã bị chuyển đổi sai. Vì vậy, chỉ kiểm tra mã HTTP là chưa đủ.

### 6.4. Bảo mật và quyền riêng tư

Ở mỗi điểm tiếp xúc, cần xét:

- Token/credential được truyền và lưu trữ an toàn, không ghi vào log.
- Quyền truy cập được kiểm tra ở phía có trách nhiệm, không chỉ dựa vào giao diện.
- Chữ ký webhook được xác minh; timestamp/nonce hoặc cơ chế tương đương hạn chế replay.
- Dữ liệu nhạy cảm được tối thiểu hóa, mã hóa và che khi log hoặc báo lỗi.
- Lỗi từ hệ thống bên ngoài không làm lộ stack trace, secret hay thông tin nội bộ cho người dùng.
- Test account, sandbox và dữ liệu giả lập không thể truy cập chéo dữ liệu người thật.

Không dùng dữ liệu cá nhân hoặc thông tin thanh toán thật tùy tiện để tái hiện lỗi. Cần theo đúng quyền truy cập, chính sách lưu giữ và quy trình ẩn danh của tổ chức.

### 6.5. Lỗi một phần và tính nhất quán

Trong hệ thống phân tán, một bước có thể thành công trong khi bước tiếp theo thất bại. Ví dụ cổng thanh toán đã thu tiền nhưng dịch vụ đơn hàng chưa ghi được trạng thái. Hệ thống phải có quy trình đối soát, retry an toàn hoặc bù trừ nghiệp vụ.

Một số tình huống cần kiểm tra:

- Ghi DB thành công nhưng phát event thất bại.
- Event đã được gửi nhưng consumer chưa cập nhật DB.
- Một dịch vụ đã xử lý, dịch vụ khác timeout.
- Callback tới trước hoặc sau thời điểm dự kiến.
- Dữ liệu cache cũ khác dữ liệu gốc.
- Rollback một bước nhưng không thể rollback tác động ở hệ thống ngoài.

Không nên giả định một transaction cơ sở dữ liệu có thể bao trùm mọi dịch vụ và nhà cung cấp bên ngoài. Hãy kiểm tra cơ chế nhất quán và phục hồi mà kiến trúc thực sự sử dụng.

## 7. Chọn chiến lược kiểm thử: phụ thuộc thật, sandbox hay test double?

Không có một phương pháp duy nhất phù hợp mọi tình huống. Lựa chọn phụ thuộc vào mục tiêu bằng chứng, mức rủi ro, khả năng tiếp cận và chi phí môi trường.

### 7.1. Kiểm thử thành phần với phụ thuộc giả lập

Ở cấp thành phần, có thể thay dependency bằng test double để kiểm soát đầu vào và phản hồi.

| Test double | Vai trò | Ví dụ |
|---|---|---|
| **Stub** | Trả dữ liệu/giá trị đã định trước | Cổng thanh toán giả lập trả APPROVED hoặc DECLINED. |
| **Mock** | Cho phép xác minh tương tác/kỳ vọng được thiết lập | Kiểm tra service gửi đúng amount, currency và idempotency key. |
| **Fake** | Cài đặt đơn giản nhưng có hành vi thực dụng | Kho lưu trữ trong bộ nhớ thay cho DB thật trong test thành phần. |
| **Spy** | Ghi nhận lời gọi để quan sát tương tác | Ghi lại số lần gửi event hoặc số lần gọi retry. |

Test double giúp test nhanh, ổn định và tạo được điều kiện khó tái hiện. Nhưng nó chỉ phản ánh điều người viết giả lập. Nếu stub luôn trả dữ liệu đúng schema, test không chứng minh nhà cung cấp thật cũng trả đúng schema; nếu mock khớp với giả định sai của code, test vẫn có thể PASS.

**Nguyên tắc:** dùng test double để kiểm tra logic của thành phần; dùng contract/integration test để xác minh cách hai phía thực sự tương thích.

### 7.2. Contract testing

Contract test kiểm tra một phía cung cấp và phía sử dụng có tuân thủ hợp đồng đã thống nhất hay không.

- **Consumer-driven contract:** consumer mô tả cách nó sử dụng provider; provider xác minh khả năng đáp ứng các tương tác đó.
- **Provider contract/schema validation:** provider xác minh phản hồi/sự kiện thực tế tuân thủ schema và quy tắc công bố.
- **Compatibility test:** kiểm tra phiên bản cũ/mới có thể phối hợp trong giai đoạn triển khai chuyển tiếp.

Contract test hữu ích cho API và event giữa các nhóm/dịch vụ triển khai độc lập. Nó không thay thế mọi kiểm thử end-to-end: hợp đồng đúng vẫn có thể bị cấu hình sai, dữ liệu thực không như dự kiến hoặc chuỗi nghiệp vụ nhiều bước thất bại.

### 7.3. Integration test với dependency thật hoặc sandbox

Khi cần xác minh giao tiếp thật, hãy dùng môi trường tích hợp được kiểm soát:

- Database thử nghiệm để kiểm tra transaction, constraint và migration.
- Broker thử nghiệm để kiểm tra publish/consume, ack, retry và dead-letter.
- Sandbox của cổng thanh toán để kiểm tra auth, request, callback và trạng thái giao dịch.
- Môi trường staging của đối tác nếu được phép, với test credential và dữ liệu giả.

Sandbox có thể khác production về dữ liệu, tải, độ trễ, quota và hành vi lỗi. Ghi rõ khác biệt và bổ sung biện pháp quan sát sau phát hành.

### 7.4. System/end-to-end test

Kiểm thử đầu-cuối xác minh hành trình xuyên qua nhiều ranh giới theo kịch bản nghiệp vụ. Ví dụ:

1. Người mua xác nhận đơn.
2. Hệ thống kiểm tra/giữ tồn kho.
3. Đơn hàng khởi tạo thanh toán sandbox.
4. Callback xác nhận giao dịch.
5. Đơn chuyển sang trạng thái phù hợp và phát event.
6. Dịch vụ thông báo nhận event và gửi email thử.
7. Lịch sử mua hiển thị trạng thái và số tiền chính xác.

E2E test có giá trị cao nhưng thường chậm, dễ phụ thuộc môi trường và khó khoanh vùng lỗi. Nên giữ số lượng kịch bản E2E trọng yếu, còn biến thể dữ liệu và logic chi tiết được kiểm tra ở cấp thấp hơn.

## 8. Lập bản đồ phụ thuộc và chọn điểm cần kiểm tra

Trước khi thiết kế test suite, hãy tạo **dependency map** (bản đồ phụ thuộc) cho luồng quan trọng.

~~~mermaid
flowchart LR
    UI["Web / Mobile UI"] --> API["Order API"]
    API --> ORD["Order Service"]
    ORD --> INV["Inventory Service"]
    ORD --> PROMO["Promotion Service"]
    ORD --> DB[("Order Database")]
    ORD --> PAY["Payment Adapter"]
    PAY --> EXT["External Payment Gateway"]
    EXT -. "Webhook / callback" .-> PAY
    PAY --> ORD
    ORD -. "OrderPaid event" .-> BUS[["Internal Event Broker"]]
    BUS --> NOTIFY["Notification Service"]
    NOTIFY --> EMAIL["External Email Provider"]
~~~

Sơ đồ là ví dụ minh họa. Khi lập bản đồ thực tế, cần bổ sung giao thức, hướng gọi, chủ sở hữu, dữ liệu trao đổi, timeout, cơ chế retry và môi trường kiểm thử.

### 8.1. Mẫu dependency inventory

| Thành phần/điểm tiếp xúc | Loại | Dữ liệu hoặc hợp đồng | Chủ sở hữu | Rủi ro chính | Cách kiểm thử |
|---|---|---|---|---|---|
| Order → Inventory | Nội bộ, API | SKU, quantity, reservation ID | Nhóm Order/Inventory | Giữ hàng trùng, tồn kho âm, timeout | Contract + integration + concurrent test |
| Order → Promotion | Nội bộ, API | subtotal, code, currency, discount | Nhóm Promotion | Sai ngưỡng, đơn vị, quy tắc kết hợp | Component + contract + boundary test |
| Order → Payment Adapter | Nội bộ, API | order ID, amount, currency, idempotency key | Nhóm Payment | Sai mapping, retry không an toàn | Component + integration |
| Payment Adapter → Gateway | Bên ngoài, API | auth, charge request, response code | Nhà cung cấp + nhóm tích hợp | Timeout, quota, thay đổi API | Contract + sandbox + fault simulation |
| Gateway → Webhook | Bên ngoài gọi vào | event ID, signature, transaction status | Nhóm tích hợp | Callback giả, trùng, sai thứ tự | Security + integration |
| Order → Event Broker | Nội bộ, async | OrderPaid schema/version | Nhóm nền tảng | Event mất/lặp, consumer chậm | Contract + integration |
| Notification → Email | Bên ngoài, API | recipient, template, locale | Nhà cung cấp + nhóm thông báo | Gửi trùng, giới hạn tốc độ, nội dung sai | Stub + sandbox + safe end-to-end |

### 8.2. Ưu tiên theo rủi ro

Một cách đánh giá đơn giản là chấm **khả năng xảy ra × tác động** theo thang đã thống nhất. Có thể thêm yếu tố như khả năng phát hiện, mức độ phụ thuộc vào bên ngoài, tần suất thay đổi và độ khó phục hồi. Đây là công cụ sắp xếp ưu tiên, không phải xác suất thống kê chính xác.

| Rủi ro tại điểm tiếp xúc | Tác động tiềm năng | Ưu tiên gợi ý |
|---|---|---|
| Gateway timeout sau khi đã thu tiền | Thu tiền lặp hoặc đơn sai trạng thái | Rất cao |
| API khuyến mãi hiểu sai đơn vị tiền | Tính sai tổng tiền | Cao |
| Event thông báo bị gửi trùng | Khách nhận nhiều email | Trung bình, tùy tác động |
| Icon phụ tải chậm | Trải nghiệm giao diện giảm nhẹ | Thấp hơn nếu không cản trở tác vụ |

Ưu tiên phải dựa trên bối cảnh thực tế, không suy ra chỉ từ tên hệ thống. Một điểm tiếp xúc nhỏ nhưng xử lý quyền truy cập hoặc tiền có thể có rủi ro cao hơn một tích hợp lớn chỉ phục vụ nội dung phụ.

## 9. Quy trình thiết kế test cho một điểm tiếp xúc

### Bước 1. Xác định ranh giới và câu hỏi cần trả lời

Ví dụ: “Order Service gọi Payment Adapter; khi gateway timeout, đơn có tránh thu tiền lặp và có thể xác định trạng thái cuối không?”

Xác định đầu gọi, đầu nhận, giao thức, người sở hữu, dữ liệu đi qua và nơi quan sát kết quả.

### Bước 2. Chọn căn cứ có thẩm quyền

Thu thập yêu cầu nghiệp vụ, API contract, tài liệu gateway, chính sách retry, sơ đồ trạng thái giao dịch và tiêu chí vận hành. Nếu thiếu quy tắc cho timeout sau khi charge, ghi rõ khoảng trống và yêu cầu chủ sở hữu quyết định.

### Bước 3. Xác định bất biến và trạng thái

Ví dụ:

- Một order không được có hai charge thành công cho cùng thao tác thanh toán.
- Cùng idempotency key phải được xử lý nhất quán theo hợp đồng.
- Order chỉ chuyển PAID khi có bằng chứng xác nhận phù hợp.
- Timeout không được tự động chuyển giao dịch sang trạng thái DECLINED nếu kết quả còn chưa rõ.

### Bước 4. Thiết kế dữ liệu và điều kiện

Chuẩn bị giao dịch hợp lệ, bị từ chối, timeout trước khi gateway nhận request, timeout sau khi gateway xử lý, callback trùng, chữ ký sai, token hết hạn và retry. Mỗi dữ liệu phải có trạng thái ban đầu và cách làm sạch sau test.

### Bước 5. Chọn cấp kiểm thử và môi trường

Kiểm tra logic adapter bằng stub/mock; hợp đồng bằng contract test; giao tiếp thực bằng sandbox; hành trình quan trọng bằng E2E. Tránh dùng production để cố tình tạo giao dịch lỗi hoặc gửi tải không được phép.

### Bước 6. Xác định expected và quan sát

Không chỉ assert HTTP status. Kiểm tra số charge, trạng thái order, transaction ID, event phát ra, log/trace có correlation ID, và dữ liệu đã lưu. Bảo đảm log không lộ token, số thẻ hay thông tin cá nhân.

### Bước 7. Ghi giới hạn và kết quả

Ghi phiên bản contract, môi trường, sandbox limitation, test data, kết quả thực tế, lỗi và phần chưa kiểm tra. Test PASS chỉ xác nhận phạm vi và điều kiện đã chạy.

## 10. Ví dụ thực hành: tích hợp đơn hàng và cổng thanh toán

### 10.1. Bối cảnh và hợp đồng giả định

Một ứng dụng thương mại điện tử có:

- **Order Service** sở hữu trạng thái đơn hàng.
- **Payment Adapter** chuyển đổi hợp đồng nội bộ sang hợp đồng nhà cung cấp.
- **Payment Gateway** là hệ thống bên ngoài xử lý giao dịch.
- **Webhook endpoint** nhận kết quả bất đồng bộ từ gateway.

Hợp đồng giả định:

1. Order gửi orderId, amountMinor, currency, idempotencyKey.
2. amountMinor là số nguyên theo đơn vị nhỏ nhất của tiền tệ đã khai báo; ví dụ 200.000 VND được biểu diễn theo quy tắc tiền tệ của hợp đồng, không tự đoán đơn vị.
3. Gateway có thể trả APPROVED, DECLINED hoặc PENDING.
4. Kết quả cuối có thể đến qua webhook đã ký.
5. Gửi lại cùng idempotency key phải không tạo charge mới theo cam kết của nhà cung cấp.
6. Order chỉ chuyển PAID khi kết quả được xác nhận hợp lệ.

Đây là hợp đồng giả định để học cách thiết kế kiểm thử; tích hợp thật phải theo tài liệu và phiên bản API chính thức của nhà cung cấp.

### 10.2. Bảng test case theo ranh giới

| ID | Điều kiện | Hành động | Kết quả mong đợi |
|---|---|---|---|
| PAY-01 | Request hợp lệ, gateway trả APPROVED | Gửi yêu cầu thanh toán | Một giao dịch được ghi nhận; order chuyển PAID theo hợp đồng |
| PAY-02 | Gateway trả DECLINED | Gửi yêu cầu hợp lệ | Order không chuyển PAID; thông báo phù hợp; không ghi nhận charge thành công |
| PAY-03 | Gateway trả PENDING | Gửi yêu cầu hợp lệ | Order ở trạng thái chờ xác nhận; không tự coi là PAID |
| PAY-04 | Timeout trước khi gateway xử lý | Mô phỏng kết nối thất bại sớm | Hệ thống xử lý retry/tra cứu theo chính sách; không tạo trạng thái sai |
| PAY-05 | Gateway đã charge nhưng phản hồi bị mất | Cố ý làm mất response trong sandbox | Retry an toàn; không có charge trùng; trạng thái được đối soát |
| PAY-06 | Webhook hợp lệ đến hai lần | Gửi cùng event ID lặp | Cập nhật idempotent; không phát sinh side effect lặp |
| PAY-07 | Webhook sai chữ ký | Gửi payload không xác thực | Bị từ chối; không đổi trạng thái order |
| PAY-08 | Webhook đến sai thứ tự | Gửi PENDING sau APPROVED hoặc event cũ | Trạng thái không bị quay lùi trái quy tắc |
| PAY-09 | Currency hoặc amount sai | Gửi dữ liệu lệch hợp đồng | Bị từ chối/đưa vào xử lý lỗi phù hợp; không charge sai số tiền |
| PAY-10 | Token hết hạn hoặc scope thiếu | Gọi gateway bằng credential không hợp lệ | Lỗi xác thực được xử lý an toàn; không lộ secret |

### 10.3. Ví dụ kiểm tra webhook lặp

Pseudocode minh họa:

~~~python
def handle_webhook(event):
    verify_signature(event)

    if event.id in processed_event_ids:
        return "ALREADY_PROCESSED"

    with transaction():
        record_event_id(event.id)
        update_payment_state(event.payment_id, event.status)
        update_order_if_allowed(event.order_id, event.status)

    return "ACCEPTED"
~~~

Đây chỉ là minh họa ý tưởng. Triển khai thật phải giải quyết tính nguyên tử của việc ghi event ID và cập nhật trạng thái, xử lý hai webhook đồng thời, xác minh chữ ký theo chuẩn nhà cung cấp, lưu trữ an toàn và quy tắc trạng thái hợp lệ. Nếu event ID được ghi riêng trước khi cập nhật trạng thái mà tiến trình bị dừng, hệ thống có thể đánh dấu đã xử lý nhưng chưa hoàn tất nghiệp vụ.

Test cần gửi cùng event ID nhiều lần, gửi đồng thời, làm gián đoạn giữa các bước lưu, rồi kiểm tra trạng thái cuối và khả năng phục hồi. Không chỉ kiểm tra phản hồi HTTP 200.

### 10.4. Bằng chứng cần thu thập

- Request/response đã loại bỏ token và thông tin nhạy cảm.
- Correlation ID, transaction ID, event ID và idempotency key thử nghiệm.
- Trạng thái order và payment trước/sau test.
- Số lượng giao dịch thực tế ở sandbox.
- Log/trace theo từng điểm tiếp xúc và thời gian phản hồi.
- Phiên bản API, adapter, schema và cấu hình timeout/retry.
- Kết quả kiểm tra webhook signature và sự kiện trùng.

Nếu sandbox không mô phỏng được timeout sau khi charge hoặc callback sai thứ tự, ghi rõ giới hạn và tạo test ở lớp phù hợp bằng test double/fault injection có kiểm soát. Không tuyên bố đã xác minh hành vi nhà cung cấp thật ở kịch bản chưa thể chạy.

## 11. Môi trường và dữ liệu cho kiểm thử tích hợp

### 11.1. Phân biệt các môi trường

| Môi trường | Mục đích | Lưu ý |
|---|---|---|
| Local/unit | Kiểm tra logic nhanh với test double | Không chứng minh cấu hình và giao tiếp thực. |
| Component/integration test | Kết nối các thành phần nội bộ và dependency thử nghiệm | Cần dữ liệu khởi tạo và dọn dẹp xác định. |
| Sandbox bên thứ ba | Kiểm tra giao thức và hành vi do nhà cung cấp mô phỏng | Có thể không giống tải, dữ liệu hoặc lỗi production. |
| Staging/pre-production | Kiểm tra cấu hình gần production và hành trình tích hợp | Quản lý credential, dữ liệu và truy cập chặt chẽ. |
| Production | Quan sát vận hành và kiểm tra an toàn đã được cho phép | Không chủ động tạo giao dịch nguy hiểm hoặc tải vượt giới hạn. |

### 11.2. Dữ liệu cần chuẩn bị

- Định danh duy nhất cho mỗi lần chạy để tránh test chồng lấn.
- Dữ liệu hợp lệ, dữ liệu biên, dữ liệu sai schema và dữ liệu có trạng thái cũ.
- Tài khoản/credential sandbox với quyền tối thiểu cần thiết.
- Kịch bản dữ liệu lặp, sai thứ tự và tranh chấp đồng thời.
- Cơ chế dọn dữ liệu hoặc đánh dấu dữ liệu thử, tránh làm bẩn báo cáo.
- Dữ liệu không chứa thông tin cá nhân thật nếu không thực sự cần thiết và được cho phép.

### 11.3. Tính tái lập

Một test tích hợp đáng tin cậy phải mô tả được:

- Phiên bản ứng dụng và dependency.
- Cấu hình endpoint, timeout, retry và feature flag.
- Schema/API version.
- Dữ liệu khởi tạo và trạng thái bên ngoài.
- Cách kích hoạt phản hồi giả lập hoặc fault.
- Bằng chứng quan sát và bước cleanup.

Nếu kết quả phụ thuộc vào trạng thái còn sót lại từ lần chạy trước, test dễ flaky và khó dùng làm bằng chứng phát hành. Cần cô lập dữ liệu, reset trạng thái theo cách an toàn hoặc dùng namespace riêng.

## 12. Checklist thiết kế kiểm thử cho một điểm tiếp xúc

Trước khi hoàn tất kế hoạch, hãy tự hỏi:

- [ ] Đã xác định rõ đối tượng kiểm thử, ranh giới và chủ sở hữu hai phía chưa?
- [ ] Đã có căn cứ nghiệp vụ và hợp đồng đúng phiên bản chưa?
- [ ] Đã làm rõ kiểu dữ liệu, đơn vị, nullability, enum, encoding và quy tắc thời gian chưa?
- [ ] Đã kiểm tra xác thực, phân quyền, chữ ký và dữ liệu nhạy cảm chưa?
- [ ] Đã xem xét timeout, retry, idempotency, trùng lặp và sai thứ tự chưa?
- [ ] Đã kiểm tra lỗi một phần, phục hồi, đối soát và trạng thái cuối chưa?
- [ ] Đã chọn rõ test double, contract test, sandbox hay E2E theo mục tiêu chưa?
- [ ] Đã chuẩn bị dữ liệu/môi trường cô lập và cách dọn dẹp chưa?
- [ ] Đã xác định expected, oracle, log/metric/trace và bằng chứng cần lưu chưa?
- [ ] Đã ghi giới hạn của sandbox và phần rủi ro chưa kiểm tra chưa?

Checklist giúp tránh bỏ sót câu hỏi quan trọng; nó không thay thế phân tích rủi ro của từng sản phẩm.

## 13. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Test từng service PASS thì tích hợp chắc chắn PASS.” | Hành vi kết hợp, hợp đồng, thứ tự, timeout và dữ liệu qua ranh giới vẫn có thể sai. |
| “HTTP 200 nghĩa là nghiệp vụ thành công.” | Phải diễn giải body, trạng thái nghiệp vụ và bằng chứng lưu trữ theo hợp đồng. |
| “Mock provider là đủ để kiểm tra tích hợp.” | Mock xác minh logic consumer trong điều kiện giả lập; contract/sandbox mới bổ sung bằng chứng tương thích thực. |
| “Hệ thống bên ngoài có SLA nên không cần test lỗi.” | SLA không loại bỏ timeout, quota, lỗi xác thực, thay đổi schema hoặc sự cố ngoài kế hoạch. |
| “Retry càng nhiều thì độ tin cậy càng cao.” | Retry thiếu giới hạn hoặc idempotency có thể tạo tải và side effect trùng lặp. |
| “Chỉ cần kiểm tra JSON đúng schema.” | Ngữ nghĩa, đơn vị, trạng thái, quyền, thời gian và quy tắc vận hành cũng là phần của hợp đồng. |
| “Sandbox giống hệt production.” | Sandbox thường khác dữ liệu, tải, quota, latency và một số luồng lỗi; cần ghi rõ giới hạn. |
| “E2E test càng nhiều càng tốt.” | E2E có chi phí và khó khoanh vùng; cần kết hợp test thành phần, contract và integration theo rủi ro. |

## 14. Bài tập vận dụng

### Bài tập 1 — Lập bản đồ điểm tiếp xúc

**Tình huống:** Ứng dụng giao đồ ăn gồm Mobile App, Order Service, Restaurant Service, Delivery Service và nhà cung cấp bản đồ bên ngoài. Khi khách đặt món, hệ thống xác nhận nhà hàng nhận đơn, tìm tài xế và hiển thị ETA.

Hãy:

1. Nêu ít nhất năm điểm tiếp xúc và phân loại nội bộ/bên ngoài, đồng bộ/bất đồng bộ.
2. Chọn căn cứ kiểm thử cho từng điểm.
3. Nêu một rủi ro và một trường hợp kiểm thử có expected cho ít nhất ba điểm tiếp xúc.

**Gợi ý đáp án:**

- Mobile App → Order API: nội bộ, đồng bộ; căn cứ là API contract và tiêu chí chấp nhận; test token hết hạn, payload thiếu món, phản hồi tạo đơn.
- Order → Restaurant Service: nội bộ, có thể qua API/event; test nhà hàng từ chối hoặc phản hồi chậm, order không chuyển sang trạng thái đã nhận trái thực tế.
- Order → Delivery Service: nội bộ, thường bất đồng bộ; test không tìm được tài xế, yêu cầu tạo chuyến trùng, event gửi lại.
- Delivery Service → Map Provider: bên ngoài, đồng bộ; test quota, timeout, tọa độ sai, API version và fallback.
- Delivery → Mobile App: event/API nội bộ; test ETA cập nhật, event cũ không ghi đè trạng thái mới.

### Bài tập 2 — Chọn test double hay sandbox

**Tình huống:** Dịch vụ gửi SMS cần kiểm tra logic tạo nội dung, xử lý lỗi nhà cung cấp, chữ ký callback và quota.

Hãy chọn phương pháp phù hợp cho từng mục tiêu và giải thích giới hạn bằng chứng.

**Gợi ý đáp án:**

- Logic nội dung, template và quy tắc chọn người nhận: unit/component test với stub/fake.
- Khi provider trả rate limit hoặc timeout: mock/stub để tạo tình huống lặp lại; kiểm tra retry/backoff và không gửi trùng ngoài ý muốn.
- Cấu trúc request, auth và mapping phản hồi: contract test.
- Xác minh credential sandbox, giao thức thực và callback: integration test với sandbox.
- Hạn chế: sandbox không chứng minh được tốc độ gửi, khả năng phân phối tới mọi nhà mạng hoặc hành vi production ở tải lớn; cần ghi rõ và theo dõi vận hành theo chính sách được duyệt.

### Bài tập 3 — Phân tích timeout và kết quả không rõ

**Tình huống:** Order Service gọi Inventory Service để giữ hàng. Yêu cầu timeout sau 2 giây. Inventory Service có thể đã tạo reservation nhưng phản hồi bị mất. Order Service gửi lại yêu cầu và có nguy cơ giữ hàng hai lần.

Hãy xác định:

1. Điều gì cần làm rõ trong hợp đồng?
2. Các test case quan trọng để kiểm tra retry an toàn?
3. Bằng chứng nào cho biết chỉ có một reservation?

**Gợi ý đáp án:**

- Hợp đồng cần quy định reservation key/idempotency, TTL, cách tra cứu trạng thái, mã lỗi, retry policy và trách nhiệm giải phóng reservation.
- Test: timeout trước khi Inventory xử lý; timeout sau khi reservation được tạo; retry cùng key; retry với key khác; hai yêu cầu đồng thời; giải phóng reservation khi thanh toán thất bại.
- Bằng chứng: reservation ID, số bản ghi theo order/key, trạng thái kho, log/trace có correlation ID và kết quả đối soát. Chỉ nhìn HTTP response là chưa đủ.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Một API là đối tượng kiểm thử hay căn cứ kiểm thử?  
**Đáp án:** API có thể là đối tượng kiểm thử; hợp đồng API và yêu cầu nghiệp vụ là căn cứ để xác định hành vi mong đợi.

**Câu 2.** Vì sao một test double luôn trả APPROVED không đủ chứng minh tích hợp cổng thanh toán hoạt động đúng?  
**Đáp án:** Nó chỉ mô phỏng phản hồi đã định trước; chưa xác minh auth, schema, mapping, trạng thái thực, webhook, timeout hay khác biệt của provider.

**Câu 3.** Gateway timeout có nghĩa là giao dịch chắc chắn thất bại không?  
**Đáp án:** Không. Gateway có thể đã xử lý giao dịch nhưng phản hồi bị mất; cần tra cứu/đối soát và xử lý retry an toàn theo hợp đồng.

**Câu 4.** Một consumer nhận cùng event hai lần thì điều gì cần được kiểm tra?  
**Đáp án:** Khả năng xử lý idempotent, event ID, side effect, trạng thái lưu trữ và phản hồi/ack; message lặp không được gây tác động nghiệp vụ lặp ngoài ý muốn.

**Câu 5.** Căn cứ API và yêu cầu nghiệp vụ mâu thuẫn, người kiểm thử nên chọn mã nguồn hiện tại làm expected không?  
**Đáp án:** Không. Cần ghi nhận xung đột, xác định phiên bản và chủ sở hữu có thẩm quyền làm rõ trước khi kết luận.

## Ghi nhớ

Một ứng dụng là mạng lưới các thành phần và phụ thuộc. **Đối tượng kiểm thử** cho biết ta đánh giá cái gì; **căn cứ kiểm thử** cho biết điều gì được xem là đúng; **điểm tiếp xúc** là nơi hợp đồng giữa các thành phần được thực thi.

Khi thiết kế kiểm thử, hãy lập bản đồ phụ thuộc nội bộ và bên ngoài, hiểu cấu trúc lẫn ngữ nghĩa của hợp đồng, xét timeout/retry/trùng lặp/sai thứ tự/lỗi một phần, chọn test double hay môi trường thật theo mục tiêu và thu thập bằng chứng ở cả hai phía của ranh giới. Kiểm thử tích hợp có chất lượng giúp phát hiện sớm sự không tương thích và cung cấp cơ sở đáng tin cậy để đánh giá rủi ro của toàn hệ thống.
