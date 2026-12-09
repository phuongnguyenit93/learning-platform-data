# Tiền điều kiện, hậu điều kiện và bất biến của dữ liệu

Một hàm có thể trả về kết quả đúng với dữ liệu đầu vào thông thường nhưng vẫn làm hỏng hệ thống khi nhận giá trị biên, trạng thái không hợp lệ hoặc dữ liệu thay đổi đồng thời. Để tránh tình trạng đó, ta cần mô tả rõ điều gì phải đúng trước khi một thao tác chạy, điều gì phải đúng sau khi thao tác hoàn tất và điều gì phải luôn đúng trong suốt vòng đời của dữ liệu.

Ba khái niệm này là nền tảng của **Design by Contract** (thiết kế theo hợp đồng):

- **Tiền điều kiện** (*precondition*): yêu cầu mà bên gọi phải bảo đảm trước khi gọi thao tác.
- **Hậu điều kiện** (*postcondition*): cam kết mà thao tác phải bảo đảm nếu hoàn tất theo hợp đồng.
- **Bất biến** (*invariant*): thuộc tính phải luôn đúng ở những trạng thái được xem là hợp lệ của một đối tượng hoặc miền dữ liệu.

Trong lập trình khai báo, hợp đồng biến yêu cầu nghiệp vụ thành các điều kiện có thể kiểm tra. Chương trình có thể kiểm tra chúng ở biên API, trong constructor, bằng validator, bằng kiểu dữ liệu, bằng ràng buộc cơ sở dữ liệu hoặc bằng bộ kiểm tra chuyên biệt. Việc chọn đúng nơi kiểm tra giúp dữ liệu hợp lệ được duy trì xuyên suốt hệ thống.

## 1. Hợp đồng mô tả điều gì được phép và điều gì được bảo đảm

Giả sử có thao tác rút tiền khỏi tài khoản. Một hợp đồng có thể nêu:

- Tiền điều kiện: tài khoản tồn tại, số tiền rút lớn hơn 0, tài khoản đang hoạt động và số dư đủ để rút.
- Hậu điều kiện: số dư mới bằng số dư cũ trừ số tiền rút; giao dịch được ghi nhận; số dư không âm.
- Bất biến: số dư của tài khoản luôn không âm và mã tài khoản không thay đổi sau khi tạo.

Hợp đồng giúp phân chia trách nhiệm. Bên gọi phải cung cấp đầu vào thỏa tiền điều kiện. Bên thực thi chịu trách nhiệm bảo đảm hậu điều kiện và giữ bất biến. Nếu tiền điều kiện không thỏa, thao tác không được xem là đã được gọi đúng theo hợp đồng.

Ví dụ mô tả bằng ngôn ngữ tự nhiên:

```text
Operation: withdraw(account, amount)

Preconditions:
  account exists
  account is active
  amount > 0
  account.balance >= amount

Postconditions on success:
  newBalance = oldBalance - amount
  transaction is recorded exactly once
  newBalance >= 0

Invariant:
  account.balance >= 0
```

Đây là một đặc tả khai báo: nó nói trạng thái nào được phép và kết quả nào phải đạt được. Cách triển khai có thể dùng SQL transaction, khóa đồng thời, kiểm tra miền giá trị hoặc dịch vụ ghi sổ; hợp đồng vẫn là tiêu chuẩn để đánh giá tính đúng đắn.

## 2. Tiền điều kiện (preconditions)

Tiền điều kiện là điều kiện phải đúng trước khi thao tác bắt đầu. Nó giới hạn miền đầu vào và trạng thái mà thao tác hỗ trợ.

Ví dụ một hàm tính căn bậc hai trên số thực:

```java
double squareRoot(double value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be >= 0");
    }
    return Math.sqrt(value);
}
```

Tiền điều kiện của hàm là `value >= 0`. Nếu miền dữ liệu còn cho phép `NaN` hoặc vô cực, cần quyết định rõ hợp đồng có chấp nhận các giá trị đó không; điều kiện `value < 0` không loại `NaN` vì phép so sánh này trả về false.

### 2.1. Tiền điều kiện ở biên hệ thống

Khi dữ liệu đến từ người dùng, file, message queue hoặc hệ thống bên ngoài, không thể giả định bên gửi đã tuân thủ hợp đồng. Ứng dụng cần xác thực tại ranh giới tin cậy:

- Trường bắt buộc có tồn tại không?
- Giá trị có đúng kiểu và định dạng không?
- Số lượng, kích thước hoặc độ dài có nằm trong giới hạn không?
- Người gọi có quyền thực hiện thao tác không?
- Tài nguyên tham chiếu có tồn tại và thuộc đúng phạm vi không?
- Trạng thái hiện tại có cho phép chuyển đổi không?

Ví dụ API tạo đơn hàng cần xác thực danh sách mặt hàng không rỗng, số lượng từng mặt hàng là số nguyên dương và địa chỉ giao hàng thuộc khách hàng đang thao tác. Những điều kiện này phải được kiểm tra ở server; kiểm tra trên giao diện chỉ giúp phản hồi sớm cho người dùng, không phải ranh giới bảo vệ dữ liệu.

### 2.2. Tiền điều kiện và quyền truy cập

Một dữ liệu có thể tồn tại nhưng caller không có quyền sử dụng. Vì vậy, “tài khoản tồn tại” và “caller được phép rút tiền từ tài khoản” là hai điều kiện khác nhau.

Quyền truy cập thường phụ thuộc danh tính, vai trò, quan hệ sở hữu, tenant và ngữ cảnh thao tác. Hợp đồng cần ghi rõ chủ thể nào được thực hiện hành động nào trên tài nguyên nào. Chỉ kiểm tra ID tồn tại là chưa đủ.

### 2.3. Tiền điều kiện không phải là giả định tùy tiện

Một tiền điều kiện phải có căn cứ trong đặc tả và được bảo vệ tại ranh giới phù hợp. Nếu một hàm yêu cầu `amount > 0`, bên gọi phải có cách biết điều đó. Nếu điều kiện phụ thuộc trạng thái thay đổi đồng thời, kiểm tra trước khi ghi có thể không đủ; cần transaction hoặc cơ chế đồng bộ để điều kiện vẫn đúng khi thao tác thực sự xảy ra.

## 3. Hậu điều kiện (postconditions)

Hậu điều kiện mô tả điều phải đúng sau khi thao tác hoàn tất thành công. Nó có thể ràng buộc giá trị trả về, trạng thái dữ liệu, tác dụng phụ hoặc quan hệ giữa trạng thái trước và sau.

Ví dụ hàm thêm phần tử vào tập hợp:

```text
add(set, value)

Precondition:
  set is valid

Postconditions:
  value belongs to set
  all elements that were already in set remain in set
  no duplicate element is introduced
```

Hậu điều kiện thường mô tả quan hệ giữa trạng thái cũ và mới. Với một bộ đếm:

\[
count_{new} = count_{old} + 1
\]

Với thao tác chuyển tiền:

\[
balance_{source,new} = balance_{source,old} - amount
\]

\[
balance_{target,new} = balance_{target,old} + amount
\]

và tổng số dư của hai tài khoản phải được bảo toàn nếu không tính phí:

\[
balance_{source,new} + balance_{target,new}
= balance_{source,old} + balance_{target,old}
\]

### 3.1. Hậu điều kiện của kết quả trả về

Nếu hàm tìm kiếm trả về một đối tượng, hậu điều kiện có thể khẳng định đối tượng đó thỏa điều kiện tìm kiếm. Nếu hàm trả về danh sách đã sắp xếp, hậu điều kiện cần nêu danh sách theo thứ tự nào và có giữ phần tử trùng hay không.

Ví dụ:

```text
findActiveUsers(criteria)

Postconditions:
  every returned user is active
  every returned user matches criteria
  result is ordered by createdAt ascending
  no user appears more than once
```

Hợp đồng này giúp kiểm tra cả tính đúng của từng phần tử, độ đầy đủ theo tiêu chí và đặc tính của toàn bộ tập kết quả.

### 3.2. Hậu điều kiện khi thao tác thất bại

Không phải mọi thao tác đều thành công. Hợp đồng nên quy định trạng thái sau lỗi:

- Không có thay đổi nào được lưu.
- Một phần thay đổi có thể đã được áp dụng và phải được báo cáo rõ.
- Giao dịch được rollback.
- Lỗi có thể thử lại hay cần caller sửa đầu vào?

Với thao tác có nhiều bước, cam kết “thành công toàn bộ hoặc không thay đổi gì” thường được triển khai bằng transaction hoặc cơ chế bù trừ. Không nên hứa tính nguyên tử nếu hệ thống không thể thực hiện hoặc khôi phục tác dụng phụ tương ứng.

## 4. Bất biến dữ liệu (data invariants)

Bất biến là thuộc tính phải đúng ở mọi trạng thái hợp lệ được xác định bởi mô hình. Bất biến có thể thuộc về một đối tượng, một bản ghi, một tập bản ghi hoặc toàn hệ thống.

Ví dụ bất biến của đối tượng `BankAccount`:

```text
account.id is not null
account.currency is supported
account.balance >= 0
```

Ví dụ bất biến của tập dữ liệu đơn hàng:

```text
order.id is unique
every order.customer_id references an existing customer
order.total equals the sum of its valid line items
```

Ví dụ bất biến của hệ thống đặt chỗ:

```text
the same seat cannot be confirmed for two active bookings
```

Điểm khác biệt quan trọng: bất biến không chỉ cần đúng khi một hàm cụ thể được gọi. Mọi đường ghi dữ liệu có thể làm thay đổi trạng thái đều phải bảo vệ bất biến, bao gồm API, job nền, import, thao tác quản trị và cập nhật trực tiếp từ dịch vụ khác.

### 4.1. Bất biến đối tượng và bất biến miền dữ liệu

**Bất biến đối tượng** bảo vệ trạng thái bên trong một object. Ví dụ `startDate <= endDate` của một khoảng thời gian.

**Bất biến miền dữ liệu** bảo vệ quan hệ giữa nhiều object hoặc nhiều bản ghi. Ví dụ mỗi mã hóa đơn duy nhất trong một tenant, tổng số ghế đã xác nhận không vượt sức chứa phòng hoặc mọi dòng đơn hàng đều thuộc đúng đơn hàng.

Bất biến càng rộng thì càng cần chọn nơi bảo vệ phù hợp. Constructor có thể bảo vệ một object; unique index có thể bảo vệ tính duy nhất giữa các transaction; transaction có thể bảo vệ nhiều thay đổi liên quan; một quy trình đối soát có thể phát hiện sai lệch xuyên nhiều hệ thống.

### 4.2. Bất biến có thể tạm thời bị phá vỡ trong quá trình cập nhật không?

Một object có thể đi qua trạng thái trung gian khi đang được xây dựng, nhưng không nên để trạng thái không hợp lệ thoát ra ngoài ranh giới được công bố. Ví dụ, constructor có thể gán các trường nội bộ trước khi kiểm tra tất cả rồi mới công bố object; trong thời gian khởi tạo, object chưa được xem là hợp lệ để caller sử dụng.

Với transaction, các bước cập nhật có thể tạo trạng thái trung gian bên trong transaction, nhưng transaction chỉ commit khi mọi bất biến liên quan được khôi phục. Nếu hệ thống cho phép các reader khác quan sát trạng thái trung gian, mức cô lập và thiết kế cập nhật phải được xem xét.

## 5. Biểu diễn hợp đồng bằng logic Hoare

Trong logic Hoare, một lệnh hoặc chương trình được mô tả bằng bộ ba:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- (P) là tiền điều kiện (*precondition*).
- (C) là câu lệnh hoặc chương trình (*command*).
- (Q) là hậu điều kiện (*postcondition*).

Có thể đọc: nếu (P) đúng trước khi chạy (C), và (C) kết thúc, thì (Q) đúng sau khi chạy.

Ví dụ tăng biến:

\[
\{x = n\}\ x := x + 1\ \{x = n + 1\}
\]

Ví dụ chia số nguyên:

\[
\{b \ne 0\}\ q := a / b\ \{q = \operatorname{trunc}(a/b)\}
\]

Hợp đồng chia số nguyên cần nêu rõ ngôn ngữ dùng quy tắc làm tròn nào. Nếu phép chia có thể tràn hoặc có trường hợp đặc biệt như số nguyên nhỏ nhất chia cho -1 trong một số kiểu số, hợp đồng cần xét thêm miền đầu vào.

### 5.1. Partial correctness và total correctness

Một bộ ba Hoare thường mô tả **tính đúng từng phần** (*partial correctness*): nếu chương trình kết thúc với tiền điều kiện đúng thì hậu điều kiện đúng. Nó không tự bảo đảm chương trình chắc chắn kết thúc.

**Tính đúng toàn phần** (*total correctness*) bổ sung yêu cầu chương trình kết thúc. Với vòng lặp hoặc đệ quy, cần có lập luận về tiến triển, chẳng hạn một đại lượng nguyên không âm giảm sau mỗi vòng và không thể giảm vô hạn.

Đối với truy vấn đệ quy, job xử lý hoặc vòng lặp đồng bộ hóa desired state, điều kiện kết thúc là một phần quan trọng của hợp đồng. Chỉ chứng minh kết quả đúng nếu hoàn tất là chưa đủ nếu chương trình có thể chạy mãi.

## 6. Hợp đồng và Design by Contract

Design by Contract coi một thao tác như thỏa thuận giữa bên gọi và bên thực thi:

- Caller chịu trách nhiệm đáp ứng preconditions.
- Callee chịu trách nhiệm bảo đảm postconditions.
- Bất biến của đối tượng phải được giữ ở những điểm mà đối tượng được xem là hợp lệ, thường là trước và sau các phương thức công khai.

Ví dụ mô tả thao tác đặt chỗ:

```text
reserve(seat, customer)

Preconditions:
  customer is authenticated
  customer is allowed to book this event
  seat belongs to the event
  seat is available at commit time

Postconditions on success:
  exactly one active reservation exists for seat
  reservation belongs to customer
  seat is no longer available to another booking

Invariants:
  one seat has at most one active confirmed reservation
  reservation.event_id matches seat.event_id
```

Điều kiện “ghế còn trống tại thời điểm commit” không thể chỉ kiểm tra ở giao diện hoặc trước transaction rồi tin rằng nó vẫn đúng. Hai caller có thể cùng đọc ghế còn trống và cùng cố đặt. Cần ràng buộc ở nơi lưu trữ hoặc cơ chế đồng bộ để bảo đảm hậu điều kiện trong môi trường đồng thời.

### 6.1. Tiền điều kiện của lớp con và nguyên tắc thay thế

Khi lớp con ghi đè một phương thức, nó không nên yêu cầu tiền điều kiện mạnh hơn lớp cha, vì caller hợp lệ theo hợp đồng lớp cha có thể không đáp ứng điều kiện mới. Lớp con cũng không nên làm yếu hậu điều kiện mà lớp cha đã cam kết.

Đây là cách diễn đạt thường gặp của nguyên tắc thay thế Liskov (*Liskov Substitution Principle*): đối tượng lớp con phải có thể thay thế đối tượng lớp cha mà không phá vỡ kỳ vọng của caller.

Ví dụ, nếu `Shape.resize(factor)` của lớp cha cho phép mọi `factor > 0`, lớp con không nên đột ngột yêu cầu `factor >= 2`. Nếu lớp cha cam kết diện tích tăng theo một quy tắc xác định, lớp con không được trả về hình dạng vi phạm quy tắc đó.

## 7. Kiểm tra hợp đồng trong Java

Java không có cú pháp ngôn ngữ tích hợp đầy đủ cho Design by Contract, nhưng có thể biểu diễn hợp đồng bằng constructor, kiểm tra tham số, kiểu dữ liệu, exception, annotation và thư viện validation.

### 7.1. Constructor bảo vệ bất biến

```java
public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start is required");
        Objects.requireNonNull(end, "end is required");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }
}
```

Sau khi tạo thành công, `DateRange` luôn có hai đầu mốc khác null và `start <= end`. Record bất biến giúp giữ các điều kiện này ổn định sau khi khởi tạo, vì caller không thể thay trường thành giá trị khác.

### 7.2. Tiền điều kiện và hậu điều kiện trong phương thức

```java
public final class Wallet {
    private BigDecimal balance;

    public Wallet(BigDecimal openingBalance) {
        Objects.requireNonNull(openingBalance);
        if (openingBalance.signum() < 0) {
            throw new IllegalArgumentException("opening balance must be >= 0");
        }
        this.balance = openingBalance;
    }

    public void withdraw(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount is required");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be > 0");
        }
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("insufficient balance");
        }

        BigDecimal oldBalance = balance;
        BigDecimal newBalance = oldBalance.subtract(amount);
        if (newBalance.signum() < 0) {
            throw new IllegalStateException("balance invariant violated");
        }

        balance = newBalance;
        // Postcondition: new balance = old balance - amount
    }

    public BigDecimal balance() {
        return balance;
    }
}
```

Ví dụ này minh họa việc kiểm tra đầu vào và bất biến. Trong ứng dụng đa luồng, `withdraw` cần đồng bộ hoặc dùng cơ chế cập nhật nguyên tử thích hợp; nếu hai thread cùng đọc một số dư rồi cùng trừ, bất biến có thể bị phá vỡ dù mỗi lần gọi riêng lẻ đã kiểm tra đúng.

### 7.3. Assert không thay thế validation đầu vào

Java `assert` phù hợp để kiểm tra giả định nội bộ trong quá trình phát triển hoặc debug. Assertion có thể bị tắt khi chạy nếu không bật tùy chọn JVM tương ứng. Vì vậy, không dùng `assert` để bảo vệ đầu vào không tin cậy, quyền truy cập hoặc bất biến dữ liệu cần bảo đảm ở production.

Hãy dùng kiểm tra tường minh và exception phù hợp cho hợp đồng công khai. Assertion có thể bổ sung để phát hiện lỗi lập trình nội bộ, nhưng không phải cơ chế bảo vệ duy nhất.

## 8. Validation khai báo bằng schema và annotation

Thay vì viết nhiều câu `if` rời rạc, có thể mô tả một phần hợp đồng bằng schema hoặc annotation. Validator đọc các khai báo này và kiểm tra object theo quy tắc đã định nghĩa.

Ví dụ với Bean Validation:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotNull
    @Email
    String email,

    @NotNull
    @Min(18)
    Integer age
) {}
```

Các annotation diễn đạt điều kiện trên từng trường. Framework validation có thể kiểm tra object trước khi xử lý nghiệp vụ. Tên annotation và khả năng kiểm tra phụ thuộc phiên bản Bean Validation và provider được sử dụng.

### 8.1. Kiểm tra liên trường

Một số hợp đồng không thể biểu diễn bằng annotation đơn trường. Ví dụ:

```text
startDate <= endDate
minItems <= maxItems
if paymentMethod = CARD then cardToken is required
```

Có thể dùng class-level constraint, validator riêng hoặc hàm kiểm tra miền nghiệp vụ. Nên đặt quy tắc gần với mô hình sở hữu bất biến để mọi luồng tạo hoặc cập nhật object đều dùng chung một cách kiểm tra.

### 8.2. Schema không thay thế quy tắc nghiệp vụ có ngữ cảnh

JSON Schema có thể kiểm tra kiểu, trường bắt buộc, enum, giới hạn và cấu trúc. Nhưng điều kiện như “người dùng có quyền cập nhật đơn hàng này” hoặc “ghế còn trống tại thời điểm commit” phụ thuộc dữ liệu hiện tại và quyền caller. Những điều kiện đó cần được kiểm tra trong application/domain service và bảo vệ thêm ở nơi ghi dữ liệu nếu có tranh chấp đồng thời.

## 9. Bất biến trong cơ sở dữ liệu

Ứng dụng có thể kiểm tra dữ liệu trước khi ghi, nhưng nếu có nhiều ứng dụng hoặc transaction cùng ghi vào một cơ sở dữ liệu, bất biến quan trọng nên được bảo vệ tại tầng lưu trữ khi có thể.

Các công cụ SQL thường dùng:

| Ràng buộc | Bất biến được bảo vệ | Ví dụ |
|---|---|---|
| `NOT NULL` | Cột phải có giá trị | `customer_id NOT NULL` |
| `CHECK` | Biểu thức trên hàng phải đúng | `quantity > 0` |
| `UNIQUE` | Giá trị hoặc tổ hợp giá trị không trùng | `UNIQUE(tenant_id, email)` |
| `PRIMARY KEY` | Định danh duy nhất và không null | `PRIMARY KEY(order_id)` |
| `FOREIGN KEY` | Quan hệ tham chiếu hợp lệ | `order.customer_id REFERENCES customer(id)` |

Ví dụ:

```sql
CREATE TABLE order_line (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
```

Các constraint bảo vệ bất biến ở nơi dữ liệu được lưu. Ứng dụng vẫn nên kiểm tra sớm để trả thông báo thân thiện, nhưng database là lớp bảo vệ cuối cùng trước các đường ghi khác hoặc race condition.

### 9.1. Bất biến xuyên nhiều hàng

Một số bất biến không thể biểu diễn bằng `CHECK` đơn giản trên một hàng, ví dụ tổng số chỗ đã đặt không vượt sức chứa hoặc không có hai booking đang hoạt động cùng ghế. Có thể dùng unique constraint, exclusion constraint, transaction với khóa phù hợp, trigger hoặc thiết kế dữ liệu khác tùy hệ quản trị.

Không nên giả định một câu `SELECT` kiểm tra trước khi `INSERT` là đủ. Hai transaction có thể cùng đọc “chưa có bản ghi” rồi cùng ghi. Ràng buộc duy nhất hoặc mức cô lập/khóa phù hợp mới bảo đảm điều kiện trong cạnh tranh.

### 9.2. NULL và ngữ nghĩa của constraint

Trong SQL, `CHECK` thường chỉ từ chối hàng khi biểu thức là `FALSE`; biểu thức `UNKNOWN` do `NULL` có thể không bị từ chối. Nếu cột bắt buộc phải có giá trị, cần kết hợp `NOT NULL` với `CHECK` thay vì chỉ dựa vào điều kiện số học.

Ví dụ:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Ở đây `NOT NULL` bảo vệ trường hợp thiếu giá trị, còn `CHECK` bảo vệ miền số dương.

## 10. Bất biến qua nhiều thao tác và transaction

Một thao tác nghiệp vụ thường gồm nhiều cập nhật. Chuyển tiền là ví dụ điển hình: trừ tiền tài khoản nguồn, cộng tiền tài khoản đích và ghi lịch sử giao dịch. Nếu chỉ một bước thành công, bất biến bảo toàn tổng tiền có thể bị phá vỡ.

Hợp đồng giao dịch có thể mô tả:

```text
Preconditions:
  source account exists and is active
  target account exists and is active
  source != target
  amount > 0
  source balance >= amount

Postconditions on commit:
  source balance decreases by amount
  target balance increases by amount
  one transfer record exists
  total value is conserved

Failure behavior:
  if any required update fails, no partial transfer is committed
```

Một transaction ACID có thể bảo vệ nhóm cập nhật trong cùng database. Nếu thao tác đi qua nhiều dịch vụ hoặc hệ thống ngoài transaction boundary, cần mô hình saga, outbox, idempotency hoặc cơ chế bù trừ thích hợp. Không nên tuyên bố “atomic toàn hệ thống” khi các dịch vụ không chia sẻ một transaction.

### 10.1. Kiểm tra trước không bảo đảm điều kiện vẫn đúng lúc ghi

Giả sử hai request cùng đọc số dư 100 và cùng muốn rút 80. Cả hai đều thấy tiền đủ nếu chỉ kiểm tra ở application. Nếu cùng ghi kết quả 20 theo kiểu read-modify-write không đồng bộ, có thể xảy ra lost update hoặc số liệu không đúng nghiệp vụ.

Các cách bảo vệ có thể gồm:

- Cập nhật có điều kiện trong một câu SQL, ví dụ chỉ trừ khi `balance >= amount`.
- Dùng row lock hoặc optimistic locking với version.
- Dùng transaction và mức cô lập phù hợp.
- Kiểm tra số hàng bị ảnh hưởng để biết thao tác có thành công theo hợp đồng không.

Ví dụ cập nhật có điều kiện:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

Các placeholder `:amount` và `:account_id` trong ví dụ dùng ký pháp named parameter thường gặp ở framework/query builder. JDBC thuần thường dùng `?`, PostgreSQL protocol dùng `$1`, `$2`, còn SQL Server thường dùng biến tham số `@name`; khi triển khai cần dùng đúng cú pháp bind của driver và không nối giá trị vào SQL.

Nếu số hàng cập nhật bằng 1, điều kiện số dư được thỏa tại thời điểm cập nhật. Nếu bằng 0, tài khoản không tồn tại hoặc số dư không đủ; ứng dụng cần phân biệt nguyên nhân theo thiết kế và xử lý tiếp trong transaction phù hợp.

## 11. Bất biến trạng thái và state machine

Không phải bất biến nào cũng là một điều kiện số học. Một đơn hàng có thể có trạng thái `DRAFT`, `SUBMITTED`, `PAID`, `SHIPPED`, `CANCELLED`. Không phải mọi chuyển đổi giữa hai trạng thái đều hợp lệ.

Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    DRAFT --> CANCELLED
    SUBMITTED --> PAID
    SUBMITTED --> CANCELLED
    PAID --> SHIPPED
    SHIPPED --> [*]
    CANCELLED --> [*]
```

Hợp đồng chuyển trạng thái có thể nêu:

- Tiền điều kiện: đơn hàng ở trạng thái `SUBMITTED`, thanh toán đã được xác nhận.
- Hậu điều kiện: trạng thái chuyển thành `PAID`, có một bản ghi thanh toán liên quan.
- Bất biến: đơn đã `SHIPPED` không thể quay lại `DRAFT`; đơn `CANCELLED` không được tiếp tục giao hàng.

State machine làm rõ trạng thái hợp lệ và các cạnh chuyển đổi được phép. Nó tránh các Boolean rời rạc như `isPaid`, `isShipped`, `isCancelled` có thể đồng thời true trong một tổ hợp không hợp lệ.

## 12. Bất biến và kiểu dữ liệu có thể biểu diễn một phần hợp đồng

Một kiểu dữ liệu tốt thu hẹp những trạng thái có thể biểu diễn. Ví dụ, thay vì dùng `int` cho số lượng có thể âm, có thể tạo kiểu miền:

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

Sau khi tạo `Quantity`, các thành phần sử dụng có thể dựa vào bất biến `value > 0`. Tương tự, có thể tạo `EmailAddress`, `Money`, `NonEmptyString` hoặc `Percentage` với constructor kiểm tra định dạng và miền giá trị.

Đây là tư tưởng *make illegal states unrepresentable*: thiết kế kiểu sao cho trạng thái sai khó hoặc không thể được biểu diễn thông qua API công khai.

Tuy nhiên, kiểu dữ liệu không tự bảo vệ dữ liệu đã lưu khỏi thay đổi ngoài ứng dụng, dữ liệu cũ hoặc lỗi migration. Hợp đồng cần được bảo vệ ở mọi ranh giới thích hợp: parser, constructor, service, transaction và database.

## 13. Kiểm thử hợp đồng

Kiểm thử hợp đồng xác minh preconditions, postconditions và invariants theo các trường hợp bình thường, biên và lỗi.

### 13.1. Kiểm thử tiền điều kiện

Với `withdraw(amount)`, thử:

- `amount = null`.
- `amount = 0`.
- `amount < 0`.
- `amount > balance`.
- tài khoản bị khóa hoặc không thuộc caller.
- số tiền có độ chính xác vượt quy định tiền tệ.

Kiểm tra hệ thống từ chối đúng trường hợp và không tạo tác dụng phụ không mong muốn.

### 13.2. Kiểm thử hậu điều kiện

Với một lần rút thành công:

- Số dư mới bằng số dư cũ trừ amount.
- Bản ghi giao dịch được tạo đúng một lần.
- Giá trị trả về phản ánh trạng thái đã commit.
- Các thông tin không liên quan không bị thay đổi.

Với lỗi giữa chừng, kiểm tra transaction rollback hoặc trạng thái bù trừ đúng hợp đồng.

### 13.3. Kiểm thử bất biến

Sau mọi thao tác tạo, cập nhật, xóa hoặc chuyển trạng thái, kiểm tra:

- Các trường bắt buộc không null.
- Khóa duy nhất không trùng.
- Quan hệ tham chiếu còn hợp lệ.
- Tổng và số lượng nằm trong giới hạn.
- Trạng thái thuộc tập hợp được phép.
- Bất biến xuyên nhiều bản ghi vẫn đúng.

Có thể dùng property-based testing để sinh nhiều đầu vào và kiểm tra các thuộc tính tổng quát thay vì chỉ một số ví dụ cố định. Với thao tác đồng thời, cần test concurrency để phát hiện race condition và kiểm tra ràng buộc tại database.

## 14. Hợp đồng trong kiểm thử dựa trên thuộc tính

Property-based testing diễn đạt các thuộc tính phải đúng cho nhiều đầu vào. Ví dụ với hàm sắp xếp:

```text
Precondition:
  input is a finite list of comparable values

Postconditions:
  output has the same length as input
  output is ordered
  output contains the same multiset of values as input
```

Với phép cộng tiền:

```text
For all valid a and b:
  add(a, b) = add(b, a)
  add(a, zero) = a
  result currency is compatible with inputs
```

Các thuộc tính này có thể được kiểm tra bằng generator tạo dữ liệu ngẫu nhiên có kiểm soát. Khi tìm được đầu vào gây lỗi, framework property-based testing thường có thể thu nhỏ trường hợp để tạo ví dụ phản chứng dễ đọc.

Property-based testing không tự chứng minh mọi đầu vào đều đúng; nó tăng độ bao phủ và tìm lỗi trong miền được sinh. Với hệ thống quan trọng, có thể kết hợp kiểm thử, phân tích tĩnh, model checking hoặc chứng minh hình thức tùy mức đảm bảo cần thiết.

## 15. Validation, authorization và business rules không nên bị trộn lẫn

Ba nhóm kiểm tra có liên quan nhưng mục đích khác nhau:

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Validation cấu trúc | Dữ liệu có đúng hình dạng và miền giá trị không? | email đúng định dạng, quantity dương |
| Authorization | Chủ thể có quyền thực hiện hành động không? | caller được sửa đơn hàng thuộc tenant của mình |
| Business invariant/rule | Trạng thái và quan hệ nghiệp vụ có hợp lệ không? | đơn đã giao không thể hủy theo quy tắc hiện hành |

Một request có thể hợp lệ về cấu trúc nhưng không được phép thực hiện. Caller có thể được xác thực danh tính nhưng không có quyền truy cập tài nguyên. Caller có quyền nhưng trạng thái hiện tại không cho phép chuyển đổi.

Nên giữ các lớp kiểm tra tách biệt để lỗi có thể được xử lý đúng: lỗi dữ liệu, lỗi quyền hoặc xung đột trạng thái. Không nên dựa vào validation phía client để bảo vệ authorization hoặc bất biến phía server.

## 16. Quan sát và xử lý khi hợp đồng bị vi phạm

Khi hợp đồng bị vi phạm, hệ thống cần phản ứng có thể dự đoán:

- Lỗi đầu vào: trả lỗi có thể sửa được, chỉ ra trường và quy tắc bị vi phạm.
- Lỗi quyền: từ chối theo chính sách và không tiết lộ thông tin nhạy cảm.
- Xung đột trạng thái: trả mã xung đột hoặc yêu cầu tải lại trạng thái.
- Vi phạm bất biến nội bộ: ghi nhận lỗi nghiêm trọng, dừng thao tác hoặc rollback.
- Vi phạm constraint database: ánh xạ lỗi kỹ thuật sang phản hồi nghiệp vụ phù hợp mà không làm mất chi tiết chẩn đoán nội bộ.

Log nên ghi loại hợp đồng, định danh request hoặc correlation ID và thông tin đủ để điều tra. Tránh ghi dữ liệu nhạy cảm hoặc toàn bộ payload không cần thiết. Metric có thể theo dõi tỷ lệ validation failure, conflict, constraint violation và lỗi rollback để phát hiện xu hướng bất thường.

Không nên âm thầm sửa dữ liệu đầu vào nếu phép chuẩn hóa làm thay đổi ý nghĩa nghiệp vụ. Nếu có normalization như trim khoảng trắng hoặc chuẩn hóa chữ hoa/thường, hãy công bố đó là một phần của hợp đồng và kiểm thử nhất quán ở mọi đường vào.

## 17. Checklist thiết kế tiền điều kiện, hậu điều kiện và bất biến

1. Đầu vào hợp lệ của thao tác là gì và ai chịu trách nhiệm bảo đảm?
2. Tiền điều kiện có được kiểm tra ở ranh giới tin cậy không?
3. Caller có đủ quyền và tài nguyên có thuộc đúng phạm vi không?
4. Khi thành công, kết quả và trạng thái mới phải thỏa những điều kiện nào?
5. Khi thất bại, có rollback hoặc cam kết trạng thái một phần rõ ràng không?
6. Bất biến thuộc về một object, một bảng hay toàn miền dữ liệu?
7. Có thể biểu diễn bất biến bằng kiểu dữ liệu, constructor hoặc schema không?
8. Có thể bảo vệ bất biến ở database bằng `NOT NULL`, `CHECK`, `UNIQUE`, khóa hoặc transaction không?
9. Điều kiện có phụ thuộc dữ liệu thay đổi đồng thời không; cần khóa hoặc optimistic concurrency không?
10. Có trạng thái nào không hợp lệ nhưng vẫn biểu diễn được bằng các Boolean rời rạc không?
11. Hợp đồng có xác định điều kiện kết thúc và giới hạn tài nguyên không?
12. Đã kiểm thử đầu vào biên, hậu điều kiện, lỗi giữa chừng, bất biến và cạnh tranh đồng thời chưa?
13. Lỗi vi phạm hợp đồng được phân loại, quan sát và phản hồi thế nào?
14. Hợp đồng có được chia sẻ nhất quán giữa API, domain model, service và database không?

Tiền điều kiện xác định khi nào một thao tác được phép bắt đầu; hậu điều kiện xác định điều gì phải đúng sau khi thao tác hoàn tất; bất biến xác định những thuộc tính phải được duy trì trong mọi trạng thái hợp lệ. Khi các điều kiện này được mô tả rõ và bảo vệ ở đúng ranh giới, hệ thống có thể kiểm tra dữ liệu nhất quán, xử lý lỗi có dự đoán và giữ các quy tắc nghiệp vụ ngay cả khi nhiều thành phần cùng thay đổi trạng thái.
