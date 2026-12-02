# Bản đồ luồng dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **bản đồ luồng dữ liệu** (*data flow map*) là gì và phân biệt nó với sơ đồ kiến trúc, data inventory, data lineage và sơ đồ mạng.
- Xác định các thành phần cần biểu diễn: nguồn phát sinh, chủ thể bên ngoài, tiến trình xử lý, kho lưu, luồng truyền, điểm biến đổi, bản sao và ranh giới tin cậy.
- Lập bản đồ từ mức tổng quan đến mức chi tiết của một tính năng; mô tả **loại dữ liệu, mục đích, nơi nhận, nhãn nhạy cảm, phương thức truyền, retention và trách nhiệm**.
- Dùng bản đồ để phát hiện trường dữ liệu bị thu thập hoặc chia sẻ quá mức, đường ghi log chứa dữ liệu nhạy cảm, bản sao không được kiểm kê và điểm cần áp dụng masking.
- Truy vết tác động của thay đổi chính sách, yêu cầu xóa dữ liệu, thay đổi schema và tích hợp bên thứ ba xuyên suốt vòng đời.

## 1. Bản đồ luồng dữ liệu là gì?

**Bản đồ luồng dữ liệu** là mô tả có cấu trúc về **dữ liệu đi từ đâu, qua những bước xử lý nào, tới các kho lưu hoặc người nhận nào, và biến đổi ra sao trên đường đi**. Một bản đồ tốt giúp người xem trả lời cả ba câu hỏi:

1. Dữ liệu được **thu thập, sinh ra hoặc tiếp nhận** ở điểm nào?
2. Dữ liệu được **xử lý, sao chép, truyền và chia sẻ** qua những thành phần nào?
3. Dữ liệu được **lưu giữ, sử dụng và xóa** ở đâu, bởi ai, theo mục đích nào?

Ví dụ, ứng dụng đặt hàng nhận tên, điện thoại, địa chỉ giao hàng. API ghi vào PostgreSQL, tạo sự kiện gửi qua message broker, worker gọi API đối tác vận chuyển, log ghi kết quả xử lý và hệ thống backup sao lưu database. Nếu chỉ nhìn vào bảng `orders`, nhóm phát triển có thể bỏ sót dữ liệu nằm trong queue retry, log, file xuất hoặc hệ thống đối tác. Bản đồ luồng dữ liệu nối các điểm ấy lại thành một chuỗi xử lý có thể rà soát.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bản đồ này là công cụ thực hành để thiết kế **phân loại dữ liệu, giới hạn thu thập, chia sẻ theo mục đích, masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử**. Một nhãn như `RESTRICTED` chỉ hữu ích nếu người vận hành biết dữ liệu mang nhãn ấy xuất hiện tại các điểm nào trên luồng.

> **Bản đồ luồng dữ liệu trả lời “dữ liệu đã đi đâu và được xử lý thế nào?”**; data inventory giúp ghi danh mục những tài sản và chủ sở hữu tương ứng. Hai công cụ bổ trợ nhau và phải được cập nhật cùng nhau.

### 1.1. Đừng nhầm luồng dữ liệu với đường đi của request

Một HTTP request có thể kết thúc sau vài trăm mili giây, nhưng thông tin trong request vẫn được sao chép sang database, event stream, cache, log, backup hoặc báo cáo. Vì vậy một đường `Client → API → Database` thường chưa mô tả đầy đủ luồng dữ liệu.

Ngược lại, không phải mọi kết nối mạng đều là luồng chứa dữ liệu nhạy cảm. Cần ghi rõ **dữ liệu gì** thực sự được truyền; tránh vẽ một mũi tên “có kết nối” rồi suy ra mọi loại dữ liệu đều đi qua đó.

### 1.2. Bản đồ phải có phạm vi và mức chi tiết rõ ràng

Một hệ thống có thể có hàng nghìn giao tiếp. Không cần ép tất cả vào một hình. Có thể bắt đầu từ **một quy trình nghiệp vụ**, chẳng hạn tạo đơn, gửi biên nhận hoặc xử lý yêu cầu xóa tài khoản, rồi đi sâu vào các luồng rủi ro cao.

Ở cấp tổng quan, một mũi tên thể hiện “thông tin giao hàng”. Ở cấp chi tiết, có thể tách `recipient_name`, `recipient_phone`, `address`, `shipment_id`, phương thức truyền, queue retry và bản sao ở nhà vận chuyển. Mức chi tiết cần đủ để quyết định kiểm soát.

## 2. Phân biệt Data Map, Data Flow Diagram, Inventory và Lineage

| Khái niệm | Trọng tâm | Giá trị khi bảo vệ dữ liệu |
|---|---|---|
| **Data map** | Tổng quan nơi dữ liệu được tạo, đi qua, lưu giữ và chia sẻ | Thấy các điểm xử lý, nơi nhận và bản sao cần kiểm soát |
| **Data Flow Diagram (DFD)** | Ký pháp biểu diễn tác nhân ngoài, tiến trình, kho dữ liệu và luồng qua các mức | Giúp phân rã, giải thích và đối chiếu các đường xử lý |
| **Data inventory** | Danh mục tài sản dữ liệu cùng metadata, owner, mục đích và vòng đời | Tìm tài sản cụ thể và quản trị trạng thái xác minh |
| **Data lineage** | Quan hệ nguồn–biến đổi–đích, có thể tới cấp bảng/cột | Xác định nguồn gốc, phạm vi lan truyền và tác động thay đổi |
| **Sơ đồ kiến trúc** | Service, database, hạ tầng, kết nối và phụ thuộc | Bổ sung vị trí triển khai; chưa chắc thể hiện trường và mục đích dữ liệu |
| **Sơ đồ mạng** | Host, subnet, firewall, hướng kết nối | Nhìn ranh giới mạng; không tự nói dữ liệu nào được xử lý |
| **Sơ đồ quy trình nghiệp vụ** | Bước công việc, vai trò, quyết định, trình tự | Giải thích khi nào cần dữ liệu, cần tích hợp với data map |

**Data map** là tên mô tả mục tiêu lập bản đồ; **DFD** là một kỹ thuật biểu diễn thường được dùng để đạt mục tiêu đó. Bản đồ quản trị dữ liệu thực tế có thể kết hợp DFD, bảng metadata và lineage ở mức cần thiết.

Ví dụ, DFD có thể vẽ luồng `Order Service → Data Warehouse`. Lineage chi tiết sẽ chỉ ra cột `customer_region` được biến đổi thành `region_code` trong bảng tổng hợp. Inventory lưu owner, vị trí và retention của bảng warehouse. Các thông tin này có thể tham chiếu nhau bằng cùng một `asset_id`.

## 3. Các thành phần cơ bản trên bản đồ

### 3.1. Các ký hiệu chức năng

Một DFD cổ điển thường có bốn nhóm chính:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **External entity** (chủ thể ngoài phạm vi) | Bên gửi/nhận dữ liệu ngoài ranh giới quy trình đang mô tả | Khách hàng, nhà vận chuyển, dịch vụ email |
| **Process** (tiến trình) | Xử lý, kiểm tra, chuyển đổi, phát sinh dữ liệu | Checkout API, Payment Adapter, Export Job |
| **Data store** (kho dữ liệu) | Nơi dữ liệu được lưu hay có thể được truy xuất về sau | PostgreSQL, object storage, queue lưu thông điệp, kho log |
| **Data flow** (luồng dữ liệu) | Dữ liệu đi giữa các thực thể, tiến trình và kho lưu | Thông tin đơn hàng, sự kiện, phản hồi đối tác |

Trong bản đồ bảo vệ dữ liệu nên bổ sung chú thích **trust boundary** (ranh giới tin cậy), **nhãn nhạy cảm**, **mục đích sử dụng**, **vùng tài phán nếu có liên quan**, **bản sao** và **chính sách vòng đời**. Những chú thích này làm rõ rủi ro và trách nhiệm; chúng không thay thế bốn thành phần cơ bản.

### 3.2. Hướng mũi tên và tên dữ liệu

Mũi tên chỉ **hướng truyền dữ liệu**, không chỉ hướng gọi chức năng. Nếu API gửi địa chỉ tới đối tác rồi nhận trạng thái giao hàng, nên thể hiện hai luồng riêng: `Yêu cầu giao hàng` và `Trạng thái giao hàng`. Một mũi tên hai chiều không đặt tên dễ che giấu nội dung khác nhau.

Đặt tên luồng bằng **danh từ mô tả dữ liệu**, ví dụ `shipping_details`, `order_status_event` hoặc `receipt_pdf`. Tên “API call” hoặc “sync data” không đủ để hiểu loại dữ liệu, mục đích và yêu cầu bảo vệ.

### 3.3. Ranh giới tin cậy

Ranh giới tin cậy là vị trí mức độ kiểm soát hoặc quyền sở hữu thay đổi. Ví dụ:

- **Trình duyệt khách hàng → Backend:** dữ liệu đến từ thiết bị người dùng, cần xác thực/kiểm tra đầu vào và hạn chế log.
- **Backend → Nhà vận chuyển bên ngoài:** dữ liệu chuyển tới bên nhận có trách nhiệm và điều kiện chia sẻ riêng.
- **Production → Staging:** dữ liệu chuyển sang môi trường có mục đích và quyền truy cập khác.
- **Dịch vụ xử lý → Hệ thống quan sát:** dữ liệu có thể xuất hiện trong log, trace và nhà cung cấp observability.

Không nên mặc định rằng các service trong cùng private network có cùng mức quyền. Một luồng nội bộ vẫn cần xác thực, phân quyền và giảm dữ liệu nếu có sự khác biệt mục đích hoặc trách nhiệm.

## 4. Vẽ bản đồ theo nhiều mức độ

### 4.1. Mức ngữ cảnh (context / level 0)

Sơ đồ ngữ cảnh cho thấy phạm vi chức năng đang nghiên cứu và các chủ thể tương tác. Ví dụ quy trình giao hàng:

```mermaid
flowchart LR
    C[Khách hàng] -->|Thông tin đặt và giao hàng| S[Hệ thống bán hàng]
    S -->|Yêu cầu vận chuyển tối thiểu| P[Đối tác vận chuyển]
    P -->|Trạng thái giao hàng| S
    S -->|Xác nhận đơn và trạng thái| C
    O[Nhân viên hỗ trợ] <-->|Thông tin đơn theo quyền| S
```

Ở mức này, người đọc nhận diện người gửi, người nhận và mục đích chính. Tuy nhiên, database, log, queue, backup và bản sao chưa được thể hiện.

### 4.2. Mức xử lý chính (level 1)

Phân rã phạm vi thành các bước xử lý và kho dữ liệu quan trọng:

```mermaid
flowchart TD
    C[Khách hàng] -->|Đơn và thông tin nhận hàng| A[Checkout API]
    A -->|Đơn đã kiểm tra| DB[(Order DB)]
    A -->|Sự kiện tạo đơn| Q[(Event Broker)]
    Q -->|Thông tin cần xử lý| W[Shipping Worker]
    W -->|Thông tin giao hàng cần thiết| P[Đối tác vận chuyển]
    P -->|Mã vận đơn và trạng thái| W
    W -->|Trạng thái| DB
    DB -->|Bản sao phục hồi| B[(Backup)]
    A -->|Metadata lỗi| L[(Application Log)]
    W -->|Trạng thái xử lý| L
```

**Lưu ý:** Sơ đồ minh họa một khả năng triển khai, chưa khẳng định broker lưu toàn bộ hồ sơ, hay backup có cùng thời hạn với nguồn. Những chi tiết đó phải được xác minh và đưa vào metadata.

### 4.3. Mức chi tiết cho luồng rủi ro cao (level 2)

Nếu luồng `Shipping Worker → Đối tác vận chuyển` chứa tên, điện thoại và địa chỉ, cần mô tả thêm:

- Worker lấy dữ liệu từ đâu và bằng quyền gì?
- Trường nào thực sự phải gửi cho đối tác? Có gửi ngày sinh, lịch sử mua hoặc ghi chú nội bộ không?
- Dữ liệu được truyền bằng API trực tiếp, file batch hay queue? Có retry và dead-letter không?
- Có log request body, trace, bản sao ở gateway hoặc hệ thống đối tác không?
- Sau khi giao xong, bên nhận giữ dữ liệu trong bao lâu, theo thỏa thuận nào và ai xác minh xóa?

Không nhất thiết vẽ mỗi field thành một mũi tên. Có thể gắn `flow_id` vào sơ đồ và dùng **bảng mô tả luồng cấp trường** để giữ hình dễ đọc.

### 4.4. Quy tắc nhất quán giữa các mức

Khi phân rã, các luồng vào/ra của tiến trình ở sơ đồ cha phải được giải thích tương ứng ở sơ đồ con. Nếu sơ đồ ngữ cảnh cho thấy dữ liệu đi tới đối tác vận chuyển nhưng sơ đồ level 1 không có đối tác hoặc luồng tương ứng, cần kiểm tra lại thiết kế.

Các mức chi tiết có thể được tổ chức theo **quy trình**, **hệ thống** hoặc **nhóm dữ liệu nhạy cảm**. Mỗi sơ đồ nên ghi phạm vi, phiên bản, thời điểm cập nhật, owner và những phần chưa được xác minh.

## 5. Metadata cần ghi cho mỗi luồng

Một bản đồ chỉ có hộp và mũi tên thường thiếu thông tin để đưa ra quyết định minimization và classification. Mỗi luồng nên có một bản ghi liên kết với inventory.

| Trường | Mục đích | Ví dụ minh họa |
|---|---|---|
| `flow_id` | Định danh ổn định cho luồng | `flow.shipping.partner_request` |
| `source_asset` / `destination_asset` | Nguồn và nơi nhận tương ứng trong inventory | `shipping.worker` → `partner.shipping_api` |
| `business_purpose` | Mục đích nghiệp vụ | Thực hiện giao đơn đang xử lý |
| `trigger` / `frequency` | Điều kiện tạo, tần suất hoặc thời điểm | Sự kiện đơn sẵn sàng |
| `data_fields` / `categories` | Trường và nhóm dữ liệu | `shipment_id`, tên, điện thoại, địa chỉ |
| `classification` | Nhãn và căn cứ theo chính sách | `RESTRICTED`, cần đánh giá theo tập dữ liệu |
| `transport` | Cách truyền; có lưu trung gian không? | HTTPS API, request/response |
| `transformations` | Lọc, masking, tổng hợp, chuyển định dạng | Chỉ chiếu những trường cần giao hàng |
| `recipient` / `access_scope` | Bên nhận và vai trò có thể truy cập | Đối tác vận chuyển được phê duyệt |
| `storage_points` | Những nơi bản sao có thể được giữ lại | Gateway log, retry queue, nhà cung cấp |
| `retention` / `deletion_path` | Thời hạn, ngoại lệ, cơ chế hết hạn và xóa | Theo quy định của đối tác đã xác minh |
| `control_evidence` | Bằng chứng bảo vệ | Cấu hình redaction, quyền API, hợp đồng |
| `owner` / `verification_state` | Người chịu trách nhiệm, trạng thái xác minh | Logistics; `owner_reviewed` |

Một luồng có thể mang nhiều loại dữ liệu với nhãn khác nhau. Khi dữ liệu được **kết hợp**, cần đánh giá liệu tập kết hợp có gây rủi ro cao hơn từng trường riêng lẻ. Không nên chỉ lấy nhãn thấp nhất hoặc suy rằng trường đã hash luôn không nhạy cảm.

### 5.1. Ví dụ YAML về metadata luồng

```yaml
flow_id: flow.shipping.partner_request
from_asset: shipping.worker
to_asset: partner.shipping_api
purpose: fulfill_active_shipment
trigger: shipment_ready
transport: https_api
data_fields:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address
classification: RESTRICTED
transformations:
  - select_required_fields
  - omit_internal_order_notes
trust_boundary: internal_to_external
retention:
  recipient_rule: contractual_shipping_retention
  status: needs_partner_confirmation
related_copies:
  - shipping.retry_queue
  - partner.processing_records
controls:
  - service_authentication
  - transit_encryption
  - request_body_log_redaction
owner: logistics-platform
verification_state: owner_reviewed
```

Đây là metadata **giả định để học tập**, không phải cấu hình tự kích hoạt mã hóa, xóa log hoặc áp dụng điều khoản hợp đồng. Nhãn `RESTRICTED` cũng là nhãn của một chính sách minh họa; tổ chức phải tự xác định hệ nhãn và yêu cầu cụ thể.

Giữ `verification_state` rõ ràng: `discovered` nghĩa là vừa phát hiện; `owner_reviewed` là đã có xác nhận nghiệp vụ; `verified` nên dựa trên bằng chứng kỹ thuật và nghiệp vụ tương ứng. Đừng thay thông tin chưa xác minh bằng giả định chắc chắn.

## 6. Quy trình xây dựng bản đồ luồng dữ liệu

### Bước 1. Chốt phạm vi nghiệp vụ và dữ liệu cần theo dõi

Xác định tính năng/quy trình, đầu vào/đầu ra và nhóm dữ liệu ưu tiên. Ví dụ: “Luồng tên, số điện thoại và địa chỉ giao hàng từ checkout đến lúc hết thời gian giữ”.

Ghi rõ môi trường cần xét: production, staging, test, backup, kho phân tích và đối tác. Đồng thời xác định **data owner**, người phụ trách kỹ thuật và các bên liên quan.

### Bước 2. Thu thập nguồn chứng cứ

Đối chiếu nhiều nguồn:

- Tài liệu thiết kế và sơ đồ kiến trúc hiện tại, API contract, event schema.
- Schema database, cấu hình job ETL, bucket, queue, gateway, cache, log, backup.
- Kiểm tra vị trí code tạo payload, xuất CSV, gọi API đối tác, ghi log hoặc lưu file.
- Phỏng vấn data owner, đội vận hành, người dùng công cụ hỗ trợ và đối tác khi phù hợp.
- Cấu hình ACL, retention, lịch backup, điều kiện chia sẻ và quy trình xóa đã được phê duyệt.

Sơ đồ thiết kế là **dự kiến**; cấu hình thực tế và công việc thủ công có thể tạo thêm đường truyền. Nên ghi nguồn chứng cứ, ngày xác minh và mức tin cậy. Khi cần kiểm tra dữ liệu thật, dùng quyền tối thiểu và tránh tạo bản sao nhạy cảm mới trong quá trình rà soát.

### Bước 3. Xác định điểm phát sinh, tiến trình và kho dữ liệu

Với từng điểm xử lý, trả lời: dữ liệu vào từ đâu, xử lý gì, lưu gì, xuất đi đâu và có tạo bản sao tạm không. Bổ sung các hệ thống trung gian thường bị bỏ sót:

- Retry, dead-letter queue, tệp tạm, worker state.
- Cache của ứng dụng và client, search index.
- Log, trace, hệ thống giám sát lỗi và audit trail.
- Snapshot, backup, bản phục hồi và dữ liệu test.
- Tệp xuất thủ công, báo cáo tải về và email đính kèm.
- Nơi lưu của bên xử lý thứ ba nếu trách nhiệm chia sẻ/retention cần theo dõi.

Không cần suy đoán nội dung của nơi không truy cập được; ghi `needs_review` cùng người phụ trách làm rõ.

### Bước 4. Vẽ luồng vào/ra và ranh giới

Đặt mũi tên một chiều với tên dữ liệu có nghĩa. Với mỗi nơi nhận, phân biệt dữ liệu **chỉ đi qua**, được **lưu tạm**, được **lưu dài hạn** hay bị **biến đổi**.

Đánh dấu các ranh giới quan trọng: người dùng với ứng dụng, môi trường nội bộ khác nhau, sản xuất với kiểm thử, tổ chức với đối tác. Ranh giới có thể phụ thuộc tổ chức, môi trường và quyền sở hữu; không phải chỉ là đường firewall.

### Bước 5. Liên kết với inventory, classification và mục đích

Mỗi nguồn/kho lưu liên kết đến `asset_id` trong inventory; mỗi mũi tên quan trọng có `flow_id`. Bổ sung loại dữ liệu, nhãn nhạy cảm, mục đích, vai trò nhận, retention và cơ chế xử lý cuối vòng đời.

Nếu bản đồ phát hiện dữ liệu mới chưa có inventory, bổ sung vào **danh mục quản trị bởi quy trình phù hợp**; nếu một nhãn chỉ định ở mức database nhưng bản xuất kết hợp nhiều nhóm dữ liệu, yêu cầu phân loại lại ở mức tập dữ liệu.

### Bước 6. Đánh giá minimization và các điểm kiểm soát

Đặt câu hỏi cho từng luồng:

1. Có cần thu thập/truyền đủ tất cả field, tất cả bản ghi và toàn bộ lịch sử không?
2. Bên nhận có thể dùng **tham chiếu**, truy vấn đúng lúc hoặc dữ liệu tổng hợp thay vì lưu bản sao không?
3. Có cần giữ dữ liệu sau khi mục đích hoàn tất? TTL và retention có bằng chứng thực thi không?
4. Có chặn dữ liệu nhạy cảm vào log, trace, cache, queue hoặc môi trường test không?
5. Có quyền theo vai trò/mục đích, masking, mã hóa khi truyền/lưu và kiểm soát chia sẻ tương ứng không?
6. Khi dữ liệu bị sửa/xóa, những bản sao nào phải cập nhật, hết hạn hoặc được xử lý theo ngoại lệ?

Rủi ro của việc **chỉ gửi ID thay payload** cũng cần đánh giá: consumer có thể phụ thuộc API nguồn tại thời điểm nguồn gián đoạn. Minimize nhưng vẫn phải đạt yêu cầu khả dụng và phục hồi.

### Bước 7. Kiểm chứng và duy trì cập nhật

Cùng owner và đội kỹ thuật xác minh các luồng trọng yếu với bằng chứng như API contract, event schema, cấu hình deployment, log đã lọc an toàn, cấu hình retention hoặc thử nghiệm kiểm soát.

Cập nhật bản đồ khi thêm cột nhạy cảm, thay đổi API/event, đổi vendor, tạo bản export, thay đổi logic log hoặc backup, tách service, đổi nơi lưu hoặc mở rộng mục đích sử dụng. Một sơ đồ đẹp nhưng lỗi thời dễ dẫn đến đánh giá rủi ro sai.

## 7. Ví dụ xuyên suốt: dòng dữ liệu của một đơn hàng

Giả sử người mua đặt hàng qua web và cung cấp tên, số điện thoại, địa chỉ giao hàng. Hệ thống ghi đơn, gửi thông tin giao hàng cho một đối tác, phát biên nhận qua email, dùng log và backup để vận hành.

### 7.1. Bảng các luồng chính

| Flow ID | Nguồn → Đích | Dữ liệu và mục đích | Kiểm soát/câu hỏi cần xác minh |
|---|---|---|---|
| `F01` | Browser → Checkout API | Giỏ hàng, tên, địa chỉ, điện thoại để đặt/giao hàng | HTTPS, xác thực theo ngữ cảnh, validation; có log body không? |
| `F02` | Checkout API → Order DB | Mã đơn, mặt hàng, thông tin giao hàng | Quyền ghi/đọc, nhãn cột, retention theo mục đích |
| `F03` | Checkout API → Order Event | Mã đơn, sự kiện tạo đơn | Có vô tình phát toàn bộ hồ sơ khách hàng không? |
| `F04` | Shipping Worker → Partner API | Mã vận đơn, tên nhận, số liên lạc, địa chỉ | Giới hạn trường, đối tác được phê duyệt, retention/phạm vi sử dụng |
| `F05` | Partner API → Shipping Worker | Mã vận đơn, trạng thái giao | Có cần nhận thêm dữ liệu cá nhân không? |
| `F06` | Order DB → Backup | Bản sao dữ liệu phục hồi | Mã hóa, RPO/RTO, quyền khôi phục, retention, xử lý sau restore |
| `F07` | API/Worker → Log Collector | Request ID, mã lỗi, thời gian và metadata an toàn | Chặn payload nhạy cảm, secret, header/token trước khi ghi |
| `F08` | Order DB → BI Pipeline | Dữ liệu phục vụ phân tích đơn | Có thể tổng hợp theo tuần/vùng thay vì đồng bộ danh tính? |
| `F09` | Receipt Service → Email Provider | Địa chỉ email và biên nhận cần gửi | Bên nhận, phạm vi nội dung, bản lưu tại provider, điều kiện chia sẻ |
| `F10` | Database/Snapshot → Test Environment | Dữ liệu dùng kiểm thử | Ưu tiên synthetic data, biến đổi có xác minh, giới hạn quyền và thời gian |

Trong ví dụ, tên và địa chỉ của người nhận thường cần cho giao hàng; ngày sinh, mã xác thực hoặc tùy chọn tiếp thị không nhất thiết liên quan. Bản đồ giúp tìm thấy các nơi **vẫn chuyển toàn bộ object** và đánh giá liệu có thể giảm trường.

### 7.2. Phân rã một luồng rủi ro cao

Đối với `F04`, để xử lý chính xác cần xác minh:

- Tên, điện thoại, địa chỉ được lấy trực tiếp từ Order DB hay từ payload event?
- Có tạo file batch ngoài API không, hoặc có bản sao trong queue retry?
- Đối tác có nhận `customer_id` nội bộ? Họ có thực sự cần mã định danh có thể liên kết hồ sơ không?
- API gateway, hệ thống giám sát hoặc job xử lý lỗi có ghi nội dung request?
- Khi người mua sửa địa chỉ trước giờ giao, luồng nào cập nhật thông tin cho đối tác?
- Sau khi giao hàng, dữ liệu tại đối tác hết hạn theo điều kiện nào và ai xác nhận?

Nếu phát hiện một job xuất CSV để dự phòng, hãy thêm **flow mới**; không coi đây chỉ là thuộc tính của luồng API. Tệp CSV có thể tạo một chuỗi người nhận và vòng đời độc lập.

### 7.3. Trước và sau khi tối giản

| Thành phần | Trước | Sau khi rà soát bản đồ |
|---|---|---|
| Event tạo đơn | Toàn bộ object khách hàng | Chỉ mã đơn, loại sự kiện và những metadata cần thiết |
| Đối tác vận chuyển | Nhận cả ngày sinh, trạng thái marketing và lịch sử mua | Chỉ bộ trường cần cho đơn đang giao |
| Log lỗi | Raw request body và response chứa số điện thoại/địa chỉ | Request ID, mã lỗi, trạng thái; redaction dữ liệu nhạy cảm |
| Báo cáo | Sao chép chi tiết người mua vào kho phân tích | Dùng dữ liệu tổng hợp phù hợp mục đích; xem xét khả năng tái nhận diện |
| Staging | Khôi phục dữ liệu production thường xuyên | Dùng dữ liệu tổng hợp hoặc ngoại lệ xử lý dữ liệu đã biến đổi có kiểm soát |
| Backup | Bản lưu không rõ người phụ trách và retention | Kiểm kê, xác định mục tiêu khôi phục và quy tắc vòng đời |

Việc giảm dữ liệu trên đường truyền không tự động bảo vệ những bản sao đã có. Cần cập nhật inventory, rà soát bản xuất và lịch sử dữ liệu theo chính sách đã phê duyệt.

## 8. Áp dụng bản đồ cho masking, retention và xóa dữ liệu

### 8.1. Masking phải đặt đúng điểm dữ liệu lộ ra

Giả sử nhân viên hỗ trợ xem số điện thoại trên giao diện. Che `0901234567` thành `090****567` ở UI giảm lộ thông tin trực quan, nhưng số gốc có thể vẫn nằm ở API response, browser cache, log, cơ sở dữ liệu hoặc file export.

Nhờ bản đồ, nhóm thực hiện có thể đánh dấu các **điểm hiển thị, chuyển dữ liệu và lưu dữ liệu** cần kiểm soát riêng: hạn chế trường API trả về, quyền đọc giá trị đầy đủ, redaction ở log, kiểm soát xuất, và xử lý dữ liệu trong cache. Masking không đồng nghĩa xóa, ẩn danh hóa hoặc thay quyền truy cập.

### 8.2. Retention phải đi theo từng kho và bản sao

Không nên gắn một con số thời hạn giống nhau cho mọi nơi. Dữ liệu trong Order DB, queue, cache, log, backup, file export và bên thứ ba phục vụ mục đích và nghĩa vụ khác nhau.

Một bản đồ quản trị nên chỉ ra **trigger retention** (ví dụ đơn hàng hoàn tất), thời gian giữ theo chính sách, cơ chế hết hạn, owner, ngoại lệ, bằng chứng thực thi và điểm downstream liên quan. Các mốc thời gian trong ví dụ học tập không phải thời hạn pháp lý phổ quát.

### 8.3. Truy vết yêu cầu sửa/xóa

Một yêu cầu xóa dữ liệu hợp lệ có thể diễn ra như sau:

```mermaid
flowchart TD
    R[Yêu cầu xử lý dữ liệu] --> V[Xác minh phạm vi và ngoại lệ]
    V --> I[Tra inventory và bản đồ luồng]
    I --> DB[(Dữ liệu nguồn)]
    I --> C[(Cache / Index)]
    I --> E[(Export / Analytics)]
    I --> P[Đối tác bên ngoài]
    I --> B[(Backup / Archive)]
    DB --> X[Xác nhận kết quả hoặc ghi ngoại lệ]
    C --> X
    E --> X
    P --> X
    B --> X
    X --> A[Cập nhật bằng chứng và theo dõi tồn đọng]
```

Các nhánh không đồng nghĩa **được phép hoặc có thể xóa tức thì**. Ví dụ, một số backup bất biến hoặc dữ liệu thuộc nghĩa vụ lưu giữ cần được xử lý theo retention, hạn chế truy cập và quy trình khôi phục được phê duyệt. Đối tác có thể phải xác nhận thực thi theo thỏa thuận. Nếu khôi phục backup cũ, cần cơ chế xử lý để dữ liệu đã được xóa hợp lệ không vô tình tái xuất hiện trong hệ thống hoạt động.

Bằng chứng xóa nên là metadata như mã yêu cầu, thời điểm, tài sản, kết quả và ngoại lệ; không phải một bản sao mới chứa thông tin nhạy cảm của người yêu cầu.

## 9. Các điểm khó và sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ vẽ service và database | Không thấy loại dữ liệu, mục đích, bản sao, người nhận | Gắn `flow_id`, tên dữ liệu, nơi lưu và metadata quản trị |
| Chỉ vẽ đường request đồng bộ | Bỏ sót queue retry, batch, log, backup và export | Rà soát luồng bất đồng bộ, luồng tạm và luồng thủ công |
| Coi mọi mũi tên là hai chiều | Không biết chiều truyền và dữ liệu trả về | Đặt hai luồng riêng với tên dữ liệu chính xác |
| Không đánh dấu ranh giới | Dữ liệu ra khỏi tổ chức hoặc qua môi trường test nhưng chưa được kiểm soát | Ghi trust boundary, owner và điều kiện chia sẻ |
| Gắn nhãn ở nguồn rồi mặc định downstream an toàn | Tập dữ liệu kết hợp hoặc bản xuất có thể có rủi ro khác | Kiểm tra nhãn, quyền, masking và nơi nhận ở từng luồng |
| Vẽ theo thiết kế mà không đối chiếu thực tế | Có thể tồn tại export thủ công, log payload, workflow cũ | Phối hợp schema, config, code, vận hành, owner và evidence |
| Không ghi trạng thái chưa chắc chắn | Quyết định dựa trên thông tin chưa kiểm chứng | Dùng `needs_review` và giao owner xác minh |
| Chỉ quan tâm luồng dữ liệu vào | Không theo được retention, xóa và bản sao phát sinh | Bổ sung luồng ra, backup, archive, downstream và vòng đời |
| Đưa dữ liệu thật vào sơ đồ công khai | Tạo thêm một nơi lộ dữ liệu và topology nhạy cảm | Dùng tên field, nhóm dữ liệu, định danh giả; hạn quyền truy cập sơ đồ |
| Không cập nhật sau release | Sơ đồ trở thành tài liệu cũ | Gắn cập nhật với thay đổi schema, API, vendor, log, backup |

### 9.1. Khi nào cần bản đồ mức cột hoặc mức bản ghi?

Không nên mặc định rằng mọi luồng đều cần lineage cấp cột ngay từ đầu. Ưu tiên mô tả sâu khi có:

- Dữ liệu nhạy cảm cao hoặc bí mật xác thực.
- Luồng từ production sang test hoặc sang bên thứ ba.
- Dữ liệu được kết hợp có nguy cơ tái nhận diện.
- Yêu cầu masking, retention và xóa cần xác định chính xác đường lan truyền.
- Chuyển đổi làm thay đổi ý nghĩa hoặc chất lượng dữ liệu.
- Một thay đổi schema có thể ảnh hưởng nhiều bảng, báo cáo hoặc nơi nhận.

Ở các luồng thấp rủi ro và ổn định, level 1 cùng metadata có thể đủ; quyết định cần theo nhu cầu rà soát.

## 10. Bài thực hành: lập bản đồ luồng dữ liệu cho tính năng gửi biên nhận

**Tình huống:** Người dùng mua hàng và yêu cầu nhận biên nhận điện tử. Checkout API lấy email khách hàng và thông tin đơn, Receipt Service tạo PDF, lưu PDF bảy ngày trong object storage để tải lại, chuyển PDF tới nhà cung cấp email. Hệ thống ghi log trạng thái gửi; object storage có backup; đội phân tích chỉ cần thống kê số biên nhận gửi thành công.

**Yêu cầu thực hiện:**

1. Vẽ **sơ đồ ngữ cảnh** với khách hàng, hệ thống gửi biên nhận và nhà cung cấp email.
2. Phân rã thành **level 1** gồm Checkout API, Order DB, Receipt Service, PDF Storage, Email Adapter, Log Collector, Backup và BI nếu cần.
3. Đánh số tối thiểu tám `flow_id` và điền metadata cho từng luồng: nguồn, đích, loại dữ liệu, mục đích, owner, nơi nhận, retention hoặc trạng thái cần xác minh.
4. Đánh dấu ranh giới giữa hệ thống nội bộ với email provider và giữa production với bất kỳ môi trường test nào.
5. Chỉ ra ít nhất ba đường có thể làm phát sinh bản sao dữ liệu nhạy cảm: PDF tạm, log lỗi, retry, backup, email đã gửi hoặc file tải về.
6. Đề xuất cách **giảm dữ liệu** trong log và kho phân tích, hạn chế quyền tải PDF và xử lý việc PDF hết hạn bảy ngày.
7. Mô tả điều kiện cần kiểm tra trước khi tuyên bố đã xóa toàn bộ biên nhận ở mọi nơi; đặc biệt xét dữ liệu tại email provider và bản sao lưu.

### 10.1. Gợi ý phân rã

```mermaid
flowchart LR
    C[Khách hàng] -->|Đặt hàng, email| O[Checkout API]
    O -->|Đơn hàng| D[(Order DB)]
    D -->|Dữ liệu đủ lập biên nhận| R[Receipt Service]
    R -->|PDF biên nhận| S[(PDF Storage)]
    R -->|PDF và email nhận| E[Email Adapter]
    E -->|Thông điệp, đính kèm| P[Email Provider]
    E -->|Mã trạng thái và request ID| L[(Log Collector)]
    S -->|Bản sao phục hồi| B[(Backup)]
    E -->|Chỉ số thành công theo ngày| A[(Analytics)]
```

Bản đồ này chỉ là ví dụ kiến trúc. Một triển khai thực tế có thể có queue, retry, gateway, file tạm khi dựng PDF và cache tải lại; hãy bổ sung sau khi xác minh.

### 10.2. Bảng mẫu cho các luồng

| Flow | Data category | Mục đích và điểm cần kiểm tra |
|---|---|---|
| `O → D` | Thông tin đơn và liên hệ | Xác định trường cần lưu, quyền và retention của đơn |
| `D → R` | Dữ liệu lập biên nhận | Chỉ lấy trường cần trên PDF, không lấy toàn bộ hồ sơ |
| `R → S` | PDF chứa dữ liệu khách hàng | Quyền xem, link tải, TTL bảy ngày ở storage, bản sao khác |
| `R → E → P` | Email và PDF | Đối tác được phép nhận, có lưu bản đính kèm không, thời hạn/điều kiện xóa |
| `E → L` | Trạng thái gửi | Không lưu raw PDF, email hay token nếu không phục vụ nhu cầu hợp lệ |
| `S → B` | Backup PDF | Retention và cách tránh khôi phục PDF đã hết hạn vào hệ thống hoạt động |
| `E → A` | Số gửi thành công | Chỉ chuyển số liệu tổng hợp cần thống kê, đánh giá khả năng nhận diện lại |

**Đối chiếu kết quả:** Nếu người duyệt có thể tìm được nơi email/PDF xuất hiện, người nhận có quyền, mục đích và thời hạn tương ứng, cách giảm dữ liệu và khả năng truy vết khi xóa, bản đồ đã phục vụ được mục đích quản trị. Không cần đưa thông tin khách hàng thật vào hình hoặc bảng.

## 11. Checklist dùng trong thiết kế và rà soát

- [ ] Đã nêu rõ phạm vi, quy trình, owner, phiên bản và ngày xác minh bản đồ.
- [ ] Đã xác định nguồn dữ liệu, tiến trình xử lý, kho lưu, chủ thể bên ngoài và các luồng vào/ra.
- [ ] Mỗi mũi tên quan trọng có tên dữ liệu, chiều truyền và `flow_id`.
- [ ] Có mô tả field hoặc data category, mục đích, người nhận, biến đổi và nhãn nhạy cảm.
- [ ] Có ranh giới giữa hệ thống, môi trường, tổ chức và đối tác cần kiểm soát.
- [ ] Đã kiểm tra cache, queue, retry, log, trace, export, backup, staging, BI và file thủ công.
- [ ] Các kho và luồng liên kết tới data inventory và lineage ở mức cần thiết.
- [ ] Đã đánh giá giới hạn thu thập, hạn chế chia sẻ, masking và quyền truy cập.
- [ ] Có retention, điểm xóa/hết hạn, ngoại lệ backup và cách xác minh khi cần.
- [ ] Có quy trình đối chiếu thiết kế với thực tế và cập nhật sau thay đổi.

**Ghi nhớ:** Bản đồ luồng dữ liệu giúp biến câu hỏi “dữ liệu nằm ở đâu?” thành câu trả lời đầy đủ hơn: **dữ liệu đến từ đâu, đi qua đâu, được sao chép hoặc biến đổi thế nào, tới tay ai và tồn tại bao lâu**. Khi kết hợp với kiểm kê, phân loại và tối thiểu hóa, nó giúp đưa biện pháp bảo vệ vào đúng điểm trên toàn bộ vòng đời dữ liệu.
