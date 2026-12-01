# Thiết lập ràng buộc dữ liệu và cơ chế phát hiện sai lệch

Một dịch vụ có thể trả HTTP 200, các pod đều khỏe và dashboard không báo lỗi nhưng dữ liệu bên trong vẫn sai. Ví dụ, một đơn hàng bị ghi hai lần, số lượng tồn kho âm, giao dịch đã thanh toán nhưng trạng thái đơn chưa cập nhật, hoặc sự kiện đã phát nhưng hệ thống nhận không xử lý. Những lỗi này có thể không làm ứng dụng dừng ngay, nhưng gây sai lệch nghiệp vụ, khó đối soát và làm giảm niềm tin của người dùng.

Để sẵn sàng vận hành production, nhóm cần xác định **quy tắc dữ liệu phải luôn đúng**, đặt ràng buộc ở các lớp phù hợp và có cơ chế phát hiện khi trạng thái thực tế lệch khỏi quy tắc. Ràng buộc giúp ngăn dữ liệu không hợp lệ được ghi nhận; kiểm tra và đối soát giúp phát hiện sai lệch đã xảy ra hoặc phát sinh giữa nhiều hệ thống.

## 1. Bắt đầu từ invariant nghiệp vụ

**Invariant** là một điều kiện phải luôn đúng đối với trạng thái dữ liệu hoặc quy trình nghiệp vụ. Invariant cần được diễn đạt đủ cụ thể để có thể kiểm tra bằng logic, truy vấn hoặc metric.

Ví dụ với hệ thống đặt hàng:

- Mỗi đơn hàng có một định danh duy nhất.
- Tổng tiền đơn hàng bằng tổng giá trị các dòng hàng cộng thuế và phí theo quy tắc đã định.
- Số lượng đặt hàng phải lớn hơn 0.
- Một giao dịch thanh toán không được áp dụng hai lần cho cùng một thao tác logic.
- Đơn hàng chỉ chuyển sang trạng thái `PAID` khi có kết quả thanh toán hợp lệ theo quy trình.
- Một dòng hàng phải tham chiếu đến đơn hàng tồn tại.
- Số lượng tồn kho không được âm nếu mô hình nghiệp vụ không cho phép backorder.

Không phải mọi quy tắc đều có cùng phạm vi. Một số quy tắc áp dụng cho một cột, một hàng hoặc một bảng; một số cần nhiều bảng trong cùng transaction; một số liên quan đến nhiều dịch vụ và chỉ có thể kiểm tra bằng đối soát bất đồng bộ.

### Phân loại invariant

| Phạm vi | Ví dụ | Cách kiểm soát thường dùng |
|---|---|---|
| Giá trị đơn lẻ | Số lượng lớn hơn 0, email có định dạng được chấp nhận | Type, NOT NULL, CHECK và validation đầu vào |
| Tính duy nhất | Mã đơn hàng hoặc mã idempotency không trùng | PRIMARY KEY, UNIQUE hoặc unique index |
| Quan hệ | Dòng hàng phải thuộc một đơn hàng có thật | FOREIGN KEY hoặc kiểm tra tham chiếu tương ứng |
| Nhiều trường trong một hàng | Ngày kết thúc không trước ngày bắt đầu | CHECK constraint hoặc domain validation |
| Nhiều hàng/bảng | Tổng phân bổ không vượt hạn mức, số dư không âm | Transaction, locking, conditional update hoặc thiết kế dữ liệu phù hợp |
| Nhiều dịch vụ | Thanh toán, đơn hàng và đối soát phải hội tụ về trạng thái tương thích | Idempotency, event handling, saga, reconciliation |
| Theo thời gian | Sự kiện phải được xử lý trong giới hạn freshness | Timestamp, lag metric, alert và kiểm tra định kỳ |

Invariant cần có owner nghiệp vụ xác nhận. Nhóm kỹ thuật không nên tự suy ra quy tắc quan trọng chỉ từ cấu trúc bảng hiện tại; schema cũ có thể đã phản ánh một giả định sai hoặc chưa bao phủ hết các trường hợp.

## 2. Chuyển invariant thành ràng buộc dữ liệu

Ràng buộc dữ liệu (data constraint) là điều kiện được thực thi khi tạo hoặc thay đổi dữ liệu. Ràng buộc càng gần nơi dữ liệu được lưu thì càng khó bị bỏ qua bởi một caller khác. Validation ở API vẫn cần thiết để trả lỗi dễ hiểu, nhưng không nên là lớp bảo vệ duy nhất cho invariant quan trọng.

### Ràng buộc kiểu dữ liệu và miền giá trị

Chọn kiểu dữ liệu thể hiện đúng ý nghĩa và độ chính xác:

- Dùng kiểu số nguyên cho số lượng đếm; không dùng số thực nhị phân cho tiền tệ nếu cần độ chính xác thập phân.
- Xác định precision và scale cho giá trị tiền, tỷ lệ và số đo.
- Dùng kiểu ngày giờ có quy ước múi giờ rõ ràng cho thời điểm; phân biệt ngày lịch với timestamp.
- Giới hạn độ dài chuỗi và miền giá trị cho trạng thái.
- Tránh lưu nhiều loại dữ liệu không liên quan vào một cột không có quy tắc phân biệt.

Kiểu dữ liệu phù hợp loại bỏ một số trạng thái không hợp lệ ngay ở tầng lưu trữ. Tuy nhiên, type check không thể thay thế quy tắc nghiệp vụ. Ví dụ, giá trị `-1` vẫn là số nguyên hợp lệ về kiểu nhưng có thể không hợp lệ với số lượng hàng.

### NOT NULL và DEFAULT

`NOT NULL` yêu cầu cột phải có giá trị. Nó phù hợp với thuộc tính bắt buộc, nhưng cần phân biệt “không biết”, “không áp dụng” và giá trị mặc định. Không nên dùng chuỗi rỗng, số 0 hoặc một ngày giả làm cách thay thế cho dữ liệu thiếu nếu chúng có ý nghĩa nghiệp vụ khác.

`DEFAULT` cung cấp giá trị khi câu lệnh ghi không truyền cột đó. Default cần phản ánh quy tắc nghiệp vụ và không che giấu việc caller bỏ sót dữ liệu bắt buộc. Khi thay đổi default, cần xem xét ảnh hưởng đến các phiên bản ứng dụng cũ và mới cùng ghi dữ liệu.

### PRIMARY KEY và UNIQUE

Primary key định danh duy nhất một bản ghi. Unique constraint hoặc unique index bảo đảm giá trị hoặc tổ hợp giá trị không bị trùng theo quy tắc của hệ quản trị cơ sở dữ liệu.

Ví dụ minh họa:

```sql
CREATE TABLE orders (
    order_id       BIGINT PRIMARY KEY,
    external_ref   VARCHAR(100) NOT NULL UNIQUE,
    customer_id    BIGINT NOT NULL,
    total_amount   DECIMAL(18, 2) NOT NULL,
    status         VARCHAR(20) NOT NULL,
    created_at     TIMESTAMP NOT NULL
);
```

Unique constraint là lớp bảo vệ quan trọng trước các request đồng thời. Kiểm tra trước bằng câu lệnh `SELECT` rồi mới `INSERT` không đủ để ngăn trùng, vì hai transaction có thể cùng đọc “chưa tồn tại” trước khi một transaction ghi. Cần constraint ở database và xử lý lỗi xung đột ở ứng dụng.

Lưu ý rằng cách xử lý `NULL` trong unique constraint khác nhau giữa các hệ quản trị. Nếu quy tắc cần duy nhất cả khi giá trị chưa có, phải thiết kế rõ cột bắt buộc, partial/filtered unique index hoặc cơ chế tương ứng được nền tảng hỗ trợ.

### CHECK constraint

CHECK constraint giới hạn miền giá trị hoặc quan hệ giữa các cột trong một hàng. Ví dụ:

```sql
ALTER TABLE order_items
    ADD CONSTRAINT chk_order_items_quantity_positive
    CHECK (quantity > 0);

ALTER TABLE orders
    ADD CONSTRAINT chk_orders_total_nonnegative
    CHECK (total_amount >= 0);
```

CHECK thường phù hợp với quy tắc có thể đánh giá trên hàng hiện tại. Không nên dựa vào CHECK để kiểm tra dữ liệu ở bảng khác hoặc trạng thái tổng hợp nhiều hàng nếu hệ quản trị không bảo đảm semantics đó. Với quy tắc liên bảng, dùng foreign key, transaction, trigger hoặc logic phù hợp đã được đánh giá về tính đúng đắn và khả năng vận hành.

Trong nhiều hệ quản trị SQL, biểu thức CHECK cho kết quả `UNKNOWN` khi cột là `NULL` vẫn có thể được chấp nhận. Nếu trường bắt buộc phải có giá trị và phải thỏa điều kiện, kết hợp `NOT NULL` với `CHECK`; không giả định CHECK tự loại bỏ giá trị NULL.

### FOREIGN KEY và referential integrity

Foreign key bảo đảm giá trị tham chiếu trỏ đến một hàng tồn tại ở bảng cha. Ví dụ, `order_items.order_id` phải tham chiếu một đơn hàng hợp lệ.

Khi thiết kế hành vi xóa/cập nhật, cần chọn rõ:

- `RESTRICT`/`NO ACTION`: ngăn xóa bản ghi cha khi còn dữ liệu con tham chiếu, tùy semantics hệ quản trị.
- `CASCADE`: tự động lan truyền xóa hoặc cập nhật đến dữ liệu con; tiện nhưng có thể tạo blast radius lớn.
- `SET NULL` hoặc hành vi tương đương: xóa liên kết nhưng giữ bản ghi con, chỉ phù hợp khi quan hệ có thể vắng mặt.

Không chọn cascade chỉ để migration hoặc cleanup dễ hơn. Với dữ liệu giao dịch và lịch sử kiểm toán, xóa vật lý có thể không phù hợp; soft delete hoặc retention policy có thể cần thiết.

### Ràng buộc ngoài database

Một số quy tắc liên quan đến nhiều hàng, nhiều dịch vụ hoặc dữ liệu bên ngoài nên được thực thi ở tầng nghiệp vụ, transaction, workflow hoặc quy trình đối soát. Cần ghi rõ lớp nào là nơi bảo đảm chính, lớp nào chỉ kiểm tra bổ sung và hành vi khi hai lớp phát hiện kết quả khác nhau.

## 3. Đặt validation ở đúng lớp

Validation ở nhiều lớp giúp ngăn lỗi sớm và bảo vệ dữ liệu trước các đường ghi khác nhau.

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
| Client/UI | Hướng dẫn người dùng nhập dữ liệu đúng | Báo số lượng phải lớn hơn 0 |
| API boundary | Kiểm tra kiểu, định dạng, quyền và giới hạn request | Từ chối payload thiếu trường hoặc sai định dạng |
| Domain/application | Áp dụng quy tắc nghiệp vụ và chuyển trạng thái hợp lệ | Không cho hủy đơn đã hoàn tất theo policy |
| Database | Bảo vệ invariant cấu trúc và tính toàn vẹn | PK, UNIQUE, FK, NOT NULL, CHECK |
| Integration/event consumer | Kiểm tra schema, version, idempotency và nguồn sự kiện | Bỏ qua event đã xử lý hoặc đưa message sai schema vào DLQ |
| Reconciliation | Phát hiện sai lệch giữa các bản ghi hoặc hệ thống | Đối chiếu giao dịch thanh toán với đơn hàng |

Client validation cải thiện trải nghiệm nhưng có thể bị bỏ qua. API validation bảo vệ boundary nhưng có thể bị bypass bởi job, script hoặc service khác. Domain logic thể hiện quy tắc nghiệp vụ; database constraint bảo vệ dữ liệu khi có nhiều writer hoặc race condition. Reconciliation phát hiện những lỗi mà các lớp ngăn chặn không bao phủ được.

Không nhân bản cùng một quy tắc ở nhiều nơi với cách hiểu khác nhau. Nếu quy tắc được thực thi ở cả ứng dụng và database, cần có một định nghĩa chuẩn và test đảm bảo hai lớp thống nhất.

## 4. Bảo đảm tính toàn vẹn khi có ghi đồng thời

Nhiều sai lệch dữ liệu xuất hiện khi hai hoặc nhiều request cùng đọc và cập nhật một trạng thái. Một đoạn code đúng khi chạy đơn lẻ có thể sai khi chạy đồng thời.

### Race condition và lost update

Giả sử tồn kho còn một sản phẩm. Hai request cùng đọc `available_quantity = 1`, cả hai đều quyết định cho phép đặt hàng rồi cùng ghi kết quả. Nếu không có điều kiện nguyên tử, hệ thống có thể tạo hai đơn cho một sản phẩm.

Có thể dùng conditional update để việc kiểm tra và giảm tồn kho diễn ra trong một câu lệnh nguyên tử:

```sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = :product_id
  AND available_quantity >= 1;
```

Ứng dụng kiểm tra số hàng bị cập nhật. Nếu là 0, không còn đủ tồn kho hoặc bản ghi không tồn tại. Cần đặt câu lệnh trong transaction phù hợp với thao tác tạo đơn và xử lý kết quả commit.

### Transaction và ACID

Transaction nhóm các thao tác cần thành công hoặc thất bại cùng nhau. ACID mô tả các thuộc tính:

- **Atomicity:** các thay đổi trong transaction được commit cùng nhau hoặc rollback theo semantics của hệ quản trị.
- **Consistency:** transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo invariant được bảo vệ.
- **Isolation:** các transaction đồng thời được cô lập theo mức đã chọn.
- **Durability:** dữ liệu đã commit được lưu bền vững theo bảo đảm của hệ thống.

Transaction chỉ bảo vệ phạm vi mà nó bao phủ. Một transaction database không tự động bao gồm lời gọi HTTP đến payment provider hoặc publish message sang broker. Với quy trình nhiều hệ thống, cần thiết kế workflow, outbox, saga và đối soát.

### Isolation level

Các mức isolation có thể cho phép hoặc ngăn những hiện tượng như dirty read, non-repeatable read, phantom read và lost update tùy hệ quản trị. Tên isolation giống nhau không bảo đảm mọi engine có implementation hoàn toàn giống nhau.

Nhóm cần:

- Chọn mức isolation theo invariant và đặc tính truy cập.
- Hiểu các anomaly mà mức đang dùng cho phép.
- Dùng constraint, khóa hoặc conditional update khi cần bảo vệ điều kiện quan trọng.
- Kiểm thử các transaction chạy đồng thời, không chỉ test tuần tự.
- Theo dõi deadlock, lock wait, serialization failure và retry transaction.

### Optimistic và pessimistic locking

- **Optimistic locking:** dùng version hoặc trường cập nhật để phát hiện bản ghi đã bị thay đổi kể từ lần đọc. Update chỉ thành công nếu version vẫn như dự kiến.
- **Pessimistic locking:** khóa bản ghi hoặc tài nguyên trong thời gian transaction để ngăn thao tác xung đột theo semantics của database.

Optimistic locking phù hợp khi xung đột ít và có thể yêu cầu caller đọc lại hoặc thử lại. Pessimistic locking hữu ích khi cần tuần tự hóa thao tác quan trọng, nhưng giữ lock lâu có thể làm tăng contention và deadlock. Không giữ transaction/lock trong lúc chờ dịch vụ bên ngoài.

## 5. Idempotency để tránh ghi trùng

**Idempotency** nghĩa là thực hiện cùng một thao tác logic nhiều lần vẫn tạo ra một kết quả có hiệu lực tương đương với một lần thực hiện, theo phạm vi và thời hạn được định nghĩa.

Idempotency đặc biệt quan trọng khi client retry do timeout, message broker giao lại message hoặc consumer khởi động lại sau khi đã thực hiện side effect nhưng chưa xác nhận message.

Một mẫu triển khai thường có:

1. Client tạo idempotency key ổn định cho một thao tác nghiệp vụ.
2. Server lưu key cùng chủ thể, loại thao tác, trạng thái và kết quả.
3. Unique constraint bảo đảm cùng key không được tạo nhiều bản ghi xử lý song song.
4. Nếu key đã hoàn tất, trả lại kết quả đã lưu.
5. Nếu key đang được xử lý, áp dụng hành vi chờ hoặc trả trạng thái đang xử lý theo API contract.
6. Nếu cùng key nhưng payload khác, từ chối hoặc xử lý theo quy tắc rõ ràng; không âm thầm dùng kết quả cũ cho nội dung khác.
7. Có retention policy để biết key được bảo vệ trong bao lâu và khi nào có thể xóa.

Không nên dùng idempotency key không giới hạn thời gian hoặc xóa quá sớm. Thời hạn cần lớn hơn cửa sổ retry và đối soát của client, nhưng cũng phải cân nhắc dung lượng lưu trữ và yêu cầu audit.

## 6. Duy trì tính nhất quán giữa database và message broker

Một lỗi phổ biến là ứng dụng ghi database thành công nhưng publish event thất bại, hoặc publish event thành công trong khi transaction database rollback. Khi đó, hệ thống downstream nhận trạng thái không khớp với dữ liệu nguồn.

### Transactional outbox

Transactional outbox ghi thay đổi nghiệp vụ và bản ghi event vào cùng một database transaction. Một publisher riêng đọc outbox và gửi event đến broker sau khi commit.

```mermaid
flowchart LR
    A[Business request] --> B[Database transaction]
    B --> C[(Business tables)]
    B --> D[(Outbox table)]
    D --> E[Outbox publisher]
    E --> F[Message broker]
    F --> G[Consumer]
    G --> H[(Consumer database)]
```

Outbox loại bỏ khoảng trống giữa commit dữ liệu nghiệp vụ và việc ghi nhận ý định phát event, nhưng publisher có thể gửi trùng nếu crash sau khi broker nhận message mà trước khi đánh dấu outbox đã gửi. Vì vậy, consumer vẫn cần idempotency hoặc inbox/deduplication.

### Inbox và deduplication ở consumer

Consumer có thể lưu message ID đã xử lý trong cùng transaction với cập nhật nghiệp vụ. Nếu nhận lại cùng message ID, consumer nhận diện bản trùng và không áp dụng side effect lần nữa. Cần bảo đảm khóa duy nhất và transaction bao phủ cả việc ghi dấu đã xử lý lẫn thay đổi dữ liệu.

### Không mặc định có exactly-once end-to-end

Broker có thể cung cấp semantics giao nhận hoặc transaction trong phạm vi nhất định, nhưng một chuỗi gồm database, broker, consumer và API ngoài thường cần idempotency và đối soát để đạt kết quả nghiệp vụ mong muốn. Nên mô tả rõ at-most-once, at-least-once hoặc semantics cụ thể của từng bước thay vì tuyên bố “exactly once” cho toàn bộ hệ thống mà không có bằng chứng.

### Thứ tự sự kiện và phiên bản

Nếu thứ tự sự kiện quan trọng, cần xác định thứ tự theo aggregate/key, partitioning, sequence number hoặc version. Consumer cần nhận biết event cũ đến muộn, event trùng và event thiếu. Không giả định thứ tự toàn cục khi broker chỉ bảo đảm thứ tự trong một partition hoặc phạm vi hẹp hơn.

## 7. Phát hiện sai lệch bằng kiểm tra và đối soát

Ràng buộc giúp ngăn lỗi tại nơi ghi, nhưng không loại bỏ mọi sai lệch. Dữ liệu có thể bị thay đổi thủ công, lỗi migration, bug ứng dụng, sự cố tích hợp, replay event hoặc thao tác vận hành. Cần có các phép kiểm tra định kỳ và theo sự kiện.

### Kiểm tra tính toàn vẹn cấu trúc

- Tìm bản ghi mồ côi không có parent tương ứng.
- Tìm khóa nghiệp vụ bị trùng.
- Tìm giá trị nằm ngoài miền hợp lệ, như số lượng âm hoặc trạng thái không được hỗ trợ.
- Tìm trường bắt buộc bị thiếu.
- Kiểm tra quan hệ giữa các cột, ví dụ tổng tiền không âm hoặc thời điểm kết thúc sau thời điểm bắt đầu.

Nếu database đã có constraint, các truy vấn kiểm tra vẫn hữu ích để phát hiện dữ liệu cũ, dữ liệu được import từ trước khi constraint được thêm hoặc sai lệch từ hệ thống khác.

### Đối soát tổng hợp và control total

Đối soát (reconciliation) so sánh hai tập dữ liệu hoặc hai góc nhìn độc lập để phát hiện chênh lệch. Có thể so sánh:

- Tổng số đơn hàng theo ngày giữa Order Service và hệ thống báo cáo.
- Tổng số tiền đã ghi nhận với tổng giao dịch thành công từ payment provider.
- Số message đã phát với số message consumer xử lý.
- Tổng số lượng tồn kho trước/sau khi áp dụng các giao dịch nhập, xuất và giữ hàng.
- Số dư đầu kỳ + phát sinh tăng - phát sinh giảm với số dư cuối kỳ.

Không chỉ so sánh tổng cộng. Hai sai lệch trái dấu có thể triệt tiêu nhau và làm tổng vẫn khớp. Với dữ liệu quan trọng, cần đối chiếu theo định danh, trạng thái, khoảng thời gian, tenant hoặc nhóm giao dịch, rồi drill down đến bản ghi cụ thể.

### Đối soát theo bản ghi và checksum

Checksum hoặc hash có thể giúp phát hiện khác biệt giữa các bản sao dữ liệu khi cùng một cách chuẩn hóa được áp dụng. Cần xác định trường nào tham gia, cách sắp xếp, encoding, null semantics và thời điểm snapshot. Hash chỉ chỉ ra hai tập dữ liệu khác nhau; nó không tự giải thích bản ghi nào sai hoặc bên nào là nguồn chuẩn.

Với dữ liệu lớn, có thể chia theo partition, ngày hoặc key range để thu hẹp vùng sai lệch. Với dữ liệu tài chính hoặc giao dịch, vẫn cần đối soát theo nghiệp vụ và trạng thái, không chỉ dựa vào checksum tổng.

### Freshness và lag

Một bản sao có thể đúng về nội dung nhưng quá cũ. Theo dõi tuổi dữ liệu, replication lag, consumer lag, thời gian từ event phát đến event xử lý và độ trễ đồng bộ. Định nghĩa freshness SLI theo nhu cầu nghiệp vụ, ví dụ 99% sự kiện được phản ánh trong vòng 2 phút.

Nếu lag vượt ngưỡng, cần biết dữ liệu nào bị ảnh hưởng, consumer nào chậm, backlog có thể drain trong bao lâu và liệu có nguy cơ hết retention hoặc mất message không.

## 8. Thiết kế cơ chế phát hiện sai lệch

Một chương trình phát hiện sai lệch cần quy định rõ quy tắc, tần suất, phạm vi, ngưỡng, owner và hành động sau khi phát hiện.

### Các loại kiểm tra

| Loại kiểm tra | Tần suất thường gặp | Ví dụ tín hiệu |
|---|---|---|
| Constraint violation | Ngay tại thao tác ghi | UNIQUE/FK/CHECK violation tăng bất thường |
| Domain invariant | Theo request hoặc transaction | Giao dịch không hợp lệ, số dư âm, chuyển trạng thái sai |
| Duplicate detection | Theo sự kiện và job định kỳ | Cùng idempotency key hoặc external transaction ID xuất hiện nhiều lần |
| Referential integrity scan | Định kỳ hoặc sau migration/import | Bản ghi con không có bản ghi cha |
| Reconciliation | Theo giờ/ngày/kỳ nghiệp vụ | Tổng tiền, số lượng hoặc trạng thái hai hệ thống không khớp |
| Freshness/lag | Gần thời gian thực | Replication lag, oldest message age, event processing delay |
| Audit/change detection | Theo sự kiện | Thay đổi dữ liệu ngoài pipeline hoặc ngoài quy trình |
| Restore/data verification | Theo lịch diễn tập | Backup restore không khớp invariant hoặc checksum |

Kiểm tra quá thường xuyên có thể tạo tải lớn lên database; kiểm tra quá thưa làm sai lệch tồn tại lâu. Có thể dùng incremental scan, read replica, partition theo thời gian hoặc lấy mẫu cho kiểm tra chẩn đoán, nhưng các invariant trọng yếu vẫn cần phương pháp bảo đảm đầy đủ theo yêu cầu.

### Kết quả kiểm tra cần có trạng thái

Mỗi lần chạy nên lưu:

- Mã quy tắc và version của logic kiểm tra.
- Phạm vi dữ liệu, watermark hoặc thời điểm snapshot.
- Thời điểm bắt đầu/kết thúc, số bản ghi đã kiểm tra và số lỗi.
- Mã định danh bản ghi hoặc nhóm sai lệch, có kiểm soát dữ liệu nhạy cảm.
- Mức độ nghiêm trọng, owner và trạng thái xử lý.
- Bằng chứng sửa chữa, đối soát lại và kết quả xác minh.

Không chỉ ghi một metric “mismatch count” rồi xóa cảnh báo sau khi chạy lại. Cần lưu lịch sử để biết sai lệch xuất hiện từ khi nào, có lặp lại không và biện pháp sửa có hiệu quả không.

## 9. Phân loại mức độ sai lệch và phản ứng

Không phải mọi sai lệch đều có cùng tác động. Có thể dùng phân loại theo hậu quả nghiệp vụ:

- **Critical:** có nguy cơ mất tiền, ghi nhận giao dịch trùng, sai quyền truy cập, mất dữ liệu hoặc vi phạm nghĩa vụ pháp lý. Cần ngăn lan rộng, kích hoạt incident process và chuyển cấp ngay.
- **High:** ảnh hưởng đáng kể đến luồng nghiệp vụ hoặc số lượng lớn bản ghi, nhưng có thể khoanh vùng và khôi phục.
- **Medium:** sai lệch có phạm vi hẹp, có cách sửa an toàn và chưa làm hỏng giao dịch cốt lõi.
- **Low:** vấn đề chất lượng dữ liệu ít ảnh hưởng hoặc chỉ tác động báo cáo phụ trợ.

Mức độ cụ thể phải theo chính sách của tổ chức và mức độ quan trọng của dữ liệu. Một mismatch nhỏ trong sổ cái tài chính có thể nghiêm trọng hơn nhiều bản ghi thiếu trong dữ liệu phân tích có thể tái tạo.

### Quy trình xử lý sai lệch

1. **Xác nhận:** kiểm tra quy tắc, phạm vi, thời điểm và khả năng false positive.
2. **Khoanh vùng:** xác định hệ thống nguồn, consumer, tenant, partition và khoảng thời gian bị ảnh hưởng.
3. **Ngăn lan rộng:** dừng job/replay hoặc khóa luồng ghi có nguy cơ làm sai lệch tăng thêm nếu cần.
4. **Bảo toàn bằng chứng:** lưu log, event ID, audit record, snapshot và transaction liên quan.
5. **Xác định nguồn chuẩn:** dựa trên ownership và quy tắc nghiệp vụ, không chọn tùy tiện bản ghi mới hơn.
6. **Lập kế hoạch sửa:** sửa có kiểm soát, có idempotency, review và khả năng kiểm tra trước/sau.
7. **Đối soát lại:** chạy lại quy tắc trên phạm vi bị ảnh hưởng và kiểm tra các invariant liên quan.
8. **Theo dõi:** mở action item, tìm nguyên nhân gốc và bổ sung guardrail để tránh tái diễn.

Không nên tự động ghi đè một phía chỉ vì hệ thống đó được xem là source of truth chung. Với dữ liệu tài chính, trạng thái giao dịch hoặc dữ liệu có lịch sử kiểm toán, cần quy trình điều chỉnh có dấu vết thay vì sửa trực tiếp hoặc xóa bản ghi.

## 10. Quản lý thay đổi schema và migration an toàn

Ràng buộc dữ liệu thường được bổ sung hoặc siết chặt khi dịch vụ phát triển. Migration có thể thất bại nếu dữ liệu cũ không đáp ứng constraint mới hoặc phiên bản ứng dụng cũ vẫn ghi dữ liệu theo quy tắc trước đó.

Một quy trình an toàn có thể gồm:

1. **Khảo sát dữ liệu hiện tại:** chạy truy vấn tìm bản ghi vi phạm constraint dự kiến.
2. **Chuẩn bị sửa dữ liệu:** xác định nguồn chuẩn, cách sửa, owner và tác động; không tự động loại bỏ dữ liệu chưa hiểu rõ.
3. **Triển khai tương thích:** cập nhật ứng dụng để ghi dữ liệu theo quy tắc mới trong khi vẫn tương thích với schema cũ nếu cần.
4. **Thêm constraint theo khả năng engine:** dùng trạng thái chưa validate hoặc tạo index online/concurrently nếu nền tảng hỗ trợ và phù hợp.
5. **Validate dữ liệu:** xác nhận không còn bản ghi vi phạm và constraint được thực thi đầy đủ.
6. **Loại bỏ đường cũ:** chỉ bỏ logic tương thích hoặc cột cũ sau khi mọi writer/consumer đã chuyển đổi.
7. **Quan sát sau migration:** theo dõi lỗi constraint, latency, lock, replication lag và lỗi ứng dụng.

Chi tiết thực hiện phụ thuộc hệ quản trị cơ sở dữ liệu. Một số thao tác DDL có thể khóa bảng hoặc tạo tải lớn; cần kiểm tra locking, transaction behavior, thời gian chạy và phương án hủy. Không mặc định migration có thể rollback an toàn sau khi đã ghi dữ liệu mới.

### Expand-and-contract

Khi thay đổi schema có ảnh hưởng đến nhiều phiên bản ứng dụng, dùng chiến lược mở rộng rồi thu hẹp:

1. Mở rộng schema để hỗ trợ cả cách đọc/ghi cũ và mới.
2. Triển khai code tương thích, có thể ghi song song hoặc đọc fallback theo kế hoạch.
3. Backfill dữ liệu và kiểm tra kết quả.
4. Chuyển toàn bộ consumer sang cấu trúc mới.
5. Xác nhận không còn truy cập cột/format cũ.
6. Loại bỏ cấu trúc cũ trong một thay đổi riêng có kiểm soát.

Backfill cần có checkpoint, khả năng resume, giới hạn tải và kiểm tra idempotency. Nếu job bị chạy lại, không được tạo bản ghi trùng hoặc ghi đè dữ liệu mới hơn.

## 11. Bảo vệ dữ liệu trong các quy trình bất đồng bộ

Message broker và worker tạo ra các tình huống dữ liệu khác với request-response đồng bộ:

- Message có thể được giao nhiều lần.
- Consumer có thể crash sau khi commit dữ liệu nhưng trước khi ack.
- Event có thể đến sai thứ tự hoặc đến muộn.
- Retry có thể tạo backlog hoặc làm side effect lặp.
- Dead-letter queue có thể chứa message quan trọng bị bỏ quên.

Để duy trì tính đúng đắn:

- Dùng event ID hoặc business key ổn định.
- Lưu dấu đã xử lý trong cùng transaction với cập nhật nghiệp vụ.
- Kiểm tra sequence/version để bỏ qua event cũ hoặc phát hiện gap.
- Dùng retry có giới hạn, backoff và dead-letter queue có owner.
- Có quy trình replay được kiểm soát, có thể chạy lại an toàn.
- Đối soát trạng thái producer, broker và consumer theo định danh nghiệp vụ.

DLQ không phải nơi lưu lỗi vô thời hạn mà không ai xem. Cần dashboard về số lượng và tuổi message, alert khi vượt ngưỡng, quy trình phân loại, sửa payload/consumer và quyết định replay hoặc loại bỏ theo chính sách lưu giữ.

## 12. Quan sát dữ liệu và cảnh báo

Dashboard và alert cần thể hiện chất lượng dữ liệu như một thuộc tính vận hành. Các chỉ số hữu ích gồm:

- Số và tỷ lệ lỗi constraint theo loại, bảng hoặc endpoint.
- Duplicate rate theo idempotency key hoặc business identifier.
- Số bản ghi orphan, missing reference và invalid state.
- Chênh lệch control total, tổng tiền, số lượng và số dư.
- Replication lag, consumer lag, oldest message age và freshness SLI.
- Số transaction rollback, deadlock, serialization failure và retry.
- Backfill/reconciliation job duration, failure rate và số bản ghi cần xử lý.
- Số thay đổi dữ liệu ngoài quy trình và audit event bất thường.

Alert cần gắn với tác động và hành động. Ví dụ, “reconciliation mismatch > 0” có thể phù hợp với sổ cái tài chính, trong khi một luồng phân tích có thể cần ngưỡng theo tỷ lệ hoặc tuổi dữ liệu. Không đặt cùng một ngưỡng cho mọi bảng.

Với metric theo tenant hoặc record ID, cần kiểm soát cardinality và dữ liệu nhạy cảm. Không đưa email, số tài khoản, token hoặc thông tin cá nhân vào label. Dùng ID nội bộ có kiểm soát hoặc tổng hợp theo nhóm phù hợp.

## 13. Ví dụ: phát hiện lệch giữa đơn hàng và thanh toán

Một Order Service ghi đơn hàng và phát event `OrderCreated`. Payment Service xử lý thanh toán và phát kết quả `PaymentSucceeded`. Do lỗi kết nối, Payment Service đã ghi giao dịch thành công nhưng event kết quả chưa đến Order Service. Order vẫn ở trạng thái `PENDING_PAYMENT`.

Hệ thống sử dụng các cơ chế:

1. Payment Service lưu giao dịch cùng outbox event trong một transaction.
2. Outbox publisher gửi event; nếu gửi lại, consumer nhận diện event ID đã xử lý.
3. Order Service chỉ chuyển trạng thái khi nhận kết quả hợp lệ và kiểm tra order/payment reference.
4. Một reconciliation job định kỳ tìm giao dịch đã thanh toán nhưng đơn vẫn pending quá thời hạn.
5. Dashboard theo dõi số lượng mismatch, tuổi mismatch và tỷ lệ tự hội tụ.
6. Runbook xác định cách truy vấn provider, kiểm tra event/outbox và sửa trạng thái bằng thao tác có audit.

Khi job phát hiện mismatch, nó không tự động tạo giao dịch thanh toán mới. Nó xác minh trạng thái với nguồn dữ liệu được xác định, sau đó kích hoạt event bù hoặc yêu cầu xử lý thủ công theo quy trình. Sau khi sửa, job đối soát lại và lưu bằng chứng.

## 14. Sử dụng ràng buộc và reconciliation trong Operational Readiness Review

Trong ORR, nhóm cần chứng minh dữ liệu được bảo vệ ở nơi ghi và sai lệch có thể được phát hiện, xử lý an toàn.

Các câu hỏi review:

- Những invariant nghiệp vụ quan trọng là gì và owner nào đã xác nhận?
- Mỗi invariant được bảo vệ ở lớp nào: database, domain logic, transaction hay reconciliation?
- PK, UNIQUE, FK, NOT NULL, CHECK và type có phản ánh quy tắc dữ liệu không?
- Các đường ghi khác nhau như API, worker, batch, import và thao tác quản trị có tuân theo cùng quy tắc không?
- Race condition, concurrent update, isolation, locking và idempotency đã được kiểm tra chưa?
- Database và broker có nguy cơ lệch trạng thái; outbox/inbox hoặc cơ chế tương đương đã được thiết kế chưa?
- Reconciliation có phạm vi, lịch chạy, nguồn chuẩn, ngưỡng và owner không?
- Sai lệch có được phân loại, cảnh báo, khoanh vùng và sửa có audit không?
- Migration và backfill có checkpoint, kiểm tra dữ liệu cũ, khả năng resume và phương án phục hồi không?
- Có bằng chứng thử duplicate event, replay, transaction conflict, failover và restore dữ liệu không?

Bằng chứng nên gồm data dictionary, invariant catalogue, schema/constraint migration, test concurrency, test idempotency, outbox/inbox design, reconciliation query/report, dashboard, alert, runbook, audit log và kết quả restore. Ghi rõ môi trường, phiên bản schema, thời điểm, phạm vi dữ liệu và giới hạn kiểm thử.

Một dịch vụ không nên được coi là sẵn sàng nếu dữ liệu quan trọng không có owner, giao dịch có thể bị ghi trùng, sai lệch giữa các hệ thống không được phát hiện hoặc không có cách sửa có kiểm soát. Mức blocker cần theo mức độ quan trọng, yêu cầu pháp lý và khẩu vị rủi ro của tổ chức.

## 15. Những sai lầm thường gặp

- **Chỉ validate ở frontend:** API, worker hoặc script khác có thể bỏ qua quy tắc.
- **Chỉ kiểm tra trước khi insert:** hai request đồng thời vẫn có thể tạo trùng; cần constraint nguyên tử.
- **Dùng CHECK để kiểm tra nhiều bảng:** semantics có thể không được database bảo đảm; cần cơ chế phù hợp.
- **Không dùng foreign key vì muốn linh hoạt:** có thể tạo bản ghi mồ côi và làm tăng chi phí đối soát.
- **Tin rằng transaction bao gồm API bên ngoài:** database transaction không tự rollback side effect đã xảy ra ở provider.
- **Cho rằng message chỉ giao đúng một lần:** consumer có thể nhận lại; cần idempotency và deduplication.
- **Tuyên bố exactly-once end-to-end:** semantics thường chỉ áp dụng trong phạm vi hẹp; toàn luồng vẫn cần đối soát.
- **So sánh tổng tiền là đủ:** các sai lệch trái dấu có thể triệt tiêu; cần drill down theo giao dịch.
- **Tự động sửa dữ liệu theo bản ghi mới nhất:** timestamp mới hơn không luôn là nguồn chuẩn.
- **Thêm constraint mà không khảo sát dữ liệu cũ:** migration có thể thất bại hoặc khóa bảng kéo dài.
- **Có DLQ nghĩa là đã xử lý lỗi message:** message có thể nằm đó vô thời hạn nếu không có owner và quy trình.
- **Chạy reconciliation nhưng không lưu lịch sử:** không biết sai lệch bắt đầu từ khi nào và có tái diễn không.

## 16. Checklist ràng buộc và phát hiện sai lệch trước go-live

1. Các invariant nghiệp vụ quan trọng đã được owner xác nhận và mô tả có thể kiểm tra chưa?
2. Kiểu dữ liệu, NOT NULL, DEFAULT, PK, UNIQUE, FK và CHECK đã phù hợp chưa?
3. Mọi đường ghi dữ liệu có validation nhất quán ở boundary, domain và database chưa?
4. Ghi đồng thời, lost update, deadlock và isolation anomaly đã được kiểm thử chưa?
5. Thao tác có side effect có idempotency key, deduplication và retention phù hợp không?
6. Database và message broker có cơ chế outbox/inbox hoặc giải pháp bảo đảm nhất quán tương đương không?
7. Consumer xử lý duplicate, out-of-order, retry, DLQ và replay an toàn chưa?
8. Có reconciliation cho các luồng dữ liệu quan trọng, với nguồn chuẩn và owner rõ ràng không?
9. Dashboard/alert theo dõi constraint violation, mismatch, freshness, lag và backlog chưa?
10. Quy trình xác nhận, khoanh vùng, sửa và đối soát lại sai lệch có audit không?
11. Migration/backfill đã khảo sát dữ liệu cũ, có checkpoint, resume và giới hạn tải chưa?
12. Có bằng chứng test concurrency, duplicate, event replay, restore và reconciliation không?
13. Rủi ro dữ liệu còn lại có owner, thời hạn và người có thẩm quyền chấp nhận chưa?

Thiết lập ràng buộc dữ liệu và cơ chế phát hiện sai lệch giúp nhóm ngăn trạng thái không hợp lệ ngay khi ghi, đồng thời nhận biết những lỗi phát sinh giữa các transaction và hệ thống. Khi invariant có owner, constraint được đặt đúng lớp, reconciliation có thể truy vết và quy trình sửa có audit, ORR có cơ sở để đánh giá tính đúng đắn của dữ liệu trước khi đưa dịch vụ vào production.
