# Máy chủ cơ sở dữ liệu, phiên bản đang chạy và cơ sở dữ liệu bên trong

> **Chương:** Hệ quản trị dữ liệu  
> **Phạm vi:** DATABASE_FUNDAMENTALS — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu.

## 1. Một địa chỉ máy chủ có thể chứa nhiều cơ sở dữ liệu

Giả sử một cửa hàng trực tuyến triển khai PostgreSQL để phục vụ ứng dụng bán hàng. Nhóm phát triển nhận được thông tin kết nối:

```text
Host: db.shop.internal
Port: 5432
Database: shop
Username: shop_app
Password: (được cấp qua kênh bí mật)
```

Một thành viên trong nhóm hỏi: “Máy chủ này có phải chính là database `shop` không? Nếu muốn thêm database `reporting`, có cần thuê thêm một máy chủ nữa không? Máy tính của tôi đang cài PostgreSQL 16, vậy máy chủ đang chạy cũng là phiên bản 16 chứ?”

Đây là những câu hỏi về các lớp khác nhau của một hệ thống cơ sở dữ liệu. Muốn kết nối, triển khai hay xử lý sự cố đúng cách, cần phân biệt:

- **Máy chủ (server/host):** máy vật lý, máy ảo, container hoặc dịch vụ hạ tầng nơi phần mềm cơ sở dữ liệu được cung cấp. Trong hội thoại, “database server” cũng thường chỉ dịch vụ DBMS đang lắng nghe kết nối.
- **Hệ quản trị cơ sở dữ liệu (DBMS):** phần mềm như PostgreSQL, MySQL hoặc Microsoft SQL Server, cung cấp khả năng lưu trữ, truy vấn và quản lý dữ liệu.
- **Phiên bản đang chạy (running instance):** một tiến trình/dịch vụ DBMS đã khởi động, sử dụng cấu hình và tài nguyên của nó để nhận kết nối, thực thi truy vấn và quản lý dữ liệu. Chi tiết định nghĩa *instance* thay đổi theo sản phẩm.
- **Cơ sở dữ liệu (database):** tập dữ liệu được quản lý bên trong DBMS, có tên và phạm vi logic riêng theo mô hình của hệ quản trị.
- **Lược đồ (schema) và đối tượng:** không gian tên và các thành phần như bảng, view, hàm, chỉ mục, sequence. Vị trí của schema trong cấu trúc phân cấp phụ thuộc DBMS.

Một máy chủ có thể chạy nhiều phiên bản DBMS độc lập; một phiên bản đang chạy thường quản lý nhiều cơ sở dữ liệu; mỗi cơ sở dữ liệu lại có thể chứa nhiều schema và nhiều đối tượng. Tuy nhiên, số lượng và cách tổ chức chính xác phụ thuộc sản phẩm và kiến trúc triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích được máy chủ, phần mềm DBMS, instance, database, schema và bảng khác nhau ở đâu.
2. Đọc thông tin kết nối và xác định ứng dụng đang kết nối tới dịch vụ, instance và database nào.
3. Phân biệt phiên bản công cụ phía máy khách, phiên bản DBMS đang chạy và mức tương thích của database.
4. Nhận biết cách PostgreSQL, MySQL và SQL Server tổ chức các thành phần, đồng thời tránh áp dụng máy móc thuật ngữ của một hệ sang hệ khác.
5. Chọn mức phân tách phù hợp khi triển khai nhiều ứng dụng hoặc môi trường.

## 2. Nhìn hệ thống theo từng lớp

Sơ đồ khái quát dưới đây thể hiện một cách tổ chức thường gặp ở DBMS quan hệ:

```mermaid
flowchart TD
    H[Máy chủ vật lý / máy ảo / dịch vụ cloud] --> I[DBMS instance đang chạy]
    I --> D1[(Database: shop)]
    I --> D2[(Database: reporting)]
    I --> D3[(Database: inventory)]
    D1 --> S1[Schema: public]
    D1 --> S2[Schema: billing]
    S1 --> T1[Tables, views, indexes, functions]
    S2 --> T2[Tables, views, indexes, functions]
    C[Ứng dụng / công cụ SQL] -->|Kết nối tới endpoint và chọn database| I
```

Sơ đồ này là mô hình khái niệm. Với một số sản phẩm, ranh giới hoặc tên gọi có khác biệt; ví dụ MySQL thường dùng `database` và `schema` như hai tên gọi tương đương, còn PostgreSQL và SQL Server có schema nằm bên trong database.

### Máy chủ và endpoint

Máy chủ là nơi cung cấp tài nguyên tính toán, bộ nhớ, lưu trữ và mạng. Nó có thể là một máy trong trung tâm dữ liệu, một máy ảo, một container hoặc một dịch vụ DBMS được quản lý trên cloud. Ứng dụng thường không cần biết chính xác máy vật lý nằm ở đâu; nó cần một **endpoint** để tìm và kết nối dịch vụ.

Endpoint thường gồm:

- **Hostname hoặc địa chỉ IP:** ví dụ `db.shop.internal` hoặc `10.20.0.15`.
- **Port:** cổng mạng mà dịch vụ lắng nghe, ví dụ PostgreSQL thường dùng `5432`, MySQL thường dùng `3306`. Giá trị có thể được cấu hình khác.
- **Giao thức và tùy chọn bảo mật:** giao thức kết nối, TLS, chứng chỉ hoặc cơ chế xác thực tùy môi trường.
- **Thông tin đăng nhập:** tên người dùng, mật khẩu hoặc thông tin xác thực khác. Bí mật phải được cấp và lưu qua cơ chế an toàn.

Hostname không phải tên database. Một endpoint có thể phục vụ nhiều database. Ngược lại, một database có thể được truy cập qua nhiều endpoint trong kiến trúc có bản sao đọc, proxy hoặc chuyển đổi dự phòng.

### Phần mềm DBMS

DBMS là chương trình quản lý dữ liệu. Nó hiểu câu lệnh truy vấn, kiểm tra quyền, điều phối các thao tác đồng thời, quản lý bộ nhớ đệm, ghi dữ liệu xuống lưu trữ và cung cấp các cơ chế sao lưu/phục hồi theo tính năng của sản phẩm.

DBMS thường được cài như một dịch vụ hệ điều hành hoặc chạy trong container. Trên dịch vụ cloud, nhà cung cấp có thể che giấu hệ điều hành và cách chạy tiến trình; người dùng vẫn làm việc với một dịch vụ DBMS, endpoint, phiên bản và database được cấp.

### Instance đang chạy

Trong nhiều tài liệu DBMS, **instance** chỉ một môi trường DBMS đang hoạt động, gồm tiến trình hoặc nhóm tiến trình, vùng bộ nhớ, luồng xử lý nền và cấu hình vận hành. Instance nhận kết nối, thực thi lệnh và truy cập vùng dữ liệu mà nó quản lý.

Instance có vòng đời riêng: được khởi động, chạy, dừng, khởi động lại hoặc chuyển sang trạng thái phục hồi/bảo trì. Cài phần mềm DBMS lên máy chưa có nghĩa là instance đã chạy. Tương tự, tiến trình đang chạy chưa bảo đảm ứng dụng có thể truy cập thành công: cổng có thể bị chặn, xác thực có thể thất bại hoặc database đích có thể chưa sẵn sàng.

Một máy chủ có thể chạy nhiều instance độc lập. Chúng thường cần cấu hình riêng, cổng hoặc socket riêng, vùng dữ liệu riêng và tài nguyên riêng theo cách sản phẩm hỗ trợ. Chạy nhiều instance trên cùng một máy vẫn khiến chúng chia sẻ CPU, RAM, ổ đĩa và rủi ro hỏng máy chủ vật lý.

### Database, schema và bảng

Database là ranh giới logic chứa dữ liệu và đối tượng được DBMS quản lý. Bên trong có thể có bảng, view, chỉ mục, hàm, thủ tục, kiểu dữ liệu và các đối tượng khác. Database thường được tạo, cấp quyền, sao lưu và phục hồi theo các cơ chế của DBMS.

Schema là một không gian tên dùng để nhóm đối tượng. Ví dụ schema `billing` có thể chứa `invoices`, `payments`; schema `inventory` chứa `products`, `stock_movements`. Việc nhóm này giúp tổ chức tên, phân quyền và quản trị. Schema không nhất thiết tương ứng với một máy chủ hoặc một tiến trình riêng.

Bảng là nơi lưu dữ liệu theo hàng và cột trong mô hình quan hệ. Một bảng thuộc về một database và schema theo quy tắc của sản phẩm. Ví dụ, bảng `billing.invoices` không phải là một database riêng; nó là một đối tượng nằm trong một database.

## 3. Thuật ngữ thay đổi theo từng DBMS

Các sản phẩm không dùng thuật ngữ hoàn toàn giống nhau. Hiểu cách tổ chức cụ thể giúp tránh lỗi khi đọc tài liệu, cấu hình và viết lệnh quản trị.

| DBMS | Cách tổ chức thường gặp | Điểm cần nhớ |
|---|---|---|
| PostgreSQL | Một server instance quản lý một PostgreSQL cluster (data directory), trong cluster có nhiều database; mỗi database có nhiều schema. | Trong thuật ngữ PostgreSQL, *cluster* thường là tập hợp database do một instance quản lý, không nhất thiết là cụm nhiều máy phân tán. |
| MySQL | Một MySQL server instance quản lý nhiều database/schema; mỗi database chứa các bảng và đối tượng liên quan. | Tài liệu MySQL thường dùng `database` và `schema` thay thế cho nhau. |
| Microsoft SQL Server | Một máy có thể cài nhiều SQL Server instance; mỗi instance quản lý nhiều database; mỗi database có thể có nhiều schema. | Có default instance và named instance; tên instance tham gia xác định đích kết nối. |

### Ví dụ với PostgreSQL

PostgreSQL dùng thuật ngữ *database cluster* cho tập hợp database được quản lý bởi một server instance. Một cluster PostgreSQL thường được khởi tạo với một data directory. Khi server khởi động với data directory đó, nó quản lý các database trong cluster. Mỗi database có các schema riêng; schema `public` thường có sẵn trong cấu hình mặc định, nhưng quyền và cách sử dụng phụ thuộc phiên bản/cấu hình.

```text
Máy chủ db01
└── PostgreSQL server instance (đang chạy, port 5432)
    └── PostgreSQL cluster / data directory
        ├── database: shop
        │   ├── schema: public
        │   │   ├── customers
        │   │   └── orders
        │   └── schema: billing
        │       └── invoices
        ├── database: reporting
        │   └── schema: public
        │       └── daily_sales
        └── database: postgres
```

Điểm quan trọng: kết nối PostgreSQL luôn làm việc trong ngữ cảnh của một database tại một thời điểm. Muốn truy cập database khác, thông thường ứng dụng mở một kết nối mới hoặc chuyển kết nối theo cách được driver hỗ trợ; không thể coi nhiều database trong cùng cluster như các schema có thể JOIN tự do bằng cú pháp thông thường.

### Ví dụ với MySQL

MySQL server instance có thể quản lý nhiều database. Trong MySQL, từ `SCHEMA` là từ đồng nghĩa với `DATABASE` trong nhiều câu lệnh và tài liệu. Do đó cấu trúc khái niệm có thể hình dung như sau:

```text
Máy chủ db02
└── MySQL server instance (đang chạy, port thường là 3306)
    ├── database/schema: shop
    │   ├── customers
    │   └── orders
    └── database/schema: reporting
        └── daily_sales
```

Ứng dụng chọn database mặc định khi kết nối hoặc đổi database bằng lệnh `USE`. Không nên áp đặt cách hiểu “schema luôn nằm trong database” của PostgreSQL hay SQL Server vào thuật ngữ MySQL.

### Ví dụ với SQL Server

SQL Server phân biệt máy chủ, instance, database và schema. Một máy có thể chạy default instance và một hoặc nhiều named instance. Mỗi instance có thể quản lý nhiều database. Trong database, schema nhóm các đối tượng như bảng và view.

```text
Máy chủ sql01
├── SQL Server instance: MSSQLSERVER (default)
│   ├── database: Shop
│   │   ├── schema: Sales
│   │   │   └── Orders
│   │   └── schema: Billing
│   │       └── Invoices
│   └── database: Reporting
└── SQL Server instance: ANALYTICS (named)
    └── database: Warehouse
```

Khi kết nối named instance, client có thể sử dụng tên máy chủ kèm tên instance, hoặc endpoint/port cụ thể tùy cấu hình mạng. Default instance và named instance có quy tắc định danh khác nhau.

## 4. Phiên bản nào đang được nói đến?

Khi nói “hệ thống đang chạy phiên bản 16”, cần hỏi rõ đó là phiên bản của thành phần nào. Một môi trường có thể đồng thời có:

1. **Phiên bản client:** chương trình trên máy phát lệnh, ví dụ `psql`, `mysql`, một driver JDBC/ODBC hoặc công cụ quản trị.
2. **Phiên bản server/DBMS:** phiên bản phần mềm của instance đang nhận và xử lý kết nối.
3. **Phiên bản hoặc mức tương thích của database:** một số DBMS có thuộc tính compatibility level riêng cho từng database; thuộc tính này ảnh hưởng cách diễn giải hoặc hỗ trợ hành vi tương thích.
4. **Phiên bản extension, driver và thành phần phụ trợ:** plugin, extension, connector hoặc thư viện có vòng đời phiên bản riêng.

Các phiên bản này không bắt buộc giống nhau. Ví dụ, máy tính của lập trình viên có thể cài `psql` phiên bản mới hơn server PostgreSQL ở môi trường thử nghiệm. Client và server vẫn có thể giao tiếp nếu giao thức và tính năng tương thích; tuy nhiên, không nên suy ra khả năng tương thích chỉ từ số phiên bản.

### Phân biệt phiên bản cài đặt và phiên bản đang chạy

Trên máy chủ, có thể tồn tại nhiều bộ cài hoặc binary DBMS. Dịch vụ đang chạy có thể vẫn dùng binary cũ cho đến khi được nâng cấp và khởi động lại theo quy trình. Vì thế:

- Lệnh kiểm tra phiên bản của chương trình client chỉ cho biết phiên bản client.
- Truy vấn gửi qua kết nối sẽ cho biết thông tin server thực sự trả lời kết nối đó.
- Công cụ quản lý dịch vụ hoặc hệ điều hành giúp xác định instance nào đang chạy, binary/cấu hình nào được dùng và endpoint nào được mở.

Ví dụ với PostgreSQL:

```bash
# Chạy trên máy có cài công cụ psql: đây là phiên bản client.
psql --version

# Sau khi kết nối: đây là thông tin phiên bản server đang trả lời.
psql -h db.shop.internal -p 5432 -U shop_app -d shop
```

Trong phiên `psql`:

```sql
SELECT version();
SHOW server_version;

SELECT
    current_database() AS database_name,
    current_user AS login_role,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port;
```

`psql --version` không chứng minh server ở `db.shop.internal` đang chạy cùng phiên bản. Hai kết quả đến từ hai thành phần khác nhau.

### Phiên bản DBMS không đồng nghĩa với phiên bản dữ liệu

Nâng cấp phần mềm DBMS có thể liên quan đến catalog nội bộ, định dạng lưu trữ, extension, hành vi SQL và khả năng tương thích. Một số hệ có thuộc tính compatibility level theo database; một số hệ có yêu cầu chuyển đổi định dạng hoặc chạy quy trình nâng cấp dữ liệu riêng.

Vì vậy, trước khi nâng cấp cần xác định rõ:

- Phiên bản nguồn và phiên bản đích của **server**.
- Những database và extension sẽ bị ảnh hưởng.
- Khả năng tương thích của ứng dụng, driver và cú pháp SQL.
- Cách nâng cấp dữ liệu/cấu trúc nội bộ theo hướng dẫn của sản phẩm.
- Bản backup đã kiểm tra và phương án quay lui hoặc khôi phục.
- Cửa sổ bảo trì, thời gian gián đoạn và kế hoạch xác minh sau nâng cấp.

Không nên chỉ cài binary mới rồi cho rằng mọi database đã tự động được chuyển đổi an toàn. Quy trình nâng cấp phụ thuộc DBMS và phiên bản cụ thể.

## 5. Kết nối tới đúng instance và database

Một chuỗi kết nối thường chỉ rõ nơi dịch vụ lắng nghe và database mà ứng dụng muốn sử dụng. Ví dụ dạng tổng quát:

```text
protocol://username@hostname:port/database
```

Đây là ký hiệu khái niệm; định dạng thực tế khác nhau theo driver. Một cấu hình ứng dụng có thể chứa host, port, database, username, tùy chọn TLS và tham chiếu tới secret chứa mật khẩu. Không ghi mật khẩu trực tiếp vào mã nguồn, file cấu hình được commit hoặc log.

Quá trình kết nối có thể hình dung qua các bước:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Net as Mạng / endpoint
    participant DB as DBMS instance
    participant Data as Database đích
    App->>Net: Kết nối hostname và port
    Net->>DB: Chuyển kết nối tới dịch vụ
    DB->>DB: Xác thực và kiểm tra quyền
    DB->>Data: Mở database được yêu cầu
    Data-->>App: Kết nối sẵn sàng
    App->>Data: Gửi truy vấn
    Data-->>App: Trả kết quả
```

Kết nối có thể thất bại ở nhiều lớp: hostname không phân giải được, mạng hoặc firewall chặn cổng, dịch vụ chưa chạy, TLS không hợp lệ, thông tin đăng nhập sai, database không tồn tại hoặc tài khoản không có quyền kết nối. Do đó, câu “không vào được database” chưa đủ để kết luận nguyên nhân.

### Kiểm tra với PostgreSQL

Kết nối vào database `shop` trên endpoint đã cấu hình:

```bash
psql -h db.shop.internal -p 5432 -U shop_app -d shop
```

Trong `psql`, một số lệnh hữu ích:

```sql
-- Xem database hiện tại và tài khoản hiện tại.
SELECT current_database(), current_user;

-- Liệt kê database mà tài khoản có thể nhìn thấy.
SELECT datname
FROM pg_database
WHERE datistemplate = false
ORDER BY datname;

-- Xem schema và bảng trong database hiện tại.
SELECT schemaname, tablename
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, tablename;
```

Các truy vấn catalog có thể bị giới hạn bởi quyền. Không nhìn thấy một đối tượng chưa chắc chứng minh đối tượng đó không tồn tại; cần xét quyền và cách lọc kết quả.

### Kiểm tra với MySQL

```bash
mysql -h db.shop.internal -P 3306 -u shop_app -p shop
```

Sau khi kết nối:

```sql
SELECT VERSION() AS server_version,
       DATABASE() AS current_database,
       CURRENT_USER() AS authenticated_account;

SHOW DATABASES;
SHOW TABLES;
```

`-p` yêu cầu công cụ hỏi mật khẩu; không nối mật khẩu vào câu lệnh để tránh lộ trong lịch sử shell hoặc danh sách tiến trình. `SHOW DATABASES` có thể chỉ hiển thị những database mà tài khoản được phép nhìn thấy.

### Kiểm tra với SQL Server

```sql
SELECT
    @@SERVERNAME AS server_name,
    SERVERPROPERTY('ProductVersion') AS product_version,
    SERVERPROPERTY('Edition') AS edition,
    DB_NAME() AS current_database,
    ORIGINAL_LOGIN() AS original_login;

SELECT name
FROM sys.databases
ORDER BY name;
```

Kết quả cho biết tên server, phiên bản sản phẩm và database hiện tại của kết nối. Việc liệt kê database cũng phụ thuộc quyền nhìn metadata.

## 6. Một instance có nhiều database: khi nào nên tách?

Giả sử một cửa hàng có ứng dụng bán hàng, hệ thống quản lý kho và báo cáo nội bộ. Có nhiều cách tổ chức:

- **Một database, nhiều schema:** các nhóm đối tượng dùng chung một database, phân vùng tên và quyền theo schema. Cách này thuận tiện khi cần truy vấn kết hợp dữ liệu trong cùng database và có chung vòng đời quản trị.
- **Nhiều database trong một instance:** tách dữ liệu theo ứng dụng hoặc mục đích, có thể quản lý quyền và một số hoạt động backup/restore ở mức database tùy hệ. Các database vẫn chia sẻ tài nguyên instance và máy chủ.
- **Nhiều instance:** tách cấu hình DBMS, cổng, vùng dữ liệu, lịch bảo trì hoặc mức sử dụng tài nguyên. Nếu cùng nằm trên một máy vật lý, chúng vẫn chia sẻ phần cứng và miền sự cố của máy đó.
- **Nhiều máy chủ hoặc dịch vụ độc lập:** tăng mức cách ly tài nguyên và miền sự cố, hỗ trợ mở rộng hoặc đáp ứng yêu cầu vận hành khác nhau; đổi lại chi phí, độ phức tạp mạng và quản trị cao hơn.

| Tiêu chí | Nhiều schema trong một database | Nhiều database trong một instance | Nhiều instance hoặc máy chủ |
|---|---|---|---|
| Tổ chức logic | Phân nhóm đối tượng trong cùng database | Tách database | Tách dịch vụ DBMS hoặc hạ tầng |
| Chia sẻ tài nguyên | Chung database và instance | Chung instance và máy chủ | Có thể tách cấu hình; chỉ tách phần cứng khi đặt trên host khác |
| Phân quyền | Có thể cấp quyền theo schema/đối tượng | Có thể quản lý quyền theo database và đối tượng | Có phạm vi quản trị, tài khoản và cấu hình riêng hơn |
| Sao lưu/phục hồi | Thường theo database hoặc phạm vi được DBMS hỗ trợ | Có thể thao tác riêng từng database | Có thể có lịch và chính sách riêng theo instance/host |
| Độ phức tạp | Thấp hơn | Trung bình | Cao hơn, cần quản trị thêm kết nối, giám sát và vận hành |

Không có lựa chọn nào tự động tốt nhất. Cần xem xét các câu hỏi:

1. Các ứng dụng có cần JOIN hoặc giao dịch xuyên qua dữ liệu của nhau không?
2. Có cần phân quyền, sao lưu, phục hồi hoặc bảo trì theo lịch khác nhau không?
3. Một ứng dụng có thể tiêu thụ quá nhiều CPU, RAM, kết nối hoặc I/O và ảnh hưởng ứng dụng khác không?
4. Yêu cầu tuân thủ có buộc dữ liệu hoặc khóa mã hóa phải ở một miền quản trị riêng không?
5. Có cần nâng cấp một thành phần mà không ảnh hưởng thành phần còn lại không?
6. Nhóm vận hành có đủ năng lực theo dõi và phục hồi nhiều dịch vụ không?

### Phân tách logic không phải là cách ly tài nguyên

Tạo thêm database trên cùng instance có thể giúp phân quyền và tổ chức dữ liệu, nhưng không có nghĩa database mới được cấp CPU, RAM hoặc ổ đĩa riêng. Một truy vấn nặng trong database báo cáo vẫn có thể chiếm tài nguyên chung và làm ứng dụng bán hàng chậm đi.

Tương tự, tạo hai instance trên cùng máy chủ có thể tách cấu hình và tiến trình, nhưng nếu máy chủ hết RAM hoặc ổ đĩa gặp sự cố, cả hai vẫn có thể bị ảnh hưởng. Muốn cách ly miền sự cố phần cứng, cần xem xét triển khai trên các host hoặc dịch vụ độc lập cùng kiến trúc phục hồi phù hợp.

## 7. Instance đang chạy không có nghĩa mọi database đều sẵn sàng

Một DBMS instance có thể đang hoạt động nhưng một database cụ thể vẫn không đáp ứng yêu cầu của ứng dụng. Ví dụ database có thể đang trong quá trình phục hồi, bị đặt chế độ chỉ đọc, bị khóa truy cập bởi bảo trì hoặc tài khoản ứng dụng chưa được cấp quyền. Trạng thái và cách biểu diễn phụ thuộc sản phẩm.

Khi chẩn đoán, hãy đi từ ngoài vào trong:

| Lớp kiểm tra | Câu hỏi | Ví dụ nguyên nhân |
|---|---|---|
| Định danh | Ứng dụng đang dùng đúng hostname/endpoint không? | Cấu hình trỏ nhầm môi trường test |
| Mạng | Hostname phân giải được và port truy cập được không? | DNS, route, firewall, security group |
| Dịch vụ | Instance có đang chạy và lắng nghe không? | Service dừng, sai port, cấu hình bind sai địa chỉ |
| Bảo mật kết nối | TLS và xác thực có thành công không? | Chứng chỉ hết hạn, sai mật khẩu, sai phương thức xác thực |
| Database | Database yêu cầu có tồn tại và sẵn sàng không? | Sai tên database, database đang phục hồi hoặc bảo trì |
| Quyền | Tài khoản có quyền kết nối và thao tác cần thiết không? | Thiếu quyền CONNECT, SELECT, INSERT hoặc quyền trên schema |
| Tài nguyên | Instance có đủ tài nguyên để xử lý không? | Hết kết nối, thiếu dung lượng đĩa, bộ nhớ hoặc I/O quá tải |

Việc kiểm tra nên ưu tiên quan sát và truy vấn trạng thái bằng tài khoản được cấp quyền. Không nên thử đăng nhập bằng tài khoản quản trị cao nhất hoặc thay đổi cấu hình sản xuất chỉ để “xem có chạy không”.

## 8. Phiên bản và môi trường triển khai

Một ứng dụng thường có nhiều môi trường: development, test/staging và production. Mỗi môi trường có thể có endpoint, instance, database, tài khoản và phiên bản DBMS riêng. Tên database giống nhau không có nghĩa chúng là cùng một nơi.

Ví dụ:

| Môi trường | Endpoint | Database | Mục đích |
|---|---|---|---|
| Development | `localhost:5432` | `shop_dev` | Lập trình trên máy cá nhân |
| Staging | `db-staging.internal:5432` | `shop_stage` | Kiểm thử gần với cấu hình production |
| Production | `db-prod.internal:5432` | `shop` | Phục vụ người dùng thật |

Các giá trị chỉ là ví dụ. Cần quản lý endpoint và secret riêng cho từng môi trường để tránh ứng dụng thử nghiệm ghi nhầm dữ liệu thật. Việc đồng bộ phiên bản giữa môi trường giúp giảm bất ngờ, nhưng production vẫn cần được nâng cấp theo kế hoạch đã kiểm thử.

Khi vận hành phiên bản DBMS, nhóm kỹ thuật nên duy trì danh mục tối thiểu gồm:

- Sản phẩm DBMS, phiên bản chính/phụ và edition nếu có.
- Host hoặc dịch vụ cloud, endpoint, port và môi trường.
- Instance nào đang chạy, database nào được quản lý.
- Phiên bản driver/client và extension quan trọng.
- Người hoặc nhóm chịu trách nhiệm, lịch backup, lịch nâng cấp và trạng thái hỗ trợ của phiên bản.

Với dịch vụ DBMS được quản lý, nhà cung cấp có thể chịu trách nhiệm cập nhật hệ điều hành và một phần vận hành hạ tầng; chủ ứng dụng vẫn cần hiểu phiên bản DBMS, cửa sổ bảo trì, tương thích driver, backup, quyền truy cập và tác động của nâng cấp.

## 9. Quy trình tạo một database mới

Giả sử instance PostgreSQL đã chạy và nhóm muốn tạo database `inventory`. Một quy trình có kiểm soát có thể gồm:

1. Xác định database mới cần tách vì lý do nào: vòng đời, quyền, backup, tải truy vấn hay yêu cầu tổ chức.
2. Kiểm tra instance đích, phiên bản, tài nguyên, quy ước tên và chính sách quản trị.
3. Tạo database bằng tài khoản có quyền quản trị phù hợp.
4. Tạo role ứng dụng riêng và cấp quyền tối thiểu trên database/schema/đối tượng cần dùng.
5. Chạy migration để tạo schema, bảng, khóa, ràng buộc và chỉ mục.
6. Cấu hình kết nối ứng dụng bằng secret an toàn; kiểm tra endpoint, database, role và TLS.
7. Thiết lập backup, giám sát, cảnh báo dung lượng và quy trình phục hồi.

Ví dụ minh họa PostgreSQL:

```sql
-- Thực hiện bởi tài khoản có quyền tạo database.
CREATE DATABASE inventory;

-- Tạo role đăng nhập riêng; mật khẩu nên được thiết lập qua
-- công cụ/quy trình quản lý bí mật của môi trường.
CREATE ROLE inventory_app LOGIN;

GRANT CONNECT ON DATABASE inventory TO inventory_app;
```

Sau đó kết nối vào `inventory` để tạo schema và cấp quyền trên các đối tượng cụ thể. `GRANT CONNECT` chỉ cho phép kết nối tới database; nó không tự cấp quyền đọc/ghi mọi bảng. Quyền cần được cấp theo nhu cầu thực tế, có xét quyền trên schema và bảng.

Lệnh SQL tạo database và role là ví dụ khái niệm. Quyền, cú pháp, cách đặt mật khẩu và cơ chế cấp quyền mặc định khác nhau giữa các DBMS; hãy dùng hướng dẫn đúng phiên bản đang vận hành.

## 10. Những hiểu lầm thường gặp

**“Tên máy chủ chính là tên database.”** Hostname xác định nơi tìm dịch vụ; database là tập dữ liệu logic bên trong DBMS. Một endpoint thường có thể phục vụ nhiều database.

**“Cài DBMS là instance đã chạy.”** Cài đặt tạo phần mềm và cấu hình cần thiết. Instance chỉ hoạt động khi dịch vụ/tiến trình được khởi động và sẵn sàng nhận kết nối.

**“Một instance chỉ chứa một database.”** Nhiều DBMS cho phép một instance quản lý nhiều database. Tuy nhiên, cách tổ chức và giới hạn phụ thuộc sản phẩm.

**“Database và schema luôn là hai cấp khác nhau.”** Điều này đúng với PostgreSQL và SQL Server theo mô hình thông dụng; trong MySQL, hai thuật ngữ thường đồng nghĩa.

**“Máy cài client phiên bản 16 thì server cũng là phiên bản 16.”** Client và server là hai thành phần riêng. Hãy truy vấn phiên bản qua kết nối để xác định server đang trả lời.

**“Tạo database riêng sẽ có tài nguyên riêng.”** Database riêng tạo ranh giới logic và quản trị nhất định. Nó vẫn chia sẻ tài nguyên instance và máy chủ nếu cùng triển khai trên đó.

**“Instance đang chạy tức là database nào cũng kết nối được.”** Database có thể chưa sẵn sàng, ở chế độ chỉ đọc, bị bảo trì hoặc tài khoản không có quyền.

## 11. Tự kiểm tra

**Tình huống A.** Máy tính của bạn có `psql` phiên bản mới. Bạn kết nối tới server PostgreSQL của công ty và chạy `SELECT version();`. Hai lệnh `psql --version` và `SELECT version();` có nhất thiết trả cùng một phiên bản không?  
*Gợi ý:* Không. Lệnh đầu cho biết client; truy vấn sau cho biết server đang trả lời kết nối.

**Tình huống B.** Một instance PostgreSQL đang phục vụ database `shop` và `reporting`. Đội báo cáo chạy truy vấn quét toàn bộ dữ liệu khiến ứng dụng bán hàng chậm. Việc tạo thêm database `reporting` đã cách ly tài nguyên chưa?  
*Gợi ý:* Chưa. Hai database vẫn chia sẻ tài nguyên instance/host. Cần xem xét tối ưu truy vấn, chỉ mục, replica đọc hoặc tách tài nguyên theo yêu cầu tải và vận hành.

**Tình huống C.** Ứng dụng báo lỗi “database does not exist”. Bạn nên kiểm tra điều gì trước khi tạo database mới?  
*Gợi ý:* Xác minh endpoint, port, tên database, môi trường, instance và quyền nhìn metadata. Có thể ứng dụng đang trỏ nhầm server hoặc cấu hình sai tên; tạo database mới vội vàng có thể che lấp lỗi cấu hình.

**Tình huống D.** Nhóm cài binary DBMS phiên bản mới trên máy chủ nhưng chưa khởi động lại dịch vụ. Có thể kết luận instance đã chạy phiên bản mới chưa?  
*Gợi ý:* Chưa. Hãy xác định binary mà tiến trình đang dùng, trạng thái dịch vụ và phiên bản server trả về qua kết nối; sau đó thực hiện quy trình nâng cấp đúng sản phẩm.

### Điều cần nhớ

Máy chủ cung cấp hạ tầng và endpoint; DBMS là phần mềm quản lý dữ liệu; instance là môi trường DBMS đang hoạt động; database là tập dữ liệu logic được instance quản lý; schema và bảng tổ chức các đối tượng bên trong theo quy tắc từng sản phẩm. Phiên bản client, phiên bản server đang chạy và mức tương thích của database là những thông tin khác nhau. Khi kết nối hoặc vận hành, hãy xác định đúng từng lớp trước khi thay đổi cấu hình, tạo database hay nâng cấp hệ thống.
