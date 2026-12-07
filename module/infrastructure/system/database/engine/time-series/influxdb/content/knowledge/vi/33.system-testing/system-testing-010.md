# Kiểm thử phân quyền, retention và phục hồi trong môi trường cô lập

> **Chương:** Kiểm thử hệ thống  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Mục tiêu và phạm vi kiểm thử

Kiểm thử phân quyền, retention và phục hồi phải chứng minh ba thuộc tính độc lập:

1. **Phân quyền:** một danh tính chỉ thực hiện được hành động được cấp; thao tác ngoài phạm vi phải bị từ chối.
2. **Retention:** dữ liệu còn trong thời hạn vẫn truy vấn được; dữ liệu quá hạn không còn được trả về theo semantics của phiên bản; thời điểm xóa vật lý được kiểm tra riêng.
3. **Phục hồi:** từ một bản backup đã xác minh, có thể khôi phục dữ liệu và metadata cần thiết vào một instance/namespace thử nghiệm, rồi xác nhận dữ liệu sau restore đúng với mốc đã chụp.

Bài này áp dụng cho InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core và InfluxDB 3 Enterprise. Không dùng chung một bộ lệnh giữa các thế hệ: v1 cấp quyền theo database và user/password; v2 cấp quyền bằng API token theo organization/bucket; v3 Core dùng token và mô hình ABAC; v3 Enterprise 3.12 có thêm multi-user authentication và RBAC opt-in. <sup>[1], [2], [3], [4]</sup>

Kiểm thử hệ thống không thay thế kiểm thử ứng dụng. Nó xác minh hành vi của InfluxDB, cấu hình và quy trình vận hành ở ranh giới API/CLI/storage. Một bài test chỉ PASS khi có cả bằng chứng cho hành động được phép lẫn hành động bị từ chối, và khi dữ liệu sau restore được đối chiếu độc lập.

## 2. Quy tắc an toàn và môi trường cô lập

### 2.1. Tạo failure domain riêng

Chạy test trên một trong các môi trường sau:

- container/VM riêng với volume và cổng riêng;
- instance test riêng với database/bucket/prefix riêng;
- namespace hoặc project thử nghiệm có IAM và object storage riêng.

Không trỏ test script vào endpoint production, không tái sử dụng operator/admin token hoặc token của ứng dụng thật, và không chạy các lệnh DROP DATABASE, DROP RETENTION POLICY, influx delete, restore hoặc thao tác overwrite trên dữ liệu thật.

Trước khi test, ghi lại:

- generation, edition, phiên bản patch và storage engine;
- URL/port của instance test, database/bucket và node/cluster ID nếu có;
- config authentication, token type, role hoặc user đang được kiểm tra;
- retention hiện hành và shard-group duration (nếu thế hệ đó sử dụng);
- loại object store, đường dẫn backup và quy trình restore tương ứng;
- mốc thời gian UTC, RPO/RTO mục tiêu và danh sách dữ liệu kiểm chứng.

### 2.2. Đặt tên tài nguyên có thể nhận biết

Dùng prefix duy nhất cho bài test, ví dụ:

| Tài nguyên | Tên minh họa |
| --- | --- |
| Database/bucket | `system_test_2026` |
| Measurement/table phân quyền | `auth_probe` |
| Measurement/table retention | `retention_probe` |
| Measurement/table phục hồi | `restore_probe` |
| Tag nhận dạng | `test_run=st010` |
| Người đọc | `qa_reader` |
| Người ghi | `qa_writer` |
| Token đọc | `qa-read-only-st010` |
| Token ghi | `qa-write-only-st010` |
| Backup | `st010-baseline` |

Không dùng tên chung như test, temp hoặc backup trong môi trường dùng chung vì dễ trùng tài nguyên của người khác.

### 2.3. Chuẩn bị fixture dữ liệu xác định

Nạp một tập dữ liệu nhỏ, có timestamp cố định và tag phân biệt:

```text
auth_probe,env=isolated,test_run=st010,host=db-a value=10i 1796601600000000000
auth_probe,env=isolated,test_run=st010,host=db-b value=20i 1796601660000000000
auth_probe,env=isolated,test_run=st010,host=db-a value=30i 1796601720000000000
retention_probe,env=isolated,test_run=st010,host=db-a value=40i 1796601780000000000
restore_probe,env=isolated,test_run=st010,host=db-a value=50i 1796601840000000000
```

Đây là ví dụ line protocol cho InfluxDB 1.x/2.x compatibility API; điều chỉnh measurement, bucket và precision theo endpoint đang test. Với InfluxDB 3, ghi vào database/table thử nghiệm bằng write API được hỗ trợ. Ghi lại số điểm, field, tag set, min/max timestamp và giá trị sentinel trước khi backup để làm chuẩn so sánh sau restore.

### 2.4. Ma trận test tối thiểu

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Authentication | Không token, token sai, password sai | Bị từ chối khi authentication được bật |
| Read scope | Tài khoản/token chỉ có quyền đọc | Query thành công; write bị từ chối |
| Write scope | Tài khoản/token chỉ có quyền ghi | Write thành công; query dữ liệu bị từ chối |
| Resource scope | Token của database/bucket A truy cập B | Bị từ chối |
| Privilege escalation | Danh tính thường gọi API quản trị | Bị từ chối |
| Revocation | Thu hồi token rồi dùng lại | Request mới bị từ chối |
| Retention | Điểm trong hạn và điểm ngoài hạn | Phân biệt đúng theo semantics của phiên bản |
| Retention physical cleanup | Chờ enforcement/compaction | Dữ liệu quá hạn được dọn theo chu kỳ của engine |
| Backup integrity | Backup có manifest/checksum và metadata | Có thể đọc, xác định phiên bản và thời điểm |
| Restore | Khôi phục vào đích cô lập | Dữ liệu sentinel và metadata mục tiêu được xác minh |

## 3. Kiểm thử phân quyền trên InfluxDB 1.x

### 3.1. Xác nhận authentication thật sự được bật

Ở InfluxDB 1.x OSS, authentication mặc định tắt. Khi tắt, credentials gửi trong request bị bỏ qua và mọi client có toàn quyền; vì vậy test user/password trong trạng thái này sẽ tạo kết quả giả. Bật cấu hình `[http].auth-enabled = true`, tạo ít nhất một admin user và xác nhận request không xác thực bị từ chối trước khi chạy các test role. <sup>[1]</sup>

Tạo database và retention policy chỉ dành cho bài test:

```sql
CREATE DATABASE "system_test_2026";

CREATE RETENTION POLICY "rp_test_1h"
ON "system_test_2026"
DURATION 1h
REPLICATION 1
SHARD DURATION 1h;

SHOW RETENTION POLICIES ON "system_test_2026";
```

Với InfluxDB OSS single-node, replication factor không tạo thêm bản sao; dùng `REPLICATION 1`. Retention policy mới có duration tối thiểu một giờ. <sup>[5]</sup>

### 3.2. Tạo user đọc và user ghi

Thực hiện bằng admin user trong instance cô lập:

```sql
CREATE USER "qa_reader" WITH PASSWORD 'Reader-Test-Only';
CREATE USER "qa_writer" WITH PASSWORD 'Writer-Test-Only';

GRANT READ ON "system_test_2026" TO "qa_reader";
GRANT WRITE ON "system_test_2026" TO "qa_writer";

SHOW GRANTS FOR "qa_reader";
SHOW GRANTS FOR "qa_writer";
```

Kiểm tra ma trận sau:

| Danh tính | SELECT từ database test | Ghi line protocol | Tạo/xóa database hoặc retention policy |
| --- | --- | --- | --- |
| Admin | Cho phép | Cho phép | Cho phép |
| `qa_reader` | Cho phép | Từ chối | Từ chối |
| `qa_writer` | Từ chối | Cho phép | Từ chối |
| Không credentials | Từ chối | Từ chối | Từ chối |

Không cấp `ALL` cho reader/writer chỉ để làm test đơn giản; mục tiêu là chứng minh quyền tối thiểu theo database. Quyền `READ`, `WRITE` và `ALL` của non-admin user được quản lý riêng cho từng database. <sup>[1]</sup>

### 3.3. Thực hiện positive và negative test

Query bằng reader:

```bash
curl --fail-with-body --user "qa_reader:Reader-Test-Only" \
  --get "http://localhost:8086/query" \
  --data-urlencode "db=system_test_2026" \
  --data-urlencode "q=SELECT * FROM auth_probe"
```

Write bằng writer (đổi measurement/tag theo fixture đã tạo):

```bash
curl --include --user "qa_writer:Writer-Test-Only" \
  --request POST \
  "http://localhost:8086/write?db=system_test_2026&rp=rp_test_1h&precision=ns" \
  --data-binary 'auth_probe,env=isolated,test_run=st010 value=1i'
```

Sau đó chạy các negative test:

- Dùng `qa_reader` để gọi write endpoint: phải nhận lỗi authorization.
- Dùng `qa_writer` để query database: phải nhận lỗi authorization.
- Dùng một user không được GRANT để đọc/ghi: phải bị từ chối.
- Dùng user thường để `CREATE DATABASE`, `DROP DATABASE`, `CREATE RETENTION POLICY` hoặc `DROP RETENTION POLICY`: phải bị từ chối.
- Thu hồi quyền `READ`/`WRITE`, xác nhận request tiếp theo phản ánh quyền mới.

Lưu status code, response body đã loại bỏ thông tin nhạy cảm và log server tương ứng. Không coi một response HTTP 200 rỗng là bằng chứng query trả dữ liệu; xác minh cả số dòng và nội dung.

### 3.4. Kiểm thử retention policy và hành vi xóa

Liệt kê retention policy, xác nhận policy thử nghiệm có duration và default đúng:

```sql
SHOW RETENTION POLICIES ON "system_test_2026";
```

Ghi hai nhóm điểm: một nhóm nằm trong cửa sổ một giờ, một nhóm có timestamp đã quá hạn. Theo dõi query trước và sau khi retention enforcement chạy. InfluxDB 1.x quản lý retention theo shard group; thời gian lưu thực tế phụ thuộc shard-group duration. Với RP duration ngắn hơn hai ngày, shard group mặc định là một giờ. <sup>[5]</sup>

Trong test riêng, xác minh `ALTER RETENTION POLICY` thay đổi duration/default có hiệu lực. Không dùng `DROP RETENTION POLICY` làm phép thử thường xuyên: lệnh này xóa vĩnh viễn tất cả measurement và data nằm trong policy đó. Nếu cần kiểm thử xóa, chỉ thao tác trên RP có prefix `system_test_` và xác nhận lại database đích ngay trước lệnh. <sup>[5]</sup>

### 3.5. Kiểm thử backup/restore v1

InfluxDB OSS 1.13 cung cấp portable và legacy backup format. Portable format phù hợp cho các bản 1.5–1.13 và Enterprise; legacy format chủ yếu phục vụ tương thích 1.x cũ. Backup utility bỏ qua WAL và in-memory cache, do đó cần tính đến điểm dữ liệu chưa flush khi xác định RPO. <sup>[6]</sup>

Ví dụ backup database test:

```bash
influxd backup -portable \
  -db system_test_2026 \
  /backup/st010-v1
```

Restore vào database có tên khác trong cùng instance test:

```bash
influxd restore -portable \
  -db system_test_2026 \
  -newdb system_test_2026_restore \
  /backup/st010-v1
```

Portable backup/restore dùng RPC service (mặc định `127.0.0.1:8088`) và yêu cầu InfluxDB target đang chạy. Restore vào database đã tồn tại không được hỗ trợ trực tiếp; dùng tên mới (`-newdb`) hoặc một target instance riêng. Chỉ kiểm thử offline restore với legacy format theo đúng yêu cầu dừng service và đường dẫn data/meta của phiên bản đó. <sup>[6]</sup>

Sau restore, đối chiếu `SHOW DATABASES`, `SHOW RETENTION POLICIES`, số điểm, min/max timestamp, measurement và tag/field sentinel. Không kết luận restore thành công chỉ vì lệnh thoát với exit code 0.

## 4. Kiểm thử phân quyền và retention trên InfluxDB OSS 2.x

### 4.1. Tạo bucket có retention ngắn

Trong InfluxDB 2.x, dữ liệu được lưu trong bucket thuộc một organization. Tạo bucket test với retention một giờ:

```bash
influx bucket create \
  --org system-test \
  --name st010-retention \
  --retention 1h

influx bucket list --org system-test
```

Ghi lại bucket ID để cấp quyền theo bucket. Retention tối thiểu của bucket là một giờ; giá trị 0 có nghĩa là retention vô hạn. <sup>[7]</sup>

### 4.2. Tạo token đọc và token ghi riêng

Dùng operator token hoặc token có quyền quản lý authorization để tạo hai token:

```bash
influx auth create \
  --org system-test \
  --read-bucket "$BUCKET_ID"

influx auth create \
  --org system-test \
  --write-bucket "$BUCKET_ID"
```

CLI trả raw token một lần; lưu trong secret store của môi trường test và không đưa vào log/artefact. Token Read/Write có thể giới hạn ở bucket cụ thể; All Access áp dụng toàn organization, còn Operator có quyền toàn hệ thống. <sup>[2], [8]</sup>

Thực hiện test:

| Token | Query bucket được cấp | Write bucket được cấp | Query/write bucket khác |
| --- | --- | --- | --- |
| Read-only | Cho phép | Từ chối | Từ chối |
| Write-only | Từ chối | Cho phép | Từ chối |
| All Access | Cho phép trong organization | Cho phép trong organization | Không vượt organization |
| Operator | Cho phép toàn hệ thống | Cho phép toàn hệ thống | Cho phép |
| Không token/sai token | Từ chối | Từ chối | Từ chối |

Ví dụ write với token chỉ có quyền ghi:

```bash
curl --include --request POST \
  "http://localhost:8086/api/v2/write?org=system-test&bucket=st010-retention&precision=ns" \
  --header "Authorization: Token $WRITE_TOKEN" \
  --data-binary 'auth_probe,env=isolated,test_run=st010 value=1i'
```

Query bằng read token qua Flux API:

```bash
curl --include --request POST \
  "http://localhost:8086/api/v2/query?org=system-test" \
  --header "Authorization: Token $READ_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "st010-retention") |> range(start: -1h)'
```

Dùng cùng request với WRITE_TOKEN để xác nhận truy vấn bị từ chối. Dùng READ_TOKEN để gọi write endpoint và xác nhận cũng bị từ chối. Phân biệt HTTP 401 (thiếu/sai credentials) với 403 (đã xác thực nhưng không đủ quyền) theo response của phiên bản đang test.

### 4.3. Kiểm thử retention và xóa dữ liệu

Bucket retention được cấu hình ở cấp bucket. Retention enforcement của OSS 2.x xóa shard group, không xóa từng point riêng lẻ. Một point đã quá hạn có thể vẫn query được cho tới khi toàn bộ shard group chứa nó nằm ngoài thời hạn và retention service xóa shard group. Vì vậy, không yêu cầu disk usage giảm ngay khi đồng hồ vừa vượt retention. <sup>[9]</sup>

Test theo các bước:

1. Ghi một điểm có timestamp nằm trong cửa sổ một giờ.
2. Ghi một điểm có timestamp đã quá hạn vào measurement riêng.
3. Query cả hai và ghi lại kết quả ngay sau write.
4. Chờ retention enforcement chạy và shard group cũ hết hạn.
5. Query lại, xác nhận shard group đã bị xóa và điểm quá hạn không còn trả về.
6. Xác nhận điểm mới trong cửa sổ retention vẫn tồn tại.

Nếu cần kiểm thử xóa thủ công, dùng bucket test và khoảng thời gian tường minh:

```bash
influx delete \
  --bucket st010-retention \
  --start '2026-12-01T00:00:00Z' \
  --stop '2026-12-02T00:00:00Z' \
  --predicate '_measurement="retention_probe" AND test_run="st010"'
```

Không bỏ predicate nếu mục tiêu chỉ là xóa một measurement/tag set: không có predicate sẽ xóa mọi điểm trong bucket thuộc khoảng thời gian đã chỉ định. <sup>[10]</sup>

### 4.4. Backup và full restore v2

InfluxDB OSS 2.x dùng CLI `influx backup` và `influx restore` để sao lưu dữ liệu cùng metadata. Backup vào thư mục riêng:

```bash
influx backup /backup/st010-v2 \
  --host http://localhost:8086 \
  -t "$OPERATOR_TOKEN"
```

Để thử restore, dùng một instance 2.x dùng một lần. Với full restore, token operator trên target phải khớp token operator của source để các bước restore metadata và data tiếp tục xác thực được:

```bash
influx restore --full \
  --operator-token "$OPERATOR_TOKEN" \
  /backup/st010-v2
```

Nếu backup được tạo từ InfluxDB 2.9.0 trở lên với token hashing, full restore cần CLI v2.8.0+ và cờ `--operator-token`. Từ 2.9.0 token hashing bật mặc định; raw token cũ không thể lấy lại từ hash, nên phải lưu operator token cần cho restore trước lần khởi động upgrade đầu tiên. Không chạy full restore vào instance đang phục vụ người dùng: thao tác này thay thế metadata của target. <sup>[11], [12]</sup>

Sau restore, kiểm tra bucket/org, retention, authorization, task/dashboard cần thiết và dữ liệu sentinel. Nếu test restore bucket riêng thay vì full restore, dùng tùy chọn đổi tên bucket để tránh ghi đè bucket đã tồn tại; không giả định restore sẽ merge vào bucket hiện hữu.

## 5. Kiểm thử phân quyền và retention trên InfluxDB 3 Core

### 5.1. Xác nhận token authentication

InfluxDB 3 Core bật authorization mặc định. CLI và HTTP API cần token hợp lệ; admin token có toàn quyền. Token operator đầu tiên có tên `_admin` và không thể xóa như token thường. <sup>[3], [13]</sup>

Trong instance Core test:

```bash
influxdb3 create token --admin
```

Lưu raw token ngay khi được trả về. Test ba trường hợp:

- Không có token: thao tác CLI/API yêu cầu authorization phải bị từ chối.
- Token không hợp lệ hoặc token đã bị revoke: request bị từ chối.
- Admin token hợp lệ: có thể tạo database, ghi/đọc dữ liệu và gọi thao tác quản trị được hỗ trợ.

CLI InfluxDB 3 Core hiện công bố lệnh tạo token với tùy chọn admin; không áp dụng cú pháp resource-token theo database của Enterprise vào Core. Nếu bài test yêu cầu quyền đọc/ghi tách biệt, phải chọn edition hỗ trợ resource token hoặc thiết kế test phù hợp với capability thực tế của Core release đang chạy. <sup>[13]</sup>

### 5.2. Kiểm thử database retention

InfluxDB 3 Core đặt retention ở cấp database. Tạo database test với retention một giờ:

```bash
influxdb3 create database \
  --retention-period 1h \
  system_test_2026
```

Các quy tắc quan trọng:

- Retention mặc định là vô hạn; dùng `none` để biểu thị không hết hạn.
- Đơn vị được hỗ trợ gồm `h`, `d`, `w`, `mo` và `y`; không dùng phút/giây.
- Thời hạn thực tế tối thiểu là một giờ.
- Retention period của database trong Core chỉ đặt khi tạo database, không thể sửa sau đó.
- Giá trị `0h` hoặc `0d` làm toàn bộ dữ liệu bị lọc khỏi query tại thời điểm kiểm tra; không có nghĩa vô hạn như v1/v2.

Các điểm quá hạn bị lọc khỏi query ngay ở query time, nhưng file vật lý có thể còn trong object storage cho tới khi retention enforcement dọn. Kiểm tra riêng kết quả query và dung lượng/object listing; hai tín hiệu không nhất thiết đổi cùng lúc. <sup>[14]</sup>

Để test thay đổi retention trong Core, không cố gọi API update database. Tạo database test thứ hai với duration khác, hoặc tạo database mới rồi migrate fixture sang database mới. Đây là expected behavior, không phải lỗi permission. <sup>[14]</sup>

### 5.3. Kiểm thử backup/restore Core

InfluxDB 3 Core không có lệnh backup/restore tích hợp. Dữ liệu và metadata được lưu trong object storage; backup là quy trình copy object theo thứ tự. Không dùng memory object store cho bài test phục hồi vì dữ liệu trong đó không bền vững. <sup>[15]</sup>

Với filesystem object store, dùng một data directory và node ID dành riêng cho test. Khi backup, thực hiện trong downtime hoặc thời điểm tải thấp và copy theo thứ tự:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Khi restore, dừng server và khôi phục theo thứ tự:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Restore ghi đè dữ liệu đích. Vì vậy, xác nhận đúng object-store prefix, node ID, backup date và checksum/manifest trước khi bắt đầu. Sau khi khởi động lại instance test, query sentinel, kiểm tra schema/table và xác minh min/max timestamp. Không dùng chung object-store prefix với node đang phục vụ dữ liệu khác. <sup>[15]</sup>

## 6. Kiểm thử phân quyền, retention và phục hồi trên InfluxDB 3 Enterprise

### 6.1. Kiểm thử resource token theo database

InfluxDB 3 Enterprise hỗ trợ database/resource token có quyền đọc và ghi theo resource. Tạo token chỉ đọc cho database test:

```bash
influxdb3 create token \
  --permission "db:system_test_2026:read" \
  --name "qa-read-st010" \
  --token "$ADMIN_TOKEN"
```

Tạo token chỉ ghi:

```bash
influxdb3 create token \
  --permission "db:system_test_2026:write" \
  --name "qa-write-st010" \
  --token "$ADMIN_TOKEN"
```

Xác minh read token query được database test nhưng không write được; write token ghi được nhưng không query được; token database A không truy cập database B. Raw token chỉ hiển thị khi tạo; lưu vào secret store của test và revoke sau khi hoàn tất. <sup>[16]</sup>

### 6.2. Kiểm thử RBAC multi-user trong Enterprise 3.12+

Multi-user authentication và RBAC được hỗ trợ chính thức từ Enterprise 3.12 nhưng tắt mặc định. Bật trong instance test bằng `--user-auth-type basic` hoặc `--user-auth-type oauth`; với basic sign-in cần JWT signing key ở định dạng PKCS#1. Các workflow token `apiv3_` hiện có không bị thay đổi bởi việc bật RBAC. <sup>[4]</sup>

Tạo các user test và gán role tích hợp:

| Role | Hành động được phép | Hành động phải bị từ chối |
| --- | --- | --- |
| Admin | Toàn quyền; quản lý user, role, token và database | Không có giới hạn theo built-in role |
| Auditor | Liệt kê/mô tả database; đọc metadata token, user và role | Không query data, không write data |
| Member | Query/write data; tạo database; tạo/đọc/xóa token; đọc user/role | Không xóa database; không quản lý user, role hoặc admin token |

Auditor và Member không truy cập được system endpoints như health, metrics, ping, ready và không query được database `_internal`. Vì vậy, test Auditor chỉ dùng list/describe metadata, không dùng SELECT dữ liệu làm positive test. <sup>[3]</sup>

Kiểm thử thêm:

- User không có session/JWT hợp lệ phải bị từ chối.
- Auditor query/write dữ liệu phải bị từ chối.
- Member tạo database và query/write dữ liệu được phép; thử delete database và thao tác quản trị user/role phải bị từ chối.
- Admin thực hiện được thao tác quản trị trong instance test.
- Kiểm tra riêng token `apiv3_` trước và sau khi bật RBAC để xác nhận workflow token không bị nhầm với JWT sign-in.

Một giới hạn cần đưa vào security test: người có quyền tạo resource token có thể tạo token có database scope rộng hơn role database của chính họ. Không cấp quyền tạo token cho user không đáng tin cậy; test negative/positive này chỉ thực hiện trên instance cô lập và ghi lại như một giới hạn của mô hình. <sup>[3]</sup>

### 6.3. Kiểm thử retention database và table

Enterprise hỗ trợ retention ở cấp database và table. Table retention ghi đè database retention cho riêng table đó. Retention được áp dụng tại query time; điểm quá hạn không còn xuất hiện trong query dù Parquet file có thể còn tồn tại cho tới khi retention enforcement và compaction dọn xong. <sup>[17]</sup>

Kịch bản minh họa:

```bash
# Database mặc định 90 ngày
influxdb3 create database --retention-period 90d system_test_2026

# Table metrics chỉ giữ 7 ngày
influxdb3 create table \
  --database system_test_2026 \
  --tags sensor_id \
  --retention-period 7d \
  metrics
```

Kiểm tra:

- Điểm quá 7 ngày trong table `metrics` không còn được trả về.
- Table không khai báo retention dùng thời hạn database 90 ngày.
- Thay đổi database retention có hiệu lực cho các table kế thừa database policy.
- Table có retention riêng vẫn giữ policy đó khi database retention đổi.

Enterprise cho phép cập nhật database retention sau khi tạo, nhưng không hỗ trợ cập nhật table retention sau khi tạo table. Đơn vị duration hỗ trợ gồm h, d, w, mo, y; không dùng m hoặc s. Giá trị 0h/0d có nghĩa dữ liệu bị lọc ngay ở query time, khác với v1/v2 nơi zero duration là vô hạn. <sup>[17]</sup>

### 6.4. Kiểm thử backup/restore Enterprise

Chọn quy trình theo storage engine thực tế, không chỉ theo image tag:

| Storage engine | Quy trình |
| --- | --- |
| Upgraded storage engine | Dùng built-in backup/restore CLI/API; cần node có compaction và admin/operator token |
| Parquet engine legacy | Dùng manual object-storage procedure theo đúng thứ tự file của Enterprise |

Trên upgraded storage engine, backup/restore cần được bật bằng cấu hình/flag storage engine tương ứng và phải chạy trên compactor node (bao gồm node mode=all). Endpoint backup/restore chạy bất đồng bộ; poll trạng thái cho tới khi completed/failed. Chỉ một restore có thể chạy trên toàn cluster tại một thời điểm. <sup>[18]</sup>

Ví dụ bắt đầu backup trên instance Enterprise test:

```bash
influxdb3 create backup \
  --name st010-baseline \
  --token "$ADMIN_TOKEN"

influxdb3 status backup \
  --name st010-baseline \
  --token "$ADMIN_TOKEN"
```

Chỉ chạy lệnh trên khi đã xác nhận instance dùng upgraded storage engine và node đích có compaction. Nếu API trả 503, kiểm tra node role/engine trước khi coi đó là lỗi quyền. Với cluster còn dùng Parquet engine legacy (khởi tạo từ 3.10 trở xuống và chưa nâng cấp storage engine), thực hiện manual backup/restore object storage theo hướng dẫn Enterprise, không áp dụng thứ tự Core một cách máy móc. <sup>[18], [19]</sup>

Sau restore, xác minh dữ liệu sentinel, schema/catalog, retention policy, trạng thái node và quyền truy cập. Tạo hoặc xác minh lại secret/token theo quy trình riêng; không giả định mọi credential bên ngoài object store đã được khôi phục.

## 7. Kịch bản kiểm thử hệ thống end-to-end

### 7.1. Bộ test case có mã định danh

| ID | Thế hệ | Tiền điều kiện | Thao tác | Điều kiện PASS |
| --- | --- | --- | --- | --- |
| AUTH-01 | Tất cả | Authentication bật | Gọi API không token | Request bị từ chối |
| AUTH-02 | Tất cả | Có token hợp lệ | Query/ghi trong scope | Hành động được phép thành công |
| AUTH-03 | v1/v2/v3 Enterprise | Reader hoặc read token | Thử write | Bị từ chối |
| AUTH-04 | v1/v2/v3 Enterprise | Writer hoặc write token | Thử query | Bị từ chối |
| AUTH-05 | v2/v3 Enterprise | Token scope database/bucket A | Truy cập resource B | Bị từ chối |
| AUTH-06 | v3 Enterprise | User Auditor/Member | Gọi thao tác ngoài role | Bị từ chối theo role matrix |
| AUTH-07 | v2/v3 | Token test đã revoke | Gửi request mới | Bị từ chối |
| RET-01 | v1/v2 | RP/bucket 1h | Ghi điểm trong hạn và ngoài hạn | Trước cleanup, kết quả phản ánh shard-group enforcement; sau cleanup, shard quá hạn biến mất |
| RET-02 | v3 Core | Database retention 1h | Query điểm cũ hơn cutoff | Điểm quá hạn bị lọc tại query time |
| RET-03 | v3 Enterprise | DB 90d, table 7d | Query dữ liệu table và table khác | Table policy ghi đè DB policy |
| RET-04 | v3 Core | Database đã tạo retention | Thử update retention | Không hỗ trợ update; test ghi nhận expected limitation |
| RET-05 | v3 Enterprise | Database/table có retention | Update DB retention | DB policy đổi; table override giữ nguyên |
| BAK-01 | v1/v2/v3 | Fixture baseline ổn định | Tạo backup | Backup có thể đọc và có manifest/metadata cần thiết |
| RST-01 | v1/v2/v3 | Backup đã xác minh | Restore vào target cô lập | Dữ liệu và metadata mục tiêu được khôi phục |
| RST-02 | v1/v2/v3 | Restore hoàn tất | Query sentinel và đo RTO/RPO | Giá trị khớp baseline trong giới hạn mục tiêu |
| RST-03 | v3 Enterprise | Engine upgraded và compactor node | Backup/restore bất đồng bộ | Status chuyển completed; dữ liệu được xác minh |

Không bắt buộc mọi test case áp dụng cho mọi edition. Ví dụ, Core không có RBAC multi-user của Enterprise và CLI Core chỉ công bố admin-token flow; test cần read/write resource token phải chạy trên edition hỗ trợ resource token. Ghi rõ N/A kèm lý do thay vì đánh dấu PASS.

### 7.2. Thứ tự chạy một vòng kiểm thử

1. Tạo instance test và xác minh version/edition, authentication và object store.
2. Tạo database/bucket có prefix test; tạo user/token theo đúng mô hình quyền của generation.
3. Nạp fixture và xác minh query admin trả đúng số điểm, timestamp và giá trị sentinel.
4. Chạy positive authorization trước, rồi negative authorization để tránh nhầm lỗi fixture với lỗi quyền.
5. Tạo retention policy/database/table riêng, ghi điểm ở hai phía của cutoff và quan sát query/physical cleanup.
6. Chụp baseline backup khi write path đã ổn định; lưu thời điểm và manifest.
7. Thực hiện restore vào instance/namespace khác; không restore đè instance nguồn.
8. Chạy lại query sentinel, kiểm tra metadata và phân quyền, đo RPO/RTO.
9. Thu hồi token/user test và dọn tài nguyên sau khi đã lưu artefact bằng chứng.

### 7.3. Xác minh kết quả sau restore

Trước backup, ghi một baseline có thể tái tạo:

| Thuộc tính | Cách ghi nhận |
| --- | --- |
| Database/bucket/table | Tên và ID, nếu có |
| Số điểm | COUNT hoặc phép đếm phù hợp với query language/engine |
| Min/max timestamp | Giá trị UTC nhỏ nhất và lớn nhất |
| Sentinel | Một vài tổ hợp tag/field có giá trị đã biết |
| Retention | RP duration, bucket retention hoặc database/table retention |
| Metadata | Schema/table, measurement, bucket/org và cấu hình cần cho ứng dụng |
| Backup | Timestamp, version, edition, engine, node/cluster ID, checksum/manifest |

Sau restore, chạy cùng truy vấn và so sánh:

- số điểm và các giá trị sentinel;
- min/max timestamp và tag set;
- measurement/table/schema;
- retention policy/database retention còn đúng;
- query của reader và write của writer vẫn tuân thủ scope;
- ứng dụng/Telegraf có thể kết nối lại bằng credential được cấp cho target test.

Một bản restore chỉ được đánh dấu PASS khi có cả bằng chứng đọc dữ liệu và kiểm tra metadata. Nếu backup không bao gồm một phần trạng thái (ví dụ WAL/cache bị bỏ qua ở v1, hoặc secret nằm ngoài object storage), ghi rõ phần đó và đánh giá ảnh hưởng đến RPO.

### 7.4. Đo RPO và RTO

- **RPO thực tế:** lấy timestamp mới nhất của điểm nguồn đã được xác nhận ghi bền vững trước backup, so với timestamp mới nhất khôi phục được. Ghi chênh lệch theo giây/phút.
- **RTO thực tế:** đo từ lúc bắt đầu thao tác restore đến khi instance test sẵn sàng nhận query và truy vấn sentinel thành công.
- Đo riêng thời gian chờ retention enforcement/compaction; không tính thời gian xóa vật lý vào RTO restore nếu mục tiêu nghiệp vụ chỉ yêu cầu dữ liệu query được.
- Lặp lại ít nhất một lần với cùng dung lượng và cùng cách triển khai để phát hiện biến động lớn.

Không suy ra RPO bằng timestamp của file backup; hãy xác minh điểm dữ liệu thực tế sau restore. Với v1 backup utility bỏ qua WAL và in-memory cache, do đó cần hiểu rõ dữ liệu nào đã flush. Với v3 Core, copy object storage lúc tải cao có nguy cơ tạo backup không nhất quán; ưu tiên downtime hoặc thời điểm tải thấp và đúng thứ tự copy. <sup>[6], [15]</sup>

## 8. Diễn giải khác biệt retention giữa các thế hệ

| Thế hệ | Đơn vị quản lý | Khi nào dữ liệu không còn query được? | Khi nào file/shard được xóa vật lý? | Khả năng đổi retention |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x | Retention policy trong database | Sau khi shard group hết hạn và retention enforcement xử lý | Theo vòng đời shard group | Có thể ALTER retention policy |
| InfluxDB 2.x | Bucket retention | Khi shard group hết hạn và retention service xóa | Theo chu kỳ retention service; data có thể còn queryable trước đó | Có thể cập nhật bucket retention |
| InfluxDB 3 Core | Database retention | Bị lọc tại query time khi vượt retention | Retention enforcement xóa storage sau đó | Chỉ đặt khi tạo database |
| InfluxDB 3 Enterprise | Database và table retention | Bị lọc tại query time; table policy ghi đè DB policy | Retention enforcement/compaction xóa file sau đó | Có thể update DB retention; table retention không đổi sau tạo |

### 8.1. Không dùng cùng một assertion cho mọi engine

Với v1/v2, retention service làm việc trên shard group. Một điểm cũ có thể vẫn xuất hiện cho tới khi cả shard group nằm ngoài thời hạn và được xóa. Assertion nên kiểm tra trạng thái trước/sau khi enforcement chạy, không chỉ chờ đồng hồ vượt đúng cutoff.

Với v3, query-time retention filter bảo đảm điểm quá hạn không xuất hiện trong kết quả ngay cả khi file vật lý còn trong object store. Do đó:

- Query không trả điểm quá hạn: PASS cho enforcement logic.
- File/object còn tồn tại ngay sau cutoff: chưa đủ bằng chứng FAIL.
- File/object được dọn sau retention enforcement/compaction: PASS cho physical cleanup.

Đặc biệt, `0d` của v1/v2 biểu thị retention vô hạn; `0h`/`0d` ở v3 làm dữ liệu bị lọc ngay tại query time. Tránh dùng zero duration trong test thường quy; chỉ kiểm thử semantics này trong database test có thể xóa. <sup>[5], [7], [9], [14], [17]</sup>

## 9. Bằng chứng, teardown và tiêu chí hoàn tất

### 9.1. Gói bằng chứng

Mỗi lần chạy lưu:

- test run ID, ngày giờ UTC, người chạy và commit/version của test script;
- server version, edition, storage engine, config auth/retention và topology;
- command/API request đã redaction, response code/body và server log liên quan;
- user/role/token name và permission scope (không lưu raw secret);
- backup manifest/checksum, restore status, RPO/RTO và query đối chiếu;
- danh sách test PASS/FAIL/N/A, nguyên nhân và issue cần theo dõi.

Không lưu raw token/password, private key, license key hoặc response chứa secret vào artefact CI. Nếu cần chứng minh token identity, lưu token name/ID và permission metadata, không lưu token string.

### 9.2. Teardown an toàn

Chỉ dọn tài nguyên sau khi:

1. đã lưu đủ bằng chứng và backup artefact cần giữ;
2. xác nhận endpoint hiện tại là instance test;
3. xác nhận tên database/bucket/table có prefix test;
4. thu hồi token/user thử nghiệm để tránh quyền tồn tại ngoài thời gian kiểm thử;
5. dọn database/bucket và object-store prefix thử nghiệm theo runbook của đúng generation.

Không xóa backup baseline trước khi reviewer xác nhận restore drill đã hoàn tất. Với v3 Core/Enterprise, không xóa thủ công object-store prefix khi node còn chạy hoặc khi chưa xác định node ID/cluster ID.

### 9.3. Tiêu chí PASS tổng thể

Một vòng kiểm thử hoàn tất khi:

- Authentication được bật và request không xác thực bị từ chối.
- Reader/writer/admin hoặc token/role có đúng quyền theo generation.
- Negative authorization test không thể đọc/ghi/quản trị vượt scope.
- Retention boundary được xác minh theo đúng semantics query-time/shard-group.
- Physical cleanup được quan sát hoặc ghi rõ thời gian chờ enforcement.
- Backup được kiểm tra tính toàn vẹn và restore sang môi trường cô lập thành công.
- Dữ liệu sentinel, metadata, retention và quyền truy cập sau restore được đối chiếu.
- RPO/RTO đo được và nằm trong mục tiêu của bài test.
- Raw secrets không xuất hiện trong log hoặc artefact; tài nguyên test được thu hồi/dọn an toàn.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1.x authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): authentication mặc định, admin và quyền READ/WRITE theo database.
2. [InfluxDB OSS 2.x manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/): operator, All Access và Read/Write token theo bucket; token hashing.
3. [InfluxDB 3 Enterprise RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): Admin, Auditor, Member và giới hạn truy cập.
4. [Manage users and authentication in InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/): RBAC 3.12, basic/OAuth và JWT.
5. [InfluxDB 1.x retention policy management](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/): CREATE/ALTER/DROP RETENTION POLICY, duration và shard group.
6. [InfluxDB 1.x backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy format, RPC, WAL/cache caveat và restore.
7. [InfluxDB OSS 2.x bucket retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/): bucket retention và shard-group deletion.
8. [InfluxDB 2.x create authorization token](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/): read/write bucket permissions.
9. [InfluxDB 2.x delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/): delete predicate và time range.
10. [InfluxDB 2.x delete API](https://docs.influxdata.com/influxdb/v2/api/delete/): DELETE endpoint và predicate.
11. [InfluxDB 2.x backup](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): backup dữ liệu/metadata và token hashing 2.9+.
12. [InfluxDB 2.x restore](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): full restore, operator token và new-bucket behavior.
13. [InfluxDB 3 Core admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator/admin token và auth.
14. [InfluxDB 3 Core retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): query-time filtering, duration và retention immutability.
15. [InfluxDB 3 Core backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-storage backup/restore order.
16. [InfluxDB 3 Enterprise resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/): database token read/write scope.
17. [InfluxDB 3 Enterprise retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/): database/table retention, precedence và physical cleanup.
18. [InfluxDB 3 Enterprise backup/restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): upgraded storage engine, compactor node và admin token.
19. [InfluxDB 3 Enterprise backup and restore guide](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine và Parquet legacy procedure.
20. [InfluxDB 3 Core authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, token subject, action, permission và resource.

**Ghi nhớ:** Kiểm thử phân quyền phải có cả positive và negative cases; retention phải phân biệt thời điểm dữ liệu bị lọc khỏi query với thời điểm shard/file được xóa vật lý; restore chỉ được coi là thành công sau khi dữ liệu, metadata, quyền và RPO/RTO đã được xác minh trong môi trường cô lập.
