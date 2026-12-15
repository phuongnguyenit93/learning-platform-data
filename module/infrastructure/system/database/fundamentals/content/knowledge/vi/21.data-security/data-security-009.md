# Ghi nhận truy cập, nhật ký kiểm toán và trách nhiệm sử dụng dữ liệu

Một nhân viên hỗ trợ khách hàng mở hồ sơ của một khách hàng nổi tiếng dù không có yêu cầu công việc. Một quản trị viên thay đổi quyền của tài khoản rồi xóa dấu vết thao tác. Một dịch vụ đọc hàng nghìn bản ghi nhưng ứng dụng chỉ lưu lỗi chung, không cho biết yêu cầu đến từ ai. Nếu tổ chức không ghi nhận được **ai đã truy cập dữ liệu nào, thực hiện hành động gì, vào thời điểm nào và kết quả ra sao**, việc điều tra sự cố, phát hiện lạm dụng và xác định trách nhiệm sẽ rất khó.

**Ghi nhận truy cập (access logging)** và **nhật ký kiểm toán (audit logging/audit trail)** tạo ra bằng chứng về hoạt động trên dữ liệu và hệ thống. Chúng hỗ trợ giám sát, điều tra, đối soát và chứng minh rằng các quy trình kiểm soát đang hoạt động. Tuy nhiên, chỉ bật ghi log không tự động tạo ra khả năng truy cứu đầy đủ: cần xác định sự kiện nào quan trọng, định danh chủ thể đúng, bảo vệ log khỏi sửa/xóa, kiểm soát dữ liệu nhạy cảm và duy trì chính sách lưu giữ phù hợp.

Bài thuộc chương **Bảo mật dữ liệu** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL để minh họa các cơ chế log máy chủ, pgAudit và trigger ghi nhận thay đổi hàng; nguyên tắc có thể áp dụng rộng hơn cho hệ quản trị quan hệ và ứng dụng dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục đích của access log, audit trail và trách nhiệm giải trình (accountability).
2. Phân biệt log ứng dụng, log máy chủ cơ sở dữ liệu, audit log, trigger log và transaction log/WAL.
3. Xác định các trường thông tin cần có trong một sự kiện kiểm toán.
4. Phân biệt danh tính đăng nhập database với người dùng cuối của ứng dụng.
5. Thiết kế bảng audit và trigger để ghi nhận thay đổi dữ liệu trong PostgreSQL.
6. Nhận biết giới hạn của trigger: không tự ghi nhận SELECT, đăng nhập thất bại hoặc thay đổi bị rollback.
7. Cấu hình các lớp ghi log PostgreSQL và hiểu vai trò của pgAudit.
8. Bảo vệ tính toàn vẹn, tính bí mật và khả năng sẵn sàng của nhật ký.
9. Xây dựng quy trình giám sát, cảnh báo, lưu giữ, điều tra và đối soát.
10. Tránh ghi quá nhiều dữ liệu nhạy cảm hoặc tạo ra log không thể quy trách nhiệm.

## 2. Access logging, audit trail và accountability

### 2.1. Ghi nhận truy cập là gì?

**Access logging** ghi lại hoạt động liên quan đến việc người dùng, dịch vụ hoặc tiến trình truy cập hệ thống hay dữ liệu. Một bản ghi có thể cho biết:

- Một kết nối database được mở hoặc đóng.
- Một tài khoản đăng nhập thành công hoặc thất bại.
- Một câu truy vấn được thực thi.
- Một ứng dụng đọc hoặc sửa một nhóm dữ liệu.
- Một yêu cầu xuất dữ liệu được thực hiện.
- Một thao tác bị từ chối do thiếu quyền.

Mục tiêu là tạo dấu vết đủ để quan sát hành vi và phát hiện hoạt động bất thường.

### 2.2. Nhật ký kiểm toán là gì?

**Audit trail** là tập hợp các sự kiện được chọn và tổ chức để có thể trả lời những câu hỏi kiểm toán hoặc điều tra:

- Ai đã thực hiện hành động?
- Hành động nào đã diễn ra?
- Đối tượng hoặc dữ liệu nào bị tác động?
- Thời điểm và nguồn truy cập là gì?
- Hành động thành công, thất bại hay bị từ chối?
- Vì sao thao tác được thực hiện, nếu quy trình có yêu cầu lý do?
- Sự kiện có liên quan tới request, transaction hoặc quy trình nghiệp vụ nào?

Một log chỉ ghi “UPDATE thành công” có thể chưa đủ nếu không xác định được bảng, bản ghi, chủ thể và thời điểm.

### 2.3. Trách nhiệm giải trình

**Accountability** là khả năng gắn hành động với chủ thể chịu trách nhiệm và có đủ bằng chứng để xem xét hành động đó. Nó dựa trên nhiều lớp:

1. **Identification:** định danh người dùng hoặc dịch vụ.
2. **Authentication:** xác minh chủ thể thực sự là ai theo cơ chế đăng nhập.
3. **Authorization:** xác định chủ thể được phép làm gì.
4. **Logging:** ghi nhận hành động và kết quả.
5. **Review:** giám sát và xem xét các sự kiện.
6. **Response:** xử lý khi phát hiện vi phạm hoặc hoạt động bất thường.

Logging chỉ là một phần của accountability. Nếu nhiều người dùng chung một tài khoản database, log có thể xác định tài khoản dịch vụ đã chạy câu SQL nhưng không đủ chứng minh người dùng cuối nào đã yêu cầu thao tác đó.

### 2.4. Ví dụ về một sự kiện có thể kiểm toán

| Trường | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| event_id | 90821 | Mã sự kiện duy nhất |
| occurred_at | 2026-12-15T10:20:30Z | Thời điểm |
| db_login | app_orders | Tài khoản database |
| actor_claim | employee-1042 | Danh tính người dùng do ứng dụng khai báo |
| action | UPDATE | Hành động |
| object | public.customer_accounts | Đối tượng |
| record_key | account_id=501 | Khóa bản ghi |
| outcome | SUCCESS | Kết quả |
| request_id | req-7f2a | Liên kết với request |
| source | 10.0.4.12 | Nguồn kết nối |

Trong hệ thống thật, actor_claim phải được hiểu là **danh tính ứng dụng khai báo** nếu chưa có cơ chế xác thực độc lập. Không được tự động xem nó tương đương danh tính đã được database xác thực.

## 3. Những sự kiện nào nên được ghi nhận?

Không phải mọi thao tác đều có mức độ rủi ro như nhau. Chính sách audit cần xác định sự kiện dựa trên độ nhạy dữ liệu, quyền hạn, tác động nghiệp vụ, yêu cầu điều tra và chi phí lưu trữ.

| Nhóm | Sự kiện ví dụ | Mục đích |
|---|---|---|
| Xác thực | Đăng nhập thành công/thất bại, đóng kết nối | Phát hiện truy cập trái phép hoặc dò mật khẩu |
| Truy cập dữ liệu | Đọc bảng nhạy cảm, truy vấn hàng loạt, xuất dữ liệu | Phát hiện xem hoặc lấy dữ liệu không đúng mục đích |
| Thay đổi dữ liệu | INSERT, UPDATE, DELETE trên dữ liệu quan trọng | Truy vết thay đổi nghiệp vụ |
| Cấu trúc dữ liệu | CREATE, ALTER, DROP, TRUNCATE | Phát hiện thay đổi schema ngoài kế hoạch |
| Quyền và vai trò | GRANT, REVOKE, CREATE ROLE, SET ROLE | Theo dõi thay đổi đặc quyền |
| Quản trị | Thay đổi cấu hình, extension, chính sách backup | Kiểm soát hành động đặc quyền |
| Từ chối truy cập | Permission denied, policy violation | Phát hiện thử truy cập ngoài quyền |
| Xuất/chia sẻ dữ liệu | Export file, tải báo cáo, tạo bản sao | Truy cứu luồng dữ liệu ra khỏi hệ thống |
| Hành động nghiệp vụ | Duyệt hoàn tiền, thay đổi hạn mức, xóa tài khoản | Liên kết thao tác kỹ thuật với ý nghĩa nghiệp vụ |

### 3.1. Chọn sự kiện theo rủi ro

Với bảng danh mục sản phẩm công khai, có thể chỉ cần ghi nhận thay đổi và quản trị. Với bảng hồ sơ khách hàng, tài khoản thanh toán hoặc dữ liệu nhân sự, tổ chức có thể cần ghi cả truy cập đọc, xuất dữ liệu, thay đổi quyền và các lần bị từ chối.

Không nên bật ghi toàn bộ mọi câu truy vấn mà chưa đánh giá:

- Khối lượng log có thể rất lớn.
- Nội dung truy vấn có thể chứa dữ liệu nhạy cảm.
- Chi phí I/O và lưu trữ có thể tăng.
- Sự kiện quan trọng bị chìm trong lượng log không cần thiết.
- Người vận hành có thể không đủ khả năng rà soát.

Mục tiêu là **ghi đủ để trả lời câu hỏi rủi ro**, không phải tạo càng nhiều dòng log càng tốt.

## 4. Một audit event nên có những trường nào?

| Nhóm | Trường nên cân nhắc | Lưu ý |
|---|---|---|
| Định danh sự kiện | event_id, event_type | Duy nhất và phân loại được |
| Thời gian | occurred_at, received_at | Dùng UTC, đồng bộ đồng hồ |
| Chủ thể | db_login, actor_id/actor_claim, service_name | Phân biệt danh tính đã xác thực và danh tính được khai báo |
| Hành động | action, outcome, reason | Thành công, thất bại, bị từ chối |
| Đối tượng | schema, table, record_key, resource | Tránh ghi toàn bộ hàng nếu không cần |
| Nguồn | client_addr, application_name, host, device | Chỉ là tín hiệu nguồn, không phải bằng chứng duy nhất |
| Liên kết | request_id, correlation_id, transaction_id | Nối log qua nhiều thành phần |
| Thay đổi | old_values, new_values hoặc changed_fields | Chỉ ghi trường được phép |
| Ngữ cảnh | approval_id, ticket_id, business_reason | Hữu ích cho thao tác đặc quyền |

### 4.1. Thời gian và đồng bộ đồng hồ

Sự kiện từ ứng dụng, database, proxy và dịch vụ ngoài có thể đến từ các máy khác nhau. Nếu đồng hồ lệch, việc dựng lại thứ tự sự kiện sẽ khó.

- Chuẩn hóa thời gian lưu trữ theo UTC.
- Đồng bộ đồng hồ máy chủ bằng cơ chế thời gian đáng tin cậy.
- Ghi rõ thời điểm sự kiện xảy ra và thời điểm hệ thống nhận log nếu có pipeline bất đồng bộ.
- Không chỉ dựa vào timestamp để kết luận thứ tự nhân quả; dùng request ID, transaction ID hoặc mã sự kiện để liên kết.

### 4.2. Kết quả của hành động

Nên phân biệt ít nhất:

- SUCCESS: hành động được thực hiện thành công theo phạm vi sự kiện.
- DENIED: bị từ chối bởi quyền hoặc chính sách.
- FAILED: có lỗi khi thực thi.
- UNKNOWN: chưa xác định được kết quả, ví dụ mất kết nối quanh COMMIT.

Không ghi một hành động là SUCCESS chỉ vì ứng dụng đã gửi câu SQL. Phải xác định kết quả ở đúng ranh giới: statement, transaction hay quy trình nghiệp vụ.

### 4.3. Không ghi quá nhiều dữ liệu

Một audit event thường không cần sao chép toàn bộ bản ghi. Hãy cân nhắc:

- Ghi khóa bản ghi và danh sách trường thay đổi.
- Chỉ lưu giá trị trước/sau cho các trường thực sự cần kiểm toán.
- Che hoặc loại bỏ mật khẩu, token, khóa bí mật, dữ liệu thẻ và thông tin định danh nhạy cảm.
- Không ghi nguyên payload request nếu chỉ cần request ID và một số trường đã chuẩn hóa.
- Đánh giá việc lưu giá trị cũ/mới có tạo thêm bản sao dữ liệu cá nhân hay không.

Log cũng là dữ liệu cần bảo vệ. Một audit database chứa bản sao thông tin nhạy cảm có thể trở thành mục tiêu hấp dẫn hơn cả bảng nghiệp vụ.

## 5. Phân biệt các loại log trong hệ thống dữ liệu

| Loại | Ghi nhận gì? | Dùng để làm gì? | Có thay thế audit trail không? |
|---|---|---|---|
| Application log | Request, xử lý nghiệp vụ, lỗi, actor context | Debug và theo dõi ứng dụng | Không tự động |
| Database server log | Kết nối, lỗi, câu lệnh theo cấu hình, sự kiện máy chủ | Vận hành và điều tra | Có thể là một nguồn audit |
| Statement audit (ví dụ pgAudit) | Lệnh SQL và lớp hoạt động được cấu hình | Theo dõi truy vấn/DDL/quyền | Không luôn đủ chi tiết nghiệp vụ |
| Row-level audit trigger | Hàng bị INSERT/UPDATE/DELETE | Theo dõi thay đổi dữ liệu | Không ghi SELECT hoặc mọi lần thất bại |
| Business event log | Hành động như duyệt đơn, hoàn tiền, xuất hồ sơ | Trách nhiệm nghiệp vụ | Là phần quan trọng của audit |
| Transaction log/WAL | Thông tin phục hồi và thay đổi vật lý/logic theo cơ chế DB | Crash recovery, replication | Không phải audit trail dễ đọc cho người dùng |

### 5.1. Application log

Ứng dụng biết ngữ cảnh người dùng cuối, màn hình, API, mã request và mục đích nghiệp vụ. Vì thế, log ứng dụng có thể ghi:

```text
actor_id = employee-1042
action = approve_refund
order_id = 1001
approval_id = APR-882
request_id = req-7f2a
outcome = SUCCESS
```

Nhưng ứng dụng có thể bị lỗi, bị xâm nhập hoặc ghi thiếu. Nên đối chiếu với dấu vết database cho những hành động quan trọng.

### 5.2. Database server log

Log máy chủ có thể ghi kết nối, thông tin lỗi và câu SQL tùy cấu hình. Nó hữu ích khi cần biết tài khoản database nào kết nối, câu lệnh nào được gửi và lỗi nào xuất hiện.

Tuy nhiên, một câu SQL không phải lúc nào cũng thể hiện đầy đủ lý do nghiệp vụ hoặc danh tính người dùng cuối. Một tài khoản ứng dụng dùng chung có thể chạy thay nhiều nhân viên.

### 5.3. Row-level audit trigger

Trigger có thể ghi lại hàng bị thay đổi trong cùng database transaction. Nó hữu ích cho các bảng nghiệp vụ quan trọng, nhưng chỉ ghi các thao tác đi qua trigger và không thay thế log truy cập đọc.

### 5.4. WAL không phải audit log

Write-Ahead Log (WAL) của PostgreSQL phục vụ khôi phục sau sự cố và replication. WAL chứa thông tin cần thiết cho việc phục hồi dữ liệu theo cơ chế của hệ quản trị, nhưng không được thiết kế để trả lời đầy đủ câu hỏi “nhân viên nào đã đọc hồ sơ nào và vì sao”.

Không dùng WAL như một audit trail dễ truy cứu, và không mặc định giữ WAL lâu dài để đáp ứng mọi yêu cầu kiểm toán.

## 6. Danh tính database và danh tính người dùng cuối

Đây là một trong những vấn đề quan trọng nhất khi thiết kế accountability.

### 6.1. Một tài khoản database dùng chung cho nhiều người

Ví dụ mọi request của hệ thống web đều kết nối bằng role app_service. Database log có thể ghi:

```text
db_login = app_service
application_name = customer-portal
action = UPDATE
```

Nhưng nó không biết nhân viên nào trong hàng trăm người dùng đã bấm nút. application_name chỉ cho biết tên ứng dụng do kết nối cung cấp, không xác minh danh tính cá nhân.

### 6.2. Phân biệt session_user và current_user trong PostgreSQL

PostgreSQL có hai khái niệm:

- session_user: danh tính database ban đầu đã xác thực khi thiết lập session.
- current_user: danh tính hiệu lực dùng để kiểm tra quyền tại thời điểm thực thi; có thể thay đổi qua SET ROLE hoặc ngữ cảnh SECURITY DEFINER.

Trong một hàm SECURITY DEFINER, current_user thường là chủ sở hữu hàm trong lúc hàm chạy. Vì vậy, nếu muốn ghi nhận login ban đầu trong hàm đó, session_user thường là trường phù hợp hơn. Cần hiểu rõ cơ chế role trước khi gắn tên cột log là “người thực hiện”.

### 6.3. Truyền ngữ cảnh ứng dụng

Một ứng dụng có thể đặt actor và request ID vào transaction hiện tại:

```sql
BEGIN;

SELECT set_config('app.actor_id', 'employee-1042', true);
SELECT set_config('app.request_id', 'req-7f2a', true);

UPDATE customer_accounts
SET account_status = 'REVIEW'
WHERE account_id = 501;

COMMIT;
```

Tham số cuối true yêu cầu cấu hình chỉ có hiệu lực cục bộ trong transaction hiện tại. Trigger có thể đọc các giá trị bằng:

```sql
SELECT current_setting('app.actor_id', true);
SELECT current_setting('app.request_id', true);
```

Điều này giúp liên kết thay đổi database với actor và request của ứng dụng.

**Giới hạn bảo mật:** role database có quyền chạy SQL thường có thể tự đặt custom setting này. Vì thế, app.actor_id là **actor claim do ứng dụng truyền**, không phải bằng chứng xác thực độc lập. Nếu ứng dụng bị xâm nhập hoặc một script dùng cùng role tự khai một actor khác, giá trị có thể bị giả mạo.

Để tăng độ tin cậy:

- Xác thực người dùng ở lớp ứng dụng và kiểm tra quyền trước khi thao tác.
- Chỉ backend đáng tin cậy được cấp quyền kết nối và đặt actor context.
- Liên kết actor claim với request ID và log xác thực của ứng dụng.
- Dùng tài khoản database riêng cho các dịch vụ có ranh giới tin cậy khác nhau.
- Với môi trường cần quy trách nhiệm mạnh, cân nhắc danh tính DB riêng hoặc một cơ chế proxy/ủy quyền được kiểm soát.

Không dùng một custom setting đơn lẻ làm bằng chứng duy nhất trong điều tra.

## 7. Ghi nhận thay đổi hàng bằng audit table và trigger

Trigger có thể ghi sự kiện INSERT, UPDATE và DELETE cho một bảng quan trọng. Ví dụ sau dùng bảng tài khoản giả lập và chỉ lưu một số trường không phải bí mật.

### 7.1. Tạo schema và vai trò sở hữu audit

Trong môi trường thực hành PostgreSQL, DBA có thể tạo role không đăng nhập để sở hữu schema và bảng audit:

```sql
CREATE ROLE audit_owner NOLOGIN;

CREATE SCHEMA audit AUTHORIZATION audit_owner;

REVOKE ALL ON SCHEMA audit FROM PUBLIC;
```

Role ứng dụng không nên được cấp quyền sửa hoặc xóa audit log. Việc tạo role/schema cần quyền quản trị phù hợp.

### 7.2. Tạo bảng nghiệp vụ và bảng audit

```sql
CREATE TABLE public.customer_accounts (
    account_id BIGINT PRIMARY KEY,
    account_status TEXT NOT NULL,
    credit_limit NUMERIC(14, 2) NOT NULL
        CHECK (credit_limit >= 0)
);

SET ROLE audit_owner;

CREATE TABLE audit.row_change_log (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    db_login NAME NOT NULL,
    actor_claim TEXT,
    request_id TEXT,
    application_name TEXT,
    client_addr INET,
    schema_name TEXT NOT NULL,
    table_name TEXT NOT NULL,
    operation TEXT NOT NULL
        CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    record_key JSONB NOT NULL,
    old_values JSONB,
    new_values JSONB
);

RESET ROLE;
```

Trong mô hình này:

- db_login ghi tài khoản database ban đầu.
- actor_claim và request_id là ngữ cảnh do ứng dụng truyền.
- application_name và client_addr hỗ trợ điều tra nguồn kết nối.
- record_key xác định hàng.
- old_values và new_values chỉ lưu các trường được chọn.

Bảng audit nên được sở hữu bởi role riêng. Role ứng dụng không được cấp UPDATE hoặc DELETE trực tiếp trên bảng này.

### 7.3. Viết trigger function

Hàm dưới đây dùng SECURITY DEFINER để ghi vào bảng audit bằng quyền của chủ sở hữu hàm, trong khi ứng dụng chỉ có quyền thay đổi bảng nghiệp vụ. Hàm dùng schema được kiểm soát trong search_path và tham chiếu bảng audit bằng tên đầy đủ.

```sql
SET ROLE audit_owner;

CREATE OR REPLACE FUNCTION audit.capture_customer_account_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', NEW.account_id),
            NULL,
            jsonb_build_object(
                'account_status', NEW.account_status,
                'credit_limit', NEW.credit_limit
            )
        );

        RETURN NEW;

    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', NEW.account_id),
            jsonb_build_object(
                'account_status', OLD.account_status,
                'credit_limit', OLD.credit_limit
            ),
            jsonb_build_object(
                'account_status', NEW.account_status,
                'credit_limit', NEW.credit_limit
            )
        );

        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit.row_change_log (
            db_login, actor_claim, request_id, application_name,
            client_addr, schema_name, table_name, operation,
            record_key, old_values, new_values
        )
        VALUES (
            session_user,
            current_setting('app.actor_id', true),
            current_setting('app.request_id', true),
            current_setting('application_name', true),
            inet_client_addr(),
            TG_TABLE_SCHEMA,
            TG_TABLE_NAME,
            TG_OP,
            jsonb_build_object('account_id', OLD.account_id),
            jsonb_build_object(
                'account_status', OLD.account_status,
                'credit_limit', OLD.credit_limit
            ),
            NULL
        );

        RETURN OLD;
    END IF;

    RETURN NULL;
END;
$$;

RESET ROLE;
```

Các điểm cần chú ý:

- Hàm ghi session_user để giữ danh tính login database ban đầu.
- actor_claim là giá trị ứng dụng khai báo, không tự động được xem là danh tính đã xác minh.
- Hàm chỉ ghi các trường được liệt kê, tránh sao chép mọi dữ liệu trong hàng.
- SECURITY DEFINER cần được bảo vệ: role sở hữu không nên đăng nhập; schema trong search_path phải đáng tin; không cho role không tin cậy tạo object trong schema đó; tham chiếu object nên được schema-qualify.
- Trigger function chạy với quyền của chủ sở hữu hàm; người cài đặt trigger cần quyền thích hợp trên bảng và hàm.

### 7.4. Gắn trigger vào bảng nghiệp vụ

```sql
CREATE TRIGGER customer_accounts_audit_trg
AFTER INSERT OR UPDATE OR DELETE
ON public.customer_accounts
FOR EACH ROW
EXECUTE FUNCTION audit.capture_customer_account_change();
```

Sau khi cài trigger, các thao tác DML trên bảng được ghi nhận:

```sql
BEGIN;

SELECT set_config('app.actor_id', 'employee-1042', true);
SELECT set_config('app.request_id', 'req-7f2a', true);

INSERT INTO public.customer_accounts (
    account_id, account_status, credit_limit
)
VALUES (501, 'ACTIVE', 500000.00);

UPDATE public.customer_accounts
SET account_status = 'REVIEW'
WHERE account_id = 501;

COMMIT;
```

Kiểm tra log:

```sql
SELECT
    event_id, occurred_at, db_login, actor_claim, request_id,
    operation, record_key, old_values, new_values
FROM audit.row_change_log
WHERE record_key @> '{"account_id": 501}'::jsonb
ORDER BY event_id;
```

Kết quả dự kiến có một sự kiện INSERT và một sự kiện UPDATE. UPDATE chứa giá trị cũ và mới của hai trường được chọn.

### 7.5. Giới hạn quan trọng của trigger audit

Trigger trên chỉ ghi các thay đổi hàng đi qua bảng đã gắn trigger:

- Không ghi truy vấn SELECT.
- Không ghi đăng nhập hoặc đăng nhập thất bại.
- Không ghi DDL như CREATE TABLE hoặc ALTER ROLE nếu không có cơ chế audit DDL riêng.
- Không ghi một câu UPDATE bị từ chối trước khi trigger chạy.
- Không ghi đầy đủ mọi lần truy cập bị từ chối do quyền.
- Nếu transaction bị ROLLBACK, hàng audit do trigger tạo trong cùng transaction cũng bị rollback.

Điểm cuối rất quan trọng: trigger giúp bảo đảm thay đổi nghiệp vụ đã commit và bản ghi audit của nó cùng được chốt trong một transaction. Nhưng nó không thể tự lưu dấu một lần ghi thất bại đã bị rollback. Muốn ghi nhận **các lần thử thất bại hoặc bị từ chối**, cần log máy chủ, pgAudit hoặc lớp ứng dụng phù hợp.

## 8. Ghi log truy vấn và sự kiện ở PostgreSQL

PostgreSQL có các tham số log máy chủ để ghi thông tin kết nối và câu lệnh. Cấu hình cụ thể phụ thuộc phiên bản, quyền quản trị, tải và chính sách dữ liệu.

### 8.1. Log kết nối và ngữ cảnh

Ví dụ một số cấu hình trong postgresql.conf:

```ini
log_connections = on
log_disconnections = on
log_line_prefix = '%m [%p] user=%u db=%d app=%a client=%h '
```

Các thành phần trong log_line_prefix giúp mỗi dòng log có thời gian, process ID, user, database, application name và địa chỉ client khi có.

Các log này hỗ trợ nhận biết kết nối và ngữ cảnh. Cần xem tài liệu phiên bản PostgreSQL đang chạy để hiểu chính xác sự kiện xác thực nào được ghi và cách log lỗi xác thực được cấu hình.

### 8.2. Log câu lệnh

PostgreSQL có tham số log_statement với các mức như:

- none: không ghi câu lệnh theo cơ chế này.
- ddl: ghi nhóm lệnh định nghĩa dữ liệu.
- mod: ghi nhóm lệnh thay đổi dữ liệu và một số lệnh liên quan.
- all: ghi mọi câu lệnh.

Ví dụ:

```ini
log_statement = 'ddl'
```

Cấu hình trên có thể hữu ích để theo dõi thay đổi cấu trúc. Nếu cần ghi SELECT hoặc DML chi tiết, cần lựa chọn chính sách phù hợp, nhưng all có thể tạo lượng log rất lớn và chứa literal nhạy cảm trong câu SQL.

log_min_duration_statement phục vụ ghi những câu lệnh vượt thời gian nhất định, chủ yếu hỗ trợ phân tích hiệu năng. Nó không phải một chính sách audit đầy đủ vì truy vấn nhanh hoặc truy vấn không vượt ngưỡng có thể không được ghi.

### 8.3. pgAudit

**pgAudit** là extension cung cấp audit logging theo lớp hoạt động SQL cho PostgreSQL. Nó có thể ghi nhận các nhóm như READ, WRITE, DDL và ROLE tùy cấu hình.

Một quy trình cài đặt khái quát:

```ini
# postgresql.conf - ví dụ cấu hình
shared_preload_libraries = 'pgaudit'
```

Sau khi cài package phù hợp và cấu hình preload theo yêu cầu phiên bản, cần khởi động lại PostgreSQL nếu cấu hình yêu cầu. Trong database cần audit, DBA cài extension:

```sql
CREATE EXTENSION pgaudit;
```

Sau đó cấu hình lớp audit, ví dụ:

```ini
pgaudit.log = 'read, write, ddl, role'
```

Tên tham số, nhóm lớp, phiên bản extension và cách cài đặt phải được xác minh theo tài liệu pgAudit tương ứng với phiên bản PostgreSQL. Không giả định chỉ chạy CREATE EXTENSION là đã bật mọi loại audit.

### 8.4. Chọn lớp audit có chủ đích

- READ: theo dõi các lệnh đọc thuộc phạm vi được cấu hình.
- WRITE: theo dõi nhóm thay đổi dữ liệu.
- DDL: theo dõi định nghĩa và thay đổi cấu trúc.
- ROLE: theo dõi các hoạt động liên quan vai trò và quyền.

Ghi SELECT trên mọi bảng có thể rất tốn log. Thường nên ưu tiên dữ liệu nhạy cảm, quyền đặc biệt, hoạt động xuất dữ liệu và các nhóm truy vấn có rủi ro cao.

### 8.5. Cẩn trọng với nội dung câu lệnh và tham số

SQL text hoặc tham số có thể chứa:

- Email, số điện thoại hoặc dữ liệu cá nhân.
- Token, mã truy cập hoặc bí mật ứng dụng.
- Giá trị tài khoản, số tiền hoặc thông tin nhạy cảm.
- Nội dung người dùng nhập vào.

Trước khi bật ghi chi tiết, cần xác định chính sách che dữ liệu, quyền đọc log, retention và nơi lưu. Không bật ghi mọi tham số chỉ vì muốn có thêm ngữ cảnh mà chưa đánh giá nguy cơ lộ bí mật.

## 9. Phạm vi audit: SELECT, DML, DDL và quyền

Mỗi loại hoạt động cần cơ chế phù hợp:

| Hoạt động | Cơ chế có thể dùng | Điểm cần lưu ý |
|---|---|---|
| INSERT/UPDATE/DELETE trên hàng nhạy cảm | Trigger hoặc audit ở tầng ứng dụng | Trigger có thể lưu old/new đã chọn; rollback làm audit row rollback |
| SELECT dữ liệu nhạy cảm | pgAudit/server statement log hoặc business access log | SQL log không nhất thiết cho biết đầy đủ hàng nào thực sự được người dùng xem |
| CREATE/ALTER/DROP | pgAudit hoặc server log DDL | Cần ghi cả người thực hiện và đối tượng bị đổi |
| GRANT/REVOKE/SET ROLE | pgAudit hoặc log phù hợp | Đặc quyền có thể bị thay đổi để mở rộng truy cập |
| Đăng nhập thất bại | Log xác thực/kết nối và hệ thống identity | Trigger bảng không thể ghi sự kiện này |
| Export/report/download | Application audit event và log truy vấn | Ghi số lượng, phạm vi, request và kết quả nếu cần |
| Truy cập bị từ chối | Server log và application security event | Không phải mọi lỗi quyền đều tạo row-level trigger |

### 9.1. SQL log không phải lúc nào cũng chứng minh người dùng đã đọc hàng nào

Một câu SELECT có thể trả 0 hàng hoặc hàng triệu hàng. Log câu SQL cho biết truy vấn đã được gửi/thực thi theo cơ chế log, nhưng không tự động lưu đầy đủ danh sách các hàng mà người dùng thực sự nhận.

Nếu yêu cầu kiểm toán cần biết người dùng tải báo cáo nào hoặc xem hồ sơ nào, có thể cần:

- Audit event ở tầng nghiệp vụ cho thao tác xem/tải.
- Ghi mã đối tượng hoặc phạm vi dữ liệu được trả về khi phù hợp.
- Ghi số lượng kết quả hoặc export ID.
- Liên kết với request ID và danh tính đã xác thực.
- Cân nhắc giới hạn log ở mức chi tiết để không tạo bản sao dữ liệu nhạy cảm.

### 9.2. Truy cập qua view hoặc stored procedure

Nếu ứng dụng chỉ truy cập dữ liệu qua view hoặc hàm được cấp quyền, audit cần hiểu được đối tượng thực tế được truy cập. Ví dụ một stored procedure có thể đọc nhiều bảng phía trong; chỉ ghi tên procedure bên ngoài có thể chưa đủ để điều tra.

Hãy thiết kế log để liên kết hành động nghiệp vụ với các đối tượng dữ liệu quan trọng, đồng thời tránh ghi thừa toàn bộ nội dung truy vấn nếu không cần.

## 10. Bảo vệ tính toàn vẹn của audit log

Một audit log có giá trị khi có thể tin rằng sự kiện không bị sửa hoặc xóa trái phép.

### 10.1. Tách quyền ghi, đọc và quản trị

Nên tách vai trò:

- audit_owner: role không đăng nhập, sở hữu schema/bảng/hàm audit.
- Ứng dụng: chỉ ghi bảng nghiệp vụ qua quyền được cấp, không có UPDATE/DELETE audit.
- audit_reader: đọc log theo phạm vi nhiệm vụ.
- security_auditor: rà soát và xuất báo cáo.
- DBA: quản trị database nhưng không nên dùng tài khoản đặc quyền cho công việc hàng ngày.

Ví dụ cấp quyền đọc có giới hạn:

```sql
CREATE ROLE audit_reader NOLOGIN;

GRANT USAGE ON SCHEMA audit TO audit_reader;
GRANT SELECT ON audit.row_change_log TO audit_reader;

REVOKE INSERT, UPDATE, DELETE
ON audit.row_change_log
FROM PUBLIC;
```

Các quyền thực tế phải được kiểm tra cả quyền kế thừa qua role membership. Không chỉ nhìn một lệnh GRANT đơn lẻ rồi kết luận ứng dụng không thể sửa log.

### 10.2. Bảng audit trong cùng database không chống được mọi quản trị viên

Trigger và quyền SQL giúp ngăn tài khoản ứng dụng thông thường sửa log. Nhưng superuser hoặc quản trị viên có quyền cao có thể:

- Thay đổi hoặc xóa trigger.
- Thay đổi hàm audit.
- Sửa hoặc xóa bảng log.
- Thay đổi cấu hình ghi log.
- Tắt cơ chế audit nếu có quyền hệ thống.

Vì vậy, nếu cần bằng chứng chống sửa đổi bởi quản trị viên database, phải đưa bản sao log ra **hệ thống độc lập** mà DBA nguồn không thể tùy ý sửa.

### 10.3. Chuyển log tới nơi lưu độc lập

```mermaid
flowchart LR
    A["Ứng dụng / PostgreSQL"] --> B["Log collector"]
    B --> C["Chuẩn hóa và gắn correlation ID"]
    C --> D["Kho log tập trung / SIEM"]
    D --> E["Cảnh báo và điều tra"]
    D --> F["Lưu trữ bất biến theo chính sách"]
```

Các biện pháp có thể cân nhắc:

- Gửi log gần thời gian thực tới máy chủ hoặc dịch vụ tách biệt.
- Dùng tài khoản ghi log riêng, chỉ có quyền append nếu nền tảng hỗ trợ.
- Dùng lưu trữ immutable/WORM hoặc retention lock.
- Kiểm tra checksum/chữ ký hoặc cơ chế phát hiện thay đổi.
- Giới hạn quyền xóa, sửa và thay đổi chính sách retention.
- Sao lưu log độc lập và kiểm thử khả năng khôi phục.

Hash chain hoặc chữ ký số có thể hỗ trợ phát hiện chỉnh sửa, nhưng chỉ có giá trị nếu khóa ký, checkpoint và quy trình vận hành được bảo vệ độc lập.

## 11. Bảo vệ quyền riêng tư và dữ liệu trong log

Audit log có thể chứa thông tin cá nhân, dữ liệu tài chính hoặc thông tin vận hành nhạy cảm. Vì thế, **log cũng phải tuân thủ nguyên tắc bảo mật dữ liệu**.

### 11.1. Data minimization

Chỉ ghi trường cần thiết cho mục đích kiểm toán. Ví dụ:

- Ghi account ID nội bộ thay vì sao chép tên, địa chỉ và số giấy tờ.
- Ghi changed_fields thay vì toàn bộ JSON của hàng.
- Che email hoặc số điện thoại nếu chỉ cần xác định nhóm dữ liệu.
- Không ghi mật khẩu, access token, private key, session secret hoặc dữ liệu xác thực.
- Không lưu nội dung truy vấn chứa bí mật nếu có thể ghi metadata an toàn hơn.

### 11.2. Quyền truy cập log

Không phải mọi nhân viên đều cần xem log. Người có quyền đọc audit log có thể nhìn thấy hoạt động của nhân viên và dữ liệu khách hàng. Vì vậy:

- Cấp quyền theo vai trò và nhiệm vụ.
- Ghi audit cả hoạt động đọc/xuất audit log.
- Hạn chế export và chia sẻ file log.
- Bảo vệ bản sao, báo cáo và file tải xuống.
- Dùng mã hóa khi truyền và khi lưu theo khả năng nền tảng.

### 11.3. Chính sách lưu giữ và xóa

Retention phụ thuộc mục đích, rủi ro, yêu cầu hợp đồng và quy định áp dụng. Cần xác định:

- Loại sự kiện nào cần giữ lâu hơn.
- Thời hạn lưu giữ tối thiểu/tối đa.
- Cách xử lý legal hold hoặc điều tra đang diễn ra.
- Quy trình xóa an toàn sau khi hết hạn.
- Cách lưu trữ lạnh và kiểm tra khả năng truy xuất.
- Cách áp dụng yêu cầu xóa dữ liệu cá nhân mà không phá hủy bằng chứng cần được giữ hợp pháp.

Không mặc định “càng giữ lâu càng tốt”. Lưu quá lâu làm tăng rủi ro rò rỉ, chi phí và phạm vi dữ liệu cần bảo vệ.

## 12. Giám sát, cảnh báo và phát hiện bất thường

Log chỉ tạo giá trị khi có người hoặc hệ thống xem xét. Một số tín hiệu có thể đưa vào quy tắc cảnh báo:

| Tín hiệu | Ví dụ cảnh báo | Hành động xem xét |
|---|---|---|
| Đăng nhập thất bại tăng đột biến | Nhiều lần thất bại từ cùng nguồn hoặc trên nhiều tài khoản | Kiểm tra brute force, credential stuffing |
| Truy cập ngoài giờ bất thường | Tài khoản nhạy cảm truy cập vào thời điểm lạ | Xác minh lịch trực và yêu cầu công việc |
| Đọc hàng loạt | SELECT/export số lượng lớn trên bảng nhạy cảm | Xác minh mục đích, phạm vi và phê duyệt |
| Thay đổi quyền | GRANT đặc quyền hoặc cấp role quản trị | Kiểm tra change ticket và người phê duyệt |
| Xóa dữ liệu lớn | DELETE/TRUNCATE bất thường | Kiểm tra batch, backup và kế hoạch thay đổi |
| Tắt audit hoặc thay đổi cấu hình | Thay đổi tham số log, trigger, extension | Cảnh báo mức ưu tiên cao |
| Actor không khớp dịch vụ | Actor claim không nằm trong danh sách ứng dụng | Kiểm tra context hoặc khả năng giả mạo |
| Audit pipeline ngừng gửi | Không nhận log từ database trong khoảng bất thường | Kiểm tra collector, mạng và dung lượng |

### 12.1. Cảnh báo không phải kết luận vi phạm

Một hoạt động bất thường có thể là thao tác quản trị hợp lệ, job định kỳ hoặc điều tra được phê duyệt. Alert cần đi kèm ngữ cảnh như change ticket, lịch bảo trì, approval ID và chủ sở hữu dịch vụ.

### 12.2. Phát hiện log bị thiếu

Cần theo dõi cả sự vắng mặt của log:

- Database ngừng gửi log.
- Collector mất kết nối.
- Disk đầy khiến log không được ghi.
- Trigger bị disable hoặc function bị thay đổi.
- Đồng hồ lệch.
- Pipeline bị trễ hoặc mất sự kiện.
- Retention job xóa log quá sớm.

Không có log không đồng nghĩa không có hành động. Hệ thống phải giám sát sức khỏe của chính pipeline audit.

## 13. Quy trình điều tra một sự kiện truy cập dữ liệu

Khi phát hiện truy cập đáng ngờ, có thể thực hiện:

1. **Xác định sự kiện:** request ID, event ID, tài khoản, thời điểm và đối tượng dữ liệu.
2. **Xác minh danh tính:** đối chiếu DB login với hệ thống identity và actor claim của ứng dụng.
3. **Dựng lại chuỗi hoạt động:** nối application log, database log, pgAudit, trigger audit và log dịch vụ ngoài.
4. **Xác định phạm vi:** bảng, bản ghi, số lượng, thao tác đọc/sửa/xóa/xuất và các hệ liên quan.
5. **Kiểm tra quyền:** role membership, GRANT/REVOKE, SET ROLE và quyền hiệu lực tại thời điểm sự kiện.
6. **Kiểm tra tính toàn vẹn log:** xác minh collector, checksum/chữ ký, thời gian và dấu hiệu mất log.
7. **Đánh giá tác động:** dữ liệu nào có thể đã bị xem, thay đổi hoặc đưa ra ngoài.
8. **Bảo toàn bằng chứng:** giới hạn người truy cập, lưu bản sao theo quy trình và ghi nhận chain of custody nếu cần.
9. **Khắc phục:** thu hồi quyền/token, chặn phiên hoặc tài khoản, khôi phục dữ liệu theo quy trình được phê duyệt.
10. **Rút kinh nghiệm:** cập nhật chính sách, cảnh báo, quyền và kiểm thử.

Không nên sửa trực tiếp audit log trong quá trình điều tra. Nếu cần bổ sung thông tin hoặc đánh dấu kết luận, tạo một sự kiện điều tra riêng có người thực hiện, thời gian và lý do.

## 14. Những giới hạn và rủi ro khi thiết kế audit

### 14.1. Log câu SQL không đồng nghĩa biết người dùng cuối

Nếu tất cả người dùng dùng chung một DB role, log database chỉ chứng minh role đó đã thực hiện câu lệnh. Cần liên kết với identity log của ứng dụng và request ID; không suy ra tên nhân viên từ IP hoặc application name.

### 14.2. Trigger không ghi được lần truy cập đọc

Trigger trên bảng ghi nhận DML. Để audit SELECT, cần statement audit hoặc business access event phù hợp. Với các bảng nhạy cảm, phải xác định rõ có cần biết **ai đọc dữ liệu** hay chỉ cần biết **ai thay đổi dữ liệu**.

### 14.3. Trigger audit cùng transaction có thể rollback

Nếu giao dịch thay đổi dữ liệu bị rollback, bản ghi audit trigger trong cùng transaction cũng bị rollback. Đây là hành vi đúng để tránh audit ghi nhận thay đổi đã không được chốt, nhưng nó không ghi lại lần thử thất bại. Dùng log ngoài transaction cho failed attempt và denied access.

### 14.4. Quản trị viên có thể thay đổi cơ chế audit

Bảng audit và trigger trong cùng database không chống lại superuser. Muốn tăng độ tin cậy, gửi bản sao tới nơi lưu độc lập và giám sát việc thay đổi cấu hình/trigger.

### 14.5. Log có thể bị giả mạo hoặc mất liên kết

Actor claim có thể bị giả mạo nếu role ứng dụng tự đặt được. Request ID có thể bị tái sử dụng sai. Đồng hồ có thể lệch. Vì vậy, cần nhiều nguồn bằng chứng, identity log, correlation ID duy nhất, kiểm soát quyền và đồng bộ thời gian.

### 14.6. Quá nhiều log làm giảm khả năng phát hiện

Nếu log toàn bộ SELECT và mọi tham số mà không có phân loại, chi phí lưu trữ và rà soát có thể quá cao. Sự kiện quan trọng dễ bị chìm. Hãy xác định mục tiêu audit, mức chi tiết và retention trước khi bật ghi rộng.

## 15. Checklist thiết kế audit cho một hệ thống database

- [ ] Xác định bảng, loại dữ liệu và hành động có rủi ro cao.
- [ ] Xác định sự kiện cần ghi: đăng nhập, đọc, ghi, DDL, quyền, export và truy cập bị từ chối.
- [ ] Phân biệt DB login với danh tính người dùng cuối.
- [ ] Gắn request ID/correlation ID và thời gian UTC.
- [ ] Ghi actor claim có nguồn gốc rõ ràng và không coi custom setting là bằng chứng xác thực độc lập.
- [ ] Chọn đúng cơ chế: application log, server log, pgAudit, trigger hoặc business event.
- [ ] Kiểm tra trigger có ghi old/new đúng phạm vi và không lưu bí mật.
- [ ] Ghi nhận failed attempts bằng cơ chế không bị rollback cùng transaction nghiệp vụ.
- [ ] Tách quyền sở hữu, ghi, đọc và quản trị log.
- [ ] Chuyển bản sao log ra hệ thống độc lập nếu cần chống sửa đổi bởi DBA nguồn.
- [ ] Mã hóa, hạn chế quyền truy cập và audit cả việc đọc/xuất log.
- [ ] Có retention, backup, immutable storage và quy trình xóa.
- [ ] Có cảnh báo khi log ngừng gửi, bị trễ hoặc cấu hình audit bị thay đổi.
- [ ] Kiểm thử điều tra từ request đến database và dịch vụ ngoài.

## 16. Bài tập tự kiểm tra

### Bài 1. Phân biệt access log và audit trail

Một file log chỉ ghi “connection opened” và “connection closed”.

**Hỏi:** Nó có đủ để trả lời nhân viên đã thay đổi trường nào trong hồ sơ khách hàng không?

**Đáp án:** Không. Nó cung cấp thông tin kết nối nhưng không ghi đối tượng, hành động DML hoặc giá trị thay đổi. Cần audit statement/row hoặc business event phù hợp.

### Bài 2. Một tài khoản DB dùng chung

Một ứng dụng web có 500 nhân viên nhưng mọi request kết nối bằng role app_service.

**Hỏi:** Database log có thể tự xác định nhân viên cụ thể nào thực hiện UPDATE không?

**Đáp án:** Không. Database thấy login app_service. Cần liên kết với danh tính đã xác thực ở ứng dụng qua actor context và request ID, đồng thời hiểu actor claim có thể bị giả mạo nếu không có cơ chế tin cậy.

### Bài 3. session_user và current_user

Một hàm PostgreSQL chạy với SECURITY DEFINER.

**Hỏi:** Nếu muốn lưu login database ban đầu, nên hiểu trường nào?

**Đáp án:** session_user là login ban đầu. current_user trong hàm SECURITY DEFINER thường là chủ sở hữu hàm, nên không nên dùng nó như danh tính client ban đầu.

### Bài 4. Trigger và rollback

Một transaction UPDATE tài khoản, trigger ghi audit row, rồi ứng dụng chạy ROLLBACK.

**Hỏi:** Audit row do trigger tạo còn không?

**Đáp án:** Không. Trigger chạy trong cùng transaction, nên audit row cũng bị rollback. Cần server log hoặc cơ chế ngoài transaction để ghi nhận lần thử thất bại.

### Bài 5. Audit SELECT

Tổ chức cần biết ai đã truy vấn dữ liệu hồ sơ nhạy cảm.

**Hỏi:** Chỉ gắn AFTER UPDATE trigger vào bảng có đủ không?

**Đáp án:** Không. Trigger DML không ghi SELECT. Cần pgAudit/server statement logging và/hoặc business access event phù hợp.

### Bài 6. WAL có phải audit trail?

Một DBA đề xuất dùng WAL làm nguồn duy nhất để biết nhân viên nào đã đọc dữ liệu.

**Đáp án:** Không phù hợp. WAL phục vụ recovery và replication, không phải audit trail đầy đủ về danh tính và hành vi đọc dữ liệu.

### Bài 7. Bảo vệ audit log

Role ứng dụng có quyền SELECT, INSERT, UPDATE và DELETE trên bảng audit.

**Hỏi:** Rủi ro chính là gì?

**Đáp án:** Ứng dụng có thể sửa hoặc xóa dấu vết, làm giảm tính toàn vẹn và khả năng điều tra. Nên tách role sở hữu audit, chỉ cho ứng dụng ghi qua cơ chế kiểm soát và hạn chế quyền đọc/xóa.

### Bài 8. Actor claim

Ứng dụng chạy set_config('app.actor_id', 'employee-1042', true) trước UPDATE.

**Hỏi:** Có thể coi giá trị này là bằng chứng độc lập rằng employee-1042 đã đăng nhập không?

**Đáp án:** Không. Đây là giá trị do ứng dụng truyền; role có quyền SQL có thể tự đặt custom setting. Cần liên kết với identity log đáng tin cậy và bảo vệ đường truyền actor context.

### Bài 9. Ghi toàn bộ SQL

DBA bật log_statement = 'all' trên hệ thống có truy vấn chứa token và thông tin cá nhân.

**Hỏi:** Cần đánh giá rủi ro gì?

**Đáp án:** Log có thể chứa bí mật hoặc dữ liệu cá nhân, khối lượng lớn, chi phí lưu trữ và quyền đọc log trở thành rủi ro. Cần data minimization, che dữ liệu, chọn lớp audit và giới hạn truy cập.

### Bài 10. Audit DDL và thay đổi quyền

Một quản trị viên chạy GRANT để cấp quyền đọc bảng nhạy cảm.

**Hỏi:** Trigger row-level trên bảng dữ liệu có ghi được hành động GRANT không?

**Đáp án:** Không. Đây là hoạt động quyền/DDL, cần statement audit hoặc server audit phù hợp, đồng thời liên kết người thực hiện, role được cấp và đối tượng.

### Bài 11. Không nhận log

Hệ thống SIEM không nhận log từ một database trong 30 phút, nhưng không có cảnh báo SQL error.

**Hỏi:** Có thể kết luận không có truy cập nào diễn ra không?

**Đáp án:** Không. Pipeline có thể bị lỗi, log bị mất hoặc cấu hình bị thay đổi. Cần giám sát heartbeat, collector, dung lượng, cấu hình audit và đối soát nguồn.

### Bài 12. Trắc nghiệm

Phát biểu nào đúng nhất?

A. Audit table trong cùng database không thể bị superuser sửa.

B. Một trigger AFTER UPDATE ghi được tất cả SELECT và login thất bại.

C. WAL là nguồn audit đầy đủ cho mọi lần đọc dữ liệu.

D. Audit đáng tin cậy cần định danh chủ thể, ghi sự kiện phù hợp, bảo vệ log, kiểm soát quyền và giám sát khả năng mất log.

**Đáp án:** **D**. A bỏ qua quyền superuser; B nhầm phạm vi trigger; C nhầm WAL với audit trail.

## 17. Tổng kết

Ghi nhận truy cập và nhật ký kiểm toán giúp tổ chức biết **ai đã làm gì, với dữ liệu nào, khi nào, từ đâu và kết quả ra sao**. Đây là nền tảng để điều tra sự cố, phát hiện lạm dụng, theo dõi quyền đặc biệt và xác định trách nhiệm sử dụng dữ liệu.

Cần nhớ các nguyên tắc:

1. **Accountability bắt đầu từ danh tính đúng.** DB login, service account và người dùng cuối có thể là ba chủ thể khác nhau; phải liên kết chúng rõ ràng.
2. **Chọn cơ chế theo loại sự kiện.** Trigger ghi thay đổi hàng; pgAudit/server log hỗ trợ statement, đọc, DDL và quyền; application log ghi ngữ cảnh nghiệp vụ.
3. **Hiểu giới hạn của từng nguồn.** Trigger cùng transaction bị rollback; SQL log không luôn cho biết chính xác hàng người dùng nhận; WAL không phải audit trail.
4. **Bảo vệ log như dữ liệu nhạy cảm.** Tách quyền, giảm dữ liệu ghi, mã hóa, giới hạn truy cập và áp dụng retention.
5. **Tăng khả năng chống sửa đổi.** Gửi bản sao tới hệ thống độc lập, lưu trữ bất biến và giám sát thay đổi cấu hình audit.
6. **Giám sát cả sự thiếu vắng log.** Collector ngừng nhận, log bị trễ hoặc trigger bị tắt đều có thể là dấu hiệu rủi ro.
7. **Điều tra bằng nhiều nguồn liên kết.** Request ID, actor identity, DB login, event ID và provider reference giúp dựng lại chuỗi hành động.

Một hệ thống có audit tốt không chỉ tạo ra nhiều dòng log. Nó tạo ra **bằng chứng có ngữ cảnh, có thể tin cậy, được bảo vệ và có thể truy xuất khi cần**, đồng thời tôn trọng quyền riêng tư và giới hạn dữ liệu được thu thập.

