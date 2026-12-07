# Lập danh mục schema, API, SDK, truy vấn, task và dashboard hiện có

## Mục tiêu và phạm vi

Trước khi chuyển phiên bản InfluxDB, cần lập được một bản kiểm kê có thể đối chiếu với hệ thống đang chạy. Bản kiểm kê trả lời sáu câu hỏi:

1. Dữ liệu đang được tổ chức như thế nào: database, retention policy, bucket, measurement/table, tag, field và timestamp?
2. Ứng dụng đang gọi những API nào, bằng phương thức xác thực và quyền nào?
3. Mã nguồn đang dùng SDK, driver, Telegraf plugin và phiên bản thư viện nào?
4. Truy vấn nào đang chạy, viết bằng ngôn ngữ nào và được gọi từ đâu?
5. Những tác vụ định kỳ, quy tắc cảnh báo và luồng xử lý dữ liệu nào đang hoạt động?
6. Dashboard nào đang được người dùng hoặc hệ thống vận hành phụ thuộc?

Kết quả của bài học là một **baseline trước migration**: danh sách tài sản, quan hệ phụ thuộc, nguồn bằng chứng, người sở hữu và mức độ tương thích dự kiến. Đây là bước khảo sát; chưa chuyển đổi dữ liệu hay thay đổi cấu hình production.

Không ghi chung chung “InfluxDB 2” hoặc “InfluxDB 3”. Hãy ghi đúng sản phẩm, phiên bản, edition và cách triển khai. InfluxDB OSS v2, InfluxDB Cloud (TSM), InfluxDB 3 Core, InfluxDB 3 Enterprise và InfluxDB Cloud Serverless có bề mặt API và tính năng khác nhau. Tài liệu InfluxData cũng phân biệt các sản phẩm InfluxDB 3 theo mô hình triển khai và năng lực được cung cấp ([chọn sản phẩm InfluxDB 3](https://docs.influxdata.com/influxdb3/which-influxdb-3/)).

## 1. Chụp lại hiện trạng trước khi kiểm kê

Bắt đầu bằng một phiếu nhận dạng môi trường cho từng instance hoặc cluster:

| Trường | Giá trị cần ghi |
|---|---|
| Sản phẩm | InfluxDB OSS, Enterprise hay Cloud; nếu là v3, ghi rõ Core, Enterprise, Cloud, Cloud Serverless, Clustered hoặc Cloud Dedicated |
| Phiên bản | Số phiên bản đầy đủ, build/release nếu có |
| Triển khai | Single-node, cluster, container, package, VM, Kubernetes hay dịch vụ quản lý |
| Địa chỉ | Host/API URL, port, TLS, proxy hoặc load balancer |
| Phạm vi quản trị | Organization, database, bucket, cluster, region hoặc tenant tương ứng |
| Lưu trữ và retention | Engine, nơi lưu dữ liệu, thời hạn giữ, quy tắc xóa và bản sao lưu |
| Tích hợp | Telegraf, Grafana, Chronograf, Kapacitor, ứng dụng, exporter, agent và dịch vụ trung gian |
| Môi trường | Production, staging, development; chủ sở hữu kỹ thuật và chủ sở hữu dữ liệu |
| Thời điểm chụp | Thời gian UTC, người thực hiện, công cụ và quyền đã dùng |

Thu thập phiên bản từ lệnh/API được hỗ trợ bởi đúng bản cài đặt. Lưu kết quả kiểm kê ở định dạng có thể so sánh (CSV, JSON hoặc bảng có version control). Không lưu giá trị bí mật của token, mật khẩu, private key hay connection string chứa credential. Chỉ lưu tên/ID credential, phạm vi quyền, nơi cấp phát và nơi đang sử dụng.

Nếu có nhiều node, ghi phiên bản của từng node và vai trò của nó. Một cluster đang nâng cấp dở có thể chứa nhiều phiên bản trong cùng một thời điểm; không lấy phiên bản của một node làm đại diện cho toàn cluster.

## 2. Lập danh mục schema và dữ liệu

### 2.1. Phân biệt mô hình dữ liệu theo thế hệ

| Khái niệm | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Phạm vi chứa dữ liệu | Database | Organization và bucket | Database |
| Chính sách lưu giữ | Retention policy (RP) thuộc database | Retention period của bucket | Retention period của database; không còn RP như một thành phần của data model |
| Đơn vị dữ liệu tương đương measurement | Measurement | Measurement | Table |
| Cấu trúc điểm dữ liệu | Measurement, tag set, field set, timestamp | Measurement, tag set, field set, timestamp | Table với các cột time, tag và field |
| Truy vấn chính | InfluxQL | Flux; có InfluxQL compatibility | SQL và InfluxQL; Flux không được hỗ trợ chính thức |
| Khả năng tương thích v1 | Native | API tương thích v1 và DBRP mapping | API tương thích v1; InfluxQL qua query API tương thích |
| API ghi phổ biến | `/write` | `/api/v2/write` | Native `/api/v3/write_lp`; có `/write` và `/api/v2/write` tương thích |

Trong InfluxDB 1.x, database có thể chứa nhiều retention policy. RP mô tả thời gian lưu dữ liệu và, tùy edition/cấu hình cluster, các thuộc tính như replication factor và shard-group duration. Measurement, tag set và RP cùng ảnh hưởng đến danh tính series. Schema của v1 gồm database, RP, series, measurement, tag key/value và field key ([schema và data layout v1](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/), [glossary v1](https://docs.influxdata.com/influxdb/v1/concepts/glossary/)).

Trong InfluxDB 2.x, organization là phạm vi quản lý; bucket thay thế cặp database/RP của mô hình v1 và có retention riêng. Khi cần tiếp tục truy vấn InfluxQL theo mô hình v1, DBRP mapping ánh xạ một cặp database-retention policy sang bucket. Vì vậy, phải kiểm kê cả bucket lẫn DBRP mapping, không chỉ tên bucket ([DBRP mapping](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)).

Trong InfluxDB 3, database chứa các table; table tương đương measurement. Cột biểu diễn timestamp, tag và field. Khi đi từ v2, database tương đương bucket; khi đi từ v1, cần xác định cách ánh xạ database cùng RP sang database đích. RP không còn là thành phần của data model v3 ([quản lý database v3 Core](https://docs.influxdata.com/influxdb3/core/admin/databases/), [thiết kế schema v3](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)).

### 2.2. Những thuộc tính phải ghi cho từng database/bucket và measurement/table

Với từng database, bucket hoặc cặp database/RP, ghi:

- Tên và ID; organization/tenant sở hữu; môi trường và owner.
- Retention hiện tại, đơn vị thời gian, hành vi dữ liệu hết hạn, quy tắc shard/replication nếu phiên bản có hỗ trợ.
- Dung lượng, tốc độ ghi, số điểm theo thời gian, khoảng timestamp cũ nhất/mới nhất.
- Nguồn ghi: Telegraf input, ứng dụng, thiết bị, batch import, API hay hệ thống khác.
- Mức độ quan trọng, yêu cầu RPO/RTO, thời gian lưu theo nghiệp vụ và yêu cầu pháp lý.

Với từng measurement/table, ghi:

- Tên, database/bucket chứa nó, mô tả nghiệp vụ và chủ sở hữu.
- Tag key, ví dụ `host`, `region`, `sensor_id`; loại giá trị và phạm vi giá trị quan sát được.
- Field key, kiểu dữ liệu thực tế, đơn vị đo, ý nghĩa, null/missing behavior.
- Độ phân giải timestamp, timezone quy ước, tần suất ghi và khoảng thời gian có dữ liệu.
- Cardinality/series ước lượng, các tag có giá trị biến thiên cao, kích thước điểm và mẫu line protocol.
- Query, task, API consumer và dashboard đang phụ thuộc vào measurement/table đó.

Không chỉ ghi schema “dự kiến” trong tài liệu thiết kế. Hãy đối chiếu schema thực tế bằng truy vấn metadata và mẫu dữ liệu. Một field có thể bị ghi với nhiều kiểu dữ liệu ở các thời điểm khác nhau; một tag có thể chứa giá trị bất thường; tên measurement trong code có thể khác tên đang tồn tại ở production.

### 2.3. Kiểm tra các thay đổi schema có thể làm migration thất bại

InfluxDB 3 có các ràng buộc cần đưa vào danh mục rủi ro:

- Tag columns của một table là bất biến sau khi được xác lập; thứ tự tag khi tạo table ảnh hưởng đến primary key và thứ tự lưu trữ.
- Không được dùng cùng một tên cho tag và field trong cùng table khi ghi qua compatibility API.
- Khi chuyển schema cũ, rà soát xung đột tên tag/field, kiểu dữ liệu không đồng nhất, tên bảng, ký tự đặc biệt và tag có cardinality cao.
- Ghi lại schema mode của database đích nếu sản phẩm hỗ trợ. Trong InfluxDB 3 Core, chế độ mặc định là implicit; chế độ explicit là tính năng Enterprise. Không giả định mọi edition có cùng khả năng khai báo schema.

Các điểm này được mô tả trong [API ghi tương thích v3](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/), [mô hình dữ liệu v3](https://docs.influxdata.com/influxdb3/core/get-started/) và [tạo table v3](https://docs.influxdata.com/influxdb3/core/admin/tables/create/).

Retention cần được kiểm tra riêng. Trong InfluxDB 3 Core, retention period được đặt ở database; mặc định dữ liệu không hết hạn. Tài liệu Core hiện hành nêu rõ `none` là vô hạn và giá trị `0d` khiến dữ liệu không còn truy vấn được, khác với InfluxDB 1.x/2.x nơi `0d` biểu thị retention vô hạn. Core cũng nêu mức tối thiểu thực tế là `1h`. Không sao chép nguyên giá trị retention từ phiên bản cũ mà không kiểm tra ngữ nghĩa đích ([retention v3 Core](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)).

### 2.4. Ví dụ thu thập metadata

Với InfluxDB 1.x, có thể dùng InfluxQL để liệt kê database, RP, measurement, tag key, field key và continuous query. Chạy lệnh bằng tài khoản có quyền đọc metadata:

```bash
influx -execute 'SHOW DATABASES'
influx -execute 'SHOW RETENTION POLICIES ON "telegraf"'
influx -execute 'SHOW MEASUREMENTS ON "telegraf"'
influx -execute 'SHOW CONTINUOUS QUERIES'
influx -database 'telegraf' -execute 'SHOW TAG KEYS FROM "cpu"'
influx -database 'telegraf' -execute 'SHOW FIELD KEYS FROM "cpu"'
```

Cần chạy các truy vấn cho từng database và measurement cần kiểm kê. Không suy ra toàn bộ schema từ một measurement mẫu.

Với InfluxDB 2.x, thu thập organization, bucket, authorization, task và dashboard bằng UI, CLI hoặc API. Ví dụ:

```bash
influx org list
influx bucket list --org "<ORG_NAME>"
influx auth list
influx task list
influx dashboards
```

Dùng API `GET /api/v2/tasks` để lấy danh sách task; export task và dashboard từ UI thành JSON để lưu lại nội dung. Dashboard v2 có chức năng export template JSON ([API tasks v2](https://docs.influxdata.com/influxdb/v2/api/tasks/), [export dashboard v2](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/export-dashboard/), [export task v2](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/export-task/)).

Với InfluxDB 3 Core, liệt kê table và cột bằng SQL:

```bash
influxdb3 query --database "<DATABASE_NAME>" --token "<AUTH_TOKEN>" "SHOW TABLES"
influxdb3 query --database "<DATABASE_NAME>" --token "<AUTH_TOKEN>" "SHOW COLUMNS IN <TABLE_NAME>"
```

Có thể truy vấn `information_schema.tables` và `information_schema.columns` qua SQL để lấy metadata. Bảng trong schema `iox` là table do người dùng tạo; schema `system` và `information_schema` chứa metadata hệ thống. Không đưa token thật vào file kiểm kê hoặc lịch sử shell được chia sẻ ([list tables v3 Core](https://docs.influxdata.com/influxdb3/core/admin/tables/list/), [query system data v3 Core](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/)).

## 3. Lập danh mục API và cơ chế xác thực

Mỗi tích hợp phải có một dòng riêng, kể cả khi nhiều ứng dụng gọi chung một endpoint.

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Consumer | Tên service, job, agent, dashboard hoặc thiết bị gọi API |
| Endpoint | Host, port, path, HTTP method và phiên bản API |
| Mục đích | Ghi, đọc, xóa, quản trị database/bucket, quản lý task hay metadata |
| Payload | Line protocol, Flux, InfluxQL, SQL, JSON hoặc định dạng khác |
| Query parameters | Org, bucket/database, RP, precision, time range và tham số bắt buộc |
| Authentication | Basic, token, Bearer, API key, mTLS hoặc cơ chế cloud |
| Permission | Read/write/admin và phạm vi database, bucket, organization |
| Hành vi | Batch size, retry, timeout, response code, partial write, ordering |
| Tần suất và tải | Request/second, points/batch, giờ cao điểm, kích thước phản hồi |
| Bằng chứng | Log, trace, mã nguồn, cấu hình triển khai hoặc API gateway |

Các endpoint thường gặp và khác biệt quan trọng:

| Thế hệ | Ghi dữ liệu | Truy vấn dữ liệu | Lưu ý |
|---|---|---|---|
| v1 | `POST /write` | `GET/POST /query` bằng InfluxQL | API v1 dùng database và precision; `/query` còn nhận lệnh quản trị InfluxQL |
| v2 | `POST /api/v2/write` | `POST /api/v2/query` bằng Flux | Ghi theo org/bucket và token; có API tương thích v1 |
| v3 Core | `POST /api/v3/write_lp` native | `/api/v3/query_sql` native SQL; `/query` tương thích InfluxQL v1 | Có endpoint ghi tương thích v1 và v2; không suy ra toàn bộ API v2 đều được hỗ trợ |

Nguồn tham chiếu: [HTTP API v1](https://docs.influxdata.com/influxdb/v1/tools/api/), [API quick start v2](https://docs.influxdata.com/influxdb/v2/api/quick-start/), [di chuyển workload v1/v2 sang v3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/), [API v3 Core](https://docs.influxdata.com/influxdb3/core/api/).

### 3.1. Phân biệt API native và API tương thích

InfluxDB 2 có các endpoint tương thích v1 như `/write` và `/query`. InfluxQL trên v2 cần DBRP mapping để ánh xạ database/RP v1 sang bucket. Compatibility API trên v2 có giới hạn: InfluxQL `INTO` không được hỗ trợ và các lệnh quản trị database InfluxQL không được hỗ trợ (ngoại lệ được tài liệu nêu gồm `DELETE` và `DROP MEASUREMENT`). Vì thế, một ứng dụng “vẫn kết nối được” chưa chứng minh mọi thao tác của nó tương thích ([v1 compatibility API trên v2](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)).

InfluxDB 3 Core có endpoint ghi tương thích v1 `/write` và v2 `/api/v2/write`; cả hai nhận line protocol. API truy vấn tương thích v1 `/query` dùng InfluxQL. Với workload mới, tài liệu khuyến nghị dùng API ghi native `/api/v3/write_lp`. Compatibility write trên Core có các khác biệt cần kiểm thử: một batch bị từ chối toàn bộ nếu có một line không hợp lệ; `accept_partial` không làm thay đổi hành vi này; tag columns trong table là bất biến và tag/field không thể trùng tên. Vì vậy, không gắn nhãn một API là “tương thích” mà bỏ qua ngữ nghĩa của từng endpoint ([compatibility APIs v3 Core](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)).

Với từng API, ghi rõ client có dùng đúng hành vi tương thích hay phụ thuộc vào một tính năng quản trị cũ. Ví dụ, code chỉ ghi line protocol có thể tiếp tục chạy qua endpoint tương thích, trong khi code tạo database, thay retention policy hoặc truy vấn bằng Flux có thể cần thay đổi.

### 3.2. Kiểm kê token và quyền

Liệt kê mọi token hoặc credential theo metadata an toàn:

- ID/tên/description, người hoặc service sở hữu, ngày tạo và nơi cấp.
- Read/write/admin permissions; phạm vi organization, bucket hoặc database.
- Ứng dụng và secret store đang tham chiếu đến credential đó.
- Quy trình rotate/revoke và phụ thuộc khi credential hết hạn.
- Có dùng Basic auth, username/password v1, token v2 hay Bearer token v3 hay không.

Không sao chép secret vào bảng kiểm kê. Với InfluxDB OSS v2 từ 2.9.0, token hashing được bật mặc định; sau khi token được hash, chuỗi token gốc không thể khôi phục từ dữ liệu trên đĩa. Nếu cần giữ token đang hoạt động khi nâng cấp, phải xác định và lưu an toàn những giá trị plaintext còn cần trước khi nâng cấp ([API v2 và token hashing](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)).

## 4. Lập danh mục SDK, driver và agent

Tìm tất cả thư viện client trong mã nguồn và manifest dependency: Go modules, npm package, Python requirements/lockfile, Maven/Gradle, .NET packages, container image và binary được triển khai. Ghi cả phiên bản khai báo lẫn phiên bản thực tế sau khi resolve dependency.

| Nhóm | Điều cần xác minh |
|---|---|
| InfluxDB v1 client | Phiên bản thư viện, endpoint v1 được gọi, cách truyền username/password/token, hỗ trợ batch và precision |
| InfluxDB v2 client | Phiên bản thư viện, `/api/v2` operation nào được dùng, org/bucket, token và ngôn ngữ query |
| InfluxDB 3 client | Phiên bản client, HTTP API dùng để ghi và Flight client/Arrow Flight RPC dùng để truy vấn |
| Telegraf | Phiên bản agent, input/processor/aggregator, output plugin, serializer, interval, buffer và retry |
| Driver/BI | Flight SQL, Grafana datasource, Chronograf, Superset, Power BI hoặc connector tự viết |
| Công cụ quản trị | CLI, migration/import tool, script backup, script deploy và automation |

Tài liệu InfluxData phân biệt rõ các client: v1 client libraries dùng API v1.7 và tương thích đầy đủ với InfluxDB 1.5+; v2 client libraries dùng endpoint `/api/v2`; v3 client libraries dùng HTTP API để ghi và Flight clients để chạy SQL/InfluxQL. Đây là các đường đi khác nhau, nên phải kiểm thử riêng chức năng read, write và administration của từng thư viện ([client libraries v3 Core](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/)).

Với Telegraf, ghi tên plugin output chính xác:

- `outputs.influxdb`: đích InfluxDB v1.x.
- `outputs.influxdb_v2`: đích InfluxDB v2.x.
- `outputs.influxdb_v3`: đích InfluxDB v3.x Core/Enterprise; plugin này yêu cầu Telegraf 1.38.0 trở lên.

Khi ghi vào InfluxDB 3 bằng cấu hình cũ, plugin v1/v2 có thể dùng compatibility API; workload mới nên đánh giá plugin v3. Hãy ghi cấu hình đã sanitize, phiên bản Telegraf và plugin, input nguồn, processor biến đổi dữ liệu, output đích, serializer, batch, flush interval, retry và secret store ([Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/), [cấu hình Telegraf cho InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)).

Một SDK được liệt kê là “có hỗ trợ v3” vẫn cần kiểm tra những operation ứng dụng thực sự gọi. Ví dụ, ứng dụng có thể dùng một client v1 để ghi nhưng dùng query API riêng để đọc; việc ghi thành công không chứng minh truy vấn, xóa dữ liệu, quản lý bucket hay token cũng hoạt động.

## 5. Lập danh mục truy vấn

Mỗi truy vấn nên được định danh và liên kết với nơi sử dụng. Nguồn có thể là repository, stored task, dashboard cell, notebook, script, ứng dụng backend, alert hoặc truy vấn chạy thủ công trong UI.

Các trường nên lưu:

| Trường | Ý nghĩa |
|---|---|
| Query ID/tên | ID ổn định hoặc tên do nhóm đặt |
| Nội dung | Truy vấn đã sanitize, hoặc đường dẫn đến file nguồn |
| Ngôn ngữ | InfluxQL, Flux, SQL, Flight SQL hay ngôn ngữ trong công cụ BI |
| Nguồn | API, SDK, dashboard, task, notebook, CLI hoặc người dùng |
| Input | Database/bucket/table, tag filter, parameter và time range |
| Output | Field, alias, group key, timestamp và định dạng kết quả |
| Tần suất | Ad hoc, mỗi lần refresh dashboard, mỗi phút, mỗi giờ hoặc batch |
| Chi phí | Thời gian chạy, số điểm đọc/trả về, timeout, tải và concurrency |
| Phụ thuộc | SDK, token, dashboard cell, task, service hoặc downstream consumer |
| Người sở hữu | Nhóm chịu trách nhiệm và mức độ quan trọng |
| Kết luận | Giữ nguyên, compatibility, viết lại, thay thế hoặc loại bỏ |

### 5.1. Ghi ngôn ngữ và khả năng chuyển đổi

- **InfluxDB 1.x:** InfluxQL là ngôn ngữ truy vấn chính. Kiểm kê cả câu lệnh đọc, câu lệnh quản trị và câu lệnh `SELECT ... INTO`; không chỉ lưu các câu SELECT hiển thị trên dashboard.
- **InfluxDB 2.x:** Flux là ngôn ngữ xử lý dữ liệu phổ biến qua `/api/v2/query`. InfluxQL vẫn có thể được dùng qua compatibility API nếu DBRP mapping đúng. InfluxDB OSS/Enterprise v1.8+ cũng có thể hỗ trợ Flux khi được bật; vì thế phải xác nhận chính xác phiên bản và cấu hình, không chỉ dựa vào nhãn “v1”.
- **InfluxDB 3.x:** SQL và InfluxQL được hỗ trợ; Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3. Nếu workload v2 phụ thuộc Flux, cần lập danh sách chuyển đổi sang SQL hoặc InfluxQL. InfluxDB 2 OSS vẫn được hỗ trợ cho workload cần Flux. Với InfluxDB 3 Core, tài liệu hiện hành nêu giới hạn phạm vi truy vấn khoảng 72 giờ; hãy kiểm tra giới hạn theo đúng sản phẩm và phiên bản đích, không áp dụng con số Core cho Enterprise hoặc dịch vụ khác.

Nguồn: [chọn sản phẩm và khác biệt v1/v2/v3](https://docs.influxdata.com/influxdb3/which-influxdb-3/), [truy vấn InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/), [InfluxQL trên v2](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).

### 5.2. Những chi tiết truy vấn dễ bị bỏ sót

Khi chuyển query sang ngôn ngữ khác, ghi riêng:

- Quy tắc cửa sổ thời gian: `GROUP BY time()`, `range()`, window, offset, timezone và biên bao gồm/loại trừ.
- Cách group theo tag, pivot/reshape dữ liệu, join, union, fill/interpolate, null và missing field.
- Hàm aggregate, selector, derivative/rate, moving average, downsample và xử lý counter reset.
- Thứ tự sắp xếp, giới hạn số dòng, pagination, alias, kiểu dữ liệu và precision timestamp.
- Tham số động, dashboard variable, macro của datasource và cách escape identifier.
- Query có side effect hoặc ghi kết quả sang measurement/bucket khác.
- Khác biệt kết quả khi không có dữ liệu, dữ liệu đến trễ, timestamp trùng hoặc query chạy qua nhiều shard.

Đối với query quan trọng, lưu một bộ dữ liệu kiểm thử và kết quả baseline: cùng khoảng thời gian, cùng precision, cùng timezone và cùng quy tắc làm tròn. Khi chuyển đổi, so sánh cả số dòng, timestamp, giá trị, grouping và sai số cho phép. Một query chạy không lỗi vẫn có thể trả kết quả khác do ngữ nghĩa cửa sổ thời gian hoặc kiểu dữ liệu.

## 6. Lập danh mục task, lịch chạy và cảnh báo

Từ “task” có thể chỉ nhiều cơ chế khác nhau. Phải ghi đúng loại thực tế, vì các thế hệ InfluxDB không có cùng bộ lập lịch.

### 6.1. InfluxDB 1.x: Continuous Queries và Kapacitor

Continuous Query (CQ) là truy vấn InfluxQL được InfluxDB thực thi định kỳ trên dữ liệu thời gian thực và ghi kết quả vào measurement đích. Với mỗi CQ, lưu tên, database, câu truy vấn, hàm aggregate, measurement nguồn/đích, `GROUP BY time()`, interval/resample, thời gian chạy, retention policy và lịch sử vận hành ([InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)).

Kapacitor là thành phần riêng để xử lý luồng, cảnh báo và các workflow dạng TICKscript. Kiểm kê riêng từng task TICKscript, node, window, group-by, database/RP, output, handler, endpoint cảnh báo, lịch chạy và cấu hình retry. Không gộp Kapacitor task thành CQ chỉ vì chúng tạo ra kết quả tương tự. Tài liệu Kapacitor ghi nhận CQ và TICKscript có thể chọn biên timestamp khác nhau (InfluxDB dùng tMin, Kapacitor dùng tMax), nên phải có kiểm thử kết quả sau chuyển đổi ([Kapacitor và Continuous Queries](https://docs.influxdata.com/kapacitor/v1/guides/continuous_queries/)).

### 6.2. InfluxDB 2.x: Flux tasks và monitor/alert

Task v2 là chương trình Flux được lập lịch để xử lý hoặc biến đổi dữ liệu định kỳ. Với mỗi task, lưu ID, tên, trạng thái active/inactive, owner, organization, Flux source, lịch interval/cron, offset, bucket đọc/ghi, token và quyền, run history, log lỗi và tác động phụ. Có thể lấy danh sách qua API `GET /api/v2/tasks`, CLI hoặc UI; export từng task ra JSON để giữ nguyên source trước migration ([API tasks v2](https://docs.influxdata.com/influxdb/v2/api/tasks/), [quản lý task v2](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/)).

Ghi riêng checks, notification rules, endpoints và handlers của Monitor & Alert. Chúng có thể phụ thuộc vào task, bucket, token hoặc dịch vụ gửi thông báo. Không coi mọi check là một task Flux độc lập và không bỏ sót cấu hình gửi cảnh báo chỉ vì đã export task.

### 6.3. InfluxDB 3.x: xác định đúng cơ chế đích

Không có hỗ trợ Flux chính thức trong InfluxDB 3; vì vậy Flux task của v2 cần được đánh giá để viết lại. InfluxDB 3 Enterprise có Processing Engine với plugin Python và trigger theo sự kiện ghi dữ liệu, lịch định kỳ hoặc HTTP request. Đây là mô hình thực thi khác với Flux task; phải thiết kế lại source code, trigger, quyền, dependency Python, cache, xử lý lỗi và vận hành ([Processing Engine v3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/plugins/), [API Processing Engine](https://docs.influxdata.com/influxdb3/enterprise/api/processing-engine/)).

Không giả định mọi edition v3 có Processing Engine. Ví dụ, tài liệu sản phẩm ghi Cloud Serverless không có Processing Engine. Với Core, Cloud, Clustered hoặc Cloud Dedicated, xác minh tính năng trong tài liệu đúng edition và phiên bản đang triển khai. Nếu không có bộ lập lịch/tác vụ tương đương, ghi rõ phương án thay thế như scheduler bên ngoài, worker service hoặc hệ thống automation riêng; đừng đánh dấu task là đã chuyển chỉ vì query của nó đã được viết lại.

## 7. Lập danh mục dashboard và lớp hiển thị

Dashboard thường phụ thuộc đồng thời vào query, datasource, credential, variable, time range, refresh interval và quyền truy cập. Kiểm kê theo từng dashboard và từng cell/panel.

Các trường nên ghi:

- Sản phẩm tạo dashboard: Grafana, Chronograf, InfluxDB 2 UI, InfluxDB 3 Explorer hay công cụ BI khác.
- ID, tên, URL, folder, owner, nhóm người xem, quyền chia sẻ và môi trường.
- File export/template JSON, phiên bản công cụ, ngày export và checksum nếu cần.
- Danh sách cell/panel; query và ngôn ngữ; datasource; database/bucket/table.
- Variables, dashboard parameters, template variables, annotation, threshold, unit, legend và transform.
- Time range mặc định, refresh interval, timezone, auto-refresh và cell-specific time range.
- Alert rule, notification channel, liên kết runbook và người trực vận hành.
- Số lượt sử dụng, dashboard quan trọng, dashboard trùng lặp hoặc đã lỗi thời.

Theo thế hệ:

- **v1:** Dashboard thường nằm trong Chronograf hoặc Grafana. Ghi lại datasource, query InfluxQL, template variables, Kapacitor alert và cách xác thực.
- **v2:** Có dashboard trong UI InfluxDB. Export dashboard thành template JSON trước khi thay đổi môi trường. Ghi query Flux/InfluxQL và các bucket/token mà dashboard sử dụng.
- **v3:** InfluxDB 3 Explorer có dashboard dạng lưới cell; mỗi cell chạy query và hiển thị chart hoặc table. Explorer hỗ trợ import/export dashboard và Grafana dashboard JSON. InfluxDB 3 Core cũng có thể dùng công cụ ngoài như Grafana, Superset hoặc Chronograf; vì vậy phải ghi rõ dashboard thuộc Explorer hay một sản phẩm ngoài ([dashboard Explorer](https://docs.influxdata.com/influxdb3/explorer/dashboards/), [visualization trong Core](https://docs.influxdata.com/influxdb3/core/visualize-data/)).

Không kết luận dashboard v2 sẽ nhập nguyên vẹn vào Explorer chỉ vì cả hai có định dạng JSON. Hãy thử import trên môi trường thử nghiệm, kiểm tra query language, datasource mapping, variable, panel type, threshold, annotation, quyền và link. Một dashboard import thành công nhưng cell dùng Flux không chạy được vẫn là migration chưa hoàn tất.

## 8. Xây dựng bản đăng ký tài sản và quan hệ phụ thuộc

Nên tách danh mục thành các bảng có ID ổn định, sau đó liên kết bằng ID thay vì chỉ ghép tên.

### 8.1. Bảng môi trường và schema

| asset_id | source_version | database/bucket | RP | measurement/table | owner | retention | evidence |
|---|---|---|---|---|---|---|---|
| DATA-001 | v1.x | telegraf | autogen | cpu | platform | 30d | SHOW MEASUREMENTS, schema export |
| DATA-002 | v2.x | telemetry | — | device_status | IoT | 90d | bucket metadata, line protocol sample |

Ví dụ chỉ minh họa cấu trúc cột. Khi kiểm kê thật, thay bằng giá trị đã đọc từ hệ thống; không suy đoán owner, retention hoặc tên asset.

### 8.2. Bảng API và SDK

| asset_id | consumer | endpoint/API | client + version | auth scope | operation | target assessment |
|---|---|---|---|---|---|---|
| API-001 | metrics-writer | POST /write | v1 client x.y | write database | batch write | compatibility test |
| SDK-001 | telemetry-api | v2 client x.y | token read/write bucket | write + query | kiểm tra từng operation |

### 8.3. Bảng query, task và dashboard

| asset_id | loại | nguồn/ngôn ngữ | lịch hoặc trigger | phụ thuộc | owner | kết luận |
|---|---|---|---|---|---|---|
| QRY-001 | Query | Flux | dashboard refresh | bucket telemetry | observability | rewrite SQL/InfluxQL |
| TASK-001 | Task | Flux task | every 5m | QRY-001, bucket raw/rollup | data platform | thiết kế lại trigger |
| DASH-001 | Dashboard | Explorer/Grafana | refresh 1m | QRY-001, datasource | SRE | import và kiểm tra panel |

### 8.4. Sơ đồ phụ thuộc

Biểu diễn quan hệ theo luồng từ nguồn đến người dùng:

```mermaid
flowchart TD
    A[Telegraf / ứng dụng / cảm biến] --> B[API ghi và SDK]
    B --> C[Database / bucket]
    C --> D[Measurement / table và schema]
    D --> E[Query]
    E --> F[Task / xử lý định kỳ]
    E --> G[Dashboard / panel]
    F --> H[Measurement / table kết quả]
    H --> G
    F --> I[Alert / notification]
    G --> J[Người vận hành / ứng dụng]
    I --> J
```

Với mỗi cạnh, lưu bằng chứng: cấu hình, query source, log, trace, dashboard export, task JSON hoặc quan sát runtime. Sơ đồ chỉ là bản tóm tắt; danh mục có ID mới là nguồn dữ liệu chính.

## 9. Phân loại mức độ tương thích và rủi ro

Sau khi kiểm kê, gán một kết luận cho từng tài sản:

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| DIRECT | Có thể dùng lại theo tài liệu của phiên bản đích; vẫn cần smoke test | Một cấu hình ghi line protocol dùng endpoint được hỗ trợ |
| COMPAT | Dùng compatibility endpoint hoặc adapter | v1 client ghi qua `/write` của InfluxDB 3 |
| REWRITE | Phải đổi query, code hoặc schema | Flux query/task chuyển sang SQL hoặc InfluxQL |
| REPLACE | Phải dùng thành phần khác | Kapacitor/TICKscript chuyển sang scheduler hoặc Processing Engine phù hợp |
| RETIRE | Không còn consumer hoặc đã được chủ sở hữu xác nhận loại bỏ | Dashboard cũ không có người dùng |
| UNKNOWN | Chưa có bằng chứng hoặc chưa rõ owner | Endpoint chỉ xuất hiện trong log cũ |

Đánh giá rủi ro ít nhất theo các chiều sau:

- **Schema:** xung đột tag/field, kiểu dữ liệu, tag cardinality, thứ tự tag, đổi tên database/table và retention.
- **API:** endpoint không tồn tại, query language khác, auth scheme, permission, response format, partial write và retry.
- **SDK:** client cũ, driver không hỗ trợ API/Flight, thay đổi serialization hoặc timestamp precision.
- **Query:** semantics khác, hàm không tương đương, time boundary, timezone, null, grouping, join và hiệu năng.
- **Task:** lịch chạy, độ trễ, thứ tự thực thi, idempotency, backfill, side effect, retry và alert.
- **Dashboard:** panel/query không chạy, variable mapping, datasource, permission, refresh và annotation.
- **Vận hành:** backup/restore, rollback, giám sát, log, quota, retention và runbook.

Đặt ưu tiên theo tác động nghiệp vụ và độ khó khôi phục, không chỉ theo số lượng asset. Một task nhỏ nhưng ghi dữ liệu tổng hợp cho báo cáo tài chính có thể quan trọng hơn nhiều dashboard ít người xem.

## 10. Quy trình kiểm kê có thể lặp lại

1. **Chốt phạm vi:** xác định instance, cluster, edition, version, environment, thời điểm snapshot và người chịu trách nhiệm.
2. **Thu thập metadata runtime:** liệt kê database/bucket, RP/retention, measurement/table, tag/field, task, token metadata và dashboard ID.
3. **Thu thập cấu hình và source:** đọc cấu hình Telegraf, application settings, dependency manifests, query files, task source, dashboard export và datasource definitions.
4. **Đối chiếu hai phía:** so sánh những gì runtime đang có với cấu hình trong repository. Ghi tài sản chỉ có ở runtime và tài sản đã khai báo nhưng không còn chạy.
5. **Lập quan hệ:** nối schema với writer, query, task, dashboard, alert và consumer. Xác định tài sản dùng chung.
6. **Phân loại tương thích:** gán DIRECT, COMPAT, REWRITE, REPLACE, RETIRE hoặc UNKNOWN; ghi lý do và tài liệu tham chiếu.
7. **Ước lượng kiểm thử:** chọn query đại diện, dữ liệu mẫu, task quan trọng và dashboard quan trọng để tạo baseline so sánh.
8. **Rà soát với owner:** xác nhận mục đích, retention, SLA, quyền truy cập, lịch chạy và asset dự kiến loại bỏ.
9. **Đóng băng bản kiểm kê:** lưu snapshot, ngày chụp, công cụ, người thực hiện và checksum/export cần thiết. Mọi thay đổi sau snapshot phải được ghi nhận.

Một lần chạy inventory không nên phụ thuộc hoàn toàn vào thao tác thủ công trong UI. Hãy ưu tiên API/CLI có thể lặp lại, lưu output có timestamp và giữ lại file export. Tuy nhiên, vẫn cần rà soát UI đối với dashboard, task hoặc cấu hình không được liệt kê đầy đủ bởi một API duy nhất.

## 11. Ví dụ: đánh giá một workload trước khi chuyển từ v2 sang v3

Giả sử hệ thống có bucket `telemetry`, measurement `temperature`, một Flux task tính trung bình 5 phút và dashboard hiển thị nhiệt độ theo nhà máy.

**Danh mục nguồn:**

- Schema: bucket `telemetry`, retention 90 ngày; measurement `temperature`; tags `plant`, `sensor_id`; field `value` kiểu float; timestamp nanosecond.
- Writer: Telegraf `outputs.influxdb_v2`, ghi line protocol mỗi 10 giây.
- API: `POST /api/v2/write`, token có quyền write bucket.
- Query: Flux lọc theo `plant`, `range()`, aggregate trung bình theo cửa sổ 5 phút.
- Task: Flux task chạy mỗi 5 phút, ghi kết quả sang bucket/measurement tổng hợp.
- Dashboard: dashboard v2 gồm ba panel, sử dụng Flux query, variable `plant`, refresh mỗi phút.
- Owner: nhóm IoT sở hữu writer; nhóm vận hành sở hữu dashboard.

**Đánh giá nếu đích là InfluxDB 3 Enterprise:**

1. Bucket nguồn được ánh xạ thành database đích; measurement `temperature` trở thành table. Xác nhận tag/field, kiểu dữ liệu, thứ tự tag và retention period trước khi ghi.
2. Telegraf có thể tạm dùng output v2 compatibility nếu cấu hình và phiên bản plugin phù hợp; sau đó đánh giá chuyển sang `outputs.influxdb_v3` và native write API.
3. Flux query phải được chuyển sang SQL hoặc InfluxQL. So sánh kết quả trung bình 5 phút, timestamp của cửa sổ, cách xử lý điểm đến trễ và trường hợp thiếu dữ liệu.
4. Flux task không tự biến thành Processing Engine plugin. Nếu chọn Processing Engine, viết lại bằng Python, cấu hình scheduled trigger, cài dependencies và kiểm tra quyền đọc/ghi. Nếu chọn scheduler bên ngoài, ghi rõ nơi chạy, lịch, retry và giám sát.
5. Dashboard cần export trước, import vào Explorer hoặc dựng lại trên công cụ đã chọn; ánh xạ database, query, variable và panel. Kiểm tra từng panel bằng query mới.
6. Kiểm thử writer, query, task và dashboard cùng một khoảng dữ liệu; đối chiếu số dòng, timestamp, giá trị, độ trễ, cảnh báo và hiệu năng.

Ví dụ này minh họa vì sao inventory phải bao gồm cả sáu nhóm. Chỉ chuyển schema mà bỏ task hoặc dashboard sẽ làm mất một phần chức năng của workload.

## 12. Tiêu chí hoàn tất bản danh mục

Có thể coi inventory đủ điều kiện bàn giao khi:

- Đã nhận dạng chính xác version, edition và deployment của mọi nguồn/đích.
- Mọi database, bucket, RP, measurement/table quan trọng có owner và metadata.
- Đã liệt kê writer, API endpoint, SDK/driver, Telegraf plugin và cơ chế xác thực.
- Mọi query quan trọng có nội dung hoặc vị trí source, ngôn ngữ, consumer và baseline.
- Mọi CQ, Kapacitor task, Flux task, check, notification rule và trigger đã có bản ghi riêng.
- Dashboard quan trọng có ID, owner, file export, query/datasource và quyền chia sẻ.
- Có sơ đồ phụ thuộc, kết luận tương thích và danh sách UNKNOWN kèm người xử lý.
- Không có secret plaintext trong artifact kiểm kê.
- Snapshot có timestamp và có thể tái tạo/đối chiếu.

Nếu chưa biết một endpoint, query, task hoặc dashboard thuộc về ai, giữ trạng thái UNKNOWN và tìm owner. Không tự đánh dấu RETIRE chỉ vì chưa thấy hoạt động trong một khoảng log ngắn. Chỉ chủ sở hữu hoặc bằng chứng vận hành đủ mạnh mới xác nhận được tài sản không còn cần thiết.

## Tài liệu tham khảo chính thức

- [InfluxDB 1.x: schema và data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/)
- [InfluxDB 1.x: HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/)
- [InfluxDB 1.x: InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
- [Kapacitor: Continuous Query engine và TICKscript](https://docs.influxdata.com/kapacitor/v1/guides/continuous_queries/)
- [InfluxDB 2.x: API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/)
- [InfluxDB 2.x: DBRP mapping](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)
- [InfluxDB 2.x: Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/)
- [InfluxDB 2.x: export dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/export-dashboard/)
- [InfluxDB 2.x: export task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/export-task/)
- [InfluxDB 3: chọn edition và khác biệt phiên bản](https://docs.influxdata.com/influxdb3/which-influxdb-3/)
- [InfluxDB 3 Core: data model và schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
- [InfluxDB 3 Core: compatibility write APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
- [InfluxDB 3 Core: client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/)
- [InfluxDB 3 Core: query data](https://docs.influxdata.com/influxdb3/core/get-started/query/)
- [InfluxDB 3 Enterprise: Processing Engine](https://docs.influxdata.com/influxdb3/enterprise/plugins/)
- [InfluxDB 3 Explorer: dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/)
- [Telegraf: output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/)

