# Đánh giá reverse ETL và đồng bộ về hệ thống vận hành

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **reverse ETL** trong kiến trúc cung cấp dữ liệu, so sánh với ETL/ELT thông thường, CDC, sự kiện thời gian thực và API truy vấn trực tiếp.
2. Đánh giá trường hợp nào nên đưa dữ liệu từ kho/lakehouse trở lại CRM, marketing automation, công cụ hỗ trợ khách hàng hoặc hệ thống vận hành; nhận diện giới hạn về độ trễ và quyền sở hữu dữ liệu.
3. Thiết kế hợp đồng đồng bộ gồm **định danh ổn định, grain, trường dữ liệu, nguồn sự thật, kiểu cập nhật, xóa/thu hồi, thời điểm hiệu lực và điều kiện bảo mật**.
4. Xây dựng luồng **snapshot → phát hiện thay đổi → upsert/clear → xác minh → ghi nhận trạng thái**, có retry, xử lý lỗi từng bản ghi và bảo đảm chạy lại an toàn trong phạm vi khả thi.
5. Đặt SLI/SLO cho mức hoàn thành đồng bộ, độ trễ đầu–cuối, dữ liệu đúng và tỷ lệ lỗi; kiểm soát quota API, chi phí và rò rỉ thông tin nhạy cảm.
6. Lập bài thử nghiệm và phương án vận hành cho một ca reverse ETL có cập nhật phân khúc, thu hồi sự đồng ý và sai lệch giữa hai hệ thống.

## 1. Reverse ETL là gì và giải quyết vấn đề nào?

Trong kiến trúc dữ liệu, **ETL/ELT** thường đưa dữ liệu từ hệ thống vận hành vào kho dữ liệu hoặc lakehouse để chuẩn hóa, đối soát và tính toán. **Reverse ETL** đưa **dữ liệu đã được biến đổi, làm giàu hoặc tổng hợp** từ warehouse/lakehouse trở lại công cụ vận hành để một hành động nghiệp vụ có thể sử dụng kết quả phân tích.

Ví dụ:

- CRM nhận **phân khúc giá trị khách hàng** do kho dữ liệu tính từ lịch sử giao dịch.
- Công cụ marketing nhận **đối tượng đủ điều kiện chiến dịch**, có kiểm tra sự đồng ý và tần suất cập nhật.
- Hệ thống chăm sóc khách hàng nhận **mức ưu tiên hỗ trợ** dựa trên nhiều nguồn giao dịch.
- Nền tảng bán hàng nhận **điểm rủi ro đơn** theo một chu kỳ batch nếu quyết định nghiệp vụ không yêu cầu thời gian phản hồi tức thời.

Reverse ETL không có nghĩa **sao chép ngược toàn bộ bảng Gold**. Đích nhận một **hợp đồng dữ liệu phục vụ hành động**: đúng đối tượng, đủ các thuộc tính cần thiết, được phép sử dụng cho mục đích cụ thể, với ngữ nghĩa cập nhật và thu hồi rõ ràng.

### 1.1. Dòng dữ liệu hai chiều không đồng nghĩa hai hệ thống cùng làm nguồn sự thật

~~~mermaid
flowchart LR
    OP["Ứng dụng vận hành / CRM / đơn hàng"] --> ING["CDC, API, Kafka, ingest"]
    ING --> BR["Bronze / Silver"]
    BR --> GOLD["Gold / mô hình dbt / Spark"]
    GOLD --> SYNC["Reverse ETL: lọc, diff, policy, delivery"]
    SYNC --> CRM["CRM / marketing / hỗ trợ"]
    CRM -. "Sự kiện phản hồi được thu thập riêng" .-> ING
    GOLD --> BI["Dashboard / phân tích"]
~~~

Một CRM có thể là nguồn sự thật cho **thông tin liên hệ và trạng thái giao tiếp**, trong khi Gold là nguồn sự thật cho **phân khúc phân tích**. Nếu đưa kết quả phân khúc vào CRM rồi lại ingest tất cả dữ liệu CRM vào warehouse mà không đánh dấu provenance, rất dễ tạo **vòng lặp cập nhật**. Cần phân định chủ sở hữu từng thuộc tính và xác định sự kiện phản hồi nào thực sự được phép cập nhật logic tính toán.

### 1.2. Khác nhau giữa reverse ETL và hệ thống sự kiện

| Cách tích hợp | Điểm xuất phát và luồng | Tình huống thích hợp | Giới hạn cần cân nhắc |
|---|---|---|---|
| **Reverse ETL theo lịch** | Snapshot hoặc kết quả Gold → API/đích vận hành | Phân khúc marketing, điểm khách hàng, enrichment mỗi 15 phút/giờ/ngày | Độ mới phụ thuộc cả cập nhật Gold, lịch sync và API đích |
| **CDC / event streaming trực tiếp** | Biến đổi nguồn → topic/consumer vận hành | Sự kiện cần phản ứng nhanh, trạng thái đơn, thanh toán | Sự kiện đơn lẻ có thể thiếu ngữ cảnh tổng hợp nhiều tháng |
| **API truy vấn warehouse/service** | Ứng dụng hỏi khi cần, không nhất thiết lưu bản sao tại đích | Tra cứu hiện thời, truy vấn ít, dữ liệu cần cập nhật theo yêu cầu | Phụ thuộc latency, availability, quyền và chi phí của dịch vụ truy vấn |
| **Replicate dữ liệu vận hành** | Sao chép bảng/đối tượng theo thay đổi nguồn | Đồng bộ trạng thái gốc giữa cơ sở dữ liệu | Không thay thế bước tính metric hoặc phân khúc ở warehouse |
| **Operational data store/serving DB** | Pipeline ghi kết quả vào DB phục vụ ứng dụng | Truy vấn nhiều lần với latency thấp, kiểm soát schema/API | Vận hành DB đích và vòng đời cập nhật/TTL |
| **Chuyển file theo lô** | Export snapshot và nhập theo lịch | Đích không có API phù hợp, dữ liệu ít nhạy cảm hoặc quy trình có kiểm soát | Khó xử lý lỗi theo bản ghi, xóa/revoke, giám sát tiến độ |

Không có lựa chọn nào luôn tốt nhất. **Reverse ETL phù hợp khi giá trị dữ liệu nằm ở logic tổng hợp trong warehouse và hệ thống đích cần giữ bản sao để hành động**. Nếu một sự kiện gian lận cần chặn thanh toán trong vài trăm mili giây, đợi pipeline Gold rồi đồng bộ theo lịch thường không hợp lý; nên xem xét kiến trúc vận hành thời gian thực và quyết định có kiểm soát ngay tại luồng giao dịch.

## 2. Khung đánh giá trước khi chọn reverse ETL

Trước khi mua hay tự xây một connector, cần trả lời câu hỏi nghiệp vụ và kỹ thuật. Một hệ thống **kết nối được API** chưa chắc đã an toàn hoặc đáp ứng SLA.

| Tiêu chí | Câu hỏi cần làm rõ | Hệ quả thiết kế |
|---|---|---|
| **Use case** | Đích sẽ thực hiện hành động gì với trường nhận được? | Chỉ đưa dữ liệu thực sự cần; không xuất toàn bộ hồ sơ |
| **Nguồn sự thật** | Ai sở hữu trường và có được ghi đè tại đích không? | Field-level ownership và quy tắc giải quyết xung đột |
| **Độ tươi** | Có thể chấp nhận 15 phút, 1 giờ hay cần gần thời gian thực? | Lịch sync so với streaming/API |
| **Identity và grain** | Một hàng Gold khớp với một record đích theo khóa nào? | Khóa ngoài ổn định, mapping và kiểm tra trùng |
| **Khối lượng** | Bao nhiêu bản ghi/ngày, tần suất đổi, kích thước payload? | Delta detection, batching, rate limit và ước lượng chi phí |
| **Khả năng API đích** | Có upsert, partial update, clear field, bulk, idempotency, webhook không? | Chiến lược write, retry, xác minh và quản lý xóa |
| **Dữ liệu nhạy cảm** | Có PII, thông tin tài chính, vùng cư trú, consent và mục đích sử dụng không? | Policy tại nguồn/trên sink, phân quyền và lưu vết |
| **Vòng đời dữ liệu** | Khách hàng rút consent, bị xóa, đổi tenant, merge contact thì sao? | Tombstone/clear/delete, replay và reconciliation |
| **Tác động khi sai** | Gửi thông tin sai gây phiền toái hay thay đổi trạng thái kinh doanh quan trọng? | Cổng kiểm thử, phê duyệt và cơ chế khôi phục |
| **Khả năng quan sát** | Làm thế nào biết đích đã áp dụng bản cập nhật? | Ack, read-back, delivery ledger, SLI/SLO |
| **Chi phí và vận hành** | Connector, API quota, compute, retry, log, hỗ trợ sự cố tốn bao nhiêu? | Tổng chi phí sở hữu, không chỉ phí license |

### 2.1. Khi nào reverse ETL là lựa chọn tốt?

Các dấu hiệu thuận lợi:

1. Logic nghiệp vụ đã được quản lý bằng dbt/Spark, có **bảng Gold chất lượng** và danh tính customer/product ổn định.
2. Đích cần một **bản sao vật lý của vài thuộc tính** để lọc nhóm, kích hoạt workflow hoặc hỗ trợ nhân viên, không thể/không nên truy vấn warehouse mỗi lần.
3. Hợp đồng cho phép **độ trễ theo chu kỳ** và có cách đo mức độ cập nhật từ nguồn tới đích.
4. API đích hỗ trợ tìm theo external ID, cập nhật đúng trường và có cơ chế xử lý xóa hoặc thu hồi.
5. Có owner, mục đích xử lý hợp lệ, quyền tối thiểu, quy trình phân quyền và audit.

### 2.2. Khi nào cần cân nhắc giải pháp khác?

Nên thận trọng hoặc không dùng reverse ETL làm con đường chính khi:

- Cần quyết định **trên đường giao dịch** với độ trễ dưới một giây và không chấp nhận dữ liệu cũ.
- API đích không có khóa ổn định, không hỗ trợ cập nhật có kiểm soát, hoặc xóa dữ liệu đã đồng bộ là bất khả thi trong khi nghiệp vụ bắt buộc.
- Nguồn Gold thiếu định nghĩa rõ ràng, thường xuyên sai chất lượng hoặc không xác định được quyền sử dụng dữ liệu.
- Tần suất đổi bản ghi rất lớn so với quota API và thời hạn cần đáp ứng.
- Hai hệ thống đều cho phép sửa cùng một trường nhưng chưa có chính sách **ai thắng khi xung đột**.
- Dữ liệu có ràng buộc bảo mật/định vị mà đích hoặc nhà cung cấp không đáp ứng được.

**Kết luận kiến trúc cần gắn với ca sử dụng**, không chọn công cụ trước rồi mới tìm dữ liệu để đẩy sang.

## 3. Tình huống xuyên suốt: phân khúc khách hàng từ Gold sang CRM

Giả sử một doanh nghiệp bán hàng nhiều tenant tính thuộc tính khách hàng ở lakehouse và muốn CRM dùng chúng để phân loại chăm sóc:

- Dữ liệu đơn hàng và thanh toán đến từ PostgreSQL/Kafka.
- Spark chuẩn hóa và khử trùng lặp, dbt tạo **gold.customer_activation_snapshot**.
- Reverse ETL đọc snapshot đã qua kiểm thử, so sánh với trạng thái đã đồng bộ và API CRM, sau đó cập nhật **các trường được phép**.
- Nhân viên CRM nhìn thấy phân khúc nhưng vẫn là người/hệ thống CRM quản lý **số điện thoại, email, trạng thái liên hệ và ghi chú tương tác**.

**Các tên bảng, tenant, customer, API và dữ liệu dưới đây là giả định phục vụ học tập**. Không dùng thông tin cá nhân thật.

### 3.1. Hợp đồng dữ liệu nguồn

Grain của snapshot: **một hàng cho một cặp (tenant_id, customer_id) tại một snapshot_id**. Các trường:

| Trường | Kiểu/ý nghĩa | Quyền sở hữu và lưu ý |
|---|---|---|
| **snapshot_id** | Định danh bất biến cho lần chốt Gold | Phải gắn với quality PASS và input cutoff |
| **tenant_id** | Mã tenant | Ràng buộc phạm vi bảo mật và identity |
| **customer_id** | Mã khách hàng ổn định của hệ nguồn | Không dùng tên/email làm khóa nối |
| **loyalty_tier** | VIP hoặc STANDARD | Do logic phân khúc trong warehouse sở hữu |
| **lifetime_spend_vnd** | Tổng giá trị dùng cho phân khúc, VND nguyên | Chỉ dùng khi mục đích được phê duyệt; có thể nhạy cảm |
| **marketing_consent** | TRUE/FALSE theo trạng thái consent đáng tin cậy tại thời điểm snapshot | Phải tính tới sự kiện rút consent sau snapshot |
| **source_version** | Phiên bản tăng có thứ tự cho bản ghi/khóa | Dùng chống ghi đè bởi retry cũ khi có đảm bảo tương ứng |
| **calculated_at_utc** | Thời điểm tạo bản phân khúc | Khác với thời điểm CRM đã áp dụng |

Giả định một snapshot được chốt ở **07:45 ngày 15/12/2026**, theo **Asia/Ho_Chi_Minh**, và có thể đọc sau quality gate lúc **08:00**. Nhóm yêu cầu **trạng thái CRM mới phải được xác minh trước hoặc đúng 08:15** cho các đối tượng cần đồng bộ thuộc snapshot này.

### 3.2. Ma trận quyền sở hữu trường

| Trường trong CRM | Chủ sở hữu | Reverse ETL được làm gì? |
|---|---|---|
| **external_id** | Quy tắc identity được hai bên thống nhất | Dùng làm khóa tìm kiếm; không tự thay khi khách đổi email |
| **loyalty_tier** | Gold/nhóm phân khúc | Cập nhật và clear theo hợp đồng |
| **lifetime_spend_vnd** | Gold/nhóm phân khúc | Cập nhật và clear nếu đúng mục đích |
| **email, phone** | CRM/hệ thống quản trị danh tính liên hệ | **Không ghi đè** |
| **contact_owner, support_notes** | CRM | **Không ghi đè** |
| **opt_out / contact_preference** | Nguồn consent đã được xác định | Reverse ETL không tự ghi TRUE để mở lại quyền liên hệ |
| **last_applied_source_version** | Metadata tích hợp được quản lý an toàn, nếu API cho phép | Dùng đối chiếu phiên bản, không phải thuộc tính hiển thị marketing |

Với các trường Gold sở hữu, CRM không nên cho chỉnh tay tùy ý hoặc phải có quy tắc xử lý chỉnh tay rõ ràng. Nếu nhân viên sửa **loyalty_tier** trong CRM và một lần sync sau ghi đè, đó là hành vi đúng hay lỗi tùy hợp đồng; cần quy định từ trước.

### 3.3. Khóa nối danh tính và phạm vi tenant

Khóa logic được chọn: **(tenant_id, customer_id)**. Trong bộ dữ liệu mẫu, **external_id = tenant_id + ':' + customer_id**, ví dụ **T_A:C101**.

Trong production phải chuẩn hóa/escape hai thành phần hoặc dùng encoding có kiểm soát để không tạo va chạm nếu dữ liệu có ký tự phân cách. CRM phải có cơ chế tìm đúng một contact theo external_id **trong phạm vi tenant/tài khoản đích**. Không ghép theo email vì email có thể đổi, bị chia sẻ, trùng hoặc bị xóa.

Nếu hai contact CRM cùng external_id, **chặn ghi và gửi hàng vào hàng đợi xử lý ngoại lệ**; không chọn contact đầu tiên một cách ngẫu nhiên. Nếu không có contact đích, chỉ tự tạo mới khi đã có **hợp đồng tạo contact** riêng và đủ trường bắt buộc/consent. Reverse ETL không mặc nhiên có quyền tạo hồ sơ khách hàng mới.

### 3.4. Bộ dữ liệu giả lập

Trạng thái trong Gold (snapshot **S-20261215-0745**):

| tenant_id | customer_id | loyalty_tier | lifetime_spend_vnd | marketing_consent |
|---|---|---|---:|---|
| T_A | C101 | VIP | 2.400.000 | TRUE |
| T_A | C102 | STANDARD | 300.000 | TRUE |
| T_A | C103 | VIP | 1.800.000 | FALSE |
| T_B | C201 | STANDARD | 500.000 | TRUE |
| T_A | C104 | STANDARD | 650.000 | TRUE |

Trạng thái CRM quan sát trước khi lập kế hoạch:

| external_id | loyalty_tier hiện có | lifetime_spend_vnd hiện có | Tình trạng contact |
|---|---|---:|---|
| T_A:C101 | STANDARD | 1.900.000 | Có đúng một contact |
| T_A:C102 | NULL | NULL | Có đúng một contact |
| T_A:C103 | VIP | 1.800.000 | Có đúng một contact |
| T_B:C201 | STANDARD | 500.000 | Có đúng một contact |
| T_A:C104 | — | — | **Không tìm thấy contact** |

Giả định **FALSE** có nghĩa trạng thái consent không cho phép dùng các trường phân khúc phục vụ marketing tại CRM. Nhóm đã phê duyệt thao tác **clear hai trường phân khúc** khi consent bị rút, nhưng **không xóa toàn bộ contact CRM**. Một use case chăm sóc khách hàng khác có thể có cơ sở xử lý và hợp đồng khác; không đồng nhất mọi mục đích sử dụng với consent marketing.

### 3.5. Quyết định cần thực hiện

| external_id | So sánh nguồn với đích | Hành động đúng | Kết quả nghiệp vụ mong đợi |
|---|---|---|---|
| **T_A:C101** | VIP/2.400.000 khác STANDARD/1.900.000 | **PATCH/UPSERT** hai trường được phép | CRM thấy VIP/2.400.000 |
| **T_A:C102** | STANDARD/300.000 khác NULL/NULL | **PATCH/UPSERT** hai trường được phép | CRM thấy STANDARD/300.000 |
| **T_A:C103** | Consent FALSE nhưng đích còn VIP/1.800.000 | **CLEAR** hai trường | Hai trường bị xóa/không còn sử dụng để target marketing |
| **T_B:C201** | Giống nhau và consent TRUE | **NOOP** | Không gửi write dư thừa |
| **T_A:C104** | Nguồn yêu cầu cập nhật nhưng không có contact đích | **UNMATCHED / chặn tạo tự động** | Cần đối soát identity/owner; chưa được tính là đồng bộ thành công |

Bộ mẫu có **5 hàng nguồn**, **3 lệnh cần gửi API**, **1 hàng không thay đổi**, **1 hàng thiếu ánh xạ**. Do C104 cần đồng bộ nhưng chưa có đích, bài toán có **4 thay đổi bắt buộc cần giải quyết** theo hợp đồng, không chỉ có 3 lệnh API đã tạo. Đếm mẫu số theo những lệnh **đã gửi** sẽ che giấu lỗi thiếu mapping.

**Đặc biệt:** nếu chỉ lọc marketing_consent=TRUE tại đầu vào thì C103 **biến mất khỏi batch**, các trường cũ có thể còn lưu ở CRM. Cần lập kế hoạch **thu hồi/clear** bằng cách so sánh trạng thái trước và sau (hoặc xử lý sự kiện rút consent độc lập), không xem sự vắng mặt trong tập đủ điều kiện là đã xóa dữ liệu tại đích.

## 4. Thiết kế đường dữ liệu: từ snapshot tin cậy đến hành động CRM

~~~mermaid
flowchart TD
    A["Gold snapshot + data contract"] --> B{"Quality, quyền, cutoff PASS?"}
    B -- "Không" --> X["Chặn sync; báo owner"]
    B -- "Có" --> C["Đọc snapshot và thay đổi consent"]
    C --> D["Chuẩn hóa ID + kiểm tra trùng"]
    D --> E["Đọc trạng thái CRM / sync ledger"]
    E --> F["Tính desired state + delta"]
    F --> G{"Hành động?"}
    G -- "NOOP" --> N["Ghi verified no-change"]
    G -- "UNMATCHED" --> U["Exception queue + đối soát"]
    G -- "UPSERT / CLEAR" --> Q["Durable outbox + rate limit"]
    Q --> H["CRM API"]
    H --> I{"Được áp dụng và xác minh?"}
    I -- "Có" --> J["Delivery ledger + version + audit"]
    I -- "Retryable" --> R["Backoff + retry có kiểm soát"]
    R --> Q
    I -- "Permanent / quá hạn" --> K["DLQ + incident + reconciliation"]
~~~

Quy trình chia thành hai lớp:

- **Lớp lập kế hoạch (planning):** có thể tính lại từ cùng snapshot, xác định khách cần upsert/clear/noop và lý do, không gây tác dụng phụ ra CRM.
- **Lớp thực thi (delivery):** giao tiếp với API đích theo quota, lưu ý retry, lỗi từng contact, xác minh kết quả và giữ bằng chứng.

Tách hai lớp giúp thử trên staging, chạy **dry-run** để đếm thay đổi, so sánh số liệu trước/sau và chặn đợt đồng bộ bất thường (ví dụ 90% contact bất ngờ cần clear).

### 4.1. Cổng chất lượng trước đồng bộ

Trước khi đẩy dữ liệu, phải kiểm tra:

1. Snapshot Gold đúng **snapshot_id**, quality PASS, có owner và thời điểm **input cutoff**.
2. Không trùng **(tenant_id, customer_id, snapshot_id)**, hoặc có quy tắc giải quyết trùng được phê duyệt.
3. **customer_id** không NULL, tenant hợp lệ; **lifetime_spend_vnd** dùng kiểu số chính xác và nằm trong miền hợp lệ.
4. **loyalty_tier** thuộc tập giá trị đích chấp nhận; mapping không mặc định một giá trị không biết thành VIP.
5. Consent không phải giá trị chưa biết bị tùy tiện xem là TRUE; cần quy tắc mặc định **không cho phép** cho hành động đòi consent.
6. Không có sự thay đổi schema hoặc định nghĩa phân khúc chưa được thông báo, nhất là tên field, kiểu và grain.
7. Các sự kiện rút consent, xóa hoặc hạn chế xử lý mới hơn snapshot phải được xử lý bằng nguồn trạng thái mới nhất hoặc kênh thu hồi riêng.

**Không công bố chỉ vì job dbt/Spark có exit code 0.** Nếu nguồn Gold thiếu dữ liệu, một bản phân khúc sai có thể kích hoạt hành động chăm sóc hoặc marketing sai trên diện rộng.

### 4.2. SQL chọn snapshot và chiếu đúng trường

Ví dụ SQL logic trên một snapshot đã qua quality gate:

~~~sql
-- :snapshot_id là tham số đã kiểm tra từ bảng metadata công bố.
-- Không lấy trực tiếp tham số này từ người dùng không có quyền.
SELECT
    tenant_id,
    customer_id,
    loyalty_tier,
    CAST(lifetime_spend_vnd AS DECIMAL(18, 0)) AS lifetime_spend_vnd,
    marketing_consent,
    source_version
FROM gold.customer_activation_snapshot
WHERE snapshot_id = :snapshot_id;
~~~

Truy vấn cố ý **không SELECT email, phone hay địa chỉ**. Một contact đã được tạo và quản lý ở CRM bằng identity mapping; reverse ETL không cần sao chép PII gốc chỉ để tìm record. Có thể giới hạn thêm tenant phù hợp với workload identity; quyền đọc bảng và quyền gọi CRM phải tách biệt theo tenant, environment và mục đích.

**Cột source_version** trong ví dụ phải có **thứ tự đơn điệu trên mỗi (tenant_id, customer_id)** theo cơ chế nguồn cung cấp. Chỉ dùng timestamp đồng hồ tường có thể xảy ra hòa hoặc đảo thứ tự; một mã snapshot không có thứ tự cũng không tự bảo đảm bản mới hơn. Nếu chưa có version đáng tin, cần một cơ chế tuần tự hóa theo khóa và đối chiếu snapshot được phê duyệt.

## 5. Lập kế hoạch delta và xử lý upsert, clear, delete

### 5.1. Ba loại thay đổi không được lẫn

- **UPSERT/PATCH:** thêm hoặc thay **những field được tích hợp sở hữu**, không thay toàn bộ contact. Với bản ghi đã tồn tại, ưu tiên cập nhật từng field nếu API hỗ trợ.
- **CLEAR:** xóa giá trị của một hoặc nhiều field đã đồng bộ, ví dụ sau thu hồi consent. **NULL trong payload** không mặc nhiên có nghĩa clear; API đích có thể xem NULL là “không cập nhật”, “xóa trường” hoặc lỗi. Cần kiểm chứng semantics chính xác.
- **DELETE:** xóa cả contact tại CRM chỉ khi quyền sở hữu và hợp đồng cho phép, ví dụ một yêu cầu xóa có phạm vi đã xác định. **Không biến xóa cột do ngừng marketing thành xóa hồ sơ vận hành**.

Ngoài ra, **NOOP** là kết quả hợp lệ khi trạng thái mong muốn đã khớp trạng thái đích; **UNMATCHED** là ngoại lệ nếu target record cần thiết không tồn tại và quy trình chưa cho phép tạo.

### 5.2. Phân biệt NULL, thiếu field và xóa

| Trường hợp nguồn/ý định | Ý nghĩa có thể có | Quy tắc triển khai |
|---|---|---|
| field bị bỏ khỏi payload PATCH | Không thay đổi field đích | Chỉ dùng khi đây là ý định thực sự |
| field = NULL | Có thể là thiếu dữ liệu, không biết hoặc yêu cầu clear | Phải có contract cho NULL; không suy đoán |
| clear operation tường minh | Xóa giá trị đích | Dùng endpoint/semantics chính thức của CRM |
| contact vắng khỏi snapshot | Có thể do lọc, lỗi nguồn, consent, xóa hoặc snapshot thiếu | Không tự động xóa contact |
| sự kiện rút consent | Phải ngăn dùng field thuộc mục đích bị thu hồi | Clear hoặc disable audience, có đường xử lý ưu tiên |
| yêu cầu xóa dữ liệu đã xác minh | Thực thi theo phạm vi và nghĩa vụ được quy định | Xác định các bản sao downstream, audit và xác nhận kết quả |

Nếu nguồn tạm thời mất contact do lỗi pipeline mà reverse ETL hiểu “không có trong snapshot” là “delete”, toàn bộ CRM có thể bị xóa hàng loạt. Thiết kế an toàn dùng **tombstone/explicit deletion event** hoặc quy tắc đồng bộ toàn phần được phê duyệt và có ngưỡng bảo vệ, không xóa chỉ vì một lần quét không thấy.

### 5.3. Thuật toán lập kế hoạch theo trạng thái mong muốn

Pseudocode sau tách **desired fields** khỏi cách gọi API cụ thể:

~~~python
FIELDS = ("loyalty_tier", "lifetime_spend_vnd")


def plan_one(row, remote_contact):
    key = (row["tenant_id"], row["customer_id"])

    if remote_contact is None:
        if row["marketing_consent"] is True:
            return {"key": key, "action": "UNMATCHED"}
        return {"key": key, "action": "NOOP"}

    if row["marketing_consent"] is not True:
        if any(remote_contact.get(field) is not None for field in FIELDS):
            return {
                "key": key,
                "action": "CLEAR",
                "fields": list(FIELDS),
            }
        return {"key": key, "action": "NOOP"}

    desired = {
        "loyalty_tier": row["loyalty_tier"],
        "lifetime_spend_vnd": row["lifetime_spend_vnd"],
    }
    changes = {
        field: value for field, value in desired.items()
        if remote_contact.get(field) != value
    }
    if not changes:
        return {"key": key, "action": "NOOP"}
    return {"key": key, "action": "PATCH", "changes": changes}
~~~

Đây là **phần tính quyết định thuần**, chưa đủ để chạy production: remote_contact phải đến từ identity lookup được ủy quyền, phải có metadata phiên bản/consent mới nhất, cơ chế xử lý null thật của API, kiểm tra trùng contact, hàng đợi bền vững, audit và bảo vệ race condition. Phần logic **NOOP khi contact không tồn tại và consent FALSE** chỉ an toàn nếu không có dữ liệu kích hoạt cũ tại đích; vẫn cần kiểm tra audience bên ngoài/đường đồng bộ trước đó khi xử lý thu hồi.

Trên dữ liệu mẫu, planner phải tạo đúng **3 PATCH/CLEAR**, **1 NOOP** và **1 UNMATCHED**. Tác vụ không được gửi các field CRM sở hữu như email/phone, và không được phát lệnh marketing mới cho C103.

## 6. Phát hiện thay đổi: snapshot, watermark và CDC

Một pipeline reverse ETL theo lịch không nhất thiết cần gọi API cho mọi record trong Gold ở mỗi lần chạy. Tuy nhiên, cách chọn delta phải không bỏ qua những thay đổi quan trọng như **thu hồi consent, xóa, hợp nhất contact hoặc sửa dữ liệu quá khứ**.

### 6.1. So sánh toàn bộ snapshot với trạng thái đích

**Full snapshot diff** đọc tập bản ghi cần phục vụ, lấy trạng thái hiện có ở CRM (hoặc một bản sao trạng thái đã được kiểm chứng) rồi so sánh theo external ID:

1. Kiểm tra snapshot nguồn và phân quyền truy cập.
2. Chuẩn hóa kiểu dữ liệu, thứ tự trường, cách biểu diễn NULL, số thập phân và enum.
3. Lập **trạng thái mong muốn (desired state)** cho các field mà pipeline có quyền sở hữu.
4. So với trạng thái đích, tạo danh sách thay đổi và đánh dấu NOOP khi bằng nhau.
5. Chạy kiểm tra ngưỡng trên kế hoạch trước khi thực thi (số record bị clear, số contact không tìm thấy, tổng số thay đổi).

Ưu điểm: dễ phát hiện trường bị chỉnh tay ở CRM, những thay đổi mà updated_at không phản ánh, và lệch giữa ledger với đích. Nhược điểm: đọc rất nhiều dữ liệu và có thể bị quota **read API**. Có thể chạy full reconciliation theo lịch chậm hơn, kết hợp delta sync thường xuyên.

### 6.2. Chỉ đồng bộ record có updated_at mới hơn

Một số hệ thống lưu **source_updated_at** hoặc **source_version** để đọc những bản ghi đã thay đổi. Ví dụ logic:

~~~sql
-- Minh họa truy vấn delta; chưa đủ để xử lý mọi thay đổi trễ.
SELECT
    tenant_id,
    customer_id,
    loyalty_tier,
    lifetime_spend_vnd,
    marketing_consent,
    source_version,
    source_updated_at
FROM gold.customer_activation_current
WHERE source_updated_at >= :window_start
  AND source_updated_at < :window_end;
~~~

Đọc theo khoảng **nửa mở** giúp chia các cửa sổ không chồng lặp nếu nguồn có timestamp đáng tin và đã chốt. Dẫu vậy:

- Một cập nhật tới muộn nhưng mang source_updated_at **cũ hơn watermark** có thể bị bỏ sót.
- Bản ghi bị xóa không còn tồn tại trong bảng current nên truy vấn updated_at không thấy sự kiện xóa.
- Tái tính phân khúc do **thay đổi định nghĩa model** có thể làm giá trị thay đổi hàng loạt nhưng không tăng updated_at như mong đợi.
- Các bản cập nhật cùng timestamp, chênh lệch múi giờ, độ chính xác giây/microgiây hoặc transaction chưa commit có thể gây thiếu dữ liệu.

Để an toàn hơn, dùng **overlap window có giới hạn + dedup theo khóa/phiên bản**, snapshot có ranh giới rõ và cơ chế riêng cho tombstone/revoke. **High-water mark chỉ được nâng sau khi mọi record bắt buộc trong phạm vi đó được xử lý hoặc ghi nhận bền vững để tiếp tục retry**; không đánh dấu hoàn thành chỉ vì query lấy delta đã chạy xong.

### 6.3. Theo dõi thay đổi bằng bảng trạng thái hoặc hash

Một phương án phổ biến là giữ một **sync ledger** cho từng khóa đích và tập field:

| Trường ledger | Mục đích |
|---|---|
| tenant_id, customer_id, target_id | Định danh và phạm vi đích |
| last_applied_source_version | Phiên bản cuối được xác nhận đã áp dụng |
| desired_payload_hash | Dấu vân tay của **các field cho phép đồng bộ** theo cách chuẩn hóa nhất quán |
| last_verified_target_hash | Dấu vân tay giá trị đã đọc lại/xác nhận ở đích |
| action, delivery_status | UPSERT/CLEAR/NOOP, trạng thái thực thi |
| last_attempt_at, verified_at | Thời gian gửi, kiểm chứng |
| error_code, retry_count | Chẩn đoán và vận hành |
| source_snapshot_id, run_id | Truy vết với Gold và lần chạy |

Nếu desired hash không đổi so với trạng thái được kiểm chứng, có thể giảm write API. Nhưng **hash trong ledger không chứng minh CRM hiện vẫn đúng**: người dùng CRM hoặc workflow khác có thể đã chỉnh trường. Cần đối soát định kỳ hoặc nhận change event từ đích. Không lưu payload PII chỉ để hash; phải đánh giá khả năng suy luận và quyền truy cập ledger.

**Tính nhất quán có thời điểm:** snapshot nguồn, trạng thái consent và dữ liệu đích không luôn được đọc trong cùng một transaction. Nếu sync kéo dài, một số record có thể đã thay đổi sau khi lập kế hoạch. Cần định nghĩa rõ **as-of**, thứ tự phiên bản, thời điểm recheck consent và quy tắc xử lý bản mới hơn.

### 6.4. Dùng CDC/sự kiện làm tín hiệu tăng tốc

Khi có luồng CDC hoặc sự kiện **customer_segment_changed**, có thể kích hoạt cập nhật gần thời gian thực mà vẫn lấy trạng thái mong muốn từ nguồn đã kiểm soát. Tuy nhiên:

- Event có thể đến trùng hoặc không đúng thứ tự; cần dedup/ordering theo khóa.
- Event chỉ báo “đã thay đổi” không chắc chứa đầy đủ state tại thời điểm áp dụng.
- Nếu consumer bỏ lỡ event do retention hoặc downtime, cần full reconciliation để sửa sai.
- Sự kiện consent revoked phải được đưa tới đường **ngăn sử dụng/clear** theo yêu cầu thời gian của chính sách, không chờ batch marketing chậm nếu việc rút consent đòi xử lý ngay.

Reverse ETL theo lô và event-driven **có thể bổ sung nhau**: event-driven xử lý thay đổi khẩn cấp, batch reconciliation định kỳ chứng minh trạng thái đích đã hội tụ về trạng thái mong muốn.

## 7. Giao dữ liệu an toàn qua API đích

### 7.1. Từ kế hoạch thay đổi đến hàng đợi bền vững

Sau bước diff, tạo **durable outbox/command queue** để việc retry không phụ thuộc bộ nhớ của một tiến trình. Một command logic có thể được mô tả:

~~~json
{
  "command_id": "sync-S-20261215-0745-T_A-C101-v17",
  "run_id": "reverse-etl-20261215-0800",
  "source_snapshot_id": "S-20261215-0745",
  "source_version": 17,
  "tenant_id": "T_A",
  "customer_id": "C101",
  "external_id": "T_A:C101",
  "target_system": "crm",
  "action": "PATCH",
  "fields": {
    "loyalty_tier": "VIP",
    "lifetime_spend_vnd": 2400000
  },
  "status": "PENDING"
}
~~~

Ví dụ này chỉ là **schema command nội bộ minh họa**, không phải payload chuẩn của CRM cụ thể. Khi triển khai, có thể tách payload khỏi metadata và mã hóa/giới hạn quyền truy cập vì tổng chi tiêu có thể là dữ liệu nhạy cảm.

Phải quản lý một vòng đời rõ:

~~~text
PLANNED -> PENDING -> SENDING -> ACCEPTED -> VERIFIED -> COMPLETE
                                  |             |
                                  v             v
                              RETRY_WAIT     RETRY_WAIT
                                  |
                                  v
                             FAILED / DLQ
~~~

**ACCEPTED chưa đồng nghĩa VERIFIED.** Một API có thể trả HTTP 202 nghĩa là hệ thống đã nhận công việc nhưng còn xử lý bất đồng bộ; một bulk API có thể trả HTTP 200 cho cả batch nhưng một số record bên trong thất bại. Phải đọc kết quả **theo từng record**, kiểm tra webhook/job status hoặc read-back theo khả năng đích.

### 7.2. Idempotency và thứ tự phiên bản

Phần lớn tích hợp cần chấp nhận **at-least-once delivery**: sau timeout, sender không biết đích có áp dụng thay đổi hay chưa. Retry phải không tạo contact trùng hoặc ghi giá trị sai:

- Dùng **external ID duy nhất** và upsert/patch thay vì create không có khóa.
- Nếu API hỗ trợ **idempotency key**, xây từ command ID ổn định cho cùng một thao tác, không sinh key mới sau mỗi retry của cùng command.
- Ghi **source_version** và trạng thái đã áp dụng. Một command v17 không được ghi đè kết quả v18 chỉ vì retry tới sau.
- Ưu tiên update có điều kiện/optimistic concurrency nếu API có hỗ trợ. Nếu không, xếp hàng **tuần tự theo external_id**, phối hợp khóa và đối soát đích; một lệnh cũ đang in-flight vẫn có thể cần xử lý để tránh race condition.
- Nếu CRM có webhook hoặc hệ thống khác cùng sửa trường phân khúc, phải áp dụng **field ownership** và phát hiện conflict.

**Không tuyên bố exactly-once chỉ vì có checkpoint.** Từ warehouse qua network tới API của bên khác thường không có transaction nguyên tử chung. Có thể đạt **hiệu quả cuối tương đương một lần áp dụng** cho các thao tác idempotent và đã xác minh, nhưng vẫn phải quản lý bản ghi trùng, thứ tự và lỗi từng bản ghi.

### 7.3. Phân loại lỗi và cơ chế retry

| Tình huống | Phản ứng phù hợp | Vì sao |
|---|---|---|
| HTTP **429** hoặc quota | Tôn trọng Retry-After nếu có, giới hạn tốc độ, backoff + jitter | Retry lập tức gây thêm quá tải |
| HTTP **5xx**, network timeout | Retry có giới hạn, idempotent, ghi attempt và trạng thái không chắc chắn | Đích có thể đã ghi dù sender timeout |
| HTTP **401/403** | Dừng, kiểm tra credential/scope và báo owner; không retry liên tục | Lỗi xác thực/phân quyền thường không tự hết |
| HTTP **400** do dữ liệu sai kiểu/enum | Chặn record, gửi DLQ hoặc sửa mapping sau review | Gửi lại cùng payload không giải quyết vấn đề |
| HTTP **404** không có contact | Kiểm tra identity; có thể UNMATCHED, không tự create | Tránh tạo bản ghi sai/hồ sơ trùng |
| HTTP **409/412** xung đột phiên bản | Đọc lại trạng thái, so source_version và policy | Có cập nhật cạnh tranh hoặc precondition không còn đúng |
| Bulk API thành công một phần | Tách trạng thái từng record, chỉ retry record chưa đạt | Tránh gửi lại các record đã hoàn tất |
| API 202/job queued | Poll/webhook cho đến applied/failed hoặc hết thời hạn | Thành công nhận request chưa chứng minh dữ liệu đã hiển thị |

Backoff có thể tăng theo lần thử và thêm **jitter** để nhiều worker không cùng gọi lại sau một lỗi diện rộng. Đặt **retry budget**, thời hạn tối đa, ngưỡng mở circuit breaker và tốc độ theo tenant/endpoint. Nếu lỗi quá hạn, gửi **dead-letter queue (DLQ)** với metadata cần thiết và tạo nhiệm vụ điều tra. DLQ không phải nơi bỏ quên lỗi mãi mãi; phải có người sở hữu, điều kiện replay và thời gian xử lý.

### 7.4. Quota, batching và tác động độ trễ

Giả sử trong một chu kỳ có **12.000 contact** cần đối chiếu, nhưng chỉ **20% thực sự thay đổi** sau so sánh: **2.400 record** cần ghi. API hỗ trợ tối đa **100 contact trong một bulk request**, còn quota dành cho integration là **6 request/phút**.

- Số request ghi: **2.400 / 100 = 24**.
- Thời gian lý thuyết tối thiểu theo quota: **24 / 6 = 4 phút**, chưa tính latency, xác minh, retry hoặc contention.
- Nếu phải gọi **một request cho mỗi contact**, cần **2.400 / 6 = 400 phút**, không thể đáp ứng mục tiêu 15 phút.

Các con số chỉ là **giả định mô hình công suất**. Để kết luận khả thi phải cộng cả request **đọc CRM để so sánh**, chi phí xác minh kết quả, giới hạn số record thực tế mỗi batch, tốc độ xử lý bất đồng bộ và khả năng API không áp dụng đều mọi record. Nếu CRM có quota dùng chung giữa nhiều ứng dụng, cần budget và ưu tiên theo tenant hoặc nhóm dữ liệu.

Batch lớn giúp giảm số lần gọi API nhưng có thể làm tăng độ trễ hoặc khó xác định record lỗi. Nếu API đích chỉ trả lỗi toàn batch, cần chia nhỏ/kiểm tra để định danh những hàng sai. Không đánh đổi tính kiểm chứng từng record lấy số request thấp nhất.

## 8. Đồng bộ khác biệt với replication và giải quyết xung đột

### 8.1. Field ownership là hàng rào đầu tiên

Reverse ETL nên ghi **allowlist các trường** mà warehouse sở hữu. Dù payload nguồn chứa email, contact owner hoặc trạng thái opt-out, adapter không được tự gửi những trường đó cho CRM nếu không có hợp đồng.

Nếu CRM có workflow sửa trường **loyalty_tier**, ba cách xử lý có thể là:

1. **Gold authoritative:** luôn khôi phục giá trị từ Gold và cảnh báo khi CRM sửa tay; CRM nên khóa giao diện sửa trường.
2. **CRM authoritative:** không reverse-sync trường này; chuyển logic phân khúc vào CRM hoặc định nghĩa field khác do Gold sở hữu.
3. **Override có thời hạn:** lưu quyền can thiệp của CRM trong một field riêng với owner, reason, expiry, không tranh quyền bằng cách ghi đè cùng một field.

Không dùng quy tắc **“last write wins”** khi đồng hồ và thứ tự sự kiện chưa đồng nhất hoặc khi trường có ý nghĩa pháp lý/nghiệp vụ quan trọng. Quy tắc xung đột cần dựa vào owner, phiên bản, thời hạn hiệu lực và quy trình phê duyệt.

### 8.2. Tránh vòng lặp hai chiều

Ví dụ:

1. Gold gửi loyalty_tier=VIP tới CRM.
2. Connector CRM→warehouse lại nhận sự kiện “contact updated”.
3. Warehouse coi đó là thay đổi phân khúc mới, tính lại model và phát một sync mới.
4. Hai bên liên tục phản ánh cùng một thay đổi dù thông tin không thực sự đổi.

Biện pháp: đánh dấu **origin/provenance**, tách field sở hữu, phát delta chỉ khi **giá trị nghiệp vụ thật sự đổi**, duy trì version và không đưa output tích hợp quay lại làm input quyết định cùng trường nếu không được thiết kế có chủ đích.

### 8.3. Dữ liệu bị xóa và thu hồi consent

Trường hợp rút consent không chỉ là một giá trị FALSE trong Gold; nó có thể yêu cầu:

- Chặn phát thông điệp marketing mới ngay tại hệ thống quyết định hành động.
- Thu hồi khỏi audience/list đã đẩy qua các nền tảng khác, không chỉ clear trường CRM.
- Gửi lệnh clear/delete theo phạm vi có căn cứ, xác minh trạng thái đích, giữ log phù hợp.
- Chặn **replay lịch sử** làm sống lại phân khúc cũ sau khi consent đã bị rút.
- Xử lý các bản sao cache, bảng trung gian và các consumer downstream có liên quan.

Nếu mục tiêu yêu cầu **hủy sử dụng ngay hoặc gần tức thời**, một batch 15 phút **không đủ làm cơ chế duy nhất**. Cần kênh consent/revocation đáng tin cậy được kiểm tra tại điểm kích hoạt marketing và đường thu hồi sự kiện nhanh hơn, theo chính sách của tổ chức và nghĩa vụ áp dụng.

## 9. Bảo mật và quản trị reverse ETL

Reverse ETL chuyển dữ liệu từ môi trường phân tích vốn thường có kiểm soát tập trung sang nhiều công cụ SaaS hoặc vận hành. Đây là **một điểm mở rộng ranh giới dữ liệu** và phải có kiểm soát độc lập.

| Rủi ro | Biện pháp |
|---|---|
| Gửi dữ liệu cho tenant khác | Identity gồm tenant, scope credential và test âm tính cross-tenant |
| Gửi PII không cần thiết | Projection/allowlist, phân loại field, giới hạn mục đích và redaction |
| Credential bị lộ | Secret manager, token ngắn hạn nếu hỗ trợ, không lưu trong repo/log |
| Worker có quyền CRM quá rộng | API scope chỉ cho field/object được giao, credential riêng theo môi trường |
| Đồng bộ tới môi trường sai | Kiểm tra target account, region, API base URL và release gate |
| Không thực thi consent | Kiểm tra trạng thái consent đáng tin cậy trước dispatch; kênh clear/revoke |
| Dữ liệu không còn được phép lưu | Retention, chính sách xóa, theo dõi các bản sao và xác minh với vendor |
| API bulk thất bại hoặc bị chiếm dụng | Quota, circuit breaker, retry, cảnh báo và DLQ |
| Log chứa thông tin nhạy cảm | Ẩn/băm identifier khi phù hợp, không ghi payload thô, phân quyền audit |
| Dữ liệu từ CRM bị sửa sai | Field ownership, conflict detection, reconciliation và điều tra |

Trước khi bật integration, nên kiểm tra **thỏa thuận xử lý dữ liệu, vị trí lưu trữ, quyền truy cập của nhà cung cấp và thời hạn retention** tương ứng yêu cầu tổ chức. Không mặc định rằng dữ liệu đã nằm trong Gold thì có thể đưa tới bất kỳ hệ thống tiếp thị nào.

### 9.1. Phân tách quyền theo luồng xử lý

- **Reader của Gold** chỉ được xem dataset và trường đã phê duyệt.
- **Sync planner** có thể tính delta nhưng không nhất thiết có token CRM để ghi.
- **Delivery worker** nhận command hợp lệ, có quyền API tối thiểu và không được tự đọc toàn bộ lakehouse.
- **Auditor/on-call** xem run metadata và trạng thái từng record ở mức cần thiết, không phải payload khách hàng.
- **Admin** quản lý mapping/secret/field policy theo quy trình phê duyệt riêng.

Khi dùng dbt/Spark cho bước biến đổi, không đặt CRM token trong notebook hoặc tệp mô hình. Credential nên chỉ được cấp ở bước delivery qua workload identity/secret manager nếu nền tảng hỗ trợ.

## 10. Đo thành công: SLI, SLO và chất lượng đồng bộ

Một connector báo **“job success”** có thể chỉ nghĩa là đã gửi request; nhiều record có thể chưa được áp dụng, bị reject hoặc mất khỏi phạm vi sync. Do đó cần đo **trạng thái đích thực sự**.

### 10.1. Định nghĩa SLO ví dụ

Với ca CRM, giả định **snapshot Gold S-20261215-0745** đạt quality PASS và sẵn sàng lúc **08:00**, mục tiêu đồng bộ là:

> Ít nhất **99% các thay đổi bắt buộc** từ các snapshot hợp lệ phải được **xác minh đã áp dụng ở CRM trong vòng 15 phút kể từ thời điểm snapshot sẵn sàng**, tính trên cửa sổ **30 ngày lăn**.

Đơn vị đếm là **một entity cần thay đổi trạng thái đích** theo hợp đồng, bao gồm cả trường hợp **UNMATCHED** cần xử lý để đạt trạng thái mong muốn và thao tác **CLEAR**. **NOOP** đã được xác minh là không cần thay đổi không nằm trong mẫu số "thay đổi bắt buộc"; nên theo dõi riêng tỷ lệ NOOP và độ tin cậy của việc đối chiếu.

Một entity được tính thành công khi:

1. Được xác định từ đúng source snapshot và identity;
2. Hành động hợp lệ theo field policy/consent;
3. Đích **đã áp dụng** giá trị hoặc đã clear đúng trường;
4. Có bằng chứng xác minh bằng trạng thái API/webhook/read-back phù hợp;
5. Thời điểm xác minh không quá **08:15** đối với snapshot sẵn sàng **08:00**.

Nếu contact C104 không tìm thấy, đó là **thay đổi bắt buộc chưa được hoàn tất**, không phải lý do xóa khỏi mẫu số. Nếu consent đã bị rút, xóa trường cũng là một thay đổi bắt buộc, và mọi lần viết trái consent được coi là lỗi nghiêm trọng cần theo dõi riêng.

### 10.2. Công thức SLI

**SLI đúng hạn (%) = 100 × số entity bắt buộc được xác minh đúng hạn / tổng số entity bắt buộc đủ điều kiện trong cửa sổ.**

Đối với một snapshot ví dụ ở mục 3, nếu ba lệnh cập nhật/clear hoàn tất đúng hạn còn C104 vẫn UNMATCHED:

**SLI cho snapshot = 3 / 4 × 100% = 75%**.

Điều này minh họa cách mẫu số đúng phát hiện lỗi thay vì báo **3/3 = 100%** do chỉ đếm những lệnh đã gửi. Đánh giá SLO 30 ngày cần cộng tử số và mẫu số của **toàn bộ các snapshot đủ điều kiện** trong cửa sổ; không lấy trung bình đơn giản tỷ lệ của từng batch nếu chúng có số record khác nhau.

Ví dụ trong 30 ngày có **1.000 thay đổi bắt buộc**:

| Số thay đổi được xác minh trong hạn | SLI | Đối chiếu SLO 99% |
|---:|---:|---|
| **993/1.000** | **99,3%** | Đạt |
| **985/1.000** | **98,5%** | Không đạt |

Những lần mất log/không có bằng chứng xác minh phải được ghi là **UNKNOWN** để điều tra, không tự đổi thành PASS. Quy tắc xử lý UNKNOWN trong công bố SLO cần được thống nhất trước; không được loại trường hợp không quan sát được khỏi mẫu số chỉ để tăng tỷ lệ.

### 10.3. Tách độ trễ từng lớp

**Độ trễ từ sự kiện nguồn đến hành động vận hành** gồm nhiều phần:

~~~text
source_event_at
    -> ingested_at
    -> gold_snapshot_ready_at
    -> sync_planned_at
    -> api_accepted_at
    -> target_verified_at
    -> workflow_visible_or_usable_at
~~~

Mục tiêu **15 phút kể từ Gold ready** là SLO của bước activation/reverse ETL, không phải SLO end-to-end kể từ giao dịch phát sinh. Nếu Gold trễ ba giờ nhưng sync mất hai phút, activation SLO có thể đạt còn trải nghiệm nghiệp vụ vẫn không chấp nhận. Cần theo dõi thêm **source-to-target latency** và hợp đồng freshness của Gold.

Nếu CRM nhận cập nhật nhưng workflow marketing chỉ tái lập audience mỗi giờ, mốc **target_verified_at** không chứng minh đối tượng đã sẵn sàng cho hành động ngay. Khi yêu cầu là “có thể dùng trong workflow”, phải chọn **workflow_visible_or_usable_at** làm mốc cuối hoặc có SLO riêng.

### 10.4. Bộ chỉ số tối thiểu

| Chỉ số | Cần phân tích theo | Mục tiêu |
|---|---|---|
| Candidate/changed/noop/unmatched | pipeline, target, tenant có kiểm soát | Phát hiện thay đổi bất thường và thiếu mapping |
| API accepted/verified/failed | action, error class, target | Tách nhận request khỏi áp dụng |
| Sync latency p50/p95/p99 | Từ Gold ready tới target verified | Độ trễ và đuôi dài |
| End-to-end freshness | Source event tới consumer action | Tác động nghiệp vụ thật |
| Retry, 429, 5xx, DLQ age | Endpoint/connector | Đánh giá quota và vận hành |
| Field drift/reconciliation mismatch | Dataset/field owner | Tìm target bị sửa lệch |
| Consent revocation lag | Kênh consent/target | Đo tốc độ ngăn sử dụng và clear |
| Chi phí trên mỗi record xác minh | API, compute, network, vận hành | Đánh giá kinh tế |

Không dùng **customer_id, email, command_id hoặc run_id** làm nhãn metric time-series vô hạn. Các ID cụ thể nên nằm trong **log/ledger có phân quyền**; dashboard metric dùng tập label nhỏ để tránh tăng cardinality và chi phí.

## 11. Kiểm thử, rollout và xử lý sự cố

### 11.1. Kiểm thử trước production

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| External ID giống nhau giữa tenant | Hai contact độc lập, không cập nhật chéo tenant |
| C101 tier và spend đổi | Chỉ hai field allowlist được PATCH, email/phone giữ nguyên |
| C102 thiếu giá trị phân khúc | PATCH tạo giá trị trong contact đã có |
| C103 consent FALSE | CLEAR hai field, không gửi activation mới |
| C201 không đổi | NOOP, không gọi write API |
| C104 không có contact | UNMATCHED được ghi nhận; không tự tạo hồ sơ |
| CRM trả 429 với Retry-After | Retry có chờ, không vượt quota hoặc nhân đôi contact |
| API trả 202 nhưng xử lý sau | Không đánh dấu VERIFIED tại thời điểm 202 |
| Bulk API một số record lỗi | Ghi status riêng từng record, chỉ retry record cần thiết |
| Retry của phiên bản v17 tới sau v18 | Không để dữ liệu cũ ghi đè trạng thái mới |
| Consent rút giữa khi lập kế hoạch và gửi | Recheck/thu hồi theo nguồn đáng tin; chặn ghi trái phép |
| Snapshot thiếu nhiều record bất thường | Chặn cơ chế xóa/clear hàng loạt; đối soát và báo owner |
| Sync job restart giữa gửi và ack | Replay idempotent, giữ command ledger và xác minh |
| Tài khoản không có quyền tenant B | Từ chối đọc nguồn và ghi đích T_B |

Không kiểm thử bằng CRM production trên contact khách hàng thật. Dùng **sandbox hoặc môi trường test có dữ liệu giả lập**, giới hạn token và đối tượng được phép thao tác.

### 11.2. Rollout an toàn

1. **Dry-run:** lập kế hoạch mà không ghi CRM, đếm PATCH/CLEAR/NOOP/UNMATCHED theo tenant và kiểm tra tỷ lệ thay đổi bất thường.
2. **Canary:** chỉ bật cho một tập contact thử hoặc tenant được phê duyệt; theo dõi read-back và các workflow thực sự nhận thay đổi.
3. **Giới hạn tốc độ:** tăng từng bước, theo dõi 429, lỗi, độ trễ và quota.
4. **Chuyển đầy đủ:** chỉ khi kiểm thử identity, consent, field ownership và xác minh dữ liệu đạt.
5. **Reconciliation sau rollout:** so desired state với CRM cho mẫu đại diện hoặc toàn bộ phạm vi theo lịch; xử lý drift và outbox còn pending.

Đối với thay đổi logic phân khúc, nên chạy **shadow diff** trước để biết bao nhiêu contact chuyển VIP/STANDARD. Nếu một phiên bản dbt khiến 80% contact đột nhiên chuyển VIP thay vì 5% dự kiến, chặn và làm rõ trước khi phát hành.

### 11.3. Rollback và sửa sai

Rollback code sync **không làm biến mất những giá trị đã ghi sang CRM**. Nếu bản phân khúc lỗi đã được áp dụng:

1. Dừng các command mới và cách ly command cũ có nguy cơ ghi lại dữ liệu sai.
2. Xác định **command_id, source_version, target record, thời điểm áp dụng và field bị thay** qua ledger.
3. Tính lại **desired state đúng** từ snapshot/logic đã xác minh; không nhất thiết khôi phục nguyên xi trạng thái CRM trước đó nếu người dùng đã sửa trường hợp lệ.
4. Gửi **compensating update/clear** với quyền và thứ tự phiên bản phù hợp.
5. Đối chiếu lại trạng thái CRM, audience/campaign hoặc workflow đã kích hoạt và thông báo consumer bị ảnh hưởng.
6. Lưu incident, nguyên nhân, phạm vi và phép kiểm thử phòng tái diễn.

Một email marketing đã gửi hoặc giao dịch vận hành đã kích hoạt là **tác dụng phụ không thể thu hồi chỉ bằng PATCH dữ liệu**. Với tác động cao, cần giai đoạn phê duyệt/canary trước hành động không thể đảo ngược.

### 11.4. Checklist xử lý lỗi mất đồng bộ

Khi thấy SLO giảm hoặc nhiều record trong DLQ:

- Kiểm tra **Gold snapshot quality, freshness, consent và source_version**.
- Xác định vấn đề thuộc **identity matching**, **diff logic**, **delivery API**, **target processing** hay **workflow consumption**.
- Phân biệt **429 quota**, lỗi quyền 403, schema 400, conflict 409 và timeout 5xx.
- Xem ledger từng **command_id**, attempt, request result, target read-back; không chỉ nhìn job summary.
- Xác định vùng ảnh hưởng theo tenant, cohort, trường dữ liệu và phiên bản; phối hợp owner của CRM/marketing.
- Chọn retry/replay/compensating write đúng thứ tự và kiểm tra tình trạng consent mới nhất.
- Giữ nguyên bằng chứng thời điểm lỗi và việc trễ hạn; bản sync thành công sau đó không làm một kỳ đã trễ trở thành đúng hạn.

## 12. So sánh phương án tự xây và dịch vụ reverse ETL

Một nền tảng reverse ETL có thể cung cấp sẵn connector, mapping, lịch sync, retry, quản lý schema, vận hành API và giao diện trạng thái. Tuy nhiên, việc mua công cụ không thay thế các quyết định về **identity, consent, chủ sở hữu field, dữ liệu nguồn và điều kiện coi là thành công**.

| Khía cạnh | Tự xây bằng orchestration + mã/API | Dùng nền tảng reverse ETL |
|---|---|---|
| **Thời gian tích hợp ban đầu** | Cần triển khai adapter, retries, quota, ledger | Thường nhanh hơn nếu connector phù hợp |
| **Tùy chỉnh logic** | Linh hoạt cho rule đặc thù và nguồn nội bộ | Bị giới hạn bởi chức năng connector/plugin |
| **Vận hành và nâng cấp API** | Đội tự chịu trách nhiệm | Nhà cung cấp gánh một phần nhưng vẫn cần giám sát |
| **Identity và consent** | Tự thiết kế và kiểm chứng đầy đủ | Vẫn phải cấu hình, kiểm thử và audit phía tổ chức |
| **Idempotency/clear/delete** | Có thể tự tối ưu theo API đích | Phải xác minh sản phẩm có hỗ trợ semantics cần thiết |
| **Chi phí** | Compute, API quota, nhân lực on-call, bảo trì | License/usage và các chi phí API/hạ tầng liên quan |
| **Bảo mật/kiểm toán** | Kiểm soát triển khai nhưng tăng trách nhiệm kỹ thuật | Cần đánh giá vendor, vùng dữ liệu, credential, log, retention |
| **Khả năng di chuyển** | API adapter do tổ chức sở hữu | Có thể phụ thuộc cấu hình/định dạng của sản phẩm |

Một quyết định có căn cứ nên gồm:

1. **PoC trên sandbox** với PATCH, CLEAR, unmatched, partial failure và retry;
2. Đo **thời gian hội tụ trạng thái đích** trên khối lượng gần thực tế;
3. So sánh **tổng chi phí sở hữu** trong 12 tháng, bao gồm vận hành sự cố và thay đổi schema;
4. Đánh giá kiểm soát quyền, mục đích sử dụng, khu vực dữ liệu, audit và đường xóa;
5. Xác định **exit plan** nếu đổi công cụ, bao gồm ledger, external ID, mapping và trạng thái đã áp dụng.

Nếu yêu cầu rất đơn giản (một lần export CSV không nhạy cảm mỗi tháng) thì nền tảng reverse ETL chuyên dụng có thể không đáng chi phí. Nếu tích hợp nhiều hệ CRM/marketing và cần xử lý API phức tạp, tự xây từng connector có thể tốn nhiều chi phí bảo trì hơn dự kiến.

## 13. Bài thực hành: thiết kế sync Gold → CRM

### Đề bài

Sử dụng đúng bảng Gold và trạng thái CRM của mục 3. Snapshot **S-20261215-0745** sẵn sàng lúc **08:00 ngày 15/12/2026**. Hạn hoàn tất theo SLO ví dụ là **08:15**, múi giờ **Asia/Ho_Chi_Minh**. Hợp đồng quy định:

- Chỉ ghi hai trường **loyalty_tier**, **lifetime_spend_vnd**.
- Không tạo contact mới nếu không tìm thấy CRM contact và chưa có phê duyệt riêng.
- Khi **marketing_consent = FALSE**, phải clear hai trường phân khúc đã đồng bộ và bảo đảm không dùng cho marketing.
- Key theo **tenant_id + customer_id**; CRM sở hữu email, phone và contact owner.
- Mọi record cần thay đổi trạng thái, kể cả thiếu mapping, phải được phản ánh trong mẫu số SLI.

Một lần thử có kết quả: ba command của C101, C102, C103 được CRM xác minh đúng lúc **08:10**; C201 không thay đổi; C104 vẫn thiếu contact đến 08:15.

**Yêu cầu:**

1. Lập bảng hành động cho năm khách hàng. Có bao nhiêu PATCH/CLEAR, NOOP và UNMATCHED?
2. Tính SLI đúng hạn của lần thử trên. Vì sao đếm riêng ba API request thành công sẽ cho kết luận sai?
3. Nếu lúc **08:07** CRM trả HTTP 202 cho C103 nhưng lúc **08:10** mới xác minh hai field đã clear, phải ghi mốc hoàn tất nào?
4. Nếu một command cũ cho C101 ở source_version=16 retry sau khi v17 đã áp dụng, cần cơ chế gì để bảo vệ phân khúc VIP mới?
5. Giả sử 12.000 contact, tỷ lệ thay đổi 20%, bulk 100 record/request, quota 6 request/phút. Tính số request write và thời gian giới hạn lý thuyết, nêu hai yếu tố khiến thời gian thực lớn hơn.
6. Nếu Gold không còn chứa C103 sau khi consent bị rút, có được coi việc không gửi record này là đã hoàn thành nghĩa vụ xóa/thu hồi không? Cần làm gì?

### Gợi ý tự đối chiếu

1. **C101 PATCH, C102 PATCH, C103 CLEAR, C201 NOOP, C104 UNMATCHED**: có **3 hành động API**, **1 NOOP**, **1 ngoại lệ identity**.
2. Có **4 thay đổi bắt buộc** (gồm C104), trong đó **3/4 = 75%** được xác minh đúng hạn. Nếu chỉ đếm những API request đã gửi, tỷ lệ 3/3 = 100% che giấu C104 chưa được đồng bộ.
3. **08:10** là thời điểm VERIFIED; HTTP 202 lúc 08:07 chỉ chứng minh API nhận lệnh xử lý.
4. Dùng **source_version**, idempotency key, kiểm soát thứ tự/conditional write và re-read/reconcile; không để retry v16 ghi đè v17. Nếu API không hỗ trợ điều kiện phiên bản, cần xử lý tuần tự và phát hiện drift sau khi ghi.
5. **12.000 × 20% = 2.400 record**, chia 100 được **24 request**, giới hạn **24/6 = 4 phút** chưa tính latency và các giai đoạn khác. Các yếu tố tăng thời gian: đọc trạng thái CRM, kiểm chứng kết quả, quota dùng chung, partial failure và retry.
6. **Không.** Việc record biến mất khỏi tập đủ điều kiện không xóa dữ liệu cũ ở đích. Cần sự kiện thu hồi/tombstone hoặc đối soát trạng thái trước đó, clear các field và audience liên quan, xác minh, rồi chặn các lần replay cũ làm sống lại dữ liệu đã thu hồi.

## Ghi nhớ

**Reverse ETL là đưa kết quả phân tích đã được kiểm soát từ warehouse/lakehouse trở lại điểm vận hành để tạo hành động nghiệp vụ**, không phải sao chép ngược mọi bảng. Muốn đánh giá đúng giải pháp, hãy bắt đầu từ **mục đích, độ tươi, identity, nguồn sự thật, quy tắc PATCH/CLEAR/DELETE và consent**. Thiết kế delta và outbox bền vững, retry idempotent, xác minh trạng thái đích và SLO tính trên **tất cả thay đổi bắt buộc**, kể cả những record không thể gửi vì lỗi mapping. Chỉ khi dữ liệu **đúng đối tượng, đúng quyền, đúng phiên bản và thực sự dùng được tại hệ thống đích**, reverse ETL mới hoàn thành vai trò của lớp cung cấp dữ liệu trong DataOps.

