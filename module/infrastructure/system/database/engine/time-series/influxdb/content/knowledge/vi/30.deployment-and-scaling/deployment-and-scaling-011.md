# Nâng cấp có kiểm soát, kiểm tra tương thích và kế hoạch quay lui

> **Chương: Triển khai và mở rộng.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này xây dựng quy trình nâng cấp InfluxDB an toàn: xác định đúng phiên bản và kiểu triển khai, kiểm tra tương thích ứng dụng/dữ liệu, sao lưu và thử phục hồi, triển khai theo từng bước, xác minh sau nâng cấp và chuẩn bị kế hoạch quay lui. Nội dung phân biệt nâng cấp trong cùng thế hệ với migration giữa InfluxDB 1.x, 2.x và 3.x vì hai loại thay đổi có mức độ rủi ro khác nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt upgrade binary, migration dữ liệu, thay đổi edition và thay đổi storage engine.
2. Lập inventory về phiên bản, edition, topology, data path, metadata path và cấu hình.
3. Đọc release notes và xác định thay đổi ảnh hưởng đến dữ liệu, API, query, security và vận hành.
4. Chuẩn bị backup nhất quán và kiểm thử restore trước khi thay đổi production.
5. Thực hiện nâng cấp InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core theo hướng dẫn tương ứng.
6. Hiểu các điểm tương thích quan trọng của InfluxDB 1.11, 2.9/2.10, 3.10, 3.11 và 3.12.
7. Phân biệt nâng cấp InfluxDB 1.x lên 2.x bằng công cụ migration với thay binary thông thường.
8. Phân biệt migration workload sang InfluxDB 3 với nâng cấp tại chỗ.
9. Lập thứ tự rolling upgrade cho InfluxDB 3 Enterprise cluster.
10. Xây dựng go/no-go gate và kiểm tra chức năng sau nâng cấp.
11. Thiết kế rollback dựa trên backup, metadata/catalog và khả năng tương thích của binary cũ.
12. Đánh giá RPO, RTO và xử lý dữ liệu phát sinh trong khoảng thời gian nâng cấp/quay lui.

## 2. Nâng cấp, migration và rollback là ba việc khác nhau

Trước khi lập kế hoạch, cần thống nhất thuật ngữ.

| Hoạt động | Thay đổi chính | Ví dụ |
|---|---|---|
| Patch/minor upgrade | Thay binary trong cùng dòng phiên bản | InfluxDB 2.9.x lên 2.10.x |
| Major/version-boundary upgrade | Thay binary và có thể đổi schema metadata hoặc catalog | InfluxDB 3.9 lên 3.10 |
| Migration dữ liệu | Chuyển data model, resource hoặc dữ liệu sang thế hệ khác | Database/retention policy v1 sang bucket v2 |
| Edition upgrade | Chuyển từ Core sang Enterprise hoặc OSS sang edition thương mại | InfluxDB 3 Core lên 3 Enterprise |
| Storage-engine migration | Chuyển định dạng dữ liệu lưu trữ | Parquet sang upgraded storage engine trong Enterprise v3 |
| Rollback | Khôi phục trạng thái trước thay đổi theo một quy trình tương thích | Khôi phục backup/catalog và chạy lại binary cũ |

Không được mặc định rằng “cài lại binary cũ” là rollback. Binary cũ có thể không đọc được metadata, catalog hoặc file format đã được binary mới nâng cấp. Một số bước migration là một chiều; quay lui đòi hỏi khôi phục cả dữ liệu và metadata tương ứng từ backup trước thay đổi.

### 2.1. Nâng cấp tại chỗ trong cùng thế hệ

Ví dụ nâng InfluxDB OSS 2.8 lên 2.10 vẫn thuộc dòng v2. Thường quy trình là dừng dịch vụ sạch, thay binary hoặc image, khởi động lại và xác minh. Tuy nhiên, metadata store có thể được migrate khi binary mới khởi động. Phải kiểm tra release notes và khả năng downgrade trước khi cho phép binary mới mở data directory production.

### 2.2. Migration giữa các thế hệ

Ví dụ nâng từ InfluxDB 1.x lên 2.x không chỉ là thay binary. InfluxDB 1.x dùng database và retention policy; InfluxDB 2.x dùng organization và bucket. Công cụ `influxd upgrade` thực hiện chuyển đổi resource/data theo quy trình riêng.

Tương tự, chuyển từ InfluxDB 2.x sang InfluxDB 3 là một dự án migration workload: cần kiểm tra schema, query language, API, retention, task, dashboard và ứng dụng. InfluxDB 3 có API tương thích một phần với v1/v2, nhưng Flux không được hỗ trợ chính thức trên InfluxDB 3; query Flux phải được chuyển sang SQL hoặc InfluxQL.

### 2.3. Rollback phải được thiết kế trước

Một kế hoạch rollback cần trả lời:

- Binary cũ có đọc được data files và metadata sau nâng cấp không?
- Có cần khôi phục BoltDB, catalog hoặc checkpoint không?
- Có cần khôi phục toàn bộ data directory hay chỉ metadata?
- Dữ liệu được ghi sau thời điểm nâng cấp sẽ được giữ, replay hay chấp nhận mất?
- Ai có quyền quyết định rollback và điều kiện kích hoạt là gì?
- Mất bao lâu để khôi phục và chuyển traffic?

Nếu chưa trả lời được các câu hỏi này, thay đổi chưa sẵn sàng production.

## 3. Xác định đúng hiện trạng trước khi thay đổi

Không bắt đầu từ việc tải binary mới. Hãy lập inventory để biết chính xác hệ thống đang chạy gì.

### 3.1. Thông tin phiên bản và edition

Với InfluxDB 1.x/2.x:

```bash
influxd version
```

Với InfluxDB 3 Core/Enterprise:

```bash
influxdb3 --version
```

Trong môi trường container, chạy lệnh version bên trong đúng container đang phục vụ production. Không chỉ kiểm tra tag image trong manifest vì container đang chạy có thể dùng image cũ.

Ghi lại:

- Phiên bản đầy đủ và build.
- OSS hay Enterprise.
- Hệ điều hành, kiến trúc CPU và phương thức cài đặt.
- Package, binary, Docker image, Helm chart hoặc dịch vụ managed.
- Số node và role/mode của từng node.
- Storage engine/index đang dùng.
- Đường dẫn data, metadata, WAL, catalog và plugin.
- Cấu hình, biến môi trường và secret.
- Client library, Telegraf, Grafana, Kapacitor, Chronograf và automation đang kết nối.

### 3.2. Ghi lại cấu hình đang chạy

Không chỉ lưu file cấu hình. Một số cài đặt có thể được truyền bằng environment variable, command-line flag, Docker Compose, systemd unit, Kubernetes ConfigMap/Secret hoặc Helm values.

| Nhóm | Ví dụ cần ghi lại |
|---|---|
| Storage | data directory, WAL path, object store, bucket, catalog |
| Network | bind address, HTTP port, TLS, proxy |
| Authentication | users, tokens, roles, auth mode |
| Query | timeout, concurrency, query language, limits |
| Retention | database, retention policy, bucket, retention duration |
| Processing | continuous query, task, Kapacitor task, Processing Engine plugin |
| Cluster | node ID, cluster ID, node mode, replication/consistency |
| Observability | health checks, metrics, logs, alert thresholds |

Lưu bản inventory cùng change record ở nơi quản lý cấu hình an toàn. Không ghi token hoặc password plaintext vào tài liệu thay đổi.

### 3.3. Xác định data path và metadata path

Một lỗi thường gặp là backup nhầm thư mục hoặc chỉ sao lưu data files mà quên metadata.

- InfluxDB 1.x: metadata và shard data có cấu trúc riêng; kiểm tra data/meta directories và backup bằng utility phù hợp.
- InfluxDB 2.x: kiểm tra engine path, BoltDB metadata path, config và token inventory.
- InfluxDB 3 Core/Enterprise: xác định object-store prefix, data directory, catalog snapshot/logs và plugin directory.

Không tự suy đoán catalog path chỉ từ phiên bản mới nhất. Đặc biệt với InfluxDB 3, vị trí catalog backup phụ thuộc phiên bản nguồn.

## 4. Ma trận tương thích cần kiểm tra

Một phiên bản server có thể khởi động thành công nhưng ứng dụng vẫn lỗi vì API, query language, auth hoặc client không còn tương thích.

| Thành phần | Câu hỏi cần kiểm tra |
|---|---|
| Data format | Binary mới có đọc được TSM/Parquet/catalog hiện tại không? |
| Metadata schema | Có migration BoltDB, SQLite hoặc catalog không? |
| Query language | InfluxQL, Flux hay SQL có được hỗ trợ ở target không? |
| HTTP API | Endpoint, response shape, status code hoặc authentication có thay đổi không? |
| Client library | Phiên bản client có hỗ trợ server target không? |
| Telegraf | Output plugin, TLS, token và line protocol có tương thích không? |
| Grafana | Datasource plugin, query editor và auth mode có tương thích không? |
| Kapacitor/Chronograf | Tích hợp v1 có còn cần thiết sau migration không? |
| Tasks/CQ | Continuous query, Flux task hoặc Processing Engine plugin có chuyển đổi không? |
| Security | Token hashing, TLS, mTLS, RBAC và secret rotation có thay đổi không? |
| Metrics/logs | Tên metric, labels, health endpoint và log format có thay đổi không? |
| Deployment | systemd, Docker, Helm, StatefulSet, termination timeout có tương thích không? |

### 4.1. Query language là điều kiện tương thích quan trọng

| Thế hệ | Query language thường dùng |
|---|---|
| InfluxDB 1.x | InfluxQL; một số bản/edition hỗ trợ Flux khi bật |
| InfluxDB 2.x | Flux và InfluxQL |
| InfluxDB 3 Core/Enterprise | SQL và InfluxQL; Flux không được hỗ trợ chính thức |

Nếu dashboard hoặc service phụ thuộc Flux, migration sang v3 cần có danh sách query chuyển đổi và test kết quả trước khi cutover. API tương thích v1/v2 giúp tái sử dụng một số client/write endpoint; nó không biến Flux thành query engine được hỗ trợ trên v3.

### 4.2. Phân biệt compatibility API với compatibility đầy đủ

InfluxDB 3 hỗ trợ:

- `/write` cho một số client v1.
- `/api/v2/write` cho client v2.
- `/query` cho InfluxQL HTTP API v1.

Các endpoint này hỗ trợ chuyển tiếp ứng dụng theo từng phần. Vẫn phải kiểm tra query language, resource mapping, authentication, schema constraints và tính năng mà ứng dụng sử dụng.

## 5. Quy trình nâng cấp chuẩn trước khi chạm production

### Bước 1 — Chốt nguồn, đích và đường nâng cấp

Ghi chính xác:

- Phiên bản nguồn.
- Phiên bản đích.
- Edition và topology.
- Đường nâng cấp được tài liệu chính thức hỗ trợ.
- Các phiên bản trung gian bắt buộc nếu có.
- Các mốc thay đổi metadata/data format.
- Các tính năng mới có thể làm mất khả năng chạy binary cũ.

Không nâng qua nhiều major/minor boundary trong một lần nếu tài liệu yêu cầu đi từng bước.

### Bước 2 — Đọc release notes và upgrade guide

Đọc release notes của mọi phiên bản liên quan từ nguồn đến đích. Tìm các mục:

- Breaking changes.
- Data/catalog/metadata migration.
- Deprecated hoặc renamed options.
- Default values thay đổi.
- Query/API/auth behavior thay đổi.
- Storage engine và file format.
- Cluster mixed-version compatibility.
- Downgrade/rollback limitation.

Ghi các thay đổi ảnh hưởng trực tiếp đến workload vào change plan. Không chỉ đọc phần Features; nhiều rủi ro nằm trong Bug fixes, Breaking changes hoặc Upgrade notes.

### Bước 3 — Backup và kiểm tra khả năng restore

Backup trước khi nâng cấp phải bao gồm dữ liệu và metadata cần thiết để khôi phục phiên bản nguồn.

- InfluxDB 1.x: dùng `influxd backup -portable` cho portable backup trên các bản phù hợp; lưu cả cấu hình ngoài backup.
- InfluxDB 2.x: dùng quy trình backup/restore v2; lưu data engine, metadata store, config và token cần thiết.
- InfluxDB 3: backup object-store data/catalog theo đúng hướng dẫn phiên bản; với catalog migration một chiều, backup catalog là checkpoint bắt buộc.

Không coi file backup có kích thước khác 0 là bằng chứng có thể restore. Thử restore vào môi trường cô lập bằng đúng phiên bản nguồn và xác minh query.

### Bước 4 — Diễn tập trên staging

Staging cần gần production về:

- Phiên bản và edition.
- Hệ điều hành/CPU architecture.
- Storage engine và cấu hình.
- Kích thước dữ liệu đại diện.
- Client, Telegraf, dashboard và task.
- Cluster topology nếu có.

Thực hiện nâng cấp trên bản restore hoặc dataset staging. Ghi thời gian shutdown, startup, metadata migration, compaction/recovery và query warm-up.

### Bước 5 — Đặt tiêu chí go/no-go

| Tiêu chí | Điều kiện PASS |
|---|---|
| Backup | Backup hoàn tất, checksum hợp lệ, restore test thành công |
| Compatibility | Client/query/API quan trọng đã kiểm thử |
| Health | Server/node báo healthy và ready |
| Data integrity | Measurement/table, bucket, retention và sample query đúng |
| Write path | Telegraf/app ghi thành công, không tăng lỗi |
| Query path | Dashboard/API query đúng và latency trong ngưỡng |
| Alerts | Alert/task/continuous query cần thiết hoạt động |
| Rollback | Có binary cũ, backup tương thích, người chịu trách nhiệm và thời gian thực hiện |
| Operations | Log, metrics và dashboard vẫn quan sát được |

Nếu một tiêu chí bắt buộc không đạt, dừng change trước khi nâng cấp production.

### Bước 6 — Chọn cửa sổ thay đổi và giảm tải

- Thông báo ứng dụng/client owner.
- Tạm dừng job migration hoặc batch query nặng.
- Điều chỉnh dashboard refresh để tránh request burst.
- Nếu cần, chuyển ingest sang queue/buffer bền vững.
- Đảm bảo có dung lượng disk/object store cho migration, compaction và WAL replay.
- Chọn thời điểm thấp tải và có người trực vận hành.

### Bước 7 — Dừng sạch và nâng cấp

Dùng service manager/container/orchestrator phù hợp. Chờ tiến trình dừng sạch và flush WAL trước khi thay binary. Giữ bản binary cũ và bản cấu hình đã chụp.

Với systemd, xác minh `TimeoutStopSec` đủ dài cho thời gian shutdown thực tế. Với Kubernetes, `terminationGracePeriodSeconds` phải dài hơn thời gian flush WAL quan sát được; không để orchestrator gửi SIGKILL trước khi server hoàn tất shutdown.

### Bước 8 — Khởi động, xác minh và mở traffic

- Xác nhận version mới trên đúng node.
- Xem log migration/startup.
- Kiểm tra health/readiness.
- Với cluster, xác nhận mọi node có version và trạng thái đúng.
- Chạy write/query smoke test.
- Chỉ mở lại traffic đầy đủ sau khi đạt go criteria.

## 6. Nâng cấp InfluxDB OSS 1.x

### 6.1. Nâng cấp trong dòng 1.x

Hướng dẫn OSS 1.11.x yêu cầu tải và cài binary đích, sau đó chuyển các tùy chỉnh từ file cấu hình cũ sang cấu hình của phiên bản mới. Không nên thay file cấu hình mới bằng nguyên file cũ mà không rà các option đã đổi tên, bỏ hoặc thêm.

Ví dụ quy trình ở mức vận hành:

1. Ghi version bằng `influxd version`.
2. Backup database và metadata.
3. Sao lưu influxdb.conf, environment variables và service definition.
4. Đọc release notes của phiên bản đích.
5. Dừng dịch vụ sạch.
6. Cài binary mới và migrate cấu hình.
7. Khởi động, kiểm tra log và query đại diện.
8. Chỉ mở lại client sau khi xác minh.

### 6.2. Lựa chọn index inmem hay TSI ở 1.11.x

InfluxDB 1.11.x hỗ trợ:

- `inmem`: index trong RAM, giữ khả năng tương thích cũ và phù hợp dataset nhỏ khi RAM không phải nút thắt.
- `tsi1`: Time Series Index, được khuyến nghị cho phần lớn production và dataset cardinality cao.

Việc nâng binary lên 1.11.x không tự động đồng nghĩa index đã được chuyển sang TSI. Nếu quyết định chuyển index, làm theo quy trình riêng sau khi backup:

1. Trong `[data]`, đặt `index-version = "tsi1"`, hoặc đặt environment variable `INFLUXDB_DATA_INDEX_VERSION=tsi1`.
2. Xác định shard index directories theo đúng data directory.
3. Xóa các thư mục index cũ theo hướng dẫn chuyển đổi chính thức.
4. Chạy `influx_inspect buildtsi` bằng user chạy InfluxDB hoặc bảo đảm ownership/permission phù hợp.
5. Khởi động lại dịch vụ và theo dõi thời gian rebuild, RAM, query latency và log.

Không xóa shard index directories chỉ để “dọn dữ liệu”. Đây là bước trong quy trình chuyển index sang TSI và phải có backup, change window cùng kế hoạch kiểm tra.

### 6.3. Khả năng downgrade của InfluxDB 1.x

Tài liệu OSS 1.x cảnh báo có các thay đổi phá vỡ tương thích giữa phiên bản. Ví dụ, không thể downgrade từ InfluxDB 1.3 trở lên về phiên bản trước 1.3 theo quy trình downgrade thông thường.

Vì vậy:

- Không lập kế hoạch rollback bằng cách chỉ cài binary 1.x cũ.
- Kiểm tra release notes của cả phiên bản nguồn và phiên bản muốn quay lại.
- Giữ bản backup có thể restore với phiên bản đích.
- Nếu cần chuyển từ inmem sang TSI, ghi rõ index type và cách rebuild trong rollback plan.

Với InfluxDB Enterprise cluster, phải theo upgrade guide của Enterprise và thứ tự meta/data node tương ứng; không áp dụng runbook OSS standalone cho cluster.

## 7. Nâng cấp InfluxDB OSS 2.x

### 7.1. Nâng cấp minor version trong dòng 2.x

Ví dụ nâng InfluxDB OSS 2.x lên 2.10:

1. Ghi version và cấu hình hiện tại.
2. Backup data engine và metadata store.
3. Kiểm tra client, Flux scripts, tasks, API và plugin.
4. Dừng dịch vụ sạch.
5. Cài binary/image phiên bản đích đã pin.
6. Khởi động và theo dõi migration log.
7. Xác minh `/health`, `/ready`, write, query, task và dashboard.

Nếu đang chạy Docker, pin tag cụ thể như `influxdb:2.10.1` thay vì dùng tag trôi nổi. Giữ nguyên volume mount và đường dẫn BoltDB/engine đã kiểm tra.

### 7.2. Token hashing từ InfluxDB 2.9.0

Đây là một điểm tương thích bảo mật có ảnh hưởng trực tiếp tới rollback.

- InfluxDB 2.8.x có hỗ trợ token hashing nhưng mặc định tắt.
- InfluxDB 2.9.0 trở lên bật token hashing mặc định.
- Khi 2.9.0 khởi động với hashing, các token plaintext cũ được chuyển thành hash.
- Sau khi chuyển đổi, chuỗi token gốc không thể khôi phục từ metadata store.

Trước lần khởi động 2.9.0 đầu tiên:

1. Xuất/ghi nhận các token plaintext còn cần dùng, đặc biệt operator token.
2. Kiểm tra secret store, Telegraf, Grafana, automation và backup restore procedure.
3. Nếu có yêu cầu downgrade về 2.7.x hoặc cũ hơn, quyết định rõ có tắt hashing trước khi migration hay không.
4. Ghi lại quyết định này trong change record.

Nếu cần giữ khả năng downgrade xuống 2.7 hoặc cũ hơn, tài liệu cho phép opt out bằng:

```bash
influxd --use-hashed-tokens=false
```

Hoặc cấu hình `INFLUXD_USE_HASHED_TOKENS=false`. Việc tắt hashing sau khi token đã được hash không khôi phục plaintext token đã mất.

Backup từ instance đã bật token hashing không chứa plaintext operator token. Khi restore full backup bằng CLI 2.8.0 trở lên, truyền operator token đã lưu bằng option `--operator-token`; nếu thiếu, CLI không thể xác thực các request sau restore.

Nếu hashing đã chạy và downgrade về 2.7 trở xuống, schema downgrade có thể xóa các token đã hash. Khi đó cần tạo lại token và cập nhật client/secret. Không coi đây là rollback trong suốt.

### 7.3. Downgrade trong dòng 2.x

InfluxDB 2.10 có lệnh `influxd downgrade` để chuyển metadata schema về phiên bản 2.x cũ hơn. Ví dụ tài liệu:

```bash
influxd downgrade 2.0
```

Lệnh này phải được chạy bằng binary mới trước khi cài binary cũ. Sau đó cài phiên bản đích cũ hơn và khởi động.

Metadata store BoltDB không được bảo đảm tương thích ngược tự động. Nếu binary cũ mở metadata đã migrate sang schema mới, server có thể lỗi migration khi startup. Lệnh downgrade chỉ giải quyết schema metadata theo quy trình được hỗ trợ; không thay thế backup đầy đủ và không bảo đảm mọi thay đổi dữ liệu/API có thể đảo ngược.

Nếu cần rollback, ưu tiên restore backup pre-upgrade vào data path cô lập, xác minh rồi mới chuyển traffic.

## 8. Chuyển từ InfluxDB 1.x sang 2.x là migration

InfluxDB 1.x dùng database và retention policy; InfluxDB 2.x dùng organization và bucket. Dùng công cụ `influxd upgrade` theo hướng dẫn migration, không coi đây là minor binary upgrade.

Ví dụ dạng lệnh:

```bash
influxd upgrade \
  --config-file /etc/influxdb/influxdb.conf \
  --engine-path /var/lib/influxdb2/engine \
  --bolt-path /var/lib/influxdb2/influxd.bolt \
  --org telemetry \
  --bucket primary
```

Đường dẫn và tên organization/bucket phải thay bằng cấu hình thực tế. Trước khi chạy:

- Backup đầy đủ InfluxDB 1.x.
- Xác nhận database và retention policy cần chuyển.
- Xác định cách ánh xạ database/retention policy sang bucket.
- Kiểm tra các continuous query và cách chuyển sang task/Flux nếu cần.
- Rà các option v1 không còn hỗ trợ; công cụ có thể báo các option không được chuyển.
- Thử migration trên bản restore staging.
- Xác nhận query và ứng dụng sau khi chuyển.

Không xóa hoặc ghi đè instance v1 gốc ngay sau khi migration. Giữ bản nguồn ở trạng thái cô lập/read-only theo kế hoạch cho đến khi xác nhận dữ liệu và workload trên v2 đạt yêu cầu.

## 9. InfluxDB 3 Core và Enterprise: nâng cấp theo catalog/data format

InfluxDB 3 dùng DataFusion và Parquet/object storage, có các ranh giới catalog mà binary cũ không thể đọc sau khi migration.

### 9.1. Xác minh version và release notes

Dùng:

```bash
influxdb3 --version
```

Trước khi nâng cấp, kiểm tra release notes của mọi bản từ nguồn đến đích. Đặc biệt tìm catalog format, feature level, storage engine, query behavior, WAL, metrics và node mode.

### 9.2. Ranh giới một chiều khi nâng lên 3.10

Lần đầu khởi động InfluxDB 3.10, server tự migrate catalog on-disk từ format v2 sang v3. Binary 3.9.x trở xuống không đọc được catalog mới và không thể khởi động trên cùng catalog đó.

Backup catalog trước nâng cấp phải đúng phiên bản nguồn:

| Phiên bản nguồn | Catalog paths cần backup trước khi nâng 3.10 |
|---|---|
| 3.4.0 trở lên | `{prefix}/catalog/v2/logs/` và `{prefix}/catalog/v2/snapshot` |
| Trước 3.4.0 | `{prefix}/catalogs/` và `{prefix}/_catalog_checkpoint` |

Trên cluster 3.4.0 trở lên, các path `catalogs/` và `_catalog_checkpoint` có thể còn sót lại từ catalog cũ; chúng không phải nguồn rollback hợp lệ cho catalog hiện tại. Không chọn backup path dựa trên việc “thư mục nào đang tồn tại”; chọn theo phiên bản nguồn và hướng dẫn tương ứng.

Nếu cluster đã dùng upgraded storage engine, dữ liệu ghi ở định dạng file `.pt` cũng không đọc được bởi binary 3.9.x. Do đó, ngoài catalog backup, phải có kế hoạch tương thích cho dữ liệu storage engine và thử restore đầy đủ trên môi trường cô lập.

### 9.3. Ranh giới một chiều khi nâng lên 3.12

InfluxDB 3.12 thêm catalog record type mà binary 3.11.x không đọc được. Khi feature level được commit, binary 3.11.x sẽ từ chối mở catalog.

- Với một node, feature level được commit khi lần đầu khởi động 3.12.
- Với cluster, feature level được commit khi mọi node đang chạy đều đã ở 3.12.
- Thay đổi áp dụng dù workload không sử dụng feature mới.

Trước nâng cấp 3.12, backup toàn bộ `{prefix}/catalog/`, bao gồm catalog snapshot và logs dưới `catalog/v3/`. Khôi phục catalog backup đúng thời điểm là điều kiện quay lại 3.11.x.

Không bắt đầu nâng cấp nếu chưa có catalog backup được xác minh và runbook restore đã diễn tập.

### 9.4. Thay đổi hành vi cần rà soát ở 3.12

Ngoài catalog compatibility, InfluxDB 3.12 có thay đổi mặc định có thể ảnh hưởng production:

| Thay đổi | Ảnh hưởng cần kiểm tra |
|---|---|
| `--max-concurrent-queries` có giới hạn hữu hạn | Query vượt limit chờ slot thay vì chạy ngay; p95 latency và queue có thể thay đổi |
| `--wal-max-buffered-writes` được thực thi | Khi WAL buffer đầy, write có thể trả HTTP 429 cho đến khi buffer drain |
| HTTP và gRPC request metrics tách riêng | Dashboard cộng hai họ metric cũ có thể hiển thị thấp hơn sau nâng cấp |
| Labels path/method_path dùng route template | Panel filter theo URL literal cần chỉnh |
| Upgraded storage engine áp hard limit file cache | Query vượt budget có thể lỗi thay vì dùng thêm memory |
| Node không có query mode từ chối data query | Endpoint route phải gửi query tới đúng node mode |

Đây là lý do phải test không chỉ server startup mà cả client retry, alert, query concurrency và dashboard monitoring sau nâng cấp.

### 9.5. Storage engine upgrade là một migration riêng

Trong InfluxDB 3 Enterprise, upgraded storage engine là mặc định cho cluster mới từ các release hiện hành. Cluster Parquet cũ vẫn ở Parquet cho đến khi chạy quy trình storage engine upgrade bằng `--upgrade-pacha-tree`.

Phân biệt:

- Nâng binary lên phiên bản mới.
- Chuyển catalog format.
- Chuyển storage engine từ Parquet sang upgraded storage engine.

Đây là các thay đổi riêng, có rủi ro và điều kiện rollback khác nhau. Không thêm `--upgrade-pacha-tree` vào lệnh upgrade thường ngày nếu change plan không bao gồm storage migration. Khi catalog đã chuyển sang upgraded/migrating mode, cluster phải tiếp tục chạy upgraded storage engine theo persisted mode; không thể quay lại bằng cách chỉ đổi binary hoặc bỏ flag.


## 10. Rolling upgrade InfluxDB 3 Enterprise cluster

### 10.1. Từ 3.10 trở lên: thứ tự node

Khi nâng từ 3.10 trở lên, tài liệu khuyến nghị nâng node đọc output của node khác trước node ghi output đó:

1. Query nodes.
2. Process nodes.
3. Compactor nodes.
4. Ingest nodes.

Trong mỗi mode, nâng từng node một để các node còn lại tiếp tục phục vụ. Nếu một node chạy ingest cùng query hoặc process, node đó vừa đọc vừa ghi file; nâng các node kết hợp này liền nhau hoặc dừng cùng nhau khi release notes thông báo thay đổi file format.

### 10.2. Từ 3.9 trở xuống lên 3.10 trở lên: không rolling

Đây là trường hợp đặc biệt. Nâng lên 3.10 sẽ migrate catalog và binary 3.9 trở xuống không đọc được catalog mới.

Quy trình:

1. Backup catalog và dữ liệu theo hướng dẫn nguồn.
2. Dừng toàn bộ node cluster.
3. Cài phiên bản đích trên tất cả node.
4. Giữ nguyên cluster ID và node ID.
5. Khởi động cluster theo runbook upgrade của release.
6. Xác minh mọi node và catalog trước khi mở traffic.

Không nâng một node trước rồi để node cũ tiếp tục chạy khi catalog đã migrate. Đây không phải đường rolling upgrade an toàn.

### 10.3. Helm và StatefulSet

Helm chart InfluxDB 3 Enterprise dùng một image tag chung cho chart, trong khi các mode chạy trên StatefulSet riêng. Một lệnh `helm upgrade` thông thường có thể rollout tất cả mode cùng lúc và không tự bảo đảm thứ tự khuyến nghị.

Dùng `updateStrategy.rollingUpdate.partition` để giữ các StatefulSet chưa đến lượt, sau đó mở từng mode theo thứ tự. Chờ rollout status và health của từng nhóm trước khi chuyển sang nhóm tiếp theo.

Các lưu ý quan trọng:

- Dùng StatefulSet để giữ pod identity ổn định.
- Duy trì cùng node ID khi restart node hiện hữu.
- Không chạy `influxdb3 remove node` trong playbook upgrade; remove node xóa catalog entry và object-store files.
- Tăng `terminationGracePeriodSeconds` cao hơn thời gian shutdown/flush WAL thực tế.
- Với systemd, đặt `TimeoutStopSec` đủ dài; tài liệu minh họa `300` giây, nhưng phải đo theo workload.
- Xác minh từng node healthy trước khi nâng node tiếp theo.

### 10.4. Helm rollback không đảo ngược catalog migration

`helm rollback` chỉ quay lại image tag/release configuration. Nó không đảo ngược catalog migration đã được binary mới thực hiện. Nếu catalog đã chuyển sang format mà binary cũ không đọc được, các pod quay về image cũ có thể crash-loop.

Khi rollback qua ranh giới catalog một chiều, phải restore catalog objects từ backup trước nâng cấp và khôi phục data/storage state tương thích. Không coi helm rollback là phương án phục hồi catalog.

## 11. Nâng cấp InfluxDB 3 Core lên Enterprise

InfluxDB 3 Core và Enterprise có dữ liệu/plugin tương thích; tài liệu cho phép nâng cấp mà không cần data migration. Tuy nhiên, đây là chuyển edition và có thay đổi catalog.

Trước khi nâng:

1. Backup data directory.
2. Ghi lại `--data-dir`, `--object-store`, `--plugin-dir` và các startup options.
3. Ghi lại token, plugin, trigger và cấu hình service.
4. Cài Enterprise theo quy trình chính thức và dùng đúng data/config đã chuẩn bị.
5. Kiểm tra catalog, plugin và query sau upgrade.

**Downgrade từ Enterprise về Core không được hỗ trợ.** Enterprise tạo catalog changes không tương thích với Core. Nếu cần quay lại Core, phải restore backup được tạo trước khi nâng edition. Không chỉ cài lại binary Core trên data directory đã được Enterprise migrate.

## 12. Migration từ InfluxDB 2.x sang InfluxDB 3

Không dùng quy trình thay binary của v2 để “upgrade tại chỗ” lên v3. Đây là migration workload/data và cần đánh giá riêng.

### 12.1. Chọn lý do migration

InfluxDB 2 OSS vẫn phù hợp nếu workload cần Flux và các tính năng v2 hiện tại. Chỉ nên chuyển sang v3 khi có nhu cầu cụ thể như SQL, object storage, cardinality behavior, Processing Engine hoặc HA/multi-node của Enterprise.

Không cần migrate chỉ vì có phiên bản mới hơn.

### 12.2. Kiểm tra query và API

- Chuyển Flux scripts sang SQL hoặc InfluxQL; Flux không được hỗ trợ chính thức trên InfluxDB 3.
- Kiểm tra `/api/v2/write` nếu dùng v2 client.
- Kiểm tra database/bucket mapping và authentication.
- Xác nhận schema, tag/field naming và retention behavior.
- Test query output, timezone, null/missing values và aggregate semantics.

### 12.3. Chạy migration theo giai đoạn

Một quy trình an toàn:

1. Chụp inventory của organization, bucket, token, task và query.
2. Backup dữ liệu nguồn.
3. Chuẩn bị InfluxDB 3 target và schema.
4. Thử chuyển một dataset nhỏ.
5. So sánh record count, time range, tag/field và kết quả query.
6. Chuyển workload theo từng nhóm ứng dụng.
7. Duy trì nguồn cũ trong thời gian đối soát.
8. Cutover client sau khi xác nhận write/query.
9. Có phương án quay lại endpoint cũ và replay dữ liệu phát sinh.

Compatibility API giảm công sức sửa client, nhưng không tự động migrate task, dashboard, authorization hoặc query language.

## 13. Kế hoạch rollback theo từng thế hệ

Rollback phải chỉ rõ điều kiện, nguồn backup và thứ tự thao tác.

| Nguồn/đích | Rủi ro chính | Điều kiện quay lui |
|---|---|---|
| InfluxDB 1.x minor | Config/index changes; một số downgrade boundary không hỗ trợ | Backup restore tương thích; kiểm tra release notes; từ 1.3+ không downgrade về trước 1.3 theo hướng dẫn |
| InfluxDB 1.11 inmem → TSI | Shard index directories được rebuild | Giữ backup và biết cách quay về index type; không chỉ đổi binary |
| InfluxDB 2.x minor | BoltDB metadata schema migration | Dùng `influxd downgrade` khi được hỗ trợ hoặc restore full pre-upgrade backup |
| InfluxDB 2.9 token hashing | Plaintext token mất; downgrade <=2.7 có thể xóa token | Lưu token trước khi hash; nếu hashing đã chạy, chuẩn bị tạo token mới |
| InfluxDB 3.10 | Catalog v2 → v3; binary <=3.9 không đọc catalog mới | Backup catalog đúng path theo phiên bản nguồn và restore cả storage artifacts tương thích |
| InfluxDB 3.12 | Feature-level record không đọc được bởi 3.11 | Backup toàn bộ catalog trước upgrade; restore catalog để quay lại |
| InfluxDB 3 Core → Enterprise | Catalog Enterprise không tương thích Core | Restore backup trước khi upgrade edition |
| InfluxDB 3 Enterprise storage-engine upgrade | File format và persisted storage mode thay đổi | Có backup data/catalog và quy trình rollback đã thử; không chỉ hạ binary |

### 13.1. Quy trình rollback tổng quát

Khi quyết định rollback:

1. Dừng hoặc drain traffic ghi vào instance mới.
2. Ghi nhận thời điểm cutover và dữ liệu phát sinh sau nâng cấp.
3. Giữ log, metric và bản data directory/object-store state sau lỗi để điều tra.
4. Cô lập instance mới để tránh ghi tiếp.
5. Khôi phục backup trước upgrade vào target cô lập hoặc đường dẫn dữ liệu riêng.
6. Cài binary/edition nguồn tương thích với backup.
7. Khôi phục metadata/catalog/checkpoint đúng phiên bản.
8. Khởi động trên mạng cô lập và xác minh health, data, query, auth.
9. Quyết định cách replay dữ liệu được ghi sau thời điểm backup.
10. Chuyển client/load balancer về endpoint đã phục hồi.
11. Theo dõi write errors, query latency, data gap và alert.

Không chạy đồng thời hai instance cùng nhận write cho một workload nếu chưa có cơ chế chống split-brain và reconciliation. Nếu không thể replay các write sau cutover, RPO thực tế phải được công bố rõ.

### 13.2. Rollback không phải là “copy file cũ đè lên file mới”

Không copy một vài file TSM, Parquet, BoltDB hoặc catalog lên instance đang chạy. Metadata và data files phải cùng một snapshot/version. Dùng quy trình restore chính thức và đúng data path; giữ nguyên bản gốc để có thể điều tra nếu restore thất bại.

## 14. Runbook nâng cấp có kiểm soát

Mẫu dưới đây có thể dùng làm change plan cho một node hoặc một cụm, sau khi thay bằng hướng dẫn cụ thể của phiên bản.

### Trước change

- [ ] Xác định source/target version, edition và topology.
- [ ] Đọc release notes và upgrade guide.
- [ ] Xác định catalog/metadata/storage migrations.
- [ ] Chốt backup và restore test.
- [ ] Lưu cấu hình, secrets, token và startup flags.
- [ ] Kiểm tra client, Telegraf, Grafana, Kapacitor, tasks và query.
- [ ] Test trên staging.
- [ ] Đặt SLO, go/no-go và rollback owner.
- [ ] Thông báo change window và chuẩn bị traffic drain.

### Trong change

- [ ] Ghi lại version cuối trước upgrade.
- [ ] Drain hoặc buffer write.
- [ ] Dừng sạch và chờ WAL flush.
- [ ] Cài binary/image đích đã pin.
- [ ] Giữ data path, metadata path, node ID và cluster ID đúng.
- [ ] Khởi động theo thứ tự được hỗ trợ.
- [ ] Theo dõi startup log và migration progress.
- [ ] Kiểm tra health/readiness.
- [ ] Chạy write/query smoke tests.
- [ ] Chỉ mở traffic khi mọi gate PASS.

### Sau change

- [ ] Xác nhận version trên mọi node.
- [ ] Kiểm tra database/bucket, retention và schema.
- [ ] Kiểm tra query đại diện và dữ liệu mới.
- [ ] Kiểm tra token/auth/TLS.
- [ ] Kiểm tra Telegraf write success và task/alert.
- [ ] Kiểm tra metrics/log dashboard.
- [ ] So sánh p95/p99 latency, ingest rate và error rate.
- [ ] Theo dõi compaction/WAL/object store.
- [ ] Giữ backup trước upgrade đến hết rollback window.
- [ ] Ghi kết quả và đóng change.

## 15. Ví dụ thực hành: nâng InfluxDB 2.8 lên 2.10

Giả sử một máy chủ đang chạy InfluxDB OSS 2.8, dùng Flux tasks và Telegraf. Nhóm vận hành muốn nâng lên 2.10.

### 15.1. Đánh giá trước khi nâng

- Ghi version và vị trí engine/BoltDB.
- Backup full và thử restore vào staging.
- Kiểm tra Flux scripts, tasks và client library.
- Lập danh sách token plaintext cần giữ.
- Xác định có dự định downgrade về 2.7 trở xuống không.

Nếu target 2.10 đi qua 2.9 token hashing, phải quyết định token hashing trước lần khởi động phiên bản có hashing mặc định. Nếu cần bảo toàn khả năng downgrade về <=2.7, giữ hashing disabled trước migration; nếu bật hashing, chuẩn bị tạo token mới nếu quay về <=2.7.

### 15.2. Thực hiện nâng cấp

Ví dụ với Docker, pin image cụ thể:

```yaml
services:
  influxdb:
    image: influxdb:2.10.1
    volumes:
      - influxdb-data:/var/lib/influxdb2
```

Giữ nguyên volume mount và mọi biến môi trường/cấu hình hiện hữu. Dừng container sạch, cập nhật image, khởi động và kiểm tra log migration.

### 15.3. Xác minh

- `/health` và `/ready` trả trạng thái mong đợi.
- Telegraf ghi được dữ liệu mới.
- Flux task chạy thành công.
- Dashboard đọc đúng dữ liệu cũ và mới.
- Token được dùng bởi ứng dụng vẫn xác thực.
- Backup restore test theo đúng target version thành công.

### 15.4. Nếu cần quay lui

Nếu metadata schema đã migrate, dùng quy trình downgrade được hỗ trợ bằng binary mới trước khi thay binary cũ, hoặc restore full backup pre-upgrade. Nếu token hashing đã chạy và target rollback là <=2.7, chuẩn bị tạo lại token và cập nhật client; không kỳ vọng token cũ tự xuất hiện lại.

## 16. Ví dụ thực hành: nâng InfluxDB 3 Enterprise 3.11 lên 3.12

Giả sử cluster có query, process, compactor và ingest nodes. Đây là nâng cấp có catalog feature-level boundary.

### 16.1. Trước nâng cấp

1. Xác nhận version trên từng node.
2. Đọc release notes 3.12.
3. Backup toàn bộ catalog dưới `{prefix}/catalog/`, gồm snapshot và logs trong `catalog/v3/`.
4. Backup dữ liệu/object-store state theo chính sách DR.
5. Ghi lại query concurrency, WAL buffer, HTTP/gRPC metrics và labels hiện tại.
6. Kiểm tra node mode, node ID và cluster ID.
7. Xác minh rollback bằng cách restore backup trong môi trường staging.

### 16.2. Rolling upgrade từ 3.10 trở lên

Thứ tự:

1. Query nodes.
2. Process nodes.
3. Compactor nodes.
4. Ingest nodes.

Nâng một node trong mỗi nhóm, chờ node healthy và xác nhận nó re-register với node ID cũ trước khi tiếp tục. Với Helm, điều khiển StatefulSet partitions để rollout đúng thứ tự; không dùng một lệnh helm upgrade đơn giản nếu nó sẽ cập nhật tất cả mode đồng thời.

### 16.3. Xác minh sau upgrade

- Mọi node chạy 3.12 và báo running.
- Catalog feature level đã commit.
- Query/ingest hoạt động.
- Client xử lý 429 nếu WAL buffer limit bị chạm.
- Dashboard đã cập nhật query concurrency và metric labels.
- Query latency/queue và write rate nằm trong ngưỡng.
- Processing Engine plugins và compaction hoạt động theo cấu hình.

### 16.4. Điều kiện quay lui

Sau khi catalog feature level 3.12 đã commit, binary 3.11 không mở được catalog. Helm rollback image tag không đủ. Muốn quay lại 3.11 phải restore catalog backup trước nâng cấp và khôi phục trạng thái dữ liệu tương thích. Nếu không có backup catalog đã xác minh, không được coi rollback 3.11 là khả thi.

## 17. Những lỗi nâng cấp thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Binary cũ không khởi động sau upgrade | Metadata/catalog đã migrate sang schema mới | Restore metadata/catalog backup tương thích |
| InfluxDB 1.11 tăng thời gian startup | TSI index rebuild hoặc permission sai | Kiểm tra buildtsi, shard index và ownership |
| Client mất token sau downgrade v2 | Token hashing và schema downgrade | Tạo lại token, cập nhật secret store/client |
| Query Flux lỗi trên v3 | Flux không được hỗ trợ chính thức | Chuyển query sang SQL/InfluxQL |
| 1.x database/RP không xuất hiện như mong đợi ở v2 | Migration mapping sang bucket hoặc option không hỗ trợ | Kiểm tra log influxd upgrade và mapping |
| v3.10 node cũ crash sau node mới | Catalog đã migrate một chiều | Nâng tất cả node theo quy trình stop-all/start-all |
| v3 cluster node không re-register | Node ID thay đổi khi restart | Giữ stable node ID, dùng StatefulSet |
| WAL replay kéo dài | Node bị SIGKILL trước khi flush WAL | Tăng termination grace/TimeoutStopSec |
| Helm rollback vẫn crash-loop | Image tag quay lại nhưng catalog không quay lại | Restore catalog backup tương ứng |
| Dashboard metrics giảm sau v3.12 | HTTP/gRPC metric families đã tách | Cập nhật PromQL/dashboard và labels |
| Write trả 429 sau v3.12 | WAL buffer limit nay được thực thi | Kiểm tra backpressure, buffer drain và client retry |
| Query chờ lâu sau v3.12 | max-concurrent-queries có default hữu hạn | Benchmark và điều chỉnh concurrency theo workload |

## 18. Checklist production cuối cùng

### Tương thích

- [ ] Đã xác định chính xác source và target version.
- [ ] Đã đọc release notes của mọi phiên bản liên quan.
- [ ] Đã kiểm tra data format, metadata schema và catalog migration.
- [ ] Đã kiểm tra API, query language, client và Telegraf.
- [ ] Đã kiểm tra token, auth, TLS, role và secret.
- [ ] Đã kiểm tra task, CQ, Kapacitor và Processing Engine plugin.
- [ ] Đã xác định các thay đổi default và metrics/alert.

### Backup và rollback

- [ ] Có backup dữ liệu và metadata trước upgrade.
- [ ] Backup được kiểm tra checksum và restore trên staging.
- [ ] Catalog backup đúng path theo phiên bản nguồn nếu dùng InfluxDB 3.
- [ ] Đã xác định binary cũ có thể đọc metadata/data format sau upgrade hay không.
- [ ] Có rollback owner và điều kiện go/no-go.
- [ ] Có phương án replay dữ liệu ghi sau thời điểm backup.
- [ ] Không phụ thuộc vào helm rollback để đảo catalog migration.
- [ ] Backup trước upgrade được giữ trong toàn bộ rollback window.

### Triển khai

- [ ] Có change window và thông báo client owner.
- [ ] Write/query load được drain hoặc buffer khi cần.
- [ ] Shutdown sạch và WAL flush hoàn tất.
- [ ] Image/binary được pin phiên bản cụ thể.
- [ ] Config, volume, node ID và cluster ID được giữ đúng.
- [ ] Cluster được nâng theo thứ tự mode phù hợp.
- [ ] Health/readiness và smoke tests PASS.

### Sau nâng cấp

- [ ] Version đúng trên mọi node.
- [ ] Dữ liệu cũ và dữ liệu mới truy vấn được.
- [ ] Telegraf/app ghi thành công.
- [ ] Dashboard, task và alert hoạt động.
- [ ] Latency, throughput, errors và resource usage nằm trong ngưỡng.
- [ ] Log không có migration/compatibility error.
- [ ] RPO/RTO và change outcome được ghi nhận.

## 19. Phạm vi phiên bản và mốc tương thích quan trọng

| Phiên bản/mốc | Điều cần nhớ |
|---|---|
| InfluxDB 1.3+ | Tài liệu OSS cảnh báo không downgrade về phiên bản trước 1.3 theo quy trình downgrade thông thường |
| InfluxDB 1.11.x | Có inmem và TSI; TSI được khuyến nghị cho high-cardinality; chuyển index cần buildtsi |
| InfluxDB 2.8.x | Token hashing có sẵn nhưng mặc định tắt |
| InfluxDB 2.9.0+ | Token hashing mặc định bật; lưu plaintext token trước khi startup nếu cần |
| InfluxDB 2.10 | Minor upgrade từ 2.x; downgrade metadata bằng influxd downgrade theo hướng dẫn |
| InfluxDB 1.x → 2.10 | Dùng influxd upgrade; đây là migration database/RP sang bucket |
| InfluxDB 3.10 | Catalog v2→v3; binary 3.9.x và cũ hơn không đọc catalog mới |
| InfluxDB 3.11+ | Upgraded storage engine mặc định cho cluster mới; cluster Parquet cũ chỉ chuyển khi chạy storage-engine upgrade |
| InfluxDB 3.12 | Catalog record/feature level không tương thích với 3.11.x; backup catalog trước upgrade |
| InfluxDB 3 Enterprise multi-node | Rolling upgrade phụ thuộc phiên bản; từ 3.10+ nâng query, process, compactor, ingest |

Các mốc trên là các ranh giới được tài liệu InfluxData nêu rõ; không thay thế ma trận tương thích của release đích. Luôn kiểm tra bản patch/build cụ thể và cấu hình thực tế trước khi nâng production.

## 20. Kết luận

Nâng cấp InfluxDB an toàn bắt đầu từ inventory, release notes, compatibility matrix và backup đã restore-test. Nâng binary trong cùng thế hệ khác với migration giữa các thế hệ; thay edition hoặc storage engine lại có các ranh giới riêng. Không được coi việc cài binary cũ hay chạy helm rollback là kế hoạch quay lui đầy đủ.

Các mốc cần đặc biệt chú ý là TSI rebuild ở InfluxDB 1.11, token hashing mặc định từ InfluxDB 2.9, catalog migration một chiều ở InfluxDB 3.10 và catalog feature level của 3.12. Với Enterprise cluster, phải chọn đúng đường rolling upgrade và thứ tự node; nếu nâng qua catalog boundary không hỗ trợ mixed-version, phải dừng và nâng toàn bộ node theo quy trình. Chỉ hoàn tất change khi dữ liệu, query, write, auth, dashboard, alert và rollback readiness đều được xác minh.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1 — Upgrade to InfluxDB 1.11.x, config migration, TSI and downgrade limitations: https://docs.influxdata.com/influxdb/v1/administration/upgrading/
2. InfluxDB OSS 1 — Release notes and compatibility: https://docs.influxdata.com/influxdb/v1/about_the_project/release-notes/
3. InfluxDB OSS 2 — Upgrade InfluxDB and migration paths: https://docs.influxdata.com/influxdb/v2/install/upgrade/
4. InfluxDB OSS 2 — Upgrade from 2.x to 2.10: https://docs.influxdata.com/influxdb/v2/install/upgrade/v2-to-v2/
5. InfluxDB OSS 2 — influxd upgrade from v1 to v2: https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/upgrade/
6. InfluxDB OSS 2 — Downgrade and metadata schema procedure: https://docs.influxdata.com/influxdb/v2/upgrade/downgrade/
7. InfluxDB OSS 2 — API token hashing and downgrade considerations: https://docs.influxdata.com/influxdb/v2/admin/tokens/
8. InfluxDB 3 Core — Upgrade guide and catalog compatibility: https://docs.influxdata.com/influxdb3/core/admin/upgrade/
9. InfluxDB 3 Enterprise — Upgrade guide, mixed-version clusters and rolling upgrade order: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/
10. InfluxDB 3 Core — Release notes and catalog/storage-engine changes: https://docs.influxdata.com/influxdb3/core/release-notes/
11. InfluxDB 3 Enterprise — Release notes and storage engine upgrade: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
12. InfluxDB 3 Enterprise — Upgrade from Core and downgrade limitation: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/
13. InfluxDB 3 — Product selection and migration decision guide: https://docs.influxdata.com/influxdb3/which-influxdb-3/
14. InfluxDB 3 Enterprise — Compatibility APIs for v1/v2 clients: https://docs.influxdata.com/influxdb3/enterprise/get-started/migrate-from-influxdb-v1-v2/
