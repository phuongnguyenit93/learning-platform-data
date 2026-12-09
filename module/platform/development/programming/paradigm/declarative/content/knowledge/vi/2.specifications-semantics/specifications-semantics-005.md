# Kết quả duy nhất, nhiều kết quả và trường hợp không có kết quả

Khi viết một đặc tả khai báo, ta mô tả điều kiện mà kết quả phải thỏa mãn. Đặc tả đó có thể cho phép không có kết quả nào, đúng một kết quả hoặc nhiều kết quả. Đây là một phần của **ngữ nghĩa đặc tả**: nó cho biết tập kết quả nào được xem là hợp lệ, chứ không chỉ cho biết engine sẽ chạy câu lệnh ra sao.

Ví dụ, yêu cầu “tìm khách hàng có địa chỉ email này” nghe có vẻ đơn giản, nhưng có ba khả năng. Không có khách hàng nào khớp; có đúng một khách hàng; hoặc dữ liệu có nhiều khách hàng cùng email. Nếu chương trình mặc định luôn có một khách hàng, trường hợp dữ liệu thực tế không đáp ứng giả định đó có thể dẫn đến lỗi, chọn nhầm bản ghi hoặc che giấu dữ liệu trùng lặp.

Trong lập trình khai báo, cần xác định rõ số lượng kết quả được phép, cách biểu diễn từng trường hợp và hành vi của hệ thống khi kết quả không đúng số lượng mong đợi. Điều này áp dụng cho truy vấn SQL, pipeline Java Stream, suy diễn logic, solver ràng buộc, DSL và cấu hình trạng thái mong muốn.

## 1. Đặc tả xác định một tập kết quả

Có thể hình dung một đặc tả (S) cùng dữ liệu và môi trường đầu vào xác định một tập các kết quả hợp lệ:

\[
R(S) = \{r \mid r \text{ thỏa mãn đặc tả } S\}
\]

Số phần tử của tập này tạo ra ba trường hợp cơ bản:

| Số kết quả hợp lệ | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| 0 | Không có kết quả thỏa đặc tả | Đây là dữ liệu không tồn tại, đầu vào không hợp lệ hay bài toán vô nghiệm? |
| 1 | Có đúng một kết quả | Có thể khẳng định kết quả duy nhất trong phạm vi dữ liệu và giả định hiện tại không? |
| Nhiều hơn 1 | Có nhiều kết quả hợp lệ | Ứng dụng chấp nhận tất cả, cần chọn một, hay đặc tả còn thiếu điều kiện? |

Ví dụ với điều kiện “đơn hàng có trạng thái `PAID` và thuộc khách hàng `C42`”:

- Không có đơn hàng phù hợp: tập kết quả rỗng.
- Có một đơn hàng phù hợp: tập kết quả có một phần tử.
- Có nhiều đơn hàng phù hợp: tập kết quả có nhiều phần tử; đây có thể là hành vi hoàn toàn đúng nếu yêu cầu là liệt kê các đơn đã thanh toán.

Điểm quan trọng là **nhiều kết quả không tự động có nghĩa là lỗi**. Nó chỉ là lỗi khi hợp đồng của bài toán yêu cầu đúng một kết quả. Tương tự, không có kết quả không nhất thiết là lỗi: tìm kiếm không có kết quả thường là tình huống bình thường, trong khi không tìm được một cấu hình bắt buộc có thể là lỗi vận hành.

Số lượng kết quả cũng phụ thuộc vào phạm vi đánh giá. Một truy vấn trên ảnh chụp dữ liệu tại thời điểm này có thể trả về một hàng; truy vấn sau đó có thể trả về hai hàng vì dữ liệu đã thay đổi. Một solver có thể tìm được nhiều nghiệm trong mô hình hiện tại, nhưng thêm một ràng buộc mới sẽ làm tập nghiệm nhỏ lại. Khi nói “duy nhất”, cần nói rõ duy nhất đối với dữ liệu, phiên bản đặc tả, giả định và thời điểm nào.

```mermaid
flowchart TD
    A[Đánh giá đặc tả] --> B{Có bao nhiêu kết quả hợp lệ?}
    B -->|0| C[Không có kết quả]
    B -->|1| D[Đúng một kết quả]
    B -->|Nhiều hơn 1| E[Nhiều kết quả]
    C --> F[Biểu diễn rỗng hoặc báo lỗi theo hợp đồng]
    D --> G[Trả kết quả duy nhất]
    E --> H[Trả tập kết quả hoặc áp dụng quy tắc chọn]
```

## 2. SQL: truy vấn có thể trả về 0, 1 hoặc nhiều hàng

Một câu `SELECT` thông thường mô tả tập hàng cần lấy. Kết quả có thể rỗng, có một hàng hoặc có nhiều hàng:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 'C42'
  AND status = 'PAID';
```

Nếu khách hàng chưa có đơn đã thanh toán, truy vấn trả về 0 hàng. Nếu có một đơn, kết quả có 1 hàng. Nếu có nhiều đơn, truy vấn trả về tất cả các hàng phù hợp. Đây là hành vi đúng của một truy vấn danh sách.

### 2.1. Điều kiện lọc không chứng minh tính duy nhất

Giả sử ứng dụng tra cứu tài khoản bằng email:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email;
```

Điều kiện `WHERE email = :email` chỉ lọc những hàng có email bằng giá trị truyền vào. Nó không đảm bảo chỉ có một hàng. Nếu nghiệp vụ yêu cầu mỗi email xác định duy nhất một tài khoản, quy tắc đó cần được bảo vệ ở tầng dữ liệu, ví dụ:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL
);
```

`UNIQUE` tạo ràng buộc duy nhất cho giá trị hoặc tổ hợp cột theo quy tắc của hệ quản trị cơ sở dữ liệu. `NOT NULL` được thêm vì cách xử lý `NULL` trong ràng buộc duy nhất có khác biệt giữa các hệ quản trị và cấu hình. Nếu email là định danh nghiệp vụ, cần xác định rõ quy tắc chuẩn hóa chữ hoa/thường, khoảng trắng và giá trị thiếu trước khi tạo ràng buộc.

Ràng buộc ở cơ sở dữ liệu có ý nghĩa hơn việc chỉ kiểm tra trong mã ứng dụng. Hai yêu cầu đồng thời có thể cùng đọc thấy “chưa có email này” rồi cùng chèn một hàng. Ràng buộc duy nhất giúp cơ sở dữ liệu bảo vệ bất biến ngay cả khi có nhiều tiến trình ghi cùng lúc. Ứng dụng vẫn cần xử lý lỗi vi phạm ràng buộc như một kết quả có thể xảy ra.

Với khóa ghép, tính duy nhất áp dụng cho cả tổ hợp:

```sql
CREATE TABLE memberships (
    organization_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    role_name VARCHAR(40) NOT NULL,
    UNIQUE (organization_id, user_id)
);
```

Một người dùng có thể tham gia nhiều tổ chức, và một tổ chức có nhiều người dùng, nhưng một cặp tổ chức-người dùng chỉ xuất hiện một lần. Ràng buộc này thể hiện quy tắc dữ liệu ngay tại nơi lưu trữ.

### 2.2. `LIMIT 1` không làm cho dữ liệu trở nên duy nhất

Một cách thường gặp để lấy một hàng là:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email
LIMIT 1;
```

`LIMIT 1` giới hạn số hàng trả về tối đa là một. Nó không chứng minh rằng chỉ có một hàng thỏa điều kiện. Nếu dữ liệu có năm tài khoản trùng email, truy vấn chỉ trả một trong số đó và che đi bốn hàng còn lại. Khi không có `ORDER BY`, hàng được chọn cũng không có thứ tự được bảo đảm.

Nếu nghiệp vụ thật sự cho phép chọn một ứng viên, phải mô tả tiêu chí chọn:

```sql
SELECT account_id, display_name
FROM accounts
WHERE email = :email
ORDER BY created_at DESC, account_id DESC
LIMIT 1;
```

Ở đây, truy vấn chọn ứng viên mới nhất; `account_id` là tiêu chí phụ để phân định các hàng có cùng `created_at`. Kết quả được chọn theo thứ tự xác định nếu các cột sắp xếp tạo thành thứ tự đủ phân biệt trong tập dữ liệu. Dù vậy, đây vẫn là **chọn một trong nhiều kết quả**, không phải bảo đảm dữ liệu chỉ có một kết quả.

### 2.3. Truy vấn con vô hướng có hợp đồng số lượng riêng

Một truy vấn con vô hướng (*scalar subquery*) được dùng tại vị trí cần một giá trị đơn:

```sql
SELECT
    customer_id,
    (SELECT MAX(total_amount)
     FROM orders
     WHERE orders.customer_id = customers.customer_id) AS max_order
FROM customers;
```

Theo ngữ nghĩa SQL, truy vấn con vô hướng có các trường hợp:

- Không có hàng: biểu thức nhận giá trị `NULL`.
- Có đúng một hàng: biểu thức nhận giá trị của hàng đó.
- Có nhiều hơn một hàng: phát sinh lỗi vì biểu thức cần một giá trị đơn.

Trong ví dụ trên, `MAX` là hàm tổng hợp không có `GROUP BY`, nên mỗi lần tính tạo ra một hàng kết quả; nếu không có đơn phù hợp thì giá trị tổng hợp có thể là `NULL`. Nếu thay bằng một truy vấn trả về trực tiếp nhiều hàng mà không tổng hợp, truy vấn có thể lỗi khi số hàng vượt quá một.

Khi chỉ cần biết có tồn tại hàng phù hợp hay không, `EXISTS` diễn đạt ý định rõ hơn:

```sql
SELECT customer_id
FROM customers c
WHERE EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

`EXISTS` trả lời câu hỏi có ít nhất một hàng hay không. Nó không yêu cầu truy vấn phải trả ra hoặc đếm tất cả các hàng phù hợp.

### 2.4. Kết quả tổng hợp trên tập rỗng cần được hiểu đúng

Các hàm tổng hợp không phải lúc nào cũng có cùng cách xử lý khi đầu vào rỗng. Ví dụ:

```sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE customer_id = 'C-NONE';
```

Không có đơn hàng phù hợp thì `COUNT(*)` trả về một hàng với giá trị `0`. Một truy vấn có hàm tổng hợp nhưng không có `GROUP BY` thường vẫn trả về một hàng cho tập đầu vào rỗng. Ngược lại, nếu thêm `GROUP BY`, không có nhóm nào được tạo ra thì kết quả có thể là 0 hàng.

Các hàm như `SUM`, `AVG`, `MIN` và `MAX` thường trả về `NULL` khi không có giá trị đầu vào phù hợp, trong khi `COUNT` trả về `0`. Vì vậy, cần phân biệt ba điều: không có hàng kết quả, có một hàng chứa `NULL`, và có một hàng chứa giá trị `0`. Chúng không mang cùng ý nghĩa nghiệp vụ.

## 3. Java Stream: phân biệt lấy một phần tử và chứng minh chỉ có một

Java Stream cung cấp các thao tác phù hợp với những hợp đồng số lượng khác nhau. Ví dụ, khi lọc tài khoản theo email:

```java
List<Account> matches = accounts.stream()
    .filter(account -> account.email().equals(email))
    .toList();
```

`toList()` giữ lại tất cả phần tử phù hợp. Danh sách rỗng biểu thị không có phần tử; danh sách có một phần tử biểu thị đúng một phần tử trong nguồn đã xét; danh sách có nhiều phần tử biểu thị nhiều kết quả.

Nếu nghiệp vụ yêu cầu đúng một tài khoản, mã cần kiểm tra số lượng:

```java
if (matches.isEmpty()) {
    throw new AccountNotFoundException(email);
}

if (matches.size() > 1) {
    throw new DuplicateAccountEmailException(email);
}

Account account = matches.get(0);
```

Đoạn mã thể hiện ba trường hợp riêng biệt. Trong một hệ thống lớn, có thể đóng gói logic này thành hàm hoặc kiểu kết quả riêng để tránh lặp lại cách kiểm tra ở nhiều nơi.

### 3.1. `findFirst()` không có nghĩa là chỉ có một kết quả

```java
Optional<Account> account = accounts.stream()
    .filter(a -> a.email().equals(email))
    .findFirst();
```

`findFirst()` trả về phần tử đầu tiên theo thứ tự gặp nếu Stream có thứ tự, hoặc `Optional.empty()` nếu không tìm thấy phần tử. Nó dừng ở một kết quả đầu tiên và không kiểm tra xem phía sau còn phần tử phù hợp hay không. Do đó, `findFirst()` phù hợp với yêu cầu “lấy phần tử đầu tiên”, không đủ để thực hiện yêu cầu “xác nhận có đúng một phần tử”.

`findAny()` cho phép lấy bất kỳ phần tử phù hợp nào. Nó hữu ích khi không cần ưu tiên phần tử đầu tiên, đặc biệt trong xử lý song song, nhưng kết quả được chọn có thể thay đổi giữa các lần chạy. Cả `findFirst()` và `findAny()` đều không chứng minh tính duy nhất của tập kết quả.

### 3.2. `Optional` biểu diễn có hoặc không có một giá trị

`Optional<T>` thường được dùng cho hợp đồng “không có hoặc có một giá trị” (*zero-or-one*). Ví dụ:

```java
Optional<Account> account = findAccountByEmail(email);

account.ifPresentOrElse(
    this::openAccount,
    () -> showNotFoundMessage(email)
);
```

Kiểu trả về này làm cho trường hợp không tìm thấy trở nên tường minh. Tuy nhiên, nếu truy vấn nền có thể trả nhiều tài khoản mà hàm chỉ gọi `findFirst()`, `Optional` đang che đi khả năng trùng lặp. Kiểu trả về không tự chứng minh dữ liệu duy nhất; điều đó cần đến ràng buộc dữ liệu hoặc logic kiểm tra đầy đủ.

### 3.3. Phép giảm có thể cần phân biệt tập rỗng và giá trị mặc định

Một phép `reduce` không có giá trị khởi tạo trả về `Optional<T>`:

```java
Optional<Integer> total = amounts.stream()
    .reduce(Integer::sum);
```

Nếu Stream rỗng, kết quả là `Optional.empty()`. Nếu có phần tử, kết quả chứa giá trị giảm. Ngược lại, phiên bản có giá trị khởi tạo:

```java
int total = amounts.stream()
    .reduce(0, Integer::sum);
```

trả về `0` khi Stream rỗng. Đây là lựa chọn đúng nếu `0` là phần tử đơn vị của phép cộng và nghiệp vụ xem tổng của tập rỗng là 0. Nhưng với một phép tính khác, giá trị khởi tạo có thể làm mất phân biệt giữa “không có dữ liệu” và “có dữ liệu nhưng kết quả bằng giá trị mặc định”.

Khi thiết kế API, hãy chọn `List<T>` cho 0..N kết quả, `Optional<T>` cho 0..1 kết quả, và một hợp đồng kiểm tra hoặc kiểu kết quả rõ ràng khi bắt buộc đúng một kết quả. Không dùng thao tác lấy phần tử đầu tiên để thay thế cho việc kiểm tra tính duy nhất.

## 4. Lập trình logic: không có lời giải, một lời giải hay nhiều lời giải

Trong lập trình logic, một truy vấn tìm các phép gán biến làm cho các sự kiện và quy tắc trở nên đúng. Ví dụ:

```prolog
parent(anna, ben).
parent(anna, chi).
parent(ben, dan).

grandparent(X, Y) :-
    parent(X, Z),
    parent(Z, Y).
```

Truy vấn `grandparent(anna, Y)` có thể tìm được `Y = dan`. Truy vấn `parent(anna, Y)` có hai câu trả lời là `ben` và `chi`. Một truy vấn như `parent(unknown, Y)` không tìm được phép gán nào trong cơ sở dữ kiện hiện có.

Engine logic thường tìm lời giải bằng cách hợp nhất biến và quay lui (*backtracking*). Khi có nhiều lời giải, engine có thể trả lần lượt từng phép gán. Khi không có lời giải, truy vấn thất bại theo cơ chế của ngôn ngữ.

### 4.1. Không có chứng minh không phải lúc nào cũng có nghĩa là sai

Trong Prolog truyền thống, chương trình thường dùng giả định thế giới đóng (*closed-world assumption*): nếu không thể suy ra một sự kiện từ cơ sở dữ kiện và quy tắc hiện có, truy vấn được xem là thất bại. Cách hiểu này phù hợp với những miền dữ liệu mà hệ thống coi tập dữ kiện là đầy đủ.

Trong mô hình thế giới mở (*open-world assumption*), việc không có thông tin chứng minh một mệnh đề không đồng nghĩa với việc mệnh đề đó sai. Ví dụ, hệ thống chưa có dữ liệu cho biết một người đã hoàn thành khóa học; điều đó có thể có nghĩa là chưa hoàn thành, hoặc hệ thống chưa nhận được dữ liệu. Thiết kế đặc tả phải phân biệt “đã biết là sai” với “chưa biết”.

Đây là khác biệt quan trọng khi dùng dữ liệu không đầy đủ, tích hợp nhiều nguồn hoặc xây dựng hệ thống tri thức. Nếu gộp “không chứng minh được” thành “sai”, ứng dụng có thể đưa ra kết luận quá mạnh so với dữ liệu thực tế.

### 4.2. Nhiều đường chứng minh có thể tạo câu trả lời trùng

Một giá trị có thể được suy ra qua nhiều đường quy tắc khác nhau. Khi đó cần phân biệt:

- Nhiều **phép chứng minh** cho cùng một giá trị.
- Nhiều **giá trị trả lời** khác nhau cho truy vấn.

Ví dụ, hai đường quan hệ có thể cùng dẫn tới kết luận một người là tổ tiên của người khác. Nếu ứng dụng chỉ quan tâm tập người tổ tiên, nó có thể cần loại bỏ câu trả lời trùng. Nếu ứng dụng cần giải thích nguồn gốc kết luận, các đường chứng minh lại có giá trị và cần được giữ lại.

Vì thế, đặc tả phải nói rõ kết quả là tập giá trị phân biệt, danh sách có thể chứa phần tử trùng, hay tập các lời giải kèm bằng chứng.

## 5. Bài toán ràng buộc: vô nghiệm, nghiệm duy nhất và nhiều nghiệm

Một mô hình ràng buộc gồm biến, miền giá trị và các điều kiện. Solver tìm phép gán thỏa tất cả điều kiện. Xét bài toán:

```text
x, y là số nguyên
0 <= x <= 4
0 <= y <= 4
x + y = 4
```

Mô hình này có nhiều nghiệm: `(0, 4)`, `(1, 3)`, `(2, 2)`, `(3, 1)` và `(4, 0)`. Nếu thêm `x > y`, tập nghiệm giảm còn hai nghiệm `(3, 1)` và `(4, 0)`. Nếu thêm `x = 2` cùng điều kiện `x > y`, chỉ còn nghiệm `(2, 2)` bị loại bởi điều kiện lớn hơn, nên mô hình trở thành vô nghiệm.

Ba trạng thái của solver có ý nghĩa khác nhau:

- **SAT / feasible:** tồn tại ít nhất một nghiệm thỏa ràng buộc.
- **UNSAT / infeasible:** không có nghiệm nào thỏa toàn bộ ràng buộc.
- **Nghiệm duy nhất:** có đúng một phép gán trong miền và các ràng buộc đã mô hình hóa.

Một solver dừng sau khi tìm thấy nghiệm đầu tiên chỉ chứng minh rằng có ít nhất một nghiệm. Nó chưa chứng minh nghiệm đó là duy nhất. Để kiểm tra tính duy nhất, có thể tìm một nghiệm (s), sau đó thêm ràng buộc loại trừ chính nghiệm đó và yêu cầu solver tìm tiếp. Nếu không còn nghiệm nào, nghiệm ban đầu là duy nhất trong mô hình; nếu tìm được nghiệm khác, mô hình có nhiều nghiệm.

Ví dụ với hai biến nguyên, sau khi tìm thấy `(3, 1)`, có thể thêm điều kiện:

```text
x != 3 OR y != 1
```

Nếu solver báo vô nghiệm cho mô hình bổ sung này, không có phép gán nào khác ngoài `(3, 1)`. Cú pháp thực tế của phép loại trừ phụ thuộc vào solver và cách mã hóa biến.

### 5.1. Có một nghiệm tối ưu không có nghĩa là nghiệm tối ưu duy nhất

Trong bài toán tối ưu, solver có thể tìm giá trị mục tiêu tốt nhất nhưng có nhiều phép gán cùng đạt giá trị đó. Ví dụ, hai lịch làm việc khác nhau có thể cùng tổng chi phí thấp nhất. Cần phân biệt:

1. Có nghiệm hợp lệ hay không.
2. Giá trị mục tiêu tốt nhất là bao nhiêu.
3. Có bao nhiêu nghiệm đạt giá trị tối ưu đó.

Nếu ứng dụng chỉ cần bất kỳ nghiệm tối ưu nào, nhiều nghiệm cùng tối ưu là chấp nhận được. Nếu cần kết quả lặp lại ổn định, có thể thêm tiêu chí phụ hoặc mục tiêu từ điển để phân định các nghiệm ngang nhau. Nếu cần liệt kê tất cả phương án tối ưu, solver phải được cấu hình để tiếp tục tìm các nghiệm tương đương về mục tiêu.

Không nên thêm ràng buộc tùy tiện chỉ để có một nghiệm duy nhất nếu điều đó làm thay đổi ý nghĩa nghiệp vụ. Hãy xác định trước liệu bài toán cần một nghiệm bất kỳ, một nghiệm tối ưu, một nghiệm tối ưu duy nhất hay toàn bộ tập nghiệm.

## 6. DSL và cấu hình trạng thái mong muốn: nhiều trạng thái có thể cùng hợp lệ

Một DSL khai báo thường cho phép mô tả điều kiện, quy tắc hoặc trạng thái đích (*desired state*) trong một miền cụ thể. Cấu hình có thể chỉ xác định một phần trạng thái:

```yaml
service:
  replicas: 3
  image: example/web:v2
```

Mô tả này yêu cầu dịch vụ có ba bản sao dùng một phiên bản image nhất định. Nó không nhất thiết chỉ định tên, vị trí máy, địa chỉ IP hay thứ tự tạo của từng bản sao. Nhiều trạng thái thực tế khác nhau vẫn có thể thỏa cùng một cấu hình mong muốn.

Trong hệ thống điều khiển theo trạng thái mong muốn, controller quan sát trạng thái thực tế và đối chiếu với đặc tả qua vòng lặp đối soát (*reconciliation loop*). Nếu số bản sao đang chạy ít hơn ba, controller có thể tạo thêm; nếu nhiều hơn ba, controller có thể điều chỉnh giảm. Khi trạng thái đã thỏa yêu cầu, lần đối soát tiếp theo có thể không cần thay đổi gì.

Ở đây cần phân biệt:

- **Đặc tả hợp lệ:** cấu hình có cú pháp và giá trị được chấp nhận.
- **Trạng thái đã hội tụ:** trạng thái thực tế thỏa các điều kiện đích.
- **Một trạng thái cụ thể duy nhất:** mọi chi tiết của trạng thái được xác định đủ để chỉ còn một trạng thái hợp lệ.

Một cấu hình khai báo hợp lệ không bảo đảm hệ thống lập tức hội tụ. Thiếu tài nguyên, quyền truy cập, lỗi image hoặc xung đột chính sách có thể ngăn controller đạt trạng thái mong muốn. Ngược lại, khi có nhiều cách bố trí tài nguyên cùng đáp ứng cấu hình, đó không phải là lỗi nếu đặc tả không yêu cầu một cách bố trí cụ thể.

## 7. Thiết kế hợp đồng cho 0, 1 và nhiều kết quả

Một API hoặc hàm nên biểu diễn số lượng kết quả đúng với bản chất nghiệp vụ. Có thể dùng các dạng hợp đồng sau:

| Hợp đồng | Ý nghĩa | Ví dụ biểu diễn |
|---|---|---|
| 0..N | Không có hoặc có nhiều kết quả | `List<T>`, tập kết quả, trang dữ liệu |
| 0..1 | Không có hoặc có tối đa một kết quả | `Optional<T>`, nullable có quy ước rõ |
| 1..1 | Bắt buộc có đúng một kết quả | `T` sau khi xác minh; lỗi nếu 0 hoặc nhiều hơn 1 |
| 1..N | Bắt buộc có ít nhất một kết quả | Danh sách không rỗng; lỗi hoặc trạng thái riêng nếu rỗng |

Nếu hàm tra cứu tài khoản trả `Optional<Account>`, người gọi hiểu rằng không tìm thấy là tình huống được biểu diễn. Nếu hàm trả `Account`, hợp đồng cần nói rõ điều gì xảy ra khi không có tài khoản: ném ngoại lệ, trả lỗi miền nghiệp vụ hay bảo đảm bằng ràng buộc rằng tài khoản luôn tồn tại. Nếu dữ liệu có thể trùng, hợp đồng cần quy định đó là lỗi dữ liệu hay có tiêu chí chọn một bản ghi.

Một kiểu kết quả tường minh có thể phân biệt các trạng thái:

```java
enum LookupStatus {
    NOT_FOUND,
    FOUND_ONE,
    DUPLICATE
}

record AccountLookup(LookupStatus status, Account account) {}
```

Đây là ví dụ minh họa cho ý tưởng hợp đồng; trong mã thực tế, nên dùng kiểu dữ liệu bảo đảm mỗi trạng thái mang đúng dữ liệu đi kèm. Chẳng hạn, `NOT_FOUND` không nên chứa một tài khoản giả, còn `DUPLICATE` có thể chứa danh sách định danh trùng để phục vụ điều tra.

Đừng dùng cùng một giá trị cho nhiều ý nghĩa khác nhau. `null`, danh sách rỗng, số `0`, chuỗi rỗng và lỗi đều có thể mang thông tin khác nhau. Nếu gộp chúng lại, tầng gọi sẽ khó phân biệt “không có dữ liệu”, “giá trị hợp lệ bằng 0”, “không tìm thấy” và “hệ thống không thể trả lời”.

## 8. Tính duy nhất, tính xác định và thứ tự là ba khái niệm khác nhau

Một đặc tả có nhiều kết quả hợp lệ vẫn có thể cho ra kết quả lặp lại nếu engine áp dụng một quy tắc chọn ổn định. Ngược lại, một đặc tả có đúng một giá trị kết quả không nhất thiết có một đường thực thi duy nhất.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Tính duy nhất (*uniqueness*) | Có bao nhiêu kết quả hợp lệ? | Chỉ một tài khoản có email này hay có nhiều tài khoản? |
| Tính xác định (*determinism*) | Cùng đầu vào có cho cùng kết quả quan sát được không? | Truy vấn có thứ tự ổn định hay chọn hàng bất kỳ? |
| Thứ tự (*ordering*) | Các kết quả được sắp theo quy tắc nào? | Đơn hàng mới nhất đứng trước hay thứ tự không quan trọng? |

Ví dụ, `SELECT ... LIMIT 1` có thể trả một hàng trong mỗi lần chạy nhưng không bảo đảm hàng đó luôn giống nhau nếu không có thứ tự. Kết quả được giới hạn còn một phần tử, nhưng tập hàng thỏa điều kiện ban đầu vẫn có thể có nhiều phần tử.

Tương tự, `findAny()` có thể trả một phần tử phù hợp mà không cam kết phần tử đó giống nhau giữa các lần chạy. Một solver có thể trả một nghiệm đầu tiên khác nhau tùy chiến lược tìm kiếm, dù tập nghiệm hợp lệ không thay đổi.

Trong xử lý song song, thứ tự hoàn thành các tác vụ có thể khác nhau. Nếu đặc tả chỉ quan tâm tập kết quả, khác biệt thứ tự có thể không ảnh hưởng. Nếu ứng dụng cần danh sách có thứ tự, phải nêu tiêu chí sắp xếp và quy tắc xử lý trường hợp bằng nhau. Trong SQL, cần thêm khóa phân định để tạo thứ tự toàn phần khi phân trang hoặc chọn một hàng ổn định.

## 9. Kiểm thử đặc tả theo số lượng kết quả

Một bài kiểm thử chỉ dùng trường hợp có đúng một kết quả sẽ bỏ sót nhiều lỗi quan trọng. Với mỗi đặc tả truy vấn hoặc tìm kiếm, nên kiểm tra ít nhất ba tình huống:

| Trường hợp | Dữ liệu kiểm thử | Điều cần xác minh |
|---|---|---|
| Không có kết quả | Không bản ghi nào thỏa điều kiện | Trả rỗng, `Optional.empty()`, trạng thái không tìm thấy hoặc lỗi đúng hợp đồng |
| Đúng một kết quả | Chính xác một bản ghi hoặc một nghiệm | Giá trị trả về đúng và không bị biến đổi ngoài ý muốn |
| Nhiều kết quả | Hai hoặc nhiều bản ghi/nghiệm thỏa điều kiện | Trả đủ kết quả, chọn theo tiêu chí rõ ràng hoặc báo lỗi trùng đúng hợp đồng |

Ngoài số lượng, cần kiểm tra các trường hợp biên:

- Hai bản ghi có cùng khóa nghiệp vụ nhưng khác định danh kỹ thuật.
- Giá trị `NULL`, chuỗi rỗng, khoảng trắng hoặc khác biệt chữ hoa/thường.
- Nhiều hàng có cùng giá trị sắp xếp chính khi truy vấn dùng `LIMIT` hoặc phân trang.
- Dữ liệu thay đổi đồng thời giữa bước kiểm tra và bước ghi.
- Solver có nhiều nghiệm cùng đạt mục tiêu tối ưu.
- Quy tắc logic có nhiều đường suy diễn dẫn đến cùng một câu trả lời.
- Trạng thái mong muốn hợp lệ nhưng tài nguyên hoặc quyền thực thi không đáp ứng.

Với bất biến duy nhất, hãy kiểm tra ở cả tầng ứng dụng và tầng dữ liệu. Kiểm thử ứng dụng xác nhận cách xử lý lỗi; ràng buộc cơ sở dữ liệu bảo vệ bất biến khi có ghi đồng thời. Với solver, nếu cần chứng minh nghiệm duy nhất, kiểm tra bằng cách loại trừ nghiệm đã tìm và giải lại, thay vì chỉ xác nhận solver đã trả về một nghiệm.

Với API, kiểm tra kiểu và trạng thái trả về ở từng trường hợp. Một endpoint danh sách thường nên trả danh sách rỗng khi không có phần tử; endpoint lấy một tài nguyên theo định danh có thể trả trạng thái không tìm thấy. Hợp đồng phải nhất quán để phía gọi không cần đoán cách diễn giải.

## 10. Checklist khi đặc tả số lượng kết quả

1. Đầu ra là một giá trị, một danh sách, một tập nghiệm hay một trạng thái hệ thống?
2. Số lượng hợp lệ là 0..N, 0..1, đúng 1 hay ít nhất 1?
3. Trường hợp không có kết quả là bình thường hay là lỗi nghiệp vụ?
4. Nếu có nhiều kết quả, cần trả tất cả, loại trùng, chọn một hay báo lỗi?
5. Nếu chọn một, tiêu chí có đủ rõ và ổn định để phân định các trường hợp bằng nhau không?
6. Tính duy nhất được bảo đảm bởi đặc tả, ràng buộc dữ liệu hay chỉ là giả định của mã ứng dụng?
7. “Không có kết quả” có khác với `NULL`, giá trị mặc định, không có chứng minh hoặc lỗi thực thi không?
8. Kết quả có phụ thuộc vào ảnh chụp dữ liệu, thời điểm, thứ tự thực thi hoặc trạng thái bên ngoài không?
9. Đã kiểm thử trường hợp 0, 1, nhiều kết quả và các tình huống biên chưa?

Một đặc tả tốt làm rõ tập kết quả được phép và cách ứng dụng phản ứng với từng số lượng. Khi đó, engine có thể tối ưu hoặc chọn chiến lược thực thi trong giới hạn ngữ nghĩa đã nêu, còn người gọi có thể xử lý đúng trường hợp không có kết quả, có đúng một kết quả hoặc có nhiều kết quả mà không dựa vào giả định ngầm.
