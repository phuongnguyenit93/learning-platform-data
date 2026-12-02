# Access log, inventory và phân tích hoạt động bucket trên Alibaba Cloud OSS

> **Chương:** Object Storage Service  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, kết hợp ECS/SAE/ACK, VPC, OSS, RDS, CDN, phân quyền RAM, giám sát và kiểm soát chi phí. Trọng tâm của bài là **thu thập bằng chứng truy cập object, kiểm kê dữ liệu và phân tích hành vi bucket** mà không đánh đổi bảo mật, quyền riêng tư và khả năng phục hồi.

## 1. Tại sao cần quan sát một OSS bucket?

Một ứng dụng `document-service` lưu hóa đơn vào OSS. Sau vài tháng, nhóm vận hành nhận được bốn câu hỏi:

1. Vì sao khách hàng tải hóa đơn từ `/tenants/t-17/invoices/...` bị lỗi `403 AccessDenied`?
2. Vì sao hóa đơn cũ vẫn chiếm dung lượng dù ứng dụng đã đánh dấu `DELETED` trong RDS?
3. Bucket nào, prefix nào và nhóm dữ liệu nào khiến hóa đơn lưu trữ tăng nhanh?
4. Nếu có nghi vấn truy cập trái phép, có thể xác định **ai, lúc nào, từ đâu, thao tác gì và kết quả ra sao** không?

Không một nguồn dữ liệu riêng lẻ trả lời đủ cả bốn. Thông thường cần kết hợp:

- **Access log:** ghi nhận các request truy cập OSS theo tính năng logging được bật.
- **Inventory:** xuất danh sách object cùng thuộc tính tại một thời điểm/lần kiểm kê.
- **Monitoring/metrics:** theo dõi xu hướng request, độ trễ, lỗi, storage và traffic.
- **Audit/control-plane events:** điều tra ai đổi policy, public access, encryption hoặc lifecycle.
- **Application logs và metadata RDS:** biết request thuộc tenant/file nào và nghiệp vụ đã làm gì.
- **Billing/usage reports:** xác định lượng sử dụng và phí thực tế.

Sau bài học, bạn có thể:

1. Phân biệt access log, inventory, metric, audit event và business log.
2. Thiết kế bucket đích, quyền ghi, lịch thu thập, retention và phân tích log/inventory an toàn.
3. Truy vết request bằng timestamp, bucket, object key, operation, HTTP status và request ID.
4. Phân tích log bằng truy vấn minh họa để tìm `403`, `404`, lưu lượng tăng, object hot và requester bất thường.
5. Sử dụng inventory để kiểm tra object cũ, storage class, versioning, lifecycle và chi phí theo prefix/tenant.
6. Kết hợp Spring Boot + OSS + RDS + SLS/CloudMonitor để xử lý sự cố và lên kế hoạch tăng trưởng.
7. Xây dựng bài lab có dữ liệu giả, kiểm thử quyền, cảnh báo và quy trình khôi phục/rollback.

**Phạm vi:** Alibaba Cloud OSS có nhiều khả năng logging, inventory và monitoring với cấu hình, trường dữ liệu, quyền, giới hạn, định dạng output, phí và hỗ trợ theo Region/phiên bản có thể khác nhau. Các ví dụ dưới đây là thiết kế và minh họa; không được xem là cú pháp API hoặc cấu hình Console bất biến. Khi dùng thật cần đối chiếu tài liệu chính thức của từng tính năng.

## 2. Năm câu hỏi, năm lớp bằng chứng

| Câu hỏi | Nguồn quan sát chính | Điều nguồn đó không khẳng định |
| --- | --- | --- |
| “Request GET nào tới OSS trả 403?” | OSS server access log hoặc request logging tương ứng | Không tự chứng minh nguyên nhân IAM/policy |
| “Bucket đang có những object gì?” | OSS inventory và đối chiếu listing khi cần | Không phản ánh tức thời mọi thay đổi sau thời điểm kiểm kê |
| “Tỷ lệ 4xx/5xx có tăng không?” | CloudMonitor/OSS metrics, SLS analytics nếu cấu hình | Không giải thích chính xác request lỗi nào nếu thiếu log |
| “Ai sửa bucket policy?” | Audit trail/control-plane event phù hợp | Không thay thế log truy cập từng object |
| “File nào thuộc tenant A?” | RDS metadata và application authorization | Không chứng minh object thật còn tồn tại trong OSS |

Một request có thể đi qua nhiều thành phần:

```mermaid
flowchart LR
    Client["Browser / mobile"] --> CDN["CDN / reverse proxy\nnếu sử dụng"]
    CDN --> OSS["Alibaba Cloud OSS\nprivate bucket"]
    Client --> API["Spring Boot API"]
    API --> RDS[("RDS metadata")]
    API --> OSS
    OSS -. "Access records" .-> LogBucket["Bucket log đích\nđược bảo vệ"]
    OSS -. "Inventory snapshot" .-> InventoryBucket["Bucket inventory đích"]
    OSS -. "Metrics" .-> Monitor["CloudMonitor / observability"]
    API -. "Business/audit logs" .-> SLS["Simple Log Service"]
    LogBucket --> Analytics["Batch analytics / lake / SLS"]
    InventoryBucket --> Analytics
```

Sơ đồ thể hiện các luồng **khái niệm**, không khẳng định mỗi nguồn tự động gửi sang mọi thành phần. Chẳng hạn, OSS access logging cần cấu hình; phân tích từ file log có thể cần một pipeline ingest. Nếu CDN trả `HIT` mà không đi tới OSS, **access log của OSS sẽ không có một origin request tương ứng**. Muốn hiểu traffic người dùng cuối, cần kết hợp **CDN access log** với OSS origin log.

## 3. Access log là gì?

**Server access logging** của OSS ghi nhận thông tin về request được xử lý bởi dịch vụ theo phạm vi và điều kiện tính năng. Bản ghi thường có các chiều phục vụ điều tra, như thời điểm, bucket, object/key, operation, địa chỉ client, request ID, mã trạng thái HTTP, dung lượng truyền hoặc thời gian xử lý khi trường đó được cung cấp.

Ví dụ minh họa một dòng log **đã chuẩn hóa bởi pipeline của tổ chức**:

```json
{
  "time": "2026-11-29T03:15:22Z",
  "bucket": "lab-private-documents",
  "operation": "GetObject",
  "object_key": "tenants/t-17/invoices/demo-001.pdf",
  "http_status": 403,
  "request_id": "SYNTHETIC-REQUEST-001",
  "remote_ip": "192.0.2.25",
  "requester": "demo-principal",
  "response_bytes": 0,
  "latency_ms": 42
}
```

Đây **không phải định dạng raw log chính thức của Alibaba Cloud OSS**. Tên field, cấu trúc, encoding, giá trị operation, IP, kích thước và latency phải lấy theo tài liệu dịch vụ và file thực tế. Địa chỉ `192.0.2.25` và request ID trên là giả lập cho tài liệu, không phải sự kiện có thật.

### 3.1. Dùng access log để điều tra gì?

- Truy vấn `GET`/`HEAD`/`PUT`/`DELETE` hoặc các operation tương ứng của OSS.
- Request `403`, `404`, `429` hoặc `5xx` bất thường, nếu tính năng log ghi nhận các trường hợp đó.
- Một object hoặc prefix bị đọc nhiều lần ngoài dự kiến.
- Nguồn request lạ, thời điểm bất thường, user agent hoặc principal mới xuất hiện.
- Thay đổi về kích thước response, tốc độ và thời gian xử lý theo trường được ghi.
- So sánh request từ backend Spring Boot, CDN origin hoặc client dùng URL ký.
- Truy vết sự cố thông qua **OSS request ID** và thông tin ứng dụng.

**Lưu ý quan trọng:** access log là bằng chứng về những request mà hệ thống logging ghi nhận. Nó không tự khẳng định một operation là độc hại, không chắc mọi request thất bại đều được log theo cùng cách, và không bảo đảm phản ánh tất cả hoạt động CDN/client nếu request không tới OSS.

### 3.2. Có thể coi access log là real-time không?

Không nên. Với server access logging dạng **ghi file vào OSS**, việc xuất log thường có độ trễ/batching theo cơ chế sản phẩm. Người quản trị phải kiểm tra lịch xuất, độ trễ thường gặp và chính sách delivery/retry. Nếu muốn phát hiện sự cố ngay trong vài phút, cân nhắc dịch vụ **real-time log query/analytics** tương ứng (nếu hỗ trợ) hoặc metric/cảnh báo khác. Không thiết kế cảnh báo bảo mật yêu cầu tức thời chỉ dựa vào một object log xuất sau.

### 3.3. Không suy diễn “không thấy log nghĩa là không ai truy cập”

Một bản ghi không xuất hiện có thể vì:

- Logging chưa được bật khi request xảy ra.
- Request đi vào CDN và được trả từ cache, không tới OSS.
- Pipeline chưa ingest tới thời điểm cần phân tích.
- Log đang trong cửa sổ trễ hoặc file không được ghi do lỗi quyền/cấu hình.
- Bộ lọc/truy vấn bỏ sót status, operation, prefix hoặc timezone.
- Logging chỉ hỗ trợ một tập hoạt động/trường nhất định.
- Thời hạn retention đã xóa log cũ.

Với điều tra bảo mật, ghi rõ **khoảng trống quan sát** thay vì khẳng định tuyệt đối “không có truy cập”.

## 4. Cấu hình nguồn và đích của access logging

Một cấu hình thường có các quyết định:

1. **Source bucket:** bucket chứa object cần quan sát, ví dụ `acme-prod-documents`.
2. **Target bucket:** nơi nhận file log theo khả năng của dịch vụ, ví dụ `acme-prod-audit-logs`.
3. **Prefix log:** một namespace để tách nhóm nguồn và giúp quản lý lifecycle.
4. **Quyền ghi log:** cơ chế service principal/policy mà Alibaba Cloud OSS yêu cầu.
5. **Quyền đọc log:** chỉ nhóm vận hành/audit được phê duyệt; không tự mở cho runtime ứng dụng.
6. **Encryption và retention:** bảo vệ file log tương ứng phân loại dữ liệu.
7. **Pipeline:** đọc các log object mới, chuẩn hóa và đưa vào SLS/data lake hoặc công cụ truy vấn.
8. **Validation:** tạo request test, chờ theo lịch delivery và xác nhận file log thực tế xuất hiện.

```text
Source bucket:  acme-prod-documents
Target bucket:  acme-prod-audit-logs
Logical prefix: oss-access/source=documents/
Consumers:      security-analytics-role, platform-observer-role
Retention:      approved logging policy
```

Các tên chỉ là ví dụ. Không đưa tên bucket ví dụ vào production; bucket name phải hợp lệ, duy nhất theo quy tắc OSS và được kiểm tra Region. Điều kiện target bucket nằm cùng Region hay giới hạn target/cross-account **phải kiểm tra theo tính năng server access logging đang dùng**. Không thiết kế delivery xuyên Region nếu dịch vụ không hỗ trợ.

### 4.1. Tại sao nên dùng log bucket riêng?

- Tránh trộn hàng triệu object log với dữ liệu nghiệp vụ của khách.
- Phân quyền đọc log khác quyền đọc file khách hàng; app runtime không nhất thiết được phép đọc access log.
- Đặt lifecycle/retention/encryption và bảng phân bổ chi phí độc lập.
- Tránh việc xóa hoặc dọn dữ liệu nghiệp vụ vô tình xóa bằng chứng điều tra.
- Đơn giản hóa pipeline phân tích với prefix cố định.

Nếu nhiều source buckets cùng ghi một target bucket, tách prefix cho mỗi source và environment để tránh nhầm nguồn. **Không tự trỏ output vào chính một prefix nguồn đang được log và phân tích lại vô hạn**; cần đánh giá hành vi hệ thống khi target bucket cũng bật logging, tránh vòng lặp và bùng nổ log.

### 4.2. Nguyên tắc bảo vệ log bucket

| Kiểm soát | Mục tiêu |
| --- | --- |
| Private access + Block Public Access nếu hỗ trợ | Không để anonymous đọc object log |
| RAM least privilege | Chỉ writer/reader phù hợp có đúng quyền |
| Encryption/TLS | Bảo vệ log ở trạng thái lưu và truyền |
| Retention/lifecycle có phê duyệt | Đủ thời gian điều tra và tránh giữ vô hạn |
| Versioning/Object Lock nếu phù hợp | Giảm nguy cơ xóa/ghi đè bằng chứng không đúng |
| Audit thay đổi policy | Biết ai tắt logging, mở quyền hoặc xóa log |
| Monitoring log delivery | Phát hiện log không được xuất hoặc pipeline ngừng |
| Tách production khỏi non-production | Tránh developer nhìn thấy log khách hàng thật |

Access log có thể chứa IP, object key, thời điểm, principal, Referer, User-Agent và các thông tin nhạy cảm khác tùy định dạng. Vì vậy, bản thân **file log là dữ liệu cần được phân loại và bảo vệ**, không phải “chỉ metadata vô hại”.

### 4.3. Các bước triển khai ở Console/API

Quy trình chức năng:

1. Kiểm tra quyền owner và Region của source bucket.
2. Tạo/chọn target bucket log đúng điều kiện sản phẩm.
3. Cấu hình quyền ghi/delivery theo hướng dẫn OSS chính thức.
4. Chọn prefix tổ chức file log và bật server access logging.
5. Lưu cấu hình, kiểm tra audit event của thay đổi.
6. Phát sinh các request test `PUT/GET/HEAD` từ principal thử nghiệm.
7. Chờ đủ chu kỳ delivery; xác nhận log files đã xuất.
8. Kiểm tra parser có đọc được **format thực** và không lẫn dữ liệu giả.
9. Bật cảnh báo nếu log delivery trễ hoặc gián đoạn theo khả năng giám sát.
10. Đưa cấu hình vào IaC/automation sau khi đã xác nhận schema API phù hợp.

Không suy rằng thao tác bật logging là hồi tố. Access logging thường không tạo lại lịch sử request trước khi được kích hoạt.

## 5. Đọc một access log đúng cách

Một bản ghi cần được diễn giải với ngữ cảnh:

| Chiều thông tin | Câu hỏi | Cảnh báo |
| --- | --- | --- |
| Timestamp | Request xảy ra lúc nào? | Chuẩn hóa UTC/timezone |
| Operation/method | GET, PUT, DELETE, LIST hay thao tác khác? | Method HTTP không luôn đồng nghĩa một loại operation OSS |
| Bucket/object key | Resource nào? | Key có thể chứa dữ liệu nhạy cảm; encoding đặc biệt |
| HTTP status | 2xx, 3xx, 4xx, 5xx? | 403 có nhiều nguyên nhân, 404 không luôn là lỗi ứng dụng |
| Request ID | Có thể tra cứu sự cố cụ thể? | Cần ID chính xác, không tự tạo ID tương đương |
| Principal/access identity | Tài khoản/role nào? | Signed URL hoặc proxy có thể làm lớp danh tính bị ẩn |
| Client IP | Nguồn kết nối ghi nhận là gì? | Có thể là proxy/CDN/NAT, không phải IP thiết bị cuối |
| Request/response bytes | Bao nhiêu dữ liệu được truyền? | Cần phân biệt object size với network bytes |
| Latency | Request mất bao lâu? | Phân biệt OSS server latency với tổng latency của client |

### 5.1. Phân biệt 403 và 404

**403 AccessDenied** có thể do RAM role/policy, bucket policy, ACL, object lock/conditions, encryption/KMS hoặc URL ký hết hạn/sai scope. Ngoài ra, với những thiết kế ẩn thông tin đối tượng, response có thể cố tình không lộ object tồn tại hay không. Cần xem cả OSS error code chính thức và request ID khi có.

**404 NotFound/NoSuchKey** thường gợi ý object key/version không tồn tại theo request, nhưng cũng có thể liên quan tới delete marker, cấu hình endpoint/key/URL encoding, dữ liệu chưa copy hoặc việc đồng bộ metadata RDS với OSS bị lệch. Không xóa dữ liệu hoặc cấp quyền `oss:*` chỉ để né lỗi.

### 5.2. Request ID là công cụ nối các hệ thống

Một request tới OSS có thể trả **OSS request ID** trong response/header/SDK exception theo phiên bản API. Nên ghi nhận ID đó khi xử lý sự cố nhưng không log chữ ký, credential hoặc nội dung file.

Ví dụ chuỗi điều tra:

```text
Client request:
  app_trace_id = trace-72b1
  file_id      = f-1001
  tenant_id    = t-17

Application:
  API GET /files/f-1001
  authorization = allowed
  oss_request_id = <id from OSS response or exception>
  app_status = 502 due to OSS 403

OSS evidence:
  same request ID (if recorded)
  source bucket/key
  operation and HTTP status
  principal / request time

Control-plane audit:
  recent change to RAM role or bucket policy, if any
```

Đây là dữ liệu giả lập, không phải log chuẩn. **App trace ID và OSS request ID là hai định danh khác nhau**. Chúng chỉ được nối với nhau nếu ứng dụng chủ động ghi quan hệ hoặc pipeline có thông tin tương ứng.

### 5.3. Đồng bộ thời gian

Trong phân tích lỗi, dùng UTC ở data lake/SLS để đối chiếu thời điểm; hiển thị giờ Việt Nam khi cần báo cáo vận hành. Ghi rõ timezone nguồn và định dạng timestamp. Không so sánh chuỗi ngày giờ của server Java với access log đã chuẩn hóa nếu chưa chuyển về cùng timezone; lệch vài giờ có thể khiến điều tra kết luận sai.

## 6. OSS Inventory: bản kiểm kê, không phải danh sách request

**OSS Inventory** là chức năng xuất báo cáo về các object trong một bucket theo lịch/cấu hình được hỗ trợ. Mỗi record có thể mô tả object key, kích thước, last modified, storage class, encryption/metadata, version hoặc các thuộc tính khác theo trường được lựa chọn và tính năng của dịch vụ.

Khác biệt lớn:

- **Access log:** request *đã làm gì* với một object.
- **Inventory:** bucket *có những object nào và thuộc tính gì* tại thời điểm/lần kiểm kê.

Một object không ai truy cập trong nhiều năm vẫn có thể xuất hiện trong inventory. Một request `GET` thất bại tới key không tồn tại vẫn có thể xuất hiện trong access log (theo phạm vi logging) nhưng không tạo object trong inventory.

### 6.1. Ví dụ dữ liệu inventory đã chuẩn hóa

```csv
bucket,key,size_bytes,last_modified_utc,storage_class,version_id
lab-private-documents,tenants/t-17/invoices/demo-001.pdf,184320,2026-11-01T10:00:00Z,Standard,illustrative-version-1
lab-private-documents,tenants/t-17/exports/tmp-001.csv,5242880,2026-10-02T03:00:00Z,Standard,illustrative-version-2
lab-private-documents,tenants/t-26/invoices/demo-002.pdf,204800,2026-11-03T12:00:00Z,Standard,illustrative-version-3
```

Các cột và giá trị trên là **schema mẫu do nhóm tự chuẩn hóa**, không phải file định dạng inventory mặc định được cam kết. Tùy cấu hình, inventory có thể xuất manifest và nhiều file dữ liệu với định dạng/field khác; cần tham khảo đặc tả parser hiện hành và hiểu scope versioned/noncurrent khi bật versioning.

### 6.2. Inventory phù hợp giải quyết việc gì?

1. Phát hiện file tạm không được dọn.
2. Đếm object và dung lượng theo tenant/prefix/nhóm dữ liệu.
3. Tìm object lớn, object lưu lâu không còn trong catalog nghiệp vụ.
4. Kiểm toán storage class hoặc trạng thái encryption khi field hỗ trợ.
5. Đối chiếu object thực tế với metadata RDS trước migration/cleanup.
6. Lập kế hoạch lifecycle, replication/DR và phân bổ chi phí.
7. Xác minh một đợt copy/migration có độ bao phủ mong muốn sau khi đối chiếu thời điểm.
8. Kiểm tra noncurrent versions khi chế độ kiểm kê hỗ trợ.

Inventory **không phải query thời gian thực**. Nếu cần xác minh việc vừa upload hoặc xóa một file, dùng API HEAD/GetObject/Version listing theo quyền và khả năng dịch vụ; không đợi inventory mới rồi coi inventory cũ là trạng thái hiện tại.

## 7. Thiết kế inventory job và nơi lưu output

Một inventory job cần quyết định:

- **Source bucket** cần kiểm kê.
- **Toàn bucket hay một prefix/đối tượng cụ thể** theo khả năng filter.
- **Lịch xuất** được OSS hỗ trợ và mục tiêu freshness.
- **Bao gồm current object hay versioning/noncurrent versions** khi tính năng có.
- **Danh sách metadata fields** được hỗ trợ.
- **Định dạng output** và cách parser xử lý manifest/part files.
- **Destination bucket/prefix** nhận inventory; điều kiện Region, quyền và encryption tương ứng.
- **Retention** của các lần inventory cũ.
- **Owner và consumer** của báo cáo; quyền đọc/report chia theo nhóm.
- **Monitoring** job thất bại hoặc output trễ.

```mermaid
flowchart LR
    Source["OSS source bucket\nprivate documents"] --> Job["Scheduled inventory job"]
    Job --> Dest["Inventory output bucket\nprotected prefix"]
    Dest --> Parse["Validate manifest and files"]
    Parse --> Lake["Normalized inventory table\nsnapshot_date"]
    Lake --> Cost["Storage / cost analytics"]
    Lake --> Audit["Orphan / retention analysis"]
    Lake --> DR["Migration / reconciliation"]
```

**Destination phải được bảo vệ:** inventory listing có thể bộc lộ toàn bộ object key, cấu trúc tenant và phân loại dữ liệu. Đừng lưu inventory của bucket private vào public asset bucket/CDN origin, hoặc cấp quyền đọc output cho principal không được phê duyệt.

### 7.1. Mục tiêu freshness và giới hạn của báo cáo

Nếu inventory chạy theo lịch định kỳ, nó thể hiện **một lần quan sát có điều kiện**, không đảm bảo mọi thay đổi diễn ra đồng thời lúc job quét đều nằm ở một snapshot atomic kiểu database transaction. Khi so sánh hai lần kiểm kê, cần nhận biết điều kiện về thời gian, độ trễ và các object được tạo/xóa giữa hai lần.

Với hoạt động đối chiếu quan trọng, dùng `snapshot_date`, `job_id` hoặc manifest ID làm khóa nguồn. Không gộp tất cả file output của nhiều lần inventory vào một bảng hiện trạng mà không có trường kỳ kiểm kê.

### 7.2. Versioning làm thay đổi số lượng object

Bucket bật versioning có thể giữ nhiều version cho cùng key. Khi phân tích:

- Phân biệt **logical key count** với **physical version/object count**.
- Xác định current version, noncurrent version và delete markers theo trường/phạm vi inventory hỗ trợ.
- Dung lượng billable có thể gồm các version cũ chưa được dọn.
- Xóa key theo API thông thường có thể không xóa mọi version.
- Chính sách retention/Object Lock có thể cấm xóa version trong thời hạn bảo vệ.

Không kết luận “tenant đã được xóa sạch” chỉ vì inventory hiện tại không còn liệt kê current object. Cần xác minh toàn bộ phiên bản và các bản sao/backup/replica theo chính sách.

## 8. Phân biệt monitoring metrics, access log và audit trail

OSS có thể tích hợp với hệ thống giám sát và audit trên Alibaba Cloud. Mỗi nguồn có độ chi tiết, độ trễ và phạm vi riêng.

| Nguồn | Câu hỏi hỗ trợ | Độ chi tiết | Không dùng thay |
| --- | --- | --- | --- |
| OSS server access log | Request object/bucket nào, status gì? | Thường từng request trong phạm vi logging | Control-plane audit toàn tài khoản |
| OSS inventory | Bucket có key/size/class/version gì? | Từng object/kỳ kiểm kê | Real-time request trace |
| OSS/CloudMonitor metrics | Có lỗi, latency, requests, traffic tăng không? | Chỉ số tổng hợp theo chiều sẵn có | Log của từng request |
| ActionTrail/audit events | Ai/cái gì thay đổi tài nguyên và cấu hình? | Sự kiện theo phạm vi tính năng | Không mặc định là access log đầy đủ cho mọi data-plane request |
| SLS/application logs | Spring Boot gọi API nào, user/tenant nào? | Log nghiệp vụ do app instrument | Không chứng minh object tồn tại nếu không hỏi OSS |
| Billing reports | Bucket/Region/storage/request/traffic tiêu thụ bao nhiêu? | Dữ liệu sử dụng/chi phí | Phân tích phân quyền từng request |

### 8.1. Phạm vi ActionTrail

Audit trail giúp điều tra hoạt động quản trị khi sự kiện được dịch vụ hỗ trợ/ghi nhận, chẳng hạn thay đổi bucket policy, lifecycle hoặc logging. Một access log `GetObject` và sự kiện chỉnh policy là hai loại chứng cứ khác nhau. Nếu yêu cầu theo dõi data-plane operation, cần xác nhận **chính xác loại event/API được ActionTrail hỗ trợ và cấu hình bật** thay vì giả định mọi request OSS luôn có trong audit trail.

### 8.2. Vai trò của SLS

**Simple Log Service (SLS)** có thể dùng làm trung tâm tìm kiếm, phân tích và cảnh báo log khi đã cấu hình nguồn/ingest phù hợp. Pipeline ví dụ:

```text
OSS access log objects
    → parser/ingest pipeline
    → normalized events / index
    → SLS queries, dashboards, alerts

Spring Boot JSON logs
    → application log collection
    → app_trace_id, tenant_id, operation
    → correlated dashboard
```

Nếu OSS có tích hợp logging thời gian thực với SLS cho loại tài khoản/sản phẩm đang dùng, có thể chọn đường tích hợp chính thức thay vì tự xây pipeline batch. Nhưng **phải kiểm tra hỗ trợ, quyền, field mapping, quota và chi phí**; không gọi một đường tích hợp chưa được cấu hình là “tự động”.

## 9. Kiến trúc quan sát cho Spring Boot, OSS và CDN

Một người dùng tải file bằng signed URL có thể bỏ qua backend ở lượt tải thực:

```mermaid
sequenceDiagram
    actor User as Client của tenant t-17
    participant API as Spring Boot
    participant DB as RDS
    participant OSS as OSS private bucket
    participant CDN as CDN (tùy chọn)
    participant Logs as Access log destination
    User->>API: Xin download file f-1001
    API->>DB: Kiểm tra tenant ownership + grant
    DB-->>API: Metadata bucket/key
    API-->>User: Signed URL ngắn hạn
    alt Client gọi OSS trực tiếp
        User->>OSS: GET signed URL
        OSS-->>User: Object hoặc 4xx
        OSS-->>Logs: Log request theo delivery
    else Client đi qua CDN
        User->>CDN: GET
        alt Cache HIT
            CDN-->>User: Cached response
        else Cache MISS
            CDN->>OSS: Origin GET
            OSS-->>CDN: Object hoặc 4xx
            CDN-->>User: Response
            OSS-->>Logs: Log origin request
        end
    end
```

**Hai điểm rất quan trọng:**

1. Khi backend phát URL ký nhưng client chưa dùng, ứng dụng có thể có event “đã cấp quyền tải” mà OSS **chưa có GET thực**.
2. Với CDN HIT, OSS origin access log có thể **không có request**; muốn biết số lượt người dùng tải thật phải dùng CDN logs/analytics cùng semantics phù hợp, và không cộng bừa lượt CDN với lượt origin làm một tổng.

### 9.1. Mô hình dữ liệu correlation

Một event trong ứng dụng nên có những trường phi nhạy cảm:

```json
{
  "time": "2026-11-29T03:16:00Z",
  "event": "file.download.authorized",
  "trace_id": "trace-72b1",
  "tenant_id": "t-17",
  "file_id": "f-1001",
  "bucket_alias": "private-docs-sg",
  "operation": "GetObject",
  "decision": "allow",
  "actor_type": "authenticated-user"
}
```

Nếu app tự gọi OSS SDK, log thêm **OSS request ID** mà SDK cung cấp sau request/exception khi có. Nếu chỉ cấp signed URL, không tự điền request ID giả cho GET mà client chưa gửi.

**Không log nguyên signed URL**, query string chứa chữ ký, AccessKey, session token, password RDS hoặc nội dung hóa đơn. Có thể dùng bucket alias thay bucket name thật trong log tổng hợp, còn mapping thực được giữ trong inventory nội bộ có quyền.

## 10. Gắn application trace và OSS request ID trong Java

Ví dụ sau cho thấy cách **log ngữ cảnh nghiệp vụ bằng abstraction** trong Spring Boot mà không phụ thuộc class cụ thể của OSS Java SDK.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class FileDownloadService {
    private static final Logger log =
            LoggerFactory.getLogger(FileDownloadService.class);

    private final FileMetadataRepository repository;
    private final FileAuthorizer authorizer;
    private final OssGateway gateway;

    public FileDownloadService(
            FileMetadataRepository repository,
            FileAuthorizer authorizer,
            OssGateway gateway) {
        this.repository = repository;
        this.authorizer = authorizer;
        this.gateway = gateway;
    }

    public DownloadResult download(
            String fileId,
            AuthenticatedPrincipal principal,
            String traceId) {

        FileRecord file = repository.requireById(fileId);
        authorizer.assertCanDownload(principal, file);

        try {
            DownloadResult result = gateway.get(
                    file.bucket(), file.objectKey());

            log.info(
                    "event=file_download_result traceId={} tenantId={} fileId={} ossRequestId={} status={}",
                    traceId,
                    file.tenantId(),
                    fileId,
                    result.ossRequestId(),
                    "success");
            return result;
        } catch (OssGatewayException ex) {
            log.warn(
                    "event=file_download_result traceId={} tenantId={} fileId={} ossRequestId={} errorCode={}",
                    traceId,
                    file.tenantId(),
                    fileId,
                    ex.ossRequestId(),
                    ex.errorCode());
            throw ex;
        }
    }
}
```

`FileMetadataRepository`, `FileAuthorizer`, `OssGateway`, `DownloadResult` và `AuthenticatedPrincipal` là interface/type **do dự án định nghĩa**, chưa phải chương trình có thể biên dịch độc lập. Một adapter dùng Alibaba Cloud OSS Java SDK phiên bản thực tế cần xử lý response, status, request ID, streaming, retry, timeout và đóng resource đúng quy định.

**Không log `file.objectKey()` toàn bộ trong mọi request** nếu object key có dữ liệu cá nhân/nhạy cảm. File ID opaque và tenant ID nội bộ thường phù hợp hơn để định vị; người có quyền vận hành có thể tra bucket/key qua RDS khi điều tra.

### 10.1. Nếu SDK thực hiện retry?

Một yêu cầu nghiệp vụ Java có thể tạo **nhiều request OSS thực** do retry HTTP/SDK. Vì vậy:

- Một `trace_id` có thể tương ứng nhiều OSS request IDs.
- Metric “client operation count” không nhất thiết bằng số request tính phí OSS.
- Nếu request PUT đã thành công nhưng client timeout, retry cần idempotency/object key cố định và strategy tránh ghi trùng không mong muốn.
- Khi phân tích lỗi, kiểm tra cả log ứng dụng, request ID và retry policy, không chỉ status cuối.

### 10.2. Bộ nhớ, log và privacy

Với upload/download lớn, dùng streaming thay vì gom body vào memory rồi log. Không đưa nội dung object vào SLS “để debug nhanh”, không log byte arrays và tránh ghi toàn bộ stack trace nếu chứa signed URL/headers nhạy cảm. Phân quyền truy cập log theo nhóm chức năng và áp retention phù hợp.

## 11. Chuẩn hóa dữ liệu log trước khi truy vấn

Access log raw có thể có encoding, dấu cách, field tùy phiên bản, timestamp timezone và trường không tồn tại. Cần một **schema chuẩn hóa có kiểm tra chất lượng**.

Ví dụ bảng logic:

| Trường chuẩn hóa | Kiểu | Mục đích |
| --- | --- | --- |
| `event_time_utc` | timestamp | Trục thời gian |
| `ingest_time_utc` | timestamp | Phát hiện pipeline trễ |
| `source_bucket` | string | Bucket tạo request |
| `object_key` | string | Object được truy vấn, bảo vệ quyền truy cập |
| `operation` | string | Loại operation |
| `http_status` | integer | Nhóm kết quả 2xx/4xx/5xx |
| `request_id` | string | Tra cứu một OSS request |
| `principal_id` | string | Danh tính được ghi nhận (nếu có) |
| `remote_ip` | string | Nguồn kết nối theo OSS |
| `response_bytes` | bigint | Đo lưu lượng |
| `latency_ms` | number | Độ trễ nếu record hỗ trợ |
| `source_log_object` | string | File gốc để lineage |
| `parser_version` | string | Truy cứu quy tắc parse |

**Dùng hai loại timestamp:** request time cho hoạt động, ingest time cho độ trễ pipeline. Nếu log đến muộn, dashboard theo ingest time có thể hiểu sai tải request đang tăng.

### 11.1. Vệ sinh dữ liệu và kiểm soát lỗi

- Parse theo đặc tả **raw log thực tế**, không split bằng khoảng trắng nếu format có giá trị được escape/quoted.
- Ghi nhận schema version, parser version và source object.
- Đặt kiểm tra row count, invalid line count, duplicate count và ingest lag.
- Không lặng lẽ bỏ tất cả request có key chứa Unicode/encoded slash.
- Chỉ giảm/ẩn trường nhạy cảm theo chính sách đã phê duyệt, bảo đảm vẫn điều tra được khi cần.
- Dùng request ID + ngữ cảnh phù hợp để nhận diện bản ghi trùng do ingest lại; không giả định request ID một mình là khóa globally unique trên mọi hệ.
- Khi parser không nhận dạng định dạng mới, đưa vào dead-letter/quarantine dataset có bảo mật thay vì báo “không còn lỗi 403”.

### 11.2. Raw zone và analytics zone

Một thiết kế phân tầng:

```text
raw/oss-access/source=docs/yyyy/mm/dd/...
    -> log gốc, quyền hẹp, retention riêng

normalized/oss-access/date=YYYY-MM-DD/...
    -> dữ liệu chuẩn hóa, schema kiểm tra, có phân vùng

aggregates/daily-bucket-summary/...
    -> số GET/PUT/403/404, bytes, latency, tenant breakdown
```

Mọi pipeline cần chính sách giữ hoặc xóa dữ liệu raw phù hợp. Không tùy tiện loại raw log trước khi thời hạn điều tra kết thúc; đồng thời không giữ raw log có thông tin cá nhân vô hạn khi không có cơ sở.

## 12. Truy vấn phân tích request bằng SQL

Các câu truy vấn dưới đây dùng **schema giả định `oss_access_normalized`** vừa mô tả, có thể chạy sau khi đã ingest vào một engine SQL tương thích. **Không phải OSS API query SQL**, không cam kết chạy nguyên văn trong SLS SQL/MaxCompute/EMR mà không điều chỉnh dialect và schema.

### 12.1. Tỷ lệ HTTP 4xx/5xx theo ngày

```sql
SELECT
    CAST(event_time_utc AS DATE) AS event_date,
    source_bucket,
    COUNT(*) AS requests,
    SUM(CASE WHEN http_status BETWEEN 400 AND 499 THEN 1 ELSE 0 END)
        AS http_4xx,
    SUM(CASE WHEN http_status BETWEEN 500 AND 599 THEN 1 ELSE 0 END)
        AS http_5xx
FROM oss_access_normalized
WHERE event_time_utc >= TIMESTAMP '2026-11-01 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-12-01 00:00:00'
GROUP BY CAST(event_time_utc AS DATE), source_bucket
ORDER BY event_date, source_bucket;
```

**Diễn giải:** số 4xx/5xx tăng cần điều tra; 404 có thể là client request key không tồn tại, 403 là lỗi quyền hoặc hành vi bất thường. Không cộng tất cả 4xx rồi kết luận OSS không ổn định. Nếu engine trả event timezone khác UTC, điều chỉnh rõ.

### 12.2. Operation và object hot

```sql
SELECT
    source_bucket,
    object_key,
    operation,
    COUNT(*) AS request_count,
    SUM(COALESCE(response_bytes, 0)) AS total_response_bytes
FROM oss_access_normalized
WHERE event_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
  AND http_status BETWEEN 200 AND 299
GROUP BY source_bucket, object_key, operation
ORDER BY request_count DESC;
```

**Giới hạn:** top object trong **origin logs** không nhất thiết là top object được người dùng tải nếu CDN cache HIT phần lớn request. Object key cũng có thể là PII; dashboard chia sẻ rộng nên hiển thị nhóm/prefix hoặc key được pseudonymize.

### 12.3. Phát hiện nguồn truy cập 403 bất thường

```sql
SELECT
    remote_ip,
    principal_id,
    source_bucket,
    COUNT(*) AS forbidden_requests
FROM oss_access_normalized
WHERE http_status = 403
  AND event_time_utc >= TIMESTAMP '2026-11-29 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-30 00:00:00'
GROUP BY remote_ip, principal_id, source_bucket
HAVING COUNT(*) >= 20
ORDER BY forbidden_requests DESC;
```

Ngưỡng `20` chỉ là ví dụ lab. Trong production, cần baseline theo source, thời gian, principal, CDN/NAT và yêu cầu auth. Một IP NAT có thể phục vụ hàng nghìn user hợp lệ. Không chặn IP tự động chỉ vì bảng trên báo số 403 lớn.

### 12.4. Độ trễ theo operation

```sql
SELECT
    source_bucket,
    operation,
    COUNT(*) AS observed_requests,
    AVG(latency_ms) AS avg_latency_ms,
    MAX(latency_ms) AS max_latency_ms
FROM oss_access_normalized
WHERE latency_ms IS NOT NULL
GROUP BY source_bucket, operation;
```

Average và max không thay thế p95/p99. Khi engine hỗ trợ, tính phân vị trên dữ liệu phù hợp và nhớ rằng latency của **OSS server** không tương đương thời gian người dùng tải file qua Internet, CDN hoặc Spring Boot.

## 13. Phân tích inventory bằng SQL

Giả sử pipeline chuẩn hóa inventory thành bảng:

```text
oss_inventory_normalized(
  snapshot_date,
  bucket,
  key,
  size_bytes,
  last_modified_utc,
  storage_class,
  version_id,
  is_current_version,
  is_delete_marker
)
```

Các field `is_current_version` và `is_delete_marker` chỉ tồn tại trong bảng chuẩn hóa nếu output inventory thực tế có dữ liệu hỗ trợ chúng. Nếu không, để null/không tạo field và đừng đưa ra kết luận về versions.

### 13.1. Tổng dung lượng theo prefix/tenant

```sql
SELECT
    bucket,
    CASE
        WHEN key LIKE 'tenants/t-17/%' THEN 't-17'
        WHEN key LIKE 'tenants/t-26/%' THEN 't-26'
        ELSE 'other'
    END AS tenant_group,
    COUNT(*) AS object_rows,
    SUM(size_bytes) AS total_bytes
FROM oss_inventory_normalized
WHERE snapshot_date = DATE '2026-11-28'
GROUP BY
    bucket,
    CASE
        WHEN key LIKE 'tenants/t-17/%' THEN 't-17'
        WHEN key LIKE 'tenants/t-26/%' THEN 't-26'
        ELSE 'other'
    END
ORDER BY total_bytes DESC;
```

Đây chỉ là **ví dụ hai tenant**. Với hệ thống SaaS hàng nghìn tenant, dùng parser key chuẩn hóa và bảng tenant registry trong RDS/data warehouse; không dựng câu CASE thủ công. Với versioned bucket, tổng `size_bytes` sẽ khác nếu inventory gồm nhiều versions; định nghĩa rõ báo cáo tính current versions, all versions hay billable storage theo quy tắc sản phẩm.

### 13.2. Tìm file tạm cũ

```sql
SELECT bucket, key, size_bytes, last_modified_utc
FROM oss_inventory_normalized
WHERE snapshot_date = DATE '2026-11-28'
  AND key LIKE 'tenants/%/exports/temp/%'
  AND last_modified_utc < TIMESTAMP '2026-10-01 00:00:00'
ORDER BY last_modified_utc;
```

**Không xóa theo truy vấn này ngay.** Cần kiểm tra retention, ownership, active multipart/processing, legal hold, versioning và event đã xử lý của ứng dụng. Inventory có độ trễ; file có thể đã được sử dụng/di chuyển/xóa sau kỳ kiểm kê. Bắt buộc có bước revalidation trước khi thực hiện deletion.

### 13.3. Đối chiếu inventory với RDS metadata

Với hệ thống có `file_records(file_id, tenant_id, bucket, object_key, state)`, có thể dùng data integration để tạo tập join theo snapshot:

```sql
SELECT
    f.tenant_id,
    f.file_id,
    f.bucket,
    f.object_key,
    f.state
FROM file_records_snapshot f
LEFT JOIN oss_inventory_normalized i
       ON i.bucket = f.bucket
      AND i.key = f.object_key
      AND i.snapshot_date = DATE '2026-11-28'
WHERE f.state = 'AVAILABLE'
  AND i.key IS NULL;
```

Kết quả là **danh sách cần điều tra**, không tự động kết luận object đã mất. Có thể file mới chưa xuất hiện trong inventory hoặc metadata RDS snapshot và inventory không cùng thời điểm. Bước kế tiếp là gọi OSS HEAD với quyền phù hợp, xem versioning/delete marker, endpoint/Region và trạng thái migration.

## 14. Truy vấn inventory và access log cùng nhau

Khi muốn tìm object chiếm dung lượng lớn nhưng ít được đọc, có thể kết hợp **inventory** với access logs của một khoảng dài:

```text
Inventory (snapshot T):
  object key, size, last modified, storage class

Access logs (window T-30d → T):
  object key, GET count, response bytes

Join theo:
  bucket + exact object key (+ version nếu cả hai nguồn hỗ trợ)
```

Mục đích:

- Gợi ý chuyển storage class sau khi xác nhận lifecycle và SLA truy cập.
- Tìm object công khai hot để cân nhắc CDN.
- Xác định multipart/temporary exports cần dọn.
- Phân tích tần suất truy cập object theo tenant.

**Rủi ro diễn giải:**

1. Object không có GET trong OSS log có thể được client tải qua CDN cache HIT.
2. Access logging chưa bật đủ 30 ngày thì “0 GET” không có giá trị khẳng định.
3. Một signed URL được cấp nhưng không dùng không tạo GET; event cấp URL thuộc application log.
4. Inventory là một lần kiểm kê, còn access log kéo dài nhiều ngày; object có thể bị thay version trong thời gian đó.
5. Truy vấn exact object key phải xử lý encoding và loại operation đúng.

Dùng nhãn **“không có truy cập OSS quan sát được trong tập log”** thay vì **“không ai từng dùng file này”**.

## 15. Theo dõi nhiều tenant và nhiều môi trường

Khi ứng dụng dùng shared bucket theo prefix `tenants/<id>/...`, bucket-level metrics thường chưa đủ để tách traffic tenant. Cần kết hợp log và metadata nghiệp vụ:

| Dữ liệu | Cách tách tenant | Hạn chế |
| --- | --- | --- |
| Inventory | Parse trusted tenant ID trong key và đối chiếu registry | Chỉ hiệu lực nếu naming convention nhất quán |
| OSS access log | Parse prefix/key, map role/principal và context nếu có | Request tới shared object không luôn gắn tenant đơn trị |
| Spring Boot logs | Tenant từ authenticated principal, file ID và trace | Direct signed-URL GET có thể không đi qua Spring Boot |
| CDN logs | Routing/key/path hoặc signed token mapping nếu có thể | CDN HIT không nằm trong OSS origin log |
| Billing | Bucket/Region/tài khoản, rồi phân bổ theo meter nội bộ | Không phải mọi loại phí đều phân bổ chính xác theo tenant |

**Tránh sai lầm về tenancy:** không suy tenant chỉ từ query string do client cung cấp. Object key do backend tạo theo tenant đáng tin cậy và metadata RDS mới là nguồn xác định ownership. Với log chứa object key, cần hạn chế người xem vì cấu trúc key có thể tiết lộ khách hàng hoặc nghiệp vụ.

### 15.1. Phân tách prod và non-prod

Production log không nên được ghi vào bucket có developer non-prod được quyền đọc mặc định. Có thể tách:

```text
prod-docs-bucket     → prod-audit-bucket / access/prod-docs/
stg-docs-bucket      → nonprod-log-bucket / access/stg-docs/
dev-sandbox-bucket   → nonprod-log-bucket / access/dev-sandbox/
```

Đây là naming convention logic. Cần kiểm tra yêu cầu target bucket, Region và quyền OSS cụ thể. Giữa nhiều account, dùng chính sách cross-account đã được hỗ trợ và kiểm chứng thay vì cấp quyền admin tổng quát.

### 15.2. Tenant-specific retention cho log

Không tự tạo mỗi tenant một bucket log nếu quota/chi phí không cần thiết. Nhưng nếu hợp đồng yêu cầu retention hoặc quyền truy cập audit khác nhau theo tenant, có thể cân nhắc bucket/prefix riêng hoặc data lake partition với chính sách truy cập và lifecycle phù hợp. Phải chứng minh các policy đó thực sự cách ly log ở tầng storage/analytics, không chỉ bằng filter trên dashboard.

## 16. Bảo mật, quyền riêng tư và tuân thủ khi lưu log

Access log và inventory vừa hữu ích vừa nhạy cảm:

- IP và thời điểm có thể liên quan đến dữ liệu cá nhân theo quy định áp dụng.
- Object key có thể chứa email, tên file, mã khách hàng, số hợp đồng hoặc tiền tố tenant.
- Request URI hoặc query có thể chứa dấu vết URL ký và token; không phát tán bản raw qua dashboard công khai.
- Access logs phản ánh hành vi của user/principal, do đó có thể cần giới hạn quyền theo mục đích sử dụng.
- Inventory có thể lộ cấu trúc dữ liệu và lượng file của khách.

**Biện pháp thiết kế:**

1. Tách raw data và dữ liệu đã ẩn danh/tổng hợp.
2. Áp dụng RAM least privilege, mã hóa TLS/storage và KMS phù hợp.
3. Giới hạn export, download và chia sẻ dashboard.
4. Đặt retention policy dựa trên mục đích kiểm toán, thời hạn bắt buộc và quyền riêng tư.
5. Ghi audit người sửa log bucket policy, xóa object log hoặc đổi inventory job.
6. Nếu phải phân tích IP, cân nhắc tổng hợp/giới hạn quyền theo chính sách dữ liệu.
7. Không log signed URL đầy đủ, secrets hoặc dữ liệu file body ở ứng dụng.
8. Thử chính sách anonymous access và cross-environment access.
9. Khi phát hiện bucket log công khai, kích hoạt quy trình bảo mật, khóa quyền lộ và kiểm tra truy cập trước khi chỉ xóa bằng chứng.
10. Bảo đảm các log/replica/backup đúng yêu cầu lưu trú dữ liệu và phạm vi pháp lý.

### 16.1. Chống sửa/xóa bằng chứng

Nếu hệ thống cần bằng chứng không thể chỉnh sửa trong thời hạn nhất định, đánh giá **versioning, Object Lock/retention controls và audit** theo khả năng dịch vụ; không mặc định chỉ đặt bucket private là đủ. Với chính sách giữ bắt buộc, cần hiểu điều kiện xóa object, noncurrent versions, delete markers và hiệu lực đối với quản trị viên.

Một lifecycle rule dọn log sau N ngày có thể xung đột với yêu cầu pháp lý/điều tra. Thay đổi retention phải được review, có audit, có phương án đối phó khi dữ liệu bị phình to ngoài dự tính.

### 16.2. Tránh vô tình ghi log bí mật

Một số hệ thống có query string chứa chữ ký, token hoặc tham số xác thực. **Không tự tuyên bố raw OSS access log chứa hay không chứa mọi tham số** khi chưa kiểm tra format thực tế. Cấu hình pipeline sao cho chỉ người có quyền xem raw, còn dashboards/truy vấn thường ngày dùng trường đã xử lý. Nếu cần giữ raw theo quy định, giới hạn quyền thay vì xóa thông tin điều tra một cách tùy tiện.

## 17. Chi phí log, inventory và analytics

Bật tính năng quan sát có thể tạo thêm chi phí:

| Thành phần | Tác động phí cần đo |
| --- | --- |
| Object log lưu trong OSS | Storage bytes và số PUT/GET/LIST tương ứng nếu áp dụng |
| Inventory output | Storage và các tác vụ inventory theo mô hình phí dịch vụ |
| SLS ingest/index | Ingest volume, lưu trữ, index, query và alert |
| Data lake/warehouse/compute | Số GB quét, thời gian xử lý batch, phân vùng |
| Cross-region copy | Traffic/replication và phí đích nếu thiết kế |
| KMS | Operation requests và sử dụng key theo mô hình dịch vụ |
| CDN logs | Log pipeline riêng nếu phân tích end-user traffic |
| Backup/retention | Versioning, object lock, noncurrent versions |
| Audit/monitoring | Metrics/logs và công cụ theo gói/Region |

Cần đọc **bảng giá hiện hành** đúng Alibaba Cloud product/Region và gói. Không khẳng định access logging hoặc inventory hoàn toàn miễn phí vì bản thân việc lưu/đọc/chuyển dữ liệu và phân tích cũng có thể bị tính phí.

### 17.1. Ví dụ ước tính logic

Giả sử bucket có 20 triệu request/tháng và một bản ghi chuẩn hóa trung bình khoảng 400 byte:

```text
20,000,000 requests × 400 bytes ≈ 8,000,000,000 bytes
≈ 8 GB (thập phân) dữ liệu event, chưa tính overhead/replica/index

Tổng chi phí quan sát:
  lưu raw log
+ ingest/index
+ truy vấn/dashboard/alert
+ lưu aggregates
+ traffic phát sinh
+ KMS/replication nếu có
```

**400 byte/record chỉ là giả định cho bài tập**, không đại diện kích thước OSS raw log. Kích thước thực thay đổi theo schema, compression, traffic, user agent, request path và overhead dịch vụ. Cần đo sample thật trước khi chốt retention và budget.

### 17.2. Cách giảm chi phí mà vẫn giữ khả năng điều tra

- Lưu raw logs theo retention được phê duyệt; chuẩn hóa và phân vùng dữ liệu theo ngày/bucket.
- Dùng aggregate theo giờ/ngày cho dashboard phổ biến thay vì scan raw mọi lần.
- Giới hạn metric/cardinality của tag như request ID hoặc object key trong CloudMonitor.
- Đánh giá storage class của log cũ theo yêu cầu truy xuất.
- Bật sampling **chỉ với nguồn phân tích được phép sampling**, không tự bỏ request bắt buộc cho kiểm toán.
- Theo dõi inventory job trùng/đầu ra lặp và pipeline ingest lại.
- Có quota/budget/cảnh báo cho SLS, OSS log bucket và data lake.

**Không xóa log bảo mật quan trọng chỉ để làm giảm bill** khi chưa xem retention và yêu cầu sự cố.

## 18. Dashboard và cảnh báo vận hành

Một dashboard hữu dụng nên tách **business performance**, **access errors**, **data footprint** và **pipeline health**.

### 18.1. Dashboard HTTP/OSS request

- Request count theo operation và bucket.
- 2xx/4xx/5xx rate theo thời gian.
- Tỷ lệ 403/404, top principal/IP bất thường nếu có.
- Response bytes, average/p95 latency theo field có sẵn.
- Số request có retry ở SDK/app.
- Phân biệt direct OSS requests với CDN origin requests nếu nhận diện được.

### 18.2. Dashboard inventory/capacity

- Số object và tổng bytes theo bucket, prefix, storage class.
- Tỷ trọng current/noncurrent versions nếu dữ liệu có.
- Dung lượng file tạm và object quá hạn retention.
- Top tenant theo bytes, khi mapping có tin cậy.
- Sai lệch giữa RDS metadata và inventory.
- Tỷ lệ object được đánh dấu available nhưng HEAD không tìm thấy trong kiểm tra mẫu.
- Replication backlog/status nếu dịch vụ có cung cấp.

### 18.3. Dashboard pipeline health

- Thời gian từ request log tới lúc file/pipeline ingest được.
- Số object log đích mới theo kỳ vọng.
- Job inventory cuối cùng hoàn tất lúc nào?
- Số file output/manifest missing hoặc schema parse errors.
- Row counts, duplicate rate, invalid parse rate.
- Dữ liệu mất do lifecycle/sai quyền/region/endpoint.
- Pipeline retry/DLQ và số ngày chưa có snapshot.

### 18.4. Alert có ngưỡng và ngữ cảnh

| Alert | Tín hiệu | Điều cần kiểm tra trước khi kết luận |
| --- | --- | --- |
| Tăng 403 bất thường | Rate 403 vượt baseline | App release, IAM policy change, signed URL expiry |
| Tăng 5xx OSS | Tỷ lệ 5xx hoặc latency vượt ngưỡng | Status dịch vụ, endpoint/network/client retry |
| Log delivery trễ | Không có log mới vượt SLA của pipeline | Không nhầm kỳ không có traffic với pipeline lỗi |
| Inventory job thất bại | Không có manifest/snapshot đúng lịch | Cấu hình job, quyền target, quota, region |
| Dung lượng tăng quá nhanh | Bytes/object count tăng so với trend | New release, versioning, upload leak, multipart |
| Retention lệch | Nhiều object quá thời hạn theo inventory | Lifecycle policy, exception/hold, parser |
| Policy bị thay | Audit event cấu hình nhạy cảm | Có approval/change ticket hay không |
| Chi phí SLS tăng | Ingest/index/retention vượt budget | Log volume, query scans, index/cardinality |

Không khóa tài khoản hay xóa object chỉ dựa vào một anomaly đơn lẻ. Thiết kế cảnh báo có triage, người chịu trách nhiệm và runbook xác minh.

## 19. Runbook điều tra OSS 403 của ứng dụng Spring Boot

**Bối cảnh:** người dùng tenant `t-17` báo tải hóa đơn thất bại.

### 19.1. Thu thập bằng chứng phía ứng dụng

1. Ghi khoảng thời gian theo UTC, file ID, tenant ID, trace ID, mã HTTP trả cho client.
2. Kiểm tra authorization: principal có được xem file theo RDS và business ACL không?
3. Xác định bucket, Region, object key và version mà backend đã sử dụng.
4. Nếu backend gọi OSS, tìm OSS request ID trong response/exception.
5. Nếu dùng signed URL, xác minh đã cấp URL đúng method/host/key/hạn và việc client có thực gửi GET hay chưa. Không chép URL ký đầy đủ vào ticket.
6. Xem deploy mới, rotate credential, sửa RAM role, bucket policy hoặc KMS.

### 19.2. Đối chiếu chứng cứ OSS

1. Truy vấn access log của **bucket nguồn** trong cửa sổ phù hợp, filter operation/status/request ID.
2. Nếu log chưa đến, xem delivery lag và pipeline health thay vì kết luận không có truy cập.
3. Kiểm tra lỗi OSS cụ thể theo request ID với kênh hỗ trợ/chẩn đoán được phép.
4. Xem ActionTrail/audit events để phát hiện thay đổi policy liên quan.
5. Xác minh quyền RAM/STS/bucket policy/ACL/KMS cho principal thực tế.
6. Nếu client đi qua CDN, xác định HIT/MISS và origin request logs có đủ không.
7. Với object không tìm thấy, dùng HEAD/Version listing trong quyền cho phép và đối chiếu RDS metadata/inventory.

### 19.3. Sửa và kiểm tra lại

- Sửa đúng permission hoặc object mapping, không cấp wildcard `oss:*`.
- Thử cùng file từ principal hợp lệ và principal không có quyền để kiểm chứng isolation.
- Kiểm tra HTTP status, audit logs và request ID sau thay đổi.
- Nếu sai do upload chưa complete, sửa quy trình verification để không mark `AVAILABLE` quá sớm.
- Cập nhật runbook, dashboard và test để lỗi không tái xuất hiện.

**Kết luận sự cố phải có bằng chứng:** request xảy ra lúc nào, ở tầng nào, mã lỗi nào, actor/context nào và thay đổi nào giải quyết được; không viết đơn giản “OSS bị lỗi” khi thực tế signed URL hết hạn.

## 20. Lab: bật logging, tạo inventory và phân tích bucket thử nghiệm

**Điều kiện lab:** tài khoản Alibaba Cloud được cấp quyền tạo/configure OSS bucket và logging/inventory theo chính sách, Region hỗ trợ, ngân sách/cảnh báo chi phí và các principal giả. Không dùng bucket production, dữ liệu khách hàng thật hoặc credential nhạy cảm.

### 20.1. Thiết lập nguồn và đích

Tạo hoặc sử dụng bucket riêng cho:

```text
Source bucket (private):      lab-documents-<unique-suffix>
Access log destination:       lab-observability-<unique-suffix>
Inventory output prefix:      inventory/source=lab-documents/
Access log output prefix:     access/source=lab-documents/
Application tenant IDs:       t-17, t-26 (giả)
```

Đặt tên thật hợp lệ theo OSS. Nếu muốn dùng chung target cho hai loại output, kiểm tra khả năng tính năng, Region, quyền writer và prefix isolation. Chỉ cấp quyền đọc cho lab operator; không để target bucket public.

### 20.2. Tạo dữ liệu giả và các request

Upload các object mẫu:

```text
tenants/t-17/invoices/demo-001.pdf
tenants/t-17/exports/temp/export-001.csv
tenants/t-26/invoices/demo-002.pdf
public-assets/logo-v1.svg
```

Các file chỉ chứa dữ liệu giả. Tạo chuỗi thao tác:

1. `PutObject` hợp lệ cho tenant t-17 và t-26.
2. `GetObject` hợp lệ vài lần.
3. `HeadObject` cho một key có thật.
4. Thử một key không tồn tại để quan sát lỗi không tìm thấy.
5. Dùng principal **cố ý thiếu quyền** để thử một request bị từ chối.
6. Nếu bật versioning, tạo phiên bản mới của một object lab.
7. Không phá policy hoặc cấp quyền public chỉ để tạo log.
8. Ghi thời điểm UTC của các request, source bucket, principal demo và result.

Nếu gọi request bằng công cụ như `ossutil` hoặc SDK, cần dùng phiên bản/cú pháp hiện hành và credentials có quyền đúng phạm vi. Không đặt access key trực tiếp trong dòng lệnh đưa vào shell history hay file báo cáo.

### 20.3. Bật và xác minh access logging

1. Bật logging từ source bucket vào target/prefix theo giao diện/API chính thức.
2. Kiểm tra target writer permissions, Region và encryption.
3. Chạy lại bộ request sau khi bật logging.
4. Chờ đủ lịch delivery đã kiểm tra trên dịch vụ.
5. Xác nhận xuất hiện file log trong target bucket.
6. Xác định định dạng raw thực tế và viết mapping parser sang schema chuẩn hóa.
7. Đối chiếu một `403` hoặc `404` với request test và request ID nếu trường có.
8. Ghi số phút/giờ trễ từ request tới log object (không mặc định realtime).

### 20.4. Bật inventory

1. Tạo inventory configuration cho source bucket, chọn scope/metadata/output phù hợp.
2. Chọn lịch hỗ trợ bởi dịch vụ và target prefix được bảo vệ.
3. Đợi job hoàn tất; kiểm tra manifest/output và quyền đọc.
4. Parse một snapshot thành bảng normalized.
5. Đếm objects, tổng bytes, nhóm prefix, storage class và versions khi có.
6. Sau khi upload thêm object, ghi chú vì sao snapshot cũ không bắt buộc chứa object mới.
7. Nếu cần kiểm tra current state, dùng OSS HEAD/List với quyền phù hợp.

### 20.5. Tạo báo cáo và alert

- Top 403/404 operations theo source.
- Request counts và response bytes theo operation.
- Object count/bytes theo tenant prefix.
- Đối chiếu một file trong inventory với record RDS giả.
- Xem growth của file tạm và danh sách cần review.
- Thiết kế alert cho log delivery lag và inventory snapshot quá hạn.
- Ghi budget dự kiến của log target, storage, query/ingest và retention.

### 20.6. Ma trận nghiệm thu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Source/target đúng | Không ghi log sang bucket production khác hoặc bucket public |
| Access logging bật | Có file log xuất theo lịch được hỗ trợ |
| GET/PUT/HEAD test | Có bằng chứng hoạt động phù hợp phạm vi logging |
| Request 403/404 | Điều tra được nguyên nhân bằng request ID/identity/context khi có |
| Parser | Đọc định dạng raw đúng, không mất row một cách lặng lẽ |
| Inventory | Có output theo lịch, manifest và schema đã xác nhận |
| Prefix t-17/t-26 | Thống kê object không nhầm tenant |
| Versioning | Phân biệt current/all versions trong báo cáo nếu áp dụng |
| Auth | Principal t-26 không đọc được dữ liệu t-17 |
| CDN | Hiểu rằng OSS origin log không chứa toàn bộ edge HIT |
| Log bucket privacy | Anonymous GET bị chặn, RAM role phù hợp |
| Monitoring | Alert phân biệt không có traffic với pipeline trễ |
| Chi phí | Có mô hình đo storage/request/analytics |
| Cleanup | Dọn resource lab theo policy, không xóa bằng chứng cần giữ |

## 21. Bảng quyết định: dùng nguồn nào cho mục tiêu nào?

| Mục tiêu | Nguồn nên ưu tiên | Nguồn bổ sung |
| --- | --- | --- |
| Debug một request lỗi OSS | SDK response/exception + OSS request ID | Access log, RAM/bucket policy, ActionTrail |
| Tìm principal truy cập object | Access log nếu field hỗ trợ | App auth log, STS/role events |
| Điều tra thay đổi bucket public | Audit/control-plane events | Bucket policy snapshot, access log hậu quả |
| Phát hiện 5xx tăng đột ngột | CloudMonitor/metrics và realtime log nếu có | Batch access log |
| Tính tổng dung lượng object theo prefix | Inventory | Billing/storage metrics và live listing |
| Dò file bỏ quên của tenant | Inventory + RDS metadata | HEAD, lifecycle, version listing |
| Ước tính chi phí theo tenant | Inventory + request/traffic logs + business metadata | Billing thực tế, CDN logs |
| Đo lượt tải nội dung qua CDN | CDN access logs/analytics | OSS origin log để đo MISS/origin load |
| Kiểm tra có copy sang DR chưa | Replication monitoring + object verification | Inventory nguồn/đích và metadata RDS |
| Xác định object bị xóa khi nào | Access/audit logs theo phạm vi + versioned state | RDS business event log, object metadata |
| Chứng minh log pipeline còn hoạt động | Output freshness, ingest metrics, parser DLQ | Test synthetic requests, inventory schedule |

Chọn đúng nguồn giúp tránh hai lỗi vận hành: **dùng inventory thay cho access log** hoặc **dùng tổng request OSS origin làm số lượt tải cuối cùng khi CDN cache phần lớn traffic**.

## 22. Checklist production cho OSS observability

- [ ] Phân loại buckets theo environment, tenant group và Region, có owner rõ ràng.
- [ ] Quyết định cần access logging, inventory và metric nào cho từng nhóm bucket.
- [ ] Source/target bucket và prefix đã được kiểm chứng quyền, Region và cấu hình hỗ trợ.
- [ ] Bucket log/inventory private, encryption và Block Public Access được thiết lập phù hợp.
- [ ] Có RAM least privilege cho writer/consumer, không mở wildcard cho app runtime.
- [ ] Log retention, inventory retention và legal requirements được phê duyệt.
- [ ] Có kiểm tra log delivery lag, inventory job health, parser errors và dữ liệu thiếu.
- [ ] Raw log và normalized analytics có nguồn gốc, schema và version rõ.
- [ ] Object key/IP/requester trong logs được bảo vệ theo chính sách dữ liệu.
- [ ] Không ghi signed URL, AccessKey, token, DB password hoặc file body vào app logs.
- [ ] Correlation giữa trace ID ứng dụng và OSS request ID đã được thiết kế khi khả thi.
- [ ] Định nghĩa dashboard 4xx/5xx, request count, latency, bytes, storage growth.
- [ ] Phân biệt traffic trực tiếp, CDN HIT và CDN origin MISS khi báo cáo.
- [ ] Inventory có timestamp và phạm vi versioning rõ; không dùng snapshot cũ làm live truth.
- [ ] Có runbook 403, 404, 5xx, data-missing và suspicious requester.
- [ ] Có policy để điều tra drift của access logging, bucket policy và audit controls.
- [ ] Có kế hoạch lifecycle/versioning/restore của bucket chứa log và inventory.
- [ ] Dùng billing/usage report để hiệu chỉnh ước tính chi phí observability.
- [ ] Kiểm tra một principal không có quyền **không** đọc được log hoặc inventory private.
- [ ] Đã thử tình huống pipeline lỗi, log đến muộn và dữ liệu stale.
- [ ] Không coi việc hoàn thành báo cáo là bằng chứng tuân thủ hoặc security audit toàn diện nếu chưa kiểm chứng các lớp liên quan.

## 23. Câu hỏi tự kiểm tra và bài tập thiết kế

1. Access log và OSS Inventory khác nhau ở những khía cạnh nào?
2. Vì sao file tồn tại trong inventory nhưng không có GET trong access log chưa chắc là file không được sử dụng?
3. Vì sao Access log OSS không đếm được tất cả CDN cache HIT?
4. OSS request ID và Spring Boot trace ID khác nhau ra sao, và cách nối chúng?
5. Cấu hình logging target bucket phải đáp ứng những yêu cầu bảo mật gì?
6. Vì sao không nên để application runtime role đọc toàn bộ raw access logs?
7. Inventory có thể dùng để tìm object quá hạn theo prefix nào? Khi nào phải HEAD/List lại trước khi xóa?
8. Một object có nhiều version cần được phân tích dung lượng như thế nào?
9. Số 403 tăng có đủ chứng minh bị tấn công không? Những kiểm tra thêm cần thiết là gì?
10. ActionTrail giúp điều tra thay đổi bucket policy nhưng không thay thế được log request nào?
11. Khi dùng signed URL, vì sao event “URL đã được cấp” không chứng minh file đã được tải?
12. Nếu không thấy access logs trong vài giờ, làm sao phân biệt traffic thấp với delivery pipeline lỗi?
13. Có những rủi ro riêng tư nào khi object key chứa email hoặc mã hồ sơ cá nhân?
14. Vì sao tính chi phí observability chỉ bằng GB raw log là chưa đủ?
15. RDS metadata và OSS inventory có thể khác nhau sau upload/migration vì lý do gì?
16. Cách đối chiếu inventory hai Region để xác minh replication cần lưu ý độ trễ gì?
17. Với 2.000 tenant trong shared bucket, làm sao tránh báo cáo cost allocation dựa vào tenant ID do client tự gửi?
18. Khi nào nên dùng CloudMonitor metric thay vì chờ batch log?
19. Những phương án bảo vệ tính toàn vẹn của bằng chứng audit là gì?
20. Làm thế nào kiểm thử access logging và inventory trên lab mà không để lộ dữ liệu thật?

**Bài tập tổng hợp:** Một nền tảng quản lý hóa đơn dùng Spring Boot trên ECS/ALB; RDS giữ `file_id → object_key`; hóa đơn lưu OSS private và ảnh công khai đi qua CDN. Ứng dụng có `dev`, `staging`, `prod`, với nhiều tenant theo prefix. Hãy thiết kế:

1. Source bucket và log/inventory destination bucket theo môi trường/Region.
2. Quyền RAM/STS và cách bảo vệ raw logs, inventory.
3. Phương án correlation giữa application trace, OSS request ID và CDN events.
4. Schema chuẩn hóa và các truy vấn dashboard 403/404, top objects, storage growth.
5. Cách đối chiếu RDS metadata với OSS inventory theo snapshot date.
6. Kiểm tra versioning, lifecycle và object quá hạn trước khi dọn.
7. Cảnh báo delivery lag, parser failure và log budget vượt ngưỡng.
8. Runbook xử lý trường hợp hóa đơn hiện trong RDS nhưng tải OSS 404.
9. Giới hạn dữ liệu để không lộ IP/tenant/file name trong dashboard chung.
10. Biện pháp kiểm chứng hệ thống quan sát **không ghi nhận sai sự thật** về CDN traffic hoặc freshness.

**Tiêu chí đạt:** người học phân biệt được request evidence, object snapshot, metric và audit event; triển khai log/inventory với quyền tối thiểu; phân tích đúng nguồn và giới hạn dữ liệu; và tạo được dashboard/runbook có chi phí hợp lý, không làm lộ thông tin khách hàng.

## 24. Tài liệu chính thức cần đối chiếu khi triển khai thật

Ưu tiên tài liệu tương ứng **Alibaba Cloud OSS product, Region và phiên bản API/Console**:

- **OSS Server Access Logging:** phạm vi request, format/fields, destination bucket, target permissions, log file prefix/delivery latency, mở/tắt logging.
- **OSS Inventory:** create inventory configuration, schedule, output manifest, supported fields/formats, versioning scope, destination requirements, inventory job status.
- **OSS Monitoring / CloudMonitor:** request rate, latency, 4xx/5xx, storage/object metrics, granularity, data delay và alert rules.
- **Alibaba Cloud Simple Log Service:** ingestion/index, dashboards, query dialect, retention, alerting và chi phí.
- **Alibaba Cloud ActionTrail:** events theo OSS control-plane/data-plane được hỗ trợ, filtering, retention và audit configuration.
- **OSS RAM Policies / STS / Bucket Policy / Block Public Access:** cách bảo vệ log bucket và inventory output, quyền list/read/write theo prefix.
- **OSS Versioning / Lifecycle / Object Lock:** phân biệt noncurrent versions/delete markers, retention và xóa dữ liệu phù hợp.
- **OSS Replication / OSS Inventory / Billing:** dữ liệu lưu tại Region, replication lag, storage class, request usage và cost attribution.
- **Alibaba Cloud CDN:** access logs và cách phân biệt edge HIT với request tới OSS origin.
- **Spring Boot / OSS Java SDK:** request IDs, HTTP exceptions, retries, streaming, privacy-safe logging và correlation IDs.

**Nguyên tắc cuối cùng:** **Access log cho biết các request đã được quan sát; inventory cho biết trạng thái object trong một kỳ kiểm kê; metrics cho biết xu hướng; audit events cho biết thay đổi; application logs cho biết ngữ cảnh nghiệp vụ.** Chỉ khi kết hợp đúng các lớp và hiểu độ trễ/phạm vi của từng nguồn, bạn mới có thể vận hành bucket OSS an toàn, đo được chi phí và điều tra sự cố một cách đáng tin cậy.
