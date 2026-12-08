# Kết nối SQL hoặc dịch vụ đám mây khi cần dữ liệu bổ sung

## Mục tiêu bài học

Dashboard Grafana thường bắt đầu từ metrics, logs và traces: Prometheus cho biết **tỷ lệ lỗi tăng bao nhiêu**, Loki cung cấp **sự kiện lỗi**, còn Tempo cho thấy **request bị chậm ở bước nào**. Nhưng điều tra thực tế đôi khi cần trả lời thêm: “Có bao nhiêu đơn hàng thanh toán thất bại?”, “Dịch vụ cloud có tăng tải hay không?” hoặc “Cơ sở dữ liệu được quản lý có đang bị giới hạn kết nối/I/O?”.

Những câu hỏi ấy có thể cần **nguồn SQL hoặc API giám sát dịch vụ đám mây**. Grafana có các data source tích hợp và plugin phù hợp để đưa dữ liệu nghiệp vụ lẫn tín hiệu từ cloud vào cùng quy trình điều tra.

Sau bài thuộc chương **Nguồn dữ liệu**, người học có thể:

1. Quyết định **khi nào** nên bổ sung SQL, CloudWatch, Azure Monitor, Google Cloud Monitoring hoặc data source phù hợp.
2. Giải thích đường đi truy vấn giữa Grafana và backend, các điều kiện kết nối mạng, xác thực và phân quyền.
3. Cấu hình SQL theo nguyên tắc **chỉ đọc, giới hạn tải và bảo mật**, rồi thử truy vấn time series/table.
4. Hiểu quy trình thêm data source cloud, lựa chọn đúng account/project/subscription, region, namespace/resource và quyền truy cập.
5. Thiết kế panels, variables và links để **đối chiếu telemetry với dữ liệu nghiệp vụ** mà không lẫn lộn timestamp, phạm vi hay bản chất số đo.

Bài tập trung vào Grafana như **lớp kết nối, truy vấn và trực quan hóa**; Grafana không thay thế database SQL, Prometheus, Loki, Tempo hoặc kho telemetry của cloud provider.

---

## 1. Khi nào nên có thêm nguồn dữ liệu?

Giả sử `checkout-api` có lỗi sau triển khai. Prometheus cho thấy HTTP 5xx tăng; Loki có log `payment timeout`; Tempo chỉ ra bước gọi cổng thanh toán chậm. Đội vận hành vẫn chưa trả lời được:

- **Tác động nghiệp vụ:** Trong khoảng đó có bao nhiêu đơn hàng mang trạng thái `failed` trong cơ sở dữ liệu?
- **Tín hiệu của dịch vụ managed:** Cloud database có đang chạm giới hạn kết nối, CPU hoặc I/O không?

PostgreSQL có thể cung cấp số đơn hàng thất bại từ bảng nghiệp vụ; CloudWatch/Azure Monitor/Google Cloud Monitoring có thể cung cấp metrics hạ tầng mà provider đã thu thập.

| Câu hỏi | Nguồn thường phù hợp | Loại hiểu biết |
| --- | --- | --- |
| Request rate, error ratio, latency, CPU ứng dụng | Prometheus/Mimir hoặc metrics tương thích | Xu hướng và triệu chứng kỹ thuật |
| Exception, thông điệp lỗi, correlation ID | Loki hoặc backend logs | Diễn biến sự kiện |
| Request đi qua dịch vụ nào, span nào chậm? | Tempo hoặc backend tracing | Đường đi và thời gian của request |
| Bao nhiêu bản ghi đơn hàng bị thất bại? | PostgreSQL, MySQL, SQL Server, reporting DB | Trạng thái nghiệp vụ |
| AWS RDS/Lambda/Load Balancer có bất thường? | CloudWatch | Metrics/logs dịch vụ AWS |
| Azure App Service/SQL/VM có bất thường? | Azure Monitor/Log Analytics | Metrics/logs được Azure tiếp nhận |
| GCP Cloud SQL/GKE/Compute Engine có bất thường? | Google Cloud Monitoring | Metrics theo project/resource |

**Chọn nguồn theo câu hỏi.** Một SQL query trực tiếp vào bảng giao dịch phù hợp với báo cáo nghiệp vụ, nhưng có thể gây tải cao nếu refresh quá dày. Với metrics kỹ thuật tần suất cao, Prometheus thường là nơi thích hợp hơn. Cloud monitoring sẵn có metrics managed services nhưng không tự sinh application traces nếu ứng dụng chưa instrument.

### Các câu hỏi lựa chọn

1. **Dữ liệu gốc nằm ở đâu?** Một bảng giao dịch không tự có trong CloudWatch, và metric CPU cloud không nhất thiết có trong Prometheus.
2. **Cập nhật nhanh tới mức nào?** Bảng reporting có thể replicate/batch trễ; cloud metrics có publication delay.
3. **Ai được đọc?** Identity của Grafana phải có quyền từ phía hệ nguồn.
4. **Tải và chi phí?** Mỗi lần refresh và mỗi người xem đều có thể làm tăng truy vấn.
5. **Có cần query trực tiếp?** Có thể dùng read replica, view, bảng tổng hợp hoặc warehouse thay cho transaction database.

---

## 2. Kiến trúc: Grafana kết nối đến nguồn

```mermaid
flowchart LR
    U["Người xem<br/>Dashboard / Explore"] --> G["Grafana<br/>data source + query"]
    G -->|SQL chỉ đọc| DB[("PostgreSQL / MySQL / SQL Server<br/>dữ liệu nghiệp vụ")]
    G -->|Cloud API + identity| CL["CloudWatch / Azure Monitor<br/>Google Cloud Monitoring"]
    G -->|PromQL| P[("Prometheus / Mimir")]
    G -->|LogQL| L[("Loki")]
    G -->|TraceQL| T[("Tempo")]
    A["Ứng dụng / hạ tầng"] --> P
    A --> L
    A --> T
    C["Dịch vụ managed cloud"] --> CL
```

**Data source** lưu cấu hình kết nối và xác thực để Grafana gửi truy vấn đến SQL engine hoặc cloud monitoring API qua plugin tương ứng. Grafana nhận kết quả, chuyển thành **data frames** rồi vẽ panel. Trong nhiều triển khai phổ biến, truy vấn tới nguồn được gửi từ Grafana server/backend qua cơ chế plugin/proxy; đường mạng thực tế tùy plugin và cấu hình.

Hai tầng phân quyền cần tách biệt:

- **Quyền trong Grafana:** Người dùng/team được phép sử dụng data source hoặc xem dashboard theo tính năng và edition.
- **Quyền tại nguồn:** Database user/IAM role/service principal/service account được phép đọc gì ở SQL/cloud backend.

**Lưu dashboard không tạo bản sao dữ liệu nguồn.** SQL query vẫn thực thi tại database; CloudWatch, Azure Monitor và Google Cloud Monitoring vẫn chịu trách nhiệm lưu/truy vấn dữ liệu của chúng.

## 3. Chọn SQL hay cloud monitoring?

| Điều kiện | SQL (database/warehouse) | Cloud monitoring API |
| --- | --- | --- |
| Dữ liệu bảng `orders`, `payments` | Phù hợp với `SELECT`/`GROUP BY` | Không thay thế dữ liệu bảng nghiệp vụ |
| Tổng giao dịch thất bại, phân nhóm region/channel | Phù hợp nếu truy vấn tối ưu | Có thể dùng metric nghiệp vụ nếu đã xuất sẵn |
| CPU, IOPS, kết nối database managed | Có thể có view DB chuyên dụng | Thường thuận tiện hơn qua resource metrics |
| Lambda, managed queue, load balancer | Không phải nguồn trực tiếp thông dụng | Phù hợp nếu provider cung cấp metric |
| Dữ liệu lịch sử nghiệp vụ lâu dài | Reporting DB/warehouse theo chính sách lưu | Phụ thuộc metric retention và granularity |
| Refresh nhanh, nhiều panels | Cần tránh làm nặng DB giao dịch | Cần chú ý rate limits/quota/cost |
| Ngôn ngữ truy vấn | SQL theo DBMS | Builder/API/KQL hoặc cú pháp theo plugin |

Một nguồn dữ liệu xuất hiện trong tài liệu Grafana **không bảo đảm** plugin đã có trong hệ thống hoặc tương thích phiên bản, edition, cấu hình authentication, licensing và mạng hiện tại.

---

## 4. Kết nối cơ sở dữ liệu SQL

Grafana có hỗ trợ data source SQL phổ biến như **PostgreSQL, MySQL và Microsoft SQL Server**. Các sản phẩm warehouse hoặc SQL khác có thể yêu cầu plugin riêng. Các ví dụ truy vấn dưới đây sử dụng **PostgreSQL**; macro và cú pháp SQL khác nhau giữa DBMS.

### 4.1. Chuẩn bị trước khi cấu hình

| Mục | Ví dụ | Kiểm tra |
| --- | --- | --- |
| Host/port | `pg-reporting.internal:5432` | Truy cập được **từ máy/container Grafana**, không chỉ laptop |
| Database | `commerce_reporting` | Đúng môi trường, tên database và schema |
| Account | `grafana_reader` | Chỉ `SELECT` trên bảng/view cần thiết |
| Transport | TLS theo chính sách | CA, hostname, certificate hợp lệ |
| Network | Egress Grafana tới 5432 | DNS, security groups, network policies |
| Performance | Index trên time/filter, giới hạn rows | Không gây tải quá mức lên transaction DB |
| Data semantics | `created_at` là timestamp | Timezone, freshness, đúng mốc nghiệp vụ |

**Quy tắc an toàn:** Tạo account riêng cho Grafana, chỉ đọc. Không dùng superuser (`postgres`, `root`, v.v.), không cấp `INSERT`/`UPDATE`/`DELETE`/DDL nếu không cần. Nên ưu tiên reporting database hoặc read replica cho query nặng.

### 4.2. Thêm data source

Ở giao diện Grafana, thường đi theo **Connections → Data sources → Add new data source**; tên menu có thể thay đổi theo phiên bản/quyền.

1. Chọn **PostgreSQL** hoặc SQL data source phù hợp.
2. Điền host/port, database, username, cơ chế authentication và secret.
3. Chọn TLS; kiểm tra verify certificate/hostname theo chính sách.
4. Thiết lập connection pool/timeout nếu plugin hỗ trợ và có nhu cầu.
5. Dùng **Save & test** hoặc thao tác kiểm tra kết nối tương đương.
6. Mở **Explore**, chọn data source SQL và thử một query nhỏ với khoảng thời gian biết chắc có dữ liệu.

**Save & test đạt không đồng nghĩa mọi query đều chạy đúng.** Còn phải kiểm tra schema, quyền `SELECT`, kiểu timestamp, cấu hình variable và chi phí thực thi.

### 4.3. Dataset ví dụ

Giả sử bảng `orders` trong PostgreSQL reporting database có cấu trúc:

| Cột | Kiểu ví dụ | Ý nghĩa |
| --- | --- | --- |
| `id` | `bigint` | Mã nội bộ đơn hàng |
| `created_at` | `timestamptz` | Thời điểm tạo đơn |
| `status` | `text` | `paid`, `failed`, `pending` |
| `region` | `text` | Khu vực nghiệp vụ |
| `total_amount` | `numeric` | Giá trị giao dịch |

Đây là **schema minh họa**, không phải schema Grafana tự tạo; áp dụng truy vấn cần chỉnh lại theo database thực tế.

### 4.4. Time series: đếm đơn hàng theo 5 phút

Trong PostgreSQL query editor, chọn chế độ viết SQL và **Format: Time series**:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_orders,
  COUNT(*) AS total_orders
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

- `$__timeFilter(created_at)` mở rộng điều kiện thời gian theo time picker của dashboard.
- `$__timeGroupAlias(created_at, '5m')` tạo bucket 5 phút và alias thời gian.
- `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` là số dòng failed, `COUNT(*)` là tổng dòng trong bucket.
- `GROUP BY 1` nhóm theo cột đầu tiên, `ORDER BY 1` sắp tăng theo thời gian.

Grafana có thể vẽ hai series `failed_orders` và `total_orders`. Nếu cần ratio, có thể dùng `100.0 * SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)` hoặc transformation phù hợp với từng bucket.

**Phân biệt định nghĩa:** Kết quả là số đơn hàng được tạo trong từng 5 phút **và hiện có** trạng thái failed. Nếu muốn biết “lỗi thanh toán **xảy ra khi nào**”, nên có cột `failed_at` hoặc bảng sự kiện riêng. `created_at` không thay thế được timestamp của sự kiện thất bại. Đây là khác biệt ngữ nghĩa quan trọng khi so sánh với HTTP 5xx.

Các macro trên minh họa cho **PostgreSQL data source**. Không giả định cú pháp và cách mở rộng macro giống hệt trong MySQL, SQL Server hoặc plugin khác.

### 4.5. Table: xem bản ghi trong time range

Chọn **Format: Table**:

```sql
SELECT
  id,
  created_at,
  region,
  status,
  total_amount
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
ORDER BY created_at DESC
LIMIT 100;
```

`LIMIT 100` phù hợp để xem chi tiết mẫu, **không phù hợp làm mẫu số** khi tính tổng lượng lỗi. Hạn chế hiện các cột PII hoặc thông tin thanh toán nhạy cảm nếu không có nhu cầu/quyền truy cập hợp lệ.

### 4.6. Dashboard variable cho SQL

Ví dụ variable `region` truy vấn giá trị từ cùng PostgreSQL data source:

```sql
SELECT DISTINCT region
FROM orders
WHERE region IS NOT NULL
ORDER BY region;
```

Nếu variable bật **Multi-value**, có thể dùng định dạng interpolation dành cho SQL:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS failed_orders
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
  AND region IN (${region:sqlstring})
GROUP BY 1
ORDER BY 1;
```

Trong ví dụ, `${region:sqlstring}` là cú pháp **Grafana variable interpolation** với format `sqlstring`, dùng để đưa các giá trị region vào danh sách SQL có quote/escape phù hợp. **Variable không phải lớp phân quyền**; source account vẫn phải chỉ đọc và queries cần được kiểm soát. Tùy chọn **Include All** cần kiểm tra: một All tùy chỉnh là `*` không tự động trở thành mệnh đề `IN (...)` hợp lệ.

### 4.7. Không làm database nghẽn vì dashboard

Một dashboard 10 panels, refresh 5 giây, được nhiều người xem có thể tạo lượng query đáng kể:

- Thêm filter `WHERE` theo time range và labels có selectivity.
- Tạo index phù hợp trên hệ reporting, đọc execution plan khi có thể.
- Dùng read replica, aggregate view/materialized view, warehouse hoặc precomputed metrics cho bảng lớn.
- Đặt refresh phù hợp độ mới dữ liệu: bảng cập nhật mỗi giờ không cần truy vấn mỗi 5 giây.
- Giới hạn rows và time range, tránh `SELECT *` vào bảng lớn.
- Kiểm tra query timeout, giới hạn connections và số người dùng đồng thời.
- Nếu dùng query caching, ghi rõ độ trễ dữ liệu chấp nhận được.

**Đừng chạy query gây tải cao trên production để thử dashboard.** Một dashboard incident nên đủ nhẹ để mở được ngay cả khi hệ thống đang căng thẳng.

---

## 5. Thêm data source dịch vụ đám mây

Các cloud provider thường có dịch vụ monitoring chứa metrics/logs của managed resources mà bạn chưa xuất sang Prometheus hoặc Loki. Grafana có thể kết nối bằng plugin và identity phù hợp.

### 5.1. Amazon CloudWatch

**Khi dùng:** Cần metrics của AWS RDS, Application Load Balancer, Lambda, queue hoặc service khác. CloudWatch data source còn hỗ trợ một số kiểu truy vấn CloudWatch Logs, trong đó có Logs Insights theo khả năng plugin.

**Các bước:**

1. Xác định **AWS account, region, service, resource** cần điều tra.
2. Ưu tiên **IAM role/credential tạm thời** gắn với môi trường chạy Grafana khi hỗ trợ; tránh long-lived access keys nếu có lựa chọn thích hợp.
3. Cấp **quyền đọc tối thiểu**, lưu ý quyền CloudWatch metrics khác quyền CloudWatch Logs.
4. Thêm **CloudWatch** data source, thiết lập authentication, default region và cross-account role khi có yêu cầu.
5. Mở Explore/panel, chọn **Namespace → Metric → Dimensions → Statistic → Period**, đối chiếu với resource thực.
6. Nếu query Logs Insights, kiểm tra log group, region, time range, quyền và chi phí truy vấn.

Ví dụ: vẽ `CPUUtilization` và `DatabaseConnections` cho một RDS instance. Chọn đúng `DBInstanceIdentifier`, region và period; không phải tất cả resources đều có cùng metrics.

**Dễ mắc lỗi:** nhầm `Sum` với `Average`, chọn sai dimensions, metric đã hết retention, thiếu quyền IAM, API throttling hoặc query logs quá rộng gây chi phí.

### 5.2. Azure Monitor / Log Analytics

**Khi dùng:** Cần Azure Monitor Metrics của VM, App Service, Azure SQL, v.v. hoặc logs trong Log Analytics workspace.

1. Xác định **tenant, subscription, resource và workspace**.
2. Dùng service principal/managed identity hoặc phương thức Grafana/plugin hỗ trợ.
3. Gán quyền đọc phù hợp đúng scope; quyền resource và quyền workspace có thể khác nhau.
4. Thêm **Azure Monitor** data source, cấu hình authentication và subscription.
5. Thử Metrics query hoặc Azure Monitor Logs query bằng **Kusto Query Language (KQL)** khi phù hợp.

KQL làm việc với schema của workspace, thường có timestamp như `TimeGenerated`; tên bảng/cột thay đổi theo nguồn log. Chỉ thấy metric tài nguyên **không chứng minh logs đã được gửi**: cần bật diagnostic settings/ingestion tới workspace khi hệ thống yêu cầu.

### 5.3. Google Cloud Monitoring

**Khi dùng:** Cần metrics của Google Compute Engine, GKE, Cloud SQL hoặc dịch vụ Google Cloud có xuất metric.

1. Xác định **project**, metric type, monitored resource type và labels.
2. Chọn phương thức identity phù hợp: service account/workload identity hoặc cơ chế tương thích với plugin/triển khai.
3. Cấp quyền đọc monitoring ở đúng project/scope.
4. Thêm **Google Cloud Monitoring** data source, cấu hình project/auth và thử query.
5. Chọn metric, alignment period, per-series alignment và aggregation chính xác.

Không nên so sánh hai đường `cpu` chỉ vì tên gần giống; cần xem **unit, statistic, resource labels, alignment và điều kiện tổng hợp**. Việc đọc Cloud Logging, BigQuery hoặc dịch vụ Google khác phụ thuộc plugin/nguồn cụ thể, không thể mặc định mọi dữ liệu GCP được một plugin truy vấn.

### 5.4. SQL warehouses và plugins khác

BigQuery, Snowflake, Athena, Azure Data Explorer hoặc SaaS khác có thể tích hợp qua plugin phù hợp. Nhưng mỗi plugin có **yêu cầu cài đặt, edition/licensing, authentication, region và network** riêng. Chỉ chuẩn hóa dashboard sau khi xác nhận plugin đã sẵn sàng và có thể được provision, version-control, vận hành trong môi trường của tổ chức.

---

## 6. Thiết kế dashboard từ nhiều data sources

Ví dụ một màn hình điều tra `checkout-api`:

| Panel | Data source | Câu hỏi |
| --- | --- | --- |
| HTTP 5xx rate (%) | Prometheus | Mức ảnh hưởng kỹ thuật và mốc bắt đầu |
| Failed orders / 5 phút | PostgreSQL reporting | Tác động nghiệp vụ lên đơn hàng |
| RDS DatabaseConnections | CloudWatch | Kết nối DB có biến động cùng thời gian? |
| Payment timeout logs | Loki | Lỗi cụ thể ghi nhận điều gì? |
| Link tới request trace | Tempo | Bước chờ kết nối hay chạy SQL gây chậm? |

Một bố cục hợp lý đi từ **triệu chứng → tác động → giả thuyết hạ tầng → log/trace xác minh cơ chế**. Các panels có thể dùng chung time range và variables, nhưng cần tránh tạo kết luận sai vì khác nghĩa số đo.

### 6.1. Giữ đúng thời gian và phạm vi

Prometheus có thể sử dụng `rate(...[5m])` theo thời gian scrape; SQL dùng `created_at` theo thời điểm ghi bảng; CloudWatch metric có **period và publication delay**. Khi ba đồ thị cùng tăng lúc 10:05, vẫn phải kiểm tra:

- Mốc thời gian có giống nhau không: event time, ingestion time, `created_at`, `failed_at`?
- Timestamps có cùng timezone/UTC và cùng độ phân giải không?
- SQL region là vùng nghiệp vụ hay AWS region?
- Chúng đại diện cùng subset requests/khách hàng/instances không?
- Có replication lag, batch processing hoặc missing data không?

**Tương quan theo thời gian không tự chứng minh nguyên nhân.** Nếu HTTP 500 tăng cùng DatabaseConnections, có thể DB nghẽn làm lỗi, hoặc retry làm tăng kết nối, hoặc traffic là biến chung.

### 6.2. Mẫu số phải có ý nghĩa

Số đơn hàng failed không bằng số HTTP 500: một đơn có nhiều API requests/retries; một HTTP error có thể không tạo đơn; một đơn bị failed có thể do nguyên nhân nghiệp vụ. Khi tính tỷ lệ, ghi rõ **tử số, mẫu số, thời điểm, trạng thái**.

Nên đặt tên panel cụ thể, ví dụ **“Orders currently failed, grouped by created_at”** thay vì `Failed orders per 5m` nếu truy vấn không thực sự nhóm theo thời điểm thất bại.

### 6.3. Variables và transformations

Grafana variables như `environment`, `service`, `region` giúp giữ bối cảnh. **Cú pháp interpolate theo data source**, ví dụ SQL `${region:sqlstring}` không đồng nghĩa cách filter một CloudWatch dimension hoặc KQL. Nếu danh mục region của SQL và cloud khác nhau, hãy xây bảng mapping.

Transformations có thể join/rename/reduce các data frames, nhưng timestamp khác nhịp và missing values có thể làm lệch kết quả. Với dữ liệu lớn hoặc phép join phức tạp, ưu tiên xử lý gần nguồn (SQL view, warehouse, pipeline) thay vì bắt Grafana làm toàn bộ ETL.

### 6.4. Liên kết signals

Từ biểu đồ lỗi, mở Explore Loki theo service/time range; từ log có `trace_id` hoặc exemplar có thông tin trace, liên kết sang Tempo. Bảng SQL có thể bổ sung tác động nghiệp vụ qua các khóa nghiệp vụ hoặc URL drill-down đã phân quyền. **Grafana không tạo correlation ID nếu ứng dụng chưa ghi**, và không bảo đảm một SQL row tương ứng chính xác với một trace khi không có khóa liên kết.

---

## 7. Bảo mật và provisioning

### 7.1. Phân quyền theo nguyên tắc tối thiểu

**SQL:** Tài khoản riêng, chỉ `SELECT` trên reporting schema/views. Cân nhắc row-level security/masking khi dữ liệu nghiệp vụ có phân vùng quyền. Không để người dùng Grafana có thể chạy ghi dữ liệu qua credential của SQL data source.

**Cloud:** Dùng IAM role/managed identity/service account phù hợp, quyền thấp nhất ở scope đúng. Cần xem tách quyền metrics và logs. Không trao role admin chỉ để panel hiển thị dữ liệu.

**Grafana:** Phân quyền team/folder/dashboard/data source theo khả năng của edition. **Ẩn một panel không thay thế quyền ở hệ nguồn**: nếu identity data source đọc được dữ liệu nhạy cảm, người có quyền query data source có thể truy cập dữ liệu ngoài panel.

**Secrets và TLS:** Dùng secret store hoặc injection an toàn, không commit mật khẩu/API keys thật; bật TLS, kiểm tra certificate/hostname; giám sát rotation và hết hạn quyền. Tránh đưa dữ liệu nhạy cảm vào dashboard URLs, query text, labels hoặc screenshots.

### 7.2. Provisioning data source PostgreSQL

Có thể quản lý data source bằng cấu hình YAML và IaC, giúp nhiều môi trường thống nhất kết nối. Ví dụ minh họa:

```yaml
apiVersion: 1

datasources:
  - name: Orders Reporting
    uid: orders-reporting-pg
    type: postgres
    access: proxy
    url: pg-reporting.internal:5432
    user: grafana_reader
    jsonData:
      database: commerce_reporting
      sslmode: require
    secureJsonData:
      password: $GRAFANA_ORDERS_DB_PASSWORD
```

`GRAFANA_ORDERS_DB_PASSWORD` là **biến môi trường được inject an toàn** cho Grafana, không phải mật khẩu thật trong repository. Cần kiểm tra cú pháp provisioning/secret interpolation theo phiên bản. `secureJsonData` chỉ chỉ ra trường nhạy cảm được Grafana xử lý thích hợp; nếu điền mật khẩu thật trong file YAML, **file vẫn có secret dạng rõ** và phải được bảo vệ.

`uid` ổn định giúp dashboards tham chiếu đúng nguồn qua các lần triển khai. Provisioning có thể ghi đè cấu hình chỉnh tay khi áp dụng lại, nên quản lý source of truth rõ ràng. YAML provisioning **không cấp quyền SQL** và **không mở firewall**; hai phần đó vẫn phải được chuẩn bị ở backend.

### 7.3. Giữ dashboard ổn định khi có tải

| Vấn đề | Biểu hiện | Cách giảm |
| --- | --- | --- |
| SQL full scan | DB CPU tăng, panel timeout | Index, filter time range, read replica, aggregate |
| API quota cloud | Throttling, panel lúc có lúc không | Giảm refresh, giới hạn dimensions/queries, xem quota |
| Cloud logs quá rộng | Query chậm/chi phí cao | Chọn log group/workspace và time range hẹp |
| Token/secret hết hạn | Auth failed sau một thời gian | Workload identity/rotation tự động khi hỗ trợ |
| Dữ liệu mới tới trễ | Cloud/SQL chậm hơn Prometheus | Ghi rõ freshness và eventual consistency |
| Quyền thiếu | Metrics hiện nhưng logs trống | Kiểm tra quyền theo tính năng và scope |

---

## 8. Sự cố thường gặp khi kết nối

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| SQL `connection refused` hoặc timeout | Host, port, DNS, firewall **từ máy Grafana**, không chỉ máy cá nhân |
| SQL authentication failed | Username, secret, account, quyền truy cập database, rotation |
| Save & test OK nhưng query lỗi | `SELECT` đúng schema, tên bảng/cột, SQL dialect, query macro |
| SQL Time series trống | Time range, timezone, kiểu timestamp, cột `time`, generated SQL |
| SQL truy vấn chậm | Index/plan, filter, row count, connection limit, refresh |
| Cloud data source 403/401 | IAM/service principal, account/project/subscription/workspace scope |
| Cloud metric không có | Sai region, resource, namespace, dimensions, period, retention hoặc chưa phát metric |
| Cloud logs không có | Log group/workspace, quyền logs, ingestion/diagnostic settings |
| Panels khác nguồn lệch mốc | Event time vs ingestion time, sampling, batch delay, timezone, alignment |

Khi cần, dùng **Query Inspector** hoặc phần diagnostics tương ứng của Grafana để xem câu truy vấn và lỗi trả về; bảo vệ các giá trị có thể chứa dữ liệu nhạy cảm.

**Trình tự điều tra:** (1) chọn đúng data source, (2) kiểm tra kết nối/auth, (3) chạy query tối giản, (4) kiểm tra time range và metadata nguồn, (5) xem quyền, network, quotas và hiệu năng.

---

## 9. Bài thực hành: nối dữ liệu nghiệp vụ với sự cố

**Bối cảnh:** Tại 10:00–10:30, dashboard Prometheus cho thấy HTTP 5xx của `checkout-api` tăng. Hệ thống lưu đơn hàng trong PostgreSQL; database managed nằm trên AWS (hoặc cloud tương đương).

**Phần A — PostgreSQL**

1. Tạo/chọn SQL data source **read-only** vào reporting database.
2. Trong Explore, chạy query `orders` theo bucket 5 phút với `$__timeFilter`.
3. Tạo panel **Orders currently failed by creation time**, ghi rõ định nghĩa.
4. Kiểm tra thêm Table query với `LIMIT 100`, không dùng các dòng mẫu làm tổng số đơn hàng.
5. Nếu có `failed_at` hoặc bảng trạng thái lịch sử, làm thêm phép đếm theo **thời điểm xảy ra lỗi** và so sánh.

**Phần B — Cloud Monitoring**

1. Thêm data source cloud và xác định đúng account/project, region, resource.
2. Chọn metric về connection, CPU hoặc I/O khả dụng, ghi rõ statistic/period/unit.
3. Đảm bảo cùng time range với SQL/Prometheus và biết độ trễ xuất bản.
4. Nếu không có dữ liệu, kiểm tra quyền/metric availability thay vì đoán cloud service khỏe.

**Phần C — Kết luận**

1. Dùng Loki/Tempo để xem log timeout và span chậm.
2. Đề xuất **hai giả thuyết**: DB quá tải; connection pool của ứng dụng quá nhỏ.
3. Nêu tín hiệu giúp phân biệt: số DB connections, thời gian chờ pool, thời gian SQL thực thi, config diff.
4. Viết báo cáo ngắn về ảnh hưởng nghiệp vụ, bằng chứng có/thiếu và cách kiểm tra tiếp.

**Tiêu chí đạt:** Có SQL panel đúng timestamp, cloud panel đúng resource, cấu hình quyền đọc tối thiểu, ghi rõ khác biệt giữa metrics kỹ thuật với bản ghi nghiệp vụ và không suy luận nhân quả chỉ từ hai biểu đồ tương quan.

---

## 10. Câu hỏi tự kiểm tra

**1.** Vì sao nên ưu tiên read replica hoặc reporting DB cho dashboard truy vấn tổng hợp đơn hàng?

**2.** Save & test SQL thành công nhưng panel “No data”. Kể bốn nguyên nhân có thể xảy ra.

**3.** HTTP 500, số đơn thất bại và số DB connections đều tăng lúc 10:05. Đã chứng minh DB gây lỗi checkout chưa?

**4.** CloudWatch metrics hiện đầy đủ, nhưng không query được Logs Insights. Có thể kết luận không có logs không?

**5.** Variable `region` của PostgreSQL có thể dùng nguyên xi làm CloudWatch region không?

**Đáp án tham khảo:**

1. Tách workload phân tích khỏi transaction workload, hạn chế khóa/tải/latency ảnh hưởng sản xuất. Read replica có thể trễ đồng bộ nên phải ghi chú freshness.
2. Time range hoặc timezone sai; timestamp/column sai; query variable lọc hết dữ liệu; bảng thực tế rỗng/khác schema; thiếu quyền `SELECT`; format Time series và alias chưa đúng.
3. **Chưa.** Đó là tương quan. Cần kiểm tra thứ tự thời gian, cơ chế trong logs/traces, biến nhiễu và giả thuyết thay thế.
4. **Không.** Có thể thiếu quyền logs, sai region/log group, chưa cấu hình ingestion hoặc query điều kiện sai.
5. **Không chắc.** Region nghiệp vụ có thể khác AWS region. Phải có mapping dữ liệu và cú pháp interpolate theo plugin.

---

## 11. Tổng kết và tài liệu đọc thêm

Bổ sung SQL/cloud vào Grafana có ích khi câu hỏi điều tra vượt ra ngoài metrics, logs và traces ứng dụng: cần **tác động nghiệp vụ trong database** hoặc **trạng thái managed services** do nhà cung cấp cloud xuất sẵn. Một data source tốt cần **nguồn đúng, quyền tối thiểu, truy vấn giới hạn và định nghĩa số đo rõ ràng**. Panels bổ sung giúp kiểm tra giả thuyết tốt hơn khi kết hợp Explore, variables, transformations và links, nhưng kết luận phải xét timestamp, coverage, mẫu số và cơ chế lỗi.

Tài liệu tham khảo chính thức:

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/)
- [Grafana — PostgreSQL query editor/macros](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/)
- [Grafana — MySQL data source](https://grafana.com/docs/grafana/latest/datasources/mysql/)
- [Grafana — Microsoft SQL Server](https://grafana.com/docs/grafana/latest/datasources/mssql/)
- [Grafana — Amazon CloudWatch](https://grafana.com/docs/grafana/latest/datasources/aws-cloudwatch/)
- [Grafana — Azure Monitor](https://grafana.com/docs/grafana/latest/datasources/azure-monitor/)
- [Grafana — Google Cloud Monitoring](https://grafana.com/docs/grafana/latest/datasources/google-cloud-monitoring/)
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)
