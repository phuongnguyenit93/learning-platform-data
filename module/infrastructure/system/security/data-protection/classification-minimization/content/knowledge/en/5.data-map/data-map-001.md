# Bản đồ hệ thống: vẽ data map phục vụ phân loại và tối thiểu hóa dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **bản đồ hệ thống (system map)** trong quản trị dữ liệu và phân biệt với sơ đồ kiến trúc, kiểm kê dữ liệu, bản đồ luồng dữ liệu và data lineage.
2. Xác định các hệ thống tạo, thu thập, xử lý, lưu trữ, truyền, sao lưu và xóa dữ liệu trong phạm vi một nghiệp vụ.
3. Vẽ các **nút hệ thống**, **luồng dữ liệu có hướng**, **ranh giới tin cậy**, **bên nhận**, **môi trường triển khai** và **điểm kiểm soát** trên một bản đồ có thể kiểm chứng.
4. Liên kết mỗi hệ thống và luồng với **mục đích xử lý**, **phân loại nhạy cảm**, **nhãn dữ liệu**, **tính cần thiết**, **quyền truy cập**, **masking**, **retention** và **xóa**.
5. Phát hiện khoảng trống như log chứa dữ liệu nhạy cảm, bản sao không được kiểm kê, luồng chia sẻ thừa, dữ liệu thật trong môi trường kiểm thử hoặc đường xóa không đầy đủ.
6. Thiết lập cách duy trì bản đồ khi xuất hiện dịch vụ, API, nhà cung cấp, trường dữ liệu, mục đích hoặc môi trường mới.

> **Bản đồ hệ thống trả lời:** Dữ liệu đi qua **những hệ thống nào**, từ đâu đến đâu, vì sao đi qua đó, tồn tại ở đâu và ai chịu trách nhiệm bảo vệ nó?

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đây là một hiện vật thiết kế để tổ chức nhìn thấy toàn bộ vòng đời dữ liệu. Khi có bản đồ đáng tin cậy, nhóm triển khai có thể phân loại và gắn nhãn dữ liệu đúng nơi, giới hạn thu thập/chia sẻ, thiết kế masking, xác lập thời hạn lưu, kiểm soát log, bản sao, dữ liệu thử và kiểm tra tác động của yêu cầu xóa.

## 1. Bản đồ hệ thống là gì?

**System map** là mô hình mô tả **các hệ thống liên quan tới một phạm vi nghiệp vụ và quan hệ trao đổi dữ liệu giữa chúng**. Một hệ thống trong bản đồ có thể là ứng dụng, API, microservice, cơ sở dữ liệu, bộ xử lý hàng đợi, công cụ phân tích, kho lưu trữ, bộ quan sát, nhà cung cấp bên ngoài hoặc nền tảng sao lưu.

Với bảo vệ dữ liệu, chỉ vẽ biểu tượng và mũi tên kết nối chưa đủ. Mỗi nút và mỗi cạnh cần đi kèm thông tin quản trị cần thiết để trả lời:

- **Nguồn:** Ai tạo hoặc cung cấp dữ liệu?
- **Đích:** Dữ liệu được chuyển tới hệ thống, bộ phận hay nhà cung cấp nào?
- **Nội dung:** Trường, loại dữ liệu, độ nhạy và lượng dữ liệu đi qua?
- **Mục đích:** Đích cần dữ liệu để tạo ra kết quả gì?
- **Xử lý:** Chỉ đọc, lưu, biến đổi, tổng hợp, sao chép, xuất hay xóa?
- **Tin cậy:** Luồng có vượt biên môi trường, tổ chức, mạng hoặc vùng quyền không?
- **Bảo vệ:** Mã hóa truyền/lưu, xác thực, phân quyền, masking, giám sát, retention và xóa ở đâu?
- **Sở hữu:** Ai chịu trách nhiệm xác minh thông tin và cập nhật khi thay đổi?

Một bản đồ hệ thống tốt giúp trả lời câu hỏi rất thực tế: **nếu phải ngừng dùng hoặc xóa một trường dữ liệu, cần thay đổi và kiểm tra những hệ thống nào?**

### 1.1. Phân biệt bốn loại hiện vật gần nhau

| Hiện vật | Trọng tâm | Câu hỏi điển hình | Quan hệ với system map |
|---|---|---|---|
| **System map** | Các hệ thống và quan hệ truyền/nhận dữ liệu | Hệ thống nào xử lý dữ liệu, qua ranh giới nào? | Khung tổng thể về nút và luồng |
| **Data inventory / data catalog** | Tài sản, trường, owner, phân loại và metadata | Có những dữ liệu nào, lưu ở đâu, ai sở hữu? | Bổ sung chi tiết vào từng nút |
| **Data flow map / DFD** | Luồng, thao tác, kho dữ liệu và tác nhân | Một yêu cầu đi qua các bước nào? | Cụ thể hóa các cạnh và thao tác |
| **Data lineage** | Nguồn gốc và biến đổi dữ liệu đầu vào/đầu ra | Trường trong báo cáo bắt nguồn từ đâu? | Theo vết dữ liệu qua nhiều nút |
| **Deployment/network diagram** | Máy chủ, subnet, vùng mạng, hạ tầng | Dịch vụ nằm ở đâu và kết nối thế nào? | Xác định ranh giới kỹ thuật và điểm kiểm soát |

Không cần tạo bốn sơ đồ tách biệt cho mọi dự án. Có thể dùng **một bản đồ tổng quan và bảng metadata liên kết** rồi bổ sung góc nhìn phù hợp. Điểm quan trọng là các hiện vật không đưa ra kết luận mâu thuẫn nhau.

**Ví dụ:** sơ đồ hệ thống cho thấy Order Service gửi dữ liệu sang Analytics. Catalog cho biết trường nào được phân loại CONFIDENTIAL; lineage cho biết bảng báo cáo lấy thông tin từ cột nào; bảng luồng chỉ rõ Analytics nhận dữ liệu tổng hợp hay địa chỉ bản rõ.

## 2. Xác định phạm vi trước khi vẽ

Một data map không có ranh giới dễ rơi vào hai thái cực: quá tổng quát để dùng hoặc quá chi tiết và không thể duy trì.

Bắt đầu bằng **đơn vị nghiệp vụ và mục đích**:

- Nghiệp vụ: đặt hàng, giao hàng, thanh toán, hỗ trợ đơn, báo cáo vận hành.
- Điểm bắt đầu: người dùng nhập dữ liệu, hệ thống bên ngoài gửi sự kiện, job nội bộ phát sinh dữ liệu.
- Điểm kết thúc: hoàn tất nghiệp vụ, chia sẻ sang bên nhận, lưu trữ dài hạn, hết thời hạn và xóa.
- Môi trường: production, staging, development, analytics, backup/restore, môi trường của đối tác.
- Ranh giới tổ chức: dịch vụ nội bộ, nhóm khác trong tổ chức, đơn vị xử lý bên ngoài.
- Loại dữ liệu trọng tâm: thông tin liên hệ, địa chỉ, lịch sử giao dịch, thông tin xác thực, dữ liệu suy luận, dữ liệu nhạy cảm.
- Độ chi tiết: hệ thống/dịch vụ ở bản đồ tổng, endpoint/topic/table ở bảng đi kèm hoặc bản đồ phụ.

### 2.1. Mẫu mô tả phạm vi

| Thuộc tính | Giá trị minh họa |
|---|---|
| Map ID | MAP-ORDER-LIFECYCLE-EXAMPLE |
| Mục tiêu | Tìm toàn bộ nơi dữ liệu đơn hàng được thu, sử dụng, sao chép, chia sẻ và xóa |
| Mục đích xử lý | ORDER_FULFILLMENT, DELIVERY, PAYMENT_CONFIRMATION, SUPPORT, OPERATIONS_REPORT |
| Hệ thống trong phạm vi | Ứng dụng khách hàng, API, Order Service, database, queue, dịch vụ giao hàng, phân tích, log, backup, test |
| Bên ngoài tổ chức | Đối tác giao hàng, nhà cung cấp thanh toán theo tích hợp |
| Dữ liệu quan trọng | order_id, shipping_address, contact_channel, order_items, payment_reference |
| Môi trường | Production và những nơi tạo bản sao cho backup, báo cáo, kiểm thử |
| Chủ sở hữu | Order Data Owner cùng các system owner |
| Tiêu chí hoàn thành | Không còn cạnh truyền dữ liệu quan trọng thiếu đích, purpose, nhóm trường, owner hoặc chính sách |

**Không giả định mọi hệ thống đều nằm trong một tài khoản cloud.** Một luồng có thể đi qua SaaS, dịch vụ email, đối tác giao nhận, bảng tính xuất thủ công hoặc máy của nhân viên. Các điểm này cần được đưa vào phạm vi khi thực tế có dữ liệu.

### 2.2. Chọn mức trừu tượng hợp lý

**Bản đồ cấp 0:** các vùng lớn như người dùng, nền tảng nghiệp vụ, đối tác, analytics và lưu trữ.

**Bản đồ cấp 1:** dịch vụ cụ thể như API Gateway, Order Service, Fulfillment Integration, Order Database, Event Bus, Observability, Backup.

**Bản đồ cấp 2:** luồng cho loại dữ liệu/điểm nhạy cảm, có thể tới mức endpoint, event topic, table, column và job.

Nên có một bản tổng thể dễ đọc và **tham chiếu bằng ID** đến các bảng chi tiết. Một hình vẽ có hàng trăm cột dữ liệu sẽ khó review; một hình chỉ có ba ô lớn thì khó đánh giá phân loại và data minimization.

## 3. Những thành phần bắt buộc của system map

### 3.1. Nút: những nơi xử lý hoặc giữ dữ liệu

| Loại nút | Ví dụ | Metadata tối thiểu |
|---|---|---|
| **Data subject/source** | Người mua, nhân viên, thiết bị, hệ thống ngoài | Loại nguồn, cách thu, phạm vi dữ liệu |
| **Entry point** | Web/mobile app, API gateway, form upload | Trường tiếp nhận, xác thực, validation |
| **Processing service** | Order Service, Billing, Fraud Check | Purpose, thao tác, owner, điều kiện truy cập |
| **Data store** | RDBMS, object storage, cache | Asset/table, classification, vị trí, retention |
| **Message/movement** | Queue, event bus, ETL, file export | Payload, bên nhận, thời hạn tồn tại, retry/DLQ |
| **Analytics/AI** | Data warehouse, BI, model pipeline | Dữ liệu đầu vào/đầu ra, nguy cơ tái nhận diện, quyền |
| **Observability** | Log/APM/trace | Trường có thể ghi, redaction, quyền xem, TTL |
| **Backup/restore** | Snapshot, archive | Chu kỳ sao lưu, hạn giữ, key, phục hồi và xử lý xóa |
| **External recipient** | Đối tác giao hàng, SaaS | Dữ liệu tối thiểu được nhận, mục đích, điều kiện chia sẻ |
| **Non-production** | Staging, development, test | Nguồn test data, quyền, xóa sau kiểm thử |

Một hệ thống không lưu dữ liệu vẫn cần trên bản đồ nếu **đọc, biến đổi, chuyển tiếp hoặc ghi log** dữ liệu. Một dịch vụ không lưu database nhưng chuyển email cá nhân cho nhà cung cấp bên ngoài vẫn là điểm xử lý trọng yếu.

### 3.2. Cạnh: luồng có hướng

Mỗi mũi tên cần ít nhất **source ID → destination ID**, tên luồng và hướng. Nếu có chiều phản hồi chứa dữ liệu, biểu diễn **một cạnh riêng**.

Thông tin nên ghi:

| Thuộc tính cạnh | Ý nghĩa |
|---|---|
| edge_id | Định danh duy nhất của luồng |
| source / destination | Hệ thống gửi và nhận |
| transport / trigger | HTTPS API, event, batch, file export; khi nào truyền |
| data_categories / fields | Trường hoặc loại dữ liệu đi qua |
| purpose_id | Đích cần dữ liệu cho mục đích gì |
| operation | READ, WRITE, TRANSFORM, EXPORT, DELETE... |
| classification | Mức nhạy cảm của payload hoặc nguồn |
| recipient_scope | Bên nhận, nhóm tài khoản/role được phép |
| controls | Authentication, encryption, allowlist, masking, audit |
| storage / retention | Đích có lưu bản sao không; hạn giữ và cơ chế xóa |
| owner / evidence | Ai xác nhận; dựa trên hợp đồng API, code, log cấu hình nào |
| review_state | VERIFIED, UNVERIFIED, NEEDS_REVIEW... |

**Không dùng mũi tên “API” trống nội dung**. Hai dịch vụ có thể gọi nhau bằng API nhưng một luồng chỉ mang mã đơn, luồng khác mang địa chỉ và số điện thoại. Nếu gộp lại, sẽ rất khó kiểm tra dữ liệu thừa.

### 3.3. Ranh giới tin cậy và môi trường

Đánh dấu nơi dữ liệu vượt ranh giới:

- Từ **thiết bị/khách hàng** vào backend của tổ chức.
- Từ **dịch vụ nghiệp vụ** sang kho dữ liệu hoặc nhóm vận hành.
- Từ **production** sang analytics, test hoặc môi trường khác.
- Từ **tổ chức** sang đối tác hoặc nhà cung cấp SaaS.
- Từ **vùng quyền hẹp** sang nền tảng logging, hỗ trợ, xuất file.
- Từ **trạng thái mã hóa** sang vùng giải mã hoặc nơi có khóa.

Ranh giới không nhất thiết là firewall. Có thể là ranh giới **quyền, quản trị, hợp đồng, mục đích hoặc môi trường**. Cần ghi ai kiểm soát truy cập, dữ liệu nào đi qua, nơi lưu và các biện pháp bảo vệ tương ứng.

## 4. Ví dụ bản đồ hệ thống bán hàng

Giả sử một nền tảng thương mại điện tử có khách mua sản phẩm vật lý, ứng dụng, backend, dịch vụ giao hàng và báo cáo nội bộ. Sơ đồ sau là **kiến trúc giả định phục vụ học tập**, không mô tả hệ thống production thực tế.

~~~mermaid
flowchart LR
    U["Khách hàng"] -->|"Thông tin đơn và nơi nhận"| A["Web/Mobile"]
    subgraph PROD["Vùng production - tổ chức"]
        G["API Gateway"]
        O["Order Service"]
        DB[("Order Database")]
        Q["Event Bus / Queue"]
        F["Fulfillment Integration"]
        P["Payment Adapter"]
        L["Log / Trace"]
        B[("Backup Storage")]
        T["ETL / Aggregation"]
    end
    subgraph EXT["Bên ngoài tổ chức"]
        SHIP["Đối tác giao hàng"]
        PAY["Nhà cung cấp thanh toán"]
    end
    subgraph DATA["Vùng báo cáo"]
        DW[("Warehouse / BI")]
    end
    subgraph NONPROD["Non-production"]
        GEN["Test Data Generator"]
        TEST[("Dữ liệu test tổng hợp")]
    end
    A -->|"Request được kiểm tra"| G
    G --> O
    O -->|"Đọc/ghi dữ liệu đơn"| DB
    O -->|"Sự kiện tối thiểu"| Q
    Q --> F
    F -->|"Thông tin giao đơn cần thiết"| SHIP
    O -->|"Mã tham chiếu thanh toán"| P
    P --> PAY
    P -->|"Kết quả thanh toán"| O
    O -->|"Metadata lỗi, không chứa bí mật"| L
    DB -->|"Bản sao có kiểm soát"| B
    DB -->|"Chỉ trường cần để tổng hợp"| T
    T -->|"Kết quả đã đánh giá rủi ro"| DW
    GEN -->|"Sinh bộ dữ liệu thử theo kịch bản"| TEST
~~~

**Chú ý sơ đồ:** Các mũi tên mô tả đường đi dự kiến. Hình không chứng minh hệ thống thực tế đã đáp ứng yêu cầu an toàn. Trong triển khai, cần kiểm chứng bằng API contract, event schema, cấu hình queue, quyền kho dữ liệu, luồng sao lưu và dấu vết truyền dữ liệu.

Trong ví dụ này:

1. **A → G → O:** luồng thu dữ liệu từ người mua; cần validation và giới hạn trường ngay ở boundary.
2. **O → DB:** dữ liệu đơn được lưu cho các mục đích và thời hạn đã định; cột email/địa chỉ có thể có nhãn nhạy cảm.
3. **O → Q → F → SHIP:** chỉ mang thông tin cần để giao đơn, không xuất toàn bộ hồ sơ khách hàng.
4. **O → P → PAY:** truyền dữ liệu thanh toán theo hợp đồng tích hợp; không mặc định lưu thông tin thẻ nhạy cảm trong Order Service.
5. **O → L:** log kỹ thuật cần thiết, tránh sao chép request body và secret.
6. **DB → B:** bản sao lưu thừa hưởng yêu cầu bảo vệ và cần quy trình giữ/xóa/khôi phục.
7. **DB → T → DW:** tổng hợp ở khu vực được phép, giảm độ chi tiết trước khi đưa báo cáo tới bên nhận.
8. **TEST:** môi trường thử dùng bộ dữ liệu tổng hợp phù hợp; nếu có ngoại lệ dùng production data, phải được kiểm kê và phê duyệt riêng.

**GEN → TEST** minh họa việc tạo bộ dữ liệu thử độc lập theo kịch bản. Khi triển khai thật, cần ghi rõ nguồn test data, phạm vi dữ liệu được sinh, người sở hữu và cách xóa. Nếu có ngoại lệ đưa dữ liệu production vào test, phải bổ sung đúng cạnh luồng thực tế và kiểm soát riêng.

## 5. Chuyển hình vẽ thành bảng kiểm kê hệ thống

Hình giúp hiểu quan hệ; bảng giúp truy vấn, đối chiếu và tự động hóa. Mỗi nút trong hình nên có system ID ổn định.

| System ID | Hệ thống | Vai trò | Dữ liệu liên quan | Khu vực | Kiểm soát cần làm rõ |
|---|---|---|---|---|---|
| SYS-APP | Web/Mobile | Thu theo thao tác người dùng | Thông tin giỏ và đơn | Thiết bị bên ngoài | Không thu ngầm trường không cần, kiểm tra đầu vào |
| SYS-ORDER | Order Service | Xử lý đơn | Mã đơn, hàng, nơi nhận, trạng thái | Production | AuthN/AuthZ, mục đích, audit, hạn chế export |
| SYS-DB | Order Database | Lưu dữ liệu đơn | Transaction, Personal Contact/Location | Production data | Nhãn cột, quyền, mã hóa, retention |
| SYS-EVENT | Event Bus | Trung chuyển sự kiện | Chỉ các trường event đã duyệt | Production | Schema, ACL, TTL, DLQ và log |
| SYS-FUL | Fulfillment Integration | Tạo yêu cầu giao hàng | Mã đơn, nơi nhận, liên hệ cần thiết | Production | Field allowlist, mục đích và bên nhận |
| SYS-SHIP | Delivery Partner | Thực hiện giao đơn | Payload giao nhận tối thiểu | External | Hợp đồng chia sẻ, giới hạn sử dụng và retention |
| SYS-PAY | Payment Adapter/Provider | Xử lý/đối chiếu thanh toán | Tham chiếu, kết quả giao dịch theo hợp đồng | Mixed | Giới hạn dữ liệu thanh toán, bí mật kết nối |
| SYS-LOG | Logging/Tracing | Chẩn đoán vận hành | Route, status, trace ID | Observability | Redaction, TTL, quyền xem |
| SYS-BACKUP | Backup Storage | Phục hồi | Bản chụp dữ liệu đơn | Backup zone | Mã hóa, vòng đời, phục hồi, xử lý xóa |
| SYS-ETL | Aggregation Pipeline | Xử lý báo cáo | Trường cần tổng hợp | Production analytics boundary | Projection, tái nhận diện, quyền |
| SYS-BI | Warehouse/BI | Cung cấp báo cáo | Aggregate, metrics | Analytics | Nhãn tập dẫn xuất, access, retention |
| SYS-TEST | Test Data Generator | Tạo dữ liệu kiểm thử | Dữ liệu giả có đặc tính cần test | Non-production | Không lấy production mặc định, dọn dữ liệu |

**Không suy ra chủ sở hữu chỉ từ tên hệ thống.** System owner và data owner có thể khác nhau. Ví dụ đội vận hành hạ tầng chịu trách nhiệm backup, còn data owner quyết định chính sách giữ dữ liệu nguồn theo mục đích và nghĩa vụ.

### 5.1. Bảng luồng dữ liệu có hướng

| Flow ID | Từ → đến | Trường hoặc loại dữ liệu | Mục đích | Điều cần xác minh |
|---|---|---|---|---|
| FLOW-01 | App → Order API | Items, fulfillment_method, trường giao khi cần | ORDER_PLACEMENT | API reject hoặc không lưu field ngoài hợp đồng |
| FLOW-02 | Order → DB | Order ID, items, thông tin giao cần thiết | ORDER_FULFILLMENT | Phân loại/nhãn theo cột, retention |
| FLOW-03 | Order → Event Bus | Order ID, fulfillment state | FULFILLMENT_EVENT | Sự kiện không vô tình mang customer object nguyên vẹn |
| FLOW-04 | Event → Fulfillment → Partner | Mã đơn tham chiếu, nơi giao, kênh liên hệ cần | PHYSICAL_DELIVERY | Đích được phép, đường truyền và bản sao |
| FLOW-05 | Order → Payment | Tham chiếu và dữ liệu đúng hợp đồng | PAYMENT_CONFIRMATION | Không rò bí mật, ranh giới dữ liệu thanh toán |
| FLOW-06 | Order → Log | Metadata kỹ thuật cần cho chẩn đoán | OPERATIONS_OBSERVABILITY | Không chứa địa chỉ, token, request body |
| FLOW-07 | DB → Backup | Bản sao các phần dữ liệu được sao lưu | DISASTER_RECOVERY | Access, encryption, retention, restore |
| FLOW-08 | DB → Aggregator → BI | Giá trị cần cho phép tổng hợp và kết quả | OPERATIONS_REPORTING | Không xuất bản rõ cho báo cáo chỉ cần thống kê |

Mỗi flow cần liên kết được tới **mã hợp đồng kỹ thuật** (API, event schema hoặc job), phân loại của payload, chủ sở hữu và bằng chứng kiểm chứng. Bảng ở trên là phiên bản rút gọn để dễ học.

## 6. Gắn classification và data labeling vào bản đồ

Một bản đồ phục vụ bảo vệ dữ liệu phải nối được **hệ thống/cạnh** với **tài sản dữ liệu và nhãn**. Chỉ tô màu database là “Sensitive” vẫn thiếu mức chi tiết để kiểm soát từng mục đích.

### 6.1. Phân loại ở đâu?

Có thể phân loại ở nhiều mức, tùy quy mô và khả năng công cụ:

- **Mức hệ thống:** một kho chứa dữ liệu nhạy cảm cần biện pháp bảo vệ tương ứng.
- **Mức dataset/table:** ví dụ bảng đơn hàng chứa dữ liệu khách hàng.
- **Mức cột/trường:** email và địa chỉ giao cần masking theo vai trò.
- **Mức bản ghi:** dữ liệu thuộc khách hàng/đơn khác nhau cần kiểm soát theo quyền.
- **Mức payload/luồng:** event gửi ra ngoài có thể chỉ chứa mã tham chiếu hoặc bản rõ nhạy cảm.
- **Mức dữ liệu dẫn xuất:** kết quả tổng hợp hoặc kết hợp nguồn có rủi ro riêng.

Một hệ thống có thể chứa dữ liệu ở nhiều mức phân loại. **Đánh giá mức bảo vệ của hệ thống** thường phải xét các tài sản nhạy cảm nhất có thể bị truy cập qua nó, trong khi quyền từng cột vẫn cần quyết định chi tiết.

### 6.2. Ví dụ gắn metadata

~~~yaml
system_id: SYS-DB
asset_id: sales.orders.shipping_address
asset_type: COLUMN
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
source_purpose: PHYSICAL_DELIVERY
data_owner: order_data_owner
allowed_operations:
  - READ_FOR_ASSIGNED_DELIVERY
  - UPDATE_BY_APPROVED_ORDER_FLOW
retention_policy_id: RET_ORDER_DELIVERY_V1
label_state: APPROVED
lineage:
  produced_by: FLOW-02
  consumed_by:
    - FLOW-04
    - FLOW-08_CONTROLLED_DERIVATION
~~~

Đây là ví dụ **schema minh họa**, không phải cấu trúc YAML quy định chung. Các giá trị purpose, owner, sensitivity, operation và policy ID phải được định nghĩa thống nhất. Không đưa **địa chỉ hoặc email thật** vào metadata nhãn; chỉ lưu tham chiếu tới asset và quyết định bảo vệ.

**Data labeling không tự áp dụng masking, quyền hay xóa.** Phải có hệ thống thực thi sử dụng nhãn cùng danh tính, purpose, operation, environment và chính sách hiệu lực.

### 6.3. Mức bảo vệ thay đổi khi biến đổi dữ liệu

Ví dụ ETL chuyển địa chỉ giao thành **vùng giao** và tổng số đơn theo tuần. Dataset tổng hợp có thể có rủi ro thấp hơn địa chỉ bản rõ, nhưng không tự động thành PUBLIC. Nếu nhóm quá nhỏ hoặc có dữ liệu bên ngoài giúp tái nhận diện, báo cáo vẫn cần bảo vệ.

Do đó bản đồ phải thể hiện **điểm biến đổi** và **đánh giá phân loại ở đầu ra**. Lineage giúp truy tìm nguồn; kết quả phân loại và điều kiện chia sẻ của tập dẫn xuất cần được xác nhận riêng.

## 7. Dùng system map để thực thi data minimization

Tại mỗi **cạnh chuyển dữ liệu**, hỏi: bên nhận có cần tất cả những trường được gửi không?

| Luồng | Phương án gửi quá nhiều | Phương án giảm dữ liệu |
|---|---|---|
| App → Checkout | Yêu cầu mọi người nhập địa chỉ và ngày sinh từ lúc tạo tài khoản | Thu địa chỉ khi chọn giao tận nơi; xem xét xác minh tuổi riêng nếu có nhu cầu |
| Order → Fulfillment | Chuyển toàn bộ hồ sơ khách hàng | Chỉ gửi thông tin đủ để giao đúng đơn |
| Order → Payment | Chuyển cả giỏ hàng, địa chỉ, ghi chú hỗ trợ khi không cần | Dùng tham chiếu giao dịch và trường mà nhà cung cấp thực sự yêu cầu |
| Order → Analytics | Sao chép toàn bộ bảng orders có email và địa chỉ | Tổng hợp ở boundary được kiểm soát; xuất kết quả đã đánh giá |
| App/Order → Logs | Ghi request body, token và thông tin liên hệ | Ghi route, mã lỗi, trace ID và metadata cần cho mục đích chẩn đoán |
| Production → Test | Copy database production mỗi ngày | Tạo dữ liệu tổng hợp/tổng hợp nhân tạo theo trường hợp test |
| Database → Backup | Giữ bản sao vô hạn, quyền rộng | Chu kỳ sao lưu/retention và quyền phục hồi được phê duyệt |

Việc giảm dữ liệu trên cạnh không có nghĩa xóa dữ liệu nguồn ngay lập tức: hệ thống nguồn có thể còn mục đích hợp lệ để lưu. Cần tách quyết định **thu**, **sử dụng**, **truyền**, **hiển thị** và **lưu giữ**.

### 7.1. Necessary data theo từng luồng

Đối với FLOW-04 (Order → Delivery Partner):

1. Mục đích: giao một kiện hàng.
2. Kết quả: đối tác nhận đủ thông tin để giao và báo trạng thái.
3. Dữ liệu có thể cần: mã tham chiếu kiện, địa điểm giao, hướng dẫn giao, kênh liên hệ phù hợp.
4. Dữ liệu không tự động cần: ngày sinh, toàn bộ lịch sử đặt hàng, thông tin thanh toán đầy đủ, ghi chú hỗ trợ không liên quan.
5. Điều kiện: chỉ đơn thuộc đối tác được giao, trong khoảng thời gian xử lý đơn.
6. Kiểm soát: field allowlist, danh tính bên nhận, hợp đồng chia sẻ, mã hóa đường truyền, audit và quy trình kết thúc lưu giữ.

Bài tập tối thiểu hóa quan trọng nhất là **kiểm tra payload thực**, vì service có thể gửi nhiều hơn thiết kế khi lập trình viên tái sử dụng một DTO chứa toàn bộ customer profile.

### 7.2. Cặp mục đích — bên nhận — dữ liệu

Một cách mô hình hóa là ghi mỗi luồng như quan hệ:

**(asset, purpose, operation, recipient, environment) → allowed fields + required controls**

Ví dụ:

~~~text
(asset = sales.orders)
purpose = OPERATIONS_REPORTING
operation = READ_AGGREGATE
recipient = analytics_service
environment = PROD_ANALYTICS

allowed_output = [
  reporting_day,
  product_group,
  order_count
]

excluded_from_output = [
  customer_email,
  shipping_address,
  authentication_token
]
~~~

Nếu purpose hoặc recipient đổi, **đánh giá lại necessity và các giới hạn**. Không dùng nhãn **internal** chung để suy rằng mọi hệ thống trong tổ chức đều được nhận mọi trường.

## 8. Phân tích ranh giới tin cậy và điểm kiểm soát

Để chuyển bản đồ thành chính sách, xác định nơi dữ liệu vượt ranh giới và chủ thể có khả năng kiểm soát.

| Ranh giới | Rủi ro thường gặp | Kiểm soát cần xem xét |
|---|---|---|
| User → API | Input dư, dữ liệu giả mạo, upload chứa thông tin thừa | Validation, field allowlist, authentication, giới hạn log |
| Service → DB | Truy cập vượt vai trò, ghi trường không cần | Quyền theo tác vụ, bảo vệ cột/bản ghi, audit |
| Service → Event Bus | DTO quá rộng, sự kiện tồn tại lâu, DLQ chứa bản rõ | Schema version, producer/consumer ACL, TTL, redaction |
| Internal → External | Chia sẻ quá mục đích, khó kiểm soát bản sao | Hợp đồng, projection, quyền, đường truyền, bằng chứng |
| Operational → Analytics | Truy cập bản rõ không cần, tái nhận diện | Tổng hợp, kiểm soát truy vấn, review dataset dẫn xuất |
| Production → Non-production | Bản sao dữ liệu khách hàng thật sang nơi quyền rộng | Synthetic data mặc định, ngoại lệ có kiểm soát |
| Online store → Backup | Dữ liệu hết hạn còn trong snapshot | Mã hóa, retention, quyền restore, reconciliation |
| Runtime → Log/APM | Token, địa chỉ hoặc payload lọt vào log | Redaction, sampling phù hợp, TTL, phân quyền |

**Ví dụ đường vòng:** API đã masking email khi trả về giao diện, nhưng bảng orders lại có export SQL dành cho phân tích không áp chính sách tương ứng. System map phải biểu diễn đường **DB → export/warehouse**, không chỉ đường **API → UI**. Khi đó mới phát hiện cần kiểm soát ở điểm khác.

### 8.1. Nhận diện “shadow data flow”

Các luồng ẩn phổ biến:

- Debug logger ghi toàn bộ request/response.
- Hệ thống APM hoặc công cụ crash reporting thu dữ liệu trong exception.
- Queue có **dead-letter queue** chứa payload lỗi.
- Nhân viên xuất CSV rồi chuyển qua email hoặc kho chia sẻ.
- Cơ chế retry ghi bản sao trong object storage.
- Snapshot database tự động lưu nhiều vùng.
- Notebook phân tích giữ dữ liệu tải về từ warehouse.
- Công cụ hỗ trợ khách hàng hoặc SaaS đồng bộ profile mặc định.
- Môi trường staging được khôi phục từ production để điều tra bug.

Không phải hệ thống nào cũng có những đường này. Cần **xác minh** và ghi chúng khi tồn tại; không điền giả định thành dữ kiện production.

## 9. Tạo bản đồ từ bằng chứng thực tế

Bản đồ được dựng từ phỏng vấn chỉ là điểm khởi đầu. Cần kiểm chứng với cả thông tin thiết kế và dấu vết thực thi được phép.

### Bước 1 — Thu thập danh sách hệ thống thuộc phạm vi

Lập các system ID và owner. Hỏi ai vận hành, nơi nào chạy, service account nào truy cập, ai là bên nhận, dữ liệu có đi sang SaaS hoặc thiết bị nhân viên không.

### Bước 2 — Liệt kê các tài sản và nhóm dữ liệu

Với từng nút, xác định table, object, topic, endpoint, report, log index, backup set, test dataset và nơi lưu liên quan. Gắn nhãn loại dữ liệu, mức nhạy cảm và mục đích hiện tại nếu đã được duyệt.

### Bước 3 — Lần theo từng nghiệp vụ

Đi từ **nguồn dữ liệu tới nơi xử lý và điểm kết thúc**. Chú ý các hoạt động bất đồng bộ: event, retry, batch, webhook, file xuất, ETL. Vẽ cả luồng trả về nếu payload mang thông tin cần bảo vệ.

### Bước 4 — Kiểm chứng luồng và payload

Các nguồn bằng chứng hữu ích bao gồm:

- API contract hoặc schema của endpoint.
- Event schema, topic/subscriber, cấu hình hàng đợi.
- Quyền của service account, IAM và truy cập database.
- Cấu hình replication, backup, ETL và warehouse.
- Thiết lập logging/observability, redaction, retention.
- Quy trình xuất dữ liệu hoặc tích hợp đối tác đã được phê duyệt.
- Kiểm tra mẫu payload có kiểm soát, đã loại bỏ giá trị nhạy cảm khi ghi nhận bằng chứng.

**Hạn chế đưa dữ liệu thật vào tài liệu bản đồ**. Lưu kiểu trường, danh mục và tham chiếu, không lưu token hoặc thông tin khách hàng nguyên văn.

### Bước 5 — Gắn mục đích và kiểm tra tính cần thiết

Với từng luồng, mô tả đầu ra cụ thể và kiểm tra từng nhóm trường. Nếu một bên nhận chỉ cần số liệu tổng hợp, đừng truyền bản ghi chi tiết. Nếu nguồn không có purpose ID hoặc thiếu phê duyệt, đánh dấu **NEEDS_REVIEW** thay vì tự gán APPROVED.

### Bước 6 — Xác định lưu giữ, bản sao và xóa

Kiểm tra nơi dữ liệu **tồn tại lâu hơn request**: database, queue, cache, logs, warehouse, exports, backups, test environment. Nối mỗi nơi với retention policy, cách xóa và yêu cầu phục hồi liên quan.

### Bước 7 — Đánh dấu chất lượng chứng cứ và người xác nhận

Phân biệt:

- **DISCOVERED:** phát hiện hệ thống/luồng.
- **DOCUMENTED:** có mô tả và owner.
- **VERIFIED:** đã đối chiếu bằng chứng thực tế phù hợp.
- **NEEDS_REVIEW:** thiếu thông tin hoặc có sai lệch.
- **RETIRED:** không còn hoạt động; cần xác nhận dữ liệu tồn dư.

Không dùng trạng thái **VERIFIED** nếu chỉ có sơ đồ cũ hoặc phỏng vấn chưa kiểm tra. Mỗi cạnh quan trọng cần ngày review, nguồn chứng cứ và hệ thống chịu trách nhiệm.

### Bước 8 — Công bố bản đồ như một hiện vật có phiên bản

Duy trì phiên bản bản đồ, người duyệt, phạm vi, ngày hiệu lực và mốc rà soát. Liên kết với yêu cầu thay đổi kiến trúc/API và quy trình onboarding đối tác để nhận diện luồng mới.

## 10. Biểu diễn bản đồ ở dạng máy đọc được

Mermaid hoặc hình vẽ thích hợp cho người đọc; metadata có cấu trúc hỗ trợ tìm kiếm và tự động phát hiện luồng chưa có owner, purpose hoặc retention.

Ví dụ tối giản:

~~~yaml
map_id: MAP-ORDER-LIFECYCLE-EXAMPLE
version: "1.0"
scope: "Đặt và giao đơn hàng vật lý"
systems:
  - id: SYS-ORDER
    name: Order Service
    environment: production
    owner: order_platform_team
  - id: SYS-FUL
    name: Fulfillment Integration
    environment: production
    owner: logistics_integration_team
  - id: SYS-SHIP
    name: Approved Delivery Partner
    environment: external
    owner: logistics_vendor_manager
flows:
  - id: FLOW-04A
    from: SYS-ORDER
    to: SYS-FUL
    purpose_id: PHYSICAL_DELIVERY
    data_categories: [ORDER_REFERENCE, DELIVERY_LOCATION]
    allowed_fields:
      - order_reference
      - delivery_address_when_home_delivery
    classification: CONFIDENTIAL
    review_state: VERIFIED
  - id: FLOW-04B
    from: SYS-FUL
    to: SYS-SHIP
    purpose_id: PHYSICAL_DELIVERY
    data_categories: [ORDER_REFERENCE, DELIVERY_LOCATION]
    approved_recipient: true
    sharing_policy_id: SHARE_DELIVERY_V1
    retention_policy_id: RET_PARTNER_DELIVERY_V1
    review_state: NEEDS_REVIEW
~~~

Đây là **metadata minh họa**. Giá trị **approved_recipient: true** chỉ có ý nghĩa khi gắn được với quyết định đã được phê duyệt và hết hạn được quản lý; không nên dùng một cờ bool để bỏ qua review. Khi có nhu cầu, schema thực tế nên chứa ID bằng chứng, phiên bản hợp đồng, đường dẫn control, điều kiện thời gian và luồng dữ liệu dẫn xuất.

### 10.1. Kiểm tra tính nhất quán giữa hình và bảng

Tối thiểu nên đảm bảo:

1. Mọi **node ID** trên sơ đồ có bản ghi hệ thống và owner.
2. Mọi **edge ID** có nguồn, đích tồn tại và **purpose ID**.
3. Mọi luồng chứa dữ liệu nhạy cảm có classification và biện pháp bảo vệ phù hợp.
4. Mọi bên nhận bên ngoài có quyết định chia sẻ và field allowlist.
5. Mọi nơi lưu có retention hoặc trạng thái **NEEDS_REVIEW** rõ ràng.
6. Mọi tập dữ liệu dẫn xuất quan trọng có lineage về nguồn.
7. Mọi đường chuyển production sang non-production được đánh giá.
8. Mọi nơi giữ dữ liệu có đầu mối thực thi xóa hoặc ràng buộc cần xử lý.

Một dữ liệu có thể xuất hiện ở nhiều cạnh. Đừng nhân bản lý do bảo vệ thành các chuỗi tùy ý; hãy **dùng ID tham chiếu thống nhất** để theo dõi thay đổi chính sách từ một nơi.

## 11. Dùng bản đồ cho retention, xóa và sự cố

### 11.1. Lần theo yêu cầu xóa

Giả sử một trường dữ liệu đã hết mục đích lưu theo chính sách và cần xóa hoặc hạn chế. Bản đồ giúp xác định:

1. **Nguồn chính:** database hoặc object chứa bản ghi.
2. **Bản sao trực tiếp:** cache, event payload, hàng đợi, file export.
3. **Tập dẫn xuất:** warehouse, báo cáo hoặc bảng trung gian còn khả năng liên kết.
4. **Bản sao dài hạn:** backup, snapshot, archive.
5. **Bên thứ ba:** đối tác đã nhận dữ liệu theo hợp đồng.
6. **Non-production:** môi trường test hoặc dữ liệu điều tra sự cố.

Không thể kết luận “đã xóa toàn bộ” chỉ vì một lệnh DELETE ở DB chính thành công. Cần xác định **nơi còn căn cứ lưu**, nghĩa vụ xử lý ở đối tác, cách xử lý backup khi phục hồi và việc xóa/chặn dữ liệu sau khi hết hiệu lực theo chính sách thực tế.

Một luồng xóa cũng là một hoạt động cần mô hình hóa: hệ thống nào nhận sự kiện xóa, ai phát lệnh, retry ra sao, cách kiểm chứng và trạng thái lỗi được báo về đâu.

### 11.2. Điều tra dữ liệu bị lộ

Nếu phát hiện log chứa token hoặc địa chỉ, system map giúp khoanh vùng:

- Những dịch vụ nào gửi log tới bộ gom?
- Những log index, object archive hay bản sao nào chứa trường đó?
- Ai có quyền đọc, có chia sẻ sang bên ngoài không?
- Dữ liệu tồn tại trong khoảng thời gian nào và có được xuất tiếp không?
- Cần sửa source logger, pipeline redaction, TTL, quyền và bản sao nào?

Sơ đồ có hiệu lực không chỉ để xử lý sự cố nhanh hơn mà còn giúp đánh giá tác động và đề xuất biện pháp giảm thu thập ngay từ nơi phát sinh.

## 12. Một số tình huống cần đặc biệt chú ý

### 12.1. Log không phải “dữ liệu kỹ thuật vô hại”

Log có thể chứa thông tin người dùng, địa chỉ, token và nội dung request. **Mức phân loại cần căn cứ nội dung thực tế**, không dựa vào tên sản phẩm logging. Bản đồ nên thể hiện cả nguồn tạo log lẫn nơi truy vấn, xuất log và thời hạn giữ.

### 12.2. Bản sao lưu không phải “nằm ngoài vòng đời”

Backup có thể chứa dữ liệu đã hết hạn ở nguồn hoặc dữ liệu mà quyền sử dụng đã thay đổi. Xác định chu kỳ, retention, quyền phục hồi, vị trí lưu và cơ chế áp lại quyết định xóa/hạn chế sau restore.

### 12.3. Môi trường test có thể là hệ thống nhận dữ liệu mới

Khi snapshot production được đưa vào staging, đã có một luồng chia sẻ/xử lý mới. Đánh giá điều kiện, dữ liệu thực sự cần, quyền hạn, dữ liệu tổng hợp thay thế và cách xóa sau test.

### 12.4. Chuyển dữ liệu sang AI/analytics có thể tạo mục đích mới

Không mặc định dữ liệu hỗ trợ khách hàng hoặc giao dịch có thể chuyển nguyên văn sang công cụ AI để huấn luyện, tìm kiếm hoặc chấm điểm. Bản đồ cần có nguồn, payload, bên nhận, nơi giữ prompt/log, embedding, đầu ra, retention và quyết định phê duyệt theo mục đích tương ứng.

### 12.5. Kết hợp dữ liệu có thể thay đổi phân loại

Hai dataset riêng lẻ có thể ít nhạy cảm, nhưng khi nối theo định danh hoặc hành vi sẽ tạo khả năng suy luận mới. Bản đồ phải chỉ ra nơi JOIN/ETL diễn ra và ai có quyền đọc tập kết quả, để đánh giá lại rủi ro và nhu cầu chia sẻ.

## 13. Cập nhật system map khi thay đổi kiến trúc

Một bản đồ được vẽ một lần rồi để cũ nhanh chóng mất giá trị. Cần gắn cập nhật bản đồ với luồng thay đổi thực tế:

| Tác nhân thay đổi | Cần cập nhật gì |
|---|---|
| Thêm endpoint hoặc field | Điểm thu, payload, necessity, classification, log |
| Thêm service hoặc database | Nút, owner, nơi lưu, quyền, retention |
| Thêm event consumer | Cạnh mới, payload nhận, purpose và giới hạn truy cập |
| Onboard SaaS hoặc đối tác | Ranh giới tổ chức, mục đích chia sẻ, dữ liệu tối thiểu, thời hạn |
| Thêm pipeline analytics/AI | Lineage, biến đổi, đầu ra, rủi ro tái nhận diện |
| Mở môi trường test mới | Nguồn test data, quyền, hạn giữ, bản sao |
| Đổi retention hoặc quy trình xóa | Nơi lưu và luồng xóa/restore |
| Thay đổi mục đích sử dụng | Kiểm tra lại field, classification, nhãn, bên nhận và quyền |
| Dừng hệ thống | Kiểm tra dữ liệu tồn dư, export, backup, xóa và đóng truy cập |

Nên tổ chức review theo cả **thay đổi gây tác động** và **chu kỳ định kỳ** phù hợp rủi ro; không chờ tới lần kiểm toán mới phát hiện dịch vụ đã chuyển dữ liệu mới trong nhiều tháng.

### 13.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Business/Purpose owner** | Xác định hoạt động, mục đích và kết quả nghiệp vụ |
| **Data owner** | Xác định phạm vi sử dụng và quyết định quản trị dữ liệu |
| **System owner** | Xác minh hệ thống, interface, đường truyền, nơi lưu và quyền |
| **Data steward** | Duy trì catalog, lineage, taxonomy, metadata, tình trạng review |
| **Security/Privacy/Compliance** | Đánh giá rủi ro và điều kiện bảo vệ theo chính sách áp dụng |
| **Engineering/Operations** | Cấu hình thu, lưu, logging, backup, xóa và giám sát |
| **Vendor/Partner owner** | Xác nhận phạm vi trao đổi với đơn vị ngoài tổ chức |

Chủ sở hữu **một luồng** có thể không trùng chủ sở hữu hai nút. Cần xác định ai chịu trách nhiệm thay đổi hợp đồng dữ liệu và ai chấp thuận bên nhận.

## 14. Lỗi thường gặp khi xây bản đồ hệ thống

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ vẽ kiến trúc ứng dụng | Thiếu thông tin gì được chuyển và vì sao | Ghi từng luồng có purpose, payload và owner |
| Chỉ liệt kê database | Bỏ sót API, queue, log, export và đối tác | Kiểm kê mọi điểm đọc/ghi/chuyển/giữ dữ liệu |
| Gộp mọi field thành “customer data” | Không xác định phần nào cần chia sẻ | Gắn danh mục trường và field allowlist |
| Bỏ qua trust boundary | Không thấy dữ liệu vượt tổ chức hoặc môi trường | Đánh dấu vùng quyền, đích, bên nhận, kiểm soát |
| Coi dữ liệu đã mã hóa là không cần phân loại | Bỏ qua rủi ro khi giải mã/khôi phục | Phân loại theo nội dung và khả năng truy cập |
| Sao chép nhãn nguồn tới mọi đầu ra | Không thấy thay đổi rủi ro khi biến đổi/kết hợp | Đánh giá dataset dẫn xuất, lưu lineage |
| Vẽ luồng dựa hoàn toàn trên phỏng vấn | Luồng ẩn và cấu hình thực tế bị bỏ sót | Kiểm tra API, event, IAM, ETL, log, backup |
| Xem thiếu nhãn là PUBLIC | Có thể mở quyền sai | Đánh dấu NEEDS_REVIEW, áp dụng mặc định an toàn |
| Không vẽ backup/test | Không biết dữ liệu còn tồn tại ở đâu | Bổ sung nơi lưu, retention, restore, quy trình xóa |
| Dùng một hình quá chi tiết | Không thể bảo trì và review | Một sơ đồ tổng quan, bảng metadata và bản đồ phụ |
| Không cập nhật khi có feature/đối tác mới | Bản đồ lỗi thời, quyết định minimization sai | Gắn cập nhật vào review thay đổi |
| Dùng bản đồ như bằng chứng bảo mật hoàn chỉnh | Có sơ đồ nhưng policy chưa thực thi | Kiểm thử hành vi và quyền ở các điểm kiểm soát |

## 15. Bài tập thực hành: vẽ bản đồ hệ thống và tìm luồng thừa

Một dịch vụ đặt hàng có các thành phần:

- Mobile App thu sản phẩm, số lượng, phương thức giao và thông tin giao hàng khi cần.
- Order Service lưu đơn vào Orders DB.
- Payment Adapter gọi nhà cung cấp thanh toán.
- Fulfillment Service gửi thông tin cho đối tác giao.
- Event Bus chuyển sự kiện **OrderCreated**.
- Analytics Job tạo số đơn theo vùng và ngày.
- Logging Platform lưu log ứng dụng.
- Backup Platform sao lưu Orders DB.
- Staging được một nhóm kỹ thuật định kỳ làm mới từ snapshot production.

**Tình huống:** Nhóm kỹ thuật phát hiện event OrderCreated chứa toàn bộ object khách hàng, logging middleware ghi request body và staging có dữ liệu khách hàng thật. Nhóm analytics chỉ cần số đơn theo vùng/ngày nhưng đang đọc trực tiếp email và địa chỉ chi tiết.

### Yêu cầu

1. Vẽ bản đồ có ít nhất **chín nút** và các cạnh thực tế, phân biệt production, external, analytics và staging.
2. Với mỗi cạnh, ghi purpose, nhóm trường, phân loại dự kiến và cách kiểm soát.
3. Chỉ ra **bốn luồng/điểm lưu có dấu hiệu xử lý thừa**.
4. Đề xuất cách điều chỉnh để đáp ứng mục đích nhưng giảm dữ liệu.
5. Thiết kế cách kiểm tra các trường nhạy cảm có còn xuất hiện trong log, event và staging sau chỉnh sửa hay không.
6. Nếu khách hàng cần xóa dữ liệu theo chính sách, liệt kê các hệ thống cần tra soát ngoài Orders DB.

### Gợi ý lời giải

| Điểm cần xem lại | Vấn đề | Thiết kế cải thiện |
|---|---|---|
| Order → Event Bus | Event chứa toàn bộ customer object dù consumer chỉ cần mã đơn/trạng thái | Xây event schema tối thiểu và kiểm soát version |
| App/API → Log | Request body có thể chứa địa chỉ, liên hệ, token | Ghi metadata kỹ thuật cần thiết; redaction và kiểm tra log sink |
| Orders DB → Staging | Snapshot production mang dữ liệu thật sang môi trường khác | Dùng synthetic data; chỉ ngoại lệ có phê duyệt và kiểm soát |
| Orders DB → Analytics | Job đọc/truyền bản rõ dù chỉ cần tổng hợp | Tổng hợp trong vùng quyền hẹp, hạn chế projection ở đầu ra |
| Orders DB → Backup | Bản sao cần bảo vệ và có vòng đời riêng | Ghi retention, access, encryption, restore và reconciliation |
| Fulfillment → Partner | Dễ gửi quá trường | Contract/field allowlist theo đơn, mục đích giao nhận |

**Kiểm tra:** đối chiếu payload sự kiện với allowlist; tạo kịch bản request chứa giá trị thử kiểm soát và xác nhận giá trị nhạy cảm không xuất hiện ở log; kiểm tra nguồn dataset staging và trường hợp ngoại lệ; kiểm tra BI chỉ nhận trường tổng hợp được duyệt.

**Xóa:** ngoài Orders DB, cần rà soát event/queue, log, analytics, staging, backup, file export và dữ liệu đã chia sẻ với đối tác theo phạm vi chính sách, nghĩa vụ và khả năng hệ thống. Không đánh đồng xóa dữ liệu chính với xóa mọi bản sao lập tức.

## 16. Checklist chất lượng của bản đồ hệ thống

- [ ] Có mục đích, phạm vi, môi trường, owner và phiên bản bản đồ.
- [ ] Mọi nơi tạo, đọc, chuyển, biến đổi, lưu và xóa dữ liệu quan trọng được mô tả.
- [ ] Mỗi nút có ID ổn định, owner, loại hệ thống và môi trường.
- [ ] Mỗi cạnh có hướng, nguồn, đích, purpose, operation, nhóm trường và bên nhận.
- [ ] Ranh giới bên ngoài, production/non-production và vùng quyền được thể hiện.
- [ ] Trường/asset nhạy cảm được liên kết tới classification, nhãn và metadata của catalog.
- [ ] Dữ liệu dẫn xuất và các phép tổng hợp quan trọng có lineage để đánh giá rủi ro.
- [ ] Mỗi bên nhận chỉ có field allowlist tương ứng với mục đích cần thiết.
- [ ] Log, queue, cache, export, backup, test và các nơi dữ liệu dễ bị quên đã được rà soát.
- [ ] Có chính sách giữ, xóa, phục hồi và kiểm chứng vòng đời ở nơi lưu.
- [ ] Có bằng chứng xác nhận luồng thực tế, mức độ tin cậy và trạng thái review.
- [ ] Có quy trình cập nhật khi thay đổi API, schema, đối tác, mục đích, môi trường hoặc retention.
- [ ] Kiểm thử cho thấy các chính sách gắn với sơ đồ được thực thi ở các điểm truy cập thực.

**Ghi nhớ:** Bản đồ hệ thống có giá trị khi giúp một người **lần theo đường đi và vòng đời của dữ liệu** từ nguồn tới nơi sử dụng, bản sao và điểm kết thúc. Đây là nền tảng để đánh giá classification, labeling và minimization với dữ liệu thực tế, thay vì chỉ dựa trên giả định về những gì ứng dụng “đáng lẽ” phải xử lý.
