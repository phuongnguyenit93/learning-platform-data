# Third-party scope – Giới hạn phạm vi chia sẻ dữ liệu cho bên thứ ba

**Third-party scope** là phạm vi dữ liệu, mục đích, hành động, người nhận và thời hạn được cho phép khi một tổ chức cung cấp hoặc cho phép **bên thứ ba** xử lý dữ liệu. Trong nguyên tắc **minimization chia sẻ**, thiết kế đúng không phải “gửi toàn bộ dữ liệu cho đối tác rồi yêu cầu họ tự lọc”, mà là **chỉ chia sẻ những trường, bản ghi, khoảng thời gian và khả năng truy cập thật sự cần cho một mục đích đã xác định**.

Ví dụ, một nền tảng thương mại điện tử tích hợp đối tác giao hàng. Để giao một kiện hàng, đối tác có thể cần mã giao, tên người nhận, địa chỉ giao và một phương thức liên lạc phù hợp. Họ thường **không cần** ngày sinh khách hàng, lịch sử mua hàng đầy đủ, nội dung ticket hỗ trợ, phương thức thanh toán, hoặc các bản scan giấy tờ không liên quan. Ngay cả trường cần thiết cũng không nhất thiết được phép sử dụng cho tiếp thị, huấn luyện mô hình hoặc chia sẻ với một đối tác khác.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, kiểm soát third-party scope liên kết **kiểm kê, phân loại nhạy cảm, mục đích xử lý và giới hạn chia sẻ** với các giải pháp kỹ thuật: payload theo allowlist, row-level authorization, masking, tokenization, aggregation, hợp đồng API, kiểm soát export, thời hạn truy cập, retention, xóa và bảo vệ bản sao, log, môi trường thử nghiệm trong toàn bộ vòng đời.

> **Nguyên tắc trọng tâm:** quyền nhận dữ liệu không phải là một cờ YES/NO chung. Một quyết định chia sẻ phải trả lời rõ **bên nào – vì sao – được xem gì – cho đối tượng nào – bằng thao tác nào – trong bao lâu – đưa tiếp cho ai – xử lý và xóa thế nào**.

## 1. Vì sao chia sẻ cho bên thứ ba cần một phạm vi riêng?

Khi dữ liệu được đưa ra khỏi ranh giới kiểm soát trực tiếp, tổ chức có thêm đường truy cập và những khả năng xử lý khó quan sát hơn. Một bên nhận có thể lưu vào database, cache, log, công cụ hỗ trợ vận hành, kho backup, hệ thống phân tích hoặc dịch vụ phụ trợ của họ.

| Rủi ro | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Chia sẻ quá nhiều trường** | Đối tác vận chuyển nhận đầy đủ customer profile | Tăng dữ liệu cá nhân ngoài mục đích giao hàng. |
| **Chia sẻ quá nhiều bản ghi** | API trả mọi đơn trong tháng cho một tài xế | Người nhận tiếp xúc đơn ngoài phạm vi nhiệm vụ. |
| **Tái sử dụng ngoài mục đích** | Dữ liệu giao hàng chuyển sang marketing analytics | Purpose creep và người nhận mới chưa được duyệt. |
| **Quyền kéo dài không cần thiết** | API key vẫn dùng sau khi hợp đồng kết thúc | Có thể tiếp tục trích xuất dữ liệu. |
| **Nhân bản qua chuỗi bên nhận** | Nhà cung cấp chính chuyển dữ liệu cho subcontractor | Tăng phạm vi xử lý ngoài sơ đồ ban đầu. |
| **Rò rỉ gián tiếp qua log** | Proxy bên ngoài ghi request body có số điện thoại | Có thêm bản sao không nằm trong thiết kế chia sẻ. |
| **Thiếu đường xử lý hết hạn** | Đối tác giữ CSV sau khi hoàn tất đợt đối soát | Retention và xóa không còn được kiểm chứng. |
| **Khôi phục dữ liệu cũ** | Backup của đối tác hồi sinh bản đã được xử lý | Dữ liệu quay lại luồng vận hành ngoài dự kiến. |

**Mã hóa khi truyền, xác thực đối tác và ký hợp đồng** là những lớp kiểm soát quan trọng, nhưng không làm dữ liệu thừa trở nên cần thiết. Đối tác có thể được xác thực hợp lệ mà vẫn nhận **quá nhiều dữ liệu** nếu API trả nguyên entity từ hệ thống nguồn.

## 2. Định nghĩa scope theo nhiều chiều

Một grant chia sẻ dữ liệu nên được biểu diễn bằng nhiều chiều độc lập.

| Chiều scope | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Recipient** | Tổ chức, service, tenant hoặc đơn vị cụ thể nào được nhận? | carrier-partner-A, không phải “mọi đối tác”. |
| **Purpose** | Hoạt động nào được phép? | DELIVERY_FULFILLMENT, không phải CUSTOMER_PROFILING. |
| **Dataset/resource** | Nguồn và loại hồ sơ nào? | Đơn giao được phân công, không phải toàn bộ customer database. |
| **Field/column** | Thuộc tính nào thực sự cần? | deliveryRef, receiverName, deliveryZone, contactRelayRef. |
| **Row/subject** | Bản ghi/khách hàng thuộc phạm vi nào? | Chỉ các đơn đang được giao cho đối tác đó. |
| **Action** | Được đọc, cập nhật trạng thái, tải file, export hay chuyển tiếp? | READ_ASSIGNED_DELIVERY, UPDATE_DELIVERY_STATUS. |
| **Granularity** | Cần chi tiết đến mức nào? | Khu vực giao thay vì tọa độ chính xác ở bước ước tính. |
| **Time** | Có hiệu lực khi nào, kéo dài đến đâu? | Khi nhiệm vụ giao còn active; hết quyền sau khi kết thúc. |
| **Channel/environment** | Qua API, event, portal, batch, test, production? | API production đã duyệt; không cho debug dump sang sandbox. |
| **Location/transfer** | Dữ liệu được xử lý/lưu ở đâu và ai có thể truy cập từ đâu? | Các địa điểm/điểm nhận đã đánh giá theo quy tắc áp dụng. |
| **Onward sharing** | Có được chuyển tiếp cho subprocessors hoặc bên khác? | Chỉ danh sách/phạm vi được chấp thuận. |
| **Retention/disposition** | Giữ bao lâu, sự kiện hết hạn và xử lý các bản sao thế nào? | Theo nhiệm vụ giao và chính sách hồ sơ tương ứng. |

Các chiều này phải được **kiểm tra cùng lúc**. Đối tác có quyền nhận tên và phương thức liên hệ của người nhận **không có nghĩa** họ được tải mọi danh bạ hoặc gửi dữ liệu đó tới bên quảng cáo.

### Ví dụ scope dưới dạng câu đầy đủ

“Carrier A được xem tên người nhận, vùng giao và contact relay của **các đơn đang được giao cho Carrier A**, chỉ nhằm **hoàn tất giao hàng**, bằng API được xác thực, không được tải bulk customer history, không dùng cho mục đích khác, và có cơ chế kết thúc quyền cùng xử lý bản sao theo chính sách được duyệt.”

Cách mô tả này rõ hơn nhiều so với trường cấu hình đơn giản như thirdPartyAccess=true.

## 3. Third party là ai? Vai trò phải được xác định theo quan hệ thực tế

Trong một quy trình có thể có **bên xử lý theo chỉ dẫn**, **bên tự quyết định mục đích**, **bên cùng tham gia quyết định**, **nhà cung cấp hạ tầng**, **đơn vị phụ trợ** hoặc **người nhận đầu ra đã tổng hợp**. Tên gọi pháp lý cụ thể phụ thuộc quy định áp dụng và hợp đồng; không thể suy ra vai trò chỉ từ việc một tổ chức được gọi là “vendor”.

| Mối quan hệ minh họa | Ví dụ | Câu hỏi quan trọng |
| --- | --- | --- |
| **Nhà cung cấp xử lý theo chỉ dẫn** | Dịch vụ gửi email thay mặt nền tảng | Dùng dữ liệu theo chỉ dẫn nào, có quyền reuse không? |
| **Đối tác có hoạt động riêng** | Đơn vị vận chuyển thực hiện trách nhiệm giao nhận | Mỗi bên có mục đích và nghĩa vụ độc lập nào? |
| **Subprocessor/nhà thầu phụ** | Dịch vụ lưu trữ hoặc chăm sóc khách của nhà cung cấp chính | Bên nào được tiếp cận dữ liệu, ở vị trí nào? |
| **Bên cung cấp SDK/analytics** | Script đo hiệu suất hoặc hỗ trợ chat nhúng trên web | SDK tự thu field, event hoặc định danh nào? |
| **Người nhận báo cáo** | Nhà đầu tư/đối tác nhận chỉ số vận hành | Kết quả có đủ tổng hợp, có thể suy luận chủ thể không? |
| **Nhà cung cấp AI/OCR** | Xử lý tài liệu hoặc phân loại nội dung | Dữ liệu gốc có được gửi ra ngoài, lưu lại hoặc dùng để cải thiện dịch vụ không? |

**Việc phân vai không thay phép kiểm tra tính cần thiết.** Dù đối tác có nghĩa vụ bảo mật, vẫn phải xác định họ cần những trường nào và liệu mục đích có thể đạt bằng API tác vụ, token hoặc kết quả tổng hợp.

Với dữ liệu cá nhân, các vấn đề về căn cứ xử lý, thông báo, vai trò, hợp đồng, chuyển dữ liệu và quyền của chủ thể phải được đánh giá theo **khuôn khổ và bối cảnh cụ thể**. Bài này trình bày mô hình quản trị kỹ thuật, **không quy định thời hạn pháp luật hoặc hợp đồng bắt buộc chung cho mọi quốc gia**.

## 4. Bắt đầu từ data inventory và recipient register

Không thể giới hạn chia sẻ nếu chưa biết dữ liệu đi tới đâu. Cần có **recipient register** hoặc một phần tương đương của data map.

| Metadata cần quản lý | Ví dụ giá trị |
| --- | --- |
| **recipientId / legalEntityRef** | Carrier A, mail-delivery-provider, analytics-vendor. |
| **Relationship owner** | Logistics owner, Marketing owner, Security owner. |
| **Approved purpose** | DELIVERY_FULFILLMENT, TRANSACTIONAL_NOTICE. |
| **Service/action** | Tạo vận đơn, gửi thông báo, cập nhật trạng thái giao. |
| **Source of record** | order-service, contact-service, support-service. |
| **Data categories/labels** | CONTACT_DATA, DELIVERY_ADDRESS; CONFIDENTIAL theo bối cảnh. |
| **Allowed fields and rows** | Field allowlist và cách xác minh đơn được phân công. |
| **Ingress/egress channels** | API, webhook, SFTP, CSV export, admin portal, SDK. |
| **Authn/Authz details** | Service identity, scope, tenant, key rotation, owner. |
| **Subprocessors/onward recipients** | Danh sách hoặc policyRef được phê duyệt. |
| **Data locations and transfer review** | Vùng xử lý/lưu trữ đã đánh giá, thay đổi cần review. |
| **Retention/deletion commitments** | Mục đích, trigger, hành động và bằng chứng. |
| **Agreement/approval refs** | Hồ sơ thẩm định, điều khoản xử lý, thay đổi phiên bản. |
| **Last verified/next review** | Ngày đối soát, bằng chứng và người chịu trách nhiệm. |

Không lưu thông tin nhạy cảm thực tế trong register nếu mã tham chiếu, loại dữ liệu và biên bản đã đủ. Bản thân danh mục đối tác và luồng dữ liệu cũng có thể là thông tin cần hạn chế quyền truy cập.

### Tìm các đường chia sẻ ít được chú ý

- API chính và webhook callback.
- File export theo lịch hoặc tải thủ công từ admin portal.
- Công cụ email/SMS, CRM, ticketing, chatbot, payment, vận chuyển.
- SDK browser/mobile và session replay.
- Error monitoring, log shipping, observability và remote support.
- Dịch vụ OCR/AI, bộ quét tài liệu và nền tảng dữ liệu.
- Object storage chia sẻ, bucket staging, pre-signed URL.
- Môi trường sandbox/test và dữ liệu gửi để tái hiện lỗi.
- Đối tác phụ trợ và nhân sự của nhà cung cấp truy cập qua console.

Một đường chia sẻ **không có mặt trong thiết kế chính thức** vẫn có thể đang hoạt động. Inventory phải đối chiếu hợp đồng, cấu hình dịch vụ, network egress, SDK và các job export đã được phép rà soát.

## 5. Necessity test cho từng bên nhận và trường dữ liệu

Một đối tác chỉ nên nhận trường được chứng minh là cần cho **hành động cụ thể**, không phải “trọn bộ object” chỉ vì tích hợp thuận tiện.

### Quy trình kiểm tra

1. **Mô tả kết quả cần có:** tạo vận đơn, gửi SMS, tính phí vận chuyển hay báo cáo hiệu quả?
2. **Liệt kê input tối thiểu** để hoàn thành nhiệm vụ, phân biệt trường bắt buộc và trường conditional.
3. **Xác định nguồn đáng tin:** tham chiếu từ SoR có đủ không, hay phải gửi plaintext?
4. **Giảm độ chi tiết:** vùng thay vì địa chỉ khi chỉ ước tính phí; masked contact thay vì contact đầy đủ khi chỉ xác nhận.
5. **Giới hạn số bản ghi:** chỉ đơn được phân công hoặc phiên cụ thể, không phải export mọi khách hàng.
6. **Giới hạn thao tác:** dùng endpoint gửi thông báo theo token thay vì cho phép đọc toàn danh bạ.
7. **Giới hạn thời điểm:** chỉ khi nghiệp vụ còn hiệu lực, không cấp key và dataset kéo dài không giới hạn.
8. **Kiểm tra onward sharing và bản sao:** ai khác sẽ nhận, SDK có ghi dữ liệu vào log không?
9. **Gắn retention, owner và điều kiện thu hồi:** không có điều kiện kết thúc là dấu hiệu scope chưa đủ.
10. **Lưu quyết định và bài test:** khi thêm field hoặc recipient, phải xem xét lại.

### Ma trận necessity cho tích hợp giao hàng

| Trường | Tác vụ ước tính giá | Giao hàng đã được phân công | Báo cáo hiệu quả vận chuyển |
| --- | --- | --- | --- |
| deliveryRef | Có thể không cần | Cần | Chỉ cần metric tổng hợp nếu phù hợp. |
| region/zone | Cần mức đủ tính phí | Cần theo tuyến | Vùng tổng hợp, tránh nhóm nhỏ. |
| deliveryAddress chi tiết | Thường chưa cần | Có thể cần | Không cần. |
| receiverName | Không cần | Có thể cần | Không cần. |
| receiverPhone | Không cần | Có thể cần một kênh liên hệ | Không cần. |
| contactRelayToken | Không cần | Có thể dùng thay phone đầy đủ | Không cần. |
| orderValue | Chỉ nếu tính phí theo giá trị được duyệt | Chỉ phần liên quan nghĩa vụ giao/thu tiền | Không xuất từng giao dịch nếu chỉ cần tổng. |
| paymentCardData | Không cần | Không cần cho tác vụ giao thông thường | Không cần. |
| customerPurchaseHistory | Không cần | Không cần | Không cần. |
| supportMessage / identityDocument | Không cần | Không mặc định cần | Không cần. |

Nếu một nghiệp vụ đặc biệt yêu cầu thu hộ tiền, kiểm tra giấy tờ hoặc đối soát chi tiết, phải tạo **nhánh scope riêng có đánh giá**, không dùng ngoại lệ để mở mặc định tất cả trường cho toàn bộ đối tác.

## 6. Phân biệt data sharing với delegated action

Không phải mọi mục đích đều đòi hỏi **trao dữ liệu gốc**. Trong nhiều trường hợp, tổ chức có thể cho bên thứ ba **thực hiện tác vụ đã được giới hạn** mà không trả toàn bộ dữ liệu.

| Nhu cầu bên nhận | Thiết kế truyền nhiều dữ liệu | Phương án giảm chia sẻ |
| --- | --- | --- |
| Gửi SMS giao hàng | Trả danh sách số điện thoại và nội dung ticket | API gửi thông báo theo contactRef/token và template được duyệt. |
| Ước tính phí giao hàng | Trả địa chỉ đầy đủ của mọi khách | Chỉ trả zone, loại kiện, thông số cần tính. |
| Xác nhận một đơn tồn tại | Trả toàn bộ hồ sơ đơn | API trả trạng thái được phép và reference. |
| Tính tỷ lệ giao đúng hạn | Export đơn hàng có tên, phone và địa chỉ | Aggregate theo kỳ/nhóm tuyến. |
| Phân loại tài liệu | Đưa nguyên kho tài liệu cho AI provider | Chỉ gửi tài liệu/đoạn cần, hoặc chạy trong vùng kiểm soát khi phù hợp. |
| Kiểm tra quyền hoặc trạng thái | Cung cấp đầy đủ thuộc tính định danh | Trả kết quả kiểm tra có thời hạn nếu đáp ứng nhu cầu. |

**Delegated action** không tự an toàn nếu service bị cho phép gọi hành động bất kỳ trên mọi người. Ví dụ một API sendByToken không được biến thành công cụ spam hoặc dò sự tồn tại của số điện thoại. Vẫn phải xác thực principal, purpose, quyền đối với resource, template và giới hạn tần suất.

## 7. Chia sẻ theo row, field, purpose và recipient

Không đủ để giới hạn trường nếu API vẫn cho phép xem **mọi bản ghi**. Không đủ để giới hạn bản ghi nếu trả nguyên payload chứa field thừa.

### Ví dụ anti-pattern

~~~json
{
  "recipient": "carrier-A",
  "deliveries": [
    {
      "orderRef": "ORD-204",
      "customerRef": "CUS-88",
      "customerEmail": "person@example.test",
      "receiverPhone": "+84xxxxxxxxx",
      "deliveryAddress": "<dia-chi>",
      "purchaseHistory": "<lich-su-mua-hang>",
      "paymentDetails": "<du-lieu-thanh-toan>",
      "supportNotes": "<noi-dung-ticket>"
    }
  ]
}
~~~

Vấn đề không nằm ở cú pháp JSON mà ở việc dữ liệu ngoài nhiệm vụ được đính kèm **vào cùng một DTO**. Nếu đây là API lấy danh sách đơn, còn cần kiểm tra dữ liệu của **đối tác khác** có thể vô tình lọt vào hay không.

### DTO chia sẻ có scope

~~~json
{
  "recipientRef": "carrier-A",
  "purposeRef": "DELIVERY_FULFILLMENT",
  "contractVersion": 2,
  "deliveries": [
    {
      "deliveryRef": "DLV-204",
      "receiverName": "Nguyen A",
      "deliveryZone": "ZONE-08",
      "deliveryAddress": "<dia-chi-giao-duoc-duyet>",
      "contactRelayRef": "contact-relay-opaque-19",
      "deliveryStatus": "READY_FOR_PICKUP"
    }
  ]
}
~~~

Đây là **ví dụ giả định**, không phải bộ trường bắt buộc cho mọi dịch vụ giao hàng. Chỉ trả deliveryAddress chi tiết khi thực sự cần hoàn tất giao hàng; nếu đối tác chỉ tính phí, có thể bỏ cả tên và địa chỉ chi tiết.

Ngoài allowlist field, server còn phải kiểm tra mỗi deliveryRef **đang được giao cho carrier-A**, thuộc tenant nào, trạng thái có còn hợp lệ và scope có còn hiệu lực. Trường recipientRef trong request không phải bằng chứng phân quyền; phải đối chiếu với **identity đối tác được xác thực**.

## 8. Kiến trúc kiểm soát egress cho bên thứ ba

~~~mermaid
flowchart TD
    A["Nguồn tin cậy: đơn, liên hệ, hỗ trợ"] --> B["Inventory + label/category + purpose"]
    B --> C["Sharing policy registry"]
    D["Partner identity + contract + approval"] --> C
    C --> E["Policy decision point: recipient/purpose/row/field/time"]
    A --> F["Adapter tạo projection tối thiểu"]
    E --> F
    F --> G["Masking / tokenize / aggregate khi phù hợp"]
    G --> H["Egress gateway + schema validation"]
    H --> I{"Đúng scope và được phép gửi?"}
    I -->|Không| J["DENY / PENDING_REVIEW + audit"]
    I -->|Có| K["Third-party API / channel đã duyệt"]
    K --> L["Delivery receipt + usage evidence"]
    L --> M["Retention / revoke / copy reconciliation"]
    H --> N["Audit metadata tối thiểu, không log payload"]
~~~

Một **egress gateway** có thể áp dụng schema, kiểm tra identity và theo dõi luồng ra ngoài. Tuy nhiên, các đường export thủ công, SDK trong trình duyệt và nhân viên nhà cung cấp có quyền console cũng cần được tính. Nếu chỉ kiểm soát một gateway nhưng dữ liệu vẫn được tải qua BI export, thiết kế sẽ bị bypass.

### Nguyên tắc placement

- **Field filtering tại nguồn hoặc adapter đáng tin** trước khi payload đi vào vùng bên thứ ba.
- **Authorization trước khi đọc/trả dữ liệu**, không chỉ lọc ở frontend sau khi đã nhận.
- **Data minimization trước logging/tracing** để tránh payload thừa trong hệ thống quan sát.
- **Egress policy và recipient binding** ở điểm gửi cuối cùng.
- **Audit theo tham chiếu** và lưu bằng chứng điều gì đã gửi, không tự tạo bản sao toàn payload để “chứng minh”.

## 9. Metadata và sharing policy có version

Một policy nên liên kết rõ recipient, purpose, dataset, field, row, action, thời hạn và nghĩa vụ khi kết thúc. YAML dưới đây **chỉ là mô hình tham khảo**, không phải cấu hình tự chạy cho một nền tảng cụ thể.

~~~yaml
thirdPartySharingPolicy:
  policyId: DELIVERY_PARTNER_SCOPED_ACCESS
  version: "2.0"
  ownerRole: logistics_data_owner
  securityReviewerRole: data_security
  approvalStatus: APPROVED
  purposeRef: DELIVERY_FULFILLMENT

  recipient:
    recipientRef: carrier-A
    relationshipRef: CARRIER_A_AGREEMENT
    serviceIdentityRef: partner-carrier-A
    subprocessorPolicyRef: APPROVED_CARRIER_SUBPROCESSORS
    transferReviewRef: CARRIER_A_TRANSFER_ASSESSMENT

  sources:
    - assetRef: delivery-orders
      sourceOfRecordRef: order-service
      dataCategoryRefs: [DELIVERY_DATA, CONTACT_DATA]
      sensitivityRef: CONFIDENTIAL
      labelVocabularyRef: DATA_LABELS@2.0

  scope:
    allowedActions: [READ_ASSIGNED_DELIVERY, UPDATE_DELIVERY_STATUS]
    allowedFields:
      - deliveryRef
      - receiverName
      - deliveryZone
      - deliveryAddress
      - contactRelayRef
      - deliveryStatus
    forbiddenFields:
      - paymentDetails
      - customerPurchaseHistory
      - supportNotes
      - identityDocument
    rowRuleRef: ACTIVE_DELIVERIES_ASSIGNED_TO_PARTNER
    purposeBound: true
    tenantBindingRequired: true
    exportBulkAllowed: false
    arbitraryFilterAllowed: false
    allowOnwardSharingOnlyByApproval: true

  lifecycle:
    grantReviewTrigger: PARTNER_ASSIGNMENT_OR_CONTRACT_CHANGE
    accessExpiryRuleRef: DELIVERY_ASSIGNMENT_ACCESS_WINDOW
    dataRetentionPolicyRef: APPROVED_CARRIER_RECORD_RETENTION
    downstreamCopyRegistryRef: CARRIER_A_RECEIVED_COPIES
    revokeOnAssignmentEnd: true
    deletionEvidencePolicyRef: THIRD_PARTY_DISPOSITION_EVIDENCE

  technicalControls:
    authPolicyRef: PARTNER_SERVICE_AUTH
    fieldProjectionEnforced: true
    rowAuthorizationEnforced: true
    auditMode: REFERENCES_AND_METADATA_ONLY
    requireContractVersion: 2
    unknownFieldAction: REJECT
    defaultOnPolicyFailure: DENY_OR_QUARANTINE

  reapprovalTriggers:
    - new_field
    - new_purpose
    - new_recipient
    - new_subprocessor
    - new_country_or_region
    - raw_export_requested
    - retention_rule_changed
~~~

Giá trị APPROVED trong ví dụ **không thay thế phê duyệt thật**. Policy registry cần lưu decisionRef và bằng chứng có thẩm quyền; service phải kiểm tra phiên bản đang được triển khai. Một policy trong YAML mà chưa được thực thi ở API, webhook, export hoặc SDK không đủ để bảo đảm phạm vi.

### Vì sao cần versioning?

| Artifact | Ví dụ | Khi nào cần review |
| --- | --- | --- |
| **Sharing policy** | DELIVERY_PARTNER_SCOPED_ACCESS@2.0 | Thêm field, thay row rule, action, recipient hoặc thời hạn. |
| **API contract** | delivery-envelope@2 | Payload hoặc ngữ nghĩa trường thay đổi. |
| **Label vocabulary** | DATA_LABELS@2.0 | Thêm/đổi category hoặc mức nhạy cảm. |
| **Asset classification revision** | delivery-orders revision 6 | Source thêm trường nhạy cảm hoặc thay mục đích. |
| **Retention policy** | CARRIER_RECORD_RETENTION@3 | Cách tính hạn, giữ/xóa hoặc xử lý bản sao đổi. |
| **Partner agreement/approval** | agreement-revision-4 | Vai trò, người nhận, điều kiện sử dụng hay subcontractor đổi. |

Không nên mặc định “thêm một trường optional” là thay đổi nhỏ: optional vẫn có thể truyền dữ liệu nhạy cảm cho bên ngoài và cần necessity/approval mới.

## 10. API authorization: không tin scope do client tự khai

Một đối tác có thể gửi header hoặc JSON chứa purposeRef, partnerId, tenantId và deliveryRef. Những giá trị này **không phải bằng chứng** họ có quyền. Server cần suy ra identity từ kênh xác thực tin cậy, ánh xạ đến grants đã phê duyệt, và kiểm tra từng resource.

### Mã giả trả dữ liệu đã giảm scope

~~~text
function getPartnerDeliveries(authenticatedPrincipal, request):
    partner = trustedPartnerRegistry.resolveByIdentity(
        authenticatedPrincipal
    )
    if partner is null or partner.status != "ACTIVE":
        deny("UNKNOWN_OR_INACTIVE_PARTNER")

    policy = trustedSharingRegistry.getActivePolicy(
        recipientRef = partner.reference,
        action = "READ_ASSIGNED_DELIVERY"
    )
    if policy is null or not policy.approvedForEnforcement:
        deny("NO_APPROVED_SHARING_POLICY")

    assertRequestFiltersWithinApprovedContract(
        request, policy.scope
    )
    assertPurposeAuthorized(
        principal = authenticatedPrincipal,
        approvedPurpose = policy.purposeRef
    )

    assignedRecords = trustedDeliverySoR.findOnlyAuthorizedRows(
        partnerRef = partner.reference,
        tenantRef = partner.trustedTenant,
        stateRuleRef = policy.scope.rowRuleRef,
        cursor = request.cursor
    )

    result = []
    for each record in assignedRecords:
        if not trustedPolicy.canShareRecord(
            principal = authenticatedPrincipal,
            recipient = partner,
            purpose = policy.purposeRef,
            resource = record,
            action = "READ_ASSIGNED_DELIVERY"
        ):
            continue

        fields = trustedProjection.projectAllowlistedFields(
            record, policy.scope.allowedFields
        )
        result.add(applyApprovedMaskingAndRelay(fields, policy))

    validated = trustedEgressValidator.validateSchema(
        result, contractVersion = policy.apiContractVersion
    )
    safeAudit(
        actorRef = authenticatedPrincipal.reference,
        recipientRef = partner.reference,
        policyRef = policy.reference,
        action = "READ_ASSIGNED_DELIVERY",
        recordCount = validated.size,
        outcome = "ALLOW"
    )
    return validated
~~~

**Quan trọng:** row authorization phải áp dụng cả cho endpoint chi tiết, danh sách, tìm kiếm, webhook, retry và file export. Nếu GET /deliveries được giới hạn nhưng GET /deliveries/{id} không kiểm tra assignment, đối tác vẫn có thể đọc đơn ngoài phạm vi.

Trong hệ thống thật cần thêm pagination an toàn, chống enumeration, consistency khi đơn chuyển đối tác, revocation giữa chừng, tenant isolation, rate limit, bảo vệ file tải và kiểm soát lỗi. Không đưa toàn bộ raw records vào result trước khi lọc để rồi vô tình log hoặc cache chúng.

## 11. File export, batch transfer và kênh SFTP

Một số đối tác cần dữ liệu theo lô vì quy trình vận hành hoặc tương thích hệ thống. **Batch export thường có rủi ro cao hơn API được giới hạn** do một file chứa nhiều bản ghi có thể bị sao chép và giữ lại ngoài kiểm soát.

### Checklist trước khi xuất lô

1. Có lý do đã duyệt vì sao **API theo tác vụ hoặc aggregate** không đủ?
2. File chỉ chứa **bản ghi và trường được phép cho đối tác đó**?
3. Có tách rõ từng tenant, kỳ và loại hợp đồng?
4. Có loại file đính kèm, free text, secret và ID không cần?
5. File được **tạo trong vùng tin cậy**, không kết xuất raw rồi lọc thủ công?
6. Có encryption, xác thực người nhận, kênh truyền và quyền tải phù hợp?
7. Link download hoặc tài khoản nhận có expiry, giới hạn một lần/nhiều lần hợp lý?
8. Có chống gửi nhầm recipient, kiểm tra naming và không gắn PII vào tên file?
9. Có quản lý file tạm, retry/DLQ, bản ở storage staging và backup?
10. Có xác nhận giao nhận, chính sách retention/xóa và bằng chứng từ bên nhận?

### Ma trận phương án chia sẻ

| Phương án | Khi phù hợp | Điều phải kiểm soát |
| --- | --- | --- |
| **Task API** | Gửi lệnh hoặc trạng thái từng tác vụ | Authz từng resource/action, idempotency và không trả raw quá mức. |
| **Scoped query API** | Đối tác cần xem các công việc được phân công | Row/field/purpose/tenant/time rules, pagination và rate limits. |
| **Event/webhook** | Cần cập nhật khi một sự kiện xảy ra | DTO tối thiểu, retry, chữ ký/xác thực, replay, payload lifecycle. |
| **Batch file** | Đối tác cần nhập tập dữ liệu đã được phê duyệt | Pre-export projection, recipient binding, expiry, audit và xóa các bản sao. |
| **Aggregate report** | Chỉ cần số liệu hợp đồng/SLA | Rủi ro nhóm nhỏ, differencing, mức công bố và quyền filter. |
| **Portal** | Nhân viên đối tác cần tra cứu có kiểm soát | Identity cá nhân, phân quyền, download/clipboard, session và export. |

“Đã mã hóa ZIP” không có nghĩa file được tối thiểu hóa: mọi thông tin gốc vẫn có thể được giải nén bởi người có khóa.

## 12. Webhook và event: không truyền nguyên entity

Event-driven integration dễ dẫn đến việc publish nguyên bản customer/order object để “consumer nào cần thì lấy”. Đây là anti-pattern khi đối tác chỉ cần một phần nhỏ.

### Ví dụ event tối thiểu

~~~json
{
  "eventType": "DeliveryAssignmentChanged",
  "eventId": "evt-72a",
  "contractVersion": 2,
  "recipientRef": "carrier-A",
  "purposeRef": "DELIVERY_FULFILLMENT",
  "deliveryRef": "DLV-204",
  "newStatus": "ASSIGNED",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Nếu đối tác cần địa chỉ ở bước lấy hàng, hãy cung cấp thông tin đó qua endpoint riêng với quyền theo assignment còn hiệu lực. Không tự phát tán contact details cùng mọi status event.

### Những trường hợp đặc biệt

- **Retry sau khi đã thu hồi assignment:** phải kiểm tra thời điểm và quyền hiện hành trước khi replay dữ liệu nhạy cảm.
- **DLQ giữ payload:** cần TTL, quyền hạn chế và biện pháp xóa/giảm dữ liệu.
- **Webhook gửi nhầm endpoint:** cần identity binding, allowlist đích, kiểm soát thay đổi cấu hình.
- **Debug event:** không ghi raw customer entity vào log để khắc phục lỗi hợp đồng.
- **Phiên bản event cũ:** consumer chưa hiểu nhãn hoặc trường mới phải có fallback an toàn.

EventId và deliveryRef cũng có thể dùng liên kết hồ sơ; không tự coi metadata là hoàn toàn công khai.

## 13. SDK bên thứ ba, tracking, session replay và script nhúng

Không phải mọi chia sẻ đều diễn ra từ backend. Khi nhúng một SDK hoặc script bên thứ ba trong ứng dụng web/mobile, SDK có thể tiếp cận **nội dung trên màn hình, thông tin trình duyệt, hành vi người dùng, địa chỉ IP, URL, form input, thiết bị hoặc thông tin đăng nhập** tùy quyền và cấu hình.

| Nguồn dữ liệu | Cách thu quá mức | Thiết kế giảm scope |
| --- | --- | --- |
| **Product analytics** | Tự thu mọi input/click kèm email và số điện thoại | Chỉ gửi event đã chọn và thuộc tính không cần định danh. |
| **Session replay** | Ghi lại màn hình thanh toán, form nhận dạng, ticket có PII | Loại vùng nhạy cảm, tắt capture khi cần, kiểm thử payload thực. |
| **Error tracker** | Đính kèm nguyên request/response, local storage hoặc headers | Structured error code, route template, correlationRef, scrubbing tại nguồn. |
| **Support widget** | Đọc profile đầy đủ khi chỉ cần mở ticket | Cấp claim và field theo phiên hỗ trợ, quyền có thời hạn. |
| **Advertising SDK** | Nhận conversion với định danh/cross-context tracker | Đánh giá purpose/permission riêng; tránh gửi dữ liệu ngoài phạm vi được phép. |
| **A/B testing** | Gửi mọi thuộc tính account để phân nhóm | Chỉ gửi nhóm thí nghiệm, feature flag hoặc kết quả cần. |
| **Remote diagnostic SDK** | Ghi trace có token hoặc dữ liệu trong bộ nhớ | Giới hạn access, thời gian và loại log. |

**Ẩn email trên giao diện bằng CSS không bảo đảm SDK không thu được dữ liệu**. Phải kiểm tra network calls thực tế và pipeline capture, bao gồm bản ghi replay và dữ liệu lỗi của đối tác, trong phạm vi được ủy quyền.

Nếu dùng SDK nhúng, cần ghi rõ **phiên bản, người nhận, mục đích, trường dữ liệu, retention, chuyển tiếp cho nhà cung cấp của SDK, cơ chế opt-in/opt-out hoặc điều kiện hợp lệ nếu áp dụng**, và trigger rà soát khi SDK đổi tính năng.

## 14. AI/OCR và nhà cung cấp phân tích: không mặc định gửi raw content

Một đối tác AI/OCR có thể yêu cầu gửi tài liệu hoặc nội dung hội thoại để xử lý. Nhưng **đầu vào tối thiểu** phụ thuộc chính xác tác vụ:

- Chỉ phân loại loại tài liệu: có thể dùng metadata hoặc nội dung rút gọn nếu đủ độ chính xác.
- Trích xuất một trường: ưu tiên đoạn/region cần OCR thay vì toàn bộ kho tài liệu, nếu khả thi.
- Tóm tắt ticket: chỉ chọn ticket và trường đúng phạm vi, không đính kèm hồ sơ khách hàng đầy đủ.
- Tính chỉ số hoạt động: dùng aggregate thay vì đưa raw records sang model.
- Debug lỗi: dùng synthetic case hoặc mẫu đã được duyệt, không xuất toàn bộ production logs.

Phải xét dữ liệu đầu vào, dữ liệu đầu ra, prompt/context, embeddings, cache, log, công cụ gán nhãn, checkpoint, bản sao lưu, nhà cung cấp phụ và tùy chọn sử dụng dữ liệu để cải thiện dịch vụ. **Không mặc định embedding hoặc văn bản đã băm là ẩn danh**.

Nếu tính toán cần chạy tại bên thứ ba, xác định rõ **có được giữ nội dung sau khi hoàn tất hay không, phạm vi xử lý nhân sự, địa điểm, lịch xóa và bằng chứng**. Một lời quảng cáo “không huấn luyện trên dữ liệu” không tự giải quyết retention hoặc access của toàn bộ các thành phần liên quan.

## 15. Onward sharing và chuỗi subprocessor

Đối tác chính có thể thuê thêm nhà thầu phụ để lưu trữ, hỗ trợ khách hàng, gửi thông báo hoặc xử lý dữ liệu. **Phạm vi chia sẻ phải đi theo chuỗi người nhận**, không dừng ở hợp đồng với một tên pháp nhân.

### Ma trận chuỗi xử lý

| Bên | Mục đích được đề xuất | Dữ liệu có thể nhận | Điều kiện cần |
| --- | --- | --- | --- |
| Nền tảng nguồn | Quản lý đơn và khách hàng | Dữ liệu nghiệp vụ theo role | Quản trị SoR, classification và policy. |
| Carrier A | Hoàn tất giao hàng | Thông tin giao đã giảm scope | Phân quyền assignment, thời hạn và hợp đồng. |
| Carrier A route optimizer | Tối ưu tuyến | Đơn/tọa độ chỉ khi cần, có thể giảm mức chính xác | Rà soát nhà thầu phụ, không nhận lịch sử mua hàng. |
| Messaging subprocessor | Gửi liên lạc giao hàng | Số/kênh và nội dung tối thiểu hoặc API relay | Không reuse, quyền/retention được giới hạn. |
| Cloud hosting của Carrier A | Lưu dữ liệu cần cho hệ thống vận hành | Tập dữ liệu theo storage role | Quyền truy cập, địa điểm, backup và xử lý khi kết thúc. |

Một yêu cầu mới có thể hợp lệ cho đối tác chính nhưng **không được phép** tự động chuyển tiếp cho mọi vendor khác. Việc thay subprocessor, địa điểm hoặc thêm khả năng truy xuất nội dung phải kích hoạt đánh giá lại trong phạm vi chính sách và nghĩa vụ áp dụng.

**Không có một số tầng subprocessor cố định bảo đảm an toàn.** Vấn đề chính là **biết ai có thể chạm đến dữ liệu, trong điều kiện nào, và làm sao thực thi các giới hạn xuyên chuỗi**.

### Rà soát chuyển dữ liệu qua địa điểm khác

Địa điểm lưu trữ và khả năng truy cập từ nước/vùng khác có thể tạo yêu cầu pháp lý hoặc hợp đồng. Cần ghi nguồn, người nhận, nơi xử lý/lưu trữ, kênh và mục đích; chuyển cho bộ phận có thẩm quyền đánh giá **theo khuôn khổ áp dụng thực tế**. Không giả định một quy tắc chung rằng mọi hoạt động xuyên biên giới đều bị cấm hoặc đều được phép.

## 16. Bảo mật đường truyền là cần nhưng chưa đủ

Third-party scope kết hợp **data minimization** với các lớp kiểm soát truy cập và bảo vệ truyền nhận.

| Lớp bảo vệ | Ví dụ | Điều không thể thay thế |
| --- | --- | --- |
| **Authentication** | mTLS, signed requests, service identity hoặc cơ chế được duyệt | Xác minh đối tác không có nghĩa được xem mọi hồ sơ. |
| **Authorization** | Field/row/action/purpose/tenant scoping | Quyền quá rộng vẫn có thể hợp lệ về mặt kỹ thuật nhưng sai mục đích. |
| **Transport security** | Kênh mã hóa, cấu hình TLS phù hợp | Payload có thể vẫn chứa dữ liệu thừa. |
| **Encryption at rest** | Bảo vệ kho nhận, quản lý khóa | Bên nhận vẫn có thể đọc đầy đủ khi được giải mã. |
| **Tokenization** | Scoped contact token hoặc relay reference | Token ổn định vẫn có thể liên kết người dùng. |
| **Masking/redaction** | Chỉ trả phần cần hiển thị | Bản gốc có thể còn ở hệ thống khác. |
| **DLP/egress review** | Chặn export ngoài schema hoặc category đã duyệt | Không thay necessity và authorization theo resource. |
| **Audit/monitoring** | Log actor, purpose, policyRef và outcome | Không nên ghi raw payload chỉ để theo dõi. |
| **Agreement/contract controls** | Mục đích, quyền phụ, xử lý hết hạn và trách nhiệm | Không tự thực thi allowlist hay revoke trên API. |

**Không dùng API key như thẻ bài truy cập vĩnh viễn.** Cần quản lý chủ sở hữu, phạm vi quyền, vòng đời secret, thay đổi người nhận và thu hồi. Một token truy cập API không giống **token hóa dữ liệu**, và sở hữu access token không tự cấp quyền truy cập một deliveryRef cụ thể.

## 17. Quyền truy cập có thời hạn và thu hồi chia sẻ

Scope phải thay đổi theo vòng đời nghiệp vụ: đơn được phân công, đơn hoàn tất, đối tác được thay, hợp đồng kết thúc hoặc mục đích không còn.

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: Purpose, recipient, fields, terms được duyệt
    PROPOSED --> REJECTED: Không đủ cơ sở / vượt phạm vi
    APPROVED --> ACTIVE: Technical enforcement verified
    ACTIVE --> REVIEW_REQUIRED: Field, purpose, subprocessor thay đổi
    REVIEW_REQUIRED --> ACTIVE: Được duyệt và deploy lại
    ACTIVE --> REVOKED: Assignment/hợp đồng kết thúc hoặc sự cố
    ACTIVE --> EXPIRED: Hết access window
    REVOKED --> DISPOSITION_PENDING: Đối soát bản đã nhận
    EXPIRED --> DISPOSITION_PENDING: Đối soát bản đã nhận
    DISPOSITION_PENDING --> RETAINED_UNDER_VALID_HOLD: Có nghĩa vụ/hold áp dụng
    RETAINED_UNDER_VALID_HOLD --> DISPOSITION_PENDING: Review khi điều kiện kết thúc
    DISPOSITION_PENDING --> CLOSED: Xử lý/ngoại lệ và bằng chứng hoàn tất
    REJECTED --> [*]
    CLOSED --> [*]
~~~

**Thu hồi quyền đọc API không tương đương xóa dữ liệu đã chia sẻ**. Đối tác có thể đã lưu bản đã nhận và phải xử lý theo thỏa thuận, nghĩa vụ và chính sách tương ứng. Cần theo dõi cả hai:

1. **Access revocation:** vô hiệu hóa grant, key, token, portal role, webhook, endpoint và job export theo phạm vi.
2. **Data disposition:** trả, xóa, biến đổi, hạn chế truy cập hoặc tiếp tục giữ phần có nghĩa vụ hợp lệ; ghi trạng thái và bằng chứng của từng bản sao.

Nếu đối tác chuyển nhiệm vụ cho bên khác, phải bảo đảm quyền của đối tác cũ không cho phép truy cập thông tin mới. Với event hoặc queue đã phát, cần xác định có yêu cầu xử lý riêng với các bản tin chưa được tiêu thụ.

## 18. Retention, deletion và backup của bên thứ ba

**Sensitivity label không tự ấn định thời hạn giữ dữ liệu.** Đối tác có thể giữ một số hồ sơ theo nghĩa vụ đã xác minh, trong khi dữ liệu tạm phục vụ một nhiệm vụ nên được xử lý khi mục đích kết thúc. Chính sách cần tách:

| Bản dữ liệu | Mục đích có thể có | Vòng đời cần đánh giá |
| --- | --- | --- |
| **Bản tại SoR** | Vận hành giao dịch | Theo mục đích nguồn và retention class. |
| **Payload đã gửi** | Hoàn tất tác vụ đối tác | Thời điểm còn cần, bản sao và người nhận. |
| **Đối tác lưu trong hệ thống chính** | Phục vụ nhiệm vụ hoặc nghĩa vụ riêng | Retention trigger, quyền và cách trả/xóa. |
| **Webhook retry/DLQ** | Thử gửi lại khi lỗi | TTL, replay scope, không phát lại sau thu hồi nếu không hợp lệ. |
| **Cache, search index, staging** | Tối ưu truy cập hoặc xử lý tạm | Invalidation, cleanup, tránh lưu plaintext không cần. |
| **Audit của hai bên** | Chứng minh thao tác, điều tra sự cố | Metadata cần thiết; không lưu request body/raw file mặc định. |
| **Backup/immutable snapshot** | Phục hồi dữ liệu trong môi trường đối tác | Lịch hết hạn, quyền restore, hạn chế xóa chọn lọc và ngoại lệ. |
| **Test/sandbox** | Kiểm thử tích hợp | Ưu tiên synthetic; không tự copy production. |

### Bằng chứng xử lý sau khi hết mục đích

Có thể yêu cầu đối tác trả trạng thái theo từng phạm vi: source copy disposed, downstream processor notified, cache/index handled, backup lifecycle pending, exceptions under valid hold, verification date và decisionRef. Không nhất thiết chuyển **toàn bộ payload gốc** trở lại chỉ để chứng minh xóa.

Nếu backup không hỗ trợ xóa từng hồ sơ, phải ghi rõ **giới hạn kỹ thuật, cơ chế hạn chế truy cập, lịch luân chuyển và cách tránh hồi sinh dữ liệu sau restore**. Không tuyên bố “đã xóa ở mọi nơi” khi mới xác nhận một bản chính đã xóa.

## 19. Khi có sự cố, chia sẻ nhầm hoặc cần thu hồi khẩn

Một đối tác có thể nhận dữ liệu ngoài scope do lỗi adapter, cấu hình, quyền hoặc thao tác thủ công. Phản ứng phải bám theo bằng chứng, không tự giả định toàn bộ dữ liệu đã bị lộ công khai.

### Quy trình xử lý gợi ý

1. **Khoanh vùng:** xác định recipient, kênh, thời điểm, request/job, field, số bản ghi và classification liên quan.
2. **Ngăn luồng tiếp diễn:** dừng export/job, revoke grant hoặc key bị ảnh hưởng, giới hạn endpoint nếu cần.
3. **Bảo toàn bằng chứng tối thiểu:** log tham chiếu, policy version, trace đã được che; không phát tán lại payload sự cố.
4. **Đánh giá tác động:** ai đã truy cập, đã lưu/chuyển tiếp, có bản sao hoặc file tải xuống không?
5. **Liên hệ người nhận qua kênh được duyệt:** yêu cầu cách ly, hạn chế sử dụng, xác nhận phạm vi và xử lý phù hợp.
6. **Kích hoạt trách nhiệm chuyên môn:** bảo mật, pháp lý, privacy, owner và các nghĩa vụ báo cáo nếu áp dụng.
7. **Khắc phục:** sửa row/field filter, authz, webhook, logging, hợp đồng và bản sao đã tạo.
8. **Kiểm chứng:** test regression, reconciliation, đánh giá thay đổi và đóng sự cố khi có đủ bằng chứng.

Không gửi lại bản danh sách đầy đủ để nhờ đối tác “kiểm tra xem có nhận nhầm không” nếu có thể dùng file manifest, fingerprint hoặc tham chiếu an toàn hơn. Không dùng việc partner trả lời “đã xóa” như bằng chứng kỹ thuật tuyệt đối nếu chưa đánh giá mức đủ của xác nhận.

## 20. Đối soát hiệu lực thực tế: policy không chỉ nằm trong tài liệu

Mô tả phạm vi trong hợp đồng phải được kiểm tra với **cấu hình production** và đường nhận dữ liệu thực.

| Điều cần kiểm chứng | Cách kiểm tra phù hợp |
| --- | --- |
| **Identity binding** | Mỗi partner credential gắn đúng recipient/tenant và owner. |
| **Row scope** | Không truy xuất được đơn ngoài assignment, kể cả endpoint chi tiết và export. |
| **Field scope** | Payload thực không chứa trường ngoài allowlist, kể cả trường mới trong schema nguồn. |
| **Purpose scope** | Không dùng delivery token để truy vấn marketing/customer history. |
| **Time scope** | Quyền hết hiệu lực khi nhiệm vụ/contract kết thúc, kể cả credential cũ. |
| **Onward recipients** | Có danh mục subprocessors, đường truyền và thay đổi được rà soát. |
| **Observability** | Log/trace/SDK không nhận lại dữ liệu đã lọc khỏi payload. |
| **Disposition** | Có trạng thái source, cache, index, backup và các đích đã xác nhận. |
| **Version alignment** | Gateway, API, SDK và adapter chạy policy/contract version đã duyệt. |

Một số cách thu thập evidence kỹ thuật gồm test tự động bằng đối tác giả/synthetic data, kiểm tra request payload được che, contract testing, kiểm tra quyền bằng identity thử nghiệm, mô phỏng revoke và đối chiếu báo cáo chia sẻ theo policyRef. Các bước cần được thực hiện trong phạm vi được ủy quyền, không quét môi trường đối tác ngoài thỏa thuận.

## 21. Bộ kiểm thử third-party scope

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Carrier A gọi danh sách đơn đang giao cho Carrier B | Không nhận bản ghi nào ngoài phạm vi được giao. |
| Carrier A đoán deliveryRef của khách khác | Endpoint chi tiết từ chối theo row/resource authorization. |
| Request thêm field paymentDetails | Không được nhận hoặc truyền, contract từ chối trường ngoài allowlist. |
| SoR thêm trường identityDocument mới | Adapter không tự xuất trường do dùng whitelist. |
| Partner đổi purposeRef từ DELIVERY sang MARKETING | Không được cấp quyền bằng tham số do client tự khai. |
| Gọi API sau khi assignment kết thúc | Quyền đọc/update mới bị thu hồi đúng thời điểm theo policy. |
| Token/contact relay dùng sai tenant | Từ chối, không tiết lộ khả năng tồn tại của token ngoài phạm vi. |
| Partner tải file bulk khi chỉ được dùng API | Từ chối export hoặc chuyển workflow phê duyệt riêng. |
| Upload lỗi/queue retry sau revoke | Không phát tiếp payload nhạy cảm ngoài quyền hiện hành. |
| Debug mode bật cho adapter | Log không chứa raw request/response hoặc PII. |
| SDK analytics tự capture form | Dữ liệu được gửi thực tế không có field nhạy cảm ngoài mục đích. |
| Đối tác AI thay nhà cung cấp phụ | Kích hoạt reassessment trước luồng dữ liệu mới. |
| Bên nhận không hỗ trợ label version mới | Không tự hạ classification hoặc bỏ handling policy. |
| Chuyển dữ liệu đến region mới | Rà soát transfer/location và obligations trước triển khai. |
| CSV được gửi nhầm recipient | Có khả năng chặn phần tiếp theo, xác định phạm vi và xử lý sự cố. |
| Source record bị sửa hoặc xóa hợp lệ | Có quyết định cập nhật/xóa bản sao phù hợp với nghĩa vụ tại bên nhận. |
| Backup được restore sau khi grant bị revoke | Không tái kích hoạt quyền hoặc tự đưa dữ liệu đã xử lý ra phục vụ. |
| Portal hiển thị masked phone | Frontend/SDK không nhận plaintext ngoài quyền; reveal cần check riêng. |
| Dữ liệu sandbox | Dùng synthetic hoặc mẫu được duyệt, không sao chép production mặc định. |
| Aggregated KPI chia sẻ ra ngoài | Nhóm nhỏ, truy vấn chồng lấn và khả năng nhận diện được rà soát. |

### Chỉ số theo dõi

- **Third-party inventory coverage:** tỷ lệ partner/SDK/export có owner, purpose, data categories và policyRef.
- **Excess field exposure:** số field nhạy cảm ngoài allowlist còn được gửi.
- **Recipient-scope violations:** số request bị chặn do cross-partner/cross-tenant/cross-purpose.
- **Raw vs minimized transfer:** lượng trường/bản ghi raw được chuyển trước/sau áp dụng projection.
- **Bulk export activity:** số file, người nhận, thời hạn và trường hợp yêu cầu ngoài phạm vi.
- **Expired grants:** số access key/portal account/callback vẫn active sau thời điểm hết quyền.
- **Onward-processing visibility:** tỷ lệ subprocessors và địa điểm có hồ sơ đánh giá.
- **Copy lineage:** tỷ lệ dữ liệu đã gửi có thể tìm tới người nhận và bản sao liên quan.
- **Deletion/revocation outcomes:** số phạm vi đã xử lý, chưa xác minh hoặc vướng ngoại lệ/hold.
- **SDK capture drift:** số SDK thêm thuộc tính/endpoint mới chưa được review.
- **Policy-version mismatch:** số adapter hoặc consumer còn dùng hợp đồng/quy tắc cũ.

Không đo thành công chỉ bằng **số hợp đồng đã ký** hoặc **số API có TLS**. Phải cho thấy **trường, bản ghi, người nhận và thời gian tiếp xúc dữ liệu thực sự đã giảm**.

## 22. Bài tập tình huống: giới hạn dữ liệu cho đối tác giao hàng và phân tích

Một nền tảng bán hàng tích hợp:

~~~text
order-service:
  orderRef, customerRef, receiverName, receiverPhone,
  deliveryAddress, regionCode, orderValue, paymentDetails,
  orderItems, createdAt, deliveryStatus

support-service:
  ticketRef, orderRef, customerMessage, attachmentRefs

carrier-partner-A:
  REST API hiện nhận full order object
  cần tạo nhãn vận chuyển, cập nhật trạng thái
  có nhà thầu phụ gửi tin nhắn cho tài xế

analytics-vendor-B:
  yêu cầu nightly CSV order + support ticket
  mục tiêu được nêu: thống kê tỷ lệ giao hàng đúng hạn

website:
  có session-replay SDK và error tracker bên thứ ba

current-observations:
  partner A có API key không thời hạn
  partner B có CSV gồm email, phone, customerMessage
  staging bucket không có cleanup rõ
  partner A muốn thêm subprocessor xử lý tuyến mới
  sandbox nhận bản production để thử tích hợp
~~~

Đội tích hợp cho rằng “đối tác đều đã ký NDA và dữ liệu truyền qua HTTPS nên có thể tiếp tục gửi nguyên bản”. Data owner yêu cầu giảm phạm vi và thiết lập bằng chứng trước khi mở rộng.

### Nhiệm vụ

1. Lập **recipient–purpose–data matrix** cho carrier A, analytics B, session replay và error tracker.
2. Chọn **field allowlist và row rule** cho API carrier A, phân biệt ước tính phí, giao thật và đối soát.
3. Đề xuất cách **thay dữ liệu liên hệ bằng relay/token** khi nghiệp vụ cho phép.
4. Thiết kế **aggregate output** cho B và nêu rủi ro nhóm nhỏ.
5. Xác định thay đổi cần đánh giá khi carrier A thêm **subprocessor** hoặc khu vực xử lý.
6. Thiết kế **revocation/retention/deletion plan** cho API key, CSV cũ, staging, log, SDK, backup và sandbox.
7. Đề xuất **test và metric** để chứng minh không còn đường bypass ngoài scope.

### Hướng giải tham khảo

**Câu 1 – Phân loại recipient.** Carrier A cần dữ liệu giao theo assignment; analytics B cần KPI tổng hợp; session replay chỉ cần dữ liệu trải nghiệm được phép và nên tránh form nhạy cảm; error tracker chỉ cần event lỗi và metadata kỹ thuật. Mỗi bên phải có purpose, owner, field scope, retention và danh sách người nhận tiếp theo.

**Câu 2 – API.** Khi ước tính phí có thể dùng regionCode, khối lượng/loại kiện nếu cần; khi giao thật có thể cần receiverName, địa chỉ giao và kênh liên lạc. Không gửi paymentDetails, purchase history, supportMessage hay attachment mặc định. Row policy buộc đơn thuộc carrier A và tenant đã xác thực, action chỉ trong giai đoạn được phân công.

**Câu 3 – Relay.** Dùng contact relay khi có thể để tài xế hoặc hệ thống nhắn tin thực hiện liên lạc mà không phải lưu receiverPhone lâu dài. Gateway phải xác thực action, purpose và trạng thái đơn; token không thay quyền.

**Câu 4 – Aggregate.** Vendor B có thể nhận tuần/khu vực/loại đơn cùng số lượng giao đúng hạn và tổng số đơn thuộc định nghĩa KPI. Cần xác định mẫu số, thời điểm tính, tránh nhóm nhỏ, bộ lọc hiếm và so sánh nhiều báo cáo có thể suy ra một người. Không gửi CSV raw chỉ để chạy GROUP BY ở bên nhận.

**Câu 5 – Subprocessor.** Khi thêm bên tối ưu tuyến, cần biết vai trò, mục đích, trường, địa điểm, quyền truy cập, retention, onward sharing và điều kiện hợp đồng. Không tự cấp toàn bộ order object vì carrier A đã có quyền giao hàng.

**Câu 6 – Lifecycle.** Giảm hoặc xóa CSV cũ theo retention/quyết định đã duyệt; rà staging bucket, log, SDK, backup và sandbox. Thiết lập expiry/rotation của API key, revoke khi kết thúc assignment, kiểm chứng bản sao đối tác và lập ngoại lệ khi backup chưa thể xóa chọn lọc.

**Câu 7 – Test.** Dùng identity đối tác giả để kiểm tra cross-tenant/cross-partner, unknown fields, token cross-purpose, direct object access, delayed webhook/retry sau revoke, export bulk bị chặn, script SDK không ghi input và restore không phục hồi quyền cũ. Đo số trường raw/bản ghi chia sẻ, số recipient có quyền và số bản sao còn lại.

## 23. Sai lầm cần tránh

| Sai lầm | Vì sao không đủ | Cách cải thiện |
| --- | --- | --- |
| Đã ký NDA nên gửi mọi dữ liệu | Hợp đồng không chứng minh mọi field cần thiết | Purpose/recipient/field/row matrix và enforcement. |
| Có HTTPS nên dữ liệu đã tối thiểu | Kênh an toàn vẫn có thể truyền payload thừa | Lọc theo allowlist trước khi gửi. |
| Dùng partnerId do client gửi để lọc | Có thể giả mạo recipient hoặc tenant | Bind identity từ xác thực tin cậy. |
| Lọc ở giao diện portal là đủ | API hoặc export vẫn trả raw | Enforce tại server/egress. |
| Đối tác cần một đơn thì cho phép GET mọi đơn | Row scope bị mở quá rộng | Authorization từng resource và assignment. |
| SDK không được gọi là “data sharing” | Script có thể truyền nội dung và định danh ra ngoài | Inventory SDK, kiểm thử capture và recipient/purpose. |
| Chỉ cấp token là không còn dữ liệu cá nhân | Token có thể liên kết và giải qua gateway | Token scope, quyền, retention và đánh giá bản dẫn xuất. |
| Thêm field optional không cần review | Bên nhận vẫn có thể lưu hoặc dùng nó | Review necessity và policy/API version. |
| Cho analytics nhận raw để dễ tính KPI | Tạo bản sao và quyền truy cập không cần | Aggregate gần nguồn, chỉ chia sẻ kết quả phù hợp. |
| Chỉ giới hạn API chính | Webhook, CSV, portal và debug có thể bypass | Kiểm soát mọi kênh egress. |
| Có thỏa thuận với vendor chính là đủ | Subprocessor tiếp tục mở rộng chuỗi | Theo dõi và kiểm soát onward sharing. |
| Revoke key nghĩa là đã xóa dữ liệu | Dữ liệu đã tải vẫn còn trong hệ thống đối tác | Phân biệt access revocation và data disposition. |
| Xóa object chính là xóa mọi bản sao | Cache, index, backup và sandbox có thể còn | Data map, lineage, reconciliation và ngoại lệ. |
| Log nguyên payload để chứng minh đã chia sẻ | Tạo bản sao nhạy cảm mới | Audit tham chiếu, field set và kết quả. |
| Chỉ dựa trên label để chọn retention | Nhãn nói về mức bảo vệ, không tự quyết định thời gian | Dựa purpose, record class, nghĩa vụ và trigger. |
| Dữ liệu đã mask/aggregate luôn PUBLIC | Có thể vẫn liên kết hoặc suy luận người | Đánh giá riêng theo nội dung và người nhận. |

## 24. Checklist tự đánh giá

- Tôi có nêu rõ third-party scope theo **recipient, purpose, resource, field, row, action, granularity và time**?
- Có kiểm kê **API, webhook, batch export, portal, SDK, log, AI/OCR và test sandbox** như các đường chia sẻ?
- Từng bên nhận có **owner, mục đích, hợp đồng/approval reference, data categories, retention và danh sách subprocessor**?
- Tôi đã làm **necessity test từng field** trước khi cung cấp full customer/order entity?
- API có **row-level authorization** theo assignment/tenant và field allowlist tại server?
- Quyền truy cập không dựa vào partnerId, purposeRef hoặc scope do client tự khai?
- Khi đối tác chỉ cần kết quả/tác vụ, đã xem **aggregate, status-only API, relay và token** thay cho raw data?
- Có tách quyền **đọc bản ghi, cập nhật trạng thái, đọc chi tiết, tải file và export bulk**?
- Event/webhook có payload tối thiểu, có kiểm tra **retry/DLQ/replay sau khi grant hết hiệu lực**?
- SDK và session replay không **tự thu thập form input, PII hoặc bí mật** ngoài mục đích?
- Có đánh giá purpose, người nhận, lưu trữ và bản sao với **AI/OCR/analytics providers**?
- Onward sharing và **subprocessor** được rà soát khi thay đối tác phụ hoặc địa điểm?
- Mã hóa, TLS, NDA và tokenization có được hiểu là **lớp bảo vệ, không thay thế data minimization**?
- Thời hạn chia sẻ có gắn với **assignment, hợp đồng, mục đích và quyết định đã phê duyệt**?
- Khi revoke, có phân biệt **chấm dứt quyền API** với **xử lý dữ liệu đã nhận**?
- Có data map cho **log, cache, index, staging, CSV, backup, test và người nhận tiếp theo**?
- Retention và xóa có dựa vào **mục đích, loại hồ sơ, nghĩa vụ và sự kiện bắt đầu tính hạn**?
- Có khả năng ghi trạng thái **PARTIAL/UNKNOWN** khi chưa xác minh được bản sao của đối tác?
- Test có bao phủ **cross-tenant, field over-sharing, direct object access, bulk export, policy drift, restore và SDK capture**?
- Metric có chứng minh **số trường/bản ghi/người nhận có dữ liệu nhạy cảm đã giảm** chứ không chỉ số policy được viết?

**Kết quả học tập mong đợi:** người học có thể thiết kế third-party data sharing scope phù hợp từng mục đích và người nhận, lập ma trận trường/bản ghi/hành động/thời gian, triển khai allowlist và row-level authorization tại điểm egress, ưu tiên API tác vụ, tokenization hoặc aggregate khi đủ mục đích, kiểm soát chuỗi subprocessor và SDK, đồng thời quản trị version, thu hồi quyền, retention, xóa và kiểm chứng bản sao ở log, cache, backup, file xuất và môi trường kiểm thử.
