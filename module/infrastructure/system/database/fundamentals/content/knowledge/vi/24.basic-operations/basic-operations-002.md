# Công cụ dòng lệnh, giao diện quản trị và cách kiểm tra kết nối

> **Chương:** Vận hành cơ bản  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL; giao diện đồ họa minh họa là pgAdmin 4.

Khi vận hành database, người làm kỹ thuật cần biết cách kết nối, kiểm tra trạng thái, chạy câu SQL, xem cấu trúc đối tượng, đọc lỗi và thực hiện các thao tác quản trị cơ bản. PostgreSQL cung cấp công cụ dòng lệnh như `psql`, `pg_isready`, `pg_dump` và `pg_restore`. pgAdmin cung cấp giao diện đồ họa để đăng ký server, duyệt schema, chạy truy vấn và theo dõi hoạt động.

Một kết nối thành công chưa chứng minh ứng dụng có thể thực hiện mọi thao tác. Server có thể đang chạy nhưng sai mật khẩu; xác thực có thể thành công nhưng role thiếu quyền trên schema; kết nối có thể mở được nhưng truy vấn bị timeout hoặc chờ khóa. Vì vậy, kiểm tra cần đi theo từng lớp: cấu hình → DNS/network → TCP → TLS → authentication → database/schema/object privilege → câu SQL thực tế.

Bài học hướng dẫn cách sử dụng công cụ, kiểm tra kết nối và xử lý sự cố theo một quy trình có thể lặp lại. Các ví dụ dùng database giả định `shopdb` và schema `app`; hãy thay bằng thông tin của môi trường thực hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt công cụ client, server PostgreSQL và giao diện quản trị.
2. Kết nối database bằng `psql` qua host, port, database và role.
3. Dùng `pg_isready` để kiểm tra server có đang nhận kết nối hay không.
4. Phân biệt readiness với authentication và authorization.
5. Dùng meta-command của psql để duyệt database, schema, table, role và quyền.
6. Chạy file SQL có kiểm soát lỗi, thời gian và transaction.
7. Xuất/nhập dữ liệu bằng `\copy` và hiểu khác biệt với SQL `COPY`.
8. Tạo backup logic bằng `pg_dump` và kiểm tra/khôi phục bằng `pg_restore`.
9. Đăng ký PostgreSQL server trong pgAdmin và sử dụng Query Tool.
10. Theo dõi session, connection, query và trạng thái database bằng SQL.
11. Chẩn đoán lỗi theo lớp DNS, TCP, TLS, xác thực, quyền và truy vấn.
12. Biết thông tin cần thu thập khi báo lỗi cho DBA hoặc đội hạ tầng.
13. Thực hiện thao tác quản trị an toàn, tránh xóa nhầm hoặc lộ credential.
14. Xây dựng checklist kiểm tra kết nối và vận hành cơ bản.

## 2. Bộ công cụ PostgreSQL: client và server

| Công cụ | Vai trò | Thường chạy ở đâu? |
|---|---|---|
| `psql` | Client dòng lệnh để chạy SQL và meta-command | Máy developer, app host hoặc máy quản trị |
| `pg_isready` | Kiểm tra server có đang nhận kết nối | Máy client/monitoring |
| `pg_dump` | Backup logic một database | Máy có PostgreSQL client tools |
| `pg_restore` | Khôi phục archive do pg_dump tạo | Máy có PostgreSQL client tools |
| `pg_dumpall` | Dump cluster ở dạng SQL, có thể gồm globals | Máy quản trị/backup |
| `pgAdmin 4` | Giao diện đồ họa quản trị PostgreSQL | Desktop hoặc web |
| `pg_ctl` | Quản lý server instance trên host tự quản trị | Máy database server |
| `pg_basebackup` | Sao lưu vật lý base backup | Máy quản trị/replica theo cấu hình |

### 2.1. Client tools không cần chạy trên database server

Bạn có thể cài PostgreSQL client tools trên laptop và kết nối tới database server ở máy khác. Khi đó psql chạy trên laptop, SQL được thực thi trên server và kết quả được gửi về client. Đường dẫn file dùng bởi `\copy` thuộc máy client; đường dẫn file trong SQL `COPY` thuộc môi trường server.

### 2.2. Kiểm tra phiên bản công cụ

~~~bash
psql --version
pg_isready --version
pg_dump --version
pg_restore --version
~~~

Các chương trình có thể được cài từ PostgreSQL installer, package manager hoặc bộ client tools do nhà cung cấp dịch vụ cung cấp. Với `pg_dump`, nên dùng phiên bản client cùng major version hoặc mới hơn server trong phạm vi PostgreSQL hỗ trợ. Không dùng pg_dump cũ hơn major version của server để dump server mới hơn; hãy kiểm tra ma trận tương thích của phiên bản đang vận hành.

### 2.3. Công cụ quản trị khác với database engine

Cài pgAdmin hoặc psql không có nghĩa PostgreSQL server đã được cài và chạy trên máy đó. Ngược lại, database server có thể chạy trong container hoặc dịch vụ cloud mà máy của bạn chỉ cần client tools.

## 3. Chuẩn bị thông tin trước khi kết nối

| Thông tin | Ví dụ minh họa | Mục đích |
|---|---|---|
| Host | `db.example.internal` | Tên DNS/IP của server hoặc proxy |
| Port | `5432` | Cổng PostgreSQL, có thể đã được đổi |
| Database | `shopdb` | Database cần kết nối |
| Username | `app_reader` | Role dùng để xác thực |
| Password/credential | Lấy từ secret manager | Xác thực |
| TLS mode | `verify-full` | Mã hóa và xác minh server |
| CA certificate | Đường dẫn CA tin cậy | Xác minh certificate |
| Application name | `manual-check` | Nhận diện session trong monitoring |

Không đoán host, port, database hay role từ tên dự án. Dùng cấu hình đã được cấp cho môi trường cụ thể.

### 3.1. Không đặt password trực tiếp trong lệnh

Tránh viết password trong URI, script, file SQL, Git hoặc lệnh được lưu trong shell history. Một số hệ điều hành và công cụ có thể hiển thị command line cho tiến trình hoặc lưu lịch sử lệnh.

Có thể để psql hỏi password:

~~~bash
psql -h db.example.internal -p 5432 -U app_reader -d shopdb -W
~~~

Trong production, ưu tiên secret manager, service file hoặc cơ chế credential được tổ chức phê duyệt.

### 3.2. Service file và password file

Libpq hỗ trợ service definition để gom thông tin kết nối trong file cấu hình, thường là `.pg_service.conf` trong thư mục home (trên Windows thường ở `%APPDATA%\postgresql\.pg_service.conf`):

~~~ini
[shopdb_readonly]
host=db.example.internal
port=5432
dbname=shopdb
user=app_reader
sslmode=verify-full
application_name=manual-check
~~~

Kết nối bằng tên service:

~~~bash
psql "service=shopdb_readonly" -W
~~~

Password có thể được cung cấp qua secret manager hoặc password file theo cơ chế bảo vệ của libpq. Trên Windows, password file mặc định thường nằm tại `%APPDATA%\postgresql\pgpass.conf`; trên Unix-like, thường là `~/.pgpass` với quyền file hạn chế. Không lưu password trong service file dùng chung hoặc repository. Có thể chỉ định vị trí service file khác bằng biến môi trường `PGSERVICEFILE`.

### 3.3. Connection URI

Một URI không chứa secret:

~~~text
postgresql://app_reader@db.example.internal:5432/shopdb?sslmode=verify-full&application_name=manual-check
~~~

Nếu password có ký tự đặc biệt và được đưa vào URI, phải percent-encode đúng; tốt nhất không nhúng password vào URI được lưu hoặc chia sẻ.

## 4. Kết nối bằng psql

Cú pháp tổng quát:

~~~bash
psql -h HOST -p PORT -U USER -d DATABASE
~~~

Ví dụ:

~~~bash
psql -h db.example.internal -p 5432 -U app_reader -d shopdb -W
~~~

Các tùy chọn thường dùng:

| Tùy chọn | Ý nghĩa |
|---|---|
| `-h` | Host |
| `-p` | Port |
| `-U` | Role/user |
| `-d` | Database |
| `-W` | Buộc hỏi password |
| `-X` | Không đọc file psqlrc cá nhân khi chạy |
| `-c` | Chạy một câu lệnh rồi thoát |
| `-f` | Chạy lệnh từ file |
| `-v` | Gán biến psql |
| `-At` | Output dạng unaligned, tuples-only, phù hợp script |
| `-P pager=off` | Tắt pager cho kết quả |

### 4.1. Kết nối local

Nếu PostgreSQL chạy trên cùng máy và dùng port mặc định:

~~~bash
psql -U postgres -d postgres
~~~

Trên Unix-like, kết nối qua Unix-domain socket có thể không cần `-h`. Trên Windows, kết nối local thường dùng TCP loopback hoặc cơ chế được cấu hình.

### 4.2. Chỉ định TLS

Với server có certificate hợp lệ và CA tin cậy:

~~~bash
psql "host=db.example.internal port=5432 dbname=shopdb user=app_reader sslmode=verify-full application_name=manual-check" -W
~~~

`sslmode=verify-full` yêu cầu client xác minh certificate chain và hostname. Cần cấu hình CA phù hợp, ví dụ bằng `sslrootcert` hoặc biến môi trường/cấu hình client. Không hạ TLS verification chỉ để bỏ qua lỗi certificate; hãy kiểm tra hostname, certificate expiry, CA chain và endpoint.

### 4.3. Xác nhận kết nối đang dùng

Sau khi vào psql:

~~~sql
\conninfo
~~~

Lệnh này hiển thị thông tin kết nối hiện tại mà psql biết, ví dụ database, user, host và port. Không gửi output có thông tin nội bộ ra kênh công khai nếu chính sách tổ chức hạn chế tiết lộ hạ tầng.

## 5. Kiểm tra server có sẵn sàng bằng pg_isready

`pg_isready` kiểm tra trạng thái phản hồi của PostgreSQL server:

~~~bash
pg_isready -h db.example.internal -p 5432 -d shopdb -U app_reader
~~~

Mã thoát thường gặp:

| Exit code | Ý nghĩa |
|---:|---|
| 0 | Server đang chấp nhận kết nối |
| 1 | Server đang từ chối kết nối, ví dụ đang khởi động |
| 2 | Không nhận được phản hồi |
| 3 | Không có nỗ lực kết nối, ví dụ tham số không hợp lệ |

`pg_isready` không phải bài kiểm tra đầy đủ cho mật khẩu hay quyền truy cập. Nó có thể xác định server đang nhận kết nối ngay cả khi thông tin user/database được cung cấp không đủ để một phiên đăng nhập thực sự thành công.

**Quy tắc:** dùng pg_isready để kiểm tra readiness; dùng psql đăng nhập thật để kiểm tra authentication; chạy câu SQL cần thiết để kiểm tra authorization và chức năng.

### 5.1. Readiness khác health check nghiệp vụ

Server chấp nhận PostgreSQL connection không có nghĩa mọi truy vấn đều nhanh hoặc ứng dụng hoạt động bình thường. Database có thể đang thiếu dung lượng, chờ lock, replication lag hoặc một bảng quan trọng không truy cập được.

Một health check tốt nên tách:
- Liveness: tiến trình còn hoạt động.
- Readiness: có thể nhận kết nối.
- Functional check: role có thể truy cập đối tượng cần thiết và câu truy vấn nghiệp vụ tối thiểu thành công.

## 6. Duyệt database và đối tượng bằng psql

Các lệnh bắt đầu bằng dấu gạch chéo ngược là **meta-command của psql**, không phải SQL gửi trực tiếp tới PostgreSQL.

| Meta-command | Tác dụng |
|---|---|
| `\?` | Trợ giúp meta-command |
| `\h` | Trợ giúp cú pháp SQL |
| `\l` hoặc `\list` | Liệt kê database |
| `\c shopdb` | Kết nối/chuyển database |
| `\dn` | Liệt kê schema |
| `\dt` | Liệt kê table |
| `\dv` | Liệt kê view |
| `\di` | Liệt kê index |
| `\ds` | Liệt kê sequence |
| `\df` | Liệt kê function |
| `\du` | Liệt kê role |
| `\dp` | Xem quyền table/sequence |
| `\d app.customers` | Xem cấu trúc đối tượng |
| `\d+ app.customers` | Xem chi tiết hơn |
| `\conninfo` | Xem thông tin kết nối |
| `\timing on` | Bật thời gian thực thi phía client |
| `\x auto` | Hiển thị expanded khi cần |
| `\q` | Thoát psql |

Ví dụ một lượt kiểm tra:

~~~sql
\conninfo
\l
\c shopdb
\dn
\dt app.*
\d+ app.customers
\du
\dp app.*
~~~

### 6.1. Meta-command không giống SQL

`\dt` là lệnh của psql. Nếu gửi chuỗi này qua JDBC, Node.js hoặc Python driver như một câu SQL thông thường, server sẽ báo lỗi cú pháp. Trong ứng dụng, dùng câu SQL catalog/system view hoặc API của driver.

### 6.2. Tìm đối tượng theo pattern

~~~sql
\dt app.*
\df app.*
\di app.*
~~~

Nếu không thấy đối tượng, kiểm tra đúng database, schema, quyền hiển thị và pattern. Một role có thể không có quyền truy cập dữ liệu dù biết tên bảng.

## 7. Chạy SQL trực tiếp trong psql

Một truy vấn SQL:

~~~sql
SELECT
    customer_id,
    display_name,
    created_at
FROM app.customers
ORDER BY customer_id
LIMIT 10;
~~~

Bật thời gian:

~~~sql
\timing on
~~~

Hiển thị theo dạng record:

~~~sql
\x auto
SELECT * FROM app.customers LIMIT 3;
~~~

Tắt expanded mode:

~~~sql
\x off
~~~

### 7.1. Một câu lệnh và nhiều câu lệnh

Dùng `-c` để chạy nhanh một truy vấn:

~~~bash
psql "service=shopdb_readonly" -c "SELECT current_database(), current_user;"
~~~

Dùng `-f` cho file SQL:

~~~bash
psql "service=shopdb_readonly" -X -v ON_ERROR_STOP=1 -f inspect.sql
~~~

`ON_ERROR_STOP` yêu cầu psql dừng script khi một lệnh SQL hoặc meta-command gặp lỗi. Đây là lựa chọn hữu ích cho script kiểm tra tự động.

### 7.2. Chạy file có transaction

Nếu file chỉ chứa các lệnh có thể chạy trong một transaction, có thể dùng:

~~~bash
psql "service=shopdb_admin" -X -v ON_ERROR_STOP=1 --single-transaction -f migration.sql
~~~

Tùy chọn `--single-transaction` bao toàn bộ file trong một transaction. Không dùng nếu file có lệnh không được phép chạy bên trong transaction block hoặc file tự quản lý BEGIN/COMMIT theo cách xung đột. Đọc file và kiểm tra trước khi chạy.

### 7.3. Biến psql

Ví dụ file script dùng biến:

~~~sql
SELECT :'customer_code' AS customer_code;
~~~

Chạy:

~~~bash
psql "service=shopdb_readonly" -v customer_code=CUS-00042 -f lookup.sql
~~~

Với dữ liệu do người dùng cung cấp, ưu tiên parameter binding của driver ứng dụng. Không ghép chuỗi SQL thủ công vì nguy cơ SQL injection và lỗi escaping.

### 7.4. Điều khiển output

~~~sql
\pset pager off
\pset border 2
\pset null '(NULL)'
\o query-result.txt
SELECT current_database(), current_user;
\o
~~~

`\o` chuyển output của psql tới file phía client; dùng cẩn thận vì kết quả có thể chứa dữ liệu nhạy cảm.

## 8. Xuất và nhập dữ liệu: COPY và \copy

PostgreSQL hỗ trợ `COPY` ở phía server và `\copy` ở phía client.

### 8.1. COPY

~~~sql
COPY app.customers
TO '/var/lib/postgresql/export/customers.csv'
WITH (FORMAT CSV, HEADER TRUE);
~~~

Đường dẫn file được hiểu từ phía **database server**. PostgreSQL server process phải có quyền truy cập file; các quyền database đặc biệt cũng có thể được yêu cầu.

### 8.2. \copy

~~~sql
\copy app.customers TO 'customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

`\copy` là meta-command của psql. Nó truyền dữ liệu qua kết nối và đọc/ghi file ở phía **máy chạy psql**. Đây thường là lựa chọn thuận tiện cho developer không có quyền truy cập filesystem server.

Nhập CSV:

~~~sql
\copy app.customers(customer_id, display_name) FROM 'customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

Bảo đảm cột, thứ tự, kiểu dữ liệu và constraint khớp file. Chạy import trên môi trường lab trước; dữ liệu lỗi có thể làm câu lệnh thất bại hoặc tạo dữ liệu không mong muốn nếu schema cho phép.

### 8.3. Đường dẫn Windows

~~~sql
\copy app.customers TO 'C:/temp/customers.csv' WITH (FORMAT CSV, HEADER TRUE)
~~~

Dùng dấu / trong đường dẫn thường giúp tránh lỗi escape dấu gạch chéo ngược. Thư mục phải tồn tại và tài khoản Windows chạy psql phải có quyền ghi.

### 8.4. Bảo vệ dữ liệu xuất

CSV export có thể chứa thông tin cá nhân hoặc dữ liệu nhạy cảm. Chọn cột cần xuất, giới hạn quyền file, mã hóa khi lưu/chuyển và xóa bản sao tạm theo chính sách retention. Không xuất toàn bộ bảng chỉ vì lệnh SELECT * tiện lợi.

## 9. Backup logic bằng pg_dump và pg_restore

`pg_dump` tạo bản backup logic của một database. Định dạng custom phù hợp khi cần xem nội dung archive và khôi phục chọn lọc bằng `pg_restore`.

Tạo backup custom:

~~~bash
pg_dump -h db.example.internal -p 5432 -U backup_role -d shopdb -Fc -f shopdb_backup.dump
~~~

Kiểm tra danh sách archive:

~~~bash
pg_restore --list shopdb_backup.dump
~~~

Khôi phục vào database lab mới:

~~~bash
createdb -h db-lab.example.internal -U restore_role shopdb_restore_lab
pg_restore -h db-lab.example.internal -U restore_role -d shopdb_restore_lab shopdb_backup.dump
~~~

Đây là quy trình minh họa. Trước khi restore, kiểm tra target database, quyền, phiên bản, extension và dung lượng. Không restore đè lên database production chỉ dựa trên tên file.

### 9.1. pg_dump không tự backup toàn cluster

`pg_dump` backup một database. Role và các đối tượng cluster-wide không được lưu đầy đủ trong dump database thông thường. Có thể cần backup globals riêng bằng `pg_dumpall --globals-only` theo chính sách:

~~~bash
pg_dumpall -h db.example.internal -U backup_admin --globals-only -f globals.sql
~~~

File globals có thể chứa thông tin role/privilege nhạy cảm. Bảo vệ quyền truy cập và lưu trữ an toàn.

### 9.2. Restore là bài kiểm tra backup

Một file dump tồn tại chưa chứng minh có thể khôi phục. Thực hiện restore thử vào môi trường cô lập, xác minh số bảng, constraint, dữ liệu mẫu, extension và truy vấn nghiệp vụ. Ghi nhận thời gian restore và lỗi.

### 9.3. Cẩn trọng với tùy chọn destructive

Các tùy chọn như `--clean` và `--if-exists` có thể xóa đối tượng đích trước khi restore. Chỉ dùng khi đã xác nhận target, backup, quyền và kế hoạch rollback. Bài học này không yêu cầu chạy các tùy chọn đó trên dữ liệu thật.

## 10. pgAdmin 4: đăng ký PostgreSQL server

pgAdmin là giao diện quản trị đồ họa. Nó không thay thế database server; pgAdmin kết nối tới PostgreSQL qua driver/client component của nó.

Quy trình đăng ký server:

1. Mở pgAdmin 4.
2. Trong Browser tree, chọn Servers và tạo Register → Server.
3. Tab General: đặt tên dễ nhận biết, ví dụ `ShopDB - Development`.
4. Tab Connection: nhập hostname/address, port, maintenance database, username.
5. Cấu hình password theo chính sách bảo mật của môi trường; không lưu nếu thiết bị không được bảo vệ.
6. Tab SSL: chọn chế độ TLS và CA/client certificate theo yêu cầu server.
7. Lưu và kết nối.
8. Mở cây Databases → shopdb → Schemas → app → Tables để duyệt đối tượng.

Tên server ở tab General chỉ là nhãn hiển thị trong pgAdmin, không nhất thiết là hostname thật.

### 10.1. Maintenance database

pgAdmin cần một database để kết nối ban đầu. Thông thường có thể dùng `postgres` hoặc database mà role được phép CONNECT. Nếu role chỉ được phép kết nối vào `shopdb`, chọn `shopdb` thay vì mặc định `postgres`.

### 10.2. Password storage

Nếu chọn lưu password, pgAdmin có thể lưu credential theo cơ chế bảo vệ riêng của ứng dụng. Chỉ bật trên thiết bị được bảo vệ và theo chính sách nội bộ. Không chia sẻ file cấu hình chứa secret hoặc master password.

### 10.3. Kết nối qua SSH tunnel hoặc proxy

Một số môi trường không mở PostgreSQL trực tiếp ra mạng client. Có thể cần VPN, bastion, SSH tunnel hoặc private endpoint theo hướng dẫn của đội hạ tầng. Không tự mở firewall hoặc expose port database ra Internet để “thử cho nhanh”.

## 11. Duyệt dữ liệu và cấu trúc trong pgAdmin

Trong Browser tree:

- Databases: danh sách database mà role có thể nhìn thấy.
- Schemas: namespace trong database hiện tại.
- Tables: bảng.
- Views/Materialized Views: view và view vật hóa.
- Sequences: sequence.
- Functions/Procedures: routine.
- Login/Group Roles: role và nhóm quyền.

Nhấp phải đối tượng có thể mở menu xem Properties, Scripts, Query Tool hoặc các thao tác khác. Menu cụ thể phụ thuộc phiên bản pgAdmin và quyền hiện tại.

### 11.1. Properties và SQL definition

Dùng Properties để xem tên, owner, cột, constraint và một số thiết lập. Mục Scripts có thể sinh SQL tạo/sửa đối tượng; hãy đọc kỹ script trước khi chạy.

Không nhấn Save/Drop/Truncate chỉ để “xem thử”. Các thao tác GUI có thể thực thi thay đổi thật trên server.

### 11.2. Query Tool

Query Tool cho phép viết SQL, chạy câu lệnh và xem kết quả. Có thể dùng để kiểm tra `SELECT current_database(), current_user`, xem bảng và dữ liệu mẫu, chạy `EXPLAIN`, kiểm tra quyền hoặc thực hiện DDL/DML trong môi trường lab.

Hãy xác nhận đúng server và database đang chọn trước khi chạy UPDATE, DELETE, ALTER hoặc DROP.

## 12. Query Tool: kiểm tra nhanh bằng SQL

Truy vấn nhận diện phiên hiện tại:

~~~sql
SELECT
    version() AS server_version,
    current_database() AS database_name,
    session_user,
    current_user,
    current_schema(),
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    pg_backend_pid() AS backend_pid,
    now() AS transaction_time;
~~~

`inet_server_addr()` có thể trả NULL khi kết nối qua Unix-domain socket. Kết quả `now()` là transaction timestamp, không phải thời điểm commit.

Kiểm tra timezone session:

~~~sql
SHOW TimeZone;
~~~

Kiểm tra search path:

~~~sql
SHOW search_path;
~~~

Kiểm tra phiên bản client không giống phiên bản server: `psql --version` hiển thị client version, còn `SELECT version()` hiển thị server version.

## 13. Kiểm tra quyền kết nối và quyền trên đối tượng

Kết nối được vào database nhưng chưa chắc có thể truy vấn bảng.

~~~sql
SELECT
    has_database_privilege(
        current_user, current_database(), 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        current_user, 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        current_user, 'app.customers', 'SELECT'
    ) AS can_read_customers,
    has_table_privilege(
        current_user, 'app.customers', 'INSERT'
    ) AS can_insert_customers,
    has_table_privilege(
        current_user, 'app.customers', 'UPDATE'
    ) AS can_update_customers;
~~~

Kết quả `true`/`false` cho biết role hiện tại có privilege hiệu lực hay không. Quyền có thể đến trực tiếp, qua membership hoặc PUBLIC; hàm kiểm tra quyền giúp nhìn kết quả tổng hợp.

### 13.1. Đọc quyền trong psql và pgAdmin

Trong psql:

~~~sql
\dp app.*
\dn+
\du+
~~~

Trong pgAdmin, có thể mở Properties → Privileges hoặc xem SQL script tương ứng. Tên tab và bố cục có thể khác giữa các phiên bản.

### 13.2. Không sửa quyền bằng superuser để né lỗi

Nếu truy vấn bị `permission denied`, kiểm tra theo thứ tự:

1. Đang kết nối đúng database chưa?
2. Role hiện tại là ai (`current_user`)?
3. Có `USAGE` trên schema không?
4. Có privilege trên table/view/function không?
5. Có quyền sequence cần thiết không?
6. Quyền có đến qua membership hoặc PUBLIC không?
7. Có RLS policy đang lọc hàng không?

Cấp đúng quyền tối thiểu cho role phù hợp. Không dùng superuser làm tài khoản ứng dụng.

## 14. Kiểm tra trạng thái server và connection

### 14.1. Liệt kê session hiện tại

~~~sql
SELECT
    pid,
    usename,
    datname,
    application_name,
    client_addr,
    state,
    backend_start,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY backend_start;
~~~

Các trạng thái thường gặp gồm `active`, `idle`, `idle in transaction` và trạng thái chờ khác. Không phải mọi role đều xem được đầy đủ query của session khác; quyền giám sát phụ thuộc cấu hình và role.

### 14.2. Đếm connection theo trạng thái

~~~sql
SELECT
    state,
    count(*) AS connection_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connection_count DESC;
~~~

### 14.3. Kiểm tra connection limit

~~~sql
SHOW max_connections;

SELECT count(*) AS current_connections
FROM pg_stat_activity;
~~~

Đếm toàn cluster khác đếm database hiện tại. Khi đối chiếu, lọc đúng phạm vi và tính cả connection của monitoring, DBA, worker, pooler và ứng dụng.

### 14.4. Quan sát transaction lâu

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    left(query, 160) AS query_text
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Session `idle in transaction` kéo dài có thể giữ lock/snapshot và cản trở vacuum. Không kết thúc backend chỉ dựa trên tuổi transaction; cần xác minh chủ sở hữu, tác động và quy trình xử lý.

## 15. Kiểm tra log và lỗi phía server

Thông báo lỗi phía client thường chỉ là một phần của sự cố. Server log có thể cho biết role/database nào bị từ chối, quy tắc authentication nào khớp, query bị cancel do timeout, backend bị terminate, server restart/failover, lỗi disk/checkpoint/recovery, deadlock hoặc lock timeout.

Đường dẫn và cách truy cập log phụ thuộc cấu hình PostgreSQL, hệ điều hành, container hoặc nhà cung cấp cloud. Trên dịch vụ managed, xem log qua console/monitoring của nhà cung cấp thay vì tìm file trên máy client.

### 15.1. Thông tin hữu ích trong log

Một log line có thể chứa timestamp, PID, user, database, application_name, client address, SQLSTATE và thông điệp. Cấu hình `log_line_prefix` ảnh hưởng các trường xuất hiện.

Không bật log toàn bộ query/parameter một cách thiếu kiểm soát: query có thể chứa dữ liệu cá nhân, token hoặc thông tin bí mật.

### 15.2. SQLSTATE

PostgreSQL cung cấp SQLSTATE để ứng dụng phân loại lỗi:

| SQLSTATE | Ý nghĩa |
|---|---|
| `28P01` | Password authentication failed |
| `3D000` | Invalid catalog name/database không tồn tại |
| `42501` | Insufficient privilege |
| `42P01` | Undefined table |
| `57014` | Query canceled, thường do cancel/statement timeout |
| `53300` | Too many connections |
| `40001` | Serialization failure |
| `40P01` | Deadlock detected |

Thông điệp văn bản có thể thay đổi theo phiên bản/ngôn ngữ; xử lý ứng dụng nên dựa trên SQLSTATE và ngữ cảnh.

## 16. Quy trình chẩn đoán kết nối theo từng lớp

Khi không kết nối được, không nên đổi nhiều cấu hình cùng lúc. Thực hiện từ lớp thấp tới lớp cao để khoanh vùng.

~~~mermaid
flowchart TD
    A["Xác nhận cấu hình"] --> B{"DNS phân giải được?"}
    B -->|Không| C["Kiểm tra hostname, DNS, VPN"]
    B -->|Có| D{"TCP port truy cập được?"}
    D -->|Không| E["Kiểm tra listener, route, firewall"]
    D -->|Có| F["pg_isready: server accepting?"]
    F --> G["psql: TLS và authentication"]
    G --> H{"Đăng nhập thành công?"}
    H -->|Không| I["Kiểm tra CA, credential, pg_hba.conf"]
    H -->|Có| J["Kiểm tra CONNECT, schema và object privilege"]
    J --> K["Chạy truy vấn tối thiểu và xem log/pg_stat_activity"]
~~~

### Bước 1 — Xác nhận cấu hình

Kiểm tra host, port, database, username, TLS mode, CA và tên service. Xác nhận đúng môi trường dev/staging/production.

### Bước 2 — Kiểm tra DNS

Trên Windows PowerShell:

~~~powershell
Resolve-DnsName db.example.internal
~~~

Trên Linux/macOS:

~~~bash
nslookup db.example.internal
~~~

Nếu hostname không phân giải, kiểm tra DNS/VPN/private network và tên endpoint được cấp.

### Bước 3 — Kiểm tra TCP

Trên Windows:

~~~powershell
Test-NetConnection db.example.internal -Port 5432
~~~

Trên Linux có thể dùng `nc -vz host port` nếu công cụ có sẵn. TCP thất bại có thể do server không lắng nghe, firewall, route, security group hoặc sai port.

### Bước 4 — Kiểm tra PostgreSQL readiness

~~~bash
pg_isready -h db.example.internal -p 5432 -d shopdb -U app_reader
~~~

Nếu server từ chối hoặc không phản hồi, đối chiếu trạng thái server, port, listener, proxy và log.

### Bước 5 — Kiểm tra TLS và authentication thật

~~~bash
psql "host=db.example.internal port=5432 dbname=shopdb user=app_reader sslmode=verify-full" -W
~~~

Nếu pg_isready báo accepting nhưng psql không đăng nhập được, tập trung vào credential, TLS, pg_hba.conf hoặc quyền CONNECT.

### Bước 6 — Kiểm tra SQL và quyền

Sau khi đăng nhập:

~~~sql
SELECT current_database(), current_user, current_schema();
SELECT 1;
~~~

Sau đó chạy kiểm tra `has_schema_privilege`, `has_table_privilege` hoặc truy vấn nghiệp vụ tối thiểu.

### Bước 7 — Kiểm tra tải và trạng thái server

Nếu kết nối được nhưng query chậm, kiểm tra `pg_stat_activity`, wait events, transaction age, lock, CPU/I/O và log. Đừng coi mọi vấn đề chậm là lỗi mạng.

## 17. Các lỗi kết nối thường gặp và hướng xử lý

| Thông báo/triệu chứng | Lớp có thể lỗi | Kiểm tra tiếp |
|---|---|---|
| `could not translate host name` | DNS | Hostname, DNS, VPN |
| `connection refused` | TCP/listener | Service, port, firewall, proxy |
| `timeout expired` | DNS/network/TCP/pool | Route, security group, pool wait, server load |
| `no route to host` | Network | Route, VPN, firewall |
| `server does not support SSL` | TLS/config endpoint | Endpoint, sslmode, proxy |
| `certificate verify failed` | TLS trust/hostname | CA, expiry, SAN, hostname |
| `password authentication failed` | Authentication | Secret, username, auth config |
| `no pg_hba.conf entry` | Server auth rule | Client address, database, user, SSL mode |
| `database does not exist` | Database selection | Tên database, environment |
| `role does not exist` | Identity | Username/cluster |
| `permission denied for schema` | Authorization | USAGE/CREATE trên schema |
| `permission denied for table` | Authorization | Table/column privilege, membership |
| `too many clients already` | Capacity | Pool budget, leaked connection, max_connections |
| Query chạy mãi | Query/lock/resource | EXPLAIN, wait event, timeout, server load |

### 17.1. Authentication failed

Đừng gửi password trong chat hoặc ticket. Kiểm tra secret manager, username và môi trường; nếu cần reset credential, thực hiện qua quy trình bảo mật. Server log có thể giúp phân biệt sai password với quy tắc pg_hba không phù hợp.

### 17.2. No pg_hba.conf entry

`pg_hba.conf` kiểm soát client nào được xác thực vào database bằng phương thức nào. PostgreSQL xét các dòng theo thứ tự; dòng đầu tiên khớp được áp dụng. Cần DBA kiểm tra address, database, role, SSL và auth method.

Không thêm rule mở rộng như `0.0.0.0/0` chỉ để kết nối thành công. Giới hạn dải mạng và dùng TLS theo chính sách.

### 17.3. Too many connections

Kiểm tra số pool trên tất cả application replicas, connection leak, job chạy nền và kết nối quản trị. Không tự ý tăng `max_connections` khi chưa đánh giá memory và capacity.

### 17.4. Permission denied

Xác định `current_user`, đối tượng đầy đủ schema.table, hành động cần thực hiện và privilege còn thiếu. Kiểm tra RLS nếu SELECT chạy thành công nhưng không trả hàng như mong đợi.

## 18. Kiểm tra cấu hình server khi có quyền quản trị

Các truy vấn sau cần quyền phù hợp và chỉ nên thực hiện trên môi trường được phép.

### 18.1. Server có lắng nghe trên địa chỉ/port nào?

~~~sql
SHOW listen_addresses;
SHOW port;
~~~

`listen_addresses` quyết định địa chỉ server lắng nghe. Chỉ thay đổi khi hiểu phạm vi mạng và firewall; thay đổi tham số này thường cần restart PostgreSQL.

### 18.2. Kiểm tra TLS phía server

~~~sql
SHOW ssl;
SHOW ssl_min_protocol_version;
~~~

Các tham số và khả năng hiển thị phụ thuộc phiên bản/cấu hình. Không kết luận TLS của một kết nối cụ thể chỉ từ `SHOW ssl`; có thể xem thông tin connection trong `pg_stat_ssl` nếu có quyền:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    s.ssl,
    s.version,
    s.cipher
FROM pg_stat_activity AS a
LEFT JOIN pg_stat_ssl AS s USING (pid)
WHERE a.pid = pg_backend_pid();
~~~

### 18.3. Reload cấu hình

Một số thay đổi cấu hình PostgreSQL có thể áp dụng bằng reload; một số yêu cầu restart. Trên server tự quản trị, DBA có thể dùng service manager hoặc lệnh SQL phù hợp:

~~~sql
SELECT pg_reload_conf();
~~~

Lệnh này yêu cầu quyền thích hợp và chỉ reload các tham số hỗ trợ reload. Không thay thế restart khi tham số yêu cầu restart.

## 19. Quản lý service PostgreSQL cơ bản

Cách quản lý tiến trình phụ thuộc hệ điều hành và cách cài đặt.

### 19.1. Windows

Trên Windows, kiểm tra service:

~~~powershell
Get-Service *postgres*
~~~

Trạng thái service có thể là Running, Stopped hoặc các trạng thái chuyển tiếp. Tên service phụ thuộc phiên bản/installer. Việc start/stop/restart có thể cần quyền quản trị Windows.

Không stop service database đang dùng chung nếu chưa có lịch bảo trì và phê duyệt.

### 19.2. Linux với systemd

Trên một số bản phân phối:

~~~bash
sudo systemctl status postgresql
~~~

Tên unit có thể khác theo package/cluster, ví dụ unit có suffix phiên bản. Dùng lệnh đúng với hệ điều hành và cách cài đặt.

### 19.3. pg_ctl trên server tự quản trị

`pg_ctl` có thể start/stop/status một PostgreSQL server instance khi chạy đúng tài khoản OS và data directory:

~~~bash
pg_ctl status -D /path/to/data
~~~

Không chạy pg_ctl trên máy client để điều khiển server remote. Dịch vụ managed/cloud thường không cho truy cập trực tiếp OS/service manager; dùng control plane của nhà cung cấp.

### 19.4. Restart khác reload

- Reload đọc lại các cấu hình có thể reload mà không dừng backend.
- Restart dừng và khởi động lại server, ngắt connection hiện tại.
- Một số tham số chỉ có hiệu lực sau restart.

Đọc cột `context` trong tài liệu tham số PostgreSQL của phiên bản tương ứng trước khi thay đổi.

## 20. Kiểm tra query và kế hoạch thực thi

Khi kết nối thành công nhưng truy vấn chậm, dùng `EXPLAIN` để xem kế hoạch:

~~~sql
EXPLAIN
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;
~~~

Trong môi trường lab, có thể đo thực thi:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;
~~~

`EXPLAIN ANALYZE` thực thi câu lệnh. Với SELECT, nó chạy truy vấn; với DML, nó có thể thực sự thay đổi dữ liệu. Không chạy EXPLAIN ANALYZE trên câu UPDATE/DELETE production chỉ để “xem thử” nếu chưa có transaction/rollback và đánh giá tác động phù hợp.

pgAdmin có thể hiển thị graphical plan cho truy vấn. Đọc estimated rows, actual rows, buffers và node scan; không chỉ nhìn tổng execution time của một lần chạy.

## 21. Thao tác an toàn trong CLI và GUI

Các nguyên tắc vận hành:

1. Xác nhận tên server, database, role và môi trường trước khi chạy DDL/DML.
2. Dùng role có quyền tối thiểu; không dùng superuser cho truy vấn thường ngày.
3. Dùng parameterized query trong ứng dụng.
4. Với UPDATE/DELETE quan trọng, chạy SELECT kiểm tra điều kiện trước.
5. Dùng transaction khi cần nhóm nhiều thay đổi thành một đơn vị nguyên tử.
6. Kiểm tra số hàng bị ảnh hưởng.
7. Backup và xác nhận khả năng restore trước thao tác thay đổi lớn.
8. Không chạy script chưa đọc hoặc chưa biết tác dụng.
9. Không dùng DROP/TRUNCATE/--clean chỉ để thử.
10. Không ghi password, token hoặc dữ liệu nhạy cảm vào log.
11. Lưu lại command, thời điểm, môi trường và kết quả theo quy trình change management.
12. Dừng và hỏi DBA khi thao tác vượt quyền hoặc có thể ảnh hưởng dịch vụ.

### 21.1. Dùng transaction cho thao tác có thể rollback

~~~sql
BEGIN;

UPDATE app.customers
SET display_name = 'Lan Nguyen'
WHERE customer_id = 42;

SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;

-- Nếu kết quả đúng:
COMMIT;

-- Nếu kết quả không đúng, thay COMMIT bằng ROLLBACK.
~~~

Transaction không bảo vệ khỏi mọi hậu quả bên ngoài database; ví dụ gửi email hoặc gọi API trong lúc transaction đang mở không tự rollback được.

### 21.2. Kiểm tra trước khi chạy script

Đọc nội dung file, xác định lệnh DDL/DML, transaction boundary, quyền cần thiết, database đích và khả năng chạy lại (idempotency). Với script migration, kiểm tra backup và kế hoạch rollback.

## 22. Phòng thực nghiệm: chẩn đoán một kết nối PostgreSQL

Thực hiện trong môi trường lab hoặc database được cấp.

### Bước 1 — Xác minh client tools

~~~bash
psql --version
pg_isready --version
~~~

### Bước 2 — Kiểm tra readiness

~~~bash
pg_isready -h db-lab.example.internal -p 5432 -d shopdb -U lab_reader
~~~

Ghi nhận exit code và thông điệp.

### Bước 3 — Kết nối thật

~~~bash
psql -h db-lab.example.internal -p 5432 -U lab_reader -d shopdb -W
~~~

Nhập credential qua prompt hoặc secret mechanism của lab.

### Bước 4 — Xác nhận identity và endpoint

~~~sql
\conninfo

SELECT
    current_database(),
    session_user,
    current_user,
    inet_server_addr(),
    inet_server_port(),
    pg_backend_pid();
~~~

### Bước 5 — Kiểm tra quyền

~~~sql
SELECT
    has_database_privilege(current_user, current_database(), 'CONNECT'),
    has_schema_privilege(current_user, 'app', 'USAGE'),
    has_table_privilege(current_user, 'app.customers', 'SELECT');
~~~

### Bước 6 — Chạy truy vấn nghiệp vụ tối thiểu

~~~sql
SELECT customer_id, display_name
FROM app.customers
ORDER BY customer_id
LIMIT 5;
~~~

Nếu lỗi, ghi lại SQLSTATE, thông điệp đã loại bỏ secret và đối tượng bị từ chối.

### Bước 7 — Quan sát session

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE pid = pg_backend_pid();
~~~

### Bước 8 — Thoát và ghi nhận kết quả

~~~sql
\q
~~~

Ghi nhận: pg_isready có nhận server không; psql có xác thực thành công không; SQL identity có đúng môi trường không; role có quyền trên schema/table không; truy vấn tối thiểu có thành công không.

## 23. Checklist kiểm tra kết nối và vận hành cơ bản

1. Đã xác nhận đúng host, port, database và username chưa?
2. Client tools có phiên bản tương thích không?
3. DNS có phân giải hostname không?
4. TCP port có thể truy cập từ máy client không?
5. pg_isready có báo server accepting không?
6. TLS có xác minh CA và hostname đúng không?
7. psql/pgAdmin có đăng nhập thật thành công không?
8. `current_database()` và `current_user` có đúng môi trường không?
9. Role có CONNECT, USAGE schema và object privilege cần thiết không?
10. Query tối thiểu có chạy thành công không?
11. psql meta-command và SQL có được phân biệt đúng không?
12. Script có `ON_ERROR_STOP` hoặc cơ chế xử lý lỗi phù hợp không?
13. COPY/`\copy` có dùng đúng filesystem phía server/client không?
14. Backup có được tạo, kiểm tra và restore thử không?
15. pgAdmin đang kết nối đúng server/database trước thao tác thay đổi không?
16. Pool/session/connection có được theo dõi không?
17. Log có đủ thông tin chẩn đoán nhưng không lộ secret không?
18. Query chậm có được kiểm tra wait event và EXPLAIN không?
19. Service reload/restart có đúng quyền và lịch bảo trì không?
20. Thao tác DDL/DML có được review, backup và kiểm soát tác động không?

## 24. Bài tập tự luyện có đáp án

### Bài 1 — psql

Công cụ nào cho phép chạy SQL tương tác từ terminal PostgreSQL?

**Đáp án:** `psql`, một client dòng lệnh kết nối tới PostgreSQL server.

### Bài 2 — pg_isready

`pg_isready` trả exit code 0. Điều đó có chứng minh password đúng không?

**Đáp án:** Không. Nó kiểm tra server có nhận kết nối hay không; cần psql đăng nhập thật để xác minh authentication.

### Bài 3 — Authentication và authorization

psql đăng nhập thành công nhưng SELECT bảng bị `permission denied`. Lỗi nằm ở lớp nào?

**Đáp án:** Authorization. Kết nối và xác thực đã thành công, nhưng role thiếu privilege cần thiết trên schema/table/column hoặc bị policy giới hạn.

### Bài 4 — psql meta-command

`\dt` có phải câu SQL gửi tới server không?

**Đáp án:** Không. Đây là meta-command do psql xử lý. Driver ứng dụng không thể gửi nó như SQL thông thường.

### Bài 5 — Chuyển database

Trong psql, lệnh nào chuyển sang database `shopdb`?

**Đáp án:** `\c shopdb`.

### Bài 6 — Kiểm tra identity

Câu SQL nào cho biết database và role hiện tại?

**Đáp án:** `SELECT current_database(), current_user;`.

### Bài 7 — COPY và \copy

`\copy` đọc file từ máy nào?

**Đáp án:** Máy đang chạy psql. SQL `COPY` dùng filesystem phía database server.

### Bài 8 — TLS

`sslmode=verify-full` xác minh những gì?

**Đáp án:** Certificate chain và hostname của server theo CA tin cậy được cấu hình.

### Bài 9 — pgAdmin

Tên server trong tab General của pgAdmin có phải hostname thật không?

**Đáp án:** Không. Đó là nhãn hiển thị; hostname thật nằm trong thông tin kết nối.

### Bài 10 — Backup

`pg_dump` thông thường backup một database hay toàn cluster?

**Đáp án:** Một database. Role và global objects cần được backup riêng theo chính sách, ví dụ `pg_dumpall --globals-only`.

### Bài 11 — Restore

Có file dump nghĩa là backup chắc chắn khôi phục được không?

**Đáp án:** Không. Cần kiểm tra archive và restore thử vào môi trường cô lập, xác minh schema, dữ liệu và truy vấn.

### Bài 12 — Too many connections

Ứng dụng báo too many connections. Có nên tăng `max_connections` ngay không?

**Đáp án:** Không. Trước hết kiểm tra tổng pool qua mọi instance, connection leak, worker, monitoring và capacity server.

### Bài 13 — pg_stat_activity

View nào cho biết các backend/session đang kết nối?

**Đáp án:** `pg_stat_activity`.

### Bài 14 — Permission denied for schema

Role có SELECT trên bảng nhưng không có USAGE schema. Truy cập bảng có thành công không?

**Đáp án:** Thông thường không. Role cần quyền USAGE trên schema ngoài privilege trên bảng.

### Bài 15 — Connection refused

DNS đã phân giải nhưng TCP connection bị refused. Nên kiểm tra gì?

**Đáp án:** PostgreSQL listener, port, service status, firewall, proxy và endpoint.

### Bài 16 — Certificate verify failed

Có nên chuyển ngay sang bỏ xác minh TLS để kết nối được không?

**Đáp án:** Không. Kiểm tra CA, certificate expiry, hostname/SAN và cấu hình endpoint; giữ xác minh theo chính sách bảo mật.

### Bài 17 — SQLSTATE

SQLSTATE `42501` thường biểu thị điều gì?

**Đáp án:** Insufficient privilege — role không có quyền thực hiện thao tác.

### Bài 18 — Service reload

`pg_reload_conf()` có thay thế restart cho mọi tham số không?

**Đáp án:** Không. Chỉ các tham số hỗ trợ reload mới áp dụng; tham số yêu cầu restart vẫn cần restart theo quy trình vận hành.

### Bài 19 — EXPLAIN ANALYZE

`EXPLAIN ANALYZE` có thực thi câu lệnh không?

**Đáp án:** Có. Với DML, nó có thể thay đổi dữ liệu thật. Chỉ dùng khi đã đánh giá tác động và có transaction/rollback phù hợp trong lab.

### Bài 20 — Quy trình chẩn đoán

Hãy nêu thứ tự hợp lý khi psql không kết nối được.

**Đáp án:** Kiểm tra cấu hình → DNS → TCP → pg_isready → TLS/authentication bằng psql → quyền database/schema/object → truy vấn thực tế → server logs và tải hệ thống.

## 25. Ghi nhớ cốt lõi

**Công cụ dòng lệnh và giao diện quản trị giúp quan sát, truy vấn và vận hành PostgreSQL; chúng không thay thế việc hiểu đúng lớp kết nối và quyền truy cập.**

Hãy nhớ:

- `psql` dùng để chạy SQL và meta-command; `pg_isready` chỉ kiểm tra readiness.
- Kết nối thành công chưa chứng minh role có quyền đọc/ghi dữ liệu.
- pgAdmin giúp duyệt đối tượng và chạy Query Tool, nhưng thao tác GUI vẫn có thể thay đổi dữ liệu thật.
- `\copy` dùng file phía client; `COPY` dùng file phía server.
- `pg_dump` là backup logic cho một database; cần kiểm tra và restore thử.
- Kiểm tra kết nối theo lớp DNS → TCP → TLS → authentication → authorization → query.
- Dùng `pg_stat_activity`, server logs và SQLSTATE để chẩn đoán.
- Không chia sẻ password, không mở mạng rộng tùy tiện và không dùng superuser cho tác vụ thường ngày.
- Xác nhận đúng môi trường, database và role trước DDL/DML hoặc thao tác phá hủy.
- Theo dõi, backup, kiểm thử restore và ghi lại thay đổi theo quy trình vận hành.

Một quy trình vận hành tốt giúp người làm kỹ thuật **xác định đúng server, đăng nhập đúng danh tính, hiểu quyền đang có, kiểm tra được trạng thái và xử lý lỗi có căn cứ**. Đây là nền tảng để kết nối và quản trị database an toàn, nhất quán trong suốt vòng đời hệ thống.
