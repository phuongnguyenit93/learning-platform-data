# Đánh giá Cloud theo vùng, giới hạn, chi phí lưu trữ, truy vấn và truyền dữ liệu

> **Chương:** Triển khai và mở rộng  
> **Phạm vi:** InfluxDB Cloud (TSM, nền tảng v2), InfluxDB Cloud Serverless (engine v3), InfluxDB 3 Cloud, InfluxDB Cloud Dedicated và lựa chọn tự quản lý bằng InfluxDB OSS/Enterprise. Bài học hướng dẫn đánh giá vùng triển khai, data residency, độ trễ, quota, retention, storage, query, data transfer và tổng chi phí theo workload. Các vùng, giá và giới hạn dịch vụ có thể thay đổi; số liệu định lượng dưới đây là ảnh chụp tài liệu chính thức tại ngày 07-12-2026, không phải cam kết giá hoặc SLA.

## 1. Mục tiêu đánh giá

Khi chọn một dịch vụ InfluxDB Cloud, cần trả lời đồng thời năm nhóm câu hỏi:

1. **Ở đâu:** vùng nào gần nguồn ghi và người đọc, có đáp ứng yêu cầu lưu trú dữ liệu, provider và kết nối private không?
2. **Giới hạn nào:** quota ingest/read, giới hạn query, cardinality, số bucket/database, table/column, request size và retention có đủ cho peak load và tăng trưởng không?
3. **Lưu trữ bao nhiêu:** lượng dữ liệu đầu vào, thời gian giữ, compression, compaction, backup và retention tạo ra dung lượng tính phí thế nào?
4. **Truy vấn tốn gì:** số operation, độ rộng kết quả, số panel dashboard, lịch task, concurrency và query window ảnh hưởng chi phí/giới hạn ra sao?
5. **Truyền dữ liệu bao nhiêu:** data out từ InfluxDB, traffic giữa region, NAT/PrivateLink, client egress và luồng replication/backup có phát sinh chi phí hoặc latency nào?

Không chọn Cloud chỉ bằng giá mỗi GB. Một vùng gần nguồn ghi có thể xa dashboard; một query trả nhiều cột/dòng có thể làm data-out lớn; một thiết kế dashboard refresh quá thường xuyên có thể nhân số query operation lên nhiều lần.

## 2. Phân biệt các sản phẩm Cloud trước khi so sánh

Tên InfluxDB Cloud được dùng cho các thế hệ và gói dịch vụ khác nhau. Các region, quota, query language, API và cách tính phí không thể lấy từ một sản phẩm rồi áp dụng cho sản phẩm khác.

### 2.1. Bảng nhận diện sản phẩm

| Sản phẩm | Nền tảng | Đặc điểm triển khai | Cần đánh giá |
|---|---|---|---|
| InfluxDB Cloud (TSM) | Engine TSM, tương thích InfluxDB 2.x | Hosted service đa tenant, organization/bucket, Flux và API v2 | Series cardinality, quota 5 phút, Data In/Out, query count, retention và region legacy |
| InfluxDB Cloud Serverless | Engine InfluxDB 3 | Hosted serverless, SQL và InfluxQL; Flux không được hỗ trợ/khuyến nghị chính thức | Region hiện có, quota Data In/Read, partition/file limit, table/column limit và pricing vectors |
| InfluxDB 3 Cloud | Engine InfluxDB 3 | Fully managed, single-tenant service; instance chạy trong một provider và một region; object storage nằm cùng region | Region, availability zones, PrivateLink, customer-managed key và báo giá theo region/provider |
| InfluxDB Cloud Dedicated | Engine InfluxDB 3 | Cluster hosted dành riêng cho một tenant | Quy mô cluster, ingest/query capacity, HA, region, contract và báo giá |
| InfluxDB OSS / Enterprise tự quản lý | Tùy thế hệ v1/v2/v3 | Tổ chức tự chịu trách nhiệm compute, storage, network, backup, HA và vận hành | Tổng chi phí hạ tầng + nhân lực + support + DR; khả năng mở rộng và rủi ro vận hành |

### 2.2. Cách xác định đúng Cloud engine

Không chỉ nhìn hostname hoặc tên organization. Mở trang Overview/version information trong Admin UI và xác nhận sản phẩm/engine:

- Nếu hiện **InfluxDB Cloud powered by TSM / Storage Engine Version 2**, dùng tài liệu Cloud TSM.
- Nếu hiện **InfluxDB Cloud Serverless** hoặc Cloud backed by InfluxDB 3, dùng bộ tài liệu Serverless.
- Nếu instance có Region, Availability Zones và thông tin của InfluxDB 3 Cloud, dùng bộ tài liệu Cloud v3 tương ứng.
- Nếu Admin UI quản lý cluster riêng, cluster ID và account của một tenant, kiểm tra tài liệu Cloud Dedicated.

Tài liệu InfluxData duy trì các bộ docs riêng cho Cloud TSM, Cloud Serverless, Cloud 3 và Cloud Dedicated. Trước khi ước lượng chi phí, ghi lại tên sản phẩm, engine, plan và URL cluster. Không lấy quota TSM làm quota v3.

### 2.3. Khác biệt về query language

| Sản phẩm | Query chính | Ghi chú migration |
|---|---|---|
| Cloud TSM / InfluxDB 2.x | Flux; một số API/query compatibility theo phiên bản | Flux tasks/dashboards là phụ thuộc cần kiểm kê |
| Cloud Serverless / InfluxDB 3 Cloud | SQL và InfluxQL | Flux không được hỗ trợ chính thức hoặc tối ưu cho InfluxDB 3 |
| Cloud Dedicated | SQL và InfluxQL qua Flight+gRPC; InfluxQL qua HTTP compatibility API | Không hỗ trợ Flux; V2-compatible write API không có nghĩa mọi v2 query/task API đều tương đương |
| OSS v1/v2 | InfluxQL hoặc Flux theo thế hệ/cấu hình | Xác định client, query, task và API đang dùng trước khi chuyển Cloud |

Một workload có thể ghi dữ liệu được bằng API tương thích nhưng query hoặc task không tương thích. PoC phải kiểm tra cả write, query, retention, alert/task, dashboard và export.

## 3. Chọn region: độ trễ, data residency và khả năng sẵn sàng

### 3.1. Tiêu chí chọn vùng

Đánh giá theo thứ tự:

1. **Data residency / sovereignty:** dữ liệu đo, metadata, backup, logs và control-plane information có được phép lưu ở quốc gia/khu vực đó không?
2. **Nguồn ghi:** Telegraf, gateway và ứng dụng gửi dữ liệu từ đâu; có thể gom dữ liệu ở edge hay không?
3. **Người truy vấn:** dashboard, alert evaluator, API consumers và analyst chạy ở region nào?
4. **Độ trễ mạng:** RTT, packet loss, throughput, TLS setup, retry và khả năng giữ connection.
5. **Provider/network:** AWS, Azure hay GCP; VPC/VNet, PrivateLink, NAT, peering và policy của tổ chức.
6. **Availability zone:** instance dùng một hay nhiều AZ; failure domain và failover được cam kết ở lớp nào?
7. **Giá và giới hạn:** giá theo provider/region, quota của plan, support tier và điều kiện hợp đồng.

Đừng chỉ chọn region gần database administrator. Đối với telemetry, đường ghi liên tục từ hàng nghìn agent thường quan trọng hơn một vài query quản trị mỗi ngày; với dashboard real-time, đường query tới người dùng cũng quan trọng.

### 3.2. Region InfluxDB 3 Cloud

Tài liệu InfluxDB 3 Cloud hiện liệt kê các vùng sau. Availability thay đổi theo thời gian; xác minh lại trên trang Supported regions và với đại diện InfluxData trước khi ký hợp đồng.

| Khu vực địa lý | AWS | Azure |
|---|---|---|
| Bắc Mỹ | `us-east-1` Virginia; `us-east-2` Ohio; `us-west-2` Oregon; `ca-central-1` Montreal | `eastus` Virginia; `westus2` Washington; `canadacentral` Toronto |
| Châu Âu | `eu-central-1` Frankfurt; `eu-north-1` Stockholm; `eu-west-1` Ireland; `eu-west-2` London; `eu-west-3` Paris | `germanywestcentral` Frankfurt; `swedencentral` Gävle; `westeurope` Netherlands; `uksouth` London; `francecentral` Paris |
| Châu Á – Thái Bình Dương | `ap-northeast-1` Tokyo; `ap-northeast-2` Seoul; `ap-south-1` Mumbai; `ap-southeast-1` Singapore; `ap-southeast-2` Sydney | Theo danh sách công bố hiện tại, chưa liệt kê vùng APAC |

Mỗi InfluxDB 3 Cloud instance chạy trong một cloud provider và một region. Object storage nằm cùng region với instance; dữ liệu lưu trên S3 của AWS hoặc Azure Blob Storage và thuộc cloud account của InfluxData. PrivateLink và customer-managed encryption keys có thể được cung cấp tùy provider/điều kiện hợp đồng.

### 3.3. Region InfluxDB Cloud Serverless

Tại thời điểm đối chiếu, trang region của Cloud Serverless chỉ liệt kê:

| Provider | Region | Cluster URL prefix |
|---|---|---|
| AWS | US East | `us-east-1-1.aws.cloud2.influxdata.com` (Virginia, Hoa Kỳ) |
| AWS | EU Frankfurt | `eu-central-1-1.aws.cloud2.influxdata.com` (Frankfurt, Đức) |

Tài liệu nói InfluxData đang triển khai engine v3 ở thêm provider/region. Không giả định Cloud Serverless đã có Singapore hoặc region khác chỉ vì sản phẩm InfluxDB 3 Cloud có vùng đó. Nếu ứng dụng ở APAC, cần đo RTT và throughput từ region nguồn tới endpoint Serverless thực tế, rồi so sánh với lựa chọn Cloud 3/Cloud Dedicated hoặc tự quản lý.

### 3.4. Region InfluxDB Cloud TSM

Trang Cloud TSM hiện liệt kê các nhóm endpoint:

| Provider | Region / cluster URL prefix |
|---|---|
| AWS | Oregon (`us-west-2-1`, `us-west-2-2`), Virginia (`us-east-1-1`), Frankfurt (`eu-central-1-1`) |
| GCP | Iowa (`us-central1-1`) |
| Azure | Amsterdam (`westeurope-1`), Virginia (`eastus-1`) |

Các chuỗi như `us-west-2-1` và `us-west-2-2` là cluster endpoint prefix trong region Oregon, không phải hai AWS region khác nhau. Một region có thể có nhiều cluster và mỗi cluster có URL riêng. Phải dùng đúng URL trong organization; không tự ghép hostname hoặc hard-code IP vì địa chỉ đằng sau URL có thể thay đổi.

### 3.5. Region Cloud Dedicated

Cloud Dedicated là cluster hosted dành riêng cho một tenant. Tài liệu migration hiện liệt kê AWS US East (Virginia) và EU Frankfurt; tài liệu security hiện liệt kê AWS là provider hỗ trợ, còn Azure/GCP đang được ghi là coming. Khả năng cung cấp region/provider thay đổi theo hợp đồng và roadmap. Xác nhận region thực tế với InfluxData Sales/Support trước PoC. Không lấy danh sách Cloud 3 Cloud hoặc Serverless áp cho Dedicated.

### 3.6. Region và Availability Zones

Region là vùng địa lý; Availability Zone (AZ) là failure domain bên trong region. Với InfluxDB 3 Cloud:

- Single-zone instance chạy các thành phần trong một AZ; nếu AZ đó lỗi, instance có thể unavailable và không failover sang AZ khác.
- Multi-zone instance phân bố thành phần trên nhiều AZ, tăng khả năng chịu lỗi một AZ.
- SLA của AWS/Azure mô tả hạ tầng provider; không tự động là SLA của InfluxDB Cloud.

Kiểm tra Availability Zones trong Instance Overview. Nếu trường này hiển thị dấu gạch ngang, instance không bị giới hạn vào các AZ cụ thể theo cách hiển thị của UI. Với Dedicated, đọc kiến trúc durability và hợp đồng riêng; không suy diễn HA từ tên “Dedicated”.

### 3.7. Data residency không chỉ là vị trí ingest

Trước khi phê duyệt region, yêu cầu nhà cung cấp xác nhận bằng văn bản:

- Primary data, object storage, catalog/metadata và backup ở đâu?
- Replication giữa AZ có nằm trong cùng region không?
- Support diagnostics, telemetry, audit logs và control-plane metadata có thể được xử lý ở region nào?
- Có cross-region disaster recovery hoặc support access từ quốc gia khác không?
- Data deletion/retention, backup expiry và legal hold được thực thi thế nào?
- DPA, subprocessor list, encryption, customer-managed keys và private connectivity áp dụng cho gói nào?

Region của instance không tự chứng minh toàn bộ metadata, support data hoặc bản sao backup chỉ tồn tại trong biên giới pháp lý đó. Đưa câu hỏi này vào security/legal review.

Tài liệu region của InfluxDB 3 Cloud hiện ghi chú trial signups mới dùng AWS object storage tại Hoa Kỳ. Không dùng một trial mặc định để kết luận data residency của một production instance; xác nhận object-store placement của đúng account/plan trước khi đưa dữ liệu nhạy cảm vào.

### 3.8. Đo latency thực tế

Đo từ ít nhất ba vị trí: ingest source, query consumer và operator/admin network. Dùng endpoint chính thức, không pin IP:

~~~bash
curl -sS -o /dev/null \
  -w "code=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n" \
  https://<instance-host>/ping
~~~

Chạy nhiều lần qua giờ cao điểm và thấp điểm; ghi p50/p95/p99, packet loss, throughput, TLS handshake và query round-trip. `/ping` chỉ kiểm tra reachability/handshake, không đo được write throughput hoặc query latency thực. Tiếp theo chạy workload test có payload và query đại diện.

## 4. Đánh giá quota và giới hạn dịch vụ

Quota có thể được tính theo organization, account, cluster hoặc từng plan. Phân biệt:

- **Service quota:** mức có thể điều chỉnh theo plan/hợp đồng.
- **Global hard limit:** giới hạn hệ thống không tự tăng chỉ bằng cách nâng plan.
- **Storage/schema limit:** giới hạn cấu trúc table/column/bucket.
- **Per-query limit:** thời gian xử lý, số partition/file hoặc dung lượng response.
- **Concurrency/capacity:** số workload đồng thời mà cluster hoặc gói dịch vụ chịu được.

### 4.1. InfluxDB Cloud TSM: quota phổ biến theo plan

Tài liệu Cloud TSM hiện công bố các giá trị sau cho quota theo organization:

| Hạn mức | Free Plan | Usage-Based Plan |
|---|---:|---:|
| Data In | 5 MB / 5 phút | 300 MB / 5 phút |
| Read payload | 300 MB / 5 phút | 3 GB / 5 phút |
| Series cardinality | 10.000 series | 1 triệu series |
| Bucket | 2 bucket (không tính `_monitoring`, `_tasks`) | Không giới hạn theo quota plan |
| Dashboard | 5 | Không giới hạn theo quota plan |
| Task | 5 | Không giới hạn theo quota plan |
| Check | 2 | Không giới hạn theo quota plan |
| Notification rule | 2 | Không giới hạn theo quota plan |
| Retention | 30 ngày | UI cho phép unlimited hoặc tối đa 1 năm; CLI có thể đặt custom retention theo docs/plan |

Đây là quota service của Cloud TSM, không phải Cloud Serverless. Các giá trị có thể được điều chỉnh theo account; kiểm tra Usage/Limit Events trên organization thật.

Global limits được tài liệu Cloud TSM công bố gồm:

- HTTP write batch tối đa 50 MB; sau giải nén tối đa 250 MB.
- Query processing time tối đa 90 giây.
- Tổng query execution time 1.500 giây trong mỗi cửa sổ 30 giây.
- Task processing time tối đa 150 giây; tổng task time 1.500 giây trong mỗi 30 giây.
- Delete request rate tối đa 300 request trong 5 phút.

### 4.2. InfluxDB Cloud Serverless: quota và giới hạn v3

Tài liệu Serverless hiện công bố:

| Hạn mức | Free Plan | Usage-Based Plan |
|---|---:|---:|
| Data In | 5 MB / 5 phút | 300 MB / 5 phút |
| Read payload | 300 MB / 5 phút | 3 GB / 5 phút |
| Partitions mỗi query | 500 | 2.000 |
| Parquet files mỗi query | 1.000 | 10.000 |
| Bucket | 2 (không tính `_monitoring`, `_tasks`) | Không giới hạn theo quota plan |
| Retention | 30 ngày | UI cho phép unlimited hoặc tối đa 1 năm; CLI có thể đặt custom retention theo docs/plan |
| Table mỗi database | 500 | 500 |
| Column mỗi table | 200 | 200 |

Các giới hạn storage-level 500 table/database và 200 column/table áp dụng cho cả Free và Usage-Based; nâng plan không tự xóa giới hạn schema này. Nếu schema cần nhiều table/column hơn, liên hệ InfluxData để đánh giá.

Global limits của Cloud Serverless:

| Loại | Giới hạn công bố |
|---|---:|
| Write batch HTTP | 50 MB mỗi request |
| Write batch sau giải nén | 250 MB |
| Số partition được ghi vào mỗi bucket | 5.000 partition khác nhau / 15 phút |
| Query processing time | 90 giây |
| Tổng query time | 1.500 giây / 30 giây |
| Task processing time | 150 giây |
| Tổng task time | 1.500 giây / 30 giây |

Cloud Serverless phân vùng dữ liệu theo ngày trong tài liệu giới hạn. Query lịch sử dài có thể vượt partition hoặc Parquet-file limit dù mỗi ngày chỉ có ít dữ liệu.

### 4.3. Mã lỗi khi chạm quota

| Mã / dấu hiệu | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| HTTP 413 | Batch write quá lớn | Giảm batch size, kiểm tra kích thước sau giải nén và thử lại có kiểm soát |
| HTTP 429 + `Retry-After` | Vượt write/read rate quota hoặc delete limit | Tôn trọng `Retry-After`, giảm tốc độ, thêm jitter/backoff và kiểm tra Usage/Limit Events |
| gRPC `ResourceExhausted` | Query vượt partition hoặc Parquet file limit | Thu hẹp time range, chia truy vấn theo cửa sổ và giảm số file/partition phải đọc |
| `limited_write` | Data In trong cửa sổ 5 phút vượt plan | Kiểm tra burst/backfill, normalized line protocol bytes và output concurrency |
| `limited_query` | Read payload trong cửa sổ 5 phút vượt plan | Giảm response bytes, số query hoặc tần suất refresh |
| `limited_query_time` | Tổng thời gian xử lý query vượt giới hạn | Tối ưu query, giảm concurrency hoặc chia workload |
| Table/column limit error | Schema vượt 500 tables/database hoặc 200 columns/table trên Serverless | Rà soát measurement/table và field/tag schema trước khi tiếp tục ingest |

Không retry HTTP 429 liên tục theo vòng lặp nóng. Tôn trọng `Retry-After`, dùng exponential backoff có jitter, giới hạn retry và giữ buffer upstream để tránh tạo retry storm.

### 4.4. Cloud Dedicated và InfluxDB 3 Cloud

Không áp bảng Free/Usage-Based Serverless cho Cloud Dedicated hoặc InfluxDB 3 Cloud. Gói Dedicated được cấu hình theo cluster/account; capacity, node topology, concurrency, storage, support và commercial limits phải được xác nhận trong proposal/contract. Với InfluxDB 3 Cloud, region/provider và pricing có thể khác nhau; lấy giới hạn thực tế trong Admin UI/contract hoặc từ InfluxData.

Yêu cầu nhà cung cấp cung cấp:

- Ingest capacity theo điểm/giây, bytes/giây và burst duration.
- Query concurrency, query timeout và memory/resource policy.
- Storage quota, retention, backup và compaction policy.
- API batch size, rate limit và retry semantics.
- Read replica/HA behavior, maintenance window và failover expectations.
- Overage policy, notification thresholds và cách tăng capacity.

## 5. Ước lượng workload trước khi chọn plan

### 5.1. Thu thập input của mô hình

Không dùng tổng số thiết bị đơn lẻ để sizing. Cần tối thiểu:

| Nhóm | Dữ liệu cần đo |
|---|---|
| Ingest | Số nguồn, points/second, bytes/point, batch size, burst, retry/backfill |
| Schema | Số measurement/table, tag keys, field keys, số tag values và series cardinality |
| Retention | Raw retention, aggregate retention, historical import, deletion policy |
| Query | Query operations/second, dashboard panels, refresh interval, time range, concurrency |
| Response | Rows/query, columns/row, bytes/query, data-out theo ngày/tháng |
| Processing | Task/check/notification count, schedule, task runtime, retry |
| Availability | RTO, RPO, multi-AZ, backup/restore, maintenance windows |
| Network | Source region, consumer region, private path, NAT/egress, cross-region flow |
| Growth | Tăng trưởng thiết bị, points/second, schema cardinality và query consumers |

Lấy dữ liệu từ production telemetry hoặc PoC đủ đại diện. Nếu không có số liệu, ghi rõ giả định và khoảng bất định thay vì điền một giá trị “chuẩn”.

### 5.2. Tính Data In

Với:

- `N`: số nguồn ghi.
- `f`: số điểm mỗi giây của mỗi nguồn.
- `b`: số byte line protocol trung bình mỗi điểm sau normalize.
- `T`: số giây hoạt động trong kỳ.

Ước lượng byte ingest:

\[
B_{in}=N \times f \times b \times T
\]

Đổi sang MB/GB theo đơn vị billing của plan. Tính riêng:

- Average rate.
- Peak rate trong từng cửa sổ 5 phút.
- Burst khi reconnect/backfill.
- Phần retry có thể ghi lại.

Cloud quota theo cửa sổ 5 phút có thể bị vượt dù average tháng thấp. Batch size lớn giảm overhead request nhưng phải nằm dưới global request limit; batch quá lớn làm tăng latency, memory và nguy cơ 413.

### 5.3. Ước lượng cardinality và schema

Với TSM, một series được xác định bởi measurement và tập tag values. Cardinality tăng khi tag keys có giá trị biến thiên lớn hoặc kết hợp nhiều tag keys. Ví dụ `device_id`, `request_id`, `session_id` có thể tạo hàng triệu series nếu dùng làm tags.

Để ước lượng:

1. Đếm distinct value từng tag key.
2. Đo số tổ hợp tag thực sự xuất hiện, không chỉ nhân các distinct counts nếu tag có tương quan.
3. Đếm series theo measurement/database.
4. Đo tăng trưởng theo ngày và peak sau khi thêm nguồn.
5. Kiểm tra tag có phải dimension cần filter/group-by thường xuyên không.

Với InfluxDB 3, mô hình columnar xử lý cardinality khác TSM và tài liệu mô tả near-limitless/infinite series cardinality; điều này không có nghĩa schema không giới hạn. Serverless vẫn có giới hạn số table và column; query vẫn chịu giới hạn partition/file và tài nguyên.

### 5.4. Ước lượng storage

Không đồng nhất Data In với dung lượng storage tính phí. Storage chịu ảnh hưởng bởi:

- Retention duration.
- Số field, tag, timestamp và phân bố dữ liệu.
- Compression/encoding và data type.
- Duplicate writes, backfill và data churn.
- Compaction, Parquet file layout và metadata.
- Backup/replication theo kiến trúc sản phẩm.

Với TSM, đo actual storage trên Usage page và bucket retention. Với InfluxDB 3, đo object/Parquet footprint hoặc usage metrics của Cloud. Dùng PoC để xác định hệ số compression thực tế; không giả định mọi workload có cùng tỷ lệ nén.

### 5.5. Ước lượng query operations

Một dashboard nhiều panel thường tạo nhiều query operation. Ví dụ:

\[
Q_{day}=D \times P \times \frac{86,400}{R}
\]

Trong đó:

- `D`: số dashboard đang mở/được refresh đồng thời.
- `P`: số panel có query trên mỗi dashboard.
- `R`: refresh interval tính bằng giây.

Cộng thêm API clients, tasks, alert evaluations, notifications, Data Explorer và ad-hoc analyst queries theo định nghĩa pricing của sản phẩm. Kiểm tra chính xác điều gì được tính là một operation; không giả định một lần refresh UI chỉ tạo một query.

### 5.6. Ước lượng Data Out

\[
B_{out/day}=Q_{day}\times \overline{responseBytes}
\]

Đo response size thực tế từ query representative. Một query trả 20 cột và hàng trăm nghìn dòng có thể tốn nhiều data out hơn hàng trăm query trả vài hàng. Giảm projection, time range, row count và refresh rate có thể giảm cả query/data-out cost.

## 6. Hiểu pricing vectors và tổng chi phí

### 6.1. Bốn pricing vectors của Cloud TSM và Cloud Serverless

Các plan Usage-Based của Cloud TSM và Cloud Serverless dùng bốn nhóm usage chính:

| Pricing vector | Đơn vị đo | Nội dung |
|---|---|---|
| Data In | MB | Dữ liệu line protocol đã normalize được ghi vào dịch vụ |
| Query count | Số operation | Mỗi query operation được tính theo định nghĩa của sản phẩm |
| Storage | GB-hour | Lượng dữ liệu lưu trong thời gian tính phí |
| Data Out | GB | Tổng dữ liệu dịch vụ trả về để đáp ứng query; đây là data transfer từ InfluxDB tới client |

Với Cloud TSM, các operation có thể gồm query, task, alert, notification và Data Explorer; một dashboard nhiều cell có thể phát sinh nhiều query operation. Với Cloud Serverless, mỗi query operation, bao gồm query từ external client, được tính theo pricing vector. Tài liệu cho biết failed operations không được tính vào query count; vẫn cần theo dõi lỗi vì chúng có thể làm client retry và tăng tải.

Annual plan có thể có chiết khấu so với usage-based, nhưng vẫn dùng cùng phương pháp đo pricing vectors. Giá đơn vị thực tế phụ thuộc product, region, provider, plan và hợp đồng.

### 6.2. Cloud 3 và Cloud Dedicated

Tài liệu InfluxDB 3 Cloud ghi giá khác nhau theo region và cloud provider, yêu cầu liên hệ InfluxData để nhận báo giá. Cloud Dedicated là cluster dành riêng một tenant; không áp dụng đơn giá của Serverless hoặc Cloud TSM để tự ước lượng.

Lưu ý tên sản phẩm: tài liệu InfluxDB 3 Cloud mô tả dịch vụ fully managed/single-tenant, trong khi Cloud Dedicated có bộ docs và quy trình quản trị cluster riêng. Khi làm procurement, dùng đúng SKU, Admin UI và proposal đang được chào; không gộp hai tên này thành cùng một bảng giá.

Với Cloud 3/Dedicated, yêu cầu quote tách rõ:

- Phí cluster/service tier và capacity được cấp.
- Ingest throughput, query capacity/concurrency và mức HA.
- Storage, retention, backup và replication.
- Data transfer/egress và private connectivity nếu có.
- Support tier, SLA, overage và chi phí tăng/giảm capacity.
- Phí hoặc điều kiện liên quan tới region/provider.

### 6.3. Công thức ước lượng chi phí

Với dịch vụ tính theo usage vectors, mô hình hóa:

\[
C_{month} =
V_{in}P_{in}+
Q P_q+
H_{storage}P_s+
V_{out}P_{out}+
C_{network}+C_{optional}
\]

Trong đó:

- `V_in`: Data In trong tháng, theo MB hoặc đơn vị billing.
- `Q`: số query operations được tính phí.
- `H_storage`: tổng GB-hour của storage trong tháng.
- `V_out`: tổng GB response data trả về client.
- `P_in`, `P_q`, `P_s`, `P_out`: đơn giá tương ứng trong bảng giá/contract.
- `C_network`: chi phí network do cloud provider hoặc tổ chức tự chịu, nếu áp dụng.
- `C_optional`: support, private connectivity, add-on hoặc phí dịch vụ khác.

Không điền giá giả định thành giá InfluxData. Khi chưa có quote, giữ các biến đơn giá để so sánh hai kịch bản; dùng usage thực tế từ PoC và trang Usage để điền volume.

### 6.4. Phân biệt Data In với Data Out

**Data In** là kích thước dữ liệu được chuẩn hóa theo line protocol trước khi ghi, không nhất thiết bằng kích thước file nén hoặc số byte trên wire. Đừng lấy dung lượng gzip request làm Data In nếu pricing docs định nghĩa trên normalized uncompressed line protocol.

**Data Out** là tổng bytes trong response trả cho client. Nó có thể tăng mạnh khi:

- Dashboard trả nhiều dòng hoặc nhiều field hơn cần thiết.
- Query không có time predicate hoặc chọn range quá rộng.
- Nhiều dashboard/client refresh cùng lúc.
- Một ứng dụng export raw samples thay vì aggregate theo phút/giờ.
- Alert/task trả về dataset lớn hoặc chạy thường xuyên.

### 6.5. Storage GB-hour và retention

Nếu storage tăng tuyến tính, GB-hour tích lũy theo thời gian; không chỉ lấy dung lượng cuối tháng nhân đơn giá nếu plan tính theo GB-hour. Ước lượng bằng tích phân dung lượng theo thời gian hoặc lấy usage graph thực tế.

Retention không luôn giải phóng physical storage ngay tại thời điểm hết hạn:

- Cloud TSM có retention enforcement chạy theo giờ để đánh dấu điểm hết hạn (tombstone); dữ liệu bị loại khỏi query result nhưng có thể còn trên đĩa đến compaction tiếp theo.
- InfluxDB 3 Core áp retention ở query time; điểm hết hạn không còn queryable nhưng có thể vẫn tồn tại trong storage cho đến khi retention service/garbage collection dọn.
- Cloud Serverless lọc điểm hết hạn khỏi query result ngay ở query time. Tài liệu hiện hành nói các Parquet files chỉ chứa dữ liệu hết hạn được giữ ít nhất 100 ngày cho disaster recovery rồi mới bị xóa vĩnh viễn.
- Cloud Dedicated cũng áp retention ở query time và định kỳ xóa Parquet files chỉ chứa dữ liệu hết hạn; kiểm tra policy của cluster/contract.

Vì vậy, giảm retention có thể không làm storage graph giảm tức thì. Trong thời gian dữ liệu đã hết hạn nhưng file chưa được dọn, storage usage vẫn có thể chưa giảm tương ứng. Đối chiếu Usage graph, compaction/GC và chu kỳ billing trước khi kết luận retention không hoạt động.

## 7. Ví dụ sizing có số liệu

Ví dụ này minh họa cách chuyển yêu cầu nghiệp vụ thành Data In, quota-window, query count và Data Out. Số liệu là giả định để học cách tính, không phải benchmark hay giá của InfluxData.

### 7.1. Giả định workload

Một hệ thống telemetry có:

- 20.000 thiết bị.
- Mỗi thiết bị ghi 1 điểm mỗi 10 giây.
- Mỗi điểm trung bình 120 byte line protocol sau normalize.
- 30 ngày retention raw.
- 40 dashboard hoạt động đồng thời.
- Mỗi dashboard có 6 panel query, refresh mỗi 30 giây.
- Mỗi panel trả trung bình 200 KB response.

### 7.2. Tính Data In

Points mỗi giây:

\[
20,000 \times \frac{1}{10}=2,000\ points/s
\]

Bytes mỗi giây:

\[
2,000 \times 120=240,000\ bytes/s
\]

Data In xấp xỉ:

| Khoảng thời gian | Data In chưa tính nén |
|---|---:|
| 5 phút | 72 MB |
| 1 giờ | 864 MB |
| 1 ngày | 20,736 MB ≈ 20,7 GB |
| 30 ngày | 622.080 MB ≈ 622 GB |

Ở tải đều, 72 MB/5 phút vượt quota Free 5 MB/5 phút nhưng thấp hơn quota Usage-Based 300 MB/5 phút của Cloud TSM/Serverless. Tuy nhiên, reconnect hoặc backfill có thể dồn nhiều giờ dữ liệu vào một cửa sổ ngắn; cần kiểm tra peak và không chỉ average.

30 ngày có khoảng 622 GB line protocol input theo giả định. Đây không phải con số storage billable cuối cùng: phải đo compression, metadata, compaction và retention footprint trên đúng engine.

### 7.3. Tính query operations và Data Out

Mỗi lần refresh có:

\[
40\ dashboards \times 6\ panels=240\ query\ operations
\]

Số lần refresh trong ngày:

\[
\frac{86,400}{30}=2,880
\]

Query operations mỗi ngày:

\[
240 \times 2,880=691,200
\]

Data Out mỗi ngày:

\[
691,200 \times 200\ KB \approx 138.2\ GB
\]

Tốc độ Data Out trung bình xấp xỉ 480 MB mỗi 5 phút nếu phân bố đều. Điều này vượt quota read 300 MB/5 phút của Free Plan nhưng thấp hơn quota 3 GB/5 phút của Usage-Based Plan. Refresh đồng bộ có thể tạo peak cao hơn nhiều; đo peak theo cửa sổ quota thực tế.

### 7.4. Kiểm tra query partition

Nếu một query quét ba năm dữ liệu theo partition ngày, có thể cần khoảng 1.095 partitions trước khi xét pruning/filter thực tế. Con số đó vượt giới hạn 500 partitions/query của Free Serverless nhưng thấp hơn 2.000 của Usage-Based; số Parquet files vẫn có thể là yếu tố giới hạn riêng.

### 7.5. Cách giảm chi phí trong ví dụ

- Tăng refresh interval từ 30 giây lên 60 giây nếu SLA dashboard cho phép: giảm gần một nửa query count và Data Out.
- Dùng query aggregate theo 1 phút cho dashboard dài hạn; chỉ dùng raw data cho cửa sổ ngắn.
- Giảm cột/field trả về; không lấy toàn bộ schema khi panel chỉ cần vài giá trị.
- Đồng bộ cache hoặc shared query result ở lớp dashboard/API nếu phù hợp.
- Tách dashboard vận hành real-time khỏi báo cáo lịch sử.
- Giới hạn time range mặc định và yêu cầu người dùng chủ động mở rộng khi cần.

Không giảm sampling hoặc retention một cách tự động nếu điều đó làm mất dữ liệu cần cho điều tra, audit hoặc yêu cầu nghiệp vụ.

## 8. Tối ưu chi phí storage, query và data transfer

### 8.1. Tối ưu storage

1. Chọn retention raw theo mục tiêu điều tra và SLA; tạo downsample/aggregate cho lịch sử dài nếu cần.
2. Không lưu nhiều bản sao raw ở nhiều bucket/database nếu không có mục đích rõ.
3. Giảm schema churn và số field/tag không được sử dụng.
4. Đo compression trên dữ liệu đại diện; giữ riêng số liệu raw input và physical storage.
5. Đánh giá backup, replica và cross-region copy riêng khỏi primary storage.
6. Theo dõi storage growth theo ngày, không chỉ dung lượng hiện tại.

Với InfluxDB 3, Parquet là định dạng persistence của engine; compaction hợp nhất/tối ưu file. Nhiều file nhỏ, partition layout không phù hợp hoặc query range rộng có thể làm tăng số file phải scan và chi phí xử lý.

### 8.2. Tối ưu query count

- Không refresh dashboard nhanh hơn SLA người xem cần.
- Giảm số panel query trùng logic; chia sẻ aggregate hoặc query result khi nền tảng hỗ trợ.
- Kiểm tra mỗi cell/panel tạo bao nhiêu operation.
- Đặt lịch task/check phù hợp với độ mới dữ liệu cần thiết.
- Không chạy task lịch sử quá dày cùng thời điểm peak ingest.
- Theo dõi query count theo dashboard, API client, user và thời gian.

### 8.3. Tối ưu query bytes

- Dùng time predicate rõ ràng để partition pruning hoạt động.
- Chọn đúng cột; tránh `SELECT *` cho dashboard.
- Aggregate/downsample phía server khi chỉ cần trend hoặc percentile.
- Dùng `LIMIT` và pagination cho màn hình drill-down.
- Không trả raw samples nếu UI chỉ hiển thị min/avg/max theo cửa sổ.
- Chạy query benchmark trên time range và cardinality giống production.

### 8.4. Tối ưu Data In và batch write

- Dùng batch write hợp lý để giảm HTTP overhead nhưng giữ dưới request limit.
- Giữ connection/reuse client và retry theo backoff có jitter.
- Không gửi tag keys/fields lặp lại không cần thiết.
- Đánh giá precision timestamp; không truyền nanosecond nếu nguồn chỉ chính xác đến giây.
- Không replay backlog cùng lúc từ toàn bộ edge agents.
- Gắn metric cho bytes written, points written, HTTP status, retry, queue và drop.

### 8.5. Tối ưu data transfer

- Đặt query consumer và dashboard gần region database nếu SLA cho phép.
- Dùng private connectivity/peering khi phù hợp, nhưng tính cả chi phí endpoint, data processing và vận hành.
- Hạn chế export toàn bộ lịch sử qua WAN; aggregate tại database hoặc xử lý theo batch.
- Nén payload khi API/client hỗ trợ và đo cả bytes trên wire lẫn Data Out theo billing definition.
- Dùng regional collectors/edge buffers để gom batch trước khi gửi Cloud.
- Tránh kéo cùng một dataset lặp lại bởi nhiều dashboard/service.

## 9. Đánh giá chi phí truyền dữ liệu và mạng

### 9.1. Các luồng cần lập bản đồ

| Luồng | Ví dụ | Thành phần chi phí/độ trễ |
|---|---|---|
| Source → InfluxDB | Telegraf, sensor gateway, app writes | Internet/VPN/private link, NAT, TLS, retry, Data In quota |
| InfluxDB → Query client | Dashboard, API, notebook, export | Data Out pricing vector, client egress/ingress và response latency |
| Region A → Region B | App, ETL, data warehouse hoặc DR | Cross-region transfer, network egress và RTT |
| Cloud → Object storage | InfluxDB 3 persistence/compaction | Provider-managed path; xem sản phẩm và contract |
| Cloud → Backup/analytics | Export hoặc backup do khách hàng chạy | Data Out, provider egress, storage đích và compute ETL |
| Telegraf → proxy → Cloud | Egress qua NAT/proxy | NAT gateway, proxy capacity, TLS inspection và network hop |

### 9.2. Phân biệt InfluxData Data Out với cloud-provider egress

Data Out trong pricing vector của InfluxDB là bytes được trả về từ query. Cloud provider có thể áp dụng các khoản network khác cho workload của khách hàng, ví dụ:

- NAT gateway processing/hour hoặc data processing.
- Internet egress từ VPC/VNet hoặc compute workload.
- Cross-region transfer giữa app, ETL, backup hoặc warehouse.
- PrivateLink/Private Endpoint hourly/data processing.
- VPN, interconnect, peering hoặc firewall appliance.

Không mặc định Data Out đã bao gồm mọi khoản AWS/Azure network bill. Cũng không cộng một lần cùng một byte nếu provider contract đã bao gồm một thành phần. Xác định bên nào xuất hóa đơn và đo luồng dữ liệu để tránh tính trùng.

### 9.3. Region gần nhất không luôn rẻ nhất

Một region gần nguồn ghi có thể đắt hơn theo provider/plan, trong khi phần lớn query chạy từ region khác. So sánh ít nhất:

- Ingest bytes và write request rate.
- Query bytes trả về theo consumer region.
- Số lượt query và tần suất refresh.
- Cross-region traffic theo chiều đi và về.
- Chi phí private connectivity/NAT.
- Latency p95/p99 và yêu cầu data residency.

Tối ưu tổng chi phí theo luồng dữ liệu, không chỉ theo khoảng cách địa lý.

## 10. So sánh Cloud, Dedicated và tự quản lý

### 10.1. Ma trận lựa chọn theo yêu cầu

| Yêu cầu chính | Hướng đánh giá | Điểm phải xác minh |
|---|---|---|
| Workload nhỏ, biến động, muốn bắt đầu nhanh | Cloud Serverless | Region, quota 5 phút, partition/file limits, query language |
| Cần engine v3 và region APAC được công bố | InfluxDB 3 Cloud | Region cụ thể, AZ, provider, pricing quote và private connectivity |
| Workload lớn, ổn định, cần cluster dành riêng | Cloud Dedicated | Cluster sizing, ingest/query nodes, HA, region, SLA và contract |
| Đang dùng Flux, tasks và dashboards của v2 | Cloud TSM | Khả năng tương thích hiện tại, cardinality, region legacy và kế hoạch migration |
| Cần toàn quyền kiểm soát hạ tầng/data placement | InfluxDB Enterprise hoặc OSS tự quản lý | TCO compute/storage/network, HA, backup, patching, on-call và DR |

Đây là ma trận sàng lọc, không phải quy tắc chọn tự động. Chọn hai hoặc ba phương án phù hợp rồi chạy cùng một workload PoC để so sánh.

### 10.2. Đánh đổi khi dùng Cloud Serverless

Ưu điểm:

- Không cần tự quản lý node, cluster topology, compaction và hạ tầng storage.
- Usage-based phù hợp để thử nghiệm hoặc workload chưa có baseline.
- InfluxDB 3 hỗ trợ SQL và InfluxQL; series cardinality không bị giới hạn theo cách của TSM.

Điểm cần xác minh:

- Region hiện tại hẹp hơn danh sách InfluxDB 3 Cloud; không chọn nếu data residency/latency không đạt.
- Quota theo cửa sổ 5 phút và query partition/file limit có thể ảnh hưởng burst/backfill hoặc query lịch sử dài.
- Schema Serverless vẫn có giới hạn 500 tables/database và 200 columns/table.
- Flux không phải query language được hỗ trợ/khuyến nghị chính thức cho engine v3; phải chuyển query/task phụ thuộc Flux.

### 10.3. Đánh đổi khi dùng InfluxDB 3 Cloud

Mỗi instance chạy trong một provider và một region; object storage cùng region. Danh sách vùng hiện có rộng hơn Serverless, gồm Singapore trên AWS. Instance có thể triển khai trong một hoặc nhiều AZ tùy cấu hình.

Xác minh:

- Giá theo region/provider và plan.
- Single-zone hay multi-zone; behavior khi AZ lỗi.
- PrivateLink và customer-managed keys có sẵn cho region/contract đó không.
- Storage, retention, backup và SLA trong quote.
- API/query compatibility và các giới hạn cụ thể của instance.

### 10.4. Đánh đổi khi dùng Cloud Dedicated

Cloud Dedicated là cluster InfluxDB 3 dành riêng cho một tenant. Dịch vụ có cluster topology và quản lý chuyên biệt; không phải một Serverless organization chỉ tăng quota. InfluxDB 3 Dedicated có cơ chế durability/replication ở storage tier trên nhiều AZ trong region và backup tự động theo tài liệu sản phẩm.

Đổi lại, cần làm rõ:

- Cluster size và node capacity tối thiểu.
- Cách tăng ingest node và query node khi tải tăng.
- HA/failover và maintenance behavior.
- Region được cấp thực tế và quy trình DR cross-region.
- Phí cố định/commitment, storage, transfer, support và overage.

Không coi “Dedicated” đồng nghĩa có cross-region failover. Replication trong nhiều AZ cùng region không thay thế DR sang region khác.

### 10.5. Tự quản lý: so sánh bằng TCO

Với OSS/Enterprise tự quản lý, cộng đủ:

- Compute/VM/Kubernetes nodes, memory, CPU và autoscaling.
- Block storage/object storage, IOPS/throughput, snapshots và backup.
- Network egress, load balancer, NAT, peering và cross-region replication.
- HA, replicas, monitoring, alerting, patching, upgrade và security.
- Nhân lực on-call, capacity planning, incident response và DR drill.
- Support/license nếu dùng Enterprise hoặc support contract.

Không so sánh hóa đơn Cloud với riêng chi phí VM của self-hosted. Tính cả thời gian kỹ sư và rủi ro downtime/data loss.

## 11. Quy trình PoC và đánh giá định lượng

### 11.1. Chốt tiêu chí trước khi tạo instance

Ghi acceptance criteria theo nhóm:

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Region | Đúng provider/region, residency approved, RTT p95 dưới ngưỡng |
| Ingest | Sustained points/s, peak bytes/5 phút, không drop trong test |
| Query | p95/p99 cho dashboard, last-value, aggregate và historical scan |
| Scale | Số client đồng thời, burst, reconnect và backfill |
| Storage | Compression/footprint, retention, compaction và tăng trưởng |
| Cost | Data In, query count, GB-hour storage, Data Out và network egress |
| Reliability | AZ/failover behavior, RTO/RPO, backup/restore và support response |
| Compatibility | Write API, query language, client libraries, tasks, alerts và dashboard |

### 11.2. Dữ liệu PoC phải đại diện

Không chỉ ghi một sample line protocol nhỏ. Chuẩn bị:

- Dữ liệu có cùng số tag keys/field keys và phân bố tag values như production.
- Cardinality gần production, gồm các tag có distinct values cao.
- Timestamp thực tế, out-of-order, duplicate/retry và historical backfill nếu có.
- Batch size, compression và tần suất write như agent fleet.
- Query mix: last-value, time-window aggregate, group-by tag, dashboard panel và historical range.
- Response size thực tế; ghi số rows, columns và bytes.

Ẩn danh dữ liệu nhạy cảm nhưng giữ đặc tính phân bố để kết quả benchmark có ý nghĩa.

### 11.3. Kịch bản kiểm thử

1. **Baseline:** ghi liên tục ở average rate trong ít nhất một chu kỳ đại diện.
2. **Peak:** tăng tới peak points/s và bytes/5 phút đã dự báo.
3. **Reconnect:** ngắt mạng có kiểm soát, phục hồi và đo backlog/retry.
4. **Backfill:** gửi dữ liệu lịch sử theo batch có giới hạn; theo dõi 429/413/partition limits.
5. **Query concurrency:** chạy nhiều dashboard/API client đồng thời với cùng refresh schedule.
6. **Historical scan:** query dài hạn và xác định partition/file limit, query time, Data Out.
7. **Retention:** quan sát query visibility và physical storage sau khi dữ liệu hết hạn.
8. **Network:** đo RTT, throughput, loss, DNS/TLS và egress từ source/query region.
9. **Failure:** nếu gói/contract hỗ trợ, kiểm tra AZ/node failover, RTO/RPO và data continuity.
10. **Cost review:** lấy Usage page, billing export hoặc report từ vendor; so sánh với mô hình dự báo.

Không chạy destructive test trên production. Failure injection chỉ thực hiện trong PoC/staging với phạm vi, thời gian và rollback đã được phê duyệt.

### 11.4. Đọc kết quả

Với mỗi test, lưu:

- Region/provider/product/plan/cluster ID.
- Timestamp UTC, version/engine và cấu hình.
- Input points/s, normalized bytes, batch size và error rate.
- Query operation count, concurrency, p50/p95/p99, rows và response bytes.
- Storage usage theo thời gian và retention settings.
- Network bytes/RTT/egress theo từng chặng.
- Limit Events, HTTP 413/429, gRPC ResourceExhausted và Retry-After.
- Chi phí thực tế hoặc quote tương ứng với workload.

So sánh cùng workload, cùng thời gian test và cùng acceptance criteria. Không so một instance Serverless Free với một cluster Dedicated production rồi kết luận bằng chi phí tuyệt đối nếu capacity và usage khác nhau.

## 12. Checklist phê duyệt Cloud và vận hành chi phí

### 12.1. Trước khi ký hợp đồng

- [ ] Xác định đúng product: Cloud TSM, Cloud Serverless, InfluxDB 3 Cloud hay Cloud Dedicated.
- [ ] Xác nhận engine/version, query language và API compatibility.
- [ ] Region/provider được xác nhận bằng văn bản; đáp ứng data residency.
- [ ] Xác nhận single-zone/multi-zone, replication, backup và DR.
- [ ] Nhận bảng giá theo region/provider và từng usage vector/cluster tier.
- [ ] Xác nhận quota service, global hard limits, overage và cách nâng quota.
- [ ] Xác nhận retention, physical deletion, backup expiry và storage measurement.
- [ ] Xác nhận Data Out, network egress, PrivateLink/NAT và cross-region charges.
- [ ] Xác nhận SLA, support tier, maintenance window và incident escalation.
- [ ] Chạy PoC bằng dữ liệu, query mix và peak load đại diện.

### 12.2. Sau khi đưa vào production

- [ ] Đặt budget/usage alert cho Data In, query count, storage và Data Out.
- [ ] Theo dõi Limit Events, HTTP 413/429, Retry-After và query ResourceExhausted.
- [ ] Theo dõi bytes/5 phút, không chỉ average theo ngày/tháng.
- [ ] Theo dõi storage growth, retention, compaction và backup.
- [ ] Theo dõi query count theo dashboard/panel/client và refresh interval.
- [ ] Theo dõi Data Out theo consumer, region và response size.
- [ ] Theo dõi cross-region transfer, NAT/PrivateLink và provider egress.
- [ ] Đặt cảnh báo trước khi quota hoặc budget đạt ngưỡng.
- [ ] Kiểm tra invoice/Usage định kỳ và đối chiếu với dự báo PoC.
- [ ] Đánh giá lại region/capacity khi nguồn dữ liệu hoặc người dùng tăng.

## 13. Câu hỏi cần gửi InfluxData Sales/Support

Khi cần quote hoặc xác nhận kiến trúc, gửi một bảng yêu cầu có:

1. Product/engine và region/provider mong muốn.
2. Points/s average, peak; normalized line protocol bytes/5 phút và batch size.
3. Cardinality/table/column profile và schema growth.
4. Raw/aggregate retention, dung lượng dự kiến và historical backfill.
5. Query count/second, concurrency, query time range, response bytes/query.
6. Data Out theo ngày/tháng và vùng của consumers.
7. Yêu cầu multi-AZ, RTO/RPO, backup, restore và DR cross-region.
8. PrivateLink, customer-managed keys, encryption, DPA và residency.
9. Quota, hard limits, overage, burst policy và SLA.
10. Bảng giá tách storage, ingest, query, data out, cluster capacity, support và network.

Yêu cầu vendor nêu rõ giới hạn nào có thể tăng, giới hạn nào là global hard limit, và quy trình xử lý khi vượt quota. Lưu quote cùng assumptions; khi workload thay đổi, cập nhật mô hình trước khi tăng capacity.

## 14. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Cloud supported regions](https://docs.influxdata.com/influxdb3/cloud/reference/regions/).
2. [InfluxDB 3 Cloud supported providers, object storage and pricing](https://docs.influxdata.com/influxdb3/cloud/reference/cloud-providers/).
3. [InfluxDB 3 Cloud availability zones](https://docs.influxdata.com/influxdb3/cloud/admin/availability-zones/).
4. [InfluxDB Cloud Serverless regions](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/regions/).
5. [InfluxDB Cloud TSM regions](https://docs.influxdata.com/influxdb/cloud/reference/regions/).
6. [InfluxDB Cloud TSM pricing plans](https://docs.influxdata.com/influxdb/cloud/account-management/pricing-plans/).
7. [InfluxDB Cloud TSM limits and adjustable quotas](https://docs.influxdata.com/influxdb/cloud/account-management/limits/).
8. [InfluxDB Cloud TSM data usage](https://docs.influxdata.com/influxdb/cloud/account-management/data-usage/).
9. [InfluxDB Cloud Serverless pricing plans](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/pricing-plans/).
10. [InfluxDB Cloud Serverless limits and adjustable quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
11. [InfluxDB Cloud Serverless data usage](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/data-usage/).
12. [InfluxDB Cloud Serverless query data](https://docs.influxdata.com/influxdb3/cloud-serverless/get-started/query/).
13. [InfluxDB Cloud Serverless retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/).
14. [InfluxDB 3 Core retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
15. [InfluxDB Cloud Dedicated overview](https://docs.influxdata.com/influxdb3/cloud-dedicated/).
16. [InfluxDB Cloud Dedicated internals and durability](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/).
17. [InfluxDB Cloud Dedicated security and cloud infrastructure](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/).
18. [InfluxDB Cloud Dedicated migration and region availability](https://docs.influxdata.com/influxdb3/cloud-dedicated/guides/migrate-data/).
19. [InfluxDB 3 Enterprise object storage requirements](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/).
20. [InfluxDB 3 Enterprise clustering and scaling](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/).
21. [InfluxDB 3 Enterprise configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
22. [InfluxDB Cloud TSM data retention](https://docs.influxdata.com/influxdb/cloud/reference/internals/data-retention/).
23. [InfluxDB Cloud Dedicated security and supported providers](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/).

**Nguyên tắc kết thúc:** Chỉ phê duyệt một phương án Cloud khi đã xác nhận đúng engine, region, quota và pricing model; đo được Data In, storage GB-hour, query operations, Data Out và network transfer bằng workload đại diện; đồng thời có phương án retention, HA, backup và DR phù hợp. Danh sách region, giá và giới hạn luôn phải được xác minh lại từ tài liệu/quote hiện hành trước khi ký hoặc mở rộng production.
