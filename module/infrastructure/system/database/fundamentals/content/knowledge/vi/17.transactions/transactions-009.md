# Lỗi giữa giao dịch và trạng thái ứng dụng cần xử lý

Một ứng dụng bán hàng nhận yêu cầu thanh toán đơn 1001. Cơ sở dữ liệu cập nhật đơn sang `PAID` và `COMMIT` thành công, nhưng ngay sau đó kết nối mạng bị ngắt trước khi ứng dụng nhận được phản hồi. Trên màn hình, người dùng chỉ thấy timeout. Họ bấm “Thanh toán lại”; nếu hệ thống thực hiện một lần nữa mà không nhận diện yêu cầu cũ, khách có thể bị thu tiền hai lần.

Một tình huống khác: ứng dụng trừ tiền tài khoản A, câu lệnh tiếp theo cộng tiền cho B gặp lỗi, nhưng mã xử lý lỗi vẫn trả về “thành công”. Hoặc PostgreSQL đã đánh dấu giao dịch bị lỗi, nhưng ứng dụng tiếp tục gửi câu SQL khác trên cùng giao dịch và chỉ nhận thêm lỗi.

Những tình huống này cho thấy **giao dịch cơ sở dữ liệu và trạng thái ứng dụng là hai phần liên quan nhưng không đồng nhất**. Cơ sở dữ liệu quản lý trạng thái transaction và kết quả commit; ứng dụng quản lý yêu cầu, phản hồi, giao diện, retry và tương tác với dịch vụ ngoài. Khi lỗi xảy ra giữa các bước, hệ thống phải xác định **điều gì đã thực sự được chốt, điều gì chưa biết, và thao tác tiếp theo có an toàn hay không**.

Bài thuộc chương **Giao dịch** của module **DATABASE_FUNDAMENTALS**. Nội dung tập trung vào xử lý lỗi ở ranh giới transaction–application, ví dụ SQL PostgreSQL, trạng thái ứng dụng, idempotency, retry, outbox, connection pool và đối soát. Các ví dụ là mô hình học tập; hệ thống thanh toán hoặc tài chính thực tế còn cần kiểm soát bảo mật, sổ cái, quy định và kiểm thử chuyên sâu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái của **transaction trong RDBMS** với trạng thái nghiệp vụ mà **ứng dụng** hiển thị và lưu trữ.
2. Phân loại lỗi xảy ra trước transaction, trong statement, khi commit, sau commit hoặc khi gọi dịch vụ bên ngoài.
3. Giải thích vì sao mất kết nối trong lúc `COMMIT` có thể khiến ứng dụng **không biết chắc kết quả**.
4. Dùng `COMMIT`, `ROLLBACK` và `SAVEPOINT` đúng cách; hiểu trạng thái transaction bị lỗi trong PostgreSQL.
5. Phân biệt lỗi nghiệp vụ, lỗi ràng buộc, lỗi có thể retry và lỗi có kết quả chưa xác định.
6. Thiết kế **idempotency key** để retry không tạo hiệu ứng nghiệp vụ lặp.
7. Xây dựng state machine cho yêu cầu và phản hồi, tránh báo thành công trước khi có xác nhận phù hợp.
8. Hiểu transactional outbox, consumer idempotent, saga và giới hạn của transaction khi có dịch vụ ngoài.
9. Quản lý timeout, hủy câu lệnh, connection pool, log và đối soát sau sự cố.

## 2. Hai loại trạng thái phải theo dõi

### 2.1. Trạng thái transaction ở cơ sở dữ liệu

Một transaction đi qua các giai đoạn logic:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Chưa bắt đầu | Chưa có transaction tường minh hoặc đang ở chế độ autocommit | Bắt đầu transaction hoặc chạy statement |
| Đang hoạt động | Các câu lệnh đang được thực hiện trong transaction | Tiếp tục thao tác, commit hoặc rollback |
| Bị lỗi | Một statement gặp lỗi khiến transaction không thể tiếp tục theo cách bình thường | Rollback toàn bộ hoặc rollback tới savepoint hợp lệ |
| Đã commit | Các thay đổi của transaction được chốt | Không thể rollback transaction ấy bằng lệnh SQL thông thường |
| Đã rollback | Các thay đổi chưa commit bị hủy | Bắt đầu transaction mới nếu cần |

Trong PostgreSQL, sau một lỗi statement xảy ra trong transaction tường minh, transaction thường chuyển sang trạng thái **failed/aborted**. Những statement tiếp theo sẽ bị từ chối với lỗi `25P02` cho tới khi ứng dụng thực hiện `ROLLBACK` hoặc `ROLLBACK TO SAVEPOINT` phù hợp.

Không phải mọi driver đều hiển thị trạng thái transaction giống nhau trong API. Ứng dụng cần tuân thủ hợp đồng của driver/framework, và không được suy luận rằng “đã gửi câu SQL tiếp theo” nghĩa là transaction vẫn hoạt động.

### 2.2. Trạng thái yêu cầu ở ứng dụng

Ứng dụng có một vòng đời riêng cho yêu cầu nghiệp vụ. Ví dụ:

```text
RECEIVED
   |
   v
VALIDATING
   |
   v
PROCESSING
   |
   +------> SUCCEEDED
   |
   +------> FAILED
   |
   +------> UNKNOWN / RECONCILIATION_REQUIRED
```

- `RECEIVED`: hệ thống đã nhận yêu cầu.
- `VALIDATING`: kiểm tra đầu vào, quyền và điều kiện nghiệp vụ.
- `PROCESSING`: đang thực hiện transaction hoặc chờ dịch vụ ngoài.
- `SUCCEEDED`: có bằng chứng đủ tin cậy rằng hiệu ứng cần thiết đã hoàn tất.
- `FAILED`: đã xác định thao tác thất bại và không tạo hiệu ứng thành công.
- `UNKNOWN`: ứng dụng chưa thể xác định thao tác đã được chốt hay chưa; cần truy vấn trạng thái hoặc đối soát.

`UNKNOWN` là trạng thái về **mức độ hiểu biết của ứng dụng**, không nhất thiết là trạng thái transaction trong database. Ví dụ, database có thể đã commit nhưng phản hồi bị mất; ứng dụng không nhận được bằng chứng nên tạm thời chỉ biết kết quả là chưa xác định.

### 2.3. Không đồng nhất transaction với request HTTP

Một request HTTP có thể:

- Chạy nhiều transaction độc lập.
- Thực hiện một transaction gồm nhiều statement.
- Gọi một dịch vụ ngoài sau khi transaction đã commit.
- Bị timeout ở phía client trong khi server vẫn đang xử lý.
- Được gửi lại do người dùng bấm nút lần nữa hoặc do proxy retry.

Vì vậy, “request kết thúc” không tự động có nghĩa transaction đã rollback; “transaction commit” cũng không có nghĩa mọi bước bên ngoài đã hoàn tất.

## 3. Các điểm có thể xảy ra lỗi

Xem quy trình đơn giản:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng
    participant DB as PostgreSQL
    U->>A: Gửi yêu cầu thanh toán
    A->>DB: BEGIN
    A->>DB: Kiểm tra và cập nhật đơn
    A->>DB: COMMIT
    DB-->>A: Xác nhận commit
    A-->>U: Trả kết quả
```

Lỗi có thể xuất hiện ở nhiều thời điểm khác nhau:

| Thời điểm | Ví dụ | Ứng dụng biết gì? |
|---|---|---|
| Trước khi gửi transaction | Đầu vào không hợp lệ, không kết nối được DB | Có thể xác định chưa bắt đầu thao tác DB nếu chưa gửi lệnh |
| Trong một statement | Vi phạm `CHECK`, `UNIQUE` hoặc FK | Nhận lỗi statement; transaction có thể đã chuyển sang trạng thái lỗi |
| Sau một số statement, trước commit | Ứng dụng gặp exception, mất kết nối | Nếu transaction chưa commit, thay đổi chưa được chốt; cần rollback/đóng kết nối và xác minh theo tình huống |
| Khi commit bị từ chối rõ ràng | Deferred constraint vi phạm tại commit | Nhận lỗi commit; transaction không được chốt thành công |
| `COMMIT` đã được gửi nhưng phản hồi mất | Kết nối rớt, timeout | **Không biết chắc** commit thành công hay chưa |
| Sau commit, trước phản hồi cho người dùng | DB trả thành công nhưng ứng dụng chết trước khi gửi HTTP response | DB đã chốt; người dùng có thể tưởng thao tác thất bại |
| Sau commit DB, khi gọi dịch vụ ngoài | Cổng thanh toán, email hoặc hệ thống vận chuyển lỗi | Transaction DB có thể thành công trong khi quy trình tổng thể chưa hoàn tất |

**Không dùng một thông báo lỗi chung cho mọi trường hợp.** Mỗi thời điểm đòi hỏi một cách phục hồi khác nhau.

## 4. Quy tắc xử lý transaction cơ bản

### 4.1. COMMIT và ROLLBACK

`COMMIT` chốt thay đổi của transaction. `ROLLBACK` hủy thay đổi chưa chốt trong transaction hiện tại.

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001
  AND status = 'NEW';

COMMIT;
```

Đây là ví dụ tối giản. Trong ứng dụng thật, phải kiểm tra số hàng được cập nhật; nếu không có hàng nào, có thể đơn không tồn tại hoặc không ở trạng thái `NEW`. Không được chỉ nhìn việc câu `UPDATE` không phát sinh lỗi rồi kết luận đơn đã chuyển trạng thái.

Nếu điều kiện nghiệp vụ không thỏa:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001
  AND status = 'NEW';

-- Nếu ứng dụng xác định không có hàng được cập nhật:
ROLLBACK;
```

Ứng dụng cần dựa vào số hàng tác động hoặc `RETURNING` để đưa ra quyết định. `ROLLBACK` phải được gọi trên transaction đang mở và còn khả năng xử lý; nếu kết nối đã hỏng, driver cần loại bỏ kết nối đó và server sẽ xử lý transaction chưa chốt khi phát hiện session kết thúc.

### 4.2. Không tiếp tục một transaction PostgreSQL đã bị lỗi

Ví dụ cố tình vi phạm ràng buộc:

```sql
CREATE TABLE demo_positive_values (
    value INTEGER NOT NULL CHECK (value > 0)
);

BEGIN;

INSERT INTO demo_positive_values VALUES (10);

-- Statement này vi phạm CHECK.
INSERT INTO demo_positive_values VALUES (-1);

-- Statement tiếp theo cũng bị từ chối vì transaction đang ở trạng thái lỗi.
SELECT * FROM demo_positive_values;

ROLLBACK;
```

Sau lỗi `CHECK`, PostgreSQL không cho chạy tiếp câu `SELECT` như thể transaction vẫn bình thường. Lỗi tiếp theo thường có SQLSTATE `25P02` — `in_failed_sql_transaction`.

Sau `ROLLBACK`, hàng 10 được chèn trong transaction này cũng bị hủy vì nó chưa từng được commit.

**Nguyên tắc:** khi một statement lỗi trong transaction tường minh, xử lý exception và rollback đúng phạm vi trước khi dùng lại transaction. Đừng bỏ qua exception rồi tiếp tục gửi SQL.

### 4.3. SAVEPOINT cho một bước có thể thất bại riêng

Nếu một phần công việc có thể được bỏ qua mà vẫn tiếp tục transaction chính, có thể dùng `SAVEPOINT`:

```sql
BEGIN;

INSERT INTO demo_positive_values VALUES (20);

SAVEPOINT optional_step;

-- Lệnh sau dự kiến vi phạm CHECK.
INSERT INTO demo_positive_values VALUES (-5);

-- Sau lỗi, quay lại điểm lưu.
ROLLBACK TO SAVEPOINT optional_step;
RELEASE SAVEPOINT optional_step;

-- Transaction có thể tiếp tục sau khi đã rollback tới savepoint.
INSERT INTO demo_positive_values VALUES (30);

COMMIT;
```

Kết quả cuối có hai hàng 20 và 30. Hàng -5 bị hủy, còn công việc trước savepoint được giữ.

`SAVEPOINT` không phải transaction độc lập lồng bên trong. Nó tạo một điểm để rollback một phần thao tác trong transaction đang mở. Nếu lỗi nghiêm trọng làm kết nối mất hoặc transaction bị hủy từ bên ngoài, savepoint không thể cứu một transaction đã kết thúc.

Chỉ dùng savepoint khi nghiệp vụ cho phép bỏ qua bước con. Với lỗi làm cho toàn bộ thao tác không còn hợp lệ, phải rollback cả transaction.

## 5. Phân loại lỗi theo SQLSTATE

PostgreSQL trả mã `SQLSTATE` để ứng dụng phân loại lỗi ổn định hơn việc phân tích chuỗi thông báo. Một số mã thường gặp:

| SQLSTATE | Tên lỗi thường gặp | Ý nghĩa | Hướng xử lý điển hình |
|---|---|---|---|
| `23502` | `not_null_violation` | Cột bắt buộc nhận `NULL` | Kiểm tra dữ liệu đầu vào; không retry mù |
| `23503` | `foreign_key_violation` | Tham chiếu cha không hợp lệ hoặc thao tác xóa bị chặn | Kiểm tra quan hệ và quy tắc nghiệp vụ |
| `23505` | `unique_violation` | Trùng khóa duy nhất | Kiểm tra trùng nghiệp vụ; có thể dùng `ON CONFLICT` nếu đúng mục tiêu |
| `23514` | `check_violation` | Vi phạm `CHECK` | Sửa dữ liệu hoặc từ chối yêu cầu |
| `40001` | `serialization_failure` | Lịch chạy không thể chấp nhận ở mức cô lập đã chọn | Retry **toàn bộ transaction** có giới hạn |
| `40P01` | `deadlock_detected` | Deadlock giữa các transaction | Transaction bị hủy; có thể retry toàn bộ |
| `25P02` | `in_failed_sql_transaction` | Transaction đang ở trạng thái lỗi | Rollback hoặc rollback tới savepoint |
| `57014` | `query_canceled` | Statement bị hủy, ví dụ timeout/cancel | Xác định nguyên nhân và trạng thái transaction |
| `08006` | `connection_failure` | Kết nối bị lỗi | Kết quả có thể chưa xác định nếu xảy ra quanh commit |

Bảng trên là các ví dụ PostgreSQL phổ biến; driver có thể bọc lỗi vào kiểu exception riêng, nhưng thường vẫn cung cấp SQLSTATE. Cần kiểm tra tài liệu driver đang dùng.

### 5.1. Lỗi nghiệp vụ khác lỗi hạ tầng

Có thể chia thành các nhóm:

- **Lỗi đầu vào/nghiệp vụ:** số tiền âm, trạng thái đơn không cho phép, tài khoản không đủ số dư. Trả thông báo phù hợp và không retry tự động cùng dữ liệu sai.
- **Lỗi ràng buộc:** vi phạm PK/FK/UNIQUE/CHECK. Thường là lỗi cần sửa yêu cầu hoặc xử lý xung đột; không retry lặp lại cùng câu lệnh mà không thay đổi điều kiện.
- **Lỗi cạnh tranh có thể retry:** serialization failure hoặc deadlock. Thường phải chạy lại toàn bộ logic transaction từ đầu, với số lần thử giới hạn.
- **Lỗi kết nối hoặc timeout:** chưa chắc biết transaction đã chốt hay chưa. Cần tra cứu bằng mã yêu cầu hoặc đối soát.
- **Lỗi lập trình:** tham chiếu cột sai, kiểu không hợp lệ, xử lý exception sai. Sửa mã, không biến thành retry vô hạn.

**Không phải cứ lỗi SQL là retry.** Retry một thao tác không idempotent có thể làm tác dụng nghiệp vụ lặp lại.

## 6. Điểm khó nhất: COMMIT đã gửi nhưng phản hồi bị mất

### 6.1. Vì sao kết quả không rõ?

Giả sử ứng dụng gửi `COMMIT` qua kết nối TCP. PostgreSQL thực hiện commit thành công và gửi phản hồi. Nhưng mạng đứt trước khi ứng dụng nhận được phản hồi.

Từ phía ứng dụng, hai tình huống có thể trông giống hệt nhau:

1. PostgreSQL đã commit; phản hồi bị mất trên đường về.
2. Kết nối đứt trước khi PostgreSQL hoàn tất commit; transaction cuối cùng bị rollback.

Ứng dụng chỉ thấy lỗi kết nối hoặc timeout. **Không thể kết luận commit thất bại chỉ vì không nhận được phản hồi.**

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant DB as PostgreSQL
    A->>DB: BEGIN và UPDATE
    A->>DB: COMMIT
    alt Commit thành công, phản hồi bị mất
        DB->>DB: Chốt transaction
        DB--xA: ACK bị mất
        Note over A: Ứng dụng không biết kết quả
    else Kết nối đứt trước khi commit hoàn tất
        DB->>DB: Rollback transaction chưa chốt
        DB--xA: Kết nối đóng
        Note over A: Ứng dụng vẫn không có ACK
    end
```

**Đây là trạng thái kết quả chưa xác định (ambiguous outcome)**. Ứng dụng không nên báo “thất bại chắc chắn” và cũng không nên báo “thành công” nếu chưa có bằng chứng.

### 6.2. Không gửi lại thao tác không idempotent một cách mù quáng

Giả sử thao tác là:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;
```

Nếu commit lần đầu đã thành công nhưng phản hồi mất, chạy lại câu lệnh sẽ trừ thêm 100. Việc kiểm tra số dư vẫn đủ không ngăn được chuyển lặp nếu số dư còn cao.

**Cách xử lý an toàn hơn:**

1. Gắn một **mã yêu cầu duy nhất (idempotency key)** cho thao tác nghiệp vụ.
2. Ghi mã yêu cầu và hiệu ứng nghiệp vụ trong cùng transaction.
3. Khi timeout quanh commit, dùng **kết nối mới** truy vấn trạng thái theo mã yêu cầu.
4. Nếu đã có kết quả hoàn tất, trả lại kết quả đã lưu; không thực hiện lại hiệu ứng.
5. Nếu không có bản ghi, xác định có thể thử lại theo thiết kế và cùng mã yêu cầu.
6. Nếu trạng thái vẫn chưa thể xác minh, giữ trạng thái chờ/đối soát, không đoán.

Một truy vấn đọc không thấy bản ghi ngay lập tức có thể còn phụ thuộc transaction cũ chưa kết thúc hoặc đường đọc replica bị trễ. Với thao tác quan trọng, tra cứu trên nguồn có thẩm quyền và thiết kế khóa/idempotency phải được xác định rõ.

### 6.3. Phân biệt lỗi trước COMMIT và lỗi không rõ kết quả COMMIT

| Tình huống | Có thể khẳng định transaction chưa commit? | Có thể retry? |
|---|---|---|
| Validation thất bại trước khi gửi SQL ghi | Có, nếu chưa có hiệu ứng DB | Sau khi sửa đầu vào |
| Statement lỗi và transaction được rollback | Có, nếu đã xác nhận rollback | Có thể chạy lại sau khi xử lý nguyên nhân |
| Deadlock/serialization được DB báo rõ và transaction bị hủy | Có, transaction ấy không commit | Thường retry toàn bộ với giới hạn |
| Server trả lỗi commit rõ ràng do deferred constraint | Transaction không commit thành công | Chỉ sau khi sửa nguyên nhân |
| Mất kết nối khi đang gửi/đợi phản hồi `COMMIT` | **Không biết chắc** | Chỉ retry an toàn với idempotency/tra cứu trạng thái |
| DB commit thành công, ứng dụng chết trước khi trả HTTP | DB đã commit; client có thể không biết | Trả lại kết quả cũ khi client gửi lại cùng key |

Không gộp hai hàng cuối thành “timeout nên rollback”. Rollback sau khi commit thành công không thể đảo ngược transaction đã chốt.

## 7. Idempotency: retry mà không tạo hiệu ứng lặp

**Idempotency** là tính chất một yêu cầu được lặp lại với cùng định danh không làm phát sinh thêm hiệu ứng ngoài ý muốn. Trong API ghi dữ liệu, cách phổ biến là dùng **idempotency key**.

### 7.1. Bảng lưu yêu cầu và kết quả

Ví dụ PostgreSQL:

```sql
CREATE TABLE payment_requests (
    request_key UUID PRIMARY KEY,
    request_fingerprint TEXT NOT NULL,
    state VARCHAR(12) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE TABLE payment_events (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key UUID NOT NULL UNIQUE
        REFERENCES payment_requests(request_key),
    order_id BIGINT NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Ý nghĩa:

- `request_key` định danh một yêu cầu nghiệp vụ; PK ngăn tạo hai yêu cầu cùng key.
- `request_fingerprint` là dấu vân tay của nội dung đã chuẩn hóa, giúp phát hiện cùng key nhưng payload khác.
- `payment_events.request_key UNIQUE` bảo đảm một yêu cầu không tạo hai sự kiện thanh toán.
- `state` thể hiện tiến trình xử lý. Trong luồng đồng bộ một database, hàng `PROCESSING` được tạo và chuyển sang `COMPLETED` **trong cùng transaction**, nên trạng thái chưa hoàn tất không được chốt riêng.

Không nên lưu thông tin thẻ hoặc bí mật thanh toán trong fingerprint. Dùng hash của nội dung đã chuẩn hóa theo chính sách bảo mật, hoặc lưu các trường cần thiết để so sánh.

### 7.2. Luồng xử lý trong một transaction

Ứng dụng có thể dùng trình tự khái niệm:

```text
BEGIN

1. INSERT payment_requests(request_key, fingerprint, state='PROCESSING')
   ON CONFLICT DO NOTHING
   RETURNING request_key.

2. Nếu INSERT tạo được hàng mới:
   a. Kiểm tra và cập nhật trạng thái đơn theo điều kiện.
   b. Tạo payment_events với cùng request_key.
   c. Cập nhật payment_requests.state = 'COMPLETED'.
   d. COMMIT.
   e. Trả kết quả vừa tạo.

3. Nếu INSERT không tạo hàng:
   a. Đọc payment_requests theo request_key.
   b. So sánh fingerprint với yêu cầu hiện tại.
   c. Nếu khác: từ chối dùng lại key cho payload khác.
   d. Nếu state = 'COMPLETED': đọc payment_events và trả kết quả cũ.
   e. Nếu chưa có kết quả hợp lệ: xử lý theo trạng thái và quy trình phục hồi.

```

Mã SQL phần đăng ký yêu cầu:

```sql
INSERT INTO payment_requests (
    request_key,
    request_fingerprint,
    state
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    'sha256:normalized-payload-hash',
    'PROCESSING'
)
ON CONFLICT (request_key) DO NOTHING
RETURNING request_key;
```

Nếu trả về một hàng, transaction hiện tại đã đăng ký được key mới. Nếu không trả hàng, cần đọc bản ghi đã tồn tại và xác minh fingerprint. Với PostgreSQL ở `READ COMMITTED`, xung đột duy nhất có thể chờ transaction đang tạo key kết thúc; câu lệnh tiếp theo có thể đọc kết quả đã commit. Ở mức cô lập khác, có thể nhận serialization failure và phải xử lý theo chính sách retry.

**Quan trọng:** đây là khung xử lý, không phải một thủ tục hoàn chỉnh có thể chạy độc lập. Phải đặt phần đăng ký, cập nhật đơn, tạo payment event và đánh dấu hoàn tất trong **cùng transaction**; nhánh trùng key phải không thực hiện lại hiệu ứng.

### 7.3. Cùng key nhưng nội dung khác

Nếu lần đầu dùng key K để thanh toán đơn 1001 số tiền 500, lần sau dùng K cho đơn 1002 số tiền 900, ứng dụng phải từ chối. Không được coi “trùng key” đơn giản là “trả kết quả cũ cho mọi payload”.

Fingerprint phải bao gồm những trường nghiệp vụ quan trọng sau chuẩn hóa, chẳng hạn:

```text
order_id
amount
currency
customer_id
payment_method_reference
```

Không nên đưa dữ liệu bí mật trực tiếp vào log hoặc thông báo lỗi.

### 7.4. Kết quả COMMIT không rõ được giải quyết ra sao?

Nếu kết nối mất sau khi gửi commit:

- Kết nối cũ không còn đáng tin để tiếp tục sử dụng.
- Ứng dụng mở kết nối mới và tra `payment_requests` bằng cùng `request_key`.
- Nếu thấy `COMPLETED` và payment event tương ứng, trả kết quả đã lưu.
- Nếu chưa thấy, cần xác định transaction cũ đã kết thúc chưa và nguồn đọc có đủ mới không; không dựa vào replica trễ để quyết định thực hiện lại.
- Nếu chưa thể xác minh, đánh dấu yêu cầu ở phía ứng dụng là **UNKNOWN/RECONCILIATION_REQUIRED** và tiếp tục đối soát.

Idempotency key không làm mạng đáng tin hơn; nó giúp ứng dụng **nhận diện cùng một ý định nghiệp vụ** qua nhiều lần gửi.

## 8. Trạng thái ứng dụng: không báo thành công quá sớm

### 8.1. State machine gợi ý

Một quy trình có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Có được báo hoàn tất cho người dùng? |
|---|---|---|
| `RECEIVED` | Đã nhận yêu cầu | Chưa |
| `VALIDATING` | Đang kiểm tra | Chưa |
| `PROCESSING` | Đang thực hiện | Chưa |
| `SUCCEEDED` | Đã xác minh hiệu ứng cần thiết đã hoàn tất | Có |
| `FAILED` | Đã xác định thất bại và không có hiệu ứng thành công | Có, kèm lý do phù hợp |
| `UNKNOWN` | Chưa xác định được kết quả sau lỗi giao tiếp | Chưa; hiển thị đang xác minh |
| `RECONCILIATION_REQUIRED` | Cần kiểm tra nguồn hoặc dịch vụ ngoài | Chưa; chuyển xử lý vận hành |

Không nhất thiết mọi ứng dụng phải có đúng các tên trạng thái này. Điều quan trọng là **không gộp “đang xử lý”, “thất bại đã xác minh” và “không biết kết quả” thành một trạng thái duy nhất**.

### 8.2. Khi nào mới chuyển SUCCEEDED?

Với một thao tác chỉ nằm trong PostgreSQL, ứng dụng chỉ nên xác nhận thành công sau khi nhận được kết quả commit rõ ràng hoặc đã xác minh trạng thái đã chốt theo idempotency key.

Với một quy trình gồm DB và dịch vụ ngoài, cần định nghĩa **thành công của nghiệp vụ** là gì. Ví dụ, tạo đơn thành công nhưng thanh toán đang chờ có thể là trạng thái `ORDER_CREATED / PAYMENT_PENDING`, không phải `ORDER_PAID`.

### 8.3. Khi timeout, giao diện nên nói gì?

Thông điệp phù hợp khi chưa biết kết quả:

> Yêu cầu đang được xác minh. Vui lòng không gửi một yêu cầu mới; hệ thống sẽ tra cứu kết quả của yêu cầu hiện tại.

Nếu có thể, giao diện hiển thị mã yêu cầu để người dùng hoặc bộ phận hỗ trợ tra cứu. Tránh hiển thị “Thanh toán thất bại” khi thực tế có thể đã thu tiền; tránh hiển thị “Thanh toán thành công” chỉ vì ứng dụng đã gửi câu lệnh commit.

### 8.4. Trạng thái nghiệp vụ và trạng thái giao diện

Giao diện có thể đóng trình duyệt hoặc timeout trước khi backend hoàn tất. Vì vậy:

- Trạng thái hiển thị cục bộ không phải nguồn sự thật.
- Backend nên lưu mã yêu cầu và trạng thái nghiệp vụ có thể truy vấn.
- Người dùng mở lại trang có thể tra cứu cùng yêu cầu.
- Các thông báo webhook hoặc callback phải được xác thực, chống lặp và kiểm tra đúng trạng thái hiện tại.

## 9. Retry: khi nào thử lại, khi nào dừng?

Retry là cần thiết với lỗi tạm thời, nhưng retry sai cách có thể khuếch đại sự cố.

### 9.1. Retry toàn bộ transaction khi DB xác nhận transaction bị hủy

Với `40001` hoặc `40P01` ở PostgreSQL, transaction hiện tại đã bị hủy. Cách xử lý thường là:

1. Rollback hoặc kết thúc transaction theo hướng dẫn driver.
2. Chờ một khoảng ngắn có jitter.
3. Bắt đầu transaction mới.
4. Đọc lại dữ liệu và chạy **toàn bộ logic nghiệp vụ từ đầu**.
5. Giới hạn số lần thử; nếu vẫn thất bại, trả lỗi có thể xử lý hoặc đưa vào hàng đợi.

Không chỉ chạy lại statement cuối. Quyết định trong transaction cũ có thể dựa trên snapshot hoặc dữ liệu đã thay đổi.

### 9.2. Vì sao không chỉ retry câu UPDATE?

Giả sử quy trình:

```text
1. Đọc số dư.
2. Kiểm tra số dư >= số tiền.
3. Ghi nợ.
4. Ghi có.
5. Ghi sự kiện.
```

Nếu bước 4 deadlock và transaction bị hủy, retry riêng bước 4 sẽ không khôi phục đúng trạng thái bước 3 đã bị rollback. Cần chạy lại toàn bộ transaction với kiểm tra mới.

### 9.3. Retry có giới hạn và backoff

Một chính sách thường gặp:

- Retry tối đa một số lần nhỏ được cấu hình.
- Tăng thời gian chờ giữa các lần retry (*exponential backoff*).
- Thêm jitter để nhiều client không cùng retry một thời điểm.
- Có timeout tổng và giới hạn tải.
- Ghi log SQLSTATE, số lần retry và correlation ID.
- Dừng retry khi lỗi là dữ liệu đầu vào hoặc vi phạm nghiệp vụ không thể tự hết.

Không dùng vòng lặp retry vô hạn. Nếu một hệ đang quá tải, retry dồn dập có thể làm quá tải nặng hơn.

### 9.4. Không áp dụng retry mù cho kết quả COMMIT chưa rõ

Nếu lỗi là mất kết nối khi đợi `COMMIT`, không biết transaction đã chốt hay chưa. Retry phải đi qua **idempotency/tra cứu trạng thái** trước. Chỉ khi có cơ chế chứng minh yêu cầu cũ chưa tạo hiệu ứng hoặc cùng key đảm bảo không lặp, mới thực hiện lại.

| Loại lỗi | Retry tự động? | Điều kiện |
|---|---|---|
| Dữ liệu sai, `CHECK`/`NOT NULL` | Không | Người dùng hoặc nghiệp vụ phải sửa |
| Trùng duy nhất do thao tác khác | Không retry mù | Xử lý xung đột hoặc trả trạng thái hiện tại |
| `40001` serialization failure | Thường có | Retry toàn bộ transaction, giới hạn |
| `40P01` deadlock | Thường có thể | Retry toàn bộ transaction, giới hạn |
| `25P02` transaction đã lỗi | Không gửi tiếp | Rollback trước |
| Mất kết nối trước khi gửi câu lệnh ghi | Có thể | Xác minh chưa có hiệu ứng và kết nối mới |
| Mất kết nối trong lúc chờ COMMIT | Không retry mù | Tra trạng thái bằng idempotency key |
| Timeout gọi dịch vụ ngoài | Chưa rõ | Dùng mã yêu cầu phía dịch vụ, tra cứu và đối soát |

## 10. Timeout và hủy câu lệnh

Timeout có thể xuất phát từ nhiều lớp:

- **Client timeout:** ứng dụng ngừng chờ phản hồi.
- **Proxy/load balancer timeout:** kết nối HTTP bị đóng hoặc phản hồi bị cắt.
- **Driver timeout:** driver ngừng chờ câu SQL.
- **Database statement timeout:** PostgreSQL hủy statement theo cấu hình.
- **Lock timeout:** chờ khóa quá thời gian cho phép.
- **Transaction timeout hoặc giới hạn hệ thống:** phụ thuộc RDBMS và nền tảng.

### 10.1. Client timeout không chứng minh database đã dừng

Ứng dụng có thể hết thời gian chờ trong khi server vẫn xử lý. Driver có thể gửi yêu cầu cancel, nhưng cancel cũng có thể đến muộn hoặc không đến được. Nếu transaction đã commit trước khi lệnh cancel được xử lý, việc hủy không đảo ngược commit.

Do đó, khi client timeout:

1. Ghi nhận request key và correlation ID.
2. Xác định driver đã gửi cancel hay đóng connection.
3. Không tái sử dụng connection nếu trạng thái của nó không rõ.
4. Tra cứu kết quả bằng key trên nguồn có thẩm quyền.
5. Chỉ retry khi đã xác định quy tắc an toàn.

### 10.2. Cấu hình timeout ở PostgreSQL

Ví dụ đặt giới hạn cục bộ cho transaction:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

-- Các câu truy vấn trong transaction...

COMMIT;
```

`SET LOCAL` chỉ áp dụng trong transaction hiện tại và hết hiệu lực khi transaction kết thúc. Các con số trên chỉ là ví dụ, không phải cấu hình khuyến nghị cho mọi hệ thống.

Nếu `statement_timeout` hủy statement trong transaction tường minh, transaction có thể chuyển sang trạng thái lỗi; ứng dụng phải rollback hoặc rollback tới savepoint. Không được tiếp tục sử dụng transaction đó như bình thường.

## 11. SAVEPOINT và xử lý một bước phụ có thể thất bại

Một giao dịch có thể chứa bước chính và bước phụ. Ví dụ tạo đơn là bắt buộc, còn ghi một bản ghi ghi chú phụ có thể được phép bỏ qua nếu lỗi.

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES (2001, 101, DATE '2026-12-15', 'NEW');

SAVEPOINT optional_note;

-- Ví dụ minh họa một bước có thể lỗi.
INSERT INTO order_notes (order_id, note)
VALUES (2001, NULL);

-- Nếu bước ghi chú thất bại và nghiệp vụ cho phép bỏ qua:
ROLLBACK TO SAVEPOINT optional_note;
RELEASE SAVEPOINT optional_note;

COMMIT;
```

Bảng `order_notes` không được tạo trong ví dụ này; đoạn mã chỉ minh họa cú pháp. Nếu ghi chú là điều kiện bắt buộc để tạo đơn, không được bỏ qua lỗi rồi commit đơn. Quyết định rollback tới savepoint hay rollback toàn bộ phụ thuộc **ngữ nghĩa nghiệp vụ**, không phải chỉ phụ thuộc việc có thể dùng savepoint.

Trong ứng dụng, có thể viết pseudocode:

```text
BEGIN
  thực hiện thao tác chính

  SAVEPOINT optional_part
  thử thao tác phụ

  nếu thao tác phụ lỗi và được phép bỏ qua:
      ROLLBACK TO SAVEPOINT optional_part
  nếu không:
      ROLLBACK toàn bộ

COMMIT nếu mọi điều kiện bắt buộc đều đạt
```

Không bắt exception rồi bỏ qua mà không khôi phục trạng thái transaction. Với PostgreSQL, lỗi statement trong transaction phải được xử lý bằng rollback tới savepoint hoặc rollback toàn bộ trước khi tiếp tục.

## 12. Connection pool và trạng thái transaction bị bỏ lại

Ứng dụng thường lấy kết nối từ pool, chạy công việc rồi trả kết nối về pool. Một kết nối PostgreSQL có thể giữ session và trạng thái transaction qua nhiều lần mượn nếu pool tái sử dụng nó.

### 12.1. Không trả connection đang ở transaction lỗi về pool

Tình huống:

1. Request A bắt đầu transaction.
2. Một statement lỗi, PostgreSQL đánh dấu transaction failed.
3. Mã ứng dụng bắt exception nhưng quên rollback.
4. Request A trả connection về pool.
5. Request B lấy lại đúng connection đó.
6. Request B gửi `SELECT` và nhận `25P02`.

Đây là lỗi quản lý vòng đời kết nối. Mỗi lần trả connection về pool cần bảo đảm transaction đã commit hoặc rollback, session state được dọn theo quy ước pool và connection còn sử dụng được.

### 12.2. Connection hỏng không nên được tái sử dụng

Nếu socket đã đóng hoặc driver xác định connection bị hỏng, không cố gửi `ROLLBACK` trên một kết nối không còn dùng được rồi tiếp tục. Hãy đánh dấu/discard connection theo API của driver/pool. Server sẽ thu hồi transaction chưa commit khi phát hiện session kết thúc; việc phát hiện có thể không tức thì.

### 12.3. Session state ngoài transaction

Các thiết lập session như search path, role, biến phiên, temporary table hoặc advisory lock có thể tồn tại qua các request nếu pool không reset session. Không chỉ transaction mới có thể rò trạng thái. Cần hiểu chế độ pool và chính sách reset/checkout/checkin.

**Nguyên tắc:** connection pool quản lý kết nối vật lý, không tự hiểu trạng thái nghiệp vụ của từng request. Ứng dụng phải trả connection về pool ở trạng thái sạch hoặc loại bỏ nó.

## 13. Giao dịch và dịch vụ ngoài: không có COMMIT chung tự động

Một transaction PostgreSQL không thể tự rollback một hành động đã được dịch vụ ngoài thực hiện. Ví dụ:

- Ghi đơn trong PostgreSQL.
- Gọi cổng thanh toán thu tiền.
- Gửi email xác nhận.
- Gọi dịch vụ kho để giữ hàng.

Nếu database commit thành công nhưng gọi cổng thanh toán thất bại, trạng thái tổng thể chưa hoàn tất. Nếu cổng đã thu tiền nhưng phản hồi bị mất, ứng dụng cần tra cứu theo mã giao dịch thay vì gửi yêu cầu mới không có kiểm soát.

### 13.1. Transactional outbox

Mẫu **transactional outbox** lưu thay đổi nghiệp vụ và thông điệp cần phát trong cùng một transaction database:

```sql
CREATE TABLE orders_outbox_demo (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

Khi tạo đơn:

```sql
BEGIN;

INSERT INTO orders_outbox_demo (order_id, status)
VALUES (3001, 'PAYMENT_PENDING');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
)
VALUES (
    '22222222-2222-4222-8222-222222222222',
    3001,
    'OrderCreated',
    '{"order_id": 3001}'
);

COMMIT;
```

Nếu commit thành công, cả đơn và thông điệp outbox đều tồn tại. Nếu transaction rollback, cả hai đều bị hủy. Một worker khác đọc outbox và gửi sự kiện ra broker/dịch vụ ngoài.

**Outbox không bảo đảm gửi đúng một lần tuyệt đối.** Worker có thể gửi thành công rồi chết trước khi đánh dấu `published_at`; lần sau gửi lại. Vì vậy consumer cần xử lý idempotent theo `event_id` hoặc khóa nghiệp vụ, và có cơ chế retry/dead-letter/đối soát.

### 13.2. State machine cho quy trình bất đồng bộ

Ví dụ thanh toán:

```text
ORDER_CREATED
     |
     v
PAYMENT_PENDING
     |
     +------> PAYMENT_SUCCEEDED
     |
     +------> PAYMENT_FAILED
     |
     +------> PAYMENT_UNKNOWN
                  |
                  v
             RECONCILING
               /     \
              v       v
         SUCCEEDED   FAILED
```

`PAYMENT_UNKNOWN` không đồng nghĩa thanh toán thất bại. Nó có nghĩa hệ thống chưa xác định được kết quả, ví dụ timeout khi gọi nhà cung cấp. Worker có thể truy vấn trạng thái theo provider reference, nhận webhook hoặc chạy đối soát.

### 13.3. Saga và bước bù trừ

Khi một quy trình gồm nhiều dịch vụ không thể nằm trong một transaction chung, có thể dùng **saga**: mỗi dịch vụ thực hiện transaction cục bộ, và khi bước sau thất bại, hệ thống có thể thực hiện hành động bù trừ đã định nghĩa.

Ví dụ: giữ kho thành công, thanh toán thất bại, hệ thống gửi yêu cầu **hủy giữ kho**. Bù trừ không nhất thiết là rollback vật lý đúng như chưa từng xảy ra; nó là một thao tác nghiệp vụ mới có thể có trạng thái và audit riêng.

Không nên gọi saga là “ACID transaction phân tán”. Các bước có thể hoàn tất ở những thời điểm khác nhau và trạng thái trung gian phải được quản lý.

## 14. Lỗi commit rõ ràng và lỗi commit chưa rõ

Hai trường hợp cần tách biệt:

### 14.1. Commit trả về lỗi rõ ràng

Một ràng buộc `DEFERRABLE INITIALLY DEFERRED` có thể được kiểm tra ở thời điểm commit. Nếu dữ liệu vẫn vi phạm, PostgreSQL trả lỗi và transaction không được chốt thành công.

Ứng dụng nhận được SQLSTATE phù hợp, có thể ghi nhận thất bại và trả thông báo đã xác minh. Không coi đây là “commit thành công nhưng mất phản hồi”.

### 14.2. Mất kết nối trong khi đợi phản hồi commit

Ứng dụng không nhận được kết quả cuối. Không biết server đã chốt hay chưa. Đây là trường hợp phải tra cứu trạng thái bằng idempotency key hoặc một bản ghi nghiệp vụ duy nhất.

### 14.3. Sau commit, bước trả phản hồi bị lỗi

Nếu driver đã nhận commit thành công nhưng ứng dụng chết trước khi gửi HTTP response, transaction đã chốt. Khi client retry, hệ thống phải trả kết quả cũ dựa trên request key thay vì lặp thao tác.

| Trường hợp | DB đã commit? | Cách xử lý |
|---|---|---|
| Commit trả success | Có | Cập nhật trạng thái ứng dụng thành công |
| Commit trả lỗi ràng buộc | Không | Báo lỗi đã xác định; sửa dữ liệu/logic |
| Mất kết nối khi chờ commit | Chưa xác định với ứng dụng | Tra cứu trạng thái, không retry mù |
| Commit success, response HTTP mất | Có | Retry cùng key và trả kết quả cũ |

## 15. Log, correlation ID và khả năng quan sát

Khi có sự cố, đội vận hành cần nối được một yêu cầu từ client tới ứng dụng, database và dịch vụ ngoài. Nên lưu các định danh:

- **Request ID / correlation ID:** định danh lần gọi từ client.
- **Idempotency key:** định danh ý định nghiệp vụ có thể được gửi lại.
- **Transaction/business ID:** định danh đơn, thanh toán, chuyển khoản hoặc batch.
- **Provider reference:** mã giao dịch của cổng thanh toán hoặc hệ ngoài.
- **SQLSTATE:** phân loại lỗi từ PostgreSQL.
- **Attempt number:** lần thử hiện tại.
- **Transaction outcome:** commit success, rollback, aborted hoặc unknown.
- **Timestamps:** thời điểm nhận yêu cầu, bắt đầu transaction, commit, nhận phản hồi và hoàn tất đối soát.

Không ghi mật khẩu, token, dữ liệu thẻ hoặc payload nhạy cảm nguyên văn vào log. Dùng trường đã che/đã chuẩn hóa theo chính sách bảo mật.

### 15.1. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ transaction commit/rollback | Sức khỏe luồng ghi |
| Lỗi `40001` và `40P01` | Mức xung đột đồng thời |
| Lỗi kết nối quanh commit | Rủi ro kết quả chưa rõ |
| Số request ở trạng thái UNKNOWN | Nợ đối soát cần xử lý |
| Tuổi của request PROCESSING | Yêu cầu bị kẹt |
| Số lần retry trung bình | Độ ổn định và tải phụ |
| Duplicate idempotency requests | Mức độ retry/lặp từ client |
| Outbox backlog và tuổi sự kiện | Độ trễ phát sự kiện |
| Consumer duplicate/retry | Chất lượng xử lý thông điệp |
| Reconciliation mismatch | Sai lệch giữa nguồn và hệ ngoài |

Một hệ thống có thể có tỷ lệ SQL error thấp nhưng nhiều yêu cầu ở trạng thái UNKNOWN bị bỏ quên. Theo dõi **kết quả nghiệp vụ** quan trọng không kém theo dõi lỗi database.

## 16. Đối soát và phục hồi sau lỗi

Đối soát là quá trình so sánh trạng thái được lưu trong các nguồn có thẩm quyền để xác định yêu cầu nào đã hoàn tất, thất bại hoặc còn chưa rõ.

Một quy trình xử lý yêu cầu chưa xác định có thể là:

1. Lấy danh sách request `UNKNOWN` hoặc `PROCESSING` quá hạn.
2. Tra cứu DB chính theo idempotency key.
3. Nếu có bản ghi hoàn tất, đồng bộ trạng thái ứng dụng và trả kết quả đã lưu.
4. Nếu không có bản ghi, kiểm tra transaction cũ đã kết thúc và nguồn đọc có đáng tin cậy.
5. Nếu có dịch vụ ngoài, tra provider reference hoặc webhook đã nhận.
6. Chỉ retry khi quy tắc idempotency và trạng thái nguồn cho phép.
7. Ghi nhận quyết định phục hồi và lưu dấu vết audit.

### 16.1. Truy vấn yêu cầu đang chờ xử lý

Ví dụ:

```sql
SELECT request_key, request_fingerprint, state, created_at
FROM payment_requests
WHERE state = 'PROCESSING'
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '10 minutes'
ORDER BY created_at;
```

Trong mô hình đồng bộ một transaction như phần 7, hàng `PROCESSING` không nên được commit riêng; do đó truy vấn này thường không trả về hàng đã chốt ở trạng thái đó. Nó hữu ích hơn khi hệ thống chủ động commit trạng thái chờ rồi xử lý bất đồng bộ. Phải xác định kiến trúc trước khi coi đây là truy vấn giám sát.

### 16.2. Kiểm tra yêu cầu đã hoàn tất

```sql
SELECT
    r.request_key,
    r.state,
    p.payment_id,
    p.order_id,
    p.amount
FROM payment_requests AS r
LEFT JOIN payment_events AS p
  ON p.request_key = r.request_key
WHERE r.request_key =
    '11111111-1111-4111-8111-111111111111';
```

Truy vấn chỉ minh họa cách đọc trạng thái và kết quả đã lưu. Trong hệ thật, cần bảo đảm dữ liệu đọc đến từ primary hoặc nguồn có tính nhất quán phù hợp với mục tiêu tra cứu commit chưa rõ.

### 16.3. Không tự sửa dữ liệu để “cho cân”

Khi phát hiện số dư, trạng thái đơn hoặc bản ghi thanh toán không khớp, không nên chạy lệnh cập nhật thủ công chỉ để làm cho hai con số trùng nhau. Cần xác định nguồn có thẩm quyền, lịch sử giao dịch, phí, hoàn tiền, retry và thời điểm chốt trước khi sửa. Mọi điều chỉnh phải có lý do, quyền phù hợp, audit và quy trình phê duyệt theo nghiệp vụ.

## 17. Kiểm thử lỗi có chủ đích

Một hệ thống transaction cần được kiểm thử không chỉ ở đường thành công mà còn ở những điểm lỗi.

### 17.1. Kiểm thử lỗi statement

- Vi phạm `NOT NULL`.
- Vi phạm `CHECK`.
- Vi phạm `UNIQUE`.
- Vi phạm FK.
- Lỗi kiểu dữ liệu hoặc dữ liệu vượt miền.
- Kiểm tra transaction bị đánh dấu lỗi và rollback đúng.

### 17.2. Kiểm thử lỗi đồng thời

- Hai giao dịch cập nhật cùng tài khoản.
- Deadlock khi hai giao dịch khóa tài khoản theo thứ tự ngược nhau.
- Serialization failure.
- Hai request cùng idempotency key đến đồng thời.
- Retry sau khi request đầu đã commit.

### 17.3. Kiểm thử ranh giới commit

- Ngắt kết nối trước khi gửi commit.
- Ngắt kết nối trong khi chờ phản hồi commit.
- Commit thành công nhưng làm ứng dụng dừng trước khi trả HTTP.
- Client timeout trong lúc database vẫn xử lý.
- Khởi động lại worker sau khi gửi sự kiện nhưng trước khi đánh dấu đã gửi.

Các thử nghiệm này cần môi trường kiểm soát, dữ liệu giả lập và khả năng quan sát kết quả. Không thử ngắt kết nối tùy tiện trên hệ sản xuất.

### 17.4. Tiêu chí kiểm thử

Sau mỗi ca, kiểm tra:

- Trạng thái transaction cuối cùng.
- Số dư hoặc dữ liệu nghiệp vụ trước/sau.
- Có bản ghi nghiệp vụ trùng hay không.
- Idempotency key trả cùng kết quả qua lần retry hay không.
- Request state có phản ánh đúng kết quả DB không.
- Outbox/consumer có bỏ sót hoặc xử lý lặp không.
- Log có đủ correlation ID và SQLSTATE mà không lộ dữ liệu nhạy cảm không.

## 18. Các lỗi và ngộ nhận thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi timeout là transaction chắc chắn rollback | Có thể thực hiện thao tác lần hai sau khi commit đầu đã thành công | Tra cứu theo idempotency key |
| Trả thành công ngay sau khi gửi `COMMIT` | Ứng dụng báo thành công khi DB chưa xác nhận | Chỉ cập nhật SUCCEEDED sau khi có bằng chứng |
| Bắt exception rồi tiếp tục SQL trong transaction lỗi | PostgreSQL trả `25P02` | Rollback hoặc rollback tới savepoint |
| Retry riêng statement cuối | Bỏ qua các bước kiểm tra và ghi trước đó | Retry toàn bộ transaction khi transaction đã bị hủy |
| Retry mọi lỗi SQL | Lặp lỗi nghiệp vụ, tăng tải và tạo hiệu ứng lặp | Phân loại theo SQLSTATE và ngữ nghĩa |
| Retry khi commit chưa rõ mà không có key | Có thể trừ tiền/ghi đơn hai lần | Idempotency, tra cứu và đối soát |
| Dùng cùng key cho payload khác | Trả nhầm kết quả của yêu cầu cũ | So sánh fingerprint |
| Nghĩ transaction DB bao gồm API ngoài | DB commit nhưng dịch vụ ngoài thất bại hoặc ngược lại | Outbox, state machine, saga và bù trừ |
| Trả connection đang ở transaction lỗi về pool | Request kế tiếp nhận `25P02` | Rollback và reset hoặc loại connection |
| Coi client cancel là chắc chắn server đã dừng | Server có thể đã hoàn tất hoặc vẫn đang xử lý | Tra cứu trạng thái và kiểm soát timeout |
| Đánh dấu PROCESSING rồi quên hoàn tất | Yêu cầu bị kẹt không ai phục hồi | Theo dõi tuổi trạng thái và reconciliation |
| Chỉ log message text | Khó phân loại lỗi ổn định | Log SQLSTATE, request key và transaction outcome |
| Coi outbox là exactly-once delivery | Consumer có thể nhận sự kiện trùng | Consumer idempotent và deduplication |
| Sửa số liệu thủ công không audit | Mất dấu nguyên nhân và lịch sử | Đối soát, phê duyệt và ghi nhận điều chỉnh |

## 19. Quy trình xử lý lỗi cho một request ghi dữ liệu

Một luồng tham khảo:

```mermaid
flowchart TD
    A["Nhận request + idempotency key"] --> B["Validate dữ liệu và quyền"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|"Không"| F["Trả lỗi xác định"]
    C -->|"Có"| D["BEGIN transaction"]
    D --> E["Đăng ký key + kiểm tra kết quả cũ"]
    E --> G{"Key mới?"}
    G -->|"Không"| H["Đọc fingerprint và kết quả cũ"]
    H --> I{"Cùng payload và đã hoàn tất?"}
    I -->|"Có"| J["Trả kết quả cũ"]
    I -->|"Không"| K["Từ chối hoặc đưa đối soát"]
    G -->|"Có"| L["Kiểm tra bất biến và cập nhật"]
    L --> M{"Có lỗi?"}
    M -->|"Có"| N["ROLLBACK / phân loại lỗi"]
    M -->|"Không"| O["COMMIT"]
    O --> P{"Nhận xác nhận commit?"}
    P -->|"Có"| Q["SUCCEEDED"]
    P -->|"Không rõ"| R["UNKNOWN: tra cứu bằng key"]
    N --> S["Retry có điều kiện hoặc FAILED"]
```

Đây là quy trình khái niệm; chi tiết nhánh `Key mới?` phải được triển khai đúng với cơ chế duy nhất và transaction của DB. Không được trả kết quả cũ nếu fingerprint khác, và không được tạo hiệu ứng mới chỉ vì một lần đọc trạng thái tạm thời chưa thấy bản ghi.

### Checklist trước khi phát hành

- [ ] Mọi thao tác nhiều bước bắt buộc đều nằm trong ranh giới transaction phù hợp.
- [ ] Ứng dụng kiểm tra số hàng cập nhật hoặc dùng `RETURNING`.
- [ ] Mọi exception trong transaction đều được rollback đúng phạm vi.
- [ ] SQLSTATE được phân loại; retry có giới hạn.
- [ ] Lỗi quanh commit được xử lý như kết quả có thể chưa xác định.
- [ ] Các API ghi quan trọng có idempotency key hoặc cơ chế tương đương.
- [ ] Cùng key với payload khác bị từ chối.
- [ ] State machine phân biệt pending, success, failed và unknown.
- [ ] Connection pool không nhận lại transaction lỗi hoặc connection hỏng.
- [ ] Giao dịch với dịch vụ ngoài có outbox/idempotency/đối soát phù hợp.
- [ ] Có log correlation ID và kiểm thử lỗi ở ranh giới commit.

## 20. Bài tập tự kiểm tra

### Bài 1. Lỗi sau statement đầu tiên

Một transaction PostgreSQL thực hiện `INSERT` thành công, statement thứ hai vi phạm `CHECK`. Ứng dụng bắt exception rồi chạy `SELECT` trên cùng transaction.

**Hỏi:** Điều gì xảy ra?

**Đáp án:** Transaction đã ở trạng thái lỗi; `SELECT` tiếp theo bị từ chối, thường với `25P02`. Cần `ROLLBACK` hoặc rollback tới savepoint trước khi tiếp tục.

### Bài 2. Timeout khi COMMIT

Ứng dụng gửi `COMMIT` rồi nhận lỗi mất kết nối. Có thể kết luận transaction đã rollback không?

**Đáp án:** **Không.** Server có thể đã commit nhưng phản hồi bị mất, hoặc chưa hoàn tất và transaction bị rollback. Đây là kết quả chưa xác định ở phía ứng dụng; cần tra cứu bằng idempotency key hoặc đối soát.

### Bài 3. Retry chuyển tiền

Một yêu cầu trừ 100 khỏi tài khoản A và cộng 100 cho B đã commit, nhưng HTTP response mất. Client gửi lại yêu cầu không có mã định danh.

**Hỏi:** Rủi ro là gì?

**Đáp án:** Hệ thống có thể thực hiện chuyển tiền lần hai. Cần idempotency key duy nhất, lưu kết quả cùng transaction và trả lại kết quả cũ khi nhận cùng key.

### Bài 4. Retry serialization failure

PostgreSQL trả SQLSTATE `40001` trong một transaction nhiều bước.

**Hỏi:** Nên chạy lại câu lệnh cuối hay toàn bộ transaction?

**Đáp án:** Thông thường phải **retry toàn bộ transaction từ đầu**, bao gồm đọc, kiểm tra và ghi, vì quyết định trước đó có thể dựa trên snapshot đã không còn hợp lệ.

### Bài 5. Deadlock

Hai giao dịch khóa tài khoản theo thứ tự ngược nhau và PostgreSQL hủy một giao dịch với `40P01`.

**Hỏi:** Cách giảm nguy cơ và xử lý lỗi?

**Đáp án:** Thống nhất thứ tự khóa (ví dụ tăng dần theo account ID), giữ transaction ngắn và retry toàn bộ transaction bị hủy với giới hạn/backoff.

### Bài 6. Transaction và dịch vụ ngoài

DB đã commit đơn ở trạng thái `PAYMENT_PENDING`, nhưng gọi cổng thanh toán timeout.

**Hỏi:** Có nên rollback đơn bằng lệnh SQL ngay không?

**Đáp án:** Không nên mặc định. Cổng có thể đã nhận hoặc thu tiền. Cần tra cứu theo provider reference/idempotency key, cập nhật state machine và đối soát; dùng outbox hoặc saga theo kiến trúc.

### Bài 7. Connection pool

Một request gặp lỗi `CHECK`, bắt exception nhưng không rollback trước khi trả connection về pool. Request sau nhận cùng connection và bị `25P02`.

**Hỏi:** Lỗi thuộc về đâu và khắc phục thế nào?

**Đáp án:** Đây là lỗi quản lý transaction/connection ở ứng dụng. Phải rollback/reset connection trước khi trả về pool; nếu connection hỏng thì loại bỏ thay vì tái sử dụng.

### Bài 8. Idempotency key bị dùng lại

Key K đã thanh toán đơn 1001 trị giá 500. Client gửi lại key K với đơn 1002 trị giá 900.

**Hỏi:** Hệ thống nên làm gì?

**Đáp án:** So sánh fingerprint; nếu payload khác, từ chối yêu cầu và ghi nhận xung đột. Không trả kết quả cũ như thể yêu cầu mới giống yêu cầu trước, cũng không thực hiện giao dịch thứ hai bằng cùng key.

### Bài 9. SAVEPOINT

Một transaction tạo đơn và sau đó ghi ghi chú tùy chọn. Ghi chú lỗi, nhưng nghiệp vụ cho phép đơn vẫn tồn tại không có ghi chú.

**Hỏi:** Cách xử lý phù hợp?

**Đáp án:** Đặt savepoint trước bước ghi chú; khi lỗi, rollback tới savepoint, giải phóng savepoint rồi commit phần tạo đơn nếu mọi điều kiện bắt buộc vẫn đạt. Nếu ghi chú là bắt buộc, rollback toàn bộ.

### Bài 10. Phân loại trạng thái

Một ứng dụng timeout khi chờ thanh toán từ nhà cung cấp. Không có phản hồi thành công hoặc thất bại rõ ràng.

**Hỏi:** Nên đánh dấu `FAILED` hay `UNKNOWN`?

**Đáp án:** `UNKNOWN` hoặc trạng thái tương đương như `RECONCILIATION_REQUIRED`, vì chưa xác định được nhà cung cấp đã thực hiện thanh toán hay chưa. Tra cứu trạng thái trước khi retry.

### Bài 11. Outbox và gửi trùng

Worker gửi sự kiện outbox thành công nhưng chết trước khi cập nhật `published_at`. Worker khởi động lại và gửi sự kiện đó lần nữa.

**Hỏi:** Làm sao tránh hiệu ứng nghiệp vụ lặp?

**Đáp án:** Consumer phải idempotent/deduplicate theo `event_id` hoặc khóa nghiệp vụ; outbox giúp không mất mối liên hệ giữa commit nguồn và sự kiện cần phát nhưng không tự bảo đảm giao nhận đúng một lần.

### Bài 12. Trắc nghiệm

Phát biểu nào chính xác nhất?

A. Nếu client timeout thì PostgreSQL chắc chắn rollback.

B. Nếu `COMMIT` không trả phản hồi thì chắc chắn transaction chưa commit.

C. Mọi lỗi SQL đều nên retry cùng câu lệnh.

D. Khi mất kết nối quanh `COMMIT`, ứng dụng có thể không biết kết quả; cần idempotency và tra cứu trạng thái để phục hồi an toàn.

**Đáp án:** **D**. A và B suy diễn sai từ timeout; C có thể lặp hiệu ứng hoặc lặp lỗi nghiệp vụ.

## 21. Tổng kết

Khi lỗi xảy ra giữa giao dịch và ứng dụng, điều quan trọng nhất là **xác định ranh giới nào đã hoàn tất và trạng thái nào còn chưa biết**. Transaction có thể đã commit trong khi ứng dụng mất phản hồi; ứng dụng có thể báo lỗi trong khi hiệu ứng nghiệp vụ đã tồn tại; hoặc transaction có thể đã bị PostgreSQL đánh dấu lỗi nhưng mã ứng dụng vẫn tiếp tục gửi câu lệnh.

Hãy nhớ các nguyên tắc:

1. **Phân biệt trạng thái transaction và trạng thái ứng dụng.** Một request timeout không đồng nghĩa transaction rollback.
2. **Xử lý transaction lỗi đúng cách.** PostgreSQL yêu cầu rollback toàn bộ hoặc tới savepoint trước khi tiếp tục sau statement lỗi.
3. **Không retry mù.** Retry serialization/deadlock thường phải chạy lại toàn bộ transaction; kết quả commit chưa rõ phải tra cứu trước.
4. **Dùng idempotency key cho thao tác có thể được gửi lại.** Lưu key, fingerprint và kết quả trong cùng transaction để nhận diện yêu cầu lặp.
5. **Tách trạng thái chưa biết khỏi thất bại đã xác minh.** Dùng state machine, tra cứu và đối soát thay vì đoán.
6. **Không coi transaction DB bao phủ dịch vụ ngoài.** Outbox, consumer idempotent, saga và bước bù trừ giúp quản lý quy trình nhiều hệ.
7. **Giữ connection sạch và có thể quan sát.** Rollback/reset trước khi trả pool, loại connection hỏng, ghi SQLSTATE/correlation ID và kiểm thử lỗi có chủ đích.

Một hệ thống đáng tin cậy không phải hệ thống không bao giờ gặp timeout hay deadlock. Đó là hệ thống **biết phân loại lỗi, không tạo hiệu ứng lặp, có thể xác minh kết quả và phục hồi có kiểm soát** khi các thành phần không cùng nhận được một kết quả.

