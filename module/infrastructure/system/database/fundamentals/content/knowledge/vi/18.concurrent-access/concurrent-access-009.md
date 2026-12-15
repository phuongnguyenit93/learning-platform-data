# Thử lại giao dịch và ý nghĩa của thao tác có tính lặp an toàn

Một khách hàng bấm **Đặt hàng**. Máy chủ đã ghi đơn, trừ tồn kho và commit thành công, nhưng phản hồi bị mất trên đường truyền. Trình duyệt chỉ thấy timeout. Khách bấm lại; nếu máy chủ tạo một đơn mới và trừ kho lần nữa, cùng một ý định mua hàng đã bị thực hiện hai lần.

Một tình huống khác: hai giao dịch cập nhật đồng thời làm DBMS phát hiện deadlock hoặc serialization failure. DBMS hủy một giao dịch để bảo vệ tính đúng đắn. Ứng dụng có thể chạy lại giao dịch đó, nhưng phải chạy lại **đúng phạm vi công việc**, với dữ liệu mới và một chính sách retry có giới hạn.

Hai tình huống này dẫn tới hai khái niệm liên quan nhưng khác nhau:

- **Retry giao dịch (transaction retry):** thực hiện lại một giao dịch đã thất bại hoặc có kết quả chưa xác định, theo điều kiện và chính sách phù hợp.
- **Tính lặp an toàn (idempotency):** bảo đảm nhiều lần gửi cùng một ý định nghiệp vụ không tạo ra nhiều hiệu ứng ngoài dự kiến.

Một thao tác có thể cần retry nhưng chưa chắc an toàn khi lặp. Ngược lại, một thao tác idempotent có thể được gọi lại nhiều lần mà kết quả nghiệp vụ vẫn như một lần. Hệ thống đáng tin cậy phải thiết kế cả **cách nhận diện lỗi có thể thử lại** và **cách ngăn một yêu cầu bị thực hiện trùng**.

Bài học thuộc chương **Truy cập đồng thời** của module `DATABASE_FUNDAMENTALS`. Ta sẽ dùng quy trình đặt hàng và giữ tồn kho để học cách phân loại lỗi, xác định ranh giới transaction, thiết kế idempotency key, xử lý timeout khi commit, phối hợp với dịch vụ ngoài và kiểm thử các tình huống retry.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt retry, idempotency, at-least-once delivery và khái niệm “exactly once”.
- Phân loại lỗi thành lỗi nghiệp vụ, lỗi vĩnh viễn, lỗi tạm thời đã biết transaction rollback và kết quả commit chưa xác định.
- Giải thích vì sao phải retry **toàn bộ transaction** khi lỗi serialization hoặc deadlock, thay vì chỉ chạy lại câu SQL cuối.
- Thiết kế idempotency key có phạm vi, thời hạn và dấu vân tay nội dung yêu cầu.
- Dùng khóa duy nhất và transaction để chỉ tạo một hiệu ứng nghiệp vụ cho cùng một yêu cầu.
- Xử lý phản hồi mất sau commit bằng cách tra cứu hoặc gửi lại cùng idempotency key.
- Phân biệt dữ liệu trong DBMS với hiệu ứng ngoài transaction như gửi email, thu tiền hoặc tạo nhãn vận chuyển.
- Áp dụng transactional outbox, inbox/deduplication và retry có backoff/jitter khi cần.
- Xây dựng kiểm thử nhiều session, timeout, deadlock, retry và các trường hợp cùng key nhưng payload khác nhau.

## 2. Tình huống xuyên suốt: đặt hàng khi mạng không đáng tin cậy

Cửa hàng có một sản phẩm `P501`, tồn kho khả dụng là 1. Khách gửi yêu cầu tạo đơn với:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Khách hàng | `C101` |
| Sản phẩm | `P501` |
| Số lượng | 1 |
| Đơn giá đã xác nhận | 3.000.000 VND |
| Idempotency key | `checkout-7f2a...` |
| Ý định nghiệp vụ | Tạo một đơn hàng cho lần xác nhận checkout này |

Máy chủ nhận yêu cầu và thực hiện:

1. Kiểm tra khách, báo giá, sản phẩm và số lượng.
2. Trừ tồn kho nếu còn đủ.
3. Tạo đơn và dòng đơn.
4. Ghi nhận kết quả xử lý yêu cầu.
5. Commit.
6. Trả mã đơn cho khách.

Điểm khó là **máy chủ và client không luôn biết cùng một điều về kết quả**. Máy chủ có thể commit xong nhưng client timeout. Một proxy có thể gửi lại request. Worker có thể nhận lại cùng thông điệp. Người dùng có thể bấm nút hai lần.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as Database
    C->>A: POST checkout + idempotency key K
    A->>DB: BEGIN, tạo đơn và ghi kết quả K
    DB-->>A: COMMIT thành công
    Note over A,C: Phản hồi bị mất trên mạng
    C->>A: Gửi lại cùng request và key K
    A->>DB: Tra cứu K
    DB-->>A: Trả kết quả đơn đã lưu
    A-->>C: Trả lại cùng order_id
```

Mục tiêu là lần gửi lại **không tạo thêm đơn và không trừ kho lần nữa**. Client có thể nhận lại cùng kết quả đã commit, dù lần phản hồi đầu tiên bị mất.

## 3. Retry và idempotency giải quyết hai vấn đề khác nhau

### 3.1. Retry là quyết định chạy lại sau một lỗi

Một yêu cầu có thể thất bại do:

- Deadlock.
- Serialization failure.
- Lock wait timeout.
- Database tạm thời không sẵn sàng.
- Mất kết nối trước khi transaction bắt đầu.
- Mất kết nối khi đang thực hiện câu SQL.
- Mất kết nối ngay trong hoặc sau lệnh COMMIT.

Không phải mọi trường hợp đều có cùng ý nghĩa. Có lỗi mà DBMS xác nhận transaction đã rollback; có lỗi mà ứng dụng **không biết commit đã thành công hay chưa**.

Retry cần trả lời:

1. Lỗi này có khả năng tự hết sau một khoảng chờ không?
2. Transaction trước đã chắc chắn rollback chưa?
3. Có thể chạy lại toàn bộ logic với một snapshot mới không?
4. Nếu lần trước thực ra đã commit, chạy lại có tạo tác dụng phụ trùng không?
5. Có còn đủ thời gian trong deadline của yêu cầu không?

### 3.2. Idempotency là thuộc tính của thao tác nghiệp vụ

Một thao tác được xem là idempotent khi thực hiện cùng một ý định nhiều lần tạo ra **hiệu ứng cuối cùng tương đương một lần thực hiện** theo hợp đồng đã định nghĩa.

Ví dụ về cập nhật trạng thái:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT';
```

Gán trạng thái sang `CANCELLED` có thể được thiết kế theo hướng idempotent: sau lần đầu, lần sau không còn hàng ở trạng thái `PENDING_PAYMENT` để chuyển tiếp. Nhưng nếu mỗi lần gọi lại còn cộng tồn kho, gửi email hoặc hoàn tiền mà không kiểm soát, toàn bộ thao tác **vẫn không idempotent**.

Ví dụ không idempotent:

```sql
UPDATE inventory
SET available = available + 1
WHERE product_id = 501;
```

Chạy một lần cộng 1; chạy hai lần cộng 2. Nếu đây là bước hoàn kho khi hủy đơn, yêu cầu hủy lặp có thể hoàn hàng hai lần.

### 3.3. Idempotent không có nghĩa câu SQL không thay đổi gì lần thứ hai

Một yêu cầu idempotent có thể:

- Lần đầu tạo đơn và trả mã đơn.
- Lần hai không tạo thêm đơn nhưng đọc lại mã đơn đã tạo.
- Lần ba trả lại cùng kết quả đã lưu.

Các lần gọi không nhất thiết trả cùng thời điểm hoặc cùng metadata vận chuyển, nhưng **hiệu ứng nghiệp vụ cốt lõi** phải theo hợp đồng. Nếu response chứa dữ liệu thay đổi theo thời gian, cần định nghĩa rõ phần nào được phát lại từ kết quả gốc và phần nào được đọc mới.

### 3.4. Bốn thuật ngữ cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| **At-most-once** | Một thông điệp/thao tác được xử lý tối đa một lần; có thể mất nếu không xử lý được. |
| **At-least-once** | Hệ thống tiếp tục gửi lại cho tới khi có xác nhận phù hợp; thông điệp có thể đến nhiều lần. |
| **Idempotent processing** | Xử lý lặp cùng một định danh yêu cầu không tạo thêm hiệu ứng ngoài ý muốn. |
| **Exactly-once effect** | Hiệu ứng nghiệp vụ quan sát được chỉ xuất hiện một lần theo phạm vi hệ thống và hợp đồng xác định. |

Trong hệ phân tán, truyền thông điệp “chính xác một lần” xuyên qua mạng, DBMS và dịch vụ ngoài rất khó bảo đảm như một thuộc tính tuyệt đối. Thiết kế phổ biến là **at-least-once delivery + xử lý idempotent + khóa duy nhất/đối soát** để đạt hiệu ứng nghiệp vụ một lần trong phạm vi đã xác định.

Không nên quảng cáo “exactly once” mà không nói rõ **một lần ở đâu, đối với định danh nào, trong thời gian lưu key bao lâu và có bao gồm dịch vụ bên ngoài không**.

## 4. Phân loại lỗi trước khi retry

### 4.1. Lỗi nghiệp vụ: không retry tự động

Ví dụ:

- Sản phẩm hết hàng.
- Khách không có quyền đặt hàng.
- Báo giá đã hết hạn.
- Số lượng không hợp lệ.
- Đơn đã thanh toán nên không thể hủy theo luồng hiện tại.
- Khóa duy nhất bị vi phạm vì người dùng thực sự gửi một mã nghiệp vụ trùng không được phép.

Đây là kết quả hoặc lỗi cần được giải quyết bằng **thay đổi đầu vào hoặc quy trình nghiệp vụ**, không phải chờ một chút rồi gửi lại y nguyên vô hạn.

### 4.2. Lỗi tạm thời và transaction đã biết rollback

Ví dụ:

- DBMS phát hiện deadlock và hủy một transaction.
- DBMS trả serialization failure vì lịch giao dịch không đáp ứng mức cô lập.
- Một số lock timeout khiến transaction bị hủy theo cấu hình/DBMS.
- Kết nối thất bại trước khi lệnh ghi được gửi đến server.

Những trường hợp này có thể retry, nhưng cần xác nhận transaction cũ đã kết thúc hoặc rollback, rồi chạy lại **toàn bộ đơn vị công việc**.

### 4.3. Kết quả chưa xác định

Tình huống nguy hiểm nhất:

1. Ứng dụng gửi `COMMIT`.
2. DBMS commit thành công.
3. Kết nối đứt trước khi client nhận xác nhận.

Client chỉ thấy lỗi mạng. Nó không thể suy ra transaction đã rollback.

```mermaid
flowchart TD
    A["Client gửi COMMIT"] --> B{"Nhận được xác nhận?"}
    B -->|"Có"| C["Kết quả đã xác nhận"]
    B -->|"Không / timeout"| D["Kết quả chưa xác định"]
    D --> E["Tra cứu bằng idempotency key"]
    E --> F{"Đã có kết quả hoàn tất?"}
    F -->|"Có"| G["Trả lại kết quả đã lưu"]
    F -->|"Không"| H["Retry cùng key theo chính sách"]
```

Không được mặc định **timeout = rollback**. Đây là lý do một idempotency key ổn định rất quan trọng.

### 4.4. Bảng phân loại hành động

| Loại lỗi | Ví dụ | Retry tự động? | Cách xử lý |
|---|---|---|---|
| Đầu vào sai | Số lượng âm, thiếu mã khách | Không | Trả lỗi xác thực. |
| Từ chối nghiệp vụ | Hết hàng, báo giá hết hạn | Không retry mù quáng | Trả kết quả nghiệp vụ; khách có thể tạo ý định mới. |
| Vi phạm constraint do dữ liệu/logic | FK, CHECK, UNIQUE không mong muốn | Thường không | Sửa dữ liệu hoặc lỗi lập trình; không lặp vô hạn. |
| Deadlock | DBMS hủy một transaction | Có thể | Rollback và retry toàn transaction có giới hạn. |
| Serialization failure | Lịch không tuần tự hóa | Có thể | Chạy lại toàn transaction với snapshot mới. |
| Lock timeout | Không lấy được khóa đúng hạn | Tùy chính sách | Kiểm tra trạng thái transaction, backoff và retry nếu phù hợp. |
| DB unavailable trước khi ghi | Kết nối không thiết lập được | Có thể | Retry có giới hạn trong deadline. |
| Mất kết nối khi đang commit | Không biết commit thành công chưa | Không retry như giao dịch mới | Tra cứu/retry cùng idempotency key. |
| Lỗi quyền hoặc cú pháp | Permission denied, SQL syntax error | Không | Sửa triển khai/cấu hình. |

## 5. Khi transaction thất bại, phải retry phạm vi nào?

### 5.1. Vì sao không chỉ chạy lại câu SQL cuối?

Giả sử transaction đặt hàng:

1. Đọc giá và trạng thái sản phẩm.
2. Kiểm tra số lượng còn bán.
3. Trừ tồn kho.
4. Tạo đơn.
5. Tạo dòng đơn.
6. Ghi kết quả request.
7. Commit.

Nếu DBMS báo serialization failure ở bước cuối, các kết quả đọc trước đó có thể không còn phù hợp. Retry riêng câu `INSERT order_items` sẽ bỏ qua những quyết định đã được đưa ra từ snapshot cũ.

**Đơn vị retry phải bao gồm toàn bộ logic cần nhất quán**: bắt đầu transaction mới, đọc lại dữ liệu, kiểm tra lại điều kiện, thực hiện các thay đổi và commit lại.

### 5.2. Ví dụ transaction trừ tồn kho

```sql
-- PostgreSQL: ví dụ transaction cho một sản phẩm.
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Ứng dụng kiểm tra số hàng được cập nhật.
-- Nếu bằng 0: ROLLBACK và trả kết quả hết hàng/không hợp lệ.

INSERT INTO orders (
    order_id, customer_id, status
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT'
);

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
VALUES (
    :order_id, 1, :product_id, :quantity, :confirmed_unit_price
);

COMMIT;
```

Nếu có deadlock hoặc serialization failure khiến transaction rollback, ứng dụng phải bắt đầu **transaction mới** và thực hiện lại từ đầu. Ở lần thử mới:

- Giá/báo giá cần được xác thực lại theo quy tắc chốt giá.
- Tồn kho cần được kiểm tra lại.
- Trạng thái đơn và quyền khách cần được đọc lại.
- Mọi thay đổi trước transaction đã rollback không được giả định vẫn tồn tại.

Ví dụ DDL và tên cột chỉ mang tính minh họa; hệ thật cần khóa chính được sinh đúng, request key, nhiều dòng hàng, ràng buộc và các quy tắc giá/thuế.

### 5.3. Không ngủ/chờ trong khi còn giữ transaction và khóa

Một anti-pattern:

```text
BEGIN
  lấy khóa tồn kho
  gặp lỗi tạm thời
  SLEEP 5 giây
  thử lại câu SQL trong cùng transaction
COMMIT
```

Nếu transaction vẫn giữ khóa hoặc đã bị DBMS đánh dấu lỗi, cách làm này vừa không khôi phục được trạng thái đúng vừa giữ tài nguyên lâu hơn.

Quy trình đúng thường là:

1. Rollback/để DBMS kết thúc transaction lỗi.
2. Đóng hoặc trả kết nối theo quy tắc pool.
3. Chờ backoff **ngoài transaction**.
4. Mở transaction mới.
5. Chạy lại toàn bộ logic.

## 6. Idempotency key: định danh một ý định nghiệp vụ

### 6.1. Key được tạo cho một lần xác nhận, không phải mỗi lần gửi

Client tạo một key duy nhất cho **một ý định checkout**. Nếu request timeout và cần gửi lại, client dùng lại đúng key đó.

- Cùng giỏ hàng, cùng lần xác nhận, retry do timeout: **giữ nguyên key**.
- Khách thay đổi số lượng hoặc xác nhận một đơn mới: tạo **key mới**.
- Client không tạo key mới chỉ vì không nhận được phản hồi; nếu làm vậy, server không thể biết đó là lần gửi lại hay một ý định khác.

Key có thể là UUID ngẫu nhiên hoặc chuỗi định danh khó đoán. Không dùng số tăng đơn giản có thể bị đoán nếu key cũng được dùng để truy vấn kết quả.

### 6.2. Phạm vi duy nhất của key

Không nhất thiết mọi khách trong toàn hệ thống phải dùng một không gian key chung. Có thể chọn khóa tổng hợp:

```text
(customer_id, operation_name, idempotency_key)
```

hoặc:

```text
(tenant_id, endpoint_or_operation, idempotency_key)
```

Phạm vi phải đủ để:

- Hai khách khác nhau không xung đột ngoài ý muốn.
- Hai loại thao tác khác nhau không vô tình dùng chung key.
- Cùng một ý định retry luôn tìm lại đúng bản ghi.

Nếu key có thể được dùng xuyên nhiều tenant, không được bỏ tenant/scope khỏi ràng buộc duy nhất.

### 6.3. Cùng key nhưng payload khác là lỗi

Giả sử lần đầu key `K1` gửi:

```json
{
  "product_id": 501,
  "quantity": 1
}
```

Sau đó client vô tình dùng lại `K1` nhưng gửi số lượng 5. Nếu server chỉ nhìn key và trả kết quả cũ, người dùng sẽ khó hiểu; nếu server tạo yêu cầu mới, idempotency bị phá vỡ.

Cần lưu **request fingerprint** (dấu vân tay yêu cầu), thường là hash từ biểu diễn chuẩn hóa của payload và các thuộc tính ảnh hưởng nghiệp vụ. Khi key đã tồn tại:

- Fingerprint giống nhau: cùng một ý định, có thể phát lại kết quả.
- Fingerprint khác nhau: từ chối tái sử dụng key cho nội dung khác.

Chuẩn hóa payload trước khi hash: thứ tự trường JSON, biểu diễn số, tiền tệ, danh sách dòng hàng đã gộp, phiên bản API và những thuộc tính có ý nghĩa. Không đưa các trường không ảnh hưởng nghiệp vụ như timestamp telemetry vào hash nếu chúng thay đổi mỗi lần retry.

## 7. Lưu kết quả idempotency cùng dữ liệu nghiệp vụ

Một thiết kế thường dùng là bảng ghi nhận yêu cầu:

```sql
-- PostgreSQL: schema minh họa.
CREATE TABLE idempotency_records (
    customer_id BIGINT NOT NULL,
    operation_name VARCHAR(40) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_fingerprint BYTEA NOT NULL,
    state VARCHAR(16) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED')),
    order_id BIGINT REFERENCES orders(order_id),
    response_status INTEGER,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (customer_id, operation_name, idempotency_key),
    CHECK (
        state <> 'COMPLETED'
        OR (response_status IS NOT NULL AND response_body IS NOT NULL)
    )
);
```

Ý nghĩa:

- `customer_id` và `operation_name` giới hạn phạm vi key.
- `idempotency_key` định danh một ý định.
- `request_fingerprint` phát hiện cùng key nhưng payload khác.
- `state` biểu diễn trạng thái xử lý.
- `order_id` liên kết tới hiệu ứng nghiệp vụ.
- `response_status` và `response_body` cho phép trả lại kết quả đã ghi.
- Khóa chính tổng hợp ngăn hai bản ghi cùng scope và key.

Trong mô hình **một transaction nguyên tử**, hàng `PROCESSING` được chèn, đơn được tạo, rồi hàng đó được cập nhật thành `COMPLETED` **trước cùng một COMMIT**. Transaction khác không nhìn thấy hàng chưa commit. Nếu transaction lỗi và rollback, cả hàng idempotency lẫn đơn/tồn kho đều rollback.

Vì vậy, ở thiết kế này **không được commit một hàng PROCESSING rồi bỏ dở**. Nếu muốn lưu trạng thái xử lý riêng qua nhiều transaction, cần một mô hình khác có lease, owner token, timeout và quy trình phục hồi; phần 10 sẽ phân tích.

Bảng trên là ví dụ PostgreSQL: `BYTEA` và `JSONB` là kiểu đặc thù. DBMS khác cần kiểu tương đương và cú pháp riêng.

## 8. Quy trình tạo đơn idempotent trong một transaction

### 8.1. Luồng xử lý

```mermaid
flowchart TD
    A["Nhận request + key K + fingerprint H"] --> B["BEGIN"]
    B --> C["Thử đăng ký (scope, K) với UNIQUE"]
    C --> D{"Đăng ký key thành công?"}
    D -->|"Có"| E["Kiểm tra tồn kho và tạo đơn"]
    E --> F["Lưu response và đánh dấu COMPLETED"]
    F --> G["COMMIT"]
    G --> H["Trả kết quả đã lưu"]
    D -->|"Không"| I["Đọc record hiện có"]
    I --> J{"Fingerprint khớp?"}
    J -->|"Không"| K["Từ chối: key đã dùng cho payload khác"]
    J -->|"Có"| L["Trả lại kết quả đã lưu"]
```

### 8.2. SQL đăng ký key

Với PostgreSQL, có thể dùng `INSERT ... ON CONFLICT DO NOTHING RETURNING` để thử giành quyền xử lý:

```sql
INSERT INTO idempotency_records (
    customer_id,
    operation_name,
    idempotency_key,
    request_fingerprint,
    state
)
VALUES (
    :customer_id,
    'CREATE_ORDER',
    :idempotency_key,
    :request_fingerprint,
    'PROCESSING'
)
ON CONFLICT (customer_id, operation_name, idempotency_key)
DO NOTHING
RETURNING customer_id;
```

Nếu trả về một hàng, transaction hiện tại đã tạo bản ghi key và là bên thực hiện luồng tạo đơn.

Nếu không trả về hàng, key đã tồn tại hoặc một transaction khác đang cạnh tranh đăng ký key. Ứng dụng đọc record hiện có trong câu lệnh tiếp theo, so fingerprint và lấy kết quả đã hoàn tất.

**Cần hiểu cơ chế cạnh tranh:** khi một transaction khác đang chèn cùng unique key nhưng chưa commit, PostgreSQL có thể phải chờ kết quả của transaction đó trước khi quyết định xung đột. Nếu transaction đầu commit, transaction sau không chèn được; nếu transaction đầu rollback, transaction sau có thể chèn thành công. Ở mức cô lập cao hơn hoặc khi có serialization failure, ứng dụng vẫn phải xử lý lỗi và retry theo đúng chính sách.

### 8.3. Luồng của bên đã giành key

Sau khi lệnh đăng ký key trả về một hàng:

```sql
-- PostgreSQL: phần còn lại chạy trong cùng transaction.
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Ứng dụng phải xác nhận đúng 1 hàng được cập nhật.
-- Nếu 0 hàng: không tạo đơn thành công; rollback hoặc lưu
-- một kết quả từ chối cuối cùng theo hợp đồng idempotency.

INSERT INTO orders (
    customer_id,
    status,
    created_at
)
VALUES (
    :customer_id,
    'PENDING_PAYMENT',
    CURRENT_TIMESTAMP
)
RETURNING order_id;

-- Chèn các dòng order_items theo báo giá đã xác nhận.
-- Ứng dụng tạo response có order_id vừa nhận.

UPDATE idempotency_records
SET state = 'COMPLETED',
    order_id = :new_order_id,
    response_status = 201,
    response_body = :response_json,
    completed_at = CURRENT_TIMESTAMP
WHERE customer_id = :customer_id
  AND operation_name = 'CREATE_ORDER'
  AND idempotency_key = :idempotency_key;

COMMIT;
```

Các lệnh trên là **khung SQL kết hợp điều phối của ứng dụng**, không phải một script độc lập có thể chạy nguyên văn: ứng dụng cần lấy `order_id` từ `RETURNING`, chèn đúng các dòng hàng, kiểm tra số hàng cập nhật và tạo response. Mọi thay đổi nghiệp vụ và kết quả idempotency phải cùng transaction.

Nếu chèn dòng hàng hoặc cập nhật record idempotency thất bại, rollback sẽ hủy cả việc trừ kho và tạo đơn. Không được trả HTTP thành công trước khi commit đã được xác nhận.

### 8.4. Luồng của request trùng

Nếu không giành được key, đọc bản ghi hiện có:

```sql
SELECT request_fingerprint,
       state,
       order_id,
       response_status,
       response_body
FROM idempotency_records
WHERE customer_id = :customer_id
  AND operation_name = 'CREATE_ORDER'
  AND idempotency_key = :idempotency_key;
```

Xử lý:

1. Không tìm thấy record do transaction cạnh tranh vừa rollback hoặc trạng thái đã thay đổi: áp dụng retry có giới hạn với **cùng key**.
2. Fingerprint không khớp: trả lỗi xung đột key/payload; không thực hiện đơn mới.
3. Fingerprint khớp và state `COMPLETED`: trả lại response đã lưu.
4. Record ở `PROCESSING` đã commit trong một thiết kế nhiều transaction: không tự chạy lại ngay; kiểm tra lease/owner và quy trình phục hồi.

Trong mô hình nguyên tử ở phần này, trạng thái `PROCESSING` bình thường chỉ tồn tại bên trong transaction chưa commit. Nếu ứng dụng đọc được một record `PROCESSING` đã commit, đó là dấu hiệu luồng triển khai đã dùng mô hình nhiều transaction hoặc đã commit không đúng hợp đồng; cần xử lý rõ, không coi đó là kết quả hoàn tất.

### 8.5. Nên lưu kết quả nghiệp vụ nào?

Tùy API, có thể lưu:

- Mã đơn và trạng thái tạo đơn.
- Mã phản hồi HTTP hoặc loại kết quả.
- Các trường response cần phát lại ổn định.
- Thời điểm hoàn tất.
- Fingerprint và scope.

Không nên lưu toàn bộ request/response có dữ liệu cá nhân hoặc bí mật nếu không cần. Chỉ giữ dữ liệu đủ để phát lại kết quả và phục vụ đối soát, theo chính sách bảo mật/lưu giữ.

Cần quyết định cả **kết quả từ chối nghiệp vụ** có được lưu không. Ví dụ, nếu key K nhận kết quả “hết hàng” đã xác định, lần gửi lại cùng key có thể trả lại đúng kết quả đó; nếu khách muốn thử mua sau khi hàng nhập thêm, họ tạo một ý định mới với key mới. Chính sách phải nhất quán với API.

## 9. Timeout khi COMMIT: đừng đoán transaction đã rollback

### 9.1. Kết quả commit không xác định

Kịch bản:

```text
Client/API                    Database
   |                             |
   |------ BEGIN --------------->|
   |------ INSERT order -------->|
   |------ INSERT idempotency -->|
   |------ COMMIT -------------->|
   |                             | COMMIT thành công
   |<----- connection lost ------X
   |
   | Client chỉ thấy timeout
```

Ứng dụng không nhận được xác nhận, nhưng database có thể đã commit. Nếu tạo key mới và gửi yêu cầu khác, có thể tạo đơn thứ hai.

### 9.2. Cách khôi phục

1. Giữ nguyên idempotency key và fingerprint của ý định ban đầu.
2. Dùng kết nối mới hoặc request mới để tra cứu record.
3. Nếu record `COMPLETED` tồn tại và fingerprint khớp, trả lại kết quả đã lưu.
4. Nếu không thấy record, không kết luận ngay transaction cũ chắc chắn rollback; nó có thể còn đang xử lý hoặc transaction cũ chưa được xác định.
5. Thử đăng ký lại **cùng key**. Unique constraint là cơ chế phân xử giữa transaction cũ và mới; áp dụng timeout và xử lý chờ.
6. Nếu kết quả vẫn chưa xác định, trả trạng thái đang xử lý/timeout có thể thử lại, không tạo một key mới.

### 9.3. Vì sao khóa duy nhất quan trọng hơn một SELECT kiểm tra trước?

Mẫu không an toàn:

```sql
SELECT 1
FROM idempotency_records
WHERE customer_id = :customer_id
  AND idempotency_key = :key;

-- Nếu không thấy hàng, ứng dụng INSERT.
```

Hai session có thể cùng chạy SELECT, cùng không thấy hàng rồi cùng INSERT. **Kiểm tra trước không thay thế ràng buộc duy nhất**.

Khóa chính/UNIQUE trên scope và key là điểm phân xử cuối cùng. Mọi luồng tạo record phải xử lý xung đột theo cùng hợp đồng.

## 10. PROCESSING tồn tại qua nhiều transaction: mô hình có lease

Có hệ thống cần ghi nhận yêu cầu ngay khi nhận để theo dõi một công việc dài. Khi đó không thể giữ một transaction database mở suốt vài phút hoặc vài giờ. Hệ thống có thể:

1. Transaction ngắn tạo record `PROCESSING` và commit.
2. Worker nhận quyền xử lý qua lease/owner token.
3. Worker thực hiện các bước, có thể gọi dịch vụ ngoài.
4. Khi hoàn tất, worker ghi kết quả `COMPLETED`.
5. Nếu worker chết, lease hết hạn và worker khác có thể phục hồi.

Mô hình này **khác** với idempotency record được ghi và hoàn tất trong cùng transaction. Nó cần thêm quy tắc:

- `lease_owner` hoặc token duy nhất cho worker đang giữ quyền.
- `lease_expires_at` và cơ chế gia hạn.
- Số lần thử và trạng thái lỗi.
- Quy trình lấy lại lease đã hết hạn.
- Cách bảo đảm hai worker không cùng hoàn tất hiệu ứng.
- Idempotency riêng cho mọi ngoại tác đã xảy ra trước khi worker chết.

Ví dụ bảng khái niệm:

```sql
CREATE TABLE async_requests (
    request_id UUID PRIMARY KEY,
    request_fingerprint BYTEA NOT NULL,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    lease_owner UUID,
    lease_expires_at TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0),
    result_reference VARCHAR(200),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đây là schema minh họa cho **job dài**, không thay thế bảng idempotency của checkout nguyên tử. Việc claim job phải là một thao tác nguyên tử có điều kiện, chẳng hạn cập nhật lease nếu trạng thái còn pending hoặc lease đã hết hạn. Worker cũ phải kiểm tra token khi ghi kết quả để không ghi đè kết quả của worker mới.

**Không dùng thời gian hết hạn lease làm bằng chứng worker cũ chắc chắn đã dừng.** Worker cũ có thể chỉ bị chậm hoặc mất kết nối tạm thời rồi tiếp tục chạy. Fencing token/owner version và idempotency ở đích nhận giúp ngăn worker cũ tạo tác dụng phụ sau khi mất quyền.

## 11. Thao tác nào idempotent, thao tác nào không?

| Thao tác | Có thể lặp an toàn? | Điều kiện/ghi chú |
|---|---|---|
| Đọc một đơn theo ID | Thường có | Kết quả có thể thay đổi theo thời gian; không tạo hiệu ứng ghi. |
| Đặt trạng thái thành CANCELLED | Có thể | Cần chuyển trạng thái có điều kiện và không lặp tác dụng phụ. |
| Cộng tồn kho thêm 1 | Không | Mỗi lần gọi đều tăng thêm. |
| Trừ tồn kho thêm 1 | Không | Có thể trừ nhiều lần. |
| Tạo đơn mới | Không mặc định | Cần idempotency key và UNIQUE. |
| Ghi một sự kiện với event_id duy nhất | Có thể | Đích nhận phải có deduplication bằng event_id. |
| Gửi email | Không mặc định | Retry có thể gửi nhiều email; cần provider key hoặc kiểm soát trạng thái gửi. |
| Gọi cổng thanh toán để thu tiền | Không mặc định | Dùng idempotency key của nhà cung cấp và đối soát giao dịch. |
| Ghi nhận webhook vào inbox với unique event ID | Có thể | Xử lý cùng event ID không tạo hiệu ứng lần hai. |
| Ghi đè một cấu hình thành giá trị xác định | Thường có | Nhưng audit/version và thông báo phụ có thể lặp. |

### 11.1. Gán giá trị và cộng/trừ giá trị khác nhau

Gán trạng thái:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT';
```

Cộng tồn kho:

```sql
UPDATE inventory
SET available = available + :quantity
WHERE product_id = :product_id;
```

Câu đầu có điều kiện trạng thái để một đơn chỉ chuyển từ pending sang cancelled một lần. Câu thứ hai không có khóa nghiệp vụ chống lặp; mỗi lần chạy đều cộng thêm. Nếu hoàn kho gắn với hủy đơn, chỉ transaction thực hiện chuyển trạng thái thành công mới được hoàn kho.

### 11.2. Chặn hoàn kho hai lần

Một mẫu trong cùng transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;

-- Chỉ nếu RETURNING trả đúng một hàng:
-- cộng lại tồn kho theo các order_items của đơn.
-- Nếu không có hàng, không hoàn kho.

COMMIT;
```

Ứng dụng phải điều khiển nhánh dựa trên số hàng trả về. Nếu câu lệnh hoàn kho lỗi, rollback cả thay đổi trạng thái. Lần hủy tiếp theo không còn chuyển được từ `PENDING_PAYMENT` nên không thực hiện hoàn kho lần hai.

Đây là ví dụ minh họa; với đơn nhiều dòng, cần cộng lại đúng từng sản phẩm, gộp dòng trùng và xử lý khóa theo thứ tự nhất quán.

## 12. Retry và hệ thống bên ngoài: transactional outbox

### 12.1. Vì sao không gọi dịch vụ ngoài trong transaction đang giữ khóa?

Một procedure hoặc API có thể:

1. Trừ tồn kho.
2. Tạo đơn.
3. Gọi cổng thanh toán.
4. Gửi email xác nhận.
5. Commit.

Nếu dịch vụ thanh toán đã thu tiền nhưng bước ghi database lỗi, rollback không thể tự hoàn tiền. Nếu database commit nhưng email gửi thất bại, đơn đã có nhưng email chưa đi.

Một transaction ACID thông thường chỉ bảo vệ các thay đổi thuộc **cùng phạm vi transaction của DBMS**. Nó không biến API HTTP, email và message broker thành một phần rollback nguyên tử.

### 12.2. Ghi sự kiện outbox cùng transaction

Tạo bảng:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(40) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

Trong transaction tạo đơn:

```sql
BEGIN;

-- Cập nhật tồn kho và tạo order/order_items.

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload
)
VALUES (
    :event_id,
    'ORDER',
    :order_id,
    'OrderCreated',
    :event_payload
);

COMMIT;
```

Đơn và sự kiện outbox cùng commit hoặc cùng rollback. Worker đọc các sự kiện chưa xuất bản và gửi sang broker/dịch vụ khác sau khi transaction kết thúc.

### 12.3. Outbox thường giao ít nhất một lần

Worker có thể:

1. Gửi event thành công tới broker.
2. Bị crash trước khi cập nhật `published_at`.
3. Khởi động lại và gửi event lần nữa.

Do đó outbox **không tự bảo đảm message chỉ đến một lần**. Nó bảo đảm sự kiện không bị tách rời khỏi transaction ghi nghiệp vụ theo thiết kế; bên nhận vẫn phải xử lý lặp an toàn.

Một mẫu claim event có thể dùng khóa/lease hoặc trạng thái xử lý để nhiều worker không cùng claim một lô. Tuy nhiên, crash giữa gửi và đánh dấu vẫn có thể gây gửi lặp; consumer phải deduplicate.

### 12.4. Inbox/deduplication ở bên nhận

Bên nhận có thể lưu event ID đã xử lý:

```sql
CREATE TABLE inbox_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong một transaction ở consumer:

1. Thử chèn `(consumer_name, event_id)`.
2. Nếu chèn thành công, áp dụng thay đổi nghiệp vụ.
3. Commit cả inbox record và hiệu ứng nghiệp vụ.
4. Nếu unique conflict, event đã xử lý; bỏ qua tác dụng phụ lặp.

Điều kiện quan trọng: **inbox insert và cập nhật nghiệp vụ của consumer phải cùng transaction** trên DBMS của consumer. Nếu chèn inbox commit trước rồi consumer crash trước khi cập nhật nghiệp vụ, event có thể bị coi là đã xử lý dù hiệu ứng chưa xảy ra.

### 12.5. Thanh toán cần idempotency ở nhà cung cấp

Khi gọi API cổng thanh toán, hãy dùng idempotency key mà nhà cung cấp hỗ trợ nếu có, với phạm vi và thời hạn do họ quy định. Lưu mã giao dịch phía nhà cung cấp, trạng thái và đối soát webhook.

Không giả định key nội bộ của ứng dụng tự ngăn nhà cung cấp thu tiền hai lần. Đây là **hai ranh giới idempotency khác nhau**:

- Key nội bộ bảo vệ tạo đơn/ghi DBMS.
- Key phía cổng thanh toán bảo vệ yêu cầu thu tiền tại nhà cung cấp.
- Event ID bảo vệ xử lý webhook/message ở consumer.

## 13. Chính sách retry: backoff, jitter và deadline

### 13.1. Vì sao không retry liên tục ngay lập tức?

Nếu DBMS đang quá tải, hàng nghìn client cùng nhận timeout rồi lập tức gửi lại, số request tăng mạnh và làm hệ thống càng quá tải. Đây là **retry storm**.

Thay vì thử lại ngay, dùng exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó:

- `d_0` là thời gian chờ ban đầu.
- `n` là số lần retry đã thực hiện, bắt đầu từ 0.
- `d_max` là mức chờ tối đa.

### 13.2. Thêm jitter để tránh đồng loạt retry

Có thể dùng full jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

Mỗi client chờ một khoảng ngẫu nhiên trong giới hạn đã tính. Điều này giảm khả năng nhiều client cùng retry ở một thời điểm.

Ví dụ chính sách minh họa:

| Lần retry | Mức trần backoff | Thời gian chờ thực tế |
|---:|---:|---|
| 1 | 100 ms | Ngẫu nhiên 0–100 ms |
| 2 | 200 ms | Ngẫu nhiên 0–200 ms |
| 3 | 400 ms | Ngẫu nhiên 0–400 ms |
| 4 | 800 ms | Ngẫu nhiên 0–800 ms |
| 5 | 1.000 ms (cap) | Ngẫu nhiên 0–1.000 ms |

Các con số chỉ để minh họa; phải điều chỉnh theo độ trễ DBMS, loại request và deadline của ứng dụng.

### 13.3. Giới hạn số lần và tổng thời gian

Một chính sách retry nên có:

- **Max attempts:** số lần thử tối đa, tính cả lần đầu hay chỉ retry phải được định nghĩa rõ.
- **Deadline:** tổng thời gian client/server cho phép thao tác.
- **Retry budget:** giới hạn tỷ lệ retry để không khuếch đại sự cố.
- **Backoff cap:** giới hạn thời gian chờ một lần.
- **Jitter:** giảm đồng bộ.
- **Cancellation:** nếu client hủy yêu cầu, ứng dụng xử lý transaction/worker theo quy tắc rõ.
- **Retry classification:** chỉ retry các lỗi được xác định phù hợp.

Không để mỗi tầng tự retry nhiều lần mà không biết tầng khác cũng retry. Ví dụ API retry 3 lần, repository retry 3 lần và driver retry 3 lần có thể biến một request thành hàng chục lần thực thi.

### 13.4. Deadline phải truyền xuyên các tầng

Nếu API có deadline 3 giây, một retry không nên chờ 2 giây rồi bắt đầu transaction mới dù không còn thời gian hoàn tất. Hãy truyền deadline/cancellation context đến tầng truy cập DBMS, giới hạn thời gian lấy kết nối, chờ khóa và thực thi SQL.

**Không bắt đầu lần thử mới khi thời gian còn lại không đủ** để hoàn tất hợp lý. Có thể trả trạng thái tạm thời để client retry cùng key sau.

## 14. Phân loại lỗi theo DBMS và driver

Mã lỗi cụ thể khác nhau; ứng dụng nên phân loại dựa trên **SQLSTATE hoặc mã lỗi có cấu trúc từ driver**, không dò chuỗi thông báo.

| DBMS | Ví dụ lỗi thường cần nhận diện | Hướng xử lý |
|---|---|---|
| PostgreSQL | `40001` serialization_failure; `40P01` deadlock_detected. | Rollback và retry toàn transaction nếu thao tác an toàn. |
| MySQL InnoDB | Error 1213 deadlock; 1205 lock wait timeout. | Xác định transaction đã bị rollback tới đâu theo lỗi/cấu hình, kết thúc transaction đúng cách rồi mới retry. |
| SQL Server | Error 1205 deadlock victim. | Transaction nạn nhân bị rollback; retry toàn đơn vị công việc theo chính sách. |
| SQLite | `SQLITE_BUSY` hoặc `SQLITE_LOCKED` trong các tình huống tranh chấp. | Áp dụng busy timeout/backoff; kiểm tra transaction và connection state. |
| Oracle Database | Một số lỗi deadlock hoặc serialization như `ORA-00060`, `ORA-08177`. | Xử lý theo mã lỗi, rollback phạm vi phù hợp và retry transaction. |

Đây là danh sách ví dụ, không phải bảng ánh xạ mọi lỗi sang “retry được”. Ví dụ lock timeout ở một DBMS có thể rollback statement hoặc transaction theo cấu hình/engine; ứng dụng phải biết **trạng thái transaction sau lỗi**.

### 14.1. Ba nhóm cần phân loại riêng

1. **Retryable and known-aborted:** DBMS xác nhận transaction thất bại/rollback; có thể bắt đầu transaction mới.
2. **Retryable before execution:** lỗi xảy ra trước khi DBMS thực hiện thao tác; có thể thử lại nếu đầu vào và deadline còn hợp lệ.
3. **Outcome unknown:** mất kết nối quanh commit hoặc sau khi server có thể đã commit; phải tra cứu idempotency key và không tạo key mới.

Một lỗi kết nối không đủ để phân loại nếu driver không cho biết câu lệnh đã được gửi đến server hay chưa.

## 15. Những điều không nên retry mù quáng

### 15.1. Không retry lỗi nghiệp vụ như lỗi hạ tầng

Nếu tồn kho bằng 0, retry liên tục không tạo ra hàng mới. Nếu khách không có quyền, retry không cấp thêm quyền. Nếu báo giá hết hạn, cần một báo giá mới và sự chấp nhận mới.

### 15.2. Không retry một yêu cầu với key mới sau timeout

Đổi key khiến server xem request là một ý định mới. Nếu request cũ đã commit, có thể tạo đơn/thu tiền lần hai. **Giữ nguyên key của cùng một ý định** trong toàn bộ retry.

### 15.3. Không retry một thao tác ghi không idempotent nếu chưa có hàng rào

Ví dụ:

```sql
UPDATE wallet
SET balance = balance - 100000
WHERE wallet_id = 10;
```

Nếu client không biết lệnh đã commit hay chưa rồi gửi lại, số dư có thể bị trừ hai lần. Cần transaction idempotency, operation ID, ledger entry có UNIQUE hoặc một cơ chế deduplication tương đương.

### 15.4. Không gửi email/thu tiền trực tiếp mỗi lần transaction retry

Nếu logic transaction gửi email trước khi commit rồi transaction bị deadlock, lần retry có thể gửi email lần nữa. Tương tự, gọi API thu tiền trong transaction rồi retry có thể thu trùng.

Ghi ý định gửi vào outbox trong transaction, sau đó worker gửi với event ID ổn định và cơ chế deduplication ở đích nhận.

### 15.5. Không coi mọi UNIQUE violation là request trùng hợp lệ

Một lỗi UNIQUE có thể đến từ:

- Idempotency key đã tồn tại.
- Mã khách hoặc SKU bị trùng do lỗi dữ liệu.
- Một khóa khác trong bảng bị vi phạm.
- Hai transaction cạnh tranh tạo cùng đối tượng.

Chỉ khi xác định đúng **constraint và scope** mới diễn giải thành “đây là retry của yêu cầu đã xử lý”. Không bắt mọi lỗi unique rồi trả lại kết quả bất kỳ.

## 16. Idempotency trong các luồng khác

### 16.1. Hủy đơn và hoàn kho

Mỗi lần hủy cần định danh nghiệp vụ hoặc dùng chuyển trạng thái có điều kiện. Chỉ transaction chuyển thành công từ `PENDING_PAYMENT` sang `CANCELLED` mới hoàn kho. Nếu hoàn tiền là thao tác bên ngoài, dùng key riêng cho refund và lưu kết quả nhà cung cấp.

### 16.2. Webhook thanh toán

Nhà cung cấp có thể gửi cùng một event nhiều lần. Lưu `provider_event_id` với UNIQUE, xác minh chữ ký và payload, rồi xử lý trạng thái đơn trong cùng transaction với inbox record.

Cùng event ID nhưng payload khác cần được ghi nhận như bất thường để điều tra; không nên âm thầm coi là cùng sự kiện.

### 16.3. Nhập dữ liệu theo lô

Một file import có thể được gửi lại do worker timeout. Có thể dùng:

- Batch ID ổn định.
- Khóa duy nhất trên nguồn + ID bản ghi.
- Bảng staging và trạng thái batch.
- Đối soát số hàng đã nhập.
- Ghi kết quả theo từng bản ghi hoặc từng lô có checkpoint.

Không chỉ đánh dấu “file đã xử lý” sau cùng nếu hệ thống có thể crash giữa chừng; cần biết chính xác phần nào đã commit và cách tiếp tục mà không nhân đôi.

### 16.4. Chuyển tiền và sổ cái

Một giao dịch chuyển tiền nên có **transfer_id** duy nhất. Các bút toán debit/credit gắn với transfer ID và có khóa duy nhất thích hợp. Retry cùng transfer ID trả lại kết quả đã ghi; transfer ID mới biểu thị một lệnh chuyển mới.

Không chỉ dựa vào số dư cuối để phát hiện trùng. Ledger event/entry là bằng chứng nghiệp vụ cần đối soát.

## 17. Thiết kế test cho retry và idempotency

### 17.1. Kiểm thử cùng key, cùng payload

Gửi cùng request 5 lần:

- Chỉ có một đơn được tạo.
- Tồn kho chỉ giảm một lần.
- Tất cả response hoàn tất trỏ tới cùng order ID.
- Bảng idempotency có một record cho scope và key.
- Không có outbox event trùng về hiệu ứng nghiệp vụ.

### 17.2. Cùng key, payload khác

1. Gửi key K với số lượng 1.
2. Gửi lại key K với số lượng 2.
3. Kỳ vọng server từ chối tái sử dụng key.
4. Đơn và tồn kho không thay đổi thêm.

Đây là test quan trọng để phát hiện client tái sử dụng key sai hoặc fingerprint không bao phủ thuộc tính nghiệp vụ.

### 17.3. Mô phỏng phản hồi mất sau commit

Test harness cần tạo tình huống:

1. Database commit đơn và idempotency record.
2. API cố ý không trả response hoặc cắt kết nối.
3. Client gửi lại cùng key.
4. API tra cứu record và trả kết quả cũ.
5. Kiểm tra số đơn, dòng hàng và tồn kho.

Đây là test trực tiếp cho **ambiguous commit**; chỉ test timeout trước khi transaction bắt đầu chưa đủ.

### 17.4. Mô phỏng deadlock/serialization failure

- Dùng hai session và khóa hàng theo thứ tự ngược để tạo deadlock.
- Hoặc tạo lịch giao dịch khiến Serializable phát hiện xung đột.
- Xác minh một transaction bị hủy.
- Retry toàn transaction với cùng idempotency key.
- Kiểm tra chỉ một hiệu ứng nghiệp vụ được commit.

### 17.5. Ma trận test

| ID | Tình huống | Kết quả cần đạt |
|---|---|---|
| T01 | Cùng key, cùng payload, gửi tuần tự | Phát lại cùng kết quả, không tạo thêm hiệu ứng. |
| T02 | Cùng key, cùng payload, gửi đồng thời | Chỉ một transaction thắng; request còn lại đọc kết quả. |
| T03 | Cùng key, payload khác | Từ chối xung đột, không thực hiện lần hai. |
| T04 | Transaction deadlock rồi retry | Chỉ một đơn và một lần trừ kho. |
| T05 | Serialization failure ở commit | Retry toàn transaction với snapshot mới. |
| T06 | Commit thành công, response bị mất | Request lặp lấy lại kết quả đã lưu. |
| T07 | Transaction rollback trước commit | Không còn đơn, không còn trừ kho, không có record hoàn tất. |
| T08 | Hủy đơn gửi hai lần | Chỉ hoàn kho một lần. |
| T09 | Webhook cùng event ID gửi nhiều lần | Consumer chỉ áp dụng một hiệu ứng. |
| T10 | Worker crash sau khi gửi outbox | Event có thể gửi lại nhưng consumer deduplicate. |
| T11 | Lease worker hết hạn khi worker cũ còn chạy | Fencing/owner token ngăn worker cũ ghi kết quả sai. |
| T12 | Hết deadline khi retry | Dừng thử, trả trạng thái phù hợp và giữ key cho lần tiếp tục. |
| T13 | UNIQUE violation ở constraint không liên quan | Không bị nhầm thành idempotent replay. |
| T14 | Key hết hạn/xóa record quá sớm | Test chứng minh rủi ro tạo hiệu ứng trùng và chính sách lưu giữ. |

## 18. Vận hành và quan sát retry

### 18.1. Chỉ số nên theo dõi

- Số request retry trên tổng request.
- Retry count theo endpoint, loại lỗi và DBMS.
- Tỷ lệ retry thành công và tỷ lệ hết retry budget.
- Số deadlock, serialization failure và lock timeout.
- Số request có kết quả commit chưa xác định.
- Số lần idempotency replay, key/payload mismatch.
- Số record PROCESSING quá thời gian dự kiến (nếu dùng mô hình job nhiều transaction).
- Outbox backlog, tuổi event cũ nhất, số lần publish.
- Inbox duplicate count và số lỗi consumer.
- Tỷ lệ request vượt deadline và thời gian chờ connection pool.

### 18.2. Log đủ để nối các lần retry

Mỗi lần thử nên có:

- Request/correlation ID.
- Idempotency key ở dạng được phép ghi log (có thể hash/che bớt).
- Transaction attempt number.
- Loại lỗi và mã lỗi DBMS/driver.
- Thời gian bắt đầu, thời gian chờ backoff, thời gian SQL/commit.
- Kết quả số hàng cập nhật và trạng thái commit nếu biết.
- Order ID hoặc operation ID khi đã xác định.

Không log mật khẩu, access token, toàn bộ payload cá nhân hoặc dữ liệu thanh toán nhạy cảm. Log phải đủ để điều tra mà không trở thành nguồn rò rỉ.

### 18.3. Theo dõi key và chính sách lưu giữ

Nếu xóa idempotency record quá sớm, một request cũ được gửi lại sau đó có thể tạo hiệu ứng mới. Thời gian giữ key cần phù hợp với:

- Thời gian client có thể retry.
- Thời gian message broker có thể redeliver.
- Thời hạn webhook retry từ nhà cung cấp.
- Quy trình đối soát và xử lý tranh chấp.
- Chính sách lưu trữ dữ liệu và quyền riêng tư.

Có thể lưu bản ghi đầy đủ trong thời gian cần thiết, rồi chuyển sang tombstone/dấu vết tối thiểu nếu nghiệp vụ yêu cầu chống tái xử lý lâu hơn. Việc xóa phải được kiểm thử và ghi rõ.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi timeout là transaction rollback | Tạo đơn hoặc thu tiền hai lần. | Tra cứu bằng idempotency key; không suy đoán trạng thái commit. |
| Retry chỉ câu SQL cuối | Dùng quyết định từ snapshot cũ, bỏ sót bước trước. | Retry toàn transaction sau rollback. |
| Tạo key mới cho mỗi lần gửi lại | Server coi mỗi lần là một ý định mới. | Giữ key ổn định cho cùng ý định. |
| Không lưu fingerprint | Cùng key có thể bị dùng cho payload khác. | Hash payload chuẩn hóa và từ chối mismatch. |
| Chỉ SELECT kiểm tra key rồi mới INSERT | Hai session có thể cùng thấy chưa có record. | UNIQUE/PK và xử lý xung đột nguyên tử. |
| Lưu idempotency record ở transaction riêng trước hiệu ứng | Record có thể PROCESSING mãi hoặc hiệu ứng không khớp trạng thái. | Cùng transaction cho thao tác ngắn; hoặc dùng lease/recovery rõ ràng cho job dài. |
| Commit trạng thái PROCESSING rồi không có lease | Không biết ai đang làm và khi nào phục hồi. | Owner token, lease, fencing và quy trình phục hồi. |
| Bắt mọi lỗi UNIQUE rồi trả response cũ | Nhầm lỗi dữ liệu khác thành request trùng. | Xác định đúng constraint/scope và fingerprint. |
| Retry mọi lỗi | Lặp vô hạn lỗi nghiệp vụ hoặc lỗi lập trình. | Phân loại retryable, permanent và ambiguous outcome. |
| Retry tức thời không giới hạn | Retry storm làm DBMS quá tải hơn. | Backoff, jitter, max attempts, deadline và retry budget. |
| Gửi email/thu tiền trong transaction rồi retry | Ngoại tác bị lặp dù DBMS rollback. | Outbox, provider idempotency và đối soát. |
| Đánh dấu inbox trước khi cập nhật nghiệp vụ ở transaction khác | Event có thể bị bỏ qua vĩnh viễn sau crash. | Inbox và hiệu ứng consumer cùng transaction. |
| Xóa key trước khi hết cửa sổ retry | Request cũ tạo hiệu ứng mới. | Chính sách retention phù hợp và tombstone khi cần. |
| Retry sau commit không rõ kết quả bằng key mới | Tạo giao dịch thứ hai. | Giữ nguyên key và tra cứu trạng thái. |
| Giả định outbox bảo đảm delivery đúng một lần | Consumer có thể nhận event lặp. | At-least-once + inbox/deduplication. |

## 20. Quy trình thiết kế retry an toàn

Khi một thao tác nghiệp vụ cần khả năng thử lại, hãy thực hiện:

1. **Định danh ý định:** xác định một lần checkout/chuyển tiền/hủy đơn bằng key ổn định.
2. **Định nghĩa payload:** xác định các trường tạo nên fingerprint; chuẩn hóa trước khi hash.
3. **Chọn scope và retention:** key duy nhất theo khách/tenant/operation, giữ đủ lâu.
4. **Xác định transaction boundary:** dữ liệu nghiệp vụ và idempotency result cần commit cùng nhau ở đâu?
5. **Định nghĩa trạng thái kết quả:** thành công, từ chối nghiệp vụ cuối cùng, đang xử lý, lỗi tạm thời, kết quả chưa xác định.
6. **Phân loại lỗi:** lỗi nào retry, lỗi nào dừng, lỗi nào cần tra cứu trước.
7. **Thiết kế cơ chế chống trùng:** UNIQUE, conditional update, request fingerprint, inbox/outbox hoặc provider key.
8. **Thiết kế retry policy:** max attempts, exponential backoff, jitter, deadline và retry budget.
9. **Tách ngoại tác:** ghi outbox trong transaction, thực hiện API/email sau commit với key riêng.
10. **Kiểm thử crash và cạnh tranh:** cùng key đồng thời, commit mất phản hồi, rollback, deadlock, worker chết.
11. **Theo dõi vận hành:** retry count, lock wait, duplicate, backlog, key mismatch và kết quả đối soát.
12. **Quy định lưu giữ:** xóa/ẩn danh record idempotency theo thời hạn đã xác định, không phá cửa sổ retry.

### Ma trận quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “có” | Hành động |
|---|---|---|
| DBMS xác nhận transaction đã rollback? | Có | Có thể retry toàn transaction nếu lỗi thuộc nhóm retryable. |
| Client không biết COMMIT thành công hay chưa? | Có | Tra cứu hoặc gửi lại cùng idempotency key. |
| Thao tác cộng/trừ hoặc tạo bản ghi mới? | Có | Cần operation key/constraint để chống hiệu ứng lặp. |
| Có gọi dịch vụ ngoài? | Có | Dùng outbox/saga và idempotency ở dịch vụ nhận. |
| Cùng key nhưng payload đổi? | Có | Từ chối tái sử dụng key. |
| Có trạng thái PROCESSING được commit riêng? | Có | Cần lease, owner token, fencing và recovery. |
| Retry có thể vượt deadline? | Có | Dừng retry và trả trạng thái có thể tiếp tục bằng cùng key. |

## 21. Bài tập tình huống

**Tình huống 1 — Mất phản hồi sau khi đặt hàng.** Database đã tạo đơn và commit, nhưng client timeout. Client nên gửi lại request với key mới hay key cũ?

**Gợi ý:** giữ nguyên key cũ vì vẫn là cùng ý định. Server tra cứu kết quả hoặc thử đăng ký cùng key để nhận kết quả đã commit mà không tạo đơn thứ hai.

**Tình huống 2 — Deadlock ở bước cuối.** Transaction đã trừ kho và tạo đơn, sau đó nhận deadlock trước commit. Có nên chỉ chạy lại lệnh INSERT dòng hàng không?

**Gợi ý:** không. Transaction đã rollback; chạy lại riêng câu cuối có thể thiếu các bước trước hoặc dùng dữ liệu cũ. Retry toàn transaction, đọc lại điều kiện và giữ cùng idempotency key.

**Tình huống 3 — Cùng key, số lượng khác.** Lần đầu gửi key K với số lượng 1, lần sau key K với số lượng 3. Server nên tạo đơn mới hay trả kết quả cũ?

**Gợi ý:** so fingerprint. Nếu payload khác, từ chối tái sử dụng key; người dùng phải tạo một ý định mới với key mới.

**Tình huống 4 — Cộng kho hai lần.** Hai worker cùng nhận sự kiện hủy đơn và mỗi worker chạy `available = available + quantity`. Cần bảo vệ ở đâu?

**Gợi ý:** inbox/deduplication theo event ID và transaction; hoặc chuyển trạng thái đơn có điều kiện, chỉ worker thắng mới hoàn kho. Hai thay đổi phải cùng transaction.

**Tình huống 5 — Hết hàng.** Một request nhận kết quả hết hàng. Có nên retry mỗi giây cho tới khi có hàng?

**Gợi ý:** không theo mặc định. Đây là kết quả nghiệp vụ, không phải lỗi tạm thời DBMS. Trả kết quả và để người dùng tạo ý định mới khi tồn kho thay đổi.

**Tình huống 6 — DBMS mất kết nối khi COMMIT.** Driver báo lỗi mạng, không cho biết server đã commit hay chưa. Có thể coi request thất bại và tạo key mới không?

**Gợi ý:** không. Kết quả chưa xác định; dùng key cũ để tra cứu/đăng ký lại, dựa vào UNIQUE và kết quả đã lưu để phân xử.

**Tình huống 7 — Worker gửi event rồi crash.** Worker gửi OrderCreated tới broker thành công, nhưng chết trước khi đánh dấu outbox published. Khi chạy lại, event được gửi lần nữa. Cần làm gì?

**Gợi ý:** chấp nhận at-least-once delivery và deduplicate ở consumer bằng event ID; inbox insert và cập nhật nghiệp vụ của consumer phải cùng transaction.

**Tình huống 8 — PROCESSING bị bỏ lại.** Một bảng request có hàng PROCESSING đã commit. Worker sở hữu request không còn hoạt động. Có thể xóa hàng rồi cho request mới chạy không?

**Gợi ý:** chưa. Cần lease, owner token, trạng thái, lịch sử attempt và kiểm tra các ngoại tác có thể đã xảy ra. Phục hồi phải bảo vệ khỏi worker cũ quay lại.

**Tình huống 9 — Retry storm.** Một đợt sự cố khiến 5.000 request cùng retry ngay lập tức. Tải database tăng mạnh hơn. Nên thay đổi gì?

**Gợi ý:** backoff lũy thừa có jitter, max attempts, deadline, retry budget, circuit breaker/giới hạn tải nếu phù hợp và tránh retry lồng nhiều tầng.

**Tình huống 10 — Lỗi UNIQUE không liên quan.** Request key chưa tồn tại nhưng INSERT sản phẩm bị trùng SKU. Ứng dụng bắt mọi unique violation và trả response đơn cũ. Đây là lỗi gì?

**Gợi ý:** phân loại sai constraint. Chỉ conflict đúng scope/key idempotency mới được coi là replay; lỗi SKU cần xử lý như lỗi dữ liệu/nghiệp vụ.

**Tình huống 11 — Hủy đơn và email.** Procedure hủy đơn cập nhật trạng thái, hoàn kho và gửi email. Sau đó transaction rollback. Email đã gửi có tự biến mất không?

**Gợi ý:** không. Email là ngoại tác ngoài transaction. Ghi event vào outbox cùng giao dịch hủy; worker gửi sau commit và deduplicate bằng event ID.

**Tình huống 12 — Key bị xóa quá sớm.** Chính sách chỉ giữ key trong 10 phút, nhưng nhà cung cấp webhook có thể gửi lại sau 48 giờ. Rủi ro gì?

**Gợi ý:** webhook cũ có thể được coi như ý định mới và tạo hiệu ứng lặp. Retention phải bao phủ cửa sổ retry/redelivery và yêu cầu đối soát, hoặc giữ tombstone lâu hơn.

**Tình huống 13 — Retry một giao dịch chuyển tiền.** Client gửi lệnh chuyển 500.000 đồng, nhận timeout, rồi gửi lại. Chỉ kiểm tra số dư hiện tại có đủ không đã đủ chống trừ hai lần chưa?

**Gợi ý:** chưa. Cần transfer ID/idempotency key duy nhất, ghi debit/credit và kết quả trong cùng transaction, rồi phát lại kết quả cho cùng transfer ID.

**Tình huống 14 — Kết quả từ chối có được lưu?** Key K nhận kết quả hết hàng. Một giờ sau hàng nhập thêm và client gửi lại cùng key K. Server nên tự tạo đơn không?

**Gợi ý:** phụ thuộc hợp đồng. Nếu kết quả hết hàng đã là kết quả cuối của ý định K, phát lại kết quả cũ; khách tạo ý định mới với key mới. Nếu hệ thống định nghĩa request vẫn đang chờ, cần trạng thái pending/lease và quy tắc phục hồi riêng.

**Tình huống 15 — “Exactly once”.** Một nhóm nói message broker có exactly-once nên không cần idempotency ở database consumer. Có thể tin điều đó không?

**Gợi ý:** không mặc định. Phạm vi exactly-once của broker có thể chỉ bao phủ thao tác trong broker hoặc một tích hợp cụ thể; transaction DBMS và ngoại tác khác vẫn cần deduplication, outbox/inbox và đối soát.

## Tổng kết

**Retry giúp phục hồi sau lỗi tạm thời; idempotency bảo vệ hiệu ứng nghiệp vụ khi cùng một ý định được gửi hoặc xử lý nhiều lần.** Hai cơ chế cần đi cùng nhau trong hệ thống có mạng, worker và nhiều giao dịch đồng thời.

Hãy retry **toàn bộ transaction** sau deadlock hoặc serialization failure khi DBMS xác nhận transaction đã thất bại. Khi mất kết nối quanh COMMIT, coi kết quả là **chưa xác định** cho tới khi tra cứu bằng idempotency key. Khóa duy nhất, fingerprint, lưu kết quả trong cùng transaction và chính sách retention giúp phân biệt lần gửi lại với một ý định mới.

Với email, thanh toán, webhook và message broker, transaction DBMS không thể tự rollback hiệu ứng bên ngoài. Dùng outbox/inbox, key ở từng ranh giới, retry có backoff/jitter, deadline và đối soát để xử lý giao nhận lặp. Thiết kế tốt không hứa rằng mạng sẽ không lỗi; nó bảo đảm **lỗi, retry và gửi trùng không làm hệ thống thực hiện một nghiệp vụ nhiều lần ngoài ý muốn**.

