# Tạo cơ sở dữ liệu thử nghiệm, tài khoản và bộ dữ liệu mẫu

## 1. Vì sao cần một môi trường cơ sở dữ liệu thử nghiệm?

Trước khi phát hành một chức năng đặt hàng mới, nhóm phát triển cần kiểm tra câu SQL, constraint, quyền truy cập và cách ứng dụng xử lý dữ liệu. Thử trực tiếp trên cơ sở dữ liệu production có thể làm thay đổi dữ liệu thật, ảnh hưởng người dùng hoặc làm lộ thông tin nhạy cảm. Một môi trường thử nghiệm riêng giúp nhóm kiểm tra hành vi của database trong phạm vi có thể kiểm soát.

Để một môi trường thử nghiệm hữu ích, cần chuẩn bị ba thành phần:

- **Cơ sở dữ liệu thử nghiệm:** database hoặc instance được tách khỏi dữ liệu production, có schema và cấu hình phù hợp với mục tiêu kiểm thử.
- **Tài khoản thử nghiệm:** các database role có quyền đúng với vai trò ứng dụng, migration hoặc kiểm thử.
- **Bộ dữ liệu mẫu:** dữ liệu giả lập có cấu trúc và quan hệ hợp lệ, đủ để tái hiện các tình huống cần kiểm tra.

Ba thành phần phải phối hợp. Một database riêng nhưng dùng tài khoản superuser trong ứng dụng vẫn tạo rủi ro. Một tài khoản có quyền tối thiểu nhưng dữ liệu mẫu không có khóa ngoại hợp lệ sẽ làm kiểm thử sai lệch. Một bộ dữ liệu phong phú nhưng được chép nguyên trạng từ production có thể làm lộ dữ liệu cá nhân.

Bài này thuộc chương **Vận hành cơ bản** của **DATABASE_FUNDAMENTALS**. Chương trình xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu. Vì vậy, nội dung tập trung vào việc tạo một database dùng được cho phát triển và kiểm thử, phân quyền theo nguyên tắc tối thiểu và chuẩn bị dữ liệu mẫu có thể tái tạo.

Sau bài học, người học có thể:

1. Phân biệt database thử nghiệm, schema thử nghiệm và instance/database cluster.
2. Tạo một database PostgreSQL riêng cho kiểm thử.
3. Tổ chức role owner, role runtime, role migration và tài khoản đăng nhập.
4. Cấp quyền kết nối, sử dụng schema, thao tác bảng và sequence theo nguyên tắc tối thiểu.
5. Tạo schema mẫu có primary key, foreign key, unique và check constraint.
6. Nạp bộ dữ liệu mẫu có khóa ổn định, có thể chạy lại mà không tạo bản ghi trùng.
7. Tạo dữ liệu lớn có tính xác định để kiểm tra truy vấn và hiệu năng.
8. Kiểm tra kết nối, quyền, quan hệ dữ liệu và kết quả truy vấn.
9. Giữ an toàn thông tin xác thực và dọn dẹp môi trường thử nghiệm đúng phạm vi.

Các ví dụ lệnh và SQL dùng **PostgreSQL**. Những khái niệm như tách môi trường, least privilege, dữ liệu fixture và tính tái lập cũng áp dụng cho DBMS khác, nhưng cú pháp quản lý user, database, schema và quyền sẽ khác nhau.

---

## 2. Hiểu đúng phạm vi môi trường thử nghiệm

### 2.1. Instance, database và schema

Trong PostgreSQL, ba khái niệm này có phạm vi khác nhau:

- **Database server/instance:** tiến trình hoặc dịch vụ PostgreSQL đang quản lý một cluster dữ liệu.
- **Database:** một database logic bên trong cluster, có catalog và không gian tên riêng cho các đối tượng.
- **Schema:** vùng tên bên trong một database, chứa bảng, view, sequence, function và các đối tượng khác.

Có thể hình dung:

~~~text
PostgreSQL server / cluster
|
+-- database: shop_dev
|   +-- schema: shop
|   |   +-- customers
|   |   +-- orders
|   |   +-- order_items
|   +-- schema: reporting
|
+-- database: shop_test
|   +-- schema: shop
|       +-- customers
|       +-- orders
|       +-- order_items
|
+-- database: postgres
~~~

Tạo schema riêng trong cùng database có thể giúp tách tên và quyền, nhưng không tạo ranh giới database hoàn toàn. Các schema vẫn chia sẻ transaction, tài nguyên database và một số cấu hình. Tạo database riêng giúp tách catalog và dữ liệu logic rõ hơn.

### 2.2. Database riêng chưa chắc là hạ tầng riêng

Hai database trong cùng PostgreSQL cluster vẫn chia sẻ:

- CPU, RAM và I/O của server.
- Tiến trình PostgreSQL và một số cấu hình cấp cluster.
- Catalog role và một số đối tượng cấp cluster.
- Không gian lưu trữ vật lý của cùng cluster, trừ khi bố trí tablespace khác.
- Khả năng bị ảnh hưởng khi server hoặc cluster gặp sự cố.

Do đó, database thử nghiệm trong cùng cluster phù hợp cho nhiều bài kiểm thử chức năng và phát triển thông thường. Với kiểm thử phá hủy dữ liệu, benchmark nặng, nâng cấp phiên bản hoặc kiểm tra khả năng phục hồi, nên cân nhắc một PostgreSQL instance/container riêng có giới hạn tài nguyên và vòng đời độc lập.

### 2.3. Chọn cách cô lập theo mục tiêu

| Cách tổ chức | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Schema riêng | Kiểm thử một nhóm bảng nhỏ, dùng chung database | Không tách biệt transaction, tài nguyên và catalog database |
| Database riêng trong cùng cluster | Phát triển tính năng, integration test và kiểm tra quyền | Vẫn chia sẻ server, role và tài nguyên |
| Instance/container riêng | Kiểm thử phá hủy, cấu hình server, nâng cấp, tải nặng | Cần thêm tài nguyên và quy trình quản lý |
| Server thử nghiệm riêng | Kiểm thử gần production, diễn tập vận hành | Chi phí hạ tầng và bảo trì cao hơn |

Không có một lựa chọn phù hợp cho mọi trường hợp. Hãy xác định loại lỗi muốn phát hiện, mức cô lập cần có, thời gian tồn tại và chi phí vận hành.

### 2.4. Đặt tên rõ ràng cho môi trường

Tên database, role và schema nên giúp nhận biết mục đích. Ví dụ:

| Đối tượng | Tên minh họa | Mục đích |
| --- | --- | --- |
| Database | `shop_test` | Database kiểm thử của ứng dụng shop |
| Owner role | `shop_test_owner` | Sở hữu schema và đối tượng |
| Runtime role | `shop_test_runtime` | Quyền mà ứng dụng cần khi chạy |
| Migrator login | `shop_test_migrator` | Tài khoản chạy migration |
| App login | `shop_test_app` | Tài khoản ứng dụng kết nối |
| Schema | `shop` | Đối tượng nghiệp vụ |

Tránh dùng tên chung như `test` cho nhiều dự án vì dễ kết nối nhầm hoặc xóa nhầm database. Không đặt tên môi trường thử nghiệm giống production.

---

## 3. Tạo database thử nghiệm trong PostgreSQL

### 3.1. Chuẩn bị quyền quản trị

Tạo role và database cần tài khoản có quyền quản lý role/database. Trong ví dụ, giả sử có tài khoản quản trị PostgreSQL cục bộ tên `postgres`. Tên này thường gặp trong cài đặt PostgreSQL, nhưng môi trường thực tế có thể dùng một tên khác.

Kết nối vào database quản trị có sẵn:

~~~bash
psql -h 127.0.0.1 -U postgres -d postgres -W
~~~

Các tham số:

- `-h 127.0.0.1`: kết nối tới PostgreSQL trên máy cục bộ.
- `-U postgres`: tên role đăng nhập.
- `-d postgres`: database đích để mở phiên kết nối.
- `-W`: yêu cầu nhập mật khẩu tương tác.

Không cần tạo database thử nghiệm khi đang kết nối vào chính database đó. Lệnh `CREATE DATABASE` phải chạy từ một database khác và không được đặt trong transaction block thông thường.

### 3.2. Tạo các role theo trách nhiệm

Không dùng một tài khoản superuser cho cả ứng dụng, migration và kiểm thử. Tạo các role nhóm không có quyền đăng nhập trước:

~~~sql
CREATE ROLE shop_test_owner NOLOGIN;
CREATE ROLE shop_test_runtime NOLOGIN;
CREATE ROLE shop_test_readonly NOLOGIN;
~~~

Tạo các role có thể đăng nhập:

~~~sql
CREATE ROLE shop_test_migrator LOGIN INHERIT;
CREATE ROLE shop_test_app LOGIN INHERIT;
CREATE ROLE shop_test_qa LOGIN INHERIT;

GRANT shop_test_owner TO shop_test_migrator;
GRANT shop_test_runtime TO shop_test_app;
GRANT shop_test_readonly TO shop_test_qa;
~~~

Ý nghĩa:

- `shop_test_owner` là role sở hữu database/schema và các đối tượng được tạo dưới role này. Nó không đăng nhập trực tiếp.
- `shop_test_runtime` đại diện cho quyền cần thiết khi ứng dụng đọc/ghi dữ liệu.
- `shop_test_migrator` là tài khoản chạy migration. Nó được cấp membership vào owner role để có thể chuyển vai trò khi chạy migration.
- `shop_test_app` là tài khoản ứng dụng. Nó chỉ nhận quyền runtime.
- `shop_test_readonly` là nhóm quyền đọc; `shop_test_qa` là tài khoản QA nhận nhóm quyền này.

Trong PostgreSQL, role có thuộc tính `LOGIN` mới có thể dùng làm tài khoản kết nối. `CREATE USER` là cách viết tương đương với `CREATE ROLE ... LOGIN`. Role không có LOGIN thường được dùng làm nhóm quyền hoặc chủ sở hữu.

Role là đối tượng cấp cluster, không thuộc riêng một database. Nếu tạo nhiều database thử nghiệm trong cùng cluster, hãy tái sử dụng nhóm role phù hợp hoặc đặt tên role theo dự án/lượt chạy; không tạo lại cùng một tên role cho mỗi database.

Đặt mật khẩu qua prompt bảo mật trong phiên `psql`:

~~~text
\password shop_test_migrator
\password shop_test_app
\password shop_test_qa
~~~

`\password` là lệnh meta của `psql`, không phải câu SQL để đưa vào một script SQL thông thường. Nó yêu cầu nhập và xác nhận mật khẩu mà không cần ghi mật khẩu rõ vào lịch sử lệnh. Không dùng mật khẩu production cho các role thử nghiệm.

### 3.3. Tạo database

Tạo database với owner role riêng:

~~~sql
CREATE DATABASE shop_test
    OWNER shop_test_owner
    TEMPLATE template0
    ENCODING 'UTF8';
~~~

Hoặc dùng tiện ích dòng lệnh khi đã có role owner:

~~~bash
createdb -h 127.0.0.1 -U postgres -O shop_test_owner -T template0 -E UTF8 shop_test
~~~

`template0` tạo database từ template sạch, hữu ích khi muốn chỉ định encoding/locale độc lập với template mặc định. Việc tạo database là thao tác cấp database, không chạy bên trong transaction block thông thường.

### 3.4. Giới hạn quyền kết nối

Sau khi database được tạo, có thể thu hồi quyền kết nối mặc định của PUBLIC và chỉ cấp cho các role cần thiết:

~~~sql
REVOKE CONNECT ON DATABASE shop_test FROM PUBLIC;

GRANT CONNECT ON DATABASE shop_test
TO shop_test_owner, shop_test_runtime, shop_test_readonly;
~~~

Role migrator được cấp membership vào owner role nên có thể thừa hưởng quyền của owner theo cấu hình membership. Tài khoản ứng dụng thừa hưởng quyền runtime; tài khoản QA thừa hưởng quyền read-only.

Nếu một công cụ kiểm thử cần kết nối bằng role riêng, hãy cấp CONNECT cho role đó một cách rõ ràng. Không cấp quyền rộng chỉ để tránh lỗi kết nối.

### 3.5. Kết nối vào database mới

Thoát phiên quản trị hoặc mở một phiên mới:

~~~bash
psql -h 127.0.0.1 -U shop_test_migrator -d shop_test -W
~~~

Tài khoản migrator sẽ dùng để tạo schema và chạy migration. Ứng dụng kết nối bằng role runtime:

~~~bash
psql -h 127.0.0.1 -U shop_test_app -d shop_test -W
~~~

Hai tài khoản có mục đích khác nhau. Nếu ứng dụng chạy với quyền owner hoặc superuser, lỗi SQL trong ứng dụng có thể gây ra thay đổi vượt xa nhu cầu runtime.

---

## 4. Tạo schema và cấp quyền tối thiểu

### 4.1. Chuyển sang owner role trước khi tạo đối tượng

Kết nối vào `shop_test` bằng tài khoản migrator rồi chuyển sang owner role:

~~~sql
SET ROLE shop_test_owner;

CREATE SCHEMA shop AUTHORIZATION shop_test_owner;
~~~

Việc `SET ROLE` giúp các đối tượng được tạo với owner là `shop_test_owner` thay vì vô tình thuộc sở hữu của tài khoản migrator.

Sau khi tạo schema, cấp quyền sử dụng cho runtime:

~~~sql
GRANT USAGE ON SCHEMA shop TO shop_test_runtime;
~~~

`USAGE` cho phép role tham chiếu đối tượng trong schema khi đã có quyền trên chính đối tượng đó. Nó không tự cấp SELECT hoặc INSERT trên bảng.

### 4.2. Quyền trên bảng và sequence

Cấp quyền đọc/ghi cần thiết trên các bảng hiện có:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA shop
TO shop_test_runtime;
~~~

Lệnh này áp dụng cho các bảng đã tồn tại tại thời điểm chạy. Nếu schema vừa được tạo và chưa có bảng, lệnh chưa cấp quyền cho bảng tương lai; default privileges bên dưới xử lý trường hợp đó.

Cột identity thường dựa vào sequence nội bộ. Cấp quyền sequence phù hợp:

~~~sql
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA shop
TO shop_test_runtime;
~~~

Nếu ứng dụng không cần xóa dữ liệu, bỏ quyền DELETE. Nếu có API hoặc nhóm QA chỉ đọc, dùng role read-only riêng với SELECT thay vì cấp toàn bộ quyền ghi.

### 4.3. Default privileges cho đối tượng tạo trong tương lai

Lệnh GRANT trên các bảng hiện có không tự động áp dụng cho bảng sẽ tạo sau này. Đặt default privileges cho owner role:

~~~sql
ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO shop_test_runtime;

ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT USAGE, SELECT ON SEQUENCES
TO shop_test_runtime;
~~~

Default privileges chỉ áp dụng cho đối tượng được tạo bởi role tương ứng. Vì vậy, migration phải tạo bảng dưới `shop_test_owner` để các quyền mặc định này có hiệu lực.

Khi hoàn tất cấu hình, có thể trở lại role ban đầu:

~~~sql
RESET ROLE;
~~~

### 4.4. Cấp quyền chỉ đọc nếu cần

Một nhóm QA hoặc báo cáo có thể cần đọc dữ liệu nhưng không được thay đổi. Các role `shop_test_readonly` và `shop_test_qa` đã được tạo ở bước bootstrap; quyền CONNECT trên database đã được cấp ở phần trước. Tại đây cấp quyền trên schema và bảng:

~~~sql
SET ROLE shop_test_owner;

GRANT USAGE ON SCHEMA shop TO shop_test_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA shop
TO shop_test_readonly;

ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT SELECT ON TABLES TO shop_test_readonly;
RESET ROLE;
~~~

Nếu tài khoản đọc chỉ dùng cho một số bảng, hãy cấp SELECT trên đúng bảng thay vì toàn schema.

### 4.5. Kiểm tra quyền bằng đúng tài khoản

Không chỉ kiểm tra quyền bằng superuser. Hãy kết nối bằng role thực tế mà ứng dụng sẽ dùng:

~~~bash
psql -h 127.0.0.1 -U shop_test_app -d shop_test -W
~~~

Sau đó kiểm tra:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS current_role,
    session_user AS login_role,
    current_schema() AS current_schema;
~~~

Có thể dùng hàm kiểm tra quyền:

~~~sql
SELECT
    has_database_privilege(
        current_user,
        current_database(),
        'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        current_user,
        'shop',
        'USAGE'
    ) AS can_use_shop_schema;
~~~

Kiểm tra quyền bảng khi bảng đã tồn tại:

~~~sql
SELECT
    has_table_privilege(current_user, 'shop.orders', 'SELECT')
        AS can_select,
    has_table_privilege(current_user, 'shop.orders', 'INSERT')
        AS can_insert,
    has_table_privilege(current_user, 'shop.orders', 'DELETE')
        AS can_delete;
~~~

Kiểm tra bằng đúng tài khoản giúp phát hiện thiếu quyền hoặc quyền thừa mà việc chạy truy vấn dưới superuser sẽ che khuất.

---

## 5. Quản lý kết nối và thông tin xác thực

### 5.1. Dùng cấu hình riêng cho từng môi trường

Ứng dụng thường cần các thông tin kết nối:

| Thuộc tính | Ví dụ thử nghiệm | Ý nghĩa |
| --- | --- | --- |
| Host | `127.0.0.1` | Máy chủ database |
| Port | `5432` | Cổng PostgreSQL mặc định |
| Database | `shop_test` | Database đích |
| Username | `shop_test_app` | Role ứng dụng |
| Password | Lấy từ secret/config an toàn | Không ghi trong mã nguồn |
| SSL mode | `prefer` hoặc chính sách phù hợp | Cấu hình TLS |

Một lệnh kết nối có thể cung cấp các tham số trực tiếp:

~~~bash
psql -h 127.0.0.1 -p 5432 -U shop_test_app -d shop_test -W
~~~

Không đặt mật khẩu trực tiếp trong câu lệnh vì có thể bị lưu vào shell history, log hoặc danh sách tiến trình. Với môi trường tự động, dùng secret manager hoặc cơ chế credential được nền tảng triển khai hỗ trợ. Với `.pgpass`, giới hạn quyền đọc file theo hướng dẫn của hệ điều hành.

### 5.2. Tách cấu hình, không tách mã nguồn

Mã ứng dụng nên đọc cấu hình kết nối từ môi trường triển khai. Có thể cung cấp một tệp mẫu không chứa bí mật:

~~~text
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=shop_test
DB_USER=shop_test_app
DB_PASSWORD=replace_with_local_secret
~~~

Đây chỉ là mẫu minh họa. Tệp chứa mật khẩu thật không được commit vào Git. Tên biến và cách nạp cấu hình phụ thuộc framework; hãy thống nhất một nguồn cấu hình để tránh ứng dụng vô tình dùng nhầm database.

Một cách phòng nhầm môi trường là hiển thị database name và host trong log khởi động (không log password), đồng thời kiểm tra tên môi trường trước khi cho phép thao tác phá hủy dữ liệu.

### 5.3. Xác thực và mạng

Với PostgreSQL, xác thực client được cấu hình trong `pg_hba.conf`. Một dòng ví dụ giới hạn role ứng dụng kết nối database thử nghiệm từ loopback:

~~~text
host    shop_test    shop_test_app    127.0.0.1/32    scram-sha-256
~~~

`scram-sha-256` là phương thức xác thực mật khẩu được khuyến nghị cho cấu hình PostgreSQL hiện đại. Cần kiểm tra phiên bản, chính sách máy chủ và các dòng quy tắc khác trong file; thứ tự quy tắc có ý nghĩa.

Đối với kết nối qua mạng, chỉ mở địa chỉ và cổng cần thiết, dùng TLS theo chính sách triển khai và không để database thử nghiệm có thể truy cập công khai nếu không có lý do rõ ràng. Database thử nghiệm vẫn có thể chứa mã nguồn, cấu hình hoặc dữ liệu nội bộ có giá trị.

### 5.4. Connection string và kiểm tra đích kết nối

Một connection URI có dạng tổng quát:

~~~text
postgresql://shop_test_app@127.0.0.1:5432/shop_test
~~~

Không đưa password thật vào URI được ghi trong tài liệu, log hoặc repository. Nếu mật khẩu có ký tự đặc biệt, URI cần percent-encoding đúng cách; tốt hơn là lấy secret từ cấu hình bảo mật thay vì ghép chuỗi thủ công.

Ngay sau khi kết nối, xác nhận đích:

~~~sql
SELECT
    current_database(),
    inet_server_addr(),
    inet_server_port(),
    current_user;
~~~

Nếu kết quả không đúng database hoặc host thử nghiệm mong muốn, dừng thao tác trước khi chạy migration, seed hoặc câu lệnh xóa dữ liệu.

---

## 6. Tạo schema mẫu có quan hệ và ràng buộc

Để kiểm tra database có quan hệ, bộ dữ liệu mẫu nên có nhiều bảng liên kết, không chỉ một bảng chứa các cột độc lập. Ví dụ dưới đây mô phỏng cửa hàng với khách hàng, sản phẩm, đơn hàng và chi tiết đơn.

### 6.1. Tạo bảng khách hàng

Chạy migration dưới owner role:

~~~sql
SET ROLE shop_test_owner;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Các điểm cần chú ý:

- Primary key định danh từng khách hàng.
- Email có unique constraint để không tạo hai khách hàng cùng địa chỉ email.
- Các cột bắt buộc dùng NOT NULL.
- Thời điểm tạo có default để ứng dụng không phải tự cung cấp trong mọi lệnh INSERT.

### 6.2. Tạo bảng sản phẩm

~~~sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
~~~

`sku` là mã sản phẩm ổn định. `CHECK` bảo đảm giá không âm. Dùng NUMERIC cho tiền giúp tránh sai số nhị phân thường gặp khi dùng kiểu dấu phẩy động.

### 6.3. Tạo bảng đơn hàng

~~~sql
CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    test_order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    ordered_at DATE NOT NULL
);
~~~

Khóa ngoại bảo đảm mỗi đơn hàng tham chiếu tới một khách hàng tồn tại. CHECK giới hạn trạng thái ở tập mã được chấp nhận.

`test_order_code` là mã ổn định của fixture. Nó giúp seed có thể tìm lại đơn hàng qua nhiều lần chạy, không phụ thuộc ID identity tự sinh.

### 6.4. Tạo bảng chi tiết đơn hàng

~~~sql
CREATE TABLE shop.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES shop.orders(order_id) ON DELETE CASCADE,
    product_id BIGINT NOT NULL
        REFERENCES shop.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);
~~~

Một đơn có thể chứa nhiều sản phẩm; một sản phẩm có thể xuất hiện trong nhiều đơn. Bảng order_items biểu diễn quan hệ nhiều-nhiều giữa orders và products, đồng thời lưu số lượng và đơn giá tại thời điểm đặt hàng.

`ON DELETE CASCADE` ở khóa ngoại order_items có nghĩa khi xóa một đơn, các dòng chi tiết liên quan cũng bị xóa. Đây là quyết định nghiệp vụ có chủ đích; không dùng cascade nếu cần giữ lịch sử hoặc yêu cầu audit.

Sau khi tạo bảng, cấp quyền cho các đối tượng hiện có và kết thúc vai trò owner:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA shop
TO shop_test_runtime;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA shop
TO shop_test_runtime;

GRANT SELECT ON ALL TABLES IN SCHEMA shop
TO shop_test_readonly;

RESET ROLE;
~~~

Default privileges đã chuẩn bị ở phần trước sẽ áp dụng cho bảng/sequence mới do owner tạo về sau. Sau bước này, mở kết nối bằng `shop_test_app` để chạy seed và xác minh quyền runtime thực tế.

### 6.5. Kiểm tra đối tượng đã tạo

~~~sql
SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'shop'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
~~~

Trong `psql`, có thể dùng lệnh meta `\dt shop.*` để liệt kê bảng. Lệnh meta chỉ dùng trong psql, không phải SQL gửi qua driver ứng dụng.

---

## 7. Nạp bộ dữ liệu mẫu có tính tái lập

### 7.1. Fixture nhỏ, xác định và dễ đọc

Fixture là tập dữ liệu nhỏ được chuẩn bị để kiểm tra một hành vi cụ thể. Ví dụ:

- Một khách hàng có nhiều đơn.
- Một khách hàng khác chưa có đơn.
- Một đơn đã thanh toán.
- Một đơn đang chờ.
- Một đơn đã hủy.
- Một sản phẩm xuất hiện trong nhiều đơn.

Dùng địa chỉ email thuộc miền dành cho thử nghiệm như `example.test`, tránh sử dụng địa chỉ của người thật.

Nạp khách hàng:

~~~sql
INSERT INTO shop.customers (email, full_name)
VALUES
    ('lan@example.test', 'Nguyen Thi Lan'),
    ('minh@example.test', 'Tran Quang Minh'),
    ('an@example.test', 'Le Hoang An')
ON CONFLICT (email) DO UPDATE
SET full_name = EXCLUDED.full_name;
~~~

Nạp sản phẩm:

~~~sql
INSERT INTO shop.products (sku, product_name, unit_price)
VALUES
    ('SKU-KEYBOARD', 'Ban phim co', 850000.00),
    ('SKU-MOUSE', 'Chuot khong day', 320000.00),
    ('SKU-MONITOR', 'Man hinh 24 inch', 2850000.00)
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price;
~~~

`ON CONFLICT` dựa vào unique key ổn định để cập nhật hàng đã có. Ví dụ này xem tên và giá sản phẩm là dữ liệu do fixture quản lý; nếu kiểm thử cần giữ lại chỉnh sửa thủ công, hãy chọn `DO NOTHING` hoặc dùng một bảng fixture riêng.

### 7.2. Nạp đơn hàng bằng khóa nghiệp vụ ổn định

Không giả định ID identity luôn bắt đầu từ 1 hoặc có cùng giá trị trên mọi môi trường. Hãy tìm ID qua email duy nhất và dùng mã đơn fixture ổn định:

~~~sql
INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
SELECT
    v.order_code,
    c.customer_id,
    v.status,
    v.ordered_at
FROM (
    VALUES
        ('TEST-1001', 'lan@example.test', 'PAID',      DATE '2026-12-01'),
        ('TEST-1002', 'lan@example.test', 'PENDING',   DATE '2026-12-02'),
        ('TEST-1003', 'minh@example.test', 'CANCELLED', DATE '2026-12-03')
) AS v(order_code, email, status, ordered_at)
JOIN shop.customers AS c
  ON c.email = v.email
WHERE TRUE
ON CONFLICT (test_order_code) DO UPDATE
SET customer_id = EXCLUDED.customer_id,
    status = EXCLUDED.status,
    ordered_at = EXCLUDED.ordered_at;
~~~

Mệnh đề `WHERE TRUE` làm rõ ranh giới của phần SELECT trước `ON CONFLICT` trong ví dụ INSERT ... SELECT. Nếu một email fixture không tồn tại, hàng tương ứng không được tạo; vì vậy, sau khi seed cần xác minh số đơn mong đợi.

### 7.3. Nạp chi tiết đơn hàng

~~~sql
INSERT INTO shop.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    v.quantity,
    v.unit_price
FROM (
    VALUES
        ('TEST-1001', 'SKU-KEYBOARD', 1, 850000.00::NUMERIC),
        ('TEST-1001', 'SKU-MOUSE',    2, 320000.00::NUMERIC),
        ('TEST-1002', 'SKU-MONITOR',  1, 2850000.00::NUMERIC),
        ('TEST-1003', 'SKU-MOUSE',    1, 320000.00::NUMERIC)
) AS v(order_code, sku, quantity, unit_price)
JOIN shop.orders AS o
  ON o.test_order_code = v.order_code
JOIN shop.products AS p
  ON p.sku = v.sku
WHERE TRUE
ON CONFLICT (order_id, product_id) DO UPDATE
SET quantity = EXCLUDED.quantity,
    unit_price = EXCLUDED.unit_price;
~~~

Unique constraint trên cặp `(order_id, product_id)` ngăn cùng một sản phẩm xuất hiện thành nhiều dòng trùng trong một đơn theo mô hình dữ liệu này. Nếu nghiệp vụ cần nhiều dòng cùng SKU với mức giá/chiết khấu khác nhau, cần điều chỉnh khóa và mô hình chi tiết đơn.

### 7.4. Gom seed vào transaction

Với các lệnh seed hỗ trợ transaction, có thể thực hiện trong một transaction:

~~~sql
BEGIN;

-- INSERT customers
-- INSERT products
-- INSERT orders
-- INSERT order_items

COMMIT;
~~~

Nếu một câu lệnh thất bại trước COMMIT, dùng ROLLBACK để hủy thay đổi trong transaction đó. Không phải mọi thao tác quản trị database đều chạy được trong transaction; ví dụ CREATE DATABASE là lệnh cấp database và không đặt trong transaction block thông thường.

### 7.5. Seed có thể chạy lại nhưng không nên xóa dữ liệu tùy tiện

Tính idempotent có nghĩa chạy seed nhiều lần vẫn đạt trạng thái mong muốn, không tạo thêm bản ghi trùng. Upsert theo unique key giúp đạt mục tiêu này cho các hàng do seed sở hữu.

Không dùng TRUNCATE toàn bộ bảng mỗi lần chạy nếu database còn dữ liệu do người kiểm thử tạo. Khi cần làm mới, chọn một trong các cách:

- Hủy và tạo lại database thử nghiệm dùng một lần.
- Dùng transaction và ROLLBACK cho test case cô lập.
- Xóa chính xác những hàng fixture theo mã định danh đã quy ước, theo đúng thứ tự phụ thuộc khóa ngoại.
- Tạo schema/database riêng cho từng lượt chạy tự động.

Trước mọi thao tác xóa, xác nhận database và môi trường đang kết nối. Không chạy lệnh reset dựa trên tên chung hoặc biến môi trường chưa được kiểm tra.

---

## 8. Tạo dữ liệu lớn để kiểm tra truy vấn

### 8.1. Khi fixture nhỏ chưa đủ

Fixture nhỏ phù hợp kiểm tra logic và constraint, nhưng không đại diện cho hiệu năng khi bảng có hàng trăm nghìn hoặc hàng triệu hàng. Muốn kiểm tra index, kế hoạch thực thi, phân trang hoặc aggregation, cần dữ liệu đủ lớn và có phân bố gần với workload mục tiêu.

PostgreSQL cung cấp `generate_series` để sinh dãy số. Ví dụ tạo 10.000 khách hàng thử nghiệm:

~~~sql
INSERT INTO shop.customers (email, full_name)
SELECT
    format('customer-%s@example.test', n),
    format('Customer %s', n)
FROM generate_series(1, 10000) AS gs(n)
ON CONFLICT (email) DO NOTHING;
~~~

Dùng địa chỉ `example.test` để tránh gửi nhầm email tới người thật. Tên là dữ liệu giả, không phải dữ liệu cá nhân lấy từ production.

### 8.2. Sinh 100.000 đơn có phân bố xác định

Ví dụ sau tạo mã đơn ổn định, phân bổ đều khách hàng theo vòng lặp và phân phối ba trạng thái theo quy tắc modulo:

~~~sql
INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
SELECT
    format('LOAD-%s', n),
    c.customer_id,
    CASE n % 3
        WHEN 0 THEN 'PAID'
        WHEN 1 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    DATE '2026-01-01' + ((n - 1) % 365)::INTEGER
FROM generate_series(1, 100000) AS gs(n)
JOIN shop.customers AS c
  ON c.email = format(
      'customer-%s@example.test',
      ((n - 1) % 10000) + 1
  )
WHERE TRUE
ON CONFLICT (test_order_code) DO NOTHING;
~~~

Do cách sinh dựa trên số thứ tự, dữ liệu có thể tái tạo với cùng đầu vào. Nó phù hợp kiểm tra truy vấn và index ở quy mô cơ bản, nhưng phân bố đều này không mô phỏng mọi workload thực tế. Nếu production có tenant lớn/nhỏ, trạng thái lệch hoặc khách hàng có số đơn rất khác nhau, cần thiết kế dữ liệu benchmark phản ánh độ lệch đó.

### 8.3. Tạo chi tiết đơn hàng cho dữ liệu tải

Có thể tạo một dòng chi tiết cho mỗi đơn để kiểm tra JOIN và aggregation:

~~~sql
INSERT INTO shop.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    1 + (right(o.test_order_code, 1)::INTEGER % 3),
    p.unit_price
FROM shop.orders AS o
JOIN shop.products AS p
  ON p.sku = CASE
      WHEN right(o.test_order_code, 1)::INTEGER % 3 = 0
          THEN 'SKU-KEYBOARD'
      WHEN right(o.test_order_code, 1)::INTEGER % 3 = 1
          THEN 'SKU-MOUSE'
      ELSE 'SKU-MONITOR'
  END
WHERE o.test_order_code LIKE 'LOAD-%'
ON CONFLICT (order_id, product_id) DO NOTHING;
~~~

Ví dụ này dùng ký tự cuối của mã đơn để chọn sản phẩm, giúp tạo kết quả xác định. Nếu dữ liệu đã có mã đơn khác định dạng, chỉ các hàng có tiền tố `LOAD-` mới được chọn.

### 8.4. Thống kê sau khi nạp dữ liệu

Sau khi nạp một lượng lớn dữ liệu, cập nhật thống kê để optimizer có thông tin mới:

~~~sql
ANALYZE shop.customers;
ANALYZE shop.products;
ANALYZE shop.orders;
ANALYZE shop.order_items;
~~~

Nếu đang đo hiệu năng, cần giữ nguyên cách tạo dữ liệu, số lượng hàng, cấu hình và trạng thái cache giữa các lần so sánh. Nếu thay đổi dữ liệu hoặc index giữa hai lần đo, ghi lại thay đổi để kết quả có thể giải thích được.

---

## 9. Xác minh bộ dữ liệu và hành vi database

### 9.1. Kiểm tra số lượng hàng

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM shop.customers
UNION ALL
SELECT 'products', COUNT(*) FROM shop.products
UNION ALL
SELECT 'orders', COUNT(*) FROM shop.orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM shop.order_items
ORDER BY table_name;
~~~

Kết quả cần được so sánh với quy mô fixture dự kiến. Nếu seed dùng ON CONFLICT DO NOTHING, số hàng có thể lớn hơn fixture nếu database đã chứa dữ liệu cũ; cần kiểm tra theo khóa fixture cụ thể thay vì chỉ dựa vào tổng count.

### 9.2. Kiểm tra đơn hàng và tổng tiền

~~~sql
SELECT
    o.test_order_code,
    c.full_name,
    o.status,
    o.ordered_at,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS order_total
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN shop.order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.test_order_code LIKE 'TEST-%'
GROUP BY
    o.order_id,
    o.test_order_code,
    c.full_name,
    o.status,
    o.ordered_at
ORDER BY o.test_order_code;
~~~

`LEFT JOIN` giữ lại đơn chưa có dòng chi tiết. `COALESCE` trả 0 thay vì NULL cho tổng tiền của đơn không có item. Tổng tiền được tính từ số lượng nhân đơn giá snapshot trong chi tiết đơn.

### 9.3. Kiểm tra khóa ngoại và ràng buộc

Khóa ngoại đã ngăn dữ liệu mồ côi trong điều kiện constraint đang được bật và hợp lệ. Có thể kiểm tra trạng thái constraint trong catalog hoặc thử một thao tác có chủ đích trên database dùng riêng.

Ví dụ, thử insert một order tham chiếu customer không tồn tại trong transaction rồi rollback:

~~~sql
BEGIN;

INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
VALUES
    ('TEST-INVALID-FK', -999, 'PENDING', DATE '2026-12-10');

ROLLBACK;
~~~

Câu INSERT phải thất bại vì vi phạm foreign key; sau lỗi, trong psql có thể cần ROLLBACK để kết thúc transaction ở trạng thái lỗi. Không chạy thử dữ liệu vi phạm trên database dùng chung hoặc production.

Có thể kiểm tra unique/check bằng cách tạo test case tương tự trong transaction riêng. Mục tiêu là xác nhận database thực sự bảo vệ invariant, không chỉ dựa vào validation ở tầng ứng dụng.

### 9.4. Kiểm tra truy vấn và kế hoạch thực thi

Dùng truy vấn JOIN/aggregate ở trên để xác nhận kết quả. Khi đã có dữ liệu đủ lớn, kiểm tra kế hoạch:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM shop.orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-06-01'
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` thực thi truy vấn, vì vậy chỉ dùng với câu lệnh an toàn và dữ liệu thử nghiệm phù hợp. `BUFFERS` giúp quan sát hoạt động bộ đệm. Không kết luận index tốt hay xấu chỉ từ việc optimizer có dùng index; so sánh thời gian, số hàng, buffer và workload.

### 9.5. Kiểm tra quyền âm tính

Kiểm tra cả quyền được phép lẫn quyền phải bị từ chối. Ví dụ runtime role không nên tạo bảng trong schema nghiệp vụ nếu ứng dụng không cần:

~~~sql
CREATE TABLE shop.runtime_should_not_create (
    id INTEGER
);
~~~

Khi kết nối bằng `shop_test_app`, lệnh trên phải bị từ chối nếu role chỉ có USAGE trên schema và không có CREATE. Sau đó xác minh không có bảng ngoài ý muốn.

Một kiểm tra quyền tốt có cả hai mặt:

- Đọc/ghi dữ liệu nghiệp vụ thành công theo yêu cầu.
- Thao tác quản trị hoặc thay đổi schema bị từ chối với tài khoản runtime.

---

## 10. Kiểm thử giao dịch và tính cô lập

### 10.1. Kiểm tra rollback

Một test case có thể thay đổi dữ liệu tạm thời rồi rollback:

~~~sql
BEGIN;

UPDATE shop.products
SET unit_price = unit_price + 1000
WHERE sku = 'SKU-MOUSE';

SELECT sku, unit_price
FROM shop.products
WHERE sku = 'SKU-MOUSE';

ROLLBACK;
~~~

Sau ROLLBACK, giá trở về giá trị trước transaction. Cách này phù hợp cho kiểm thử SQL trực tiếp khi các thao tác đều hỗ trợ transaction. Test runner cũng có thể mở transaction cho từng test rồi rollback để giữ database sạch.

### 10.2. Kiểm tra truy cập đồng thời

Để hiểu hành vi concurrency, mở hai phiên psql vào cùng database thử nghiệm. Phiên A:

~~~sql
BEGIN;
UPDATE shop.products
SET unit_price = unit_price + 100
WHERE sku = 'SKU-MOUSE';
-- Chưa COMMIT.
~~~

Phiên B:

~~~sql
BEGIN;
SELECT unit_price
FROM shop.products
WHERE sku = 'SKU-MOUSE';
COMMIT;
~~~

Ở mức cô lập mặc định READ COMMITTED của PostgreSQL, phiên B thường đọc phiên bản đã commit trước đó thay vì thấy thay đổi chưa commit của phiên A. Khi phiên A commit, câu SELECT tiếp theo của phiên B có thể thấy giá trị mới.

Kết quả thực tế còn phụ thuộc loại câu lệnh, isolation level, lock và thứ tự thực hiện. Đây là ví dụ quan sát MVCC ở mức cơ bản; không dùng hai phiên để suy ra mọi tình huống deadlock hoặc serialization failure.

### 10.3. Làm sạch test case

Với test case cần thay đổi nhiều bảng, dùng transaction và rollback khi có thể. Với test cần kiểm tra commit, job nền hoặc kết nối nhiều phiên, tạo dữ liệu có mã định danh riêng và có bước teardown chính xác.

Không dùng TRUNCATE toàn database để dọn từng test case nếu các test chạy song song. Một test có thể xóa dữ liệu mà test khác đang sử dụng. Cân nhắc database riêng theo worker, schema riêng có tên duy nhất hoặc fixture được cô lập bằng khóa.

---

## 11. An toàn dữ liệu và thông tin xác thực

### 11.1. Không sao chép dữ liệu production một cách tùy tiện

Dữ liệu production có thể chứa tên, email, số điện thoại, địa chỉ, thông tin thanh toán hoặc dữ liệu nội bộ. Đưa bản sao nguyên trạng vào máy phát triển làm tăng số nơi dữ liệu nhạy cảm tồn tại.

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu giả. Nếu cần dùng bản sao để tái hiện lỗi:

1. Có phê duyệt theo chính sách tổ chức.
2. Chỉ lấy trường và phạm vi cần thiết.
3. Ẩn danh hoặc giả danh trước khi đưa ra môi trường thử nghiệm.
4. Kiểm tra cả dữ liệu trong log, file export, backup và bảng phụ.
5. Giới hạn quyền truy cập và thời gian lưu giữ.
6. Xóa bản sao khi hết mục đích sử dụng.

Ẩn tên nhưng giữ nguyên email, số điện thoại hoặc mã định danh vẫn có thể nhận diện một người. Cần đánh giá toàn bộ tổ hợp trường và dữ liệu liên kết.

### 11.2. Không dùng superuser trong ứng dụng

Ứng dụng runtime chỉ cần quyền thực hiện nghiệp vụ. Không cấp SUPERUSER, CREATEDB, CREATEROLE hoặc quyền sở hữu schema cho tài khoản ứng dụng nếu không có yêu cầu đặc biệt đã được đánh giá.

Tách trách nhiệm:

- Tài khoản quản trị/bootstrap: tạo role và database.
- Tài khoản migrator: thay đổi schema theo migration.
- Tài khoản runtime: đọc/ghi bảng theo chức năng.
- Tài khoản read-only: truy vấn quan sát hoặc báo cáo nếu cần.

Nếu ứng dụng bị SQL injection hoặc lộ credential, quyền tối thiểu giúp giảm phạm vi thiệt hại.

### 11.3. Kiểm soát vòng đời role và mật khẩu

- Dùng mật khẩu riêng cho mỗi môi trường và mỗi ứng dụng.
- Không chia sẻ một tài khoản quản trị giữa nhiều người hoặc dịch vụ.
- Thu hồi role/login không còn sử dụng.
- Luân chuyển credential theo chính sách.
- Không ghi mật khẩu, token hoặc connection URI chứa secret vào log.
- Không commit tệp chứa thông tin xác thực vào Git.
- Hạn chế quyền đọc secret trong CI/CD và máy phát triển.

Database thử nghiệm không phải lý do để dùng credential yếu hoặc dùng chung mật khẩu production.

### 11.4. Giới hạn tác động của test phá hủy

Một số test cần DROP, TRUNCATE, thay đổi schema hoặc chạy migration thất bại có chủ đích. Chỉ chạy trên database/instance dành riêng cho test. Trước thao tác phá hủy, xác nhận:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS role_name,
    inet_server_addr() AS server_address;
~~~

Có thể thêm kiểm tra ở script test để từ chối chạy nếu database name không kết thúc bằng hậu tố quy ước như `_test`. Đây là lớp bảo vệ bổ sung, không thay thế xác minh môi trường và quyền truy cập.

---

## 12. Dọn dẹp và tái tạo môi trường

### 12.1. Chọn cách reset theo vòng đời database

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Chạy lại một test case | Transaction rollback hoặc teardown theo khóa fixture |
| Làm mới bộ dữ liệu mẫu | Upsert seed hoặc xóa đúng fixture |
| Kiểm thử migration từ đầu | Database tạm mới, chạy toàn bộ migration |
| Kiểm thử phá hủy | Instance/container riêng có thể hủy |
| Kết thúc nhánh phát triển | Xóa database tạm sau khi xác nhận đúng đích |

### 12.2. Xóa database thử nghiệm dùng một lần

Nếu database thực sự chỉ dành cho test và không còn phiên kết nối, có thể xóa từ một database khác:

~~~bash
dropdb -h 127.0.0.1 -U postgres --if-exists shop_test
~~~

Đây là thao tác phá hủy toàn bộ database `shop_test`. Trước khi chạy, xác nhận host, database name, tài khoản và không có dữ liệu cần giữ. Không chạy lệnh này với biến tên database lấy từ input không đáng tin cậy.

Sau khi xóa database, role ở cấp cluster vẫn tồn tại. Chỉ xóa role khi chắc chắn không còn database hoặc đối tượng nào phụ thuộc:

~~~sql
REVOKE shop_test_runtime FROM shop_test_app;
REVOKE shop_test_owner FROM shop_test_migrator;
REVOKE shop_test_readonly FROM shop_test_qa;

DROP ROLE shop_test_app;
DROP ROLE shop_test_migrator;
DROP ROLE shop_test_qa;
DROP ROLE shop_test_runtime;
DROP ROLE shop_test_readonly;
DROP ROLE shop_test_owner;
~~~

Các lệnh DROP ROLE sẽ thất bại nếu role còn sở hữu hoặc được tham chiếu bởi đối tượng/quyền. Xử lý dependency có chủ đích; không dùng CASCADE một cách máy móc.

### 12.3. Tạo lại từ đầu phải tái lập được

Một môi trường có thể tái tạo khi quy trình được ghi lại rõ:

1. Tạo role và database.
2. Áp dụng migration theo thứ tự.
3. Cấp quyền schema, bảng và sequence.
4. Chạy seed/fixture.
5. Chạy kiểm tra schema, dữ liệu và quyền.
6. Ghi lại phiên bản PostgreSQL, cấu hình liên quan và kết quả.

Nếu một thành viên khác trong nhóm làm theo cùng quy trình mà có kết quả khác đáng kể, cần kiểm tra dữ liệu đầu vào, phiên bản, timezone, collation, extension, biến môi trường và thứ tự script.

---

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng database production để thử câu SQL | Có thể sửa/xóa dữ liệu thật | Xác nhận đích và dùng database test riêng |
| Chỉ tạo schema test trong database production | Không có mức cô lập mong muốn | Dùng database/instance riêng theo mức rủi ro |
| Dùng superuser làm tài khoản ứng dụng | Ứng dụng có quyền vượt nhu cầu | Tách owner, migrator và runtime |
| Cấp quyền CREATE cho runtime không cần thiết | Ứng dụng có thể thay đổi schema | Chỉ cấp USAGE và quyền bảng cần dùng |
| Chỉ GRANT trên bảng hiện có | Bảng tạo sau migration thiếu quyền runtime | Thiết lập ALTER DEFAULT PRIVILEGES |
| Quên quyền sequence | INSERT vào identity/serial có thể lỗi quyền | Cấp quyền sequence phù hợp |
| Tạo bảng bằng sai owner role | Default privileges không áp dụng như dự kiến | SET ROLE owner trước migration |
| Seed dựa vào ID tự tăng cố định | Dữ liệu liên kết sai giữa các môi trường | Dùng khóa nghiệp vụ/unique key ổn định |
| Seed không idempotent | Mỗi lần chạy tạo thêm dữ liệu trùng | Dùng ON CONFLICT và unique constraint |
| Dùng dữ liệu production chưa ẩn danh | Rò rỉ thông tin cá nhân | Sinh dữ liệu giả hoặc ẩn danh có kiểm tra |
| Dùng random không kiểm soát trong fixture | Test khó tái hiện | Dùng dữ liệu cố định hoặc seed xác định |
| Chỉ tạo vài hàng để benchmark | Kết quả không đại diện quy mô thực tế | Tạo dữ liệu đủ lớn và có phân bố phù hợp |
| Dùng TRUNCATE chung cho test chạy song song | Test khác mất dữ liệu | Cô lập database/schema hoặc teardown theo khóa |
| Không kiểm tra current_database/current_user | Có thể thao tác nhầm môi trường | Xác minh host, database và role trước thao tác |
| Lưu mật khẩu trong script hoặc Git | Lộ credential | Prompt/secret manager, quyền file và rotation |
| Xóa role trước khi kiểm tra dependency | Role vẫn sở hữu hoặc được tham chiếu | Kiểm tra owner/grant và dọn theo thứ tự |

---

## 14. Bài tập vận dụng

### Bài 1 — Chọn mức cô lập

Một nhóm chỉ cần kiểm tra truy vấn JOIN trên ba bảng, không chạy DDL phá hủy và không benchmark.

**Yêu cầu:** Chọn schema riêng, database riêng hay instance riêng. Giải thích đánh đổi.

**Gợi ý:** Schema riêng có thể đủ nếu database được phép dùng chung và quyền được kiểm soát. Database riêng tạo ranh giới rõ hơn. Instance riêng có thể vượt nhu cầu nếu không cần cô lập tài nguyên/server.

### Bài 2 — Thiết kế role

Ứng dụng cần SELECT, INSERT, UPDATE trên bảng đơn hàng. Migration cần CREATE/ALTER bảng. QA chỉ cần SELECT.

**Yêu cầu:** Đề xuất nhóm role và tài khoản đăng nhập.

**Gợi ý:** Tạo owner NOLOGIN, runtime NOLOGIN, readonly NOLOGIN; migrator login được phép SET ROLE owner; app login nhận runtime; QA login nhận readonly. Không dùng superuser.

### Bài 3 — Kiểm tra default privileges

Một bảng mới được tạo dưới role migrator và runtime không thể SELECT dù đã có ALTER DEFAULT PRIVILEGES cho owner.

**Câu hỏi:** Nguyên nhân có thể là gì?

**Gợi ý:** Default privileges áp dụng theo role tạo đối tượng. Nếu migration không SET ROLE owner, đối tượng có owner khác và default privileges của owner không được áp dụng.

### Bài 4 — Tạo fixture idempotent

Tạo ba khách hàng và ba sản phẩm bằng email/SKU ổn định, chạy seed hai lần.

**Yêu cầu:** Viết INSERT với ON CONFLICT phù hợp và truy vấn chứng minh không có hàng trùng.

**Gợi ý:** Đặt UNIQUE trên email/SKU; dùng ON CONFLICT DO UPDATE hoặc DO NOTHING tùy dữ liệu nào do seed sở hữu.

### Bài 5 — Kiểm tra khóa ngoại

Tạo một đơn hàng tham chiếu customer_id không tồn tại.

**Câu hỏi:** Database phải phản ứng thế nào? Vì sao validation ở ứng dụng chưa đủ?

**Gợi ý:** INSERT bị từ chối bởi foreign key. Constraint ở database bảo vệ invariant ngay cả khi có nhiều client hoặc job ghi dữ liệu.

### Bài 6 — Tạo dữ liệu tải xác định

Cần tạo 100.000 đơn với ba trạng thái phân bố theo quy tắc lặp lại.

**Yêu cầu:** Viết truy vấn dùng generate_series và giải thích vì sao không dùng random() nếu cần tái lập.

**Gợi ý:** Dùng modulo trên số thứ tự để chọn trạng thái và ngày; random không seed cố định có thể tạo phân bố khác nhau giữa lần chạy.

### Bài 7 — Kiểm tra quyền runtime

Tài khoản ứng dụng đọc/ghi được bảng nhưng cũng tạo được bảng mới trong schema.

**Câu hỏi:** Có nên giữ quyền CREATE không? Cần kiểm tra và thu hồi thế nào?

**Gợi ý:** Nếu ứng dụng không quản lý schema, thu hồi CREATE trên schema khỏi runtime role; kiểm tra bằng tài khoản app thực tế.

### Bài 8 — Dọn dữ liệu test song song

Hai test chạy đồng thời trong cùng database. Test A dùng TRUNCATE orders; test B đang kiểm tra JOIN orders với order_items.

**Câu hỏi:** Vì sao cách reset này không an toàn? Đề xuất hai phương án.

**Gợi ý:** TRUNCATE có thể làm test B mất dữ liệu và gây lock. Dùng transaction rollback, khóa fixture riêng, schema/database theo worker hoặc teardown chính xác.

### Bài 9 — Chẩn đoán nhầm môi trường

Một script test sắp chạy lệnh DROP TABLE nhưng kết nối theo biến môi trường DB_NAME. Log cho thấy current_database() là shop_prod.

**Yêu cầu:** Nêu phản ứng đúng và lớp bảo vệ nên thêm.

**Gợi ý:** Dừng ngay, không chạy DROP. Thêm allowlist database test, xác minh host/database/role và tách credential theo môi trường.

### Bài 10 — Benchmark và dữ liệu thực tế

Một index có vẻ nhanh trên 50 hàng nhưng chậm trên production.

**Câu hỏi:** Những khác biệt nào của bộ dữ liệu thử nghiệm có thể làm kết luận sai?

**Gợi ý:** Quy mô, phân bố lệch, tỷ lệ NULL, số giá trị phân biệt, tương quan cột, cache, độ rộng hàng, concurrency và thống kê optimizer.

---

## 15. Bảng kiểm tạo môi trường thử nghiệm

| Hạng mục | Câu hỏi xác nhận |
| --- | --- |
| Mục tiêu | Môi trường dùng cho unit, integration, migration hay benchmark? |
| Cô lập | Schema, database hay instance riêng là đủ? |
| Đích kết nối | Host, port, database và môi trường đã được xác minh chưa? |
| Owner | Có role owner NOLOGIN riêng không? |
| Migrator | Migration có chạy dưới owner role đúng không? |
| Runtime | Ứng dụng chỉ có quyền cần thiết không? |
| Read-only | QA/reporting có role chỉ đọc khi cần không? |
| Schema | Đã cấp USAGE và quyền đối tượng phù hợp chưa? |
| Sequence | Runtime có quyền sequence cần cho identity không? |
| Default privileges | Bảng/sequence tạo sau này có quyền đúng không? |
| Schema mẫu | PK, FK, UNIQUE, CHECK và NOT NULL phản ánh nghiệp vụ chưa? |
| Seed | Fixture có khóa ổn định và chạy lại an toàn không? |
| Dữ liệu tải | Dataset có đủ quy mô và phân bố cho phép đo không? |
| Privacy | Không dùng dữ liệu thật chưa ẩn danh hoặc secret production? |
| Connection | Cấu hình không chứa password trong mã nguồn/log? |
| Validation | Đã kiểm tra count, JOIN, constraint và quyền bằng tài khoản thật? |
| Cleanup | Có cách reset/teardown chính xác và an toàn không? |
| Reproducibility | Người khác có thể tạo lại môi trường theo cùng quy trình không? |

## 16. Ghi nhớ

- Database thử nghiệm giúp kiểm tra thay đổi trong phạm vi kiểm soát. Chọn schema, database hay instance riêng theo mức cô lập và rủi ro cần xử lý.
- Tách role owner, migrator, runtime và read-only để áp dụng nguyên tắc quyền tối thiểu. Không dùng superuser cho ứng dụng.
- Cấp quyền trên schema, bảng và sequence; thiết lập default privileges cho đối tượng tạo trong tương lai.
- Xác nhận host, database và role trước khi chạy migration, seed hoặc thao tác phá hủy.
- Bộ dữ liệu mẫu cần có khóa ổn định, constraint hợp lệ và dữ liệu đủ để kiểm tra quan hệ. Dùng unique key và ON CONFLICT để seed có thể chạy lại.
- Fixture nhỏ kiểm tra logic; dữ liệu lớn và có phân bố phù hợp mới giúp đánh giá kế hoạch thực thi và hiệu năng.
- Không sao chép dữ liệu production hoặc credential vào môi trường thử nghiệm khi chưa có biện pháp bảo vệ phù hợp.
- Môi trường tốt là môi trường có thể tạo lại, kiểm tra, dọn dẹp và bàn giao cho thành viên khác theo một quy trình rõ ràng.

Tạo được database thử nghiệm, tài khoản và bộ dữ liệu mẫu đúng cách giúp người học thực hành SQL, khóa và ràng buộc, giao dịch, truy cập đồng thời, index và vận hành database mà không làm ảnh hưởng dữ liệu nghiệp vụ. Đây là kỹ năng nền tảng trong chương **Vận hành cơ bản** của **DATABASE_FUNDAMENTALS**.

