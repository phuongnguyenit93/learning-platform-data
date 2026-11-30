# Quyền database tối thiểu và lựa chọn nguồn kết nối

Một cấu hình Database Monitoring tốt cần trả lời được hai câu hỏi: Agent được phép đọc gì và số liệu đang đến từ database instance nào. Nếu cấp quyền quá rộng, tài khoản quan sát có thể vượt khỏi mục đích vận hành. Nếu chọn sai endpoint, dashboard vẫn có số liệu nhưng bạn có thể đang phân tích một replica khác với nơi ứng dụng gặp lỗi.

Trong Datadog, hãy thiết kế quyền và đường kết nối cùng nhau. Bài này dùng PostgreSQL làm ví dụ thực hành, sau đó đối chiếu với MySQL, SQL Server và database được quản lý trên cloud. Mục tiêu là tạo một hợp đồng thu thập có thể kiểm chứng: đúng principal, đúng nguồn, đủ dữ liệu cho tính năng đã chọn và có bằng chứng về giới hạn truy cập.

## 1. “Tối thiểu” phải gắn với tính năng cụ thể

Không có một câu `GRANT` duy nhất phù hợp mọi engine và mọi nhu cầu. Trước khi xin quyền, liệt kê dữ liệu cần thu và lý do sử dụng.

| Nhu cầu vận hành | Dữ liệu mong muốn | Phạm vi quyền cần xem xét |
|---|---|---|
| Biết instance còn hoạt động | Kết nối, trạng thái và counters | Đăng nhập, đọc thông tin hệ thống phù hợp |
| Tìm nhóm SQL gây tải | Thống kê thực thi query | Statistics views hoặc Performance Schema |
| Phân tích phiên đang chờ | Session, hoạt động và wait | Khả năng nhìn thông tin phiên khác |
| Xem explain plan | Kế hoạch query | Cơ chế explain được engine/integration hỗ trợ |
| Metric nghiệp vụ tùy chỉnh | Kết quả SQL do đội tự viết | Quyền trên đúng view hoặc bảng được query |
| Thu log database | File hoặc dịch vụ log | Quyền đọc log ở nguồn, tách khỏi quyền SQL |

Một metric đếm đơn hàng từ bảng ứng dụng là yêu cầu khác với đọc statistics của database. Bật thêm tính năng có thể thay đổi hợp đồng truy cập; đừng coi tài khoản đã đủ quyền cho một tính năng là mặc nhiên đủ hoặc phù hợp cho tất cả.

Ghi yêu cầu bằng câu cụ thể, ví dụ: “Thu query metrics và trạng thái phiên trên instance orders-primary; chưa thu custom query đọc bảng đơn hàng.” Câu này giúp DBA đánh giá quyền và giúp người vận hành hiểu dữ liệu nào chưa có chủ đích.

## 2. Phân biệt ba nguồn quan sát database

Database thường có nhiều đường đưa tín hiệu về Datadog:

```mermaid
flowchart LR
    APP[Ứng dụng và tracer] -->|SQL của nghiệp vụ| DB[(Database instance)]
    APP -->|APM spans| DD[Datadog]
    AG[Datadog Agent] -->|Kết nối SQL quan sát| DB
    AG -->|DBM telemetry| DD
    CLOUD[API cloud và dịch vụ logs] -->|Metrics hoặc logs| DD
```

Agent DBM dùng một SQL user để truy vấn thông tin hiệu năng. Với database tự quản lý, Agent có thể nằm trên máy database; với dịch vụ được quản lý, Agent kết nối từ máy hoặc workload bên ngoài. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

Các đường này trả lời câu hỏi khác nhau:

- APM cho biết ứng dụng đã thực hiện thao tác database nào trong một yêu cầu được trace.
- DBM cho biết tình trạng và workload nhìn từ database instance được giám sát.
- Cloud metrics cho biết các tín hiệu mà dịch vụ cloud cung cấp.
- Database logs có thể ghi lỗi, sự kiện hoặc SQL theo cấu hình logging.

Vì vậy, thấy CPU RDS trong Datadog chưa chứng minh Agent đã đăng nhập SQL thành công. Có database client span trong APM cũng chưa chứng minh DBM đã thấy mọi workload trên server. Khi kiểm tra thiếu dữ liệu, xác định đường thu thập trước rồi mới sửa quyền của đường đó.

## 3. Chọn nơi chạy Agent và địa chỉ đích

Xem xét cả nguồn kết nối và đích mà nó thực sự tới:

| Mô hình | Nguồn kết nối cần kiểm tra | Đích cần xác định |
|---|---|---|
| Agent cùng máy PostgreSQL | Service account của Agent, loopback hoặc socket | Process PostgreSQL trên máy đó |
| Agent ở VM riêng | Địa chỉ mạng mà database nhìn thấy | Endpoint của instance cụ thể |
| Agent trong container | Network namespace, route và mount | Database bên ngoài container hoặc socket được mount |
| Agent giám sát database managed | Workload và private network của Agent | Endpoint được nhà cung cấp hỗ trợ cho instance |
| Nhiều Agent cùng theo dõi một đích | Quyền sở hữu check và lịch chạy | Có đang thu trùng cùng instance không |

`localhost` bên trong container trỏ về chính container theo mô hình mạng đang dùng, không tự có nghĩa là máy database. Tương tự, kiểm tra kết nối từ laptop quản trị không chứng minh Agent trong subnet khác có cùng đường đi.

Với PostgreSQL DBM tự quản lý, Datadog yêu cầu kết nối trực tiếp tới host được giám sát, ưu tiên loopback hoặc socket khi Agent cùng máy. Pooler, load balancer hoặc đường failover thay đổi backend có thể làm sai phép tính chênh lệch statistics giữa các lần thu. [Self-hosted Postgres DBM](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

Một ví dụ lý do chọn endpoint theo instance:

```text
Lần thu 1: endpoint shared-db -> instance A, counter = 1.000
Lần thu 2: endpoint shared-db -> instance B, counter = 8.000
```

Chênh lệch 7.000 trong ví dụ không phải bằng chứng instance A vừa thực hiện 7.000 thao tác. Hai giá trị thuộc hai nguồn khác nhau. Đổi tag thành tên chung không sửa được vấn đề nguồn đo.

Khi cần giám sát writer và replica, lập entry cho từng instance, xác định vai trò thực tế và kiểm chứng dữ liệu ở từng entry. Replica giúp quan sát workload và trạng thái của nó; không dùng số liệu replica để suy ra toàn bộ hoạt động writer.

Đối với proxy xác thực bắt buộc của một nhà cung cấp, kiểm tra hướng dẫn riêng: đường đó phải gắn ổn định với instance dự kiến và có danh tính báo cáo đúng. `reported_hostname` hỗ trợ đặt tên nguồn trong một số kiến trúc proxy; nó không làm cho đường cân bằng tải nhiều backend trở thành một nguồn statistics duy nhất. [RDS Postgres: working with hosts through a proxy](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/#working-with-hosts-through-a-proxy).

## 4. Tách quyền cài đặt khỏi tài khoản chạy lâu dài

Một người hoặc pipeline quản trị có thể cần tạo user, cài extension, tạo helper function và thay tham số server. Tài khoản Agent dùng hằng ngày không cần thừa hưởng toàn bộ quyền của người đã thực hiện các việc đó.

| Chủ thể | Công việc | Bằng chứng cần giữ |
|---|---|---|
| DBA hoặc pipeline cài đặt | Tạo principal và đối tượng hỗ trợ | SQL migration, owner và phạm vi áp dụng |
| Database user của Agent | Chạy truy vấn thu thập đã chọn | Quyền hiệu lực và kết quả kiểm tra |
| OS/workload identity của Agent | Đọc cấu hình, secret, CA và gửi telemetry | Quyền ở môi trường chạy Agent |
| Người xem Datadog | Xem dữ liệu quan sát đã thu | Quyền trong Datadog theo trách nhiệm |

Tránh dùng lại database owner hoặc tài khoản ứng dụng làm user giám sát. Hai tài khoản riêng giúp phân biệt hoạt động, thay secret và thu hồi quyền mà không kéo theo thay đổi đăng nhập ứng dụng.

Quyền read-only ở bảng ứng dụng cũng không phải cam kết không có tác động tài nguyên. Một truy vấn đọc vẫn cần CPU, I/O và connection. Khi đánh giá tính năng bổ sung, xem cả phạm vi dữ liệu lẫn tần suất và chi phí truy vấn.

## 5. Ví dụ PostgreSQL: principal cho mục đích giám sát

Ví dụ dưới đây dành cho PostgreSQL 15–18 trong lab tự quản lý và minh họa phần principal/quyền nền. Hãy dùng tài liệu đúng phiên bản engine, Agent và hosting khi triển khai. Đây chưa phải toàn bộ quá trình cài DBM với mọi tính năng.

DBA tạo role đăng nhập riêng, không có các thuộc tính quản trị sau:

```sql
CREATE ROLE datadog
    LOGIN INHERIT
    NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;
```

Trong `psql`, DBA đặt mật khẩu theo cơ chế quản lý secret của môi trường; có thể dùng lệnh tương tác sau thay vì đưa mật khẩu thật vào SQL mẫu hoặc lịch sử shell:

```text
\password datadog
```

Các thuộc tính role và quyền sở hữu ở PostgreSQL có phạm vi cần được hiểu riêng; role được định nghĩa ở cấp cluster. Việc đặt `NOSUPERUSER` không xóa mọi quyền có thể nhận từ role membership hoặc object grants khác. [PostgreSQL CREATE ROLE](https://www.postgresql.org/docs/18/sql-createrole.html).

Cho principal quyền kết nối database bootstrap dự kiến và role quan sát:

```sql
GRANT CONNECT ON DATABASE postgres TO datadog;
GRANT pg_monitor TO datadog;
```

`pg_monitor` cho phép đọc thông tin giám sát, settings và statistics vốn bị hạn chế; role này bao gồm các role quan sát liên quan. Nó khác `pg_read_all_data`, vốn hướng tới đọc dữ liệu của các đối tượng. [PostgreSQL predefined roles](https://www.postgresql.org/docs/18/predefined-roles.html).

Đừng bổ sung `pg_read_all_data`, quyền ghi hoặc membership vào role ứng dụng chỉ để làm biến mất một lỗi chưa phân loại. Trước hết xác định collector nào lỗi, SQL nào cần thực hiện và tính năng đó có nằm trong phạm vi đã chọn không.

`GRANT CONNECT` cho một database không tự biến các database còn lại thành nơi bị cấm kết nối. Quyền qua `PUBLIC`, membership và cấu hình authentication vẫn phải được tính vào quyền hiệu lực. Tương tự, `USAGE` trên schema và `SELECT` trên bảng là các quyền khác nhau. [PostgreSQL GRANT](https://www.postgresql.org/docs/18/sql-grant.html).

## 6. Quyền đúng vẫn cần statistics được chuẩn bị đúng

`pg_stat_statements` cần được preload ở server; thêm hoặc bỏ module ở `shared_preload_libraries` cần restart. View và hàm của extension được tạo trong từng database bằng `CREATE EXTENSION`. Statistics của module có phạm vi server, còn đối tượng để truy cập chúng nằm trong database đã cài extension. [PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/18/pgstatstatements.html).

Điều này giải thích một tình huống thường gặp: user đăng nhập được, có `pg_monitor`, nhưng Agent báo không tìm thấy view. Nguyên nhân có thể là extension chưa có trong database kết nối, không phải thiếu quyền đọc toàn bộ bảng ứng dụng.

DBA cần chuẩn bị extension và các helper theo tính năng đã chọn. Đối với PostgreSQL DBM, hướng dẫn Datadog có schema hỗ trợ, hàm explain và các bước bổ sung. Thực hiện các bước đó trong đúng database và dưới owner phù hợp; không cấp quyền tạo extension hoặc superuser lâu dài cho Agent chỉ để nó tự cài đặt. [Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#grant-the-agent-access).

Với cụm replicated, thay đổi cài đặt cần được thực hiện trên writer theo mô hình replication và hướng dẫn của hosting. Đăng nhập read replica để thử tạo đối tượng có thể thất bại vì vai trò của server; tăng quyền đăng nhập không giải quyết được việc bạn đang ở sai nơi thực hiện thay đổi.

Đặt hai loại kiểm tra cạnh nhau:

| Kiểm tra | Câu hỏi |
|---|---|
| Prerequisite | Module/view/helper có tồn tại đúng nơi không? |
| Authorization | Principal Agent có được sử dụng đối tượng đó không? |

Nếu prerequisite chưa đạt, ghi nhận đúng khoảng thiếu. Tránh mở rộng quyền rồi mất dấu nguyên nhân gốc.

## 7. Authentication, mạng và TLS là các lớp riêng

Với PostgreSQL tự quản lý, một rule HBA lab có thể giới hạn database, user, địa chỉ nguồn và phương thức xác thực:

```text
# Ví dụ: thay địa chỉ bằng nguồn thực sự mà server nhìn thấy.
hostssl  postgres  datadog  10.20.1.15/32  scram-sha-256
```

Đây chỉ là ví dụ một record, không phải toàn bộ chính sách HBA. PostgreSQL chọn record khớp đầu tiên; khi authentication của record đó thất bại, nó không thử record sau như phương án dự phòng. Cần kiểm tra thứ tự và đường reload phù hợp hệ điều hành. [PostgreSQL pg_hba.conf](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html).

Firewall/security group và route cũng phải cho phép đúng nguồn tới đúng port. Địa chỉ nguồn sau NAT hoặc proxy có thể khác địa chỉ bạn thấy bên trong container. Dùng bằng chứng từ hạ tầng và phía database để xác nhận; không mở toàn Internet chỉ vì chưa biết nguồn kết nối.

Với kết nối TCP có TLS, `verify-full` vừa xác minh chuỗi CA vừa kiểm tra hostname trong certificate. `require` và `verify-full` không có cùng ý nghĩa xác minh danh tính. Chọn hostname, CA và chế độ TLS nhất quán với dịch vụ database. [PostgreSQL SSL support](https://www.postgresql.org/docs/18/libpq-ssl.html).

Nếu lỗi certificate xuất hiện khi chuyển từ hostname sang IP, hãy kiểm tra tên trong certificate trước khi tắt xác minh. Nếu CA đã mount trong container nhưng service account không đọc được, đó là lỗi truy cập file ở nguồn Agent, không phải quyền SQL của user database.

Với Unix socket, không có bước xác minh hostname TLS như TCP. Cần đánh giá quyền socket và cơ chế authentication áp dụng cho đường local thay vì sao chép nguyên giả định của kết nối qua mạng.

## 8. Kiểm chứng từ đúng nơi Agent chạy

Thực hiện probe trong môi trường chạy Agent hoặc một môi trường kiểm tra có cùng đường mạng, CA và cơ chế credentials. Một shell root thành công chưa chứng minh service account Agent có thể đọc secret và CA tương tự.

Ví dụ dùng `psql` yêu cầu nhập mật khẩu tương tác; thay placeholder trước khi chạy trong lab:

```sh
psql "host=<INSTANCE_HOSTNAME> port=5432 dbname=postgres user=datadog sslmode=verify-full sslrootcert=<CA_FILE> connect_timeout=5" -W
```

Không dán mật khẩu vào lệnh, ảnh chụp hoặc bản ghi kết quả. Khi đã vào phiên, xác nhận danh tính và nơi kết nối:

```sql
SELECT current_user,
       session_user,
       current_database(),
       inet_server_addr(),
       inet_server_port(),
       pg_is_in_recovery();
```

Ghi kết quả cùng endpoint và thời điểm; đối chiếu với inventory hạ tầng. IP hoặc trạng thái recovery riêng lẻ không phải định danh toàn cục bất biến. Với socket, địa chỉ mạng có thể không hiện như kết nối TCP. Những hàm thông tin phiên giúp kiểm tra nơi và principal thực thi. [PostgreSQL system information functions](https://www.postgresql.org/docs/18/functions-info.html).

Sau đó kiểm tra thống kê nền bằng câu query giới hạn dữ liệu:

```sql
SELECT datname, numbackends
FROM pg_stat_database
WHERE datname = current_database();

SELECT extname
FROM pg_extension
WHERE extname = 'pg_stat_statements';

SELECT count(*) AS statement_groups
FROM pg_stat_statements;
```

Nếu extension nằm trong schema khác, điều chỉnh tên schema hoặc `search_path` theo thiết kế. Số nhóm bằng 0 không có cùng ý nghĩa với lỗi “relation does not exist” hay “permission denied”. Các khả năng này dẫn tới các bước xử lý khác nhau. [Troubleshooting Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

### Chứng minh nhìn được phiên khác

Chỉ đọc được dòng của chính mình chưa chứng minh quyền quan sát đã đủ. Trong lab, dùng một user workload khác mở phiên có `application_name=orders-lab-workload` và chạy thao tác vô hại đủ lâu để quan sát:

```sql
SELECT pg_sleep(12);
```

Trong thời gian đó, phiên `datadog` kiểm tra:

```sql
SELECT usename, datname, application_name, state, query
FROM pg_stat_activity
WHERE application_name = 'orders-lab-workload';
```

Kỳ vọng nhìn được phiên lab và query tổng hợp đã biết, thay vì chỉ thấy thông tin bị che. Nếu không có dòng, trước hết kiểm tra hai phiên có ở cùng instance và có chạy đồng thời không. Đừng kết luận thiếu quyền chỉ từ một mẫu kiểm tra bỏ lỡ thời điểm.

`pg_stat_activity` mô tả hoạt động hiện tại, còn cumulative statistics có quy tắc cập nhật và snapshot riêng. Kết quả đọc trong một transaction kéo dài có thể không đổi như bạn mong đợi. Dùng các phiên kiểm tra ngắn và hiểu loại view đang đọc. [PostgreSQL monitoring statistics](https://www.postgresql.org/docs/18/monitoring-stats.html).

Không sao chép raw query của workload thật vào báo cáo quyền. Dummy workload giúp kiểm tra khả năng nhìn SQL mà không cần dùng dữ liệu khách hàng.

## 9. Kiểm tra cả giới hạn quyền

Một hợp đồng quyền cần chứng minh thao tác được phép và giới hạn dự kiến. Không dùng lệnh ghi thử vào bảng production để kiểm tra giới hạn.

Trong database lab, DBA có thể tạo đối tượng tổng hợp dưới một owner quản trị, không phải owner `datadog`:

```sql
CREATE SCHEMA permission_lab;
CREATE TABLE permission_lab.private_marker (id integer PRIMARY KEY);
INSERT INTO permission_lab.private_marker VALUES (1);
REVOKE ALL ON SCHEMA permission_lab FROM PUBLIC;
REVOKE ALL ON TABLE permission_lab.private_marker FROM PUBLIC;
GRANT USAGE ON SCHEMA permission_lab TO datadog;
```

Ví dụ cố ý cho phép phân giải schema nhưng chưa cấp quyền đọc bảng. Dưới user `datadog`, thử riêng từng câu:

```sql
SELECT * FROM permission_lab.private_marker;
```

```sql
UPDATE permission_lab.private_marker SET id = id;
```

Kỳ vọng cả hai bị từ chối nếu không có quyền hiệu lực bổ sung. Việc bị từ chối ở đây là kết quả đúng của lab. Nếu thành công, điều tra membership, grants, owner và quyền qua vai trò khác trước khi coi tài khoản là tối thiểu.

DBA có thể kiểm tra quyền hiệu lực mà không phát lệnh ghi:

```sql
SELECT has_table_privilege(
    'datadog', 'permission_lab.private_marker', 'SELECT'
) AS can_read_marker;

SELECT has_table_privilege(
    'datadog', 'permission_lab.private_marker', 'UPDATE'
) AS can_update_marker;
```

Những hàm kiểm tra privilege giúp xác định quyền trên đối tượng cụ thể; chúng không thay thế việc kiểm tra toàn bộ membership, helper và đường truy cập khác. [Access privilege inquiry functions](https://www.postgresql.org/docs/18/functions-info.html#FUNCTIONS-INFO-ACCESS-TABLE).

Kết quả lab “không đọc/ghi được private_marker” chỉ chứng minh giới hạn với đối tượng đó. Nó không chứng minh principal không nhìn được bất kỳ dữ liệu nhạy cảm nào: statistics, SQL text hoặc đối tượng khác vẫn cần được đánh giá theo hợp đồng thu thập.

## 10. Cấu hình Agent phải thể hiện đúng phạm vi

Sau khi chuẩn bị quyền và prerequisite, cấu hình Postgres check trên Agent. Ví dụ sau dành cho nguồn TCP riêng trong lab, có query metrics nhưng chủ động chưa thu explain plans:

```yaml
init_config:
instances:
  - host: "<INSTANCE_HOSTNAME>"
    port: 5432
    dbname: postgres
    username: datadog
    password: "ENC[orders_lab_dbm_password]"
    ssl: verify-full
    ssl_root_cert: "<CA_FILE_VISIBLE_TO_AGENT>"
    dbm: true
    query_samples:
      enabled: false
    tags:
      - env:lab
      - service:orders-db
      - team:platform
```

Các key như `dbname`, `ssl`, `ssl_root_cert`, `dbm` và `query_samples` phải được đối chiếu với phiên bản check đã cài. `query_samples.enabled: false` ở ví dụ tắt explain-plan samples; không nên diễn giải là tắt mọi loại dữ liệu SQL. [Postgres check configuration reference](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

`ENC[...]` là tham chiếu secret. Nó chỉ hoạt động khi backend secret tương ứng đã được cấu hình và identity chạy Agent có quyền lấy secret đó. Cú pháp này không tự tạo hoặc mã hóa một mật khẩu vừa dán vào YAML. [Agent Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Chọn tên secret ổn định theo môi trường và tài khoản, giữ giá trị trong backend quản lý secret. Tài khoản workload của Agent cần quyền đọc đúng secret sử dụng; tránh kéo toàn bộ secrets của ứng dụng vào cùng phạm vi chỉ để đơn giản hóa cấu hình.

Sau khi áp dụng thay đổi theo cách triển khai Agent, xem `status`, kết quả check và log liên quan. Dùng lệnh phù hợp hệ điều hành hoặc container của bạn; với Agent CLI trên Linux, các lệnh chẩn đoán thường dùng là:

```sh
sudo datadog-agent status
sudo datadog-agent check postgres
```

Lệnh check tạo một lần thu chẩn đoán, vì vậy dùng trong lab hoặc theo quy trình vận hành của môi trường. Giữ lại lỗi có ích, loại bỏ credentials và SQL nhạy cảm trước khi chia sẻ output. [Agent commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Trong Datadog, xác minh instance, thời gian dữ liệu mới nhất và một workload lab đã biết. Agent check xanh là một bằng chứng cục bộ; cần thêm bằng chứng dữ liệu tới đúng instance ở backend mới hoàn thành kiểm chứng toàn tuyến.

## 11. Quyền mở rộng phải có lý do riêng

### Explain plans và helper functions

Khi cần explain plans, chuẩn bị helper đúng hướng dẫn engine và hosting, bật tính năng rồi kiểm tra lại bằng một query lab. Không dùng việc thiếu plan làm lý do cấp superuser chung cho Agent.

Với helper kiểu `SECURITY DEFINER`, câu SQL chạy theo quyền owner của function. DBA phải xem owner, `search_path` và quyền `EXECUTE`; mặc định quyền thực thi function mới có thể được cấp cho `PUBLIC`. Hướng dẫn PostgreSQL mô tả cách hạn chế quyền và tránh schema không tin cậy trong `search_path`. [PostgreSQL CREATE FUNCTION](https://www.postgresql.org/docs/18/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY).

Một helper có quyền cao là một phần của bề mặt truy cập, kể cả user gọi nó không có quyền ghi trực tiếp lên bảng. Giữ định nghĩa helper trong migration được quản lý, có owner rõ ràng và kiểm tra lại khi nâng cấp. Không tự sửa helper thu thập thành hàm thực thi SQL tùy ý.

### Custom metrics đọc dữ liệu ứng dụng

Giả sử đội cần metric “số job đang pending”. Trước khi cấp quyền, xác định liệu một view tổng hợp cố định có đủ trả lời câu hỏi không. Bảng ứng dụng có thể chứa payload không cần đưa vào hệ thống quan sát.

Datadog hỗ trợ `custom_queries`; query bổ sung đọc bảng có thể cần quyền `SELECT` tương ứng. [Postgres custom metric collection](https://docs.datadoghq.com/integrations/faq/postgres-custom-metric-collection-explained/).

Một hợp đồng đề xuất có thể là:

```text
Đầu vào: view reporting.pending_job_count
Đầu ra: một giá trị số, không có customer_id hoặc payload
Lịch thu: do đội vận hành xác định và đo tác động
Quyền: USAGE schema reporting, SELECT đúng view
Owner: DBA quản lý; Agent không sửa định nghĩa view
```

Đây là thiết kế minh họa cần đánh giá trong môi trường thực tế. Việc view chỉ trả một con số không tự bảo đảm query rẻ; vẫn cần xem plan, cách tính và tác động khi bảng tăng lớn.

Không cấp `SELECT ON ALL TABLES` hoặc default privileges rộng chỉ vì một custom metric. Nếu phạm vi thực sự cần rộng hơn, ghi nhận đó là thay đổi có chủ đích và kiểm chứng lại các giới hạn truy cập trước đây.

### Nhiều logical databases

Database bootstrap `postgres` không đồng nghĩa mọi tính năng ở mọi database đã được chuẩn bị. Relation metrics, schema metadata, helper và custom queries có phạm vi riêng. Datadog có cấu hình kết nối từng database hoặc autodiscovery cho những nhu cầu tương ứng. [Monitoring multiple databases](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/#monitoring-multiple-databases-on-a-database-host).

Nếu mở autodiscovery, kiểm tra danh sách đích thực tế và quyền trên từng database. Filter trong cấu hình thu thập điều khiển dữ liệu Agent chọn đọc; nó không thay thế quyền SQL cấm một principal truy cập dữ liệu ngoài phạm vi.

## 12. Không chuyển nguyên quyền PostgreSQL sang engine khác

Mỗi engine có mô hình tài khoản, metadata và tính năng giám sát khác nhau.

| Engine | Điểm cần đối chiếu | Sai lầm cần tránh |
|---|---|---|
| PostgreSQL | Role quan sát, extension, database/schema và helper | Đồng nhất `pg_monitor` với quyền đọc mọi bảng |
| MySQL | Account theo user/host, Performance Schema và procedure hỗ trợ | Dùng account ứng dụng hoặc wildcard host khi không cần |
| SQL Server | Login, database user, server/database permissions và feature | Cấp `sysadmin` để bỏ qua lỗi quyền chưa phân loại |
| Dịch vụ managed | Engine version, giới hạn nhà cung cấp và cơ chế authentication | Giả định admin managed tương đương superuser tự quản lý |

Với MySQL DBM, hướng dẫn Datadog phân biệt quyền như `REPLICATION CLIENT`, `PROCESS`, `SELECT` trên `performance_schema` và quyền/procedure cho tính năng bổ sung. Account `datadog@'localhost'` khác phạm vi đăng nhập của `datadog@'%'`; cần chọn host khớp đường kết nối thực tế. [Self-hosted MySQL DBM](https://docs.datadoghq.com/database_monitoring/setup_mysql/selfhosted/).

Với SQL Server, sử dụng hướng dẫn đúng phiên bản và feature; ví dụ quyền liên quan trạng thái server, định nghĩa đối tượng và các nhu cầu bổ sung trong `msdb` không nên được gộp thành một quyền quản trị chung. [Self-hosted SQL Server DBM](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/).

Bài học dùng PostgreSQL để minh họa cách suy luận và kiểm chứng. Không chạy những câu SQL PostgreSQL ở MySQL hoặc SQL Server, cũng không dịch tên privilege theo nghĩa tiếng Anh rồi cho rằng tương đương.

## 13. Cloud identity và database identity cần kiểm tra riêng

Trong môi trường managed, có ít nhất ba việc cần phân biệt:

1. Cloud integration được phép đọc tài nguyên/metrics nào qua API cloud.
2. Workload Agent được phép lấy secret hoặc sử dụng cơ chế authentication nào.
3. Database principal sau khi authentication được phép đọc đối tượng SQL nào.

Có quyền lấy secret không chứng minh mật khẩu trong secret còn hợp lệ. Có IAM permission cho authentication không tự chứng minh database user đã có quyền xem statistics. Ngược lại, GRANT đúng trong database không mở route hoặc security group từ Agent tới server.

Đối với RDS PostgreSQL, Datadog có các đường cài đặt và authentication riêng, gồm cấu hình do bạn quản lý hoặc luồng tự động được hỗ trợ. Chọn một đường phù hợp và kiểm tra principal sử dụng trong giai đoạn setup cũng như khi thu thập lâu dài. [RDS Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/rds/).

Với hệ thống nhiều account/project/subscription, ghi cả scope cloud cùng danh tính database. Hai instance có cùng tên database `orders` không phải cùng nguồn. Cần liên kết bằng inventory, endpoint, Region và các thuộc tính tài nguyên phù hợp.

## 14. Chẩn đoán theo lớp, không tăng quyền theo cảm tính

| Triệu chứng | Lớp ưu tiên kiểm tra | Hành động kiểm chứng |
|---|---|---|
| Timeout mở kết nối | DNS, route, firewall và port | Probe từ nơi Agent chạy tới đúng endpoint |
| Certificate không hợp lệ | CA, hostname, thời hạn và file access | So khớp certificate với đích và cấu hình TLS |
| Authentication failed | User, secret, phương thức xác thực | Kiểm tra principal và phiên bản secret đang dùng |
| No HBA entry | Chính sách authentication PostgreSQL | Đối chiếu database/user/nguồn/TLS và thứ tự rule |
| Permission denied khi query | Authorization SQL | Xác định object và collector cụ thể |
| Không có view extension | Prerequisite hoặc database/schema đích | Kiểm tra extension và nơi Agent kết nối |
| Chỉ thấy phiên của mình | Quyền quan sát hoặc sai mẫu thử | Dùng workload lab khác user, cùng instance |
| Check ổn nhưng chưa có DBM data | Cấu hình và đường gửi telemetry | Kiểm tra DBM, intake, API key/site và thời gian dữ liệu |
| Metadata đổi nguồn bất thường | Endpoint/danh tính instance | Kiểm tra failover, pooler và routing |
| Thu nhiều dữ liệu ngoài kế hoạch | Scope thu thập | Kiểm tra autodiscovery và tính năng mới bật |

Datadog có hướng dẫn riêng cho lỗi DBM không gửi được dữ liệu ra intake. Vì thế, một lần đăng nhập SQL thành công chưa chứng minh đường Agent tới Datadog đã thông. [Troubleshooting Database Monitoring](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

Khi ghi nhận lỗi, giữ tên collector, object bị từ chối, SQLSTATE nếu có, instance, thời điểm và thay đổi gần nhất. Những dữ kiện này giúp đề xuất đúng một thay đổi cần thiết thay vì thử nhiều quyền rộng rồi không biết quyền nào giải quyết vấn đề.

## 15. Quản lý vòng đời credentials và nguồn kết nối

Quyền tối thiểu cần được duy trì qua thay đổi, không chỉ đúng lúc cài đặt. Khi đổi mật khẩu, đổi CA, di chuyển Agent hoặc failover database, chạy lại những probe đã dùng khi thiết lập.

Một quy trình rotation có thể tổ chức theo các mốc:

1. Xác định tất cả check đang dùng principal/secret, gồm writer và replica.
2. Chuẩn bị credential mới theo cơ chế rotation mà engine và secret backend hỗ trợ.
3. Cập nhật nơi Agent lấy credential và áp dụng cơ chế refresh/reload phù hợp phiên bản.
4. Xác minh kết nối mới, check và dữ liệu mới trong Datadog.
5. Thu hồi credential cũ khi các nguồn đã chuyển thành công; theo dõi lỗi tái kết nối.

Thứ tự cụ thể phụ thuộc việc có cho phép hai credentials cùng hợp lệ hoặc cần đổi user hay không. Đừng cho rằng cập nhật giá trị trong secret backend làm mọi connection đang mở lập tức được xác thực lại. Trong lab, kiểm chứng một connection mới thay vì chỉ nhìn phiên đã tồn tại từ trước rotation.

Khi dừng giám sát, gỡ check theo phạm vi sở hữu rồi thu hồi principal, secret access và network rule không còn dùng. Với helper, schema hoặc extension dùng chung, xác định dependency trước khi gỡ. Dừng một Agent không đồng nghĩa có thể xóa mọi đối tượng hỗ trợ của cả cụm.

Thay đổi tên instance/tag cần được quản lý cùng inventory. Tên đẹp và ổn định giúp điều tra, nhưng phải tiếp tục ánh xạ đúng tới nguồn vật lý hoặc managed instance thực tế.

## 16. Dữ liệu quan sát cũng cần giới hạn

User không có `SELECT` trên bảng nghiệp vụ vẫn có thể thấy thông tin phục vụ giám sát. SQL text, tên bảng, tên database hoặc session metadata có thể mang ngữ cảnh nhạy cảm.

DBM có cơ chế chuẩn hóa và che các tham số query; tên đối tượng/schema không được che theo cùng cách. Database logs là đường thu thập riêng và có thể chứa SQL đầy đủ tùy cấu hình. [Database Monitoring data collected](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

Vì vậy, kiểm tra bằng dữ liệu tổng hợp trước khi mở thêm collector. Khi liên kết DBM với logs và APM, ghi rõ tín hiệu nào cần cho chẩn đoán, ai được xem và có cần thu toàn bộ nội dung hay không. Tránh đưa secret, tên khách hàng hoặc dữ liệu cá nhân vào tên tag, tên bảng lab và comment SQL dùng thử.

Giới hạn lượng quan sát cũng giúp kiểm soát tài nguyên và chi phí. Với nhiều logical database hoặc nhiều relation, mở rộng từng phạm vi rồi đo số connection, thời gian query thu thập và lượng metric thực tế. Một cấu hình hoạt động trên database nhỏ chưa chứng minh phù hợp với hàng nghìn bảng.

## 17. Bài thực hành: bàn giao một hợp đồng kết nối có bằng chứng

Chọn một PostgreSQL lab, một Agent và một workload tổng hợp. Không cần bật mọi tính năng DBM để hoàn thành mục tiêu về quyền và nguồn kết nối.

Thực hiện lần lượt:

1. Ghi engine/version, hosting, instance đích, nơi Agent chạy và tính năng dự định thu.
2. Chọn endpoint theo instance; xác định đường TCP/TLS hoặc socket và địa chỉ nguồn thực tế.
3. DBA chuẩn bị principal, role quan sát và prerequisites tương ứng. Giữ quyền cài đặt ngoài tài khoản Agent chạy lâu dài.
4. Từ môi trường Agent, kết nối bằng chính user thu thập và xác nhận user, database, server, vai trò recovery.
5. Kiểm tra statistics và quan sát workload lab của một user khác.
6. Thực hiện kiểm tra giới hạn bằng bảng `permission_lab.private_marker`; lưu cả kết quả được phép lẫn bị từ chối đúng dự kiến.
7. Cấu hình check với secret reference, chạy chẩn đoán và xác nhận dữ liệu tới đúng instance trong Datadog.
8. Thử một thay đổi lab như secret sai hoặc hostname TLS sai, phân loại lỗi rồi khôi phục cấu hình đúng. Không mở rộng quyền SQL để chữa lỗi mạng hoặc certificate.

Dùng mẫu bàn giao ngắn sau:

```text
Mục đích thu thập:
Engine / version / hosting:
Instance hoặc tài nguyên cloud:
Endpoint và database bootstrap:
Nơi Agent chạy / nguồn mạng quan sát được:
Database principal / role membership:
Quyền cài đặt do ai giữ:
Extension / helper / owner:
Tính năng bật và chủ động chưa bật:
TLS hoặc socket authentication:
Secret reference và cách rotation:
Probe dương tính đã đạt:
Probe giới hạn đã đạt:
Danh tính instance xuất hiện trong Datadog:
Khoảng dữ liệu chưa có và nguyên nhân:
Người sở hữu check / quy trình thu hồi:
```

Một bản bàn giao tốt có thể nói rõ “đã thu query metrics từ instance A, chưa bật explain plans, không cấp quyền đọc bảng nghiệp vụ”. Nó cũng chỉ ra thay đổi nào cần thiết nếu sau này muốn thêm custom metric, thay vì để người nhận tự suy đoán từ một file YAML.

Bạn hoàn thành mục tiêu khi giải thích được mỗi quyền đang phục vụ collector nào, chứng minh Agent kết nối đúng nguồn và biết phân loại lỗi trước khi thay đổi quyền. Khi phạm vi tính năng hoặc topology thay đổi, dùng lại hợp đồng và các probe để giữ dữ liệu quan sát đáng tin cậy.