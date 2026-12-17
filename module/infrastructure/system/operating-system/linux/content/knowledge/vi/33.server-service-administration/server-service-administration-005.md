# Cài PostgreSQL hoặc MariaDB và giới hạn kết nối theo nhu cầu

## Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này chọn **PostgreSQL** để thực hành một cấu hình hoàn chỉnh trên Ubuntu. Không cần cài PostgreSQL và MariaDB cùng lúc. Nếu ứng dụng bắt buộc dùng MariaDB, phải dùng đúng tài liệu và mô hình tài khoản của MariaDB, không chuyển nguyên cú pháp PostgreSQL sang hệ quản trị khác.

Sau bài học, bạn có thể:

- Cài gói bằng APT, nhận diện đúng phiên bản, cluster và cổng dịch vụ.
- Phân biệt địa chỉ lắng nghe, luật xác thực, quyền SQL và số kết nối.
- Chỉ cho một ứng dụng trên cùng máy truy cập đúng cơ sở dữ liệu bằng tài khoản riêng.
- Kiểm chứng cả truy cập được phép lẫn truy cập phải bị từ chối, rồi khôi phục cấu hình khi cần.

**Điều kiện thực hành:** máy ảo Ubuntu Server 24.04 LTS mới, dùng systemd, có quyền `sudo`, dùng kho Ubuntu chính thức và chưa có workload PostgreSQL. Các lệnh bên dưới dành cho PostgreSQL 16, cluster `main`, cổng `5432`. Đây là hướng dẫn để người học chạy, không phải biên bản một hệ thống đã được cài hoặc kiểm thử.

Không thay toàn bộ luật truy cập trên máy đang phục vụ người dùng theo bài này. Với hệ thống có dữ liệu, cần kiểm kê ứng dụng phụ thuộc, sao lưu dữ liệu có khả năng phục hồi và bố trí thời gian gián đoạn trước khi thay đổi.

## 1. Chốt nhu cầu trước khi mở cổng

Tình huống duy nhất trong bài:

- Một ứng dụng đọc trạng thái chạy trực tiếp trên cùng máy Ubuntu với PostgreSQL.
- Ứng dụng dùng database `lesson_db`, role `lesson_app`.
- Ứng dụng chỉ cần đọc bảng `app.healthcheck`, không tạo bảng, ghi dữ liệu hoặc quản trị máy chủ.
- Hai tiến trình ứng dụng, mỗi tiến trình có pool tối đa ba kết nối.
- Không có nhu cầu truy cập database trực tiếp từ LAN hoặc Internet.

Thiết kế tương ứng:

| Lớp kiểm soát | Quyết định trong bài | Câu hỏi được giải quyết |
|---|---|---|
| Địa chỉ lắng nghe | Chỉ `127.0.0.1:5432` | Kết nối TCP có thể đến từ đâu? |
| Xác thực | Đúng database, role, địa chỉ loopback; dùng SCRAM | Ai được đăng nhập và bằng cách nào? |
| Quyền SQL | `CONNECT`, `USAGE` và `SELECT` đúng đối tượng | Sau đăng nhập được làm gì? |
| Số phiên | Role tối đa 8; toàn máy chủ tối đa 30 | Một ứng dụng có thể chiếm bao nhiêu kết nối? |

Bốn lớp này không thay thế nhau. Mật khẩu đúng không tự cấp quyền đọc bảng; firewall cho phép một cổng cũng không khiến dịch vụ tự lắng nghe trên card mạng.

`listen_addresses` điều khiển giao diện nhận TCP. Chuỗi rỗng tắt TCP nhưng vẫn có thể dùng Unix socket; bài chọn loopback để ứng dụng thực hành xác thực mật khẩu mà không mở dịch vụ ra mạng ngoài. Thay `listen_addresses` hoặc `max_connections` cần khởi động lại máy chủ PostgreSQL. Xem [tham số kết nối PostgreSQL 16](https://www.postgresql.org/docs/16/runtime-config-connection.html).

> `localhost` bên trong container hoặc máy ảo khác không phải loopback của máy chủ database. Bài này không dùng container; đừng sửa thành lắng nghe mọi địa chỉ chỉ để chữa nhầm mô hình mạng.

## 2. Cài gói và xác định đúng dịch vụ

Trong terminal Ubuntu:

```bash
sudo apt update
apt-cache policy postgresql-16 postgresql-client-16
sudo apt install postgresql-16 postgresql-client-16
sudo systemctl enable --now postgresql
pg_lsclusters
```

Kiểm tra nguồn gói và bản cài dự kiến trước khi xác nhận APT. Nếu không có candidate từ kho Ubuntu phù hợp, kiểm tra phiên bản hệ điều hành và cấu hình kho; không thêm kho không rõ nguồn hoặc dùng script cài đặt ngẫu nhiên.

Ubuntu cung cấp cách cài PostgreSQL qua APT và bố trí cấu hình theo phiên bản trong `/etc/postgresql/<version>/main`. Tham khảo [hướng dẫn PostgreSQL của Ubuntu Server](https://ubuntu.com/server/docs/how-to/databases/install-postgresql/).

`pg_lsclusters` phải cho thấy cluster mục tiêu `16/main` có trạng thái `online`, cổng `5432`. Công cụ cũng cho biết thư mục dữ liệu và file log. Ở đây “cluster” là một instance PostgreSQL quản lý một tập database, không hàm ý hệ thống nhiều máy. Xem [pg_lsclusters của postgresql-common](https://manpages.debian.org/bookworm/postgresql-common/pg_lsclusters.1.en.html).

Nếu thấy nhiều cluster, phiên bản khác, cổng khác hoặc cluster chưa tồn tại, dừng phần thay đổi để xác định đúng đích. Không xóa hay khởi tạo lại cluster để làm cho đầu ra giống bài.

Kiểm tra tiến trình cluster, không chỉ service tổng:

```bash
sudo systemctl status postgresql@16-main --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d postgres
```

Trong `psql`:

```sql
SELECT version();
SHOW config_file;
SHOW hba_file;
SHOW data_directory;
SHOW port;
\q
```

- `postgres` sau `sudo -u` là tài khoản hệ điều hành chạy lệnh quản trị.
- Role PostgreSQL `postgres` là tài khoản quản trị bên trong database.
- `-h /var/run/postgresql` chọn Unix socket; `-h 127.0.0.1` chọn TCP.
- `-X` bỏ qua file khởi tạo cá nhân của `psql`, giúp thao tác thực hành ít phụ thuộc tùy biến máy.

Ubuntu thường dùng `peer` cho Unix socket: xác thực dựa vào danh tính hệ điều hành, không phải mật khẩu TCP. Vì vậy, giữ đường quản trị `sudo -u postgres` qua socket. Không đổi sang `trust` để bỏ qua lỗi đăng nhập.

Các đường dẫn từ `SHOW` phải khớp với cluster đang học. Phần tiếp theo chỉ dùng:

```text
/etc/postgresql/16/main/postgresql.conf
/etc/postgresql/16/main/pg_hba.conf
```

## 3. Sao lưu cấu hình trước khi sửa

Trong cùng terminal Bash:

```bash
BACKUP_DIR="/root/pg-local-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 700 "$BACKUP_DIR"
sudo cp -a /etc/postgresql/16/main/postgresql.conf "$BACKUP_DIR/"
sudo cp -a /etc/postgresql/16/main/pg_hba.conf "$BACKUP_DIR/"
printf 'Ban sao cau hinh: %s\n' "$BACKUP_DIR"
```

Ghi lại đường dẫn được in ra để có thể khôi phục từ một terminal khác. Nếu lệnh sao lưu lỗi, chưa sửa cấu hình.

Bản sao hai file này chỉ phục hồi **cấu hình**, không phải bản sao lưu database. Không sao chép nóng thư mục dữ liệu rồi mặc định đó là bản backup nhất quán.

## 4. Tạo role ứng dụng với quyền tối thiểu

Mở lại phiên quản trị:

```bash
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d postgres
```

Chạy tương tác trong `psql`:

```sql
\set ON_ERROR_STOP on

SET password_encryption = 'scram-sha-256';

CREATE ROLE lesson_app
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    CONNECTION LIMIT 8;

\password lesson_app
```

Tại lời nhắc `\password`, nhập mật khẩu dài, riêng cho bài thực hành và xác nhận lại; không gõ mật khẩu thành lệnh SQL trong lịch sử terminal. `password_encryption` có hiệu lực khi đặt mật khẩu, không tự chuyển đổi những mật khẩu đã lưu trước đó. Xem [xác thực mật khẩu và SCRAM](https://www.postgresql.org/docs/16/auth-password.html) và [lệnh password của psql](https://www.postgresql.org/docs/16/app-psql.html).

Tiếp tục trong cùng phiên:

```sql
CREATE DATABASE lesson_db OWNER postgres;

REVOKE ALL ON DATABASE lesson_db FROM PUBLIC;
GRANT CONNECT ON DATABASE lesson_db TO lesson_app;

\connect lesson_db

REVOKE ALL ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA app AUTHORIZATION postgres;

CREATE TABLE app.healthcheck (
    id integer PRIMARY KEY,
    note text NOT NULL
);

INSERT INTO app.healthcheck (id, note)
VALUES (1, 'local database ready');

GRANT USAGE ON SCHEMA app TO lesson_app;
GRANT SELECT ON TABLE app.healthcheck TO lesson_app;

\q
```

Role ứng dụng không sở hữu database hay bảng. Quản trị viên tạo đối tượng; ứng dụng chỉ được đọc. `PUBLIC` là tập hợp mọi role, không phải tên một tài khoản để ứng dụng đăng nhập. Việc thu hồi quyền trong đoạn trên chỉ nhắm database và schema mới của bài. `GRANT CONNECT` không tự cấp quyền đối với schema hoặc bảng. Xem [GRANT](https://www.postgresql.org/docs/16/sql-grant.html).

Các lệnh tạo đối tượng không phải script chạy lặp tùy ý. Nếu tên đã tồn tại hoặc một lệnh lỗi, dừng để kiểm tra trạng thái; không tự `DROP DATABASE` hoặc cấp thêm quyền rộng để vượt lỗi.

## 5. Giới hạn địa chỉ lắng nghe và số kết nối

Mở đúng file đã đối chiếu:

```bash
sudoedit /etc/postgresql/16/main/postgresql.conf
```

Đặt các giá trị sau, sửa các mục tương ứng thay vì chèn nhiều bản cấu hình mâu thuẫn:

```conf
listen_addresses = '127.0.0.1'
port = 5432
max_connections = 30
superuser_reserved_connections = 3
reserved_connections = 0
```

Đây là ngân sách nhỏ cho lab, không phải bộ thông số tối ưu cho mọi máy chủ:

- Pool ứng dụng dự kiến dùng tối đa `2 × 3 = 6` kết nối.
- Role có hạn mức 8, còn khoảng đệm cho hai phiên thao tác riêng.
- Với cấu hình trên, tối đa 27 slot phục vụ kết nối thông thường trước vùng ba slot dành cho superuser.
- Hạn mức role nằm trong giới hạn toàn máy chủ, không cộng thành `30 + 8`.

Các slot dự phòng vẫn thuộc tổng 30. Chúng không bảo đảm cứu được dịch vụ khi hết RAM, đĩa hoặc tài nguyên hệ điều hành. Tăng `max_connections` cần đánh giá tài nguyên và workload, không chỉ thay một con số.

`CONNECTION LIMIT` của role giới hạn phiên thông thường đồng thời, không phải số câu SQL mỗi giây. Kết nối nhàn rỗi vẫn là kết nối; giới hạn role không áp dụng cho superuser và việc kiểm tra hạn mức có tính gần đúng khi nhiều phiên đến đồng thời. Vì vậy, không kiểm thử hạn mức bằng role `postgres`. Xem [CREATE ROLE](https://www.postgresql.org/docs/16/sql-createrole.html).

## 6. Chỉ cho phép đúng tổ hợp database và role

Mở file:

```bash
sudoedit /etc/postgresql/16/main/pg_hba.conf
```

**Chỉ với cluster lab mới, không có ứng dụng khác**, thay các luật truy cập đang hoạt động bằng bộ luật dưới đây. Có thể giữ phần chú thích; không để các luật cho phép rộng hoặc chỉ thị include khác chen trước bộ luật này.

```conf
# Quan tri qua Unix socket bang tai khoan he dieu hanh postgres.
local   all         postgres                            peer

# Khong cho cac role khac dung Unix socket trong bai nay.
local   all         all                                 reject

# Ung dung doc trang thai: dung database, role va IPv4 loopback.
host    lesson_db   lesson_app    127.0.0.1/32            scram-sha-256

# Tu choi cac ket noi TCP con lai.
host    all         all           0.0.0.0/0               reject
host    all         all           ::/0                    reject
```

`local` áp dụng Unix socket; `host` áp dụng TCP. PostgreSQL chọn luật đầu tiên khớp kiểu kết nối, database, role và địa chỉ; xác thực thất bại không chuyển xuống luật sau. Không có luật khớp cũng bị từ chối. Hai dòng `/0` ở cuối là **từ chối**, không phải mở truy cập toàn mạng. Xem [quy tắc pg_hba.conf](https://www.postgresql.org/docs/16/auth-pg-hba-conf.html).

Thiết kế này giữ quản trị qua socket, chỉ cho `lesson_app` dùng TCP tới `lesson_db`, và không cho role quản trị đăng nhập bằng TCP. Dòng cho phép cần đúng `127.0.0.1/32`; ứng dụng trong bài cũng phải dùng `127.0.0.1`, không tự đổi sang `::1`.

Không cần thêm luật firewall mở cổng 5432 cho mô hình cùng máy. Có thể xem chính sách hiện có bằng `sudo ufw status verbose` nếu máy dùng UFW; không bật, tắt hoặc xóa firewall khi đang SSH chỉ để làm bài. Loopback không bảo vệ trước quản trị viên hệ điều hành hoặc một máy chủ đã bị chiếm quyền.

## 7. Kiểm tra file, áp dụng và xác nhận cấu hình đang chạy

Trước khi khởi động lại, mở phiên quản trị qua socket và kiểm tra nội dung file:

```bash
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d postgres
```

```sql
SELECT sourcefile, sourceline, name, setting, applied, error
FROM pg_file_settings
WHERE error IS NOT NULL;

SELECT file_name, line_number, error
FROM pg_hba_file_rules
WHERE error IS NOT NULL;

\q
```

Sửa mọi lỗi cú pháp, tên tham số hoặc giá trị không hợp lệ trước khi áp dụng. Nếu thông báo chỉ ra tham số cần restart, đối chiếu với thay đổi dự kiến ở bước 5. Không bỏ qua một lỗi chưa hiểu. Truy vấn HBA không được còn dòng lỗi.

Hai view trên phản ánh **file hiện nằm trên đĩa**, không xác nhận cấu hình đã được tiến trình nạp. Việc kiểm tra cú pháp cũng không chứng minh luật cho phép/từ chối đúng ý định. Xem [pg_file_settings](https://www.postgresql.org/docs/16/view-pg-file-settings.html) và [pg_hba_file_rules](https://www.postgresql.org/docs/16/view-pg-hba-file-rules.html).

Vì đã đổi listener và giới hạn toàn máy chủ, khởi động lại cluster lab:

```bash
sudo pg_ctlcluster 16 main restart
pg_lsclusters
sudo systemctl status postgresql@16-main --no-pager
sudo ss -ltnp '( sport = :5432 )'
```

Restart ngắt các phiên hiện có. Nếu chỉ sửa HBA ở lần quản trị sau, có thể dùng `sudo pg_ctlcluster 16 main reload` và thử một kết nối mới; reload HBA không tự thu hồi phiên đã đăng nhập. Xem [pg_ctlcluster](https://manpages.debian.org/bookworm/postgresql-common/pg_ctlcluster.1.en.html).

Đầu ra `ss` phải cho thấy TCP `127.0.0.1:5432`; không có `0.0.0.0:5432`, `[::]:5432` hoặc IP LAN cho cluster này. Nếu khác, kiểm tra cluster, file cấu hình và nguồn ghi đè.

Đối chiếu giá trị thực tế:

```bash
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d postgres
```

```sql
SELECT name, setting, sourcefile, pending_restart
FROM pg_settings
WHERE name IN (
    'listen_addresses',
    'port',
    'max_connections',
    'superuser_reserved_connections',
    'reserved_connections'
)
ORDER BY name;

SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolconnlimit
FROM pg_roles
WHERE rolname = 'lesson_app';

\q
```

Giá trị phải khớp bước 5; `pending_restart` phải là `false` sau restart thành công. Role ứng dụng phải có ba cờ quyền quản trị ở trên là `false` và `rolconnlimit = 8`. Nếu `sourcefile` khác file vừa sửa, điều tra nguồn ghi đè thay vì chèn tiếp cấu hình. Xem [pg_settings](https://www.postgresql.org/docs/16/view-pg-settings.html).

## 8. Kiểm chứng quyền được phép và quyền phải bị chặn

### 8.1. Đọc được đúng bảng

Chạy bằng người dùng terminal thông thường:

```bash
psql -X -h 127.0.0.1 -p 5432 -U lesson_app -d lesson_db -W \
  -c "SELECT current_user, current_database(), inet_server_addr(), inet_server_port(); SELECT * FROM app.healthcheck;"
```

Nhập mật khẩu ở lời nhắc, không ghi mật khẩu vào URI, câu lệnh shell hoặc tài liệu chia sẻ. Kết quả mong đợi: role `lesson_app`, database `lesson_db`, địa chỉ server `127.0.0.1`, cổng `5432` và một dòng trạng thái.

### 8.2. Không được chuyển sang database quản trị

```bash
psql -X -h 127.0.0.1 -p 5432 -U lesson_app -d postgres -W \
  -c "SELECT current_database();"
```

Kết quả mong đợi: bị HBA từ chối dù nhập đúng mật khẩu. Đích database không khớp dòng cho phép. Nếu đăng nhập thành công, kiểm tra lại thứ tự luật và việc đã nạp đúng HBA.

### 8.3. Đăng nhập được nhưng không có quyền ghi

```bash
psql -X -h 127.0.0.1 -p 5432 -U lesson_app -d lesson_db -W \
  -c "BEGIN; UPDATE app.healthcheck SET note = 'should not persist' WHERE id = 1; ROLLBACK;"
```

Kết quả mong đợi: `permission denied` đối với bảng. Transaction bảo đảm thay đổi không được lưu ngay cả khi vô tình cấp quyền ghi. Đây là kiểm tra quyền SQL, khác với lỗi mạng hoặc lỗi mật khẩu.

### 8.4. Kiểm tra hạn mức có kiểm soát

Chỉ trong lab, khi ứng dụng chưa chạy:

1. Mở lần lượt tám terminal, mỗi terminal kết nối `lesson_app` vào `lesson_db` bằng lệnh `psql` tương tự nhưng bỏ `-c`; giữ các phiên ở dấu nhắc.
2. Thử mở thêm một phiên cùng role. Kỳ vọng lỗi quá nhiều kết nối cho role.
3. Đóng các phiên bằng `\q`; xác nhận có thể kết nối lại.

Không tạo vòng lặp mở hàng nghìn phiên để thử cấu hình. Nếu đang có một phiên `lesson_app` khác, số terminal mở thêm được sẽ ít hơn tám.

Có thể quan sát từ phiên quản trị:

```sql
SELECT usename, datname, state, count(*) AS sessions
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY usename, datname, state
ORDER BY usename, datname, state;
```

`idle` nghĩa là phiên vẫn mở, không phải slot đã được trả lại. Dùng thống kê này để phát hiện pool vượt dự kiến hoặc kết nối bị giữ quá lâu; không tùy tiện ngắt phiên trên hệ thống thật. Xem [pg_stat_activity](https://www.postgresql.org/docs/16/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

## 9. Chẩn đoán theo lớp, không nới quyền để chữa lỗi

| Dấu hiệu | Kiểm tra trước | Không nên làm |
|---|---|---|
| `connection refused` | Cluster có online, cổng đúng, `ss` có listener không | Đổi HBA sang `trust` |
| Kết nối treo hoặc timeout | Đúng máy/namespace, tuyến mạng và firewall | Tắt toàn bộ firewall |
| `peer authentication failed` | Lệnh quản trị có chạy bằng OS user `postgres` và Unix socket không | Bỏ xác thực quản trị |
| `pg_hba.conf rejects connection` hoặc không có luật phù hợp | Địa chỉ, database, role, thứ tự luật và lần nạp cấu hình | Cho phép mọi địa chỉ và mọi role |
| `password authentication failed` | Đúng role, mật khẩu đã đặt, client hỗ trợ SCRAM | Nhét mật khẩu vào lệnh để thử |
| `permission denied for schema/table` | `USAGE` schema và quyền đúng bảng | Cấp superuser hoặc `GRANT ALL` hàng loạt |
| Quá nhiều kết nối | Số tiến trình × kích thước pool, phiên idle và giới hạn role/server | Tăng `max_connections` liên tục |

Xem log đúng cluster khi cần:

```bash
sudo journalctl -u postgresql@16-main -n 50 --no-pager
```

Một phần thông báo có thể nằm ở file log được `pg_lsclusters` chỉ ra. Service tổng `postgresql.service` có thể hiện `active (exited)`; không dùng riêng trạng thái đó để kết luận cluster đã phục vụ SQL. Trước khi chia sẻ log, bỏ thông tin riêng tư hoặc nội dung truy vấn nhạy cảm.

## 10. Khôi phục và tiêu chí hoàn thành

Nếu cluster không lên sau khi sửa cấu hình, dùng terminal có `sudo` để phục hồi hai file từ bản sao đã tạo:

```bash
# Neu da doi terminal, gan lai BACKUP_DIR bang duong dan da ghi o buoc 3.
sudo cp -a "$BACKUP_DIR/postgresql.conf" /etc/postgresql/16/main/postgresql.conf
sudo cp -a "$BACKUP_DIR/pg_hba.conf" /etc/postgresql/16/main/pg_hba.conf
sudo pg_ctlcluster 16 main restart
pg_lsclusters
```

Xác nhận biến `BACKUP_DIR` đang trỏ đúng thư mục trước khi chạy. Khôi phục cấu hình không xóa role, database hoặc bảng đã tạo bằng SQL; nó cũng không bảo đảm giữ chính sách giới hạn mới. Phải kiểm tra lại listener và truy cập sau khôi phục. Không dùng `apt purge`, xóa thư mục dữ liệu hoặc tạo lại cluster như một thao tác sửa cấu hình.

Bài hoàn thành khi:

- Cluster đúng phiên bản/cổng hoạt động và cấu hình đang chạy đúng giá trị đã chọn.
- Listener chỉ ở IPv4 loopback; không mở cổng database ra mạng ngoài.
- Role ứng dụng đọc được bảng trạng thái nhưng không ghi được.
- Role ứng dụng không đăng nhập được vào database quản trị qua TCP.
- Hạn mức kết nối được đối chiếu và các phiên kiểm thử đã đóng.
- Có bản sao cấu hình và biết phạm vi phục hồi của bản sao đó.

Nếu sau này ứng dụng chuyển sang máy khác, đó là một thay đổi thiết kế cần phê duyệt riêng: chỉ bind địa chỉ riêng cần thiết, chỉ cho nguồn ứng dụng cụ thể trong HBA và firewall, dùng TLS với kiểm chứng danh tính server, và kiểm tra cả IPv4/IPv6. Không mang nguyên cấu hình loopback này sang rồi “sửa nhanh” bằng cách mở mọi nguồn.

## 11. Tự kiểm tra

**Câu hỏi**

1. Tăng từ hai lên ba tiến trình ứng dụng nhưng giữ pool ba kết nối mỗi tiến trình có còn phù hợp hạn mức role không?
2. Tại sao một lệnh `psql` thành công qua Unix socket chưa chứng minh ứng dụng TCP đăng nhập được?
3. Chỉ sửa `pg_hba.conf` rồi reload có làm cho listener mới xuất hiện hoặc ngắt phiên đã đăng nhập không?

**Tự đối chiếu**

1. Nhu cầu cực đại thành `3 × 3 = 9`, vượt hạn mức role 8. Có thể giảm pool mỗi tiến trình xuống hai để tổng là 6, hoặc đánh giá lại ngân sách và nhu cầu trước khi đổi hạn mức. Không tự tăng giới hạn toàn máy chủ.
2. Socket và TCP đi qua các loại luật khác nhau; phiên quản trị `peer` cũng dùng danh tính khác role ứng dụng. Cần thử đúng địa chỉ, cổng, database, role và phương thức của ứng dụng.
3. Không. Listener cần thay cấu hình tương ứng và restart; HBA được nạp lại kiểm soát các lần kết nối mới, không tự thu hồi phiên cũ.

Điểm cốt lõi của quản trị dịch vụ database trên Linux là **chỉ mở đúng đường truy cập cần dùng, cấp đúng quyền sau đăng nhập và kiểm chứng cả những điều phải bị chặn**.
