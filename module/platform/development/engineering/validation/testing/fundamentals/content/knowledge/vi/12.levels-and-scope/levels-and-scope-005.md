# Kiểm thử tích hợp hệ thống và các hệ thống bên ngoài

## 1. Vì sao một hệ thống chạy tốt riêng lẻ vẫn có thể thất bại khi tích hợp?

Một ứng dụng đặt phòng họp có thể vượt qua toàn bộ unit test của Booking Service. Hàm kiểm tra thời gian trả kết quả đúng, API tạo booking chạy tốt với dữ liệu nội bộ và cơ sở dữ liệu lưu bản ghi chính xác. Tuy nhiên, khi người dùng đặt phòng, hệ thống còn phải xác thực danh tính, kiểm tra quyền, lấy thông tin phòng, đồng bộ lịch với hệ thống lịch doanh nghiệp và gửi thông báo. Chỉ cần một hợp đồng giữa hai hệ thống bị hiểu khác nhau, toàn bộ hành trình có thể thất bại.

Ví dụ, Booking Service lưu lịch thành công nhưng Calendar Provider từ chối sự kiện vì múi giờ không đúng. Hoặc hệ thống thông báo nhận cùng một event hai lần và gửi hai email xác nhận. Các thành phần riêng lẻ có thể hoạt động đúng theo cách chúng được kiểm tra, trong khi **sự tương tác giữa chúng** vẫn có lỗi.

**Kiểm thử tích hợp hệ thống và các hệ thống bên ngoài** tập trung đánh giá các giao diện, luồng dữ liệu, giao thức, hợp đồng và hành vi phối hợp giữa hệ thống đang kiểm thử với những hệ thống khác. Mục tiêu là phát hiện sai khác tại ranh giới tích hợp: nơi dữ liệu được trao đổi, quyền được xác minh, trạng thái được đồng bộ và lỗi từ một bên ảnh hưởng đến bên còn lại.

Trong chương **Cấp độ và phạm vi** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp bạn hiểu cách xác định phạm vi tích hợp, thiết kế test case cho tương tác đồng bộ và bất đồng bộ, chuẩn bị môi trường phụ thuộc, sử dụng sandbox hoặc test double đúng cách, xử lý lỗi và đánh giá rủi ro còn lại.

Sau bài học, bạn có thể:

1. Phân biệt kiểm thử tích hợp thành phần, kiểm thử tích hợp hệ thống, kiểm thử hệ thống và kiểm thử đầu-cuối.
2. Xác định ranh giới giữa hệ thống đang kiểm thử và hệ thống bên ngoài, bao gồm API, message broker, webhook, file exchange và cơ chế xác thực.
3. Đọc hợp đồng tích hợp và chuyển yêu cầu thành test condition, test case và oracle có thể quan sát.
4. Kiểm tra cả luồng thành công lẫn timeout, lỗi xác thực, giới hạn tốc độ, dữ liệu sai, retry, duplicate và lỗi một phần.
5. Lựa chọn hệ thống thật, sandbox, stub, mock, fake hoặc service virtualization phù hợp với mục tiêu và giới hạn.
6. Chuẩn bị dữ liệu, môi trường, quyền truy cập và khả năng quan sát để test có thể tái hiện.
7. Báo cáo kết quả tích hợp theo bằng chứng và rủi ro, không suy rộng từ một lần chạy thành công.

**Tình huống xuyên suốt (giả định học tập):** dịch vụ đặt phòng họp nội bộ tích hợp với Identity Provider, Room Directory, Calendar Provider, Notification Service và một hệ thống báo cáo. Tên dịch vụ, API, status code và dữ liệu trong bài chỉ là ví dụ minh họa.

## 2. Phân biệt các cấp độ kiểm thử liên quan đến tích hợp

### 2.1. Component integration testing

**Kiểm thử tích hợp thành phần** đánh giá tương tác giữa các module hoặc thành phần bên trong cùng một hệ thống. Ví dụ:

- Booking API gọi Booking Service.
- Booking Service ghi dữ liệu qua repository xuống database.
- Booking Service phát event vào message broker.
- Worker nhận event và cập nhật trạng thái thông báo.

Ở cấp độ này, nhóm thường kiểm soát được code, cấu hình và môi trường của các thành phần. Test có thể chạy trên database hoặc broker thật trong môi trường kiểm thử, hoặc thay một số phụ thuộc bằng test double khi mục tiêu chỉ tập trung vào một ranh giới cụ thể.

### 2.2. System integration testing

**Kiểm thử tích hợp hệ thống (System Integration Testing — SIT)** đánh giá sự phối hợp giữa hệ thống đang kiểm thử và một hoặc nhiều hệ thống khác. Những hệ thống đó có thể do cùng tổ chức phát triển hoặc do nhà cung cấp bên ngoài vận hành.

Ví dụ:

- Booking System xác thực người dùng qua Identity Provider.
- Booking System lấy thông tin phòng từ Room Directory.
- Booking System tạo sự kiện trong Calendar Provider.
- Booking System gửi thông báo qua dịch vụ email bên ngoài.
- Booking System chuyển dữ liệu đặt phòng sang hệ thống báo cáo.

SIT tập trung vào **tương tác qua ranh giới hệ thống**: hợp đồng, định dạng, xác thực, giao thức, dữ liệu, trạng thái, lỗi và khả năng phối hợp.

### 2.3. System testing

**Kiểm thử hệ thống** đánh giá hành vi của hệ thống hoàn chỉnh so với yêu cầu chức năng và phi chức năng. Hệ thống có thể được kiểm tra với một số phụ thuộc thật hoặc được mô phỏng, tùy mục tiêu và phạm vi.

Ví dụ: người dùng đăng nhập, tìm phòng, đặt lịch, xem xác nhận và hủy lịch qua giao diện. Mục tiêu là xác minh luồng và thuộc tính của sản phẩm như một hệ thống hoàn chỉnh.

### 2.4. End-to-end testing

**Kiểm thử đầu-cuối (end-to-end)** thực hiện một hành trình gần với cách người dùng hoặc hệ thống khách hàng sử dụng sản phẩm, thường đi qua nhiều thành phần và ranh giới tích hợp.

Ví dụ: nhân viên đăng nhập bằng tài khoản doanh nghiệp, chọn phòng, xác nhận lịch, nhận thông báo và nhìn thấy sự kiện trên lịch cá nhân.

E2E có thể cung cấp bằng chứng giá trị về hành trình thực tế, nhưng thường tốn thời gian, phụ thuộc nhiều môi trường và khó khoanh vùng nguyên nhân hơn. Một E2E test thành công không tự chứng minh mọi hợp đồng, mọi lỗi tích hợp hoặc mọi tổ hợp dữ liệu đều đúng.

### 2.5. Bảng phân biệt

| Hoạt động | Phạm vi chính | Ví dụ |
| --- | --- | --- |
| Unit/component test | Một đơn vị logic | Hàm kiểm tra khoảng thời gian chồng lấn |
| Component integration test | Tương tác giữa module trong cùng hệ thống | Booking Service ghi DB và phát event |
| System integration test | Tương tác giữa hệ thống với hệ thống khác | Booking System tạo sự kiện trên Calendar Provider |
| System test | Hệ thống hoàn chỉnh theo yêu cầu | Luồng đặt phòng trên web và API |
| End-to-end test | Hành trình xuyên nhiều thành phần theo góc nhìn người dùng | Đăng nhập, đặt phòng, đồng bộ lịch và nhận thông báo |
| Acceptance/validation | Sự phù hợp với nhu cầu và bối cảnh sử dụng | Nhân viên hoàn thành việc tổ chức cuộc họp |

Các thuật ngữ và ranh giới có thể được tổ chức định nghĩa khác nhau. Trong kế hoạch kiểm thử, cần mô tả **hệ thống nào, thành phần nào, giao diện nào và mục tiêu nào** thay vì chỉ ghi chữ SIT hoặc E2E.

## 3. Xác định ranh giới hệ thống và bản đồ tích hợp

### 3.1. Bắt đầu bằng sơ đồ hệ thống

Trước khi viết test case, hãy xác định:

- Hệ thống đang kiểm thử (System Under Test — SUT) là gì?
- Hệ thống nào cung cấp dữ liệu hoặc chức năng cho SUT?
- Hệ thống nào tiêu thụ dữ liệu do SUT phát ra?
- Giao tiếp qua giao thức nào: HTTP, message queue, webhook, file, database view hay giao thức khác?
- Ai sở hữu từng hệ thống và hợp đồng?
- Có thành phần trung gian như API gateway, proxy, broker hoặc integration platform không?

Sơ đồ khái niệm cho ví dụ đặt phòng:

~~~mermaid
flowchart LR
    U["Nhân viên"] --> WEB["Booking Web"]
    WEB --> API["Booking API / SUT"]
    API --> IDP["Identity Provider"]
    API --> DIR["Room Directory"]
    API --> DB[("Booking Database")]
    API --> CAL["Calendar Provider"]
    API --> MQ["Message Broker"]
    MQ --> NOTI["Notification Service"]
    MQ --> REP["Reporting System"]
~~~

Sơ đồ chỉ mô tả các ranh giới minh họa. Kiến trúc thực tế có thể khác: Identity Provider có thể được gọi qua gateway, Calendar Provider có thể nhận webhook ngược, hoặc Notification Service có thể do cùng tổ chức vận hành.

### 3.2. Phân loại hướng tương tác

| Hướng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Inbound** | Dữ liệu/yêu cầu đi vào SUT từ hệ thống khác | Identity Provider gửi token hoặc webhook |
| **Outbound** | SUT gửi dữ liệu/yêu cầu ra hệ thống khác | Booking Service gọi Calendar API |
| **Synchronous** | Bên gọi chờ phản hồi trong cùng luồng request | REST API kiểm tra phòng |
| **Asynchronous** | Bên gửi không chờ xử lý hoàn tất trong cùng request | Phát event BookingConfirmed vào queue |
| **Bidirectional** | Hai bên trao đổi dữ liệu hoặc sự kiện theo cả hai chiều | Đồng bộ lịch và nhận callback khi lịch bị đổi |

Phân loại giúp dự đoán kiểu lỗi. Với luồng đồng bộ, timeout và response contract thường quan trọng. Với luồng bất đồng bộ, cần chú ý delivery, retry, duplicate, thứ tự, eventual consistency và dead-letter queue.

### 3.3. Lập inventory các giao diện tích hợp

Một bảng interface inventory nên có:

| Trường | Nội dung |
| --- | --- |
| Interface ID | Mã duy nhất của ranh giới tích hợp |
| SUT / external system | Hai bên trao đổi |
| Direction | Inbound, outbound hoặc hai chiều |
| Protocol | HTTP/REST, messaging, webhook, file, v.v. |
| Contract/version | OpenAPI, schema, event definition, file format |
| Authentication | OAuth, mTLS, API key, service account hoặc cơ chế được phê duyệt |
| Data classification | Loại dữ liệu và mức nhạy cảm |
| Owner | Nhóm sở hữu hai đầu và đầu mối phối hợp |
| Environment | Dev, integration, staging, sandbox |
| Criticality | Mức quan trọng đối với luồng nghiệp vụ |
| Observability | Request ID, trace ID, log, metric hoặc message ID |

Inventory giúp tránh bỏ sót một hệ thống phụ thuộc chỉ vì nó không xuất hiện trên giao diện người dùng.

## 4. Test basis: hợp đồng và kỳ vọng ở ranh giới tích hợp

### 4.1. Những nguồn căn cứ cần thu thập

Căn cứ kiểm thử tích hợp thường bao gồm:

- Yêu cầu nghiệp vụ và acceptance criteria.
- API contract, OpenAPI/AsyncAPI hoặc schema message.
- Data mapping và quy tắc chuyển đổi.
- Sequence diagram, architecture diagram và state model.
- Chính sách xác thực, phân quyền và quản lý credential.
- SLA/SLO hoặc cam kết dịch vụ đã được thống nhất.
- Tài liệu nhà cung cấp, sandbox guide và giới hạn API.
- Quy tắc retry, idempotency, timeout và xử lý lỗi.
- Tài liệu vận hành, logging, monitoring và recovery.

Phải xác định phiên bản và thẩm quyền của từng nguồn. Ví dụ tài liệu sandbox có thể cũ hơn contract hiện hành; không nên dùng một ví dụ response cũ làm oracle nếu contract mới đã được phê duyệt.

### 4.2. Contract mô tả hình dạng và hành vi

Một API contract có thể quy định:

- HTTP method, endpoint, header, query và path parameter.
- Request/response schema, kiểu dữ liệu, trường bắt buộc và enum.
- Status code và mã lỗi nghiệp vụ.
- Authentication, authorization và scope.
- Timeout, rate limit, pagination, retry và idempotency.
- Versioning và chính sách tương thích.
- Điều kiện callback/webhook và xác minh chữ ký.

Ví dụ hợp đồng giả định cho Calendar Provider:

~~~json
{
  "method": "POST",
  "path": "/v2/events",
  "headers": {
    "Authorization": "Bearer <access-token>",
    "Idempotency-Key": "<unique-key>"
  },
  "body": {
    "externalReference": "BOOKING-123",
    "calendarId": "ROOM-A",
    "startAt": "2027-04-12T09:00:00+07:00",
    "endAt": "2027-04-12T10:00:00+07:00",
    "title": "Team meeting"
  }
}
~~~

Đây là dữ liệu giả lập. Trong test thật, không đưa token thật vào tài liệu, log hoặc source control.

### 4.3. Schema hợp lệ chưa chắc nghiệp vụ hợp lệ

Một payload có thể đúng JSON schema nhưng sai quy tắc:

- startAt sau endAt.
- calendarId không thuộc tổ chức.
- externalReference đã được dùng cho một booking khác.
- Người dùng không có quyền ghi vào calendar.
- Múi giờ/offset bị chuyển đổi sai.
- Event được tạo nhưng thời gian hoặc người tham dự không đúng.

Vì vậy cần kiểm tra **cả contract kỹ thuật lẫn ý nghĩa nghiệp vụ và side effect**. Chỉ nhận HTTP 200 hoặc 201 chưa chứng minh dữ liệu ở hai hệ thống đã đồng bộ đúng.

### 4.4. Consumer/provider contract

- **Consumer:** hệ thống gọi hoặc tiêu thụ API/event.
- **Provider:** hệ thống cung cấp API/event.
- **Consumer contract:** những tương tác và phần dữ liệu mà consumer thực sự phụ thuộc.
- **Provider verification:** kiểm tra provider có đáp ứng các contract đã công bố hay không.

Consumer-driven contract testing có thể giúp hai nhóm phát hiện sớm thay đổi gây phá vỡ tương thích. Tuy nhiên, contract test thường tập trung vào giao diện và các tương tác được mô tả; nó không thay thế system integration test trên môi trường tích hợp, cũng không tự kiểm tra mọi tình huống vận hành.

## 5. Kiểm thử luồng đồng bộ (synchronous integration)

### 5.1. Luồng request-response

Ví dụ Booking API kiểm tra phòng qua Room Directory:

1. Client gửi yêu cầu đặt phòng.
2. Booking API xác thực token.
3. Booking Service gọi Room Directory để kiểm tra phòng và sức chứa.
4. Room Directory trả dữ liệu phòng.
5. Booking Service kiểm tra quy tắc và ghi booking.
6. API trả kết quả cho client.

Các điểm kiểm tra:

- Request có đúng endpoint, method, header và schema không?
- Token có đúng issuer, audience, scope và thời hạn không?
- Timeout có được cấu hình theo mục tiêu không?
- Response có được parse đúng kiểu và version không?
- Status code và mã lỗi có được ánh xạ đúng không?
- Nếu external service chậm hoặc lỗi, SUT có phản hồi an toàn không?
- Có ghi dữ liệu một phần trước khi thất bại không?

### 5.2. Ma trận tình huống request-response

| Tình huống | Cách kích hoạt | Kỳ vọng cần xác minh |
| --- | --- | --- |
| Response thành công | External API trả payload hợp lệ | SUT xử lý đúng dữ liệu và hoàn tất luồng |
| Request thiếu trường | Bỏ trường bắt buộc | SUT/provider từ chối theo contract, không tạo side effect sai |
| Kiểu dữ liệu sai | Gửi timestamp hoặc enum sai kiểu | Lỗi được xử lý rõ, không crash hoặc lưu dữ liệu méo |
| Credential hết hạn | Dùng token test hết hạn | Hành vi refresh hoặc từ chối theo contract |
| Không đủ quyền | Token hợp lệ nhưng thiếu scope | Từ chối đúng, không rò rỉ dữ liệu |
| Rate limit | Sandbox trả 429 | Backoff/retry theo chính sách, không retry vô hạn |
| Timeout | Mô phỏng provider không phản hồi | SUT timeout trong giới hạn, trạng thái không mơ hồ |
| Server error | Provider trả 5xx | Error mapping, retry có giới hạn và log phù hợp |
| Response không đúng schema | Thiếu trường hoặc sai enum | SUT xử lý an toàn và ghi lỗi có thể chẩn đoán |
| Response rất lớn | Payload gần/vượt giới hạn | Xử lý giới hạn, tránh lỗi tài nguyên hoặc cắt dữ liệu âm thầm |

Mỗi tình huống cần oracle cụ thể. Ví dụ timeout không nhất thiết phải trả cùng status code ở mọi hệ thống; contract của SUT phải xác định cách biểu diễn lỗi ra client và trạng thái nghiệp vụ sau đó.

### 5.3. Kiểm tra dữ liệu ở cả hai phía

Với luồng tạo calendar event, cần so sánh:

- Booking ID nội bộ và externalReference.
- Room/calendar ID.
- Start/end time và timezone.
- Title, organizer, attendee nếu có.
- Trạng thái đồng bộ và provider event ID.
- Các trường được phép đồng bộ hoặc phải loại trừ.

Kiểm tra **round-trip** hữu ích khi dữ liệu được gửi rồi đọc lại từ provider. Tuy nhiên, provider có thể chuẩn hóa hoặc biến đổi một số trường hợp lệ. Expected phải dựa trên contract và quy tắc mapping, không yêu cầu mọi byte của response giống payload gửi đi.

## 6. Kiểm thử tích hợp bất đồng bộ (asynchronous integration)

### 6.1. Vì sao event và queue cần cách kiểm tra khác?

Trong luồng bất đồng bộ, SUT có thể trả response trước khi hệ thống tiêu thụ event hoàn tất. Ví dụ:

1. Booking Service commit booking.
2. Service phát event BookingConfirmed.
3. Message Broker lưu event.
4. Notification Worker nhận event.
5. Worker gửi email hoặc thông báo.
6. Worker ghi trạng thái xử lý.

Response của API chỉ chứng minh bước được contract xác định đã hoàn thành. Nó không tự chứng minh email đã gửi hoặc event đã được xử lý.

### 6.2. Những đặc tính cần kiểm tra

| Đặc tính | Câu hỏi kiểm thử |
| --- | --- |
| **Delivery semantics** | Message có thể được gửi một lần, ít nhất một lần hay theo bảo đảm khác? |
| **Duplicate delivery** | Consumer xử lý cùng event nhiều lần có tạo side effect lặp không? |
| **Ordering** | Event cập nhật có thể đến trước event tạo không? |
| **Retry** | Lỗi tạm thời được thử lại bao nhiêu lần và theo khoảng thời gian nào? |
| **Dead-letter queue** | Message không xử lý được được giữ ở đâu và ai theo dõi? |
| **Idempotency** | Xử lý lặp có tạo kết quả tương đương một lần không? |
| **Eventual consistency** | Sau bao lâu trạng thái ở các hệ thống phải hội tụ? |
| **Poison message** | Payload sai có làm worker bị kẹt hoặc chặn các message khác không? |
| **Backpressure** | Queue backlog tăng thì hệ thống phản ứng thế nào? |

Không giả định mọi message broker hoặc provider có cùng delivery guarantee. Hãy lấy căn cứ từ nền tảng và contract đang sử dụng.

### 6.3. Ví dụ kiểm tra duplicate event

Giả sử Notification Worker nhận event có ID EVT-900 hai lần do broker redelivery.

Expected theo thiết kế giả định:

- Notification Service ghi nhận event ID đã xử lý.
- Một booking chỉ tạo tối đa một thông báo xác nhận cho cùng loại event.
- Lần nhận lặp không tạo thêm side effect.
- Log có thể cho biết message được redeliver và bị bỏ qua do idempotency.

Một test chỉ xác nhận worker không crash là chưa đủ. Cần kiểm tra số thông báo thực tế hoặc trạng thái gửi tại test sink, cùng event ID và booking ID.

### 6.4. Ví dụ kiểm tra thứ tự event

Giả sử hai event đến theo thứ tự:

1. BookingCancelled.
2. BookingConfirmed cũ bị trễ.

Nếu consumer chỉ xử lý theo thứ tự đến, trạng thái có thể bị quay ngược về Confirmed. Thiết kế có thể cần version/sequence number, event timestamp hoặc kiểm tra trạng thái hiện tại.

Test cần xác định oracle:

- Event version nào mới hơn?
- Event cũ có bị bỏ qua không?
- Trạng thái cuối nào được chấp nhận?
- Nếu hai event cùng version hoặc timestamp, quy tắc phân giải là gì?

Không nên chỉ kiểm tra mỗi event được nhận; phải kiểm tra **trạng thái cuối sau toàn bộ chuỗi**.

### 6.5. Kiểm tra eventual consistency

Với luồng bất đồng bộ, trạng thái có thể chưa đồng bộ ngay. Cần quy định:

- Trạng thái ban đầu sau response.
- Điều kiện xác định event đã được xử lý.
- Thời hạn chờ tối đa theo mục tiêu.
- Cách polling hoặc nhận callback.
- Trạng thái cuối kỳ vọng.
- Cách phân biệt “chưa hoàn tất” với “thất bại vĩnh viễn”.

Ví dụ giả định: sau khi booking Confirmed, sự kiện phải xuất hiện trên Calendar Provider trong vòng 60 giây ở môi trường tích hợp. Con số này cần được chủ sở hữu sản phẩm và hệ thống thống nhất; không phải chuẩn mặc định.

## 7. Xử lý lỗi, retry và tính nhất quán giữa các hệ thống

### 7.1. Timeout không cho biết giao dịch chắc chắn thất bại

Một tình huống quan trọng:

- SUT gửi POST tạo event.
- Provider nhận và tạo event.
- Response bị mất trên mạng.
- SUT nhận timeout và không biết provider đã tạo event hay chưa.

Nếu SUT gửi lại một request mới mà không có idempotency, provider có thể tạo hai event. Đây là **kết quả không chắc chắn (ambiguous outcome)**, không đơn giản là “request thất bại”.

Test nên kiểm tra:

- Có dùng idempotency key hoặc external reference ổn định không?
- Retry có giữ nguyên key/payload theo contract không?
- SUT có truy vấn lại trạng thái trước khi tạo mới không?
- Có thể đối soát event bị tạo nhưng response bị mất không?
- Trạng thái nội bộ thể hiện Pending, Confirmed hay SyncFailed thế nào?

### 7.2. Ma trận lỗi tích hợp

| Loại lỗi | Ví dụ | Hành vi cần kiểm tra |
| --- | --- | --- |
| Network | DNS fail, connection reset | Timeout, retry có giới hạn, log |
| Authentication | Token expired/invalid | Refresh hoặc từ chối theo chính sách |
| Authorization | Thiếu scope | Không thực hiện side effect, trả lỗi đúng |
| Rate limit | HTTP 429 | Backoff, tôn trọng Retry-After nếu contract quy định |
| Provider unavailable | HTTP 5xx hoặc outage | Circuit breaker/fallback nếu thiết kế có |
| Invalid payload | Schema mismatch | Không lưu dữ liệu không hợp lệ, có lỗi chẩn đoán |
| Duplicate request/event | Retry hoặc redelivery | Idempotency, không nhân đôi side effect |
| Partial failure | Booking lưu nhưng calendar sync lỗi | Trạng thái nhất quán, retry/compensation |
| Out-of-order | Event đến sai thứ tự | Versioning và quy tắc chuyển trạng thái |
| Data mapping | Sai timezone hoặc ID | Đối chiếu mapping và round-trip |

### 7.3. Retry phải có giới hạn và chiến lược

Retry hữu ích với lỗi tạm thời, nhưng retry vô hạn hoặc retry mọi loại lỗi có thể làm sự cố nặng hơn.

Cần xác định:

- Lỗi nào được retry và lỗi nào không?
- Số lần retry tối đa.
- Khoảng chờ cố định hay exponential backoff.
- Có jitter để tránh nhiều client retry cùng lúc không?
- Có tôn trọng Retry-After hoặc giới hạn provider không?
- Khi hết retry, message đi đâu?
- Ai được phép replay message và cách tránh side effect lặp?

Không nên retry một request lỗi validation 400 như thể đó là lỗi mạng tạm thời, trừ khi contract định nghĩa trường hợp đặc biệt.

### 7.4. Partial failure và compensation

Một quy trình có thể có nhiều bước:

1. Tạo booking nội bộ.
2. Tạo event bên ngoài.
3. Gửi thông báo.

Nếu bước 2 thất bại sau khi bước 1 đã commit, hệ thống cần quy tắc rõ:

- Booking vẫn Confirmed nhưng calendar sync Pending?
- Booking chuyển sang trạng thái cần xử lý?
- Có hủy booking nội bộ (compensation) không?
- Người dùng thấy thông báo gì?
- Retry sẽ tiếp tục từ bước nào?

Với giao dịch phân tán, không phải lúc nào cũng có một transaction ACID bao trùm tất cả hệ thống. Một số kiến trúc dùng **Saga** hoặc các hành động bù trừ để quản lý trạng thái nhiều bước.

Test cần kiểm tra cả kết quả thành công, lỗi giữa chừng, retry và hành động bù. Không giả định “rollback toàn bộ” là luôn có thể thực hiện.

## 8. Test double, sandbox và service virtualization

### 8.1. Vì sao cần mô phỏng hệ thống bên ngoài?

Hệ thống ngoài có thể:

- Không sẵn sàng trong mọi giờ.
- Có chi phí hoặc giới hạn số request.
- Không cho phép tạo lỗi tùy ý.
- Chứa dữ liệu thật không được dùng trong test.
- Thay đổi ngoài quyền kiểm soát của nhóm.
- Khó tạo tình huống timeout, duplicate hoặc response hiếm.

Test double giúp cô lập mục tiêu kiểm thử, tạo dữ liệu và tình huống có thể lặp lại. Tuy nhiên, mô phỏng không thể chứng minh provider thật hoạt động giống hệt trong mọi trường hợp.

### 8.2. Phân biệt stub, mock, fake và service virtualization

| Loại | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **Stub** | Trả response được định sẵn cho lời gọi | Room Directory luôn trả ROOM-A còn trống |
| **Mock** | Đối tượng giả lập có thể kiểm tra tương tác/kỳ vọng lời gọi | Xác minh Booking Service gọi Calendar API với đúng payload |
| **Fake** | Triển khai đơn giản nhưng có hành vi thực chất cho mục tiêu test | Repository lưu dữ liệu vào bộ nhớ thay DB thật |
| **Service virtualization** | Mô phỏng hành vi của một dịch vụ hoặc hệ thống phụ thuộc qua giao diện của nó | Calendar Provider ảo trả 201, 429, timeout hoặc payload lỗi theo kịch bản |
| **Sandbox** | Môi trường do provider cung cấp để thử nghiệm theo contract gần thực | Payment/Calendar sandbox với dữ liệu và credential thử |

Tên gọi có thể khác nhau giữa framework. Điều quan trọng là biết **đang thay thế phần nào, mô phỏng hành vi nào và phần nào vẫn chưa được xác minh**.

### 8.3. Chọn test double theo mục tiêu

- Dùng stub để kiểm tra Booking Service xử lý response thành công và lỗi.
- Dùng mock để xác minh request được tạo đúng theo contract.
- Dùng fake repository để kiểm tra logic nội bộ nhanh và độc lập.
- Dùng service virtualization để kiểm tra nhiều tình huống lỗi của provider.
- Dùng sandbox để xác minh tương tác thực hơn với API provider.
- Dùng provider thật trong môi trường được phê duyệt khi cần bằng chứng tích hợp thực tế.

Không nên thay toàn bộ hệ thống ngoài bằng mock rồi tuyên bố đã hoàn tất SIT. Cần có một chiến lược phối hợp test double, contract verification và kiểm thử trên môi trường tích hợp phù hợp.

### 8.4. Ma trận mức độ tin cậy của môi trường

| Môi trường | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Local stub/mock | Nhanh, kiểm soát được response và lỗi | Không xác minh network, auth hoặc provider thật |
| Service virtualization | Lặp lại nhiều tình huống và kiểm soát timing | Chỉ mô phỏng hành vi được cấu hình |
| Provider sandbox | Kiểm tra giao thức và contract gần thực | Dữ liệu, giới hạn, độ sẵn sàng có thể khác production |
| Integration environment | Kiểm tra nhiều hệ thống thực trong cấu hình chung | Có thể chia sẻ, dữ liệu khó cô lập, phụ thuộc owner |
| Production-like/pre-production | Gần điều kiện triển khai | Chi phí cao, cần kiểm soát dữ liệu và quyền |
| Production canary/monitoring | Bằng chứng từ vận hành thật trong phạm vi giới hạn | Không thay thế test trước phát hành; có tác động thật nếu lỗi |

### 8.5. Quy tắc an toàn khi kiểm thử provider bên ngoài

- Chỉ gọi sandbox hoặc endpoint đã được phê duyệt cho test.
- Không gửi giao dịch, email hoặc thông báo thật ngoài phạm vi cho phép.
- Dùng credential test và lưu theo cơ chế bảo mật.
- Tuân thủ rate limit, điều khoản và dữ liệu thử của provider.
- Không cố tình gây tải, fuzz hoặc fault injection lên dịch vụ thật nếu chưa có phê duyệt.
- Dọn dữ liệu thử theo quy trình; không xóa dữ liệu của người khác.
- Ghi rõ kết quả sandbox không bảo đảm mọi hành vi production.

## 9. Kiểm tra schema, mapping và khả năng tương thích phiên bản

### 9.1. Mapping giữa hai mô hình dữ liệu

Ví dụ Booking System dùng:

- bookingId
- roomId
- startAt
- endAt
- organizerId

Calendar Provider dùng:

- externalReference
- calendarId
- start.dateTime
- end.dateTime
- organizer.email

Cần có mapping rõ:

| Booking System | Calendar Provider | Quy tắc |
| --- | --- | --- |
| bookingId | externalReference | Giữ định danh ổn định để đối soát/idempotency |
| roomId | calendarId | Chỉ ánh xạ tới calendar được phép |
| startAt | start.dateTime | Chuyển đổi timezone theo contract |
| endAt | end.dateTime | Không đổi ý nghĩa khoảng thời gian |
| organizerId | organizer.email | Chỉ chuyển thông tin được phép, xử lý quyền riêng tư |

Test cần bao gồm giá trị null/optional, Unicode, độ dài tối đa, timezone, offset, định dạng ngày giờ, enum và trường provider trả về bổ sung.

### 9.2. Version compatibility

Khi provider thay API v1 thành v2, có thể thay:

- Tên trường hoặc cấu trúc lồng nhau.
- Enum hoặc mã lỗi.
- Quy tắc xác thực.
- Pagination và giới hạn request.
- Hành vi retry hoặc idempotency.
- Trường bắt buộc và trường deprecated.

Kiểm thử cần xác minh SUT đang dùng đúng version, xử lý payload cũ/mới theo chính sách và không âm thầm bỏ qua trường quan trọng. Consumer-driven contract và schema compatibility check giúp phát hiện sớm một số thay đổi phá vỡ tương thích.

### 9.3. Kiểm tra timezone và thời gian

Ngày giờ là nguồn lỗi tích hợp phổ biến vì các hệ thống có thể:

- Dùng UTC hoặc local time.
- Yêu cầu offset rõ ràng.
- Lưu timestamp nhưng hiển thị theo timezone người dùng.
- Áp dụng daylight saving time ở một số vùng.
- Chuẩn hóa độ chính xác mili giây/giây.

Các ca nên cân nhắc:

- Thời gian với offset +07:00 và cùng thời điểm ở UTC.
- Mốc nửa đêm hoặc qua ngày.
- Thời điểm chuyển daylight saving nếu sản phẩm hỗ trợ vùng có DST.
- Timestamp thiếu offset nếu contract yêu cầu.
- Thời gian kết thúc trước thời gian bắt đầu.
- Provider làm tròn hoặc chuẩn hóa độ chính xác.

Expected phải dựa trên hợp đồng và chính sách timezone đã xác nhận.

## 10. Bảo mật và quyền riêng tư tại ranh giới tích hợp

### 10.1. Những điểm cần kiểm tra

- **Authentication:** SUT xác thực provider và provider xác thực SUT bằng cơ chế nào?
- **Authorization:** token/service account có scope tối thiểu cần thiết không?
- **Credential handling:** secret có bị ghi vào log, URL hoặc error message không?
- **Transport security:** giao tiếp có dùng TLS và xác minh certificate theo chính sách không?
- **Data minimization:** chỉ gửi dữ liệu cần thiết sang provider?
- **Webhook verification:** callback có xác minh chữ ký, nguồn gửi và chống replay không?
- **Tenant isolation:** dữ liệu của tổ chức A có thể truy cập bởi tổ chức B không?
- **Auditability:** có thể truy vết ai/luồng nào đã tạo hoặc thay đổi dữ liệu không?

### 10.2. Ví dụ kiểm tra quyền và dữ liệu

Giả sử Calendar Provider chỉ cho phép Booking Service ghi vào calendar ROOM-A khi token có scope calendar.write và đúng tenant.

Test nên kiểm tra:

1. Token hợp lệ, đúng tenant và đủ scope → thao tác thành công theo contract.
2. Token thiếu scope → bị từ chối, không có event mới.
3. Token hết hạn → refresh hoặc từ chối theo chính sách.
4. Token tenant A dùng với calendar tenant B → không truy cập được.
5. Webhook không có chữ ký hợp lệ → không cập nhật booking.
6. Log lỗi không chứa access token hoặc thông tin nhạy cảm.

Chỉ kiểm tra status code là chưa đủ. Cần xác minh **không có side effect trái phép** và dữ liệu nhạy cảm không bị lộ trong phản hồi hoặc log.

## 11. Chuẩn bị môi trường, dữ liệu và khả năng quan sát

### 11.1. Môi trường tích hợp cần những gì?

Trước khi chạy SIT, kiểm tra:

- Phiên bản SUT và external provider/sandbox.
- Endpoint, DNS, network route, TLS/certificate.
- Credential, scope và thời hạn token.
- API version, schema và feature flags.
- Queue/topic, subscription và webhook callback.
- Database schema, seed data và trạng thái ban đầu.
- Clock/timezone đồng bộ.
- Rate limit, quota và giới hạn test.
- Log, trace, metrics và quyền truy cập.
- Cleanup và rollback dữ liệu test.

Một môi trường “đã mở được URL” chưa chắc sẵn sàng cho integration test. Cần health check và xác minh giao diện cụ thể.

### 11.2. Test data nên đại diện và cô lập

Các nhóm dữ liệu thường cần:

- Tài khoản có vai trò và scope khác nhau.
- Room/calendar thuộc tenant khác nhau.
- Booking mới, đã xác nhận, đã hủy, bị xung đột.
- External reference đã tồn tại.
- Payload có trường tùy chọn, null, Unicode và giá trị biên.
- Event lặp, đến sai thứ tự hoặc có version cũ.
- Dữ liệu đủ lớn cho pagination và rate limit nếu thuộc phạm vi.

Mỗi test nên biết dữ liệu nào do nó tạo, dữ liệu nào dùng chung và cách cleanup. Tránh phụ thuộc một record có thể bị test khác sửa.

### 11.3. Correlation ID và distributed tracing

Trong hệ thống nhiều dịch vụ, một lỗi có thể đi qua nhiều log. Cần khả năng nối các bước:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant B as Booking API
    participant D as Room Directory
    participant DB as Booking DB
    participant Q as Message Broker
    participant N as Notification Worker
    C->>B: POST booking + correlation ID
    B->>D: Check room
    D-->>B: Room available
    B->>DB: Commit booking
    DB-->>B: Booking ID
    B->>Q: Publish BookingConfirmed
    B-->>C: 201 + booking ID
    Q->>N: Deliver event
    N->>N: Send notification
~~~

Các điểm quan sát hữu ích:

- Correlation/request ID xuyên suốt request.
- Trace/span ID cho mỗi service call.
- Message ID và event ID.
- Timestamp có timezone hoặc chuẩn UTC.
- Status, retry count, queue lag.
- Booking ID/externalReference để đối soát.
- Log đã làm sạch thông tin nhạy cảm.

Không phải hệ thống nào cũng có distributed tracing đầy đủ. Nếu thiếu, cần xác định bằng chứng thay thế và ghi rõ giới hạn chẩn đoán.

## 12. Thiết kế bộ kiểm thử tích hợp theo rủi ro

### 12.1. Phân vùng tình huống

Một bộ SIT nên cân nhắc:

1. **Happy path:** mọi phụ thuộc phản hồi hợp lệ.
2. **Validation:** thiếu trường, sai kiểu, giá trị biên.
3. **Authentication/authorization:** credential sai, hết hạn, thiếu scope.
4. **Availability:** external service unavailable, timeout, connection reset.
5. **Rate limit/capacity:** 429, quota, payload lớn.
6. **Retry/idempotency:** retry sau timeout, duplicate request/event.
7. **Ordering/consistency:** event đến sai thứ tự, trạng thái cập nhật trễ.
8. **Partial failure:** một bước thành công, bước tiếp theo thất bại.
9. **Version/schema:** provider đổi schema, trường optional/deprecated.
10. **Security/privacy:** tenant isolation, webhook signature, secret leakage.
11. **Observability/recovery:** log, alert, replay, reconciliation.
12. **Compatibility:** nhiều phiên bản client/provider trong phạm vi hỗ trợ.

Không phải mọi tích hợp đều cần tất cả tình huống. Hãy ưu tiên theo hậu quả nếu sai, mức phơi nhiễm, lịch sử lỗi và độ phức tạp của ranh giới.

### 12.2. Ví dụ ma trận test condition

| ID | Rủi ro/điều kiện | Test data hoặc cách kích hoạt | Expected cần kiểm tra |
| --- | --- | --- | --- |
| SIT-01 | Provider phản hồi thành công | Token hợp lệ, payload chuẩn | Booking và external event được liên kết đúng |
| SIT-02 | Token hết hạn | Token test expired | Refresh hoặc lỗi rõ theo contract, không side effect ngoài ý muốn |
| SIT-03 | Provider timeout sau khi xử lý | Virtualization trì hoãn response sau khi tạo event | Retry không tạo duplicate; trạng thái có thể đối soát |
| SIT-04 | Provider rate limit | Trả 429 và Retry-After | Backoff có giới hạn, không retry vô hạn |
| SIT-05 | Event được giao hai lần | Phát cùng event ID hai lần | Một side effect theo quy tắc idempotency |
| SIT-06 | Event đến sai thứ tự | Cancelled đến trước Confirmed cũ | Trạng thái cuối theo version/ordering rule |
| SIT-07 | Schema không tương thích | Bỏ trường bắt buộc hoặc enum mới | SUT xử lý an toàn, có log và trạng thái lỗi |
| SIT-08 | Sai tenant | Token tenant A dùng resource tenant B | Bị từ chối, không đọc/ghi dữ liệu tenant khác |
| SIT-09 | Calendar sync lỗi sau khi booking commit | Provider trả 5xx | Trạng thái Pending/SyncFailed hoặc compensation theo thiết kế |
| SIT-10 | Webhook giả mạo | Chữ ký sai hoặc timestamp cũ | Không cập nhật booking, ghi nhận sự kiện bảo mật |

### 12.3. Test case mẫu: tích hợp Calendar Provider

**TC-SIT-CALENDAR-CREATE-01 — Tạo sự kiện lịch sau khi booking được xác nhận**

- **Test basis:** BR-BOOK-01, API contract CAL-v2, mapping document MAP-01.
- **Mục tiêu:** xác minh dữ liệu booking được chuyển đúng sang Calendar Provider.
- **Preconditions:** SUT và sandbox sẵn sàng; token test có scope; calendar ROOM-A thuộc tenant thử nghiệm; chưa có externalReference.
- **Test data:** bookingId BK-1001; roomId ROOM-A; start 09:00 +07:00; end 10:00 +07:00; title có ký tự tiếng Việt.
- **Steps:** (1) tạo booking hợp lệ; (2) chờ/quan sát integration call; (3) đọc event từ sandbox theo externalReference; (4) so sánh trường mapping; (5) kiểm tra trạng thái đồng bộ nội bộ.
- **Expected:** một event được tạo; externalReference khớp bookingId; calendarId đúng; thời gian biểu diễn đúng cùng thời điểm; trạng thái sync thành công.
- **Actual:** ghi sau khi thực thi.
- **Evidence:** request/response đã ẩn credential, correlation ID, provider event ID, booking record, timestamp.
- **Cleanup:** xóa event và booking thử theo quyền, hoặc đánh dấu dữ liệu test để dọn.
- **Giới hạn:** kết quả sandbox không chứng minh đầy đủ hành vi production.

### 12.4. Test case mẫu: timeout không tạo event trùng

**TC-SIT-CALENDAR-RETRY-02 — Retry sau timeout với kết quả provider không rõ**

- **Preconditions:** service virtualization mô phỏng provider đã xử lý POST nhưng response bị mất; idempotency key cố định.
- **Steps:** gửi yêu cầu tạo event; để client nhận timeout; kích hoạt retry theo chính sách; truy vấn provider theo externalReference.
- **Expected:** chỉ một event tồn tại; SUT xác định được trạng thái hoặc có quy trình reconciliation; không báo thành công giả khi kết quả chưa xác nhận.
- **Evidence:** idempotency key, request IDs, provider event IDs, retry log, trạng thái nội bộ.
- **Lưu ý:** đây là tình huống quan trọng vì timeout không chứng minh provider chưa xử lý request.

## 13. Đánh giá kết quả và xử lý defect tích hợp

### 13.1. Phân biệt lỗi SUT, provider, môi trường và test

Khi integration test Fail, có thể nguyên nhân nằm ở:

- SUT gửi sai request hoặc xử lý response sai.
- Provider không tuân thủ contract đã công bố.
- Hai bên dùng version/schema không tương thích.
- Credential, scope hoặc tenant configuration sai.
- Network, DNS, TLS hoặc proxy có vấn đề.
- Test data hoặc oracle sai.
- Sandbox có giới hạn hoặc hành vi khác tài liệu.

Không kết luận provider “lỗi” chỉ vì response khác mong đợi nếu contract chưa được xác minh. Cũng không đổ cho môi trường khi chưa có bằng chứng.

### 13.2. Mẫu báo cáo defect tích hợp

| Trường | Ví dụ minh họa |
| --- | --- |
| **Issue ID** | BUG-SIT-CALENDAR-001 |
| **Tiêu đề** | Retry sau timeout tạo hai calendar event cùng externalReference |
| **Interface** | Booking Service → Calendar Provider CAL-v2 |
| **Build/environment** | booking-rc-X, integration-test, virtualization profile V3 |
| **Test ID** | TC-SIT-CALENDAR-RETRY-02 |
| **Precondition** | Provider xử lý POST nhưng response bị mất |
| **Expected** | Một event duy nhất; retry cùng key không tạo duplicate |
| **Actual giả lập** | Hai event ID khác nhau cùng externalReference |
| **Frequency** | 2/5 lần trên cấu hình mô phỏng đã ghi |
| **Evidence** | Request IDs, idempotency key đã làm sạch, provider event IDs, logs, timestamps |
| **Impact** | Lịch người dùng có thể bị trùng |
| **Suspected cause** | SUT tạo idempotency key mới khi retry; cần xác minh |
| **Status** | New / Triage |

Bảng là tình huống giả lập, không phải kết quả thực thi. Tách rõ **actual quan sát** và **suspected cause** để tránh điều tra sai hướng.

### 13.3. Retest và regression sau sửa

Sau khi sửa lỗi tích hợp:

- Retest đúng tình huống timeout/duplicate ban đầu.
- Chạy lại luồng thành công bình thường.
- Kiểm tra retry, rate limit và lỗi provider liên quan.
- Xác minh mapping và dữ liệu ở cả hai hệ thống.
- Kiểm tra không phát sinh duplicate hoặc side effect khác.
- Xác minh log/trace vẫn đủ để chẩn đoán.
- Chạy contract test với phiên bản provider đang hỗ trợ.

Một test retest Pass chỉ xác nhận trường hợp được kiểm tra trong điều kiện đã ghi. Không tự suy ra mọi tích hợp đều an toàn.

## 14. Lập kế hoạch và tiêu chí hoàn thành kiểm thử tích hợp

### 14.1. Checklist trước khi bắt đầu

- [ ] Đã xác định SUT và các external systems.
- [ ] Có interface inventory và owner hai phía.
- [ ] Có contract/schema/version có thẩm quyền.
- [ ] Đã xác định authentication, authorization và data classification.
- [ ] Có môi trường, endpoint, credential test và network access.
- [ ] Có dữ liệu seed và cách cleanup.
- [ ] Có test double/sandbox phù hợp với mục tiêu.
- [ ] Có correlation ID, log/trace hoặc bằng chứng thay thế.
- [ ] Đã xác định tình huống success, error, timeout, retry và partial failure theo rủi ro.
- [ ] Có quy tắc báo issue và liên hệ provider owner.
- [ ] Có giới hạn và tiêu chí kết thúc được thống nhất.

### 14.2. Tiêu chí hoàn thành không chỉ là số test Pass

Có thể xem xét:

- Các interface quan trọng đã được kiểm tra trên version/build mục tiêu.
- Luồng dữ liệu và mapping cốt lõi đạt.
- Lỗi xác thực, quyền và tenant isolation quan trọng đã được đánh giá.
- Timeout, retry, duplicate và partial failure quan trọng có bằng chứng.
- Defect nghiêm trọng đã xử lý hoặc có quyết định chấp nhận rủi ro đúng thẩm quyền.
- Test Blocked/Not Run và giới hạn sandbox được ghi rõ.
- Bằng chứng có thể truy vết đến test, build, contract và môi trường.
- Có phương án theo dõi/đối soát khi rủi ro vận hành còn lại.

### 14.3. Test summary tích hợp

Một báo cáo nên nêu:

- Hệ thống và interface được kiểm tra.
- Provider, version, sandbox/environment và build.
- Các test Pass/Fail/Blocked/Not Run.
- Contract và mapping được xác minh.
- Defect quan trọng, tần suất và ảnh hưởng.
- Các tình huống chưa thử.
- Giới hạn của sandbox/test double.
- Rủi ro còn lại, owner và hành động.

Ví dụ kết luận có giới hạn:

> Trên booking-rc-X tại integration-test, các luồng tạo booking và đồng bộ Calendar thành công đã đạt với sandbox CAL-v2. Test timeout/retry phát hiện nguy cơ tạo duplicate event; issue BUG-SIT-CALENDAR-001 đang được điều tra. Chưa kiểm tra callback webhook từ provider thật và tải ở giới hạn quota. Bằng chứng hiện tại hỗ trợ luồng cơ bản trong sandbox, chưa đủ để kết luận mọi tình huống lỗi và vận hành của tích hợp đã được kiểm soát.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ kiểm tra API trả 200/201 | Bỏ sót mapping và side effect sai | Đọc lại dữ liệu ở provider và trạng thái SUT |
| Dùng mock cho toàn bộ SIT rồi kết luận tích hợp thật đạt | Không kiểm tra network, auth và provider thật | Kết hợp test double, contract, sandbox và môi trường tích hợp |
| Chỉ thử happy path | Bỏ sót timeout, retry, duplicate và partial failure | Thiết kế tình huống lỗi theo rủi ro |
| Giả định timeout nghĩa là provider không xử lý | Retry có thể tạo giao dịch trùng | Dùng idempotency và reconciliation |
| Không kiểm tra event duplicate/order | Trạng thái và side effect có thể sai | Test redelivery, out-of-order và version |
| Dùng sandbox như production | Đánh giá quá mức độ tin cậy | Ghi rõ giới hạn và bổ sung kiểm tra được phê duyệt |
| Không ghi version/schema | Khó tái hiện và phát hiện breaking change | Gắn test với contract version |
| Chỉ xem log của SUT | Bỏ lỡ trạng thái provider/queue | Dùng correlation ID và bằng chứng hai phía |
| Không kiểm tra tenant isolation | Có thể lộ hoặc ghi nhầm dữ liệu | Test role, tenant và side effect |
| Không cleanup test data | Test sau bị ảnh hưởng bởi dữ liệu cũ | Có owner, quy tắc reset và dữ liệu cô lập |

## 16. Bài thực hành: kiểm thử tích hợp với Calendar Provider

### 16.1. Đề bài

Booking System có quy tắc giả định:

- Khi booking chuyển sang Confirmed, hệ thống tạo event trên Calendar Provider.
- Event phải có externalReference bằng bookingId.
- Nếu provider timeout, hệ thống phải xử lý retry mà không tạo event trùng.
- Khi booking bị hủy, event tương ứng phải được cập nhật hoặc xóa theo contract.
- Nếu đồng bộ thất bại, UI không được thông báo “Lịch đã đồng bộ” khi chưa có bằng chứng.

Bạn được cung cấp một sandbox và một service virtualization có thể mô phỏng response 201, 429, 500, timeout, duplicate callback và payload sai.

**Nhiệm vụ:**

1. Vẽ ranh giới SUT và provider; liệt kê request, response và event đi qua.
2. Viết interface inventory tối thiểu gồm protocol, version, auth, owner và môi trường.
3. Thiết kế ít nhất sáu test condition: happy path, token hết hạn, 429, timeout sau khi provider đã xử lý, duplicate callback và hủy booking.
4. Chọn test double/sandbox cho từng tình huống và giải thích vì sao.
5. Viết một test case đầy đủ cho timeout/retry.
6. Nêu bằng chứng cần thu ở cả Booking System và Calendar Provider.
7. Chỉ ra hai rủi ro mà sandbox không thể loại bỏ.
8. Viết một đoạn test summary nêu rõ điều đã đạt và giới hạn.

### 16.2. Gợi ý lời giải

| Tình huống | Môi trường/cách kích hoạt | Expected |
| --- | --- | --- |
| Happy path | Sandbox provider trả response hợp lệ | Một event liên kết đúng booking |
| Token hết hạn | Credential test expired | Refresh hoặc từ chối theo contract; không side effect trái phép |
| Rate limit | Virtualization trả 429 | Backoff/retry có giới hạn |
| Timeout sau xử lý | Virtualization tạo event rồi bỏ response | Retry không tạo duplicate |
| Duplicate callback | Gửi webhook cùng event ID hai lần | Trạng thái nội bộ chỉ cập nhật một cách idempotent |
| Booking cancelled | Hủy booking đã sync | Event được cập nhật/xóa theo contract; trạng thái hai bên nhất quán |

### 16.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Ranh giới và owner của mỗi interface rõ.
- Test basis/version được ghi.
- Có test cả request-response và event bất đồng bộ nếu kiến trúc dùng cả hai.
- Expected kiểm tra cả response lẫn side effect.
- Timeout không bị coi mặc định là thất bại chắc chắn.
- Duplicate, ordering và idempotency được cân nhắc.
- Bằng chứng có thể truy vết và không chứa credential thật.
- Kết luận nêu rõ sandbox và môi trường nào đã dùng.

## 17. Tổng kết: kiểm thử ranh giới để đánh giá hệ thống phối hợp

Kiểm thử tích hợp hệ thống và các hệ thống bên ngoài đánh giá cách SUT trao đổi dữ liệu, xác thực, phối hợp trạng thái và xử lý lỗi qua các ranh giới. Thành phần riêng lẻ có thể đạt test của mình nhưng hệ thống vẫn thất bại nếu contract, mapping, timing, quyền hoặc xử lý lỗi giữa hai bên không tương thích.

Khi lập kế hoạch, hãy luôn xác định:

1. **Ranh giới nào đang được kiểm tra?** Hai bên, giao thức, version và owner.
2. **Hợp đồng nào định nghĩa expected?** Schema, status, event, quyền, retry và mapping.
3. **Luồng nào cần được thử?** Đồng bộ, bất đồng bộ, lỗi, timeout, duplicate, ordering và partial failure.
4. **Môi trường nào tạo bằng chứng phù hợp?** Mock, virtualization, sandbox hay hệ thống tích hợp thật được phê duyệt.
5. **Quan sát ở đâu?** Request/response, event, trạng thái hai hệ thống, log, trace và dữ liệu cuối.
6. **Giới hạn nào còn lại?** Những gì sandbox hoặc tập test hiện tại chưa chứng minh.

Một kết quả tích hợp có giá trị khi người khác có thể truy vết từ **test basis → interface → điều kiện → kết quả → bằng chứng → rủi ro còn lại**. Đó là cơ sở để nhóm đánh giá không chỉ từng thành phần, mà cả khả năng các hệ thống phối hợp đúng trong bối cảnh sử dụng thực tế.
