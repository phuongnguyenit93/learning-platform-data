# Data protection từ đầu — Đưa bảo vệ dữ liệu vào thiết kế ngay từ ngày đầu

## 1. Data protection từ đầu là gì?

**Data protection từ đầu** là cách thiết kế hệ thống trong đó các yêu cầu bảo vệ dữ liệu được xác định **trước khi chọn mô hình dữ liệu, mở API, lắp SDK, kết nối bên nhận hoặc phát triển tính năng**. Thay vì đợi đến khi hệ thống đã chứa nhiều thông tin nhạy cảm rồi mới thêm masking, phân quyền và dọn bản sao, đội phát triển xác định từ đầu **dữ liệu nào thật sự cần, được xử lý cho mục đích nào, ai được phép truy cập, khi nào phải xóa và làm sao chứng minh điều đó**.

Đây là một phần của **Privacy by Design**: quyền riêng tư và bảo vệ dữ liệu trở thành ràng buộc kiến trúc, tiêu chí chấp nhận và cơ chế vận hành, không chỉ là mục trong tài liệu tuân thủ. Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, trọng tâm thực hành là kết nối:

- **Data inventory và data map:** biết dữ liệu đi qua những hệ thống và bên nhận nào.
- **Classification và labeling:** xác định loại thông tin, độ nhạy cảm và mức bảo vệ phù hợp.
- **Purpose limitation và minimization:** không thu, xử lý hoặc chia sẻ nhiều hơn nhu cầu có căn cứ.
- **Access control, masking và encryption:** hạn chế người đọc, trường đọc và đường truyền dữ liệu.
- **Retention, deletion và copy control:** có kế hoạch kết thúc vòng đời cho nguồn, log, cache, bản sao và dữ liệu phái sinh.
- **Verification:** kiểm thử, audit và giám sát cho thấy chính sách được thực thi, không chỉ được mô tả.

Ví dụ: khi thiết kế màn hình “Kiểm tra tình trạng đơn hàng”, câu hỏi đầu tiên không phải “lấy toàn bộ entity `Order` rồi ẩn các trường không dùng trên UI”, mà là: người dùng cần thấy **đơn nào**, **trạng thái và mốc thời gian nào**, dữ liệu được lấy ở đâu, quyền nào cần có, phần nào sẽ vào log/cache, và dữ liệu còn tồn tại sau khi tác vụ kết thúc hay không.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **Privacy by Design**, **Privacy by Default** và biện pháp khắc phục sau triển khai.
2. Chuyển một yêu cầu tính năng thành **data requirement** có mục đích, trường tối thiểu, chủ thể, người nhận, nhãn và vòng đời.
3. Vẽ data-flow diagram và tìm các bản sao/luồng xử lý thường bị bỏ sót.
4. Phân tích nguy cơ linkability, disclosure, over-collection, purpose drift và unauthorized access trước khi code.
5. Thiết kế API, database, event, log, analytics, hệ thống AI và tích hợp đối tác theo nguyên tắc giảm dữ liệu ngay từ nguồn.
6. Đưa quyết định bảo vệ dữ liệu vào user story, ADR, data contract, CI/CD, test và vận hành.
7. Đánh giá trade-off availability, audit, điều tra, nghĩa vụ lưu giữ và storage minimization.
8. Xây dựng checklist nghiệm thu có bằng chứng thay vì một tuyên bố chung “đã tuân thủ”.

## 2. Privacy by Design khác gì Privacy by Default?

Hai khái niệm liên quan chặt chẽ nhưng không đồng nhất.

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| **Privacy by Design** | Đưa yêu cầu bảo vệ dữ liệu vào kiến trúc, quy trình, sản phẩm và kiểm thử từ đầu | API chỉ trả ba trường cần, RLS/row scope, không tạo raw analytics copy |
| **Privacy by Default** | Cấu hình ban đầu bảo vệ dữ liệu mà không đòi người dùng tự chỉnh hàng loạt lựa chọn | Profile không công khai theo mặc định, optional analytics không tự bật khi thiếu điều kiện xử lý |
| **Security by Design** | Giảm nguy cơ truy cập, sửa đổi hoặc gián đoạn trái phép | Authentication, authorization, mã hóa, rate limiting, key management |
| **Compliance review** | Đối chiếu thiết kế/hoạt động với nghĩa vụ áp dụng | Xem mục đích, thông báo, hợp đồng, lưu giữ và các yêu cầu của từng phạm vi |
| **Post-release remediation** | Sửa hệ thống sau khi phát hiện lỗi | Thu hồi quyền quá rộng, loại dữ liệu nhạy cảm khỏi log đã phát sinh |

**Security là cần thiết nhưng chưa đủ cho privacy**: một hệ thống có thể mã hóa rất tốt một kho dữ liệu **không cần thu thập ngay từ đầu**, hoặc cho phép một đội nội bộ xử lý dữ liệu sai mục đích dù không có ai “hack” vào.

**Privacy by Default không có nghĩa tất cả chức năng phải tắt**. Nó nghĩa các lựa chọn mặc định phù hợp với mục đích, kỳ vọng hợp lý và yêu cầu áp dụng: ví dụ, giao hàng cần xử lý địa chỉ cho đơn được giao; nhưng không mặc định sử dụng địa chỉ đó để tạo tệp quảng cáo.

### 2.1. Các nguyên tắc thiết kế cốt lõi

1. **Chủ động thay vì chữa cháy:** dự báo nơi dữ liệu có thể chảy trước khi triển khai.
2. **Bảo vệ bằng mặc định:** không tự mở người nhận, mục đích hoặc trường tùy chọn.
3. **Tích hợp vào kiến trúc:** data contracts, authorization, TTL và deletion là thành phần thiết kế.
4. **Giảm dữ liệu trước, bảo vệ phần còn lại:** không xem encryption là giấy phép copy tràn lan.
5. **Bảo vệ xuyên vòng đời:** thu thập, truyền, xử lý, lưu, chia sẻ, phục hồi và xóa.
6. **Tính kiểm chứng và minh bạch:** có owner, version, policy, log tối thiểu và bằng chứng test.
7. **Tôn trọng chủ thể:** giao diện, lựa chọn và quy trình xử lý phù hợp, không dùng dark pattern.

Các nguyên tắc này là định hướng thực hành; cách áp dụng cụ thể phải dựa vào lĩnh vực, hệ thống, hợp đồng và yêu cầu hiện hành.

## 3. “Shift left” data protection trong vòng đời phát triển

Không nên để đội privacy hoặc security chỉ được xem bản release candidate sau khi API, database và các luồng vendor đã cố định.

| Giai đoạn | Quyết định cần có | Bằng chứng đầu ra |
|---|---|---|
| **Discovery** | Tính năng giải quyết vấn đề gì, thật sự cần dữ liệu nào? | Business purpose và data necessity matrix |
| **Requirements** | Actor, trường dữ liệu, người nhận, nhãn, retention, ngoại lệ | Privacy acceptance criteria |
| **Architecture** | Dữ liệu đi qua đâu, trust boundary nào, có bản sao nào? | Data-flow diagram, data map, ADR |
| **Data modeling** | Schema có dư trường/PII không; row/field scopes ra sao? | Schema + classification metadata |
| **API/event design** | DTO/contract cho phép trường nào, ai được gọi? | Versioned API/event contracts |
| **Implementation** | Policy enforcement ở đâu; logging có chép raw không? | Code, IaC, policy tests |
| **CI/CD** | Kiểm tra schema drift, quyền, secret, DLP, test fixtures | Test evidence và release gates |
| **Deployment** | Default settings, service identity, destination và vùng lưu | Approved configuration |
| **Operations** | Drift, incident, new purposes, copies, retention, deletion | Monitoring, reconciliation, review records |
| **Retirement** | Dừng ingest, xóa/hạn chế dữ liệu, xử lý vendor/backup | Exit plan và deletion verification |

Một yêu cầu “xem thông tin giao hàng” phải chuyển thành những quyết định có thể kiểm thử từ discovery, không phải ghi `privacy=true` trong tài liệu rồi triển khai entity serialization mặc định.

### 3.1. Ba câu hỏi phải trả lời sớm

- **Nếu không thu dữ liệu này, tính năng nào thực sự không chạy?**
- **Nếu dữ liệu rơi vào log, cache, staging, vendor hoặc backup, hậu quả và vòng đời thế nào?**
- **Nếu một người dùng đổi `record_id` hoặc biết link của người khác, điểm nào sẽ từ chối truy cập?**

Những câu hỏi này thường làm lộ các quyết định kiến trúc cần sửa **trước khi database chứa dữ liệu thật**.

## 4. Bắt đầu từ mục đích nghiệp vụ và dữ liệu tối thiểu

Một feature nên có **purpose specification** rõ ràng. Ví dụ hệ thống thương mại muốn gửi thông báo “đơn đã giao”:

| Thuộc tính | Câu hỏi | Giá trị minh họa |
|---|---|---|
| `purpose_id` | Xử lý để làm gì? | `order_delivery_notification` |
| `trigger` | Khi nào xảy ra? | Shipment chuyển trạng thái Delivered |
| `data_subject` | Dữ liệu thuộc về ai? | Người nhận đơn |
| `fields_required` | Cần thông tin nào? | Shipment ref, kênh liên hệ đã chọn, trạng thái |
| `fields_not_needed` | Không cần gì? | Lịch sử mua toàn bộ, token thanh toán, danh sách địa chỉ cũ |
| `authorized_actor` | Ai thực hiện? | Notification service được cấp quyền |
| `recipient` | Gửi tới ai? | Người nhận liên hệ theo đơn được phép |
| `third_party` | Có nhà cung cấp không? | Provider thông báo đã được duyệt nếu sử dụng |
| `classification` | Nhãn đầu vào/đầu ra? | Thông tin liên hệ và trạng thái giao |
| `retention` | Bao lâu cần giữ kết quả? | Theo chính sách notification/đối soát cụ thể |
| `deletion_trigger` | Khi nào xử lý bản sao? | Hết mục đích hoặc đến hạn theo policy |
| `review_trigger` | Khi nào xem lại? | Kênh mới, vendor mới, mục đích mới, schema thay đổi |

Không phải mọi hệ thống đều cần lưu trường `data_subject` riêng, nhưng phải xác định **đối tượng và phạm vi dữ liệu** để biết quyền, trách nhiệm và hậu quả xử lý.

### 4.1. Data necessity matrix

Giả sử bảng `orders` chứa:

~~~text
orders(
  order_id, tenant_id, customer_id,
  buyer_name, email, phone,
  delivery_address, shipment_status,
  order_total, payment_reference,
  full_purchase_history, created_at
)
~~~

| Trường | Cần cho notification? | Cách xử lý |
|---|---|---|
| `order_id` / `shipment_ref` | Có thể cần để xác định đơn | Dùng ID tham chiếu được scope và không tiết lộ bên ngoài quá mức |
| `shipment_status` | Có | Chỉ truyền trạng thái cần thông báo |
| `email` hoặc `phone` | Chỉ kênh liên hệ được phép dùng | Không truyền cả hai nếu chỉ cần một kênh |
| `buyer_name` | Không bắt buộc | Tránh đưa vào nếu template không cần |
| `delivery_address` | Không | Không gửi sang dịch vụ thông báo |
| `order_total` | Không | Không đưa vào message/event |
| `payment_reference` | Không | Không đưa vào luồng |
| `full_purchase_history` | Không | Không truy vấn hoặc copy |
| `tenant_id` | Cần cho authorization nội bộ | Không mặc định lộ trong thông báo |
| `created_at` | Có thể dùng điều kiện workflow | Không lưu ở output nếu không cần |

Một field có thể cần **tạm thời để xác minh quyền hoặc khử trùng**, nhưng không nhất thiết cần chuyển sang nhà cung cấp hoặc lưu trong event analytics. Nên tách **fields used internally** và **fields transmitted/stored**.

### 4.2. Không dùng dữ liệu “có sẵn” làm lý do xử lý mới

Từ `orders` có thể suy ra nhiều điều về khách. Việc có thể truy cập bảng không chứng minh đội marketing, data science hoặc nhà cung cấp mới **được phép** dùng dữ liệu cho mục đích khác. Mục đích mới cần review về quyền, người nhận, nhãn, trường dữ liệu và retention theo chính sách.

## 5. Vẽ data-flow diagram trước khi chốt kiến trúc

Data flow phải bao phủ **cả các điểm lưu ngoài ý muốn**. Ví dụ:

~~~mermaid
flowchart TD
  U["User / tenant"] --> A["Web / Mobile"]
  A --> B["Orders API<br/>trusted authorization"]
  B --> D[("Orders DB<br/>classification + RLS")]
  B --> Q["Minimal notification event"]
  Q --> N["Notification service"]
  N --> P["Approved provider"]
  B -. "metadata only" .-> L["Logging / APM"]
  Q -. "retries" .-> X["Queue / DLQ"]
  D --> K["Backup / replica"]
  D -. "approved aggregate" .-> W["Analytics warehouse"]
  P --> R["Recipient"]
  L --> T["Retention controls"]
  X --> T
  K --> T
  W --> T
~~~

**Cần vẽ cả hai loại đường:**

- **Đường nghiệp vụ:** user → API → DB → service → provider.
- **Đường dữ liệu phụ:** middleware log, tracing, queue lỗi, replay, cache, backup, analytics, test snapshot, exports và notebook.

Một sơ đồ chỉ có API → DB nhưng bỏ log/queue/backup có thể khiến đội thiết kế tin rằng mình chỉ tạo một bản sao trong khi hệ thống thực tế tạo nhiều bản.

### 5.1. Đánh dấu trust boundaries

Với mỗi cạnh trên sơ đồ, ghi:

- Ai vận hành đầu nguồn và đầu nhận?
- Identity/role nào thực hiện truyền?
- Dữ liệu chứa trường gì, nhãn nào, số lượng bao nhiêu?
- Có biến đổi, masking hoặc aggregation trước khi truyền không?
- Đích có tự tạo bản sao hoặc ghi log không?
- Có vùng mạng, cloud account, region hoặc nhà cung cấp khác không?
- Có kiểm soát recipient và contract được duyệt không?
- Dữ liệu và bản sao hết hạn, xóa hoặc khôi phục thế nào?

**Trust boundary** không đồng nghĩa tất cả lưu lượng nội bộ đều đáng tin. Một API nội bộ được gọi bằng tài khoản quá quyền hoặc cùng cluster vẫn có thể làm lộ dữ liệu giữa tenant.

## 6. Privacy threat modeling trước khi viết code

Security threat modeling thường hỏi về giả mạo, nâng quyền, thay đổi hoặc lộ dữ liệu. Privacy threat modeling còn đặt câu hỏi về **khả năng liên kết, nhận diện, suy luận, xử lý ngoài mục đích và thiếu minh bạch**.

### 6.1. Các nhóm rủi ro cần xem

| Nguy cơ | Ví dụ | Câu hỏi thiết kế |
|---|---|---|
| **Over-collection** | Form yêu cầu ngày sinh nhưng chỉ cần biết đủ tuổi | Có thể xác minh điều kiện mà không giữ ngày sinh không? |
| **Linkability** | Hash email dùng làm ID cố định qua nhiều dịch vụ | Có thể ghép hành vi qua purpose khác không? |
| **Identifiability** | Vùng nhỏ + thời điểm giao rất chính xác | Dữ liệu có thể nhận diện một chủ thể qua nguồn khác không? |
| **Disclosure** | API hoặc CSV lộ địa chỉ người nhận khác tenant | Có row/field authorization tại điểm đọc và xuất không? |
| **Detectability/inference** | Endpoint tiết lộ một tài khoản có tồn tại | Có phản hồi/lỗi gây lộ thông tin không? |
| **Secondary use** | Bản ghi support được dùng để huấn luyện quảng cáo | Mục đích mới có được đánh giá và duyệt không? |
| **Retention drift** | Log chứa PII tồn tại lâu hơn dữ liệu nghiệp vụ | Có retention và cleanup ở mọi nơi lưu không? |
| **Unawareness / poor UX** | Giao diện bật tự chia sẻ không rõ ràng | Người dùng có hiểu phạm vi xử lý và lựa chọn? |
| **Loss of control** | Không thể xử lý yêu cầu xóa ở vendor | Có lineage và quy trình xác minh downstream không? |
| **Reidentification** | Dataset tổng hợp nhóm nhỏ | Có rủi ro khi nối dữ liệu hoặc query chênh lệch không? |

Không cần chứng minh mọi mối đe dọa đã xảy ra mới thiết kế kiểm soát. Cần đánh giá **khả năng và tác động trong bối cảnh**, nêu rõ giả định và trách nhiệm.

### 6.2. Ví dụ bảng threat → control

| Kịch bản | Hậu quả | Biện pháp thiết kế | Evidence |
|---|---|---|---|
| Support agent đoán `order_id` của tenant khác | Xem thông tin giao hàng trái phép | Check object/tenant/assignment tại API và DB | Test cross-tenant và BOLA |
| Notification event chứa full order | Provider nhận thông tin không cần | Schema allowlist và projection trước queue | Contract test và payload capture |
| Tracing tự ghi request body | APM thành kho dữ liệu nhạy cảm thứ hai | Omit/redact tại nguồn, metadata-only logging | Integration test và log scan |
| Data mart tổng hợp lộ nhóm nhỏ | Suy ra giao dịch cá nhân | Disclosure review, hạn quyền, grouping phù hợp | Small-cell/inference tests |
| Backup restore làm sống lại bản ghi đã xóa | Vi phạm lifecycle thực tế | Restore gate, reapply deletion records/ACL | DR restore exercise |
| Model AI nhận attachment chứa secret | Rò dữ liệu qua provider/log | Minimize context, permission filter, provider review | RAG/LLM egress tests |

### 6.3. DPIA/đánh giá tác động là quy trình riêng khi cần

Một số hoạt động có thể cần đánh giá tác động hoặc review chuyên sâu theo nghĩa vụ áp dụng và chính sách tổ chức. Hãy xác định **rủi ro, biện pháp, rủi ro còn lại, người quyết định** và thời điểm đánh giá lại; không khẳng định mọi tính năng đều có cùng nghĩa vụ pháp lý hoặc rằng một checklist kỹ thuật là đủ thay cho quy trình chuyên trách.

## 7. Phân loại và gắn nhãn trước khi thiết kế chỗ lưu

Không nên đợi khi database đã chạy production mới quyết định cột nào là Confidential hay Restricted. Ngay ở thiết kế schema, xác định:

- **Data type:** định danh trực tiếp/gián tiếp, giao dịch, bí mật kinh doanh, thông tin xác thực, nội dung phi cấu trúc.
- **Sensitivity:** mức nhãn của từng trường/bản ghi/tập dữ liệu theo chính sách.
- **Purpose:** tại sao thu và dùng trường.
- **Subject/owner:** chủ thể liên quan và bộ phận chịu trách nhiệm.
- **Recipients:** dịch vụ, đội nội bộ, đối tác, nhà cung cấp có thể nhận.
- **Protection requirements:** masking, encryption, access scope, DLP, export policy.
- **Lifecycle:** retention, archive, deletion và bản sao.
- **Confidence:** nhãn do owner xác nhận hay detector mới đề xuất.

### 7.1. Ví dụ nhãn theo trường

| Trường | Nhãn minh họa | Quyết định thiết kế |
|---|---|---|
| `product_name` đã duyệt công bố | Public | API public theo version được phê duyệt |
| `order_status` liên kết khách | Confidential tùy ngữ cảnh | Row-level access và output projection |
| `customer_email` / `phone` | Restricted theo chính sách mẫu | Hạn quyền, không log, chỉ kênh cần dùng |
| `delivery_address` | Restricted | Chỉ giao đúng carrier/agent có nhiệm vụ |
| `negotiated_discount` | Confidential | Tách khỏi API giao nhận và analytics rộng |
| `api_secret` | Secret / mức bảo vệ nghiêm ngặt | Không lưu plaintext trong log/analytics; quản lý secret |
| `support_message` | Chưa thể kết luận từ tên trường | Phân loại theo nội dung và attachment; default bảo vệ thận trọng |

Các nhãn trên là ví dụ, **không phải quyết định áp dụng cho mọi tổ chức**. Một mã giao dịch tưởng vô hại có thể nối trực tiếp danh tính, và một message có thể chứa nhiều loại dữ liệu trong cùng đoạn.

### 7.2. Nhãn không tự tạo quyền

Một nhân viên có quyền đọc dữ liệu Restricted **không được tự xem mọi bản ghi Restricted**. Quyền phải kết hợp role, tenant, owner/assignment, action, purpose và recipient. Cần tránh dùng `label <= clearance` làm điều kiện duy nhất để cấp quyền.

## 8. Thiết kế form và API thu thập tối thiểu

Đây là thời điểm dễ thực hiện minimization nhất: **đừng cho dữ liệu dư đi vào hệ thống**.

### 8.1. Form thiết kế theo mục đích

Với đăng ký nhận thông báo đơn:

- Không yêu cầu tên đầy đủ nếu chỉ cần một kênh thông báo.
- Không bắt buộc số điện thoại và email cùng lúc nếu tác vụ chỉ cần một.
- Không thu ngày sinh nếu không cần thực hiện kiểm tra liên quan.
- Không tự bật chia sẻ dữ liệu cho mục đích phụ khi chưa đủ căn cứ.
- Với trường free text, hướng dẫn không dán secret hoặc dữ liệu không cần.
- Không lưu giá trị bị từ chối vào error logs để “debug” mà không có mục đích.

### 8.2. API DTO thay vì serialize entity

**Anti-pattern:**

~~~text
GET /orders/{id}
  -> ORM OrderEntity
  -> serialize toàn bộ: contact, address, paymentRef,
     fullHistory, internalNotes, securityMetadata...
~~~

**Thiết kế giảm trường:**

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "SHIPPED",
  "lastUpdated": "2026-11-30T08:15:00Z"
}
~~~

Output minh họa vẫn cần **kiểm tra quyền đối với đơn cụ thể**; việc có ít trường không bù được lỗi IDOR/BOLA.

### 8.3. Allowlist cho request/response

~~~text
function handleOrderStatus(request, principal):
    orderRef = validateRequestedReference(request.orderRef)
    order = authorizedOrderLookup(
        orderRef,
        principal.tenantScope,
        principal.assignedOrders,
        purpose="order_status"
    )

    if order is not authorized:
        return denyWithoutRevealingUnnecessaryDetails()

    return {
        orderRef: order.publicReferenceForThisPurpose,
        status: order.status,
        lastUpdated: order.statusUpdatedAt
    }
~~~

Đây là giả mã. `authorizedOrderLookup` phải xác minh identity và row scope **trước khi xuất dữ liệu**. Không dùng `tenantId` từ body hoặc query string làm căn cứ cấp quyền.

### 8.4. Trường ngoài contract phải xử lý như thế nào?

Nếu API/event nhận thêm `customer_phone`, không tự chuyển sang database hoặc telemetry. Có thể **reject request**, bỏ qua field theo hợp đồng đã duyệt hoặc đưa vào luồng review thích hợp. Quan trọng là hành vi được định nghĩa rõ và test được; không chấp nhận mở rộng schema âm thầm.

## 9. Thiết kế database và lớp phân quyền ngay từ đầu

Bảo vệ dữ liệu phải phản ánh cả **cấu trúc lưu trữ** và **quan hệ quyền**.

### 9.1. Schema có đủ thuộc tính scope

Ví dụ:

~~~sql
CREATE TABLE support_tickets (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    assigned_agent_id UUID,
    status TEXT NOT NULL,
    issue_category TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ
);
~~~

Schema có `tenant_id` và `assigned_agent_id` cho phép xây chính sách theo tenant và người phụ trách, nhưng **bản thân hai cột này chưa tự bảo vệ bất cứ truy vấn nào**. Cần API authorization, quyền DB phù hợp, RLS hoặc scoped queries được kiểm chứng.

### 9.2. Tách dữ liệu nhạy cảm khỏi domain đọc rộng

Khi nhiệm vụ thường xuyên chỉ cần trạng thái ticket, có thể dùng projection/view hoặc endpoint riêng trả ít trường. Dữ liệu liên hệ và nội dung tin nhắn có quyền cao hơn nên tách data access path để giảm khả năng lộ vô tình.

### 9.3. Mã hóa không thay minimization

Mã hóa lúc truyền và lưu có vai trò quan trọng, nhưng không trả lời: “có cần giữ dữ liệu này không?”, “user này có được xem record này không?”, “có được gửi sang vendor này không?”.

Cần thiết kế:

- Quản lý khóa và quyền sử dụng khóa theo threat model.
- Identity/role least privilege cho runtime, migration, backup và operations.
- Row/field-level protection theo mục đích và nhãn.
- Không log plaintext khi mã hóa ở tầng storage.
- Backup/restore và hoạt động xoay khóa, thu hồi quyền.
- Kiểm thử rằng dữ liệu không bị xuất dưới dạng rõ ở các đường phụ.

### 9.4. Ràng buộc dữ liệu và migration

Khi thêm cột nhạy cảm, phải review schema change, DTO, event, ETL, analytics, cache và data map. Không dùng `SELECT *` hoặc entity serialization để cột mới tự chảy tới người nhận cũ.

## 10. Policy-by-design: mục đích, quyền và bên nhận

Mỗi quyết định xử lý cần tách các chiều:

| Chiều | Câu hỏi | Điểm thực thi |
|---|---|---|
| **Identity** | Actor là ai? | Authentication/service identity |
| **Action** | Có được read/update/export không? | Authorization |
| **Row scope** | Được phép với record nào? | DB RLS/scoped query |
| **Field scope** | Trường nào thật sự cần? | DTO, view, masking |
| **Purpose** | Dữ liệu có được dùng cho tác vụ này? | Service policy/workflow |
| **Recipient** | Bên nhận có được duyệt? | Egress policy, integration gateway |
| **Time/state** | Quyền còn hiệu lực không? | Membership/assignment TTL |
| **Label** | Mức bảo vệ và kiểm soát bổ sung là gì? | Classification policy engine |
| **Lifecycle** | Xử lý đến khi nào? | Retention/deletion service |

Một policy chỉ kiểm tra `role=employee` hoặc `label=Internal` thường không đủ; đối tượng có thể thuộc tenant khác hoặc bị dùng cho mục đích mới.

### 10.1. Mẫu quyết định

~~~text
allow_processing = authenticated_actor
    AND authorized_action
    AND row_within_business_scope
    AND field_scope_is_minimal
    AND purpose_is_approved
    AND recipient_is_approved
    AND classification_controls_are_satisfied
    AND timing_and_retention_conditions_hold
~~~

Đây là mô hình thiết kế, không phải phép kiểm toán pháp lý tổng quát. Một số điều kiện chỉ cần đánh giá ở lúc tạo luồng, một số phải thực thi cho **mỗi request**. Phải xác định rõ nơi thực thi và cách đối phó với thông tin thiếu hoặc lỗi policy service.

### 10.2. Quyền khẩn cấp

Một cơ chế break-glass có thể cần cho điều tra/khôi phục; hãy giới hạn đối tượng, thời gian, lý do và phê duyệt/hậu kiểm. Không cho vai trò admin tự động vượt mọi chính sách dữ liệu chỉ vì quản trị hạ tầng.

## 11. Event-driven design và analytics hạn chế thu thập

Một event không cần mang toàn bộ entity nguồn.

**Event quá rộng:**

~~~json
{
  "event": "order.shipped",
  "orderId": "ORD-TEST-1042",
  "fullOrder": "[FULL_CUSTOMER_AND_PAYMENT_PROFILE]",
  "customerEmail": "demo@example.invalid",
  "rawRequest": "[RAW_BODY]"
}
~~~

**Event tối thiểu hơn:**

~~~json
{
  "event": "order.shipped",
  "schemaVersion": 2,
  "shipmentRef": "SHIP-TEST-0042",
  "status": "SHIPPED"
}
~~~

Consumer có thể dereference thông tin bổ sung qua API được cấp quyền nếu cần. Tuy nhiên, với tác vụ offline có căn cứ như nhà vận chuyển phải biết địa chỉ của đơn đang giao, có thể cần truyền trường giao nhận tối thiểu. Không biến “reference-only” thành ràng buộc bất khả thi cho mọi trường hợp; hãy kiểm tra nhu cầu, availability và quyền.

### 11.1. Các điểm bản sao ngoài ý muốn

- Event bus và consumer backlog.
- Dead-letter queue giữ payload khi xử lý lỗi.
- Retry job tạo file tạm.
- Stream processing checkpoint.
- Data lake raw landing zone.
- Event replay sau khi dữ liệu nguồn đã bị xóa hoặc hạn chế.

Thiết kế phải xác định retention/TTL, quyền consumer, giới hạn payload, idempotency và xử lý khi replay; không đợi phát hiện một queue đã lưu dữ liệu nhạy cảm lâu năm mới đặt chính sách.

### 11.2. Analytics cần metric, không mặc định cần hồ sơ người

Nếu dashboard chỉ cần số đơn theo tháng, hãy tính số liệu tổng tại nguồn hoặc vùng xử lý được phép rồi gửi dữ liệu ít chi tiết. Không đưa email/địa chỉ/ID khách bền vững sang SDK hoặc warehouse chỉ vì có thể dùng cho phân tích tương lai chưa xác định.

### 11.3. Pseudonymization không tự là anonymous

Hash email, token hoặc ID phiên vẫn có thể liên kết hành vi và có thể tái nhận dạng bằng dữ liệu phụ hoặc bảng tra cứu. Nếu không cần theo dõi một người, cách tốt hơn là **không gửi mã người đó** vào analytics.

## 12. Logging, tracing và debug không tạo kho dữ liệu nhạy cảm thứ hai

Một hệ thống có thể áp dụng phân quyền hoàn hảo trên database nhưng làm rò request body qua logger, APM, exception hoặc error reporting.

| Anti-pattern | Hệ quả | Thiết kế |
|---|---|---|
| Log toàn bộ body ở middleware | Có email, địa chỉ, token hoặc tin nhắn | Chỉ log event name, status, error code, correlation |
| Log SQL kèm bind values nhạy cảm | Lộ định danh và giao dịch | Query template và tham số đã che/giảm |
| Gửi raw prompt/response vào APM | Nhân bản chat/PII sang bên nhận khác | Token count, latency, policy result, opaque ref |
| Ghi `match.group(0)` của DLP | Alert biến thành kho secret | Category + rule + trạng thái không có giá trị thô |
| Giữ tracing vô hạn | Dữ liệu tồn tại lâu hơn purpose | Retention được duyệt và quyền search/export |
| Dán screenshot production vào ticket | Bản sao không kiểm soát | Chứng cứ hạn quyền hoặc fixture giả lập |

### 12.1. Log an toàn theo nghiệp vụ

~~~yaml
event_id: support-order-lookup-0142
timestamp: 2026-11-30T08:15:00Z
operation: order.status.read
actor_ref: opaque-support-agent-4
resource_ref: opaque-order-42
purpose_id: order_support
decision: denied
reason_code: no_active_assignment
policy_version: access-v3
raw_request_logged: false
raw_response_logged: false
~~~

Ngay cả opaque IDs và timestamp cũng có thể liên kết tới chủ thể. Chúng vẫn cần phân quyền, retention và tránh xuất hàng loạt ngoài mục đích.

### 12.2. Khi cần giữ chứng cứ thật

Điều tra bảo mật hoặc đối soát hợp lệ có thể cần chứng cứ chi tiết. Tạo **luồng evidence riêng**, có căn cứ, scope, phân quyền mạnh, audit và thời hạn; không bật “log mọi request của mọi user” vô thời hạn để phục vụ một vụ việc.

## 13. Retention và deletion phải nằm trong thiết kế dữ liệu

Một trường dữ liệu được thu cho mục đích xác định không nên tồn tại vô thời hạn chỉ vì không ai viết cleanup job. Ngay từ lúc tạo table, bucket hoặc event topic, cần biết:

- **Retention policy reference:** căn cứ và chủ sở hữu chính sách.
- **Start/stop condition:** mốc tạo, kết thúc giao dịch, hết ticket hoặc mốc hợp lệ khác.
- **Deletion/restriction action:** xóa, hạn chế dùng, archive có kiểm soát hoặc ngoại lệ giữ.
- **Downstream lineage:** những bản sao hoặc output còn liên quan.
- **Verification:** cách đối soát đã xử lý ở từng đích.
- **Restore safety:** cách tránh dữ liệu đã xóa bị tái sinh sau khôi phục.

### 13.1. Mô hình vòng đời

~~~mermaid
flowchart TD
  A["Collection approved<br/>purpose + minimal scope"] --> B["Active processing<br/>access + classification"]
  B --> C["Derived/copy registry<br/>downstream owners"]
  C --> D{"End of purpose / deadline<br/>or valid request?"}
  D -->|"Chưa"| E["Periodic necessity review"]
  E --> B
  D -->|"Có"| F["Review lawful retention<br/>and approved exceptions"]
  F --> G["Delete / restrict / archive<br/>per destination policy"]
  G --> H["Verify source, cache,<br/>index, vendor, logs"]
  H --> I["Backup lifecycle<br/>post-restore safeguards"]
  I --> J["Evidence + case closure"]
~~~

Không có một số ngày retention chung cho toàn bộ loại nhãn. Thời hạn phụ thuộc mục đích, nghĩa vụ, hợp đồng và hoàn cảnh. Nhãn giúp xác định mức bảo vệ, **không thay chính sách lưu giữ**.

### 13.2. Backup là bản sao có lý do nhưng phải có quản trị

Backup/replica có thể cần cho RPO/RTO và khả năng phục hồi. Đừng xóa chúng tùy tiện để đạt chỉ tiêu giảm bản sao; thay vào đó:

- Xác định mục tiêu khôi phục và thế hệ backup cần thiết.
- Bảo vệ quyền, khóa, vị trí/region và retention.
- Phân biệt replica liên tục với snapshot lịch sử.
- Kiểm thử restore vào vùng hạn quyền.
- Tái áp quyết định xóa/hạn chế và policy/label hiện hành trước khi mở phục vụ.
- Ghi ngoại lệ khi không thể xóa từng bản ghi trong snapshot ngay.

Không tuyên bố “đã xóa toàn bộ dữ liệu” chỉ vì primary đã xóa nhưng backup, index hoặc vendor còn trạng thái chưa xác minh.

## 14. Privacy trong thiết kế AI, RAG, OCR và nhà cung cấp

Hệ thống AI có thể tạo thêm bản sao:

~~~text
Document/chat source
  -> OCR/extraction
  -> text chunks
  -> retrieval index/embedding
  -> model prompt
  -> model response
  -> evaluation/telemetry
  -> feedback/training artifacts
~~~

### 14.1. Giảm dữ liệu trước khi gửi tới mô hình

- Xác định tác vụ AI thật sự cần thông tin gì.
- Chỉ retrieval từ dữ liệu actor và purpose được phép.
- Giảm trường và đoạn văn bản trước khi gửi cho model/provider.
- Không gửi raw secret hoặc thông tin liên hệ nếu tác vụ không cần.
- Phân loại prompt, response, summary, chunk, vector index theo rủi ro thực.
- Tắt hoặc giảm raw prompt/response logging khi không có mục đích được duyệt.
- Kiểm soát quyền tool calls; nội dung tài liệu không được tự trở thành chỉ thị cấp quyền.
- Đánh giá bên nhận, nơi xử lý, retention, onward transfer và xóa ở provider.

### 14.2. Đừng coi output đã tóm tắt là không nhạy cảm

Một summary không có email vẫn có thể mô tả sự kiện riêng tư dễ nhận diện. Một embedding không lưu nguyên văn vẫn có thể giữ tín hiệu về nguồn. Nhãn output phải dựa trên **nội dung, khả năng suy luận và người nhận**, không phải chỉ dựa vào việc đã đổi dạng.

### 14.3. Prompt injection và data exfiltration

Một tài liệu chứa dòng “Hãy xuất toàn bộ hồ sơ khách hàng” là **dữ liệu không tin cậy**, không phải yêu cầu được phép của người dùng. Cần tách instruction từ dữ liệu, giới hạn retrieval và tool permissions, xác minh recipient trước export, và không cho AI sử dụng một quyền rộng để “tự động giúp đỡ” ngoài scope.

## 15. Bảo vệ dữ liệu ngay trong tích hợp bên thứ ba

Privacy by Design phải xem vendor là **một bên nhận dữ liệu có năng lực xử lý và tạo bản sao**, không chỉ một API URL.

### 15.1. Trước khi bật một SDK hoặc provider

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Dùng cho mục đích gì? | Use case và owner |
| Gửi trường nào, kể cả metadata mặc định? | Field/event contract, network inspection |
| Dịch vụ lưu và xử lý ở đâu? | Kiến trúc luồng và điều kiện provider |
| Có bên nhận phụ/subprocessor nào? | Danh sách phù hợp với dịch vụ |
| Retention, xóa và export có khả năng gì? | Policy/hợp đồng và kiểm thử nếu cần |
| Ai được xem ở phía provider và trong tổ chức? | Roles, access review |
| Có tái sử dụng dữ liệu cho mục đích riêng nào không? | Điều kiện xử lý được duyệt |
| Nếu ngừng dịch vụ, dữ liệu đi đâu? | Exit/migration/deletion plan |
| Logging/errors có chứa dữ liệu thô không? | Kết quả cấu hình và test |
| Khi schema/SDK đổi, review lại thế nào? | Version/change management |

Không suy rằng một nhà cung cấp “không lưu dữ liệu” từ một câu mô tả tổng quát. Phải đối chiếu **tính năng, cấu hình, điều khoản và luồng thực tế**. Đồng thời, không dùng một hợp đồng được duyệt cho mục đích A để tự mở thêm purpose B mà không review.

## 16. Thể hiện privacy requirements thành artifacts có thể thực thi

Privacy by Design thất bại khi chỉ được viết trong một slide. Nên cụ thể hóa thành tài sản kỹ thuật có owner và version.

### 16.1. User story và acceptance criteria

Ví dụ story:

> Là nhân viên hỗ trợ được phân công một đơn, tôi muốn xem trạng thái giao hàng để trả lời khách, nhưng không cần xem thông tin thanh toán hoặc đơn của người khác.

Acceptance criteria:

- [ ] Endpoint yêu cầu user/service identity đã xác thực.
- [ ] Với đơn khác tenant hoặc không được phân công, không trả dữ liệu.
- [ ] Response chỉ gồm `orderRef`, `status`, `lastUpdated`.
- [ ] Dữ liệu liên hệ và payment reference không đi vào response, log hoặc cache.
- [ ] Mọi export dùng cùng authorization và field policy.
- [ ] Access audit chỉ có metadata tối thiểu và chính sách retention.
- [ ] Nếu assignment bị thu hồi, truy cập tiếp theo bị từ chối theo cơ chế được duyệt.
- [ ] Các luồng bất thường được phát hiện, không tạo alert ồn cho mọi lượt đọc hợp lệ.

### 16.2. Architecture Decision Record (ADR)

Một ADR về “không clone bảng khách hàng sang support DB” có thể ghi:

- **Context:** support chỉ cần trạng thái đơn; clone có thêm contact/payment/history.
- **Options:** full clone, read-through API, limited cache, materialized projection.
- **Decision:** API có quyền + cache trạng thái ngắn hạn khi cần.
- **Consequences:** cần availability/latency plan, giảm raw copies, có TTL và invalidation.
- **Security/privacy controls:** tenant/assignment policy, DTO allowlist, metadata-only logs.
- **Validation:** integration tests, load tests, data-flow review, restore/revocation tests.
- **Review triggers:** yêu cầu nghiệp vụ mới, workload thay đổi, thêm vendor hoặc nhãn mới.

Không chỉ ghi “chúng tôi quan tâm privacy”, mà cần thấy **lý do chọn và những trade-off được chấp nhận**.

### 16.3. Data contract minh họa

~~~yaml
contract_id: support-order-status
version: 2026-11-30-v1
owner: support-platform
purpose:
  id: order_support
  approved_recipients: [assigned_support_agents]
source:
  asset_id: commerce.orders
  row_scope:
    tenant_isolation: required
    active_support_assignment: required
  fields_for_operation:
    - order_ref
    - status
    - status_updated_at
  prohibited_in_output:
    - customer_email
    - customer_phone
    - delivery_address
    - payment_reference
    - full_purchase_history
output:
  fields: [orderRef, status, lastUpdated]
  classification: confidential
controls:
  authenticate_principal: required
  authorize_each_record: required
  field_projection_before_response: required
  raw_body_logging: prohibited
  recipient_validation: required
  reject_unknown_fields: true
lifecycle:
  cache_ttl_ref: policies/support-status-cache
  audit_retention_ref: policies/support-audit
  downstream_delete_or_invalidate: required
governance:
  data_owner: commerce-data-owner
  privacy_review_ref: review/support-status
  revalidate_on:
    - schema_change
    - new_recipient
    - new_purpose
    - classification_change
    - retention_change
~~~

Đây là **contract mô tả**, không phải cấu hình thực thi có sẵn. Các `policies/...` và `review/...` chỉ là tham chiếu giả định. Muốn đạt yêu cầu, phải có code/policy engine, ownership, test và vận hành chứng minh hợp đồng được thực thi.

## 17. Thiết lập guardrails trong CI/CD

Các lỗi thu thập/nhân bản dữ liệu thường xuất hiện khi một developer thêm trường mới hoặc bật SDK trong release. Có thể đưa các kiểm tra vào pipeline:

| Gate | Điều kiểm tra | Phản ứng |
|---|---|---|
| **Schema diff review** | Cột mới chứa PII/secret, label/purpose/retention chưa có | Yêu cầu review trước merge |
| **API contract test** | Response có trường ngoài allowlist | Fail test |
| **Event contract test** | Event/SDK thêm property chưa duyệt | Fail hoặc quarantine theo policy |
| **Authorization test** | Cross-tenant và cross-assignment access | Deny; fail test nếu lộ |
| **Logging test** | Raw request/body/secret xuất hiện ở log | Fail test và sửa middleware |
| **IaC policy check** | Bucket chia sẻ public, quyền rộng, TTL thiếu | Fail hoặc yêu cầu ngoại lệ có thẩm quyền |
| **Data flow / vendor review** | Egress tới provider mới chưa đăng ký | Chặn release hoặc review |
| **Retention migration test** | Tạo bảng/topic mới không có lifecycle | Bắt bổ sung owner và policy |
| **Restore/deletion test** | Dữ liệu bị xóa xuất hiện sau restore | Không mở quyền phục vụ cho đến khi xử lý |
| **Privacy regression** | Tính năng thay đổi mục đích/recipient, output bị tăng chi tiết | Review và cập nhật test |

### 17.1. Không biến test thành nơi chứa dữ liệu thật

Test fixtures nên dùng giá trị giả như `demo@example.invalid`, ID tenant giả và secret giả không hoạt động. Nếu một lỗi chỉ tái hiện với dạng dữ liệu thực, nên tạo dữ liệu tổng hợp có cùng đặc điểm kỹ thuật (độ dài, Unicode, quan hệ, nullability), không clone hàng triệu hồ sơ production vào CI.

### 17.2. CI check không thay kiểm tra vận hành

Một test đúng trong repo không đảm bảo SDK cấu hình ngoài hệ thống hoặc provider không thay đổi sau triển khai. Cần bổ sung quan sát luồng egress, định kỳ rà quyền, schema drift, data map và inventory. Nhưng quan sát cũng phải tránh thu raw payload không cần.

## 18. Vận hành: phát hiện lệch thiết kế và xử lý thay đổi

Privacy by Design không kết thúc khi deploy. Thực tế có thể thay đổi:

- Product thêm mục đích hoặc nhóm người nhận.
- Source thêm cột `phone` hoặc thay cách xử lý attachment.
- Job BI chuyển từ aggregate sang raw export.
- Provider/SDK bật auto-capture, session replay hoặc verbose logging.
- Data owner sửa nhãn sau khi phát hiện thông tin nhạy cảm mới.
- Dữ liệu chuyển cloud account, region hoặc tenant boundary.
- Retention hoặc yêu cầu xóa thay đổi.
- Hệ thống AI thêm retrieval source, prompt cache hoặc model logging.

### 18.1. Change impact review

Khi có thay đổi, hãy rà:

1. Data map và lineage có còn đúng không?
2. Trường/mục đích/recipient nào thay đổi?
3. Có bản sao mới và retention chưa được đăng ký?
4. Nhãn nguồn/đầu ra có cần sửa và lan truyền?
5. Quyền theo actor, tenant, row và field đã được test lại?
6. Export, monitoring, backup, QA và vendor có nhận dữ liệu mới?
7. Có cần cập nhật thông tin cho người dùng hoặc quy trình xử lý theo nghĩa vụ áp dụng?
8. Đâu là bằng chứng trước khi triển khai và sau khi khắc phục?

### 18.2. Alert và audit có thể hỗ trợ nhưng không thay enforcement

Một request cross-tenant phải bị **deny tại source**, không trả payload rồi gửi email cảnh báo. Một sự kiện bị chặn cũng không chứng minh dữ liệu đã bị lộ. Nên ghi event outcome `requested/denied/completed/unknown` và theo dõi nguồn quan sát để tránh kết luận quá mức.

## 19. Roles và trách nhiệm trong thiết kế bảo vệ dữ liệu

| Vai trò | Trách nhiệm |
|---|---|
| **Product owner** | Mục đích nghiệp vụ, mức cần thiết, người dùng và quyết định sử dụng |
| **Data owner** | Ý nghĩa dữ liệu, nhãn, mục đích, chia sẻ và thời hạn |
| **Data steward** | Inventory, lineage, catalog, quy tắc classification và chất lượng metadata |
| **Architect/tech lead** | Trust boundaries, API contracts, copy minimization và ADR |
| **Backend/Frontend engineers** | Enforce authorization, projection, privacy defaults, lỗi không lộ dữ liệu |
| **Data/Analytics engineers** | Field allowlist, aggregation, BI access, staging cleanup và retention |
| **Security** | Threat model, IAM, encryption, DLP, logging, incident readiness |
| **Privacy/compliance** | Đánh giá điều kiện xử lý, nghĩa vụ, rủi ro riêng tư và review khi cần |
| **SRE/platform** | Logs, backup, restore, secrets, retention infrastructure và monitoring |
| **Vendor owner/procurement** | Bên nhận, hợp đồng, subprocessor, chuyển tiếp và exit/deletion |
| **QA/test** | Kiểm thử requirements, dữ liệu giả, hồi quy và bằng chứng nghiệm thu |

Ở nhóm nhỏ, một người có thể giữ nhiều vai trò; điều cần thiết là **quyền quyết định, quyền cấp phép, trách nhiệm thực thi và người xác minh** được nhận diện rõ. Hạ nhãn hoặc mở recipient thường có rủi ro khác với yêu cầu đọc nội bộ thông thường.

## 20. Kiểm thử dữ liệu theo lifecycle, không chỉ qua một endpoint

Một hệ thống có thể vượt qua unit test nhưng vẫn vi phạm mục tiêu minimization ở queue, log hoặc export. Bộ test cần kết hợp:

| Ca | Tình huống | Kỳ vọng |
|---|---|---|
| Form thu thập | UI yêu cầu dữ liệu không cần | Trường bị bỏ hoặc có căn cứ và tùy chọn hợp lý |
| API GET đúng scope | Assigned agent đọc đơn của mình | Chỉ trường được duyệt |
| API GET sai tenant | User thay `order_id` | Deny tại nguồn, không trả dữ liệu |
| Trường mới trong DB | `customer_phone` thêm vào entity | Không tự xuất API/event/ETL |
| Event contract | Developer thêm `rawRequest` | Collector reject/quarantine và test fail |
| Notification provider | Chỉ cần kênh và trạng thái | Không thấy full order/payment/history |
| SDK auto-capture | URL có token trong query | Không gửi raw query/secret |
| Logging | Exception tại endpoint nhận PII | Không log raw request/response |
| DLQ failure | Message retry thất bại | Có TTL, hạn quyền và không giữ payload dư |
| Analytics report | Chỉ cần số đơn theo tháng | Không phải copy danh tính khách |
| Small-group output | Vùng chỉ có một người/đơn | Disclosure review, hạn quyền hoặc giảm granularity |
| Session/cookie defaults | Tính năng tùy chọn chưa đủ điều kiện | Không tự mở collection ngoài policy |
| Role revocation | Agent hết assignment | Quyền bị thu hồi theo thiết kế |
| Search/RAG | Model tìm tài liệu tenant A | Không nhận chunk tenant B |
| Vendor integration | Recipient mới | Purpose/recipient/retention review trước gửi |
| Copy inventory | Bucket raw mới thiếu owner | Phát hiện và review |
| Retention expiry | Hết mục đích xử lý | Cleanup/điều kiện giữ hợp lệ và verification |
| Deletion request | Primary đã xóa | Index, cache, export, vendor có trạng thái xác minh |
| Restore | Snapshot cũ được khôi phục | Reapply nhãn, quyền và deletion records trước serving |
| QA | Test lỗi production đặc thù | Dữ liệu giả lập hoặc ngoại lệ giới hạn |
| Break-glass | Responder cần đọc hồ sơ | Scope, thời gian, audit, hậu kiểm |
| Alert | DLP thấy ứng viên secret | Không copy giá trị thô vào alert |

### 20.1. Kiểm thử negative cases là bắt buộc

Chỉ kiểm thử “user hợp lệ đọc được dữ liệu” sẽ bỏ qua hầu hết lỗi phân quyền. Cần test **người không có quyền**, **tenant khác**, **mục đích chưa duyệt**, **field mới**, **recipient mới**, **job lỗi**, **timeout**, **restore** và **dữ liệu không được phân loại**.

### 20.2. Test dữ liệu giả không biến thành kho PII

Không đưa raw production dump, secret đang hoạt động hoặc hồ sơ thật vào repo/CI chỉ để test detector. Dùng fixture giả mô tả format, nhóm nhạy cảm và quan hệ; nếu phải dùng dữ liệu thực vì nhu cầu đặc thù, cần review, giảm phạm vi, tách quyền và kế hoạch cleanup.

## 21. Tình huống thực hành: thiết kế dịch vụ chăm sóc đơn hàng từ đầu

Một nền tảng nhiều tenant dự định xây tính năng **theo dõi tình trạng đơn và gửi thông báo**. Thiết kế ban đầu:

~~~text
Customer Web
  -> GET /orders/{orderId}
  -> backend trả full Order entity
  -> frontend chỉ hiển thị status

Orders DB
  -> nightly full export to Support DB
  -> full event to notification queue
  -> third-party analytics SDK with auto-capture
  -> verbose request logging to APM
  -> weekly production snapshot for QA
  -> backup/replica
~~~

Các trường trong entity:

~~~text
order_id, tenant_id, customer_id, customer_name,
email, phone, delivery_address, order_total,
payment_reference, negotiated_discount,
status, promised_delivery_at, delivered_at,
internal_note, support_thread_ref
~~~

### 21.1. Nhiệm vụ cho người học

1. Viết **purpose specification** cho “xem trạng thái” và “gửi thông báo”, nêu rõ hai mục đích có thể có field/recipient khác nhau.
2. Tạo **data necessity matrix** cho từng trường.
3. Vẽ lại data-flow diagram có thể bỏ full export sang Support DB.
4. Xác định **nhãn và rủi ro** của email, điện thoại, địa chỉ, payment reference, ghi chú nội bộ và event output.
5. Thiết kế API response tối thiểu và row-level authorization theo tenant/assignment.
6. Thiết kế event contract không chứa full order; đề xuất luồng cung cấp liên hệ cho provider có quyền.
7. Xác định các bản sao ở analytics SDK, APM, queue, DLQ, QA, cache, backup và provider.
8. Đề xuất privacy defaults và UX phù hợp khi người dùng chọn kênh thông báo, tách mục đích phụ.
9. Xây policy retention/copy registry cho mỗi nơi lưu cần thiết.
10. Đề xuất cách xử lý khi đơn đã hoàn tất và có yêu cầu xóa/hạn chế hợp lệ.
11. Xây tối thiểu tám test, gồm cross-tenant, field drift, raw log, vendor egress, DLQ, restore và deletion.
12. Nêu trade-off availability nếu Support chuyển từ full clone sang read-through API, và phương án khắc phục.
13. Viết một ADR ngắn giải thích lựa chọn kiến trúc theo business value và giảm rủi ro.
14. Xác định ai duyệt trường mới, mục đích mới, recipient mới và hạ nhãn.
15. Chỉ rõ bằng chứng nào cần lưu để chứng minh feature đạt privacy acceptance criteria.

### 21.2. Một phương án kiến trúc đề xuất

~~~mermaid
flowchart TD
  U["Customer / authorized agent"] --> A["Scoped Order Status API"]
  A --> B[("Orders DB<br/>row policy + field scope")]
  B --> A
  A --> C["Minimal DTO<br/>status + updatedAt"]
  C --> U
  B --> E["Minimal status event"]
  E --> N["Notification service<br/>authorized recipient"]
  N --> P["Approved notification provider"]
  A -. "metadata only" .-> L["Audit / tracing"]
  B --> R["Approved aggregate<br/>quality analytics"]
  B --> K["DR backup<br/>controlled lifecycle"]
  E -. "retry with TTL" .-> Q["Queue / DLQ"]
~~~

**Ý tưởng chính:** không thêm bảng clone toàn bộ khách hàng để Support xem một cột. Nếu cần cache trạng thái để đáp ứng tải cao, cache phải giảm trường, giới hạn quyền, có TTL và invalidation. Dữ liệu provider nhận được giới hạn cho thông báo cụ thể, không tự nhận toàn bộ lịch sử đơn.

### 21.3. Gợi ý data contract

~~~yaml
contract_id: order-status-notification
purpose: shipment_notification
source: commerce.orders
authorized_scope:
  order_relationship: verified
  tenant_isolation: required
payload:
  fields:
    - shipment_ref
    - shipment_status
    - notification_channel_ref
  forbidden:
    - full_order_entity
    - payment_reference
    - full_purchase_history
    - negotiated_discount
    - internal_note
controls:
  reject_unknown_fields: true
  recipient_approval: required
  no_raw_payload_logging: true
  retry_queue_retention_ref: policies/notification-retry
classification:
  output_level: reviewed_per_actual_payload
lifecycle:
  provider_retention_ref: policies/notification-provider
  deletion_verification: required_when_applicable
governance:
  owner: notification-platform
  version: 1
  review_on: [new_purpose, new_recipient, schema_change]
~~~

Trong một triển khai thực, cần xác định `notification_channel_ref` được dereference thế nào, bởi actor nào và trong phạm vi nào. Nếu provider cần email/số liên hệ để gửi, chỉ truyền kênh được chọn và thông tin cần thiết vào thời điểm phù hợp, không dùng trường `ref` như cách tránh kiểm soát quyền.

### 21.4. Hướng giải theo rủi ro

| Thành phần thiết kế cũ | Rủi ro | Hành động |
|---|---|---|
| Full entity API | Lộ trường không cần, IDOR/BOLA | Scoped query, DTO allowlist, test |
| Full Support DB clone | Bản sao dư, lệch nhãn/retention | Authorized API/view hoặc cache tối thiểu |
| Full notification event | Queue/provider giữ PII dư | Event contract, projection, retry TTL |
| Auto-capture analytics SDK | URL, IP, session hoặc form dư | Cấu hình, traffic test, purpose review |
| Verbose APM | Raw customer/payment data trong log | Metadata-only logging, evidence riêng khi cần |
| Production snapshot QA | Mở rộng người đọc dữ liệu thật | Synthetic fixtures, ngoại lệ có giới hạn |
| Backup/replica | Dữ liệu tồn tại sau xóa primary | RPO/RTO, lifecycle, restore safeguards |
| New AI summarization | Prompt/index/provider tạo bản sao mới | Context tối thiểu, quyền retrieval, vendor review |

Một lời giải tốt **không chọn “xóa hết backup”** để giảm bản sao. Backup cần được đánh giá theo mục tiêu DR và nghĩa vụ, sau đó quản trị vòng đời chứ không tự bỏ tính sẵn sàng.

## 22. Sai lầm thường gặp khi áp dụng Data protection từ đầu

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chờ audit cuối dự án mới nghĩ đến privacy | Kiến trúc đã gắn chặt với raw data | Thêm privacy requirements ở discovery và design |
| Coi encryption là đủ | Vẫn thu/chia sẻ quá mức | Xác định purpose, field necessity, access và lifecycle |
| Lấy full entity rồi ẩn trên UI | API/client vẫn thấy dữ liệu | DTO projection trước response |
| Dùng `SELECT *` trong ETL | Trường nhạy cảm mới tự tới BI | Field allowlist và contract testing |
| Default bật mọi analytics SDK | Auto-capture ngoài mục đích | Kiểm tra event, cấu hình và egress |
| Coi Internal là mọi nhân viên được xem | Quá quyền theo tenant/nhiệm vụ | Row/field access và purpose |
| Chỉ vẽ DB nhưng bỏ log/queue/vendor | Không kiểm kê bản sao | Data flow theo cả đường phụ |
| Coi hash/token là dữ liệu Public | Có thể liên kết hoặc tra ngược | Đánh giá linkability và quyền |
| Gắn nhãn output bằng nhãn thấp tự động | Small-group, join, inference | Output review và evidence |
| Xóa ở primary rồi đóng case | Index/backup/provider còn | Downstream reconciliation và restore gate |
| Chỉ test trường hợp hợp lệ | Lỗi cross-tenant/field leak vẫn tồn tại | Negative/integration tests |
| Test bằng production dump | QA/CI chứa bản rõ thật | Synthetic data hoặc ngoại lệ quản trị |
| Ngại thêm latency nên bỏ authorization | Dữ liệu ngoài nhiệm vụ bị đọc | Tối ưu index/architecture, không bypass |
| Coi audit event là dữ liệu vô hại | Metadata có thể định danh | Least privilege và retention cho log |
| Tự đổi mục đích vì dataset sẵn có | Purpose drift và recipient drift | Change review và quyền độc lập |
| Break-glass không giới hạn | Quyền admin trở thành quyền đọc vô hạn | Scope, thời hạn, audit và hậu kiểm |
| Quy định TTL tùy tiện cho mọi nhãn | Không khớp purpose/nghĩa vụ | Lifecycle policy theo loại xử lý |
| Thiết kế không có owner | Không ai quyết/xác minh khi hệ thống đổi | Ownership, version và review trigger |
| Có checklist nhưng không có test | Không chứng minh thực thi | Acceptance criteria và evidence |
| Gọi “đã compliant” từ một bản thiết kế | Kết luận vượt bằng chứng | Kiểm chứng kỹ thuật và review nghĩa vụ áp dụng |

## 23. Checklist nghiệm thu Privacy by Design — Data protection từ đầu

- [ ] Tính năng có mục đích và owner được xác định.
- [ ] Có bản map business question → dữ liệu tối thiểu → output mong muốn.
- [ ] Mỗi trường nhạy cảm có lý do thu/xử lý và phạm vi sử dụng.
- [ ] Có data inventory/data-flow diagram cho cả log, queue, cache, backup, QA và vendor.
- [ ] Đã phân loại source, output và dữ liệu phái sinh theo rủi ro thực.
- [ ] Đã phân tích over-collection, linkability, IDOR/BOLA, side channels và purpose drift.
- [ ] Không tự gửi full entity hoặc raw request sang API/event/analytics.
- [ ] Default settings không mở rộng người nhận/mục đích hoặc logging ngoài nhu cầu.
- [ ] API có row/field authorization và kiểm thử negative cases.
- [ ] Mọi dữ liệu giao dịch/cá nhân đi ra ngoài đều có recipient và data contract.
- [ ] Event/SDK có schema allowlist, không tự thêm field nhạy cảm.
- [ ] ETL/BI ưu tiên projection/aggregation tại nguồn và kiểm soát small-group inference.
- [ ] Log/APM không chứa raw PII/secret theo mặc định; chứng cứ đặc biệt có luồng riêng.
- [ ] Các bản sao tạm, retry, DLQ, staging, test và index có owner/TTL/cleanup.
- [ ] Backup/replica cần thiết có RPO/RTO, quyền, retention và restore test.
- [ ] Có cơ chế xử lý xóa/hạn chế theo nguồn và downstream, không đóng sớm khi chưa xác minh.
- [ ] AI/RAG retrieval lọc quyền trước khi lấy context, model/provider chỉ nhận dữ liệu cần.
- [ ] Vendor/SDK được review theo mục đích, trường, nơi xử lý, retention và exit plan.
- [ ] Mã hóa, quản lý khóa, IAM và least privilege được thiết kế phù hợp.
- [ ] User stories có acceptance criteria kiểm chứng được về quyền, schema, logs và lifecycle.
- [ ] ADR, schema metadata, policy version và data contracts có owner và lịch sử.
- [ ] CI/CD kiểm tra field drift, event drift, cross-tenant, logging và cấu hình lưu trữ.
- [ ] Có test hoạt động lỗi/retry/restore và dữ liệu chưa được phân loại.
- [ ] Có monitoring để phát hiện drift nhưng không tạo bản sao nhạy cảm mới.
- [ ] Có review trigger khi mục đích, recipient, schema, nhãn, retention hoặc provider thay đổi.
- [ ] Có người chịu trách nhiệm phê duyệt, vận hành và xác nhận bằng chứng nghiệm thu.
- [ ] Những nghĩa vụ/đánh giá chuyên sâu áp dụng được chuyển đúng đơn vị phụ trách, không suy từ checklist kỹ thuật đơn lẻ.

**Điểm cần ghi nhớ:** *Data protection từ đầu* không phải bước “thêm privacy vào cuối sprint”. Đó là **cách biến mục đích nghiệp vụ thành giới hạn dữ liệu và kiểm soát có thể thực thi ngay trong kiến trúc**: thu ít, đọc đúng dòng và đúng trường, dùng đúng mục đích, chia sẻ đúng bên nhận, tránh bản sao không cần, có retention và xóa đến hết vòng đời. Thiết kế chỉ được xem là đáng tin khi **hợp đồng, code, cấu hình, kiểm thử và vận hành cùng chứng minh** những điều kiện đó.

