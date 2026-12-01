# Collect data – Thu thập dữ liệu có mục đích, tối thiểu và kiểm soát được

**Collect data (thu thập dữ liệu)** là giai đoạn dữ liệu được ghi nhận lần đầu từ người dùng, thiết bị, quy trình nghiệp vụ, hệ thống nội bộ hoặc nguồn bên ngoài để phục vụ một mục đích đã xác định. Dữ liệu có thể đến qua biểu mẫu, HTTP API, sự kiện, file upload, log, cảm biến, đối tác, đồng bộ hệ thống hoặc kết quả suy diễn. **Thu thập không chỉ là ghi vào database**: việc nhận, quan sát, ghi tạm, đưa vào queue, gửi tới bộ xử lý hoặc giữ trong telemetry đều có thể tạo ra hoạt động xử lý dữ liệu cần được quản trị.

Ví dụ, để gửi thông báo trạng thái đơn hàng, hệ thống có thể chỉ cần **mã đơn, kênh liên lạc đã được cho phép và tham chiếu người nhận**. Nếu cùng biểu mẫu yêu cầu ảnh giấy tờ, địa chỉ thường trú, nghề nghiệp, danh sách người thân và quyền truy cập vị trí liên tục mà không gắn được với chức năng cụ thể, việc bật encryption at rest sau đó **không làm các trường thu thập thừa trở nên cần thiết**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thuộc chương **Data lifecycle**, bài **Collect data** kết nối giai đoạn nhận dữ liệu với **kiểm kê, phân loại nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa, log, bản sao và dữ liệu kiểm thử**. Điểm xuất phát của data protection là **chọn đúng dữ liệu cần thu và đúng ranh giới xử lý**, không phải chỉ bảo vệ dữ liệu sau khi đã sao chép khắp hệ thống.

> **Nguyên tắc cốt lõi:** không thu một thuộc tính chỉ vì “có thể hữu ích trong tương lai”. Mỗi dữ liệu nhận vào phải có **mục đích cụ thể, nhu cầu cần thiết, nguồn phù hợp, người chịu trách nhiệm, quy tắc truy cập và vòng đời**. Nếu thiếu điều kiện bắt buộc để xử lý, hệ thống phải **từ chối, không lưu hoặc đưa vào vùng xử lý tạm có kiểm soát**, không âm thầm coi dữ liệu không rõ nguồn là hợp lệ.

## 1. Collect data nằm ở đâu trong vòng đời dữ liệu?

Một vòng đời dữ liệu điển hình gồm: **xác định nhu cầu → thu thập → phân loại và ghi nhận metadata → sử dụng → lưu giữ → chia sẻ → hiệu chỉnh → lưu trữ dài hạn hoặc xóa**. Các bước có thể lặp lại; một dữ liệu được nhận vào qua API hôm nay có thể được sao chép vào search index hoặc analytics vào ngày mai. Mỗi bước làm phát sinh rủi ro và quyền riêng.

~~~mermaid
flowchart LR
    PURPOSE["Xác định purpose, necessity, owner"] --> COLLECT["Thu thập có kiểm soát"]
    COLLECT --> VALIDATE["Xác minh nguồn, schema, chất lượng"]
    VALIDATE --> LABEL["Gắn category/label, provenance"]
    LABEL --> STORE["Lưu tối thiểu theo purpose"]
    STORE --> USE["Sử dụng có phân quyền"]
    USE --> SHARE["Chia sẻ đúng recipient và scope"]
    STORE --> RETAIN["Retention và hold review"]
    SHARE --> RETAIN
    RETAIN --> DISPOSE["Disposition và đối soát bản sao"]
    USE --> CORRECT["Correction và quality feedback"]
    CORRECT --> STORE
~~~

**Collect data** gồm cả quyết định **không thu**. Nếu người dùng chỉ cần xem thông tin chung, một giao diện có thể không cần tạo tài khoản. Nếu đã có thông tin xác thực về tình trạng giao hàng ở một dịch vụ có thẩm quyền, không nhất thiết hỏi lại người dùng rồi tạo thêm một bản copy.

### Phân biệt các động từ

| Hành động | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Observe/receive** | Hệ thống nhìn thấy hoặc nhận bytes, có thể chưa được chấp nhận | Reverse proxy đọc request có số liên hệ. |
| **Collect** | Chủ động nhận dữ liệu để phục vụ xử lý | API nhận contactRef nhằm gửi thông báo. |
| **Validate** | Kiểm tra schema, nguồn, tính đúng và quyền cần thiết | Xác thực tenant, kiểu dữ liệu và mục đích. |
| **Record/store** | Ghi dữ liệu vào nơi tồn tại sau request | Ghi địa chỉ giao hàng có thời hạn. |
| **Derive/infer** | Tạo thuộc tính mới từ dữ liệu đã có | Dự đoán mức độ ưu tiên ticket từ nội dung. |
| **Use/process** | Thực hiện thao tác nghiệp vụ trên dữ liệu | Gửi thông báo giao hàng. |
| **Share/disclose** | Đưa dữ liệu cho người nhận/hệ thống khác | Gửi trường cần thiết tới đơn vị giao nhận. |
| **Retain/dispose** | Giữ theo chính sách hoặc xử lý xóa khi đủ điều kiện | Xóa bản staging sau khi xử lý upload. |

Nhận request rồi trả lỗi vẫn có thể để lại thông tin trong **access log, trace, WAF log hoặc queue lỗi**. Do đó “chưa INSERT vào bảng” **không đủ** để khẳng định chưa có dữ liệu phát sinh.

## 2. Vì sao thu thập là điểm kiểm soát quan trọng nhất?

Một field không được thu sẽ không phải quản lý ở database, backup, export, AI pipeline, vendor, search index hoặc log của ứng dụng. Ngược lại, sau khi đã thu, dữ liệu có thể được nhân bản theo luồng nghiệp vụ và khó xác định đầy đủ nơi cần correction/deletion.

| Quyết định lúc thu | Hệ quả về sau |
| --- | --- |
| Không hỏi thông tin không cần | Giảm tập dữ liệu phải phân loại, bảo vệ và xóa. |
| Dùng reference/relay thay plaintext | Giảm số service có quyền đọc dữ liệu gốc. |
| Không ghi toàn bộ request body | Giảm bản copy trong log, trace và error monitoring. |
| Định nghĩa purpose cụ thể | Giúp kiểm tra reuse và chia sẻ ngoài mục đích. |
| Chỉ lấy subset dữ liệu từ partner | Giảm phạm vi trách nhiệm và nguy cơ third-party data. |
| Gắn source/policy/version ngay tại ingress | Có thể truy vết nơi phát sinh, hiệu chỉnh và retention. |
| Gắn retention trigger theo record class | Tránh giữ dữ liệu “cho tiện” không có điểm kết thúc. |
| Xử lý unknown field theo allowlist | Tránh lộ dữ liệu mới sau schema changes. |

**Data minimization** không chỉ là tối thiểu hóa kích thước payload. Nó còn bao gồm **số chủ thể**, số lần lấy mẫu, tần suất thu, độ chính xác, thời gian theo dõi, số nguồn, độ chi tiết, số bản sao và thời hạn.

## 3. Khung quyết định trước khi mở thêm một trường thu thập

Trước mỗi field, đưa ra một **collection decision** có thể review:

1. **Purpose:** mục đích đã được chấp thuận là gì, người dùng nhận được giá trị nào?
2. **Necessity:** có thực sự cần field này để hoàn thành tác vụ đó không?
3. **Less intrusive alternative:** có thể dùng reference, aggregate, token hoặc dữ liệu sẵn có từ SoR thay không?
4. **Data class:** category/label, mức nhạy cảm, liệu có dữ liệu liên quan bên thứ ba hoặc trẻ em không?
5. **Source/provenance:** ai cung cấp, có đáng tin, trực tiếp hay gián tiếp?
6. **Lawful processing conditions:** căn cứ và nghĩa vụ nào áp dụng, ai đã review? Không tự suy mọi trường đều dựa trên consent.
7. **Transparency/choice:** có cần thông báo hoặc cơ chế lựa chọn/withdrawal theo bối cảnh áp dụng?
8. **Action/recipient:** service nào dùng, ai được truy cập hoặc chia sẻ?
9. **Retention:** giữ trong bao lâu theo trigger, có cần bản tạm hay lịch xóa?
10. **Evidence:** policyRef, owner, schema version, test và tiêu chí chứng minh dữ liệu không thừa.

### Kết quả quyết định

| Kết quả | Khi nào |
| --- | --- |
| **COLLECT_REQUIRED** | Field trực tiếp cần cho nhiệm vụ đã duyệt, không có cách ít xâm phạm hơn hợp lý. |
| **COLLECT_OPTIONAL** | Chức năng bổ sung rõ ràng; từ chối không chặn dịch vụ chính khi không có lý do phù hợp. |
| **DERIVE_MINIMAL_VALUE** | Chỉ cần trạng thái/tổng hợp thay vì raw input. |
| **USE_EXISTING_REFERENCE** | SoR đã có thông tin; truy cập qua action API hoặc scoped reference. |
| **DO_NOT_COLLECT** | Không chứng minh được nhu cầu hoặc mục đích không phù hợp. |
| **PENDING_REVIEW** | Thiếu xác định nguồn, category, căn cứ xử lý hoặc handling plan. |

Không dùng câu “sẽ dùng cho mục đích cải thiện dịch vụ” như một **giấy phép vô hạn** để thu mọi thứ. Cần cụ thể hóa thành dữ liệu nào, xử lý nào, kết quả nào và tiêu chí nào chứng minh giá trị.

## 4. Data inventory cho giai đoạn thu thập

Một inventory tốt không chỉ liệt kê tên bảng sau khi dữ liệu đã được lưu, mà còn ghi **điểm nhập (ingress) và những bản tạm có thể phát sinh**.

| Asset/field | Nguồn | Purpose minh họa | Category/label | Quyết định |
| --- | --- | --- | --- | --- |
| orderRef | Order service SoR | Tra cứu giao hàng | Transaction / INTERNAL | Dùng reference. |
| deliveryStatus | Order service SoR | Hiển thị tiến độ | Transaction / INTERNAL | Đọc theo scope; không hỏi lại người dùng. |
| customerPhone | Customer contact SoR | Thông báo giao hàng | Contact / CONFIDENTIAL | Ưu tiên contact relay/token. |
| deliveryAddress | Người đặt hoặc SoR | Giao hàng | Location/contact / CONFIDENTIAL | Chỉ thu độ chi tiết cần giao, theo thời điểm. |
| identityDocument | Tài liệu người dùng | Xác minh tác vụ cụ thể | ID / RESTRICTED | Chỉ khi bắt buộc và có workflow riêng. |
| supportMessage | Người dùng | Giải quyết ticket | Unstructured / cần kiểm tra nội dung | Giới hạn độ dài, hướng dẫn không nhập thông tin thừa. |
| rawRequestBody | API gateway | Debug thông thường | Có thể chứa mọi category | Không log raw; dùng metadata lỗi. |
| devicePreciseLocation | Thiết bị | Hiển thị điểm nhận gần | Precise location / nhạy cảm | Ưu tiên vị trí gần đúng, lấy khi cần và không lưu nếu không cần. |
| analyticsEvent | Ứng dụng | Hiểu lỗi chức năng | Telemetry / đánh giá category | Chỉ sự kiện/thuộc tính allowlisted. |
| uploadFile | Người dùng/đối tác | Đính kèm chứng cứ hỗ trợ | UNKNOWN cho tới khi kiểm tra | Private staging, scan và phân loại trước khi phát hành. |

**Label minh họa** trong bảng không phải một chuẩn áp dụng tự động. Doanh nghiệp phải dùng **label vocabulary và handling policy được duyệt**, đồng thời xác định loại thông tin theo nội dung thật, không chỉ theo tên field.

### Không quên các trường ẩn

Cookie identifiers, IP, user-agent, device tokens, file name, EXIF, object path, geotags, request headers, tracing baggage, CRM custom fields và nội dung tự do cũng có thể là dữ liệu liên kết tới cá nhân. Cần đưa chúng vào inventory với **nguồn, mục đích và vòng đời**, không loại khỏi scope chỉ vì không xuất hiện trong DTO chính.

## 5. Data minimization theo sáu chiều

| Chiều giảm thiểu | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Field set** | Có cần đủ mọi cột? | Chỉ cần deliveryStatus, không cần cả customerProfile. |
| **Granularity/precision** | Có cần chi tiết đến mức này? | Quận/khu vực thay GPS chính xác khi chỉ tìm vùng phục vụ. |
| **Population** | Có cần mọi khách hàng? | Chỉ cohort được duyệt cho một nghiên cứu cụ thể. |
| **Frequency** | Có cần đo liên tục? | Lấy vị trí một lần khi người dùng mở tính năng tìm điểm nhận, không theo dõi nền. |
| **Duration** | Có cần giữ sau khi tác vụ hoàn tất? | Không lưu raw OCR text nếu đã tạo trạng thái xác minh đủ dùng. |
| **Recipients/copies** | Bao nhiêu service thực sự cần giá trị? | Contact relay thay cấp plaintext cho mỗi microservice. |

### Một bài toán thiết kế cụ thể

Hệ thống muốn hiển thị **“địa điểm nhận hàng gần tôi”**. Phương án thu GPS chính xác mỗi 5 giây và giữ lịch sử 90 ngày có thể vượt nhu cầu. Một thiết kế ít thu hơn có thể **xin quyền vị trí khi người dùng chọn tính năng**, dùng tọa độ trong phiên hoặc khu vực ước lượng để tính danh sách gần nhất, **không ghi raw location vào analytics** nếu không cần.

Kết quả tối thiểu không có nghĩa chất lượng luôn thấp. Hãy đánh giá **độ chính xác thực sự cần cho chức năng** và tính toán gần nguồn/thiết bị khi có thể.

## 6. Xác định purpose, điều kiện xử lý và trách nhiệm

**Purpose** mô tả việc dữ liệu được sử dụng để làm gì. **Lawful basis/điều kiện pháp lý áp dụng** là câu hỏi khác, được xác định theo loại thông tin, bối cảnh, vai trò tổ chức và pháp luật liên quan. Không dùng một cờ consent làm sự thay thế cho toàn bộ phân tích pháp lý.

| Mục đích | Dữ liệu cần xét | Thiết kế ranh giới |
| --- | --- | --- |
| **ORDER_FULFILLMENT** | Địa chỉ giao hàng và contact channel | Chỉ giao theo đơn đang hoạt động; giới hạn đối tác giao nhận. |
| **SUPPORT_CASE_RESOLUTION** | TicketRef, issueType, thông tin liên quan | Agent được giao, free text được nhắc tránh PII không cần. |
| **ACCOUNT_SECURITY** | Tín hiệu xác thực/hoạt động cần thiết | Dữ liệu riêng với marketing và reporting; phân quyền hẹp. |
| **BILLING_RECORDKEEPING** | Hồ sơ giao dịch theo nghĩa vụ | Retention theo record class; không mặc định mở cho analytics. |
| **PRODUCT_ANALYTICS** | Event/metric được duyệt | Không dùng request body/raw profile nếu aggregate đủ. |
| **MARKETING_COMMUNICATION** | Kênh liên hệ và preference theo điều kiện áp dụng | Ranh giới mục đích riêng, không reuse contact cho delivery vô hạn. |
| **INCIDENT_INVESTIGATION** | Evidence cụ thể, có thời hạn và thẩm quyền | Scoped access và audit; không bật full telemetry vĩnh viễn. |

### Cách lưu bằng chứng quyết định

Thay vì chỉ lưu chuỗi “user accepted”, cần record **policyRef, purposeRef, thông báo/phiên bản phù hợp, nguồn lựa chọn, thời điểm và phạm vi** khi pháp luật/chính sách yêu cầu. Dữ liệu quyết định này cũng cần được tối thiểu hóa và bảo vệ; không tạo kho lựa chọn chứa toàn bộ raw payload.

**Không áp dụng một khẳng định pháp lý cứng cho mọi quốc gia.** Nếu hệ thống nhiều vùng hoặc đối tượng thuộc trường hợp đặc biệt, cần review quy định áp dụng trước khi mở rộng collection.

## 7. Thu thập trực tiếp khác thu thập gián tiếp

| Nguồn | Ví dụ | Các câu hỏi bổ sung |
| --- | --- | --- |
| **Trực tiếp từ người dùng** | Form địa chỉ, upload chứng cứ, support message | Người dùng có hiểu purpose, field và hệ quả nếu không cung cấp? |
| **Từ thiết bị/browser** | Vị trí, telemetry, identifier | Quyền thiết bị, tần suất, dữ liệu thu ở nền, cơ chế tắt. |
| **Từ hệ thống nội bộ** | Order status, CRM accountRef | Đúng SoR? Có đang tạo bản copy thừa? |
| **Từ đối tác** | Delivery update, payment status | Quyền chia sẻ của đối tác, purpose, tenant, field scope, provenance. |
| **Từ nguồn công khai** | Dữ liệu doanh nghiệp/địa điểm công khai | Công khai không đồng nghĩa được tự do kết hợp/phân tích mọi mục đích. |
| **Suy diễn bằng mô hình** | Ticket priority, risk score | Dữ liệu đầu vào, độ tin cậy, provenance, tác động và thời hạn sử dụng của kết quả. |

### Data provenance

Một contact channel do khách tự cập nhật khác với số điện thoại từ đối tác đã cũ. Khi thu gián tiếp, phải biết **nguồn, thời điểm quan sát, căn cứ chia sẻ, phép biến đổi, version và mức tin cậy**, để thực hiện correction và đánh giá khả năng sử dụng.

Không tự hợp nhất hai nguồn vì có cùng tên hoặc gần giống email; cần **identity resolution** và xử lý sai lệch phù hợp, tránh ghi nhầm dữ liệu cá nhân của người này sang hồ sơ người khác.

## 8. Thiết kế biểu mẫu theo nguyên tắc privacy by design

Giao diện là ranh giới đầu tiên giữa người dùng và hệ thống. Câu hỏi trong form nên xuất hiện **đúng thời điểm cần thông tin**, thay vì tạo hồ sơ dài ngay ở lần đầu truy cập.

### Những cách làm nên ưu tiên

- **Progressive disclosure:** chỉ hiển thị field khi người dùng chọn chức năng cần đến nó.
- **Contextual explanation:** giải thích ngắn vì sao cần trường và nó được dùng cho tác vụ nào.
- **Truly optional fields:** đánh dấu tùy chọn đúng thực tế; không để mặc định “optional” nhưng API lại từ chối nếu bỏ trống.
- **Data type minimization:** không dùng free-text cho mọi thứ nếu enum/yes-no có thể đáp ứng.
- **Safe defaults:** không bật mặc định việc chia sẻ rộng, gửi marketing hoặc thu vị trí nền khi không có cơ sở phù hợp.
- **Separate purposes:** không gộp nhiều mục đích độc lập vào một ô chọn khiến người dùng không thể phân biệt.
- **User correction:** cho xem và sửa thông tin trước khi gửi nếu phù hợp, tránh phải lưu nhiều bản lỗi.
- **Avoid unnecessary repetition:** nếu đã có contactRef qua service phù hợp, không bắt người dùng nhập lại plaintext.

### Ví dụ form giao hàng

| Trường đề xuất | Quyết định | Lý do |
| --- | --- | --- |
| orderRef | Từ context server, không cần người dùng gõ | Tránh nhập nhầm và phân quyền theo object. |
| deliveryAddress | Thu khi cần địa chỉ cụ thể | Cần cho giao hàng tới điểm nhận. |
| preferredTimeWindow | Tùy chọn nếu dịch vụ hỗ trợ | Giúp lịch giao nhưng không bắt buộc mọi trường hợp. |
| contactChannelRef | Dùng contact reference đã xác thực | Tránh nhân bản số điện thoại. |
| identityDocumentScan | Không có trên form mặc định | Chỉ đưa vào workflow riêng nếu có lý do phù hợp. |
| marketingPreferences | Tách khỏi hoàn tất đơn | Không dùng hoàn thành đơn để ép mục đích khác. |
| backgroundGPS | Không thu mặc định | Không cần liên tục để giao một đơn. |

Một helper text “vui lòng không nhập số giấy tờ hoặc thông tin nhạy cảm không liên quan” có thể giảm dữ liệu thừa trong supportMessage; nhưng **không đủ thay cho lọc/giới hạn phía server**.

## 9. API ingress: allowlist và chống over-collection

Trong HTTP API, một lỗi phổ biến là nhận JSON bất kỳ rồi bind trực tiếp vào entity chứa nhiều thuộc tính nội bộ. Điều này vừa tạo nguy cơ **mass assignment** vừa cho phép client đưa thêm PII/secret mà hệ thống không kiểm soát được.

### Request xấu về thiết kế

~~~json
{
  "orderRef": "ORD-204",
  "deliveryAddress": "<address>",
  "customerPhone": "<plaintext-phone>",
  "customerIdentityNumber": "<identity-number>",
  "isVerified": true,
  "tenantRef": "another-tenant",
  "internalRiskScore": 999,
  "debugRequestBody": "<sensitive-free-text>"
}
~~~

Không dùng field client-provided isVerified, tenantRef hoặc internalRiskScore làm bằng chứng quyền. Chúng phải được lấy từ hệ thống có thẩm quyền nếu nghiệp vụ thực sự cần.

### Contract an toàn hơn

~~~json
{
  "deliveryAddress": {
    "line1": "12 Test Street",
    "districtCode": "TEST-DISTRICT",
    "regionCode": "TEST-REGION"
  },
  "preferredTimeWindowRef": "AFTERNOON"
}
~~~

OrderRef và tenant được suy từ **authenticated route/resource context**, không tùy tiện từ body. Để tránh thu thêm dữ liệu qua unknown JSON paths, backend áp dụng **allowlist fields, strict deserialization hoặc validation rule**. Unknown field có thể dẫn tới 4xx, không silently persist vào một JSON blob “để tiện phân tích”.

**Chỉ ẩn input trên UI không phải bảo vệ collection.** API, SDK, mobile client, webhook và các endpoint cũ vẫn có thể gửi field; ràng buộc phải thực thi ở server/ingress gateway.

## 10. Input validation khác kiểm tra tính cần thiết và quyền xử lý

Một số điện thoại có regex hợp lệ **không chứng minh hệ thống cần thu nó**. Một email đúng định dạng có thể thuộc người khác. Một tập file upload có MIME đúng vẫn có thể chứa giấy tờ ngoài mục đích.

| Loại kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Structural validation** | Dữ liệu đúng kiểu/schema/độ dài? | Enum hợp lệ, không vượt kích thước request. |
| **Business validation** | Dữ liệu phù hợp trạng thái quy trình? | Chỉ đổi địa chỉ khi đơn chưa giao. |
| **Authorization** | Principal có quyền submit đối với resource? | Chỉ chủ đơn hoặc agent được phân công. |
| **Purpose/necessity** | Field có được phép thu cho tác vụ? | Không nhận ID document trong form bình luận. |
| **Provenance/trust** | Ai đưa dữ liệu, nguồn có đáng tin? | Payment status chỉ từ provider được xác thực. |
| **Classification/handling** | Nếu phát hiện dữ liệu nhạy cảm, xử lý ra sao? | File UNKNOWN vào private staging. |
| **Quality/freshness** | Giá trị có còn hợp thời và đủ chính xác? | Contact được xác minh ở thời điểm phù hợp. |

### Quy tắc xác thực

1. **Reject unknown fields** với contract có cấu trúc chặt hoặc quarantine dữ liệu chưa rõ khi có yêu cầu nghiệp vụ chính đáng.
2. **Limit string lengths, list counts, request size, upload size, nesting depth** để giảm over-collection và DoS.
3. **Normalize có kiểm soát** (Unicode, timezone, whitespace) nhưng không thay đổi ý nghĩa nghiệp vụ tùy tiện.
4. **Không ghi raw request body khi validation failed**; log reasonCode, field path hợp lệ và requestRef cần thiết.
5. **Không tự tin dữ liệu “đã validated = không nhạy cảm”**; validation khác phân loại.
6. **Không mặc định sửa nội dung lạ thành giá trị trống rồi coi hợp lệ**, vì dễ che giấu sai lệch hoặc bỏ sót input quan trọng.

## 11. Classification và labeling ngay khi dữ liệu đi vào

Nhãn từ nguồn có thể giúp routing, nhưng **nhãn do client tự gửi không phải thông tin đáng tin**. Hệ thống cần kết hợp schema/field category, nguồn đã xác minh và content inspection khi phù hợp.

### Ví dụ

| Dữ liệu nhận | Initial handling | Điều kiện phát hành |
| --- | --- | --- |
| orderRef từ route đã được xác thực | Transaction metadata | Kiểm tra quyền order trước khi dùng. |
| contactPhone ở API workflow hợp lệ | Contact/CONFIDENTIAL theo registry | Chỉ người/service cần dùng, áp masking hoặc relay. |
| supportMessage chứa text tự do | Unstructured/PENDING_REVIEW theo policy | Quét dữ liệu thừa/secret và tối thiểu hóa log. |
| PDF scan giấy tờ | RESTRICTED hoặc UNKNOWN_REVIEW theo chính sách | Private staging, scan, purpose/owner xác minh. |
| Analytics event mới | UNKNOWN field scope | Không publish vào shared analytics trước review. |
| Partner status message | Business event + provenance | Xác minh chữ ký/identity/tenant và event schema. |

**Unknown không tự là PUBLIC.** Với một hệ thống dùng nhiều phiên bản label vocabulary, consumer không hiểu nhãn mới phải áp handling an toàn hoặc chặn đến khi tương thích.

### Label version và correction

Khi dữ liệu được phân loại lại hoặc phát hiện thông tin nhạy cảm trong free text, cần chuyển thay đổi tới **quyền truy cập, masking, copy lineage và retention review**. Không tự hạ nhãn vì một scanner không phát hiện pattern.

## 12. Thu thập qua file upload và nội dung phi cấu trúc

File upload có thể chứa lượng thông tin vượt xa những gì form hiển thị: PDF embedded text/annotations, ảnh EXIF/GPS, OCR text, metadata tên tác giả, tài liệu đính kèm bên trong ZIP hoặc dữ liệu nhạy cảm xuất hiện trong comment.

### Quy trình an toàn

1. Người gửi xác thực và có **quyền upload** cho đúng resource/purpose.
2. Giới hạn **file type, size, số file, nesting depth** theo policy.
3. Dùng **private staging**; không công bố object/read link trước kiểm tra phù hợp.
4. Kiểm tra file signature/MIME, malware nếu cần, content category/label và hỗ trợ định dạng.
5. Nếu scan không đọc được (encrypted archive, unsupported), **UNKNOWN/REVIEW**, không coi sạch.
6. Chỉ phát hành file/derived preview khi đủ điều kiện; không dùng scan PASS của version cũ.
7. Xử lý OCR, thumbnails, temp, queue và logs như **bản sao có lineage, quyền và retention**.
8. Dọn upload bỏ dở/orphaned multipart theo lifecycle.

**Hệ thống không nhất thiết cần giữ tài liệu gốc sau khi đã hoàn thành một bước xác minh**. Nếu nghiệp vụ chỉ cần kết quả xác minh và pháp lý không yêu cầu giữ ảnh, hãy đánh giá **không lưu lâu raw image/OCR** và bảo vệ dấu vết quyết định ở dạng tối thiểu.

## 13. Thu thập qua event, queue và CDC

Dữ liệu không chỉ vào hệ thống qua biểu mẫu. **Event-driven architecture** có thể vô tình biến một sự kiện nhỏ thành bản sao của toàn bộ entity:

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "orderRef": "ORD-204",
  "newStatus": "SHIPPED",
  "customerProfile": {
    "fullName": "<name>",
    "phone": "<phone>",
    "address": "<address>"
  },
  "fullSupportHistory": "<unnecessary-context>"
}
~~~

Nếu consumer chỉ cần biết trạng thái giao, payload tối thiểu hơn:

~~~json
{
  "eventId": "evt-opaque-17",
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 3,
  "orderRef": "ORD-204",
  "newStatus": "SHIPPED",
  "occurredAt": "2026-11-30T08:00:00Z",
  "sourceRevision": 42
}
~~~

Giá trị ví dụ không liên quan người thật. Event cần **source identity, tenant binding hoặc cơ chế routing tin cậy, purpose và schema version** ở nơi phù hợp; không tin payload không xác thực. Một event hợp lệ khi phát có thể bị xử lý lại sau khi quyền hoặc trạng thái dữ liệu thay đổi, cần thiết kế retry/replay/retention.

### CDC và data lake ingestion

Change Data Capture có thể nhân bản cả bảng, gồm trường mới và data labels không được truyền đủ. Nếu analytics chỉ cần số lượng đơn theo trạng thái, **không đồng bộ raw contact/ID documents vào data lake**. Dùng field allowlist, source views, event minimization và policy kiểm soát schema drift.

Dead-letter queue (DLQ), replay buffer và tracing cần kiểm soát **TTL, thông tin trong payload và quyền đọc**, vì chúng có thể giữ bản event raw dù consumer chính đã ngừng xử lý.

## 14. Thu thập telemetry, logs và dữ liệu hành vi

Telemetry phục vụ quan sát hệ thống có thể tạo một kho riêng gồm userRef, IP, request path, deviceId, hành vi click, sessionRef, query strings và error stack traces.

### Thiết kế event có ý thức về minimization

| Trường | Câu hỏi trước khi thu | Phương án |
| --- | --- | --- |
| fullUrl | Query có chứa access token hoặc PII không? | Ghi route template, loại query string. |
| requestBody/responseBody | Có thật cần cho quan sát chung? | Không log raw; dùng status, duration, errorCode. |
| userRef | Có cần phân tích theo cá nhân? | Scoped pseudonym hoặc chỉ aggregate khi đủ. |
| preciseLocation | Có phục vụ telemetry không? | Không thu; dùng region mức đủ nếu được duyệt. |
| deviceId | Có thật cần nhận diện thiết bị dài hạn? | Session-scoped token hoặc bỏ. |
| eventName | Có cần mọi thao tác click? | Allowlist các sự kiện phục vụ mục tiêu cụ thể. |
| errorMessage | Có chứa input người dùng/secret? | Structured code, scrub và review SDK. |
| traceBaggage | Có chèn user email/phone không? | Chỉ correlationRef không có payload. |

### Ví dụ structured log

~~~json
{
  "event": "delivery_address_update_rejected",
  "correlationRef": "req-opaque-41",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "resultCode": "FIELD_NOT_ALLOWED",
  "policyRef": "DELIVERY_ADDRESS_COLLECTION@2",
  "durationMs": 12
}
~~~

Không log địa chỉ hoặc cả body để giải thích lỗi. **Ngay cả correlationRef cũng có thể liên kết gián tiếp**; đặt quyền và retention phù hợp. Nếu dùng dịch vụ observability bên ngoài, đó là **recipient** có scope và trách nhiệm xử lý riêng.

### Sampling khác thu toàn bộ rồi lọc

Giảm sampling rate ở collector có thể giảm bản được lưu, nhưng nếu agent/SDK đã gửi toàn bộ raw event tới bên thứ ba trước khi sampling thì rủi ro vẫn phát sinh. Ưu tiên **lọc và tối thiểu hóa tại nguồn/thiết bị hoặc trusted ingress**, trước khi egress.

## 15. Thu thập dữ liệu của người khác và dữ liệu không mong muốn

Người dùng có thể gửi dữ liệu về **người thân, đồng nghiệp, người nhận hàng hoặc bên thứ ba**, hoặc dán thông tin nhạy cảm vào free text dù ứng dụng không hỏi.

### Một số biện pháp

- Chỉ yêu cầu thông tin người nhận **thực sự cần để thực hiện dịch vụ**; tránh hỏi thuộc tính cá nhân không liên quan.
- Với chức năng mời thành viên, ưu tiên **invitation reference/luồng người được mời tự cung cấp dữ liệu** khi phù hợp.
- Không tự tạo hồ sơ chi tiết về một người chỉ vì có số điện thoại trong ghi chú.
- Xem xét thông báo, thẩm quyền cung cấp và điều kiện xử lý phù hợp với trường hợp dữ liệu bên thứ ba.
- Với free text, có hướng dẫn không gửi secrets/ID không cần, quét/giới hạn và quy trình xử lý thông tin bị gửi nhầm.
- Nếu nhận dữ liệu ngoài schema và mục đích, **không âm thầm tái sử dụng cho analytics hoặc AI training**.

Không phải thông tin bên thứ ba nào cũng được phép xóa ngay nếu thuộc hồ sơ nghiệp vụ đang phải giữ; cần xét **record class, nghĩa vụ và phạm vi**. Tuy nhiên không lấy khả năng có nghĩa vụ giữ làm lý do thu tràn lan.

## 16. Minh bạch với người cung cấp dữ liệu ngay tại điểm thu

Người cung cấp nên hiểu **đang đưa loại thông tin nào cho ai, mục đích nào, có bắt buộc hay không, hệ quả nếu không cung cấp và có lựa chọn nào** theo bối cảnh quy định áp dụng. Minh bạch không chỉ là một liên kết chính sách dài ở cuối trang.

### Thiết kế thông báo theo ngữ cảnh

| Thành phần | Ví dụ trong form hỗ trợ | Mục tiêu |
| --- | --- | --- |
| **Mục đích cụ thể** | “Thông tin này được dùng để xử lý yêu cầu hỗ trợ mã T-204.” | Người dùng biết tác vụ. |
| **Lý do cần trường** | “Mã đơn giúp kiểm tra đúng giao dịch liên quan.” | Giải thích necessity. |
| **Trường bắt buộc/tùy chọn** | “Đính kèm ảnh chỉ khi cần minh họa lỗi.” | Tránh thu file không cần. |
| **Cảnh báo free text** | “Không nhập mật khẩu hoặc giấy tờ không liên quan.” | Giảm thông tin gửi nhầm. |
| **Recipient** | “Một số dữ liệu cần thiết có thể được chuyển cho đơn vị giao nhận được chỉ định.” | Tránh chia sẻ ngoài mong đợi. |
| **Retention/rights information** | Tham chiếu thông tin lưu giữ và cách thực hiện quyền theo quy định | Tạo đường tìm hiểu và yêu cầu có thẩm quyền. |
| **Choice/preferences** | Chọn kênh liên hệ nếu dịch vụ hỗ trợ | Tránh thu hoặc dùng kênh không cần. |

**Đừng tạo màn hình thông báo mơ hồ** “chúng tôi có thể dùng mọi thông tin để cải thiện trải nghiệm” rồi lấy đó làm bằng chứng cho mục đích khác. Một thông báo tốt dùng **ngôn ngữ phù hợp chức năng, lượng dữ liệu và người nhận**.

### Hệ quả của lựa chọn

Nếu trường thật sự tùy chọn, người dùng bỏ trống phải vẫn hoàn thành chức năng nền tảng. Nếu bắt buộc vì chức năng không thể chạy thiếu dữ liệu (ví dụ cần địa chỉ cụ thể cho giao tận nơi), giải thích đúng điều kiện đó. Không gắn tùy chọn marketing như trường bắt buộc cho một tác vụ giao hàng trừ khi có căn cứ riêng phù hợp.

## 17. Consent, preference và withdrawal không phải một cờ duy nhất

Trong một số hoạt động, **consent** có thể là cơ sở/điều kiện phù hợp; ở hoạt động khác, tổ chức có thể sử dụng một căn cứ khác theo khuôn khổ áp dụng. **Không nên thiết kế mọi luồng dữ liệu phụ thuộc một boolean consent=true**, cũng không suy người dùng có consent thì được thu vô hạn.

| Thành phần | Ví dụ | Yêu cầu thiết kế |
| --- | --- | --- |
| **Purpose-specific choice** | Nhận thông báo khuyến mại | Tách khỏi thông báo giao dịch cần thiết. |
| **Notice/version reference** | Người dùng được cung cấp thông tin nào khi quyết định? | Ghi version/effective time khi cần. |
| **Decision provenance** | Web form, app setting hay API do chủ thể có thẩm quyền? | Xác thực nguồn; chống giả mạo choice. |
| **Effective scope** | Kênh email hay push, loại chiến dịch | Không coi một lựa chọn là cho mọi kênh. |
| **Withdrawal/restriction** | Tắt tiếp thị cho các luồng phụ thuộc lựa chọn đó | Dừng thu mới và xử lý dữ liệu/bản sao phù hợp policy. |
| **Retention exception** | Hồ sơ giao dịch vẫn phải giữ theo nghĩa vụ độc lập | Phân tách mục đích/căn cứ, không xóa trái nghĩa vụ. |

**Rút một lựa chọn không nhất thiết xóa mọi hồ sơ ở mọi mục đích**, nhưng thường phải làm cho hệ thống đánh giá lại hoạt động thu thập và sử dụng tiếp theo thuộc lựa chọn đó. Cần phân biệt **dừng collection, dừng use, thu hồi chia sẻ và disposition**, không gộp thành một thao tác cơ sở dữ liệu.

Không lấy việc người dùng tiếp tục lướt trang làm bằng chứng chung rằng mọi dạng tracking/thu thập đều có cơ sở hợp lệ; yêu cầu cụ thể phụ thuộc khuôn khổ áp dụng và thiết kế lựa chọn đã được review.

## 18. Provenance, trust level, freshness và correction

Khi một dữ liệu được thu, cần biết **nó đến từ đâu và khi nào**, để đánh giá có thể dùng cho quyết định nào. Một field đúng định dạng nhưng **sai nguồn hoặc đã cũ** có thể gây thiệt hại.

### Những thuộc tính provenance đáng ghi

- **sourceType và sourceRef:** user, authenticated partner, verified SoR, device, import, inference.
- **collectionEventRef:** lần nhận cụ thể, không nhất thiết log raw request.
- **observedAt và effectiveAt:** thời điểm nhận và thời điểm giá trị có hiệu lực (nếu có).
- **schemaVersion và sourceRevision:** hợp đồng/cập nhật nào tạo dữ liệu.
- **transformationRef:** đã normalize, mask, derive hoặc OCR như thế nào.
- **confidence/verificationState:** có được xác nhận, chưa xác minh hay do model dự đoán.
- **purposeRef/dataCategoryRef:** vì sao nhận và thuộc nhóm nào.
- **correctionAuthorityRef:** nơi có thẩm quyền sửa hoặc bác bỏ giá trị.

### Hai nguồn xung đột

Ví dụ khách hàng cập nhật địa chỉ ở account service nhưng một integration partner gửi lại địa chỉ giao hàng đã cũ. Không nên chọn theo “bản đến cuối” nếu dữ liệu có **validity window và source authority khác nhau**. Cần mô hình **SoR, expectedRevision, event time và conflict resolution** theo nghiệp vụ.

### Tránh over-collection vì muốn đối soát

Không cần lưu toàn bộ lịch sử thô của mọi địa chỉ chỉ để biết địa chỉ giao đơn hiện hành. Có thể giữ **current value, sourceRevision và audit metadata tối thiểu** trong khi phiên bản phục vụ nghĩa vụ lưu riêng được quản lý theo record class.

## 19. Kiến trúc tham chiếu: collection gateway có policy

~~~mermaid
flowchart TD
    C["User / device / partner / internal event"] --> AUTH["Trusted ingress: AuthN, source & tenant binding"]
    AUTH --> SCOPE["Purpose, legal/choice conditions, field and row allowlist"]
    POLICY["Approved collection policy registry"] --> SCOPE
    SRC["SoR, provenance, category and label registry"] --> SCOPE
    SCOPE --> DEC{"ACCEPT / REJECT / REVIEW"}
    DEC -->|REJECT| STOP["Không ghi payload; audit metadata tối thiểu"]
    DEC -->|REVIEW| STAGING["Private limited staging, owner & TTL"]
    STAGING --> SCAN["Scan/verify unknown content"]
    SCAN --> RECHECK["Re-evaluate source, purpose, classification"]
    RECHECK --> DEC
    DEC -->|ACCEPT| VALIDATE["Schema, size, quality and business validation"]
    VALIDATE --> MIN["Drop surplus fields, token/relay/derive minimal value"]
    MIN --> TAG["Record provenance, label, policy version, retention trigger"]
    TAG --> STORE["Authorized SoR / scoped data store"]
    STORE --> USE["Access-controlled use / limited recipient"]
    STORE --> LIFE["Copy lineage, retention, correction, disposition"]
    VALIDATE -->|Invalid| STOP
    STORE --> AUDIT["Metadata-only audit & metrics"]
~~~

### Những bảo đảm cần triển khai

1. **Không có đường bypass** cho mobile API cũ, import file, webhook hoặc worker nền.
2. **Policy registry có version và owner**, không sử dụng rule chưa phê duyệt.
3. **Tenant, principal, purpose, label và source authority** đến từ nguồn đáng tin.
4. **REVIEW staging không phải nơi dùng dữ liệu như production**; có hạn lưu, quyền và cleanup.
5. **Không log raw payload** ở các nút REJECT/SCAN/exception.
6. **ACCEPT không đồng nghĩa cấp quyền xuất/chia sẻ**, các hành động đó có policy riêng.
7. **Copy lineage và retention** bắt đầu từ khi dữ liệu được ghi, không đợi cuối dự án.

Nếu file rất lớn hoặc event stream tốc độ cao, có thể phân luồng kiểm tra bất đồng bộ; tuy nhiên **đầu ra rủi ro cao không được phát hành trước khi kiểm tra cần thiết hoàn tất**.

## 20. Policy-as-data: ràng buộc trường và vòng đời ngay khi thu

YAML sau là **mô hình phục vụ thiết kế học thuật**, không phải định dạng chuẩn của Spring Boot, cloud IAM hoặc policy engine cụ thể. Tên policyRef và approvalState phải được đối chiếu hệ thống quản trị thật.

~~~yaml
collectionPolicy:
  policyId: DELIVERY_ADDRESS_COLLECTION
  version: "2.0"
  ownerRole: order_data_owner
  privacyReviewerRole: data_protection_governance
  securityReviewerRole: platform_security
  approvalState: APPROVED
  purposeRef: ORDER_FULFILLMENT
  recordClassRef: DELIVERY_INSTRUCTION
  labelVocabularyRef: DATA_LABELS@2.0
  retentionPolicyRef: DELIVERY_ADDRESS_RETENTION

  approvedSources:
    - sourceType: AUTHENTICATED_CUSTOMER
      action: SUBMIT_DELIVERY_ADDRESS
    - sourceType: AUTHORIZED_SUPPORT_AGENT
      action: UPDATE_ASSIGNED_ORDER_ADDRESS

  trustedBindings:
    tenantFrom: AUTHENTICATED_PRINCIPAL_AND_RESOURCE
    orderFrom: SERVER_ROUTE_AND_ORDER_SOR
    approvedPurposeFrom: WORKFLOW_REGISTRY
    sourceRevisionFrom: ORDER_SOR
    sourceProvidedClassificationTrusted: false

  fields:
    - fieldPath: deliveryAddress.line1
      category: CONTACT_LOCATION
      classificationRef: CONFIDENTIAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
      maxLength: 200
    - fieldPath: deliveryAddress.districtCode
      category: DELIVERY_REGION
      classificationRef: INTERNAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
    - fieldPath: deliveryAddress.regionCode
      category: DELIVERY_REGION
      classificationRef: INTERNAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
    - fieldPath: preferredTimeWindowRef
      category: DELIVERY_PREFERENCE
      classificationRef: INTERNAL
      required: false
      action: COLLECT_OPTIONAL
    - fieldPath: contactPhone
      category: CONTACT
      action: DO_NOT_COLLECT
      alternativeRef: APPROVED_CONTACT_RELAY
    - fieldPath: identityDocument
      category: ID_DOCUMENT
      action: DO_NOT_COLLECT
      alternativeRef: SEPARATE_VERIFICATION_WORKFLOW
    - fieldPath: preciseDeviceLocation
      category: PRECISE_LOCATION
      action: DO_NOT_COLLECT

  ingressControls:
    rejectUnknownFields: true
    rejectOverDepthOrSize: true
    requireAuthenticatedActionAuthorization: true
    validateResourceTenantAndWorkflowState: true
    prohibitRawRequestLogging: true
    prohibitQueryStringPersonalData: true
    failForUnknownMandatoryPurpose: true

  handling:
    storageScopeRef: ORDER_DELIVERY_DATA_STORE
    allowedConsumersRef: SCOPED_DELIVERY_WORKFLOWS
    fieldMaskingPolicyRef: DELIVERY_ADDRESS_SAFE_VIEW
    thirdPartySharePolicyRef: ASSIGNED_CARRIER_DELIVERY_SCOPE
    onlyApprovedDerivedCopies: true
    recordSourceAndPolicyRevision: true
    triggerFrom: DELIVERY_WORKFLOW_EVENT
    doNotResetRetentionOnRead: true

  verification:
    contractTestRef: DELIVERY_COLLECTION_SCHEMA_TESTS
    dataMinimizationTestRef: DELIVERY_COLLECTION_MINIMALITY
    loggerSafetyTestRef: NO_RAW_ADDRESS_IN_LOGS
    correctionTestRef: ADDRESS_REVISION_AND_SOURCE_TESTS
    retentionEvidenceRef: DELIVERY_COPY_LINEAGE

  reviewTriggers:
    - new_input_field_or_nested_path
    - new_business_purpose
    - new_user_or_partner_source
    - new_analytics_or_ai_consumer
    - new_storage_location_or_export
    - changed_classification_or_retention
    - unexpected_sensitive_content
~~~

### Đánh giá policy theo action

Một form giao hàng có thể thu địa chỉ để giao tới nhà, nhưng **không cần ảnh giấy tờ**. Khi người dùng chọn pickup point thay vì home delivery, một số trường địa chỉ thậm chí có thể không còn bắt buộc. **Rule có điều kiện** cần phản ánh lựa chọn nghiệp vụ, không biến mọi field thành required vì UI hiện chung một DTO.

**Trường DO_NOT_COLLECT vẫn nên có trong quyết định policy** để tránh producer hoặc integration vô tình thêm nó rồi được backend bỏ qua âm thầm trong khi middleware đã log. Nếu backend loại field mà gateway/log đã lưu raw, cần sửa cả đường ingress phía trước.

## 21. Contract của một sự kiện collection đã được chấp nhận

Khi ingress xử lý thành công, hệ thống có thể cần **metadata về lần thu** để tracing policy và correction. Không nhất thiết cần lưu toàn bộ payload hai lần.

~~~json
{
  "collectionEventRef": "col-opaque-71",
  "subjectResourceRef": "order-opaque-204",
  "sourceType": "AUTHENTICATED_CUSTOMER",
  "sourceVerificationRef": "session-verification-opaque",
  "purposeRef": "ORDER_FULFILLMENT",
  "recordClassRef": "DELIVERY_INSTRUCTION",
  "collectionPolicyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "schemaVersion": 3,
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "sourceRevision": 18,
  "receivedAt": "2026-11-30T09:00:00Z",
  "decision": "ACCEPT",
  "retentionPolicyRef": "DELIVERY_ADDRESS_RETENTION",
  "copyLineageRef": "delivery-instruction-copies"
}
~~~

Đây là metadata minh họa; reference không phải bí mật nhưng vẫn có thể liên kết tới cá nhân. Quyền đọc, thời hạn và cơ chế chia sẻ của **collection ledger** cần được quản lý riêng. Không đưa đầy đủ địa chỉ, số điện thoại hoặc access token vào evidence để chứng minh API đã nhận dữ liệu.

### Quyết định không chấp nhận

~~~json
{
  "collectionEventRef": "col-opaque-72",
  "action": "SUBMIT_DELIVERY_ADDRESS",
  "policyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "decision": "REJECT",
  "reasonCode": "UNAPPROVED_INPUT_FIELD",
  "rejectedFieldPaths": ["identityDocument"],
  "payloadStored": false
}
~~~

**payloadStored=false** chỉ được ghi khi kiểm tra không có bản raw nào trong staging, error pipeline hoặc logging nằm ngoài chính sách. Không đặt cờ thành công theo mong muốn trong khi reverse proxy vẫn ghi request body.

## 22. Mã giả: kiểm tra necessity và policy trước khi lưu

~~~text
function collectDeliveryInstruction(request, principal, orderRef):
    actor = trustedIdentity.verifyCurrentPrincipal(principal)
    order = trustedOrderSoR.getMetadata(orderRef)
    assertAuthenticatedAndAuthorized(
        actor, "UPDATE_DELIVERY_INSTRUCTION", order
    )

    policy = trustedPolicyRegistry.getApprovedActivePolicy(
        "DELIVERY_ADDRESS_COLLECTION"
    )
    if policy is null:
        denyWithoutLoggingPayload("UNKNOWN_COLLECTION_POLICY")

    purpose = trustedWorkflow.resolveApprovedPurpose(
        actor, order, "ORDER_FULFILLMENT"
    )
    if purpose is null:
        denyWithoutLoggingPayload("PURPOSE_NOT_VERIFIED")

    if request.hasFieldsOutside(policy.allowedInputFieldPaths):
        safeAudit("COLLECT_REJECTED_UNKNOWN_FIELDS", policy.reference)
        rejectBeforePersistence()

    if not trustedOrderSoR.workflowAllowsAddressUpdate(order):
        rejectBeforePersistence()

    normalized = strictSchemaValidator.validateAndNormalize(
        request, maxDepth = policy.maxDepth,
        maxBytes = policy.maxBytes
    )
    if not policy.requiredFieldsSatisfiedFor(order.deliveryMode, normalized):
        rejectBeforePersistence()

    minimal = trustedProjection.keepOnlyApprovedFields(normalized, policy)
    classification = trustedCatalog.classifyByApprovedFieldSchema(minimal)
    if classification.hasUnknownMandatoryField():
        restrictAndReviewWithoutBroadPublication()

    result = trustedOrderSoR.updateWithExpectedRevision(
        orderRef, expectedRevision = order.revision,
        instruction = minimal,
        policyRef = policy.reference,
        sourceRef = actor.principalRef,
        purposeRef = purpose.reference
    )
    if result.conflict:
        return requestRefreshWithoutRawPayloadLogging()

    trustedLineage.registerApprovedCopiesAndRetention(result, policy)
    safeAuditMetadataOnly(
        event = "DELIVERY_INSTRUCTION_COLLECTED",
        orderRef = result.reference,
        policyRef = policy.reference,
        outcome = "ACCEPTED"
    )
    return approvedMinimalResponse(result)
~~~

### Điều cần thiết kế kỹ hơn ở production

- **Xác thực/purpose trước xử lý sâu payload** nhưng vẫn đặt giới hạn kích thước và rate limit ngay ở ingress.
- **Input normalization và lưu theo revision/transaction** để giảm nguy cơ ghi đè correction mới.
- Nếu label service unavailable, không tự gán mức ít nhạy cảm rồi công bố; có **review/fail-safe** theo loại dữ liệu.
- **Không giữ raw request** trong exception/error handler/observability để điều tra lỗi.
- **Không coi policyRef client gửi là policy active**; phải lấy từ registry.
- **Copy/retention registration failure** cần transaction, outbox hoặc cơ chế compensation rõ để không tạo bản dữ liệu mồ côi.

## 23. Spring Boot: DTO allowlist và validation cho collection

Trong ứng dụng Java/Spring Boot, nên dùng **request DTO dành riêng cho chức năng**, không deserialize trực tiếp request vào JPA entity chứa cả các trường hệ thống.

### Ví dụ record DTO

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record DeliveryAddressRequest(
    @Valid @NotNull Address address,
    @Size(max = 30) String preferredTimeWindowRef
) {
    public record Address(
        @NotBlank @Size(max = 200) String line1,
        @NotBlank @Size(max = 32) String districtCode,
        @NotBlank @Size(max = 32) String regionCode
    ) {}
}
~~~

Controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class DeliveryController {
    private final DeliveryCollectionService service;

    public DeliveryController(DeliveryCollectionService service) {
        this.service = service;
    }

    @PutMapping("/{orderRef}/delivery-address")
    public ResponseEntity<Void> updateAddress(
            @PathVariable String orderRef,
            @Valid @RequestBody DeliveryAddressRequest request
    ) {
        // Service phải lấy authenticated principal từ security context,
        // xác minh tenant, ownership, workflow, purpose, collection policy,
        // xử lý bản copy, lưu tối thiểu và audit metadata.
        service.updateAuthorizedAddress(orderRef, request);
        return ResponseEntity.noContent().build();
    }
}
~~~

### Cấu hình xử lý unknown JSON fields

~~~yaml
# Cấu hình ví dụ cho Jackson trong Spring Boot.
# Phải xác minh phiên bản framework và ObjectMapper đang dùng thực tế.
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

**Chú ý:** các annotation @NotBlank, @Size, @Valid chỉ kiểm tra một số điều kiện về dữ liệu. Chúng **không chứng minh purpose, legal processing conditions, tenant, classification hoặc retention**, và cũng không kiểm tra record còn được phép cập nhật. Cấu hình fail-on-unknown-properties phải được kiểm chứng bằng integration tests, vì global ObjectMapper, message converters hoặc endpoint khác có thể có cấu hình khác.

Không log DTO nguyên vẹn trong controller hoặc aspect. Cũng cần giới hạn **body size, rate, nesting và content types ở gateway**, trước khi request trở thành chuỗi/bộ đệm rất lớn.

### Test đầu vào thừa

Gửi:

~~~json
{
  "address": {
    "line1": "12 Test Street",
    "districtCode": "TEST-DISTRICT",
    "regionCode": "TEST-REGION"
  },
  "identityDocument": "should-not-be-collected"
}
~~~

Kết quả mong đợi là **reject có kiểm soát** và không có dữ liệu identityDocument trong database, raw logs, traces hoặc dead-letter. Chỉ kiểm tra response 4xx **chưa đủ** nếu middleware đã lưu request body.

## 24. SQL: schema tối thiểu và metadata lineage

Ví dụ PostgreSQL sau minh họa ràng buộc một bảng phục vụ giao hàng, **không thêm hàng loạt thuộc tính khách hàng vào cùng bảng**. Đây là schema dạy học; chọn kiểu/constraint theo workflow thực tế và policy retention đã được duyệt.

~~~sql
CREATE TABLE delivery_instruction (
    order_ref             text PRIMARY KEY,
    tenant_ref            text NOT NULL,
    address_line1         text NOT NULL,
    district_code         text NOT NULL,
    region_code           text NOT NULL,
    time_window_ref       text,
    source_revision       bigint NOT NULL,
    collection_policy_ref text NOT NULL,
    purpose_ref           text NOT NULL,
    retention_policy_ref  text NOT NULL,
    created_at            timestamptz NOT NULL,
    updated_at            timestamptz NOT NULL,
    CONSTRAINT address_line_length
      CHECK (char_length(address_line1) BETWEEN 1 AND 200),
    CONSTRAINT district_code_length
      CHECK (char_length(district_code) BETWEEN 1 AND 32),
    CONSTRAINT region_code_length
      CHECK (char_length(region_code) BETWEEN 1 AND 32)
);

-- Metadata riêng cho event thu thập, không chứa địa chỉ đầy đủ.
CREATE TABLE data_collection_evidence (
    collection_event_ref  text PRIMARY KEY,
    resource_ref          text NOT NULL,
    source_type           text NOT NULL,
    purpose_ref           text NOT NULL,
    collection_policy_ref text NOT NULL,
    schema_version        integer NOT NULL,
    result_code           text NOT NULL,
    received_at           timestamptz NOT NULL
);
~~~

**Đây không phải giải pháp đầy đủ về quyền:** cả hai bảng vẫn cần IAM, tenant isolation, encryption, audit, backup và lifecycle. Với dữ liệu nhạy cảm, có thể dùng scoped access views, field encryption hoặc contact/address service thay việc nhân bản nội dung sang nhiều microservices.

### Vì sao không lưu toàn bộ body trong JSONB?

Một cột extra_payload JSONB có thể trông linh hoạt, nhưng nếu mặc định lưu mọi key chưa biết thì **schema allowlist bị vô hiệu hóa**. Chỉ dùng trường mở rộng khi có danh mục field, purpose, classification và retention rõ; unknown keys phải được xử lý theo policy, không mặc định giữ mãi.

### Tránh ghi lại cùng dữ liệu ở audit

Evidence chỉ nên ghi **eventRef, policyRef, resultCode và những tham chiếu cần thiết**. Không tạo beforeRequestJson và afterRequestJson đầy đủ để audit mọi thay đổi địa chỉ nếu một audit có phạm vi/retention hẹp hơn đã đủ.

## 25. Progressive collection và chỉ thu đúng thời điểm

**Progressive collection** có nghĩa chỉ yêu cầu thêm thông tin khi một tác vụ thực sự cần, thay vì thu hết ở bước đăng ký.

| Giai đoạn | Nhu cầu thực tế | Quyết định thu |
| --- | --- | --- |
| Người dùng xem danh mục | Không cần account profile | Không thu tên/địa chỉ để xem sản phẩm chung. |
| Người dùng thêm vào giỏ | Cần sản phẩm, số lượng và session hợp lệ | Chỉ session/cartRef, không cần số giấy tờ. |
| Người dùng chọn giao tại nhà | Cần địa chỉ giao hàng | Thu address ở checkout, không ở lúc duyệt hàng. |
| Người dùng chọn điểm nhận | Có thể không cần địa chỉ nhà | Dùng pickupPointRef. |
| Giao hàng cần liên hệ | Cần kênh thông báo | Contact relay hoặc reference có thẩm quyền. |
| Phát sinh yêu cầu xác minh đặc biệt | Chỉ khi workflow hợp lệ yêu cầu | Quy trình upload nhạy cảm riêng, không bật cho tất cả khách. |
| Chăm sóc sau bán | Cần ticketRef và issue details vừa đủ | Không lấy lịch sử dữ liệu không liên quan. |

### Đừng nhầm optional với collect now, maybe use later

Nếu một field tùy chọn không được dùng vào bất kỳ chức năng đã duyệt nào, không nên mở ô cho nhập tự do chỉ để “có thêm dữ liệu”. Việc cung cấp tự nguyện không tự biến một mục đích chưa xác định thành hợp lệ.

## 26. Multi-tenant collection và bảo vệ object-level ownership

Một lỗi nguy hiểm là để người dùng gửi tenantId hoặc accountId tùy ý, rồi backend lưu payload vào resource của tenant được khai. Điều này có thể làm **trộn dữ liệu giữa các khách hàng/tổ chức**, đồng thời gây lộ khi các luồng downstream hoạt động.

### Điều kiện bắt buộc trước khi nhận vào SoR

1. Xác thực principal/workload và tenant binding từ nguồn đáng tin.
2. Kiểm tra **object ownership/assignment** cho orderRef, ticketRef hoặc accountRef.
3. Xác minh role, action và purpose phù hợp với workflow.
4. Xác định **source authority** nếu một partner cập nhật thay cho người dùng.
5. Không dùng tenantRef, role, isVerified hoặc sensitivityLabel do client tự khai làm quyền.
6. Kiểm tra **row scope** ngay ở ingress, không chỉ ở UI/GET API.
7. Tách key/secret/workload scopes phù hợp giữa tenants, environments và vendor routes.

### Case

Nếu agent tenant A POST dữ liệu vào /orders/ORD-B/address, backend **không nên lưu địa chỉ vào ORD-B** chỉ vì body đúng schema. Trước khi xử lý nội dung nhạy cảm hoặc ghi bản sao, cần xác thực quyền với order SoR. Response lỗi không được tiết lộ chi tiết về đơn thuộc tenant khác.

**Tenant isolation không đồng nghĩa purpose limitation**: một nhân viên trong đúng tenant vẫn có thể không được thu dữ liệu để dùng cho mục đích riêng hoặc xuất cho đối tác chưa duyệt.

## 27. Thu thập từ đối tác và nhà cung cấp bên ngoài

Dữ liệu nhận từ external APIs, webhooks, data brokers, payment providers hoặc logistics partners vẫn cần **data inventory và mục đích được duyệt**; không coi bên gửi được tin cậy chỉ vì có hợp đồng.

| Câu hỏi | Ví dụ cần kiểm tra |
| --- | --- |
| **Identity/source authentication** | Webhook signature, mTLS hoặc credential theo hợp đồng và cấu hình. |
| **Data necessity** | Partner cần gửi orderStatus thay vì full recipient profile? |
| **Subject/tenant scope** | Event có thuộc đơn hàng mà partner được xử lý không? |
| **Purpose/recipient authority** | Dữ liệu được chia sẻ cho tác vụ nào, có dùng lại cho analytics không? |
| **Schema/version** | Field mới, nested PII hoặc thay đổi ý nghĩa field có bị phát hiện? |
| **Replay/idempotency** | Một event cũ có ghi đè correction hiện tại không? |
| **Freshness** | Status đã xảy ra khi nào, hiệu lực và thứ tự sự kiện? |
| **Handling/retention** | Bên nhận giữ bản nào, có log/backup/test copy không? |
| **Cross-border/context-specific requirements** | Vùng xử lý và điều kiện theo quy định áp dụng đã được review chưa? |
| **Incident/correction path** | Khi partner phát hiện dữ liệu sai hoặc thu hồi quyền, cập nhật sao? |

### Webhook payload tối thiểu

~~~json
{
  "eventId": "carrier-evt-opaque-19",
  "shipmentRef": "shipment-opaque-91",
  "eventType": "DELIVERY_STATUS_UPDATED",
  "status": "OUT_FOR_DELIVERY",
  "eventTime": "2026-11-30T10:00:00Z",
  "sourceRevision": 48
}
~~~

Nếu support-service chỉ cần status và shipmentRef, không nhận full recipient address, phone, identity document hoặc toàn bộ route history. **Chữ ký webhook chứng minh nguồn/thông điệp theo cơ chế phù hợp, không chứng minh payload đã tối thiểu**.

### Khi vendor gửi dữ liệu thừa

Không giữ các trường không được duyệt “để tiện debug”, không chuyển chúng sang data lake. Có thể reject event, yêu cầu partner sửa contract, hoặc xử lý trường thừa theo một vùng kiểm soát tạm nếu cần bảo toàn quy trình và có thẩm quyền; các hành động phải có trạng thái, owner, retention và bằng chứng.

## 28. Collection staging, bản sao tạm và xóa sau thu thập

Thu thập đôi khi cần staging để quét file, giải nén, làm sạch hoặc kiểm tra nguồn. **Staging là nơi đang giữ dữ liệu**, không phải vùng “ngoài inventory”.

| Nơi tạo bản tạm | Rủi ro | Thiết kế |
| --- | --- | --- |
| Upload bucket | File chưa scan bị đọc hoặc public | Private staging, version binding và publish gate. |
| Proxy/request buffer | Raw body vào error traces | Giới hạn buffer, không debug dump và cleanup. |
| ETL import table | Lưu toàn bộ source dù chỉ dùng vài cột | Trích xuất subset, staging có owner/TTL. |
| Queue/DLQ | Raw event được giữ lại khi lỗi | Reference-only payload, retention và consumer access control. |
| OCR intermediate output | Full text chứa ID/secret | Chỉ giữ khi cần, có nhãn/ACL và xóa sau xử lý phù hợp. |
| Cache/search index | Bản dẫn xuất tồn tại lâu hơn SoR | Lineage, propagation và query-time ACL. |
| Temporary exports | CSV/JSON dễ tải ngoài policy | No direct download, short retention và audit. |
| Development/test fixtures | Production data copy ngoài mục đích | Synthetic hoặc static masking được phê duyệt trước egress. |

### Ví dụ hai thời hạn khác nhau

File gốc có thể phải được giữ theo **record class của hồ sơ hỗ trợ**, trong khi **temporary OCR artifact** chỉ được giữ đến khi xử lý hoàn tất và đủ điều kiện xóa. Không dùng retention của file gốc để giữ mọi bản dẫn xuất lâu bằng nhau.

**Ngày thu dữ liệu không phải luôn là retention trigger.** Có thể là ngày hợp đồng kết thúc, ticket được giải quyết, đơn hoàn tất hoặc một sự kiện được phê duyệt. Không tự đổi trigger mỗi lần đọc lại/sao chép dữ liệu.

## 29. Security controls ở điểm thu

Mã hóa là cần thiết ở nhiều luồng, nhưng **thu thập an toàn** còn đòi hỏi giới hạn quyền và hành vi tại ingress.

| Ranh giới | Kiểm soát |
| --- | --- |
| **Network ingress** | TLS, xác thực endpoint, rate limit, payload size, timeout và anti-abuse. |
| **Authentication** | Principal/workload identity có hiệu lực, không tin role tự khai. |
| **Authorization** | Tenant/resource/action/purpose check trước persist. |
| **Data contract** | Strict schema, allowlist và version compatibility. |
| **Content inspection** | Quét file/free text theo policy, trạng thái UNKNOWN rõ. |
| **Data minimization** | Drop fields, derive minimal value, scoped projection. |
| **Storage** | Mã hóa khi lưu, phân quyền nơi nhận, key scope và retention. |
| **Observability** | Metadata-only logs/traces, không ghi request/response raw. |
| **Copy management** | Lineage cho backup/index/exports/partners/test. |
| **Error path** | Không giữ raw payload vô hạn, không phát phản hồi lộ dữ liệu. |

### Encryption at rest không hợp thức hóa dữ liệu thừa

Nếu không có nhu cầu thu identityDocument, việc nhận và mã hóa nó bằng AES-256 **không biến quyết định thu thành hợp lý**. Cần loại đường thu từ form/API. Nếu thông tin chỉ cần sử dụng qua trusted contact service, ưu tiên reference/relay thay copy plaintext sang mỗi dịch vụ.

### Security và privacy cùng bắt đầu từ contract

Một contract API nhỏ giúp giảm cả **attack surface** (mass assignment, oversized payload, secret logging) và **privacy risk** (thu quá nhiều PII), nhưng vẫn cần runtime enforcement, test và review khi schema đổi.

## 30. Data quality và correction ngay sau thu thập

**Chất lượng dữ liệu không đồng nghĩa thu nhiều thuộc tính hơn.** Thu thập vừa đủ nhưng đúng nguồn/đúng trạng thái có thể tốt hơn hồ sơ rất chi tiết nhưng cũ hoặc sai.

### Nhóm chỉ số chất lượng

| Chiều | Ý nghĩa | Cách ứng dụng |
| --- | --- | --- |
| **Validity** | Đúng kiểu, format và business rule | Địa chỉ chỉ khi đơn cần giao tới nhà. |
| **Accuracy** | Phản ánh thực tế phù hợp nhu cầu | Dùng nguồn có thẩm quyền, xác minh khi cần. |
| **Freshness** | Còn đủ mới để dùng | Status theo event revision, tránh bản partner cũ. |
| **Completeness for purpose** | Có đủ field bắt buộc cho task | Không ép thu field không liên quan để đạt “100% profile”. |
| **Consistency** | Không mâu thuẫn giữa SoR và bản copy | Source revision, conflict resolution. |
| **Traceability** | Có thể xác định nguồn và phiên bản | Provenance metadata và policyRef. |

### Correction không cần giữ mọi bản lỗi

Nếu người dùng sửa địa chỉ, cần xác minh họ được phép sửa order, áp quy tắc version/transaction và đối soát các bản sao cần thiết. **Không giữ vĩnh viễn mọi request địa chỉ sai trong log**; lịch sử cần lưu phục vụ nghĩa vụ cụ thể có thể được quản lý riêng với quyền/retention hẹp.

### Inferred data và model output

Một **risk score, priority label hoặc AI summary** là dữ liệu mới được tạo từ input, có thể ảnh hưởng quyết định với cá nhân. Nó cần **source model/version, mục đích, đánh giá độ tin cậy, quyền truy cập và lifecycle**. Không coi output do máy sinh là “không phải dữ liệu cá nhân” chỉ vì không có tên trực tiếp.

## 31. Thu thập từ thiết bị, cảm biến và tín hiệu thời gian thực

Thu thập từ thiết bị có thể khác biểu mẫu: dữ liệu được phát liên tục mà người dùng không chủ động gửi từng lần. Cần đặc biệt xét **tần suất, độ chính xác, điều kiện bật, tắt, bộ nhớ đệm và việc thu ở nền**.

| Use case | Phương án quá rộng | Phương án cần đánh giá |
| --- | --- | --- |
| Tìm điểm nhận hàng gần nhất | Thu GPS liên tục nhiều ngày | Lấy khu vực/vị trí khi người dùng kích hoạt, xử lý ngắn hạn. |
| Kiểm tra thiết bị có kết nối không | Gửi mọi thông tin device fingerprint | Chỉ trạng thái kết nối và deviceRef cần thiết. |
| Chẩn đoán lỗi ứng dụng | Ghi đầy đủ màn hình, touch events, text người dùng | Structured error code, phiên bản app, metric và tối thiểu hóa session trace. |
| Cải thiện tốc độ tải | Thu toàn bộ hành vi và user profile | Aggregate latency theo route/device class nếu đủ. |
| Cảnh báo bất thường | Thu mọi location và activity raw | Xác định tín hiệu thực sự phân biệt sự cố, giới hạn thời gian. |

### Edge processing

Khi phù hợp, **xử lý ở thiết bị** để chỉ gửi kết quả đủ dùng về server: ví dụ “ở trong vùng phục vụ” thay GPS chính xác. Nhưng edge processing không tự loại mọi rủi ro: app vẫn có thể gửi raw event qua telemetry khác, cache vị trí trên thiết bị hoặc dùng SDK bên thứ ba có quyền thu riêng.

### Sampling, aggregation và frequency controls

- Chỉ thu khi người dùng bật chức năng hoặc khi có sự kiện nghiệp vụ phù hợp.
- Giới hạn tần suất theo nhu cầu, không dùng polling quá cao chỉ vì hạ tầng cho phép.
- Không lưu sensor history dài hơn nhu cầu nếu chỉ cần trạng thái hiện hành.
- Với dữ liệu truyền liên tục, enforce **sampling/redaction ở producer hoặc trusted collector** trước khi gửi sang analytics/vendor.
- Khi offline queue cần giữ data, có encrypted storage, TTL và cơ chế xóa theo quyền/hủy tác vụ.

Một thiết bị có thể phát ra deviceId ổn định và metadata đủ để theo dõi lâu dài dù người dùng không đăng nhập; không tự coi dữ liệu sensor là “vô danh” khi có khả năng liên kết.

## 32. Thu thập dữ liệu làm đầu vào AI, LLM và RAG

Một hệ thống có AI có thể nhận thêm **prompt, attachment, search query, tool input, chat history, retrieved documents, model feedback và traces**. Chúng là dữ liệu thu thập và xử lý cần áp cùng chính sách purpose và minimization.

### Các câu hỏi trước khi nhận prompt hoặc tài liệu

1. Người dùng đang yêu cầu công việc gì, **mức dữ liệu tối thiểu** để hoàn thành là gì?
2. Prompt có chứa PII, secret, dữ liệu bên thứ ba hoặc tài liệu nhạy cảm không?
3. Có thể **rút gọn, redaction, mask hoặc thay identifier bằng reference** trước khi gửi tới model/provider?
4. Provider/tool là **recipient** nào, có được duyệt cho category/purpose/region tương ứng không?
5. API/log/tracing của ứng dụng có lưu toàn bộ prompt và output không? Có thể chỉ lưu metadata/error code không?
6. RAG retriever có enforce ACL của từng document theo người dùng, tenant và purpose không?
7. Có tạo **embedding/vector index/cache** từ nội dung gốc không, và lifecycle của chúng là gì?
8. Có dùng dữ liệu làm evaluation/training/analytics khác mục đích ban đầu không?
9. Khi người dùng correction/deletion hoặc tài liệu bị thu hồi quyền, **dữ liệu dẫn xuất** được xử lý ra sao?

### Minh họa

Không gửi cả **customerProfile, 200 ticket gần nhất, lịch sử thanh toán và file định danh** để AI tạo một câu trả lời về trạng thái giao hàng. Ứng dụng có thể chỉ cần **orderRef, trạng thái, ETA có thẩm quyền và ngôn ngữ yêu cầu**, rồi áp chính sách với response.

**Dùng một API AI không đồng nghĩa được phép nhập mọi dữ liệu vào prompt.** Prompt templates, input filtering, tool permissions, logs, vendor retention và data lineage phải được review theo mục đích.

### Đừng tự ghi toàn bộ chat để “huấn luyện sau”

Nếu một chat support được thu để giải quyết ticket, việc dùng lịch sử cho model evaluation hoặc training là **một mục đích có thể cần điều kiện và review riêng**. Không lặng lẽ mở rộng bảng dữ liệu hoặc bật lưu prompt dài hạn chỉ vì có tính năng AI.

## 33. Metrics: chứng minh tổ chức đã giảm thu thập

Một chương trình collection minimization cần đo **những dữ liệu đã không còn thu** và khả năng đáp ứng nghiệp vụ, chứ không chỉ đếm trường trong schema.

| Metric | Cách đọc | Dấu hiệu cần xem xét |
| --- | --- | --- |
| **Field necessity coverage** | Tỷ lệ field có purpose, owner, necessity decision | Field mới thiếu chứng minh nhu cầu. |
| **Over-collection findings** | Số field/row/payload ngoài allowlist được phát hiện | SDK hoặc API cũ gửi thêm PII. |
| **Rejected unknown field rate** | Tỷ lệ request có key ngoài schema | Drift, tích hợp sai contract hoặc lạm dụng. |
| **Raw sensitive fields collected** | Số loại trường plaintext được nhận/lưu | Tăng không tương xứng với tính năng. |
| **Reference/relay adoption** | Tỷ lệ luồng dùng reference/action thay raw PII | Thấp dù đã có API thay thế. |
| **Purpose/owner coverage** | Dữ liệu có mục đích và owner được duyệt | Có asset mồ côi trong telemetry/staging. |
| **Label/scan UNKNOWN** | Tỷ lệ input chưa đủ dữ kiện phân loại | File types mới, scanner failure, metadata thiếu. |
| **Input quality by purpose** | Đủ dữ liệu đúng để hoàn thành tác vụ | Validation quá nghiêm hoặc form quá ít dữ liệu. |
| **Source freshness conflicts** | Event cũ, revision conflict, sai nguồn | Partner sync không đáng tin, cần correction workflow. |
| **Raw request logging incidents** | Dữ liệu thừa lọt vào log/trace/DLQ | Middleware hoặc debug config có vấn đề. |
| **Staging age** | Thời gian raw upload/import tồn tại | Cleanup lỗi, retention không rõ. |
| **Collection frequency per purpose** | Tần suất lấy dữ liệu sensor/telemetry | Polling quá mức hoặc background SDK thu nhiều. |
| **Unapproved recipients/copies** | Số bản nhập/xuất không có policy | Analytics, vendor, backup/test drift. |
| **Choice/withdrawal propagation** | Quyết định liên quan có đến các collector không | App vẫn thu mục đích đã bị vô hiệu hóa. |
| **Retention trigger registration** | Tỷ lệ records/copies có policy/triggerRef phù hợp | Dữ liệu sẽ không có điều kiện hết hạn rõ. |
| **Sensitive data in AI prompts** | Tỷ lệ prompt chứa dữ liệu ngoài scope theo phép kiểm được duyệt | Tool hoặc user copy nhầm profile. |

### Đừng đo “thu càng nhiều thì dữ liệu càng tốt”

Ví dụ, **form completion rate** tăng nhưng ứng dụng cũng thu thêm 12 field không cần thì không thể coi đó là thành công về tối thiểu hóa. Nên theo dõi song song **tính hoàn thành nghiệp vụ, số field và bản sao nhạy cảm, tỷ lệ lỗi, trải nghiệm người dùng và rủi ro**.

### Ví dụ collection audit

~~~json
{
  "event": "collection_policy_decision",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "purposeRef": "ORDER_FULFILLMENT",
  "collectionPolicyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "actorClass": "AUTHENTICATED_CUSTOMER",
  "schemaVersion": 3,
  "decision": "REJECT",
  "reasonCode": "FIELD_NOT_APPROVED",
  "rejectedFieldCount": 1,
  "rawPayloadLogged": false,
  "correlationRef": "req-opaque-81"
}
~~~

Không biến trạng thái rawPayloadLogged=false thành sự thật bằng cách chỉ ghi nó vào log. Cần **kiểm tra thực tế proxy, app, trace exporter, error reporter và DLQ** với dữ liệu synthetic để xác minh.

## 34. Ma trận kiểm thử collection từ contract tới end-to-end

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Form checkout không cần số giấy tờ | Không có input/endpoint nhận ID document ngoài workflow hợp lệ. |
| Client gửi field PII mới ngoài DTO | Request bị từ chối/kiểm soát, không persisted/raw logged. |
| SDK cũ gửi field đã bị bỏ | Compatibility xử lý theo policy, không âm thầm thu lại. |
| Thay tên field trong nested JSON | Unknown path bị phát hiện, không auto-keep. |
| User bỏ trường tùy chọn | Tác vụ chính vẫn thành công khi không cần field đó. |
| Chọn pickup thay home delivery | Không yêu cầu địa chỉ nhà không cần thiết. |
| Người dùng chọn home delivery nhưng thiếu địa chỉ cần | Validation trả lỗi đủ dùng mà không log raw body. |
| User thuộc tenant A cập nhật order B | DENY, không lưu dữ liệu chéo tenant hoặc tiết lộ existence. |
| Role có quyền đọc nhưng không có quyền update | Không được thu/ghi update chỉ từ READ permission. |
| Client tự gửi purposeRef mới | Server không coi như approved purpose. |
| Source label=PUBLIC nhưng file chứa dữ liệu nhạy cảm | Trusted classification/inspection không hạ nhãn theo client. |
| Free text chứa password hoặc PII không liên quan | Handling theo rule, không đưa raw vào analytics/log. |
| Upload file multipart chưa hoàn tất | Chỉ private staging, không publish/read qua link. |
| Upload định dạng không quét được | UNKNOWN/REVIEW, không coi absence of finding là sạch. |
| File upload bị thay version sau scan | Không dùng scan result của version cũ. |
| Partner gửi extra customerProfile | Reject hoặc loại theo quyết định đã duyệt, không copy raw đi tiếp. |
| Webhook bị replay nhiều lần | Idempotency/source revision xử lý, không thêm bản sao không cần. |
| Event đến sai thứ tự | Không ghi đè giá trị có authority/revision mới hơn. |
| CDC schema có cột RESTRICTED mới | Field allowlist chặn raw pipeline chưa được duyệt. |
| App thêm device telemetry mới | Có purpose, frequency, precision và người nhận được review. |
| Người dùng tắt một lựa chọn phụ thuộc consent | Luồng thu mới thuộc mục đích đó dừng theo policy phù hợp. |
| Request validation thất bại | Không còn payload trong app log, WAF/debug report/DLQ không được duyệt. |
| KMS/label registry unavailable | Không tự gán label thấp hoặc xuất raw khi thiếu dữ kiện. |
| AI tool nhận chỉ order status | Prompt không chứa full profile/ticket history ngoài nhu cầu. |
| Dữ liệu đầu vào được đưa sang vendor mới | Đánh giá recipient/purpose trước egress. |
| Raw import staging bị crash | Có cleanup/retention và không thành bản vô chủ. |
| Restore snapshot cũ | Correction/deletion/revocation/ACL hiện hành được kiểm tra trước phục vụ. |
| Trường không cần đã bị bỏ khỏi form | Server/API/legacy routes cũng ngừng nhận/lưu field đó. |
| Source correction sau lần thu | Quy trình cập nhật bản dẫn xuất cần thiết, không giữ giá trị lỗi ngoài nghĩa vụ. |
| CI/e2e test có lỗi | Screenshot/artifacts không giữ raw production data; dùng synthetic fixtures. |

### Thiết kế test với dữ liệu giả

Dùng **synthetic contact, địa chỉ giả, orderRef và token không dùng được**, tạo request vượt size, payload nhiều cấp nested, file có metadata giả và webhook sai revision. Kiểm thử **từng ranh giới**: gateway, controller, service, database, event bus, observability, export, index, backup và bên nhận. Không cần đưa dữ liệu cá nhân thật vào file public hoặc test sandbox để chứng minh bộ chặn hoạt động.

### Regression test khi thêm trường

Mỗi field mới nên làm **data contract test thất bại mặc định** cho tới khi có:

1. Mục đích và necessity được review.
2. Category/label và hướng xử lý được xác định.
3. Input validation, RBAC/ABAC và source authority được bổ sung.
4. Log/telemetry behavior được xác minh.
5. Retention/copy lineage và recipient impacts được đánh giá.

Việc thêm cột database **không phải bằng chứng đã được phép thu** field đó từ mọi API.

## 35. Bài tập tình huống: làm lại luồng thu thập dữ liệu đơn hàng

Một nền tảng bán hàng chuẩn bị triển khai chức năng **“Giao hàng nhanh và hỗ trợ chủ động”**. Nhóm sản phẩm đề xuất một biểu mẫu và pipeline thống nhất:

~~~text
web/mobile checkout form:
  fullName, email, phone, dateOfBirth, identityDocument,
  residentialAddress, deliveryAddress, exactGPS,
  preferredTimeWindow, marketingPreference, freeTextNote

checkout API:
  binds incoming JSON directly to CustomerEntity
  stores entire request JSON in debug_audit
  accepts tenantRef and isVerified from request body

order-service:
  creates order and pushes full CustomerEntity in ORDER_CREATED event

analytics-service:
  stores full event payload in data lake forever for future use

carrier-integration:
  receives full customer profile and identityDocument
  only needs destination and contact action for shipment

support-service:
  imports delivery event and entire profile into ticket database
  logs freeTextNote and all partner errors

document-service:
  stores uploaded files in temporary bucket
  scan runs after public download URL is generated

AI-support:
  receives all previous orders and full messages to answer "where is my order?"

dev-test:
  engineers periodically clone production data to test payment and delivery

compliance:
  some transaction records must be retained by record class
  temporary documents and test copies may have shorter lifecycle
  policy for direct marketing is separate from order fulfillment
~~~

Nhóm phát triển nói rằng “mọi thứ đều được mã hóa khi lưu”, nên việc thu nhiều field sẽ an toàn. Data owner yêu cầu **giảm dữ liệu thu ngay từ nguồn** mà không phá vỡ giao hàng, hỗ trợ, bảo mật và yêu cầu giữ hồ sơ hợp lệ.

### Nhiệm vụ

1. Lập **purpose–field matrix** cho checkout, delivery, support, analytics, marketing và AI.
2. Xác định field nào **không thu**, field nào chỉ thu đúng thời điểm, field nào dùng reference/relay.
3. Thiết kế lại **form theo progressive disclosure** và phân biệt required/optional.
4. Đề xuất **API DTO, server-side allowlist và quyền theo tenant/resource**; chỉ ra lỗi mass assignment.
5. Giảm payload **ORDER_CREATED event** và dữ liệu carrier thực nhận.
6. Thiết kế **file upload staging, classification và scan gate**.
7. Xử lý dữ liệu **free text, GPS, logs/telemetry, debug_audit và AI prompt**.
8. Gắn **provenance, purposeRef, label, policy version, retention trigger và copy lineage**.
9. Đề xuất **quyền của người dùng, correction, lựa chọn marketing và đường xử lý yêu cầu hợp lệ**.
10. Xây **test matrix/metrics** cho business success lẫn minimization, không dùng production data trong QA.

## 36. Hướng giải tham khảo cho bài tập

### Bước 1 – Thiết kế lại quyết định thu

| Field | Quyết định gợi ý | Lý do |
| --- | --- | --- |
| fullName | Chỉ khi cần để thực hiện giao/đối soát theo chính sách | Không thu cho chức năng xem danh mục. |
| email/phone | Contact channel theo mục đích, ưu tiên trusted contactRef/relay | Giảm bản plaintext ở mọi service. |
| dateOfBirth | Không thu trên checkout mặc định | Không phục vụ phần lớn luồng giao hàng. |
| identityDocument | Không thu mặc định; workflow riêng nếu cần | Dữ liệu nhạy cảm cao, handling và retention đặc thù. |
| residentialAddress | Không thu nếu khác mục đích giao và không cần thiết | Tránh giữ thêm địa chỉ thường trú. |
| deliveryAddress | Chỉ thu khi chọn giao tới địa chỉ cụ thể | Nhu cầu đúng thời điểm, precision vừa đủ. |
| exactGPS | Không lấy liên tục; xem thiết kế on-demand | Không cần cho nhiều trường hợp giao hàng. |
| preferredTimeWindow | Optional nếu logistics có hỗ trợ | Không bắt buộc cho mọi đơn. |
| marketingPreference | Tách thành luồng mục đích riêng | Không gộp với fulfillment. |
| freeTextNote | Giới hạn và hướng dẫn, xem xét enum khi phù hợp | Tránh người dùng dán PII/secret ngoài nhiệm vụ. |

### Bước 2 – Sửa giao diện và API

Form chỉ hỏi dữ liệu theo delivery mode. Server lấy orderRef, tenant và account authorization từ nguồn tin cậy; không bind trực tiếp vào CustomerEntity. DTO riêng với field allowlist và size limits; validation và source/provenance check trước lưu. Unknown fields bị reject hoặc được xử lý theo policy, **không ghi cả raw JSON vào debug_audit**.

### Bước 3 – Thu gọn event và đối tác

ORDER_CREATED phát **eventRef, orderRef, trạng thái, source revision**, không full profile. Carrier chỉ nhận những giá trị cần thực hiện nhiệm vụ/relay; recipient và assignment phải được xác minh. Không truyền identityDocument hoặc toàn lịch sử mua hàng. Data lake nhận metric/aggregate hoặc dữ liệu đã được giảm phạm vi theo purpose được duyệt, không toàn bộ event mãi mãi.

### Bước 4 – Giới hạn bản upload và AI

Document upload vào private staging, kiểm tra đúng object version/format/classification rồi mới publish. OCR và previews có lineage/retention riêng. Để AI trả lời trạng thái đơn, dùng **order status và ETA có thẩm quyền**, không đưa mọi ticket/địa chỉ/giấy tờ vào prompt. Logs và traces chỉ chứa metadata đủ điều tra.

### Bước 5 – Chuyển tiếp vào vòng đời

Gắn policyRef và provenance với SoR; tạo retention theo **record class, purpose, trigger và hold**. Raw staging, temporary OCR, QA fixtures và export có vòng đời riêng. Khi cần correction/deletion, dùng lineage để xem các bản sao có thể liên kết và nghĩa vụ áp dụng; không tuyên bố xóa thành công chỉ vì đã xóa bảng chính.

### Bước 6 – Bằng chứng

Kiểm thử ẩn/bỏ field ở UI **và backend**, cross-tenant, event minimality, webhook replay, upload scan gate, unknown labels, logging và AI input. Đo **số field nhạy cảm đã loại, raw exports giảm, tỷ lệ contact relay, schema drift, staging age, correctness của giao hàng và các bản sao có owner/retention**.

## 37. Sai lầm phổ biến khi thu thập dữ liệu

| Sai lầm | Vì sao chưa đủ hoặc gây rủi ro | Cách cải thiện |
| --- | --- | --- |
| Thu mọi field vì “có thể hữu ích sau” | Không có purpose/necessity, tăng bản sao và retention burden | Data minimization decision trước schema. |
| Đã mã hóa database nên được phép thu thêm | Encryption không chứng minh nhu cầu | Bỏ field không cần ngay ở form/API. |
| Chỉ xóa field khỏi UI | Client cũ hoặc API vẫn nhận/lưu | Server-side allowlist và contract tests. |
| Bind request trực tiếp vào entity | Mass assignment/thu field nội bộ | DTO riêng theo action và strict validation. |
| Optional nhưng thực tế bắt buộc | Người dùng không có lựa chọn đúng | Phân biệt required theo workflow. |
| Dùng một consent checkbox cho mọi mục đích | Mơ hồ và khó xử lý withdrawal | Purpose-specific, version và legal review. |
| Đã lấy qua đối tác thì mặc nhiên được reuse | Source share scope có thể khác consumer purpose | Partner contract, necessity và provenance. |
| Client gửi label PUBLIC thì tin ngay | Người gửi có thể khai sai hoặc hạ sensitivity | Trusted classification registry/inspection. |
| Dữ liệu đúng regex thì đủ điều kiện thu | Validation không chứng minh necessity/authorization | Policy + business context + source authority. |
| Thu GPS luôn bật để nâng trải nghiệm | Tần suất/precision vượt nhu cầu | On-demand, edge processing và không lưu raw nếu không cần. |
| Log raw request để debug | Tạo PII/secrets trong observability | Structured metadata log, không payload. |
| Bỏ qua dữ liệu trong URL/headers | Access logs và tracing vẫn thu | Route templates, scrub headers/query. |
| Gửi full entity trong event | Mỗi consumer thành bản sao hồ sơ | Minimal event + scoped lookup/action API. |
| CDC mọi bảng sang data lake | Field nhạy cảm mới đi ngoài mục đích | Allowlist views, schema drift gate, aggregate. |
| Upload file public rồi mới scan | Data có thể lộ trước kiểm tra | Private staging, publish gate theo version. |
| Scanner không đọc được thì báo CLEAN | Unknown content có thể chứa dữ liệu nhạy cảm | UNKNOWN/REVIEW và coverage evidence. |
| QA clone production để có data thực | Thêm kho PII ngoài nhiệm vụ | Synthetic hoặc static masking được duyệt trước egress. |
| AI cần full hồ sơ để “hiểu ngữ cảnh” | Prompt và vendor nhận nhiều PII | Context minimality, retrieval ACL và recipient review. |
| Thu lại thông tin đã có ở SoR | Tạo inconsistency và thêm copy | Reference/relay/scoped read, chỉ bổ sung khi cần. |
| Partner status cập nhật theo arrival time | Event cũ có thể ghi đè trạng thái mới | Event time, source authority, revision/idempotency. |
| Một schema mới tự được thu vì đã deploy | Thiếu data owner/purpose/retention | Approval + field contract regression. |
| Dữ liệu “chưa lưu DB” là chưa thu | Proxy buffer, DLQ, log và temp có thể giữ raw | Inventory tất cả ingress/staging/copies. |
| Retention luôn tính từ lúc nhận | Một số record cần trigger nghiệp vụ khác | Record class + trigger policy được duyệt. |
| Xóa SoR là đã xóa hết | Backup, export, partner, index, test có thể còn | Copy lineage và disposition verification. |
| Data quality càng cao khi profile càng đầy đủ | Có thể thu field không liên quan | Completeness for purpose, không completeness vô hạn. |
| Reject request nhưng ghi nguyên lỗi có payload | Thông tin thừa vào log/error tracker | Reason code và evidence không có raw payload. |

## 38. Checklist tự đánh giá

- Tôi có thể giải thích **collect data khác record/store/use/share** và vì sao proxy/log cũng có thể tạo bản thu?
- Với từng field, tôi biết **purpose, necessity, source authority, owner, label, recipient và retention**?
- Tôi đã kiểm tra có thể **không thu, dùng reference/relay, derive/aggregate hoặc giảm precision/frequency**?
- Tôi biết phân biệt **purpose với lawful basis/điều kiện pháp lý**, không gộp vào một boolean consent?
- Người dùng được thông báo phù hợp về **dữ liệu bắt buộc/tùy chọn, mục đích, người nhận và lựa chọn**?
- Form sử dụng **progressive disclosure**, không thu toàn bộ profile lúc bắt đầu?
- API có **DTO allowlist, strict unknown-field policy, size/depth limits và validation**?
- Backend không tin **tenantRef, role, isVerified, dataLabel hay purposeRef do client tự khai**?
- Có **object-level authorization** trước khi ghi dữ liệu cho order/ticket cụ thể?
- Classification và label revision được ghi theo nguồn tin cậy, UNKNOWN không tự trở thành PUBLIC?
- File upload đi qua **private staging, version-aware scanning và publish gate**?
- Event, webhook và CDC có **payload tối thiểu, idempotency, revision, schema drift tests**?
- Telemetry/logs không thu **request body, secret, query strings và GPS** khi không cần?
- Dữ liệu từ bên thứ ba có **contract, source verification, purpose và provenance** rõ?
- Thu thập trên thiết bị có xem **tần suất, độ chính xác, on-demand và offline queues**?
- Input AI/LLM/RAG có **purpose/recipient/field scope**, không tự ghi toàn bộ prompt hoặc tài liệu?
- Có ngăn **raw PII sang vendors, analytics và test**, ưu tiên synthetic hoặc masked copy được duyệt?
- Staging/DLQ/cache/index/log/backup có **lineage, owner, classification, quyền và lifecycle**?
- Collection event ghi **policyRef/sourceRevision/purposeRef/retentionRef** mà không tạo bản raw thứ hai?
- Có correction path cho giá trị sai/cũ, không lấy bản ghi “đến cuối” làm chân lý tuyệt đối?
- Retention dùng **trigger của record class**, không tự reset theo mọi lần sao chép hoặc truy cập?
- Có quy trình xử lý **withdrawal/choice/correction/deletion** theo điều kiện áp dụng và nghĩa vụ khác?
- Khi source hoặc schema thay đổi, có **review/contract tests** trước khi mở field mới?
- Test bao phủ **cross-tenant, unknown fields, hidden logs, unsupported files, replay, CI artifacts, restore và AI inputs**?
- Metrics đo được **giảm raw fields và copies, tăng reference/relay**, trong khi nghiệp vụ vẫn hoạt động đúng?
- Tôi có thể chứng minh rằng **thu đúng dữ liệu tối thiểu ngay tại nguồn** giúp giảm nhu cầu masking, encryption, DLP, retention và xử lý xóa về sau mà không bỏ qua các biện pháp bảo vệ còn cần thiết?

**Kết quả học tập mong đợi:** người học có thể thiết kế hoạt động **Collect data** từ quyết định mục đích và nhu cầu tối thiểu, xây dựng biểu mẫu/API/event/partner/file ingress có chính sách, kiểm chứng nguồn và quyền theo tenant/resource, phân loại và gắn provenance cho dữ liệu đã nhận, bảo vệ raw staging/logs/bản sao, sử dụng reference/relay/aggregate thay plaintext khi phù hợp, gắn retention và correction ngay từ đầu, đồng thời xây dựng test và metrics để chứng minh rằng chỉ dữ liệu **cần thiết, đúng nguồn, đúng mục đích, đúng thời điểm và đúng phạm vi** được thu thập.
