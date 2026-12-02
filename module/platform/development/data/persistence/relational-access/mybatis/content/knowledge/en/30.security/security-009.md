# Cấp quyền tối thiểu cho tài khoản cơ sở dữ liệu

Một Mapper MyBatis chỉ chạy được các thao tác mà tài khoản JDBC có quyền thực hiện. Nếu datasource dùng tài khoản sở hữu toàn bộ lược đồ hoặc tài khoản quản trị, một lỗi SQL, một đường gọi thiếu kiểm tra hoặc một thành phần bị xâm nhập có thể có phạm vi tác động lớn hơn nhu cầu thật của ứng dụng.

Nguyên tắc quyền tối thiểu là cấp cho mỗi tài khoản đúng các khả năng cần thiết cho vai trò của nó, trên đúng đối tượng và phạm vi cần dùng. Với ứng dụng MyBatis, điều này đòi hỏi đối chiếu Mapper, SQL, datasource, migration và các tác vụ vận hành thay vì cấp quyền rộng chỉ để mọi câu lệnh đều chạy được.

## 1. Quyền database là một lớp bảo vệ riêng

Có ít nhất ba lớp khác nhau:

```text
Phân quyền ứng dụng
    → Người dùng được thực hiện use case nào trên dữ liệu nào?

SQL và mapping
    → Điều kiện tenant, owner, trạng thái và binding có đúng không?

Quyền tài khoản database
    → Connection kỹ thuật được phép thực hiện những thao tác nào?
```

Tài khoản database thường được nhiều request dùng chung qua connection pool. Database không tự biết mỗi HTTP request thuộc người dùng nghiệp vụ nào chỉ vì Mapper có `#{userId}`.

Do đó:

- Tài khoản chỉ được SELECT không tự bảo đảm mọi hàng SELECT đều thuộc đúng người dùng.
- Điều kiện tenant trong SQL không thay thế việc giới hạn quyền DDL của tài khoản.
- `#{...}` giúp binding giá trị nhưng không tự giảm các quyền đã cấp cho connection.
- Quyền tối thiểu giảm phạm vi tác động, không thay thế kiểm tra quyền và thiết kế query.

## 2. Tách tài khoản theo vai trò thực tế

| Vai trò | Nhu cầu thường gặp | Những quyền thường không cần |
|---|---|---|
| Ứng dụng giao dịch | SELECT và các thao tác ghi cần thiết trên dữ liệu sở hữu | Tạo/drop bảng, quản lý role, cấp quyền cho người khác |
| Báo cáo chỉ đọc | SELECT trên bảng/view được phép | INSERT, UPDATE, DELETE, quyền sequence không cần dùng |
| Migration | Tạo/thay đổi đối tượng và chuyển dữ liệu theo kế hoạch | Quyền quản trị toàn server nếu phạm vi schema đã đủ |
| Tác vụ vận hành chuyên biệt | Một tập thao tác như lưu trữ hoặc dọn dữ liệu | Mọi quyền trên toàn database chỉ vì chạy nền |
| Theo dõi hệ thống | Các khả năng quan sát được xác định | Đọc mọi dữ liệu nghiệp vụ hoặc sửa lược đồ |

Không nhất thiết mỗi method Mapper có một tài khoản riêng. Tách theo ranh giới vận hành và khả năng cần dùng thường thực tế hơn.

Một application instance chỉ làm nghiệp vụ đơn hàng không nên mặc định được sửa dữ liệu lương, quản lý tài khoản database hoặc xóa toàn bộ schema.

### Tách migration khỏi runtime

Runtime thường cần DML, còn migration cần một phần DDL. Nếu dùng cùng một tài khoản, ứng dụng sẽ giữ các quyền nâng cấp lược đồ trong suốt thời gian phục vụ request.

Có thể chạy migration bằng một bước triển khai riêng với credential riêng, rồi khởi động ứng dụng bằng tài khoản runtime. Với ứng dụng cho migration chạy lúc startup, cần nhận thức rõ tiến trình đó có thông tin kết nối và khả năng cao hơn trong giai đoạn nào.

Chỉ đổi tên biến từ `adminUser` sang `appUser` không giảm quyền. Cần kiểm tra quyền hiệu lực trong database.

## 3. Lập danh sách từ các statement thực sự dùng

Ví dụ một module đơn hàng:

| Thành phần | Thao tác SQL | Quyền cần xem xét |
|---|---|---|
| `OrderQueryMapper.findById` | SELECT từ `shop.orders` | Quyền schema và SELECT các dữ liệu cần dùng |
| `OrderCommandMapper.insert` | INSERT và lấy ID | INSERT, quyền cột trả về hoặc sequence tùy cách sinh key |
| `OrderCommandMapper.changeStatus` | UPDATE status/version có điều kiện | UPDATE các cột đó và SELECT phục vụ điều kiện/RETURNING theo database |
| `OrderExportMapper` | SELECT từ view báo cáo | SELECT trên view và ngữ nghĩa quyền của view |
| Migration | ALTER TABLE, CREATE INDEX | Quyền sở hữu hoặc quyền DDL tương ứng |

MyBatis `useGeneratedKeys`, `selectKey` hoặc một SQL provider có thể làm phát sinh nhu cầu không rõ khi chỉ nhìn tên method. Stored procedure cũng có thể chạy thao tác bên trong khác với vẻ ngoài của một lời gọi Mapper.

Cần xét:

- Các bảng, view, sequence và routine thực tế được dùng.
- Các cột đọc/ghi nếu muốn giới hạn ở mức cột.
- Những câu lệnh chạy khi khởi động, kiểm tra sức khỏe hoặc xử lý nền.
- Resource mapper được nạp vào từng `SqlSessionFactory`.
- Các đường SQL viết tay ngoài Mapper chính.

Nếu không có use case DELETE, không cần cấp DELETE chỉ vì một mẫu cấu hình thường cấp đủ bốn quyền CRUD.

## 4. Ví dụ role PostgreSQL có phạm vi rõ ràng

Các SQL sau là minh họa cho một database PostgreSQL tên `shopdb`. Chúng cần được thực hiện bởi người hoặc quy trình quản trị có quyền phù hợp, theo kế hoạch cấp quyền của môi trường. Không dùng nguyên danh sách này cho mọi database hoặc mọi module.

### Tạo role sở hữu và role runtime

```sql
CREATE ROLE shop_owner NOLOGIN;
CREATE ROLE order_runtime NOLOGIN;
CREATE ROLE order_reader NOLOGIN;

CREATE ROLE order_api_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

CREATE ROLE order_report_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

CREATE ROLE shop_migration_login
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

GRANT order_runtime TO order_api_login;
GRANT order_reader TO order_report_login;
GRANT shop_owner TO shop_migration_login;
```

Đây là phần role/privilege, chưa phải cấu hình đầy đủ cơ chế xác thực, mật khẩu, chứng chỉ hoặc giới hạn kết nối. Credential cần được cấp qua quy trình quản lý bí mật phù hợp, không đặt một mật khẩu dùng chung trong bài SQL được commit.

`order_api_login` và `order_report_login` không được làm thành viên `shop_owner`. Nếu runtime sở hữu bảng hoặc có thể chuyển sang role sở hữu, việc chỉ nhìn các lệnh GRANT DML sẽ không phản ánh toàn bộ quyền thực tế.

### Tạo schema với owner riêng

```sql
CREATE SCHEMA shop AUTHORIZATION shop_owner;

GRANT CONNECT ON DATABASE shopdb
    TO order_api_login, order_report_login, shop_migration_login;
```

Ví dụ cấp CONNECT cụ thể không tự thu hồi quyền đã có qua `PUBLIC` hoặc các role khác. Cần audit những đường quyền đó trong môi trường thực tế.

Migration có thể tạo đối tượng dưới role owner được chọn rõ ràng:

```sql
SET ROLE shop_owner;

CREATE TABLE shop.orders (
    id BIGSERIAL PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

RESET ROLE;
```

`SET ROLE` ở đây thuộc phiên migration có quyền thành viên phù hợp. Runtime không cần giữ quyền chuyển sang `shop_owner`.

Việc tạo đối tượng dưới owner thống nhất cũng quan trọng cho default privileges. Đối tượng do một role khác tạo có thể không nhận chính sách mặc định mà nhóm tưởng đã cấu hình.

## 5. Cấp quyền DML và sequence vừa đủ

```sql
GRANT USAGE ON SCHEMA shop
    TO order_runtime, order_reader;

GRANT SELECT ON TABLE shop.orders
    TO order_runtime, order_reader;

GRANT INSERT ON TABLE shop.orders
    TO order_runtime;

GRANT UPDATE (status, version) ON TABLE shop.orders
    TO order_runtime;

GRANT USAGE ON SEQUENCE shop.orders_id_seq
    TO order_runtime;
```

Trong ví dụ:

- Runtime được đọc đơn, tạo đơn và đổi trạng thái/version.
- Runtime không được sửa `total_amount` bằng UPDATE chỉ nhờ các grant này.
- Runtime không được DELETE hoặc TRUNCATE bảng chỉ vì có INSERT/UPDATE.
- Reader chỉ có quyền đọc đã nêu, không cần lấy giá trị mới từ sequence.

`BIGSERIAL` sử dụng sequence. Quyền trên bảng và quyền sử dụng sequence là các đối tượng riêng trong PostgreSQL. Nếu INSERT cần gọi sequence mà chưa có quyền tương ứng, ứng dụng có thể gặp lỗi dù đã có INSERT trên bảng.

Cách sinh ID khác, chẳng hạn identity column, sequence gọi tường minh, `selectKey` hoặc bộ sinh ID phía ứng dụng, cần được đánh giá theo chính cơ chế đó. Không cấp mọi quyền trên mọi sequence như một phản xạ khi gặp lỗi generated key.

### Quyền mức cột có chi phí bảo trì

Một SQL generated có thể UPDATE nhiều cột hơn use case cần. Với grant chỉ cho `status, version`, nó sẽ bị từ chối nếu ghi thêm cột khác. Đây có thể là tín hiệu tốt rằng Mapper chưa phù hợp hợp đồng, không phải lý do tự động mở rộng toàn bộ quyền.

Nếu ứng dụng thật có nghiệp vụ sửa số tiền hợp lệ, cần thiết kế thao tác và quyền tương ứng. Mục tiêu là đáp ứng đủ chức năng đã được duyệt, không làm ứng dụng không thể hoạt động.

Quyền INSERT trong ví dụ được cấp ở mức bảng. Nếu cần hạn chế những cột được phép insert, có thể dùng quyền mức cột và xem xét ảnh hưởng của default, generated key và câu INSERT cụ thể.

## 6. Quyền hiệu lực đến từ nhiều nguồn

Một tài khoản có thể có quyền qua:

- GRANT trực tiếp.
- Role mà nó là thành viên và khả năng chuyển role.
- Quyền của `PUBLIC`.
- Việc sở hữu đối tượng.
- Thuộc tính đặc biệt như superuser hoặc bypass RLS.
- Routine/view có ngữ nghĩa thực thi dưới quyền khác.

Vì vậy, việc không thấy `GRANT DELETE TO order_api_login` không chứng minh tài khoản không thể xóa. Nó có thể nhận quyền qua `order_runtime`, một role cũ hoặc quyền sở hữu.

Không dùng tài khoản quản trị trong development rồi chỉ kiểm tra runtime ở production. Các lỗi thiếu quyền và những quyền thừa đều dễ bị bỏ qua nếu toàn bộ test chạy bằng owner.

### Một số truy vấn kiểm tra PostgreSQL

```sql
SELECT
    has_schema_privilege(
        'order_api_login', 'shop', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'order_api_login', 'shop.orders', 'SELECT'
    ) AS can_select,
    has_column_privilege(
        'order_api_login', 'shop.orders', 'status', 'UPDATE'
    ) AS can_update_status,
    has_column_privilege(
        'order_api_login', 'shop.orders', 'total_amount', 'UPDATE'
    ) AS can_update_total,
    has_sequence_privilege(
        'order_api_login', 'shop.orders_id_seq', 'USAGE'
    ) AS can_use_order_sequence;
```

Các truy vấn quyền hữu ích nhưng không thay thế hoàn toàn việc đăng nhập bằng tài khoản thật và chạy use case. Cần xét cả role hiện tại, khả năng `SET ROLE`, owner và các cơ chế quyền đặc biệt mà ứng dụng có thể sử dụng.

## 7. Đối tượng mới và default privileges

Cấp quyền cho bảng hiện tại không tự bảo đảm mọi bảng tạo trong tương lai có cùng quyền. Cần chọn một chính sách:

### Cấp cụ thể trong migration

Migration tạo bảng hoặc sequence mới rồi cấp đúng quyền cho các role cần dùng. Cách này dễ giữ phạm vi hẹp nếu các bảng trong cùng schema có độ nhạy cảm khác nhau.

### Dùng default privileges cho một phạm vi đồng nhất

Ví dụ:

```sql
ALTER DEFAULT PRIVILEGES
    FOR ROLE shop_owner
    IN SCHEMA shop
    GRANT SELECT ON TABLES TO order_reader;
```

Lệnh này thể hiện ý định cấp SELECT cho các đối tượng bảng/view thuộc phạm vi tương ứng được `shop_owner` tạo về sau. Nó không cấp lại quyền cho mọi đối tượng đã tồn tại và không tự áp dụng cho đối tượng do một owner khác tạo.

Chỉ dùng một grant tương lai rộng như vậy nếu `order_reader` thực sự được phép đọc mọi đối tượng thuộc phạm vi đó. Nếu schema có thể chứa bảng nhạy cảm mới, cấp cụ thể từng đối tượng có thể phù hợp hơn.

Tương tự, default privileges cho sequence phải được xem xét riêng. Không nghĩ rằng mặc định trên TABLES tự bao gồm sequence.

Khi column-level privilege là một phần của thiết kế, migration thay cột hoặc tạo lại đối tượng cần cập nhật grant tương ứng. Kiểm tra quyền nên là một phần của kiểm chứng thay đổi lược đồ.

## 8. Đặt đúng tài khoản vào datasource

Một cấu hình runtime minh họa:

```yaml
spring:
  datasource:
    url: ${ORDER_DB_URL}
    username: ${ORDER_DB_USER}
    password: ${ORDER_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/order/**/*.xml
```

Các biến này cần trỏ tới tài khoản runtime, không phải tài khoản migration hoặc owner. Không log password hoặc toàn bộ chuỗi kết nối có chứa credential.

Tên datasource “readOnly” không tự giảm quyền. `@Transactional(readOnly = true)` cũng không thay việc cấp tài khoản chỉ đọc. Nếu cần một connection không thể ghi vì quyền database, hãy cấu hình và kiểm tra quyền của đúng tài khoản đó.

Với nhiều datasource:

```text
Order transaction mapper
    → SqlSessionFactory giao dịch
        → datasource runtime

Report mapper
    → SqlSessionFactory báo cáo
        → datasource reader
```

Cần kiểm tra `@MapperScan` hoặc cấu hình tương ứng gắn từng nhóm mapper với đúng factory. Một mapper đọc bị gắn nhầm vào datasource owner vẫn có thể chạy thành công nhưng vi phạm thiết kế quyền.

### Connection pool và trạng thái phiên

Không tùy tiện `SET ROLE` sang quyền cao rồi trả connection về pool mà không có cơ chế phục hồi trạng thái đáng tin cậy. Request tiếp theo có thể nhận một phiên với khả năng khác dự kiến.

Tách datasource theo vai trò thường dễ quan sát hơn việc đổi quyền tùy từng request. Nếu kiến trúc cần đổi role hoặc session context, phải có hợp đồng thiết lập, dọn trạng thái và kiểm chứng khi xảy ra lỗi.

## 9. View, function và RLS cần được đánh giá riêng

### View hoặc báo cáo được giới hạn

Một tài khoản báo cáo có thể chỉ được SELECT trên view trả các cột hoặc dữ liệu đã tổng hợp cần thiết, thay vì toàn bảng gốc. Cần kiểm tra ngữ nghĩa quyền và cách thực thi của view theo database và cấu hình đang dùng.

Một view được đặt tên “safe” không tự chứng minh nó không làm lộ cột nhạy cảm hoặc không mở đường truy cập ngoài hợp đồng.

### Stored routine

Tài khoản chỉ có EXECUTE trên một routine vẫn có thể gây tác động lớn nếu routine chạy dưới quyền owner và cho phép thao tác rộng. Cần xem cả quyền gọi lẫn nội dung và ngữ nghĩa thực thi của routine.

Các routine chạy dưới quyền cao hơn người gọi phải có phạm vi, cách phân giải tên và đầu vào được kiểm soát. Runtime không nên có khả năng tạo đối tượng trong một schema được code đặc quyền tin cậy rồi lợi dụng việc phân giải tên.

### Row-level security

RLS có thể bổ sung kiểm soát theo hàng nếu hệ thống thiết kế đúng role, policy và ngữ cảnh người gọi. Không mặc định việc bật RLS là đủ khi runtime vẫn là owner hoặc có khả năng bypass phù hợp.

Nếu policy phụ thuộc tenant trong trạng thái session, cần bảo đảm nguồn tenant đáng tin cậy và không bị lẫn qua pool. Một giá trị do client tùy ý chọn không trở thành quyền chỉ vì nó đã được đặt vào session database.

Đây là các lớp bảo vệ có hợp đồng riêng, không phải khả năng MyBatis tự áp dụng khi thấy `tenantId` trong tham số.

## 10. Kiểm thử bằng đúng tài khoản runtime

Một bộ kiểm chứng nên có cả thao tác được phép và bị từ chối.

| Tài khoản | Thao tác | Kỳ vọng theo ví dụ |
|---|---|---|
| Runtime | SELECT đơn hàng | Được phép về mặt quyền database |
| Runtime | INSERT dùng sequence đã cấp | Được phép |
| Runtime | UPDATE status/version | Được phép |
| Runtime | UPDATE total_amount | Bị từ chối nếu không có nguồn quyền khác |
| Runtime | DELETE hoặc TRUNCATE orders | Bị từ chối |
| Runtime | CREATE TABLE trong schema shop | Bị từ chối |
| Reader | SELECT dữ liệu được cấp | Được phép |
| Reader | INSERT/UPDATE/DELETE | Bị từ chối |
| Runtime | Chuyển sang role owner | Không được phép theo thiết kế |

Mỗi negative test cần được chạy trong một bối cảnh kiểm thử được kiểm soát. Với PostgreSQL, một lỗi trong transaction có thể khiến transaction ở trạng thái lỗi cho tới rollback; không để lỗi đầu làm các kiểm tra tiếp theo cho kết quả gây nhầm lẫn.

Test không nên chỉ đọc file GRANT rồi khẳng định đúng. Cần xác minh connection thực sự dùng tài khoản nào và thực thi các statement liên quan.

### Kiểm tra tích hợp MyBatis

Ngoài quyền đơn lẻ, chạy:

- Một luồng tạo đơn có generated key.
- Một cập nhật có điều kiện và version.
- Một giao dịch rollback nhiều thao tác.
- Các mapper báo cáo với tài khoản reader.
- Lần chạy sau migration thêm bảng/cột/sequence mới.

Nếu các test dùng container database, hãy tách tài khoản khởi tạo/migration khỏi tài khoản mà application test dùng để chạy Mapper.

## 11. Xử lý lỗi thiếu quyền mà không mở rộng tùy tiện

| Lỗi hoặc biểu hiện | Hướng kiểm tra |
|---|---|
| Thiếu quyền schema | Runtime có USAGE ở schema cần truy cập không? |
| Thiếu quyền sequence | Cách sinh ID dùng sequence nào và cần quyền nào? |
| Chỉ một UPDATE bị từ chối | SQL có ghi cột ngoài hợp đồng hoặc quyền cột chưa đúng không? |
| Bảng mới lỗi sau deploy | Migration đã cấp quyền và owner/default privileges có đúng không? |
| Reader vẫn ghi được | Có role kế thừa, owner hoặc datasource bị cấu hình nhầm không? |
| Chỉ môi trường đóng gói bị lỗi | Mapper/factory/datasource có khác với môi trường kiểm thử không? |

Không chữa mọi lỗi bằng `GRANT ALL ON ALL TABLES` hoặc dùng lại tài khoản admin. Trước hết xác định thao tác có thuộc chức năng hợp lệ không, sau đó sửa SQL, cấu hình hoặc grant nhỏ nhất cần thiết.

Khi bỏ một use case hoặc chuyển sang một thiết kế khác, quyền cũ cũng cần được xem lại. Quyền chỉ được cộng thêm qua nhiều năm sẽ dần xa nguyên tắc tối thiểu dù mỗi lần cấp ban đầu có lý do.

## 12. Giới hạn của lớp bảo vệ này

Một tài khoản chỉ đọc vẫn có thể đọc toàn bộ dữ liệu mà nó được cấp SELECT. Nếu ứng dụng bị điều khiển để thực hiện truy vấn ngoài ý định, quyền chỉ đọc không ngăn việc lộ dữ liệu trong phạm vi đó.

Một tài khoản được UPDATE status vẫn có thể thay đổi nhiều hàng nếu SQL thiếu điều kiện và quyền ở database không giới hạn theo hàng. Vì vậy, cần kết hợp:

- Binding giá trị và allowlist cấu trúc SQL khi cần.
- Điều kiện quyền đối tượng, tenant và trạng thái.
- Giới hạn và kiểm chứng các thao tác batch.
- Role database có phạm vi phù hợp.
- Cấu hình migration, secret, pool và logging đúng trách nhiệm.

Quyền tối thiểu tạo một giới hạn kỹ thuật độc lập cho connection MyBatis. Giá trị của nó nằm ở việc runtime có đủ khả năng thực hiện công việc đã xác định, đồng thời không giữ các quyền sở hữu, quản trị hoặc thao tác dữ liệu mà use case không cần.