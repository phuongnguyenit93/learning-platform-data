# Bên nhận dữ liệu

## 1. Bên nhận dữ liệu là ai và vì sao phải lập bản đồ?

Trong **data map** (bản đồ dữ liệu), **bên nhận dữ liệu** (*data recipient*) là cá nhân, nhóm, hệ thống, đơn vị hoặc tổ chức mà dữ liệu được **truyền đến, cấp quyền truy cập, hiển thị, xuất hoặc cung cấp** để thực hiện một hoạt động cụ thể. Bên nhận có thể nằm trong cùng tổ chức, thuộc một pháp nhân khác, hoặc là nhà cung cấp dịch vụ được thuê xử lý dữ liệu.

Ví dụ, khi người mua hoàn tất đơn hàng, dữ liệu có thể được chuyển từ hệ thống đơn hàng đến dịch vụ thanh toán, đơn vị giao vận, bộ phận hỗ trợ, nền tảng phân tích hoặc nhà cung cấp gửi thông báo. Mỗi bên nhận cần **một tập dữ liệu khác nhau**, cho **mục đích khác nhau** và trong **thời hạn phù hợp**.

Tài liệu này thuộc chủ đề **Data map** trong hoạt động bảo vệ, phân loại và tối thiểu hóa dữ liệu. Trọng tâm là xác định chính xác *ai nhận dữ liệu gì, từ đâu, qua kênh nào, để làm gì, có được chuyển tiếp hay không và khi nào dữ liệu phải được xử lý/xóa*. Bản đồ bên nhận là cơ sở để thiết kế masking, hạn chế thu thập, hạn chế chia sẻ, retention, kiểm soát log, bản sao và dữ liệu thử nghiệm trên toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **bên nhận**, **hệ thống đích**, **người có quyền truy cập**, **bên xử lý thay mặt**, **bên tự quyết định mục đích** và **bên nhận tiếp theo** theo từng hoạt động.
- Tạo **recipient register** liên kết với dataset, data flow, nhãn nhạy cảm, mục đích xử lý và vị trí dữ liệu.
- Thiết kế **ma trận chia sẻ tối thiểu** ở mức trường, dòng/bản ghi và thời gian.
- Rà soát các đường chia sẻ trực tiếp, gián tiếp và ngoài dự kiến: ETL, webhook, export, log, backup, công cụ hỗ trợ và môi trường kiểm thử.
- Đặt biện pháp kiểm soát quyền, mã hóa, masking, retention, thu hồi truy cập và xử lý dữ liệu khi mục đích kết thúc.
- Nhận biết rủi ro **onward transfer** (bên nhận chuyển tiếp cho bên khác) và cập nhật lineage khi nguồn, bên nhận hay mục đích thay đổi.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Data source** | Nơi dữ liệu được tạo hoặc lấy ra | Bảng `orders` trong database giao dịch |
| **Data recipient** | Bên nhận hoặc có khả năng xem dữ liệu trong một luồng cụ thể | Đơn vị giao hàng nhận thông tin giao hàng |
| **Destination** | Hệ thống/tài nguyên mà dữ liệu đi tới; có thể chỉ là nơi lưu | API giao vận, topic thông báo, bucket export |
| **Data owner** | Chủ sở hữu nghiệp vụ/chịu trách nhiệm quản trị dataset | Nhóm vận hành đơn hàng |
| **Custodian/operator** | Đơn vị vận hành và bảo quản tài nguyên | Nhóm quản trị database/cloud |
| **Processor / bên xử lý** | Bên xử lý dữ liệu theo mục đích/chỉ dẫn của bên khác, nếu thuộc mô hình quan hệ tương ứng | Nhà cung cấp gửi thông báo theo hợp đồng |
| **Bên quyết định mục đích/phương thức** | Chủ thể quyết định hoạt động xử lý trong phạm vi trách nhiệm của mình | Doanh nghiệp quyết định xử lý đơn hàng |
| **Onward recipient** | Bên nhận tiếp theo do một bên nhận ban đầu chuyển dữ liệu đến | Nhà thầu phụ của đơn vị giao vận |

Các vai trò quản trị hoặc pháp lý phải được xác định theo **thực tế hoạt động và quy định áp dụng**. Không mặc định mọi đối tác là “processor”, hoặc mọi phòng ban nội bộ có quyền sử dụng dữ liệu cho bất kỳ mục đích nào. Một tổ chức có thể đảm nhiệm vai trò khác nhau đối với các hoạt động xử lý khác nhau.

## 2. Bản đồ bên nhận giải quyết vấn đề gì?

Một bảng chỉ ghi `customer.email: Restricted` trả lời mức nhạy cảm, nhưng chưa trả lời:

- Dịch vụ nào được nhận email?
- Nhân viên hỗ trợ có được xem email đầy đủ hay chỉ xem một phần đã che?
- Nhà cung cấp email có được dùng địa chỉ người nhận cho mục đích riêng không?
- Đối tác giao hàng có cần ngày sinh, lịch sử mua hàng hay mã token thanh toán không?
- Khi người dùng thay đổi lựa chọn liên hệ hoặc khi hoàn tất mục đích, ai phải cập nhật hoặc xóa dữ liệu?
- Dữ liệu có được ghi vào log, bản sao, nền tảng BI, queue lỗi hoặc chuyển sang nhà thầu phụ?

Nếu không có data map ở cấp **bên nhận và luồng**, tổ chức có thể bật mã hóa lưu trữ và vẫn chia sẻ quá nhiều dữ liệu qua API hoặc tệp xuất. Phân loại phải đi kèm **giới hạn người nhận, loại dữ liệu, mục đích, phạm vi, thời gian và khả năng chuyển tiếp**.

Một quy tắc nền tảng:

> Chỉ cung cấp cho mỗi bên nhận phần dữ liệu cần thiết để thực hiện **mục đích đã xác định và được phép**, trên đúng bản ghi và trong khoảng thời gian cần thiết.

Đối với dữ liệu cá nhân, cần đánh giá cơ sở xử lý và nghĩa vụ áp dụng cho luồng chia sẻ. Không suy ra tính hợp lệ của việc chia sẻ chỉ vì hai hệ thống thuộc cùng một tổ chức hay đã có hợp đồng thương mại.

## 3. Phân loại bên nhận theo ranh giới và mục đích

Có thể xem bên nhận theo **hai trục độc lập**: ranh giới tổ chức/kỹ thuật và vai trò xử lý trong từng mục đích.

| Nhóm bên nhận | Ví dụ | Điều cần xác minh |
|---|---|---|
| **Dịch vụ nội bộ** | Identity Service, Order Service, Notification Service | Tác vụ nào được phép, quyền dịch vụ và dữ liệu tối thiểu |
| **Nhân sự nội bộ** | Hỗ trợ khách hàng, vận hành gian lận, tài chính | Vai trò công việc, quyền theo hồ sơ/đơn hàng, audit |
| **Nhóm phân tích** | BI, data science, báo cáo quản trị | Có cần định danh cá nhân không; dữ liệu tổng hợp có rủi ro suy luận không |
| **Công ty liên kết/pháp nhân khác** | Đơn vị trong tập đoàn | Chủ thể pháp lý, mục đích, thỏa thuận và ranh giới xử lý |
| **Nhà cung cấp dịch vụ** | Email, SMS, cloud, helpdesk, giao vận | Danh mục trường, quyền sử dụng, vị trí xử lý, nhà thầu phụ |
| **Đối tác có mục đích độc lập** | Đối tác thương mại nhận dữ liệu theo thỏa thuận | Trách nhiệm riêng, phạm vi quyền, minh bạch và điều kiện chuyển tiếp |
| **Cơ quan có thẩm quyền** | Bên nhận theo yêu cầu hợp lệ | Xác minh thẩm quyền, phạm vi yêu cầu, phê duyệt và ghi vết |
| **Chính chủ thể dữ liệu** | Người dùng tải thông tin tài khoản của mình | Xác thực chủ thể, phạm vi dữ liệu, bảo vệ kênh tải xuống |
| **Hệ thống tự động/đích vận hành** | Queue, cache, log collector, monitoring | Ai thực sự xem/khai thác dữ liệu tại đích, retention và onward flow |

**Hệ thống đích không phải lúc nào cũng là một bên nhận pháp lý độc lập.** Ví dụ queue là tài nguyên trung gian; consumer hoặc nhà cung cấp vận hành queue mới quyết định quyền truy cập. Tuy vậy, queue vẫn cần được ghi vào bản đồ vì có thể chứa và sao chép dữ liệu.

### 3.1. Bên nhận trực tiếp và bên nhận gián tiếp

Ví dụ ứng dụng gọi API giao hàng:

1. **Đơn hàng → Delivery Adapter:** dịch vụ nội bộ nhận địa chỉ và số điện thoại.
2. **Delivery Adapter → Carrier A:** nhà vận chuyển nhận dữ liệu để giao đơn.
3. **Carrier A → Đơn vị giao nhận phụ:** có thể là một *onward recipient*.
4. **Delivery Adapter → Log/APM:** nếu ghi request body, hệ thống quan sát cũng nhận một bản sao ngoài dự kiến.

Cả luồng chính lẫn các bản sao hỗ trợ đều cần được đánh giá. Không thể suy ra “chỉ Carrier A nhận dữ liệu” từ cấu hình một API outbound.

### 3.2. Bên nhận thường xuyên và bên nhận theo sự kiện

- **Thường xuyên:** đồng bộ hằng ngày sang hệ thống kế toán, chạy batch ETL mỗi giờ, stream events.
- **Theo sự kiện:** đơn hàng được xác nhận, người dùng yêu cầu xuất dữ liệu, nhân viên chuyển hồ sơ hỗ trợ, sự cố cần điều tra.
- **Ngoại lệ:** truy cập tạm thời để xử lý sự cố, yêu cầu hợp lệ từ cơ quan có thẩm quyền, thử nghiệm được phê duyệt.

Quy trình kiểm kê phải ghi **khi nào luồng xảy ra** và ai phê duyệt. Luồng tạm thời có thể trở thành rủi ro lâu dài nếu file export, tài khoản truy cập hoặc bản sao không được thu hồi sau công việc.

## 4. Dữ liệu tối thiểu cho mỗi bên nhận

Khái niệm “người nhận cần hồ sơ khách hàng” quá rộng. Hãy mô tả trường cần, nguồn, mục đích và điều kiện xem.

Giả sử hệ thống có:

~~~text
customers(customer_id, full_name, email, phone, birth_date, marketing_opt_in)
orders(order_id, customer_id, delivery_address, total_amount, status, placed_at)
payment_methods(customer_id, payment_token)
~~~

Một ma trận chia sẻ được đề xuất như sau:

| Bên nhận / tác vụ | Trường hoặc kết quả cần thiết | Điều không nên gửi |
|---|---|---|
| **Carrier A – giao đơn đang xử lý** | `order_id` tham chiếu, tên/người nhận, số liên hệ, địa chỉ giao hàng, ghi chú giao nhận khi cần | Ngày sinh, lựa chọn marketing, lịch sử mua hàng, token thanh toán |
| **Notification Service – thông báo giao dịch** | Email hoặc kênh được chọn, mã sự kiện, mã đơn và nội dung thông báo cần thiết | Địa chỉ giao hàng đầy đủ, token thanh toán, toàn bộ hồ sơ |
| **Nhân viên hỗ trợ – kiểm tra trạng thái** | Mã đơn, trạng thái và gợi ý xác minh đã che nếu cần | Email/số điện thoại đầy đủ theo mặc định, dữ liệu thanh toán |
| **Nhóm BI – doanh thu theo tháng** | Tháng, vùng đủ rộng, số đơn, tổng doanh thu | Tên, email, điện thoại, địa chỉ cụ thể |
| **Dịch vụ thanh toán** | Mã yêu cầu, số tiền, đơn vị tiền tệ và token/tham chiếu cần cho luồng thanh toán | Ngày sinh, địa chỉ giao hàng khi không có yêu cầu của phương thức thanh toán |
| **Nhà cung cấp marketing** | Thông tin liên hệ đủ điều kiện theo mục đích đã phê duyệt, phạm vi lựa chọn liên hệ liên quan | Hồ sơ đơn hàng và dữ liệu nhạy cảm khác không cần cho chiến dịch |

Đây là ví dụ kỹ thuật phục vụ học tập. Trường phải cung cấp thực tế phụ thuộc nghiệp vụ và nghĩa vụ áp dụng. Trường `marketing_opt_in` không phải là sự cho phép chia sẻ vô hạn: cần xem lựa chọn này bao phủ **mục đích, kênh và bên nhận nào**, cũng như quy trình cập nhật khi lựa chọn thay đổi.

Một cách đánh giá tối thiểu hóa:

1. Với mỗi trường, viết một câu *“Bên nhận cần giá trị này để thực hiện hành động X”*.
2. Nếu không chứng minh được nhu cầu, **loại trường** khỏi payload.
3. Nếu chỉ cần xác nhận điều kiện, gửi **kết quả điều kiện** thay cho dữ liệu gốc; ví dụ `age_eligible` thay vì ngày sinh đầy đủ khi phù hợp.
4. Nếu chỉ cần thống kê, gửi **kết quả tổng hợp** với kiểm soát nhóm nhỏ và suy luận.
5. Nếu chỉ cần xác minh, gửi **gợi ý đã che** và kiểm tra tại hệ thống nguồn thay vì cấp cả dữ liệu.
6. Xác định rõ bản ghi nào được phép nhận: một đơn, một tenant, một khoảng thời gian; không cấp cả tập dữ liệu vì API hỗ trợ truy vấn hàng loạt.

## 5. Xây recipient register và liên kết với data map

**Recipient register** là danh mục bên nhận ở mức tổ chức/hệ thống và vai trò. **Transfer/flow record** là bản ghi cho từng luồng chia sẻ cụ thể. Nên tách hai lớp để một bên nhận có thể có nhiều mục đích, nhiều tập trường và nhiều thời hạn lưu khác nhau.

### 5.1. Metadata của bên nhận

| Trường | Mô tả |
|---|---|
| `recipient_id` | Định danh ổn định, không phụ thuộc tên hiển thị |
| `name` / `type` | Tên bên nhận, nhóm nội bộ/đối tác/hệ thống/người dùng |
| `legal_entity_ref` | Tham chiếu pháp nhân hoặc đơn vị chịu trách nhiệm khi liên quan |
| `role_per_activity` | Vai trò theo từng hoạt động, tránh áp một nhãn pháp lý cố định |
| `business_owner` / `technical_owner` | Người chịu trách nhiệm nghiệp vụ và vận hành |
| `service_location_ref` | Tham chiếu nơi lưu/xử lý và môi trường; chưa biết thì ghi cần xác minh |
| `contract_or_policy_ref` | Thỏa thuận, chính sách chia sẻ, yêu cầu bảo vệ tương ứng |
| `subrecipient_policy` | Điều kiện chuyển tiếp; danh sách/nguồn tra cứu nhà thầu phụ nếu có |
| `contact_for_incidents` | Điểm liên hệ xử lý sự cố, yêu cầu xóa, thay đổi quyền |
| `verification` | Nguồn bằng chứng, thời điểm và người xác nhận |

Không ghi mật khẩu, API token hay thông tin liên hệ cá nhân không cần thiết vào danh mục. Bản thân recipient register có thể tiết lộ sơ đồ hệ thống, nhà cung cấp và luồng nhạy cảm nên cần phân quyền phù hợp.

### 5.2. Metadata của một flow

| Trường | Ý nghĩa / ví dụ |
|---|---|
| `flow_id` | Mã duy nhất cho luồng |
| `source_dataset` / `source_location` | Dataset và vị trí nguồn |
| `recipient_id` / `destination_location` | Bên nhận và endpoint/tài nguyên đích |
| `purpose` / `policy_basis_ref` | Mục đích và chính sách/căn cứ cần tra cứu |
| `data_categories` / `fields` | Loại thông tin, các trường được phép |
| `classification` | Nhãn nội dung đầu ra sau biến đổi; không chỉ nhãn bảng nguồn |
| `record_scope` | Những bản ghi/tenant/đơn hàng được phép xuất |
| `trigger` / `frequency` | Khi nào truyền và tần suất |
| `transformation` | Loại cột, che, tổng hợp, token hóa hay mã hóa trường |
| `transport` / `access_control` | Bảo vệ đường truyền và xác thực/ủy quyền |
| `location_and_transfer_review` | Vị trí xử lý, bên nhận tiếp theo, kiểm tra ranh giới |
| `recipient_retention_ref` | Chính sách lưu giữ ở bên nhận |
| `deletion_and_revocation` | Xóa hoặc thu hồi khi mục đích kết thúc |
| `audit_evidence` / `last_reviewed` | Bằng chứng kiểm tra và thời điểm rà soát |
| `status` / `unresolved_items` | Đang hoạt động, ngừng, chờ rà soát; khoảng trống chưa xác minh |

**Một bên nhận có thể xuất hiện trong nhiều flow record.** Ví dụ cùng nhà cung cấp email nhưng thông báo đơn hàng và nội dung marketing có thể khác mục đích, trường dữ liệu, điều kiện gửi và vòng đời. Không gộp thành mục “nhà cung cấp nhận email” rồi bỏ qua các khác biệt đó.

### 5.3. Ví dụ YAML mô tả luồng

Đây là ví dụ metadata minh họa trong tài liệu, không phải cấu hình cài đặt cho công cụ hay luật cụ thể:

~~~yaml
flow_id: fulfillment-to-carrier-a
source:
  dataset: commerce.orders
  location_ref: loc-orders-primary
recipient:
  recipient_id: carrier-a
  type: external_service_provider
  role_for_activity: delivery_service
  destination_ref: loc-carrier-a-api
  location_status: needs_verification
purpose: order_delivery
policy_basis_ref: policies/sharing/order-delivery
classification: restricted
data:
  fields:
    - order_id
    - recipient_name
    - contact_phone
    - delivery_address
  record_scope: active_delivery_orders_only
  transform: select_required_fields
trigger: shipment_created
transport:
  protocol: https
  authentication: service_identity
  encryption_in_transit: required
controls:
  bulk_export: denied
  purpose_bound_access: required
  request_logging: metadata_only
  onward_transfer: approved_scope_only
recipient_lifecycle:
  retention_ref: policies/recipients/carrier-delivery
  deletion_trigger: purpose_complete_subject_to_obligations
  deletion_confirmation: required_when_applicable
governance:
  business_owner: fulfillment-team
  technical_owner: integration-team
  last_reviewed: 2026-11-30
  evidence_ref: reviews/fulfillment-to-carrier-a
status: active
~~~

Các mã `loc-...` và `policies/...` là tham chiếu giả định. Trong hệ thống thật cần giải quyết thành tài nguyên, văn bản và bằng chứng có hiệu lực. Trạng thái `needs_verification` phải được giữ như một vấn đề chưa hoàn tất, không suy đoán vị trí lưu dữ liệu của nhà cung cấp.

## 6. Biểu diễn bên nhận trong sơ đồ data flow

Một data map có giá trị khi biểu diễn được **bên gửi → phương tiện truyền → bên nhận → bên nhận tiếp theo hoặc bản sao phát sinh**.

~~~mermaid
flowchart LR
    USER["Khách hàng"] --> API["Orders API"]
    API --> DB[("Orders DB")]
    API --> DEL["Delivery Adapter"]
    DEL --> CAR["Carrier A<br/>bên nhận ngoài"]
    CAR -. "Phải đánh giá chuyển tiếp" .-> SUB["Nhà thầu phụ<br/>nếu có"]
    API --> PAY["Payment Service"]
    PAY --> PSP["Payment Provider"]
    API --> MSG["Notification Queue"]
    MSG --> NOTI["Notification Service"]
    NOTI --> EMAIL["Email Provider"]
    DB --> ETL["ETL: loại dữ liệu thừa"]
    ETL --> BI["Warehouse/BI<br/>bên nhận phân tích"]
    API --> OBS["Log/APM<br/>chỉ metadata"]
~~~

Để đọc sơ đồ đúng, cần phân biệt:

- **Dòng chính:** payload cần cho giao hàng, thanh toán, thông báo.
- **Dòng phái sinh:** phân tích từ database, có thể tạo dataset mới với nhãn mới.
- **Bên nhận tiếp theo:** nhà cung cấp hoặc nhà thầu phụ nhận tiếp sau bước chia sẻ.
- **Đích vận hành:** queue, log, telemetry có thể giữ bản sao hoặc cho người khác truy cập.

Sơ đồ chỉ là điểm bắt đầu. Mỗi mũi tên cần gắn được với **flow_id** và dữ liệu tối thiểu trên cạnh. Trong thực tế một cạnh “Orders API → Delivery Adapter” có thể truyền nhiều loại event; inventory cần tách các luồng có mục đích và phạm vi khác nhau.

### 6.1. Ma trận cạnh dữ liệu

| Source → recipient | Kích hoạt | Payload đúng phạm vi | Cần kiểm soát |
|---|---|---|---|
| `Orders API → Delivery Adapter` | Tạo vận đơn | Mã đơn, thông tin giao hàng | Quyền theo đơn, không mang lịch sử mua sắm |
| `Delivery Adapter → Carrier A` | Đặt yêu cầu giao | Dữ liệu giao nhận tối thiểu | Xác thực phía nhận, kiểm tra onward transfer |
| `Order Service → Payment Provider` | Thanh toán | Tham chiếu, số tiền, token nếu cần | Tách phạm vi thanh toán, không xuất dữ liệu dư |
| `Orders DB → BI pipeline` | Tổng hợp định kỳ | Ngày/tháng, vùng, giá trị giao dịch theo thiết kế | Giới hạn cột và nhóm nhỏ, audit pipeline |
| `Notification Service → Email Provider` | Thông báo đơn | Địa chỉ nhận, nội dung cần gửi | Kiểm soát mục đích và dữ liệu mẫu/log |
| `Orders API → APM` | Trace/lỗi | Mã tương quan, trạng thái, độ trễ | Không ghi request body/secret, retention log |

Phải xét **khả năng tái nhận dạng** khi nối nhiều luồng. Dataset BI không chứa email vẫn có thể lộ thông tin cá nhân nếu có khóa nối, thời điểm chính xác hoặc nhóm quá nhỏ.

## 7. Quy trình phát hiện và xác minh bên nhận

### Bước 1: Từ dữ liệu nguồn, tìm mọi đầu ra

Bắt đầu bằng dữ liệu được phân loại có mức nhạy cảm cần theo dõi (ví dụ `customers.email` hoặc `orders.delivery_address`). Liệt kê tất cả đường có thể truyền hoặc cho truy cập:

- API outbound, webhook, event publisher, message queue và consumer.
- Tác vụ batch/ETL, kết nối warehouse/BI, replication và sync.
- File export, CSV, báo cáo gửi qua email, vùng chia sẻ file.
- Nền tảng CRM, helpdesk, thông báo, quảng cáo, giao vận, thanh toán.
- Quyền truy vấn của nhóm nội bộ, công cụ support và tài khoản dịch vụ.
- Log, trace, APM, alert, dashboard, backup hoặc môi trường kiểm thử.
- Tích hợp nhà cung cấp có thể có nhà thầu phụ hoặc dịch vụ chuyển tiếp.

Chỉ đọc cấu hình code hiện tại có thể bỏ sót export cũ, file trong máy nhân viên hoặc luồng được khai báo bằng giao diện của một SaaS. Kết hợp nhiều nguồn bằng chứng để xác minh.

### Bước 2: Từ bên nhận, kiểm tra ngược dữ liệu đang có

Với từng đối tác hoặc hệ thống đích, xác nhận:

1. Nhận những tập dữ liệu nào, qua API/topic/file nào và từ source nào?
2. Có nhận dữ liệu rộng hơn so với hợp đồng/mục đích không?
3. Có lưu bản sao, backup, cache, log, báo cáo hoặc đồng bộ sang nhà cung cấp phụ không?
4. Ai trong bên nhận có thể đọc bản rõ, xuất hàng loạt hoặc truy cập lại sau khi công việc kết thúc?
5. Nơi lưu/xử lý ở đâu; điều gì đã được xác minh và điều gì chưa biết?
6. Thời hạn lưu, quy trình xóa, cơ chế báo sự cố và đầu mối trách nhiệm là gì?

Cách kiểm tra **hai chiều** nguồn → đích và đích → nguồn giúp phát hiện dữ liệu đã bị chuyển ngoài kỳ vọng.

### Bước 3: Đối chiếu nghiệp vụ và quyết định phạm vi cho phép

Mỗi flow nên được đánh giá bởi chủ sở hữu nghiệp vụ và người quản trị kỹ thuật; với luồng có dữ liệu nhạy cảm, có thể cần thêm nhóm bảo mật, pháp chế hoặc bảo vệ dữ liệu theo quy trình tổ chức. Kết quả là một quyết định:

- Luồng được phép với trường/phạm vi hiện tại.
- Luồng được phép **sau khi giảm dữ liệu** hoặc tăng kiểm soát.
- Luồng đang chờ làm rõ mục đích, trách nhiệm hoặc bên nhận tiếp theo.
- Luồng phải dừng hoặc thu hồi vì thiếu mục đích cần thiết hoặc không được phê duyệt.

Không coi **có kết nối kỹ thuật** là đủ căn cứ để tiếp tục chia sẻ. Không coi **hợp đồng tồn tại** là minh chứng rằng mọi trường dữ liệu được chuyển đều phù hợp mục đích.

### Bước 4: Lưu bằng chứng và độ tin cậy

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| `declared` | Bên nhận hoặc flow do nhóm dự án khai báo | Sơ đồ tích hợp, tài liệu API |
| `observed` | Có bằng chứng kỹ thuật luồng hoạt động | Cấu hình route, job, webhook, audit metadata |
| `confirmed` | Owner xác nhận dữ liệu, mục đích và phạm vi | Biên bản rà soát cùng bằng chứng |
| `needs_review` | Còn thiếu mục đích, bên nhận, vị trí hoặc retention | Đối tác có nhà thầu phụ chưa xác minh |
| `retired_pending_cleanup` | Luồng ngừng nhưng còn quyền/bản sao | API key, CSV, queue hoặc data store chưa xử lý |

Giữ `evidence_ref`, `observed_at`, `verified_by` và `next_review`. Nếu chỉ biết tên đối tác mà chưa biết dữ liệu đang đến đâu, đánh dấu thiếu thông tin thay vì tự điền một khu vực hay thời hạn lưu giữ.

### Bước 5: Đưa vào vòng thay đổi hệ thống

Cần tái đánh giá flow khi có một trong các thay đổi: thêm trường vào response, API version mới, thêm webhook consumer, triển khai SaaS/đối tác mới, thay người nhận hoặc nhà thầu phụ, mở vùng xử lý mới, thêm export tự động, thay mục đích, thay retention hoặc khi hợp đồng/kết nối kết thúc.

## 8. Ánh xạ nhãn phân loại thành kiểm soát cho bên nhận

**Nhãn bảo vệ của nguồn phải đi theo dữ liệu được chuyển**, rồi được đánh giá lại trên đầu ra sau khi biến đổi. Không mặc định hạ nhãn chỉ vì dùng HTTPS, mã hóa database hoặc cắt bỏ một trường.

Ví dụ chính sách tham khảo:

| Mức dữ liệu chuyển | Bên nhận và trường hợp điển hình | Quyết định bảo vệ cần xem xét |
|---|---|---|
| **Công khai** | CDN/website nhận mô tả sản phẩm đã công bố | Đảm bảo đúng nội dung đã duyệt, tính toàn vẹn và quyền xuất bản |
| **Nội bộ** | Dashboard vận hành, hệ thống nội bộ | Xác thực, phân quyền, giới hạn export, quản lý log |
| **Mật** | Đối tác phân tích theo phạm vi, tài chính nội bộ | Giới hạn theo mục đích, mã hóa truyền/lưu, audit và retention |
| **Hạn chế** | Giao vận nhận địa chỉ, thông báo nhận email, dịch vụ thanh toán nhận token | Ràng buộc trường/bản ghi, quyền và thời gian, cơ chế masking, key management khi cần, kiểm tra bên nhận tiếp theo và xóa |

Không phải mọi dữ liệu cá nhân đều có cùng tác động; mức phân loại phụ thuộc đặc điểm hệ thống và chính sách đã phê duyệt. Một token có thể ít hay rất nhạy cảm tùy khả năng dùng để thực hiện giao dịch hoặc tra ngược.

### 8.1. Giảm dữ liệu ngay tại nguồn chia sẻ

Cách an toàn là tạo **DTO/view theo tác vụ**, không trả toàn bộ entity rồi trông chờ bên nhận tự bỏ trường dư.

Giả mã dưới đây minh họa một luồng tạo payload giao hàng; các hàm `authorize...`, `select...` là hợp đồng logic cần được triển khai và kiểm thử trong hệ thống cụ thể:

~~~text
function createShipmentForCarrier(actor, orderId, carrierId):
    order = loadOrderAuthorizedFor(actor, orderId)

    require(order.status in ["READY_FOR_SHIPMENT", "SHIPPING"])
    requireCarrierApprovedForOrder(carrierId, order)
    requirePurposeAllowed("order_delivery", carrierId)

    payload = {
        order_reference: order.publicShippingReference,
        recipient_name: order.shippingRecipient.name,
        delivery_address: order.shippingRecipient.address,
        contact_phone: order.shippingRecipient.phone
    }

    auditMetadataOnly(actor, orderId, carrierId, "shipment_requested")
    sendToApprovedCarrierEndpoint(carrierId, payload)
~~~

Ở đây quyền trên `orderId`, quyền gửi cho `carrierId` và mục đích phải được đánh giá tại **thời điểm thực hiện**. Không dựa vào mã đơn do người gọi cung cấp để tự suy ra họ được xem mọi dữ liệu của đơn đó. `auditMetadataOnly` phải tránh chứa plaintext địa chỉ, số điện thoại hoặc credential.

### 8.2. Kiểm soát kênh truyền và danh tính bên nhận

TLS bảo vệ đường truyền khi được triển khai đúng; vẫn cần **xác thực endpoint, cấp quyền và giới hạn yêu cầu**. Với API của đối tác, hãy xem xét:

- Danh tính và quyền của service account/khóa kết nối, cơ chế luân chuyển và thu hồi.
- Endpoint được phép, xác minh chứng chỉ, chống gửi nhầm đích hoặc xuất ra endpoint ngoài danh mục.
- Phân tách môi trường production/test; tránh dùng dữ liệu thật khi tích hợp sandbox.
- Giới hạn tần suất, số bản ghi và thao tác bulk export; kiểm tra định dạng payload.
- Xử lý lỗi, retry, dead-letter queue, log và trace không tạo thêm bản sao bí mật.
- Khi dữ liệu được giải mã tại bên nhận, **mã hóa trong quá trình truyền không đủ** để kiểm soát cách họ sử dụng.

Không truyền thông tin mật qua URL query string khi có thể dùng kênh và định dạng phù hợp hơn; URL thường bị ghi lại trong log, lịch sử trình duyệt và hệ thống trung gian.

### 8.3. Data contract cho bên nhận

Một **data contract** giữa nguồn và bên nhận có thể quy định schema, mục đích, loại dữ liệu, nhãn, tần suất, ngưỡng khối lượng, yêu cầu xóa và điều kiện thay đổi. Ví dụ:

~~~yaml
contract_id: order-status-analytics-v1
producer: order-service
recipient: analytics-platform
purpose: monthly_sales_reporting
schema:
  month: date_month
  region_code: generalized_region
  order_count: integer
  revenue_total: decimal
prohibited_fields:
  - customer_name
  - email
  - phone
  - delivery_address
  - payment_token
controls:
  aggregation_review: required
  recipient_access_policy: analytics-aggregate-read
  schema_change_approval: required
  export_scope: approved_reports_only
lifecycle:
  retention_ref: policies/analytics-aggregate
~~~

**Data contract không tự thực thi chính sách.** Cần cấu hình pipeline/API hoặc các kiểm tra thực tế để từ chối trường bị cấm và phát hiện schema drift. Nếu thêm trường vào nguồn, contract phải xác định rõ trường mới có được phát sang bên nhận hay không; mặc định thận trọng là **không tự mở rộng payload**.

## 9. Kiểm soát onward transfer, nhà thầu phụ và quyền sử dụng

Một lỗi phổ biến là chỉ kiểm soát **bên nhận cấp một**. Ví dụ hệ thống gửi email dùng nhà cung cấp A, nhưng A có thể sử dụng hạ tầng hoặc dịch vụ của bên khác để chuyển phát, lưu log hoặc hỗ trợ kỹ thuật. Data map cần ghi:

- Bên nhận có được chuyển tiếp dữ liệu không, và vì mục đích gì?
- Danh sách hoặc cơ chế xác định các bên nhận tiếp theo có được duyệt không?
- Loại dữ liệu nào được phép chuyển tiếp, trong phạm vi nào?
- Vị trí lưu, xử lý và quyền truy cập ở các bên liên quan đã được đánh giá tới mức cần thiết chưa?
- Quy trình thông báo, phê duyệt thay đổi, ứng phó sự cố và yêu cầu xóa ra sao?
- Khi chấm dứt hợp tác, ai chịu trách nhiệm xác nhận xóa hoặc trả lại dữ liệu?

Việc phân loại pháp lý của mỗi bên tham gia cần theo hoạt động thực tế và luật/quy định áp dụng; không có một nhãn vai trò phù hợp cho mọi trường hợp. Chính sách nội bộ có thể yêu cầu thỏa thuận xử lý/chia sẻ dữ liệu, đánh giá nhà cung cấp và kiểm tra chuyển vùng cho một số luồng.

Nếu chưa xác minh được nhà thầu phụ hoặc khu vực xử lý, để trạng thái `needs_review` và có người xử lý. Không tuyên bố dữ liệu “không rời khỏi vùng” chỉ vì API endpoint ban đầu nằm trong vùng đó.

### Sơ đồ chuyển tiếp

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu có nhãn"] -->|"Chỉ trường được duyệt"| B["Bên nhận A"]
    B -->|"Nếu được phép chuyển tiếp"| C["Bên nhận phụ B"]
    B --> D["Log / backup bên nhận"]
    C --> E["Kho hoặc dịch vụ của B"]
    A -.-> F["Recipient register<br/>flow + mục đích + retention"]
    B -.-> F
    C -.-> F
~~~

Các đường tới log/backup là **vị trí dữ liệu** cần quan tâm ngay cả khi chúng không tạo thêm một bên nhận pháp lý độc lập.

## 10. Retention và xóa dữ liệu tại phía bên nhận

Khi kết thúc mục đích chia sẻ hoặc có yêu cầu xóa hợp lệ, dữ liệu có thể vẫn tồn tại tại:

- Hệ thống nguồn và bảng lịch sử.
- Database, cache hoặc queue của bên nhận.
- Search index, warehouse, báo cáo xuất, file CSV/Parquet.
- Log, trace, hệ thống hỗ trợ, ảnh chụp và backup.
- Hệ thống của bên nhận tiếp theo và nhân sự được cấp quyền tải về.

**Thời hạn lưu tại nguồn không tự động áp dụng ở đích.** Mỗi bên nhận và mỗi luồng cần có chính sách lưu giữ gắn với mục đích và nghĩa vụ liên quan, kèm cách xử lý khi mục đích kết thúc. Không quy định một TTL số ngày tùy ý cho mọi luồng.

Một quy trình quản lý xóa theo recipient:

1. Định danh dữ liệu/bản ghi liên quan và xác minh điều kiện xóa theo chính sách.
2. Từ data map, truy ra **mọi flow_id** và **recipient_id** đã nhận dữ liệu liên quan.
3. Xác định đích nào cần xóa, sửa, hạn chế xử lý hoặc tiếp tục lưu theo một ngoại lệ được phê duyệt.
4. Gửi yêu cầu và bằng chứng định danh tối thiểu đến từng bên nhận; không lộ thêm dữ liệu nhạy cảm trong phiếu xóa.
5. Nhận kết quả, theo dõi lỗi, thời hạn và ngoại lệ; xử lý bên nhận tiếp theo theo cơ chế đã thỏa thuận.
6. Xác nhận xử lý tại các vị trí hiện hành, đồng thời quản lý snapshot/backup theo vòng đời và cơ chế phục hồi tương ứng.
7. Nếu khôi phục backup, phải bảo đảm yêu cầu xóa đã ghi nhận được **tái áp** trước khi đưa dữ liệu trở lại xử lý.
8. Cập nhật bằng chứng và trạng thái flow/location thay vì chỉ đánh dấu “đã gửi email yêu cầu xóa”.

Ví dụ trạng thái để theo dõi:

| Recipient | Trạng thái | Ý nghĩa |
|---|---|---|
| `carrier-a` | `completed_confirmed` | Có phản hồi/xác nhận xử lý trong phạm vi thỏa thuận |
| `email-provider` | `pending_ack` | Đã yêu cầu, chưa có bằng chứng hoàn thành |
| `analytics-platform` | `processing` | Job xóa/cập nhật bảng phái sinh đang thực thi |
| `legacy-export` | `needs_investigation` | Chưa xác minh được người giữ bản xuất |
| `backup-store` | `retention_scheduled` | Xử lý theo vòng đời backup, có biện pháp khi phục hồi |

Không xem yêu cầu “xóa dữ liệu” là hoàn thành với toàn bộ hệ thống khi còn bên nhận hoặc bản sao chưa xác minh. Trường hợp không thể xóa ngay do nghĩa vụ lưu giữ hoặc giới hạn kỹ thuật phải được ghi nhận với lý do, phạm vi và người chịu trách nhiệm.

## 11. Xử lý các bên nhận dễ bị bỏ sót

### 11.1. Công cụ log, APM và giám sát lỗi

Nếu `Orders API` gửi nguyên request body đến APM, APM đã nhận dữ liệu, dù mục đích ban đầu chỉ là giám sát hiệu năng. Điều này có thể tạo thêm bản sao chứa email, địa chỉ và token. Nên **không log trường nhạy cảm ngay từ nguồn** hoặc redaction trước khi dữ liệu đi vào pipeline; áp retention, phân quyền và hạn chế nhà cung cấp được sử dụng dữ liệu.

### 11.2. Môi trường thử nghiệm và bản sao production

Bản sao database sản xuất sang QA làm mở rộng nhóm người được truy cập và số vị trí cần xóa. Thay bằng dữ liệu giả lập hoặc tổng hợp nếu đủ cho kiểm thử. Nếu phải xử lý dữ liệu thật có kiểm soát, cần một flow rõ ràng về mục đích, phạm vi trường, người nhận, biến đổi dữ liệu, quyền và thời hạn.

### 11.3. Warehouse và người xem dashboard

Kho phân tích có thể nhận mã khách hàng nhưng dashboard chỉ hiện chỉ số tổng hợp. Cần xem cả **nơi lưu tập trung gian** và **người dùng dashboard**. Người có SQL access tại warehouse có thể thấy dữ liệu khác với người chỉ có quyền xem dashboard. Hai cấp bên nhận phải được tách khi đánh giá quyền.

### 11.4. Các lần export và file truyền tay

File được tải về máy nhân viên hoặc gửi sang hệ thống chia sẻ có thể tồn tại sau khi kết nối API đã đóng. Inventory cần ghi đích thực tế, người nhận, mục đích, thời điểm và phương án thu hồi/xóa. Không mặc định tệp được bảo vệ theo chính sách database nguồn.

### 11.5. Sao chép tự động và ranh giới hạ tầng

Read replica, backup và DR có thể là **vị trí bản sao** chứ không phải một bên nhận nghiệp vụ mới. Tuy nhiên, đơn vị vận hành hoặc nhà cung cấp có quyền truy cập bản sao vẫn cần được ghi theo quan hệ trách nhiệm, tài nguyên và ranh giới tin cậy. Khi một file xuất sang account/cloud project khác, phải kiểm tra ai có quyền thực tế tại nơi đó.

## 12. Phát hiện sai lệch và kiểm thử chính sách chia sẻ

Bản đồ bên nhận không nên chỉ được làm một lần khi triển khai tích hợp. Có thể kết hợp:

- **Schema diff / API contract check:** phát hiện trường mới được thêm vào response hoặc sự kiện.
- **Allowlist trường:** chỉ serialize các trường đã được phê duyệt cho từng bên nhận.
- **Authorization test:** chứng minh người dùng/dịch vụ không được lấy bản ghi thuộc tenant hoặc đơn hàng khác.
- **Outbound destination control:** phát hiện endpoint hoặc bucket đích ngoài danh mục.
- **Configuration review:** kiểm tra webhook, connector, ETL sink, job và account có quyền truy cập dữ liệu nhạy cảm.
- **Audit metadata:** ghi người gọi, bên nhận, loại tác vụ, thời điểm và kết quả; tránh log plaintext.
- **Retention monitor:** đối chiếu TTL queue, bảng staging, file export và xác nhận của đối tác với chính sách.
- **Periodic reconciliation:** so sánh recipient register với danh sách dịch vụ/nhà cung cấp và các luồng có thực.

Ví dụ bộ kiểm tra chấp nhận cho một API giao vận:

| Ca kiểm tra | Kỳ vọng |
|---|---|
| Gửi đơn hợp lệ cho carrier đã được phê duyệt | Chỉ gửi trường giao hàng cần thiết |
| Thêm `birth_date` vào DTO chung của đơn hàng | Contract xuất dữ liệu vẫn **không** thêm trường này |
| Carrier không được phép cho đơn đó | Từ chối, không gửi payload |
| Yêu cầu từ tài khoản khác tenant | Từ chối trước khi đọc/trả dữ liệu nhạy cảm |
| Timeout/retry của API | Không lặp giao dịch ngoài dự kiến, không ghi payload vào log |
| Đơn đã hoàn tất và hết mục đích lưu | Kích hoạt quy trình retention/xóa thích hợp tại đích |
| Carrier đổi endpoint hoặc thêm bên nhận tiếp theo | Tái rà soát, phê duyệt và cập nhật data map |
| Export hàng loạt không có quyền | Từ chối và ghi audit metadata cần thiết |

Test trong CI chỉ kiểm tra một phần trạng thái kỹ thuật; thông tin trách nhiệm, mục đích và onward transfer cần xác nhận từ owner và nhà cung cấp.

## 13. Tình huống thực hành: bản đồ chia sẻ khách hàng

Một nền tảng có các bảng:

~~~text
customer_profiles(
  customer_id, full_name, email, phone,
  birth_date, marketing_opt_in
)

orders(
  order_id, customer_id, delivery_address,
  order_status, amount, created_at
)

payment_methods(
  customer_id, payment_token
)
~~~

Kiểm kê ban đầu cho thấy các luồng:

- `Order Service` gửi thông tin đơn đến `Carrier A` để giao hàng.
- `Notification Service` gửi email qua `Email Provider B`.
- `BI Pipeline` lấy toàn bộ bảng đơn và khách hàng để tổng hợp doanh thu.
- Nhân viên hỗ trợ có thể tra cứu tất cả trường khách hàng bằng công cụ nội bộ.
- Hệ thống APM ghi request/response body khi API lỗi.
- `Carrier A` thông báo dự kiến chuyển một phần công việc cho một nhà thầu phụ.
- Một nhóm marketing đề nghị dùng danh sách khách hàng trong warehouse cho chiến dịch mới.

### Yêu cầu thực hành

1. Xác định tối thiểu **sáu bên nhận hoặc hệ thống đích**, phân biệt bên nhận nghiệp vụ với nơi tạo bản sao hỗ trợ.
2. Với mỗi luồng, ghi **source, recipient, purpose, fields, classification, destination, retention, onward transfer** và owner.
3. Chỉ ra ba vị trí có nguy cơ **chia sẻ quá mức** và biện pháp loại trường hoặc hạn chế bản ghi.
4. Vẽ sơ đồ nguồn → bên nhận → bên nhận tiếp theo, đánh dấu những thông tin đang `needs_review`.
5. Đề xuất kiểm soát quyền, masking, mã hóa đường truyền, log, thay đổi schema và xóa theo từng bên nhận.
6. Giải thích điều kiện cần làm rõ trước khi dùng dữ liệu hiện có của warehouse cho mục đích marketing mới.

### Hướng giải và tiêu chí đánh giá

| Luồng | Bản đồ đầu ra phù hợp | Điều cần rà soát |
|---|---|---|
| `Order Service → Carrier A` | Mã vận đơn/tham chiếu, tên người nhận, địa chỉ, số liên hệ cần thiết | Trạng thái đơn, quyền, onward transfer, retention |
| `Notification Service → Provider B` | Địa chỉ liên hệ, template/nội dung thông báo đúng mục đích | Điều kiện liên hệ, bản sao/log của provider |
| `Orders → BI` | Tháng, vùng, số đơn, doanh thu và dữ liệu trung gian tối thiểu | Rủi ro join/tái nhận dạng, quyền tại warehouse |
| `Support Tool → Nhân viên` | Trạng thái đơn, gợi ý nhận dạng đã che khi cần | Quyền theo hồ sơ/tác vụ, không trả toàn bộ dữ liệu |
| `API → APM` | Chỉ mã tương quan, endpoint, mã lỗi, độ trễ được cho phép | Redaction, retention log, ai xem APM |
| `Carrier A → Nhà thầu phụ` | Chưa duyệt trường cho đến khi xác minh phạm vi | Vai trò, thông tin bên nhận, vị trí, điều kiện chuyển tiếp |
| `Warehouse → Marketing` | Chưa cho phép mặc định từ mục đích phân tích cũ | Mục đích/cơ sở xử lý, lựa chọn liên hệ, phạm vi người nhận và dữ liệu tối thiểu |

Ba rủi ro chia sẻ quá mức điển hình là: ETL lấy nguyên bảng vào warehouse, support có quyền xem mọi trường và APM ghi request/response. Biện pháp tương ứng gồm **projection/aggregation có kiểm soát**, **phân quyền và che trường theo tác vụ**, và **loại payload nhạy cảm khỏi telemetry**.

Với mục đích marketing mới, không thể suy ra quyền sử dụng từ việc dữ liệu đã có trong warehouse. Cần xác định cơ sở xử lý phù hợp, phạm vi lựa chọn liên hệ, tính cần thiết của trường và bên nhận; nếu chưa đáp ứng thì không mở luồng mới.

**Bài đạt yêu cầu** khi data map cho thấy từng bên nhận và tập trường thực sự cần, ranh giới nội bộ/ngoài tổ chức, owner, điều kiện tiếp nhận/chuyển tiếp, vị trí/bản sao và cơ chế retention/xóa. Chỉ liệt kê tên các vendor là chưa đủ.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
|---|---|---|
| Chỉ liệt kê đối tác bên ngoài | Bỏ sót service nội bộ, nhân viên, BI và log | Lập bản đồ theo luồng dữ liệu và quyền truy cập |
| Gộp mọi mục đích của một nhà cung cấp | Không xác định đúng trường và retention | Mỗi hoạt động có flow riêng |
| Xem HTTPS là bằng chứng được phép chia sẻ | Mã hóa kênh không quyết định mục đích/quyền | Xác thực, cấp quyền và phê duyệt phạm vi |
| Gửi toàn bộ entity rồi để bên nhận tự lọc | Rò rỉ nhiều trường nhạy cảm | DTO/schema projection theo bên nhận |
| Hạ nhãn ngay khi dữ liệu đã được mã hóa | Bản rõ có thể được giải mã tại bên nhận | Giữ nhãn theo ngữ nghĩa và ngữ cảnh |
| Coi nhà cung cấp cấp một là bên nhận cuối | Bỏ sót nhà thầu phụ, backup hoặc monitoring | Kiểm tra onward transfer, nghĩa vụ và bản sao |
| Tin vào hợp đồng mà không kiểm tra flow thực tế | Payload có thể vượt mục đích và phạm vi | Đối chiếu cấu hình, audit và xác nhận owner |
| Ghi log nguyên request để kiểm toán chia sẻ | Tạo thêm bản sao dữ liệu hạn chế | Chỉ log metadata, redact theo chính sách |
| Cho phép mục đích mới chỉ vì đã có dữ liệu | Vượt phạm vi sử dụng ban đầu | Đánh giá lại mục đích, cơ sở và người nhận |
| Coi lệnh xóa ở nguồn đã xử lý toàn bộ | Dữ liệu còn trong hệ thống đối tác/bản sao | Truy recipient register, theo dõi xác nhận và backup |
| Không cập nhật khi đối tác đổi nhà thầu phụ | Sơ đồ và rủi ro trở nên sai lệch | Quản lý thay đổi và rà soát định kỳ |
| Không ghi điểm chưa xác minh | Inventory trông hoàn chỉnh nhưng không đáng tin | Gắn `needs_review`, owner và thời hạn xử lý |

## 15. Checklist khi đưa data map vào vận hành

- [ ] Mọi dataset có nhãn nhạy cảm, owner và mục đích sử dụng.
- [ ] Bên nhận nội bộ, đối tác và người có quyền truy cập được xác định đúng theo hoạt động.
- [ ] Mỗi luồng có `flow_id`, source, destination, recipient và loại dữ liệu được chuyển.
- [ ] Trường, bản ghi và khoảng thời gian được giới hạn theo nhu cầu của bên nhận.
- [ ] Bản đồ bao phủ queue, log, warehouse, export, test, backup và bản sao khi có dữ liệu.
- [ ] Có dữ liệu về bên nhận tiếp theo hoặc trạng thái cần xác minh.
- [ ] Mỗi bên nhận có owner, chính sách/thỏa thuận tham chiếu và điều kiện thay đổi.
- [ ] Payload được bảo vệ khi truyền; cấp quyền và kiểm tra đối tượng nhận đúng phạm vi.
- [ ] Người xem trong hệ thống nhận được phân quyền phù hợp và có audit metadata.
- [ ] Luồng mới hoặc trường mới không tự được chia sẻ khi thay schema/endpoint.
- [ ] Retention/xóa được gắn với nơi nhận và có cơ chế đối soát kết quả.
- [ ] Những vị trí và trách nhiệm chưa xác minh có người phụ trách xử lý.
- [ ] Recipient register và data flow được rà soát khi thay mục đích, đối tác, vùng xử lý hoặc hệ thống.

**Điểm cần ghi nhớ:** Data map phải mô tả **ai thực sự nhận dữ liệu, nhận phần nào, qua đường nào, cho mục đích gì, có chuyển tiếp hay lưu bản sao không và khi nào việc xử lý kết thúc**. Phân loại giúp nhận diện mức độ bảo vệ; tối thiểu hóa giới hạn payload; còn kiểm soát quyền, masking, mã hóa, hợp đồng/chính sách và retention biến bản đồ bên nhận thành biện pháp bảo vệ thực tế.

