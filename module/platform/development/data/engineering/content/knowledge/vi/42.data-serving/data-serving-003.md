# Lựa chọn truy vấn trực tiếp, trích xuất và công bố qua API

## 1. Bối cảnh và mục tiêu học tập

Trong **DATA_ENGINEERING**, dữ liệu được thu thập theo lô hoặc thời gian thực, xử lý bằng Spark/dbt, lưu trong data warehouse hoặc lakehouse và kiểm soát chất lượng, lineage, bảo mật qua các quy trình DataOps. Nhưng một pipeline tạo ra bảng đúng **chưa tự động tạo ra trải nghiệm tiêu thụ phù hợp**. Nhóm phân tích muốn viết SQL linh hoạt; đối tác cần nhận dữ liệu định kỳ với hợp đồng file rõ ràng; ứng dụng người dùng cuối cần lấy một số thông tin nhanh, ổn định và được kiểm soát quyền.

Ba mô hình cung cấp dữ liệu phổ biến là:

1. **Truy vấn trực tiếp (direct query):** người tiêu thụ hoặc công cụ của họ truy vấn bảng/view/semantic layer ở warehouse/lakehouse.
2. **Trích xuất (data extract):** nhà cung cấp tạo bản dữ liệu hoặc báo cáo tại một mốc đã định, lưu dưới dạng file/bảng xuất và chuyển hoặc công bố cho bên nhận.
3. **Công bố qua API (data-serving API):** ứng dụng tiêu thụ gọi một giao diện có hợp đồng request/response; dịch vụ xác thực, kiểm tra quyền, lấy dữ liệu từ read model/cache/warehouse và trả kết quả.

Sau bài này, người học có thể:

- Xác định **consumer, mục đích sử dụng, độ mới, độ trễ, khối lượng, concurrency và phạm vi quyền** trước khi chọn mô hình.
- Giải thích trade-off về **freshness, throughput, latency, cost, consistency, schema evolution, ownership, observability và độ phức tạp**.
- Thiết kế data contract và cách vận hành cho direct query, snapshot extract và API, có tính đến dữ liệu nhạy cảm.
- Thiết kế một data product có **nhiều giao diện phục vụ**, mỗi giao diện mang cùng nghĩa nghiệp vụ nhưng hợp đồng và SLO khác nhau.
- Dùng dbt, Spark, orchestration, quality checks và CI/CD để cung cấp dữ liệu có thể kiểm chứng.
- Phân tích một ca bán hàng có số liệu và chọn cách phục vụ đúng cho BI, đối tác và ứng dụng.

**Nguyên tắc quan trọng:** Không có mô hình nào tốt nhất trong mọi tình huống. Quyết định đúng phụ thuộc vào **tác vụ người dùng cần hoàn thành**, không dựa vào sở thích công nghệ. Truy vấn trực tiếp không luôn là realtime; API không tự động nhanh; extract không luôn rẻ; và cung cấp dữ liệu thành công không có nghĩa dữ liệu được phép chia sẻ.

> Tên tổ chức, asset, mã đơn, số tiền, mức SLO và chính sách trong bài đều là **giả định minh họa**. Khả năng SQL, REST, export, object storage, Spark và dbt tùy engine, phiên bản, quyền và cấu hình triển khai.

## 2. Trước tiên phải hiểu người tiêu thụ

**Consumer** có thể là nhà phân tích, dashboard BI, hệ thống báo cáo, đối tác trao đổi dữ liệu, ứng dụng web/mobile, mô hình ML hoặc pipeline downstream. Hai consumer đọc cùng bảng dữ liệu nhưng có thể cần giao diện khác nhau.

| Câu hỏi khảo sát | Vì sao quan trọng | Ví dụ trả lời |
|---|---|---|
| Ai dùng dữ liệu? | Tách người truy vấn tự do, hệ thống tự động, bên thứ ba | Nhóm BI nội bộ, đối tác A, ứng dụng khách hàng |
| Mục đích gì? | Quyết định dữ liệu, cột và grain cần công bố | Theo dõi doanh thu, đối soát, xem trạng thái đơn |
| Mỗi lần lấy bao nhiêu? | Chọn SQL, file hay API trả ít bản ghi | 20 nhóm tổng hợp, 1 triệu dòng, một order |
| Cần mới đến mức nào? | Xác định freshness SLO và lịch cập nhật | 30 phút, mỗi ngày, 2 phút |
| Chấp nhận chờ bao lâu? | Phân biệt **data freshness** với **request latency** | Dashboard vài giây, API p95 dưới 300 ms |
| Tần suất và đồng thời? | Quyết định tải warehouse, cache, worker và quota | 1.000 request/phút hoặc một lần mỗi ngày |
| Có được truy vấn tùy ý? | Direct SQL có thể không phù hợp với bên ngoài | Chỉ được xem status đơn thuộc tài khoản |
| Định dạng và cách tích hợp? | File Parquet/CSV, SQL/JDBC/ODBC hoặc JSON API | Parquet qua object store, REST JSON |
| Dữ liệu có nhạy cảm? | Áp dụng row/column filtering, masking, retention | customer_id, địa chỉ giao hàng |
| Ai chịu trách nhiệm thay đổi? | Cần contract, version, giao tiếp và rollback | Owner của data product |

### 2.1. Phân biệt ba mục tiêu chất lượng

- **Freshness:** Dữ liệu phản ánh thông tin nguồn mới đến thời điểm nào, ví dụ bảng gold đã xử lý event tới 10:30 UTC. Không đồng nghĩa job chạy lúc 10:30.
- **Latency:** Từ lúc consumer gửi request tới lúc nhận kết quả mất bao lâu, ví dụ p95 250 ms.
- **Availability:** Tỷ lệ thời gian hoặc request thành công theo định nghĩa SLI/SLO, ví dụ 99,9% request hợp lệ được phục vụ trong tháng.

Một API có độ trễ **50 ms** vẫn có thể trả dữ liệu **cũ 24 giờ** nếu read model chưa refresh. Ngược lại, một truy vấn trực tiếp vào bảng vừa cập nhật có thể trả dữ liệu mới nhưng mất hàng chục giây nếu SQL quét quá nhiều.

### 2.2. Đơn vị dữ liệu: raw, curated và product

Không nên mặc định cho consumer truy cập **bronze/raw**. Một thiết kế thường đi qua:

~~~mermaid
flowchart LR
    S["Nguồn giao dịch / topic"] --> B["Bronze: sự kiện"]
    B --> T["Spark / dbt quality + transforms"]
    T --> L["Silver: bảng chuẩn hóa"]
    L --> G["Gold: data product"]
    G --> D["SQL view / semantic layer"]
    G --> E["Snapshot extract"]
    G --> R["Read model / cache"]
    R --> A["API"]
    D --> BI["Analyst / dashboard"]
    E --> P["Đối tác / batch consumer"]
    A --> APP["Ứng dụng"]
~~~

Sơ đồ thể hiện **một nguồn nghĩa nghiệp vụ có nhiều interface**. Mỗi interface vẫn cần own contract, kiểm soát truy cập và cách đối soát; không chỉ đơn giản xuất cùng bảng ra ba định dạng.

## 3. So sánh nhanh ba mô hình

| Tiêu chí | Truy vấn trực tiếp | Trích xuất file/batch | API |
|---|---|---|---|
| **Cách truy cập** | SQL/JDBC/ODBC, BI connector, semantic query | File/manifest hoặc bản export theo lịch | HTTP/gRPC hoặc giao thức phục vụ ứng dụng |
| **Phù hợp nhất** | Phân tích tự phục vụ, truy vấn ad hoc, BI nội bộ | Bulk delivery, đối soát, trao đổi theo lô | Tra cứu, tương tác ứng dụng, request có phạm vi cụ thể |
| **Khối lượng mỗi lần** | Linh hoạt theo query, phải quản lý scan | Lớn; thiết kế cho bulk | Nhỏ đến trung bình; cần paging/async nếu lớn |
| **Độ trễ phản hồi** | Theo warehouse/concurrency/SQL | Theo lịch tạo và truyền file | Theo SLO ứng dụng, backend và cache |
| **Freshness** | Bằng độ mới bảng/view, có thể cache | Theo snapshot/time của lần xuất | Bằng độ mới read model/cache/backend |
| **Quyền truy cập** | Role, view, row/column policy | Quyền file/prefix, encryption và entitlements | AuthN/AuthZ tại request + backend policy |
| **Thay đổi schema** | Dễ ảnh hưởng query downstream | Version manifest/schema file | Version API và response compatibility |
| **Ổn định consumer** | Phụ thuộc khả năng SQL và hợp đồng view | Phụ thuộc file contract và lịch giao | Phụ thuộc API contract và availability |
| **Chi phí nổi bật** | Compute scan, concurrency, BI refresh | Export compute, lưu trữ, băng thông, ingest bên nhận | Service instances, cache, database reads, egress |
| **Lỗi thường gặp** | Query nặng, quá tải, thiếu policy | File thiếu, partial write, nhận trùng, sai snapshot | N+1 query, timeout, stale cache, lỗi auth/pagination |
| **Vận hành** | Workload management, catalog, query audit | Scheduler, manifest, checksum, retry/retention | API gateway, rate limit, scaling, metrics, incident |

**Không dùng bảng này như bảng xếp hạng tuyệt đối.** Một warehouse có materialized view và cache tốt có thể phục vụ dashboard rất nhanh; một API đọc warehouse trực tiếp với SQL không tối ưu có thể chậm hơn BI query. Thiết kế cụ thể mới quyết định chất lượng.

## 4. Khung quyết định có thứ tự

Một cách lựa chọn thực dụng:

1. **Cần câu hỏi linh hoạt và quyền SQL?** Nếu người dùng thay đổi bộ lọc, JOIN và tính toán ad hoc, ưu tiên **direct query** qua mô hình dữ liệu được quản trị.
2. **Cần giao nhiều dòng ở một mốc xác định, không liên tục?** Nếu bên nhận xử lý hàng trăm nghìn/hàng triệu dòng qua batch, ưu tiên **extract** có manifest, snapshot và kiểm tra giao nhận.
3. **Cần tra cứu nhanh, nhiều request nhỏ, hợp đồng ổn định?** Nếu ứng dụng có request từ từng người dùng, ưu tiên **API** với dữ liệu được tối ưu để phục vụ.
4. **Nhu cầu vừa tương tác vừa bulk?** Cung cấp **API cho request nhỏ** và **asynchronous export** cho truy vấn lớn; đừng trả triệu dòng từ một HTTP request đồng bộ.
5. **Có nhiều nhóm khác nhau?** Công bố **nhiều interface của một data product** với shared semantic definition, nhưng contract và security tách riêng.

### 4.1. Cây lựa chọn

~~~mermaid
flowchart TD
    A["Yêu cầu tiêu thụ dữ liệu"] --> B{"Cần SQL linh hoạt / ad hoc?"}
    B -- "Có" --> Q["Direct query / governed view"]
    B -- "Không" --> C{"Đọc hàng loạt theo kỳ hoặc snapshot?"}
    C -- "Có" --> E["Extract + manifest + delivery"]
    C -- "Không" --> D{"Request tương tác nhỏ / API contract?"}
    D -- "Có" --> P["API + read model / cache"]
    D -- "Không" --> R["Làm rõ grain, tần suất, latency"]
    R --> H["Có thể phối hợp nhiều interface"]
    Q --> H
    E --> H
    P --> H
~~~

Hãy hoàn thành **yêu cầu bảo mật và phạm vi dữ liệu** trước khi tối ưu tốc độ. Một consumer ngoài tổ chức không nên được cấp SQL trực tiếp vào bảng chứa PII chỉ vì cách này dễ triển khai.

## 5. Truy vấn trực tiếp: thiết kế và điều kiện sử dụng

### 5.1. Cấu trúc phổ biến

~~~mermaid
flowchart LR
    U["Analyst / BI"] --> C["SSO, role, query gateway"]
    C --> V["Governed view / semantic model"]
    V --> W["Warehouse / lakehouse SQL engine"]
    W --> M["Gold tables / materialized views"]
    W --> O["Query audit + workload metrics"]
~~~

Direct query phù hợp khi consumer có quyền truy vấn và cần thay đổi chiều phân tích như **ngày, khu vực, sản phẩm, kênh bán**, không muốn chờ nhóm dữ liệu xuất từng file cho từng câu hỏi.

### 5.2. Phục vụ qua bảng gold hoặc governed view

Ví dụ một bảng gold:

~~~sql
-- SQL minh họa. Lược đồ/tên đối tượng theo engine thực tế.
SELECT
    order_date,
    completed_order_count,
    gross_sales_vnd
FROM prod.gold.fct_sales_daily
WHERE order_date >= DATE '2026-12-01'
  AND order_date <  DATE '2027-01-01'
ORDER BY order_date;
~~~

Một **view** hoặc **semantic model** có thể chuẩn hóa định nghĩa chỉ tiêu, giới hạn cột và công bố hợp đồng đọc. Khi người dùng cần dữ liệu theo tenant, quyền ở **row-level** phải được enforce ở backend/query engine theo danh tính thực, không chỉ yêu cầu BI tự chèn điều kiện WHERE.

**Không cấp SELECT trên raw/silver nhạy cảm** chỉ vì dashboard dùng một cột tổng hợp. Hãy tạo interface gold có mục đích rõ, chính sách masking/row access được kiểm thử và quyền metadata catalog phù hợp.

### 5.3. Các rủi ro vận hành

| Rủi ro | Ví dụ | Hướng xử lý |
|---|---|---|
| **Query không giới hạn** | SELECT * bảng 5 năm, JOIN sai tạo nổ số dòng | Workload quota, partition pruning, query review |
| **Concurrency** | Hàng trăm dashboard refresh đồng thời | Tách compute pool, cache, materialized view, concurrency policy |
| **Schema breaking change** | Đổi tên cột trong view dùng bởi nhiều dashboard | Version interface, contract tests, thông báo |
| **Cost surprise** | 1.000 lượt query giống nhau lặp theo lịch | Cache, preaggregation, BI refresh policy |
| **Stale source** | Query chạy rất nhanh nhưng model gold chưa build | Publish freshness metadata và alert |
| **Privilege escalation** | Người dùng SQL đọc bảng không được phép | GRANT hẹp, row/column policy, access audit |

**Workload isolation:** Không nên cho truy vấn ad hoc nặng chạy cùng tài nguyên/queue với tác vụ ingestion hoặc báo cáo có SLO nghiêm ngặt nếu nền tảng hỗ trợ tách workload. Một dashboard có thể làm chậm ETL hay ngược lại.

### 5.4. Khi không nên dùng direct query

Nếu consumer chỉ cần một trạng thái đơn trên điện thoại, không cần SQL tự do. Cho từng thiết bị kết nối trực tiếp warehouse dẫn tới rủi ro credential, concurrency, query cost và khó áp dụng hợp đồng. Nếu đối tác cần nhận 2 triệu dòng mỗi đêm, để họ thực hiện một truy vấn lớn vào warehouse nội bộ có thể gây tải, sai quyền và khó kiểm tra giao nhận.

## 6. Trích xuất dữ liệu: snapshot, file và hợp đồng giao nhận

**Extract** phù hợp khi một consumer muốn nhận **một tập dữ liệu có mốc thời gian rõ ràng** để xử lý độc lập, lưu nội bộ hoặc đối soát. Extract có thể là CSV, Parquet, JSONL hoặc một bảng xuất được quản trị; định dạng phụ thuộc hệ nhận.

### 6.1. Một export đáng tin phải nhất quán

~~~mermaid
flowchart LR
    G["Gold / curated asset"] --> S["Cố định source snapshot/version"]
    S --> T["Spark/SQL export vào temporary prefix"]
    T --> Q["Contract + row count + checksum"]
    Q --> M["Manifest + published marker"]
    M --> P["Đối tác / batch consumer"]
    M --> A["Delivery audit + ack"]
~~~

Không ghi file trực tiếp vào **đường mà đối tác đang quét** trước khi hoàn tất. Nếu consumer thấy file đầu tiên khi producer còn đang tạo các phần còn lại, họ có thể đọc **bản xuất chưa hoàn chỉnh**. Một mẫu tốt:

1. Chốt **dataset/version/watermark** và **phạm vi dữ liệu**.
2. Ghi các file vào **staging prefix không công khai** theo run ID.
3. Kiểm tra schema, số dòng, kích thước, checksum và quyền truy cập.
4. Công bố manifest hoặc marker hoàn tất **sau khi tất cả file cần thiết sẵn sàng**.
5. Consumer chỉ đọc export có manifest đã công bố và kiểm tra kết quả.
6. Ghi nhận **delivery/acknowledgement**, áp dụng retention và cleanup đúng chính sách.

**Không mặc định rename/copy một thư mục object storage là thao tác atomic.** Có dịch vụ dùng thao tác copy/delete; phải dùng giao thức publish được thiết kế để consumer không đọc partial files.

### 6.2. CSV, Parquet và JSONL

| Định dạng | Điểm mạnh | Cần kiểm tra |
|---|---|---|
| **CSV** | Tương thích nhiều hệ kế toán/đối soát | Encoding UTF-8, header, delimiter, quote, newline, null và kiểu ngày/decimal; spreadsheet formula injection |
| **Parquet** | Columnar, nén tốt, giữ kiểu dữ liệu, hiệu quả cho analytics | Schema compatibility, decimal precision, timezone, partition và reader hỗ trợ |
| **JSONL** | Mỗi dòng một JSON object, linh hoạt và dễ truyền event | Schema/version, nested field, parse lỗi, kích thước dòng, null semantics |
| **Avro hoặc format schema-aware khác** | Gắn schema/compatibility rõ hơn khi hệ hỗ trợ | Registry/version, các quy tắc evolution và định dạng cụ thể |

Một file CSV có thể vô tình chứa giá trị bắt đầu bằng ký tự diễn giải công thức khi mở bằng bảng tính. Nếu file được mở trong spreadsheet, hãy đánh giá **formula injection** và chọn cách encode/escape theo công cụ nhận. Không làm méo dữ liệu nghiệp vụ tùy tiện; tốt nhất trao đổi định dạng và quy tắc xử lý với consumer.

### 6.3. Hợp đồng export và manifest

Đây là **YAML minh họa** do đội Data Engineering định nghĩa, không phải schema của một nền tảng cụ thể:

~~~yaml
export_id: partner-a-orders-2026-12-15-v1
data_product: commerce_completed_orders
contract_version: 1
consumer: partner-a
snapshot:
  source_asset: prod.gold.v_partner_completed_orders
  source_version: example-version-1042
  business_date: "2026-12-15"
  timezone: Asia/Ho_Chi_Minh
  published_at_utc: "2026-12-15T19:30:00Z"
format:
  type: parquet
  schema_version: 1
delivery:
  location: "s3://example-partner-exports/partner-a/2026-12-15/v1/"
  completed_marker_required: true
  encrypted: true
quality:
  expected_rows: 2
  completed_amount_sum_vnd: 170000
  checksum_algorithm: sha256
retention:
  delivery_days: 14
access:
  allowed_consumer: partner-a
  requires_approved_identity: true
~~~

Trong triển khai thực, manifest nên có **danh sách file + checksum của từng file**, kích thước, phiên bản schema, idempotency key, snapshot/watermark, điều kiện truy cập và kết quả quality. Chỉ số **expected_rows** phải được tính từ snapshot đã cố định và kiểm tra với output thực, không nhập thủ công rồi coi là chứng cứ.

**Checksum SHA-256** giúp phát hiện thay đổi hoặc lỗi truyền file khi đã có giá trị hash đáng tin; nó **không thay thế chữ ký xác thực**, encryption, IAM hay phân quyền consumer.

### 6.4. Full extract và incremental extract

**Full extract** cung cấp toàn bộ dataset trong phạm vi, dễ cho consumer thay snapshot nhưng có thể tốn tài nguyên và băng thông. **Incremental extract** chỉ cung cấp phần thay đổi kể từ watermark trước đó, giảm khối lượng nhưng đòi hỏi:

- Định nghĩa **event time, commit time và export watermark** rõ ràng.
- Chuyển cả **insert/update/delete**, không chỉ các dòng mới.
- Xử lý **late arrival**, retry, duplicate và trường hợp nhận file sai thứ tự.
- Có **stable key + version** để consumer thực hiện upsert/idempotency.
- Có quy trình **reconciliation và full refresh** khi consumer lệch trạng thái.

Một file incremental vắng một order không có nghĩa order bị xóa. **Delete/tombstone** cần được biểu diễn tường minh nếu hợp đồng yêu cầu.

### 6.5. Phân phối an toàn và lưu trữ

Đối tác có thể nhận qua **object-store cross-account**, dịch vụ chia sẻ file, SFTP hoặc kênh truyền được phê duyệt. Cần:

- Xác minh danh tính bên nhận, giới hạn **đúng prefix/tenant/export**, quyền tối thiểu và hết hạn access.
- Mã hóa khi lưu và truyền; quản lý key/rotation theo policy.
- Không đặt PII, token hoặc credential trong tên file/public URL.
- Không để **pre-signed URL** có thời hạn quá dài, bị ghi vào log hoặc tái sử dụng ngoài ý định.
- Ghi ai đã nhận, lúc nào, phiên bản nào, trạng thái hoàn tất và hạn lưu.
- Có quy trình sửa/xóa bản đã giao khi phát hiện lỗi hoặc theo nghĩa vụ hợp đồng.

**Không đồng nhất delivered với consumed:** producer đã công bố file chưa chứng minh consumer đã tải và kiểm tra thành công. Nếu yêu cầu có tính đối soát, dùng acknowledgement và số liệu reconciliation từ bên nhận.

## 7. API: phục vụ request tương tác với hợp đồng rõ ràng

API phù hợp cho ứng dụng cần **một phần dữ liệu cụ thể** với độ trễ và quyền dựa trên request. Ví dụ người dùng xem trạng thái một đơn, API xác minh họ sở hữu đơn rồi trả **order_id, status, updated_at**, thay vì trả cả bảng orders.

### 7.1. Kiến trúc API có read model

~~~mermaid
flowchart LR
    APP["Web / mobile / consumer app"] --> GW["API gateway + auth"]
    GW --> S["Serving service"]
    S --> C["Cache / serving DB"]
    C --> M["Read model cập nhật từ Silver/Gold"]
    L["Spark/dbt hoặc CDC update"] --> M
    S --> O["Rate limit, metrics, traces, audit"]
~~~

API có thể đọc trực tiếp warehouse trong những trường hợp tải thấp và query có giới hạn; nhưng với **lượng request cao và latency nghiêm ngặt**, thường cần **serving database, index, cache hoặc materialized read model**. Đưa tất cả request vào một truy vấn warehouse có thể tạo bottleneck/concurrency/cost.

**Không áp dụng read model một cách máy móc:** thêm cache/index/read store tạo thêm pipeline đồng bộ, drift, quyền và trách nhiệm vận hành. Chỉ thêm khi yêu cầu cho thấy cần thiết.

### 7.2. Hợp đồng request/response

Một API minh họa:

~~~http
GET /v1/orders/O502 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

**Response khi identity hợp lệ và có quyền xem đơn:**

~~~json
{
  "order_id": "O502",
  "status": "pending",
  "total_amount_vnd": 80000,
  "currency": "VND",
  "data_as_of": "2026-12-15T12:15:00Z",
  "schema_version": "1"
}
~~~

**Lưu ý:** Token trong ví dụ chỉ là ký hiệu, không dùng credential thật. Response phải **lọc theo danh tính đã xác thực**, không dựa vào giá trị **customer_id** do client tự khai báo rồi mặc nhiên tin là đúng.

Một số quy ước response:

| Tình huống | Cách biểu diễn |
|---|---|
| Request hợp lệ, có dữ liệu | 200 cùng schema response |
| Không có quyền hoặc không thể tiết lộ sự tồn tại asset | 403 hoặc 404 theo chính sách chống lộ thông tin |
| Không có order trong phạm vi được phép | 404 |
| Request sai tham số | 400/422 tùy hợp đồng |
| Quá giới hạn request | 429, có Retry-After nếu phù hợp |
| Backend tạm không phục vụ | 503, không trả dữ liệu sai một cách im lặng |
| Batch quá lớn | API job export bất đồng bộ hoặc kênh extract |

Đừng để **200 OK** đi kèm dữ liệu mặc định hoặc stale không được đánh dấu khi backend lỗi, trừ khi sản phẩm có **stale-on-error policy** rõ ràng, công bố tuổi dữ liệu và giới hạn chấp nhận được.

### 7.3. Authentication, authorization và anti-IDOR

Trong API:

1. **AuthN:** xác minh issuer, audience, chữ ký và hạn token theo cơ chế tin cậy.
2. **AuthZ:** ánh xạ subject/client tới tenant và quyền truy cập từng object/field.
3. **Resource filtering:** truy vấn chỉ lấy **order_id thuộc tenant/người dùng đã được phép**, thay vì lấy order bất kỳ rồi mới trả dữ liệu.
4. **Data minimization:** response chỉ chứa thông tin cần cho use case.
5. **Audit & rate limit:** ghi dấu vết request và giới hạn lạm dụng, không log access token/PII.

Nếu chỉ có endpoint **/orders/{order_id}** nhưng không kiểm tra ownership, người dùng có thể thay **O502** thành **O501** để đọc dữ liệu người khác. Đây là lỗi phân quyền ở cấp object, dù token được xác thực hợp lệ.

### 7.4. Phân trang, lọc và tính ổn định

Với danh sách nhiều order:

~~~http
GET /v1/orders?limit=50&cursor=<opaque-cursor>
~~~

Cần quy định:

- **Max page size** và trường sort ổn định, ví dụ **updated_at + order_id**.
- Cursor gắn **tenant, filter, sort, snapshot/watermark** và có integrity protection hoặc xác thực phù hợp; không cho client sửa cursor để xem dữ liệu tenant khác.
- Cách xử lý bản ghi mới/cập nhật giữa hai trang, đặc biệt khi consumer yêu cầu snapshot ổn định.
- Response có **next_cursor** khi còn dữ liệu, dấu hiệu **data_as_of** hoặc version.
- Rate limits, timeout, retry và quyền dữ liệu tiếp tục áp dụng cho từng trang.

**Offset pagination** có thể làm lặp/mất item nếu dữ liệu thay đổi hoặc offset quá lớn. Cursor-based pagination thường phù hợp hơn cho danh sách thay đổi liên tục, nhưng **không tự bảo đảm snapshot consistency** nếu backend không hỗ trợ.

### 7.5. Hợp đồng versioning

Thêm trường tùy chọn thường dễ tương thích hơn việc đổi tên hoặc đổi nghĩa trường đã phát hành. Nếu cần thay **status** sang enum mới hoặc đổi **total_amount_vnd** từ integer sang string, hãy đánh giá tương thích client, version API và lịch deprecation.

API version chỉ là một phần; **business semantics** cũng cần được version hóa. Một response có field giống nhau nhưng đổi cách tính **gross_sales_vnd** vẫn có thể là breaking change.

## 8. Tình huống xuyên suốt: cùng dữ liệu, ba cách tiêu thụ

Giả sử lakehouse của một nền tảng thương mại chứa bảng **prod.silver.orders** với **một dòng cho mỗi order_id ở trạng thái hiện hành**. Dữ liệu thử thuộc cùng ngày nghiệp vụ **2026-12-15, Asia/Ho_Chi_Minh**. Các mã và giá trị là **giả định**, không phải dữ liệu người dùng.

| order_id | customer_id | partner_id | status | total_amount_vnd |
|---|---|---|---|---:|
| **O501** | C001 | partner-a | completed | 120.000 |
| **O502** | C002 | partner-a | pending | 80.000 |
| **O503** | C001 | partner-a | refunded | 200.000 |
| **O504** | C003 | partner-b | completed | 300.000 |
| **O505** | C002 | partner-a | completed | 50.000 |
| **O506** | C003 | partner-b | cancelled | 150.000 |

**Data contract nghiệp vụ mẫu:**

- Một bản ghi/đơn hiện hành, **order_id** duy nhất.
- **gross_sales_vnd** chỉ tính đơn **completed**, không tính pending/refunded/cancelled, chưa trừ các điều chỉnh khác.
- Mọi amount là số nguyên đơn vị **VND**, không âm.
- BI tổng hợp theo **ngày đặt hàng tại Việt Nam**, không theo ngày ingest.
- Bên nhận **partner-a** chỉ được nhận dữ liệu thuộc partner-a và các cột đã được duyệt.
- Ứng dụng cho **C002** chỉ đọc những đơn C002 được phép xem.

### 8.1. Người dùng BI: direct query

Nhóm BI muốn xem doanh thu theo ngày, lọc nhiều chiều tùy ý và đi từ dashboard xuống truy vấn chi tiết đã được phân quyền. Bảng gold có:

~~~sql
SELECT
    order_date,
    COUNT(DISTINCT order_id) AS completed_order_count,
    SUM(total_amount_vnd) AS gross_sales_vnd
FROM prod.silver.orders
WHERE status = 'completed'
GROUP BY order_date;
~~~

**Kết quả ngày 2026-12-15:**

- Đơn completed: **O501, O504, O505** → **3 đơn**.
- Doanh thu: **120.000 + 300.000 + 50.000 = 470.000 VND**.

Trong hệ thực tế, BI nên đọc **prod.gold.fct_sales_daily** hoặc governed view/semantic model đã được kiểm chứng thay vì tự tính lại từ silver cho mọi dashboard. Câu SQL trên để minh họa định nghĩa và expected result.

### 8.2. Đối tác partner-a: extract theo ngày

Đối tác A cần bản xuất hoàn tất mỗi ngày, chỉ gồm những đơn **completed thuộc partner-a** và những trường được hợp đồng cho phép.

**Kết quả từ snapshot mẫu:**

| order_ref | business_date | status | amount_vnd |
|---|---|---|---:|
| TOKEN-O501 | 2026-12-15 | completed | 120.000 |
| TOKEN-O505 | 2026-12-15 | completed | 50.000 |

**Expected:** **2 dòng**, **tổng 170.000 VND**. **O502** chưa completed, **O503** refunded và **O504** thuộc partner-b nên không có trong file.

**TOKEN-O501/TOKEN-O505** là mã token minh họa, không phải kết quả một thuật toán bảo vệ danh tính. Trong hệ thật, phải dùng cách ánh xạ order_ref được phê duyệt và tránh lộ định danh nội bộ nếu hợp đồng không cho phép.

Nếu export chạy hằng ngày, đối tác có thể chấp nhận dữ liệu từ **snapshot đã đóng kỳ**. Điều cần đảm bảo là đúng **ngày nghiệp vụ, phạm vi tenant, trạng thái, completeness** và có cơ chế sửa bản xuất khi phát hiện late event.

### 8.3. Ứng dụng C002: API tương tác

Ứng dụng cần đọc trạng thái **O502** một cách nhanh chóng. Sau AuthN/AuthZ, API trả **pending** và **80.000 VND**. Người dùng C002 cũng có thể được phép đọc **O505**, nhưng phải **bị từ chối** khi thử xem **O501** của C001.

Một API có **p95 dưới 300 ms** và dữ liệu **không cũ quá 2 phút** là mục tiêu minh họa cho ứng dụng; không bảo đảm chỉ bằng việc chọn HTTP. Nếu warehouse không đạt mục tiêu tại mức request cao, cần read model/caching cập nhật theo CDC hoặc pipeline phù hợp và kiểm chứng độ trễ end-to-end.

### 8.4. Bảng lựa chọn

| Consumer | Nhu cầu | Cách phù hợp | Điều phải kiểm chứng |
|---|---|---|---|
| **BI nội bộ** | Drill-down, SQL linh hoạt, vài phút/giờ freshness | **Direct query** trên gold/semantic layer | Quyền SQL, query cost, freshness và định nghĩa 470.000 VND |
| **Partner A** | Bản hoàn tất theo ngày, tập dữ liệu lớn | **Extract** có manifest và giao nhận | Tenant filtering, 2 dòng/170.000 VND, file integrity, ack |
| **Ứng dụng C002** | Tra cứu trạng thái một đơn, latency thấp | **API** có AuthZ và read model khi cần | O502 trả pending, O501 bị từ chối, latency và freshness |

## 9. Chọn bằng SLO và ngân sách, không chỉ bằng công nghệ

### 9.1. Ví dụ SLO do đội sản phẩm đề xuất

| Interface | Freshness mục tiêu | Latency/delivery | Availability hoặc completeness | Ghi chú |
|---|---|---|---|---|
| **BI direct** | Bảng gold không chậm quá 30 phút so với dữ liệu nguồn được cam kết | p95 query dưới 5 giây cho dashboard đã tối ưu | 99,5% query hợp lệ thành công | Phân biệt BI cache với dữ liệu gold |
| **Daily extract** | Snapshot của ngày nghiệp vụ đã đóng kỳ, theo lịch công bố | File + manifest có trước 03:00 ICT ngày kế tiếp | 99,5% kỳ giao đúng hạn và đủ file | Có lịch sửa bản khi late events |
| **Order API** | Dữ liệu phục vụ không cũ quá 2 phút | p95 request dưới 300 ms | 99,9% request hợp lệ thành công | Cần cơ chế timeout/retry và read model |

Các số trên là **SLO giả định để thiết kế**, không phải khả năng mặc định của warehouse, object storage hay API. Cần chốt **định nghĩa SLI**: query nào được tính, timeout bao nhiêu, khu vực thời gian, cửa sổ đo, request hợp lệ, cách xử lý downtime có kế hoạch.

### 9.2. Tính tải giả định

Giả sử **50 dashboard**, mỗi dashboard chạy **1 truy vấn khi refresh**, refresh **4 lần/giờ** trong **8 giờ làm việc**:

\[
50 \times 4 \times 8 = 1.600\ \text{truy vấn/ngày}
\]

Đây là **số truy vấn giả định**. Thực tế dashboard có thể chạy nhiều query, cache kết quả, refresh theo nhu cầu người xem hoặc dùng materialized view. Nếu mỗi lần đều scan bảng lớn, query cost có thể tăng; nên đo **bytes scanned/CPU time/credits** chứ không chỉ đếm dashboard.

Đối với đối tác nhận **1 file mỗi ngày**, chi phí nổi bật là export compute, băng thông, lưu trữ, kiểm tra file và retry. Với API **100.000 request/ngày**, cần đo **p95/p99 latency, QPS peak, cache hit ratio, DB queries/request và egress**, không lấy trung bình ngày thay thế peak.

### 9.3. Mô hình tổng chi phí sở hữu

Ước tính theo từng phương án:

~~~text
Direct =
    serving query compute
  + BI / concurrency overhead
  + governance / operational cost

Extract =
    export compute
  + temporary and retained storage
  + transfer / egress
  + retry, monitoring, partner reconciliation

API =
    service / gateway instances
  + read-model storage and refresh
  + backend queries / cache
  + network / egress
  + security, availability, incident handling
~~~

**Không có công thức tiền tệ cố định áp dụng mọi cloud**; giá, autoscaling, cache, dữ liệu và truy vấn thay đổi. Khi so sánh, phải dùng **cùng traffic profile, cùng freshness SLO, cùng phạm vi dữ liệu và cùng mức độ bảo mật**. Một lựa chọn rẻ nhưng không đáp ứng hợp đồng là không tương đương.

## 10. Freshness, snapshot consistency và data contract

### 10.1. Một mốc thời gian có nhiều ý nghĩa

- **event_at:** khi sự kiện nghiệp vụ xảy ra.
- **ingested_at:** khi pipeline thu nhận event.
- **processed_at:** khi Spark/dbt xử lý xong.
- **published_at:** khi data product/read model/export được công bố.
- **data_as_of / source_watermark:** mốc nguồn mà dữ liệu đã bao phủ theo quy tắc công bố.

Ví dụ API trả lúc 10:00 nhưng **data_as_of = 09:58** thì độ mới 2 phút. Không được lấy thời gian hệ thống vừa trả response làm bằng chứng data mới.

### 10.2. Tính nhất quán khi nhiều consumer cùng đọc

Một đối tác nhận extract theo ngày cần **snapshot ổn định** để tổng số tiền và số dòng không thay đổi giữa file đầu tiên và cuối cùng. Direct query có thể thấy dữ liệu mới sau mỗi commit; BI cần biết kết quả đang ở **release version** nào. API có thể cache từng object; hai request liên tiếp có thể trả hai phiên bản nếu backend đang cập nhật.

Thiết kế cần chọn:

- **Strong/transactional read** cho thao tác cần nhất quán tại thời điểm đọc.
- **Snapshot consistency** cho export nhiều file hoặc báo cáo chốt kỳ.
- **Eventual consistency** cho API/read model cập nhật bất đồng bộ, với **freshness bound** và cách công bố lag.

Không hứa **strong consistency** nếu dữ liệu đi qua Kafka, Spark, warehouse và cache mà không có protocol đồng bộ để kiểm chứng.

### 10.3. Late event và sửa dữ liệu đã công bố

Giả sử một event **refund** đến sau khi file partner-a của ngày 15/12 được phát hành. Các lựa chọn:

1. **Reissue** bản extract ngày 15/12 với **revision mới**, thay bản cũ theo hợp đồng.
2. Gửi **incremental correction** với key/version và operation type.
3. Đưa điều chỉnh vào kỳ sau nếu quy tắc nghiệp vụ và hợp đồng cho phép.

Điều quan trọng là **không âm thầm thay file ở cùng một URL đã công bố** mà không thay version/manifest; consumer cần biết họ đã xử lý revision nào. Biến động trong bảng gold cũng phải được đánh dấu bởi **recompute/backfill run ID**.

## 11. Bảo mật và riêng tư theo từng cách cung cấp

### 11.1. Các lớp bắt buộc

| Vấn đề | Direct query | Extract | API |
|---|---|---|---|
| **Danh tính** | User/service account, SSO, role | Consumer identity, sharing role hoặc cấp file | OAuth/OIDC/mTLS theo ngữ cảnh và audience |
| **Phân quyền** | Schema/table/view/row/column | Tenant/prefix/file permission, hợp đồng bên nhận | Object/tenant/field authorization cho mỗi request |
| **Dữ liệu nhạy cảm** | Masking, governed view | Minimization trước export, encryption | Response minimization, redaction |
| **Lưu giữ** | Table/snapshot/warehouse policy | TTL file, bản sao bên nhận, revocation | Cache TTL, logs, read-model retention |
| **Audit** | Query ID, principal, asset | Export ID, version, người nhận/ack | Request ID, principal, resource, outcome |
| **Sự cố** | Thu hồi role, chặn query | Dừng chia sẻ và phối hợp thu hồi đã phát | Disable token/client, circuit breaker, purge cache |

### 11.2. Phải bảo vệ cả đường dữ liệu nền

Một governed view áp dụng row-level filtering ở SQL engine chưa chắc bảo vệ file Parquet nếu Spark/SDK có quyền đọc object storage trực tiếp. Tương tự, API có AuthZ nhưng tài khoản read model có thể đọc quá nhiều tài sản. Cần kiểm thử **policy tại mọi đường truy cập thực**, không coi catalog tag là enforcement.

### 11.3. Quyền với bản export khó thu hồi

Khi file đã tải xuống máy của đối tác, chỉ **hủy URL hoặc đổi IAM** không tự xóa bản sao đã nhận. Hợp đồng phải có nghĩa vụ lưu giữ/xóa, yêu cầu sửa/thu hồi, người liên hệ và bằng chứng xác nhận. Không khẳng định “đã xóa dữ liệu đối tác” chỉ vì producer xóa file nguồn.

## 12. API và extract phải có idempotency, paging và khả năng retry

### 12.1. Retry cho export

Một job export có thể thất bại sau khi tạo được 3/5 file. Nếu chạy lại với **run_id khác và công bố đồng thời**, consumer có thể nhận duplicate hoặc trộn các version.

Quy tắc nên có:

- **Export ID/idempotency key** nhất quán theo consumer, business period, snapshot và revision.
- Staging riêng; chỉ publish **khi manifest đủ**.
- Nếu retry cùng export ID, xử lý có thể tái chạy mà không phát hành hai kết quả mâu thuẫn.
- Consumer dùng manifest ID để ghi nhận đã xử lý; kiểm tra checksum/file count.
- Khi cần sửa số liệu, phát hành **revision mới** và chỉ rõ quan hệ bản mới/bản cũ.

### 12.2. Retry API phải không gây tác dụng phụ bất ngờ

Đối với API **GET**, việc retry nên an toàn về semantics và tuân thủ rate limit. Với endpoint **tạo job export POST**, nên có **idempotency key** để retry không tạo nhiều job tương đương.

Nếu API phục vụ dữ liệu qua cache, cần quy định **cache key bao gồm phạm vi tenant/quyền thích hợp**, tránh trả dữ liệu từ cache tenant A cho tenant B. Cache invalidation phải xem xét update, delete và đổi quyền; một bản ghi đã bị cấm truy cập không thể tiếp tục trả từ cache chưa hết TTL một cách trái chính sách.

### 12.3. Không dùng API đồng bộ để đẩy dữ liệu quá lớn

Thay vì:

~~~http
GET /v1/orders?limit=5000000
~~~

Thiết kế:

~~~http
POST /v1/exports
Content-Type: application/json
Idempotency-Key: request-2026-12-15-partner-a

{"business_date":"2026-12-15","format":"parquet"}
~~~

API có thể trả **202 Accepted** cùng **job_id**, cho phép polling/tracking; khi hoàn thành mới cung cấp **manifest hoặc đường dẫn được bảo vệ**. Đây là mô hình **API điều phối + extract vận chuyển dữ liệu**, kết hợp điểm mạnh của hai cách.

## 13. Ví dụ data contract cho ba interface

### 13.1. Định nghĩa nghiệp vụ dùng chung

Một data product tốt có **shared semantic contract**, chẳng hạn:

~~~yaml
data_product: commerce_orders
owner: team-data-commerce
business_timezone: Asia/Ho_Chi_Minh
grain:
  current_orders: one_row_per_order_id
metric:
  name: gross_sales_vnd
  unit: VND
  definition: sum_amount_of_current_completed_orders
  included_statuses: [completed]
  excluded_statuses: [pending, refunded, cancelled]
security:
  classification: restricted_at_order_level
  consumer_scope: tenant_and_entitlement_based
interfaces:
  - type: sql_view
    name: prod.gold.fct_sales_daily
    contract_version: 1
  - type: daily_extract
    name: partner_completed_orders
    contract_version: 1
  - type: api
    name: orders_read_api
    contract_version: 1
~~~

Đây là **metadata minh họa**; trường **consumer_scope** không tự tạo IAM/API policy. Mỗi interface cần contract vật lý riêng: cột, type, nullability, error behavior, freshness, retention, versioning, phương pháp kiểm chứng và owner.

### 13.2. Data product có nhiều SLO

Một điều nên tránh là ghi một SLO chung “orders được cập nhật trong 2 phút” rồi mặc định **mọi interface** giống nhau. SQL gold có thể cập nhật 15 phút, extract hằng ngày, API read model 2 phút. Cần công bố **SLO ở cấp interface** kèm source watermark.

### 13.3. Thay đổi contract không đồng nghĩa thay đổi field

Ví dụ thay filter từ **completed** sang **completed hoặc pending** không thay cột hoặc kiểu dữ liệu nhưng thay nghĩa **gross_sales_vnd**. Đây là **semantic breaking change** đối với báo cáo và extract dù API schema validation vẫn đạt. Cần review nghiệp vụ, version và thông báo consumer trước publish.

## 14. CI/CD và quality gates cho data serving

Các bước từ source tới interface:

~~~mermaid
flowchart TD
    A["PR thay Spark/dbt/API/export"] --> B["Static checks + schema/contract"]
    B --> C["Fixture hợp lệ, lỗi và edge cases"]
    C --> D["Build curated/gold vào staging"]
    D --> E["Semantic & quality assertions"]
    E --> F["Security tests theo interface"]
    F --> G["Performance / freshness smoke tests"]
    G --> H{"Đạt release gate?"}
    H -- "Không" --> X["Chặn release, lưu bằng chứng"]
    H -- "Có" --> I["Publish version + rollout"]
    I --> J["Post-publish monitoring / rollback plan"]
~~~

### 14.1. Test cho direct query

- View/bảng có **schema ổn định**, không null ở cột bắt buộc và đúng grain.
- Test role **được phép** SELECT đúng interface; role trái tenant **bị từ chối**.
- Query BI chuẩn đạt độ trễ/thời gian thực thi phù hợp trong workload profile.
- Freshness timestamp/metadata khớp pipeline thực.
- Model dbt và dashboard chấp nhận thay đổi, không rơi field/đổi nghĩa không được duyệt.

### 14.2. Test cho extract

- **Đúng snapshot, business date, tenant, số dòng, tổng tiền, schema và file count**.
- Nếu ghi nhiều file, consumer không nhìn thấy manifest **trước khi tất cả file hoàn tất**.
- Retry cùng export ID không tạo kết quả lặp; revision khác được công bố minh bạch.
- File được mã hóa, quyền đúng prefix, retention và cleanup hoạt động.
- Có test dữ liệu đến muộn, correction, checksum sai và lỗi giao nhận.

### 14.3. Test cho API

- Request hợp lệ nhận response đúng schema và giá trị; request thiếu quyền không tiết lộ object.
- **O502** của C002 truy cập được; **O501** của C001 bị từ chối đối với C002.
- Test 400/404/429/503, pagination, cursor tamper, rate limits và timeout.
- Đo **p95 latency**, cache hit và source freshness tại traffic dự kiến.
- Test **cache invalidation** sau update/delete/đổi quyền; không để cross-tenant leak.
- Test contract version, deprecation và rollout/rollback.

### 14.4. Bộ fixture với expected result

Với sáu đơn hàng ở mục 8:

| Check | Expected |
|---|---|
| Số order ID duy nhất | **6** |
| BI completed orders | **3** |
| BI gross sales 2026-12-15 | **470.000 VND** |
| Partner-A completed export | **2 dòng** |
| Partner-A completed total | **170.000 VND** |
| API GET O502 cho C002 | **200, status=pending, 80.000 VND** |
| API GET O501 cho C002 | **Không trả dữ liệu đơn**, 403/404 theo policy |

Những assertion này kiểm tra **nghĩa**, không chỉ code compile hay số dòng lớn hơn 0. Nếu code update trạng thái mà vẫn trả 470.000 cho dữ liệu nguồn đã đổi, phải điều tra expected output theo snapshot mới; không giữ test cũ một cách mù quáng.

## 15. Observability và vận hành sau công bố

| Phương án | SLI/metric cần theo dõi | Mẫu cảnh báo |
|---|---|---|
| **Direct query** | Query success, p95/p99 duration, concurrency, bytes scanned, role deny, data freshness | Dashboard query p95 vượt ngưỡng liên tiếp |
| **Extract** | Scheduled vs completed, file count, row count, checksum, publish delay, ack, retry, retention cleanup | Đã 03:00 ICT chưa có manifest hợp lệ |
| **API** | 2xx/4xx/5xx, p95/p99, throughput, backend latency, cache age, unauthorized attempts | 5xx hoặc data_as_of vượt freshness SLO |
| **Shared product** | Contract test, schema changes, lineage, source watermark, incident impact | Gold model đổi logic mà interface chưa được duyệt |

### 15.1. Không nhầm lỗi và kỳ vọng

**4xx** như 403 do quyền truy cập bị từ chối hợp lệ có thể là hành vi bảo vệ đúng; không gom mọi 4xx thành server downtime. Ngược lại, 200 trả dữ liệu sai tenant là **lỗi nghiêm trọng** dù availability nhìn trên HTTP status vẫn cao.

**Delivery thành công** không chứng minh tính đúng đắn của file; cần dữ liệu/manifest/reconciliation. **Query thành công** không chứng minh business metric đúng; cần semantic tests và consumer validation.

### 15.2. Run manifest/incident context

Một lần publish nên lưu: **run_id, code commit, data source version, watermark, business date, contract version, số dòng, metric tổng hợp, interface, quyền, checksum/query ID, thời điểm publish, kết quả quality và người phê duyệt**. Nếu có sự cố, các metadata này giúp tái dựng phiên bản đã phát hành và quyết định rollback/reissue.

### 15.3. Xử lý sự cố theo interface

- **Direct query:** tạm dừng view/model lỗi hoặc chuyển về phiên bản cũ theo cơ chế đã hỗ trợ; giữ truy vấn audit và đánh giá dashboard downstream.
- **Extract:** dừng phát hành manifest, cách ly file sai, công bố revision sửa và liên hệ consumer đã tải bản cũ.
- **API:** cô lập read model lỗi, chặn cache stale ngoài policy, rollback service hoặc định tuyến về phiên bản đã kiểm thử; không âm thầm trả dữ liệu cross-tenant.

Khi khôi phục từ snapshot/backup, phải xem các quyết định xóa/sửa hợp lệ theo privacy/retention và những update đến sau mốc phục hồi; không restore toàn bảng rồi tự công bố thành công.

## 16. Kiến trúc hybrid: API truy vấn nhỏ, extract cho dữ liệu lớn

Nhiều hệ thống phù hợp nhất với tổ hợp:

~~~mermaid
flowchart LR
    P["Gold / curated data product"] --> B["Governed SQL / semantic layer"]
    P --> E["Export engine"]
    P --> M["Read model"]
    B --> BI["BI / Analysts"]
    M --> A["GET /v1/orders/{id}"]
    A --> APP["Ứng dụng"]
    APP --> X["POST /v1/exports"]
    X --> J["Async export job"]
    J --> E
    E --> F["Versioned files + manifest"]
    F --> C["Đối tác / batch consumer"]
~~~

Điểm mạnh:

- **BI** giữ khả năng drill-down qua SQL được quản trị.
- **Ứng dụng** dùng API có auth, rate limit và latency được tối ưu.
- **Bulk consumer** dùng export async, không giữ HTTP connection lâu hay làm nghẽn API.
- Các interface dùng chung **business definitions và lineage**, nhưng release, cache, retention và quyền được quản lý riêng.

Điểm phải trả giá:

- Thêm read model/copy dẫn tới **độ trễ đồng bộ, drift và chi phí vận hành**.
- Cần **mốc source snapshot/watermark** để so dữ liệu giữa SQL, API và file.
- Cần chiến lược cập nhật khi **refund, late event, schema change hoặc privacy deletion**.
- API điều phối export không thay cho quy trình xác nhận đối tác đã nhận và kiểm tra file.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Cho mọi ứng dụng kết nối SQL trực tiếp | Quyền lớn, tải biến động, credential lộ | API có AuthZ, view/read model theo nhu cầu |
| Dùng REST để trả hàng triệu record đồng bộ | Timeout, memory, retry tốn kém | Async export + manifest |
| Đánh đồng API nhanh với dữ liệu mới | Cache/read model có thể cũ | Công bố data_as_of và freshness SLO |
| Trả extract ngay khi file đầu tiên xuất hiện | Consumer đọc partial dataset | Staging, kiểm tra file rồi publish manifest |
| Dùng CSV không có contract | Sai type/null/encoding, parsing khác nhau | Schema/version và định dạng rõ |
| Không lưu snapshot khi export | File khác nhau đọc các thời điểm khác nhau | Source version và nhất quán theo kỳ |
| Chỉ xuất dữ liệu mới, bỏ delete/update | Consumer giữ record đã thay đổi | Incremental contract có operation/version |
| Chia sẻ cả bucket cho một đối tác | Lộ dữ liệu tenant khác | Prefix/file entitlement và audit |
| API kiểm tra token nhưng không ownership | IDOR, đọc đơn của người khác | AuthZ ở cấp object/tenant |
| Cache key thiếu tenant/entitlement | Cross-tenant data leak | Cache isolation và invalidation |
| BI tự định nghĩa lại metric ở mỗi dashboard | Các báo cáo khác nhau dù cùng nguồn | Governed semantic model và golden tests |
| Dùng một SLO cho SQL, export và API | Hiểu sai khả năng phục vụ | Contract/SLO riêng theo interface |
| Không quản lý revision sau late event | Consumer không biết file cũ đã sai | Reissue/version hoặc correction log |
| Nhầm publish với delivered/consumed | Thiếu chứng cứ giao nhận | Ack và reconciliation |
| Không xét storage path trực tiếp | Bypass row/column SQL policy | Policy trên mọi đường truy cập |

## 18. Bài thực hành: chọn giao diện cho ba consumer

### 18.1. Đề bài

Đội Data Engineering đã tạo data product **commerce_orders** trên lakehouse. Spark chuẩn hóa bronze/silver, dbt công bố gold, orchestrator chạy theo lịch; catalog lưu owner, lineage, phân loại dữ liệu và các hợp đồng truy cập. Bảng hiện hành có **sáu đơn** theo mục 8, tất cả thuộc ngày **2026-12-15 ICT**.

**Ba consumer:**

1. **Nhóm phân tích nội bộ:** cần thay chiều lọc và drill-down liên tục, chấp nhận độ mới 30 phút; không được đọc PII không cần thiết.
2. **Đối tác A:** nhận file mỗi sáng trước **03:00 ICT**, có thể lên tới **1 triệu dòng** trong tình huống vận hành thật; chỉ được nhận đơn completed thuộc partner-a, cần số dòng, checksum và xác nhận giao nhận.
3. **Ứng dụng khách hàng:** có khoảng **100.000 request/ngày**, cần đọc một đơn với p95 dưới **300 ms** và freshness trong **2 phút**, phải chống người dùng truy vấn đơn của người khác.

Yêu cầu bổ sung:

- Hệ thống có thể nhận **late refund** sau khi đã phát hành báo cáo hoặc file.
- Đội không cho consumer ngoài tổ chức SELECT trực tiếp bảng silver.
- Mọi interface cần **owner, contract version, SLI/SLO, audit, retention và rollback**.
- Các con số là **giả định thiết kế**, không phải kết quả đo đã đạt.

### 18.2. Nhiệm vụ

1. Chọn **direct query, extract, API hoặc hybrid** cho từng consumer; giải thích theo **khối lượng, latency, freshness, quyền và vận hành**.
2. Tính **doanh thu completed** của cả ngày, số dòng và tổng tiền **partner-a completed** từ sáu đơn.
3. Viết tối thiểu năm trường manifest export, gồm **source version, contract version, row count, checksum, publish time**; chỉ rõ khi nào consumer được đọc file.
4. Thiết kế API GET order với **AuthN/AuthZ**: request C002 đọc O502 và thử đọc O501 phải có kết quả nào?
5. Đề xuất cách update khi **O501** chuyển thành refunded sau lần xuất: cần xử lý file đã phát hành và cache/API thế nào?
6. Đưa ra ba assertion CI cho mỗi interface, trong đó phải có **semantic check và kiểm tra quyền**.
7. Nêu ít nhất hai metric vận hành cho từng interface và một cơ chế ngăn dữ liệu stale bị hiểu là realtime.
8. Đề xuất phương án truy xuất toàn bộ lịch sử của một đối tác nếu khối lượng lớn mà API GET hiện tại giới hạn 50 bản ghi/trang.

### 18.3. Gợi ý tự đối chiếu

- **BI:** direct query trên gold/governed view; cần role, quota, semantic model, freshness. **Đối tác:** snapshot extract với manifest, version/ack. **Ứng dụng:** API có object-level AuthZ, read model/cache khi tải yêu cầu.
- **Tổng doanh thu completed:** O501 120.000 + O504 300.000 + O505 50.000 = **470.000 VND**, **3 đơn**.
- **Partner A completed:** O501 120.000 + O505 50.000 = **170.000 VND**, **2 dòng**. O502 pending, O503 refunded và O504 thuộc partner-b nên không xuất.
- C002 xem **O502** → 200, pending, 80.000 VND nếu đủ quyền; xem **O501** → 403 hoặc 404 theo chính sách không tiết lộ sự tồn tại đơn của người khác.
- Nếu O501 refunded sau snapshot, bản export đã giao cần **revision/correction** theo hợp đồng. Tập completed partner-a mới chỉ còn **O505 = 50.000 VND** nếu không có thay đổi khác; không âm thầm ghi đè file v1 mà không thông báo.
- API cache phải được invalidated/updated sau thay đổi và công bố data_as_of. Nếu ứng dụng cần xuất nhiều dòng, dùng **async export endpoint + file manifest**, không nâng limit đồng bộ lên 1 triệu.
- Gate phải bao gồm **quality, correctness, security**, không chỉ API 200, file tồn tại hoặc query trả dòng.

## 19. Checklist áp dụng trong dự án DataOps

Trước khi chọn hoặc công bố một interface dữ liệu:

- [ ] Đã xác định **consumer, mục đích, grain, mức tải, latency, freshness và quyền**.
- [ ] Đã so sánh direct query, extract, API với yêu cầu và giải thích trade-off.
- [ ] Cả ba interface (nếu dùng) dựa trên **business semantics/data contract được quản trị**.
- [ ] Không để raw/PII lộ ra chỉ vì cách cung cấp nhanh hoặc thuận tiện.
- [ ] Direct query có governed view, quota, isolation, query audit và contract stability.
- [ ] Extract có **snapshot/watermark, staging, manifest, checksum, schema version**, retention và consumer ack nếu cần.
- [ ] Incremental extract định nghĩa rõ INSERT/UPDATE/DELETE, late events, revision và idempotency.
- [ ] API có **AuthN/AuthZ cấp object/tenant**, giới hạn page size, rate limit, timeout và tránh cross-tenant cache.
- [ ] Dữ liệu mới/cũ được công bố bằng **data_as_of/freshness**, không đánh đồng response latency với độ mới.
- [ ] Có quality/semantic checks và security tests cho cả đường SQL, file và API.
- [ ] SLO/SLI được định nghĩa **riêng từng interface**, có metric và người chịu trách nhiệm.
- [ ] Có run manifest, lineage, release version và cách rollback/reissue khi phát hiện sai.
- [ ] Bulk data có kênh extract/async thay vì request đồng bộ không giới hạn.
- [ ] API/read model/file export có chính sách xóa, TTL và kiểm soát truy cập phù hợp.
- [ ] Chi phí được đo theo compute, network, storage, concurrency, cache và vận hành thực.

## 20. Tổng kết

**Truy vấn trực tiếp** phù hợp với phân tích linh hoạt; **trích xuất** phù hợp với giao nhận dữ liệu khối lượng lớn theo kỳ và snapshot; **API** phù hợp với ứng dụng cần hợp đồng tương tác ổn định, độ trễ thấp và kiểm soát quyền ở cấp request. Một data product có thể cần **cả ba** nếu phục vụ các consumer khác nhau.

Trong data warehouse/lakehouse dùng **Spark, dbt, orchestration, metadata và DataOps**, lựa chọn đúng là gắn **nhu cầu consumer** với **business contract, source watermark, security, quality gates, SLO, cost và recovery**. Không chỉ hỏi “đưa dữ liệu ra bằng công nghệ nào”, mà phải kiểm chứng **ai được đọc, dữ liệu mới tới mốc nào, đúng bao nhiêu, nhận bằng cách nào và sẽ xử lý ra sao khi xuất hiện bản sửa hoặc sự cố**.
