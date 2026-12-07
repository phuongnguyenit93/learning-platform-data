# Sao lưu và phục hồi InfluxDB 2.x bằng influx backup, influx restore

> **Chương:** Sao lưu và phục hồi  
> **Phạm vi:** Sử dụng InfluxDB CLI v2 để sao lưu và phục hồi dữ liệu cùng metadata của InfluxDB OSS 2.x. Bài phân biệt backup toàn instance với backup theo bucket/organization, restore dữ liệu với restore thay thế toàn bộ instance, và các thay đổi quan trọng về token hashing từ InfluxDB 2.9.
>
> **Kết quả cần đạt:** Lập được lịch backup phù hợp RPO/RTO; chọn đúng token và phạm vi backup; bảo vệ bộ file backup; phục hồi một bucket hoặc toàn bộ instance; khôi phục sang máy chủ mới; xử lý khác biệt token hashing; và chứng minh bản backup có thể restore bằng một diễn tập định kỳ.

## 1. Xác định đúng phạm vi sản phẩm

`influx backup` và `influx restore` là lệnh của InfluxDB CLI dành cho **InfluxDB OSS 2.x**. Chúng làm việc với backup file set được tạo từ InfluxDB OSS 2.x.

| Sản phẩm | Cơ chế phù hợp | Ghi chú |
| --- | --- | --- |
| InfluxDB OSS 2.x | `influx backup` và `influx restore` | Phạm vi chính của bài |
| InfluxDB Cloud (TSM) | Quy trình durability/backup của dịch vụ và hướng dẫn từ InfluxData | CLI backup/restore không hỗ trợ Cloud |
| InfluxDB 1.x | `influxd backup` và `influxd restore` | Khác CLI, backup format và quy trình |
| InfluxDB 3 Core/Enterprise/Cloud | Công cụ và quy trình backup riêng của InfluxDB 3 | Không dùng nguyên lệnh v2 cho catalog/storage v3 |

Không suy luận rằng mọi sản phẩm cùng tên InfluxDB đều dùng chung định dạng backup. Nếu đang dùng Cloud hoặc InfluxDB 3, phải chuyển sang tài liệu backup của đúng sản phẩm.

### 1.1. Kiểm tra phiên bản server và CLI

Từ InfluxDB 2.1, CLI được đóng gói và phát hành độc lập với server. Vì vậy, số phiên bản CLI có thể khác số phiên bản InfluxDB.

Trước khi tạo hoặc phục hồi backup, ghi lại:
- Phiên bản InfluxDB server.
- Phiên bản Influx CLI.
- Hệ điều hành và kiến trúc máy.
- Host/port nguồn và đích.
- Organization và bucket liên quan.
- Token được dùng để backup/restore.
- Thư mục backup và dung lượng còn trống.

Ví dụ kiểm tra CLI:

~~~bash
influx version
influx backup --help
influx restore --help
~~~

Nếu dùng CLI mới với server cũ, đối chiếu compatibility của đúng lệnh. Ví dụ, tài liệu InfluxData nêu InfluxDB 2.10 CLI backup không tương thích với server trước 2.0.0.

Không nâng CLI ngay trong lúc diễn tập khôi phục production mà chưa thử với phiên bản server mục tiêu.

---

## 2. Backup chứa gì và cần credential nào?

### 2.1. Backup toàn instance

Lệnh backup không chỉ xuất các point. Backup toàn instance lưu dữ liệu và metadata cần cho restore của InfluxDB OSS 2.x vào một tập file trong thư mục đích.

Metadata có thể bao gồm các tài nguyên quản trị như:
- Organization và bucket metadata.
- Token và user metadata.
- Dashboard và các cấu hình key-value khác của InfluxDB.
- Các tài nguyên được hỗ trợ trong backup set của phiên bản server.

Để thực hiện backup toàn instance, tài liệu yêu cầu root authorization token — operator token được tạo trong bước setup đầu tiên hoặc token operator có quyền tương đương.

Không dùng read/write token chỉ có quyền trên một bucket để thay thế operator token khi muốn backup toàn bộ instance.

### 2.2. Backup theo organization hoặc bucket

Có thể giới hạn backup bằng:
- Organization name hoặc ID.
- Bucket name hoặc ID.

Backup theo bucket giúp:
- Phục hồi dữ liệu của một workload riêng.
- Kiểm thử trước khi thay đổi dữ liệu production.
- Di chuyển một bucket sang môi trường khác.
- Giảm phạm vi và dung lượng của file set.

Khi backup theo bucket, hãy lưu kèm metadata vận hành bên ngoài: organization nguồn, bucket ID/name, retention, token owner và các ứng dụng phụ thuộc. Không mặc định rằng backup một bucket tương đương backup toàn bộ users, tokens, dashboards và cấu hình của instance.

### 2.3. Backup không phải bản sao của mọi file trên máy chủ

`influx backup` bảo vệ dữ liệu và metadata của InfluxDB theo cơ chế backup API. Nó không thay thế việc sao lưu các thành phần triển khai bên ngoài, ví dụ:
- File cấu hình server.
- Service unit hoặc cấu hình container/orchestrator.
- TLS certificate và private key.
- Script vận hành và lịch chạy backup.
- Cấu hình Telegraf.
- Secret trong secret manager.
- Reverse proxy, firewall và DNS configuration.
- File cấu hình ứng dụng kết nối InfluxDB.

Lập một danh mục riêng cho các thành phần này. Không lưu raw token, password hoặc private key vào cùng thư mục backup nếu không có mã hóa và kiểm soát truy cập tương ứng.

### 2.4. Chọn token theo mục đích

| Hoạt động | Credential |
| --- | --- |
| Backup toàn instance | Operator/root authorization token |
| Backup theo bucket/organization | Token đủ quyền theo yêu cầu backup; thực tế nên dùng operator token theo tài liệu CLI |
| Restore dữ liệu/metadata | Token có quyền phù hợp với phạm vi restore |
| Full restore | Operator token; có thể cần thêm `--operator-token` khi backup dùng hashed tokens |
| Kiểm tra sau restore | Token ứng dụng hoặc token kiểm thử với scope tối thiểu |

Không ghi token trực tiếp vào file script, source control hoặc command log có quyền đọc rộng. Dùng environment variable được cấp qua secret manager hoặc cơ chế credential an toàn của hệ điều hành.

---

## 3. Lập chính sách backup: RPO, RTO và retention

Trước khi chọn lịch, xác định hai mục tiêu:

- **RPO (Recovery Point Objective):** chấp nhận mất tối đa bao nhiêu thời gian dữ liệu khi sự cố xảy ra.
- **RTO (Recovery Time Objective):** cần bao lâu để hệ thống hoạt động trở lại.

Ví dụ:
- RPO 24 giờ: backup hàng ngày có thể đáp ứng nếu backup hoàn tất và kiểm chứng đúng lịch.
- RPO 1 giờ: backup hàng ngày không đủ; phải thiết kế lịch dày hơn hoặc cơ chế bảo vệ dữ liệu bổ sung.
- RTO 2 giờ: phải đo thời gian copy file set, setup server, restore và kiểm tra ứng dụng trong một bài diễn tập.

RPO không bằng khoảng thời gian được cấu hình trong retention policy của bucket. Retention quyết định dữ liệu online còn tồn tại bao lâu; backup retention quyết định có thể quay lại một thời điểm nào trong lịch sử backup.

### 3.1. Ma trận lịch backup tham khảo

| Loại dữ liệu | Ví dụ lịch | Mục tiêu |
| --- | --- | --- |
| Metrics vận hành thông thường | Mỗi ngày | RPO theo ngày |
| Dữ liệu quan trọng, ingest liên tục | Nhiều lần trong ngày | Giảm khoảng mất dữ liệu |
| Metadata/configuration thay đổi thường xuyên | Sau thay đổi được phê duyệt và theo lịch | Khôi phục cấu hình quản trị |
| Trước nâng cấp server/CLI | Ngay trước maintenance window | Điểm quay lui có kiểm chứng |
| Trước xóa bucket hoặc thay đổi schema lớn | Trước thao tác | Bảo vệ khỏi lỗi thao tác |

Đây là ví dụ, không phải lịch mặc định cho mọi hệ thống. Dùng ingest rate, dung lượng, RPO/RTO và thời gian backup thực tế để chốt lịch.

### 3.2. Full backup hay backup theo bucket?

Tài liệu CLI v2 cung cấp backup toàn dữ liệu hoặc giới hạn theo bucket/organization. Không áp dụng ngữ nghĩa incremental backup của InfluxDB Enterprise 1.x vào CLI OSS 2.x.

Không xây dựng chuỗi phụ thuộc kiểu “full backup đầu tuần + incremental backup mỗi giờ” nếu công cụ đang dùng không tạo incremental set tương ứng. Hãy thiết kế lịch theo đúng khả năng CLI v2, lưu từng backup set độc lập và kiểm thử restore.

### 3.3. Quy tắc lưu nhiều bản

Một chính sách có thể gồm:
- Bản gần nhất để phục hồi nhanh.
- Bản hàng ngày giữ trong vài tuần.
- Bản hàng tuần giữ lâu hơn.
- Bản trước mỗi lần nâng cấp lớn.
- Bản off-site ở failure domain khác.

Số ngày giữ phải theo chính sách tổ chức, quy định và chi phí lưu trữ. Không để script tự xóa backup cũ nếu chưa xác minh bản mới nhất đã hoàn tất, có thể đọc được và đã được sao chép an toàn sang nơi lưu thứ hai.

---

## 4. Tạo backup bằng influx backup

### 4.1. Cú pháp cơ bản

~~~bash
influx backup [flags] <backup-path>
~~~

Các flag thường dùng:

| Flag | Mục đích |
| --- | --- |
| `--host` | Địa chỉ InfluxDB server |
| `-t`, `--token` | API authorization token |
| `-o`, `--org` | Organization name |
| `--org-id` | Organization ID |
| `-b`, `--bucket` | Bucket name |
| `--bucket-id` | Bucket ID |
| `--compression` | Nén file backup local; mặc định gzip |
| `--gzip-compression-level` | Mức gzip phía server khi tải backup; CLI 2.8+ và server 2.9+ |
| `--active-config` | Chọn CLI configuration |
| `--skip-verify` | Bỏ xác minh TLS certificate; tránh dùng trong production |

`--bucket` và `--bucket-id` loại trừ lẫn nhau; `--org` và `--org-id` cũng vậy.

### 4.2. Backup toàn instance

Ví dụ Linux:

~~~bash
export INFLUX_HOST="https://influxdb.example.internal:8086"
export INFLUX_OPERATOR_TOKEN="LOAD_FROM_SECRET_MANAGER"

influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

Không truyền `--bucket` hoặc `--org` khi mục tiêu là backup toàn bộ phạm vi mà lệnh hỗ trợ. Nếu muốn backup riêng organization hoặc bucket, chỉ định rõ scope.

Backup path là thư mục đích cho file set. Dùng thư mục riêng theo timestamp hoặc backup ID; không tái sử dụng một thư mục đang chứa backup set khác.

### 4.3. Backup một bucket

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --org "platform" \
  --bucket "metrics-prod" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

Trước khi chạy, xác nhận:
- Organization đúng.
- Bucket name/ID đúng.
- Token có quyền cần thiết.
- Backup destination còn đủ dung lượng.
- Không ghi đè hoặc trộn với một backup set khác.

Lưu lại scope trong backup manifest nội bộ hoặc change record. Tên thư mục nên cho biết môi trường, organization/bucket và thời điểm.

### 4.4. Backup theo bucket ID

Khi có nhiều bucket trùng tên ở các organization khác nhau, dùng bucket ID để giảm nhầm lẫn:

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --bucket-id "0123456789abcdef" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-bucket-id
~~~

Lưu ý ID nguồn có thể không còn giống ID sau khi restore sang môi trường khác. Khi kiểm tra kết quả, đối chiếu cả tên, organization và ID được trả về.

### 4.5. Compression

`--compression` điều khiển nén các file backup được ghi xuống local disk. Mặc định là gzip; có thể đặt `none` nếu cần tắt nén local.

Từ InfluxDB server 2.9 và CLI 2.8, `--gzip-compression-level` điều khiển mức nén gzip phía server khi tải snapshot:
- `default`: cân bằng mặc định.
- `full`: ưu tiên mức nén cao.
- `speedy`: ưu tiên tốc độ.
- `none`: không gzip phía server.

Ví dụ:

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --gzip-compression-level speedy \
  /srv/influx-backups/2026-12-07-speedy
~~~

Đây là hai lớp nén khác nhau:
- Server-side gzip ảnh hưởng dữ liệu truyền qua HTTP.
- Local compression ảnh hưởng file được lưu trên đĩa backup.

Nén không phải mã hóa. Nếu backup chứa dữ liệu nhạy cảm, bảo vệ bằng encryption at rest, quyền filesystem, TLS và chính sách quản lý khóa.

---

## 5. Tự động hóa backup trên Windows và Linux

### 5.1. PowerShell script

Ví dụ tạo một thư mục backup theo timestamp, gọi CLI, kiểm tra exit code và tạo checksum:

~~~powershell
$ErrorActionPreference = "Stop"

$backupRoot = "E:\InfluxBackups"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$destination = Join-Path $backupRoot $stamp

if (-not (Test-Path -LiteralPath $backupRoot)) {
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
}

New-Item -ItemType Directory -Path $destination -Force | Out-Null

if ([string]::IsNullOrWhiteSpace($env:INFLUX_HOST)) {
    throw "INFLUX_HOST is not configured"
}

if ([string]::IsNullOrWhiteSpace($env:INFLUX_OPERATOR_TOKEN)) {
    throw "INFLUX_OPERATOR_TOKEN is not configured"
}

& influx backup --host $env:INFLUX_HOST --token $env:INFLUX_OPERATOR_TOKEN $destination

if ($LASTEXITCODE -ne 0) {
    throw "influx backup failed with exit code $LASTEXITCODE"
}

$files = @(Get-ChildItem -LiteralPath $destination -File -Recurse)

if ($files.Count -eq 0) {
    throw "Backup directory is empty"
}

 $files | ForEach-Object {
    Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
} |
    Export-Csv -NoTypeInformation -Path (Join-Path $backupRoot "$stamp-SHA256SUMS.csv")
~~~

Đưa script vào Windows Task Scheduler:
1. Chạy bằng service account chuyên dùng cho backup.
2. Cấp quyền write vào backup volume.
3. Cấp quyền đọc secret/token qua secret manager hoặc credential store.
4. Đặt lịch theo RPO.
5. Cấu hình log stdout/stderr và exit code.
6. Cảnh báo nếu job không chạy hoặc backup directory rỗng.
7. Không lưu token trực tiếp trong script hoặc Task Scheduler argument.

Checksum chỉ giúp phát hiện file thay đổi/hỏng sau khi tạo. Nó không chứng minh InfluxDB có thể restore thành công; vẫn phải chạy restore drill.

### 5.2. Linux shell script

Ví dụ:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$INFLUX_HOST" ] || [ -z "$INFLUX_OPERATOR_TOKEN" ]; then
  echo "INFLUX_HOST and INFLUX_OPERATOR_TOKEN are required" >&2
  exit 1
fi

BACKUP_ROOT="/srv/influx-backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DESTINATION="$BACKUP_ROOT/$STAMP"

mkdir -p "$DESTINATION"

influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  "$DESTINATION"

find "$DESTINATION" -type f -print0 |
  sort -z |
  xargs -0 sha256sum > "$DESTINATION.sha256"
~~~

Với cron hoặc systemd timer:
- Ghi log và exit status.
- Dùng UTC trong tên backup.
- Không chạy nhiều job đồng thời trên cùng destination.
- Kiểm tra dung lượng trước khi chạy.
- Đưa bản hoàn tất sang off-site sau khi backup local thành công.
- Có cảnh báo nếu backup quá hạn so với RPO.

### 5.3. Kiểm tra kết quả backup

Sau mỗi lần chạy:
- Kiểm tra exit code của CLI.
- Kiểm tra thư mục backup có file.
- Kiểm tra kích thước file không bất thường so với các lần trước.
- Tạo checksum.
- Ghi thời điểm bắt đầu/kết thúc, server version, CLI version và scope.
- Copy sang nơi lưu trữ thứ hai.
- Kiểm tra checksum sau khi copy.

Không sửa tên, nội dung hoặc cấu trúc các file trong backup set. Giữ nguyên file set như CLI tạo ra để lệnh restore có thể nhận diện.

---

## 6. Bảo vệ backup

Backup thường chứa dữ liệu và metadata nhạy cảm. Full backup có thể chứa thông tin token/user metadata và cấu hình quản trị; bucket backup có thể chứa dữ liệu nghiệp vụ.

### 6.1. Access control

- Chỉ service account backup và nhóm vận hành được ghi/đọc thư mục.
- Tách quyền đọc backup khỏi quyền quản trị InfluxDB.
- Không public HTTP/FTP share.
- Audit thao tác copy, download, delete và restore.
- Dùng MFA cho tài khoản quản trị kho backup nếu dịch vụ hỗ trợ.

### 6.2. Encryption

- Dùng encrypted disk/volume hoặc object storage encryption.
- Dùng TLS khi backup được truyền qua mạng.
- Nếu cần mã hóa file trước khi lưu off-site, dùng công cụ mã hóa bên ngoài theo quy trình key management của tổ chức.
- Lưu encryption key ở hệ thống riêng; không đặt key cạnh file backup.
- Kiểm thử giải mã trong restore drill.

`--compression` và gzip không mã hóa file. Không xem file nén là file đã được bảo vệ.

### 6.3. Off-site và immutable copy

Giữ ít nhất một bản backup ở failure domain khác:
- Khác máy chủ hoặc volume.
- Khác tài khoản/cloud project nếu mô hình rủi ro yêu cầu.
- Có quyền xóa riêng biệt.
- Có object lock/immutable retention nếu chính sách yêu cầu.

Nếu kẻ tấn công có quyền xóa dữ liệu production và backup trên cùng credential, backup có thể bị xóa cùng lúc với dữ liệu nguồn.

### 6.4. Retention và cleanup

Cleanup chỉ chạy sau khi:
1. Backup job mới thành công.
2. File set mới có checksum.
3. Bản off-site đã được xác nhận.
4. Retention policy được áp dụng đúng.
5. Có ít nhất một bản restore point đáp ứng RPO.

Không dùng thao tác xóa theo wildcard trên thư mục backup đang có job chạy. Không xóa bản duy nhất đã qua restore test gần nhất.

---

## 7. Phục hồi dữ liệu bằng influx restore

### 7.1. Phục hồi tất cả time-series data

Lệnh cơ bản:

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

Lệnh restore không có `--full` phục hồi time-series data theo backup set. Dùng khi mục tiêu là đưa dữ liệu trở lại mà không thay toàn bộ key-value metadata của server.

Trước khi chạy:
- Xác nhận đúng host đích.
- Xác nhận backup path.
- Xác nhận organization/bucket cần phục hồi.
- Xác nhận bucket đích không gây xung đột.
- Dùng môi trường cô lập nếu chưa chắc chắn về tác động.

### 7.2. Phục hồi một bucket

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

Có thể dùng `--bucket-id` thay cho `--bucket` nếu cần chọn theo ID.

**Không thể restore trực tiếp vào bucket đã tồn tại cùng tên/ID.** Nếu bucket đích đã tồn tại, có hai hướng:
- Dùng `--new-bucket` để tạo bucket mới với tên khác.
- Xóa bucket hiện tại theo change plan đã được phê duyệt, sau đó restore lại với tên gốc.

Ví dụ restore vào bucket mới:

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  --new-bucket "metrics-prod-recovered" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

`--new-org` có thể dùng khi cần đặt organization đích khác theo khả năng CLI. Kiểm tra flags của đúng phiên bản CLI trước khi chạy.

Restore vào bucket mới hữu ích để xác minh dữ liệu hoặc so sánh trước/sau mà không tác động bucket production hiện tại.

### 7.3. Full restore thay thế toàn bộ instance

`--full` yêu cầu restore toàn bộ dữ liệu và key-value metadata của server. Metadata có thể bao gồm users, tokens, dashboards và các tài nguyên quản trị khác.

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --full \
  /srv/influx-backups/2026-12-07-full
~~~

Xem `--full` là thao tác thay thế trạng thái instance. Không chạy trên server đang phục vụ traffic nếu chưa có maintenance window, backup hiện trạng và kế hoạch rollback.

Trước full restore:
1. Thông báo downtime.
2. Dừng các ứng dụng ghi dữ liệu hoặc chuyển chúng sang maintenance mode.
3. Xác nhận bản backup đã được kiểm chứng.
4. Xác nhận operator token và yêu cầu token hashing.
5. Kiểm tra dung lượng đĩa của target.
6. Ghi lại cấu hình hiện tại.
7. Xác nhận host đích đúng.
8. Chạy restore.
9. Kiểm tra server và ứng dụng trước khi mở traffic.

Không nhầm full restore với merge. Nó thay thế data và key-value metadata; các token hoặc user được tạo sau thời điểm backup có thể không còn trong trạng thái sau restore.

---

## 8. Restore sang máy chủ InfluxDB mới

Một tình huống DR phổ biến là máy chủ nguồn bị hỏng và cần dựng instance thay thế.

### 8.1. Dùng operator token của nguồn khi setup target

Để full restore sang server mới, tài liệu InfluxData yêu cầu dùng operator token của instance nguồn làm operator token khi setup instance đích.

Ví dụ setup:

~~~bash
influx setup \
  --host "http://restore-node:8086" \
  --username "admin" \
  --password "LOAD_FROM_SECRET_MANAGER" \
  --org "platform" \
  --bucket "default" \
  --token "$SOURCE_OPERATOR_TOKEN"
~~~

Sau đó restore:

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$SOURCE_OPERATOR_TOKEN" \
  --full \
  /srv/influx-backups/2026-12-07-full
~~~

Lý do phải dùng token nguồn:
- Restore API đầu tiên thay thế key-value store của server mới, trong đó có operator token tự sinh khi setup.
- Restore API tiếp theo cần xác thực để tải time-series data.
- Nếu token được dùng để setup target khác với operator token trong backup, token tự sinh có thể đã bị ghi đè và request tiếp theo không xác thực được.

Vì vậy, không dùng một token ngẫu nhiên mới cho target rồi kỳ vọng full restore tự hòa giải credential. Chuẩn bị token nguồn và bảo vệ nó như một secret quan trọng.

Nếu backup được tạo từ server 2.9+ với token hashing mặc định, bổ sung `--operator-token "$SOURCE_OPERATOR_TOKEN"` vào lệnh full restore như ví dụ ở mục 9.2; đồng thời dùng Influx CLI 2.8.0 trở lên.

### 8.2. Kiểm tra trước khi mở traffic

- Target đang chạy đúng phiên bản tương thích.
- Server khởi động và endpoint health phản hồi.
- Organization và bucket được khôi phục.
- Token quản trị xác thực được.
- Token ứng dụng có quyền đúng.
- Query đọc được dữ liệu trong time range kỳ vọng.
- Dashboard/task và cấu hình quản trị quan trọng tồn tại.
- Telegraf/agent có thể ghi lại dữ liệu mới.
- Retention policy và bucket settings đúng.
- Ứng dụng không còn trỏ nhầm về host nguồn.

Không mở traffic chỉ vì lệnh restore trả exit code 0. Cần xác minh cả đường đọc, đường ghi và quyền truy cập.

---

## 9. Token hashing từ InfluxDB 2.9

Đây là thay đổi cần chú ý nhất khi backup/restore các server InfluxDB 2.x mới.

### 9.1. Token hashing là gì?

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Token được lưu dưới dạng hash trên đĩa để bản sao file database không làm lộ token có thể sử dụng.

Khi server khởi động lần đầu với hashing:
1. Các token plaintext hiện có được chuyển thành hashed form.
2. Token gốc không thể được truy xuất lại từ server.
3. Token mới cũng được lưu dưới dạng hash.
4. Client đang giữ token plaintext vẫn tiếp tục xác thực bình thường.

| Server version | Mặc định token hashing |
| --- | --- |
| 2.9.0 trở lên | Bật |
| 2.8.x | Có hỗ trợ, mặc định tắt |
| 2.7 trở xuống | Không hỗ trợ |

### 9.2. Backup từ server 2.9+ không chứa plaintext operator token

Backup tạo từ server 2.9+ với token hashing mặc định không chứa plaintext operator token.

Để chạy full restore, cần:
- Influx CLI 2.8.0 trở lên.
- Operator token plaintext đã được lưu an toàn.
- Flag `--operator-token` khi restore.

Ví dụ:

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$SOURCE_OPERATOR_TOKEN" \
  --full \
  --operator-token "$SOURCE_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

`--operator-token` cung cấp token operator cần thiết để CLI xác thực các request sau khi metadata đã được restore. Flag này chỉ áp dụng cho full restore.

### 9.3. Chuẩn bị trước khi nâng cấp lên 2.9

Trước lần khởi động đầu tiên của server 2.9:
1. Capture plaintext operator token.
2. Capture các token ứng dụng vẫn cần dùng.
3. Đưa secret vào secret manager.
4. Cập nhật inventory token và owner.
5. Xác nhận restore drill có thể dùng token đã lưu.

Sau khi hashing đã chạy, server không thể khôi phục chuỗi token plaintext cũ. Nếu mất token, phải tạo token mới theo quy trình recovery; không tìm cách đọc plaintext từ hash.

### 9.4. Không nhầm token hashing với mã hóa backup

Token hashing bảo vệ token được lưu trong metadata database. Nó không mã hóa toàn bộ backup file set và không bảo vệ time-series data khỏi người có quyền đọc backup.

Vẫn phải mã hóa backup ở tầng lưu trữ, giới hạn quyền đọc và bảo vệ operator token riêng.

---

## 10. Xử lý lỗi trong quá trình restore

### 10.1. InfluxDB giữ dữ liệu hiện tại trong thư mục tạm

Trong khi restore chạy, InfluxDB tạm thời di chuyển dữ liệu và metadata hiện có. Khi restore thành công, dữ liệu tạm được xóa. Nếu restore thất bại, server giữ dữ liệu cũ trong thư mục `tmp` bên trong target engine path.

Tài liệu nêu engine path mặc định là:

~~~text
~/.influxdbv2/engine
~~~

Đường dẫn thực tế phụ thuộc cấu hình và cách cài đặt. Xác nhận target engine path của instance trước khi thao tác.

### 10.2. Khôi phục sau restore thất bại

Tài liệu chính thức mô tả các bước khôi phục:
1. Copy các file tạm trở lại thư mục engine.
2. Loại bỏ phần mở rộng `.tmp` khỏi các file được copy.
3. Restart dịch vụ `influxd`.

Đây là thao tác trực tiếp trên file engine. Trước khi thực hiện:
- Bảo toàn nguyên trạng thư mục tạm sang nơi an toàn.
- Không xóa file gốc trước khi có bản sao.
- Không tự đổi tên hàng loạt file nếu chưa xác định đúng danh sách file.
- Nếu cấu trúc không khớp tài liệu hoặc restore hỏng nhiều thành phần, dừng và nhờ người có kinh nghiệm/InfluxData Support kiểm tra.

Không xóa thư mục `tmp` chỉ để giải phóng dung lượng khi chưa xác định restore đã hoàn tất hay chưa.

### 10.3. Lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Unauthorized | Token không đủ quyền hoặc target operator token không khớp | Kiểm tra token, scope và full-restore token requirement |
| Không restore được vào bucket | Bucket đích đã tồn tại | Dùng `--new-bucket` hoặc xử lý bucket conflict theo change plan |
| Full restore thất bại ở request sau | Target setup dùng token khác token nguồn | Setup target bằng source operator token |
| Backup 2.9+ không có operator token plaintext | Token hashing bật mặc định | Dùng CLI 2.8+ và `--operator-token` |
| CLI không tương thích server | CLI/server version không nằm trong compatibility được hỗ trợ | Kiểm tra phiên bản và dùng CLI tương thích |
| Restore file set lỗi/thiếu file | Backup copy không đầy đủ hoặc file hỏng | Copy lại từ bản off-site đã xác minh checksum |
| Disk full | Target không đủ dung lượng | Mở rộng volume hoặc chọn target đủ capacity trước restore |
| Query không thấy dữ liệu | Restore sai organization/bucket/time range hoặc chỉ phục hồi metadata | Kiểm tra scope backup, restore flags và bucket mapping |
| Cloud không nhận lệnh restore | CLI backup/restore chỉ dành cho OSS | Dùng quy trình Cloud durability/Support |
| Restore bị gián đoạn | Server/process hoặc filesystem gặp lỗi | Kiểm tra tmp trong engine path và thực hiện recovery theo tài liệu |

---

## 11. Kiểm chứng bản backup bằng restore drill

Một backup chỉ được xem là có giá trị phục hồi khi đã chứng minh có thể restore và ứng dụng sử dụng được dữ liệu.

### 11.1. Kiểm thử ở môi trường cô lập

Không dùng production làm nơi thử lần đầu. Dựng một InfluxDB OSS 2.x instance riêng:
- Version tương thích với backup.
- Storage đủ dung lượng.
- Network tách biệt hoặc hạn chế.
- Token và hostname riêng.
- Không để Telegraf production tự động ghi vào target test.
- Không để dashboard production trỏ nhầm sang target.

### 11.2. Kiểm tra sau restore

| Kiểm tra | Cách xác minh |
| --- | --- |
| Server health | Gọi /health hoặc dùng `influx ping` |
| Organization | Liệt kê org và đối chiếu tên/ID |
| Bucket | Liệt kê bucket, retention và schema |
| Token | Xác thực bằng token quản trị và token ứng dụng |
| Data completeness | Query min/max time, count và các measurement quan trọng |
| Dashboard | Mở dashboard và xác nhận query hoạt động |
| Task | Kiểm tra task tồn tại và trạng thái |
| Write path | Gửi một point test vào bucket thử nghiệm |
| Read path | Query lại point vừa ghi |
| Application | Kết nối từ ứng dụng thử nghiệm và kiểm tra lỗi auth |
| Recovery duration | Ghi tổng thời gian setup, copy, restore và validation |

Ví dụ kiểm tra bucket:

~~~bash
influx bucket list \
  --host "http://restore-node:8086" \
  --token "$RESTORE_OPERATOR_TOKEN"
~~~

Ví dụ query dữ liệu bằng Flux:

~~~bash
influx query \
  --host "http://restore-node:8086" \
  --org "platform" \
  --token "$RESTORE_OPERATOR_TOKEN" \
  'from(bucket: "metrics-prod")
    |> range(start: -24h)
    |> limit(n: 10)'
~~~

Đối chiếu kết quả với thời điểm backup và nguồn dữ liệu. Với bucket backup, xác nhận bucket mới hoặc bucket đã restore có đúng retention và owner.

### 11.3. Đo RPO/RTO thực tế

Trong restore drill, ghi:
- Timestamp của backup.
- Timestamp của point mới nhất trong backup.
- Thời điểm bắt đầu sự cố giả lập.
- Thời điểm server phục hồi.
- Thời điểm query hoạt động.
- Thời điểm ứng dụng ghi/đọc thành công.

RPO thực tế là khoảng dữ liệu có thể bị mất tính từ điểm phục hồi đến thời điểm sự cố. RTO thực tế là thời gian đến khi dịch vụ đạt tiêu chí hoạt động trở lại, không chỉ là thời gian lệnh restore chạy.

Nếu RTO vượt mục tiêu, tối ưu storage copy, compute, restore procedure hoặc giảm số bước thủ công; không hy sinh tính toàn vẹn dữ liệu để chạy nhanh hơn.

---

## 12. Bài thực hành: backup và restore một bucket metrics

Giả sử:
- InfluxDB OSS 2.x tại `https://influxdb.example.internal:8086`.
- Organization `platform`.
- Bucket `metrics-prod`.
- Có operator token trong secret manager.
- Backup volume được mã hóa và có bản off-site.

### Bước 1 — Ghi nhận phiên bản và scope

~~~bash
influx version
influx bucket list \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN"
~~~

Ghi server version, CLI version, bucket ID, organization và retention.

### Bước 2 — Backup bucket

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --org "platform" \
  --bucket "metrics-prod" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/metrics-prod-2026-12-07
~~~

Kiểm tra exit code, file set và checksum. Copy sang off-site.

### Bước 3 — Chuẩn bị target test

Dựng InfluxDB OSS 2.x riêng, dùng version tương thích. Tạo target và token phù hợp; không kết nối agent production vào target.

### Bước 4 — Restore vào bucket mới

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$RESTORE_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  --new-bucket "metrics-prod-recovered" \
  /srv/influx-backups/metrics-prod-2026-12-07
~~~

Bucket mới giúp kiểm tra dữ liệu mà không ghi đè bucket production hiện tại.

### Bước 5 — Xác minh dữ liệu

- Liệt kê bucket.
- Query time range đại diện.
- So sánh số measurement và thời gian mới nhất.
- Kiểm tra retention.
- Kiểm tra token ứng dụng.
- Thực hiện write/read test.

### Bước 6 — Ghi kết quả restore drill

Lưu:
- Backup ID/path.
- Source/target version.
- Scope.
- Checksum.
- Restore start/end.
- Validation result.
- RPO/RTO thực tế.
- Lỗi gặp phải và người chịu trách nhiệm.

Chỉ đánh dấu bản backup đạt yêu cầu khi các bước validation đều hoàn tất.

---

## 13. Checklist production

### Trước backup

- [ ] Xác nhận đây là InfluxDB OSS 2.x.
- [ ] Kiểm tra compatibility giữa CLI và server.
- [ ] Xác định backup toàn instance hay theo organization/bucket.
- [ ] Có operator token phù hợp.
- [ ] Đã lưu token an toàn, đặc biệt trước nâng cấp lên 2.9.
- [ ] Backup destination có đủ dung lượng và quyền truy cập.
- [ ] Backup path mới, không ghi đè file set cũ.
- [ ] Có lịch theo RPO/RTO.
- [ ] Có bản off-site và chính sách immutable nếu cần.

### Trong và sau backup

- [ ] CLI exit code thành công.
- [ ] Backup directory không rỗng.
- [ ] File set được giữ nguyên.
- [ ] Checksum được tạo.
- [ ] Bản off-site được copy và xác minh.
- [ ] Token/secret không xuất hiện trong log.
- [ ] Có log thời điểm, version, scope và backup ID.
- [ ] Cleanup không xóa bản duy nhất có thể restore.

### Trước restore

- [ ] Xác nhận đúng host đích và backup path.
- [ ] Xác nhận target version tương thích.
- [ ] Có đủ disk space.
- [ ] Có operator token đúng.
- [ ] Nếu backup từ 2.9+, CLI 2.8+ và `--operator-token` đã sẵn sàng cho full restore.
- [ ] Nếu restore bucket, kiểm tra bucket conflict.
- [ ] Nếu full restore, đã phê duyệt thay thế toàn bộ data/metadata.
- [ ] Nếu restore sang server mới, target setup dùng source operator token.
- [ ] Có maintenance window và rollback plan.

### Sau restore

- [ ] Server health tốt.
- [ ] Org và bucket đúng.
- [ ] Token và user được xác minh.
- [ ] Query trả dữ liệu đúng time range.
- [ ] Dashboard/task quan trọng hoạt động.
- [ ] Write/read smoke test thành công.
- [ ] Ứng dụng trỏ đúng host.
- [ ] RPO/RTO thực tế được ghi nhận.
- [ ] Restore drill có kết quả và người phê duyệt.

**Ghi nhớ:** Backup thành công chỉ chứng minh CLI đã tạo file set. Restore drill mới chứng minh dữ liệu, metadata, token và ứng dụng có thể hoạt động trở lại. Với InfluxDB OSS 2.x, phân biệt rõ restore bucket và full restore; chuẩn bị operator token trước token hashing 2.9; giữ backup ngoài failure domain của production; và đo RPO/RTO bằng diễn tập thực tế.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — phạm vi backup, operator token, token hashing và giới hạn Cloud.
2. [InfluxDB OSS v2 — influx backup CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/backup/) — cú pháp, bucket/org flags, compression và server gzip level.
3. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — restore dữ liệu, bucket conflict, full restore, new server và failed restore recovery.
4. [InfluxDB OSS v2 — influx restore CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/) — flags `--full`, `--new-bucket`, `--new-org` và `--operator-token`.
5. [InfluxDB OSS v2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — operator token, token hashing từ 2.9 và yêu cầu token khi restore.
6. [InfluxDB OSS v2 — CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/) — CLI được phát hành độc lập và danh sách lệnh backup/restore.
