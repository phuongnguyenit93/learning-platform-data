# Xử lý sự cố cơ bản: thiếu quyền, sai cấu hình, hết dung lượng và chờ khóa

Một ứng dụng đột nhiên không đọc được bảng khách hàng. Một dịch vụ không kết nối được database sau khi triển khai cấu hình mới. Một lệnh ghi thất bại vì ổ đĩa đầy. Một câu UPDATE đứng chờ rất lâu dù CPU không cao. Đây là những tình huống vận hành phổ biến; chúng thường có nguyên nhân khác nhau nhưng biểu hiện ban đầu khá giống nhau: ứng dụng báo lỗi, request chậm hoặc thao tác không hoàn tất.

Xử lý sự cố cơ sở dữ liệu cần đi theo bằng chứng. Trước hết xác định phạm vi ảnh hưởng và thông báo lỗi chính xác; sau đó kiểm tra quyền, cấu hình, tài nguyên hoặc khóa tương ứng; cuối cùng khắc phục nguyên nhân, xác minh phục hồi và ghi nhận bài học. Những thao tác như cấp SUPERUSER, xóa file dữ liệu, khởi động lại database hoặc kết thúc session tùy tiện có thể làm sự cố nặng hơn.

Bài thuộc chương **Vận hành cơ bản** của module **DATABASE_FUNDAMENTALS**. Ví dụ tập trung vào PostgreSQL và hệ điều hành máy chủ; các nguyên tắc chẩn đoán có thể áp dụng cho nhiều hệ quản trị cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Thu thập thông tin cần thiết trước khi thay đổi hệ thống.
2. Nhận biết lỗi thiếu quyền và phân biệt quyền database, schema, bảng, sequence, function và row-level security.
3. Chẩn đoán lỗi kết nối do cấu hình, xác thực, mạng hoặc cạn connection.
4. Kiểm tra tình trạng đầy ổ đĩa, tablespace, WAL, log và vùng lưu file tạm.
5. Phân biệt lock wait với deadlock và xác định session đang chặn.
6. Dùng các view hệ thống PostgreSQL để tìm bằng chứng.
7. Chọn biện pháp khắc phục có phạm vi nhỏ, có thể xác minh và có phương án quay lại.
8. Biết khi nào cần DBA hoặc người quản trị hệ điều hành can thiệp.
9. Thiết lập giám sát và thói quen phòng ngừa sự cố tái diễn.

## 2. Quy trình xử lý sự cố có hệ thống

Không nên bắt đầu bằng việc thử nhiều lệnh thay đổi cấu hình. Hãy dùng quy trình ngắn sau.

### 2.1. Xác định triệu chứng và phạm vi

Ghi lại:

- Thời điểm bắt đầu và múi giờ.
- Ứng dụng, môi trường, database, role và máy chủ bị ảnh hưởng.
- Một người dùng hay tất cả người dùng bị lỗi.
- Một bảng, một schema hay toàn bộ database.
- Chỉ đọc, chỉ ghi, kết nối hay mọi thao tác đều lỗi.
- Lỗi xuất hiện liên tục hay chỉ khi tải cao.
- Có triển khai, đổi mật khẩu, đổi quyền, thay cấu hình, tăng dữ liệu hoặc chạy batch gần thời điểm đó không.

Phạm vi giúp khoanh vùng. Nếu chỉ một role không đọc được một bảng, khả năng liên quan đến quyền cao hơn lỗi mạng. Nếu mọi client đều không kết nối được sau khi máy chủ khởi động lại, cần kiểm tra dịch vụ, listener và cấu hình.

### 2.2. Giữ lại thông báo lỗi nguyên văn

Thông báo lỗi thường chứa SQLSTATE (mã trạng thái SQL), tên đối tượng, role hoặc nguyên nhân hệ điều hành. Ví dụ:

| SQLSTATE | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| 42501 | insufficient_privilege | Quyền, role membership, RLS |
| 3D000 | invalid_catalog_name | Database được yêu cầu có tồn tại không |
| 28P01 | invalid_password | Mật khẩu/xác thực |
| 28000 | invalid_authorization_specification | Role hoặc cấu hình xác thực |
| 53300 | too_many_connections | Connection pool và giới hạn kết nối |
| 53100 | disk_full | Filesystem, tablespace, WAL hoặc file tạm |
| 53200 | out_of_memory | Bộ nhớ và truy vấn |
| 55P03 | lock_not_available | Lock không lấy được hoặc lock timeout |
| 40P01 | deadlock_detected | Chu trình chờ khóa |
| 57014 | query_canceled | Timeout, cancel hoặc hủy truy vấn |

Một SQLSTATE chỉ định hướng chẩn đoán, không phải lúc nào cũng xác định đầy đủ nguyên nhân. Đọc cả phần DETAIL, HINT, log máy chủ và ngữ cảnh câu lệnh.

### 2.3. Thu thập bằng chứng trước khi thay đổi

Trong PostgreSQL, bắt đầu bằng thông tin session:

```sql
SELECT
    version(),
    current_database(),
    session_user,
    current_user,
    current_setting('server_encoding') AS server_encoding,
    current_setting('TimeZone') AS timezone,
    current_setting('search_path') AS search_path;
```

Kiểm tra cấu hình và vị trí file:

```sql
SHOW config_file;
SHOW hba_file;
SHOW data_directory;
SHOW port;
SHOW listen_addresses;
SHOW max_connections;
```

Kiểm tra trạng thái máy chủ:

```sql
SELECT
    now() AS checked_at,
    pg_postmaster_start_time() AS server_started_at,
    pg_is_in_recovery() AS is_standby;
```

Ghi lại lệnh gây lỗi, thời gian, application name và PID nếu có. Tránh đưa mật khẩu, token hoặc dữ liệu khách hàng vào ticket/log chia sẻ.

### 2.4. Không khắc phục bằng cách mở rộng quyền hoặc xóa dữ liệu tùy tiện

Các cách làm nguy hiểm thường gặp:

- Cấp SUPERUSER cho tài khoản ứng dụng để “hết lỗi permission denied”.
- Mở quyền ALL cho PUBLIC.
- Xóa thủ công file trong thư mục dữ liệu hoặc pg_wal.
- Kết thúc mọi session đang hoạt động mà không xác định blocker.
- Restart database khi chưa kiểm tra transaction, replication và ảnh hưởng dịch vụ.
- Thay nhiều tham số cấu hình cùng lúc rồi không biết tham số nào giải quyết lỗi.

Hãy sửa đúng lớp gây lỗi, giới hạn đối tượng bị tác động và ghi lại thay đổi.

## 3. Chẩn đoán lỗi thiếu quyền

### 3.1. Phân biệt các lớp quyền

Trong PostgreSQL, quyền được áp dụng trên nhiều loại đối tượng. Có quyền ở một lớp không đồng nghĩa có quyền ở lớp khác.

| Đối tượng | Quyền thường gặp | Ví dụ lỗi |
|---|---|---|
| Database | CONNECT, CREATE, TEMPORARY | Không kết nối được database hoặc không tạo được schema |
| Schema | USAGE, CREATE | Không truy cập được tên bảng trong schema |
| Table/View | SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER | permission denied for table |
| Column | SELECT, INSERT, UPDATE trên cột | Chỉ một số cột bị từ chối |
| Sequence | USAGE, SELECT, UPDATE | Lỗi khi lấy giá trị sequence |
| Function/Procedure | EXECUTE | Không gọi được hàm |
| Large object | Quyền đọc/ghi large object | Không đọc hoặc ghi được nội dung |
| Row-level security | Policy theo hàng | Truy vấn chạy nhưng không thấy hàng hoặc bị từ chối khi ghi |

Ngoài quyền trên object, role có thể cần membership trong role khác; role cũng có thể bị giới hạn bởi thuộc tính hoặc chính sách xác thực.

### 3.2. Kiểm tra role hiện tại

Trong psql:

```text
\conninfo
\du+
```

SQL để xem role đang sử dụng:

```sql
SELECT
    session_user,
    current_user,
    current_role,
    current_database();
```

`session_user` là login ban đầu; `current_user` là danh tính đang được dùng để kiểm tra quyền. Chúng có thể khác nhau sau `SET ROLE` hoặc trong hàm `SECURITY DEFINER`.

Kiểm tra role có phải superuser hoặc có thuộc tính đặc biệt:

```sql
SELECT
    rolname,
    rolsuper,
    rolinherit,
    rolcreatedb,
    rolcreaterole,
    rolcanlogin
FROM pg_roles
WHERE rolname IN ('app_reader', 'app_writer');
```

Không cấp các thuộc tính quản trị chỉ để giải quyết một lỗi đọc/ghi cụ thể.

### 3.3. Kiểm tra quyền database và schema

Một role có quyền SELECT trên bảng vẫn có thể thiếu USAGE trên schema hoặc CONNECT trên database.

Kiểm tra bằng hàm quyền:

```sql
SELECT
    has_database_privilege('app_reader', current_database(), 'CONNECT')
        AS can_connect,
    has_schema_privilege('app_reader', 'public', 'USAGE')
        AS can_use_public_schema;
```

Cấp quyền tối thiểu nếu đúng là nguyên nhân và người quản trị dữ liệu đã phê duyệt:

```sql
GRANT CONNECT ON DATABASE appdb TO app_reader;
GRANT USAGE ON SCHEMA reporting TO app_reader;
```

USAGE trên schema cho phép phân giải và truy cập tên object trong schema khi các quyền object tương ứng cũng có. Nó không tự cấp SELECT trên mọi bảng.

### 3.4. Kiểm tra quyền bảng

Có thể xem quyền trong psql:

```text
\dp reporting.*
```

Hoặc kiểm tra trực tiếp:

```sql
SELECT
    has_table_privilege('app_reader', 'reporting.monthly_sales', 'SELECT')
        AS can_select,
    has_table_privilege('app_writer', 'reporting.monthly_sales', 'INSERT')
        AS can_insert,
    has_table_privilege('app_writer', 'reporting.monthly_sales', 'UPDATE')
        AS can_update;
```

Ví dụ cấp quyền đọc một bảng:

```sql
GRANT SELECT ON TABLE reporting.monthly_sales TO app_reader;
```

Ví dụ role ứng dụng chỉ được đọc một số bảng báo cáo:

```sql
GRANT USAGE ON SCHEMA reporting TO app_reader;
GRANT SELECT ON TABLE
    reporting.monthly_sales,
    reporting.monthly_targets
TO app_reader;
```

Không dùng GRANT ALL ON ALL TABLES IN SCHEMA ... TO PUBLIC như cách sửa mặc định. Quyền nên được cấp cho role phù hợp, đúng schema và đúng hành động.

### 3.5. Lỗi sequence khi INSERT

Với cột dùng sequence kiểu SERIAL, ứng dụng có thể có quyền INSERT trên bảng nhưng vẫn thiếu quyền dùng sequence. Khi đó câu INSERT không chỉ rõ ID có thể thất bại lúc gọi nextval.

Kiểm tra:

```sql
SELECT has_sequence_privilege(
    'app_writer',
    'reporting.orders_order_id_seq',
    'USAGE'
) AS can_use_sequence;
```

Nếu đúng là thiếu quyền, DBA có thể cấp quyền tối thiểu:

```sql
GRANT USAGE ON SEQUENCE reporting.orders_order_id_seq TO app_writer;
```

Tên sequence ở đây chỉ là ví dụ; hãy xác định tên thật bằng catalog hoặc lệnh mô tả trong psql. Cột IDENTITY có thể có quy tắc quyền khác khi hệ thống tự sinh giá trị; không cấp quyền sequence rộng mà chưa kiểm tra cách ứng dụng ghi.

### 3.6. Quyền mặc định cho object được tạo trong tương lai

GRANT SELECT ON ALL TABLES IN SCHEMA chỉ áp dụng cho các bảng đang tồn tại tại thời điểm chạy. Nó không tự cấp quyền cho bảng tạo sau này.

Có thể đặt default privileges cho object do một role cụ thể tạo:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE report_owner
IN SCHEMA reporting
GRANT SELECT ON TABLES TO app_reader;
```

Lệnh này chỉ áp dụng cho object tương lai do report_owner tạo trong schema reporting, và không sửa quyền của object đã tồn tại. Nếu bảng được tạo bởi một owner khác, cần cấu hình default privileges cho owner đó.

### 3.7. Role membership và quyền kế thừa

Một role có thể nhận quyền thông qua membership. Kiểm tra trong psql bằng \du+ và các view/catalog về membership; chú ý thuộc tính INHERIT và tùy chọn membership theo phiên bản PostgreSQL.

Nếu một tài khoản không nhận quyền như mong đợi:

- Xác minh login role thực tế.
- Kiểm tra membership trong role cấp quyền.
- Kiểm tra có SET ROLE hoặc RESET ROLE không.
- Xác minh session đã kết nối lại sau thay đổi membership nếu cần.
- Kiểm tra quyền bị thu hồi ở object cụ thể hoặc role có bị NOINHERIT.

Không nên thêm role quản trị chỉ để tránh tìm hiểu membership đang có.

### 3.8. Row-Level Security (RLS)

Row-Level Security giới hạn hàng mà role có thể đọc hoặc thay đổi. Khi RLS bật, role có SELECT trên bảng vẫn có thể không thấy một số hàng vì policy.

Kiểm tra trạng thái RLS:

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS rls_forced
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'sales'
  AND c.relname = 'orders';
```

Xem policy:

```text
\d+ sales.orders
```

```sql
SELECT *
FROM pg_policies
WHERE schemaname = 'sales'
  AND tablename = 'orders';
```

Policy có thể dùng USING để xác định hàng được nhìn thấy hoặc mục tiêu UPDATE/DELETE, và WITH CHECK để xác định hàng được phép INSERT/UPDATE. Table owner thường có thể bypass RLS trừ khi bật FORCE ROW LEVEL SECURITY; superuser và role có thuộc tính BYPASSRLS có thể bỏ qua RLS. Vì vậy, cần kiểm tra đúng role thực thi và policy thực tế.

Không tắt RLS chỉ để “làm cho truy vấn trả dữ liệu”. Hãy xác định tenant/user context và sửa policy hoặc cách truyền context theo đúng mô hình bảo mật.

### 3.9. Search path và object trùng tên

Một truy vấn gọi SELECT * FROM orders có thể tìm bảng trong schema khác với dự kiến do search_path. Đây có thể là lỗi cấu hình hoặc rủi ro bảo mật.

Kiểm tra:

```sql
SHOW search_path;

SELECT current_schemas(true);
```

Dùng tên schema rõ ràng khi chẩn đoán:

```sql
SELECT *
FROM sales.orders
LIMIT 5;
```

Nếu truy vấn qualified chạy được nhưng truy vấn không qualified thất bại hoặc trả dữ liệu khác, kiểm tra search_path, quyền USAGE và object trùng tên. Không thêm schema không tin cậy vào search_path của role đặc quyền.

## 4. Chẩn đoán lỗi cấu hình và kết nối

Một lỗi kết nối có thể xảy ra trước khi database nhận được câu SQL. Khi đó, GRANT quyền trên bảng không giải quyết được vấn đề.

### 4.1. Phân biệt thông báo kết nối

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Connection refused | Không có listener, sai port hoặc firewall từ chối | Dịch vụ, port, listen_addresses |
| Connection timed out | Đường mạng, firewall drop, DNS hoặc host sai | DNS, route, firewall, địa chỉ |
| No route to host | Mạng hoặc route không tới máy chủ | Network route và trạng thái host |
| No pg_hba.conf entry | Không có rule phù hợp cho client/database/role/SSL | pg_hba.conf và thứ tự rule |
| Password authentication failed | Sai password, sai role hoặc phương thức auth | Secret, role, auth method |
| Database does not exist | Sai tên database hoặc môi trường | Connection string |
| Role does not exist | Sai username hoặc role chưa được tạo | Role catalog và cấu hình ứng dụng |
| Too many connections | Cạn slot kết nối hoặc pool mở quá nhiều | pg_stat_activity, pool, max_connections |
| SSL required / certificate error | Cấu hình TLS không khớp | sslmode, CA, cert, hostname |

### 4.2. Xác minh host, port, database và role

Từ máy chạy ứng dụng hoặc psql, kiểm tra khả năng sẵn sàng:

```text
pg_isready -h db.example.internal -p 5432 -d appdb -U app_reader
```

pg_isready cho biết server có phản hồi kết nối hay không; nó không chứng minh username/password và quyền truy cập ứng dụng đều đúng.

Thử kết nối bằng cùng host, port, database, role và SSL mode với ứng dụng. Không đưa mật khẩu trực tiếp vào command line hoặc ticket. Dùng secret manager hoặc cơ chế credential an toàn của môi trường.

### 4.3. Kiểm tra listener và port

Khi đã kết nối được bằng một session quản trị:

```sql
SHOW listen_addresses;
SHOW port;
SHOW ssl;
```

- listen_addresses xác định địa chỉ IP mà PostgreSQL lắng nghe.
- port xác định cổng.
- Thay đổi một số tham số như listen_addresses và port cần restart server.
- Mở port trên firewall không đủ nếu PostgreSQL không lắng nghe trên địa chỉ đó.
- Chỉ lắng nghe trên địa chỉ cần thiết; tránh mở database ra mọi interface nếu không có nhu cầu.

Kiểm tra từ máy chủ bằng công cụ hệ điều hành và kiểm tra từ client để phân biệt listener với firewall/network.

### 4.4. Kiểm tra pg_hba.conf

pg_hba.conf quyết định client nào được phép kết nối vào database nào, bằng phương thức xác thực nào. PostgreSQL dùng rule phù hợp đầu tiên; rule sau không được thử nếu rule trước đã khớp.

Xem file đang được dùng:

```sql
SHOW hba_file;
```

Trên các phiên bản hỗ trợ view này, có thể kiểm tra rule và lỗi parse:

```sql
SELECT
    line_number,
    type,
    database,
    user_name,
    address,
    auth_method,
    error
FROM pg_hba_file_rules
ORDER BY line_number;
```

Nếu error không NULL, cần sửa cú pháp hoặc giá trị không hợp lệ. Cần kiểm tra thứ tự rule, loại kết nối host/hostssl, CIDR client, database và role. Không thêm rule rộng như cho phép mọi host và mọi user chỉ để làm kết nối thành công.

Sau khi chỉnh pg_hba.conf, thường có thể reload cấu hình; xác minh log và thử kết nối mới. Session đã tồn tại không nhất thiết bị ngắt bởi thay đổi HBA.

### 4.5. Reload hay restart?

Không phải mọi cấu hình đều áp dụng giống nhau.

- Thay đổi có thể reload: thường gửi SIGHUP hoặc dùng SELECT pg_reload_conf(); sau khi lưu file.
- Thay đổi cần restart: tham số có context = postmaster hoặc cột pending_restart = true trong pg_settings thường yêu cầu khởi động lại.
- Một số tham số chỉ có hiệu lực cho session mới hoặc transaction mới.

Kiểm tra:

```sql
SELECT
    name,
    setting,
    unit,
    context,
    source,
    pending_restart
FROM pg_settings
WHERE name IN (
    'listen_addresses',
    'port',
    'max_connections',
    'shared_buffers',
    'work_mem',
    'statement_timeout'
)
ORDER BY name;
```

pg_reload_conf() cần quyền phù hợp. Sau reload, đọc log để xác nhận file đã được nạp; hàm trả true chỉ cho biết tín hiệu reload được gửi, không chứng minh mọi dòng cấu hình đều hợp lệ.

Không restart production chỉ vì một thay đổi cấu hình nhỏ khi chưa biết yêu cầu downtime, failover và ảnh hưởng connection.

### 4.6. Kiểm tra cấu hình ứng dụng và connection pool

Nếu psql kết nối được nhưng ứng dụng không kết nối:

- So sánh connection string thực tế với môi trường mong muốn.
- Kiểm tra host, port, database, username, SSL mode và CA certificate.
- Kiểm tra secret đã hết hạn hoặc được cập nhật ở một nơi nhưng chưa cập nhật nơi khác.
- Kiểm tra DNS cache và service discovery.
- Kiểm tra pool có giữ connection cũ sau đổi mật khẩu hoặc failover không.
- Kiểm tra giới hạn pool, idle timeout, connection lifetime và retry policy.
- Kiểm tra ứng dụng có dùng đúng database/schema/search_path không.

Tránh retry vô hạn khi database không sẵn sàng; retry dồn dập có thể làm quá tải hệ thống vừa phục hồi. Dùng backoff và giới hạn số lần thử.

### 4.7. Too many connections

Đếm connection theo trạng thái:

```sql
SELECT
    datname,
    usename,
    application_name,
    state,
    count(*) AS connection_count
FROM pg_stat_activity
GROUP BY datname, usename, application_name, state
ORDER BY connection_count DESC;
```

So sánh với giới hạn:

```sql
SHOW max_connections;

SELECT count(*) AS current_connections
FROM pg_stat_activity;
```

Cách xử lý thường là sửa pool size, đóng connection bị rò rỉ, giới hạn số worker hoặc dùng pooler phù hợp. Không tăng max_connections một cách tự động: mỗi connection tiêu thụ tài nguyên và tăng tải quản lý của server. Giữ slot dự phòng cho quản trị/replication theo phiên bản và cấu hình.

## 5. Chẩn đoán hết dung lượng

### 5.1. Dấu hiệu nhận biết

PostgreSQL có thể trả SQLSTATE 53100 hoặc thông báo hệ điều hành tương tự “No space left on device”. Một lệnh ghi, tạo index, sort hoặc ghi WAL có thể thất bại. Hệ thống cũng có thể ngừng nhận giao dịch mới hoặc không thể ghi log.

Không phải mọi trường hợp “disk full” đều ở cùng một filesystem. Cần xác định chính xác vùng đầy:

- Volume chứa data directory.
- Volume chứa pg_wal.
- Tablespace riêng.
- Vùng temporary file cho sort/hash.
- Filesystem lưu log PostgreSQL.
- Volume backup/archive.
- Hạn mức quota của user hoặc container.
- Inode cạn dù byte còn trống.

### 5.2. Kiểm tra ở hệ điều hành

Trên Linux:

```bash
df -h
df -i
du -xhd1 /var/lib/postgresql
```

- df -h xem dung lượng theo byte.
- df -i xem inode.
- du giúp tìm thư mục chiếm nhiều dung lượng; cần chạy với đường dẫn đúng và quyền phù hợp.

Trên Windows PowerShell:

```powershell
Get-Volume
Get-PSDrive -PSProvider FileSystem
```

Để kiểm tra thư mục log hoặc backup, dùng đường dẫn đã xác minh và công cụ quản lý dung lượng của hệ điều hành. Không xóa file chỉ vì tên hoặc ngày sửa đổi trông cũ.

### 5.3. Kiểm tra dung lượng database và tablespace

Trong PostgreSQL:

```sql
SELECT
    datname,
    pg_size_pretty(pg_database_size(datname)) AS database_size
FROM pg_database
ORDER BY pg_database_size(datname) DESC;
```

Xem tablespace:

```sql
SELECT
    spcname,
    pg_size_pretty(pg_tablespace_size(oid)) AS tablespace_size
FROM pg_tablespace
ORDER BY pg_tablespace_size(oid) DESC;
```

Kích thước database không cho biết chính xác filesystem nào đầy nếu data, WAL, log và tablespace nằm trên các volume khác nhau. Cần kết hợp SQL với công cụ hệ điều hành.

### 5.4. WAL tăng bất thường

Write-Ahead Log (WAL) là thành phần cần thiết cho crash recovery và replication. WAL có thể được giữ lại lâu hơn bình thường khi:

- Archive command thất bại và archive không theo kịp.
- Replication slot giữ lại WAL vì subscriber/consumer không tiến lên.
- Replica ngừng hoạt động hoặc lag lớn.
- Backup/replication workflow bị lỗi.
- Tải ghi tăng đột biến.

Kiểm tra trạng thái archive:

```sql
SELECT
    archived_count,
    failed_count,
    last_archived_wal,
    last_archived_time,
    last_failed_wal,
    last_failed_time
FROM pg_stat_archiver;
```

Kiểm tra replication slot:

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;
```

Một slot không hoạt động có thể giữ WAL cần thiết. Trước khi thay đổi hoặc xóa slot, phải xác định consumer, quy trình khôi phục và hậu quả replication. Xóa slot có thể khiến replica/consumer cần tạo lại hoặc đồng bộ lại dữ liệu.

**Không bao giờ xóa thủ công file trong pg_wal.** PostgreSQL quản lý vòng đời WAL; xóa file có thể làm hỏng khả năng khôi phục hoặc khiến server không khởi động được. Khắc phục archive/replication hoặc mở rộng dung lượng theo quy trình DBA.

### 5.5. Temporary files và truy vấn lớn

Sort, hash, materialize hoặc truy vấn lớn có thể ghi file tạm ra disk khi vượt memory budget. Có thể quan sát thống kê temp file theo database:

```sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written
FROM pg_stat_database
ORDER BY temp_bytes DESC;
```

Số liệu thống kê là tích lũy từ lần reset stats gần nhất, không phải dung lượng hiện đang chiếm trên đĩa. Kiểm tra log truy vấn chậm, kế hoạch thực thi và thư mục temp của hệ thống.

Không tăng work_mem đồng loạt để chữa disk full; work_mem được dùng theo operation và có thể nhân lên theo số sort/hash node và số session đồng thời.

### 5.6. Biện pháp khắc phục an toàn

Ưu tiên theo thứ tự:

1. Xác định volume hoặc quota thực sự đầy.
2. Dừng hoặc giới hạn job import/export không thiết yếu đang tạo thêm dữ liệu.
3. Kiểm tra log, backup, file staging và file tạm theo chính sách quản lý.
4. Dùng cơ chế log rotation/retention chính thức để dọn log đã hết hạn.
5. Chuyển backup/archive cũ sang storage được phê duyệt sau khi xác nhận bản sao hợp lệ.
6. Khắc phục archive hoặc replication consumer đang giữ WAL.
7. Mở rộng volume hoặc cấp thêm quota nếu cần.
8. Kiểm tra database có ghi trở lại được không và theo dõi dung lượng sau khắc phục.

Không xóa file trong data directory, thư mục base, pg_xact, pg_multixact, pg_wal hoặc tablespace bằng công cụ file thông thường. Không xóa backup duy nhất hoặc archive chưa được xác nhận.

### 5.7. VACUUM có giải phóng disk không?

VACUUM dọn các tuple đã chết để không gian có thể tái sử dụng bên trong relation. Nó thường không làm file relation nhỏ lại trên filesystem. VACUUM FULL có thể thu nhỏ file nhưng cần khóa mạnh, tạo bản sao mới và cần thêm dung lượng tạm; chạy khi ổ đĩa đang đầy có thể làm tình hình xấu hơn.

Không xem VACUUM FULL là nút “dọn disk” khẩn cấp. Cần đánh giá dung lượng còn lại, lock, thời gian, downtime và phương án DBA.

## 6. Chẩn đoán lock wait và deadlock

### 6.1. Lock là gì?

Database dùng lock để điều phối các transaction truy cập cùng dữ liệu hoặc object. Ví dụ:

- Một transaction UPDATE một hàng và giữ row lock đến khi commit/rollback.
- Transaction khác muốn UPDATE cùng hàng phải chờ.
- Một lệnh ALTER TABLE cần lock mạnh có thể chờ các transaction đang dùng bảng.
- Hai transaction giữ khóa theo thứ tự khác nhau có thể tạo deadlock.

Lock wait là tình trạng một thao tác đang chờ khóa do transaction khác giữ. Deadlock là chu trình chờ mà không transaction nào có thể tiến triển nếu không hủy một bên.

### 6.2. Lock wait khác deadlock

| Tình huống | Lock wait | Deadlock |
|---|---|---|
| Quan hệ chờ | Một transaction chờ blocker | Các transaction tạo thành chu trình |
| Có thể tự hết? | Có, khi blocker commit/rollback hoặc nhả khóa | Không thể tự tiến triển |
| PostgreSQL xử lý | Chờ, trừ khi timeout/cancel | Phát hiện và hủy một transaction |
| SQLSTATE thường gặp | Có thể là 55P03 nếu lock không lấy được | 40P01 |
| Hướng điều tra | Tìm blocker và tuổi transaction | Đọc log deadlock và thứ tự khóa |

Không phải query chậm nào cũng đang chờ lock. Hãy kiểm tra wait_event_type và wait_event trước khi kết luận.

### 6.3. Tìm session đang chờ khóa

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.xact_start,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock'
ORDER BY a.xact_start NULLS LAST;
```

pg_blocking_pids(pid) trả về PID của các session đang chặn backend đó. Để xem cả blocked và blocker:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.usename AS blocked_user,
    blocked.application_name AS blocked_app,
    now() - blocked.query_start AS blocked_query_age,
    blocked.wait_event,
    blocked.query AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.usename AS blocker_user,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    now() - blocker.xact_start AS blocker_xact_age,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL
    unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid
ORDER BY blocker.xact_start NULLS LAST;
```

Thông tin query có thể chứa dữ liệu nhạy cảm. Quyền xem đầy đủ session khác có thể cần role giám sát như pg_monitor hoặc quyền quản trị. Chỉ chia sẻ kết quả cho người có nhiệm vụ.

### 6.4. Session idle in transaction

Một nguyên nhân thường gặp là ứng dụng mở transaction rồi không commit hoặc rollback:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100;

-- Ứng dụng giữ transaction mở và không kết thúc
```

Nếu client bị treo hoặc quên kết thúc transaction, lock có thể bị giữ dù session không chạy query. Tìm session:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS xact_age,
    state_change,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start NULLS LAST;
```

Session idle in transaction không nhất thiết luôn là lỗi, nhưng transaction kéo dài có thể giữ lock và snapshot, cản trở vacuum và làm tăng bloat. Cần xác định ứng dụng sở hữu session và vì sao transaction chưa kết thúc.

### 6.5. Xem lock đang tồn tại

pg_locks cho biết lock đang được giữ hoặc yêu cầu:

```sql
SELECT
    locktype,
    database,
    relation::regclass AS relation_name,
    page,
    tuple,
    virtualxid,
    transactionid,
    mode,
    granted,
    pid
FROM pg_locks
ORDER BY granted, pid;
```

Không phải mọi lock đều gắn với một relation; một số cột có thể NULL. Lock có granted = false là lock đang chờ được cấp. Kết hợp với pg_stat_activity và pg_blocking_pids để hiểu ngữ cảnh.

### 6.6. Các nguyên nhân thường gặp

- Transaction mở lâu hoặc idle in transaction.
- Ứng dụng giữ transaction trong lúc gọi dịch vụ ngoài.
- Job cập nhật cùng một nhóm hàng.
- DDL chờ lock trên bảng đang được truy cập.
- Nhiều batch chạy cùng lúc và khóa hàng theo thứ tự khác nhau.
- Transaction dùng SELECT FOR UPDATE nhưng không kết thúc.
- Session quản trị quên commit/rollback trong công cụ SQL.

### 6.7. Xử lý blocker an toàn

Trước khi hủy session, cần xác định:

- PID thuộc ứng dụng/job nào.
- User, database, application_name và client.
- Transaction bắt đầu khi nào.
- Query hiện tại và query gần nhất có liên quan không.
- Blocker có phải backup, migration, replication hay tác vụ quản trị quan trọng không.
- Chủ sở hữu dịch vụ có đồng ý hủy không.

Nếu blocker là transaction của ứng dụng, cách tốt nhất thường là yêu cầu ứng dụng hoàn tất hoặc rollback. Nếu cần DBA can thiệp, có hai hàm khác nhau:

```sql
SELECT pg_cancel_backend(12345);
```

pg_cancel_backend yêu cầu hủy query hiện tại. Session vẫn còn tồn tại; transaction có thể chuyển sang trạng thái lỗi và client cần rollback.

```sql
SELECT pg_terminate_backend(12345);
```

pg_terminate_backend kết thúc session và PostgreSQL rollback transaction chưa commit của session đó. Đây là biện pháp mạnh hơn, có thể làm mất công việc chưa commit và gây lỗi cho request đang chạy.

Thay PID ví dụ bằng PID đã xác minh. Không hủy session của người khác chỉ dựa vào tuổi query hoặc tên ứng dụng. Không kết thúc postmaster, autovacuum hay session hệ thống tùy tiện.

### 6.8. Timeout và log lock wait

Có thể đặt giới hạn chờ khóa ở transaction hoặc session cụ thể:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100;

COMMIT;
```

lock_timeout giới hạn thời gian chờ lấy lock; statement_timeout giới hạn tổng thời gian statement. Giá trị trên chỉ là ví dụ. Nếu timeout xảy ra trong transaction, cần rollback trước khi tái sử dụng transaction đó.

Để hỗ trợ điều tra, DBA có thể bật log lock wait:

```ini
log_lock_waits = on
deadlock_timeout = '1s'
```

log_lock_waits ghi các lần chờ lock vượt ngưỡng deadlock_timeout. Thay đổi cấu hình cần đánh giá lượng log và quyền áp dụng; không chỉnh deadlock_timeout chỉ để che triệu chứng.

### 6.9. Deadlock và cách phòng tránh

Ví dụ hai transaction cập nhật hai hàng theo thứ tự ngược nhau:

```sql
-- Transaction A
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 10 WHERE account_id = 2;
COMMIT;

-- Transaction B có thể chạy đồng thời
BEGIN;
UPDATE accounts SET balance = balance - 20 WHERE account_id = 2;
UPDATE accounts SET balance = balance + 20 WHERE account_id = 1;
COMMIT;
```

A có thể giữ khóa hàng 1 và chờ hàng 2; B giữ khóa hàng 2 và chờ hàng 1. PostgreSQL phát hiện chu trình và hủy một transaction với deadlock detected.

Cách phòng tránh:

- Cập nhật nhiều hàng theo cùng một thứ tự khóa, ví dụ tăng dần theo primary key.
- Giữ transaction ngắn.
- Không gọi HTTP hoặc chờ người dùng trong khi đang giữ transaction.
- Dùng batch có kích thước hợp lý.
- Xử lý SQLSTATE 40P01 bằng retry toàn bộ transaction khi thao tác có thể chạy lại an toàn.
- Giữ tính idempotent và giới hạn số lần retry với backoff.

Không chỉ retry câu lệnh cuối. Sau deadlock, transaction bị hủy; cần rollback và chạy lại toàn bộ đơn vị công việc theo logic ứng dụng.

## 7. Ma trận chẩn đoán nhanh

| Triệu chứng | Bằng chứng cần lấy | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|---|
| permission denied for table | SQLSTATE 42501, role, object, GRANT | Thiếu quyền object hoặc schema | Cấp đúng quyền tối thiểu |
| INSERT lỗi sequence | Lỗi nextval/sequence permission | Thiếu USAGE trên sequence | Kiểm tra sequence và cấp quyền đúng |
| Query không thấy hàng | RLS, current_user, policy | Policy lọc hàng hoặc tenant context sai | Sửa policy/context đã xác minh |
| Connection refused | Host/port/listener | Service dừng, sai port, listener/firewall | Kiểm tra dịch vụ và listener |
| No pg_hba.conf entry | Client IP, database, role, SSL | Rule thiếu hoặc thứ tự sai | Sửa rule hẹp, reload, thử lại |
| Password authentication failed | Role, secret version, auth method | Secret sai/hết hạn hoặc role sai | Đồng bộ secret và xác thực |
| Too many connections | pg_stat_activity, pool metrics | Pool quá lớn hoặc leak | Điều chỉnh pool và vòng đời connection |
| Disk full | SQLSTATE 53100, df, tablespace, WAL | Volume/quota/inode/WAL đầy | Xác định volume và dọn/mở rộng an toàn |
| Query chờ lâu với Lock | wait_event, blocking PID | Transaction khác giữ khóa | Xác định blocker và xử lý có kiểm soát |
| Deadlock detected | SQLSTATE 40P01, log deadlock | Thứ tự khóa vòng tròn | Chuẩn hóa thứ tự và retry transaction |

## 8. Tình huống thực hành

### 8.1. Ứng dụng không đọc được bảng sau khi deploy

**Triệu chứng:** psql bằng tài khoản DBA đọc được bảng; ứng dụng nhận permission denied.

**Quy trình:**

1. Lấy database, role và SQLSTATE từ lỗi.
2. Kiểm tra current_user trong session của ứng dụng.
3. Kiểm tra CONNECT, USAGE schema và SELECT bảng.
4. Kiểm tra role membership và RLS.
5. Cấp quyền tối thiểu cho đúng role nếu đã xác định thiếu quyền.
6. Mở connection mới và kiểm tra lại.

Không cấp SUPERUSER cho ứng dụng và không mở quyền cho PUBLIC.

### 8.2. Ứng dụng không kết nối sau khi đổi cấu hình

**Triệu chứng:** psql trên máy database kết nối local được, ứng dụng từ máy khác timeout.

**Quy trình:**

1. Xác minh host/port/DNS mà ứng dụng đang dùng.
2. Kiểm tra PostgreSQL có lắng nghe trên interface cần thiết không.
3. Kiểm tra firewall và route giữa client/server.
4. Kiểm tra rule HBA cho IP, database, role và SSL.
5. Xem log server và thử kết nối từ đúng máy client.
6. Chỉ reload/restart khi thay đổi cần thiết và đã có kế hoạch.

Kết nối local thành công không chứng minh kết nối từ xa đã được mở.

### 8.3. Import thất bại vì hết dung lượng

**Triệu chứng:** COPY thất bại với disk full trong lúc nạp file lớn.

**Quy trình:**

1. Dừng retry tự động để tránh ghi thêm.
2. Xác định volume đầy bằng công cụ hệ điều hành.
3. Kiểm tra data, WAL, temp, log, backup và tablespace.
4. Kiểm tra archive/replication slot nếu WAL tăng.
5. Dọn log/backup hết hạn bằng cơ chế được phê duyệt hoặc mở rộng volume.
6. Xác minh database ghi được và đối soát batch trước khi chạy lại.

Không xóa thủ công file trong pg_wal hoặc thư mục dữ liệu.

### 8.4. UPDATE chờ lâu

**Triệu chứng:** một request UPDATE ở trạng thái active nhưng wait_event_type là Lock.

**Quy trình:**

1. Lấy PID của session đang chờ.
2. Dùng pg_blocking_pids để tìm blocker.
3. Kiểm tra transaction age và state của blocker.
4. Xác định chủ sở hữu ứng dụng/job và tác động nếu hủy.
5. Đề nghị blocker commit/rollback hoặc DBA cancel/terminate theo quy trình.
6. Sửa ứng dụng để transaction ngắn và có timeout.

Không kết luận database “treo” chỉ vì một query đang chờ lock.

## 9. Phòng ngừa và giám sát

### 9.1. Quyền và vai trò

- Dùng role riêng cho đọc, ghi, migration và quản trị.
- Cấp quyền theo schema/object và nghiệp vụ.
- Rà soát membership định kỳ.
- Kiểm tra default privileges khi tạo bảng mới.
- Bật RLS có policy được kiểm thử nếu dùng phân quyền theo hàng.
- Không dùng superuser trong connection string ứng dụng.

### 9.2. Cấu hình và kết nối

- Quản lý cấu hình bằng version control hoặc hệ thống cấu hình có kiểm soát.
- Ghi lại thay đổi, người phê duyệt và yêu cầu restart/reload.
- Kiểm tra cấu hình hiệu lực qua pg_settings thay vì chỉ xem file.
- Dùng TLS theo yêu cầu bảo mật.
- Giới hạn connection pool theo tổng số instance/worker.
- Có timeout, retry backoff và health check phù hợp.

### 9.3. Dung lượng

- Đặt cảnh báo theo phần trăm và dung lượng trống tuyệt đối.
- Theo dõi riêng data, WAL, log, temp, backup và tablespace.
- Giám sát pg_stat_archiver và replication slots.
- Kiểm tra dung lượng backup và thời gian retention.
- Thử quy trình mở rộng volume và khôi phục.
- Không để một job export/import có thể chiếm hết volume dùng chung.

### 9.4. Lock và transaction

- Giữ transaction ngắn và kết thúc rõ ràng.
- Cập nhật nhiều hàng theo cùng thứ tự.
- Tránh chờ dịch vụ ngoài khi đang giữ transaction.
- Đặt lock_timeout/statement_timeout phù hợp với workload.
- Theo dõi idle in transaction và lock wait.
- Bật log_lock_waits khi cần điều tra.
- Có retry có giới hạn cho deadlock và serialization failure.

### 9.5. Chỉ số cần theo dõi

| Nhóm | Chỉ số |
|---|---|
| Kết nối | Tổng connection, connection theo app/user/state, pool wait, connection errors |
| Quyền | Permission denied, auth failure, thay đổi role/GRANT |
| Dung lượng | Free bytes, filesystem/inode, database/table size, WAL retained, temp bytes |
| Khóa | Lock wait count/duration, deadlock count, idle-in-transaction age |
| Truy vấn | Query duration, timeout, rows returned, slow query, buffer read |
| Khả năng phục hồi | Archive success/failure, replication lag, backup/restore test |

Không chỉ theo dõi phần trăm disk. Một volume lớn có thể còn 5% nhưng vẫn còn nhiều TB; một volume nhỏ có thể hết dung lượng dù phần trăm trông tương tự. Theo dõi cả byte còn trống và tốc độ tăng.

## 10. Checklist khi tiếp nhận sự cố

- [ ] Ghi thời điểm, môi trường, database, role, ứng dụng và SQLSTATE.
- [ ] Xác định phạm vi: một người dùng, một service hay toàn hệ thống.
- [ ] Thu thập log và trạng thái trước khi thay đổi.
- [ ] Xác minh session_user/current_user và connection string.
- [ ] Nếu thiếu quyền, kiểm tra database, schema, object, sequence, membership và RLS.
- [ ] Nếu lỗi kết nối, kiểm tra listener, port, DNS, firewall, HBA, SSL và pool.
- [ ] Nếu disk full, xác định đúng volume, tablespace, WAL, temp, log, backup hoặc quota.
- [ ] Nếu lock wait, tìm blocker và transaction age; phân biệt deadlock.
- [ ] Chọn hành động nhỏ nhất, đúng quyền và có thể quay lại.
- [ ] Xác minh sau khắc phục bằng truy vấn hoặc request thực tế.
- [ ] Theo dõi để chắc chắn lỗi không tái diễn.
- [ ] Ghi nguyên nhân gốc, thay đổi đã làm và hành động phòng ngừa.

## 11. Bài tập tự kiểm tra

### Bài 1. Thiếu quyền schema

Role có SELECT trên bảng nhưng nhận lỗi không truy cập được relation trong schema.

**Hỏi:** Cần kiểm tra quyền nào ngoài SELECT trên bảng?

**Đáp án:** Kiểm tra USAGE trên schema, CONNECT database, role thực tế và search_path. Quyền bảng không thay thế quyền schema.

### Bài 2. Lỗi sequence

Ứng dụng INSERT mà không cung cấp ID, nhưng nhận permission denied khi gọi nextval.

**Hỏi:** Có nên cấp SUPERUSER không?

**Đáp án:** Không. Xác định sequence được dùng và cấp USAGE tối thiểu cho role ứng dụng nếu đúng là thiếu quyền.

### Bài 3. Có quyền nhưng không thấy hàng

Role SELECT được bảng orders nhưng truy vấn không trả hàng của tenant.

**Hỏi:** Lớp kiểm soát nào cần xem?

**Đáp án:** Kiểm tra Row-Level Security, policy USING/WITH CHECK, role hiện tại và tenant context. Không tắt RLS một cách tùy tiện.

### Bài 4. Connection refused

Ứng dụng nhận connection refused tới host và port database.

**Hỏi:** Có nên GRANT CONNECT trước không?

**Đáp án:** Chưa. Lỗi xảy ra ở lớp kết nối. Kiểm tra service/listener, port, host và firewall trước; GRANT không tạo listener.

### Bài 5. No pg_hba.conf entry

Server báo không có rule phù hợp cho client.

**Hỏi:** Cần kiểm tra những gì?

**Đáp án:** Client address/CIDR, database, role, loại kết nối host/hostssl, phương thức xác thực và thứ tự rule đầu tiên khớp. Sửa rule hẹp và reload theo quy trình.

### Bài 6. Too many connections

Số connection vượt giới hạn sau khi tăng số instance ứng dụng.

**Hỏi:** Giải pháp đầu tiên có phải tăng max_connections không?

**Đáp án:** Không mặc định. Tính tổng pool của mọi instance, tìm connection leak, giới hạn pool và cân nhắc pooler. Tăng max_connections làm tăng tài nguyên cần thiết.

### Bài 7. Disk full

Database báo SQLSTATE 53100.

**Hỏi:** Có thể xóa file cũ trong pg_wal để giải phóng dung lượng không?

**Đáp án:** Không. PostgreSQL quản lý WAL; xóa thủ công có thể phá hỏng recovery/replication. Kiểm tra archive, replication slot, volume và mở rộng/dọn dữ liệu theo quy trình an toàn.

### Bài 8. VACUUM FULL

Ổ đĩa gần đầy và một bảng có nhiều dead tuple.

**Hỏi:** Có nên chạy VACUUM FULL ngay không?

**Đáp án:** Không tự động. VACUUM FULL cần lock mạnh và thêm dung lượng để tạo bản mới; khi disk gần đầy có thể thất bại. Đánh giá dung lượng và phương án DBA trước.

### Bài 9. Lock wait

Một UPDATE có wait_event_type = Lock.

**Hỏi:** Cần tìm thông tin nào trước khi hủy session?

**Đáp án:** Dùng pg_blocking_pids, xem PID blocker, user/app, transaction age, state và query; xác định chủ sở hữu và tác động. Chỉ cancel/terminate theo quy trình.

### Bài 10. Deadlock

PostgreSQL trả SQLSTATE 40P01.

**Hỏi:** Ứng dụng nên retry câu lệnh cuối hay toàn bộ transaction?

**Đáp án:** Rollback và retry toàn bộ transaction nếu thao tác có thể chạy lại an toàn. Phòng ngừa bằng thứ tự khóa nhất quán và transaction ngắn.

### Bài 11. Reload cấu hình

DBA đổi listen_addresses rồi chạy pg_reload_conf() nhưng ứng dụng từ xa vẫn không kết nối.

**Hỏi:** Vì sao?

**Đáp án:** listen_addresses cần restart PostgreSQL; reload không áp dụng thay đổi postmaster-only. Cần xem pg_settings.context/pending_restart và lập kế hoạch restart phù hợp.

### Bài 12. Trắc nghiệm

Phát biểu nào đúng nhất?

A. Mọi lỗi kết nối đều có thể sửa bằng GRANT CONNECT.

B. Disk full có thể khắc phục an toàn bằng cách xóa thủ công WAL cũ.

C. Lock wait và deadlock là cùng một hiện tượng.

D. Chẩn đoán cần xác định lớp lỗi, thu thập bằng chứng, sửa đúng nguyên nhân và xác minh sau thay đổi.

**Đáp án:** **D**. A nhầm quyền với listener/network; B có thể phá hỏng database; C nhầm chờ khóa đơn lẻ với chu trình chờ.

## 12. Tổng kết

Xử lý sự cố database hiệu quả bắt đầu từ việc xác định đúng lớp gây lỗi. Một thông báo giống nhau ở ứng dụng có thể xuất phát từ quyền, cấu hình, filesystem hoặc transaction đang chờ khóa.

- **Thiếu quyền:** kiểm tra role, membership, database CONNECT, schema USAGE, quyền object/sequence/function và RLS. Cấp quyền tối thiểu cho đúng role.
- **Sai cấu hình/kết nối:** phân biệt listener, port, network, pg_hba.conf, xác thực, SSL, connection string và pool. Biết tham số nào cần reload và tham số nào cần restart.
- **Hết dung lượng:** xác định filesystem, tablespace, WAL, temp, log, backup, quota hoặc inode. Không xóa thủ công file nội bộ PostgreSQL.
- **Chờ khóa:** dùng pg_stat_activity, pg_locks và pg_blocking_pids để tìm blocker; phân biệt lock wait với deadlock; chỉ hủy session sau khi đánh giá tác động.
- **Khắc phục có kiểm soát:** lưu bằng chứng, chọn thay đổi nhỏ nhất, xác minh kết quả và ghi lại nguyên nhân gốc.

Một người vận hành tốt không chỉ làm cho lỗi biến mất. Họ xác định được vì sao lỗi xảy ra, bảo vệ dữ liệu trong lúc khắc phục và bổ sung giám sát để hệ thống ít gặp lại cùng sự cố.

