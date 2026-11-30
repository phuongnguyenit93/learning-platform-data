# API versioning và thay đổi mục đích

## 1. Mục tiêu bài học và bối cảnh

Sau bài học, người học có thể:

- Phân biệt **phiên bản hợp đồng API** với **phiên bản mục đích xử lý dữ liệu**, và giải thích vì sao thay đổi tương thích kỹ thuật vẫn có thể làm phát sinh rủi ro quyền riêng tư.
- Nhận diện các thay đổi API ảnh hưởng đến việc thu thập, sử dụng, chia sẻ, lưu giữ và xóa dữ liệu cá nhân.
- Thiết kế cơ chế versioning, chính sách mục đích, phân quyền và kiểm soát dữ liệu đồng bộ giữa gateway, microservices, hàng đợi và đối tác.
- Lập kế hoạch chuyển đổi API không làm mất khả năng đáp ứng quyền của chủ thể dữ liệu và không tự động mở rộng quyền xử lý dữ liệu đã thu thập.
- Xây dựng kiểm thử hợp đồng, kiểm thử bảo mật/quyền riêng tư, giám sát và quy trình ngừng hỗ trợ phiên bản cũ.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, mục tiêu là bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, đáp ứng quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**. Ở kiến trúc API và microservices, các quyết định đó thường được thực thi ở nhiều dịch vụ khác nhau, vì vậy một thay đổi nhỏ của hợp đồng API có thể làm biến đổi luồng dữ liệu mà người dùng không nhận thấy.

**Tình huống mở đầu:** API v1 trả thông tin liên hệ cho dịch vụ hỗ trợ khách hàng nhằm xử lý yêu cầu. Phiên bản v2 thêm trường lịch sử tương tác, đồng thời dữ liệu được đưa vào công cụ phân tích hành vi. Việc trả thêm trường có thể không làm hỏng client cũ, nhưng việc **dùng dữ liệu cho mục đích phân tích mới** cần được đánh giá riêng về sự cần thiết, điều kiện xử lý, minh bạch, giới hạn truy cập và thời hạn lưu giữ.

> **Nguyên tắc cốt lõi:** Tương thích API không đồng nghĩa tương thích mục đích. Một client gọi được endpoint mới không có nghĩa client đó được phép xử lý dữ liệu cá nhân cho mục đích mới.

## 2. Hai khái niệm versioning cần quản lý riêng

### 2.1. Phiên bản hợp đồng API là gì?

**API contract** mô tả giao diện tương tác giữa client và server: endpoint, phương thức, tham số, schema request/response, trường bắt buộc, mã lỗi, hành vi, quyền truy cập và các điều kiện vận hành. **API versioning** cho phép thay đổi hợp đồng theo lộ trình có kiểm soát, để client có thời gian nâng cấp và nhà cung cấp có thể ngừng cách dùng không còn phù hợp.

Ví dụ về cách biểu diễn phiên bản:

- **Đường dẫn:** /api/v1/customers và /api/v2/customers.
- **Header:** API-Version: 2026-11-30 hoặc một header phiên bản do tổ chức định nghĩa.
- **Media type:** Accept: application/vnd.example.customer.v2+json.
- **Ngày phát hành hợp đồng:** một số API dùng version theo ngày, gắn với tập hành vi được công bố.

Không có một phương án luôn đúng cho mọi hệ thống. Điều quan trọng là **cách chọn phiên bản phải rõ ràng, kiểm thử được, có tài liệu và có lộ trình kết thúc phiên bản cũ**. Phiên bản không nhất thiết phản ánh phiên bản triển khai nội bộ của từng microservice.

### 2.2. Phiên bản mục đích xử lý là gì?

**Mục đích xử lý dữ liệu cá nhân** trả lời câu hỏi: tại sao tổ chức cần thu thập hoặc sử dụng dữ liệu, đối với dữ liệu nào, cho công việc nào, bởi ai và trong khoảng thời gian nào. Mục đích có thể được biểu diễn trong **purpose registry/policy** để hệ thống áp dụng nhất quán.

Ví dụ:

| Purpose code minh họa | Phạm vi nghiệp vụ | Dữ liệu tối thiểu cần xem xét |
| --- | --- | --- |
| CUSTOMER_SUPPORT | Xử lý yêu cầu hỗ trợ đã tiếp nhận | Liên hệ cần thiết, mã yêu cầu, trạng thái xử lý |
| ACCOUNT_SECURITY | Phát hiện hành vi truy cập trái phép | Metadata đăng nhập/bảo mật thích hợp |
| PRODUCT_ANALYTICS | Đo hiệu quả luồng sản phẩm | Sự kiện đã giảm dữ liệu, thường không cần email |
| BILLING | Lập và xử lý chứng từ/giao dịch | Thông tin hóa đơn cần thiết |
| MARKETING_PERSONALIZATION | Cá nhân hóa nội dung tiếp thị | Chỉ trường đã được đánh giá và được phép cho mục đích này |

Một purpose code **không tự tạo căn cứ pháp lý**. Nó là cách kỹ thuật biểu diễn mục đích đã được đánh giá, phê duyệt và gắn với chính sách phù hợp. Khi mục đích thay đổi, nhóm phụ trách cần xác định việc xử lý có còn nằm trong phạm vi được phép hay cần thông báo, lựa chọn/đồng ý mới, giới hạn dữ liệu hoặc đánh giá tác động theo quy định áp dụng.

### 2.3. Ma trận phân biệt

| Đặc điểm | API version | Purpose/policy version |
| --- | --- | --- |
| Trả lời câu hỏi | Client gửi/nhận gì và tương tác như thế nào? | Dữ liệu được xử lý **vì sao**, bởi ai, trong phạm vi nào? |
| Đơn vị quản lý | Hợp đồng endpoint hoặc sản phẩm API | Mục đích xử lý, quy tắc cấp quyền và vòng đời dữ liệu |
| Thay đổi điển hình | Đổi tên trường, tách endpoint, cấu trúc mã lỗi | Mở rộng dữ liệu dùng cho phân tích, bổ sung người nhận, thay đổi retention |
| Kiểm thử | Contract, tương thích, validation | Quyền truy cập, consent/điều kiện xử lý, minimization, retention, chia sẻ |
| Khả năng độc lập | Có thể đổi API mà giữ mục đích | Có thể đổi mục đích dù payload và endpoint không đổi |

**Hệ quả:** hệ thống nên lưu và quản trị cả **api_contract_version** lẫn **purpose_policy_version** khi cần truy vết quyết định. Không nên dùng API v2 như dấu hiệu mặc định rằng mọi cách sử dụng dữ liệu ở v2 đều hợp lệ.

## 3. Phân loại thay đổi API theo rủi ro quyền riêng tư

Thay đổi có thể được xét theo hai trục: **tính tương thích kỹ thuật** và **tác động đến mục đích, dữ liệu, người nhận, thời hạn**.

| Thay đổi | Có thể tương thích ngược? | Điểm cần đánh giá về quyền riêng tư |
| --- | --- | --- |
| Thêm trường phản hồi tùy chọn | Có, tùy cách client xử lý trường lạ | Trường có phải dữ liệu cá nhân mới? Client/đối tác có cần biết không? |
| Đổi tên hoặc bỏ trường | Thường cần chuyển đổi client | Có nguy cơ làm hỏng yêu cầu truy cập/xóa hoặc bản ghi audit không? |
| Thêm tham số tìm kiếm chi tiết | Có thể | Có mở rộng khả năng truy vấn dữ liệu nhạy cảm hoặc suy luận danh tính không? |
| Tăng giới hạn số bản ghi trả về | Có thể | Rủi ro xuất dữ liệu hàng loạt và phạm vi truy cập. |
| Đổi mặc định từ dữ liệu che sang dữ liệu đầy đủ | Về cú pháp có thể | Mở rộng tiết lộ; phải xem xét phân quyền và mục đích. |
| Thêm webhook hoặc sự kiện dữ liệu | Có thể | Bên nhận mới, khả năng chia sẻ ngoài mục đích, replay và thời hạn lưu ở đích. |
| Bổ sung logging hoặc analytics | Có thể không đổi API | Mục đích xử lý bổ sung và nguồn dữ liệu phụ. |
| Mở cache/CDN hoặc lưu bản sao | Có thể | Dữ liệu ở vị trí mới, TTL, quyền xóa và rủi ro chia sẻ. |
| Đổi đối tác xử lý dữ liệu | API có thể giữ nguyên | Trách nhiệm giữa các bên, mục đích, chia sẻ, vị trí lưu và xóa. |
| Chuyển tác vụ đồng bộ sang bất đồng bộ | Client có thể phải đổi | Queue, retry, giữ bản sao, xóa dữ liệu đang chờ. |

**Ví dụ về thay đổi âm thầm:** v1 trả mã vùng và trạng thái hỗ trợ; v2 trả thêm ngày sinh. Một client cũ có thể bỏ qua trường ngày sinh nên không phát sinh lỗi. Tuy nhiên, ngày sinh vẫn đã **được truyền qua mạng, có thể đi vào log và kho cache**. Vì vậy, kiểm thử tương thích kỹ thuật thông thường không đủ.

## 4. Lựa chọn chiến lược API versioning

### 4.1. Phiên bản trên URL

~~~http
GET /api/v1/customers/customer_42
GET /api/v2/customers/customer_42
~~~

Ưu điểm: dễ quan sát và định tuyến qua gateway; người dùng API phân biệt rõ. Hạn chế: nhiều tuyến và tài liệu; nếu cùng handler xử lý mọi phiên bản dễ có nhánh logic khó kiểm soát. Không nên mặc định phiên bản mới là “rộng quyền hơn”.

### 4.2. Phiên bản qua header hoặc media type

~~~http
GET /api/customers/customer_42
API-Version: 2026-11-30
Accept: application/json
~~~

Cách này tách tài nguyên và phiên bản hợp đồng, nhưng cần bảo đảm gateway, cache, proxy, SDK, tài liệu và observability xử lý đúng header. Nếu cache không xét phiên bản, dữ liệu v2 có thể bị trả cho client v1.

### 4.3. Mức thay đổi và tương thích

Một tổ chức có thể dùng quy ước tương tự SemVer cho SDK hoặc schema: thay đổi phá vỡ hợp đồng cần lộ trình version rõ ràng; thay đổi tương thích ngược có thể giữ phiên bản. Tuy nhiên **SemVer không thể thay thế việc đánh giá quyền riêng tư**.

Hãy quản lý độc lập:

1. **Contract change:** ảnh hưởng request/response và client cũ.
2. **Data-flow change:** nguồn, đích, loại dữ liệu, nội dung có thể được truy cập.
3. **Purpose change:** mục đích mới hay mở rộng cách xử lý hiện có.
4. **Control change:** quyền, retention, cách đáp ứng yêu cầu xóa và điều kiện xử lý.

Cả bốn nhóm đều có thể cần review, kể cả khi bản phát hành API không tăng major version.

### 4.4. Không để fallback hoặc default gây lộ dữ liệu

Tránh tự động đưa client không khai báo phiên bản sang phiên bản trả nhiều dữ liệu nhất. Nếu thiếu/không hợp lệ, xử lý theo hợp đồng đã công bố và an toàn; từ chối khi không xác định được chính sách phù hợp. Phải phân biệt **phiên bản API được client yêu cầu** với **chính sách truy cập server thực sự áp dụng**.

Ví dụ lỗi đáng tránh:

~~~text
apiVersion = request.header["API-Version"] ?? "latest"
response = customerService.getAllFields(customerId)
~~~

Nếu “latest” thêm dữ liệu nhạy cảm, client cũ có thể nhận thêm thông tin ngoài nhu cầu. Một thiết kế tốt ràng buộc rõ phiên bản và trả các trường được phép ở từng đường xử lý.

## 5. Khi nào là thay đổi mục đích xử lý?

Không có một dấu hiệu cú pháp đơn lẻ để xác định mọi trường hợp. Những thay đổi sau cần đánh giá:

- Sử dụng dữ liệu đã thu thập phục vụ hỗ trợ khách hàng để **phân tích hành vi**, quảng cáo, chấm điểm hay mục tiêu khác.
- Chuyển dữ liệu cho **đối tác mới** hoặc cho đối tác cũ thực hiện mục đích khác.
- Kết hợp các nguồn dữ liệu trước đây tách biệt nhằm tạo hồ sơ cá nhân sâu hơn.
- Tăng mức độ chi tiết hoặc kéo dài thời hạn lưu giữ vượt nhu cầu ban đầu.
- Thu thêm thuộc tính cá nhân nhạy cảm hoặc mở rộng các nhóm người được truy cập.
- Thay đổi cách thực hiện quyết định tự động hoặc dùng dữ liệu vào tác vụ có tác động đáng kể với cá nhân.
- Tái sử dụng bản sao lưu, event log, dữ liệu thử nghiệm cho mục đích thứ cấp.

**Cần phân biệt:** mở rộng một mục đích hiện có, thay đổi cách thực hiện cùng mục đích và tạo một mục đích mới. Việc phân loại phụ thuộc nội dung thông báo, bối cảnh thu thập, mong đợi hợp lý, dữ liệu liên quan và quy định áp dụng. Nhóm kỹ thuật không nên tự kết luận “cùng mục đích” chỉ vì endpoint hoặc bảng dữ liệu giữ nguyên.

### 5.1. Những câu hỏi trong bước đánh giá

| Câu hỏi | Ví dụ cần làm rõ |
| --- | --- |
| Mục đích ban đầu là gì? | Xử lý ticket hỗ trợ, tính phí, bảo mật tài khoản. |
| Dữ liệu nào được thu cho mục đích đó? | Email, mã ticket, trạng thái liên hệ. |
| Mục đích mới cần dữ liệu nào? | Số lần mở trang, nhóm nội dung, loại thiết bị. |
| Có thể đạt kết quả bằng dữ liệu ít hơn không? | Đếm tổng hợp thay vì chuyển cả hồ sơ. |
| Điều kiện xử lý có thay đổi không? | Cần cập nhật thông báo, cơ sở xử lý, đồng ý/lựa chọn nếu áp dụng? |
| Ai là bên nhận và bên xử lý? | Microservice, đối tác, kho phân tích, webhook. |
| Tác động đến dữ liệu lịch sử? | Dữ liệu thu trước đó có được dùng tiếp cho mục đích mới không? |
| Retention và quyền chủ thể dữ liệu? | Có thay đổi thời hạn, khả năng xóa, truy cập, phản đối hoặc rút lại đồng ý nếu áp dụng không? |
| Rủi ro có đủ lớn để đánh giá tác động? | Dữ liệu nhạy cảm, quy mô lớn, kết hợp nhiều nguồn, chia sẻ rộng. |

Không “hợp thức hóa hồi tố” việc dùng dữ liệu lịch sử chỉ bằng đổi mô tả API, cập nhật chính sách hoặc phát hành phiên bản mới. Phải xác định riêng điều kiện áp dụng cho dữ liệu đã thu, đặc biệt khi người dùng từng từ chối một mục đích hoặc dữ liệu chỉ được thu trong phạm vi hẹp.

## 6. Tài liệu thay đổi phải gắn contract với data governance

Một yêu cầu thay đổi nên có hai phần song song: **API changelog** và **privacy impact record**.

| Mục cần ghi | Nội dung |
| --- | --- |
| Change ID, owner | Nhóm chịu trách nhiệm và mã công việc. |
| API contract | Endpoint, phiên bản, schema, hành vi thay đổi và lộ trình chuyển đổi. |
| Data categories | Trường mới/bị loại, loại dữ liệu cá nhân, độ nhạy, nguồn xuất phát. |
| Purpose | Mục đích hiện tại và mục đích đề xuất, phiên bản chính sách liên quan. |
| Consumers | Microservices, client, webhook, đối tác, quyền của từng bên. |
| Data destinations | Database, queue, cache, logs, analytics, backup, nơi lưu trữ khác. |
| Access conditions | Người/đơn vị nào có quyền, scope, policy, tenant, trạng thái lựa chọn. |
| Lifecycle | Retention, xóa, sửa, đáp ứng yêu cầu chủ thể dữ liệu, dữ liệu lịch sử. |
| Notices & assessments | Thông báo, lựa chọn/đồng ý nếu áp dụng, kiểm tra tính tương thích mục đích và đánh giá tác động khi cần. |
| Validation & rollout | Test, feature flag, đo lường, rollback, deprecation và thời hạn ngừng v1. |

Có thể dùng **purpose registry** như một nguồn định nghĩa chính sách:

~~~yaml
purpose:
  code: CUSTOMER_SUPPORT
  policy_version: 4
  description: Xử lý yêu cầu hỗ trợ khách hàng
  allowed_data_categories:
    - customer_contact
    - support_ticket_status
  allowed_consumers:
    - support-service
    - support-agent-console
  allowed_actions:
    - read
    - update_ticket
  retention_policy_ref: support-retention
  notice_ref: support-privacy-notice
~~~

Ví dụ là cấu trúc minh họa. Danh sách allowed_consumers hoặc allowed_data_categories không tự đủ cho quyết định cấp quyền: hệ thống còn cần xác minh actor, tenant, đối tượng dữ liệu, hành động, trạng thái lựa chọn và điều kiện pháp lý/nghiệp vụ tương ứng.

**Version hóa chính sách** hữu ích để truy vết quy định được áp dụng tại một thời điểm. Nhưng policy_version mới không tự cấp quyền dùng dữ liệu lịch sử; việc mở rộng mục đích phải qua quy trình đánh giá riêng.

## 7. Thiết kế API trả dữ liệu tối thiểu theo mục đích

### 7.1. Tránh một endpoint “trả hết” cho mọi dịch vụ

Ví dụ phản hồi nguy hiểm khi mọi client dùng chung:

~~~json
{
  "customer_id": "cust_42",
  "full_name": "Nguyen A",
  "email": "a@example.com",
  "phone": "0900000000",
  "birth_date": "1990-01-01",
  "recent_transactions": ["..."],
  "health_notes": ["..."]
}
~~~

Ngay cả khi client chỉ hiển thị email, nó vẫn nhận các trường còn lại và có thể vô tình đưa chúng vào cache, log hoặc analytics. Hãy phân loại dữ liệu và thiết kế response theo **mục đích và quyền được phép**, không chỉ theo khả năng model nội bộ lưu trữ.

Ví dụ v1 cho xử lý ticket:

~~~json
{
  "ticket_ref": "ticket_843",
  "customer_ref": "cust_42",
  "contact": {
    "phone_masked": "09******00"
  },
  "status": "in_progress"
}
~~~

Trong một luồng đã được phê duyệt cần gọi lại cho khách hàng, một endpoint riêng có thể trả số điện thoại đầy đủ cho service hoặc nhân viên được cấp quyền, kèm audit truy cập. Việc tạo API v2 không có nghĩa v2 tự động được dùng để trả toàn bộ hồ sơ khách hàng.

### 7.2. Nguyên tắc chọn field

1. Chỉ định **data category** của mỗi trường, đặc biệt với trường nhạy cảm.
2. Gắn trường với **mục đích và hành động nghiệp vụ** cần nó.
3. Xác minh danh tính client, vai trò, tenant, đối tượng và trạng thái quyền phù hợp.
4. Lập **projection hoặc DTO riêng** cho từng hành động; không serialize entity database nguyên vẹn.
5. Không trả trường ngoài danh sách cho phép dù database/service nội bộ có sẵn.
6. Áp dụng nguyên tắc tương tự cho pagination, search, export, batch và webhook.
7. Kiểm tra log, cache, trace, lỗi validation và retry không mang bản đầy đủ.

**Dữ liệu bị che (masked)** không luôn là dữ liệu ẩn danh. Số điện thoại che một phần, mã khách hàng hoặc giá trị token vẫn có thể cho phép liên kết hoặc suy đoán danh tính tùy bối cảnh.

## 8. Phân quyền gắn với mục đích khi gọi API

Các lớp kiểm soát nên bổ sung cho nhau:

- **Authentication:** xác minh client/human/workload là ai.
- **Authorization:** actor có được thực hiện hành động trên tài nguyên/tenant đó không.
- **Purpose policy:** mục đích của hành động có được xác định, được phép và phù hợp với phạm vi dữ liệu không.
- **Consent/preference/state nếu áp dụng:** điều kiện cụ thể đối với mục đích đã được đáp ứng chưa.
- **Data projection:** chỉ những trường phù hợp được truyền ra.
- **Audit:** ghi lại quyết định và kết quả bằng metadata tối thiểu.

### 8.1. Scope OAuth không tự bảo đảm mục đích hợp lệ

Một token có scope customer.read hoặc profile:read thể hiện một loại quyền kỹ thuật được ủy quyền theo cấu hình. Scope đó **không tự chứng minh** rằng mục đích xử lý dữ liệu đã phù hợp với chính sách và quy định áp dụng. Cần kiểm tra theo ngữ cảnh: client nào, thay mặt người dùng nào, mục đích nào, tài nguyên thuộc ai, dự kiến dùng trường nào.

Ví dụ minh họa yêu cầu nội bộ:

~~~http
GET /api/v2/support-tickets/ticket_843/contact
Authorization: Bearer <access-token>
X-Correlation-ID: req_8412
~~~

Ở server, không nên tin client tự khai purpose=SUPPORT rồi bỏ qua kiểm tra. Phải đối chiếu mục đích với **client registration**, quyền đã cấp, tác vụ ticket, tenant và policy được áp dụng. Với yêu cầu đến từ trình duyệt, client có thể bị điều khiển bởi người dùng; việc khai báo mục đích chỉ là dữ liệu đầu vào, không phải bằng chứng.

### 8.2. Mã giả middleware kiểm soát

~~~text
function getContact(principal, client, ticketRef, requestedApiVersion):
    contract = resolveSupportedContract(requestedApiVersion)
    ticket = loadTicketMetadata(ticketRef)
    actorContext = authenticateAndBind(principal, client)

    assertSameTenantOrDelegatedAccess(actorContext, ticket.tenant)
    purpose = purposeRegistry.resolveForWorkflow(
        client.id, "CUSTOMER_SUPPORT", ticketRef
    )
    policy = policyRegistry.getApplicablePolicy(purpose, ticket)

    if not policy.permits(actorContext, "contact.read", ticket):
        audit("contact.read", actorContext, ticketRef, purpose, "DENY")
        raise Forbidden()

    if not dataUseConditionsSatisfied(ticket.subjectRef, purpose, policy):
        audit("contact.read", actorContext, ticketRef, purpose, "DENY")
        raise Forbidden()

    contact = contactService.readAllowedContact(ticket.subjectRef, policy)
    response = contract.projectAllowedFields(contact, policy)
    audit("contact.read", actorContext, ticketRef, purpose, "ALLOW")
    return response
~~~

Đây là **mã giả kiến trúc**, không phải hệ thống ủy quyền hoàn chỉnh. Trong môi trường thật cần xử lý tải lại policy, tính nhất quán khi quyền thay đổi, truy cập cache, lỗi dependency, audit yêu cầu thất bại và việc phân biệt hành động được phép với đã thực sự hoàn tất.

### 8.3. Cấp quyền theo tenant và đối tượng

Trong hệ đa tenant, một scope rộng có thể cho phép gọi endpoint nhưng không được phép đọc tài nguyên thuộc tenant khác. Quyết định quyền phải gắn **actor + action + resource + tenant + purpose + policy context**; tuyệt đối không coi route version hoặc trường do client gửi như nguồn tin xác định quyền.

## 9. Kiến trúc microservices để kiểm soát thay đổi mục đích

~~~mermaid
flowchart TD
    A["Client v1 / v2 / đối tác"] --> G["API Gateway: xác thực, định tuyến, quota"]
    G --> P["Policy Decision Point: actor, tenant, action, purpose"]
    P --> S["Domain service: kiểm soát nghiệp vụ"]
    S --> D[("Kho dữ liệu cá nhân")]
    S --> O["Outbox / event bus có schema"]
    O --> U["Service hỗ trợ"]
    O --> N["Service analytics: purpose gate"]
    U --> R["Kho dữ liệu theo mục đích"]
    N --> T["Kho analytics tối thiểu"]
    C["Registry contract + purpose + retention"] --> P
    C --> S
    C --> N
    S --> L["Audit metadata tối thiểu"]
    N --> L
~~~

Trong thực tế, gateway chỉ biết một phần ngữ cảnh; việc kiểm tra quyền nghiệp vụ và khả năng tiết lộ thông tin còn cần ở service sở hữu tài nguyên. Không nên coi một lần cho phép tại gateway là quyền giải mã/đọc tất cả bản ghi phía sau.

### 9.1. Chia sẻ dữ liệu giữa microservices không phải quyền mặc định

Các service trong cùng tổ chức vẫn có thể thực hiện **mục đích khác nhau**. Ví dụ support-service cần số điện thoại để liên hệ, analytics-service chỉ cần số lượng ticket theo nhóm thời gian.

Cách thiết kế phù hợp:

- Dùng **event theo mục đích** hoặc projection riêng: ticket_closed có mã loại ticket, nhóm thời gian; không tự gửi email và nội dung hội thoại.
- Chỉ đăng ký consumer được phép. Kiểm tra quyền nhận topic, quyền đọc DLQ, backup, replay.
- Quản lý version của **event schema** độc lập với API công khai; version tăng không tự cho phép consumer cũ nhận trường mới.
- Giới hạn mục đích dùng dữ liệu tại consumer: có thể lọc/redact ở producer hoặc broker, nhưng phải xem xét ngay cả khi consumer “hứa sẽ không dùng” dữ liệu.
- Gắn retention và xử lý xóa/đính chính cho bản sao cần lưu tại consumer.

**Cảnh báo:** một field mới trong sự kiện đã phát có thể được tất cả subscriber nhận, kể cả subscriber không đọc field đó. Vì vậy, nguyên tắc tương thích ngược của event schema phải đi kèm đánh giá người nhận và chia sẻ.

### 9.2. Đừng nhầm trace/baggage với quyền xử lý

Correlation ID và trace context giúp gắn các dịch vụ. Nhưng không nên truyền tên, email hoặc dữ liệu nhạy cảm trong header trace/baggage. Nếu có purpose code hoặc policy ref đi kèm, service nhận phải xác thực nguồn và áp dụng policy, không mặc định tin một header có thể bị giả mạo từ bên ngoài.

### 9.3. Bất đồng bộ và dữ liệu tồn đọng

Queue, retry, DLQ và replay khiến một sự kiện có thể được xử lý **sau khi quyền hoặc mục đích đã thay đổi**. Cần xác định rõ:

- Có được xử lý thông điệp cũ theo chính sách tại thời điểm tạo không, hay phải kiểm lại điều kiện tại thời điểm xử lý?
- Nếu chủ thể dữ liệu đã rút lại lựa chọn hoặc đã có yêu cầu xóa hợp lệ thì thông điệp pending xử lý thế nào?
- Dữ liệu được giữ bao lâu trong queue, DLQ, snapshot hoặc object storage?
- Làm sao ngăn consumer mới replay dữ liệu lịch sử cho mục đích chưa được cho phép khi dữ liệu được thu?

Chính sách tùy ngữ cảnh nhưng phải được thiết kế có chủ đích và phù hợp điều kiện xử lý, thay vì dựa vào mặc định retry của hệ thống.

## 10. Trường hợp nghiên cứu: từ API v1 hỗ trợ sang API v2 phân tích

Giả sử nền tảng quản lý ticket có:

- **v1:** support-service nhận thông tin liên hệ và trạng thái để xử lý yêu cầu khách hàng.
- **Đề xuất v2:** thêm trường customer_segment và gửi lịch sử tương tác sang analytics-service để dự đoán khả năng rời bỏ.

### 10.1. Phân tích rủi ro

| Thành phần thay đổi | Câu hỏi về quyền riêng tư |
| --- | --- |
| customer_segment | Thuộc tính được suy luận từ đâu? Có thể tiết lộ đặc điểm nhạy cảm không? |
| Lịch sử tương tác | Có chứa thông tin hội thoại, khiếu nại hoặc dữ liệu nhạy cảm không? |
| Analytics-service mới | Có mục đích mới, quyền tiếp cận mới, bản sao và thời hạn lưu mới không? |
| Dữ liệu lịch sử | Dữ liệu ban đầu thu để hỗ trợ có thể tái sử dụng cho phân tích theo điều kiện nào? |
| Client/đối tác cũ | Có vô tình nhận thêm trường hoặc được phép gọi endpoint mới không? |
| Xóa dữ liệu | Khi người dùng thực hiện quyền hợp lệ, cả dữ liệu dẫn xuất và kho phân tích xử lý ra sao? |

Không nên giải quyết bằng cách đơn giản “thêm field tùy chọn, giữ endpoint cũ”. Kể cả khi v2 tương thích ngược, nó tạo **luồng dữ liệu và mục đích cần đánh giá**.

### 10.2. Phương án giảm dữ liệu

Nếu mục tiêu chỉ là hiểu tỷ lệ ticket đóng trong ngày và mức độ sử dụng tính năng, hệ thống có thể gửi **sự kiện tổng hợp**:

~~~json
{
  "event_name": "support_ticket_closed",
  "event_version": 2,
  "properties": {
    "ticket_category": "billing",
    "resolution_time_bucket": "1_3_days",
    "channel": "web",
    "count": 1
  }
}
~~~

Đây là ví dụ sự kiện không chứa trực tiếp email hay nội dung hỗ trợ, nhưng vẫn phải kiểm tra metadata tự động, ID, IP, khả năng liên kết sự kiện, người nhận, điều kiện xử lý và retention. Nếu cần phân tích theo cá nhân, phải chứng minh sự cần thiết, thiết kế biện pháp bảo vệ tương ứng và quản lý mục đích riêng.

### 10.3. Kết quả đề xuất

1. Giữ API hỗ trợ theo **projection tối thiểu**; không đưa thuộc tính phân tích vào response cho client hỗ trợ nếu không cần.
2. Định nghĩa **PRODUCT_ANALYTICS** trong registry và đánh giá điều kiện xử lý, minh bạch, lựa chọn người dùng nếu áp dụng.
3. Xây sự kiện analytics riêng gồm các trường đã giảm dữ liệu; không chuyển toàn bộ bản ghi CRM hoặc ticket.
4. Chỉ sử dụng dữ liệu lịch sử sau khi việc dùng lại được đánh giá là hợp lệ; không tự backfill dữ liệu cũ.
5. Thiết lập retention/điều kiện xóa cho kho phân tích và tất cả điểm nhận.
6. Kiểm thử rằng client v1 không nhận trường mới, client v2 không bỏ qua purpose gate, và các subscriber không thể đọc topic ngoài phạm vi.

## 11. Version hóa hợp đồng dữ liệu và OpenAPI

### 11.1. Một phần đặc tả API minh họa

~~~yaml
openapi: 3.1.0
info:
  title: Support Data API
  version: 2.0.0
paths:
  /api/v2/support-tickets/{ticketRef}/summary:
    get:
      summary: Xem tóm tắt ticket đã giới hạn dữ liệu
      description: |
        Chỉ phục vụ workflow hỗ trợ đã được ủy quyền.
        Yêu cầu kiểm tra tenant, quyền và mục đích phía server.
      parameters:
        - name: ticketRef
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Tóm tắt ticket
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [ticket_ref, category, status]
                properties:
                  ticket_ref:
                    type: string
                  category:
                    type: string
                    enum: [billing, technical, other]
                  status:
                    type: string
                    enum: [open, in_progress, closed]
        "403":
          description: Không đủ quyền hoặc không đáp ứng chính sách áp dụng
~~~

Các ràng buộc của schema giúp xác định **dữ liệu được phép xuất hiện**, nhưng OpenAPI không thay thế xác thực, phân quyền theo tài nguyên hoặc quyết định purpose ở runtime. Không nên dùng mô tả “purpose” trong documentation làm bằng chứng kiểm soát nếu server không thực thi nó.

### 11.2. Contract test cần quan tâm đến dữ liệu dư

Kiểm thử hợp đồng thường chỉ phát hiện thiếu field hoặc sai kiểu. Với dữ liệu cá nhân cần thêm **negative assertions**:

- v1 không có trường mới chỉ dành cho v2.
- Client support không nhận email đầy đủ khi chỉ cần giá trị đã che.
- Response không chứa unknown fields dù model nội bộ bổ sung thuộc tính.
- Export, search và endpoint lỗi không lộ raw dữ liệu cá nhân.
- Header/version không hợp lệ không tự rơi vào schema có nhiều dữ liệu hơn.
- Cache key phân biệt phiên bản và ngữ cảnh quyền khi cần; không trả nhầm response giữa tenant hoặc actor.
- Documentation và SDK phát hành đúng scope/mục đích đã phê duyệt.

## 12. Lập kế hoạch migration khi thay đổi mục đích

Việc migration phải xét cả **client đang sử dụng phiên bản cũ** lẫn **dữ liệu đã tồn tại**.

### 12.1. Lộ trình triển khai

1. **Inventory:** liệt kê endpoint, client, SDK, consumer, dataset, webhook, queue, cache, log, đối tác và mục đích hiện tại.
2. **Đánh giá thay đổi:** đối chiếu schema cũ/mới và luồng dữ liệu cũ/mới; xác định phạm vi mục đích, yếu tố cần thông báo, cơ chế lựa chọn và đánh giá tác động nếu cần.
3. **Thiết kế an toàn:** tối thiểu hóa dữ liệu, tách projection theo mục đích, định nghĩa policy, event schema và kiểm soát retention.
4. **Phát hành hợp đồng:** công bố v2, tài liệu và changelog; chuẩn bị SDK, kiểm thử contract.
5. **Triển khai policy trước feature:** bảo đảm quyền mới chỉ kích hoạt khi điều kiện xử lý thực sự đáp ứng.
6. **Canary:** bật cho client/tenant được kiểm soát, giám sát response/destination, không ghi dữ liệu cá nhân vào báo cáo triển khai.
7. **Chuyển client:** theo dõi adoption, xác nhận các consumer không nhận trường ngoài phạm vi.
8. **Đánh giá backfill dữ liệu lịch sử:** chỉ thực hiện phần phù hợp mục đích và điều kiện; không mặc định chuyển tất cả.
9. **Sunset v1:** thông báo kế hoạch, thời hạn, hướng dẫn đổi client; xác định cách xử lý truy cập chưa nâng cấp.
10. **Dọn dữ liệu còn lại:** xóa cache/queue/bản xuất không còn cần, thu hồi quyền truy cập cũ, kiểm tra retention, cập nhật tài liệu.
11. **Xác minh cuối:** thử quyền chủ thể dữ liệu, kiểm kê luồng dữ liệu và ghi bằng chứng triển khai.

Một phiên bản có thể đã **deprecated** nhưng vẫn chạy; **sunset** là thời điểm dự định chấm dứt hỗ trợ; **retired** nghĩa là đường truy cập đã thực sự bị ngừng. Nên phân biệt các trạng thái trong tài liệu và observability.

### 12.2. Phương án rollback phải bảo vệ quyền riêng tư

Rollback mã ứng dụng không tự thu hồi dữ liệu đã truyền qua sự kiện mới. Cần thiết kế cách:

- Dừng đường chia sẻ hoặc consumer mới.
- Vô hiệu hóa chính sách cấp quyền mở rộng.
- Xác định bản sao/queue/data export đã phát sinh trong cửa sổ thử nghiệm.
- Xóa, hạn chế truy cập hoặc xử lý dữ liệu đó theo nghĩa vụ và quy trình áp dụng.
- Khôi phục khả năng đáp ứng yêu cầu truy cập/xóa trên cả dữ liệu cũ và dữ liệu mới.

Đừng xem feature flag ở UI là điểm kiểm soát duy nhất: server, collector và các consumer phải có cơ chế thực thi riêng nếu cần.

## 13. Bảo vệ quyền của chủ thể dữ liệu qua nhiều phiên bản

### 13.1. Quyền truy cập và minh bạch

Khi người dùng yêu cầu biết dữ liệu nào đang được xử lý, hệ thống không thể chỉ trả về các bản ghi từ API mới nhất. Nó phải kiểm kê **dữ liệu phát sinh từ client v1, v2, sự kiện cũ, hệ thống phân tích, cache và chia sẻ cho bên thứ ba** tùy phạm vi quyền.

Cần phân biệt dữ liệu nguồn, dữ liệu dẫn xuất, audit về xử lý yêu cầu và các bản sao được giữ theo nghĩa vụ áp dụng. Tài liệu dữ liệu nên chứa đường truy vết từ **data category** đến **system of record**, purpose, consumer và cơ chế thực thi quyền.

### 13.2. Xóa và thời hạn lưu giữ

Một yêu cầu xóa hợp lệ có thể kéo theo xử lý ở:

| Lớp dữ liệu | Cần kiểm tra |
| --- | --- |
| Database nghiệp vụ | Xóa/ẩn danh dữ liệu được xử lý theo yêu cầu và căn cứ áp dụng. |
| Read model/cache v1, v2 | Các bản sao có bị bỏ quên sau migration không? |
| Queue/DLQ/event stream | Bản ghi cũ có thể replay tạo lại dữ liệu đã xóa không? |
| Data warehouse/analytics | Dữ liệu đã gửi theo mục đích cũ/mới có liên kết được với cá nhân không? |
| Export/webhook/đối tác | Ai đã nhận và có quy trình thông báo/xóa phù hợp không? |
| Backup | Lịch lưu giữ, kiểm soát phục hồi và cách tránh đưa dữ liệu đã xóa trở lại. |
| Audit log | Giữ bằng chứng tối thiểu theo mục đích/retention hợp lệ, tránh giữ lại hồ sơ gốc. |

**Xóa một record tại service nguồn không đủ** nếu v1 và v2 tạo các bản sao khác nhau. Một bản tổng hợp cũng không tự động ẩn danh nếu nhóm quá nhỏ hoặc có khả năng liên kết ngược.

### 13.3. Mô hình lineage đơn giản

~~~mermaid
flowchart LR
    A["Customer profile - dữ liệu nguồn"] --> B["Support API v1/v2"]
    A --> C["Support event / webhook"]
    C --> D["Kho hỗ trợ"]
    C --> E["Kho analytics"]
    E --> F["Báo cáo dẫn xuất"]
    A --> G["Bản sao lưu"]
    H["Yêu cầu quyền của chủ thể dữ liệu"] --> A
    H --> D
    H --> E
    H --> G
~~~

Sơ đồ là mô hình khái niệm: trong thực tế cần ghi inventory của từng endpoint, loại dữ liệu, purpose và điểm đích, đồng thời giải thích cách thực thi các quyền theo quy định áp dụng.

## 14. Audit và quan sát hoạt động khi thay đổi API

Để kiểm tra phiên bản cũ và mới có vận hành đúng mục đích không, nên ghi metadata truy vết vừa đủ:

~~~json
{
  "event_type": "api.personal_data.access",
  "event_id": "evt_5b2",
  "timestamp": "2026-11-30T03:30:00Z",
  "actor_ref": "service_support_2",
  "tenant_ref": "tenant_08",
  "api_contract_version": "v2",
  "purpose_code": "CUSTOMER_SUPPORT",
  "purpose_policy_version": 4,
  "action": "support_ticket.summary.read",
  "resource_ref": "ticket_843",
  "decision": "ALLOW",
  "outcome": "COMPLETED",
  "request_ref": "req_8412"
}
~~~

Đây là ví dụ metadata; định danh tài nguyên và actor vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết. Đánh giá độ cần thiết và retention. **Không ghi raw hồ sơ, access token, nội dung biểu mẫu, plaintext liên hệ hoặc secret vào audit/log/tracing**.

### 14.1. Các chỉ số nên giám sát

- Số request theo api_contract_version, client và mục đích được phép.
- Tỷ lệ DENY và lỗi purpose policy theo client/tenant.
- Lượng dữ liệu/thuộc tính được trả hoặc xuất bất thường sau nâng cấp.
- Consumer mới, route mới, webhook mới hoặc đích nhận chưa được duyệt.
- Số lần truy cập v1 sau mốc deprecation/sunset và đường đi còn hoạt động.
- Lỗi schema, field lạ, payload có dấu hiệu PII ngoài allowlist.
- Số yêu cầu quyền chủ thể dữ liệu chưa được truyền tới các system phiên bản cũ.
- Queue/backfill/replay xử lý dữ liệu cũ cho purpose mới.
- Thay đổi retention hoặc policy ngoài quy trình.

Sự kiện audit nên ghi **quyết định chính sách** và **kết quả thực tế**; hai giá trị này có thể khác nhau. Một lần ALLOW không chứng minh request đã hoàn tất; request hoàn tất không chứng minh đối tác đã sử dụng dữ liệu đúng phạm vi.

### 14.2. Lưu ý về logging trong migration

Trong đợt rollout, nhóm kỹ thuật thường bật debug rộng để chẩn đoán lỗi. Đây là lúc có nguy cơ vô tình ghi raw request/response của v2 vào log. Nên chuẩn hóa log từ trước, che hoặc loại trường nhạy cảm, giới hạn quyền xem và xác định thời hạn log ngay cả cho canary/staging.

## 15. Kiểm thử hợp đồng, phân quyền và thay đổi mục đích

Một đợt phát hành đạt yêu cầu khi **API hoạt động** và **không mở rộng truy cập trái phép**. Test matrix cần bao trùm actor, tenant, client, API version, purpose, policy version và trạng thái lựa chọn phù hợp.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Client v1 gọi endpoint v1 | Trả đúng schema cũ và các trường được phép; không rò field mới. |
| Client v1 gọi v2 không có quyền | Từ chối theo chính sách; không tự đổi scope hoặc mục đích. |
| Client v2 được xác thực nhưng sai tenant | Từ chối và ghi metadata audit phù hợp. |
| Client được phép CUSTOMER_SUPPORT nhưng gọi cho analytics | Không được xem dữ liệu ngoài mục đích đã cấp. |
| Người dùng đã từ chối mục đích analytics khi điều kiện đó áp dụng | Không tạo/gửi sự kiện analytics thuộc phạm vi bị từ chối. |
| Purpose code là giá trị tự do do client truyền | Server không tin giá trị đó nếu chưa đối chiếu chính sách/luồng nghiệp vụ. |
| Thêm field nhạy cảm trong model database | API response, event và log không tự xuất field đó. |
| Hàng đợi có event cũ bị replay | Không tự xử lý cho purpose mới khi chưa đáp ứng điều kiện áp dụng. |
| Client cache nhầm phiên bản hoặc tenant | Không phục vụ dữ liệu của phiên bản/tenant/actor khác. |
| Xóa dữ liệu sau migration | Kiểm tra bản sao ở v1, v2, read model, queue, kho phân tích và đối tác. |
| API v1 đã retired | Đường truy cập thực sự dừng và không còn đường phụ không được kiểm soát. |

### 15.1. Contract tests và schema diff

Nên kết hợp:

- **OpenAPI/JSON Schema diff:** phát hiện field hoặc kiểu dữ liệu mới, thay đổi yêu cầu và lỗi.
- **Consumer-driven contract tests:** kiểm tương tác của client trọng yếu.
- **Data-flow review:** xác định field mới đi tới service/đối tác nào, có thay đổi mục đích hay không.
- **Privacy negative tests:** kiểm payload không chứa dữ liệu ngoài allowlist ở tất cả lớp.
- **Authorization tests:** test IDOR/BOLA, truy cập chéo tenant, privilege escalation và quyền mục đích.
- **End-to-end rights tests:** truy vết yêu cầu truy cập/xóa qua nhiều service và bản sao.
- **Runtime payload inspection:** kiểm thực tế gateway, traces, event bus, destination và cache.

Không cần kiểm thử mọi tổ hợp vô hạn; lựa chọn tập ca bao phủ rủi ro cao, boundary và các thay đổi về policy có khả năng gây tác động lớn.

### 15.2. Mẫu test rủi ro nhất

~~~text
Given: client chỉ được dùng mục đích CUSTOMER_SUPPORT
And:   hồ sơ có trường internal_health_note nhạy cảm
When:  gọi GET /api/v2/support-tickets/{id}/summary
Then:  trả về đúng các trường thuộc allowlist
And:   không có internal_health_note trong response, logs, traces hay events
And:   yêu cầu chéo tenant bị từ chối
And:   purpose_policy_version được ghi nhận trong audit metadata
~~~

Test này nhắm thẳng vào rủi ro **thêm dữ liệu vào model rồi vô tình xuất qua response và hệ phụ trợ**, rất phổ biến khi microservices dùng chung DTO hoặc tự serialize entity.

## 16. Quy trình ra quyết định trước khi merge hoặc rollout

Mẫu quyết định theo luồng:

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi API / event"] --> B{"Có đổi trường, consumer, hành vi, retention hoặc data flow?"}
    B -->|"Không"| C["Contract test và review kỹ thuật"]
    B -->|"Có"| D["Lập data-flow diff và phân loại dữ liệu"]
    D --> E{"Có mục đích mới hoặc mở rộng phạm vi xử lý?"}
    E -->|"Có"| F["Review privacy: mục đích, điều kiện xử lý, thông báo, quyền, chia sẻ, DPIA nếu cần"]
    E -->|"Không"| G["Xác nhận minimization, quyền và vòng đời"]
    F --> G
    G --> H{"Kiểm soát và bằng chứng đã sẵn sàng?"}
    H -->|"Chưa"| I["Chỉnh thiết kế hoặc trì hoãn kích hoạt luồng mới"]
    H -->|"Rồi"| C
    C --> J["Canary + kiểm thực tế payload/destination"]
    J --> K["Rollout và theo dõi"]
~~~

Mục tiêu là để mỗi thay đổi có **người chịu trách nhiệm quyết định**. Kỹ thuật phát hiện luồng dữ liệu; nhóm sản phẩm xác nhận nhu cầu; bảo mật thiết kế kiểm soát; nhóm quyền riêng tư/pháp chế đánh giá điều kiện xử lý; data governance xác nhận retention và khả năng đáp ứng quyền.

### 16.1. Khi nào cần đánh giá tác động quyền riêng tư?

Đánh giá tác động có thể cần khi hoạt động xử lý thuộc trường hợp được quy định, hoặc khi thay đổi làm tăng rủi ro đáng kể, ví dụ dùng dữ liệu nhạy cảm, liên kết nhiều nguồn, xử lý quy mô lớn, đánh giá hành vi cá nhân hoặc chuyển giao rộng. Tiêu chí và nghĩa vụ cụ thể phụ thuộc quy định áp dụng, không thể suy ra chỉ từ việc tăng major version của API.

Hồ sơ đánh giá nên mô tả mục đích, sự cần thiết/tương xứng, loại dữ liệu, các bên nhận, bản sao, các rủi ro quyền riêng tư, biện pháp giảm thiểu và rủi ro còn lại; kết quả được phản ánh trong tài liệu thiết kế và rule thực thi.

## 17. Lỗi phổ biến và cách khắc phục

| Lỗi | Vì sao gây hại | Biện pháp |
| --- | --- | --- |
| Xem tăng version là đủ để hợp lệ hóa mục đích mới | Version chỉ thay đổi hợp đồng kỹ thuật. | Review riêng mục đích, điều kiện xử lý, minh bạch và quyền. |
| Thêm field mới vì “backward compatible” | Client cũ vẫn có thể nhận dữ liệu ngoài nhu cầu. | Projection theo mục đích, allowlist, negative tests. |
| Dùng default latest version | Client thiếu header có thể nhận schema giàu dữ liệu hơn. | Version được xác định rõ, fallback an toàn hoặc từ chối. |
| Để client tự khai purpose không xác thực | Có thể giả mạo mục đích để đọc dữ liệu. | Ràng buộc mục đích với danh tính, workflow và policy server. |
| Chỉ cấp OAuth scope rộng | Scope không chứng minh quyền trên từng record và mục đích. | Authorization theo actor, action, tenant, resource, purpose. |
| Thay đổi event schema mà bỏ qua subscriber | Bên nhận cũ có thể nhận trường nhạy cảm mới. | Inventory consumer, projection và purpose gate. |
| Chỉ dọn database nguồn khi sunset v1 | Còn dữ liệu trong cache, DLQ, warehouse hoặc đối tác. | Data lineage, retention, xóa/đối soát xuyên hệ thống. |
| Tự backfill dữ liệu cũ cho analytics v2 | Dữ liệu lịch sử có thể không đủ điều kiện cho mục đích mới. | Đánh giá cụ thể dữ liệu lịch sử và điều kiện xử lý. |
| Bật debug log toàn payload trong canary | Rò PII qua logging/tracing. | Schema logging tối thiểu, masking, tách quyền và thời hạn. |
| Rollback chỉ đổi code | Dữ liệu đã phát tán không tự quay về. | Chặn consumer, xử lý bản sao, kiểm quyền và theo dõi khắc phục. |
| Quên xóa dữ liệu ở service đã retired | Không đáp ứng quyền của chủ thể dữ liệu. | Inventory data store, migration ownership và test xóa end-to-end. |
| Đồng nhất contract version với purpose_policy_version | Mất dấu lịch sử quyết định và lý do truy cập. | Version hóa hai khái niệm và audit metadata riêng. |

## 18. Danh sách kiểm tra trước khi phát hành

- [ ] Đã xác định chủ sở hữu thay đổi, client, consumer và API contract mới.
- [ ] Có schema diff kèm danh mục trường dữ liệu, loại dữ liệu cá nhân và mức độ nhạy cảm.
- [ ] Đã xác định purpose hiện tại/mới; review mục đích hoặc thay đổi luồng dữ liệu khi cần.
- [ ] Đã đánh giá cơ sở/điều kiện xử lý, thông báo minh bạch và lựa chọn người dùng nếu áp dụng.
- [ ] API gateway và service kiểm quyền theo actor, tenant, tài nguyên, mục đích và hành động.
- [ ] Response/event/webhook chỉ chứa trường cần cho mục đích và client được phép; không serialize entity đầy đủ.
- [ ] Cơ chế version, cache key, fallback, deprecated/sunset/retired đã được tài liệu hóa.
- [ ] Tất cả consumer, queue, DLQ, cache, backup, log, warehouse, đối tác và bản xuất được kiểm kê.
- [ ] Có policy version, registry và bằng chứng phê duyệt cần thiết; không dùng version làm quyền ngầm định.
- [ ] Đã quyết định rõ có được xử lý dữ liệu lịch sử cho mục đích mới không; không backfill mặc định.
- [ ] Retention, yêu cầu truy cập/đính chính/xóa và khả năng propagating giữa dịch vụ đã được thiết kế.
- [ ] Contract tests, negative tests trường thừa, cross-tenant, purpose gate và end-to-end rights tests đạt yêu cầu.
- [ ] Có quan sát rollout, audit metadata tối thiểu, quy trình dừng luồng mới và rollback dữ liệu đã phát tán.
- [ ] Đã xem xét đánh giá tác động quyền riêng tư và cập nhật thông báo/quy trình cần thiết khi áp dụng.

## 19. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi 1.** Một nhóm thêm birth_date vào response v1 dưới dạng trường tùy chọn và nói không cần review vì đây là thay đổi backward-compatible. Nhận định này thiếu những bước nào?

*Gợi ý:* xem xét mục đích, client nhận dữ liệu, projection, log/cache và các quy tắc truy cập.

**Câu hỏi 2.** Tại sao client có scope customer.read vẫn không được mặc nhiên dùng dữ liệu khách hàng cho mục đích quảng cáo?

*Gợi ý:* phân biệt quyền API ở mức kỹ thuật với mục đích, điều kiện xử lý và quyền trên từng tài nguyên.

**Câu hỏi 3.** Một service nhận event v2 có thêm email dù code của service không sử dụng trường đó. Có thể kết luận không có chia sẻ dữ liệu bổ sung không?

*Gợi ý:* dữ liệu được truyền vào message broker, queue, DLQ, log và các bản sao.

**Câu hỏi 4.** Khi v1 đã ngừng hỗ trợ nhưng những raw events do v1 tạo vẫn còn ở data warehouse, quy trình xóa hoặc yêu cầu truy cập dữ liệu cá nhân phải làm gì?

*Gợi ý:* data lineage, tenant, mục đích, quyền, retention và hệ thống đích.

### Bài tập ứng dụng: thiết kế API v2 với mục đích mới

Hệ thống đặt lịch tư vấn có API v1 phục vụ tạo lịch hẹn và nhắc lịch. Nhóm sản phẩm muốn xây v2 để phân tích lý do hủy lịch và dự đoán khả năng quay lại. Đề xuất ban đầu là gửi toàn bộ ghi chú tư vấn, thời gian đặt lịch, tên người dùng, số điện thoại và lịch sử tương tác sang analytics-service.

Hãy thực hiện:

1. Vẽ data-flow hiện tại và data-flow dự kiến, gồm API, database, message broker, kho phân tích, log, đối tác nếu có.
2. Phân loại từng trường dữ liệu, xác định câu hỏi đo lường và lựa chọn trường tối thiểu cho mục đích mới.
3. Viết bảng diff giữa API v1 và v2, phân biệt thay đổi hợp đồng kỹ thuật và thay đổi mục đích.
4. Đề xuất một purpose policy riêng cho analytics và điều kiện kỹ thuật trước khi service được phép xử lý dữ liệu.
5. Chỉ rõ cách xử lý dữ liệu lịch sử, retention, quyền của chủ thể dữ liệu, các trường hợp phải đánh giá tác động.
6. Thiết kế tối thiểu sáu ca kiểm thử: client cũ, chéo tenant, purpose không được phép, trường nhạy cảm, replay message và yêu cầu xóa.
7. Xây kế hoạch canary, migration, sunset v1 và rollback nếu phát hiện gửi nhầm dữ liệu cho consumer mới.

**Tiêu chí đánh giá bài tập:** phương án giải thích được **vì sao phải xử lý dữ liệu**, chỉ lưu/gửi dữ liệu cần thiết, nêu đúng trách nhiệm của các service, tránh việc mở rộng quyền ngầm định qua phiên bản API, và có cách xác minh triển khai thực tế.

## 20. Kết luận

**API versioning** quản lý sự tiến hóa của hợp đồng kỹ thuật; **quản trị thay đổi mục đích** quyết định điều kiện xử lý dữ liệu cá nhân trong từng luồng nghiệp vụ. Hai hoạt động cần phối hợp chặt chẽ nhưng không thể thay thế nhau.

Một kiến trúc microservices tôn trọng Privacy by Design phải xác định rõ dữ liệu thu để làm gì, client nào được nhận những trường nào, mục đích nào được phép ở từng thời điểm, dữ liệu sẽ được chia sẻ/lưu giữ trong bao lâu, và cách thực thi quyền của chủ thể dữ liệu sau nhiều lần nâng cấp. Khi làm được điều đó, phát hành API mới có thể diễn ra có kiểm soát mà không âm thầm tạo ra mục đích xử lý hoặc phạm vi tiếp cận dữ liệu vượt nhu cầu.

