# Snapshot, sao lưu và kiểm thử khôi phục dữ liệu Prometheus TSDB

## 1. Vấn đề vận hành: có snapshot vẫn có thể mất dữ liệu

Một Prometheus phục vụ theo dõi dịch vụ thanh toán bị mất ổ đĩa chứa `storage.tsdb.path`. Nhóm trực ca phát hiện thư mục `snapshots/` từng có các bản chụp dữ liệu, nhưng thư mục đó cũng nằm trên **ổ vừa hỏng**. Họ có một bản `prometheus.yml` trong Git, song không còn lịch sử metrics cần điều tra sự cố.

Sự cố trên minh họa ba khái niệm cần phân biệt:

1. **Snapshot:** Prometheus tạo một điểm chụp TSDB nhất quán, đặt trong thư mục `snapshots/<name>` của data directory.
2. **Backup:** chuyển snapshot và metadata kiểm tra ra kho lưu trữ tách biệt, có quyền truy cập/retention/kiểm tra toàn vẹn.
3. **Restore drill:** lấy **bản tại kho backup** khôi phục vào data directory trống, khởi động Prometheus thử nghiệm và xác minh samples thực sự truy vấn được.

**Snapshot thành công chưa phải backup hoàn chỉnh; backup có checksum chưa chứng minh khôi phục được.**

Bài thuộc chương **TSDB**, chủ đề **“Snapshot, sao lưu và kiểm thử khôi phục dữ liệu”** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu của module là vận hành Prometheus từ scrape, service discovery và relabeling, thiết kế metrics/labels, PromQL, recording/alerting rules, TSDB, Grafana đến hiệu năng và cardinality. Bài tập chỉ sử dụng lab độc lập; không thay đổi Prometheus production.

### Sau bài học, bạn có thể

- Giải thích immutable TSDB blocks, index/chunks, head, WAL, `chunks_head` và compaction.
- So sánh TSDB Admin API snapshot với filesystem/PVC snapshot và copy nóng thư mục data.
- Hiểu ảnh hưởng của `skip_head=true` đến dữ liệu mới nhất và Recovery Point Objective (RPO).
- Tạo snapshot qua `POST /api/v1/admin/tsdb/snapshot` trong môi trường an toàn.
- Lưu bản archive/checksum, manifest, version và metadata thời gian ở kho off-node.
- Restore **vào data directory mới, trống**, không chồng lên một TSDB đang ghi.
- Khởi động instance kiểm thử cô lập và dùng `promtool tsdb list`, HTTP API, PromQL để nghiệm thu.
- Tính RPO, đo RTO, diễn tập lỗi và viết runbook Disaster Recovery (DR).
- Phân biệt backup TSDB với backup config/rules/secrets/Alertmanager/Grafana.
- Thiết kế chính sách bảo mật, retention, immutability, giám sát backup failures và bảo vệ volume capacity.

## 2. Kiến trúc lưu trữ: vì sao WAL và blocks phải xử lý khác nhau?

Prometheus ghi samples từ exporters, các recording rules và nguồn ingest khác vào một cơ sở dữ liệu chuỗi thời gian cục bộ. Dữ liệu đang ghi nằm ở **head**; WAL hỗ trợ khôi phục head sau khi tiến trình dừng đột ngột. Sau compaction, dữ liệu được đặt trong các **TSDB blocks** chứa chunks và index.

```mermaid
flowchart TD
    A["Scrape / ingest samples"] --> H["Head<br/>mutable, đang ghi"]
    A --> W["WAL / checkpoint<br/>crash recovery"]
    H --> B["Compaction<br/>immutable blocks"]
    B --> C["Longer blocks<br/>retention/compaction"]
    H --> S["TSDB Snapshot API<br/>head nếu không skip_head"]
    B --> S
    S --> O["Off-node backup<br/>archive + checksum"]
    O --> R["Restore riêng"]
    R --> Q["Query + validate historical data"]
```

Cây thư mục ví dụ:

```text
/var/lib/prometheus/
├── 01JABCDE000000000000000001/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JABCDE000000000000000002/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
├── wal/
│   ├── 000000003
│   └── checkpoint.00000002/
├── lock
└── snapshots/
    └── <timestamp>-<random>/
        └── <snapshot-blocks>/
```

Các ULID/tên thư mục chỉ minh họa. Phiên bản Prometheus, feature flags và dữ liệu thực có thể tạo file `wbl`, checkpoints, snapshot nội bộ hoặc block layouts khác.

| Đối tượng | Nội dung | Ý nghĩa khi sao lưu |
| --- | --- | --- |
| Block ULID | Dữ liệu đã compact trong một khoảng thời gian | Đơn vị ổn định cho snapshot |
| `chunks/` | Samples đã nén | Thiếu chunks thì mất dữ liệu |
| `index` | Ánh xạ labels → chunks | Thiếu/hỏng có thể không query được |
| `meta.json` | Time bounds, stats, compaction metadata | Dùng kiểm tra phạm vi block |
| `tombstones` | Dấu xóa logic | Cần giữ nhất quán với block |
| `wal/` | Write-Ahead Log phục hồi head sau crash | **Không** copy nóng một cách tùy tiện |
| `chunks_head/` | Head chunks được memory-map | Dữ liệu đang biến đổi |
| `wbl/` (nếu có) | Out-of-order WAL theo cấu hình | Không phải immutable block |
| `snapshots/` | Đầu ra API snapshot | Nằm cùng volume thì chưa có DR |

Prometheus thường tạo blocks ban đầu theo khoảng **2 giờ**, rồi compact thành blocks lớn hơn. Trước khi một sample được đưa vào immutable block, nó có thể chỉ nằm trong head/WAL. Vì vậy snapshot đúng cách phải xử lý cả những samples mới.

### 2.1. Crash recovery không phải disaster recovery

Nếu Prometheus process bị kill nhưng **ổ đĩa còn nguyên**, lúc restart có thể replay WAL để khôi phục head. Nếu ổ đĩa mất hoàn toàn, WAL cũng mất, và cơ chế đó không giúp.

Một bản backup ở failure domain khác cần thiết khi dữ liệu lịch sử là thành phần phải giữ lại.

### 2.2. Không lấy kích thước raw WAL làm mức nén blocks

WAL lưu dữ liệu thô chưa compact hoàn toàn, có thể chiếm nhiều bytes/sample hơn các immutable blocks đã nén. Dung lượng backup phải xét cả blocks, snapshot head, archive staging, quá trình compaction và giữ nhiều phiên bản.

### 2.3. Dữ liệu không có trong TSDB snapshot

Snapshot TSDB **không tự bảo vệ**:

- `prometheus.yml`, `rule_files`, danh sách targets từ file SD.
- Recording/alerting rule source files, Helm charts, Prometheus Operator resources.
- TLS certificates/credentials và secrets references.
- Alertmanager routing, silences và trạng thái notification.
- Grafana dashboards, users, data source provisioning và quyền.
- Long-term remote storage, logs, traces, runbooks hoặc CI/CD history.
- Chính sách retention, feature flags, binary version và hạ tầng khôi phục.

Phải quản lý **khôi phục dữ liệu** và **khôi phục dịch vụ quan sát** như hai phạm vi có liên quan nhưng khác nhau.

## 3. Snapshot, backup, HA và remote write bảo vệ những gì?

| Cơ chế | Mục đích chính | Giới hạn |
| --- | --- | --- |
| Snapshot Prometheus TSDB | Chụp một trạng thái TSDB phục vụ sao chép/restore | Cùng volume có thể hỏng cùng dữ liệu gốc |
| Archive snapshot off-node | Có bản cứu hộ sau mất node/volume | Chưa chắc restore được hoặc còn khóa giải mã |
| Restore drill | Kiểm chứng restore và thời gian phục hồi | Chỉ phản ánh bài test nếu không bao gồm production topology |
| HA Prometheus replicas | Duy trì scrape/query khi một instance ngừng | Không bảo vệ khỏi lỗi thao tác chung hoặc mất toàn bộ lịch sử |
| Remote write | Đẩy samples sang backend khác | Bền vững, retention, recovery phụ thuộc backend/lag/ack |
| Object storage long-term | Lưu lịch sử lâu hơn dưới kiến trúc thích hợp | Không tự thay thế bản khôi phục local TSDB nếu cần |

**HA không phải backup.** Hai replicas có thể cùng chịu lỗi cấu hình, retention hoặc vùng sự cố; bản sao liên tục không tự cung cấp điểm phục hồi lịch sử.

**Remote write không mặc nhiên thay backup.** Cần kiểm tra receiver thực sự đã lưu dữ liệu, backlog không bị drop, retention đáp ứng yêu cầu và có quy trình query/restore đáng tin.

### 3.1. Failure domain tối thiểu

Một chính sách DR nên tự hỏi:

- Nếu mất một **process**, còn disk/WAL không?
- Nếu mất một **PVC/volume**, snapshot có bị mất cùng nó không?
- Nếu mất một **node/AZ/region**, có bản sao ngoài vùng không?
- Nếu người có quyền xóa nhầm data, có object versioning/immutability không?
- Nếu mất credentials/keys, có thể giải mã backup không?
- Nếu xóa hoặc sửa config/rules sai, có bản versioned trong Git/backup không?

Không có một cơ chế duy nhất xử lý tất cả.

## 4. RPO và RTO: định nghĩa bằng bằng chứng

**Recovery Point Objective (RPO)**: mức mất dữ liệu tối đa theo thời gian mà tổ chức chấp nhận.

**Recovery Time Objective (RTO)**: thời gian mục tiêu để phục hồi chức năng sau sự cố.

Ví dụ:

- Snapshot lúc **08:00**.
- Upload archive hoàn thành và được kiểm tra lúc **08:12**.
- Đĩa live hỏng lúc **09:47**.
- Bản off-site gần nhất recoverable chứa samples đến gần **08:00**.

RPO thực tế khoảng **1 giờ 47 phút** theo mốc dữ liệu, **không** phải 1 giờ 35 phút chỉ tính từ thời điểm upload 08:12. Nếu lần snapshot sau fail hoặc `skip_head=true`, RPO còn dài hơn.

### 4.1. RPO không bằng lịch cron

Một cron chạy mỗi giờ chưa chắc đạt RPO một giờ bởi vì:

1. Job có thể thất bại mà không ai biết.
2. Snapshot xong nhưng upload chưa thành công.
3. Object archive bị lỗi/checksum không khớp.
4. `skip_head=true` bỏ vùng dữ liệu mới.
5. Một snapshot quá cũ bị retention xóa trước khi kịp restore.
6. Scrape/ingest đã mất dữ liệu ngay từ nguồn, snapshot không thể tạo lại.

**Điểm phục hồi thực tế** là timestamp samples mới nhất có thể khôi phục từ **bản ở kho backup đã xác minh**, không phải thời điểm HTTP API trả success.

### 4.2. Định nghĩa rõ RTO đạt khi nào

Nếu khởi động được binary nhưng Grafana vẫn mất lịch sử và alerts không hoạt động, dịch vụ giám sát chưa phục hồi theo nghĩa vận hành.

Một định nghĩa RTO ví dụ:

> Từ khi tuyên bố sự cố, trong vòng hai giờ phải khởi động Prometheus thay thế, truy vấn được dữ liệu lịch sử trong khoảng yêu cầu, scrape targets trở lại, recording/alerting rules được nạp và Grafana/Alertmanager đã kết nối đúng.

Cần đo từng mốc: nhận backup, transfer, checksum, extract, start/replay, query, activate scrape, verify rules/dashboard/paging.

### 4.3. Bảng chính sách mẫu

| Thuộc tính | Mục tiêu ví dụ | Bằng chứng |
| --- | --- | --- |
| Snapshot frequency | 60 phút | Log scheduler + API success |
| Archive upload | Trong 15 phút sau snapshot | Object version, checksum |
| RPO | Không quá 90 phút | Latest restored sample vs incident time |
| RTO | Không quá 2 giờ | Restore drill có timestamps |
| Off-site retention | 14 ngày | Object lifecycle policy |
| Restore drill | Hằng tháng | Báo cáo PASS/FAIL, điểm mất dữ liệu |
| Quyền quản trị | Team observability | Owner, escalation và audit logs |

Các số chỉ minh họa; không phải SLA mặc định của Prometheus.

## 5. Các phương pháp lấy bản sao và nguy cơ

| Cách làm | Khi server đang chạy? | Đánh giá |
| --- | --- | --- |
| **Admin TSDB Snapshot API** | Được hỗ trợ | **Ưu tiên** để tạo bản chụp nhất quán |
| Filesystem/CSI volume snapshot | Có thể ở storage layer | Crash-consistency không tự bằng application-consistency |
| Dừng Prometheus rồi cold-copy | Có thể khi đã dừng hẳn | Có downtime; kiểm tra path/version/WAL |
| Sao chép từng block ULID đang tồn tại | Có thể bỏ head, gặp compaction/retention race | Không là chiến lược RPO nhỏ |
| `cp -r` toàn bộ data directory khi live | **Không khuyến nghị** | WAL/head/chunks đang biến đổi, các phần có thể lệch timestamp |
| Remote write sang backend khác | Có thể hoạt động liên tục | Cần kiểm tra độ bền và quy trình phục hồi riêng |

Tài liệu Prometheus khuyến nghị snapshots để backup. Nếu chọn backup kiểu file không có snapshot, loại `wal/`, `chunks_head/` và `wbl/` có thể giữ phần blocks nhất quán hơn, **đánh đổi là mất dữ liệu chưa compact**. Đừng tuyên bố đó là “backup đầy đủ TSDB không mất mẫu”.

### 5.1. Vì sao copy nóng WAL nguy hiểm?

Giả sử một lệnh copy bắt đầu 10:00:00 và kết thúc 10:04:00:

- `wal` bị chụp ở thời điểm T1.
- `chunks_head` bị đọc ở T2.
- Compaction tạo block mới ở T3 và dọn block cũ.
- `index/meta.json` có thể được copy ở T4.

Các phần này không cùng một trạng thái TSDB. Một bản copy như vậy có thể không mở được hoặc mất các samples gần hiện tại. Đừng thử “sửa” bằng cách copy thêm live WAL lên thư mục snapshot đã nhất quán.

### 5.2. Snapshot API cũng không thay thế backup ngoài máy

Snapshot được tạo trong data directory; nếu data disk hỏng trước khi snapshot được archive/upload, bản snapshot đó cũng mất. Vì vậy **snapshot success → copy/upload → verify → retain** phải được coi là một workflow duy nhất.

## 6. Admin API snapshot: đường dẫn, flag và quyền

Prometheus cung cấp:

```http
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot
```

Admin endpoints chỉ được bật khi server chạy với:

```text
--web.enable-admin-api
```

Vì Admin API cũng bao gồm các thao tác TSDB nguy hiểm như xóa series, **không expose cổng này công khai**. Việc bật trên production cần quy trình phê duyệt, network policy/TLS/auth, quyền tối thiểu và audit logs.

### 6.1. Gọi POST trong môi trường thử nghiệm

```bash
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot'
```

Response mẫu:

```json
{
  "status": "success",
  "data": {
    "name": "20261206T031500Z-3c928b4e66a0bf25"
  }
}
```

Tên snapshot được sinh bởi Prometheus. Thư mục nằm tại:

```text
<storage.tsdb.path>/snapshots/<name>
```

### 6.2. skip_head: dữ liệu gần hiện tại

Có query param:

```text
skip_head=<bool>
```

Mặc định snapshot có thể chụp cả data trong head chưa compact; gọi rõ:

```bash
# Bao gồm phần head; thích hợp khi yêu cầu RPO nhỏ hơn.
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

```bash
# Chỉ khi chấp nhận mất phần dữ liệu nằm riêng trong head.
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

Với `skip_head=true`, snapshot **cố ý bỏ những samples chỉ có trong head**. Đây không phải lỗi corrupt nếu khôi phục thấy khoảng gần hiện tại trống. Khoảng mất chính xác phụ thuộc compaction, ingest và thời điểm snapshot, không nên mặc định luôn đúng 2 giờ.

Với `skip_head=false`, API xử lý cả head data để đưa vào snapshot nhưng **không** thể bảo đảm sample phát sinh sau điểm snapshot hoặc chưa ingest từ exporter có mặt trong bản chụp.

### 6.3. Khi endpoint báo lỗi

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| HTTP 404/405 | Path, method POST/PUT, version hoặc proxy |
| HTTP 403 | Auth/proxy policy hoặc Admin API bị chặn |
| Không tìm thấy endpoint | `--web.enable-admin-api` đã bật trên đúng server chưa? |
| HTTP 5xx | Log Prometheus, disk space, file permissions, TSDB errors |
| API success nhưng không có snapshot dir | Có đang kiểm tra đúng `storage.tsdb.path`/container/PVC không? |
| Có snapshot dir nhưng upload fail | Lỗi của backup workflow, không phải snapshot API |
| Disk đầy sau nhiều snapshots | Cleanup/retention backup chưa đúng; tăng headroom và quản lý archive |

Đừng dùng `GET` để tạo snapshot. Đừng gọi admin API trên production chỉ để “thử xem có hoạt động” nếu chưa có quyền.

## 7. Dung lượng, hard links và vòng đời snapshot

Snapshot có thể tận dụng cơ chế liên kết file (hard links) cho immutable blocks để không cần copy tất cả bytes ngay lúc chụp; phần head và các bước archive vẫn có chi phí. Không giả định snapshots “miễn phí dung lượng”.

Một volume đang 85% đầy có thể hết chỗ nếu:

- Head snapshot cần tạo output mới.
- Archive staging đặt trên cùng volume TSDB.
- Background compaction tạm thời giữ cả source/new blocks.
- Snapshot cũ làm retained bytes tồn tại lâu hơn policy TSDB.
- WAL/head đang tăng nhanh vì bùng cardinality.

### 7.1. Thứ tự xử lý an toàn

```mermaid
flowchart TD
    S["Create snapshot"] --> V["Verify snapshot dir and metadata"]
    V --> A["Archive/copy"]
    A --> U["Upload off-node"]
    U --> C["Checksum + catalog + verify object"]
    C --> T["Restore drill theo lịch"]
    C --> D["Cleanup snapshot local theo chính sách"]
```

Không xóa local snapshot khi archive chưa hoàn thành. Dùng locking/idempotency để hai backup jobs không vô tình xóa files của nhau.

### 7.2. Retention của backup không phải retention của Prometheus

`storage.tsdb.retention.time` / `storage.tsdb.retention.size` điều khiển TSDB **live**, còn archive ở object storage cần lifecycle policy riêng.

Nếu retention TSDB live là 15 ngày nhưng backup yêu cầu giữ 90 ngày, đừng kỳ vọng live retention tự giữ các object backups. Ngược lại, khôi phục bản 90 ngày cũ vào server có retention 15 ngày có thể bị background retention loại dữ liệu cũ sau khi start. Cần cấu hình restore test có retention đủ dài và hiểu mục đích lịch sử.

## 8. Chuẩn bị lab Linux độc lập

Tất cả đoạn command dưới đây dành cho **người học chạy trong lab**, không phải thao tác đang được worker thực thi. Đường dẫn `/tmp/tsdb-backup-lab` chỉ là ví dụ.

### 8.1. Điều kiện

- Binary `prometheus` và `promtool` phù hợp phiên bản.
- `curl`, `jq`, `tar`, `sha256sum`, `rsync` (tùy bước).
- Hai cổng 127.0.0.1:19090 và 127.0.0.1:19091.
- Dung lượng đủ cho source TSDB, snapshot, archive, restore.
- Quyền đọc/ghi thư mục lab; **không dùng data path của production**.

### 8.2. Tạo directory mới và không tự xóa dữ liệu cũ

```bash
LAB="/tmp/tsdb-backup-lab"

test ! -e "$LAB" || {
  echo "Lab path already exists; choose another clean path" >&2
  exit 1
}

mkdir -p "$LAB/live" "$LAB/backup" "$LAB/stage" "$LAB/restored"
```

### 8.3. File cấu hình Prometheus tự scrape

Tạo file `$LAB/prometheus.yml` với nội dung:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-tsdb-lab
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

### 8.4. Check và chạy Prometheus lab

```bash
promtool check config "$LAB/prometheus.yml"

prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/live" \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-admin-api
```

Lệnh chạy server foreground ở terminal lab, không được dùng với data dir đang chạy bởi một Prometheus khác. Cổng chỉ bind loopback.

### 8.5. Kiểm tra samples trước khi backup

Trong terminal thứ hai:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}'
```

Chờ một số lần scrape để có samples, ghi **mốc UTC của dữ liệu đã query thấy** và giữ vài kết quả baseline. Nếu chưa có samples hoặc target `up=0`, kiểm tra config/port trước khi snapshot.

## 9. Tạo snapshot và lấy đúng thư mục theo response

### 9.1. Tạo đúng một snapshot có bao gồm head

```bash
LAB="/tmp/tsdb-backup-lab"
PROM_URL="http://127.0.0.1:19090"
DATA_DIR="$LAB/live"

SNAP_NAME="$(
  curl -fsS -X POST \
    "$PROM_URL/api/v1/admin/tsdb/snapshot?skip_head=false" |
  jq -er '.data.name'
)"

SNAP_DIR="$DATA_DIR/snapshots/$SNAP_NAME"
test -d "$SNAP_DIR" || {
  echo "Snapshot directory not found" >&2
  exit 1
}

printf 'Snapshot: %s\n' "$SNAP_DIR"
```

`jq -er` giúp script thất bại khi không tìm được tên hợp lệ, nhưng production automation cần thêm kiểm tra format tên, path traversal và lỗi HTTP/JSON.

### 9.2. Kiểm tra files tối thiểu

```bash
find "$SNAP_DIR" -maxdepth 2 -type f -name meta.json -print
du -sh "$SNAP_DIR"
```

Số blocks thay đổi theo retention, compaction và head. Không giả định snapshot sẽ có đúng một hay ba block, và không dùng số file làm bằng chứng đầy đủ data.

### 9.3. Tránh rủi ro dùng nhầm path

Snapshot thực được tạo trong `storage.tsdb.path` của Prometheus, **không nhất thiết** là `./data` từ thư mục shell đang đứng. Nếu chạy trong container/Kubernetes, cần truy cập **volume mount của tiến trình đó** khi archive.

Đừng copy trực tiếp path trên host rồi tin đó là TSDB data nếu container mount không trùng.

## 10. Archive, checksum và chuyển ra nơi lưu độc lập

### 10.1. Nén snapshot, không nén live TSDB

```bash
LAB="/tmp/tsdb-backup-lab"
BACKUP_DIR="$LAB/backup"
SNAP_PARENT="$LAB/live/snapshots"
ARCHIVE="$BACKUP_DIR/$SNAP_NAME.tar.gz"

test -d "$SNAP_PARENT/$SNAP_NAME" || exit 1

tar -C "$SNAP_PARENT" -czf "$ARCHIVE" "$SNAP_NAME"
```

Lệnh này archive **snapshot đã được chụp**, không chép nóng `wal/`/`chunks_head/` từ live TSDB.

Trong production, thư mục archive staging phải nằm **ngoài volume TSDB** hoặc có giới hạn dung lượng an toàn. `$LAB/backup` cùng máy trong bài chỉ để thực hành.

### 10.2. Ghi checksum

```bash
(
  cd "$BACKUP_DIR"
  sha256sum "$SNAP_NAME.tar.gz" > "$SNAP_NAME.tar.gz.sha256"
  sha256sum -c "$SNAP_NAME.tar.gz.sha256"
)
```

Output mong đợi:

```text
<snapshot-name>.tar.gz: OK
```

Checksum chứng minh archive không khác so với khi tính hash. Nó **không chứng minh** blocks bên trong không lỗi hay Prometheus đọc được; cần restore drill.

### 10.3. Upload ra kho bảo vệ khỏi mất node/volume

Trong production cần workflow thực tế như:

```text
snapshot → archive → checksum → encrypted upload
         → verify object exists and checksum matches
         → catalog manifest → local cleanup policy
```

Nơi lưu đích nên có:

- Khác failure domain với live TSDB; theo yêu cầu có thể khác zone/region/account.
- TLS in transit, encryption at rest và key management kiểm chứng được.
- Versioning, immutability/WORM khi phù hợp, retention lifecycle.
- Quyền ghi backup hạn chế; quyền xóa tách khỏi quyền chạy Prometheus.
- Người trực có đường truy cập backup và key giải mã theo DR runbook.
- Monitoring cho upload failures, archive size bất thường và backup age.

**Backup còn ở `data/snapshots/` hoặc cùng disk chưa phải bản phòng mất node.**

## 11. Manifest: ghi rõ đã sao lưu cái gì

Một backup nên có **manifest** bên cạnh archive/checksum; không chỉ đặt tên file theo giờ chạy cron.

```yaml
schema_version: 1
backup_id: "prom-prod-east-20261206-0315"
source:
  cluster: "prod-east"
  replica: "prometheus-a"
  prometheus_version: "record-actual-version"
  tsdb_path: "/var/lib/prometheus"
snapshot:
  name: "20261206T031500Z-3c928b4e66a0bf25"
  skip_head: false
  snapshot_created_at_utc: "2026-12-06T03:15:00Z"
archive:
  object_key: "prometheus/prod-east/2026/12/06/snapshot.tar.gz"
  sha256: "replace-with-calculated-hash"
verification:
  archive_checksum_ok: true
  restore_tested_at_utc: null
  oldest_sample_time_utc: "measure-after-restore"
  newest_sample_time_utc: "measure-after-restore"
```

Đây là mẫu metadata, các giá trị `replace-...` hoặc `measure-...` **không phải kết quả đã đo**.

### 11.1. Metadata cần đi kèm

- Prometheus version/build, feature flags liên quan TSDB.
- Snapshot API parameter `skip_head`.
- Nguồn: cluster/replica/namespace và original data path.
- Thời gian snapshot được tạo, hoàn tất upload, verification timestamp.
- Archive path/key, checksum, archive size.
- Time range kỳ vọng và một metric/series baseline để test.
- Retention configuration và ngày hết hạn backup.
- Kết quả diễn tập restore gần nhất, RPO/RTO được đo.
- Owner và escalation khi backup không đọc được.

### 11.2. Vì sao timestamp dữ liệu khác timestamp archive?

Một archive được tạo lúc 12:00 có thể chỉ chứa dữ liệu đến 11:45 hoặc cũ hơn vì `skip_head`, ingest lag hoặc snapshot thực được tạo từ hôm trước. Báo RPO chỉ theo tên file upload là sai. Cần query samples thực trong restored TSDB.

## 12. Snapshot không thay thế bản sao cấu hình và hạ tầng

Một DR runbook cần phân loại artifacts:

| Artifacts | Nguồn sao lưu | Cần khi nào |
| --- | --- | --- |
| TSDB snapshot/backup | Snapshot + off-site archive | Khôi phục lịch sử metrics |
| `prometheus.yml` | Git/versioned backup | Khôi phục scrape/rule files/external labels |
| Rules | Git/Operator/Helm manifests | Khôi phục recording/alerting logic |
| File SD target inventories | Configuration/inventory repository | Để targets được discover |
| TLS/auth secrets | Secret manager/backup policy | Kết nối targets/remote write |
| Alertmanager config/state | Backup Alertmanager riêng | Routing/silences/notification state |
| Grafana dashboards/data sources | Grafana API provisioning/DB backup riêng | Khôi phục giao diện & permissions |
| Kubernetes/PVC manifests | IaC/cluster recovery | Cấp storage/Pod đúng specs |
| Remote storage data | Chính sách backend tương ứng | Query lịch sử ngoài Prometheus local |

**Không nhét secrets vào archive công khai hoặc README.** Backup và restore cần truy cập secret manager qua cơ chế an toàn.

## 13. Nguyên tắc restore: không bao giờ ghi chồng một TSDB đang chạy

Trước mọi thử nghiệm:

1. Tạo **một data directory mới, trống**.
2. Dùng **một** tiến trình Prometheus với data directory đó.
3. Không chép archive vào `storage.tsdb.path` của production.
4. Không tự merge các thư mục ULID từ nhiều backups/sources; có thể trùng/overlap time ranges.
5. Không copy live WAL/chunks_head vào backup snapshot đã nhất quán.
6. Không dùng cấu hình scrape real targets hoặc gửi alerts khi chỉ muốn kiểm thử dữ liệu lịch sử.
7. Kiểm tra version compatibility, retention và feature flags.
8. Không xóa data source/backup cũ cho tới khi restore đã được nghiệm thu.

**Đích restore phải được coi là một database riêng**, không phải folder cho phép “sửa” tại chỗ.

### 13.1. Sao cần dừng tiến trình trước khi thay dữ liệu?

Prometheus có file lock và nhiều quá trình ghi/compaction vào data directory. Việc thay blocks trong lúc server đang dùng chúng có thể gây lỗi dữ liệu nghiêm trọng. Nếu cần đưa restored data vào production, phải theo phương án cutover có planned downtime/replica replacement hoặc cơ chế storage phù hợp.

### 13.2. Restore từ snapshot, không phải từ thư mục bao ngoài

Archive trong lab gồm:

```text
<snapshot-name>/
  <ULID-block-1>/
  <ULID-block-2>/
  ...
```

**Data directory khôi phục** cần nhận **các ULID blocks nằm bên trong snapshot**, không phải đặt cả thư mục `<snapshot-name>` dưới `restored/` rồi kỳ vọng Prometheus tự tìm blocks ở cấp con.

### 13.3. Không trộn `snapshots/` vào data root

Thư mục `snapshots` chỉ là nơi Prometheus tạo bản chụp. Không sử dụng nó làm TSDB live path nếu cấu trúc thư mục còn lồng tên snapshot; hãy copy đúng **nội dung snapshot** vào data root mới.

## 14. Restore drill: xác minh archive trước khi giải nén

Bước này giả định đã có `SNAP_NAME` và archive/checksum trong `$LAB/backup`.

### 14.1. Xác minh checksum từ backup destination

```bash
LAB="/tmp/tsdb-backup-lab"
BACKUP_DIR="$LAB/backup"

(
  cd "$BACKUP_DIR"
  sha256sum -c "$SNAP_NAME.tar.gz.sha256"
)
```

Nếu checksum FAIL, **dừng restore** và chọn bản backup khác. Không chỉnh thủ công checksum để “cho qua”.

Trong production, kiểm tra trên **object vừa tải về** từ off-site, không chỉ archive ở staging folder nguồn.

### 14.2. Liệt kê archive trước khi extract

```bash
tar -tzf "$BACKUP_DIR/$SNAP_NAME.tar.gz" | head -n 30
```

Xác nhận top-level folder đúng tên snapshot và có các ULID block directories. Đừng giải nén các archive **không tin cậy** với quyền root; tar có thể chứa đường dẫn/symlink nguy hiểm nếu nguồn không được kiểm chứng. Sử dụng công cụ/validation trong môi trường bị giới hạn, chỉ xử lý backup do hệ thống sở hữu tạo.

### 14.3. Chọn restore directory sạch

```bash
STAGE="$LAB/stage"
RESTORE_DATA="$LAB/restored"

test -d "$RESTORE_DATA" || exit 1
test -z "$(ls -A "$RESTORE_DATA")" || {
  echo "Restore destination is not empty" >&2
  exit 1
}
```

Đích không rỗng có thể chứa một restore drill trước. **Không xóa tự động**; chọn đường dẫn mới để giữ an toàn và khả năng so sánh.

### 14.4. Giải nén ra staging

```bash
tar -xzf "$BACKUP_DIR/$SNAP_NAME.tar.gz" -C "$STAGE"

test -d "$STAGE/$SNAP_NAME" || {
  echo "Extracted snapshot directory missing" >&2
  exit 1
}
```

### 14.5. Chép nội dung snapshot vào TSDB đích

```bash
rsync -a -- "$STAGE/$SNAP_NAME/" "$RESTORE_DATA/"
```

Dấu slash sau `"$STAGE/$SNAP_NAME/"` là quan trọng: copy **nội dung** bên trong, không copy folder snapshot name như một cấp thư mục mới.

Tại đây, `$RESTORE_DATA` chứa ULID block folders của snapshot, **không có file WAL/hot head lấy từ live database**.

### 14.6. Không sửa block metadata cho “phù hợp”

Đừng tự đổi `minTime/maxTime` trong `meta.json`, rename ULID tùy ý, xóa `index` hoặc thay nội dung chunks. Nếu tool phát hiện block lỗi, hãy trở lại bản backup nguồn tốt hoặc dùng quy trình phục hồi chuyên biệt sau khi bảo toàn bằng chứng.

## 15. Kiểm tra block bằng promtool trước khi khởi động

Prometheus cung cấp `promtool tsdb list` để liệt kê các blocks.

```bash
promtool tsdb list "$RESTORE_DATA"
```

Dùng tùy chọn `-r` khi muốn hiển thị dung lượng dễ đọc, nếu binary hỗ trợ:

```bash
promtool tsdb list -r "$RESTORE_DATA"
```

### 15.1. Những gì cần xem

- Có các ULID blocks hay output rỗng bất thường?
- `minTime` và `maxTime` có bao phủ khoảng muốn cứu không?
- Metadata/statistics có hợp lý so với snapshot manifest không?
- Có lỗi đọc block/index/chunks không?
- Có block ranges overlap bất thường không?
- Nếu backup chỉ giữ dữ liệu gần hiện tại, có thực sự bao gồm head snapshot không?

Không coi `promtool tsdb list` là phép kiểm tra toàn vẹn tuyệt đối của **mọi sample**. Nó là bước kiểm tra cấu trúc; cần truy vấn dữ liệu lịch sử bằng Prometheus sau đó.

### 15.2. Metadata timestamps có thể là Unix milliseconds

Các fields `minTime/maxTime` trong TSDB block metadata thường biểu diễn **milliseconds từ Unix epoch**. Không nhầm với seconds từ `time()` hoặc timestamp HTTP API query. Khi so với mốc UTC của manifest, chuyển đơn vị rõ ràng.

### 15.3. Dùng API blocks khi cần

Bản Prometheus hỗ trợ có endpoint:

```http
GET /api/v1/status/tsdb/blocks
```

Đây là endpoint **thử nghiệm** theo tài liệu, có thể thay đổi schema. `promtool tsdb list` thuận tiện khi kiểm tra block folders offline. Không dùng API thử nghiệm làm hợp đồng duy nhất cho hệ thống kiểm toán lâu dài.

## 16. Khởi động Prometheus thử nghiệm từ dữ liệu đã restore

Để kiểm tra snapshot, không cần scrape production hay gửi alerts thật. Chạy một Prometheus riêng tại cổng `19091` với cấu hình tối giản, data directory `$RESTORE_DATA` đã chuẩn bị.

### 16.1. Cấu hình kiểm thử không thu thập dữ liệu mới

File `$LAB/restore.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs: []
```

Cấu hình này:

- Không gọi exporter production.
- Không tải recording/alerting rules production, tránh tạo series mới hoặc gửi alert ngoài ý muốn.
- Cho phép query lịch sử từ các immutable blocks đã phục hồi.
- Giúp phân biệt dữ liệu thuộc snapshot và samples mới do server test scrape.

### 16.2. Khởi chạy riêng

```bash
promtool check config "$LAB/restore.yml"

prometheus \
  --config.file="$LAB/restore.yml" \
  --storage.tsdb.path="$RESTORE_DATA" \
  --storage.tsdb.retention.time=90d \
  --web.listen-address=127.0.0.1:19091
```

Ở đây `90d` là **ví dụ**, cần chọn để không vô tình xóa blocks lịch sử cần kiểm thử. Nếu backup cũ hơn 90 ngày hoặc có size retention, phải điều chỉnh. Không bật Admin API cho server phục hồi chỉ dùng để đọc.

**Không chạy hai tiến trình cùng ghi `$RESTORE_DATA`.** Nếu Prometheus test báo lock file hoặc permission issue, giải quyết nguyên nhân thay vì xóa lockfile trên một data dir đang được dùng.

### 16.3. Sẵn sàng không đồng nghĩa dữ liệu đã đúng

```bash
curl -fsS 'http://127.0.0.1:19091/-/ready'
```

Lệnh trên chỉ kiểm tra server đã sẵn sàng trả HTTP. Nó không chứng minh metric/labels/time range có đủ dữ liệu. Muốn nghiệm thu, phải đọc blocks và query các mốc lịch sử.

## 17. Kiểm chứng dữ liệu phục hồi bằng PromQL và HTTP API

### 17.1. Chọn timestamp có dữ liệu

Một bản snapshot được tạo từ hôm trước sẽ không có sample mới nhất của hôm nay. Nếu query tại `now`, biểu thức có thể trả rỗng do lookback/staleness mặc dù blocks lịch sử còn nguyên.

Chọn timestamp từ manifest/block metadata, ví dụ:

```bash
RESTORE_URL="http://127.0.0.1:19091"
RECOVERED_TIME="2026-12-06T03:10:00Z"

curl -G -fsS "$RESTORE_URL/api/v1/query" \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}' \
  --data-urlencode "time=$RECOVERED_TIME"
```

**Thay `RECOVERED_TIME` bằng thời điểm thực có samples** trong bản restore. Timestamp trong ví dụ không bảo đảm khớp dữ liệu của bạn.

### 17.2. Query cả khoảng

```bash
curl -G -fsS "$RESTORE_URL/api/v1/query_range" \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:15:00Z' \
  --data-urlencode 'step=30s'
```

Response thành công cần có `status="success"` và `data.result` chứa các series phù hợp; đừng chỉ xem HTTP 200. Một mảng `result: []` có thể do query time range/labels không khớp hoặc dữ liệu thật sự thiếu.

### 17.3. Xác minh bằng các metric quan trọng

Chọn tối thiểu:

| Metric/nhóm | Kiểm tra |
| --- | --- |
| `up{job="prometheus-tsdb-lab"}` | Self-scrape data có từng tồn tại ở mốc snapshot |
| `prometheus_tsdb_head_series` | Series internal metric có samples lịch sử |
| `http_requests_total` | Counter ứng dụng thực nếu bản backup chứa |
| `http_request_duration_seconds_bucket` | Các histogram buckets và nhãn `le` |
| Recording metric như `service:http_requests:rate5m` | Đã được tạo bởi rule trước lúc snapshot chưa? |
| Labels `cluster`, `service`, `instance` | Đúng scope trước khi bị mất dữ liệu |

Nếu một metric không được instrument ở source, nó không có trong backup; absence không phải bằng chứng corruption. Cần kiểm tra **source baseline** được thu trước khi snapshot.

### 17.4. Truy vấn rate phải có đủ samples

Ví dụ:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

Một instant query ở sát đầu block range có thể không có đủ hai samples trong cửa sổ 5 phút và trả rỗng. Để kiểm tra số liệu thô trước, query raw counter ở timestamp hợp lệ rồi mới query rate trong một cửa sổ có đủ dữ liệu.

### 17.5. So với nguồn tại cùng timestamp

Nếu source Prometheus lab còn hoạt động, query **cùng expression, cùng evaluation timestamp** ở cổng 19090 và 19091. Không so biểu thức ở `now` của source (đang ingest) với restored server (không ingest).

```bash
T="2026-12-06T03:10:00Z"
Q='up{job="prometheus-tsdb-lab"}'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T"

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T"
```

Nếu source và restore sử dụng phiên bản/tính năng khác, cần ghi lại khác biệt query semantics. Với HA, mỗi replica có thể scrape tại timestamps khác nhau dù cùng targets, không thể yêu cầu backup replica A giống tuyệt đối replica B.

### 17.6. Mục nào đủ kết luận phục hồi data?

- Prometheus test khởi động không báo lỗi TSDB/block/index.
- `promtool tsdb list` cho time bounds phù hợp.
- Instant/range historical queries có series và samples theo baseline.
- Counter/histogram/recorded metrics thiết yếu có labels đúng.
- Không có gap ngoài mức chấp nhận theo RPO.
- Restart test server (sau khi stop cleanly) vẫn query được.
- Manifest cập nhật thời điểm nghiệm thu và source backup được sử dụng.

**Chỉ khi đủ những bước phù hợp mới ghi `RESTORE_DATA_PASS`.** Đây vẫn là data-only restore nếu config, rules và Alertmanager chưa được kiểm thử.

## 18. Đo RPO và RTO từ restore drill

### 18.1. RPO thực nghiệm

Giả sử:

- Sự cố giả lập: 10:00 UTC.
- Bản backup có sample mới nhất khôi phục được từ một canary metric ghi đều: 09:05 UTC.
- Khoảng dữ liệu có thể mất: 55 phút.

```text
Observed RPO = incident_time - latest_recoverable_sample_time
             = 10:00 - 09:05
             = 55 phút
```

Nếu mục tiêu RPO là 60 phút thì PASS. Nhưng một metric ít traffic có timestamp cuối rất cũ **không đủ** đo RPO; cần canary metric liên tục hoặc kiểm tra block coverage kèm scrape/ingest baseline.

### 18.2. RTO thực nghiệm

| Mốc | Thời điểm minh họa |
| --- | --- |
| Bắt đầu sự cố giả lập | 10:00 |
| Xác định archive đúng version | 10:05 |
| Tải archive và checksum PASS | 10:18 |
| Giải nén/copy block xong | 10:30 |
| Prometheus ready và query được lịch sử | 10:40 |
| Grafana/rules/alerts test end-to-end PASS | 11:10 |

Nếu RTO định nghĩa **giám sát đã hoạt động end-to-end**, kết quả ở ví dụ là **70 phút**, không phải 40 phút chỉ vì binary started lúc 10:40.

### 18.3. So với mục tiêu

```text
RPO target: <= 60 phút; observed: 55 phút -> PASS
RTO target: <= 60 phút; observed: 70 phút -> FAIL
```

Đây là số **giả lập**. Một bài diễn tập thất bại về RTO là kết quả cần cải tiến (download chậm, quyền thiếu, không có binary, Grafana config sai), không phải lý do giấu kết quả.

### 18.4. Đồng hồ và đơn vị

- TSDB metadata thường có `minTime/maxTime` dưới dạng Unix milliseconds.
- HTTP Query API chấp nhận timestamps theo Unix seconds hoặc RFC3339.
- Tất cả mốc DR nên ghi UTC; nếu dùng giờ địa phương cần thể hiện timezone.
- Không báo RPO từ timestamp file archive nếu điểm dữ liệu đã cũ trước thời điểm tạo file.

## 19. Kiểm thử các tình huống hỏng có kiểm soát

Một restore drill có ý nghĩa khi thử ngoài happy path:

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Kho off-site không truy cập được | Job báo FAIL, có escalation |
| Archive bị thay đổi một byte | Checksum FAIL, **không** tiếp tục restore |
| Snapshot dùng `skip_head=true` | RPO đo được tính cả khoảng head thiếu |
| Bản backup trước đó còn dùng được | Có thể chọn version cũ theo runbook |
| Restore directory có file | Script dừng, không tự xóa |
| Another Prometheus đang giữ TSDB lock | Dừng thao tác, không xóa lock |
| Binary restore quá cũ/không tương thích | Dừng, chọn version hợp lệ |
| Có blocks nhưng query lịch sử rỗng | Kiểm tra time bounds, labels và retention |
| Config/rules chưa có | Đánh dấu data-only, chưa đạt full service RTO |
| Grafana datasource trỏ nguồn cũ | Sửa cutover, không tuyên bố hoàn thành |
| Lab gửi alert lên production | Coi là lỗi cách ly môi trường |
| Một AZ bị mất | Off-site backup vẫn tải và restore được |

**Không mô phỏng mất volume bằng cách xóa PVC hoặc data directory production.** Dùng một môi trường khôi phục riêng và rút quyền truy cập source, hoặc gây hỏng trên **bản sao test** không chứa dữ liệu thật.

### 19.1. Thử thiếu hoặc sai checksum

Chỉ tạo archive clone test, sửa clone và quan sát checksum không khớp. Không phá hỏng archive gốc, không sửa checksum để ép PASS. Test này kiểm tra backup pipeline xử lý corruption an toàn.

### 19.2. Thử restore từ object storage thật

Nếu chỉ test source `snapshots` trên node Prometheus, bạn chưa kiểm tra credential, data transfer và object availability khi mất node. Một cuộc DR drill đúng nghĩa cần tải **bản từ kho backup độc lập**.

## 20. Kubernetes: Prometheus PVC và VolumeSnapshot

Prometheus StatefulSet/Operator thường gắn TSDB vào PVC. Khi Pod restart, dữ liệu có thể còn nếu PVC còn; khi PVC/cloud volume bị mất, local TSDB có thể mất.

### 20.1. PVC không tự là bản backup

Một PVC tồn tại lâu dài không bảo đảm nó được lưu nhiều bản, bảo vệ khỏi xóa nhầm hoặc khả dụng sau khi cả availability zone bị mất. Cần đánh giá StorageClass, volume topology, reclaim policy, quyền đọc và hệ thống backup của cluster.

### 20.2. CSI VolumeSnapshot khác TSDB snapshot

| Phương án | Lớp thao tác | Điều phải xác minh |
| --- | --- | --- |
| Prometheus TSDB Admin API | Nhận biết trạng thái TSDB | Snapshot có head hay không; đã copy off-site chưa |
| CSI VolumeSnapshot | Block/volume layer qua CSI driver | Crash consistency, filesystem semantics, quiesce/WAL replay |
| Cloud disk snapshot | Provider storage | Failure domain, incremental mechanism, restore access |
| Object archive từ TSDB snapshot | Backup/controller | Checksum, encryption, immutability, quyền restore |

Không mặc định **CSI snapshot đang chạy = application-consistent TSDB backup**. Có thể cần cơ chế quiesce/freeze và thử WAL replay trên volume clone. Nếu mục tiêu là snapshot theo semantics của Prometheus, ưu tiên TSDB Admin API với quy trình copy off-site.

### 20.3. Restore trên PVC mới

Một quy trình an toàn về mặt khái niệm:

1. Tạo một PVC mới chỉ cho restore test.
2. Chuyển immutable backup archive vào staging/pod test.
3. Xác minh checksum và giải nén theo cấu trúc TSDB.
4. Chắc chắn không có writer khác cùng sử dụng PVC/data directory.
5. Chạy Prometheus test với cấu hình không scrape/alert production.
6. Query historical samples và so baseline.
7. Chỉ sau khi PASS mới lên kế hoạch cutover production riêng.

**Không copy blocks vào PVC đang mount ghi bởi Prometheus live.**

### 20.4. Storage filesystem lưu TSDB

Tài liệu Prometheus cảnh báo NFS/EFS không được hỗ trợ làm local TSDB filesystem vì vấn đề về tính phù hợp POSIX và rủi ro corruption. Việc sử dụng object storage hoặc một network share làm **đích archive backup** là vấn đề khác; không đồng nghĩa nên mount network storage đó làm live data path.

## 21. Retention có thể khiến restore mất dữ liệu ngay sau khởi động

Giả sử backup chứa blocks 60 ngày tuổi nhưng Prometheus test chạy với retention 15 ngày. Cleanup theo thời gian có thể loại các blocks quá hạn, làm bạn tưởng backup không có data.

Một restore plan phải lưu:

- Retention time của source và target.
- Retention size nếu được cấu hình.
- Backup snapshot time ranges.
- Disk capacity của target.
- Chính sách compaction của bản tương ứng.
- Mục tiêu: phục hồi thời gian thực hay truy vấn lịch sử để kiểm toán.

### 21.1. Nếu có cả time và size retention

Prometheus loại blocks theo policy nào kích hoạt trước. Không dùng `storage.tsdb.retention.size` quá nhỏ khi đang giải nén một archive lớn.

### 21.2. Headroom cho compaction

Compaction có thể tạm giữ source blocks và block output mới cùng lúc. Đừng hoạch định disk đúng bằng kích thước archive hoặc kích thước TSDB trung bình. Tài liệu Prometheus khuyến nghị sizing retention size ở khoảng **80–85% dung lượng disk** để chừa vùng đệm cho compaction/WAL/head, nhưng cần sizing theo dữ liệu thực.

## 22. Version, feature flags và sample compatibility

Các phiên bản Prometheus có thể khác ở block/index format, WAL encoding, native histogram và support cho out-of-order samples.

**Đừng downgrade một cách mù quáng** rồi mở TSDB snapshot sinh từ version mới. Nên:

1. Ghi `prometheus --version` từ source.
2. Lưu build info, runtime flags và manifest.
3. Restore trong môi trường dùng phiên bản tương thích đã kiểm thử.
4. Kiểm tra logs startup và historical raw samples.
5. Kiểm tra histogram/recording samples quan trọng.
6. Thử khởi động lại test server để phát hiện lỗi phát sinh khi restart.
7. Giữ archive nguyên dạng immutable để có thể thử với version khác nếu cần.

### 22.1. OpenMetrics dump không thay snapshot

`promtool tsdb dump-openmetrics` có giới hạn biểu diễn native histograms và staleness markers. Nó không phải bản sao TSDB bảo toàn mọi sample type trong mọi trường hợp. Đừng thay snapshot backup bằng text dump chỉ vì dễ đọc.

### 22.2. Backfill không phải restore snapshot

`promtool tsdb create-blocks-from ...` dùng cho các bài toán nhập/backfill dữ liệu, có thể tạo overlapping blocks nếu không cẩn thận. Nó không tự giải quyết việc restore archive snapshot. Đừng dùng backfill để đổ ngẫu nhiên blocks vào live TSDB khi chỉ cần khôi phục bằng thư mục mới.

## 23. Giám sát pipeline backup và độ tin cậy

Bản sao không đáng tin nếu job thất bại mà hệ thống im lặng. Một backup controller có thể xuất **metrics tự định nghĩa**, ví dụ:

```text
prometheus_backup_last_success_timestamp_seconds{cluster="prod-east"} 1796527200
prometheus_backup_failure_total{cluster="prod-east",stage="upload"} 1
prometheus_backup_success_total{cluster="prod-east"} 42
prometheus_backup_archive_size_bytes{cluster="prod-east"} 987654321
prometheus_restore_drill_last_success_timestamp_seconds{cluster="prod-east"} 1796500000
```

Các tên này chỉ là **thiết kế minh họa**, không phải metrics mặc định trong Prometheus server.

### 23.1. Tuổi backup tốt gần nhất

```promql
time() - prometheus_backup_last_success_timestamp_seconds{
  cluster="prod-east"
}
```

Đơn vị **giây**. Nếu mục tiêu không quá 2 giờ:

```promql
(
  time() - prometheus_backup_last_success_timestamp_seconds{
    cluster="prod-east"
  }
) > 7200
```

Metric cần cập nhật **sau khi off-site object được verify**. Nếu metric chỉ phát từ node Prometheus đã hỏng, có thể mất tín hiệu cùng source; nên có monitoring độc lập cho backup storage.

### 23.2. Đếm lỗi backup

```promql
increase(prometheus_backup_failure_total{cluster="prod-east"}[24h])
```

Đừng coi thiếu series failure counter là 0 lỗi; giám sát chính backup controller và expected job inventory.

### 23.3. Những thông tin không nên là labels

Tên archive, object key, snapshot UUID, timestamp động và backup request ID có thể tạo hàng triệu nhãn. Lưu chúng trong **manifest/log**, không làm Prometheus time-series labels.

### 23.4. Self-metrics TSDB cần quan sát

Tùy phiên bản, Prometheus có metrics về head series, appended samples, WAL và compaction. Kiểm tra `/metrics` thực tế trước khi xây alert:

- `prometheus_tsdb_head_series`.
- `prometheus_tsdb_head_samples_appended_total`.
- `prometheus_tsdb_compactions_failed_total`.
- `prometheus_tsdb_wal_corruptions_total`.
- Disk free space, inode, IO latency qua Node Exporter.

Không mặc định mọi version đều có toàn bộ metrics và labels giống nhau.

## 24. Runbook sản xuất: điều phối một bản backup từ đầu đến cuối

Một quy trình chỉ “chạy cron curl rồi tar” rất dễ thành công giả. Một backup production nên có chuỗi trạng thái rõ, idempotent, có log/audit và chỉ báo thành công khi bản sao bên ngoài đã được xác minh.

```mermaid
flowchart TD
    A["Scheduled backup"] --> B["Check lock + disk capacity"]
    B --> C["POST snapshot<br/>skip_head configured"]
    C --> D["Check API JSON + snapshot directory"]
    D --> E["Create archive outside TSDB volume"]
    E --> F["Create checksum + manifest"]
    F --> G["Upload encrypted off-node"]
    G --> H["Verify remote object/checksum"]
    H --> I["Record SUCCESS + timestamp"]
    I --> J["Cleanup only eligible snapshots"]
    C -->|failure| X["Mark FAILURE + alert operator"]
    D -->|failure| X
    E -->|failure| X
    G -->|failure| X
    H -->|failure| X
```

### 24.1. Các bước bắt buộc

1. Xác nhận đúng cluster/Prometheus replica, version, TSDB path và retention.
2. Acquire backup lock để không chạy hai archive operations tranh nhau.
3. Kiểm tra filesystem free bytes/inodes, tình trạng compaction và giới hạn staging.
4. Gọi API snapshot với `skip_head` theo chính sách.
5. Parse `status=success` và `data.name`; validate tên và path trước khi dùng.
6. Kiểm tra snapshot directory tồn tại, có block metadata phù hợp.
7. Archive/copy từ **snapshot**, không từ live data directory đang ghi.
8. Ghi checksum và manifest; lưu cả checksum file và source metadata.
9. Upload tới independent storage bằng credential tối thiểu.
10. Đọc lại object hoặc kiểm tra checksum server-side theo mô hình bảo đảm của kho, không chỉ tin mã exit của lệnh upload.
11. Chỉ sau bước 10 mới cập nhật metric “last successful backup”.
12. Cleanup snapshots địa phương theo danh sách/retention đã được xác minh; không xóa tùy tiện khi jobs khác còn copy.

### 24.2. Quy tắc xử lý lỗi

- Snapshot API fail: không mark success, không chạy archive trên folder cũ như thể mới.
- Archive fail: giữ nguồn snapshot trong khoảng thời gian khôi phục có kiểm soát, retry có giới hạn.
- Upload fail: có thể retry upload cùng immutable archive/key sau khi kiểm tra partial object; không tạo snapshot mới liên tiếp làm đầy volume.
- Checksum mismatch: cách ly object, thông báo và chọn bản backup khác.
- Cleanup fail: backup vẫn có thể success **nếu remote object verified**, nhưng phải alert disk growth.
- Monitoring agent biến mất: không coi job success chỉ vì không có failure metric.

### 24.3. Vì sao tránh lệnh dọn dẹp rộng?

Một `rm -rf "$DATA_DIR/snapshots"/*` trong script chạy quyền cao có thể xóa snapshot đang copy hoặc phá dữ liệu nếu path không được kiểm tra. Runbook nên yêu cầu danh sách snapshot IDs đã quá retention, khóa công việc, xác nhận off-site verified và audit rõ ràng.

Trong bài học không có lệnh xóa dữ liệu thực: mục tiêu là hiểu nguyên tắc an toàn trước khi xây automation.

## 25. Khôi phục production theo hai pha: dữ liệu trước, dịch vụ sau

### Pha A — Xác nhận dữ liệu

1. Chọn backup phù hợp điểm phục hồi và xác nhận key giải mã.
2. Download từ off-site, checksum và kiểm tra manifest.
3. Tạo volume/data path **mới**.
4. Extract/copy các ULID blocks vào root mới, kiểm tra metadata.
5. Khởi động Prometheus test với config không scrape/rules, cổng riêng.
6. Query historical samples và đối chiếu baseline.
7. Ghi RPO thực tế, các gaps và hạn chế do retention/version.

### Pha B — Khôi phục chức năng giám sát

1. Khôi phục config, service discovery, rule files từ nguồn quản lý đã xác minh.
2. Cấp TLS/credentials từ secret manager theo chính sách.
3. Chạy `promtool check config` và `promtool check rules` trên artifacts restored.
4. Triển khai instance thay thế/PVC mới, không có hai writers dùng chung TSDB path.
5. Cutover Grafana datasource và endpoints theo kế hoạch có owner.
6. Xác minh targets scrape mới, `up`, recording rules và alerting rules.
7. Kiểm tra Alertmanager routing/notification không bị duplication hoặc gửi nhầm receiver.
8. Nếu remote write có trong thiết kế, xác minh queue/backend theo phạm vi riêng.
9. Đo thời điểm hoàn thành end-to-end để tính RTO.
10. Giữ bản backup gốc immutable theo policy sau sự cố.

### 25.1. Không khởi động bản restore với cấu hình production ngay lập tức

Một server restore chưa được kiểm soát có thể gọi targets thật, tạo double scrape load, phát alerts giả, ghi remote write trùng hoặc bị policy chọn làm datasource trước khi dữ liệu được kiểm tra. Tách pha **data-only** và **service cutover** giúp giảm rủi ro.

### 25.2. Alertmanager không được khôi phục từ TSDB backup

Silences/routing/notification state là của Alertmanager, không phải dữ liệu Prometheus blocks. Cần backup và kiểm thử riêng nếu yêu cầu vận hành bao gồm các trạng thái đó.

## 26. Tình huống điển hình: backup success nhưng RPO thất bại

Một hệ thống có:

| Mốc | Diễn biến |
| --- | --- |
| 01:00 | Block cuối được compact hoàn tất |
| 02:20 | Backup job gọi snapshot với `skip_head=true` |
| 02:30 | Archive upload, checksum PASS |
| 02:45 | Live disk hỏng |
| 03:30 | Restore mở được các blocks lịch sử |

Backup controller báo “Success”, Prometheus test khởi động bình thường. Nhưng dữ liệu nằm trong head từ sau block cuối đến lúc snapshot đã bị loại.

### 26.1. Điều tra đúng

- Đọc manifest `skip_head`.
- So latest restored sample với snapshot time.
- Kiểm tra block bounds, head compact schedule, thời gian failure.
- Không gán corruption cho một archive nhất quán nhưng **bị cấu hình chủ ý bỏ head**.
- Đánh giá lại chính sách RPO và thay đổi `skip_head=false` nếu yêu cầu giữ dữ liệu gần hiện tại.

### 26.2. Bài học vận hành

**Tính toàn vẹn** và **mức đầy đủ về thời gian** là hai tiêu chí khác nhau. Hash đúng không chứng minh backup đạt RPO.

## 27. Tình huống: restore PASS nhưng Grafana vẫn trống

Dữ kiện:

- `promtool tsdb list` có các blocks đúng.
- `/api/v1/query?time=<historical>` trả historical samples.
- Grafana dashboard production vẫn hiển thị No data.

Có thể vì:

- Grafana còn trỏ Prometheus cũ.
- Panel dùng time range “Last 1h” nhưng bản backup chỉ chứa dữ liệu đến hôm qua.
- `cluster`/`service` variable filter không khớp labels lịch sử.
- Recording metric được dashboard dùng chưa tồn tại ở thời điểm snapshot.
- Cấu hình external labels hiện tại khác với labels thật trong raw samples.
- Reverse proxy/auth khiến Grafana không truy vấn được restored server.

### 27.1. Cách kiểm tra

Lấy **cùng expression và timestamp** trong Query inspector rồi gửi tới endpoint restored Prometheus. Kiểm tra datasource URL, time range, label selectors, query step và HTTP error. Không viết lại TSDB block metadata chỉ để Grafana bỗng “tìm thấy” dữ liệu.

## 28. Bảng lỗi và hướng xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Snapshot tồn tại nhưng mất cùng node | Nằm cùng volume | Off-site copy trong workflow |
| API snapshot HTTP 404 | Chưa bật Admin API, path/proxy sai | Xem version/flags, bảo mật |
| Snapshot thành công, archive thiếu | Copy từ đường dẫn sai, job bị ngắt | Parse `data.name`, validate archive |
| RPO quá lớn | Backup thưa, upload fail, skip head | Đo RPO, chỉnh lịch/head policy |
| File backup còn nhưng hash mismatch | Archive hỏng hoặc transfer dở | Dừng restore, chọn bản khác |
| Server restore không thấy blocks | Copy cả folder tên snapshot lồng một cấp | Đặt ULID folders ở root data path |
| Restore startup lỗi lock | Có writer khác dùng data path | Dừng/đổi path; không xóa lock bừa |
| Restore có overlapping blocks | Trộn snapshots hoặc replicas | Restore sạch từng source |
| Dữ liệu cũ biến mất sau start | Retention target quá ngắn | Chọn retention đủ dài |
| No data ở current time | Snapshot lịch sử, không scrape mới | Query timestamp quá khứ |
| Raw metric có nhưng rate rỗng | Cửa sổ không đủ samples | Kiểm tra raw và chọn window phù hợp |
| Thiếu recording metric | Rule chưa từng ghi output lúc snapshot | So baseline/mốc release |
| Native histogram query lỗi | Version/sample type không tương thích | Restore binary phù hợp, kiểm thử |
| Mất Grafana dashboards | TSDB backup không bao gồm Grafana | Backup config/DB separately |
| Mất Alertmanager silences | TSDB backup không gồm state AM | Chính sách backup AM riêng |
| Backup metrics không có dữ liệu | Controller mất hoặc monitor chung source | Independent backup monitoring |
| Disk đầy trong lúc tar | Archive staging cùng TSDB volume | Staging độc lập, free space check |
| RTO vượt mục tiêu | Download/decrypt/unpack chậm, thiếu config | Drill đầy đủ, tối ưu đường restore |
| Bảo mật yếu | Public Admin API/backup keys | TLS/auth/least privilege/immutability |
| Backup archive chỉ có một phiên bản | Không chọn được điểm trước lỗi | Versioned retention/lifecycle |

## 29. Checklist kiểm thử khôi phục

### 29.1. Trước backup

- [ ] Đã xác định owner và RPO/RTO mục tiêu.
- [ ] Xác minh đúng source Prometheus build/version và TSDB path.
- [ ] Rõ ràng `skip_head` và chấp nhận mất dữ liệu gần hiện tại hay không.
- [ ] Admin API chỉ được bật ở phạm vi có quyền và bảo vệ hợp lệ.
- [ ] Volume còn đủ free space/inodes/IOPS cho snapshot và compaction.
- [ ] Backup controller có lock/timeout/retry và policy lỗi.
- [ ] Kho đích ở failure domain độc lập, có encryption/retention.
- [ ] Có baseline metric/time range để so sau restore.

### 29.2. Sau snapshot, trước mark success

- [ ] HTTP API trả `status=success` và `data.name` hợp lệ.
- [ ] Snapshot directory có block metadata phù hợp.
- [ ] Archive được tạo từ snapshot, không phải hot WAL.
- [ ] Checksum hash được lưu/kiểm tra.
- [ ] Upload ngoài node/volume hoàn tất, object có thể đọc.
- [ ] Checksum sau tải lại từ đích khớp.
- [ ] Manifest có source, version, skip_head, timestamps, hash, remote location.
- [ ] Backup age/last_success metric cập nhật **chỉ khi remote verification PASS**.
- [ ] Cleanup local snapshot đúng retention, không ảnh hưởng job đang chạy.

### 29.3. Trong restore drill

- [ ] Backup được tải từ **kho đích**, không phải chỉ dùng live snapshots folder.
- [ ] Restore test ở host/PVC riêng và data directory trống.
- [ ] Không có Prometheus khác đang ghi cùng path.
- [ ] Archive checksum và cấu trúc bên trong đều đúng.
- [ ] Binary/version/retention phù hợp.
- [ ] `promtool tsdb list` xác nhận blocks/time ranges.
- [ ] Prometheus test đã ready, không scrape hoặc paging production.
- [ ] Historical PromQL query trả samples thật ở timestamps đã chọn.
- [ ] Labels, raw counters, histogram và recording series quan trọng đạt baseline.
- [ ] RPO đo từ latest recoverable sample; RTO đo đến tiêu chí đã định nghĩa.
- [ ] Những gaps và false assumptions đã được ghi lại.

### 29.4. Sau restore drill

- [ ] Báo cáo PASS/FAIL cùng bằng chứng timestamp/log/query.
- [ ] Ghi rõ data-only PASS hay end-to-end service PASS.
- [ ] Có owner cập nhật runbook nếu test không đạt.
- [ ] Backup gốc được bảo quản nguyên vẹn/immutable.
- [ ] Test environment được dọn theo chính sách an toàn.
- [ ] Lịch restore drill tiếp theo có người chịu trách nhiệm.

## 30. Bài tập thực hành

**Bài 1 — RPO.** Snapshot lúc 08:00, upload hoàn tất 08:30, sự cố 09:10, latest recoverable sample là 07:50. RPO?

*Đáp án:* 09:10 − 07:50 = **80 phút**, không phải 40 phút từ upload time.

**Bài 2 — Độ đầy đủ.** Một snapshot `skip_head=true` khôi phục được blocks nhưng mất 75 phút dữ liệu mới. Có phải file corrupt?

*Đáp án:* Không nhất thiết. Đây có thể là hậu quả trực tiếp của việc bỏ head; đo block/head gap và kiểm tra RPO.

**Bài 3 — Off-site.** Có snapshot mỗi đêm nhưng nằm cùng PV với Prometheus. Có thể coi đã có DR sau mất PV?

*Đáp án:* Không, mất PV đồng thời mất snapshot. Phải copy ra failure domain khác.

**Bài 4 — Restore path.** Archive có `snapshot-name/ULID/meta.json`. Giải nén thành `data/snapshot-name/ULID` có phù hợp không?

*Đáp án:* Không. Data root phải chứa các ULID block folders trực tiếp, không lồng tên snapshot.

**Bài 5 — Tính toàn vẹn.** SHA256 khớp nhưng Prometheus binary cũ không đọc được block. Có thể tuyên bố restore PASS?

*Đáp án:* Không. Checksum chỉ đảm bảo bytes không đổi; cần version tương thích và historical query.

**Bài 6 — Retention.** Backup 45 ngày tuổi được phục hồi vào server retention=15d. Rủi ro?

*Đáp án:* Các blocks có thể bị cleanup do quá hạn. Điều chỉnh retention test phù hợp.

**Bài 7 — RTO.** Server test ready sau 20 phút nhưng Grafana/rules/alerts khôi phục sau 75 phút. Nếu RTO là monitoring service, báo bao nhiêu?

*Đáp án:* 75 phút, không phải 20 phút.

**Bài 8 — HA.** Operator định merge blocks của hai Prometheus replicas vào live TSDB để lấp gaps.

*Đáp án:* Không an toàn nếu không có thiết kế chính thức: rủi ro time overlap, labels và đồng thời ghi. Restore từng source riêng hoặc dùng query/HA backend phù hợp.

**Bài 9 — No data.** Query time=now trên restore từ hôm qua trả vector rỗng. Lỗi backup?

*Đáp án:* Chưa kết luận. Query timestamp thuộc phạm vi snapshot và so baseline.

**Bài 10 — Backup workflow.** API snapshot PASS, tar PASS, upload lỗi. Status backup?

*Đáp án:* **FAILED** hoặc chưa hoàn tất; không mark success cho bản ngoài node chưa verify.

## 31. Câu hỏi ôn tập và phỏng vấn

**Câu 1.** Endpoint tạo snapshot Prometheus là gì?

*Đáp án:* `POST /api/v1/admin/tsdb/snapshot` (PUT cũng được hỗ trợ theo version); cần bật `--web.enable-admin-api`.

**Câu 2.** Snapshot được tạo ở đâu?

*Đáp án:* `<storage.tsdb.path>/snapshots/<name>` trên file system Prometheus.

**Câu 3.** WAL dùng làm gì?

*Đáp án:* Hỗ trợ crash recovery của head khi disk còn nguyên; không tự là off-site backup.

**Câu 4.** Vì sao không copy `wal/` khi server live?

*Đáp án:* WAL/head/compaction có thể biến đổi giữa các thao tác copy và làm bản sao không nhất quán.

**Câu 5.** `skip_head=true` có ảnh hưởng thế nào?

*Đáp án:* Bỏ samples chỉ có trong head, thường ảnh hưởng dữ liệu gần hiện tại.

**Câu 6.** SHA256 PASS có đủ xác nhận TSDB restore thành công?

*Đáp án:* Không. Cần khởi động Prometheus với binary tương thích và query historical data.

**Câu 7.** Restore trực tiếp vào TSDB path đang chạy có an toàn không?

*Đáp án:* Không. Dùng thư mục mới sạch, một writer.

**Câu 8.** Vì sao không query `now` khi kiểm tra bản backup cũ?

*Đáp án:* Vì backup không có samples mới tại thời điểm hiện tại; dùng historical timestamps trong snapshot.

**Câu 9.** RPO khác RTO thế nào?

*Đáp án:* RPO đo mất dữ liệu tối đa chấp nhận, RTO đo thời gian phục hồi chức năng.

**Câu 10.** Remote write có đủ thay thế snapshot backup không?

*Đáp án:* Không tự động; cần đánh giá receiver durability, lag, retention và đường phục hồi.

**Câu 11.** CSI VolumeSnapshot tự đảm bảo tính nhất quán ứng dụng của Prometheus không?

*Đáp án:* Không; phải kiểm tra driver, consistency/WAL và thử restore.

**Câu 12.** Vì sao phải kiểm tra retention sau khôi phục?

*Đáp án:* Blocks cũ có thể bị cleanup ngay sau startup nếu quá hạn.

**Câu 13.** Snapshot có chứa Alertmanager silences không?

*Đáp án:* Không; cần backup Alertmanager state riêng.

**Câu 14.** `promtool tsdb list` có thay thế PromQL validation không?

*Đáp án:* Không. Nó giúp kiểm tra block metadata nhưng không bảo đảm mọi sample/query đều đúng.

**Câu 15.** Một restore drill chỉ lấy dữ liệu từ source node có đủ để kiểm chứng DR không?

*Đáp án:* Không; cần lấy từ kho backup ngoài failure domain.

**Câu 16.** Vì sao backup job không nên đưa snapshot UUID vào metric label?

*Đáp án:* Cardinality tăng theo mỗi lần chạy; lưu backup ID trong manifest/log.

**Câu 17.** Một bản data-only restore đã đủ để page on-call trở lại chưa?

*Đáp án:* Chưa; cần config/rules/Alertmanager/datasource và kiểm thử end-to-end.

**Câu 18.** Có nên xóa tất cả snapshots địa phương ngay sau lệnh archive?

*Đáp án:* Không nếu remote object chưa được verify; cleanup phải theo policy và tránh xóa bản đang sử dụng.

## 32. Kết luận

1. **TSDB snapshot** qua Admin API tạo ra nguồn nhất quán để sao lưu, nhưng snapshot trong `data/snapshots` **không** bảo vệ trước mất chính volume đó.
2. **`skip_head=false`** giúp giữ cả dữ liệu head trong snapshot; `skip_head=true` có thể làm thiếu những samples chưa compact, ảnh hưởng RPO.
3. **Backup đúng nghĩa** cần archive/copy sang failure domain độc lập, giữ checksum, manifest, encryption/retention và khả năng truy cập khi DR.
4. **Restore drill** phải lấy bản ở kho đích, mở trên TSDB path mới, query historical samples và ghi RPO/RTO thực nghiệm.
5. **Không sao chép nóng WAL/head**, không merge arbitrary blocks từ nhiều replicas và không cho hai Prometheus writers sử dụng cùng data directory.
6. **Retention, storage headroom, version/features** có thể khiến dữ liệu restore không đọc được hoặc bị cleanup; phải kiểm tra trước startup.
7. **Backup TSDB không bao gồm config/rules/Grafana/Alertmanager**, nên DR end-to-end cần chính sách riêng cho từng thành phần.
8. **HA, remote write và PVC persistence** hữu ích nhưng không tự thay thế off-site backup và restore testing.
9. **Đo backup success tại remote destination**, theo dõi backup age, failure stage, restore drill date; no metrics cũng có thể là lỗi hệ thống backup.
10. **Kết thúc một sự cố khi các SLI/metrics/dashboards/rules/notifications cần thiết đã được xác nhận**, không chỉ khi binary bắt đầu chạy.

### Tài liệu chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): cấu trúc TSDB, WAL/head, snapshot recommendation, compaction, retention, filesystem caveats.
- [Prometheus — HTTP API (TSDB Admin Snapshot)](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot): endpoint tạo snapshot, `skip_head`, yêu cầu bật Admin API.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range query, buildinfo và status/TSDB blocks.
- [Prometheus — Command line: prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): TSDB path, retention và web admin flags.
- [Prometheus — Command line: promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, config/rule checks, offline inspection.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): timestamp, lookback, instant/range vector.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `time`, `rate` và các hàm kiểm tra series.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue/lag/durability considerations ở nguồn.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): kiểm soát endpoint, secret và quyền của người vận hành.
