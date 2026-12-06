# Textfile collector cho kết quả tác vụ cục bộ có thời điểm hoàn thành

## Mục tiêu và bối cảnh

Không phải mọi công việc trên máy chủ đều có một tiến trình HTTP chạy liên tục. Nhiều tác vụ chỉ được chạy theo lịch: sao lưu ban đêm, kiểm tra chứng chỉ, dọn dẹp filesystem, đồng bộ file, kiểm tra RAID hoặc xác minh dữ liệu. Sau vài giây hoặc vài phút chúng **kết thúc**, nên khi Prometheus đến scrape, không còn tiến trình nào để phục vụ endpoint `/metrics`.

**Textfile collector** của **Prometheus Node Exporter** dành cho những phép đo **gắn với một máy chủ cụ thể** nhưng không thuận tiện để thực hiện trong mỗi lần HTTP scrape. Job ghi kết quả thành một file chứa metrics; Node Exporter đọc file đó, xuất qua HTTP và được Prometheus scrape như những metrics host khác. Đối với tác vụ có thời điểm hoàn thành rõ ràng, cần lưu **Unix timestamp của lần hoàn thành**, **lần thành công cuối**, **kết quả** và **thời lượng** bằng các giá trị Gauge.

Bài này thuộc chương **Exporter** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Cơ chế textfile kết nối việc thu thập metrics qua scrape/discovery/relabeling với thiết kế labels, PromQL, recording/alerting rules, TSDB, Grafana và kiểm soát cardinality.

Sau bài học, bạn có thể:

1. Giải thích vì sao tác vụ ngắn có thể công bố metrics qua một file dù tiến trình đã dừng.
2. Bật textfile collector bằng tham số Node Exporter và cấu hình Prometheus scrape exporter.
3. Phân biệt **thời điểm hoàn thành nằm trong giá trị Gauge** với **sample timestamp** do Prometheus ghi nhận.
4. Thiết kế các phép đo cho lần chạy cuối, lần thành công cuối, mã thoát và độ dài công việc.
5. Ghi file `*.prom` nguyên tử để exporter không đọc trúng dữ liệu đang ghi dở.
6. Tạo PromQL và alerting rules cho job thất bại, trễ lịch, chưa từng chạy hoặc bị mất dữ liệu.
7. Chẩn đoán collector error, file stale, clock skew, permissions, label cardinality và job di chuyển giữa các host.

## 1. Kiến trúc dữ liệu từ cron đến Prometheus

```mermaid
flowchart LR
    S["cron / systemd timer"] --> J["Script backup, kiểm tra"]
    J --> F["Ghi file tạm → rename *.prom"]
    F --> D[("Thư mục textfile collector")]
    D --> N["Node Exporter :9100/metrics"]
    P["Prometheus scrape"] --> N
    N --> P
    P --> T[("Prometheus TSDB")]
    T --> Q["PromQL / Rules / Grafana"]
    Q --> A["Alertmanager"]
```

Luồng làm việc:

1. Scheduler kích hoạt tác vụ trên máy. Job thực hiện công việc và xác định **kết quả nghiệp vụ thật**.
2. Khi có kết quả, wrapper xuất một hoặc nhiều metrics thành **Prometheus text exposition** vào file có đuôi `.prom`.
3. Node Exporter được cấu hình `--collector.textfile.directory` sẽ đọc các file `*.prom` khi endpoint `/metrics` được scrape.
4. Prometheus scrape **HTTP endpoint của Node Exporter**, không trực tiếp mở file trên máy đích; các mẫu được ingest vào TSDB cùng nhãn `job`, `instance` và các target labels khác.
5. Dashboard và alerting rules dùng PromQL để tính **tuổi kết quả**, phát hiện lần chạy gần nhất thất bại, hoặc job đã lâu không chạy.

Sau khi job thoát, file `.prom` vẫn tồn tại. Vì vậy các lần scrape tiếp theo vẫn nhận cùng **giá trị Gauge cuối cùng**, với **sample timestamp mới**. Đây là hành vi dự kiến và chính là lý do cần kiểm tra **freshness** của dữ liệu.

### 1.1. Trách nhiệm của từng thành phần

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Script/cron | Thực thi và đánh giá thành công/thất bại | `backup-orders.sh` |
| Thư mục textfile | Chứa snapshot metrics cuối của những tác vụ cục bộ | `/var/lib/node_exporter/textfile_collector` |
| Node Exporter | Đọc file `.prom` và công bố metrics cùng metrics host | `http://host-a:9100/metrics` |
| Prometheus Server | Scrape exporter, ghi TSDB, thực thi PromQL/rules | `scrape_configs` |
| Alertmanager | Xử lý, định tuyến và gửi cảnh báo | Alert sau khi rule chuyển sang firing |

**Không** đặt `--collector.textfile.directory` trong `prometheus.yml`: đây là **cờ khởi chạy Node Exporter**. Trong `prometheus.yml` chỉ cần khai báo job để scrape Node Exporter.

### 1.2. Khi nào nên chọn textfile collector?

**Phù hợp** cho:

- Cron job bảo trì hoặc backup **gắn với máy**.
- Tác vụ đo đạc quá đắt để chạy lại tại mỗi lần scrape.
- Kiểm tra cục bộ như trạng thái RAID, bản cập nhật gần nhất, kết quả xác minh file.
- Dữ liệu snapshot không cần cung cấp HTTP endpoint riêng.

**Cần cân nhắc giải pháp khác** khi:

- Một batch job **gắn với dịch vụ** thay vì host, di chuyển giữa worker khác nhau: đánh giá Pushgateway với quy trình cleanup metrics rõ ràng hoặc xuất metrics trực tiếp từ scheduler/controller.
- Một dịch vụ chạy liên tục: instrument endpoint `/metrics` bằng client library.
- Muốn giữ lịch sử từng sự kiện/request, stdout/stderr, ID giao dịch: dùng logs hoặc tracing, không đặt từng ID thành nhãn metric.
- Chạy container với storage tạm và không có volume chia sẻ cho Node Exporter: phải thiết kế mount/ownership trước, không giả định file trong container của job tự xuất hiện trong exporter.

Node Exporter phân biệt textfile collector cho **machine-tied metrics** và Pushgateway cho **service-level metrics** trong những trường hợp phù hợp. Không nên chọn công nghệ chỉ dựa vào việc job sống bao lâu.

## 2. Bật textfile collector và cấu hình scrape

### 2.1. Trên máy chạy Node Exporter

Tạo thư mục (ví dụ Linux):

```bash
sudo install -d -m 0755 /var/lib/node_exporter/textfile_collector
```

Trong môi trường thật, phân quyền để **user chạy job có thể ghi** và **user Node Exporter có thể đọc**, đồng thời tránh cho user không tin cậy sửa file. Có thể chọn owner/group riêng và dùng quyền chặt hơn `0755`/`0644` nếu phù hợp.

Khởi động Node Exporter với flag:

```bash
node_exporter \
  --collector.textfile.directory=/var/lib/node_exporter/textfile_collector
```

Nếu dùng systemd, container hoặc Kubernetes DaemonSet, flag phải được thêm vào cấu hình khởi chạy thực tế; đường dẫn là **đường dẫn mà process Node Exporter nhìn thấy**. Khi job và exporter chạy trong những container riêng, cần mount đúng volume ở cả hai phía.

Kiểm tra sơ bộ:

```bash
curl -fsS http://127.0.0.1:9100/metrics |
  grep '^node_textfile_'
```

Một metric tự giám sát collector thường gặp:

```text
# HELP node_textfile_scrape_error 1 if there was an error opening or reading a file, 0 otherwise
# TYPE node_textfile_scrape_error gauge
node_textfile_scrape_error 0
```

Khi có file được đọc thành công, Node Exporter cũng xuất `node_textfile_mtime_seconds{file="..."}` phản ánh **thời điểm sửa file trên filesystem**. Mtime không tự động có nghĩa là **job nghiệp vụ thành công**.

### 2.2. Trên Prometheus

Ví dụ một phần `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: node-exporter
    static_configs:
      - targets:
          - host-a:9100
          - host-b:9100
        labels:
          environment: production
```

Các hostname trên chỉ để minh họa. Phải đảm bảo DNS/mạng/TLS/auth phù hợp và target thực sự trả `/metrics`. Nếu đã có service discovery và relabeling cho Node Exporter, có thể sử dụng lại thay vì duy trì danh sách tĩnh.

## 3. Cấu trúc file `.prom` và giới hạn timestamp

Một file `backup_status.prom` có thể chứa:

```text
# HELP local_backup_last_completion_timestamp_seconds Unix time of the last completed backup run.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
# HELP local_backup_last_exit_code Exit code of the last completed backup run.
# TYPE local_backup_last_exit_code gauge
local_backup_last_exit_code 0
# HELP local_backup_duration_seconds Duration of the last completed backup run in seconds.
# TYPE local_backup_duration_seconds gauge
local_backup_duration_seconds 42
```

Các giá trị trên là **minh họa**, không phải kết quả thực tế. Chúng dùng **Prometheus text exposition format**:

- `# HELP` mô tả ý nghĩa metric, `# TYPE` khai báo kiểu.
- Sample có dạng `metric_name{labels...} value`, có thể không có labels.
- Snapshot của thời gian hoàn thành, trạng thái và duration phù hợp với **Gauge**.
- Tên metric nên biểu thị đơn vị (`_seconds`, `_bytes`) và ý nghĩa; không trùng với metrics từ Node Exporter.
- File phải có tên kết thúc bằng `.prom`, encoding UTF-8, cú pháp labels hợp lệ và các dòng kết thúc bằng LF (`\n`).
- Tránh để nhiều file xuất cùng metric name và cùng bộ labels; khi đó dữ liệu có thể trùng hoặc bị từ chối.

### 3.1. **Không hỗ trợ sample timestamp do client cung cấp**

Prometheus text format nói chung hỗ trợ sample có timestamp tường minh, nhưng **Textfile collector của Node Exporter không chấp nhận timestamp gắn ở cuối sample**. Ví dụ **sai**:

```text
local_backup_last_completion_timestamp_seconds 1765000000 1765000000000
```

Số thứ hai là **client-side sample timestamp**, không phải một giá trị bổ sung. Với Node Exporter textfile collector, file chứa sample timestamp có thể **bị bỏ qua toàn bộ** và `node_textfile_scrape_error` được đặt thành `1`.

Ví dụ **đúng**:

```text
# HELP local_backup_last_completion_timestamp_seconds Unix seconds of the last completed backup.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
```

Lúc này:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Giá trị Gauge | `1765000000` | Thời điểm job **hoàn thành**, Unix epoch **giây** |
| Timestamp của sample TSDB | Do Prometheus xác định lúc scrape | Thời điểm Prometheus **quan sát** giá trị trong file |

Prometheus có thể scrape mỗi 15 giây và lưu nhiều điểm dữ liệu bằng cùng giá trị `1765000000`. Đó là **snapshot của lần hoàn thành cuối**, không phải lỗi metric đứng yên.

### 3.2. Vì sao là Gauge?

Unix timestamp là một giá trị trạng thái/thời điểm, **không phải số đếm tích lũy**. Dùng Gauge cho timestamp, exit code, duration lần cuối. Counter `_total` thích hợp cho một số đo tăng tích lũy **nếu job hoặc một hệ thống bền vững thật sự duy trì trạng thái counter qua nhiều lần thực thi**. Không tạo Counter mới bằng `1` ở mỗi cron run rồi xem đó là tổng số lần chạy: số liệu sẽ reset theo mỗi invocation.

## 4. Thiết kế metrics theo trạng thái hoàn thành

Một tác vụ backup chạy mỗi ngày cần phân biệt **đã hoàn thành**, **đã thành công** và **có lỗi hay không**:

| Metric | Khi cập nhật | Câu hỏi trả lời |
|---|---|---|
| `local_backup_last_completion_timestamp_seconds` | Mọi lần chạy kết thúc có ghi kết quả | “Lần chạy cuối kết thúc lúc nào?” |
| `local_backup_last_success_timestamp_seconds` | **Chỉ** khi job thật sự thành công | “Đã bao lâu chưa có kết quả thành công?” |
| `local_backup_last_exit_code` | Mọi lần kết thúc có kết quả | “Lần chạy gần nhất có exit code gì?” |
| `local_backup_duration_seconds` | Mọi lần kết thúc có kết quả | “Lần chạy gần nhất mất bao lâu?” |
| `node_textfile_scrape_error` | Do Node Exporter xuất khi đọc textfile | “Collector có phát hiện lỗi đọc/parse file không?” |
| `node_textfile_mtime_seconds` | Do Node Exporter xuất cho file đọc được | “File snapshot được sửa lần cuối lúc nào?” |

### 4.1. Ví dụ hai lần chạy liên tiếp

| Lần chạy | Kết quả | Completion | Success |
|---|---|---|---|
| Thứ Hai 01:00 | Thành công | Cập nhật | Cập nhật |
| Thứ Ba 01:00 | Thất bại | **Cập nhật** | **Giữ nguyên giá trị từ Thứ Hai** |
| Thứ Tư 01:00 | Scheduler không kích hoạt | **Không đổi** | **Không đổi** |

Nếu chỉ nhìn `last_completion`, một lần thất bại vừa hoàn thành có thể trông như “mới và ổn”. Nếu chỉ nhìn `last_success`, biết rằng backup quá hạn nhưng không phân biệt được **job vẫn chạy và thất bại** hay **scheduler không chạy**. Khi hai metrics đi cùng exit code, kết quả chẩn đoán rõ hơn.

**Thành công phải dựa trên điều kiện nghiệp vụ**, không chỉ lời hứa của script: có thể cần kiểm tra checksum, số bản ghi, file đích hoặc thử phục hồi. Không cập nhật `last_success` chỉ vì một lệnh thao tác trả `0` nhưng bản backup không đủ dữ liệu.

### 4.2. Label không nên biểu diễn từng lần chạy

Với job của một máy, Prometheus đã gắn `instance` qua scrape target. Không cần thêm label `host_id` bằng giá trị thay đổi mỗi lần job chạy. Có thể thêm `task="backup"` khi sử dụng cùng một họ metric cho **một danh sách task hữu hạn**, nhưng tránh `request_id`, `backup_id`, đường dẫn file ngẫu nhiên hoặc `timestamp` làm label.

Nếu timestamp được biến thành **label**, mỗi lần chạy tạo một time series khác nhau; cùng một Gauge timestamp ở **giá trị** thì chỉ cập nhật series hiện có, tối ưu cardinality hơn nhiều.

## 5. Vì sao cần ghi file nguyên tử?

Nếu script ghi trực tiếp vào file `backup_status.prom` trong khi Node Exporter đang đọc, exporter có thể thấy:

- File mới bị truncate nhưng chưa ghi đủ.
- Một dòng `# HELP` hoặc `# TYPE` thiếu sample.
- Một dòng chưa hoàn chỉnh hoặc metadata mâu thuẫn.
- Một phần trạng thái mới trộn với phần trạng thái cũ.

Ví dụ **không an toàn**:

```bash
echo 'local_backup_last_exit_code 0' > /var/lib/node_exporter/textfile_collector/backup_status.prom
echo 'local_backup_duration_seconds 42' >> /var/lib/node_exporter/textfile_collector/backup_status.prom
```

Nên thực hiện:

1. Tạo file tạm **trong cùng filesystem**, với tên **không kết thúc bằng `.prom`**.
2. Ghi **snapshot metrics hoàn chỉnh**, đóng file và cho Node Exporter quyền đọc.
3. Đổi tên từ file tạm sang đích `*.prom` bằng thao tác rename nguyên tử.

Ví dụ trên Linux:

```bash
out_dir=/var/lib/node_exporter/textfile_collector
tmp=$(mktemp "${out_dir}/.backup_status.XXXXXX")

{
  printf '# HELP local_backup_last_exit_code Exit code of last backup run.\n'
  printf '# TYPE local_backup_last_exit_code gauge\n'
  printf 'local_backup_last_exit_code %s\n' 0
} > "$tmp"

chmod 0644 "$tmp"
mv -f -- "$tmp" "${out_dir}/backup_status.prom"
```

Đặt file tạm **cùng filesystem** với đích vì `mv` khác filesystem có thể chuyển thành **copy + delete**, không còn rename nguyên tử. Đừng mặc định `/tmp` ở cùng filesystem với thư mục textfile. Một script thực tế nên có `trap` dọn file tạm khi gặp lỗi.

Rename nguyên tử nhằm tránh exporter đọc file **đang ghi dở**; nó không tương đương bảo đảm dữ liệu được `fsync` bền vững qua mất điện hay tất cả file đổi cùng lúc. Khi yêu cầu durability cao, cần bổ sung thiết kế riêng.

## 6. Ví dụ Bash đầy đủ: backup và ghi kết quả

Giả sử `/usr/local/bin/backup-orders` thực thi backup thật và trả mã khác `0` khi job **không đạt điều kiện thành công**. Wrapper này ghi metrics sau mỗi lần hoàn thành:

```bash
#!/usr/bin/env bash
set -euo pipefail

metrics_dir="/var/lib/node_exporter/textfile_collector"
status_file="${metrics_dir}/backup_status.prom"
success_file="${metrics_dir}/backup_success.prom"

# Job phải có quyền ghi, Node Exporter cần có quyền đọc.
if [[ ! -d "$metrics_dir" || ! -w "$metrics_dir" ]]; then
  echo "Missing/unwritable directory: $metrics_dir" >&2
  exit 2
fi

tmp_status=""
tmp_success=""
cleanup() {
  if [[ -n "$tmp_status" ]]; then rm -f -- "$tmp_status"; fi
  if [[ -n "$tmp_success" ]]; then rm -f -- "$tmp_success"; fi
}
trap cleanup EXIT

started_at=$(date +%s)
exit_code=0

# Không để set -e thoát trước khi xuất failure metrics.
/usr/local/bin/backup-orders || exit_code=$?

finished_at=$(date +%s)
duration_seconds=$((finished_at - started_at))

# File trạng thái: luôn đổi khi job kết thúc, kể cả thất bại.
tmp_status=$(mktemp "${metrics_dir}/.backup_status.XXXXXX")
{
  printf '%s\n' '# HELP local_backup_last_completion_timestamp_seconds Unix seconds when backup last completed.'
  printf '%s\n' '# TYPE local_backup_last_completion_timestamp_seconds gauge'
  printf 'local_backup_last_completion_timestamp_seconds %s\n' "$finished_at"

  printf '%s\n' '# HELP local_backup_last_exit_code Exit status of last completed backup.'
  printf '%s\n' '# TYPE local_backup_last_exit_code gauge'
  printf 'local_backup_last_exit_code %s\n' "$exit_code"

  printf '%s\n' '# HELP local_backup_duration_seconds Duration of last completed backup in seconds.'
  printf '%s\n' '# TYPE local_backup_duration_seconds gauge'
  printf 'local_backup_duration_seconds %s\n' "$duration_seconds"
} > "$tmp_status"

chmod 0644 "$tmp_status"
mv -f -- "$tmp_status" "$status_file"
tmp_status=""

# File success: CHỈ ghi mới khi backup thành công.
if (( exit_code == 0 )); then
  tmp_success=$(mktemp "${metrics_dir}/.backup_success.XXXXXX")
  {
    printf '%s\n' '# HELP local_backup_last_success_timestamp_seconds Unix seconds when backup last succeeded.'
    printf '%s\n' '# TYPE local_backup_last_success_timestamp_seconds gauge'
    printf 'local_backup_last_success_timestamp_seconds %s\n' "$finished_at"
  } > "$tmp_success"

  chmod 0644 "$tmp_success"
  mv -f -- "$tmp_success" "$success_file"
  tmp_success=""
fi

exit "$exit_code"
```

**Điều kiện áp dụng:** sử dụng Bash và các lệnh Unix thông dụng; tạo thư mục có quyền phù hợp; lệnh backup phải tồn tại và trả mã đúng với kết quả nghiệp vụ. Tất cả thao tác đều minh họa cho máy Linux; không chạy nguyên văn trên PowerShell Windows.

### 6.1. File sau lần thành công

```text
# HELP local_backup_last_completion_timestamp_seconds Unix seconds when backup last completed.
# TYPE local_backup_last_completion_timestamp_seconds gauge
local_backup_last_completion_timestamp_seconds 1765000000
# HELP local_backup_last_exit_code Exit status of last completed backup.
# TYPE local_backup_last_exit_code gauge
local_backup_last_exit_code 0
# HELP local_backup_duration_seconds Duration of last completed backup in seconds.
# TYPE local_backup_duration_seconds gauge
local_backup_duration_seconds 42
```

Và file `backup_success.prom`:

```text
# HELP local_backup_last_success_timestamp_seconds Unix seconds when backup last succeeded.
# TYPE local_backup_last_success_timestamp_seconds gauge
local_backup_last_success_timestamp_seconds 1765000000
```

Nếu job thất bại ở lần chạy sau, `backup_status.prom` được thay bằng timestamp mới, `last_exit_code != 0` và duration mới; **backup_success.prom giữ nguyên timestamp cũ**. Nếu lần đầu chạy đã thất bại, file success **có thể chưa tồn tại**.

### 6.2. Các giới hạn của wrapper

1. Mỗi file được rename nguyên tử **riêng lẻ**; hai file không cùng một transaction. Một lần scrape rất đúng lúc có thể thấy trạng thái mới và timestamp success cũ, hoặc ngược lại. Không ghép hai file để đòi hỏi snapshot tuyệt đối đồng thời.
2. Nếu scheduler không chạy, job bị kill hoặc host mất điện **trước khi ghi file**, snapshot cũ vẫn tồn tại. Phải có alert **quá hạn hoàn thành/thành công**.
3. Hai lần job chạy **chồng nhau** có thể ghi đè kết quả trái thứ tự. Dùng `flock`, systemd timer hoặc concurrency policy tương ứng để đảm bảo một phiên xử lý cùng lúc.
4. Nếu thao tác ghi metrics thất bại, job có thể thành công nhưng metrics chưa cập nhật; cần kiểm tra exit status của wrapper, logs và độ mới của file.
5. Đồng hồ host phải đủ chính xác. Timestamp lấy từ `date +%s` cần được so sánh với `time()` của Prometheus; lệch NTP có thể sinh tuổi âm hoặc alert sai.
6. `duration_seconds` ở ví dụ có độ phân giải 1 giây; với tác vụ rất ngắn cần đồng hồ đo duration thích hợp, ưu tiên monotonic clock.

### 6.3. Ví dụ lịch cron

```cron
0 1 * * * /usr/local/bin/run-backup-with-metrics.sh
```

Ví dụ chạy mỗi ngày vào 01:00 theo timezone hệ thống. Scheduler phải chạy với user có quyền cần thiết và **không tự ý ghi thông tin nhạy cảm vào metrics**. Nếu dùng systemd timer, Kubernetes CronJob hoặc scheduler khác, phải làm rõ missed run, retry và overlapping runs.

## 7. Kiểm tra Node Exporter đã đọc đúng file chưa?

### 7.1. Kiểm tra tại máy

Sau khi chạy wrapper:

```bash
ls -l /var/lib/node_exporter/textfile_collector/*.prom

curl -fsS http://127.0.0.1:9100/metrics |
  grep -E '^(local_backup_|node_textfile_)'
```

Nếu dữ liệu hợp lệ, response của Node Exporter sẽ chứa các metric `local_backup_*` cùng các metric tự giám sát collector. Nếu không thấy, kiểm tra theo thứ tự:

1. Node Exporter đang chạy với `--collector.textfile.directory` **đúng thư mục**?
2. File đích có kết thúc bằng `.prom`, thay vì `.tmp`, `.prom.tmp` hoặc `.txt`?
3. Process Node Exporter có quyền mở thư mục và đọc file? Trong container đường dẫn đã được mount vào exporter chưa?
4. Payload đúng Prometheus text exposition, không có sample timestamp, tên metric và metadata có hợp lệ?
5. Collector có báo lỗi qua `node_textfile_scrape_error` và logs Node Exporter hay không?

### 7.2. Các chỉ số tự giám sát textfile collector

```promql
node_textfile_scrape_error{job="node-exporter"}

node_textfile_mtime_seconds{job="node-exporter"}
```

| Metric | Ý nghĩa | Không được hiểu nhầm |
|---|---|---|
| `node_textfile_scrape_error` | Giá trị `1` nếu collector phát hiện lỗi đọc hoặc parse một file/thư mục; `0` nếu không phát hiện lỗi | `0` **không** có nghĩa backup thành công hoặc file mới. |
| `node_textfile_mtime_seconds{file="..."}` | Mtime của một file `.prom` đã đọc thành công, tính bằng Unix seconds | Mtime là **thời điểm filesystem thay đổi**, không luôn trùng với lúc công việc nghiệp vụ hoàn thành. |
| `up{job="node-exporter"}` | `1` khi Prometheus scrape Node Exporter thành công | `up=1` không khẳng định cron job chạy, file được cập nhật hay tác vụ thành công. |

Đặc biệt, `node_textfile_scrape_error=1` có thể chỉ do **một file** trong thư mục không hợp lệ; metrics từ file khác vẫn có thể được thu thập. Để tìm file lỗi, cần xem logs và đối chiếu các file. File bị từ chối thường không có chuỗi `node_textfile_mtime_seconds` cập nhật tương ứng.

### 7.3. Mtime khác timestamp nghiệp vụ

```promql
# Tuổi file trạng thái (giây), chỉ khi label file khớp đường dẫn trong exporter
time() - node_textfile_mtime_seconds{
  job="node-exporter",
  file=~".*/backup_status[.]prom"
}

# Tuổi kết quả backup thành công
time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter"
}
```

Khi job chạy rồi **thất bại**, file `backup_status.prom` được cập nhật mới, nhưng `backup_success.prom` vẫn giữ thời điểm thành công cũ. Vì vậy **mtime mới** của file status không đủ để khẳng định backup đang khỏe. Khi job được restore/migrate mà file bị copy lại, mtime có thể mới trong khi nội dung vẫn rất cũ.

Đối với tác vụ có mốc hoàn thành rõ ràng, nên tin vào Gauge timestamp mà **chính logic job** xuất, không biến mtime thành tiêu chí duy nhất.

## 8. Truy vấn PromQL: dữ liệu có đủ mới và thành công không?

Giả sử backup được dự kiến chạy **mỗi 24 giờ**. Để dành khoảng đệm cho thời gian chạy, scheduler jitter và độ trễ scrape, ta chọn ngưỡng **26 giờ**. Đây là ví dụ; ngưỡng production phải phù hợp SLA thực tế.

### 8.1. Tuổi thành công gần nhất

```promql
time() - local_backup_last_success_timestamp_seconds{job="node-exporter"}
```

Hàm `time()` trả Unix timestamp hiện tại theo giây ở thời điểm truy vấn. Lấy nó trừ **giá trị Gauge timestamp** tạo thành thời gian đã trôi qua:

```promql
time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter"
} > 26 * 3600
```

Khi metric tồn tại và mốc thành công quá 26 giờ, biểu thức chọn series tương ứng. Đây là cách đúng để alert một timestamp được lưu **làm giá trị**, không phải dùng `timestamp(local_backup_last_success_timestamp_seconds)`: hàm `timestamp()` trả thời điểm **Prometheus thu được sample**, vốn vẫn mới sau mỗi lần scrape dù job không chạy.

### 8.2. Tuổi của lần hoàn thành cuối

```promql
time() - local_backup_last_completion_timestamp_seconds{
  job="node-exporter"
} > 26 * 3600
```

Nếu job không chạy, bị kill trước khi ghi file, scheduler lỗi hoặc tiến trình treo, metric `last_completion` giữ giá trị cũ và biểu thức sẽ cảnh báo khi quá hạn (nếu series còn được expose). Không tự kết luận nguyên nhân từ một biểu thức này.

### 8.3. Kết quả lần gần nhất

```promql
local_backup_last_exit_code{job="node-exporter"} != 0
```

Giá trị khác `0` cho biết lần hoàn thành cuối được ghi là thất bại. Vì đây là Gauge trạng thái, **không dùng `rate()`**. Nếu job chưa từng ghi metrics, biểu thức này không phát hiện được: nó trả vector rỗng.

### 8.4. Trường hợp **metric không tồn tại**

Một lỗi monitoring phổ biến là viết chỉ một rule so sánh timestamp. Nếu host chưa từng backup thành công, `last_success` có thể **không được xuất**, và `time()-last_success > threshold` trả **không có series**, chứ không tự đánh giá là lỗi.

Với điều kiện **mọi host của `job="node-exporter"` đều bắt buộc phải có backup**, dùng:

```promql
up{job="node-exporter"} == 1
unless on (job, instance)
local_backup_last_success_timestamp_seconds{job="node-exporter"}
```

Phép `unless` giữ những `up` series của các target đang scrape thành công **không có** series `last_success` trùng bộ `(job, instance)`. Điều này hữu dụng để tìm host chưa từng xuất timestamp thành công. Nếu chỉ một phần host chạy backup theo thiết kế, **phải lọc tập host bắt buộc** bằng nhãn `role` hoặc scrape job riêng; nếu không sẽ báo sai trên host không cài backup.

Với một target cụ thể có thể dùng:

```promql
absent(local_backup_last_success_timestamp_seconds{
  job="node-exporter",
  instance="host-a:9100"
})
```

`absent()` trả tín hiệu khi không có series tương ứng. Đây không phải cách xác minh inventory toàn hệ thống khi host có thể biến mất khỏi service discovery.

### 8.5. Collector lỗi hay Prometheus scrape lỗi?

```promql
node_textfile_scrape_error{job="node-exporter"} != 0

up{job="node-exporter"} == 0
```

- **Collector lỗi:** Node Exporter vẫn có thể trả HTTP scrape thành công, nhưng một file `.prom` bị parse lỗi hoặc không mở được. Một số metrics nghiệp vụ có thể biến mất.
- **Node Exporter không scrape được:** Prometheus không nhận được response hợp lệ do lỗi mạng, port, xác thực, TLS, timeout hoặc Node Exporter bị dừng.
- **Target biến mất khỏi discovery:** chuỗi `up` có thể trở thành stale, không còn tồn tại trong instant query. Phải kết hợp kiểm kê host kỳ vọng hoặc nguồn trạng thái scheduler/hạ tầng.

Để tránh một nguồn gây ra quá nhiều alert trùng nghĩa, có thể cấu hình inhibition/routing trong Alertmanager, nhưng không nên bỏ mất các tín hiệu phân biệt nguyên nhân.

## 9. Ví dụ alerting rules

Đặt rules trong một file riêng như `/etc/prometheus/rules/local-backup.yml` và khai báo đường dẫn qua `rule_files` trong `prometheus.yml`:

```yaml
groups:
  - name: local-backup.rules
    interval: 30s
    rules:
      - alert: LocalBackupLastRunFailed
        expr: local_backup_last_exit_code{job="node-exporter"} != 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Backup gần nhất thất bại trên {{ $labels.instance }}"
          description: "Kiểm tra log job và exit status thực tế."

      - alert: LocalBackupNoRecentCompletion
        expr: |
          time() -
          local_backup_last_completion_timestamp_seconds{job="node-exporter"}
          > 26 * 3600
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Không thấy backup hoàn thành gần đây trên {{ $labels.instance }}"

      - alert: LocalBackupNoRecentSuccess
        expr: |
          time() -
          local_backup_last_success_timestamp_seconds{job="node-exporter"}
          > 26 * 3600
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Lần thành công backup cuối đã quá hạn: {{ $labels.instance }}"

      - alert: LocalBackupNeverReportedSuccess
        expr: |
          up{job="node-exporter"} == 1
          unless on (job, instance)
          local_backup_last_success_timestamp_seconds{job="node-exporter"}
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Chưa có kết quả thành công từ {{ $labels.instance }}"

      - alert: NodeTextfileCollectorError
        expr: node_textfile_scrape_error{job="node-exporter"} != 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Node textfile collector đọc file lỗi trên {{ $labels.instance }}"

      - alert: NodeExporterUnreachable
        expr: up{job="node-exporter"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được Node Exporter {{ $labels.instance }}"
```

**Giả định cần thay đổi theo hạ tầng:** toàn bộ node-exporter targets ở job này **đều phải chạy backup hàng ngày**. Nếu không đúng, phải lọc bằng nhãn target như `role` hoặc tạo một job scrape riêng chỉ cho những node có backup. Ngưỡng 26 giờ cũng chỉ phù hợp cho công việc dự kiến mỗi 24 giờ với khoảng đệm 2 giờ.

### 9.1. Những gì rules có thể bỏ sót

- Nếu `last_completion`/`last_success` không tồn tại, các biểu thức so sánh tuổi không trả series; bổ sung rules kiểm tra absence theo tập mục tiêu kỳ vọng.
- Nếu Node Exporter **bị xóa khỏi service discovery**, ngay cả `up==0` có thể không tồn tại. Cần kiểm kê target và giám sát trạng thái infrastructure/scheduler độc lập.
- Nếu đồng hồ máy chạy backup bị lệch, so sánh `time()` với Gauge có thể âm, lệch lớn hoặc dẫn tới alert giả; đồng bộ thời gian NTP.
- Nếu tác vụ chạy rất lâu, chưa thể biết nó đang chạy hay không chỉ bằng `last_completion`. Có thể thêm metric `last_start_timestamp_seconds` hoặc sử dụng scheduler metrics để phân biệt “đang chạy” và “không khởi động”.
- Nếu Node Exporter đọc lỗi, một số metrics nghiệp vụ có thể không xuất; phải giữ alert `node_textfile_scrape_error` bên cạnh rules nghiệp vụ.
- Nếu dữ liệu được khôi phục từ bản cũ sau khi rebuild host, timestamp thành công cũ không tự chứng minh backup hiện tại vẫn hợp lệ; cần một nguồn trạng thái bền vững và quy trình xác minh.

### 9.2. Kiểm tra file rules

```bash
promtool check rules /etc/prometheus/rules/local-backup.yml
```

Sau khi rules được nạp bằng `rule_files` và Prometheus reload/restart thành công, kiểm tra trang **Rules/Alerts** và thử những tình huống trong môi trường lab. `for: 10m` yêu cầu điều kiện duy trì liên tục theo lịch đánh giá, không có nghĩa Prometheus phải đợi đến giờ cron mới chạy rules.

## 10. Nhiều tác vụ, nhiều máy và vòng đời metrics

### 10.1. Một số file gợi ý

```text
/var/lib/node_exporter/textfile_collector/
  backup_status.prom
  backup_success.prom
  certificate_check.prom
  filesystem_audit.prom
```

Mỗi file nên sở hữu các metric family được đặt tên rõ ràng. Nếu hai file cùng xuất metric name với cùng bộ nhãn, có nguy cơ metric trùng hoặc báo lỗi. **Không dùng textfile như database nhiều writer**; khi cần nhiều job chia sẻ một file, phải có một tiến trình tổng hợp kết quả tuần tự hoặc cơ chế đồng bộ riêng.

Khi **ngừng vĩnh viễn** một job, cần xóa file `.prom` tương ứng theo quy trình decommission và cập nhật các alert/host inventory. Nếu giữ file cũ, Node Exporter vẫn công bố snapshot và rule tuổi có thể tiếp tục báo lỗi. Ngược lại, không xóa file đơn thuần để “chữa” job đang bị lỗi.

### 10.2. Metric chung có nhãn task hữu hạn

Nếu cần, có thể chuẩn hóa nhiều tác vụ thành một metric với label `task`:

```text
# HELP local_task_last_success_timestamp_seconds Unix time of last successful task run.
# TYPE local_task_last_success_timestamp_seconds gauge
local_task_last_success_timestamp_seconds{task="backup"} 1765000000
local_task_last_success_timestamp_seconds{task="certificate_check"} 1764990000
```

Chỉ nên làm khi `task` có một danh sách giá trị nhỏ, ổn định và có owner rõ ràng. Tránh đưa `backup_id`, `user_id`, `request_id` hoặc timestamp mỗi lần chạy thành nhãn; chúng tạo chuỗi thời gian mới không giới hạn và tăng TSDB cardinality.

### 10.3. Job có thể chuyển giữa các host

Giả sử scheduler chuyển một job logic từ `host-a` sang `host-b`:

- File `.prom` cũ trên host-a vẫn tồn tại, có thể tiếp tục xuất timestamp cũ.
- Host-b bắt đầu xuất metric của cùng công việc nhưng nhãn `instance` khác.
- `max()` hoặc `sum()` giữa hai host không tự chứng minh kết quả service-level là đúng; cần xác định **host nào đang sở hữu job**.

Nếu vòng đời công việc không gắn host, nên đánh giá metrics ở scheduler/controller hoặc Pushgateway với chính sách cleanup rõ ràng thay vì tiếp tục giả định textfile collector của một host là nguồn sự thật duy nhất.

Với hai replica Prometheus HA cùng scrape một Node Exporter, dữ liệu trong TSDB của hai scraper độc lập. Khi truy vấn một backend hợp nhất, cần **deduplication HA** để tránh đếm hai bản series; không cộng hai timestamp Gauge.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| File `.prom` tồn tại nhưng không thấy metric | Node Exporter chưa bật collector hoặc trỏ sai thư mục | Xem cờ process, mount, quyền và `/metrics`. |
| `node_textfile_scrape_error=1` | Parse lỗi, file không đọc được hoặc chứa client-side timestamp | Xem log exporter và file raw; không chỉ nhìn HTTP 200. |
| `up=1` nhưng backup đã quá hạn | Node Exporter vẫn phục vụ HTTP dù cron dừng | Dùng `time()-last_success` và `time()-last_completion`. |
| Lần thất bại làm thời điểm success thành mới | Script cập nhật success vô điều kiện | Chỉ ghi success khi backup thực sự thành công. |
| Job chưa từng chạy mà không có alert | Rules chỉ so sánh metric hiện có | Bổ sung `absent`/`unless` theo danh sách host mong đợi. |
| Parse lỗi lúc script đang chạy | Ghi trực tiếp vào file `.prom` | Ghi file tạm rồi rename nguyên tử. |
| Metrics trông như “quay về lần chạy cũ” | Hai job overlap, job cũ ghi đè muộn | Sử dụng khóa/scheduler concurrency policy. |
| File có trên host nhưng exporter container không thấy | Chưa mount volume hoặc sai đường dẫn trong container | Xem mounts và quyền đọc trong namespace exporter. |
| Collector error 0 nhưng business result lỗi | File hợp lệ cú pháp nhưng exit code khác 0 | Phân biệt metric sức khỏe collector với metric nghiệp vụ. |
| Mtime mới dù `last_success` cũ | Status file cập nhật bởi job thất bại hoặc file được copy lại | Dùng timestamp thành công nghiệp vụ thay vì mtime. |
| Không thấy dữ liệu sau thay đổi job | Prometheus metric relabel drop metric hoặc sai selector | Kiểm tra target, query, labels và relabeling. |
| File của job đã ngừng vẫn xuất metrics | Chưa cleanup file textfile | Decommission có kiểm soát, cập nhật alert/rules. |

### 11.1. Trình tự khắc phục hiệu quả

1. **Scheduler/job:** job đã chạy, exit status, logs, concurrency, định nghĩa thành công?
2. **File:** tên có đuôi `.prom`, đúng directory, encoding, HELP/TYPE, giá trị Gauge, không có sample timestamp, rename nguyên tử?
3. **Node Exporter:** flag collector, quyền file/volume, `node_textfile_scrape_error`, logs và response `/metrics`?
4. **Prometheus:** target `up`, labels `job`/`instance`, metric có bị metric relabeling drop không?
5. **PromQL/rules:** selector đúng host, xử lý thiếu metric, ngưỡng freshness theo lịch, timezone và clock skew?
6. **Grafana/Alertmanager:** datasource có metric chưa, rule đã nạp chưa, routing và inhibition có che mất alert?

Nếu metric không xuất hiện trong Node Exporter `/metrics` thì chỉnh Grafana không khắc phục được nguồn dữ liệu.

## 12. Bài thực hành: giám sát backup hàng ngày trên một host

**Bối cảnh:** host-a chạy backup-orders lúc 01:00 mỗi ngày; Prometheus scrape Node Exporter 15 giây một lần. Mỗi lần backup có thời điểm bắt đầu, kết thúc, exit code và điều kiện kiểm tra nghiệp vụ.

### 12.1. Các bước thực hiện

1. Tạo thư mục textfile và bật Node Exporter với `--collector.textfile.directory`.
2. Cấu hình scrape `host-a:9100` trong Prometheus và xác minh `up=1`.
3. Chạy wrapper Bash ở mục 6, thay lệnh backup bằng lệnh thử nghiệm **thành công** trong lab.
4. Kiểm tra hai file `backup_status.prom`, `backup_success.prom` và 4 metrics `local_backup_*` trong `/metrics`.
5. Chạy lại với lệnh mô phỏng **thất bại**; xác nhận `last_completion` mới, `last_exit_code != 0`, `last_success` giữ nguyên.
6. Tạm ngưng scheduler (chỉ trong lab), điều chỉnh ngưỡng freshness ngắn và quan sát quy tắc cảnh báo “quá lâu chưa hoàn thành”.
7. Thử làm hỏng cú pháp một file `.prom` để kiểm tra `node_textfile_scrape_error`, sau đó khôi phục.
8. Xóa riêng file success ở môi trường lab để kiểm tra `absent`/`unless`; không áp dụng thao tác xóa file này vào production đang chạy thật.

### 12.2. Các truy vấn cần ghi nhận

```promql
local_backup_last_exit_code{
  job="node-exporter",instance="host-a:9100"
}

time() - local_backup_last_completion_timestamp_seconds{
  job="node-exporter",instance="host-a:9100"
}

time() - local_backup_last_success_timestamp_seconds{
  job="node-exporter",instance="host-a:9100"
}

node_textfile_scrape_error{
  job="node-exporter",instance="host-a:9100"
}
```

### 12.3. Kết quả mong đợi

| Kịch bản | Completion | Success | Exit code / collector |
|---|---|---|---|
| Backup thành công | Cập nhật | Cập nhật | `exit_code=0`, collector khỏe |
| Backup thất bại | Cập nhật | Giữ giá trị cũ | `exit_code!=0`, collector vẫn có thể khỏe |
| Scheduler không chạy | Không đổi | Không đổi | Exit code giữ giá trị cũ, tuổi hai timestamp tăng |
| File status parse lỗi | Có thể mất metric status hiện tại | File success có thể vẫn đọc được | `node_textfile_scrape_error=1` |
| Node Exporter không scrape được | Không có sample mới | Không có sample mới | `up=0` nếu target còn hiện diện |

### 12.4. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao cron job ngắn có thể được Prometheus giám sát qua Node Exporter?

**Đáp án:** Job ghi metrics vào file `.prom` trước khi kết thúc; Node Exporter vẫn sống và xuất snapshot file khi Prometheus scrape.

**Câu 2.** Dòng `local_backup_last_success_timestamp_seconds 1765000000` có gắn client-side sample timestamp không?

**Đáp án:** Không. Số trên là **giá trị Gauge**. Sample timestamp do Prometheus gắn khi scrape.

**Câu 3.** Vì sao không dùng `local_backup_last_success_timestamp_seconds 1765000000 1765000000000`?

**Đáp án:** Trường thứ hai là client-side sample timestamp. Textfile collector **không hỗ trợ** và có thể bỏ qua file có timestamp đó.

**Câu 4.** Một backup thất bại có nên làm mới `last_success` không?

**Đáp án:** Không. Chỉ cập nhật `last_completion`, `last_exit_code` và `duration`; timestamp thành công giữ nguyên để phát hiện quá hạn.

**Câu 5.** Vì sao đổi tên file tạm nên diễn ra trên cùng filesystem?

**Đáp án:** Rename nguyên tử cho phép Node Exporter thấy snapshot hoàn chỉnh cũ hoặc mới, tránh đọc giữa lúc ghi.

**Câu 6.** `node_textfile_scrape_error=0` và `up=1` có chứng minh job backup thành công không?

**Đáp án:** Không. Hai chỉ số nói về sức khỏe HTTP scrape/collector, không nói về kết quả backup. Cần đo tuổi thành công và exit code.

**Câu 7.** Nếu file success chưa từng xuất hiện, biểu thức `time()-last_success > 26*3600` có alert tự động không?

**Đáp án:** Không. Metric vắng mặt tạo vector rỗng; phải bổ sung `absent()` hoặc `unless` so với tập target được kỳ vọng.

**Câu 8.** Một job di chuyển giữa hàng trăm worker ephemeral có phải ứng dụng mặc định tốt của textfile collector không?

**Đáp án:** Không hẳn. Cần thiết kế rõ volume, vòng đời job và cleanup; nếu job gắn với **dịch vụ logic** thay vì host, cân nhắc metrics scheduler/controller hoặc Pushgateway với chính sách lifecycle đúng.

**Tiêu chí hoàn thành:** xuất được timestamp hoàn thành dưới dạng Gauge không có client-side sample timestamp; ghi `.prom` an toàn; phân biệt kết thúc và thành công; viết được alert cho thất bại, quá hạn và metric vắng mặt; hiểu giới hạn machine-tied của textfile collector.

## 13. Ghi nhớ

- **Textfile collector** của **Node Exporter** đọc file `*.prom` cho metrics gắn với máy. Job ghi file, exporter công bố HTTP, Prometheus scrape exporter.
- Với job có mốc hoàn thành rõ ràng, hãy lưu **Unix epoch seconds làm giá trị Gauge**. **Không** thêm client-side timestamp ở cuối sample: Node Exporter textfile collector không hỗ trợ.
- Dùng ít nhất `last_completion`, `last_success`, `last_exit_code` khi cần phân biệt job không chạy với job chạy thất bại. **Thất bại không được làm mới timestamp thành công**.
- **Ghi file tạm và rename nguyên tử** trong cùng filesystem; ngăn job overlap và bảo đảm quyền đọc của exporter.
- `node_textfile_scrape_error=0` và `up=1` không đủ chứng minh job thành công. `node_textfile_mtime_seconds` là mtime của file, không đồng nghĩa thời điểm nghiệp vụ thành công.
- Cảnh báo cần bao phủ **tuổi của lần thành công/hoàn thành, kết quả, metric vắng mặt, lỗi collector và lỗi scrape**, với selector đúng tập host phải chạy job.
- Kiểm soát nhãn, tránh series mới cho mỗi request/file/job run; dọn file theo vòng đời tác vụ, dùng log/tracing cho chi tiết sự kiện.

## Tài liệu tham khảo

- [Prometheus Node Exporter — Textfile Collector](https://github.com/prometheus/node_exporter#textfile-collector): tham số `--collector.textfile.directory`, `*.prom`, ghi file nguyên tử, phạm vi machine-tied và giới hạn client-side timestamp.
- [Node Exporter — textfile collector source](https://github.com/prometheus/node_exporter/blob/master/collector/textfile.go): cách xử lý file, từ chối sample timestamp, metric `node_textfile_mtime_seconds` và `node_textfile_scrape_error`.
- [Prometheus Python client — Writing to textfile](https://github.com/prometheus/client_python/blob/master/docs/content/exporting/textfile.md): `CollectorRegistry`, `write_to_textfile()` và thao tác ghi file nguyên tử.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tên, đơn vị và kiểm soát cardinality.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): cú pháp text format và metadata HELP/TYPE.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `time()`, `absent()` và xử lý các series vắng mặt.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for` và annotations.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): so sánh machine-tied batch metrics và service-level batch jobs.
