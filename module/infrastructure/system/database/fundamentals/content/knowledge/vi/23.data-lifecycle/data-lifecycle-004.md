# Lưu lịch sử thay đổi và yêu cầu truy vết

> **Chương:** Vòng đời dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một học viên yêu cầu đổi địa chỉ email. Sau đó, bộ phận hỗ trợ cần biết ai thực hiện thay đổi, thay đổi diễn ra khi nào, giá trị trước và sau là gì, yêu cầu nào đã khởi tạo thao tác và liệu thay đổi có được phê duyệt hay không. Nếu hệ thống chỉ lưu giá trị email mới, câu trả lời cho những câu hỏi đó có thể đã mất.

**Lưu lịch sử thay đổi (change history)** giữ lại các phiên bản hoặc sự kiện thay đổi của dữ liệu theo thời gian. **Truy vết (audit trail)** ghi nhận những hành động quan trọng cùng thông tin đủ để giải thích ai đã làm gì, với đối tượng nào, khi nào, qua luồng nào và kết quả ra sao. Hai khái niệm liên quan nhưng không hoàn toàn giống nhau: lịch sử phiên bản tập trung vào trạng thái dữ liệu qua các thời điểm; audit trail tập trung vào bằng chứng về hành động và trách nhiệm.

Một thiết kế tốt phải xác định dữ liệu nào cần lưu lịch sử, mức chi tiết nào cần ghi, nguồn danh tính có đáng tin hay không, cách bảo vệ log khỏi sửa/xóa, thời hạn lưu giữ và cách tìm lại sự kiện khi điều tra. Lưu tất cả mọi thứ vô thời hạn không phải là một chiến lược truy vết tốt: log có thể chứa dữ liệu cá nhân, bí mật hoặc khối lượng lớn, gây rủi ro bảo mật, quyền riêng tư và chi phí vận hành.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với SQL, giao dịch, ràng buộc toàn vẹn, quyền truy cập, bảo mật dữ liệu, backup và vận hành hệ quản trị cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lịch sử thay đổi, audit trail, application log, database log, CDC, temporal table và event sourcing.
2. Xác định trường thông tin cần có để một sự kiện thay đổi có thể được truy vết.
3. Thiết kế bảng lưu lịch sử theo mô hình sự kiện hoặc phiên bản dữ liệu.
4. Giải thích cách ghi audit event cùng transaction với thay đổi nghiệp vụ để bảo đảm tính nhất quán.
5. Chọn giữa ghi ở tầng ứng dụng, trigger, temporal feature và CDC theo yêu cầu.
6. Bảo vệ danh tính người thực hiện, tính toàn vẹn, quyền đọc và quyền sửa/xóa audit data.
7. Thiết lập chính sách retention, archive, partition và xử lý dữ liệu nhạy cảm.
8. Truy vấn lịch sử để trả lời câu hỏi ai, làm gì, khi nào, trên bản ghi nào và qua yêu cầu nào.
9. Kiểm thử việc ghi lịch sử trong các trường hợp commit, rollback, cập nhật hàng loạt và lỗi hệ thống.
10. Nhận diện các giới hạn của audit trail và xây dựng quy trình truy vết có thể kiểm chứng.

## 1. Vì sao cần lưu lịch sử thay đổi?

### 1.1. Giá trị hiện tại không giải thích được quá khứ

Một bảng thông thường thường giữ trạng thái mới nhất:

```sql
SELECT student_id, email
FROM students
WHERE student_id = 101;
```

Kết quả cho biết email hiện tại. Nó không trả lời:

- Email trước đây là gì?
- Ai yêu cầu thay đổi?
- Thời điểm thay đổi là lúc nào?
- Thay đổi qua giao diện, API hay tác vụ nền?
- Có ticket hoặc yêu cầu phê duyệt liên quan không?
- Bản ghi có bị thay đổi nhiều lần trong một khoảng thời gian không?

Nếu yêu cầu nghiệp vụ hoặc kiểm soát nội bộ cần các câu trả lời này, chỉ lưu trạng thái hiện tại là chưa đủ.

### 1.2. Những tình huống thường cần truy vết

- **Hỗ trợ người dùng:** tìm hiểu vì sao hồ sơ hoặc trạng thái đơn hàng thay đổi.
- **Điều tra sự cố:** xác định thao tác nào xảy ra trước khi dữ liệu sai lệch.
- **Kiểm soát truy cập:** ghi nhận ai đã đọc, sửa, xuất hoặc xóa dữ liệu nhạy cảm khi chính sách yêu cầu.
- **Đối soát:** giải thích thay đổi số dư, trạng thái thanh toán hoặc số lượng tồn kho.
- **Khôi phục nghiệp vụ:** tìm giá trị trước đó để sửa dữ liệu theo quy trình được phê duyệt.
- **Tuân thủ và kiểm toán:** cung cấp bằng chứng theo chính sách, hợp đồng hoặc quy định áp dụng.
- **Phân tích quy trình:** hiểu trạng thái hồ sơ đã đi qua những bước nào và mất bao lâu.

Không phải mọi bảng và mọi cột đều cần cùng mức lịch sử. Cần xác định mục đích trước khi thiết kế.

### 1.3. Phân biệt các loại log và lịch sử

| Cơ chế | Trả lời câu hỏi chính | Nội dung điển hình |
|---|---|---|
| **Change history** | Dữ liệu đã thay đổi từ giá trị nào sang giá trị nào? | Phiên bản cũ/mới, thời điểm hiệu lực |
| **Audit trail** | Ai đã thực hiện hành động nào, trên đối tượng nào? | Actor, hành động, đối tượng, thời gian, nguồn, kết quả |
| **Application log** | Ứng dụng đã xử lý yêu cầu và gặp sự kiện gì? | Request ID, endpoint, lỗi, thời gian xử lý |
| **Database log** | DBMS ghi nhận gì để phục hồi và vận hành? | WAL, redo, transaction log, error log |
| **CDC** | Những thay đổi dữ liệu nào đã phát sinh để chuyển tới hệ thống khác? | Insert/update/delete stream, log position |
| **Temporal table** | Hàng có trạng thái nào trong từng khoảng thời gian? | Phiên bản hàng với thời điểm bắt đầu/kết thúc |
| **Event sourcing** | Những sự kiện nghiệp vụ nào tạo nên trạng thái hiện tại? | Event domain được lưu như nguồn dữ liệu chính |

Các cơ chế có thể bổ sung cho nhau. Ví dụ, audit trail ghi người thực hiện và lý do; temporal history lưu phiên bản hàng; CDC chuyển thay đổi sang kho phân tích. Không nên coi một cơ chế tự động thay thế mọi cơ chế còn lại.

## 2. Một audit event cần ghi những gì?

Một sự kiện truy vết có giá trị phải đủ ngữ cảnh để người điều tra hiểu điều đã xảy ra mà không phải suy đoán.

### 2.1. Các trường thông tin thường dùng

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| **event_id** | Định danh duy nhất của sự kiện | UUID hoặc số tăng |
| **occurred_at** | Thời điểm sự kiện xảy ra theo quy ước hệ thống | Timestamp có múi giờ |
| **actor_id** | Người dùng, service account hoặc tiến trình thực hiện | Mã nhân viên, mã service |
| **actor_type** | Loại chủ thể | USER, SERVICE, SYSTEM |
| **action** | Hành động | CREATE, UPDATE, DELETE, EXPORT |
| **entity_type** | Loại đối tượng bị tác động | STUDENT, ORDER, PAYMENT |
| **entity_id** | Định danh đối tượng | student_id = 101 |
| **old_values** | Giá trị trước thay đổi, nếu cần | Email cũ, trạng thái cũ |
| **new_values** | Giá trị sau thay đổi, nếu cần | Email mới, trạng thái mới |
| **request_id / correlation_id** | Liên kết với request hoặc trace xuyên dịch vụ | UUID từ API gateway |
| **source** | Nguồn phát sinh thao tác | Web, mobile, batch, admin |
| **reason / ticket_id** | Lý do hoặc tham chiếu nghiệp vụ | Ticket hỗ trợ |
| **outcome** | Kết quả hành động | SUCCESS, DENIED, FAILED |
| **metadata** | Ngữ cảnh bổ sung đã được kiểm soát | IP đã chuẩn hóa, phiên bản ứng dụng |

Không phải sự kiện nào cũng cần đủ mọi trường. Hãy chọn theo mục đích truy vết, khả năng xác minh và nguyên tắc tối thiểu hóa dữ liệu.

### 2.2. Ai là actor?

Actor có thể là:

- Người dùng đã đăng nhập.
- Nhân viên hỗ trợ hoặc quản trị viên.
- Một service account của ứng dụng.
- Tác vụ nền, scheduler hoặc job nhập dữ liệu.
- Một tiến trình tích hợp từ hệ thống bên ngoài.

Không nên ghi tất cả hành động dưới một actor chung như `application` nếu hệ thống có thể phân biệt người dùng và dịch vụ. Nhưng cũng không được tự nhận danh tính từ một trường client gửi lên mà không xác minh.

Nếu DBMS chỉ thấy một tài khoản dùng chung cho toàn ứng dụng, `current_user` của DBMS thường chỉ nhận diện tài khoản kết nối đó, không tự biết người dùng cuối. Ứng dụng cần truyền ngữ cảnh actor từ danh tính đã xác thực qua một kênh tin cậy. Cần hiểu rõ giới hạn: nếu mọi request đều dùng chung DB credential, DBMS không thể độc lập chứng minh actor do ứng dụng khai báo là người đã đăng nhập thật.

### 2.3. Thời điểm nào cần ghi?

Có thể cần phân biệt:

- **Event time:** thời điểm hành động nghiệp vụ xảy ra.
- **Recorded time:** thời điểm audit event được ghi vào kho log.
- **Effective time:** thời điểm thay đổi bắt đầu có hiệu lực trong nghiệp vụ.
- **Ingest time:** thời điểm sự kiện được hệ thống downstream nhận.

Các thời điểm này có thể khác nhau do queue, batch, đồng hồ hệ thống hoặc xử lý trễ. Dùng timestamp có timezone, đồng bộ đồng hồ máy chủ và ghi rõ ý nghĩa của từng trường. Không coi thứ tự timestamp từ nhiều máy là thứ tự tuyệt đối nếu hệ thống chưa có cơ chế đồng bộ hoặc sequence phù hợp.

### 2.4. Ghi before/after hay chỉ ghi delta?

Có hai cách phổ biến:

- **Snapshot:** lưu toàn bộ trạng thái trước và sau.
- **Delta:** lưu các trường thực sự thay đổi, kèm giá trị cũ và mới.

Snapshot dễ tái dựng phiên bản nhưng có thể sao chép nhiều dữ liệu nhạy cảm và làm bảng log lớn. Delta tiết kiệm hơn, nhưng cần biết schema và quy tắc diễn giải để dựng lại trạng thái. Với dữ liệu lớn hoặc nhạy cảm, nên chọn rõ cột cần theo dõi và loại trừ bí mật.

Không ghi mật khẩu, password hash nếu không có nhu cầu kiểm soát đặc biệt, token, khóa API, thông tin xác thực, dữ liệu thẻ thanh toán hoặc nội dung bí mật vào audit payload thông thường. Hash mật khẩu cũng là dữ liệu nhạy cảm và không cần xuất hiện trong change history.

## 3. Thiết kế bảng audit trail

### 3.1. Mô hình bảng sự kiện

Một bảng append-oriented có thể lưu mỗi hành động thành một hàng:

```sql
CREATE TABLE audit_events (
    event_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor_id       TEXT NOT NULL,
    actor_type     TEXT NOT NULL,
    action         TEXT NOT NULL,
    entity_type    TEXT NOT NULL,
    entity_id      TEXT NOT NULL,
    old_values     JSONB,
    new_values     JSONB,
    request_id     TEXT,
    source         TEXT,
    reason         TEXT,
    outcome        TEXT NOT NULL DEFAULT 'SUCCESS'
);
```

Đây là ví dụ theo PostgreSQL. Cú pháp identity, timestamp và JSON khác nhau theo DBMS. Nếu dùng nhiều hệ quản trị, cần ánh xạ kiểu dữ liệu và chức năng tương đương.

### 3.2. Chọn kiểu định danh phù hợp

`entity_id` có thể là text để chứa khóa của nhiều loại đối tượng, nhưng nếu hệ thống chỉ theo dõi một bảng thì dùng đúng kiểu khóa có thể tốt hơn cho kiểm tra và truy vấn. `event_id` có thể là số tăng hoặc UUID; lựa chọn phụ thuộc thứ tự, phân tán và yêu cầu tích hợp.

Không dùng một cột khóa chung để thay thế khóa ngoại thật mà không hiểu đánh đổi. Mô hình audit đa đối tượng thường không thể có một foreign key đơn giản tham chiếu tới nhiều bảng khác nhau; cần kiểm tra tính tồn tại ở tầng ứng dụng hoặc dùng các bảng audit riêng nếu ràng buộc tham chiếu là quan trọng.

### 3.3. Chỉ mục theo câu hỏi điều tra

Các truy vấn thường tìm:

- Toàn bộ lịch sử của một đối tượng.
- Mọi thao tác của một actor trong khoảng thời gian.
- Sự kiện gắn với một request/ticket.
- Sự kiện theo loại hành động hoặc kết quả.

Ví dụ chỉ mục:

```sql
CREATE INDEX idx_audit_entity_time
    ON audit_events (entity_type, entity_id, occurred_at DESC);

CREATE INDEX idx_audit_actor_time
    ON audit_events (actor_id, occurred_at DESC);

CREATE INDEX idx_audit_request
    ON audit_events (request_id);
```

Không tạo chỉ mục cho mọi trường. Mỗi index làm tăng dung lượng và chi phí ghi; hãy ưu tiên truy vấn điều tra và báo cáo thực tế.

### 3.4. Tách audit theo loại dữ liệu khi cần

Một bảng chung thuận tiện cho truy vấn xuyên đối tượng, nhưng có thể làm mất ràng buộc kiểu và tạo payload không đồng nhất. Bảng audit riêng cho `student_audit`, `payment_audit` hoặc `permission_audit` cho phép schema chặt hơn, quyền truy cập riêng và retention khác nhau.

Chọn cách tổ chức theo quy mô, tính nhạy cảm, yêu cầu truy vấn và chính sách lưu giữ. Không có một mô hình duy nhất phù hợp cho mọi hệ thống.

## 4. Ghi audit cùng transaction với thay đổi nghiệp vụ

Đây là một nguyên tắc quan trọng để tránh lịch sử nói rằng một thay đổi đã xảy ra trong khi dữ liệu nghiệp vụ thực tế chưa commit.

### 4.1. Vì sao cần cùng transaction?

Giả sử ứng dụng cập nhật email học viên rồi ghi audit event bằng hai thao tác độc lập:

1. Cập nhật bảng `students`.
2. Ghi bảng `audit_events`.

Nếu bước 1 commit nhưng bước 2 thất bại, dữ liệu đã đổi mà không có lịch sử tương ứng. Nếu audit ghi trước nhưng cập nhật thất bại, log có thể mô tả một thay đổi chưa bao giờ xảy ra.

Khi hai thao tác thuộc cùng transaction, DBMS commit hoặc rollback cả hai như một đơn vị.

```mermaid
flowchart TD
    A["BEGIN"]
    B["UPDATE dữ liệu nghiệp vụ"]
    C["INSERT audit event"]
    D{"Cả hai thao tác thành công?"}
    E["COMMIT"]
    F["ROLLBACK"]
    G["Trạng thái và audit cùng tồn tại"]
    H["Không lưu thay đổi hoặc audit dở dang"]
    A --> B --> C --> D
    D -->|Có| E --> G
    D -->|Không| F --> H
```

### 4.2. Ví dụ cập nhật và ghi audit trong PostgreSQL

```sql
BEGIN;

WITH changed AS (
    UPDATE students
    SET email = $1,
        updated_at = CURRENT_TIMESTAMP
    WHERE student_id = $2
    RETURNING student_id, email
)
INSERT INTO audit_events (
    actor_id,
    actor_type,
    action,
    entity_type,
    entity_id,
    new_values,
    request_id,
    source,
    reason
)
SELECT
    $3,
    'USER',
    'UPDATE',
    'STUDENT',
    changed.student_id::text,
    jsonb_build_object('email', changed.email),
    $4,
    'WEB',
    $5
FROM changed;

COMMIT;
```

Ví dụ trên cho thấy thao tác update và audit insert cùng transaction. Nó chỉ ghi giá trị mới; nếu cần giá trị cũ, có thể đọc và khóa hàng trước khi cập nhật, dùng trigger hoặc thiết kế câu lệnh phù hợp. Không nên đọc giá trị cũ ở một transaction khác rồi giả định nó vẫn đúng khi cập nhật.

Trong ứng dụng thực tế, nếu câu lệnh không tìm thấy hàng thì CTE `changed` không có dòng và không tạo audit event. Ứng dụng phải phân biệt “không tìm thấy đối tượng” với “đã cập nhật thành công”.

### 4.3. Transaction rollback thì audit cũng rollback

Nếu audit event nằm trong cùng transaction, khi transaction rollback, event đó cũng bị rollback. Đây là hành vi mong muốn đối với lịch sử **thay đổi dữ liệu đã commit**.

Nhưng một số hành động bảo mật cần ghi nhận dù thao tác nghiệp vụ thất bại, ví dụ đăng nhập sai, truy cập bị từ chối hoặc yêu cầu sửa dữ liệu bị hủy. Những sự kiện này không nên phụ thuộc vào transaction nghiệp vụ đã rollback. Có thể ghi qua security event pipeline hoặc transaction/connection độc lập có kiểm soát. Cần thiết kế để log lỗi không bị mất khi chính DBMS đang không khả dụng; hàng đợi bền vững hoặc hệ thống log chuyên dụng có thể phù hợp.

### 4.4. Ghi actor và request context

Nếu ứng dụng dùng chung DB account, có thể truyền actor đã xác thực trong transaction:

```sql
BEGIN;

SELECT set_config('app.actor_id', $1, true);
SELECT set_config('app.request_id', $2, true);

UPDATE students
SET email = $3
WHERE student_id = $4;

COMMIT;
```

Tham số thứ ba của `set_config` là `true` để giới hạn giá trị trong transaction hiện tại của PostgreSQL. Trigger có thể đọc context qua `current_setting('app.actor_id', true)`.

Đây là context do ứng dụng tin cậy thiết lập, không phải bằng chứng độc lập do DBMS xác minh. Không lấy actor trực tiếp từ trường request chưa xác thực. Nếu người dùng ứng dụng có thể tự gửi câu SQL tùy ý bằng cùng DB credential, họ có thể giả mạo session variable. Với yêu cầu bảo đảm cao, cân nhắc danh tính DB riêng, role tách biệt, service trung gian đáng tin cậy hoặc chữ ký/xác minh sự kiện ở tầng ngoài.

## 5. Ghi lịch sử ở tầng ứng dụng hay bằng trigger?

Hai lựa chọn có ưu và nhược điểm.

### 5.1. Ghi ở tầng ứng dụng

Ứng dụng biết ngữ cảnh nghiệp vụ phong phú:

- Actor đã xác thực.
- Request ID và nguồn giao diện.
- Lý do thay đổi, ticket và quy trình phê duyệt.
- Ý nghĩa nghiệp vụ của hành động.
- Dữ liệu nào được phép đưa vào log.

Ưu điểm là audit event có ngữ nghĩa tốt và dễ gắn với workflow. Nhược điểm là mọi đường ghi phải tuân thủ cùng quy tắc. Một script quản trị, batch job hoặc service khác có thể cập nhật bảng mà quên ghi audit nếu không có kiểm soát chung.

### 5.2. Ghi bằng database trigger

Trigger chạy khi thao tác trên bảng xảy ra, nên có thể ghi lịch sử ngay cả khi cập nhật đến từ nhiều ứng dụng hoặc câu SQL trực tiếp.

Ví dụ PostgreSQL minh họa trigger theo dõi thay đổi hàng:

```sql
CREATE OR REPLACE FUNCTION audit_student_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_old JSONB;
    v_new JSONB;
    v_actor TEXT;
    v_request TEXT;
    v_student_id TEXT;
BEGIN
    v_actor := nullif(current_setting('app.actor_id', true), '');
    v_request := nullif(current_setting('app.request_id', true), '');

    IF v_actor IS NULL THEN
        RAISE EXCEPTION 'Missing trusted audit actor context';
    END IF;

    IF TG_OP = 'INSERT' THEN
        v_new := to_jsonb(NEW);
        v_student_id := v_new ->> 'student_id';
    ELSIF TG_OP = 'UPDATE' THEN
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
        v_student_id := v_new ->> 'student_id';
    ELSIF TG_OP = 'DELETE' THEN
        v_old := to_jsonb(OLD);
        v_student_id := v_old ->> 'student_id';
    END IF;

    INSERT INTO audit_events (
        actor_id,
        actor_type,
        action,
        entity_type,
        entity_id,
        old_values,
        new_values,
        request_id,
        outcome
    )
    VALUES (
        v_actor,
        'USER',
        TG_OP,
        'STUDENT',
        v_student_id,
        v_old,
        v_new,
        v_request,
        'SUCCESS'
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_students_audit
AFTER INSERT OR UPDATE OR DELETE ON students
FOR EACH ROW
EXECUTE FUNCTION audit_student_change();
```

Đây là ví dụ minh họa theo PostgreSQL. Trong triển khai thực tế, cần loại trừ cột nhạy cảm trước khi tạo `old_values` và `new_values`, kiểm tra quyền của trigger, chính sách actor cho job nền và hành vi với bulk update. Nếu trigger ghi toàn bộ hàng, nó có thể sao chép dữ liệu nhạy cảm hoặc tạo log lớn.

### 5.3. So sánh hai cách

| Tiêu chí | Tầng ứng dụng | Trigger DBMS |
|---|---|---|
| Ngữ cảnh nghiệp vụ | Phong phú, dễ ghi reason/request | Cần truyền context từ ứng dụng |
| Bao phủ nhiều đường ghi | Cần quy định chung và kiểm soát mọi caller | Bao phủ thao tác trên bảng được gắn trigger |
| Phụ thuộc DBMS | Thường ít hơn | Phụ thuộc cú pháp và trigger engine |
| Hiệu năng | Có thể tối ưu theo luồng nghiệp vụ | Tăng công việc trong transaction ghi |
| Bỏ sót audit | Có thể xảy ra nếu caller quên | Khó bỏ qua trong thao tác thông thường, nhưng đặc quyền cao vẫn có thể bypass |
| Bảo trì | Logic audit nằm trong code | Logic audit nằm gần schema và cần quản trị migration |
| Ngữ nghĩa thay đổi | Dễ ghi hành động nghiệp vụ | Trigger thường thấy INSERT/UPDATE/DELETE vật lý |

Có thể kết hợp: ứng dụng ghi sự kiện nghiệp vụ có ngữ nghĩa; trigger ghi thay đổi hàng quan trọng để bao phủ các đường ghi khác. Cần tránh ghi trùng sự kiện hoặc không biết sự kiện nào là nguồn chuẩn.

## 6. Lưu phiên bản dữ liệu theo thời gian

### 6.1. Bảng lịch sử với valid_from và valid_to

Một thiết kế đơn giản có thể giữ bảng hiện tại và bảng lịch sử:

```sql
CREATE TABLE student_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    changed_by TEXT,
    change_reason TEXT,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Mỗi phiên bản có khoảng hiệu lực từ `valid_from` tới `valid_to`. Quy ước khoảng thường dùng là nửa mở: `[valid_from, valid_to)`. Phiên bản hiện hành có `valid_to IS NULL`.

### 6.2. Truy vấn trạng thái tại một thời điểm

```sql
SELECT student_id, email, status
FROM student_history
WHERE student_id = $1
  AND valid_from <= $2
  AND (valid_to > $2 OR valid_to IS NULL);
```

Điều kiện trên tìm phiên bản có hiệu lực tại thời điểm được truyền. Cần bảo đảm không có hai phiên bản cùng đối tượng chồng lấn khoảng thời gian. Có thể thực thi bằng exclusion constraint trong PostgreSQL hoặc logic/ràng buộc tương ứng ở DBMS khác.

### 6.3. Cập nhật phiên bản trong cùng transaction

Khi thay đổi một học viên, quy trình thường là:

1. Khóa hàng hiện tại hoặc dùng cơ chế concurrency phù hợp.
2. Đóng khoảng hiệu lực của phiên bản cũ bằng cách đặt `valid_to`.
3. Tạo phiên bản mới với `valid_from`.
4. Cập nhật bảng hiện tại nếu thiết kế có bảng current riêng.
5. Commit cả thay đổi và history cùng transaction.

Nếu nhiều transaction cập nhật cùng đối tượng, cần xử lý khóa hoặc optimistic concurrency để không tạo khoảng trùng hay mất phiên bản. Một cột version hoặc concurrency token có thể giúp phát hiện cập nhật dựa trên dữ liệu cũ.

### 6.4. Audit event và temporal history khác nhau

| Audit event | Version history |
|---|---|
| Ghi hành động và ngữ cảnh | Ghi trạng thái theo khoảng thời gian |
| Có actor, source, reason, request | Có valid_from, valid_to, dữ liệu phiên bản |
| Có thể ghi hành động bị từ chối hoặc thất bại | Thường phản ánh phiên bản đã tồn tại/được commit |
| Không nhất thiết lưu đủ dữ liệu để tái dựng hàng | Nhắm tới truy vấn trạng thái tại một thời điểm |
| Phù hợp điều tra ai đã làm gì | Phù hợp trả lời dữ liệu đã có giá trị nào lúc đó |

Một hệ thống có thể cần cả hai. Temporal history không tự ghi nhận ai đã xem dữ liệu; audit event không tự bảo đảm tái dựng chính xác mọi trạng thái nếu payload chỉ ghi vài trường.

## 7. CDC và event sourcing có vai trò gì?

### 7.1. Change Data Capture (CDC)

CDC đọc thay đổi từ transaction log hoặc cơ chế của DBMS rồi phát sự kiện sang hệ thống khác, ví dụ kho dữ liệu, search index hoặc message broker.

CDC phù hợp khi cần:

- Đồng bộ dữ liệu giữa hệ thống.
- Cập nhật báo cáo gần thời gian thực.
- Xây dựng pipeline dữ liệu.
- Theo dõi insert/update/delete ở mức database.

CDC có thể cung cấp before/after hoặc chỉ một phần thông tin tùy connector và cấu hình. Nó thường không tự biết lý do nghiệp vụ, người dùng cuối hoặc ticket phê duyệt. Nếu cần actor/reason, phải đưa ngữ cảnh đó vào dữ liệu nguồn hoặc event nghiệp vụ.

### 7.2. Event sourcing

Trong event sourcing, sự kiện nghiệp vụ là nguồn dữ liệu chính. Trạng thái hiện tại được dựng từ chuỗi sự kiện như `StudentRegistered`, `EmailChanged`, `EnrollmentCancelled`.

Đây là kiến trúc khác với việc chỉ thêm một bảng audit vào ứng dụng CRUD hiện có. Event sourcing đòi hỏi quản lý schema event, thứ tự, idempotency, replay, snapshot, sửa lỗi sự kiện và khả năng tương thích phiên bản. Không nên chuyển sang event sourcing chỉ vì muốn có audit trail.

### 7.3. Chọn cơ chế theo mục tiêu

| Nhu cầu | Cơ chế thường phù hợp |
|---|---|
| Biết ai sửa trường nào và vì sao | Audit trail ở tầng nghiệp vụ |
| Xem trạng thái bản ghi tại ngày trước | Temporal/version history |
| Đẩy thay đổi sang kho dữ liệu | CDC |
| Lưu sự kiện nghiệp vụ làm nguồn chân lý | Event sourcing |
| Điều tra lỗi ứng dụng và request | Application log + correlation ID |
| Phục hồi sau crash DBMS | WAL/redo/transaction log + backup |

## 8. Bảo đảm tính toàn vẹn và độ tin cậy của audit trail

Một bảng audit không tự động trở thành bằng chứng đáng tin. Cần kiểm soát ai có thể ghi, đọc, sửa, xóa và thay đổi cơ chế ghi log.

### 8.1. Append-only theo nguyên tắc

Đối với audit event đã ghi, ứng dụng runtime thông thường chỉ nên có quyền INSERT và SELECT cần thiết, không có quyền UPDATE/DELETE:

```sql
REVOKE UPDATE, DELETE, TRUNCATE
ON audit_events
FROM app_runtime;

GRANT INSERT
ON audit_events
TO app_runtime;

GRANT SELECT
ON audit_events
TO audit_reader;
```

Đây là ví dụ quyền theo PostgreSQL; cần cấu hình owner, schema, sequence và quyền thực tế theo môi trường. Chủ sở hữu bảng hoặc superuser vẫn có thể thay đổi cấu trúc/quyền và có cách can thiệp sâu hơn. Do đó, append-only ở mức ứng dụng không đồng nghĩa bất biến tuyệt đối trước DBA hoặc quản trị hạ tầng.

### 8.2. Tách vai trò

Có thể phân chia:

- **Application runtime:** ghi sự kiện theo API được phép, không sửa/xóa lịch sử.
- **Audit reader:** đọc và truy vấn lịch sử theo phạm vi công việc.
- **Security auditor:** điều tra sự kiện bảo mật, có quyền rộng hơn nhưng được kiểm soát.
- **Database administrator:** quản trị hệ thống, quyền cao, thao tác nhạy cảm phải được ghi nhận ở lớp độc lập.
- **Retention service:** xóa/archive theo chính sách đã phê duyệt, có log riêng và kiểm soát hai người nếu cần.

Không dùng một tài khoản chung có quyền đọc, sửa, xóa toàn bộ audit data cho mọi thành phần.

### 8.3. Bản sao ngoài DBMS và lưu trữ bất biến

Nếu kẻ có quyền quản trị DBMS có thể xóa cả dữ liệu nghiệp vụ lẫn audit table, hãy chuyển bản sao sự kiện tới hệ thống độc lập:

- Log collector hoặc SIEM.
- Object storage có retention lock/WORM.
- Kho log riêng với credential và quyền tách biệt.
- Backup mã hóa, có kiểm tra tính toàn vẹn và quyền xóa riêng.

Bản sao ngoài hệ thống giúp phát hiện hoặc hạn chế sửa đổi tại nguồn. Nó vẫn cần kiểm soát quyền, retention, khả năng truy xuất và quy trình khôi phục.

### 8.4. Hash chain và phát hiện sửa đổi

Một số hệ thống tính hash liên kết sự kiện trước với sự kiện sau:

```text
event_hash = HASH(previous_hash || canonical_event_payload)
```

Nếu nội dung một event cũ bị sửa, hash của chuỗi phía sau không còn khớp. Cách này có thể giúp phát hiện sửa đổi, nhưng chỉ hữu ích khi:

- Payload được chuẩn hóa trước khi hash.
- Khóa hoặc checkpoint hash được bảo vệ riêng.
- Có cơ chế xử lý sự kiện đến trễ và ghi đồng thời.
- Hash định kỳ được xuất tới nơi độc lập.
- Quy trình xác minh được thực hiện và cảnh báo khi sai lệch.

Hash chain không ngăn người có quyền cao viết lại toàn bộ chuỗi nếu họ cũng kiểm soát khóa và checkpoint. Vì vậy, không gọi nó là “không thể sửa”; đây là cơ chế phát hiện can thiệp trong một threat model cụ thể.

## 9. Quyền riêng tư và dữ liệu nhạy cảm trong lịch sử

Lịch sử có thể nhạy cảm hơn bảng hiện tại vì nó giữ nhiều giá trị cũ, kể cả thông tin đã được cập nhật hoặc ẩn khỏi giao diện.

### 9.1. Chỉ ghi điều cần thiết

Trước khi lưu before/after, hỏi:

- Trường này có cần để giải thích thay đổi không?
- Có thể ghi tên trường và trạng thái thay vì giá trị đầy đủ không?
- Có thể che/mask một phần không?
- Có cần lưu dữ liệu cá nhân cũ trong toàn bộ thời hạn không?
- Có thể dùng mã tham chiếu thay cho payload không?

Không ghi password, token, session cookie, secret, private key hoặc dữ liệu xác thực vào audit log. Với dữ liệu thanh toán hoặc sức khỏe, áp dụng chính sách chuyên biệt và quyền truy cập hạn chế.

### 9.2. Retention và xóa theo chính sách

Chính sách retention cần xác định:

- Loại sự kiện nào phải giữ.
- Thời hạn lưu ở hệ thống nóng.
- Thời hạn archive.
- Cách xử lý legal hold hoặc điều tra đang mở.
- Ai phê duyệt xóa.
- Cách chứng minh dữ liệu đã được xóa hoặc hết hạn.
- Ảnh hưởng của backup và replica tới thời điểm dữ liệu thực sự bị loại bỏ.

Không có một thời hạn chung cho mọi loại audit. Thời hạn cần theo mục đích, hợp đồng, quy định áp dụng và đánh giá pháp lý của tổ chức.

### 9.3. Quyền đọc audit cũng cần kiểm soát

Audit log có thể chứa địa chỉ IP, email cũ, người phê duyệt, thông tin khách hàng và chi tiết hành động quản trị. Giới hạn quyền theo vai trò, ghi lại truy cập vào audit log khi cần và tránh đưa payload đầy đủ vào dashboard phổ thông.

### 9.4. Xóa dữ liệu cá nhân và lịch sử

Yêu cầu xóa dữ liệu cá nhân có thể xung đột với nhu cầu lưu bằng chứng. Không tự quyết định giữ mọi dữ liệu mãi mãi hoặc xóa mọi lịch sử ngay lập tức. Phải có quy trình xác định căn cứ lưu giữ, phạm vi cần giữ, khả năng ẩn danh hóa/pseudonymization và xử lý bản sao lưu theo chính sách áp dụng.

## 10. Hiệu năng và quy mô của bảng lịch sử

Audit data thường tăng nhanh, đặc biệt khi ghi mọi cập nhật hoặc truy cập.

### 10.1. Tác động lên transaction ghi

Mỗi audit insert thêm I/O, WAL/redo, index maintenance và có thể tăng lock duration. Trigger chạy đồng bộ trong transaction cũng làm thao tác nghiệp vụ chậm hơn. Đo chi phí ghi và kiểm tra xem audit insert có trở thành bottleneck không.

Không nên bỏ audit trong lúc tải cao một cách âm thầm. Nếu cần bất đồng bộ, dùng outbox hoặc queue bền vững và xác định rõ khoảng thời gian mà sự kiện chưa được chuyển tới kho audit trung tâm.

### 10.2. Partition theo thời gian

Với bảng lớn, partition theo tháng hoặc quý có thể giúp quản lý retention và truy vấn theo khoảng thời gian:

```text
audit_events
├── audit_events_2026_10
├── audit_events_2026_11
├── audit_events_2026_12
└── audit_events_2027_01
```

Partitioning là tính năng phụ thuộc DBMS. Cần thiết kế khóa chính/unique constraint phù hợp với partition key, index trên từng partition và kế hoạch tạo partition tương lai. Không chia partition quá nhỏ nếu không có lợi ích rõ ràng.

### 10.3. Archive và truy vấn lịch sử cũ

Dữ liệu thường dùng có thể ở database nóng; sự kiện cũ chuyển sang kho archive có chi phí thấp hơn. Cần bảo đảm người điều tra có thể truy vấn archive theo quy trình, kiểm tra toàn vẹn và hiểu độ trễ khôi phục.

Đừng xóa partition cũ chỉ vì đã tới tháng mới. Trước khi xóa, kiểm tra retention, legal hold, backup, bản sao downstream và quy trình phê duyệt.

### 10.4. Index và JSON payload

Index JSON toàn bộ có thể tốn dung lượng. Nếu thường tìm theo actor, entity, action, time hoặc request ID, hãy lưu các trường này thành cột riêng và index theo truy vấn. Chỉ dùng JSON cho phần payload linh hoạt; không đẩy mọi điều kiện tìm kiếm vào JSON nếu cần truy vấn thường xuyên.

## 11. Truy vấn để điều tra và tái dựng lịch sử

### 11.1. Xem toàn bộ lịch sử của một đối tượng

```sql
SELECT
    occurred_at,
    actor_id,
    action,
    old_values,
    new_values,
    request_id,
    reason
FROM audit_events
WHERE entity_type = 'STUDENT'
  AND entity_id = $1
ORDER BY occurred_at, event_id;
```

Thứ tự dùng thêm `event_id` để tạo thứ tự ổn định khi nhiều event có cùng timestamp. Nếu cần thứ tự nhân quả xuyên nhiều dịch vụ, correlation ID hoặc sequence nghiệp vụ có thể cần thiết; timestamp đơn thuần không chứng minh quan hệ nhân quả.

### 11.2. Xem hoạt động của một actor

```sql
SELECT occurred_at, action, entity_type, entity_id, request_id
FROM audit_events
WHERE actor_id = $1
  AND occurred_at >= $2
  AND occurred_at < $3
ORDER BY occurred_at DESC;
```

Truy vấn này có thể phục vụ rà soát hoạt động trong một khoảng thời gian. Cần phân quyền chặt vì nó có thể tổng hợp hành vi của một người dùng hoặc nhân viên.

### 11.3. Tìm sự kiện theo request

```sql
SELECT occurred_at, actor_id, action, entity_type, entity_id, outcome
FROM audit_events
WHERE request_id = $1
ORDER BY occurred_at, event_id;
```

Một request có thể tạo nhiều sự kiện trong nhiều dịch vụ. Dùng correlation ID thống nhất giúp nối log ứng dụng, audit event và trace phân tán. Không dùng request ID làm bằng chứng duy nhất về actor hoặc thứ tự transaction.

### 11.4. Phát hiện thay đổi bất thường

Có thể tạo báo cáo cho:

- Một actor cập nhật số lượng lớn bản ghi trong thời gian ngắn.
- Thao tác xóa hoặc xuất dữ liệu ngoài giờ.
- Thay đổi role/quyền truy cập.
- Nhiều lần thất bại hoặc bị từ chối.
- Thay đổi các trường nhạy cảm mà không có ticket hoặc reason.

Các quy tắc phát hiện phải tính đến tác vụ batch và hoạt động vận hành hợp lệ để giảm cảnh báo sai. Cần có người chịu trách nhiệm xử lý cảnh báo, không chỉ lưu log.

## 12. Những khác biệt theo DBMS

Các hệ quản trị cung cấp tính năng và cú pháp khác nhau. Hãy kiểm tra phiên bản và cấu hình đang dùng.

| DBMS | Cơ chế có thể dùng | Điểm cần chú ý |
|---|---|---|
| **PostgreSQL** | Trigger, bảng audit, WAL/CDC, extension audit | Session context cần được ứng dụng thiết lập; WAL không tự cung cấp đầy đủ actor nghiệp vụ |
| **MySQL** | Trigger, history table, binary log/CDC, audit plugin tùy bản phân phối | Engine, binlog format và plugin ảnh hưởng cách thu thập |
| **SQL Server** | Temporal tables, Change Data Capture, Change Tracking, SQL Server Audit, trigger | Các cơ chế có mục tiêu khác nhau; không đồng nhất Change Tracking với audit |
| **Oracle Database** | Flashback/Flashback Data Archive, Unified Auditing, redo-based capture | Cần hiểu retention, quyền và tính năng theo edition/cấu hình |
| **SQLite** | Trigger và bảng history do ứng dụng quản lý | Không có bộ tính năng audit tập trung như DBMS máy chủ; file và quyền hệ điều hành rất quan trọng |

### 12.1. PostgreSQL

Có thể dùng trigger để ghi OLD/NEW vào bảng audit, hoặc ứng dụng ghi event trong cùng transaction. PostgreSQL WAL phục vụ phục hồi và có thể là nguồn cho logical decoding/CDC, nhưng WAL không tự mang đầy đủ ngữ cảnh như người dùng cuối hoặc lý do nghiệp vụ.

### 12.2. MySQL

Trigger có thể ghi history table; binary log hỗ trợ replication và CDC. Binary log ghi thay đổi ở cấp database theo cấu hình, không tự thay thế audit trail nghiệp vụ. Cần xem binlog_format, storage engine và công cụ downstream.

### 12.3. SQL Server

Temporal table tự quản lý phiên bản hàng theo thời gian cho một số trường hợp truy vấn lịch sử. Change Data Capture ghi thay đổi để tiêu thụ downstream; Change Tracking chỉ cung cấp thông tin thay đổi ở mức nhẹ hơn, không phải bản sao đầy đủ mọi giá trị cũ/mới. SQL Server Audit ghi sự kiện audit theo phạm vi được cấu hình. Chọn đúng tính năng theo mục tiêu.

### 12.4. Oracle Database

Oracle cung cấp các tính năng như Flashback và Unified Auditing. Flashback có thể hỗ trợ xem/khôi phục trạng thái lịch sử theo cấu hình và retention; Unified Auditing ghi các hành động được cấu hình để kiểm toán. Không mặc định rằng mọi edition hoặc mọi cấu hình đều có cùng tính năng.

### 12.5. SQLite

SQLite có thể dùng trigger để ghi history vào bảng khác trong cùng database file. Do database thường là file cục bộ, bảo vệ audit còn phụ thuộc quyền truy cập file, backup, mã hóa và cách ứng dụng phân phối file. Nếu người dùng có thể sửa trực tiếp file, trigger không phải ranh giới bảo mật đủ mạnh.

## 13. Các tình huống khó cần thiết kế rõ

### 13.1. Cập nhật hàng loạt

Một lệnh UPDATE có thể thay đổi hàng nghìn bản ghi. Trigger FOR EACH ROW ghi một event mỗi hàng, trong khi ứng dụng có thể chỉ ghi một event tổng hợp cho cả batch.

Cần quyết định yêu cầu là:

- Truy vết từng đối tượng bị thay đổi.
- Ghi một event batch với số lượng, điều kiện và danh sách ID tham chiếu.
- Kết hợp event batch với history từng hàng.

Nếu chỉ ghi “đã chạy UPDATE 5.000 hàng”, điều tra có thể không biết bản ghi nào đổi. Nếu lưu toàn bộ payload từng hàng, log có thể rất lớn. Cần cân bằng theo nhu cầu.

### 13.2. Xóa dữ liệu

Khi xóa cứng, dữ liệu hiện tại biến mất. Nếu cần truy vết, audit event hoặc history phải được ghi trước/đồng thời với DELETE. Soft delete (deleted_at, deleted_by) có thể giúp vận hành nhưng không thay thế audit trail nếu cần biết toàn bộ hành động và lý do.

### 13.3. Thay đổi do migration hoặc quản trị

Không phải mọi thay đổi đều đến từ người dùng cuối. Migration, sửa dữ liệu khẩn cấp, import và job định kỳ cần actor/service riêng, lý do, mã change request và phạm vi. Không gán các thao tác này cho một người dùng giả định.

### 13.4. Thay đổi schema

Audit dữ liệu hàng không nhất thiết ghi nhận mọi thay đổi DDL. Nếu cần theo dõi tạo/xóa bảng, thay quyền, thay function hoặc cấu hình bảo mật, dùng cơ chế audit DDL/database audit tương ứng. Ghi rõ phạm vi: DML audit và DDL audit là hai loại khác nhau.

### 13.5. Thao tác đọc và xuất dữ liệu

Một số chính sách yêu cầu ghi nhận truy cập hoặc export dữ liệu nhạy cảm, không chỉ thay đổi. Khi đó, audit event có thể ghi READ, EXPORT, DOWNLOAD hoặc ACCESS_DENIED, nhưng cần chọn đúng phạm vi. Ghi mọi SELECT trên mọi bảng có thể tạo lượng log rất lớn; hãy tập trung vào dữ liệu và hành động mà chính sách yêu cầu.

### 13.6. Giao dịch commit không rõ kết quả

Nếu client mất kết nối trong lúc commit, ứng dụng có thể không biết transaction đã commit hay chưa. Không nên tự ghi một audit event thành công ở một transaction khác rồi mặc định nghiệp vụ đã thành công. Dùng idempotency key, tra cứu trạng thái hoặc một thiết kế outbox nhất quán để xác định kết quả.

## 14. Quy trình điều tra một thay đổi dữ liệu

Khi có báo cáo dữ liệu bị sửa sai, một quy trình có thể gồm:

1. Xác định đối tượng, khóa và khoảng thời gian liên quan.
2. Lấy lịch sử phiên bản hoặc audit event của đối tượng.
3. Tìm actor, actor type, source, request ID và reason.
4. Tra correlation ID trong application log và distributed trace.
5. Kiểm tra các thay đổi cùng transaction hoặc cùng batch.
6. Đối chiếu trạng thái hiện tại với phiên bản trước và dữ liệu nguồn.
7. Xác định thao tác là người dùng, service, migration hay job nền.
8. Kiểm tra quyền của actor tại thời điểm sự kiện nếu dữ liệu đó có lưu.
9. Đánh giá có sự kiện thiếu, trùng, đến trễ hoặc bị sửa/xóa không.
10. Ghi lại kết luận, bằng chứng, người phê duyệt và hành động khắc phục.

Không sửa trực tiếp audit record để “làm sạch” lịch sử điều tra. Nếu phát hiện log sai, hãy tạo sự kiện điều chỉnh hoặc ghi nhận kết quả điều tra theo quy trình, giữ lại dấu vết của bản ghi ban đầu.

## 15. Kiểm thử hệ thống lưu lịch sử

Một thiết kế audit cần kiểm thử cả tính đúng, độ đầy đủ và khả năng bảo vệ.

| Kiểm thử | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Insert | Tạo một đối tượng | Có event CREATE với actor và entity đúng |
| Update | Thay đổi một trường | Có before/after hoặc delta đúng |
| Delete | Xóa đối tượng | Có event DELETE và định danh đối tượng |
| Rollback | Ghi dữ liệu rồi cố ý rollback | Không có audit event thành công của thay đổi chưa commit |
| Missing actor | Thực hiện thay đổi thiếu actor context | Bị từ chối hoặc được ghi rõ là SYSTEM theo chính sách |
| Concurrent update | Hai transaction sửa cùng đối tượng | History không bị mất hoặc chồng lấn phiên bản |
| Bulk update | Cập nhật nhiều hàng | Số lượng và phạm vi event đúng chính sách |
| Sensitive fields | Thay đổi trường bí mật | Audit không lưu bí mật ngoài dự định |
| Permission | Runtime cố UPDATE/DELETE audit | Bị từ chối |
| Retention | Chạy quy trình hết hạn trên dữ liệu thử | Chỉ dữ liệu đủ điều kiện mới được archive/xóa |
| Restore | Khôi phục backup và audit data | Liên kết và thứ tự truy vết vẫn dùng được |
| Tamper check | Sửa payload thử nghiệm | Cơ chế integrity phát hiện nếu được cấu hình |

### 15.1. Kiểm thử đầy đủ đường ghi

Nếu có nhiều đường ghi như API, worker, import, script quản trị và trigger, phải kiểm tra từng đường. Một bài test CRUD duy nhất không chứng minh mọi nguồn đều được audit.

### 15.2. Đối soát số lượng

Với bảng nghiệp vụ quan trọng, có thể đối chiếu số thay đổi thành công với số event audit theo cùng khoảng thời gian, loại hành động và nguồn. Chênh lệch có thể do retry, batch, trigger bị disable, transaction rollback hoặc event đến trễ; cần điều tra thay vì tự coi mọi chênh lệch là lỗi.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Giữ giá trị hiện tại là đủ.” | Không thể biết giá trị cũ, actor và lý do nếu không lưu lịch sử. |
| “Application log và audit trail là một.” | Application log mô tả xử lý kỹ thuật; audit trail cần ngữ nghĩa hành động và bằng chứng. |
| “WAL/binlog tự cho biết người dùng cuối.” | Log DBMS chủ yếu ghi thay đổi ở cấp database; actor nghiệp vụ có thể không có. |
| “Trigger tự động bảo đảm audit không thể bị sửa.” | Người có đặc quyền cao có thể thay trigger, quyền hoặc bảng; cần bản sao độc lập và kiểm soát DBA. |
| “Chỉ cần lưu JSON before/after của cả hàng.” | Có thể sao chép bí mật và dữ liệu cá nhân; cần chọn trường, mask và retention. |
| “Audit phải luôn commit ngay cả khi transaction nghiệp vụ rollback.” | Lịch sử thay đổi đã commit thường nên cùng transaction; sự kiện thất bại/bị từ chối cần luồng bảo mật riêng. |
| “Timestamp xác định chắc chắn thứ tự giữa mọi máy.” | Đồng hồ lệch và event đến trễ; cần sequence, transaction/request correlation hoặc cơ chế nhân quả khi cần. |
| “CDC là audit trail hoàn chỉnh.” | CDC thường thiếu actor/reason và ngữ nghĩa nghiệp vụ. |
| “Temporal table ghi lại ai đã sửa.” | Temporal history chủ yếu lưu phiên bản và thời gian; actor cần cơ chế bổ sung. |
| “Event sourcing chỉ là bảng audit.” | Event sourcing dùng domain event làm nguồn trạng thái chính và có yêu cầu kiến trúc riêng. |
| “Append-only nghĩa DBA không thể xóa.” | Quyền runtime có thể bị giới hạn, nhưng đặc quyền quản trị vẫn cần kiểm soát và bản sao độc lập. |
| “Hash chain làm log không thể bị giả mạo.” | Hash chain hỗ trợ phát hiện sửa đổi khi khóa/checkpoint được bảo vệ; không loại bỏ mọi threat. |
| “Giữ audit mãi mãi an toàn hơn.” | Lưu quá lâu làm tăng rủi ro quyền riêng tư, chi phí và phạm vi lộ lọt. |
| “Chỉ cần audit UPDATE.” | Tùy yêu cầu có thể cần CREATE, DELETE, quyền truy cập, export, denied action và DDL. |

## 17. Checklist thiết kế audit trail

Trước khi phát hành:

- [ ] Mục đích truy vết và loại hành động cần ghi đã được xác định.
- [ ] Actor, actor type, entity, action và timestamp có định nghĩa rõ.
- [ ] Request/correlation ID được truyền xuyên các lớp liên quan.
- [ ] Danh tính actor đến từ nguồn đã xác thực, không tin trường client tùy ý.
- [ ] Giá trị before/after chỉ chứa trường thực sự cần thiết.
- [ ] Mật khẩu, token, secret và dữ liệu nhạy cảm được loại trừ hoặc bảo vệ riêng.
- [ ] Thay đổi nghiệp vụ và audit event được ghi cùng transaction khi cần tính nhất quán.
- [ ] Sự kiện thất bại/bị từ chối có luồng ghi riêng phù hợp.
- [ ] Đã xác định dùng application audit, trigger, temporal history, CDC hay kết hợp.
- [ ] Runtime không có quyền sửa/xóa audit event ngoài chính sách.
- [ ] Quyền đọc audit được giới hạn và có theo dõi.
- [ ] Có bản sao độc lập hoặc cơ chế phát hiện can thiệp theo threat model.
- [ ] Retention, archive, legal hold và xóa dữ liệu được định nghĩa.
- [ ] Index và partition phù hợp truy vấn, quy mô và retention.
- [ ] Đã kiểm thử rollback, concurrent update, bulk change và mọi đường ghi.
- [ ] Có quy trình điều tra, đối soát và khắc phục.
- [ ] Backup/restore bao gồm dữ liệu lịch sử và được kiểm thử.

## 18. Bài tập tự kiểm tra

**Câu 1.** Phân biệt change history và audit trail.

**Câu 2.** Vì sao chỉ lưu giá trị hiện tại của email không đủ để điều tra một thay đổi?

**Câu 3.** Nêu ít nhất sáu trường thông tin hữu ích của một audit event.

**Câu 4.** Actor do DBMS nhìn thấy có luôn là người dùng cuối không? Giải thích.

**Câu 5.** Phân biệt event time, recorded time và effective time.

**Câu 6.** So sánh snapshot và delta khi lưu before/after.

**Câu 7.** Vì sao update nghiệp vụ và audit insert thường nên nằm trong cùng transaction?

**Câu 8.** Khi transaction rollback, audit event cùng transaction sẽ ra sao? Khi nào cần luồng log riêng?

**Câu 9.** So sánh ghi audit ở tầng ứng dụng và bằng trigger.

**Câu 10.** Temporal/version history giúp trả lời câu hỏi nào mà audit event có thể không trả lời trực tiếp?

**Câu 11.** CDC khác audit trail ở mục tiêu và ngữ cảnh như thế nào?

**Câu 12.** Event sourcing có phải chỉ là thêm bảng audit vào ứng dụng CRUD không?

**Câu 13.** Vì sao quyền INSERT-only cho runtime chưa đủ để bảo vệ audit trước mọi quản trị viên?

**Câu 14.** Hash chain hỗ trợ phát hiện sửa đổi bằng cách nào? Vì sao không thể gọi nó là bất biến tuyệt đối?

**Câu 15.** Vì sao không nên ghi password, token hoặc toàn bộ payload vào audit log?

**Câu 16.** Khi bảng audit lớn, partition theo thời gian có thể giúp gì? Cần lưu ý điều gì?

**Câu 17.** Làm sao truy vết một thay đổi từ audit event sang application log của nhiều dịch vụ?

**Câu 18.** Nêu cách xử lý khi một batch cập nhật hàng nghìn hàng cần được audit.

**Câu 19.** Nếu client mất kết nối trong lúc commit, vì sao ứng dụng không nên tự kết luận audit và nghiệp vụ đã thành công?

**Câu 20.** Nêu ít nhất năm kiểm thử cần có cho một hệ thống audit trail.

### Đáp án gợi ý

1. Change history lưu các phiên bản/giá trị qua thời gian; audit trail ghi ai thực hiện hành động nào, trên đối tượng nào, khi nào và trong ngữ cảnh nào.
2. Giá trị hiện tại không chứa email cũ, actor, thời điểm, nguồn hoặc lý do thay đổi.
3. event_id, occurred_at, actor_id, actor_type, action, entity_type, entity_id, request_id, source, reason, outcome, old/new values.
4. Không. Nếu ứng dụng dùng một DB account chung, DBMS thường chỉ thấy account đó; ứng dụng phải truyền actor đã xác thực qua context tin cậy.
5. Event time là lúc hành động xảy ra; recorded time là lúc log được ghi; effective time là lúc thay đổi có hiệu lực nghiệp vụ.
6. Snapshot lưu toàn bộ trạng thái, dễ tái dựng nhưng tốn dung lượng và có thể sao chép dữ liệu nhạy cảm; delta chỉ lưu trường đổi, gọn hơn nhưng cần schema/quy tắc diễn giải.
7. Để không có trạng thái nghiệp vụ đã commit mà thiếu audit, hoặc audit ghi thành công cho thay đổi đã rollback.
8. Audit event cùng transaction cũng rollback; sự kiện thất bại/bị từ chối như đăng nhập sai cần luồng security log riêng.
9. Tầng ứng dụng có ngữ cảnh nghiệp vụ phong phú nhưng có thể bị bỏ sót ở đường ghi khác; trigger bao phủ DML trên bảng được gắn nhưng ít ngữ cảnh và phụ thuộc DBMS.
10. Trạng thái của một hàng tại một thời điểm hoặc khoảng hiệu lực cụ thể.
11. CDC chuyển thay đổi dữ liệu sang hệ thống khác; audit trail cần actor, reason và ý nghĩa hành động, những thứ CDC không nhất thiết có.
12. Không. Event sourcing dùng domain event làm nguồn trạng thái chính, cần replay, versioning, idempotency và quản lý schema event.
13. Owner/superuser có thể thay quyền, trigger hoặc bảng; cần tách vai trò, ghi nhận hoạt động DBA và bản sao ngoài DBMS.
14. Mỗi hash phụ thuộc hash trước và payload; sửa một event làm chuỗi không khớp. Nếu kẻ tấn công kiểm soát cả khóa/checkpoint, họ có thể viết lại chuỗi.
15. Vì audit log thường có phạm vi truy cập rộng và retention dài; ghi bí mật làm tăng hậu quả rò rỉ và không cần cho mục tiêu truy vết thông thường.
16. Partition giúp quản lý truy vấn theo thời gian, archive và retention; cần xem unique key, index, tạo partition tương lai và legal hold.
17. Dùng request/correlation ID thống nhất để tìm event trong audit store, application log và distributed trace; xác minh actor và thứ tự theo dữ liệu liên quan.
18. Chọn ghi từng hàng, một event batch kèm tham chiếu hoặc kết hợp batch event với row history; phải bảo đảm có thể xác định đúng phạm vi thay đổi.
19. Kết quả commit có thể không rõ khi kết nối mất; cần idempotency key hoặc tra cứu trạng thái trước khi lặp thao tác hay ghi kết luận.
20. Insert, update, delete, rollback, thiếu actor, concurrent update, bulk update, trường nhạy cảm, quyền runtime, retention, restore và kiểm tra tamper.

## Ghi nhớ

- **Change history** trả lời dữ liệu đã đổi từ đâu sang đâu; **audit trail** trả lời ai đã làm gì, khi nào, trên đối tượng nào và trong ngữ cảnh nào.
- Ghi actor đã xác thực, hành động, đối tượng, timestamp, request ID và reason theo mức cần thiết; không tin danh tính do client tùy ý khai báo.
- Ghi audit của thay đổi đã commit trong cùng transaction với dữ liệu nghiệp vụ; sự kiện thất bại hoặc bị từ chối cần luồng ghi phù hợp riêng.
- Application audit, trigger, temporal history, CDC và event sourcing có mục tiêu khác nhau; chọn theo câu hỏi cần trả lời.
- Bảo vệ audit bằng quyền tối thiểu, append-only cho runtime, bản sao độc lập, kiểm soát DBA và cơ chế phát hiện sửa đổi.
- Tối thiểu hóa dữ liệu nhạy cảm, quy định retention/archive và kiểm thử đầy đủ đường ghi, rollback, concurrency, restore và điều tra.
