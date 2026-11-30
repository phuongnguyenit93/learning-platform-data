# Thiết lập PostgreSQL, MySQL hoặc database được hỗ trợ

Database Monitoring (DBM) giúp nối câu hỏi “database đang bận ở đâu?” với metrics truy vấn, hoạt động phiên kết nối và những bằng chứng được engine cung cấp. Để có dữ liệu đáng tin, cần chọn đúng database instance, bật nguồn thống kê phù hợp, cấp quyền giám sát và cấu hình Agent. Một kết nối TCP thành công hoặc một biểu đồ CPU xuất hiện chưa chứng minh DBM đã được thiết lập đầy đủ.

Bài học thuộc chương **Cơ sở dữ liệu**, hướng dẫn thiết lập Datadog cho PostgreSQL, MySQL và cách chọn đường triển khai cho các engine được hỗ trợ khác. Phần thực hành dùng database thử nghiệm, dữ liệu giả và Agent có quyền quản trị riêng. Các lệnh SQL và cấu hình dưới đây là ví dụ để điều chỉnh theo môi trường; bài học không giả định đã kết nối hoặc thay đổi database thật.

## 1. Xác định mức quan sát cần đưa vào vận hành

Tách các lớp dữ liệu ngay từ đầu:

| Lớp | Câu hỏi giải quyết | Nguồn điển hình |
| --- | --- | --- |
| Hạ tầng | CPU, bộ nhớ, đĩa và mạng có vấn đề không? | Agent trên host hoặc cloud integration |
| Database integration | Kết nối, cache, replication và trạng thái engine ra sao? | Check đăng nhập database |
| DBM query metrics | Nhóm truy vấn nào đóng góp tải và thời gian? | Thống kê truy vấn của engine |
| Activity/samples/plans | Phiên nào đang chạy, đang chờ, kế hoạch nào được lấy mẫu? | Nguồn activity, sampling và quyền bổ sung |
| Logs và APM | Ứng dụng nào gọi SQL, lỗi ở đâu trên đường đi? | Thu thập log và instrumentation ứng dụng |

Các lớp bổ sung cho nhau. APM có thể thấy thời gian gọi database từ ứng dụng nhưng chưa thấy toàn bộ workload của mọi client. DBM có thể thấy tải truy vấn ở engine nhưng chưa tự biết toàn bộ hành trình người dùng. Cloud integration có thể đưa về CPU của RDS nhưng không thay việc Agent đọc thống kê SQL cho DBM.

Đặt tiêu chí bàn giao theo từng lớp cần có. Ví dụ giai đoạn đầu thu query metrics và activity cho một instance thử nghiệm; explain plans, schema collection và database logs chỉ mở khi đã hoàn tất phần quyền và phạm vi dữ liệu tương ứng.

## 2. Chọn đúng tổ hợp engine, phiên bản và nơi chạy

Một hướng dẫn PostgreSQL self-hosted không phải script chung cho Aurora, Cloud SQL hoặc mọi engine tương thích PostgreSQL. Một hệ thống có giao thức MySQL cũng chưa chắc hỗ trợ toàn bộ tính năng DBM giống MySQL.

Ghi hồ sơ triển khai trước khi cài:

```text
Engine và phiên bản thực:
Nhà cung cấp / self-hosted:
Primary, replica và endpoint từng instance:
Database/schema cần quan sát:
Agent và phiên bản integration dự kiến:
Nơi Agent chạy, identity và đường mạng:
Tính năng cần bật ngay / để giai đoạn sau:
```

Kiểm tra ma trận hỗ trợ hiện hành của đúng engine và nhà cung cấp. Không suy phiên bản mới nhất của engine đã được Datadog hỗ trợ chỉ vì thư viện client đăng nhập được. MariaDB có hướng dẫn riêng; SQL Server và Oracle cũng có nhánh cấu hình, quyền và topology riêng. [Datadog: DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/), [MySQL](https://docs.datadoghq.com/database_monitoring/setup_mysql/), [SQL Server](https://docs.datadoghq.com/database_monitoring/setup_sql_server/), [Oracle](https://docs.datadoghq.com/database_monitoring/setup_oracle/).

Chọn một nhánh để làm tới mức nghiệm thu, sau đó nhân rộng. Không cần cài đồng thời cả PostgreSQL và MySQL để học được quy trình.

## 3. Đặt Agent ở nơi đọc được database thực

```mermaid
flowchart LR
    A[Agent và database check] -->|Kết nối SQL có quyền giám sát| B[Database instance]
    A -->|Telemetry tới đúng Datadog site| C[Datadog DBM]
    D[Cloud integration nếu dùng managed DB] -->|Metrics và metadata nền tảng| C
    E[Ứng dụng được instrument] -->|APM và liên kết nếu cấu hình| C
```

Với self-hosted, Agent trên database host còn quan sát được hệ điều hành. Với managed database, Agent thường chạy trên VM hoặc nền tảng container riêng có đường mạng tới instance. CPU của host Agent khi đó là CPU của máy thu thập, không phải CPU của managed database.

Check phải bám một instance ổn định. Pooler hoặc endpoint cân bằng sang nhiều backend có thể làm sai phép tính chênh lệch thống kê giữa các lần thu. Với Aurora và các topology tương tự, chọn instance endpoint theo hướng dẫn thay vì tự dùng endpoint ứng dụng đang chia tải. [Datadog: kiến trúc Agent cho DBM](https://docs.datadoghq.com/database_monitoring/architecture/).

Proxy phục vụ xác thực hoặc đường hầm có thể cần thiết ở một số nhà cung cấp. Khi đó áp dụng nhánh được hỗ trợ, bảo đảm một cấu hình check tương ứng một instance, đồng thời xác nhận định danh database mà Datadog nhận. Đổi tên hiển thị không sửa được một tuyến kết nối thực sự nhảy qua nhiều backend.

## 4. Kiểm tra ba đường truy cập độc lập

Có ba đường cần hoạt động:

1. Agent phân giải DNS và kết nối cổng SQL của database.
2. Tài khoản giám sát đăng nhập, đọc đúng view/bảng thống kê và gọi helper được cho phép.
3. Agent gửi telemetry tới đúng Datadog site qua đường egress hoặc proxy đã cấu hình.

Một laptop quản trị truy cập được database không chứng minh container Agent truy cập được. Kiểm tra từ cùng network namespace hoặc môi trường chạy Agent. Trong container, `localhost` thường là container đó; chỉ dùng nếu database thực sự ở cùng phạm vi mạng tương ứng.

Giới hạn rule ingress theo nguồn Agent thực tế, dùng private connectivity khi kiến trúc cho phép. Nếu kết nối đi qua TLS, kiểm tra CA và hostname thay vì bỏ xác minh chứng chỉ để vượt lỗi. Kiểm tra clock và DNS vì lỗi chứng chỉ hoặc hết hạn cũng có thể bắt nguồn từ các yếu tố này.

API key của Datadog dùng cho đường gửi telemetry. Mật khẩu database dùng cho đường SQL. Hai credential có vòng đời và quyền khác nhau; một cái hợp lệ không sửa được lỗi của cái còn lại.

## 5. Dùng tài khoản giám sát riêng và quản lý secret

Tài khoản dùng để **thiết lập** extension, role hoặc parameter có thể cần quyền DBA. Tài khoản mà **Agent chạy thường xuyên** nên là tài khoản giám sát riêng với các quyền cần cho tính năng đã chọn. Không để Agent dùng tài khoản quản trị chỉ vì bước thử đăng nhập thuận tiện.

Quyền đọc thống kê không đồng nghĩa không có dữ liệu nhạy cảm. Nó có thể cho thấy SQL, tên schema, hoạt động của người dùng hoặc phiên kết nối khác. Ghi rõ ai được xem DBM trong Datadog và dữ liệu nào được phép gửi.

Dùng cơ chế secrets management được Agent hỗ trợ. Ký hiệu `ENC[...]` là tham chiếu tới một secret mà backend đã được cấu hình; tự viết ký hiệu ấy vào YAML không tạo secret và không tự bật việc giải mã. [Datadog: Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Khi chuẩn bị secret, kiểm tra identity của Agent đọc được đúng mục cần thiết, cập nhật credential theo quy trình và xác nhận check kết nối lại sau rotation. Không đưa mật khẩu vào Git, tham số dòng lệnh dễ bị lưu lịch sử hoặc ảnh chụp output chẩn đoán. Dữ liệu diagnostic nên được rà và che thông tin trước khi chia sẻ.

## 6. Chuẩn bị Agent và cấu hình integration

Cài Agent theo hướng dẫn cho hệ điều hành hoặc nền tảng container đang dùng, chọn đúng Datadog site và API key. Kiểm tra phiên bản Agent cùng integration đi kèm đáp ứng nhánh DBM đã chọn. Nếu Agent đã chạy, thêm check vào cấu hình đang được quản lý thay vì dựng thêm một collector không rõ trách nhiệm.

Với một cài đặt Linux theo gói thông thường, các file có thể nằm ở:

```text
/etc/datadog-agent/conf.d/postgres.d/conf.yaml
/etc/datadog-agent/conf.d/mysql.d/conf.yaml
```

Đây là đường dẫn trong ví dụ triển khai, không phải file của module học. Windows, container, Kubernetes hoặc Fleet Automation có cách cung cấp cấu hình khác. Xác định nơi cấu hình có hiệu lực và cách áp dụng thay đổi của môi trường ấy.

Một instance check bắt đầu bằng `dbm: true` để bật phần DBM được hỗ trợ. Cờ này không cấp quyền, cài extension hay bật Performance Schema. Nó yêu cầu Agent sử dụng các nguồn mà database và tài khoản đã chuẩn bị.

Duy trì một nơi quản lý cấu hình chính. Nếu hai Agent cùng đọc một database instance ngoài thiết kế thu thập được hỗ trợ, có thể gây tải lặp hoặc dữ liệu khó giải thích. Kiểm tra cả cấu hình tĩnh lẫn Autodiscovery trước khi nhân rộng.

## 7. Nhánh PostgreSQL: hiểu hai bước của pg_stat_statements

Ví dụ tiếp theo dành cho PostgreSQL 16 self-hosted và một database thử tên `labdb`. Trước khi áp dụng vào phiên bản khác hoặc managed service, chọn nhánh hướng dẫn tương ứng.

`pg_stat_statements` có phần module được nạp ở cấp server và phần extension tạo các đối tượng SQL trong database. Nạp module cần cấu hình `shared_preload_libraries` và khởi động lại server; chỉ chạy `CREATE EXTENSION` không thay thế bước đó. [PostgreSQL: pg_stat_statements](https://www.postgresql.org/docs/16/pgstatstatements.html).

Một phần cấu hình minh họa cho lab:

```conf
# Ví dụ nếu chưa có thư viện nào khác trong danh sách.
shared_preload_libraries = 'pg_stat_statements'
track_activity_query_size = 4096
```

Nếu server đang nạp thư viện khác, bổ sung vào danh sách hiện có, không ghi đè khiến thư viện ấy biến mất. Lập kế hoạch restart cho các thay đổi yêu cầu restart, lưu giá trị trước/sau và kiểm tra cấu hình có hiệu lực sau khi server lên lại.

Kiểm tra cơ chế query identifier của phiên bản đang dùng cùng hướng dẫn extension. Các lựa chọn bổ sung như theo dõi I/O hay statement bên trong function có mục đích và overhead riêng; không bật tất cả để thay cho một mục tiêu đo rõ ràng.

## 8. PostgreSQL: tạo quyền nền cho query metrics

Trong lab, DBA tạo tài khoản riêng bằng cơ chế cấp secret phù hợp. Ví dụ SQL chứa placeholder, không phải mật khẩu dùng được:

```sql
CREATE ROLE dd_monitor LOGIN INHERIT
  PASSWORD '<LAB_PASSWORD_FROM_SECRET_PROCESS>';
GRANT CONNECT ON DATABASE labdb TO dd_monitor;
GRANT pg_monitor TO dd_monitor;
```

Kết nối vào `labdb` bằng tài khoản quản trị phù hợp rồi chuẩn bị đối tượng extension:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
GRANT USAGE ON SCHEMA public TO dd_monitor;
```

Ví dụ giả định extension được cài vào schema `public`. Nếu môi trường đặt extension ở schema khác, điều chỉnh quyền và cách phân giải tên theo nhánh hỗ trợ; đừng tạo bản khác chỉ để làm hết lỗi.

`pg_monitor` là role giám sát có phạm vi rộng trong thống kê, cần được đánh giá cùng chính sách dữ liệu. Nó không phải quyền đọc toàn bộ bảng nghiệp vụ. Không thêm `SUPERUSER` hoặc `SELECT` toàn bộ dữ liệu ứng dụng để sửa một lỗi thống kê chưa được phân tích.

Cấu hình đầy đủ của Datadog còn có các đối tượng theo database cho explain plans và tính năng bổ sung. Phần nền ở đây phục vụ query metrics; chưa được xem là đã bật toàn bộ tính năng. Khi mở rộng, chuẩn bị đúng từng database được thu thập theo nhánh PostgreSQL hiện hành. [Datadog: thiết lập PostgreSQL self-hosted](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

## 9. PostgreSQL: kiểm tra bằng tài khoản Agent sẽ dùng

Sau thay đổi, đăng nhập bằng `dd_monitor` từ môi trường Agent và chạy các kiểm tra đọc nhỏ:

```sql
SELECT current_database(), current_user;
SHOW shared_preload_libraries;
SHOW track_activity_query_size;

SELECT extname, extversion
FROM pg_extension
WHERE extname = 'pg_stat_statements';

SELECT count(*) AS statement_groups
FROM pg_stat_statements;
```

Xác nhận mình ở đúng server/database và có thể đọc thống kê. `count(*)` không chứng minh Agent thấy đủ nội dung query của các workload khác; kiểm tra thêm một truy vấn ứng dụng giả định đã chạy bằng user thử nghiệm khác, rồi xác nhận query text và thống kê không bị ẩn vì quyền.

Nếu `pg_stat_statements` không có hàng mong đợi, kiểm tra workload đã thực sự chạy, module đã nạp, extension đúng database và query identifier đang hoạt động theo phiên bản. Không gọi hàm reset thống kê để “làm sạch” production; reset có thể ảnh hưởng các công cụ đang dùng chênh lệch counter.

Trong PostgreSQL, cài extension ở một database không làm view của extension tự tồn tại trong mọi database khác. Khi thay `dbname`, phải xác nhận lại các đối tượng cần dùng tại đích mới. Phân biệt thống kê truy vấn ở cấp server với phạm vi kết nối cần để thu relation metrics hoặc thông tin schema.

## 10. PostgreSQL: cấu hình Agent cho giai đoạn đầu

Ví dụ cho database lab truy cập qua hostname có chứng chỉ TLS phù hợp:

```yaml
init_config:

instances:
  - dbm: true
    host: pg-lab.internal.example
    port: 5432
    dbname: labdb
    username: dd_monitor
    password: 'ENC[dbm_lab_pg_password]'
    ssl: verify-full
    ssl_root_cert: /etc/datadog-agent/certs/lab-db-ca.pem
    service: orders-postgres
    tags:
      - env:staging
      - team:platform
    query_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_samples:
      enabled: false
    collect_schemas:
      enabled: false
```

Phần `query_samples` tạm tắt việc lấy explain samples, và schema collection được tách sang bước mở rộng. Với phiên bản integration sử dụng, đối chiếu tên và khả năng hỗ trợ từng option trong file mẫu tương ứng. `ssl: verify-full` yêu cầu CA tin cậy và hostname khớp chứng chỉ; file CA phải có trong môi trường Agent, không chỉ tồn tại trên máy người quản trị. [Datadog: mẫu cấu hình Postgres integration](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

`service` ở đây mô tả dịch vụ database, không mặc nhiên phải trùng mọi ứng dụng gọi database. Nếu nhiều ứng dụng dùng chung instance, giữ định danh database ổn định và thực hiện liên kết ứng dụng theo tính năng correlation phù hợp.

Không coi `dbname: labdb` là tuyên bố rằng mọi loại telemetry đều chỉ bao phủ `labdb`. Thống kê và các tùy chọn thu thập có phạm vi khác nhau; dùng cấu hình lọc chuyên biệt nếu cần giới hạn dữ liệu, rồi nghiệm thu trên dữ liệu thật.

## 11. PostgreSQL: mở rộng plans, relation metrics và nhiều database

Khi query metrics đã hoạt động, quyết định tính năng tiếp theo dựa trên câu hỏi vận hành:

- **Explain plans:** chuẩn bị helper function, schema và quyền theo hướng dẫn phiên bản, rồi bật phần samples phù hợp.
- **Relation metrics:** chọn các bảng/index cần quan sát và phạm vi kết nối database; tránh thu mọi relation ngay từ đầu.
- **Nhiều database:** dùng cơ chế database autodiscovery được hỗ trợ, include/exclude và đối tượng phụ trợ ở từng database cần thiết.
- **Schema/column statistics:** xem lại quyền, loại metadata được gửi và chi phí đọc catalog trước khi bật.

Helper có `SECURITY DEFINER` chạy theo quyền của chủ sở hữu, nên cần kiểm tra owner, quyền EXECUTE, cách phân giải đối tượng và phạm vi input. Không tự thay helper bằng hàm chạy SQL tùy ý. Dùng định nghĩa được nhà cung cấp hỗ trợ cho đúng phiên bản và quản lý thay đổi của nó như đối tượng vận hành.

Không thay `EXPLAIN` bằng `EXPLAIN ANALYZE` để lấy dữ liệu “đầy đủ hơn”: ANALYZE thực thi câu lệnh. Việc thu plan có cơ chế và giới hạn riêng, và không phải mọi loại query đều có plan mẫu. [PostgreSQL: EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html).

Bật từng nhóm tính năng, kiểm tra dữ liệu và overhead sau mỗi lần. Nếu plans chưa có nhưng query metrics đã có, ghi trạng thái nghiệm thu riêng; không xóa dữ liệu đã đúng để bắt đầu lại toàn bộ.

## 12. Nhánh MySQL: chuẩn bị Performance Schema

Ví dụ MySQL dùng phiên bản 8.0 self-hosted. MariaDB cần nhánh hướng dẫn riêng. Performance Schema là nguồn quan sát hoạt động của engine; digest thống kê và lịch sử statement không phải cùng một bảng có cùng thời gian lưu.

Một cấu hình lab minh họa:

```ini
[mysqld]
performance_schema=ON
max_digest_length=4096
performance_schema_max_digest_length=4096
performance_schema_max_sql_text_length=4096
performance-schema-consumer-events-statements-current=ON
performance-schema-consumer-events-waits-current=ON
performance-schema-consumer-events-statements-history-long=ON
```

Đối chiếu tên option, tính khả dụng và yêu cầu restart trên phiên bản triển khai. Các giới hạn độ dài liên quan mức SQL/digest có thể quan sát; tăng chúng cũng cần cân nhắc tài nguyên. Không giả định sửa file nhưng chưa restart đã thay đổi giá trị đang chạy.

Performance Schema có instruments và consumers. Nguồn đã bật ở cấp server nhưng consumer cần dùng bị tắt thì tính năng tương ứng vẫn thiếu dữ liệu. [MySQL: Performance Schema Quick Start](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-quick-start.html).

Với managed MySQL, những giá trị này có thể được quản lý bằng parameter group/flags và một số consumer được cấu hình runtime. Không sửa file trên host không thuộc quyền quản lý; dùng nhánh nhà cung cấp phù hợp.

## 13. MySQL: tài khoản giám sát và phạm vi host

MySQL phân biệt account theo user và host. Trong ví dụ local lab, có thể dùng account ứng với kết nối từ `127.0.0.1`; với Agent ở xa, thay bằng nguồn được giới hạn phù hợp và kiểm tra account thực sự khớp khi đăng nhập.

```sql
CREATE USER 'dd_monitor'@'127.0.0.1'
  IDENTIFIED BY '<LAB_PASSWORD_FROM_SECRET_PROCESS>';
ALTER USER 'dd_monitor'@'127.0.0.1'
  WITH MAX_USER_CONNECTIONS 5;
GRANT PROCESS, REPLICATION CLIENT ON *.*
  TO 'dd_monitor'@'127.0.0.1';
GRANT SELECT ON performance_schema.*
  TO 'dd_monitor'@'127.0.0.1';
```

Đây là quyền nền để đọc thống kê, không phải toàn bộ quyền cho mọi tính năng. Số connection phù hợp còn phụ thuộc các job thu thập bật thêm; theo dõi giới hạn thay vì nâng vô hạn khi gặp lỗi kết nối.

`PROCESS` có thể làm lộ thông tin phiên/truy vấn của user khác. Không gọi account này “không thể thấy dữ liệu nhạy cảm”. Cũng không cấp `SELECT ON *.*` hoặc quyền quản trị để thay cho phân tích tính năng đang thiếu.

Cho schema metadata, index metrics, explain procedures và runtime setup consumers, có các quyền bổ sung khác nhau. Dùng đúng nhánh phiên bản và mục đích tính năng; ví dụ quyền nhìn thấy metadata không nhất thiết cần quyền đọc dữ liệu bảng. [Datadog: thiết lập MySQL self-hosted](https://docs.datadoghq.com/database_monitoring/setup_mysql/selfhosted/).

## 14. MySQL: xác nhận nguồn thống kê bằng SQL đọc

Đăng nhập bằng account Agent và kiểm tra danh tính cùng cấu hình runtime:

```sql
SELECT VERSION(), CURRENT_USER(), USER();
SHOW VARIABLES LIKE 'performance_schema';
SHOW VARIABLES LIKE '%digest_length';

SELECT NAME, ENABLED
FROM performance_schema.setup_consumers
WHERE NAME IN (
  'statements_digest',
  'events_statements_current',
  'events_statements_history_long',
  'events_waits_current'
);

SELECT COUNT(*) AS digest_groups
FROM performance_schema.events_statements_summary_by_digest
WHERE DIGEST IS NOT NULL;
```

`CURRENT_USER()` giúp xác nhận account quyền đang áp dụng; khác biệt với user/host kết nối là đầu mối khi rule account không khớp như dự kiến. Nếu đăng nhập thất bại, kiểm tra nguồn kết nối, plugin xác thực và TLS trước khi tạo thêm account wildcard.

Nếu digest có hàng nhưng không thấy workload thử, kiểm tra instrumentation của statement, user thực thi, schema và thời gian dữ liệu còn tồn tại. Lịch sử có kích thước hữu hạn; query ngắn hoặc ít xảy ra có thể không có sample dù có thống kê tổng hợp.

Bật/tắt consumers là thay đổi cấu hình quan sát, không còn là truy vấn chỉ đọc. Thực hiện bằng DBA trong phạm vi đã thống nhất hoặc bằng procedure giới hạn được hỗ trợ. Không cấp quyền UPDATE rộng trên Performance Schema cho Agent chỉ để khỏi tạo procedure.

## 15. MySQL: cấu hình Agent cho giai đoạn đầu

Ví dụ dành cho Agent kết nối trực tiếp database lab qua TLS. Phần hostname, secret và CA phải được thay bằng giá trị có thật của môi trường thử:

```yaml
init_config:

instances:
  - dbm: true
    host: mysql-lab.internal.example
    port: 3306
    username: dd_monitor
    password: 'ENC[dbm_lab_mysql_password]'
    ssl:
      ca: /etc/datadog-agent/certs/lab-db-ca.pem
      check_hostname: true
    service: orders-mysql
    tags:
      - env:staging
      - team:platform
    query_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_samples:
      enabled: false
    index_metrics:
      enabled: false
    collect_schemas:
      enabled: false
```

Cấu hình này cố ý nghiệm thu metrics/activity trước; chưa yêu cầu explain procedures hay quyền index/schema. Đối chiếu các option với integration được cài, vì giá trị mặc định và tính năng có thể thay đổi. [Datadog: mẫu cấu hình MySQL integration](https://github.com/DataDog/integrations-core/blob/master/mysql/datadog_checks/mysql/data/conf.yaml.example).

Nếu Agent cùng host và chọn TCP loopback, dùng account host phù hợp với kết nối đó. Nếu dùng Unix socket, cấu hình `sock` theo integration và quyền truy cập socket; không suy `localhost` chắc chắn có nghĩa socket. Với kết nối từ xa, kiểm tra chứng chỉ theo hostname thật và giữ xác minh hostname.

Một TCP connect timeout khác một lỗi access denied. CA không đọc được khác mật khẩu sai. Ghi lỗi cụ thể và khoanh từng lớp, tránh thay nhiều tham số đồng thời khiến không biết điều gì đã sửa được vấn đề.

## 16. MySQL: mở rộng sample, plan và metadata

Khi muốn thấy query samples/plans, tạo các procedure và quyền EXECUTE theo hướng dẫn Datadog cho schema cần thu. Kiểm tra ai sở hữu procedure, quyền của definer và schema mà procedure áp dụng. Một account chỉ có quyền nền ở mục trước không tự được phép lấy mọi plan.

Nếu muốn thu schema metadata, xác nhận quyền nhìn thấy bảng trong `INFORMATION_SCHEMA`. Với MySQL, quyền metadata là một vấn đề riêng; có thể thấy query metrics nhưng danh sách bảng thiếu vì account chưa nhìn thấy bảng. Đối chiếu lựa chọn như `REFERENCES` theo hướng dẫn hiện hành và cấp ở phạm vi cần thiết, thay vì mở quyền đọc toàn bộ dữ liệu.

Nếu muốn thu index metrics, cấp đúng quyền phụ trợ mà phiên bản integration yêu cầu. Giữ giới hạn số index/schema và mức thu có thể đo được. Không bật schema collection rộng trên một instance rất nhiều bảng trước khi đo thời gian các truy vấn catalog.

Việc dùng procedure để bật consumer runtime cũng cần kiểm tra trạng thái sau restart hoặc failover. Cấu hình startup, runtime và trạng thái được Agent quan sát phải nhất quán. [Datadog: xử lý sự cố DBM MySQL](https://docs.datadoghq.com/database_monitoring/setup_mysql/troubleshooting/).

## 17. Managed database: dùng đường triển khai của nhà cung cấp

Với RDS, Aurora, Cloud SQL hoặc Azure, chuẩn bị Agent ở nơi kết nối được từng instance. Database user, network identity, cloud API identity và identity đọc secret có thể là bốn thực thể khác nhau.

Các thay đổi engine thường đi qua parameter group, flags hoặc công cụ cấu hình được nhà cung cấp hỗ trợ. Phân biệt giá trị đã lưu với giá trị runtime và trạng thái chờ reboot. Read replica có thể không cho phép chạy DDL cài đối tượng; thực hiện thiết lập ở writer theo cách replication của engine/provider rồi kiểm tra kết quả ở replica.

Với RDS, đọc nhánh riêng để kết hợp cloud integration, tham số database và Agent. Không cấp thêm quyền quản trị đầy đủ chỉ vì managed service không có superuser giống self-hosted. [Datadog: RDS PostgreSQL](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/), [RDS MySQL](https://docs.datadoghq.com/database_monitoring/setup_mysql/rds/).

Định danh telemetry phải khớp tài nguyên thật: endpoint instance, account, region và metadata provider cần thiết. Nếu Agent chạy trên EC2 bên cạnh RDS, tag host của EC2 không thay cho định danh RDS.

Khi failover, xem instance nào đổi vai trò và tuyến check có chuyển backend ngoài dự kiến không. Chỉ kết luận hệ thống giám sát chịu được failover sau khi xác nhận dữ liệu, identity và trạng thái check qua thử nghiệm được phép.

## 18. Áp dụng và kiểm tra Agent theo từng tầng

Sau khi chuẩn bị database, secret, chứng chỉ và cấu hình, áp dụng bằng cơ chế quản lý Agent của môi trường. Ví dụ lệnh tham khảo trên Linux:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
sudo datadog-agent check postgres
# Hoặc khi đang nghiệm thu MySQL:
sudo datadog-agent check mysql
```

Lệnh check thực sự kết nối và đọc database; chỉ chạy trên đích đã được phép, với số lần hợp lý. Restart/reload theo hướng dẫn nền tảng nếu cần để nạp cấu hình mới. Không chạy liên tục nhiều check thủ công bên cạnh service để tự tạo tải thu thập.

Đọc kết quả theo thứ tự:

1. Check có được nạp đúng và chỉ đúng instance mong muốn không?
2. Secret có được giải quyết, DNS/TLS/auth có thành công không?
3. Các job metrics, activity, samples đang bật có báo lỗi riêng không?
4. Agent có gửi được payload tới đúng site không?
5. UI có dữ liệu mới của đúng database instance và đúng khoảng thời gian không?

Không chỉ dựa vào một service check màu xanh. Kết nối thành công có thể đi kèm lỗi quyền ở một job phụ. Output diagnostic cũng có thể chứa endpoint, SQL hoặc cấu hình nhạy cảm; xem riêng và che thông tin trước khi gửi cho người khác.

## 19. Xác minh trong Datadog bằng một workload nhỏ

Chọn môi trường staging, instance và khoảng thời gian tuyệt đối. Kiểm tra identity, engine/version và tag hiển thị. Đừng nhìn một database tên gần giống rồi kết luận cấu hình mới đã tới đúng nơi.

Tạo workload đọc nhỏ trên bảng giả được chuẩn bị sẵn, chẳng hạn truy vấn một đơn hàng bằng khóa chính. Lặp số lần giới hạn, ghi mốc bắt đầu/kết thúc và user thực thi. Không dùng query quét lớn hoặc cố ý làm đầy connection pool chỉ để tạo một đường biểu đồ dễ nhìn.

Nghiệm thu theo tính năng:

| Tính năng đã chọn | Bằng chứng cần có | Giới hạn cần ghi |
| --- | --- | --- |
| Query metrics | Nhóm truy vấn thử và thống kê thay đổi | Có thể gom theo normalized query |
| Activity | Phiên/workload quan sát được nếu tồn tại đủ lâu | Query ngắn có thể không bắt được trong sample |
| Explain plan | Plan/sample cho query được hỗ trợ | Không yêu cầu mọi invocation đều có plan |
| Schema/relation | Đúng đối tượng trong phạm vi đã cho phép | Include/exclude và giới hạn thu |
| Host/cloud metrics | Tài nguyên đúng instance | Nguồn cloud có độ trễ riêng |

Thống kê tổng hợp và query samples không cùng độ bao phủ. Không có sample của một query cụ thể chưa chứng minh query ấy chưa chạy. Ngược lại, thấy một sample không cho biết toàn bộ số lượt thực thi. Chờ đủ chu kỳ thu thập phù hợp rồi so sánh cùng nguồn và thời gian.

## 20. Kiểm soát dữ liệu thu thập và chi phí

DBM chuẩn hóa truy vấn để nhóm những câu cùng cấu trúc. Tuy nhiên, tên bảng, cột, database, SQL comments và database logs có thể mang dữ liệu nhạy cảm; không coi obfuscation của query parameters là bảo đảm cho mọi kênh dữ liệu. [Datadog: Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Thử bằng dữ liệu giả và kiểm tra payload hiển thị: tên đối tượng, comments, query text, sample và plan. Nếu tổ chức cấm một loại metadata, xác định tính năng nào gửi loại đó rồi cấu hình/giới hạn trước khi mở rộng. Không đặt user ID, email hoặc token vào SQL comments hay tên schema để hỗ trợ tracing.

Theo dõi số kết nối của account giám sát, thời gian các truy vấn collector, CPU/bộ nhớ Agent và database. Không bảo đảm một tỷ lệ overhead cố định cho mọi workload. Sampling, relation metrics, catalog collection và custom queries đều có thể làm phạm vi công việc thay đổi.

Chi phí còn liên quan số instance DBM, log volume và các metric phát thêm. Giữ định danh instance ổn định, tránh tạo nhiều identity cho cùng tài nguyên do thay tên collector hoặc cấu hình proxy. Đối chiếu cách tính sử dụng của tài khoản khi mở rộng thay vì suy một cờ `dbm: true` không phát sinh chi phí.

## 21. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra trước | Hướng xử lý đúng phạm vi |
| --- | --- | --- |
| Không kết nối được | DNS, route, cổng, namespace Agent | Sửa đường kết nối và nguồn ingress |
| Access denied/auth failed | Account host, secret, plugin/TLS, role | Sửa credential/quyền đúng user |
| Có base metrics, thiếu query metrics | `dbm`, stats source, quyền đọc | Kiểm tra pg_stat_statements hoặc digests |
| PostgreSQL báo thiếu relation/view | Database/schema extension, preload | Kiểm tra đúng đích và cấu hình runtime |
| Có metrics, thiếu plans | Samples, helper/procedure, query hỗ trợ | Hoàn tất đúng quyền/tính năng plan |
| Thiếu bảng/schema | Phạm vi kết nối và metadata visibility | Cấp quyền/lọc cần thiết, không mở toàn bộ |
| Dữ liệu nhảy giữa host | Endpoint cân bằng hoặc identity sai | Tách check theo instance thực |
| Kết nối tốt nhưng UI vắng dữ liệu | Site, egress, thời gian và bộ lọc | Xác minh đường gửi và tag thực |

Khi một nhánh lỗi, giữ bằng chứng của các lớp đã hoạt động. Đừng tăng quyền liên tiếp hoặc bật mọi option để thử may rủi. Một thay đổi có giả thuyết rõ, sau đó kiểm tra lại, sẽ dễ xác định nguyên nhân hơn.

Nếu cần debug, bật có thời hạn và trong phạm vi nhỏ, ghi thời điểm tắt. Trước khi chia sẻ log, loại secret và nội dung truy vấn nhạy cảm. Không kéo dài debug chỉ để chờ một vấn đề chưa có kế hoạch tái hiện.

## 22. Nhân rộng, bàn giao và khả năng thu hồi

Sau khi một instance đạt tiêu chí, đưa cấu hình vào cơ chế quản lý đã thống nhất. Tham số hóa endpoint, environment, secret reference và phạm vi tính năng. Không sao chép cùng `reported_hostname` hoặc database identifier tới mọi instance.

Tách triển khai thành các thay đổi có thể kiểm tra: cấu hình engine, đối tượng/quyền SQL, secret/network, cấu hình Agent và nghiệm thu UI. Có thể các phần cần nhóm DBA, platform và ứng dụng phối hợp, nhưng vẫn phải có người chịu trách nhiệm kết quả cuối cùng.

Kế hoạch thu hồi cần phân biệt dừng thu với xóa đối tượng dùng chung. Có thể tắt check hoặc chức năng mới trước, xác nhận Agent không còn sử dụng credential, rồi thu hồi quyền/account chuyên dụng theo quy trình. Không tự xóa `pg_stat_statements`, tắt Performance Schema hoặc gỡ preload nếu công cụ khác cũng cần chúng.

Rotation secret, nâng engine/Agent, đổi topology và failover đều là thời điểm cần xác minh lại. Với replica mới, database mới hoặc schema mới, kiểm tra quyền và bộ lọc có mở rộng như dự kiến không; không giả định Autodiscovery tự cấp đối tượng hoặc quyền còn thiếu.

## 23. Mẫu nghiệm thu và bài thực hành

```text
Đích:
  Engine/version, self-hosted hoặc provider:
  Instance endpoint, primary/replica, database/schema:

Collector:
  Agent/integration version, vị trí chạy, site:
  Một cấu hình check thuộc sở hữu của ai:

Truy cập:
  Account giám sát, host rule/role, secret reference:
  TLS/CA/hostname verification:
  Cấu hình nguồn thống kê có hiệu lực:

Tính năng:
  Query metrics / activity / samples / plans:
  Relation/index/schema collection:
  Logs và APM correlation nếu có:

Bằng chứng:
  Check nạp đúng, đăng nhập bằng user giám sát:
  Workload giả, thời gian và dữ liệu trong Datadog:
  Phần chưa có hoặc nằm ngoài phạm vi:

Vận hành:
  Overhead/connection baseline, rotation và người phụ trách:
  Cách dừng thu, thu hồi quyền và xem lại sau thay đổi:
```

Thực hành tối thiểu là chọn PostgreSQL hoặc MySQL thử nghiệm, hoàn tất đường metrics/activity và điền bảng nghiệm thu. Sau đó chọn đúng một tính năng bổ sung như explain plans hoặc schema collection, bổ sung quyền/cấu hình cần thiết và ghi khác biệt dữ liệu cùng overhead.

Kết quả cần đạt là một database instance được định danh đúng, Agent đọc bằng quyền giám sát đã kiểm tra, telemetry xuất hiện theo phạm vi mong muốn và các phần chưa bật được ghi rõ. Khi những điều đó có bằng chứng, dữ liệu DBM mới đủ nền tảng để dùng cho điều tra truy vấn, độ trễ và khả năng vận hành tiếp theo.
