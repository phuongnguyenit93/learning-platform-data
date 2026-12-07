# Sao lưu và phục hồi InfluxDB 1.x bằng công cụ tương ứng

> **Chương: Sao lưu và phục hồi.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này hướng dẫn quy trình backup/restore cho InfluxDB OSS 1.x bằng các công cụ gốc: influxd backup, influxd restore, influx_inspect export và influx -import. Trọng tâm là chọn đúng định dạng, sao lưu metadata cùng shard data, phục hồi an toàn, xử lý database đã tồn tại và kiểm chứng dữ liệu sau restore.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích backup của InfluxDB 1.x gồm metadata và dữ liệu shard.
2. Phân biệt portable format và legacy format.
3. Chọn portable backup cho InfluxDB OSS 1.5 trở lên và nhận diện trường hợp cần legacy.
4. Sao lưu toàn bộ instance, một database, retention policy hoặc shard.
5. Hiểu cách backup theo time range chọn shard thay vì trích xuất từng point.
6. Khôi phục toàn bộ backup hoặc một database/retention policy vào instance đích.
7. Tránh restore online vào database đang tồn tại và dùng database tạm để phục hồi chọn lọc.
8. Phân biệt portable online restore với legacy offline restore có tính phá hủy.
9. Dùng influx_inspect export và influx -import khi cần dữ liệu line protocol.
10. Kiểm tra tương thích phiên bản, backup RPC và bảo mật thư mục backup.
11. Xây dựng lịch backup theo RPO/RTO và kiểm thử restore định kỳ.
12. Xác minh dữ liệu, retention policy, shard và khả năng truy vấn sau khi phục hồi.

## 2. Phạm vi và kiến trúc backup của InfluxDB 1.x

Bài này tập trung vào **InfluxDB OSS 1.x**, thường gặp ở các bản 1.7, 1.8 và tài liệu 1.13. Công cụ gốc được cung cấp cùng InfluxDB:

| Công cụ | Vai trò |
|---|---|
| influxd backup | Tạo bản sao metadata và dữ liệu time-series |
| influxd restore | Phục hồi backup vào instance InfluxDB |
| influx_inspect export | Xuất dữ liệu thành line protocol, có thể giới hạn thời gian |
| influx -import | Nạp line protocol cùng metadata DDL/DML vào database |

Đối với hầu hết hệ thống OSS, dùng backup/restore utility. Export/import phù hợp khi cần xử lý dữ liệu rất lớn, trao đổi line protocol hoặc debug. Export/import không thay thế đầy đủ một backup instance vì nó không tạo cùng gói metadata và shard như backup utility.

### 2.1. Metadata và shard data

InfluxDB 1.x lưu metadata và dữ liệu time-series riêng biệt:

- **Metadata** mô tả database, retention policy, shard metadata, users và các cấu trúc quản lý liên quan.
- **Shard data** chứa dữ liệu time-series được phân vùng theo database, retention policy và khoảng thời gian.
- Mỗi shard có ID và time range riêng.
- Một database có thể có nhiều retention policy; mỗi retention policy có thể có nhiều shard.

Portable backup thường tạo các file tương tự:

```text
backup-directory/
  20060102T150405Z.meta
  20060102T150405Z.s00.tar.gz
  20060102T150405Z.s01.tar.gz
  20060102T150405Z.manifest
```

Trong đó:

- File .meta chứa metadata của InfluxDB.
- Các file shard .tar.gz chứa dữ liệu time-series của shard tương ứng.
- File .manifest mô tả nội dung và cấu trúc backup.

Tên file ở trên chỉ minh họa định dạng timestamp UTC. Tên thật được sinh theo thời điểm backup và shard.

Backup utility bỏ qua WAL files và dữ liệu đang nằm trong in-memory cache. Vì vậy, cần dùng đúng utility và thực hiện restore test để xác nhận mức dữ liệu gần nhất được bảo vệ phù hợp với RPO của hệ thống. Không suy luận rằng chỉ sao chép các file TSM đang nhìn thấy trên đĩa sẽ tạo ra một backup nhất quán.

### 2.2. Những gì backup không thay thế

Backup metadata và shard data không đồng nghĩa đã sao lưu toàn bộ hạ tầng ứng dụng. Lập danh sách riêng cho:

- File cấu hình influxdb.conf.
- TLS certificate và private key.
- Service definition, systemd unit hoặc Windows service configuration.
- Script vận hành, cron/task scheduler và secret của job.
- Cấu hình Telegraf, Kapacitor, Chronograf và dashboard.
- Cấu hình firewall, reverse proxy, DNS và storage mount.
- Tài liệu version, plugin và quy trình triển khai.

Nếu disaster recovery cần tái tạo cả máy chủ, phải backup những thành phần này theo chính sách hệ điều hành/hạ tầng. Không giả định influxd backup sẽ đóng gói chúng.

## 3. Chọn portable hay legacy format

InfluxDB 1.x hỗ trợ hai định dạng backup.

| Đặc điểm | Portable format | Legacy format |
|---|---|---|
| Cách chọn | Thêm cờ -portable | Không có cờ -portable |
| Mặc định của CLI | Không | Có |
| Tương thích | InfluxDB OSS 1.5–1.13 và InfluxDB Enterprise | Chỉ InfluxDB OSS 1.x |
| Backup nhiều database | Có | Hạn chế |
| Backup retention policy | Có | Hạn chế |
| Backup theo time range | Có | Hạn chế |
| Backup remote host | Có | Hạn chế |
| Manifest | Có | Không theo cấu trúc portable |

**Khuyến nghị:** dùng portable format cho InfluxDB 1.5 trở lên, trừ khi có yêu cầu khôi phục về InfluxDB OSS 1.4 hoặc cũ hơn. Portable format cũng thuận tiện hơn khi cần chuyển backup giữa OSS và Enterprise tương thích.

Điểm dễ nhầm: CLI mặc định tạo legacy backup. Nếu muốn portable, phải ghi rõ -portable trong lệnh backup; khi restore portable cũng phải ghi rõ -portable. Đừng dựa vào tên thư mục để tự đoán định dạng nếu chưa kiểm tra cấu trúc file.

### 3.1. Nhận diện định dạng qua cấu trúc thư mục

Portable format thường có:

```text
backup-directory/
  <timestamp>.meta
  <timestamp>.s00.tar.gz
  <timestamp>.s01.tar.gz
  <timestamp>.manifest
```

Legacy format thường có:

```text
backup-directory/
  meta.00
  <database>.<retention-policy>.00000.00
  <database>.<retention-policy>.00001.00
```

Manifest là một phần quan trọng của portable backup. Hãy giữ nguyên toàn bộ thư mục backup; không tách file shard khỏi manifest, không đổi tên tùy tiện và không chỉ copy riêng một file .tar.gz.

## 4. Điều kiện trước khi backup

Trước khi chạy lệnh:

1. Xác nhận phiên bản server và binary backup/restore.
2. Xác định database, retention policy và khoảng dữ liệu cần bảo vệ.
3. Kiểm tra dung lượng đích đủ chứa metadata và shard data.
4. Chọn thư mục backup riêng cho mỗi lần chạy.
5. Kiểm tra quyền ghi của user chạy influxd backup.
6. Xác định backup chạy local hay qua backup RPC từ xa.
7. Đảm bảo backup destination không nằm trên cùng một ổ đĩa duy nhất với data directory nếu mục tiêu là disaster recovery.
8. Ghi nhận thời điểm bắt đầu, kết thúc, exit code và dung lượng backup.

### 4.1. Kiểm tra phiên bản

Trên máy nguồn và máy đích, ghi lại phiên bản:

```bash
influxd version
```

Backup/restore utility yêu cầu source và target cùng phiên bản hoặc chỉ khác minor version trong phạm vi được hỗ trợ. Ví dụ tài liệu cho phép backup từ 1.7 và restore vào 1.8; có ngoại lệ tương thích khi restore dữ liệu 1.8 vào 1.11. Không tự suy ra rằng mọi cặp phiên bản 1.x đều tương thích.

Cách an toàn nhất là restore thử trên đúng phiên bản nguồn trước. Nếu cần nâng cấp, thực hiện restore ở phiên bản tương thích trước rồi làm quy trình upgrade riêng theo tài liệu release notes.

Tên một số cờ CLI cũng khác nhau giữa tài liệu và minor release: ví dụ cũ có thể dùng -database và -retention, trong khi hướng dẫn OSS 1.13 dùng -db và -rp. Tài liệu tham chiếu influxd backup liệt kê -end, còn hướng dẫn backup/restore OSS 1.13 dùng -stop. Trước khi viết script chạy tự động, kiểm tra `influxd backup -help` và `influxd restore -help` của chính binary đang cài; không trộn cờ từ các ví dụ của nhiều phiên bản.

### 4.2. Kiểm tra database, retention policy và shard

Dùng InfluxQL:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Ghi lại:

- Tên database.
- Retention policy mặc định và thời hạn lưu dữ liệu.
- Shard ID cần backup nếu backup theo shard.
- Khoảng thời gian của shard.
- Dung lượng và số lượng shard.

Một lệnh backup nhắm tới shard cụ thể phải xác định đúng database và retention policy; shard ID không phải tên measurement.

## 5. Backup bằng influxd backup

### 5.1. Backup toàn bộ database

Với InfluxDB 1.5 trở lên, tạo portable backup:

```bash
influxd backup -portable /backup/influxdb/full-2026-12-07
```

Khi không chỉ định -db, portable backup bao gồm tất cả database. Khi không chỉ định -rp, utility dùng tất cả retention policy của database được chọn.

Đây là lựa chọn đơn giản cho backup toàn instance OSS. Dùng thư mục mới cho mỗi lần chạy để không trộn file của hai lần backup.

### 5.2. Backup một database

```bash
influxd backup -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

Lệnh này tạo backup cho database telemetry. Nó vẫn bao gồm metadata cần thiết và các shard thuộc phạm vi database đó theo utility.

### 5.3. Backup một retention policy

```bash
influxd backup -portable -db telemetry -rp autogen /backup/influxdb/telemetry-autogen-2026-12-07
```

Dùng khi cần bảo vệ một retention policy cụ thể, ví dụ autogen hoặc policy raw-data. Nếu database có nhiều retention policy, backup từng policy riêng chỉ khi có lý do vận hành rõ ràng; backup toàn database thường đơn giản hơn cho khôi phục đầy đủ.

### 5.4. Backup một shard

Trước tiên lấy shard ID:

```sql
SHOW SHARDS
```

Sau đó:

```bash
influxd backup -portable -db telemetry -rp autogen -shard 123 /backup/influxdb/telemetry-shard-123
```

Khi dùng -shard phải cung cấp -db và -rp. Backup một shard phù hợp cho sửa chữa hoặc di chuyển một phần dữ liệu; không thay thế full backup định kỳ.

### 5.5. Backup theo time range

Ví dụ backup từ đầu tháng 12 đến đầu tháng 1:

```bash
influxd backup -portable -start 2026-12-01T00:00:00Z -stop 2027-01-01T00:00:00Z /backup/influxdb/december-2026
```

- -start xác định thời điểm bắt đầu theo RFC3339.
- -stop xác định mốc kết thúc; dữ liệu sau mốc này không thuộc khoảng yêu cầu.
- Nếu không có -start, backup có thể bao gồm dữ liệu từ mọi thời điểm.
- Nếu không có -stop, backup lấy dữ liệu đến hiện tại theo hành vi của công cụ.

Tên cờ kết thúc có khác biệt giữa tài liệu/các bản CLI 1.x: hướng dẫn backup của OSS 1.13 dùng -stop, trong khi tài liệu tham chiếu influxd backup của một số bản 1.x liệt kê -end. Trên máy chạy InfluxDB 1.8, kiểm tra `influxd backup -help` và dùng đúng cờ mà binary đó hỗ trợ; cả hai cách đều biểu thị mốc kết thúc của khoảng backup.

**Quan trọng:** backup theo time range chọn shard, không cắt riêng từng point. Nếu shard chứa ít nhất một point trong khoảng được chọn, toàn bộ shard được đưa vào backup. Khi restore, dữ liệu ngoài time range yêu cầu có thể xuất hiện vì shard chứa các point trước/sau khoảng đó.

Ví dụ một shard chứa dữ liệu từ 00:00 ngày 1/12 đến 00:00 ngày 8/12. Nếu chỉ yêu cầu backup ngày 5/12, utility vẫn có thể backup toàn shard đó. Không dùng time-range backup như công cụ lọc chính xác từng ngày để xóa hoặc trích xuất point.

### 5.6. Backup từ remote InfluxDB host

Backup RPC mặc định sử dụng TCP 127.0.0.1:8088. Để backup từ host khác, chỉ định host:

```bash
influxd backup -portable -host 203.0.113.10:8088 -db telemetry /backup/influxdb/remote-telemetry
```

Trên server InfluxDB, cấu hình bind address nếu cần nhận kết nối từ xa:

```toml
# influxdb.conf
bind-address = "127.0.0.1:8088"
```

Giá trị 127.0.0.1 chỉ cho phép truy cập loopback. Nếu backup client ở máy khác, bind vào địa chỉ mạng quản trị phù hợp và giới hạn firewall chỉ cho backup host được kết nối TCP 8088.

Không expose backup RPC ra Internet. Backup có metadata nhạy cảm và dữ liệu time-series; hãy dùng mạng riêng, VPN hoặc tunnel quản trị và mã hóa nơi lưu backup.

## 6. Backup portable và legacy khác nhau ở vận hành

### 6.1. Portable backup

- Thêm -portable khi chạy influxd backup.
- Có manifest và cấu trúc file portable.
- Phù hợp cho OSS 1.5 trở lên và khả năng tương thích Enterprise theo tài liệu.
- Restore bằng influxd restore -portable.
- Dịch vụ influxd phải chạy trong quy trình backup/restore online.

### 6.2. Legacy backup

- Không thêm -portable.
- Mặc định của influxd backup/restore.
- Chỉ nên dùng khi cần tương thích InfluxDB OSS 1.4 hoặc cũ hơn.
- Có thể restore online với cờ -online hoặc offline bằng datadir/metadir.
- Offline legacy restore có thể ghi đè dữ liệu đích.

Đừng dùng legacy offline restore chỉ vì nó có thể ghi vào database đang tồn tại. Đây là thao tác có tính phá hủy; hãy ưu tiên restore vào database tạm rồi hợp nhất dữ liệu có kiểm soát.

## 7. Restore portable backup

### 7.1. Điều kiện restore

- Target InfluxDB phải chạy đối với portable restore.
- Dùng đúng hoặc phiên bản tương thích theo yêu cầu backup/restore.
- Đảm bảo thư mục backup đầy đủ metadata, shard files và manifest.
- Xác định database/retention policy có tồn tại trên target hay chưa.
- Nếu database đã tồn tại, chọn tên database mới bằng -newdb.
- Kiểm tra dung lượng đích trước khi bắt đầu.

### 7.2. Restore tất cả database

```bash
influxd restore -portable /backup/influxdb/full-2026-12-07
```

Lệnh này restore toàn bộ database được chứa trong portable backup. Không dùng trên instance production đã có database cùng tên nếu chưa xác định rõ tác động và kế hoạch đích.

### 7.3. Restore một database

```bash
influxd restore -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

Lệnh lấy database telemetry từ backup và phục hồi vào target. Với portable restore, database đích cùng tên không được phép tồn tại theo quy tắc bảo toàn dữ liệu của utility.

### 7.4. Restore sang database tên mới

Nếu telemetry đã tồn tại, hãy restore sang database tạm hoặc database mới:

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_20261207 /backup/influxdb/telemetry-2026-12-07
```

Tên mới phải chưa tồn tại trên target. Cách này cho phép kiểm tra dữ liệu khôi phục trước khi quyết định hợp nhất hoặc chuyển ứng dụng sang database mới.

### 7.5. Restore retention policy hoặc shard

Restore một retention policy sang tên mới:

```bash
influxd restore -portable -db telemetry -rp autogen -newrp autogen_restore /backup/influxdb/telemetry-autogen-2026-12-07
```

Restore một shard cần chỉ định database và retention policy:

```bash
influxd restore -portable -db telemetry -rp autogen -shard 123 /backup/influxdb/telemetry-shard-123
```

Chỉ restore shard khi đã hiểu shard ID và time range của nó. Không tự chọn shard theo ID từ một instance khác nếu chưa đối chiếu manifest và metadata backup.

### 7.6. Restore tới remote target

Portable restore có thể kết nối backup/restore RPC của target từ xa:

```bash
influxd restore -portable -host 203.0.113.20:8088 /backup/influxdb/full-2026-12-07
```

Đảm bảo TCP 8088 được bind và firewall cho phép từ restore host. Không nhầm port RPC backup/restore 8088 với HTTP API port thường dùng 8086.

## 8. Restore vào database đã tồn tại

InfluxDB OSS 1.13 portable/online restore không cho ghi trực tiếp vào database đã tồn tại. Đây là hành vi bảo vệ dữ liệu hiện có, tránh việc một restore không rõ phạm vi làm trộn hoặc thay thế dữ liệu production.

Quy trình an toàn là restore sang database tạm, xác minh, sau đó hợp nhất có kiểm soát.

### Bước 1 — Restore sang database tạm

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_tmp /backup/influxdb/telemetry-2026-12-07
```

### Bước 2 — Kiểm tra database tạm

```sql
SHOW RETENTION POLICIES ON "telemetry_restore_tmp"
SHOW MEASUREMENTS ON "telemetry_restore_tmp"
```

Chọn đúng retention policy cần hợp nhất. Ví dụ cả database nguồn và đích đều có retention policy autogen.

### Bước 3 — Dùng SELECT INTO để hợp nhất

Ví dụ hợp nhất tất cả measurement từ autogen của database tạm vào autogen của database đích:

```sql
SELECT *
INTO "telemetry".autogen.:MEASUREMENT
FROM "telemetry_restore_tmp".autogen./.*/
GROUP BY *
```

Lệnh SELECT INTO chạy trong InfluxQL. Cú pháp :MEASUREMENT cho phép giữ measurement name của dữ liệu nguồn. Wildcard regex chọn các measurement trong retention policy được chỉ định.

Lặp lại cho từng retention policy cần hợp nhất. Trước khi chạy trên production, kiểm thử bằng một database nhỏ và xác nhận tag set, timestamp, field type và số điểm.

InfluxDB xử lý duplicate point theo quy tắc ghi thông thường. Nếu cùng measurement, tag set và timestamp xuất hiện ở cả nguồn và đích, các field có thể được hợp nhất/ghi đè theo semantics duplicate point. Không giả định SELECT INTO là phép nối không mất dữ liệu; hãy xác định trước dữ liệu nào là nguồn chuẩn.

### Bước 4 — Xóa database tạm sau khi xác nhận

Chỉ xóa sau khi đã so sánh và xác nhận dữ liệu đích:

```sql
DROP DATABASE "telemetry_restore_tmp"
```

Nếu cần rollback, giữ database tạm cho đến khi ứng dụng đã chuyển hoàn toàn và có bản backup mới của database đích.

## 9. Legacy restore: online và offline

### 9.1. Online legacy restore

Legacy backup có thể restore online với cờ -online:

```bash
influxd restore -online -db telemetry /backup/influxdb/legacy-telemetry
```

Nếu cần restore sang database mới:

```bash
influxd restore -online -db telemetry -newdb telemetry_restore_tmp /backup/influxdb/legacy-telemetry
```

Online legacy restore yêu cầu server chạy và dùng backup RPC. Nếu database đích đã tồn tại, dùng -newdb để tránh ghi vào database đang có.

### 9.2. Offline legacy restore

Offline legacy restore yêu cầu:

- Dừng dịch vụ influxd.
- Thực hiện trên chính máy chứa InfluxDB.
- Chỉ dùng legacy backup.
- Xác định chính xác data directory và meta directory.
- Có kế hoạch downtime và rollback.

Ví dụ:

```bash
sudo systemctl stop influxdb
influxd restore -db telemetry -datadir /var/lib/influxdb/data -metadir /var/lib/influxdb/meta /backup/influxdb/legacy-telemetry
sudo systemctl start influxdb
```

Offline restore có thể ghi đè toàn bộ dữ liệu trong database đích. Không chạy ví dụ này trên production khi chưa có snapshot hiện trạng và phê duyệt change window. Nếu đường dẫn data/meta sai, có thể làm hỏng hoặc thay thế nhầm dữ liệu. Với Windows, dùng đúng service control và đường dẫn data/meta đã cấu hình trên máy chủ; không sao chép nguyên lệnh systemctl.

### 9.3. Khi nào dùng offline restore?

Chỉ cân nhắc offline legacy restore khi:

- Cần phục hồi trực tiếp vào database đã tồn tại.
- Có downtime được chấp thuận.
- Đã sao lưu trạng thái hiện tại.
- Đã xác minh đúng backup legacy và đúng data/meta directories.
- Có phương án rollback rõ ràng.

Nếu không có đủ điều kiện trên, restore sang database tạm an toàn hơn.

## 10. Export/import line protocol cho dataset lớn hoặc debug

Khi backup utility không phù hợp với khối lượng dữ liệu hoặc cần trao đổi dữ liệu dạng line protocol, InfluxDB 1.x có:

- influx_inspect export để xuất line protocol.
- influx -import để nhập dữ liệu từ file.

### 10.1. Export database và time range

```bash
influx_inspect export -database telemetry -retention autogen -start 2026-12-01T00:00:00.000Z -end 2026-12-02T00:00:00.000Z -datadir /var/lib/influxdb/data -waldir /var/lib/influxdb/wal -compress -out - > /backup/exports/telemetry.lp.gz
```

File export có thể chứa:

- DDL: câu lệnh tạo database và retention policy.
- DML context: database và retention policy đích.
- Dữ liệu line protocol.

Export theo time range lọc dữ liệu ở mức point theo thời gian, khác với backup utility chọn nguyên shard.

### 10.2. Import file đã nén

```bash
influx -import -path=/backup/exports/telemetry.lp.gz -compressed
```

Tên file và đường dẫn cần khớp file thực tế được tạo. Nếu file chứa DDL, công cụ có thể tạo database/retention policy; nếu cấu trúc đích đã có, kiểm tra nội dung DDL/DML trước khi chạy.

### 10.3. Giới hạn của export/import

Export/import hữu ích cho:

- Chuyển một phần dữ liệu.
- Trao đổi line protocol giữa môi trường.
- Debug và kiểm tra nội dung.
- Xuất dữ liệu theo khoảng thời gian chính xác hơn shard-based backup.

Nhưng nó không thay thế portable backup cho disaster recovery toàn instance. Nó không tạo cùng bộ metadata/shard manifest và không nên được coi là bản sao đầy đủ của users, cấu trúc quản trị và mọi metadata của server.

## 11. Thiết kế lịch backup theo RPO và RTO

Backup chỉ có giá trị khi đáp ứng được mục tiêu phục hồi.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa dịch vụ trở lại hoạt động.

Ví dụ, RPO 1 giờ nghĩa là tổ chức chấp nhận mất tối đa khoảng một giờ dữ liệu trong kịch bản sự cố đã xác định. RTO 4 giờ nghĩa là mục tiêu khôi phục dịch vụ trong vòng bốn giờ.

Lịch backup phải được thiết kế từ hai mục tiêu này, dung lượng dữ liệu, tốc độ ghi và thời gian restore thực tế. Không chọn lịch chỉ dựa trên dung lượng đĩa.

### 11.1. Mô hình lịch tham khảo

| Thành phần | Ví dụ chính sách | Mục đích |
|---|---|---|
| Full backup | Mỗi ngày hoặc theo cửa sổ vận hành | Có điểm phục hồi độc lập |
| Retention | Giữ nhiều bản theo ngày/tuần/tháng | Khôi phục trước khi lỗi bị phát hiện |
| Offsite copy | Sao chép sau khi backup hoàn tất | Chống mất cả máy/volume |
| Immutable copy | Lưu bản chống sửa/xóa trong thời hạn | Chống ransomware và thao tác nhầm |
| Restore test | Theo lịch định kỳ | Xác nhận backup dùng được |
| Configuration backup | Cùng chu kỳ hoặc khi thay đổi config | Tái tạo môi trường dịch vụ |

Đây là mẫu tham khảo; tần suất cụ thể cần căn cứ RPO/RTO và tốc độ thay đổi dữ liệu. Với dữ liệu ghi liên tục, chỉ backup mỗi tuần có thể không đáp ứng RPO.

### 11.2. Đặt backup trên storage độc lập

Không giữ bản backup duy nhất trong cùng data directory hoặc cùng volume với InfluxDB. Nếu ổ đĩa, máy chủ hoặc tài khoản lưu trữ bị xâm nhập, cả dữ liệu gốc và backup có thể cùng mất.

Dùng ít nhất một bản sao ngoài host/volume chính. Với dữ liệu quan trọng, áp dụng nguyên tắc nhiều bản sao, nhiều failure domain và một bản bất biến/offline theo chính sách tổ chức.

### 11.3. Bảo mật backup

Backup có thể chứa dữ liệu vận hành, metadata người dùng và thông tin nhạy cảm. Vì vậy:

- Mã hóa khi truyền và khi lưu.
- Giới hạn quyền đọc thư mục backup.
- Dùng tài khoản backup riêng.
- Không để backup trong web root hoặc thư mục public.
- Không ghi password/token vào tên file hoặc log.
- Theo dõi quyền truy cập và thao tác xóa.
- Kiểm thử khả năng giải mã/khôi phục cùng quy trình quản lý khóa.

Nếu mất khóa mã hóa, bản backup có thể không dùng được. Quản lý khóa và backup key là một phần của disaster recovery.

## 12. Kiểm tra backup sau khi tạo

Một lệnh kết thúc với exit code 0 chưa đủ để chứng minh backup có thể restore.

Checklist sau backup:

1. Kiểm tra exit code của influxd backup.
2. Xác nhận thư mục đích được tạo.
3. Xác nhận file metadata, shard archive và manifest có mặt với portable format.
4. Kiểm tra kích thước file khác 0.
5. Ghi lại timestamp UTC, phiên bản InfluxDB, database và retention policy.
6. Tạo checksum cho từng file hoặc archive nếu quy trình lưu trữ yêu cầu.
7. Sao chép sang storage độc lập.
8. Kiểm tra bản sao sau khi truyền.
9. Ghi log backup success/failure và cảnh báo nếu job không chạy.
10. Lên lịch restore test trên instance cô lập.

Ví dụ tạo SHA-256 trên Linux:

```bash
find /backup/influxdb/full-2026-12-07 -type f -print0 | sort -z | xargs -0 sha256sum > /backup/influxdb/full-2026-12-07.sha256
```

Khi kiểm tra lại:

```bash
sha256sum -c /backup/influxdb/full-2026-12-07.sha256
```

Lệnh checksum là bước kiểm tra tính toàn vẹn file; nó không xác nhận ngữ nghĩa dữ liệu hoặc khả năng restore. Chỉ restore thử mới kiểm chứng được toàn bộ đường phục hồi.

## 13. Kiểm chứng sau restore

Sau khi restore, xác nhận cả metadata và dữ liệu.

### 13.1. Kiểm tra database và retention policy

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Đối chiếu:

- Database có tồn tại.
- Retention policy có đúng tên, duration và shard duration.
- Shard có time range phù hợp.
- Default retention policy được cấu hình đúng.
- User và quyền truy cập cần thiết còn hoạt động.

### 13.2. Kiểm tra measurement và field

```sql
SHOW MEASUREMENTS ON "telemetry"
SHOW FIELD KEYS ON "telemetry"
SHOW TAG KEYS ON "telemetry"
```

Các lệnh này giúp xác nhận schema nhìn thấy qua InfluxQL. So sánh với inventory hoặc kết quả trước backup để phát hiện measurement/field/tag bị thiếu.

### 13.3. Kiểm tra khoảng thời gian và số điểm

Ví dụ:

```sql
SELECT COUNT("temperature"), MIN("temperature"), MAX("temperature")
FROM "telemetry"."autogen"."sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-02T00:00:00Z'
```

So sánh số điểm và min/max với dữ liệu nguồn hoặc báo cáo baseline. Không chỉ kiểm tra một measurement; chọn các measurement đại diện cho nhiều workload như metrics máy chủ, cảm biến và event.

### 13.4. Kiểm tra ứng dụng

- Kết nối bằng endpoint và credential đúng.
- Query dashboard tiêu biểu.
- Kiểm tra Telegraf có tiếp tục ghi.
- Kiểm tra Kapacitor task/alert nếu triển khai.
- Xác nhận không có duplicate hoặc gap bất thường.
- Theo dõi log server sau khi bật traffic.

Nếu restore sang database tạm, chỉ chuyển ứng dụng sang database đó sau khi xác nhận schema, retention và query đều đúng.

## 14. Quy trình diễn tập disaster recovery

Một buổi diễn tập nên mô phỏng tình huống có thể xảy ra thật nhưng không ảnh hưởng production.

### Bước 1 — Chọn kịch bản

Ví dụ:

- Mất data volume.
- Xóa nhầm database.
- Hỏng metadata.
- Chuyển server sang máy mới.
- Khôi phục một retention policy.
- Khôi phục dữ liệu trước một thời điểm phát hiện lỗi.

### Bước 2 — Chuẩn bị target cô lập

- Dùng cùng phiên bản InfluxDB hoặc bản tương thích đã xác nhận.
- Cấu hình data/meta directories riêng.
- Không kết nối Telegraf production vào target thử nghiệm.
- Không dùng chung port RPC hoặc endpoint khiến job nhầm server.

### Bước 3 — Restore backup

Dùng portable restore vào target sạch hoặc database tạm. Ghi thời gian bắt đầu, kết thúc và log lệnh.

### Bước 4 — Đo RTO thực tế

Đo từ lúc bắt đầu quy trình khôi phục đến khi query và ứng dụng kiểm thử hoạt động. So sánh với mục tiêu RTO.

### Bước 5 — Đo RPO thực tế

Lấy timestamp mới nhất có thể xác minh sau restore. So sánh với thời điểm sự cố giả lập và mục tiêu RPO.

### Bước 6 — Ghi nhận điểm nghẽn

- Tốc độ đọc backup storage.
- Network throughput.
- Thời gian restore metadata.
- Thời gian restore shard.
- Dung lượng target.
- Thời gian kiểm tra query.
- Các bước thủ công cần người quản trị.

### Bước 7 — Cập nhật runbook

Nếu restore vượt RTO hoặc thiếu dữ liệu so với RPO, điều chỉnh lịch backup, storage, phiên bản, quyền và quy trình trước khi sự cố thật xảy ra.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Restore báo không nhận manifest | Backup portable thiếu file hoặc không dùng -portable | Kiểm tra toàn bộ thư mục và định dạng |
| Restore báo database đã tồn tại | Portable/online restore bảo vệ dữ liệu đích | Dùng -newdb và restore sang tên mới |
| Restore xong thấy dữ liệu ngoài time range | Backup theo time range chọn nguyên shard | Đối chiếu shard start/end; không xem đây là lỗi point filter |
| Backup remote không kết nối | RPC 8088 chưa bind hoặc firewall chặn | Kiểm tra bind-address và allowlist TCP 8088 |
| Restore khác phiên bản lỗi | Source/target không nằm trong phạm vi tương thích | Dùng cùng version hoặc kiểm tra compatibility matrix |
| Offline restore ghi mất dữ liệu | Restore legacy offline ghi đè database đích | Dừng thao tác, phục hồi từ snapshot hiện trạng |
| Backup nhỏ bất thường | Thiếu database/shard hoặc job bị lỗi | Kiểm tra manifest, log, dung lượng và phạm vi backup |
| Backup không chứa một số điểm mới | Backup utility bỏ qua WAL và in-memory cache | Kiểm tra RPO, lịch backup và restore test |
| Import báo lỗi line protocol | File nén, timestamp hoặc cú pháp line protocol không hợp lệ | Kiểm tra file export và tham số -compressed |
| Backup chạy thành công nhưng restore thất bại | Chưa kiểm thử, file hỏng hoặc sai version | Chạy restore test định kỳ và checksum |
| Không thấy users/config sau restore | Chỉ sao chép shard data hoặc bỏ qua config ngoài InfluxDB | Backup metadata và cấu hình hệ thống riêng |
| Backup bị xóa cùng server | Chỉ lưu trên cùng host/volume | Sao chép offsite và dùng immutable retention |

## 16. Bài thực hành: backup database telemetry và restore sang môi trường test

Mục tiêu: bảo vệ database telemetry của InfluxDB OSS 1.8, sau đó phục hồi vào một instance test.

### Bước 1 — Xác nhận phiên bản và metadata

```bash
influxd version
```

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Ghi lại retention policy và shard ID cần thiết.

### Bước 2 — Tạo portable backup

```bash
influxd backup -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

Chờ lệnh hoàn tất. Kiểm tra exit code và manifest trong thư mục backup.

### Bước 3 — Sao chép backup ra storage độc lập

Sao chép nguyên thư mục backup sang storage khác. Kiểm tra checksum sau khi copy. Bảo vệ quyền đọc vì backup chứa dữ liệu và metadata nhạy cảm.

### Bước 4 — Chuẩn bị target test

- Cài phiên bản tương thích với nguồn.
- Cấu hình data/meta directory riêng.
- Khởi động InfluxDB.
- Xác nhận target không có database telemetry_restore_test.
- Đảm bảo backup RPC của target sẵn sàng.

### Bước 5 — Restore sang database mới

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_test /backup/influxdb/telemetry-2026-12-07
```

### Bước 6 — Xác minh metadata và dữ liệu

```sql
SHOW RETENTION POLICIES ON "telemetry_restore_test"
SHOW MEASUREMENTS ON "telemetry_restore_test"
```

Query một measurement đại diện:

```sql
SELECT *
FROM "telemetry_restore_test"."autogen"."sensor"
WHERE time > now() - 24h
LIMIT 10
```

Đối chiếu kết quả với dữ liệu nguồn hoặc baseline đã lưu.

### Bước 7 — Ghi nhận RTO/RPO

Ghi thời gian restore, timestamp mới nhất được phục hồi, số measurement/retention policy và các lỗi phát hiện. Nếu kết quả không đạt RTO/RPO, điều chỉnh lịch backup và tài nguyên restore.

## 17. Checklist production

- [ ] Đã xác định InfluxDB OSS 1.x version cụ thể.
- [ ] Đã chọn portable format cho InfluxDB 1.5 trở lên.
- [ ] Chỉ dùng legacy khi có yêu cầu tương thích phiên bản cũ.
- [ ] Đã ghi nhận database, retention policy, shard và time range.
- [ ] Backup có cả metadata và shard data.
- [ ] Đã hiểu backup utility bỏ qua WAL và in-memory cache.
- [ ] Không nhầm backup theo time range với lọc từng point.
- [ ] Mỗi lần backup dùng thư mục riêng và có manifest đầy đủ.
- [ ] Backup remote chỉ mở RPC 8088 trong mạng quản trị tin cậy.
- [ ] Đã mã hóa và giới hạn quyền truy cập backup.
- [ ] Có ít nhất một bản sao ngoài host/volume chính.
- [ ] Có retention policy cho backup và bản immutable/offline nếu cần.
- [ ] Đã kiểm tra source/target version compatibility.
- [ ] Portable restore được thực hiện khi influxd đang chạy.
- [ ] Không restore online trực tiếp vào database đã tồn tại.
- [ ] Restore sang database tạm trước khi hợp nhất dữ liệu production.
- [ ] Đã hiểu offline legacy restore ghi đè dữ liệu đích.
- [ ] Có backup hiện trạng trước thao tác restore phá hủy.
- [ ] Đã kiểm tra metadata, retention policy, shard và measurements sau restore.
- [ ] Đã query kiểm tra số điểm và khoảng thời gian.
- [ ] Đã kiểm tra ứng dụng, Telegraf và dashboard sau restore.
- [ ] Đã kiểm thử restore định kỳ trên môi trường cô lập.
- [ ] Đã đo RPO/RTO thực tế và cập nhật runbook.

## 18. Phạm vi phiên bản và tương thích

| Phiên bản | Lưu ý |
|---|---|
| InfluxDB OSS 1.4 trở xuống | Dùng legacy backup format |
| InfluxDB OSS 1.5–1.13 | Ưu tiên portable format; portable tương thích với Enterprise theo tài liệu |
| InfluxDB OSS 1.7 → 1.8 | Ví dụ cặp minor version được tài liệu hỗ trợ |
| InfluxDB OSS 1.8 → 1.11 | Là ngoại lệ được tài liệu nêu đối với quy tắc chỉ khác minor version; xác minh hướng dẫn của đúng build trước khi triển khai |
| InfluxDB OSS 1.13 | Portable/online restore không hỗ trợ restore incremental backup; không dùng incremental chain mà chưa xác minh release |
| InfluxDB Enterprise 1.x | Cluster backup/restore có công cụ influxd-ctl và quy trình riêng; không áp dụng nguyên lệnh standalone OSS cho cluster |

Khi dùng InfluxDB Enterprise cluster, backup/restore có thể bao gồm metastore, replication factor, node và anti-entropy workflow. Cần dùng đúng tài liệu Enterprise và công cụ influxd-ctl. Bài này chỉ hướng dẫn quy trình OSS 1.x standalone; không thay thế runbook cluster Enterprise.

## 19. Kết luận

Với InfluxDB OSS 1.x, backup/restore utility là lựa chọn chính để bảo vệ metadata và shard data. Trên phiên bản 1.5 trở lên, portable format thường là lựa chọn phù hợp vì có manifest và khả năng tương thích rộng hơn; legacy format chỉ dành cho yêu cầu cũ hoặc offline restore đặc biệt.

Quy trình an toàn cần xác định version, database, retention policy và shard; tạo backup vào thư mục riêng; giữ manifest cùng shard archives; sao chép ra storage độc lập; rồi restore thử trên target cô lập. Portable restore không ghi trực tiếp vào database đã tồn tại, còn offline legacy restore có thể ghi đè dữ liệu. Backup theo time range cũng chọn nguyên shard, nên có thể phục hồi cả dữ liệu ngoài khoảng thời gian chỉ định. Chỉ khi restore test, kiểm tra metadata/dữ liệu và đo RPO/RTO đạt yêu cầu thì backup mới được xem là có thể sử dụng trong disaster recovery.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1 — Back up and restore data, backup formats, requirements, time-based backup, restore and export/import: https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/
2. InfluxDB OSS 1 — influxd backup flags and portable format: https://docs.influxdata.com/influxdb/v1/tools/influxd/backup/
3. InfluxDB OSS 1 — influxd restore flags and restore modes: https://docs.influxdata.com/influxdb/v1/tools/influxd/restore/
4. InfluxDB OSS 1 — Configuration options and bind-address for backup/restore RPC: https://docs.influxdata.com/influxdb/v1/administration/config/
5. InfluxDB OSS 1 — Database and retention policy management: https://docs.influxdata.com/influxdb/v1/query_language/database_management/
6. InfluxDB OSS 1 - influx_inspect export options, output directory and line protocol: https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/
7. InfluxDB OSS 1 - influx CLI import options, compressed files and batch guidance: https://docs.influxdata.com/influxdb/v1/tools/influx-cli/use-influx-cli/
8. InfluxDB Enterprise 1 - Cluster backup and restore, influxd-ctl and anti-entropy workflow: https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/
