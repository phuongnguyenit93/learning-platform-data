# Sao lưu trước thay đổi lưu trữ và chuẩn bị phương án quay lui

## 1. Bài toán thực tế: một thay đổi lưu trữ có thể phá cả lịch sử metrics

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập time series từ exporters qua scrape/service discovery/relabeling, ghi vào **TSDB**, tính PromQL/recording/alerting rules, hiển thị bằng Grafana và có thể gửi dữ liệu sang remote storage. Khi sửa retention, đường dẫn TSDB, PVC/StorageClass, WAL, cấu hình compaction hoặc nâng phiên bản server, rủi ro không chỉ là Pod không khởi động: **những mẫu lịch sử đã bị xóa có thể không thể được tạo lại**.

Ví dụ ngày triển khai, kỹ sư đổi retention từ 30 ngày xuống 7 ngày để giảm chi phí, sau đó phát hiện hệ thống kiểm toán vẫn cần 30 ngày metrics. Rollback YAML về 30 ngày **không tự tái tạo** 23 ngày dữ liệu đã được retention xóa. Tình huống khác: di chuyển data directory bằng cách copy trong lúc Prometheus ghi WAL; dữ liệu có thể không nhất quán hoặc thiếu phần head, dù thư mục mới có các block files hợp lệ.

**Nguyên tắc trọng tâm:** trước một thay đổi có khả năng xóa, chuyển đổi hoặc làm mất quyền truy cập dữ liệu, phải chuẩn bị **bản sao có thể khôi phục và đã được kiểm thử**, cùng một **rollback plan xác định rõ phục hồi service, phục hồi dữ liệu và giới hạn RPO/RTO**.

### Sau bài học, người học có thể

1. Phân biệt snapshot TSDB, backup ngoại vi, VolumeSnapshot, bản sao offline và remote storage.
2. Giải thích dữ liệu trong blocks, head, WAL, chunks_head và ảnh hưởng của compaction/retention.
3. Lập risk assessment cho đổi retention, tăng/migrate PVC, thay `--storage.tsdb.path` và upgrade Prometheus.
4. Chọn backup method và consistency strategy cho từng failure domain.
5. Thu thập bằng chứng backup: time range, manifest, checksum, tool/version và restore test.
6. Thực hành phục hồi trên **staging với data directory mới**, không sửa TSDB đang chạy.
7. Soạn runbook rollback với RPO/RTO, stop conditions, owner, quyền và data validation.
8. Giải thích tại sao rollback cấu hình không tương đương khôi phục dữ liệu lịch sử.

> **Phạm vi an toàn:** Ví dụ CLI/YAML chỉ áp dụng cho **lab/staging được cấp quyền**, trừ các lệnh đọc trạng thái. Không tự bật Prometheus Admin API trên production, xóa/chuyển WAL/blocks, đổi PVC/StatefulSet/retention hay chạy restore vào volume đang được Prometheus sử dụng. Phải có change approval và backup off-volume trước thao tác lưu trữ thật.

## 2. Sơ đồ ranh giới dữ liệu và backup

```mermaid
flowchart LR
  E["Exporter / OTLP source"] --> P["Prometheus server"]
  P -->|"append"| H["Head + WAL + chunks_head"]
  H -->|"compaction"| B["TSDB immutable blocks"]
  P -->|"Remote Write"| R["Remote backend"]
  B -->|"TSDB snapshot"| S["Snapshot directory"]
  H -->|"head materialization (nếu chọn)"| S
  S -->|"verified transfer"| O["Off-volume, encrypted backup"]
  O -->|"restore into NEW TSDB directory"| T["Isolated restore test"]
  R -->|"independent backup policy"| RO["Remote backend backup"]
```

**Điểm phân biệt:** snapshot trong cùng PVC **chưa phải backup chống lỗi/mất PVC**. Remote Write **không tự là bản sao khôi phục TSDB local**: receiver có retention, labels, dedup, queue lag, data gaps và API read/backfill khác nhau.

## 3. Sáu khái niệm thường bị gọi chung là “backup”

| Khái niệm | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Snapshot TSDB** | Điểm chụp dữ liệu Prometheus có cấu trúc qua snapshot API | Mặc định nằm cùng data directory |
| **File-level backup offline** | Sao chép đầy đủ TSDB khi process đã dừng | Có downtime; vẫn phải verify/restore |
| **CSI VolumeSnapshot** | Bản chụp cấp volume/PVC do CSI driver hỗ trợ | Có thể chỉ crash-consistent |
| **Backup ngoại vi** | Dữ liệu được chuyển ra failure domain khác, có retention và quyền riêng | Chỉ hữu ích khi có thể restore |
| **HA replica** | Prometheus khác scrape cùng targets | Không thay thế backup cho xóa dữ liệu/bug/config |
| **Remote Write** | Forward samples tới backend khác | Không bảo đảm đã gửi hết hoặc khôi phục được toàn bộ local TSDB |

**Rollback** là chuyển cấu hình/triển khai về trạng thái trước, còn **restore** là khôi phục dữ liệu. Có những thay đổi chỉ cần rollback binary/YAML, nhưng thay đổi làm xóa blocks thường cần **restore** và vẫn có RPO.

## 4. RPO, RTO và PITR phải được định nghĩa trước khi sửa

- **RPO (Recovery Point Objective):** mức dữ liệu có thể mất tối đa, ví dụ 5 phút samples.
- **RTO (Recovery Time Objective):** thời gian tối đa để query/scrape/alerting phục vụ lại, ví dụ 30 phút.
- **PITR (Point-in-Time Recovery):** khôi phục đúng một thời điểm lịch sử; **không mặc định có** chỉ vì TSDB snapshot.
- **Retention:** khoảng lịch sử Prometheus *dự kiến giữ*, không phải cam kết backup hay khả năng phục hồi.

### Ví dụ

```text
Change window: 14:00–15:00
Snapshot finished: 13:50
Failure detected: 14:35

Restore từ snapshot 13:50:
  RPO exposure: tối đa ~45 phút dữ liệu chưa nằm trong backup
  RTO: phụ thuộc copy/verify/start/WAL replay/query validations
```

Nếu vẫn scrape trong khoảng 13:50–14:35 và muốn giữ samples mới, phải có chiến lược riêng: HA/remote backend/backfill hợp lệ hoặc backup nhất quán mới hơn. Không hứa “zero data loss” bằng việc rollback image sau 45 phút.

## 5. TSDB on-disk layout: biết mình đang sao lưu thành phần nào

Một data directory Prometheus điển hình:

```text
/prometheus/
  01H...A/                 # Block directory (ULID)
    chunks/
    index
    meta.json
    tombstones
  01H...B/                 # Block khác
  wal/
    000000001
    checkpoint.00000000/
  chunks_head/
  wbl/                     # Nếu bản cài có/hỗ trợ
  snapshots/
    20261206T030000Z-.../  # Snapshot được tạo trong data dir
  lock
```

**Không phải mọi phiên bản đều có `wbl/` hay layout hoàn toàn giống nhau.** Blocks chứa các chunk/index/timestamps đã persist. Head là dữ liệu mới đang được ingest, có trạng thái trong RAM, mmap head chunks và WAL cho crash recovery. TSDB sử dụng lock để tránh nhiều process cùng mở một data directory theo cách không an toàn.

### Rủi ro từng loại

| Thành phần | Rủi ro khi sao chép live tùy tiện |
| --- | --- |
| Block ULID dirs | Compaction/retention có thể thay thế/xóa block trong lúc copy |
| WAL/checkpoints | Đang ghi hoặc truncate/checkpoint; bản copy có thể không khớp head |
| `chunks_head/` | Files mmap/live writes, liên quan WAL/head recovery |
| `wbl/` | Hành vi phụ thuộc TSDB/native histograms/version |
| `snapshots/` | Snapshot chiếm thêm dung lượng **trên chính volume** |
| `lock` | Không được coi là dữ liệu cần restore vào process đang chạy |

Nguồn: [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/).

## 6. Vì sao Prometheus khuyến nghị snapshot thay vì copy data directory đang chạy

Trong tài liệu storage, Prometheus **khuyến nghị dùng snapshots cho backups**. Sao lưu không có snapshot có nguy cơ thiếu các mẫu đang nằm trong head/WAL; còn khôi phục bản backup bỏ `wal/`, `chunks_head/` và `wbl/` có thể tạo tập persistent blocks nhất quán hơn nhưng **mất khoảng dữ liệu gần nhất chưa compact**.

### Các trường hợp khác nhau

1. **TSDB snapshot API có head:** cố gắng vật chất hóa dữ liệu head trong snapshot tại thời điểm chụp; phù hợp khi cần gần đủ recent samples.
2. **Snapshot với `skip_head=true`:** bỏ dữ liệu chỉ còn trong head, giảm chi phí/thời gian nhưng **RPO lớn hơn**.
3. **Live filesystem copy:** không có snapshot/quiescing; không có đảm bảo application-consistency.
4. **Cold copy sau graceful stop:** có thể sao chép đầy đủ WAL/head/block files ở trạng thái ngừng ghi, nhưng phải kiểm file version và restore thực.
5. **CSI snapshot live:** nhất quán cấp block/device tùy CSI; không tự đồng nghĩa **Prometheus-consistent**.

**Không đánh đồng “copy thành công” với “restore có thể khởi động và query đúng”.**

## 7. Các thay đổi lưu trữ cần backup và rollback plan trước

| Thay đổi | Mức rủi ro gợi ý | Rủi ro mất dữ liệu |
| --- | --- | --- |
| Giảm retention time/size | High/Critical | Blocks cũ bị xóa; rollback retention không tạo lại |
| Thay `--storage.tsdb.path` | High | Mount/path/permissions sai, dữ liệu không tìm thấy |
| Di chuyển data giữa PVC/node/storage class | High/Critical | Inconsistent copy, data gap, attach/mount failure |
| Nâng Prometheus major version | High | TSDB/WAL format compatibility/downgrade risk |
| Bật/tắt WAL compression/feature native histogram | High | Downgrade compatibility và format |
| Thay remote write/Thanos sidecar/retention | High | Local vs remote coverage/shipper gaps |
| PVC expansion | Medium/High | Resize fail/quota/CSI; không đơn giản shrink sau đó |
| Đổi retention để giảm disk emergency | Critical nếu gần full | Xóa dữ liệu sớm, compaction còn tốn disk |
| Reset/xóa corrupt block/WAL để cứu startup | Critical | Mất vĩnh viễn time range bị xóa |
| Đổi PVC reclaimPolicy/deletionPolicy | High/Critical | Có thể phá hủy volume hoặc snapshot |

Mức rủi ro là **mẫu cho change review**, phải điều chỉnh theo production SLO, compliance, retention obligations và kiến trúc HA.

## 8. Retention không giống backup: thời gian và kích thước cùng tác động

Prometheus có retention theo **thời gian** và **dung lượng**. Khi cùng cấu hình, giới hạn nào đạt trước có thể khiến dữ liệu cũ bị xóa sớm hơn. Chỉ persistent blocks được xóa để đáp ứng size retention; WAL/head và compaction temporary vẫn chiếm disk.

### Hai cách cấu hình phải xem theo version

Các triển khai lâu đời thường có flags:

```text
--storage.tsdb.retention.time=30d
--storage.tsdb.retention.size=200GB
```

Một số phiên bản mới hỗ trợ cấu hình `storage.tsdb.retention` ngay trong YAML và đánh dấu flags là deprecated. **Không tự áp mẫu YAML mới vào binary cũ**; kiểm `prometheus --version`, `--help` và [configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

```yaml
# Mẫu minh họa cho binary hỗ trợ trường storage.tsdb.retention.
storage:
  tsdb:
    retention:
      time: 30d
      size: 200GB
```

**Giảm retention rồi rollback không hoàn nguyên các blocks đã bị xóa.** Do đó retention change có rủi ro dữ liệu, phải có bản backup khôi phục được từ trước thời điểm áp dụng.

## 9. Dung lượng cần tính thêm head, WAL và compaction peak

Một ước lượng thô:

\[
\mathrm{disk}_{\mathrm{blocks}}\approx
\mathrm{retention\_seconds}\times
\mathrm{samples\_per\_second}\times
\mathrm{bytes\_per\_sample}.
\]

Prometheus tham khảo trung bình khoảng **1–2 byte mỗi sample** cho block compression, nhưng đây **không phải** dự báo chính xác disk: labels/index, series churn, native histograms, metadata, WAL/head, snapshots và compaction overhead có thể làm sai lệch đáng kể.

### Ví dụ sizing

```text
Samples appended/s:        50.000
Retention:                 30 ngày = 2.592.000 giây
Giả định:                  1,5 bytes/sample

Block data estimate:
  50.000 × 2.592.000 × 1,5
  ≈ 194.400.000.000 bytes ≈ 181 GiB

Chưa bao gồm WAL, head, index overhead, snapshots và compaction peaks.
```

Theo tài liệu storage, đặt size retention **khoảng 80–85% PVC capacity hoặc ít hơn** có thể tạo headroom để compaction giữ source và destination blocks cùng lúc. Đây là một **khuyến nghị kinh nghiệm**, không phải con số bảo đảm với workload bất kỳ. <https://prometheus.io/docs/prometheus/latest/storage/>.

## 10. Snapshot cũng cần disk headroom và kế hoạch di chuyển khỏi PVC

```text
Existing TSDB blocks:      200 GiB
Available PVC free:         40 GiB
Snapshot materialization:   variable
Additional head block:      variable
External transfer buffer:   variable
Compaction peak:            variable
```

Một snapshot nằm trong `<data-dir>/snapshots/` có thể sử dụng hardlinks/copy-on-write hoặc block copies theo implementation/filesystem, nhưng **đừng dự báo miễn phí**. Dữ liệu mới của head và cách transfer snapshot có thể khiến volume gần đầy.

Trước khi snapshot:

1. Kiểm `df`/PVC available và backup storage destination capacity.
2. Kiểm ongoing compaction, WAL size và ingestion rate.
3. Đặt change window tránh trùng full compaction/retention cleanup.
4. Giám sát block/WAL/head/volume usage trong lúc snapshot.
5. Chuyển snapshot sang **kho ngoài failure domain** trước thay đổi.
6. Xác nhận checksum/restore test rồi mới coi snapshot là backup.

**Không xóa những snapshot cũ chưa được bảo vệ bằng immutable backup/retention policy chỉ để có chỗ tạo snapshot mới.**

## 11. Định nghĩa thành công cho change về lưu trữ

Một change không “hoàn tất” chỉ vì Pod Running:

| Lớp | Tiêu chí |
| --- | --- |
| Process | Prometheus `/-/ready` đạt và không crash loop |
| Scrape | Expected targets được discovery, `up`/scrape samples bình thường |
| Recent data | Metric canary + business critical series có sample mới |
| Historical data | Query 1h/24h/7d/retention boundary so với baseline |
| TSDB integrity | Logs không có corruption/WAL replay failure; block times hợp lệ |
| Rules | Recording/alerting rules loaded, evaluations không fail |
| Remote | Remote write queue/visibility, nếu được yêu cầu |
| Storage | PVC/disk headroom, compaction ổn, no unexpected block deletion |
| Audit | Backup manifest, restore evidence, config/image/digest khớp approval |

Nếu chỉ có `up=1` nhưng lịch sử 30 ngày biến mất hoặc recording rules No Data, change **chưa đạt**.

## 12. Change plan trước khi backup: bảy câu hỏi bắt buộc

1. **Đang thay gì?** Retention/TSDB path/PVC size/CSI driver/binary/remote path.
2. **Dữ liệu nào quan trọng?** 24h, 7d, 30d, audit/compliance, exemplars/histograms.
3. **Downtime chấp nhận được?** RTO và yêu cầu scrape/alert continuity.
4. **Data loss chấp nhận được?** RPO và gap có thể xuất hiện giữa snapshot và failure.
5. **Bản backup ở đâu?** Cùng PVC hay off-volume/region, có encryption và quyền restore?
6. **Ai duyệt/ai khôi phục?** Platform owner, service owner, security/storage admin, on-call.
7. **Làm sao biết rollback thành công?** Historical queries, canary timestamps, labels/rules/Alertmanager/remote path.

Một change thiếu đáp án cho ít nhất câu 3–5 **không nên triển khai dạng có nguy cơ xóa dữ liệu**.

## 13. Preflight: xác minh cấu hình và version thực tế trước thay đổi

**Đừng đoán flags từ Helm values hoặc README.** Một deployment dùng Operator có thể biến values thành command-line args khác; một runtime version mới có storage settings trong config thay vì flags cũ.

### Kiểm tra đọc trạng thái (endpoint lab/được phép)

```bash
# Phiên bản binary của bộ công cụ ở môi trường được cấp phép.
promtool --version

# Các endpoint GET read-only khi có quyền truy cập.
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9090/api/v1/status/flags
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo
```

`/api/v1/status/config` có thể chứa topology, remote URLs và cấu hình nhạy cảm: **không tự upload raw response vào PR/logs công khai**. Muốn giữ bằng chứng, sanitize và hash theo chính sách bảo mật.

### Những trường phải ghi

| Nhóm | Ví dụ |
| --- | --- |
| Version | Prometheus binary digest, Operator/chart version |
| Runtime | `storage.tsdb.path`, retention time/size, WAL compression |
| Resource | CPU/RAM, PVC size, StorageClass, reclaimPolicy, CSI driver |
| Topology | HA replicas, node/zone, remote backend/Thanos integration |
| Data | Earliest/latest retained block, samples/s, head series |
| Dependencies | Rules, Grafana dashboards, alert routing, compliance retention |

**Sao lưu mỗi TSDB không tự sao lưu được Helm/Operator CRs, TLS credentials hoặc Alertmanager configuration**; phải version hóa các thành phần cấu hình riêng.

## 14. Preflight đọc self-metrics TSDB và volume

```promql
# Số active series trong head (kiểm version thực tế).
prometheus_tsdb_head_series

# Samples ghi vào head mỗi giây.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Tổng kích thước persistent TSDB blocks.
prometheus_tsdb_storage_blocks_bytes

# Dung lượng WAL và head chunks.
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes

# Process memory.
process_resident_memory_bytes
```

Với Kubernetes và volume stats được CSI/kubelet expose:

```promql
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
kubelet_volume_stats_available_bytes{namespace="monitoring"}
```

**Không kết luận Pod không dùng disk khi volume stats rỗng.** Một số CSI drivers không export các gauges đó. Kiểm trực tiếp PV/PVC metrics/storage provider với quyền phù hợp.

### Baseline history

Ghi 30 phút trước change (hoặc nhiều chu kỳ workload): active series, ingest rate, WAL/blocks/PVC usage, compaction errors, target coverage, rule duration và query p95. Một snapshot checksum hợp lệ mà **không biết baseline logical data** chưa đủ cho nghiệm thu restore.

## 15. Xác định dữ liệu lịch sử cần kiểm sau restore

Chọn **một bộ query canary** đại diện:

```promql
# Mẫu hiện tại của app/lab, không phải truy vấn toàn fleet.
up{job="checkout",instance="checkout-a:8080"}

# Các counter samples theo khoảng; kết quả có thể thay đổi khi app reload.
sum by (job) (rate(http_requests_total{job="checkout"}[5m]))

# Self metric TSDB: kiểm data gần hiện tại.
prometheus_tsdb_head_series
```

Với lịch sử, dùng `/api/v1/query_range` ở **các cửa sổ cố định theo UTC**: trước snapshot, tại snapshot boundary, và khoảng gần retention boundary. Đối chiếu timestamp/labelset/value trên cùng time range.

**Cẩn trọng:** Dùng một counter rate query duy nhất không chứng minh tất cả blocks còn nguyên. Chọn 3–5 metric families quan trọng, cả high- và low-frequency samples, và so thời gian bắt đầu/kết thúc.

## 16. Prometheus TSDB Snapshot API: quyền và ràng buộc

Prometheus có endpoint:

```text
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot
```

API **mặc định không được bật**; phải có `--web.enable-admin-api` mới dùng được. Đây là API quản trị có thể **xóa series, làm sạch tombstones** qua các routes khác, nên không thể coi bật cờ này là thao tác vô hại.

### Chính sách bảo vệ

1. Chỉ cho nguồn được phê duyệt (loopback/private management plane).
2. Bắt buộc TLS/authn/authz hoặc gateway/mTLS thích hợp.
3. Giới hạn quyền **route/method** nếu cần, không mở toàn bộ Admin API ra Internet.
4. Ghi request audit/owner/change ID và snapshot result.
5. Nếu tạm bật Admin API, cần restart/redeploy có kiểm soát theo version rồi **đóng lại** sau workflow.
6. Có phương án backup khác nếu security policy cấm bật endpoint này.

Nguồn: [Prometheus — HTTP API: TSDB snapshots](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot).

## 17. Thao tác tạo TSDB snapshot qua API trong môi trường lab

**Chỉ khi đã xác nhận Admin API được cho phép ở lab**, gọi:

```bash
# Chỉ ví dụ trên loopback của Prometheus lab đã cấp quyền.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

Response minh họa:

```json
{
  "status": "success",
  "data": {
    "name": "20261206T033000Z-a1b2c3d4"
  }
}
```

Prometheus tạo thư mục dạng:

```text
<storage.tsdb.path>/snapshots/20261206T033000Z-a1b2c3d4/
```

Tên cụ thể **do server trả về**, không tự ghép với tên dự đoán. API success chỉ nghĩa snapshot được tạo trong data directory, **chưa bảo đảm bản offsite, checksum hay restore**.

### Kiểm ngay sau response

- `status == "success"` và `data.name` không rỗng.
- Snapshot directory thực có blocks/meta/index cần thiết.
- Disk vẫn còn headroom sau khi snapshot.
- Copy ra vị trí được bảo vệ **ngoài PVC**.
- Lưu manifest và thực hiện isolated restore test trước high-risk change.

## 18. `skip_head=true`: lựa chọn RPO, không phải một cờ tăng tốc miễn phí

```bash
# Chỉ lab: bỏ dữ liệu hiện chỉ nằm trong TSDB head.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

| Chế độ | Dữ liệu | Rủi ro |
| --- | --- | --- |
| `skip_head=false` | Snapshot cố gắng bao gồm head chưa compact | Có thể tốn thêm thời gian/disk |
| `skip_head=true` | Không lấy dữ liệu chỉ hiện diện ở head | **Mất recent samples** nếu restore chỉ từ snapshot |

Tài liệu nói snapshot với `skip_head` có thể bỏ qua dữ liệu chưa thành block on-disk. Thời gian bị thiếu **phụ thuộc block/head lifecycle**, không được khẳng định chính xác “chỉ mất 2 giờ” trên mọi deployment.

### Quyết định

Nếu RPO là 5 phút, không dùng `skip_head=true` rồi tuyên bố đạt RPO nếu không có chiến lược khác giữ head/WAL/dữ liệu recent độc lập.

## 19. Snapshot mới ở cùng PVC chưa phải backup đủ an toàn

```text
PVC prometheus-data
  ├── wal/
  ├── block ULIDs/
  └── snapshots/
      └── newest-snapshot/

Nếu PVC mất/CSI corruption:
  CẢ TSDB và snapshots cùng có thể mất.
```

### Hoàn thiện backup

1. Chuyển snapshot đã tạo sang **kho ngoại vi** có replication/failure domain khác.
2. Kiểm đường truyền/công cụ bảo toàn file, permissions và metadata cần thiết.
3. Mã hóa at rest và in transit; tách quyền đọc/ghi/xóa backup.
4. Ghi hash/manifest, snapshot name, creation UTC, source TSDB version.
5. Thử restore trên volume mới và query data.
6. Thiết lập retention/garbage collection cho snapshots nội bộ **sau khi** bản external verified.
7. Có lịch backup thường kỳ và định kỳ kiểm restore, không chỉ cho một change.

**Không thể gọi một snapshot cùng volume là phương án chống mất volume hoặc ransomware.**

## 20. Ví dụ copy snapshot sang nơi khác trong lab

Giả định snapshot đã tồn tại và folder đích được mount ở một volume **khác**:

```bash
# Chỉ chạy trong lab; không dùng đường dẫn production theo ví dụ.
SOURCE=/var/lib/prometheus/snapshots/20261206T033000Z-a1b2c3d4
DEST=/mnt/backup-lab/prometheus/20261206T033000Z-a1b2c3d4

# Xác minh SOURCE đúng snapshot đã được tạo, DEST ở filesystem riêng.
test -d "$SOURCE"
test -d /mnt/backup-lab
mkdir -p "$DEST"

# Giữ permissions/links/timestamps phù hợp với công cụ và filesystem.
cp -a "$SOURCE"/. "$DEST"/
```

**Đây không phải script production-ready**: chỉ để minh họa transfer. Trong production, cần copy **atomic vào prefix tạm**, kiểm checksum, rồi publish snapshot marker thành “verified”; tránh backup job khác đọc bản đang chép dở. `cp -a` bảo toàn symlinks/hardlinks tùy implementation, nhưng phải xác nhận destination không chia cùng failure domain với source.

## 21. Manifest backup: bằng chứng nào chứng minh snapshot đúng nguồn?

```json
{
  "schema_version": "1",
  "change_id": "CHG-EXAMPLE-042",
  "created_at_utc": "2026-12-06T03:30:00Z",
  "source": {
    "cluster": "lab-a",
    "prometheus_instance": "prometheus-0",
    "prometheus_version": "<verified-version>",
    "image_digest": "sha256:<verified-digest>",
    "tsdb_path": "/var/lib/prometheus",
    "retention_policy": "30d"
  },
  "snapshot": {
    "name": "20261206T033000Z-a1b2c3d4",
    "skip_head": false,
    "backup_location": "<verified-off-volume-uri>",
    "sha256_manifest": "<verified-hash>",
    "status": "TRANSFERRED_AND_VERIFIED"
  },
  "rpo_minutes": 5,
  "rto_minutes": 30,
  "restore_test_id": "<isolated-restore-run>",
  "approved_by": "<change-approval-reference>"
}
```

**Các giá trị chỉ là minh họa.** Manifest thật phải được CI/backup controller tạo từ thực tế; không đánh dấu `TRANSFERRED_AND_VERIFIED` khi chưa chuyển và verify. Sử dụng immutable storage/provenance để chống người có quyền xóa/sửa cả backup lẫn manifest.

## 22. Checksums không thay restore test

Trong một bản **copy lab** của snapshot:

```bash
cd /mnt/backup-lab/prometheus/20261206T033000Z-a1b2c3d4

# GNU coreutils: tạo danh sách hash cho toàn bộ regular files.
find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum \
  > /mnt/backup-lab/prometheus/manifest.sha256

# Kiểm lại trên cùng copy (hoặc sau khi chuyển tới restore host).
sha256sum -c /mnt/backup-lab/prometheus/manifest.sha256
```

### Giới hạn của hash

- Hash PASS chứng minh **bytes được giữ nguyên so với thời điểm tạo hash**.
- Hash không chứng minh file gốc nhất quán, đầy đủ hoặc query được.
- Manifest nằm cùng kho có thể bị sửa cùng backup; cần immutable/signed attestation theo threat model.
- Hardlinks/symlinks và permissions phải được kiểm riêng nếu transfer tool xử lý đặc biệt.
- Hash không bảo vệ secrets khỏi bị người có quyền đọc sử dụng.

**Restore drill là bài kiểm tra cuối:** mở TSDB trong môi trường cô lập và query đúng historical samples/labels/time ranges.

## 23. Backup phải có kiểm soát truy cập và encryption

TSDB labels có thể chứa hostname, tenant IDs, request paths và đôi khi PII/secrets nếu instrumentation sai. Backup không phải nội dung công khai.

### Các nguyên tắc

- Storage backup mã hóa bằng keys thuộc cơ chế quản lý tập trung; **không ghi key vào manifest/CI logs**.
- Dùng service identity chỉ có `write` để tạo backup; hạn chế `delete`.
- Backup reader/restore operator chỉ cấp khi incident/test được phê duyệt.
- Bật audit logs cho access và delete.
- Áp retention/legal hold theo chính sách dữ liệu; không xóa trước yêu cầu kiểm toán.
- Kiểm lifecycle policy có xóa cả snapshots lẫn backup cùng lúc không.
- Kiểm offsite/region access khi primary region outage.
- Ghi rõ người quản lý backup encryption key rotation và restore credential.

**Backup có thể lưu lại dữ liệu nhạy cảm ngay cả khi metric nguồn đã bị ngừng scrape.** Phải có incident/privacy procedures riêng.

## 24. CSI VolumeSnapshot: điều kiện Kubernetes phải có

Theo [Kubernetes Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/), cần:

1. CSI driver hỗ trợ snapshot.
2. Các CRDs `VolumeSnapshot`/`VolumeSnapshotContent`/`VolumeSnapshotClass`.
3. Snapshot controller, csi-snapshotter sidecar và xác minh compatibility.
4. `VolumeSnapshotClass` với đúng driver và `deletionPolicy`.
5. PVC source phù hợp, có quyền, storage backend đủ capacity.
6. Restore topology/zone/access mode tương thích khi tạo PVC mới.

**CSI volume snapshot ≠ TSDB API snapshot:** nó chụp volume ở storage layer; nếu volume đang được ghi, tính nhất quán thông thường chỉ tương đương **crash-consistent** tùy driver, không đảm bảo trạng thái app-level. Nếu cần strict consistency, xem graceful shutdown/quiescing hoặc dùng Prometheus API snapshot trước khi chụp volume.

## 25. Mẫu `VolumeSnapshot` cho một PVC lab

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-lab-prechange
  namespace: monitoring-lab
spec:
  volumeSnapshotClassName: csi-snapshotclass-lab
  source:
    persistentVolumeClaimName: prometheus-lab-data
```

### Kiểm trạng thái

```bash
# Chỉ đọc; không tạo/sửa resource.
kubectl -n monitoring-lab get volumesnapshot prometheus-lab-prechange
kubectl -n monitoring-lab describe volumesnapshot prometheus-lab-prechange
```

### Đừng kết luận từ “object Created”

- `status.readyToUse: true` phải được xác nhận theo CRD/driver.
- Có `boundVolumeSnapshotContentName` và backend snapshot thực không?
- `VolumeSnapshotClass.deletionPolicy` là `Retain` hay `Delete`?
- Restore thử được thành PVC mới không?
- Node/zone topology có cho attach không?
- Nếu snapshot live TSDB, restore/replay có nhất quán không?

**Ví dụ YAML chỉ để học, không tự `kubectl apply` trên production.**

## 26. Phục hồi CSI snapshot thành PVC **mới**, không ghi đè volume hiện hành

Trong một cluster lab đã cài snapshot CRDs và driver hỗ trợ restore:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-lab-restore-data
  namespace: monitoring-lab
spec:
  storageClassName: csi-storageclass-lab
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 200Gi
  dataSource:
    name: prometheus-lab-prechange
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

### Điều kiện quan trọng

- Kích thước claim đích phải phù hợp hoặc lớn hơn yêu cầu snapshot/driver.
- StorageClass/CSI driver phải hỗ trợ snapshot restore, access modes và volume mode tương thích.
- Restore volume **khác** PVC đang gắn với production StatefulSet.
- Một số snapshots bị ràng buộc topology/zone hoặc provider account/permissions.
- Chỉ bind volume restored vào **một Prometheus kiểm thử** có identity/network/port tách biệt.
- Không cho hai Prometheus cùng ghi trên một PVC TSDB, kể cả nếu storage backend hỗ trợ multi-attach.

**PVC được tạo từ snapshot không chứng minh TSDB restore đúng**. Cần kiểm startup/blocks/timestamps/query sau khi mount vào Pod lab.

## 27. `deletionPolicy: Delete` và `Retain` có thể quyết định số phận backup

`VolumeSnapshotClass` định nghĩa cách xử lý underlying snapshot khi xóa tài nguyên:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: csi-snapshotclass-lab
driver: csi.example.invalid
deletionPolicy: Retain
```

**Mẫu này không thể áp dụng nguyên xi**: `csi.example.invalid` là placeholder, phải dùng driver ID thực của cluster và policy do storage administrator quản lý.

| Chính sách | Ý nghĩa | Nguy cơ |
| --- | --- | --- |
| `Delete` | Xóa Snapshot object có thể kéo theo xóa underlying snapshot | GitOps cleanup có thể phá backup |
| `Retain` | Giữ VolumeSnapshotContent/backend snapshot theo lifecycle | Tốn chi phí; phải có quản lý orphan/cleanup |

Ngoài snapshot policy, **PV `persistentVolumeReclaimPolicy`** cũng có `Delete`/`Retain` riêng. Đừng nhầm hai chính sách. Không đổi reclaimPolicy hàng loạt chỉ vì muốn giữ một bản backup; phải xác minh resource identity và quy trình storage.

## 28. CSI snapshot live không đảm bảo application-consistency

### Ba cấp nhất quán

1. **Filesystem/storage-level:** volume snapshot ghi nhận block state ở một điểm do CSI driver cung cấp.
2. **Crash-consistent:** tương đương máy bị mất điện; filesystem/TSDB phải replay WAL để phục hồi.
3. **Application-consistent:** ứng dụng phối hợp flush/quiesce hoặc tạo snapshot hợp lệ theo logic TSDB.

Một CSI snapshot có thể khôi phục giống crash-recovery bình thường, nhưng điều đó **phải được kiểm trên CSI driver và Prometheus version thật**. Nếu cần độ tin cậy cao với head và block compaction, ưu tiên Prometheus API snapshot hoặc cold backup sau graceful stop theo change plan.

### Tình huống multi-volume

Nếu metrics TSDB, Alertmanager state và config lưu ở nhiều PVC, **snapshot từng PVC riêng không tự tạo transaction nhất quán xuyên các volumes**. Cần phối hợp application stop/quiescing hoặc group snapshot (nếu CSI hỗ trợ) và giữ config/version evidence.

## 29. Backup offline: phương án khi không được phép bật Admin API

Nếu security policy không cho bật `--web.enable-admin-api`, có thể chọn **cold copy** với downtime được duyệt:

```text
1. Xác nhận HA/independent monitoring và change window.
2. Ngừng nhận traffic, graceful stop Prometheus lab.
3. Xác minh process không còn ghi TSDB/data path.
4. Sao chép toàn bộ data directory nhất quán sang volume khác.
5. Ghi checksums/permissions/source version.
6. Chạy isolated restore test từ bản sao.
7. Chỉ sau xác minh mới thay TSDB path/PVC/binary.
```

### Lưu ý

- Graceful stop không đảm bảo **mọi remote write queue đã gửi hết**; cần ghi queue status trước.
- Khi process đã dừng, không có scrape/recording/alerting ở replica đó; RTO và HA cover phải được đánh giá.
- Không copy thư mục đang được Pod khác mount/write như một cold backup.
- Không dùng `kill -9` để “dừng nhanh” trừ incident emergency có owner; nó tương đương crash.
- Các files `lock`/runtime metadata có thể cần xử lý theo hướng dẫn version khi restore; không sao chép rồi chạy hai processes cùng path.

**Không tự xóa WAL hoặc chunks_head** để bản backup nhỏ hơn, vì đó có thể là phần cần thiết cho recovery recent samples.

## 30. Off-volume backup, remote storage và object store có nghĩa vụ khác nhau

Trong kiến trúc có Thanos/Mimir/VictoriaMetrics hoặc remote backend khác:

```text
Prometheus local TSDB
   ├── Backup TSDB snapshot -> offsite storage (local restore path)
   └── Remote Write/sidecar uploads -> long-term metrics backend
                                        └── backend retention/backup riêng
```

**Không mặc định remote backend là bản backup**:

- Remote write có thể lag/drop, không bảo đảm hoàn chỉnh của local metrics.
- Backend có thể chỉ nhận một subset theo write relabel.
- Retention của backend khác local và có thể xóa trước.
- Data có thể được dedup/compaction/label transformed, không thể copy về local TSDB như block nguyên trạng.
- Có thể chỉ có API query/read chứ không có export phù hợp để rehydrate TSDB.
- Object store chứa các blocks uploaded không bao gồm head chưa upload; phụ thuộc component và lịch shipper.

Chỉ coi remote store là một tầng DR khi có **quy trình phục hồi được chứng minh**, RPO/RTO và ownership riêng.

## 31. HA replicas: hai bản sao có giảm rủi ro nhưng không cứu mọi lỗi

```mermaid
flowchart TD
  T["Targets"] --> P0["Prometheus replica 0 / PVC A"]
  T --> P1["Prometheus replica 1 / PVC B"]
  P0 --> Q["HA-aware query"]
  P1 --> Q
  P0 --> B0["Backup A"]
  P1 --> B1["Backup B"]
```

Hai replicas có thể giúp tiếp tục scrape/query khi một replica dừng để migrate/cold backup. Tuy nhiên:

- Hai replicas cùng nhận **sai relabel/retention change** có thể cùng xóa/không ingest đúng.
- Cùng zone/storage account có thể mất chung.
- Replica 1 có thể có data gaps khác replica 0; không tự giả định interchangeable.
- Query layer cần HA dedup; copy blocks của hai replicas vào cùng data directory có thể tạo overlaps/duplicates.
- Mỗi replica cần **backup identifier riêng** và ghi external labels/TSDB version.

Nếu phải dùng replica làm nguồn phục hồi cho replica kia, cần chiến lược migration/merge có kiểm chứng, **không rsync bừa hai thư mục TSDB đang sống**.

## 32. Downgrade Prometheus sau upgrade không luôn được hỗ trợ

Thay đổi binary có thể:

- Đổi TSDB block/WAL format hoặc feature flags.
- Ghi loại sample mới (native histograms) mà binary cũ không đọc.
- Thay WAL compression format và startup behavior.
- Đổi parser/PromQL semantics hoặc config syntax.

Tài liệu Prometheus nêu ví dụ lịch sử: bật WAL compression trên phiên bản mới khiến downgrade về các bản **trước 2.11.0** yêu cầu xử lý WAL và có rủi ro mất recent data. Không coi một ví dụ version lịch sử là quy tắc cho mọi bản mới.

### Nguyên tắc upgrade

1. Đọc release notes của **cả phiên bản nguồn và đích**.
2. Snapshot/backup theo format **phiên bản nguồn**, verify restore bằng binary nguồn.
3. Test nâng cấp trên **bản clone** từ backup, không mutate bản backup gốc.
4. Xác định đường downgrade được vendor hỗ trợ hay không.
5. Nếu không có downgrade an toàn, rollback có thể phải là **restore TSDB từ snapshot cũ** và chấp nhận RPO.
6. Không chép WAL được ghi bằng version mới vào binary cũ rồi hy vọng replay thành công.

**Rollback binary không bảo đảm rollback data format.** Với major upgrades, thử restore/downgrade trước production rollout là quality gate quan trọng.

## 33. Thay `--storage.tsdb.path`: tập trung vào dữ liệu và quyền filesystem

Ví dụ đổi:

```text
Before: --storage.tsdb.path=/prometheus
After:  --storage.tsdb.path=/prometheus-v2
```

### Checklist

1. Binary/StatefulSet/Operator/Helm arguments có đúng?
2. PVC mount vào thư mục mới đúng Pod/container và UID/GID?
3. Restore/copy vào data directory **trước khi startup**, không tạo TSDB trống rồi ngộ nhận thành thành công.
4. Có đủ quyền ownership/file modes, SELinux/AppArmor/FSGroup nếu cần?
5. Có lẫn data của hai Prometheus khác instances không?
6. Config retention/WAL compression/feature flags khớp backup?
7. Old path/old PVC được **giữ nguyên cho rollback** tới khi change closed?
8. Startup logs không có “lockfile held”/WAL corruption; query lịch sử đúng.

### Triệu chứng nguy hiểm

Pod Ready nhưng data range bắt đầu từ thời điểm đổi path; đó thường là **Prometheus tạo TSDB trống**, không phải migrate thành công.

## 34. PVC expansion: thường tăng được, không thu nhỏ trực tiếp

Kubernetes cho phép expand PVC khi StorageClass/CSI driver hỗ trợ. Tài liệu Kubernetes nêu rõ **không hỗ trợ shrink trực tiếp PV/PVC xuống dưới kích thước hiện tại**.

### Quy trình thay đổi

1. Xem `StorageClass.allowVolumeExpansion` và CSI provider hỗ trợ online/offline resize không.
2. Kiểm PVC requested/capacity, PV, node topology, filesystem type.
3. Backup/snapshot + restore drill trước resize high-risk.
4. Chọn dung lượng mới từ growth rate, retention và compaction headroom.
5. Dùng GitOps/Operator source-of-truth cho request size được cấp quyền.
6. Quan sát PVC events/status, underlying storage resize và filesystem resize.
7. Kiểm capacity thực bên trong container sau resize.
8. Không đóng change chỉ vì `spec.resources.requests.storage` đã đổi.

### Rollback thực tế

Nếu resize thất bại, có thể cần điều chỉnh request theo cơ chế recovery của Kubernetes/CSI; **không thể chỉ sửa PVC size về số nhỏ ban đầu để shrink**. Nếu bắt buộc giảm dung lượng, thường phải **tạo PVC mới nhỏ hơn đủ chứa dữ liệu và restore**, với downtime/risk được đánh giá riêng.

Nguồn: [Kubernetes — StorageClass volume expansion](https://kubernetes.io/docs/concepts/storage/storage-classes/#allow-volume-expansion).

## 35. Di chuyển StorageClass hoặc zone: phải kiểm restore topology

Một số volumes chỉ attach được ở zone/node nhất định. Khi chuyển PVC:

| Vấn đề | Cần kiểm |
| --- | --- |
| CSI class mới | Snapshot restore/cross-class support |
| Access mode | `ReadWriteOnce`/`ReadWriteOncePod`/mount behavior |
| Zone/node affinity | Snapshot volume placement, scheduling |
| Filesystem | XFS/ext4, permissions, encryption |
| Throughput | IOPS/latency, compaction and WAL write performance |
| Capacity | Source blocks + WAL + head + peak compaction |
| Failback | Old volume/restore path còn khả dụng? |

**Đừng suy rằng CSI snapshot từ class A luôn restore được vào class B**. Có drivers không cho cross-class/region restore hoặc yêu cầu copy backend snapshots riêng.

### Cutover tối thiểu

1. Giữ old volume read-only/đã khóa từ bên ngoài.
2. Thử new volume với instance cô lập.
3. Xác minh history/query/ingest/alerts và performance.
4. Chuyển traffic/scrape theo kế hoạch tránh duplicate writers.
5. Chỉ thu hồi old volume sau observation window + approval.

## 36. Khi retention giảm: rollback cấu hình không hoàn nguyên blocks

Giả sử:

```text
Before: retention 30d
After:  retention 7d
At 14:10: Prometheus removes blocks older than 7d
At 14:20: revert retention to 30d
```

**Kết quả:** server có thể bắt đầu giữ các mẫu mới lâu hơn, nhưng các blocks đã xóa không quay lại. Restore từ pre-change backup là đường có thể cứu lịch sử cũ, nhưng phải cân nhắc **merge/restore sang instance riêng** để không ghi đè data mới.

### Phương án thường an toàn hơn

Restore backup **vào một Prometheus historical instance cô lập** với retention phù hợp; tạo read-only query/data access cho khoảng cũ nếu kiến trúc hỗ trợ. Đừng lập tức overwrite live TSDB mới vì có thể mất samples 14:00–14:20.

Một hệ thống có long-term storage có thể còn lịch sử cũ, nhưng phải xác minh retention, queryability và tenant identity của backend.

## 37. Retention change phải có phê duyệt dữ liệu và compliance

Các nhóm cần tham gia tùy tổ chức:

- SRE/observability owner: capacity, query/alerts, TSDB risk.
- Service owners: SLI/reporting windows, incident RCA.
- Security/privacy: retention tối đa, PII/secret in labels, access to backups.
- Compliance/audit: số ngày lưu bắt buộc và legal holds.
- Storage/DBA: CSI/PV/Snapshot/restore, DR topology.
- Release manager: rollout, stop conditions, rollback approval.

**Không giảm retention chỉ vì PVC sắp đầy** khi có nghĩa vụ pháp lý giữ dữ liệu. Cần mở incident/change khẩn cấp, backup/external storage/capacity và owner decision trước khi xóa.

## 38. Backup metadata và nguồn cấu hình phải đi cùng nhau

Ngoài TSDB blocks/snapshot, lưu các định danh **không chứa secrets**:

```text
Git commit SHA / source-of-truth revision
Prometheus image digest and version
Rendered config hash
Operator / Helm chart / CRD versions
StorageClass / PVC / SnapshotClass identifiers
TSDB path, WAL compression, feature flags
Retention size/time and external labels
Alertmanager endpoints and rule group identifiers
Remote Write destination names (without credentials)
Backup source and restore version compatibility
```

Một snapshot TSDB có thể query được nhưng nếu restore vào Prometheus có `external_labels` sai, alert routing và remote write dedup có thể hỏng. Bằng chứng cấu hình giúp phân biệt **mất data** với **dữ liệu có nhưng query selectors sai**.

## 39. Bảo vệ tính toàn vẹn khi kiểm restore: copy, không sử dụng bản gốc

**Không chạy Prometheus test trực tiếp trên thư mục backup bất biến**:

1. Restore từ backup sang volume/workdir **mới**, tách khỏi backup source.
2. Giữ source backup read-only/immutable; ghi checksums trước.
3. Đảm bảo chỉ có một Prometheus process mở destination data directory.
4. Sử dụng same/compatible Prometheus version đã xác minh.
5. Không dùng production remote write credentials/alert receivers trong restore test.
6. Tắt/khóa outbound writes và notification gửi ra production từ instance test.
7. Query lịch sử và data freshness tại **mốc snapshot**, không đòi data sau snapshot.
8. Ghi actual tested RTO và data coverage.

**Restore test có thể phát sinh WAL replay/compaction và làm thay đổi directory được phục hồi**, nên luôn test trên bản clone có thể hủy chứ không mở trực tiếp kho backup.

## 40. Cold restore từ TSDB snapshot vào directory mới

Snapshot API thường tạo một bộ **block directories** có thể nạp lại. Trong một môi trường lab **đã dừng instance test**:

```bash
# Ví dụ pseudo-workflow cho lab, không chạy trên live TSDB.
BACKUP=/mnt/backup-lab/prometheus/verified-snapshot
RESTORE=/mnt/restore-lab/prometheus-data

test -d "$BACKUP"
test ! -e "$RESTORE"
mkdir -p "$RESTORE"

# Sao chép nội dung snapshot vào ROOT của data directory mới,
# KHÔNG sao chép thư mục "snapshots" như một block duy nhất.
cp -a "$BACKUP"/. "$RESTORE"/

# Kiểm blocks có cấu trúc ULID/meta.json trước khi startup.
promtool tsdb list "$RESTORE"
```

### Tại sao không restore WAL ở đây?

TSDB snapshot API là **bộ dữ liệu snapshot nhất quán theo cơ chế server**, thường đã materialize phần head nếu không skip. Không trộn `wal/`/`chunks_head/` của một thời điểm khác vào snapshot, vì có thể tạo duplicate/OOO/corruption. Với cold full-directory copy phải dùng **quy trình riêng** tương thích version.

### Bước kế

Khởi động một Prometheus **lab process** có `--storage.tsdb.path` chỉ tới RESTORE; dữ liệu phải được query và đo time range trước khi chấp nhận backup.

## 41. Một Prometheus phục hồi cần được cô lập khỏi production

Khi chạy instance kiểm thử từ backup, cần:

```text
Restore instance:
  Namespace/VM: isolated lab
  Storage: NEW PVC / NEW filesystem path
  Query API: private-only
  Remote Write: disabled or points to test backend
  Alertmanager: disabled/test-only route
  Scrape targets: disabled or isolated synthetic endpoints
  External labels: restore_test="true", source fixed for comparison
  Retention: long enough to examine restored history
```

### Vì sao phải chặn outbound?

Nếu restore cùng `prometheus.yml` chứa remote write và alerting rules, một instance test có thể:

- Gửi data lịch sử lẫn labels trùng với source production tới remote backend.
- Tạo duplicate/out-of-order samples hoặc làm sai HA dedup.
- Phát lại alerts tới on-call.
- Scrape targets thật từ lab và ghi thêm samples vào clone.
- Chạm hệ thống có token/tenant quyền production.

**Khôi phục dữ liệu không được biến thành sự cố thứ hai.** Dùng config lab riêng, không mount production secrets, đảm bảo network egress/alert/remote routes đã được loại bỏ hoặc chặn trước startup.

## 42. Các bước nghiệm thu một restore

| Gate | Cách kiểm | Điều kiện pass |
| --- | --- | --- |
| Integrity | SHA-256 manifest, file count/size | Bản copy nguyên vẹn |
| Blocks | `promtool tsdb list` trên restore directory | Blocks hợp lệ, min/max time dự kiến |
| Startup | Isolated Prometheus logs/`/-/ready` | Không WAL/block corruption hoặc crash loop |
| History | Query range các cửa sổ cố định | Samples/labels/timestamps phù hợp snapshot |
| Coverage | So expected metric families/targets | Không thiếu bất thường trong backup window |
| Data boundaries | Oldest/latest sample per canary | RPO thực theo `skip_head` và snapshot time |
| Performance | Startup/compaction/query latency | RTO thực trong budget |
| Safety | Remote write/alerts egress test route | Không gửi data/alert tới production |
| Repeatability | Manifest/runbook/tool version | Người khác làm lại được |

**Chỉ sau khi pass những gates thích hợp mới đánh dấu `BACKUP_VERIFIED` trong change record.**

## 43. Query kiểm tính liên tục thời gian sau restore

Giả sử snapshot được tạo lúc 13:50 UTC, chọn các khoảng:

```text
Window A: trước snapshot 24 giờ
Window B: trước snapshot 60 phút
Window C: 13:40–13:50
Window D: sau snapshot 13:50–14:10 (KHÔNG mong đợi trong snapshot)
```

Ví dụ query ở restore instance:

```promql
# Gauge đại diện cho một target trong backup.
up{job="checkout",instance="checkout-a:8080"}

# Counter rate lịch sử nếu đủ samples.
rate(http_requests_total{job="checkout"}[5m])

# Số samples trong 1 giờ cho một time series canary.
count_over_time(up{job="checkout",instance="checkout-a:8080"}[1h])
```

**Query phải chạy ở evaluation timestamp nằm trong backup window**, không mặc định tại `now()` sau vài ngày; nếu dùng instant query tại thời điểm hiện tại, restored historical series có thể stale và trống hoàn toàn dù backup hợp lệ.

### Expected result

- Các khoảng thuộc snapshot có samples/labels tương ứng baseline.
- Khoảng sau snapshot có thể thiếu dữ liệu theo RPO; **không “làm đẹp” bằng fill zero hoặc interpolate**.
- Các series có explicit timestamps/recording rules có thể có khoảng thưa; phải dựa vào contract thật.

## 44. Query API có thể phục vụ nghiệm thu mà không cần quét toàn bộ data

API examples trong lab:

```bash
# Instant query tại timestamp cố định (Unix seconds, ví dụ).
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1796550000'

# Query range tại một khoảng được gắn với snapshot;
# timestamps bên dưới là minh họa, phải tính từ manifest.
curl -fsSG http://127.0.0.1:9090/api/v1/query_range \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=1796546400' \
  --data-urlencode 'end=1796550000' \
  --data-urlencode 'step=60s'
```

**Đừng dùng sample timestamps minh họa như bằng chứng của snapshot thật.** Build script verification nên lấy mốc từ manifest, so với baseline recorded query output và đảm bảo đúng tenant/labels. Nếu response HTTP 200 nhưng `result: []`, cần phân biệt expected no-data và restore lỗi.

## 45. Kiểm time range bằng blocks metadata

```bash
# Lệnh chỉ dùng trên DIRECTORY clone đã cô lập (không đọc live DB).
promtool tsdb list /mnt/restore-lab/prometheus-data
```

Với các blocks, cần kiểm:

- Số block và ULID; minTime, maxTime.
- Có các khoảng hở lớn bất thường so với baseline không?
- Block metadata/compaction sources có nhất quán?
- Có duplicate/overlap gây lỗi startup/query không?
- Các blocks dự kiến trước retention boundary còn không?
- Nếu snapshot `skip_head=true`, đã ghi khoảng recent data bị bỏ?

**Block coverage không đủ chứng minh correctness của từng series**. Nó là bước metadata verification nhanh, cần query representative metric families.

## 46. Backup artifact không nên bị source-of-truth tự động xóa

Một thay đổi GitOps có thể dọn các resources “không còn ở repo”, kể cả `VolumeSnapshot` hoặc PVC cũ, và storage reclaim policy có thể xóa underlying data.

### Phòng tránh

1. Đánh dấu backup resources có retention/owner/change ID.
2. Quản lý snapshots qua backup controller hoặc quy trình DR đã được cấp quyền.
3. Kiểm `VolumeSnapshotClass.deletionPolicy` và PV reclaimPolicy trước rollout.
4. Pin backup object/version IDs trong change record.
5. Tách lifecycle của backup khỏi lifecycle của release Helm/Operator.
6. Kiểm `helm uninstall`/namespace cleanup không kéo theo xóa backup cần giữ.
7. Xác minh quyền xóa backup tách khỏi quyền deploy.

**Một backup chỉ tồn tại ở nơi mà rollback automation sẽ xóa chính nó không phải phương án quay lui đáng tin.**

## 47. Quy trình backup theo thứ tự an toàn

```mermaid
flowchart TD
  A["Chốt change scope/RPO/RTO"] --> B["Preflight: version, capacity, baseline"]
  B --> C["Tạo TSDB/CSI/cold snapshot theo strategy"]
  C --> D["Transfer off-volume + encrypt"]
  D --> E["Hash/manifest + retention controls"]
  E --> F["Restore vào isolated new volume"]
  F --> G{"History/query/startup pass?"}
  G -->|Không| X["BLOCK: sửa backup/strategy"]
  G -->|Có| H["Approve change artifact"]
  H --> I["Canary/progressive rollout"]
  I --> J["Post-change verification"]
  J --> K{"SLO & data contract pass?"}
  K -->|Có| L["Close change + retain backup theo policy"]
  K -->|Không| R["Stop + rollback/restore theo runbook"]
```

**Nếu restore test fail, không thể dùng “snapshot API trả HTTP 200” để vượt gate.** Cần backup lại/đổi phương pháp, hoặc change authority chấp nhận rõ rủi ro có bằng chứng thay thế.

## 48. Plan mẫu trước thay đổi: scope, owner, mốc, điều kiện dừng

```text
Change: CHG-EXAMPLE-042
Module: Prometheus TSDB local storage
Target: prometheus-lab replica-1 (staging only)
Intent: move TSDB path to a new PVC
RPO: 5m; RTO: 30m

Before:
  - snapshot external transfer and checksum PASS
  - isolated restore PASS (query 24h/7d/30d)
  - replica-0 healthy with independent alerts

Canary:
  - stop only lab replica-1
  - mount restored new PVC
  - start with pinned compatible Prometheus

Stop:
  - readiness > RTO budget
  - historical query missing expected blocks
  - rule failures, data freshness or scrape coverage degraded
  - repeated WAL corruption or OOM

Rollback:
  - switch revision back to pinned image/config
  - remount original protected PVC (no concurrent writer)
  - validate historical + current data contract
```

Trong production, thay đổi phải đi qua GitOps/Operator/source-of-truth và change review, **không chạy script lab thay vì quy trình vận hành chính thức**.

## 49. Stop conditions phải đo data correctness, không chỉ health endpoint

| Trigger | Ý nghĩa | Quyết định gợi ý |
| --- | --- | --- |
| `/-/ready` thất bại quá ngưỡng | Instance chưa phục vụ | Stop/recover |
| Target count giảm ngoài kế hoạch | SD/scrape interruption | Stop/rollback |
| Historical query thiếu blocks/series | Restore/migration mất data | Stop, bảo vệ old PVC |
| `prometheus_tsdb_head_series` tăng bất thường | Label/cardinality change | Khoanh vùng |
| WAL replay/compaction errors | TSDB inconsistent hoặc resource pressure | Stop và điều tra |
| PVC available giảm sát reserve | Nguy cơ disk full | Stop/change capacity |
| Query p95/5xx tăng | Storage performance regression | Stop/rollback |
| Alert rule evaluations miss hoặc notifications fail | Mất chức năng giám sát | Stop |
| Remote Write lag tăng lâu dài | Cross-cluster history bị trễ | Triage sender/backend |

**Ngưỡng là một phần của change plan được duyệt trước rollout**, tránh thay ngưỡng sau khi thấy lỗi để tuyên bố PASS.

## 50. Rollback là quyết định: revert config, failback volume hay restore backup?

```mermaid
flowchart TD
  A["Change causes regression"] --> B{"Dữ liệu đã bị xóa/chuyển đổi?"}
  B -->|"Không; chỉ config/mount sai"| C["Revert pinned config/revision"]
  B -->|"Có thể; data path migration"| D{"Old TSDB/PVC còn nguyên?"}
  D -->|Có| E["Quiesce writers; failback old protected PVC"]
  D -->|Không| F["Restore verified backup to NEW volume"]
  B -->|"Retention đã xóa blocks"| G["Restore lịch sử vào isolated read instance"]
  F --> H["Validate time range + RPO gap"]
  E --> H
  C --> H
  G --> H
```

### Phân biệt kết quả

- **Config rollback:** phục hồi cấu hình, **không phục hồi samples đã xóa**.
- **Volume failback:** quay về old disk có thể làm mất samples được ghi vào new disk trong khoảng cutover.
- **Snapshot restore:** quay về mốc backup, với RPO gap giữa backup và hiện tại.
- **Historical read sidecar:** giữ hiện tại trong live instance, đưa lịch sử cũ ra instance riêng; cần query architecture để kết hợp nếu muốn.

**Không có phương án “ghi đè live TSDB bằng snapshot rồi vẫn giữ nguyên toàn bộ recent data” mặc định.** Việc merge blocks/WAL có overlap cần công cụ/thiết kế và thử nghiệm riêng.

## 51. Khi rollback khởi động được nhưng dữ liệu thực ra đã hỏng

Một Prometheus có thể trả HTTP 200 và `up=1` ngay sau failback, nhưng:

- Đang chạy với TSDB trống do mount sai.
- Đã mất blocks cũ vì retention.
- Metrics mới được scrape nhưng history trước cutover trống.
- Recording/alerting rules không có đủ inputs.
- External labels đổi khiến Grafana/Remote Write không tìm thấy series.
- Quay về replica có data gaps ở khoảng outage.

### Điều kiện hoàn tất

Phải query representative metrics ở **các mốc trước/giữa/sau thay đổi**, kiểm expected series count/labels, xác nhận Alertmanager/remote path và ghi **missing-data periods** nếu có. “Pod Running” chỉ là một tín hiệu nền.

## 52. Evidence package để change authority xem trước khi approve

```text
change-id/
  plan.md                  # scope, owners, RPO, RTO, risk, rollback
  versions.json            # source/target binary + chart + CRD
  baseline.json            # query times, target counts, PVC capacity
  backup-manifest.json     # immutable backup ID, data window, skip_head
  sha256-checksums.txt     # hashes after offsite transfer
  restore-test.json        # tested version, query results, duration
  rendered-diff.txt        # config/PVC/retention/permissions changes
  approval-record          # review and change authorization
  post-change.json         # actual SLO verification or rollback evidence
```

**Sơ đồ gói bằng chứng, không yêu cầu tạo các files đó trong bài học.** Các artifacts production có thể chứa topology/labels nhạy cảm; redact trước khi share và cất ở nơi hạn chế quyền.

## 53. Bằng chứng timestamp cần thống nhất UTC và identity

Sự cố thường có nhiều mốc:

| Mốc | Ý nghĩa |
| --- | --- |
| `T_snapshot_start` | Bắt đầu tạo snapshot |
| `T_snapshot_complete` | Snapshot data được tạo xong |
| `T_backup_offsite` | Backup đã nằm ngoài nguồn |
| `T_hash_verified` | Transfer/integrity check pass |
| `T_restore_test_pass` | Isolated restore query pass |
| `T_cutover` | Mốc switch to new volume/revision |
| `T_failure` | Lỗi được phát hiện |
| `T_rollback` | Quay lại revision/volume/restore |
| `T_service_restored` | Query/scrape/alert lại đạt |

**RPO thực dựa trên latest recoverable sample**, không chỉ snapshot request timestamp. Timestamp đầu/cuối backup, head option và time range của sample mới nhất có thể khác. Đừng tính RPO bằng độ chênh giữa giờ bấm nút và giờ hiện tại một cách máy móc.

## 54. Kế hoạch retention cho các bản backup riêng

| Bản sao | Ví dụ giữ | Mục tiêu |
| --- | --- | --- |
| Snapshot tạm trên PVC | Chỉ cho transfer/verify | Giảm chiếm disk live |
| Backup daily ngoài PVC | 7–30 ngày | Khôi phục sự cố gần |
| Pre-change immutable backup | Tới khi qua observation+policy | Rollback thay đổi rủi ro |
| Weekly/monthly archives | Theo compliance/SLO | Lịch sử dài hạn |
| DR copy region khác | Theo RPO/zone risk | Phòng failure domain |
| Restore drill copies | Xóa có kiểm soát sau test | Không giữ dữ liệu nhạy cảm vô hạn |

**Các số ngày chỉ minh họa**, không là retention policy mặc định. Cần xét storage cost, quyền/legal hold, PII, encryption keys, khu vực lưu trữ được phép và khả năng truy cập khi region outage.

## 55. Bảo đảm backup không làm Prometheus hết disk

Một snapshot job thành công nhưng lấp đầy PVC có thể khiến TSDB không append được, kéo theo mất scrape/alerts. Vì vậy:

1. Đo filesystem available trước khi tạo.
2. Giới hạn concurrent snapshots/transfers.
3. Theo dõi Prometheus TSDB compaction và WAL/disk IO.
4. Đưa snapshot ra volume/remote storage riêng càng sớm càng tốt.
5. Có cleanup policy **chỉ sau external copy verified**.
6. Kiểm backup không chứa stale orphan snapshots nhiều ngày.
7. Cảnh báo khi free disk xuống dưới headroom cần thiết cho compaction.
8. Nếu không đủ headroom, chọn cold backup/staging or volume expansion có phê duyệt.

**Không dùng chính Admin API DeleteSeries/CleanTombstones** như biện pháp tạo khoảng trống khẩn cấp khi chưa có incident approval; có thể xóa dữ liệu cần phục hồi.

## 56. Runbook A — Retention giảm và lịch sử 30 ngày biến mất

**Triệu chứng:** Sau khi đổi retention từ 30d xuống 7d, Grafana không còn lịch sử; revert về 30d vẫn không hồi phục blocks cũ.

### Thứ tự xử lý

1. Ghi timestamp, source-of-truth config, retention flags và runtime config.
2. Xác minh backup trước change có thời gian cần phục hồi và `skip_head` phù hợp.
3. Kiểm blocks/series hiện còn tại instance live, không xóa thêm dữ liệu.
4. Kiểm long-term/remote backend có lịch sử được giữ riêng không.
5. Không restart liên tục với hy vọng retention rollback khôi phục blocks.
6. Giữ live PVC nguyên vẹn để không mất các samples mới sau change.
7. Restore snapshot đã kiểm **sang historical instance cô lập**.
8. Query fixed historical windows trên restore instance và so baseline.
9. Nếu cần truy vấn kết hợp data mới và lịch sử, dùng query layer được duyệt thay vì copy chồng TSDB.
10. Ghi gap/RPO, khắc phục chính sách retention và tạo regression gate.

**Kết luận:** Retention cleanup là **xóa dữ liệu**, không chỉ thay tham số. Rollback YAML không tạo lại blocks đã xóa.

## 57. Runbook B — Prometheus tạo TSDB trống sau đổi path/PVC

**Triệu chứng:** Pod Ready, `up=1`, nhưng data chỉ bắt đầu từ mốc deploy.

### Checklist

1. Đọc đúng `--storage.tsdb.path` của process đang chạy.
2. Kiểm `volumeMount.mountPath`, `subPath` và PVC binding/StorageClass.
3. So UID/GID, filesystem permissions, `fsGroup` và mount read-only.
4. So số block ULIDs/data size expected với destination thực tế.
5. Kiểm restore đã copy **nội dung snapshot vào data root**, không lồng sai một cấp folder.
6. Kiểm volume trống có che dữ liệu trong container image không.
7. Xem startup logs và WAL replay; xác định có tạo database mới không.
8. Giữ old volume bảo vệ cho failback, không xóa hoặc ghi đè.
9. Restore verified snapshot vào **new volume khác** với đúng version.
10. Query các mốc 1h/24h/7d trước cutover và samples mới sau cutover.

**Bằng chứng:** `promtool tsdb list` trên clone, flags, volume identity và sample min/max time. Pod Running không chứng minh migration đạt.


## 58. Runbook C — CSI snapshot tạo được nhưng restore PVC không thành công

**Triệu chứng:** `VolumeSnapshot` tồn tại nhưng `readyToUse=false`, hoặc PVC phục hồi Pending/mount thất bại.

### Phân tích

1. Kiểm CSI driver thực sự hỗ trợ snapshot và restore.
2. Kiểm CRDs/controller/sidecar csi-snapshotter đã được cài đúng version.
3. Kiểm `VolumeSnapshotClass.driver` có khớp source PVC/StorageClass không.
4. Đọc `VolumeSnapshot.status.error`, SnapshotContent binding và events.
5. Kiểm snapshot backend thực còn và `deletionPolicy` chưa xóa nó.
6. Kiểm restore PVC `dataSource` đúng name, kind, apiGroup và namespace.
7. Dung lượng PVC đích đủ chứa snapshot và đáp ứng CSI provider minimum.
8. Kiểm `storageClassName`, `volumeMode`, access mode, node/zone topology.
9. Kiểm cloud storage quotas và IAM của CSI controller.
10. Chỉ sau khi bound/mount được mới kiểm Prometheus restore startup/query.

**Không** sửa thủ công CSI snapshot handles, xóa PVC nguồn hoặc dùng production data làm thử nghiệm khi chưa có storage admin approval.

## 59. Runbook D — Snapshot làm PVC sắp hết dung lượng

**Triệu chứng:** API snapshot trả success, nhưng PVC free giảm và Prometheus WAL/compaction bắt đầu gặp `no space left on device`.

1. Tạm dừng **các snapshot jobs mới**; giữ nguyên backup công việc đang hoàn tất cho tới khi đánh giá.
2. Kiểm volume free, WAL, `chunks_head`, `snapshots` và active compaction.
3. Xác minh bản snapshot nào đã transfer **ra ngoài PVC** và có checksum/restore PASS.
4. Chỉ dọn snapshot **tạm đã verified** theo backup retention/change policy.
5. Nếu chưa có bản verified, mở rộng capacity hoặc đổi backup strategy có approval.
6. Không tự xóa block ULIDs/WAL/chunks_head để giải phóng dung lượng.
7. Theo dõi Prometheus appends, query availability, `up`, compaction và PVC pressure.
8. Ghi incident/RPO nếu có samples không được append/scrape trong thời gian disk full.
9. Điều chỉnh lịch backup tránh compaction peak và thiết lập quota/concurrency.
10. Lưu bằng chứng disk trước/sau change và external backup restore integrity.

**Lưu ý:** Xóa snapshot nằm trên cùng PVC có thể giải phóng không nhiều dung lượng nếu có hardlinks hoặc storage-level shared blocks; đo actual filesystem bytes sau cleanup.

## 60. Runbook E — Upgrade xong không mở được TSDB, downgrade cũng fail

**Triệu chứng:** binary mới khởi động lỗi, binary cũ báo WAL/block format không hỗ trợ.

### Điều tra và phục hồi

1. Dừng vòng lặp restart/downgrade nếu liên tiếp fail; bảo vệ evidence.
2. Ghi source/target Prometheus versions, image digests và feature flags.
3. Đọc logs để tách corruption, WAL compression, format incompatibility, permission và storage exhaustion.
4. Kiểm release notes và khả năng downgrade được hỗ trợ.
5. **Không xóa WAL** chỉ vì binary cũ không đọc được; việc đó có thể làm mất recent samples.
6. Chọn pre-upgrade snapshot đã tạo bằng source binary và **đã restore-tested**.
7. Tạo PVC mới từ bản backup, chạy source-compatible binary trong isolated test.
8. Query các cửa sổ lịch sử và verify rule/label contract.
9. Đánh giá samples sau snapshot có nằm ở HA/remote backend không.
10. Chỉ cutover khi Prometheus `/-/ready`, query, scrape và alerts đạt điều kiện.
11. Ghi RPO thực, data gaps và quyết định version pinning cho lần nâng cấp sau.

**Không giả định image rollback là data rollback.** Binary mới đã ghi format mới có thể khiến binary cũ không thể tiếp tục trên cùng data directory.


## 61. Runbook F — WAL corruption sau lỗi filesystem hoặc power loss

**Triệu chứng:** Prometheus crash-recovery báo corrupt WAL/checkpoint, không `/-/ready` hoặc startup lặp lại.

### Phân biệt nguyên nhân

- Filesystem I/O errors, volume readonly, checkpoint/segment truncated.
- WAL/head bị copy không nhất quán từ một live filesystem backup.
- Binary/feature format mismatch sau upgrade.
- OOM/crash giữa compaction nhưng WAL replay vẫn có thể phục hồi.
- CSI storage failure, node disk pressure hoặc filesystem không được hỗ trợ.

### Cách làm

1. Thu logs, Prometheus build ID, CSI/node I/O errors và affected volume.
2. Dừng restart loop và giữ nguyên forensic copy của storage.
3. Xác minh backup ngoài volume và source version.
4. Tạo isolated restore clone từ snapshot/cold backup đã kiểm.
5. Dùng `promtool tsdb list`/`analyze` trên **clone** tương thích version.
6. Khôi phục vào new PVC thay vì sửa trực tiếp original.
7. Chỉ xem việc loại corrupted segment/block như **biện pháp cuối** trên clone, có owner chấp thuận và RPO ghi rõ.
8. Sau recovery, query 1h/24h/7d, kiểm recent samples và historical gaps.
9. Phân tích root cause ở CSI/filesystem/capacity để tránh lặp lại.

**Không xóa WAL/TSDB block trong production khi chưa có verified backup và đánh giá data loss.**

## 62. Runbook G — PVC resize thành công trên API nhưng Pod không thấy dung lượng mới

**Triệu chứng:** PVC `spec.resources.requests.storage` tăng, nhưng `df` hoặc `status.capacity` vẫn cũ.

1. Kiểm `StorageClass.allowVolumeExpansion` và CSI plugin version.
2. So `PVC.spec.resources.requests` với `PVC.status.capacity` và PV status.
3. Đọc events, `allocatedResourceStatuses` (nếu Kubernetes version expose).
4. Kiểm backend block device đã expand chưa, storage pool còn quota không.
5. Kiểm có bước filesystem resize riêng hoặc remount/restart được hỗ trợ không.
6. Kiểm disk capacity **bên trong container** sau khi expansion hoàn tất.
7. Không đổi `spec.resources.requests` xuống nhỏ hơn actual capacity để “rollback”.
8. Nếu CSI expansion fail, xử lý qua vendor/controller-approved recovery flow.
9. Nếu cần smaller volume, tạo volume khác và verified copy/restore riêng.
10. Lưu PVC/CSI events và query/disk baselines trong change evidence.

**Rollback ở đây có thể là sửa capacity allocation hoặc migrate sang PVC mới**, không phải thu nhỏ PVC hiện hành bằng một YAML revert.

## 63. Runbook H — Restore TSDB đạt nhưng Grafana vẫn No Data

**Triệu chứng:** Blocks có trong clone, `promtool tsdb list` pass, nhưng dashboard không có lịch sử.

1. Kiểm restored Prometheus `/-/ready` và query trực tiếp với timestamp nằm **trong snapshot window**.
2. Kiểm Grafana datasource UID/URL/tenant có trỏ restored historical instance không.
3. So labels `cluster`/`instance`/`job` và external labels đã dùng trong dashboard.
4. Kiểm time range mặc định có đang chỉ hiển thị vài phút mới nhất không.
5. Kiểm remote/global query frontend có biết historical source không, cache còn stale không.
6. Kiểm recording rule series được restore có tên/labels như trước không.
7. Nếu query trực tiếp có dữ liệu mà Grafana rỗng, xử lý datasource/selectors/ACL.
8. Nếu query trực tiếp cũng rỗng, kiểm snapshot head option, blocks và series coverage.
9. Không đổ thêm blocks vào **live PVC** để chữa một query path issue.
10. Ghi phân biệt data integrity vs routing/query discovery trong incident.

**Restore data thành công và người dùng xem được dữ liệu là hai kiểm chứng khác nhau.**


## 64. Runbook I — Backup hash hợp lệ nhưng restore fail

**Triệu chứng:** SHA-256 manifest PASS, nhưng test Prometheus fail startup hoặc expected samples không còn.

### Nguyên nhân có thể

- Hash được tính trên **một bản backup đã thiếu dữ liệu ngay từ đầu**.
- `skip_head=true` nhưng kỳ vọng recent samples còn trong snapshot.
- Copy live TSDB thiếu WAL/head nhất quán.
- Sai restore folder depth hoặc copy thư mục `snapshots/` thay vì nội dung snapshot.
- Binary version/feature compatibility không phù hợp.
- Restore thiếu permissions/owner/SELinux/FSGroup hoặc disk capacity.
- Block có corruption/overlap hay tombstone/compaction metadata sai.
- Backup transfer bảo toàn bytes nhưng mất link semantics/permissions.

### Cách xử lý

1. Giữ bản backup gốc **immutable**, không sửa để chữa lỗi.
2. Tạo clone mới cho lần thử khắc phục.
3. Kiểm backup manifest source, version, data window, `skip_head`.
4. Kiểm folder layout và metadata trên clone.
5. Kiểm checksum và permissions riêng; hash không chứng minh application-consistency.
6. Xem startup logs/`promtool tsdb list` và sample queries.
7. Nếu backup sai, tạo backup mới bằng phương pháp khác được kiểm tra, không lấy hash PASS làm bằng chứng đủ.
8. Cập nhật runbook/check gates để lỗi không tái diễn.

**Chỉ khi restore/query có kết quả mới có thể dùng snapshot làm rollback evidence.**

## 65. Runbook J — HA giữ uptime nhưng dữ liệu trước/sau failback bị phân mảnh

**Triệu chứng:** Replica A có history trước 14:00, replica B có samples sau 14:00; global query bị gap, duplicate hoặc không đồng nhất.

1. Lập timeline UTC của từng replica, backup, cutover, failback.
2. Query lịch sử trực tiếp **mỗi replica** thay vì chỉ qua global dedup.
3. So external labels và HA replica identity contract.
4. Kiểm WAL/blocks thời gian trước, trong và sau change.
5. Kiểm remote backend có đầy đủ series không, không mặc định.
6. Phân biệt missing samples thực với query frontend routing/cache.
7. **Không merge blocks của hai replicas vào một TSDB path thủ công**.
8. Nếu cần, restore historical data vào instance cô lập và thiết kế query aggregation phù hợp.
9. Kiểm alerts/rules ownership để tránh hai replicas gửi duplicate pages.
10. Ghi RPO/data gaps và yêu cầu regression testing cho HA change.

**HA giúp availability nhưng không tự tạo cơ chế backup/PITR/merge TSDB.** Một incident có thể được phục vụ query tốt trong lúc hai replicas chứa các khoảng lịch sử khác nhau.


## 66. Lab A — Thiết kế RPO/RTO trước khi chụp snapshot

**Môi trường lab:** Prometheus giả định scrape 15s, head data mới trong khoảng vài giờ, retention 30d, PVC 300Gi.

### Dữ liệu đầu bài

| Thuộc tính | Giá trị lab |
| --- | --- |
| Pre-change snapshot time | 13:50 UTC |
| Failure detected | 14:35 UTC |
| Backup transferred/verified | 13:55 UTC |
| RPO target | 5m |
| RTO target | 30m |
| Restore measured duration | 22m |

### Câu hỏi

1. Snapshot 13:50 có đáp ứng RPO 5 phút cho sự cố phát hiện lúc 14:35 không?
2. RTO 30 phút có vẻ khả thi không nếu test restore 22 phút?
3. Nếu `skip_head=true`, RPO có thể lớn hơn thế nào?
4. Có thể khai báo “zero data loss” khi HA replica vẫn scrape không?

### Đáp án

1. **Không tự động.** Khoảng thời gian từ snapshot đến failure tới 45 phút và có thể mất recent samples nếu không có bản sao khác; RPO phải dựa trên latest recoverable sample.
2. **Có thể**, nhưng 22 phút chỉ là measured lab duration; cần cộng cutover/validation/alert recovery và reserve.
3. Có thể thiếu dữ liệu chưa compact trước cả 13:50; phải đo actual sample cutoff.
4. Không; HA chỉ cung cấp thêm nguồn nếu **đã kiểm coverage/recovery** của replica và backend, không bảo đảm PITR.

### Nghiệm thu

Viết một change plan ghi clearly RPO feasibility, fallback sources, stop conditions và người quyết định nếu RPO không đạt.

## 67. Lab B — Đọc cấu trúc snapshot và nhận biết backup giả

**Không đọc, xóa hay chỉnh sửa production TSDB.** Dùng bộ snapshot giả định trong môi trường thực hành riêng:

```text
lab-tsdb/
  01H...A/meta.json
  01H...A/index
  01H...A/chunks/
  01H...B/meta.json
  01H...B/index
  01H...B/chunks/
  wal/
  chunks_head/
  snapshots/20261206T033000Z-a1b2c3d4/
    01H...A/
    01H...B/
    01H...H/   # materialized head block (nếu có)
```

### Câu hỏi

- Nếu chỉ zip `lab-tsdb/wal/` có phải backup đầy đủ history?
- Nếu chép chỉ `snapshots/` mà không giữ tên snapshot và không có inventory, có dễ khôi phục?
- Nếu copy cả live directory trong lúc compaction có an toàn mặc định?
- Tại sao `snapshots/...` cùng PVC chưa phải DR backup?

### Đáp án

- **Không:** WAL không chứa toàn bộ historical blocks.
- Có thể thiếu metadata/bằng chứng; cần xác định snapshot contents/root và version/time range.
- **Không:** block retention/compaction và head writes có thể thay đổi đồng thời.
- Cùng PVC mất thì snapshot cũng có thể mất; phải transfer off-volume.

### Nghiệm thu

Vẽ lại đường snapshot → transfer → manifest → restored **new** TSDB root, không coi `snapshots/` là root startup.

## 68. Lab C — Kiểm backup checksum và tính nguyên vẹn

**Mục tiêu:** tạo/hash/verify một **bản snapshot lab đã tồn tại**; không tạo thêm file trong module đang biên soạn.

```bash
# Giả định thư mục lab snapshot đã được copy sang backup volume.
cd /mnt/backup-lab/prometheus/verified-snapshot

find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum \
  > /mnt/backup-lab/prometheus/verified-snapshot.sha256

sha256sum -c /mnt/backup-lab/prometheus/verified-snapshot.sha256
```

### Mutation test

1. Giữ bản backup gốc immutable.
2. Copy snapshot sang một directory test khác.
3. Đổi một byte trong **bản test** (không sửa gốc).
4. Chạy `sha256sum -c` và xác nhận mismatch.
5. Tạo clone mới từ bản gốc và xác nhận hash PASS.

### Câu hỏi

Hash PASS chứng minh snapshot query được không?

**Đáp án:** Không. Hash chỉ chứng minh bytes không đổi; vẫn cần application-consistent backup, source version/metadata và isolated restore/query test. Nếu manifest và snapshot cùng bị thay bởi attacker, hash riêng không đủ; cân nhắc signed attestation/immutable store.

### Nghiệm thu

Evidence gồm file count, bytes, checksum count, created UTC, source TSDB path/version và restore run ID.


## 69. Lab D — So sánh `skip_head=false` với `skip_head=true`

**Chỉ trên Prometheus lab có Admin API đã được phê duyệt.** Có hai snapshots tạo gần cùng một mốc:

```bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'

curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

Không dùng một snapshot test để chụp production rồi upload sang chat. Đây là bài tập về **độ đầy đủ của sample window**.

### Thực hành

1. Ghi snapshot names, timestamps và TSDB version.
2. Chuyển cả hai ra **off-volume sandbox** riêng, hash.
3. Restore mỗi snapshot vào **một new data directory** riêng.
4. Query cùng target/metric family tại các mốc thời gian gần snapshot.
5. Ghi latest recoverable timestamp của từng bản, không chỉ folder size.
6. Đo restore runtime/space requirement.
7. So các kết quả với RPO 5m được đặt trước.

### Đáp án

Snapshot có `skip_head=true` thường bỏ dữ liệu chỉ có trong head, nên có thể mất recent history nhiều hơn. Không được lấy `snapshot completed at 13:50` làm `latest recoverable sample == 13:50` nếu chưa query.

### Nghiệm thu

Báo cáo hai RPO thực, hai restore test results và quyết định backup strategy, có thể là giữ head hoặc bổ sung WAL-consistent cold/independent backup.

## 70. Lab E — Restore một CSI snapshot thành new PVC

**Điều kiện:** Staging Kubernetes có CSI snapshot CRDs/controller/driver, đúng StorageClass và namespace lab.

### Bước 1 — Xác minh snapshot đã có

```bash
kubectl -n monitoring-lab get volumesnapshot prometheus-lab-prechange
kubectl -n monitoring-lab describe volumesnapshot prometheus-lab-prechange
```

### Bước 2 — Xem manifest new PVC ở mục 26

Các trường phải xác minh: `dataSource.kind: VolumeSnapshot`, `apiGroup: snapshot.storage.k8s.io`, source snapshot name, volume mode, class, capacity và access mode.

### Bước 3 — Deploy vào staging theo quyền được cấp

Không tạo PVC có tên trùng PVC production. Dùng new claim và một Prometheus restore Pod test không có remote write/alerts outbound.

### Bước 4 — Kiểm kết quả

| Tiêu chí | Expected |
| --- | --- |
| Snapshot readyToUse | true |
| New PVC Bound | Có |
| Pod mount | Không permission/mount errors |
| TSDB blocks | `promtool tsdb list` trên clone hợp lệ |
| Prometheus Ready | Có |
| Historical queries | Samples thuộc snapshot window |
| Notifications/remote writes | Không có traffic ra production |

### Negative scenario

Nếu `VolumeSnapshotClass.driver` không khớp source PVC, test phải **BLOCK**, không chuyển sang copy volume tùy tiện. Nếu snapshot live là crash-consistent, restore test phải chứng minh WAL replay/TSDB integrity thực tế.

## 71. Lab F — Rollback retention sau khi blocks đã xóa

**Chỉ là tabletop exercise**, không giảm retention trên production để thử.

### Tình huống

```text
12:00 backup toàn bộ 30 ngày history
12:10 retention mới 7 ngày được áp dụng
12:30 blocks ngày thứ 8–30 bị xóa
12:40 phát hiện vi phạm retention obligation
12:45 revert retention thành 30 ngày
```

### Câu hỏi

1. Bản server live có tự quay lại lịch sử 30 ngày không?
2. Nếu restore snapshot 12:00 đè lên live TSDB, data mới 12:00–12:45 sẽ ra sao?
3. Phương án ít rủi ro hơn là gì?

### Đáp án

1. **Không.** Cleanup là xóa blocks.
2. Data mới có nguy cơ mất khi overwrite; cũng có thể gặp overlap/format inconsistency nếu trộn bừa files.
3. Giữ live TSDB và khôi phục snapshot vào **historical instance cô lập**; nếu cần kết hợp read path, thiết kế query layer phù hợp, xác minh labels/ranges và RPO.

### Nghiệm thu

Change record phản ánh data recovery scope, storage access, historical read strategy và compliance sign-off; không đóng chỉ vì YAML cũ được reapply.


## 72. Lab G — Canary đổi `--storage.tsdb.path` và kiểm điều kiện dừng

**Môi trường:** hai PVC lab; revision A dùng source TSDB, revision B dùng restored target TSDB.

### Baseline giả định

```text
Before (revision A):
  Pod Ready: true
  Critical targets expected/active: 12/12
  Oldest retained data: 30 days
  prometheus_tsdb_head_series: 450000
  Alert rule evaluation failures: 0/15m
  PVC used: 180Gi/300Gi

Expected after (revision B):
  Same critical target identities and metric families
  Historical query windows unchanged up to snapshot RPO
  No corruption, OOM or unexpected retention cleanup
  PVC headroom >= prescribed budget
```

### Các bước

1. Backup, off-volume hash và restore trên new PVC PASS.
2. Ngừng chỉ **lab replica** rồi chuyển mount/path theo GitOps lab revision.
3. Quan sát startup/WAL/block compaction logs và `/-/ready`.
4. Query 24h/7d/30d với cùng labels và fixed evaluation times.
5. Kiểm `up` và last sample freshness khi scrape đã hồi phục.
6. Kiểm rule evaluation output/Alertmanager test receiver.
7. So CPU/RSS, disk and query p95 với baseline.
8. Nếu thiếu critical historical series, **stop** và giữ original PVC nguyên vẹn.
9. Khi PASS, giữ old PVC theo retention/change policy; không xóa ngay.
10. Đính kèm timeline and actual RTO/RPO.

### Đáp án

Nếu Pod Ready nhưng oldest query chỉ thấy 2 phút dữ liệu, **FAIL** dù `up=1`. Sửa mount/path hoặc restore source, không “thông qua tạm” rồi hứa phục hồi về sau.

## 73. Lab H — Diễn tập failback và đánh giá RPO sau cutover

**Chỉ tabletop/staging.**

### Tình huống

```text
13:40  Backup snapshot completed and verified
14:00  Switch to new PVC B
14:15  Queries on B fail
14:20  Failback to original PVC A
14:30  Restore service and queries
```

### Thực hành

1. Xác định RTO theo thời điểm failure 14:15 → full recovery 14:30 = **15 phút** (mô hình).
2. Xác định **latest recoverable sample** trên PVC A tại 14:20; không mặc định A có scrape data trong thời gian B chạy.
3. Kiểm samples 14:00–14:20 có nằm trong HA/remote backend không.
4. Tạo incident timeline gồm old/new PVC identities và config/image digests.
5. Test read-only query từng source để tìm gaps/overlaps.
6. Đánh giá có cần historical read-only instance cho B hay không.
7. Kiểm alerting/rules sau failback.
8. Viết follow-up: migration retry cần preflight nào mới tránh lỗi.

### Đáp án

**Failback volume có thể khôi phục uptime nhưng để lại gap dữ liệu**, vì PVC A có thể không được cập nhật sau 14:00. RTO 15 phút không chứng minh RPO 5 phút. Phải đo actual latest recoverable timestamp hoặc chứng minh nguồn HA/remote khác giữ những samples đó.

### Điều kiện nghiệm thu

Ghi cả `SERVICE_RECOVERED` và `DATA_RECOVERY_ASSESSED`, không gộp thành một ô “PASS”. Bản failback evidence được review trước khi đóng change.


## 74. Bài tập tự đánh giá (30 câu có đáp án)

### Bài 1 — Snapshot TSDB nằm cùng PVC đã là backup DR?

**Đáp án:** Chưa. PVC corruption/deletion có thể mất cả data và snapshot. Phải chuyển sang kho ngoài failure domain, xác minh checksum và restore được.

### Bài 2 — `skip_head=true` có ý nghĩa gì đối với RPO?

**Đáp án:** Bỏ qua dữ liệu chỉ còn trong TSDB head, làm tăng khoảng recent samples thiếu khi chỉ khôi phục snapshot. Phải đo latest recoverable timestamp, không coi snapshot time là cutoff chính xác.

### Bài 3 — Backup file-level trong lúc Prometheus đang ghi có bảo đảm nhất quán?

**Đáp án:** Không. WAL/head/compaction/block deletion thay đổi đồng thời. Dùng TSDB snapshot API hoặc graceful-stop cold backup; CSI live snapshot phải được test crash-consistency.

### Bài 4 — Tại sao chỉ copy `wal/` không đủ cho 30 ngày dữ liệu?

**Đáp án:** Historical samples đã compact nằm trong block ULID directories. WAL chủ yếu bảo vệ phần recent head/crash recovery, không phải toàn bộ retention.

### Bài 5 — Tại sao chỉ copy các blocks mà bỏ `wal/` có thể mất dữ liệu?

**Đáp án:** Recent samples chưa compact vào persistent blocks. Bỏ WAL/head có thể tạo bản backup blocks nhất quán hơn nhưng RPO gap lớn hơn.

### Bài 6 — Admin API snapshot có bật mặc định không?

**Đáp án:** Không. Cần `--web.enable-admin-api`; phải giới hạn mạng/auth và có phê duyệt vì Admin API còn có các routes thay đổi/xóa dữ liệu.

### Bài 7 — Snapshot API thành công có đồng nghĩa restore-test PASS?

**Đáp án:** Không. Nó mới tạo snapshot trong data directory. Cần transfer off-volume, checksum, isolated restore và query time ranges.

### Bài 8 — `VolumeSnapshot` Kubernetes có nhất thiết application-consistent?

**Đáp án:** Không. Nó là snapshot cấp CSI/storage, có thể chỉ crash-consistent; cần ứng dụng phối hợp quiesce hoặc restore test để chứng minh TSDB đúng.

### Bài 9 — VolumeSnapshotClass `deletionPolicy: Delete` có rủi ro gì?

**Đáp án:** Xóa VolumeSnapshot object có thể kéo theo underlying snapshot bị xóa. Chọn retention/ownership theo policy DR, không xóa nhầm resource đang bảo vệ change.

### Bài 10 — `persistentVolumeReclaimPolicy` và `VolumeSnapshotClass.deletionPolicy` là một?

**Đáp án:** Không. PV reclaimPolicy kiểm đời sống PV sau PVC; snapshot deletionPolicy kiểm underlying VolumeSnapshotContent/storage snapshot. Phải review riêng.

### Bài 11 — PVC từ 100Gi expand lên 200Gi, rollback YAML về 100Gi có shrink được?

**Đáp án:** Không. Kubernetes không hỗ trợ giảm kích thước PV/PVC trực tiếp theo cách đó; cần xử lý resize failure hoặc migrate/restore sang volume mới nếu thật sự muốn nhỏ hơn.

### Bài 12 — Đổi retention 30d → 7d rồi revert 30d có khôi phục 23 ngày cũ?

**Đáp án:** Không. Blocks bị retention xóa sẽ không tự quay lại. Phải restore từ backup/remote store nếu tồn tại và kiểm dữ liệu.

### Bài 13 — Vì sao backup của Prometheus không đồng nghĩa backup Alertmanager?

**Đáp án:** TSDB snapshot chỉ chứa metrics data. Alertmanager config/silences/state, Grafana dashboards, Prometheus rules và secrets cần quy trình backup/version riêng.

### Bài 14 — Hai Prometheus HA replicas có đủ bảo vệ khỏi xóa retention sai cùng lúc?

**Đáp án:** Không. Cả hai có thể cùng nhận wrong config. HA tăng availability nhưng không thay immutable backup/restore strategy.

### Bài 15 — Vì sao phải pin image digest và TSDB format version?

**Đáp án:** Binary mới có thể thay WAL/block format, native histogram support hoặc flags; không phải mọi data directory đã được version mới ghi đều downgrade được an toàn.


### Bài 16 — Một snapshot hash PASS nhưng Prometheus test không khởi động; backup đạt chưa?

**Đáp án:** Chưa. Hash chỉ xác minh bytes. Có thể snapshot thiếu head, sai folder level, format không tương thích hoặc consistency lỗi. Cần isolated restore test.

### Bài 17 — RPO 5m, snapshot hoàn tất lúc 13:50, failure 14:35; RPO chắc đạt?

**Đáp án:** Không. Latest recoverable sample có thể cách failure đến 45 phút hoặc lâu hơn nếu bỏ head. Phải có backup khác/HA/remote được kiểm.

### Bài 18 — RTO 30m, restore test mất 22m; có thể cam kết đạt?

**Đáp án:** Chưa chắc. Còn thời gian provisioning, quyền mount, startup/WAL replay, query validation, cutover và on-call decision. Cần diễn tập end-to-end.

### Bài 19 — Vì sao phải query tại timestamp trong backup window?

**Đáp án:** Instance phục hồi chỉ có samples trước snapshot; query `now()` sau một thời gian có thể rỗng vì staleness/lookback dù TSDB history còn nguyên.

### Bài 20 — Có thể dùng `up=1` để chứng minh data 30 ngày đã restore?

**Đáp án:** Không. `up=1` chỉ nói scrape hiện tại; phải query historical ranges/metric families và kiểm oldest/latest sample times.

### Bài 21 — Có thể chạy restore test trên thư mục backup gốc bất biến?

**Đáp án:** Không nên. Startup có thể ghi WAL/replay/compaction làm thay đổi directory. Dùng một clone mới, backup source read-only.

### Bài 22 — Restore instance có nên dùng remote write token của production?

**Đáp án:** Không. Nó có thể gửi duplicate/old samples và gây sai HA dedup; dùng credentials test-only hoặc disable outbound remote/alerting trong instance cô lập.

### Bài 23 — Backup cùng region nhưng storage account khác có đủ phòng region outage?

**Đáp án:** Không. Phải đánh giá failure domains và có bản sao được kiểm ở nơi còn truy cập được khi region/account/keys gốc gặp sự cố.

### Bài 24 — Remote Write có tự phục hồi local TSDB blocks đúng nguyên trạng?

**Đáp án:** Không. Sender có queue lag/drop, receiver có retention/dedup/label transforms và thường không cung cấp quy trình rehydrate blocks local. Chỉ dùng làm DR khi đã chứng minh được.

### Bài 25 — Thấy snapshot `readyToUse=true` có chắc restore được ở zone khác?

**Đáp án:** Không. Driver có thể ràng buộc topology/cross-zone restore; phải tạo PVC thử ở nơi mong muốn và verify mount/query.

### Bài 26 — Sao lưu xong nhưng backup để trong thư mục `snapshots/` trên PVC, có thể xóa original PVC?

**Đáp án:** Không. Bản snapshot cùng PVC có thể mất cùng PVC. Phải chuyển off-volume, hash/restore verify, rồi mới quyết định lifecycle original theo approval.

### Bài 27 — Khi rollback về old PVC, mẫu được ghi ở new PVC trong 20 phút còn không?

**Đáp án:** Không tự động. Old PVC có thể không chứa chúng. Phải đo recovery coverage và cân nhắc HA/remote; không merge TSDB data bằng copy bừa blocks.

### Bài 28 — PVC usage 85%, snapshot làm tăng đỉnh disk và compaction đang chạy; rủi ro?

**Đáp án:** Thiếu disk headroom cho WAL/compaction/snapshot khiến TSDB append fail. Cần backup capacity strategy, giám sát và stop conditions.

### Bài 29 — Vì sao phải lưu config hash cùng snapshot?

**Đáp án:** Dữ liệu có thể restore tốt nhưng dùng external labels/rules/retention/remote writer sai, tạo query No Data/duplicate alerts. Cần source-of-truth revision để tái hiện.

### Bài 30 — Khi nào được đóng change lưu trữ?

**Đáp án:** Backup ngoài failure domain verified, restore drill PASS, deployed revision/digest khớp approval, scrape/queries/rules/alerts đạt SLO, history đúng RPO, không có data gaps chưa đánh giá, có rollback timeline và evidence.


## 75. Checklist nghiệm thu trước và sau thay đổi lưu trữ (80 điểm)

### A. Context, ownership và rủi ro

1. Có change ID, mục đích nghiệp vụ và danh sách clusters/instances bị ảnh hưởng?
2. Đã xác định Prometheus server vs Agent mode hay backend khác?
3. Có sơ đồ local TSDB, HA replicas, remote write/object storage/query layer?
4. Đã phân loại đúng tác động retention, PVC, TSDB path, CSI driver, binary?
5. Owner, reviewer, storage administrator và on-call đã được phân công?
6. Có RPO cụ thể theo **latest recoverable sample**, không chỉ snapshot time?
7. Có RTO theo end-to-end recovery và thời gian có thể dừng scrape/alerts?
8. Có phân biệt rollback cấu hình, failback volume và restore dữ liệu?
9. Có compliance/retention/legal hold review nếu giảm history?
10. Có tiêu chí dừng triển khai được định nghĩa **trước** change?
11. Có mô tả HA coverage và failure domain của từng replica?
12. Có ghi expected historical windows và metric families thiết yếu?

### B. Version, filesystem và baseline

13. Prometheus binary/version/image digest được ghi chính xác?
14. Helm/Operator/CRD/StorageClass/CSI versions được pin hoặc có evidence?
15. `--storage.tsdb.path`/mountPath/subPath được kiểm theo runtime?
16. Retention time/size và WAL compression/feature flags đã được ghi?
17. PVC used/free, storage available và quota được đo trước change?
18. Blocks/WAL/chunks_head/head series được inventory?
19. Có xem compaction/retention cleanup cycle và peak disk usage?
20. Có lưu target count/`up`, samples/s, rule/query performance baseline?
21. Có kiểm filesystem/CSI backing storage tương thích Prometheus TSDB?
22. Có kiểm permissions/FSGroup/SELinux/AppArmor và mount access modes?
23. Có tránh NFS hoặc filesystem không phù hợp với POSIX TSDB requirements?
24. Có query baseline timestamp của historical data trong 1h/24h/7d?
25. Có ghi expected labels và external labels cho HA/global query?

### C. Backup strategy và snapshot

26. Đã chọn TSDB snapshot API, cold copy hay CSI snapshot có lý do rõ?
27. Có kiểm Admin API mặc định off và chỉ bật nếu security approval?
28. Có giới hạn method/path/network/authn/authz cho Admin API?
29. Có biết `skip_head=true` ảnh hưởng recent samples/RPO?
30. Có chọn `skip_head` dựa trên business RPO chứ không chỉ tốc độ?
31. Snapshot response có `status=success` và name được server trả?
32. Snapshot on-disk location được xác minh theo thực tế?
33. Có đủ free disk cho snapshot, head block và compaction temporary?
34. Có chuyển snapshot **ra ngoài PVC/failure domain** trước change?
35. Có kiểm copy tool bảo toàn file contents/permissions/links?
36. Có hash/manifest sau transfer và kiểm lại từ bản copy?
37. Backup được encryption at rest/in transit theo security policy?
38. Keys/secrets/token không được đưa vào artifact/PR logs?
39. Backup có owner, access control/audit, retention và deletion safeguards?
40. Snapshot nội bộ chỉ dọn sau khi bản external đã verified?


### D. CSI/PVC và khả năng khôi phục

41. CSI driver có hỗ trợ VolumeSnapshot/restore trong topology thật?
42. `VolumeSnapshotClass.driver` có đúng CSI driver/source StorageClass?
43. `VolumeSnapshotClass.deletionPolicy` đã được kiểm là Delete/Retain?
44. PV reclaimPolicy đã được review **riêng**?
45. `VolumeSnapshot.status.readyToUse` và VolumeSnapshotContent binding đã được xác nhận?
46. Snapshot/backup có thể restore vào zone/node/region dự kiến?
47. Có đủ capacity cho new PVC và yêu cầu minimum snapshot restore?
48. PVC restore `dataSource` trỏ đúng snapshot name/kind/apiGroup?
49. Access mode/volumeMode/storageClass/permissions tương thích?
50. Restore instance dùng **PVC mới**, không ghi vào live PV?
51. Không có hai Prometheus processes cùng ghi vào một data directory?
52. Với live CSI snapshot, crash/application consistency đã được test?
53. Nếu tăng PVC, đã kiểm `allowVolumeExpansion` và filesystem resize?
54. Không hứa PVC có thể shrink trực tiếp bằng YAML revert?
55. Nếu chuyển StorageClass/node/zone, failback path đã được thử?

### E. Restore drill và data correctness

56. Một bản clone được tạo từ **verified backup**, backup gốc immutable?
57. Restore directory structure đúng root của TSDB, không lồng sai `snapshots`?
58. Không trộn WAL/head không cùng mốc vào TSDB snapshot blocks?
59. Restore binary có version/feature compatible với source snapshot?
60. Lab instance cô lập DNS/network/auth/remote write/Alertmanager?
61. Không mount production credentials/secrets vào restore test?
62. `promtool tsdb list`/block metadata checks PASS trên clone?
63. Prometheus lab startup/`/-/ready` và logs không có corruption?
64. Query historical series ở fixed UTC times đúng snapshot window?
65. Có kiểm min/max recoverable sample và thực tế RPO?
66. Có kiểm metric families, labels, recording rule data và data gaps?
67. RTO restore end-to-end được đo chứ không chỉ copy duration?
68. Có log capacity/performance của restored storage?
69. Restore test failure được xem là BLOCKER chứ không lờ đi do hash PASS?
70. Có bằng chứng restore drill ID/owner/version/UTC timestamp?

### F. Triển khai, rollback và audit

71. Pre-change backup verified cùng SHA/commit/artifact release được duyệt?
72. Progressive rollout/canary được giới hạn đúng failure domain?
73. Readiness, target coverage và remote queue được quan sát sau cutover?
74. Query p95, memory/CPU, WAL/compaction, PVC free còn trong budget?
75. Historical queries có đúng retention boundary và không còn gap bất thường?
76. Rule evaluations/Alertmanager delivery và Grafana query vẫn healthy?
77. Rollback path đã rõ: config revert, old PVC failback hoặc snapshot restore?
78. Không gọi rollback là “zero loss” khi có samples sau snapshot chưa recover?
79. Old PVC/backups không bị xóa trước observation/approval closure?
80. Chỉ đóng change khi **service healthy, historical data verified, RPO/RTO assessed và evidence reviewable**?

## 76. Tổng kết: sao lưu đúng trước khi đổi lưu trữ, quay lui đúng thứ bị hỏng

Thay đổi TSDB/storage Prometheus chỉ được coi là an toàn khi có **bản sao khôi phục được** và **quy trình được thử trước**. Sao lưu “có file” khác với sao lưu có thể phục hồi; rollback “có revision cũ” khác với khôi phục những samples đã bị xóa.

### Năm nguyên tắc cốt lõi

1. **Hiểu TSDB:** blocks là history đã compact; WAL/chunks_head/head bảo vệ recent samples. Đừng copy/xóa/merge live files tùy ý.
2. **Backup độc lập và nhất quán:** ưu tiên Prometheus TSDB snapshot hoặc cold copy có chủ đích; CSI live snapshot cần chứng minh consistency. Chuyển ngoài PVC, hash, encrypt và quản lý retention.
3. **Kiểm restore, không chỉ snapshot:** mở một clone trong instance cô lập, kiểm startup/blocks và PromQL tại mốc thời gian lịch sử, đo latest recoverable sample.
4. **Rollback theo rủi ro thực:** config revert không hoàn nguyên data retention đã xóa; failback old PVC có thể mất recent samples; downgrade binary có thể không đọc được WAL mới.
5. **Lưu evidence và RPO/RTO:** backup identity, image/version/digests, manifest/hash, actual data window, canary/rollback steps, historical queries và reviewer sign-off.

```text
Change proposal + data obligation
  -> Risk / RPO / RTO / version and capacity baseline
  -> TSDB snapshot / cold backup / CSI snapshot
  -> OFF-VOLUME copy + SHA256 + retention controls
  -> ISOLATED restore and historical query test
  -> Approved source-of-truth artifact
  -> Canary / progressive change
  -> Runtime + historical SLO verification
  -> Close with evidence OR stop and recover/rollback
```

**Điểm quyết định:** Một lần thay đổi cấu hình chỉ có thể rollback ở tầng cấu hình; khi dữ liệu đã bị xóa hoặc format đã thay đổi, cần phục hồi dữ liệu từ backup tương thích với RPO được chấp nhận. Đừng đóng sự cố khi Grafana trông xanh mà historical data/alerts thực sự đã biến mất.

### Tài liệu chính thức để kiểm chứng theo phiên bản

- [Prometheus — Storage: layout, WAL/head, snapshots, backup, compaction và retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — HTTP API: TSDB snapshot, skip_head, Admin API security](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot)
- [Prometheus — Querying API: runtimeinfo, flags, config, TSDB status, query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Configuration reference: storage TSDB retention options](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Prometheus command-line storage flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — promtool tsdb list, analyze và versioned commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Remote Write tuning and WAL queue risks](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model and admin API risks](https://prometheus.io/docs/operating/security/)
- [Prometheus — Alerting/recording rule operations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Kubernetes — Volume Snapshots: CRDs, driver, lifecycle, dataSource](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Volume Snapshot Classes and deletionPolicy](https://kubernetes.io/docs/concepts/storage/volume-snapshot-classes/)
- [Kubernetes — StorageClasses: reclaimPolicy and volume expansion](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Persistent Volumes and resize limitations](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Configure a Pod to use a PVC](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/)
- [Prometheus Operator — API reference for Prometheus and storage options](https://prometheus-operator.dev/docs/api-reference/api/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
