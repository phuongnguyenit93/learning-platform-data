# System of record trong kiểm kê dữ liệu

**System of record (SoR)** là hệ thống được tổ chức xác định là **nguồn ghi nhận có thẩm quyền** cho một tập thông tin nghiệp vụ trong phạm vi đã định. Hệ thống này chịu trách nhiệm quản lý các thay đổi hợp lệ và cung cấp hoặc xác nhận trạng thái được xem là chính thức khi các hệ thống khác cần đối chiếu.

Ví dụ: hệ thống quản lý đơn hàng có thể là SoR của mã đơn, các dòng hàng và trạng thái đơn; hệ thống quản lý danh tính là SoR của trạng thái tài khoản; hệ thống vận chuyển có thể là SoR của lần quét giao nhận mới nhất. Dashboard, bộ nhớ đệm hoặc kho dữ liệu phân tích có thể hiển thị các giá trị đó nhưng không vì thế trở thành nơi có thẩm quyền sửa chúng.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, xác định SoR là một bước quan trọng của **inventory dữ liệu**: biết dữ liệu xuất phát từ đâu, ai chịu trách nhiệm, bản nào được cập nhật chính thức và bản nào chỉ là bản sao. Từ bản đồ này, tổ chức có thể gắn nhãn nhạy cảm, giới hạn thu thập và chia sẻ, áp dụng masking, xác định retention, xóa dữ liệu và bảo vệ log, backup, dữ liệu kiểm thử trên toàn bộ vòng đời.

## 1. Vì sao cần xác định System of record?

Một hệ thống hiện đại thường phân phối thông tin qua API, message broker, data warehouse, search index, cache và công cụ báo cáo. Nếu không biết hệ thống nào có thẩm quyền, có thể xảy ra các vấn đề:

- Hai nơi cùng sửa địa chỉ khách hàng và tạo ra giá trị mâu thuẫn.
- Nhóm vận hành không biết yêu cầu chỉnh sửa dữ liệu phải gửi đến đâu.
- Hệ thống phân tích sử dụng dữ liệu cũ và báo cáo sai trạng thái.
- Bản sao dữ liệu cá nhân được giữ ở nhiều hệ thống dù mục đích sử dụng đã hết.
- Yêu cầu xóa được thực hiện ở ứng dụng chính nhưng còn dữ liệu trong index, bản xuất, log hoặc môi trường thử nghiệm.
- Dữ liệu gốc đã được phân loại là nhạy cảm nhưng bản sao lại được cấp quyền đọc rộng hơn.

SoR giúp trả lời các câu hỏi nền tảng:

1. **Đâu là bản ghi được thừa nhận?** Khi hai bản khác nhau, nguồn nào quyết định giá trị chính thức?
2. **Ai có quyền thay đổi?** Hệ thống hoặc quy trình nào được tạo, cập nhật, sửa sai và kết thúc vòng đời bản ghi?
3. **Ai chịu trách nhiệm?** Data owner nào quyết định ý nghĩa, chất lượng, phân loại và chính sách?
4. **Dữ liệu đi về đâu?** Những hệ thống nào sao chép, biến đổi, lập chỉ mục, ghi log hoặc lưu trữ dữ liệu?
5. **Khi dữ liệu thay đổi hoặc cần xóa, hệ thống nào phải được cập nhật?**

Định danh SoR không tự động giải quyết những vấn đề trên. Nó tạo ra **ranh giới trách nhiệm** để thiết kế quy trình, API, quyền truy cập và kiểm soát vòng đời.

## 2. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Khác biệt cần ghi nhớ |
| --- | --- | --- |
| **System of record (SoR)** | Hệ thống có thẩm quyền ghi nhận và quản lý thông tin trong phạm vi cụ thể. | Trả lời hệ thống nào có quyền quyết định trạng thái nghiệp vụ. |
| **Source of truth** | Nguồn được tin dùng để trả lời một câu hỏi hoặc đối chiếu một giá trị. | Trong nhiều trường hợp trùng với SoR; có thể là một phép tính/view được quản trị từ nhiều SoR. Cần định nghĩa ngữ cảnh thay vì dùng hai thuật ngữ tùy tiện. |
| **Master data management (MDM)** | Phương pháp/quy trình đồng bộ và quản trị dữ liệu chủ như khách hàng, sản phẩm, tổ chức. | Một hub MDM có thể giữ bản chuẩn hóa hoặc danh tính hợp nhất; không mặc định là SoR cho mọi thuộc tính nguồn. |
| **Operational data store (ODS)** | Kho tập hợp dữ liệu phục vụ truy vấn vận hành, thường lấy từ nhiều nguồn. | Có thể là bản dữ liệu dẫn xuất và không có quyền sửa giá trị chính thức. |
| **Data warehouse/lake** | Kho phục vụ phân tích hoặc lưu dữ liệu ở quy mô lớn. | Thường chứa snapshot, lịch sử hoặc dữ liệu biến đổi; độ mới và mục đích khác SoR nghiệp vụ. |
| **Cache/read replica/search index** | Bản sao để tăng tốc truy cập hoặc tìm kiếm. | Được tái tạo hoặc đồng bộ từ nguồn; thường không là nơi ghi nghiệp vụ có thẩm quyền. |
| **Data inventory/catalog** | Danh mục tài sản, chủ sở hữu, vị trí, mục đích, mức nhạy cảm và luồng dữ liệu. | Catalog **mô tả** SoR và các bản sao, không nhất thiết chứa dữ liệu nghiệp vụ gốc. |

Một tổ chức có thể gọi một nguồn là “single source of truth”, nhưng điều đó chỉ hữu ích khi có **phạm vi và quy tắc giải quyết xung đột cụ thể**. “Hệ thống CRM là SoR của khách hàng” có thể quá rộng: CRM quản lý người liên hệ và kênh tiếp thị, hệ thống định danh quản lý trạng thái đăng nhập, còn hệ thống thanh toán quản lý thông tin hóa đơn.

## 3. SoR phải có phạm vi rõ ràng

SoR không nhất thiết là một cơ sở dữ liệu duy nhất cho toàn doanh nghiệp. Thẩm quyền thường được xác định theo **thực thể, thuộc tính, nghiệp vụ và thời điểm**.

Ví dụ một nền tảng bán hàng:

| Thông tin | SoR minh họa | Hệ thống tiêu thụ/bản sao | Ai được thay đổi chính thức? |
| --- | --- | --- | --- |
| Trạng thái kích hoạt tài khoản | Identity service | Web app, admin UI, cache | Luồng quản lý tài khoản trong identity service |
| Email nhận thông báo đơn hàng | Customer preference service | Order service, notification worker | Khách hàng hoặc quy trình cập nhật được ủy quyền |
| Dòng hàng, giá tại thời điểm đặt | Order service | Reporting warehouse, hỗ trợ khách hàng | Quy trình tạo/điều chỉnh đơn có kiểm soát |
| Trạng thái thanh toán được xác nhận | Payment service | Order service, dashboard | Payment service qua quy trình đối soát hợp lệ |
| Lần quét giao nhận của kiện hàng | Logistics service | Order view, tracking page | Hệ thống vận chuyển được ủy quyền |
| Nội dung ticket hỗ trợ | Support service | Search index, hệ thống phân tích | Quy trình xử lý ticket được cấp quyền |

Ví dụ trên minh họa **mô hình phân quyền**, không khẳng định một hệ thống cụ thể luôn là SoR trong mọi doanh nghiệp. Một tổ chức có thể thiết kế khác, miễn là ranh giới thẩm quyền được ghi rõ.

### Những đặc điểm của một SoR được quản trị tốt

- Có **định nghĩa dữ liệu và quy tắc nghiệp vụ** rõ ràng, ví dụ trạng thái nào hợp lệ và ai được chuyển trạng thái.
- Có **quyền ghi được kiểm soát**; hệ thống tiêu thụ không được tùy tiện sửa dữ liệu gốc.
- Có **định danh ổn định và cơ chế đối soát**, ví dụ orderId và phiên bản thay đổi.
- Có **chủ sở hữu dữ liệu**, người vận hành hệ thống và quy trình xử lý sai lệch.
- Có **quy tắc công bố thay đổi**, hợp đồng API hoặc event cho các bản sao.
- Có **chính sách phân loại, truy cập, retention và xóa** gắn với dữ liệu trong phạm vi của nó.

SoR có thể do một service, một database hoặc một quy trình nhiều thành phần thực hiện. Điều quan trọng là **nơi đặt thẩm quyền nghiệp vụ và cách quản lý thay đổi**, không phải tên công nghệ lưu trữ.

## 4. Quan hệ giữa SoR và bản đồ luồng dữ liệu

Một bản ghi có thể được nhập vào SoR, xử lý qua nhiều service và nhân bản sang nhiều nơi. Việc chỉ ghi tên database chính trong inventory là chưa đủ.

~~~mermaid
flowchart TD
    U["Người dùng / nghiệp vụ"] --> API["API kiểm tra quyền và validation"]
    API --> SOR["Order service + SoR đơn hàng"]
    SOR --> EV["Event thay đổi đơn hàng"]
    EV --> VIEW["Read model / cache trạng thái"]
    EV --> SEARCH["Search index"]
    EV --> DW["Kho phân tích"]
    SOR --> BACKUP["Backup phục hồi"]
    SOR --> LOG["Log / audit event"]
    VIEW --> WEB["Giao diện trạng thái"]
    SEARCH --> CS["Nhân viên hỗ trợ"]
    DW --> REPORT["Báo cáo tổng hợp"]
~~~

Trong sơ đồ, SoR quản lý thông tin chính thức của đơn hàng. Các nhánh VIEW, SEARCH và DW có thể tối ưu cho những mục đích khác nhau. **Không có nghĩa** mọi bản sao cần tất cả các trường từ SoR.

Một inventory đủ hữu ích cần mô tả:

1. **Nguồn phát sinh và SoR có thẩm quyền:** dữ liệu được tạo ở đâu, ai duyệt thay đổi.
2. **Đích tiêu thụ và mục đích:** người hoặc dịch vụ nào cần dữ liệu, để làm gì.
3. **Kiểu đồng bộ:** API trực tiếp, event, CDC, batch, export thủ công hay snapshot.
4. **Trường được chuyển:** đúng cột và mức chi tiết; có mã hóa, masking hoặc biến đổi hay không.
5. **Độ trễ và trạng thái nhất quán:** bản sao cập nhật tức thời hay có thể chậm.
6. **Quyền truy cập và retention của đích:** hệ thống nào có thể đọc, sửa, xuất và xóa.
7. **Dòng thay đổi/xóa:** SoR phát thông tin nào để các nơi sao chép cập nhật đúng.

### Không nhầm “có dữ liệu mới nhất” với “có thẩm quyền”

Một cache vừa cập nhật có thể chứa trạng thái mới hơn một báo cáo batch, nhưng vẫn chỉ là bản sao. Một hệ thống thu thập sự kiện theo thời gian thực cũng có thể chứa tín hiệu thô mà SoR chưa xác minh. Khi dữ liệu mâu thuẫn, cần dựa trên **quy tắc thẩm quyền và đối soát** đã thiết kế, không mặc định chọn bản có timestamp mới nhất.

## 5. Cách lập inventory cho System of record

Nên kiểm kê hai cấp: **tài sản dữ liệu** và **thuộc tính/luồng dữ liệu quan trọng**. Một bảng inventory có thể có các trường:

| Nhóm metadata | Nội dung cần ghi | Ví dụ |
| --- | --- | --- |
| Định danh tài sản | assetId, thực thể, mô tả | orders_core, “Đơn hàng đã được xác nhận” |
| Vai trò của tài sản | SoR, bản sao đọc, dữ liệu dẫn xuất, archive | SoR |
| Phạm vi thẩm quyền | Thực thể và thuộc tính thuộc trách nhiệm hệ thống | orderId, items, orderStatus |
| Owner và steward | Bộ phận chịu trách nhiệm nghiệp vụ, người duy trì metadata | Order Operations / Data Steward |
| Hệ thống và môi trường | Service, kho lưu trữ, production/test | order-service, database production |
| Phân loại | Nhãn mức tài sản và mức trường khi cần | CONFIDENTIAL cho dữ liệu đơn gắn với cá nhân |
| Mục đích, căn cứ xử lý | Dùng để làm gì, căn cứ và nghĩa vụ nào áp dụng | Xử lý đơn, giao hàng, hỗ trợ |
| Người tiêu thụ | API, service, đối tác, báo cáo | support-service, reporting |
| Luồng và phương thức chia sẻ | API/event/CDC, trường, điều kiện nhận | order-status event |
| Retention và xóa | Chính sách, thời điểm, bản sao liên quan | ORDER_RETENTION_POLICY |
| Kiểm soát | Phân quyền, mã hóa phù hợp, che dữ liệu, audit | Quyền chỉ đọc theo vai trò |
| Chất lượng và đối soát | ID, version, độ trễ, cảnh báo sai lệch | orderId, version tăng dần |

Metadata nên được lưu dưới dạng có thể cập nhật và kiểm tra được, ví dụ trong data catalog hoặc registry của tổ chức. Không nên đưa dữ liệu cá nhân hoặc khóa bí mật thực vào bản ghi catalog chỉ để mô tả tài sản.

### Ví dụ bản ghi catalog dạng YAML

Đây là mô hình metadata minh họa, không phải cú pháp được mọi công cụ catalog hỗ trợ:

~~~yaml
assetId: order_core
logicalEntity: Order
systemOfRecord: true
authorityScope:
  fields:
    - orderId
    - orderStatus
    - items
  operations:
    - create
    - update
    - cancel
dataOwner: order_operations
technicalOwner: order_platform
environment: production
classification: CONFIDENTIAL
fieldPolicies:
  orderId:
    classification: INTERNAL
    note: "Có thể nhạy cảm hơn khi ghép với tài khoản"
  shippingAddress:
    classification: CONFIDENTIAL
    note: "Thẩm quyền cần xác định riêng cho trường địa chỉ"
purposes:
  - order_fulfilment
  - customer_support
consumers:
  - system: order_read_model
    mode: event
    allowedFields: [orderId, orderStatus]
  - system: reporting
    mode: batch
    allowedFields: [orderDate, region, orderCount]
retentionPolicyRef: ORDER_DATA_RETENTION
deletePropagationRef: ORDER_DATA_DELETION_FLOW
reviewTriggers:
  - owner_change
  - new_consumer
  - new_data_field
  - retention_change
~~~

Ví dụ trên cố ý để trường shippingAddress có ghi chú “thẩm quyền cần xác định riêng”. **Không nên suy luận** rằng mọi trường nằm trong database order đều thuộc quyền quản lý chính thức của order service. Một trường có thể là dữ liệu sao chép từ hồ sơ khách hàng hoặc từ hệ thống giao vận. Nếu chưa rõ, inventory phải ghi trạng thái cần làm rõ và chủ sở hữu chịu trách nhiệm giải quyết.

## 6. Xác định SoR khi dữ liệu bị sao chép hoặc mâu thuẫn

Quy trình nhận diện SoR nên dựa trên **thẩm quyền nghiệp vụ**, không dựa đơn thuần vào nơi có nhiều dữ liệu nhất:

1. **Xác định câu hỏi nghiệp vụ:** “Trạng thái thanh toán chính thức của đơn là gì?” khác với “Trang web nên hiển thị trạng thái gì trong vài giây tiếp theo?”.
2. **Liệt kê các nguồn đang giữ giá trị:** database giao dịch, event stream, read model, bảng hỗ trợ, kho phân tích, file xuất.
3. **Truy nguyên nơi được phép thay đổi:** API hoặc quy trình nào tạo ra giá trị mới được chấp nhận; ai có quyền sửa sai?
4. **Đối chiếu quy tắc xung đột:** khi hai hệ thống bất đồng, quy trình nào quyết định bản chuẩn và khắc phục sai lệch?
5. **Ghi nhận phạm vi thẩm quyền và người duyệt:** theo thực thể/thuộc tính; phân biệt trạng thái nghiệp vụ với trạng thái hiển thị.
6. **Xác minh bằng luồng thực tế:** xem thay đổi được phát đi, nhận và áp dụng thế nào, có điểm ghi trái phép hay không.
7. **Duy trì catalog và lịch rà soát:** thay đổi kiến trúc, tích hợp và quy trình nghiệp vụ có thể làm thay đổi SoR.

Nếu nhiều hệ thống được phép sửa cùng một thuộc tính, cần có **quy tắc điều phối, thứ tự ưu tiên hoặc giải quyết xung đột**. Không nên ghi “cả hai cùng là SoR” rồi bỏ ngỏ việc giá trị nào thắng.

### Ví dụ xử lý dữ liệu không đồng nhất

Một ticket hỗ trợ hiển thị “đã giao”, nhưng ứng dụng vận chuyển hiển thị “đang giao”. Cách xử lý không phải lấy trạng thái mới nhất theo thời gian máy của hai service. Trước hết cần biết **hệ thống nào có thẩm quyền xác nhận giao hàng**, ý nghĩa mỗi trạng thái, có sự kiện nào bị trễ và cơ chế phát lại. Sau khi SoR xác nhận, các bản sao cần được cập nhật hoặc đánh dấu chờ đối soát.

## 7. SoR liên hệ thế nào với data classification?

SoR là một đầu mối tốt để xác định **ngữ nghĩa, chủ sở hữu và mức phân loại ban đầu** của dữ liệu. Tuy nhiên, nhãn phải được đánh giá theo **nội dung và bối cảnh nơi sử dụng**, đặc biệt khi bản sao được ghép thêm dữ liệu khác.

| Trường hợp | Ảnh hưởng đối với classification |
| --- | --- |
| Order service lưu địa chỉ giao hàng đầy đủ | Có thể thuộc mức CONFIDENTIAL theo chính sách minh họa. |
| Cache lưu địa chỉ đầy đủ từ SoR | Cần bảo vệ tương ứng, dù chỉ tồn tại trong thời gian ngắn. |
| Search index ghép địa chỉ với email, tên, lịch sử giao hàng | Rủi ro có thể tăng vì dữ liệu dễ truy vấn và liên kết. |
| Dashboard chỉ chứa số đơn theo tháng ở nhóm đủ lớn | Có thể cân nhắc mức thấp hơn sau khi đánh giá khả năng suy luận, quyền công bố và mục đích. |
| Backup của database order | Vẫn chứa dữ liệu gốc; mã hóa backup không làm tự giảm nhãn. |
| Log vô tình ghi access token | Phải xem như tài sản chứa bí mật nhạy cảm và xử lý sự cố theo chính sách. |

Các mức PUBLIC, INTERNAL, CONFIDENTIAL và RESTRICTED chỉ là **mô hình tham khảo**. Tên nhãn, tiêu chí xếp mức và quy tắc thực thi phải theo chính sách cụ thể của tổ chức.

Phân loại có thể ở cấp dữ liệu, trường, tệp, tài sản, event hoặc bản xuất. Nếu một tập dữ liệu kết hợp các trường với mức khác nhau, **quyền truy cập thực tế vào tập đó** cần xét đến trường nhạy cảm nhất mà người dùng có thể đọc.

## 8. SoR liên hệ với data minimization và phạm vi chia sẻ

Biết SoR giúp tránh thu thập lại thông tin không cần thiết. Thay vì yêu cầu người dùng nhập lại email hoặc sao chép toàn bộ hồ sơ giữa các service, một chức năng có thể tra cứu **đúng trường cần thiết** theo quyền hạn và mục đích đã được phê duyệt.

Ví dụ một màn hình theo dõi giao hàng chỉ cần:

~~~json
{
  "orderId": "ORD-1024",
  "deliveryStatus": "IN_TRANSIT",
  "updatedAt": "2026-11-30T08:30:00Z"
}
~~~

Thông tin trên có thể được trả về bởi một read model đồng bộ từ SoR. Màn hình đó thường không cần email, số điện thoại, toàn bộ địa chỉ, giá trị thanh toán hoặc nội dung trao đổi hỗ trợ.

### Các cách hạn chế dữ liệu sao chép

- **Query theo nhu cầu:** chỉ đọc những trường và bản ghi cần cho một tác vụ; truy vấn phải kiểm tra quyền trên tài nguyên.
- **DTO hoặc API chuyên biệt:** response theo vai trò và mục đích; không lộ toàn bộ entity hoặc database schema.
- **Event tối thiểu:** chỉ công bố định danh tham chiếu và thông tin thay đổi cần thiết; subscriber muốn thêm dữ liệu phải có quyền riêng.
- **Giảm độ chi tiết:** dùng số lượng, phân loại, cờ đúng/sai, mã tham chiếu hoặc masking khi vẫn đáp ứng được mục tiêu.
- **Thời gian lưu ngắn:** đặt TTL và chính sách xóa cho cache, bản xuất, queue, index và dữ liệu trung gian.
- **Kiểm soát mục đích mới:** mỗi consumer mới phải được đánh giá trường nào cần, điều kiện truy cập và lưu giữ.

Giảm bản sao không có nghĩa **mọi consumer phải truy cập trực tiếp database SoR**. Kiến trúc vẫn có thể cần cache hoặc read model để bảo đảm hiệu năng, tính sẵn sàng và tách biệt tải. Mục tiêu là **giữ đúng dữ liệu, đúng thời gian và có quyền phù hợp**, không phải cấm mọi bản sao.

### Ví dụ thiết kế event ít dữ liệu

**Event quá rộng:**

~~~json
{
  "type": "OrderStatusChanged",
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "customerEmail": "customer@example.test",
  "shippingAddress": "<full-address>",
  "paymentDetails": "<payment-data>",
  "supportHistory": ["..."]
}
~~~

**Event chỉ phục vụ cập nhật trạng thái:**

~~~json
{
  "type": "OrderStatusChanged",
  "eventId": "evt-451",
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "version": 18,
  "occurredAt": "2026-11-30T08:30:00Z"
}
~~~

Event thứ hai giảm dữ liệu chia sẻ và có version giúp consumer phát hiện sự kiện cũ hoặc nhận không đúng thứ tự. Tuy nhiên, mã đơn và eventId vẫn có thể liên kết với cá nhân trong hệ thống khác; cần phân loại và bảo vệ phù hợp. Khi cần dữ liệu mở rộng, consumer nên có một luồng truy cập riêng được xác thực và ủy quyền.

## 9. Đồng bộ thay đổi và bảo vệ dữ liệu qua bản sao

**SoR có thẩm quyền cập nhật** không có nghĩa mọi bản sao luôn đồng bộ tức thời. Các kiến trúc event-driven hoặc batch có thể có **eventual consistency**. Inventory phải mô tả độ trễ chấp nhận được và cách phát hiện bản sao lỗi thời.

Những tình huống cần tính đến:

| Tình huống | Rủi ro | Cơ chế xử lý |
| --- | --- | --- |
| Event đến trễ | Người dùng thấy trạng thái cũ | Công bố thời điểm cập nhật, SLO độ trễ, đối soát định kỳ. |
| Event đến lặp | Consumer xử lý hai lần | Dùng eventId, idempotency và lưu dấu đã xử lý phù hợp. |
| Event đến sai thứ tự | Bản sao quay về trạng thái cũ | Kiểm tra version/sequence theo thực thể trước khi áp dụng. |
| Consumer ngừng hoạt động | Bỏ lỡ thay đổi hoặc yêu cầu xóa | Retry, dead-letter queue được bảo vệ, khả năng replay và đối soát. |
| Thay đổi schema | Dữ liệu mới bị hiểu sai hoặc trường nhạy cảm bị phát tán | Quản lý phiên bản schema và kiểm tra phạm vi field khi triển khai. |
| Kết nối đối tác lỗi | Đối tác giữ dữ liệu quá hạn hoặc dùng bản cũ | Hợp đồng trao đổi, xác nhận cập nhật/xóa và quy trình khắc phục. |

Cơ chế phát event cần tránh tình huống **ghi SoR thành công nhưng phát event thất bại rồi bị quên**. Có thể cân nhắc transactional outbox hoặc giải pháp tương đương trong hệ thống phù hợp. Consumer phải xử lý retry và kiểm tra idempotency; không thể suy ra event sẽ đến đúng một lần hay đúng thứ tự trong mọi hạ tầng.

### Ví dụ logic consumer với version

~~~text
on OrderStatusChanged(event):
    if not authorizedSubscription(event):
        reject()
    current = localReadModel.get(event.orderId)
    if current exists and event.version <= current.version:
        acknowledgeAsDuplicateOrStale()
        return
    applyOnlyAllowedFields(
        orderId = event.orderId,
        status = event.status,
        version = event.version
    )
    acknowledge()
~~~

Đây là **mã giả** minh họa chính sách hạn chế field và kiểm tra phiên bản. Hệ thống thực cần xử lý cập nhật nguyên tử theo version, sự kiện thiếu phiên bản, tính xác thực của nguồn gửi, schema validation và các lỗi hạ tầng.

## 10. Retention và xóa dữ liệu khi có SoR

Một lợi ích lớn của việc xác định SoR là có thể bắt đầu yêu cầu **chỉnh sửa, xóa hoặc kết thúc vòng đời** ở đúng nơi có thẩm quyền. Tuy nhiên, chỉ xóa bản ghi tại SoR chưa đủ để kết luận dữ liệu không còn tồn tại ở hệ thống khác.

Giả sử khách hàng yêu cầu xóa một hồ sơ và yêu cầu đó hợp lệ theo chính sách, sau khi đã xét các nghĩa vụ lưu giữ:

1. **Tiếp nhận và xác minh yêu cầu:** kiểm tra danh tính, phạm vi dữ liệu, quyền hoặc căn cứ xử lý áp dụng.
2. **Xác định phạm vi SoR:** những thuộc tính nào có thể xóa, những thuộc tính nào cần giữ vì nghĩa vụ cụ thể và ai phê duyệt.
3. **Thực hiện tại nguồn có thẩm quyền:** xóa, ẩn, vô hiệu hóa hoặc tách phần phải lưu theo quyết định được duyệt.
4. **Thông báo các consumer và bản sao:** read model, search index, cache, data warehouse, nhà cung cấp dịch vụ, bản xuất và những hệ thống đã nhận dữ liệu.
5. **Xử lý log và backup:** xem xét dữ liệu tồn tại trong log, bản sao lưu bất biến, archive và lịch luân chuyển; kiểm soát khả năng khôi phục khiến dữ liệu xuất hiện lại.
6. **Theo dõi kết quả và lỗi:** ghi trạng thái xử lý ở từng đích, retry, đối soát và xử lý ngoại lệ.
7. **Giữ bằng chứng tối thiểu:** ghi nhận yêu cầu và kết quả xử lý ở mức đủ để chứng minh, theo thời hạn riêng phù hợp.

~~~mermaid
flowchart TD
    R["Yêu cầu xóa / hết retention"] --> V["Xác minh phạm vi và nghĩa vụ"]
    V --> O["SoR xử lý dữ liệu thuộc thẩm quyền"]
    O --> P["Phát thay đổi / yêu cầu xử lý bản sao"]
    P --> C["Cache, read model, index"]
    P --> W["Warehouse / bản xuất / đối tác"]
    P --> B["Archive, log, backup theo chính sách"]
    C --> Q["Đối soát trạng thái"]
    W --> Q
    B --> Q
    Q --> X{"Có đích chưa xử lý?"}
    X -->|Có| Y["Retry / xử lý ngoại lệ"]
    Y --> Q
    X -->|Không| Z["Ghi nhận hoàn tất trong phạm vi đã xác minh"]
~~~

**Không tự động xóa mọi loại dữ liệu chỉ vì một thực thể bị xóa khỏi SoR.** Dữ liệu kế toán, bằng chứng giao dịch hoặc audit log có thể có nghĩa vụ lưu giữ riêng; cần xét căn cứ hợp lệ, phạm vi và thời hạn. Ngược lại, không nên lấy lý do có một bản sao backup để giữ vô thời hạn các bản dữ liệu phục vụ mục đích đã kết thúc.

Với bản sao lưu bất biến, chính sách có thể cần vòng đời hết hạn/luân chuyển thay vì xóa từng bản ghi ngay lập tức, cùng biện pháp ngăn dữ liệu đã xóa bị khôi phục trở lại môi trường hoạt động. Việc báo “đã hoàn tất” phải phản ánh phạm vi đã thực sự xử lý và các ngoại lệ được công bố rõ trong quy trình nội bộ.

## 11. SoR, log, backup và dữ liệu kiểm thử

Các bản sao ngoài dòng nghiệp vụ chính thường bị bỏ sót khi kiểm kê:

| Bản sao hoặc dữ liệu phát sinh | Cần ghi nhận trong inventory | Kiểm soát quan trọng |
| --- | --- | --- |
| **Log và trace** | Hệ thống phát, trường dữ liệu có thể xuất hiện, nơi nhận, quyền đọc, retention | Không ghi token, mật khẩu, payload thừa; giới hạn event fields và quyền export. |
| **Backup** | Nguồn được sao lưu, phạm vi dữ liệu, lịch tạo, nơi lưu, ngày hết hạn, quy trình restore | Bảo vệ phù hợp với dữ liệu nguồn, kiểm tra quyền khôi phục và vòng đời. |
| **Cache/read model** | Trường được sao chép, TTL, độ trễ, cơ chế invalidation | Giới hạn field, kiểm tra quyền đọc và xử lý khi SoR thay đổi/xóa. |
| **Search index** | Trường có thể tìm kiếm, khả năng liên kết, quyền query/export | Không index trường nhạy cảm không cần, bảo vệ index theo nội dung. |
| **Data warehouse** | Bảng nguồn, phép biến đổi, quyền dùng, độ chi tiết, retention | Ưu tiên dữ liệu tổng hợp, hạn chế liên kết cá nhân khi không cần. |
| **Test/staging** | Có dùng dữ liệu thật hay không, nguồn tạo dữ liệu, vòng đời | Ưu tiên dữ liệu giả; khi cần ngoại lệ phải được duyệt và bảo vệ tương ứng. |
| **File export** | Người tạo, nơi nhận, mục đích, thời điểm, trường dữ liệu | Bảo vệ kênh truyền, hạn chế chia sẻ, đặt thời hạn xóa. |

Một bản sao production sang test **không tự trở thành dữ liệu ít nhạy cảm** vì nằm trong môi trường thử nghiệm. Masking hoặc bút danh hóa cũng không mặc nhiên biến dữ liệu thành ẩn danh: cần xem khả năng tái nhận diện và dữ liệu ánh xạ vẫn tồn tại hay không.

Đối với logging, chỉ ghi **metadata sự kiện thực sự cần thiết** như mã tương quan, loại hành động, trạng thái và thời lượng. Nếu log vô tình chứa bí mật hoặc hồ sơ nhạy cảm, cần chặn việc phát sinh mới, đánh giá nơi dữ liệu đã lan đến và xử lý theo quy trình sự cố.

## 12. Trách nhiệm quản trị và những sai lầm thường gặp

### Ai làm gì?

- **Data owner:** chịu trách nhiệm định nghĩa nghiệp vụ, phạm vi SoR, quyết định phân loại, mục đích, chia sẻ và retention.
- **Technical owner:** triển khai API, kiểm soát ghi, vận hành dữ liệu gốc, bảo đảm công bố thay đổi đáng tin cậy.
- **Data steward:** duy trì metadata, dữ liệu tham chiếu, quy tắc chất lượng, theo dõi sai lệch và lịch rà soát.
- **Consumer owner:** chứng minh nhu cầu lấy dữ liệu, bảo vệ và xóa dữ liệu bản sao theo chính sách được duyệt.
- **Bảo mật/quyền riêng tư:** góp phần đánh giá rủi ro, nhãn nhạy cảm, phạm vi truy cập, chia sẻ và nghĩa vụ xử lý.
- **Vận hành/khôi phục:** quản lý backup, log, đối soát, sự cố và quy trình khôi phục.

Một người hoặc nhóm có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm phải được chỉ rõ.

### Sai lầm cần tránh

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Một database là SoR cho tất cả.” | Bỏ qua quyền sở hữu từng thuộc tính hoặc nguồn được đồng bộ từ bên khác. | Ghi SoR theo thực thể/trường và nghiệp vụ. |
| “Hệ thống nào có dữ liệu mới nhất là SoR.” | Nhầm bản sao tức thời hoặc bản ghi chưa xác minh với dữ liệu chính thức. | Dùng quy tắc thẩm quyền và đối soát được phê duyệt. |
| “Có SoR thì không cần inventory các bản sao.” | Bỏ sót index, warehouse, log, backup và dữ liệu đối tác. | Ghi lineage và đích tiêu thụ theo từng luồng. |
| “Mọi consumer được lấy toàn bộ entity.” | Tăng dữ liệu thừa, nguy cơ lộ và chi phí vận hành. | Hợp đồng API/event chỉ đưa trường cần cho mục đích. |
| “Xóa ở SoR nghĩa là đã xóa xong.” | Bản sao tồn tại, bị khôi phục hoặc tiếp tục xuất qua hệ thống khác. | Theo dõi propagation, đối soát, backup lifecycle và ngoại lệ. |
| “Backup, log và test không cần phân loại.” | Dữ liệu nhạy cảm bị chuyển sang môi trường có quyền rộng. | Phân loại theo nội dung và mục đích tại mọi nơi lưu. |
| “SoR được xác định một lần rồi không thay đổi.” | Sơ đồ trách nhiệm lỗi thời khi tái cấu trúc hệ thống. | Rà soát khi thêm field, luồng tích hợp, mục đích hoặc dịch chuyển service. |

## 13. Bài tập tình huống: inventory dữ liệu khách hàng

Một nhóm phụ trách hệ thống bán hàng phát hiện các tài sản sau:

~~~text
identity-db: accountId, loginStatus
customer-profile-db: accountId, contactEmail, notificationPreference
orders-db: orderId, accountId, items, status
support-search-index: ticketId, accountId, contactEmail, message
analytics-csv: accountId, orderId, deliveryStatus, contactEmail
backup-archive: snapshot của orders-db và customer-profile-db
test-db: bản sao đã xử lý một phần từ production
~~~

Nhóm kinh doanh yêu cầu xây dựng dashboard: **“Số đơn giao thành công theo tuần”** và muốn đọc tất cả các tài sản trên để “đảm bảo đầy đủ”.

### Yêu cầu

1. Tài sản nào có thể là SoR cho trạng thái tài khoản, thông tin liên hệ và trạng thái đơn?
2. Những tài sản nào nhiều khả năng là bản sao/dữ liệu dẫn xuất? Ai cần chịu trách nhiệm phân loại và retention cho chúng?
3. Dashboard thực sự cần những trường nào? Có cần email, nội dung ticket hoặc thông tin đăng nhập không?
4. Nếu có yêu cầu sửa email liên hệ, hệ thống nào được thay đổi chính thức và hệ thống nào cần được cập nhật?
5. Nếu có yêu cầu xóa hợp lệ đối với một khách hàng, những đích nào phải được đánh giá theo chính sách?

### Gợi ý lời giải

**Câu 1.** Với kiến trúc minh họa, identity-db có thể giữ thẩm quyền trạng thái tài khoản; customer-profile-db có thể giữ email và ưu tiên nhận thông báo; orders-db có thể giữ thông tin chính thức về đơn. Cần xác minh nơi tiếp nhận và duyệt thay đổi thay vì kết luận chỉ từ tên database.

**Câu 2.** Search index, file CSV, archive và test-db nhiều khả năng là bản sao hoặc dữ liệu dẫn xuất. Chúng vẫn cần người phụ trách, mục đích, nhãn, quyền truy cập và vòng đời lưu giữ riêng. Riêng log/backup có thể chứa dữ liệu nguồn với độ nhạy cảm tương ứng.

**Câu 3.** Để đếm đơn giao thành công theo tuần, quá trình tổng hợp có thể cần ngày/tuần, trạng thái và cách đếm đơn duy nhất. Đầu ra chỉ cần tuần và số lượng. Email, nội dung ticket, tình trạng đăng nhập và ảnh đính kèm không đóng góp cho mục đích đó. Nên có biện pháp chống đếm trùng và kiểm soát nhóm thống kê nhỏ khi cần.

**Câu 4.** Thay đổi email ở nơi có thẩm quyền với thuộc tính contactEmail, sau đó cập nhật consumer được phép nhận. Search index hoặc CSV không phải nơi phù hợp để người dùng sửa email chính thức. Bản sao chỉ nên giữ email nếu đã có mục đích được phê duyệt.

**Câu 5.** Cần đánh giá SoR tương ứng, search index, CSV đã xuất, cache nếu có, archive/backup, log và dữ liệu kiểm thử, cũng như các đối tác đã nhận dữ liệu. Không được bỏ qua nghĩa vụ lưu giữ hoặc cơ chế sao lưu bất biến; phải ghi nhận giới hạn và kết quả thực tế.

### Checklist tự đánh giá

- Tôi có thể chỉ ra **SoR theo từng thực thể/thuộc tính** và giải thích lý do nghiệp vụ?
- Tôi biết **ai có quyền ghi** và hệ thống tiêu thụ lấy dữ liệu bằng cách nào?
- Inventory có ghi đủ **bản sao, mục đích, người nhận, trường dữ liệu, mức phân loại và retention**?
- Hợp đồng API/event có loại bỏ **trường không phục vụ mục đích**?
- Có cơ chế **đồng bộ, đối soát, xử lý lỗi và xóa lan truyền** khi dữ liệu gốc thay đổi?
- Log, backup, export và test được **bảo vệ theo nội dung thực**?
- Đã có owner và sự kiện kích hoạt rà soát khi **luồng dữ liệu, quy trình hoặc kiến trúc** đổi khác?

**Kết quả học tập mong đợi:** người học xác định được System of record với phạm vi thẩm quyền chính xác, phân biệt SoR với bản sao và nguồn dữ liệu dẫn xuất, lập inventory thể hiện lineage, dùng nhãn phân loại và nguyên tắc tối thiểu hóa để giới hạn trường dữ liệu chia sẻ, đồng thời quản lý thay đổi, retention và xóa xuyên suốt các hệ thống tiêu thụ.
