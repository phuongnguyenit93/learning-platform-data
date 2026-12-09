# Quyền thay đổi thứ tự khi các thao tác có phụ thuộc hoặc tác dụng phụ

Trong lập trình khai báo, người viết thường mô tả kết quả cần có, tập dữ liệu cần lấy hoặc các quy tắc cần thỏa mãn. Engine có thể tự chọn cách thực hiện: đổi thứ tự phép toán, chạy các nhánh song song, gom thao tác hoặc bỏ qua công việc không ảnh hưởng kết quả. Những tối ưu này chỉ an toàn khi chúng giữ nguyên hành vi mà chương trình cam kết quan sát được.

Vấn đề xuất hiện khi các thao tác có phụ thuộc dữ liệu hoặc tác dụng phụ. Nếu thao tác B đọc giá trị do A tạo, B phải quan sát đúng kết quả của A. Nếu hai thao tác cùng cập nhật tài khoản, ghi file hoặc gửi sự kiện, thứ tự có thể làm thay đổi trạng thái cuối hoặc những gì hệ thống bên ngoài nhìn thấy.

Vì vậy, quyền thay đổi thứ tự không phải là quyền tùy ý của engine. Nó được giới hạn bởi quan hệ phụ thuộc, tính giao hoán, tính nguyên tử và hợp đồng về thứ tự quan sát được. Người thiết kế cần làm rõ những ràng buộc đó để engine tối ưu được phần độc lập mà không phá ngữ nghĩa.

## 1. Khi nào đổi thứ tự vẫn giữ nguyên kết quả?

Giả sử chương trình có hai thao tác:

```text
A: tính tổng giá trị các đơn hàng
B: đếm số lượng khách hàng
```

Nếu A và B đọc dữ liệu độc lập, không sửa trạng thái chung và không có tác dụng phụ quan sát được, engine có thể thực hiện A trước B, B trước A hoặc chạy đồng thời. Kết quả của mỗi phép tính không phụ thuộc vào thứ tự.

Ngược lại:

```text
A: trừ 100.000 đồng từ số dư tài khoản
B: đọc số dư tài khoản để quyết định có cho phép rút tiền tiếp không
```

B cần thấy trạng thái sau A nếu nghiệp vụ yêu cầu như vậy. Đổi thứ tự có thể làm B đọc số dư cũ và chấp nhận một giao dịch không hợp lệ.

Một phép đổi thứ tự thường an toàn khi:

- Các thao tác không phụ thuộc dữ liệu do nhau tạo ra.
- Chúng không ghi vào cùng trạng thái theo cách gây xung đột.
- Chúng giao hoán hoặc kết quả quan sát được không thay đổi khi đổi thứ tự.
- Không có hợp đồng nào yêu cầu thứ tự cụ thể, chẳng hạn thứ tự hiển thị hoặc thứ tự sự kiện.
- Việc thực hiện song song không làm lộ trạng thái trung gian ngoài dự kiến.

Đây là tiêu chí về ngữ nghĩa, không chỉ là tiêu chí về hiệu năng.

## 2. Mô hình hóa phụ thuộc bằng tập đọc và tập ghi

Để biết hai thao tác có thể đổi thứ tự không, hãy xác định mỗi thao tác đọc và ghi những trạng thái nào.

- **Read set (R):** dữ liệu hoặc trạng thái thao tác đọc.
- **Write set (W):** dữ liệu hoặc trạng thái thao tác có thể thay đổi.

Ví dụ:

| Thao tác | Read set | Write set |
| --- | --- | --- |
| Tính thuế đơn hàng | Giá, địa chỉ, loại sản phẩm | Kết quả thuế trong bộ nhớ |
| Cập nhật số dư | Số dư hiện tại, số tiền giao dịch | Số dư mới, lịch sử giao dịch |
| Gửi email xác nhận | Địa chỉ email, nội dung đơn | Hệ thống email bên ngoài |
| Ghi audit | Actor, hành động, thời điểm | Audit log |

Với hai thao tác A và B, có thể cần giữ thứ tự nếu xảy ra một trong các quan hệ:

1. **Read after write (RAW):** A ghi dữ liệu mà B đọc. B cần thấy giá trị do A tạo.
2. **Write after read (WAR):** A đọc dữ liệu trước khi B ghi đè. Đổi thứ tự có thể khiến A đọc một giá trị khác.
3. **Write after write (WAW):** cả A và B cùng ghi một trạng thái. Thứ tự có thể quyết định giá trị cuối.

Ví dụ với cùng biến `balance`:

```text
A: balance = balance - 100
B: print(balance)
```

A ghi `balance`, B đọc `balance`: đây là RAW, nên nếu yêu cầu B in số dư sau khi trừ thì A phải xảy ra trước B.

```text
A: print(balance)
B: balance = balance - 100
```

A đọc trước khi B ghi: đây là WAR nếu kết quả quan sát yêu cầu A phải đọc số dư cũ.

```text
A: balance = 500
B: balance = 700
```

Hai thao tác cùng ghi một vị trí. Nếu không có quy tắc hợp nhất, thứ tự quyết định giá trị cuối.

### 2.1. Tập đọc/ghi chỉ là bước đầu

Phân tích read/write set giúp phát hiện phụ thuộc, nhưng cần tính cả tác dụng phụ gián tiếp:

- Một hàm gọi database hoặc HTTP.
- Một getter có thể tải dữ liệu lười hoặc cập nhật cache.
- Một callback ghi log hoặc gửi metric có ý nghĩa nghiệp vụ.
- Một thao tác thay đổi trạng thái toàn cục, file, đồng hồ hoặc bộ sinh số ngẫu nhiên.
- Một lời gọi cập nhật tài nguyên mà code hiện tại không trực tiếp nhìn thấy.

Nếu không biết hàm có tác dụng phụ nào, không thể kết luận an toàn rằng engine được phép đổi thứ tự hoặc gọi nó nhiều lần.

## 3. Phụ thuộc không nhất thiết tạo thành một chuỗi tuần tự

Giả sử xử lý đơn hàng gồm các bước:

1. Xác minh địa chỉ giao hàng.
2. Tính thuế.
3. Kiểm tra hạn mức khách hàng.
4. Tạo đơn hàng sau khi các điều kiện đều đạt.

Nếu ba bước đầu độc lập, chúng có thể chạy song song. Chỉ bước tạo đơn cần chờ tất cả kết quả.

```mermaid
flowchart TD
    A[Request] --> B[Validate address]
    A --> C[Calculate tax]
    A --> D[Check customer limit]
    B --> E[Create order]
    C --> E
    D --> E
```

Đồ thị chỉ định quan hệ bắt buộc. Nó không ép ba phép kiểm tra độc lập phải chạy theo một thứ tự cụ thể. Engine có thể chọn bất kỳ lịch thực thi nào tôn trọng các cạnh của đồ thị.

### 3.1. Partial order và total order

**Total order** quy định thứ tự giữa mọi cặp thao tác. Ví dụ A rồi B rồi C.

**Partial order** chỉ quy định thứ tự ở những nơi có phụ thuộc. Ví dụ A và B đều phải hoàn tất trước C, nhưng không quy định A hay B chạy trước.

Trong hệ thống khai báo và xử lý song song, partial order thường là mô hình phù hợp hơn. Nó giữ các ràng buộc cần thiết và để engine tự khai thác phần việc độc lập.

### 3.2. Happens-before

Quan hệ *happens-before* biểu diễn thứ tự cần được bảo đảm giữa các sự kiện. Nếu A happens-before B, kết quả hoặc hiệu ứng của A phải được thiết lập trước khi B quan sát phần trạng thái liên quan.

Happens-before có thể đến từ:

- Quan hệ phụ thuộc task.
- Thứ tự chương trình được ngôn ngữ bảo đảm.
- Đồng bộ hóa bằng lock, monitor, future hoặc barrier.
- Commit/visibility của transaction.
- Thứ tự message trong một partition hoặc một stream có hợp đồng ordering.

Không nên suy ra happens-before chỉ từ thứ tự dòng code nếu các thao tác chạy trên thread hoặc hệ thống khác nhau.

## 4. Tính giao hoán và tính kết hợp quyết định khả năng sắp xếp

Hai thao tác A và B **giao hoán** (*commute*) nếu đổi thứ tự không làm thay đổi kết quả quan sát được:

\[
A(B(s)) = B(A(s))
\]

trong đó `s` là trạng thái ban đầu. Ví dụ cộng hai khoản độc lập vào một tổng số học thường giao hoán:

\[
(x + a) + b = (x + b) + a
\]

Nhưng cần xét toàn bộ hành vi. Nếu mỗi lần cộng còn phát một sự kiện có thứ tự, hai thao tác không còn tương đương theo quan sát bên ngoài dù số tổng cuối giống nhau.

**Tính kết hợp** (*associativity*) có nghĩa nhóm phép toán không làm đổi kết quả:

\[
(a + b) + c = a + (b + c)
\]

Tính kết hợp rất quan trọng với reduction song song: engine có thể chia dữ liệu thành các nhóm, tính từng nhóm rồi kết hợp kết quả.

### 4.1. Ví dụ phép toán có thể giao hoán

Nếu hai thao tác chỉ cộng hai giá trị vào một tổng và không có giới hạn trung gian:

```text
A: total = total + 10
B: total = total + 20
```

Kết quả cuối là 30 cộng với tổng ban đầu, bất kể A hay B xảy ra trước, nếu cập nhật được thực hiện an toàn và không mất dữ liệu khi chạy đồng thời.

### 4.2. Ví dụ phép toán không giao hoán

```text
A: balance = balance * 2
B: balance = balance + 10
```

Với `balance = 5`:

- A rồi B: `5 * 2 + 10 = 20`.
- B rồi A: `(5 + 10) * 2 = 30`.

Thứ tự làm thay đổi kết quả, vì vậy phải có quy tắc xác định thứ tự hoặc thiết kế lại phép tính.

### 4.3. Giao hoán toán học chưa chắc an toàn khi thực thi

Hai phép cộng có thể giao hoán về mặt toán học nhưng vẫn có thể mất cập nhật nếu hai thread cùng đọc một giá trị rồi ghi đè. Cần atomic operation, lock, transaction hoặc cấu trúc dữ liệu đồng thời để bảo đảm cập nhật không bị mất.

Tương tự, số thực dấu phẩy động không luôn có tính kết hợp chính xác do sai số làm tròn. Một reduction song song có thể cho kết quả hơi khác khi nhóm phép cộng thay đổi. Nếu yêu cầu kết quả bit-for-bit, cần chiến lược tính toán xác định phù hợp.

## 5. SQL: optimizer được đổi thứ tự nội bộ khi giữ ngữ nghĩa truy vấn

SQL mô tả kết quả quan hệ cần lấy. Người viết thường nêu `SELECT`, `JOIN`, `WHERE`, `GROUP BY` và các điều kiện; database optimizer chọn execution plan.

Ví dụ:

```sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id;
```

Optimizer có thể đẩy điều kiện lọc xuống gần bảng nguồn, chọn thứ tự join khác, dùng index hoặc chọn hash join thay vì nested-loop join. Những thay đổi này được phép khi giữ nguyên ngữ nghĩa kết quả theo hợp đồng SQL và các giả định của engine.

### 5.1. SQL không bảo đảm thứ tự dòng nếu không có `ORDER BY`

Nếu ứng dụng cần kết quả theo thứ tự, phải khai báo:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at, order_id;
```

Không có `ORDER BY`, thứ tự dòng không được bảo đảm. Kế hoạch có thể đổi theo index, thống kê, dữ liệu, phiên bản database hoặc cách chạy song song.

Nếu cần thứ tự ổn định khi nhiều dòng có cùng `created_at`, hãy thêm khóa phụ như `order_id` để tạo thứ tự xác định.

### 5.2. Không dựa vào thứ tự điều kiện trong `WHERE`

Không nên viết biểu thức mà chỉ an toàn nếu điều kiện bên trái được đánh giá trước điều kiện bên phải. Optimizer có thể biến đổi predicate hoặc chọn kế hoạch khác.

Ví dụ, nếu một phép chuyển kiểu có thể lỗi với dữ liệu không hợp lệ, không nên giả định điều kiện lọc chuỗi luôn được đánh giá trước phép chuyển kiểu. Hãy dùng hàm chuyển đổi an toàn, dữ liệu đã chuẩn hóa hoặc cấu trúc truy vấn bảo đảm ngữ nghĩa độc lập với thứ tự đánh giá.

### 5.3. Hàm SQL có tác dụng phụ làm giảm quyền tối ưu

User-defined function có thể đọc trạng thái ngoài, ghi dữ liệu, gửi message hoặc phụ thuộc đồng hồ. Nếu truy vấn dựa vào số lần gọi hoặc thứ tự gọi hàm, việc optimizer đẩy lọc, đổi join hoặc chạy song song có thể làm hành vi bất ngờ.

Không nên dùng hàm có side effect như một cách ngầm điều khiển thứ tự của câu truy vấn khai báo. Hãy tách command thay đổi trạng thái thành thao tác có ranh giới và thứ tự rõ ràng.

## 6. Java Stream: thứ tự encounter và side effect

Java Stream mô tả pipeline xử lý dữ liệu qua các phép như `filter`, `map`, `sorted`, `distinct`, `reduce` và `collect`. Stream có thể thực hiện lazy và có thể chạy tuần tự hoặc song song.

Ví dụ:

```java
List<String> names = people.stream()
    .filter(Person::isActive)
    .map(Person::name)
    .sorted()
    .toList();
```

Pipeline mô tả dữ liệu cần lấy. Các thao tác trung gian thường không chạy cho đến khi có terminal operation. Stream implementation có thể tối ưu cách duyệt, kết hợp thao tác hoặc xử lý song song trong giới hạn hợp đồng.

### 6.1. Encounter order

Encounter order là thứ tự mà nguồn stream định nghĩa cho các phần tử. List stream thường có encounter order; một số nguồn như HashSet không cam kết thứ tự ổn định.

Các thao tác có thể giữ, tạo hoặc làm mất ý nghĩa thứ tự tùy đặc tính nguồn và operation. Nếu ứng dụng cần thứ tự, hãy dùng nguồn có order và terminal operation phù hợp.

### 6.2. `forEach` và `forEachOrdered`

```java
items.parallelStream()
    .forEach(this::process);
```

Với parallel stream, `forEach` không bảo đảm hành động được gọi theo encounter order. Các phần tử có thể được xử lý trên nhiều thread.

Nếu cần thực hiện action theo encounter order:

```java
items.parallelStream()
    .forEachOrdered(this::writeInOrder);
```

`forEachOrdered` giữ thứ tự hành động theo encounter order, nhưng có thể làm giảm cơ hội song song ở bước terminal. Chỉ dùng khi thứ tự là một phần của hợp đồng kết quả.

### 6.3. Tránh side effect trong `map` và `filter`

Không nên dùng intermediate operation để cập nhật biến ngoài hoặc ghi dữ liệu:

```java
List<Result> results = items.parallelStream()
    .map(item -> {
        auditLog.add("processing " + item.id()); // side effect nguy hiểm
        return transform(item);
    })
    .toList();
```

Side effect có thể chạy trên nhiều thread, theo thứ tự khác nhau hoặc không chạy cho mọi phần tử trong một số pipeline có short-circuit hoặc optimization hợp lệ. Chia sẻ `auditLog` không an toàn nếu collection không hỗ trợ cập nhật đồng thời.

Nên để intermediate operations tạo giá trị mới và dùng collector phù hợp để gom kết quả. Nếu cần phát side effect, tách nó thành bước rõ ràng với cơ chế đồng bộ, retry và xử lý lỗi thích hợp.

### 6.4. `reduce` cần phép toán phù hợp

Một reduction song song có thể chia dữ liệu thành các nhóm rồi kết hợp partial result. Vì vậy, hàm accumulator/combiner cần tuân thủ tính kết hợp và identity theo hợp đồng của `reduce`.

Ví dụ cộng số nguyên:

```java
int total = values.parallelStream()
    .reduce(0, Integer::sum);
```

Phép cộng có identity là 0 và có tính kết hợp trong miền số nguyên không tràn. Nếu dùng phép trừ, việc chia nhóm có thể làm kết quả khác với phép tính tuần tự.

### 6.5. Stateless và stateful operations

`map` và `filter` thường là stateless khi hàm của chúng không phụ thuộc trạng thái thay đổi giữa các phần tử. `sorted` và `distinct` là ví dụ operation có thể cần trạng thái hoặc nhìn nhiều phần tử.

Stateful operation có thể cần buffering hoặc đồng bộ nhiều hơn, làm giảm khả năng pipeline chạy song song hiệu quả. Hàm truyền vào vẫn phải không can thiệp vào nguồn và tránh trạng thái chia sẻ không an toàn.

## 7. Logic và constraint: lời giải có thể không có thứ tự tự nhiên

Trong lập trình logic hoặc constraint programming, người viết mô tả quan hệ cần thỏa mãn thay vì nêu chuỗi bước tìm lời giải. Solver có thể chọn thứ tự biến, ràng buộc hoặc chiến lược tìm kiếm theo heuristic.

Ví dụ bài toán xếp lịch:

- Mỗi công việc phải được gán một khung giờ.
- Hai công việc dùng cùng phòng không được trùng giờ.
- Một công việc chỉ được bắt đầu sau khi công việc tiền nhiệm kết thúc.
- Một số công việc có thể diễn ra song song.

Solver tìm một phép gán thỏa mãn các ràng buộc. Nếu có nhiều nghiệm, thứ tự nghiệm được tìm thấy không nhất thiết ổn định hoặc mang ý nghĩa ưu tiên, trừ khi mô hình có mục tiêu tối ưu hoặc quy tắc thứ tự rõ.

### 7.1. Thứ tự tìm kiếm không phải ngữ nghĩa của lời giải

Một solver có thể tìm nghiệm A trước nghiệm B do heuristic, thứ tự biến hoặc phiên bản solver. Nếu ứng dụng cần nghiệm có chi phí thấp nhất, cần khai báo objective function và điều kiện tối ưu thay vì dựa vào nghiệm đầu tiên được tìm thấy.

### 7.2. Không gắn side effect vào quá trình thử nghiệm lời giải

Solver có thể thử nhiều nhánh, quay lui và loại bỏ một phần lựa chọn. Nếu mỗi lần thử lại gửi email, ghi database hoặc tạo tài nguyên bên ngoài, các tác dụng phụ có thể tồn tại dù nhánh đó không thuộc nghiệm cuối.

Hãy để solver tạo một kết quả thuần dữ liệu. Sau khi chọn nghiệm và xác nhận các điều kiện cần thiết, thực hiện command áp dụng kết quả ở một bước riêng.

## 8. Tác dụng phụ khiến thứ tự trở thành một phần của hợp đồng

Tác dụng phụ là thay đổi có thể quan sát ngoài giá trị trả về của phép tính, chẳng hạn:

- Ghi database hoặc file.
- Gửi email, webhook hoặc message.
- Cập nhật cache hoặc trạng thái dùng chung.
- Thay đổi số dư, tồn kho hoặc trạng thái đơn.
- Ghi audit log mà thứ tự có ý nghĩa.
- Gọi dịch vụ thanh toán hoặc hệ thống bên ngoài.

Hai phép tính có thể trả cùng kết quả nhưng tạo side effect khác nhau nếu đổi thứ tự. Ví dụ:

```text
A: gửi email "Đơn hàng đã được xác nhận"
B: cập nhật đơn hàng sang CONFIRMED
```

Nếu A chạy trước B và B thất bại, khách hàng nhận email xác nhận cho một đơn chưa được xác nhận. Nếu B chạy trước A nhưng gửi email thất bại, đơn đã xác nhận nhưng khách hàng chưa nhận thông báo. Cả hai thứ tự đều có rủi ro nếu không có quy trình xử lý lỗi rõ ràng.

### 8.1. Tách tính toán thuần khỏi hành động

Một thiết kế tốt thường chia thành:

1. Tính toán và validation thuần: tạo quyết định hoặc kế hoạch.
2. Commit trạng thái nội bộ: transaction hoặc thao tác nguyên tử.
3. Phát side effect ngoài: outbox, message hoặc workflow có thể retry.

```text
Input
  |
  v
Pure calculation / validation
  |
  v
Command plan
  |
  v
Database transaction
  - update business state
  - write outbox event
  |
  v
Commit
  |
  v
Publisher -> email / message / external API
```

Tách bước giúp biết rõ thứ tự nào là bắt buộc và nơi nào có thể retry mà không tạo tác dụng phụ trùng.

### 8.2. Idempotency không thay thế thứ tự

Idempotency giúp một hành động được gửi lặp mà không tạo hiệu quả trùng trong phạm vi khóa hoặc định danh được xác định. Nhưng nó không tự giải quyết hai hành động khác nhau đến sai thứ tự.

Ví dụ, `SetStatus(CONFIRMED)` và `SetStatus(CANCELLED)` đều có thể idempotent riêng, nhưng nếu sự kiện hủy đến trước rồi sự kiện xác nhận cũ đến sau, trạng thái cuối có thể sai nghiệp vụ. Cần version, sequence number, state transition guard hoặc quy tắc xử lý event cũ.

## 9. Transaction bảo vệ một nhóm thay đổi, không tự định nghĩa mọi thứ tự

Transaction thường cung cấp tính nguyên tử cho các thao tác tài nguyên được quản lý: commit tất cả hoặc rollback theo hợp đồng. Nhưng transaction không tự làm mọi thao tác bên ngoài database trở thành nguyên tử, và cũng không tự xác định mọi thứ tự nghiệp vụ.

Ví dụ trong một transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

INSERT INTO transfers(source_id, target_id, amount)
VALUES ('A', 'B', 100);

COMMIT;
```

Các lệnh được thực hiện trong transaction theo thứ tự câu lệnh, nhưng khả năng bảo vệ trước các transaction đồng thời phụ thuộc isolation, khóa, constraint và database. Nếu cần bảo đảm số dư không âm, phải có điều kiện cập nhật hoặc constraint thích hợp; chỉ gom lệnh vào transaction không đủ.

### 9.1. Isolation và serializability

Isolation quy định mức độ transaction nhìn thấy thay đổi của transaction khác. Serializable hướng tới kết quả tương đương một thứ tự tuần tự nào đó của các transaction, nhưng database có thể từ chối một transaction do serialization conflict và yêu cầu thử lại.

Serializability không có nghĩa mọi lệnh trong ứng dụng đều chạy tuần tự toàn cục. Nó là thuộc tính của lịch transaction đối với tài nguyên và ngữ nghĩa database được quản lý.

### 9.2. Không thể rollback email hoặc HTTP bằng rollback database thông thường

Nếu một transaction gửi HTTP rồi sau đó rollback, dịch vụ bên ngoài không tự biết để hoàn tác. Với tác dụng phụ ngoài database, cân nhắc:

- Transactional outbox để ghi ý định phát sự kiện cùng transaction.
- Idempotency key để chống xử lý trùng.
- Retry có giới hạn và phân loại lỗi.
- Saga/compensation cho quy trình nhiều dịch vụ.
- Audit và trạng thái workflow để có thể phục hồi.

## 10. Event ordering trong hệ thống bất đồng bộ

Message broker và event stream thường cung cấp thứ tự trong một phạm vi nhất định, chẳng hạn trong một partition hoặc theo một key. Không nên giả định thứ tự toàn cục giữa mọi message hoặc mọi partition.

Ví dụ các event của cùng một đơn hàng:

```text
OrderCreated(version=1)
OrderPaid(version=2)
OrderShipped(version=3)
```

Consumer cần áp dụng event theo version hoặc sequence phù hợp. Nếu `OrderShipped` đến trước `OrderPaid`, consumer có thể giữ event, retry, yêu cầu đồng bộ hoặc áp dụng quy tắc phục hồi. Chỉ dựa vào thời điểm nhận message có thể dẫn đến trạng thái không hợp lệ.

### 10.1. Ordering key và partition

Nếu broker bảo đảm thứ tự trong partition, các event cần có thứ tự có thể được gửi cùng key để đi vào cùng partition. Đổi lại, partition đó có thể trở thành điểm giới hạn thông lượng. Phạm vi bảo đảm phải được xác định theo broker và cấu hình thực tế.

### 10.2. Event có version giúp phát hiện dữ liệu cũ

Mỗi aggregate có thể tăng version sau một thay đổi. Consumer so sánh version event với version hiện tại để phát hiện event trùng, cũ hoặc đến sai thứ tự.

Không phải mọi event đều có thể bỏ qua nếu version nhỏ hơn. Một số hệ thống cần giữ đầy đủ lịch sử hoặc xử lý event theo chuỗi. Quy tắc phải phù hợp với nghiệp vụ.

## 11. Desired state và reconciliation không cam kết một thứ tự bước duy nhất

Trong hệ thống desired state, người dùng mô tả trạng thái đích. Controller quan sát trạng thái hiện tại, tính toán chênh lệch rồi thực hiện các thay đổi cần thiết.

Một controller có thể chạy lặp lại nhiều lần. Vì vậy, hành động nên idempotent hoặc có thể phát hiện trạng thái đã áp dụng. Thứ tự các thay đổi chỉ cần bị ràng buộc ở nơi có dependency thật.

Ví dụ triển khai ứng dụng:

```text
1. Tạo network
2. Tạo database
3. Khởi động service
4. Cập nhật route
```

Service cần network và database sẵn sàng trước khi phục vụ request. Nhưng việc tải image và chuẩn bị secret có thể diễn ra song song nếu nền tảng cho phép. Controller có thể retry một bước thất bại mà không chạy lại mọi bước trước nếu trạng thái hiện tại đã đạt yêu cầu.

### 11.1. Readiness khác với việc tài nguyên đã được tạo

Một database resource tồn tại chưa chắc đã sẵn sàng nhận kết nối. Dependency cần có thể là readiness condition, không chỉ là thứ tự tạo object.

### 11.2. Controller phải chịu được trạng thái trung gian

Trong hệ thống phân tán, một phần tài nguyên có thể đã được cập nhật trong khi phần khác còn chờ. Controller cần quan sát, retry và hội tụ về desired state. Không nên giả định toàn bộ thay đổi diễn ra như một transaction nguyên tử duy nhất.

## 12. Cách quyết định thao tác nào được phép đổi thứ tự

Với mỗi cặp thao tác A và B, hãy trả lời:

1. A và B đọc những trạng thái nào?
2. A và B ghi những trạng thái nào?
3. Có RAW, WAR hoặc WAW dependency không?
4. Hai thao tác có giao hoán và kết hợp trong miền dữ liệu thực tế không?
5. Có side effect nào quan sát được theo thứ tự không?
6. Có thể chạy đồng thời mà không mất cập nhật hoặc vi phạm invariant không?
7. Có hợp đồng thứ tự bên ngoài như event sequence hoặc audit sequence không?
8. Nếu một thao tác thất bại giữa chừng, thao tác kia có cần rollback, retry hoặc compensation không?

Có thể phân loại kết quả:

| Kết quả phân tích | Cách xử lý |
| --- | --- |
| Không phụ thuộc, không side effect, kết quả độc lập | Có thể đổi thứ tự hoặc chạy song song. |
| Có phụ thuộc dữ liệu | Khai báo dependency và giữ happens-before cần thiết. |
| Cùng ghi trạng thái nhưng thao tác giao hoán và cập nhật an toàn | Có thể song song nếu cơ chế ghi bảo vệ không mất cập nhật. |
| Cùng ghi trạng thái và không giao hoán | Đặt thứ tự, transaction hoặc cơ chế điều phối rõ. |
| Side effect ngoài hệ thống | Tách khỏi tính toán; dùng outbox, idempotency, retry hoặc compensation. |
| Chưa biết đầy đủ side effect | Không giả định có thể reorder; làm rõ hợp đồng hoặc cô lập tác dụng phụ. |

## 13. Ví dụ thiết kế lại một pipeline có side effect

Giả sử đoạn mã sau xử lý từng đơn:

```java
orders.parallelStream().forEach(order -> {
    inventory.reserve(order.items());
    payment.charge(order.payment());
    email.sendConfirmation(order.email());
    orderRepository.markConfirmed(order.id());
});
```

Đoạn mã có nhiều vấn đề:

- `forEach` của parallel stream không bảo đảm thứ tự giữa các đơn.
- Một bước có thể thành công rồi bước sau thất bại.
- Payment có thể đã thu tiền nhưng email hoặc database update lỗi.
- Retry có thể giữ hàng hoặc thu tiền lần nữa.
- Các thao tác trên cùng sản phẩm hoặc tài khoản có thể tranh chấp.
- Không có ranh giới transaction hoặc quy trình compensation rõ ràng.

Một thiết kế tốt hơn tách tính toán, commit và side effect:

```text
Validate commands
       |
       v
Build execution plan
       |
       v
For each order, coordinate required state changes
       |
       v
Transaction:
  reserve inventory
  create pending order
  write outbox event
       |
       v
Commit
       |
       v
Payment workflow with idempotency key
       |
       v
Confirm or compensate order
       |
       v
Publish notification event
```

Các đơn độc lập có thể được xử lý song song nếu tài nguyên không xung đột và mỗi workflow có định danh/idempotency phù hợp. Các bước trong cùng một đơn có dependency rõ ràng và cần được điều phối theo trạng thái nghiệp vụ.

Đây là ví dụ kiến trúc, không phải công thức bắt buộc. Một số hệ thống cần giữ hàng trước khi thanh toán; hệ thống khác có thể authorize payment trước. Thứ tự phải phản ánh chính sách và khả năng bù trừ của nhà cung cấp.

## 14. Kiểm thử khả năng đổi thứ tự và tác dụng phụ

Kiểm thử chỉ chạy một lần theo một thứ tự không đủ để chứng minh hai thao tác độc lập. Cần kiểm tra các lịch thực thi và tình huống cạnh tranh phù hợp.

### 14.1. Kiểm thử tính giao hoán

Với hai thao tác được cho là giao hoán, so sánh kết quả:

```text
run(A then B, initialState)
run(B then A, initialState)
```

So sánh toàn bộ trạng thái và hiệu ứng quan sát được, không chỉ giá trị trả về. Nếu có event hoặc audit log, xác định thứ tự của chúng có thuộc hợp đồng không.

### 14.2. Kiểm thử concurrency

- Chạy hai cập nhật đồng thời trên cùng tài nguyên.
- Xác nhận không mất cập nhật.
- Kiểm tra invariant sau khi cả hai hoàn tất.
- Mô phỏng timeout, deadlock hoặc serialization failure.
- Kiểm tra retry có tạo tác dụng phụ trùng không.

### 14.3. Kiểm thử failure giữa các bước

Cho từng bước có side effect thất bại tại các điểm khác nhau. Xác nhận trạng thái cuối có thể phục hồi, event không bị mất, retry không nhân đôi giao dịch và compensation được ghi nhận.

### 14.4. Kiểm thử hợp đồng thứ tự

Nếu event phải theo version, xác nhận consumer xử lý event đến sai thứ tự. Nếu kết quả SQL cần thứ tự, xác nhận truy vấn có `ORDER BY` và khóa phụ đủ xác định. Nếu Stream cần encounter order, xác nhận dùng nguồn có order và terminal operation phù hợp.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Engine có thể đổi thứ tự tùy ý trong chương trình khai báo. | Chỉ được đổi thứ tự khi giữ nguyên ngữ nghĩa và các quan sát được cam kết. |
| Hai thao tác không đọc cùng biến thì chắc chắn độc lập. | Chúng có thể có side effect gián tiếp qua database, file, mạng hoặc trạng thái toàn cục. |
| Cùng ghi một giá trị số thì luôn có thể chạy song song. | Cần xét giao hoán, invariant trung gian và cơ chế atomic để tránh lost update. |
| SQL chạy theo thứ tự điều kiện viết trong `WHERE`. | Optimizer có thể biến đổi predicate; không dựa vào thứ tự đánh giá không được bảo đảm. |
| SQL trả dòng theo thứ tự lưu trong bảng. | Chỉ `ORDER BY` mới xác định thứ tự kết quả. |
| `parallelStream().forEach()` giữ thứ tự List. | `forEach` không bảo đảm encounter order; `forEachOrdered` có hợp đồng khác. |
| `map` và `filter` luôn chạy đúng một lần theo thứ tự phần tử. | Pipeline có thể lazy, short-circuit hoặc song song; tránh side effect trong intermediate operation. |
| Transaction làm mọi side effect trở nên nguyên tử. | Transaction chỉ quản lý resource thuộc phạm vi transaction manager; email/HTTP cần cơ chế riêng. |
| Idempotency giải quyết mọi vấn đề thứ tự. | Nó chống hiệu quả trùng cho cùng hành động logic, không tự xử lý hai hành động khác nhau đến sai thứ tự. |
| Desired-state controller chạy mỗi bước đúng một lần. | Reconciliation có thể lặp và quan sát trạng thái trung gian; thao tác cần idempotent hoặc có thể phát hiện đã áp dụng. |

## 16. Quy trình thiết kế ràng buộc thứ tự

Khi một engine hoặc pipeline có quyền reorder, hãy làm theo các bước:

1. **Xác định hành vi quan sát được:** kết quả, trạng thái, event, log hoặc thứ tự nào là một phần hợp đồng?
2. **Liệt kê read/write set:** tính cả tác dụng phụ gián tiếp của hàm và provider.
3. **Tìm dependency:** đánh dấu RAW, WAR và WAW.
4. **Kiểm tra tính giao hoán/kết hợp:** bao gồm giới hạn, sai số và invariant trung gian.
5. **Tách pure computation khỏi command:** để phần tính toán có thể reorder và parallelize an toàn.
6. **Khai báo partial order:** chỉ giữ cạnh cần thiết, tránh ép mọi thao tác thành một chuỗi.
7. **Bảo vệ cập nhật đồng thời:** dùng transaction, atomic update, lock, version hoặc constraint phù hợp.
8. **Thiết kế side effect:** outbox, idempotency, retry và compensation theo vòng đời hành động.
9. **Nêu rõ thứ tự kết quả:** dùng `ORDER BY`, encounter-order operation, sequence number hoặc ordering key khi cần.
10. **Kiểm thử nhiều lịch thực thi:** đổi thứ tự, chạy song song, tiêm lỗi và xác nhận invariant vẫn đúng.

## Kết luận

Engine chỉ nên thay đổi thứ tự những thao tác khi sự thay đổi đó giữ nguyên ngữ nghĩa và các hiệu ứng mà chương trình cam kết cho bên ngoài. Phụ thuộc RAW, WAR, WAW, trạng thái dùng chung, tính không giao hoán và side effect tạo ra những ràng buộc cần được mô tả rõ. Các thao tác độc lập có thể được tổ chức thành partial order để engine chạy song song hoặc tối ưu lịch thực thi.

SQL optimizer, Java Stream, solver logic và controller desired-state đều có thể tự chọn cách thực hiện trong phạm vi hợp đồng của chúng. Khi có tác dụng phụ, cần tách tính toán thuần khỏi hành động, bảo vệ invariant bằng transaction hoặc cơ chế đồng thời, và quản lý event bằng thứ tự, version, idempotency hoặc compensation phù hợp. Mục tiêu là để engine tự do tối ưu phần thực sự độc lập trong khi thứ tự nghiệp vụ quan trọng vẫn được bảo toàn.
