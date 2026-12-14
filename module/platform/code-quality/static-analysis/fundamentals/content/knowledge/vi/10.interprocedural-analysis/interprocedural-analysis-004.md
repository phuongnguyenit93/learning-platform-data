# Tóm tắt phương thức: điều kiện đầu vào, kết quả và tác dụng phụ

Trong **phân tích liên phương thức** (*interprocedural analysis*), vấn đề lớn nhất thường không nằm ở một phép gán hay một nhánh `if` riêng lẻ. Chương trình Java liên tục gọi phương thức khác: truyền đối số, nhận kết quả, cập nhật đối tượng, ném ngoại lệ hoặc đi qua API của thư viện. Nếu một bộ phân tích tĩnh chỉ hiểu mã trong phương thức hiện tại, nó có thể không biết **lời gọi vừa làm gì** với các giá trị đang theo dõi.

Một kỹ thuật quan trọng để giải quyết vấn đề đó là **tóm tắt phương thức** (*method summary*, hay *function summary*): mô tả cô đọng **đầu vào nào dẫn tới hành vi nào**, **kết quả trả về có thuộc tính gì** và **trạng thái nào có thể bị thay đổi**. Thay vì đọc lại toàn bộ thân hàm tại mỗi điểm gọi, analyzer có thể sử dụng summary đã tính để tiếp tục lan truyền thông tin trong call graph.

Bài học thuộc chương **Liên phương thức** của module phân tích tĩnh mã nguồn và bytecode Java. Trọng tâm là ba câu hỏi: **điều kiện đầu vào**, **kết quả** và **tác dụng phụ**; đồng thời liên hệ đến nullability, dataflow, abstract interpretation, taint analysis, cảnh báo lỗi và tích hợp vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt *summary* với chữ ký Java, chú thích API và việc mở rộng mã thân hàm trực tiếp (*inlining*).
2. Đọc một summary có **precondition**, **postcondition**, **exceptional outcome** và **frame/modifies condition**.
3. Tự viết summary cho một phương thức Java, bao gồm trạng thái trước/sau của đối tượng và giá trị trả về.
4. Áp dụng summary tại điểm gọi, xử lý đường gọi trả về bình thường và đường ngoại lệ.
5. Hiểu summary cho nullability, tài nguyên, taint, alias, đa hình, đệ quy và lời gọi thư viện chưa biết.
6. Đánh giá vì sao summary quá thô có thể gây false positive, còn summary quá lạc quan có thể gây false negative.

## 1. Tóm tắt phương thức là gì?

Một phương thức có thể được nhìn như phép biến đổi từ **trạng thái trước lời gọi** sang **một hoặc nhiều trạng thái sau lời gọi**. Summary lưu những khía cạnh có ích của phép biến đổi này mà không nhất thiết giữ toàn bộ câu lệnh bên trong.

Ví dụ, một summary có thể nói:

> Nếu đối số đầu vào khác `null` thì phương thức trả về một chuỗi khác `null`; không ghi vào đối tượng đầu vào; nếu điều kiện không thỏa thì ném `IllegalArgumentException`.

Đây là thông tin **ngữ nghĩa**, không chỉ là thông tin cú pháp. Một chữ ký như `String normalize(String text)` tự nó **không đảm bảo** kết quả không null, không cho biết có sửa đối tượng không, và cũng không nói hàm có thể ném ngoại lệ nào.

### 1.1. Những thành phần thường gặp

Một cách ghi nhớ, không phải định dạng bắt buộc của công cụ:

```text
Summary(method) = {
    assumptions / preconditions,
    normal outcomes (return value + postconditions),
    exceptional outcomes,
    reads / writes / allocates / escapes,
    extra facts relevant to the analysis
}
```

| Thành phần | Câu hỏi giải đáp | Ví dụ |
| --- | --- | --- |
| **Điều kiện đầu vào** (*precondition*) | Trường hợp nào được phép gọi hoặc đảm bảo đường thành công? | `amount >= 0`; `receiver != null` |
| **Hậu điều kiện khi trả về bình thường** (*normal postcondition*) | Sau khi hàm trả về, điều gì chắc chắn đúng? | `result >= 0` hoặc `result != null` |
| **Quan hệ kết quả–đầu vào** | Kết quả phụ thuộc đầu vào ra sao? | `result == old(balance) + amount` |
| **Đường ngoại lệ** (*exceptional outcome*) | Khi nào và bằng cách nào hàm có thể ném lỗi? | Có thể ném `NullPointerException` nếu đầu vào null |
| **Tác dụng phụ** (*side effects / effects*) | Hàm có thể thay đổi gì ngoài giá trị trả về? | Ghi `account.balance`, cập nhật collection, phát sinh I/O |
| **Frame/modifies condition** | Phần trạng thái nào có thể bị thay đổi, phần nào được giữ nguyên? | Chỉ ghi `account.balance`; không ghi trường khác trong mô hình |
| **Thông tin chuyên biệt** | Thuộc tính gì phục vụ luật đang xét? | Taint từ đối số sang kết quả; tài nguyên được đóng trên đường nào |

Một số checker chỉ lưu nullability và ngoại lệ; công cụ taint có thể lưu quan hệ source–sink; phân tích số học có thể lưu khoảng hoặc ràng buộc trên giá trị. **Không có một cấu trúc summary chung phải được mọi công cụ Java sử dụng.**

### 1.2. Summary khác inlining như thế nào?

**Inlining phân tích** tại điểm gọi tương đương đưa thân phương thức được gọi vào ngữ cảnh hiện tại để tiếp tục phân tích. Nó có thể chính xác trong ngữ cảnh đó nhưng tốn công nếu cùng phương thức được gọi nhiều lần.

**Dùng summary** thay thân phương thức bằng một mô tả vào–ra có thể tái sử dụng:

```mermaid
flowchart LR
    A["Caller: gọi method(arg)"] --> B["Ánh xạ đối số vào tham số"]
    B --> C["Tra hoặc tính method summary"]
    C --> D["Áp điều kiện, kết quả và effects"]
    D --> E["Caller: tiếp tục phân tích"]
    D --> F["Nhánh ngoại lệ nếu khả dĩ"]
```

Điểm mạnh của summary là **tái sử dụng** và **mở rộng quy mô**. Đánh đổi là nó có thể bỏ mất một số quan hệ chỉ có ích ở một caller cụ thể. Một engine có thể kết hợp summary tổng quát với việc phân tích lại theo ngữ cảnh khi cần.

## 2. Điều kiện đầu vào: `requires`, giả định và nghĩa vụ tại caller

Trong lập trình theo hợp đồng (*design by contract*), **precondition** mô tả điều kiện caller cần bảo đảm nếu muốn được nhận hậu điều kiện đã cam kết. Tuy nhiên, khi phân tích một phương thức Java có kiểm tra đầu vào và chủ động ném ngoại lệ, cần phân biệt:

- **Điều kiện để đường trả về bình thường xảy ra.** Ví dụ `amount >= 0`.
- **Điều kiện API yêu cầu caller tuân thủ.** Ví dụ tài liệu `requires amount >= 0`.
- **Điều kiện được kiểm tra trong mã và dẫn sang đường ngoại lệ khi sai.** Ví dụ `if (amount < 0) throw ...`.

Ba điều đó có thể liên quan, nhưng không phải lúc nào cũng đồng nhất. Việc caller không bảo đảm một tiền điều kiện **không tự chứng minh chương trình lỗi tại runtime**, nếu API có đường xử lý đầu vào không hợp lệ rõ ràng; cần đọc cả summary của các lối thoát.

### Ví dụ: một hàm thuần túy với điều kiện bình thường

```java
static int percentage(int value, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return value * 100 / total;
}
```

Một summary **giản lược**:

```text
normal requires: total > 0
normal result:   result = JavaIntDivide(JavaIntMultiply(value, 100), total)
exception:       total <= 0 -> IllegalArgumentException
modifies:        không sửa heap được nhìn thấy qua tham số
```

Không nên viết `result = (value * 100) / total` rồi tùy tiện suy ra kết quả nằm trong `[0,100]`: chưa có ràng buộc `value`; phép nhân kiểu `int` còn có thể tràn. Summary phải phù hợp với ngữ nghĩa Java và thuộc tính cần chứng minh.

**Phân tích tại caller:** nếu caller đã chứng minh `total > 0`, có thể loại riêng nhánh `IllegalArgumentException` do phép kiểm tra này. Nếu không, phải giữ khả năng ném ngoại lệ hoặc tiếp tục tinh chỉnh theo điều kiện của từng nhánh.

## 3. Kết quả và tác dụng phụ: ví dụ Java xuyên suốt

Cho lớp và phương thức sau:

```java
import java.util.Objects;

final class Account {
    int balance;

    Account(int balance) {
        this.balance = balance;
    }
}

static int addCredit(Account account, int delta) {
    Objects.requireNonNull(account, "account");

    if (delta < 0) {
        throw new IllegalArgumentException("negative credit");
    }

    int updated = Math.addExact(account.balance, delta);
    account.balance = updated;
    return updated;
}
```

Đây là ví dụ **minh họa về phân tích**, không phải thiết kế đầy đủ cho nghiệp vụ tài chính: kiểu `int` và môi trường đa luồng có thể không thích hợp cho số dư thực. Các phương thức `static` trong những đoạn mã độc lập của bài được hiểu là nằm trong một lớp Java thích hợp. Ví dụ giúp ta thấy rõ **đọc một trường**, **ghi trường**, **giá trị trả về** và **các đường ngoại lệ**.

### 3.1. Tách các trường hợp đầu ra

Gọi `b₀ = old(account.balance)` là giá trị trường ngay trước lời gọi và `d = delta`. Trên đường trả về bình thường, các điều kiện phải thỏa:

```text
account != null
delta >= 0
Integer.MIN_VALUE <= b₀ + delta <= Integer.MAX_VALUE
                  (phép cộng trong công thức xét trên số nguyên toán học)
```

Khi đó:

```text
returnValue = b₀ + delta
account.balance (sau) = returnValue
delta (sau) = delta (trước)
```

Ở đây `old(...)` dùng để chỉ trạng thái **trước** lời gọi, không phải cú pháp Java. Số dư ban đầu không bắt buộc dương: mã không kiểm tra điều đó. `Math.addExact` giúp phép cộng `int` ném `ArithmeticException` thay vì âm thầm tràn.

Các đường ngoại lệ chính:

| Điều kiện | Kết quả | Ghi `account.balance`? |
| --- | --- | --- |
| `account == null` | `NullPointerException` từ `requireNonNull` | Không |
| `account != null ∧ delta < 0` | `IllegalArgumentException` | Không |
| `account != null ∧ delta >= 0` và tổng tràn `int` | `ArithmeticException` từ `addExact` | Không |
| Đầu vào hợp lệ và không tràn | Trả về tổng mới | **Có thao tác ghi** trường |

Tất cả các nhánh được liệt kê theo đường thực thi tuần tự thông thường, chưa xét lỗi môi trường bất thường hoặc thread khác thay đổi `balance` đồng thời. Điều kiện null được kiểm tra đầu tiên; vì thế nếu `account == null` đồng thời `delta < 0`, ngoại lệ thực tế phát sinh từ bước kiểm tra null, không phải từ bước kiểm tra `delta`.

### 3.2. Viết summary cho phương thức

Một bản summary ngắn gọn có thể là:

```text
METHOD: addCredit(account: Account, delta: int) -> int

NORMAL OUTCOME:
  requires account != null
           AND delta >= 0
           AND sum(old(account.balance), delta) fits Java int
  ensures  return == old(account.balance) + delta
           AND account.balance == return
  writes   account.balance
  preserves other Account fields, in the sequential model

EXCEPTIONAL OUTCOMES:
  account == null                     -> NullPointerException
  account != null AND delta < 0       -> IllegalArgumentException
  account != null AND delta >= 0
     AND sum does not fit int         -> ArithmeticException
  writes on these paths: none
```

Summary này mạnh hơn câu `"hàm trả về int"`: nó diễn đạt được **quan hệ giá trị trả về với trường đối tượng**, phân biệt đường bình thường và ngoại lệ, xác định **trường bị ghi**.

**Lưu ý:** `writes account.balance` mô tả *có thao tác ghi* trên đường bình thường, không đảm bảo giá trị cuối khác giá trị đầu. Nếu `delta == 0` thì trường được ghi lại cùng giá trị.

### 3.3. Áp dụng summary tại một điểm gọi

```java
Account a = new Account(20);
int result = addCredit(a, 5);
System.out.println(a.balance + ":" + result);
```

Ngay trước lời gọi, bộ phân tích biết:

```text
reference a != null
old(a.balance) = 20
delta = 5
```

Nó ánh xạ tham số hình thức `account` của callee sang tham chiếu thực `a` của caller, `delta` sang `5`. Từ summary suy ra:

```text
normal result = 25
a.balance after call = 25
không có ba loại ngoại lệ được liệt kê
```

Vì vậy, trong mô hình tuần tự không có hiệu ứng ẩn, dòng `println` in `25:25`. Analyzer **không cần mở lại toàn bộ thân** `addCredit` nếu summary đủ chính xác.

Trái lại:

```java
Account a = new Account(Integer.MAX_VALUE);
int result = addCredit(a, 1);
```

Ràng buộc không tràn không thỏa: `Math.addExact` ném `ArithmeticException`; phép gán `account.balance = updated` **không chạy**. Một analyzer gộp mọi đường và mặc nhiên coi trường đã được cập nhật sau lời gọi có thể đưa ra kết luận sai.

## 4. Những loại hậu điều kiện cần phân biệt

Hậu điều kiện không chỉ là “giá trị trả về”. Nó có thể mô tả **thuộc tính**, **quan hệ**, **trạng thái heap**, **quyền sở hữu tài nguyên** hoặc **luồng dữ liệu**.

### 4.1. Đặc tính kết quả độc lập với giá trị cụ thể

```java
static String normalizeName(String name) {
    if (name == null) {
        return "";
    }
    return name.trim();
}
```

Summary nullability có thể là:

```text
requires: không có điều kiện không-null cho name
normal ensures: return != null
exceptional: không có NPE chỉ do name == null
modifies: không thay đổi heap quan sát được qua name
```

`String.trim()` trả về một `String` khác null trên receiver không null, và `String` là bất biến (*immutable*). Phương thức không gán trường hay thay đổi đối tượng input.

Một caller có thể dùng:

```java
String normalized = normalizeName(source);
int length = normalized.length(); // Không có NPE từ normalized == null.
```

Analyzer phải phân biệt khả năng `source == null` trước lời gọi với tính không null của `normalized` sau lời gọi. Nếu chỉ gán thuộc tính “có thể null” cho kết quả vì đầu vào có thể null, công cụ sẽ báo dư.

### 4.2. Quan hệ giữa kết quả và đầu vào

```java
static int clampToNonnegative(int value) {
    return Math.max(value, 0);
}
```

Hậu điều kiện mạnh và đúng cho mọi `int`:

```text
return >= 0
return == value    if value >= 0
return == 0        if value < 0
```

Summary chỉ ghi `return != null` vô nghĩa với `int` primitive và bỏ lỡ thuộc tính cần kiểm tra. Một summary dùng **miền khoảng** có thể giữ `return ∈ [0, Integer.MAX_VALUE]`; summary quan hệ có thể giữ thêm phụ thuộc vào `value`.

### 4.3. Frame condition: điều không bị thay đổi

Xét:

```java
final class Order {
    int quantity;
    String note;
}

static void updateQuantity(Order order, int newQuantity) {
    Objects.requireNonNull(order);
    order.quantity = newQuantity;
}
```

Trên đường trả về bình thường, phương thức ghi `order.quantity` nhưng không ghi `order.note`. Nếu bộ phân tích biết `order.note != null` trước lời gọi, summary có *frame condition* phù hợp sẽ giữ lại thông tin đó sau lời gọi.

Ngược lại, nếu một công cụ coi **mọi trường của mọi đối tượng truyền vào đều có thể bị thay đổi**, nó có thể xóa mất các dữ kiện vẫn đúng, tạo nhiều false positive. Tuy nhiên, frame condition phải tính đến **alias** và lời gọi gián tiếp; không được tự suy ra “chỉ có tên biến `order` xuất hiện nghĩa là mọi đối tượng khác không thể thay đổi”.

## 5. Tác dụng phụ: vì sao chỉ theo dõi return là chưa đủ?

Các tác dụng phụ (*effects*) có thể bao gồm:

| Loại effect | Ví dụ Java | Phân tích cần quan tâm |
| --- | --- | --- |
| **Ghi trường** | `user.active = true` | Trạng thái heap sau lời gọi |
| **Ghi phần tử mảng** | `values[0] = 7` | Chỉ số và alias của mảng |
| **Biến đổi collection** | `list.add(item)` | Kích thước/nội dung, quyền sở hữu, alias |
| **Tạo đối tượng** | `return new Account(0)` | Đối tượng mới, không alias với một số đối tượng cũ nếu chứng minh được |
| **I/O** | Đọc tệp, gửi request, ghi log | Lỗi I/O, bảo mật, tính xác định, side effect |
| **Tài nguyên** | Mở/đóng stream, transaction | Nghĩa vụ đóng và đường ngoại lệ |
| **Đồng bộ/đa luồng** | Lock, volatile, start thread | Trạng thái chia sẻ và giả định thứ tự |
| **Ném ngoại lệ** | `throw new IllegalStateException()` | Đường điều khiển bất thường |

Một số bộ phân tích chỉ phân biệt `pure` và `impure`; một số khác lưu chính xác vùng nhớ `may-write`, `must-write`, `read`, `escape`. **Không có hiệu ứng ghi heap** chưa chắc đồng nghĩa không có hiệu ứng quan sát được (ví dụ phương thức đọc thời gian hệ thống hoặc ném ngoại lệ).

### 5.1. May-write và must-write

```java
static void maybeReset(Account account, boolean reset) {
    if (reset) {
        account.balance = 0;
    }
}
```

Với tiền đề `account != null`:

- `may-write(account.balance) = true`: tồn tại nhánh `reset == true` có ghi trường.
- `must-write(account.balance) = false`: nhánh `reset == false` không ghi.
- Nếu biết `reset == true` thì việc ghi diễn ra trên đường trả về bình thường.

Một summary chỉ lưu “phương thức sửa `balance`” mà không phân biệt **có thể** và **chắc chắn** có thể đủ cho phân tích bảo thủ, nhưng quá thô cho những luật cần bảo đảm một thao tác cập nhật đã diễn ra.

### 5.2. Alias khiến effect lan sang nhiều tham chiếu

```java
static void setBoth(Account first, Account second) {
    first.balance = 10;
    second.balance = 20;
}
```

Giả sử `first`, `second` đều khác null. Nếu chúng **trỏ cùng đối tượng**, kết quả trường `balance` là `20`. Nếu khác nhau, `first.balance == 10` và `second.balance == 20`.

Một summary đủ mạnh có thể phân biệt:

```text
Case 1: first == second
    normal: first.balance == 20

Case 2: first != second
    normal: first.balance == 10 AND second.balance == 20
```

Summary chỉ lưu `writes first.balance` và `writes second.balance` vẫn có thể đủ để làm yếu thông tin cho những vị trí heap có alias, nhưng không suy ra được các hậu điều kiện cụ thể như trên.

**Điểm cốt lõi:** Truyền tham chiếu đối tượng trong Java là truyền **giá trị của tham chiếu**. Callee không thể đổi biến cục bộ `a` của caller bằng cách gán lại tham số của nó, nhưng có thể sửa **đối tượng mà cả hai cùng tham chiếu**.

## 6. Tóm tắt hai đường ra: bình thường và ngoại lệ

Một phương thức Java không phải lúc nào cũng trả về. Nó có thể ném ngoại lệ được kiểm tra hoặc không được kiểm tra, làm cho luồng điều khiển nhảy đến `catch`/`finally` hoặc ra ngoài caller.

```java
static int safeParse(String raw) {
    Objects.requireNonNull(raw);
    return Integer.parseInt(raw);
}
```

Trong mô hình phương thức:

```text
normal:
    raw != null
    raw là chuỗi số nguyên hợp lệ theo quy tắc parseInt
    return là giá trị int đã phân tích

exceptional:
    raw == null -> NullPointerException
    raw != null nhưng không parse được -> NumberFormatException

heap effects:
    không ghi vào đối tượng raw
```

Nếu caller viết:

```java
try {
    int value = safeParse(text);
    consume(value);
} catch (NumberFormatException ex) {
    handleBadNumber();
}
```

đường `NumberFormatException` được bắt tại caller; đường `NullPointerException` từ kiểm tra null không tự động được bắt bởi `catch (NumberFormatException)`. Một analyzer chỉ lưu “có thể ném `RuntimeException`” có thể đánh mất độ chính xác về **handler nào nhận điều khiển**.

### Ngoại lệ cũng quyết định tác dụng phụ

```java
static void save(Account account, int delta) {
    int next = Math.addExact(account.balance, delta);
    account.balance = next;
}
```

Nếu `Math.addExact` ném `ArithmeticException`, phép gán trường **chưa thực hiện**. Nếu một summary ghi rằng trường luôn được cập nhật bất kể kết quả, nó diễn đạt sai.

Đối với phương thức có `try/finally` hoặc `try-with-resources`, summary phải tính effect cleanup trên những đường thoát phù hợp. Ví dụ, `close()` có thể **được gọi** nhưng vẫn ném `IOException`; không được đồng nhất “đã cố đóng” với “đóng chắc chắn thành công”.

## 7. Summary chuyên biệt cho bảo mật và taint analysis

Trong phân tích nguồn dữ liệu không tin cậy (*taint analysis*), summary thường quan tâm **nguồn nhãn**, **đường lan truyền**, **sanitizer/validator** và **sink** hơn là giá trị số học cụ thể.

Một ví dụ minh họa với Servlet và JDBC (giả sử có import từ `jakarta.servlet.http` và `java.sql`):

```java
static String readName(HttpServletRequest request) {
    return request.getParameter("name");
}

static String makeQuery(String name) {
    return "SELECT id FROM users WHERE name = '" + name + "'";
}

static void lookup(HttpServletRequest request, Connection connection)
        throws SQLException {
    String sql = makeQuery(readName(request));

    try (Statement stmt = connection.createStatement();
         ResultSet rows = stmt.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

### 7.1. Ba summary hợp thành một đường dữ liệu

| Phương thức/API | Summary taint cần biết | Vai trò |
| --- | --- | --- |
| `request.getParameter(...)` | Giá trị trả về có thể đến từ dữ liệu do người dùng cung cấp | **Source** |
| `readName(request)` | Return kế thừa nhãn của `getParameter` | Chuyển nhãn qua lời gọi |
| `makeQuery(name)` | Return kế thừa nhãn từ `name` do ghép chuỗi | **Propagation** |
| `Statement.executeQuery(sql)` | Dữ liệu không tin cậy trong cấu trúc SQL là rủi ro | **Sink** |

```mermaid
flowchart TD
    A["HTTP request parameter<br/>source"] --> B["readName(): return tainted"]
    B --> C["makeQuery(name): taint truyền sang SQL"]
    C --> D["lookup(): Statement.executeQuery(sql)"]
    D --> E["Cảnh báo SQL injection có đường dữ liệu"]
```

Summary cho `makeQuery` không cần nhớ **toàn bộ chuỗi SQL** nếu mục tiêu chỉ là lan truyền nhãn taint, nhưng phải thể hiện rằng return phụ thuộc đối số `name`.

Không phải mọi lời gọi có tên `sanitize` đều đủ làm sạch dữ liệu. **Sanitizer** chỉ xóa nhãn khi có mô hình đúng cho **ngữ cảnh sink** (SQL, HTML, shell, URL, v.v.). Một hàm escape HTML không chứng minh rằng chuỗi an toàn khi ghép trực tiếp vào câu SQL.

### 7.2. Sửa ở API tạo truy vấn, không chỉ đổi tên biến

Với giá trị điều kiện SQL, dùng placeholder:

```java
static void lookupSafely(String name, Connection connection)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, name);
        try (ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` tách **giá trị tham số** khỏi cấu trúc SQL cho trường hợp này. Một analyzer có thể dùng summary của `setString`/`executeQuery` để biết dữ liệu không tin cậy được truyền dưới dạng **giá trị bind**, không phải nội suy trực tiếp vào cú pháp SQL.

Tương tự, các summary bảo mật khác có thể theo dõi bí mật qua helper đến logger, dữ liệu request qua hàm xây đường dẫn tệp, hoặc dữ liệu đã được kiểm tra hợp lệ đến một API nhạy cảm.

## 8. Tính summary và áp dụng summary trong call graph

Summary được tính trong quá trình phân tích liên phương thức, thường kết hợp **đồ thị lời gọi** (*call graph*), IR/CFG và các phép chuyển trạng thái dataflow.

Giả sử:

```java
static String normalize(String s) {
    return s == null ? "" : s.trim();
}

static int displayLength(String s) {
    String n = normalize(s);
    return n.length();
}

static void render(String s) {
    System.out.println(displayLength(s));
}
```

Call graph đơn giản:

```mermaid
flowchart TD
    A["render(s)"] --> B["displayLength(s)"]
    B --> C["normalize(s)"]
```

Trình tự phân tích khái quát:

1. Tìm và phân giải những lời gọi có thể xảy ra trong chương trình.
2. Phân tích `normalize`, lấy summary **return khác null** và **không ghi trạng thái liên quan**.
3. Dùng summary đó tại lời gọi trong `displayLength`: biến `n` khác null; `n.length()` không gây NPE do receiver null.
4. Tính summary `displayLength`: nhận cả đầu vào null hoặc không null, trả về `int >= 0` theo ngữ nghĩa độ dài chuỗi; không thay đổi `s`.
5. Dùng summary `displayLength` tại `render`; tiếp tục phân tích lời gọi in kết quả.

Không phải tool nào cũng tính summary theo thứ tự cố định từ lá lên. Với những lời gọi chéo, đệ quy hoặc dynamic dispatch, engine có thể phải tính lặp và làm yếu trạng thái.

### 8.1. Sơ đồ áp dụng ở điểm gọi

Tại lời gọi `r = m(a1, a2)`, một thủ tục tổng quát:

```text
1. Đánh giá receiver và các đối số theo thứ tự Java.
2. Xác định các phương thức đích khả dĩ.
3. Ánh xạ receiver/đối số thực sang tham số hình thức.
4. Kiểm tra/tinh chỉnh điều kiện đầu vào của summary.
5. Tạo trạng thái hậu gọi bình thường và giá trị trả về r.
6. Áp các thay đổi heap / alias / tài nguyên / taint.
7. Tạo đường ngoại lệ đến handler/exit phù hợp.
8. Hợp hoặc giữ riêng các trạng thái từ nhiều đích gọi.
```

Bước **đánh giá đối số** không được bỏ qua. Ví dụ `m(nextId(), current())` có hiệu ứng và thứ tự thực thi từ trái sang phải; không thể thay lời gọi bằng summary mà làm mất hiệu ứng xảy ra **trước khi callee bắt đầu**.

### 8.2. Preconditions tại call site

Nếu summary có tiền điều kiện `arg != null` thì caller có thể:

- **Chứng minh thỏa:** áp dụng hậu điều kiện mạnh hơn của đường hợp lệ.
- **Chứng minh vi phạm:** có khả năng xảy ra lỗi hợp đồng hoặc đường ngoại lệ cụ thể nếu API mô hình hóa việc ném.
- **Không đủ thông tin:** tách điều kiện theo nhánh, giữ nhiều khả năng hoặc đưa ra cảnh báo bảo thủ theo chính sách công cụ.

Tiền điều kiện **không phải lệnh mặc nhiên được phép giả sử đúng**. Nếu analyzer chỉ áp hậu điều kiện sau khi giả định `arg != null` mà không kiểm chứng ở caller, nó có thể âm thầm loại bỏ đường lỗi.

## 9. Đa hình và lời gọi động: summary của đích nào?

Trong Java, một lời gọi qua interface hoặc lớp cha có thể đến **nhiều triển khai** tùy kiểu đối tượng runtime.

```java
interface PricePolicy {
    int finalPrice(int base);
}

final class NoDiscount implements PricePolicy {
    public int finalPrice(int base) {
        return base;
    }
}

final class TenOff implements PricePolicy {
    public int finalPrice(int base) {
        return Math.max(0, base - 10);
    }
}

static int quote(PricePolicy policy, int base) {
    return policy.finalPrice(base);
}
```

Nếu `policy` không null và chỉ có thể là một trong hai lớp trên, một summary bảo thủ của `quote` có thể nói:

```text
return ∈ { base, max(0, base - 10) }
không ghi vào policy trong hai triển khai này
```

Nhưng đừng tự suy ra `return >= 0` nếu `base` có thể âm: `NoDiscount` có thể trả số âm. Phép trừ kiểu `int` trong `TenOff` cũng phải xét tràn số: dù `Math.max(0, base - 10)` luôn trả giá trị không âm, giá trị đó không nhất thiết bằng `max(0, base - 10)` khi phép trừ ở vế sau được hiểu theo số nguyên toán học vô hạn.

Nếu có **một triển khai khác** trong runtime có thể ném ngoại lệ hoặc ghi trạng thái, summary của lời gọi ảo phải phản ánh khả năng đó. Các chiến lược thường gặp:

| Chiến lược | Cách thực hiện | Đánh đổi |
| --- | --- | --- |
| **Class hierarchy analysis (CHA)** | Xét đích khả dĩ theo quan hệ lớp/giao diện | Rộng, có thể nhiều đích không khả thi |
| **Points-to/call-graph refinement** | Dùng thông tin đối tượng có thể tới receiver | Chính xác hơn nếu thông tin points-to tốt |
| **Context-sensitive analysis** | Phân biệt caller hoặc đối tượng nhận | Ít hợp nhầm hơn, tốn tài nguyên |
| **Conservative unknown call** | Dự phòng cho đích không biết | Giữ an toàn nhưng mất nhiều thông tin |

Reflection, nạp lớp động, native code và thư viện ngoài có thể khiến call graph **không đầy đủ**. Một summary tốt phải dựa trên giả định rõ ràng về những đích gọi mà analyzer thực sự bao phủ.

## 10. Đệ quy, chu trình và điểm cố định của summary

Khi phương thức gọi lại chính nó hoặc các phương thức gọi chéo nhau, không thể chỉ tính summary của từng hàm một lần theo thứ tự lá → gốc.

```java
static int factorialBounded(int n) {
    if (n <= 1) return 1;
    return n * factorialBounded(n - 1);
}
```

Nếu gọi `factorialBounded` với `n` lớn, phép nhân kiểu `int` có thể tràn, nên không được gán hậu điều kiện “luôn trả `n!` theo số học chính xác” cho mọi `n`. Quan hệ giữa các lần gọi còn phụ thuộc ràng buộc `n - 1` và điều kiện dừng.

Một công cụ có thể:

1. Tìm **thành phần liên thông mạnh** (*strongly connected component*, SCC) của call graph chứa các hàm đệ quy.
2. Bắt đầu bằng summary xấp xỉ theo miền trừu tượng và điều kiện biên phù hợp.
3. Phân tích các thân hàm với summary hiện có của những lời gọi bên trong.
4. Cập nhật summary và lặp đến **điểm cố định** (*fixed point*) hoặc dùng giới hạn độ sâu/chiến lược mở rộng miền (*widening*) phù hợp.

Nếu summary có thể thay đổi vô hạn trong miền không hữu hạn, cần cơ chế hội tụ. Nếu công cụ **cắt độ sâu đệ quy** và bỏ qua các đường chưa khám phá, không thể từ đó kết luận mọi lời gọi an toàn.

### Summary nhạy ngữ cảnh và không nhạy ngữ cảnh

Một summary không nhạy ngữ cảnh có thể nói “`normalizeName` luôn trả chuỗi khác null” và hữu ích ở mọi caller. Nhưng với hàm phụ thuộc mạnh vào đầu vào, summary có điều kiện thường tốt hơn:

```java
static String maybeUppercase(String input, boolean enabled) {
    if (!enabled) return input;
    return input == null ? "" : input.toUpperCase();
}
```

Summary có điều kiện:

```text
enabled == true  -> return != null
enabled == false -> return == input
heap: không ghi vào input
```

Một summary quá thô `return MAYBE_NULL` là **sound** nhưng có thể gây false positive cho caller biết `enabled == true`. Giữ các nhánh phụ thuộc đối số trong summary giúp tái sử dụng mà không mất độ chính xác quá sớm.

## 11. Thư viện không có mã nguồn, bytecode và summary được khai báo

Analyzer có thể phân tích:

- **Mã nguồn:** dùng AST, kiểu, CFG và thân phương thức để suy luận summary.
- **Bytecode `.class`:** dùng lệnh JVM, bảng ngoại lệ, local slots, thông tin kiểu và lời gọi để phân tích khi không có source.
- **Annotation/hợp đồng API:** dùng thông tin được khai báo hoặc kiểm chứng, ví dụ nullability, đặc điểm không ghi heap, kiểm tra tài nguyên.
- **Mô hình thư viện chuyên biệt:** biết hành vi của `Map.get`, `Objects.requireNonNull`, `PreparedStatement` hoặc API framework.
- **Unknown summary:** khi thiếu mã hoặc mô hình, áp dụng cách bảo thủ theo chính sách của công cụ.

**Không nên coi chú thích hay tên phương thức là bằng chứng tuyệt đối.** Ví dụ tên `safeParse` không đảm bảo không ném ngoại lệ; `@NonNull` chỉ có ý nghĩa theo checker và quy ước annotation đang dùng. Một summary tự viết nhưng **không đúng** có thể làm mất cả đường lỗi thật.

### Unknown call cần giữ hiệu ứng khả dĩ

```java
static int readAfterPlugin(Account a, Plugin plugin) {
    int before = a.balance;
    plugin.update(a);
    return a.balance - before;
}
```

Nếu không biết `plugin.update` làm gì, một analyzer sound cho property liên quan phải cân nhắc khả năng `update` có thể sửa `a.balance`, ném ngoại lệ hoặc chuyển tham chiếu đến nơi khác. Không thể giả định:

```text
plugin.update(a) -> no effect
```

chỉ vì không có thân phương thức trong source hiện tại. Mô hình bảo thủ có thể coi một số vùng heap khả đạt bị ghi hoặc kết quả trở thành chưa biết. Phạm vi “havoc” cụ thể phụ thuộc phân tích alias, hợp đồng và giới hạn công cụ.

Đổi lại, nếu đã có bằng chứng chắc chắn rằng plugin chỉ đọc `a`, có thể cung cấp *summary không ghi* để giảm cảnh báo dư.

## 12. Tính đúng đắn của summary và false positive/false negative

Một summary **bảo thủ đúng** (*sound over-approximation*) phải bao phủ các kết quả và tác dụng phụ có thể xảy ra trong mô hình đang xét. Có thể xem:

```text
ConcreteOutcomes(method, allowed inputs)
    ⊆ OutcomesAllowedBySummary(method, allowed inputs)
```

Điều này không nhất thiết tạo ra ít cảnh báo. Summary càng rộng, phân tích càng phải giữ nhiều đường giả, nhất là ở vị trí nhập nhánh.

| Lỗi summary | Hệ quả | Ví dụ |
| --- | --- | --- |
| **Bỏ qua effect thật** | Có nguy cơ false negative | Không mô hình hóa `plugin.update(account)` ghi `balance` |
| **Đánh giá return quá lạc quan** | Có nguy cơ false negative | Đánh dấu kết quả `@NonNull` dù có nhánh trả null |
| **Bỏ qua exceptional exit** | Bỏ sót đường lỗi/tài nguyên | Cho rằng `readLine()` luôn trả bình thường |
| **Havoc quá rộng** | Dễ false positive | Coi mọi trường heap có thể đổi sau một hàm thuần |
| **Gộp mọi nhánh vào một kết quả** | Mất quan hệ, dễ báo dư | `enabled == true` vẫn bị coi return có thể null |
| **Thiếu một đích gọi ảo** | Có nguy cơ false negative | Không xét triển khai interface ném ngoại lệ |

Không có cảnh báo **không có nghĩa** mọi summary đều đúng. Khi đọc cảnh báo, bạn cần biết analyzer dùng summary từ đâu: thân mã, bytecode, annotation, bộ mô hình API hay giả định dự phòng.

### Cách điều tra một cảnh báo có nguồn liên phương thức

1. **Mở call chain** từ nơi xuất hiện cảnh báo đến phương thức cung cấp dữ liệu.
2. **Xác định precondition** và giá trị thực của các đối số tại call site.
3. **Truy return/postcondition:** giá trị có được bảo đảm không null, khác 0, nằm trong khoảng hoặc đã kiểm tra hợp lệ không?
4. **Tìm effects:** callee có thể sửa field, collection, tài nguyên hoặc trạng thái chia sẻ mà caller đang dùng không?
5. **Kiểm tra exceptional outcomes:** có đường ném ngoại lệ trước khi một thay đổi/cleanup diễn ra không?
6. **Xác minh mô hình API và đích gọi:** có thiếu thư viện, classpath, bytecode, reflection hay dynamic dispatch không?
7. **Sửa mã hoặc hợp đồng sai**, chạy lại test/analyzer; nếu thật là false positive, suppress hẹp kèm lý do.

## 13. Áp dụng vào IDE, build và CI

Các IDE và công cụ kiểm tra Java không nhất thiết hiển thị summary như `requires/ensures/modifies`. Một số chỉ báo tại vị trí lỗi, một số hiển thị đường luồng dữ liệu hoặc đường đi qua nhiều phương thức.

| Bối cảnh | Vai trò của summary | Lưu ý thực hành |
| --- | --- | --- |
| **IDE** | Tái sử dụng mô hình API và summary cục bộ để cảnh báo nhanh khi sửa mã | Tránh phân tích toàn call graph quá nặng cho mọi lần gõ |
| **Build** | Có đủ source/bytecode, kiểu và classpath để tính hoặc áp summary | Plugin phải được cấu hình trong lifecycle/task graph |
| **CI** | So sánh cảnh báo liên phương thức ở các thay đổi và phát hiện đường bảo mật | Kiểm soát ngân sách quét, rule nghiêm trọng, false positive |
| **Quét chuyên sâu** | Có thể dành thêm tài nguyên cho phân tích context-sensitive, taint, recursion | Không đồng nhất timeout với kết luận an toàn |

Một lệnh như `mvn verify` hoặc `gradlew check` **chỉ chạy các plugin/tác vụ đã gắn vào build**. Khả năng phân tích liên phương thức phụ thuộc công cụ, phiên bản, cấu hình, classpath và mô hình thư viện.

Không nên đặt chính sách “mọi summary phải chính xác tuyệt đối” vì điều đó thường bất khả thi; thay vào đó, đánh giá theo **mục tiêu rule**, **tính bảo thủ**, **bằng chứng đường lỗi** và **chi phí chấp nhận được**.

## 14. Bài tập có đáp án

### Bài 1. Viết summary cho hàm trả về không null

```java
static String fallback(String text) {
    return text == null ? "unknown" : text;
}
```

**Câu hỏi:** Viết điều kiện đầu vào, hậu điều kiện và effect liên quan đến caller.

**Đáp án:** Không yêu cầu `text != null`. Trên đường trả về bình thường: `return != null`; nếu `text == null` thì trả `"unknown"`, nếu khác null thì `return == text`. Không ghi heap quan sát được. Một caller có thể gọi `fallback(input).length()` mà không gặp NPE do kết quả trả về null.

### Bài 2. Phân biệt kết quả với ghi trạng thái

```java
static int replace(Account account, int amount) {
    int old = account.balance;
    account.balance = amount;
    return old;
}
```

**Câu hỏi:** Với `account != null`, summary nào mô tả đúng return và heap? Nếu `account == null` thì sao?

**Đáp án:** Trả về `old(account.balance)`, sau lời gọi bình thường `account.balance == amount`; ghi `account.balance`. Nếu `account == null`, lời đọc đầu tiên ném `NullPointerException` trước khi ghi trường; cần có đường ngoại lệ riêng.

### Bài 3. Tác dụng phụ có điều kiện

```java
static void activate(User user, boolean approved) {
    if (approved) {
        user.active = true;
    }
}
```

**Câu hỏi:** Phân biệt may-write và must-write khi `user != null`.

**Đáp án:** `may-write(user.active)` là đúng vì nhánh `approved` có ghi; không `must-write` trên mọi đường trả về bình thường vì nhánh `approved == false` không ghi. Nếu `approved == true` và `user != null`, trường sẽ được gán `true`. Nếu `user == null` và `approved == true`, phép ghi gây NPE; nhánh `approved == false` có thể trả về mà không truy cập `user`.

### Bài 4. Summary với nhánh ngoại lệ

```java
static int readPositive(int n) {
    if (n <= 0) throw new IllegalArgumentException();
    return n;
}
```

**Câu hỏi:** Caller biết `n ∈ [-2, 5]` thì những đường nào cần giữ?

**Đáp án:** Đường ngoại lệ `n <= 0` có thể xảy ra; đường trả về bình thường `n > 0` cũng có thể xảy ra, với kết quả trong `[1,5]`. Không thể mặc nhiên coi `n` đã dương trước lời gọi; có thể tách trạng thái theo từng trường hợp.

### Bài 5. Phân tích liên phương thức bảo mật

```java
static String query(String part) {
    return "SELECT * FROM items WHERE name = '" + part + "'";
}

static void run(String input, Statement statement) throws SQLException {
    statement.executeQuery(query(input));
}
```

**Câu hỏi:** Summary taint của `query` cần biểu diễn điều gì để analyzer phát hiện nguy cơ?

**Đáp án:** Return phụ thuộc trực tiếp vào `part` qua nối chuỗi; nếu `part` tainted thì return có thể tainted. Ở `Statement.executeQuery(String)`, chuỗi này là SQL được phân tích như văn bản lệnh, tạo nguy cơ injection nếu `input` không tin cậy. Giải pháp phù hợp với giá trị điều kiện là `PreparedStatement` kèm placeholder và bind tham số, không phải chỉ đổi tên `query`.

### Bài 6. Alias làm summary khó hơn

```java
static void setBoth(Account a, Account b) {
    a.balance = 1;
    b.balance = 2;
}
```

**Câu hỏi:** Với `a` và `b` khác null, giá trị `a.balance` sau lời gọi có luôn là `1`?

**Đáp án:** Không. Nếu `a == b` thì lệnh ghi thứ hai ghi đè, nên `a.balance == 2`; nếu `a != b` thì `a.balance == 1`. Summary muốn chính xác phải giữ quan hệ alias hoặc ít nhất không khẳng định sai khi chưa biết chúng có cùng đối tượng không.

### Bài 7. Chọn phương án bảo thủ khi thiếu mã thư viện

Một plugin nhận `Account` và có thể sửa trường `balance`, nhưng analyzer không có thân mã và không có hợp đồng chính thức.

**Câu hỏi:** Có thể gán summary `modifies: none` để giảm cảnh báo không?

**Đáp án:** Không có căn cứ. Nếu plugin thực sự sửa `balance`, summary đó sẽ tạo false negative. Cần mô hình bảo thủ đối với trạng thái có thể bị sửa, bổ sung mã/bytecode/hợp đồng đáng tin hoặc dùng API hạn chế quyền ghi.

### Bài 8. Hậu điều kiện phụ thuộc tham số

```java
static String toLabel(String text, boolean useDefault) {
    return useDefault ? "N/A" : text;
}
```

**Câu hỏi:** Một caller đã chứng minh `useDefault == true` có thể kết luận gì? Vì sao summary `return MAYBE_NULL` quá thô?

**Đáp án:** Caller có thể kết luận `return == "N/A"` nên không null. Khi `useDefault == false`, return bằng `text` và có thể null nếu `text` null. Summary chỉ `MAYBE_NULL` vẫn an toàn nhưng bỏ mất quan hệ giữa cờ và return, dễ gây false positive tại caller đã biết `useDefault == true`.

## 15. Ghi nhớ

1. **Summary** mô tả hành vi **qua ranh giới phương thức**; không chỉ là chữ ký Java hoặc tên API.
2. **Điều kiện đầu vào** phải gắn với các đường hậu điều kiện; không được giả định precondition luôn đúng khi caller chưa chứng minh.
3. **Hậu điều kiện** có thể là thuộc tính return, quan hệ return–input, trạng thái heap hoặc nhãn dữ liệu.
4. **Tác dụng phụ** phải được theo dõi qua tham chiếu, alias, mảng, collection, I/O, ngoại lệ và tài nguyên; `may-write` khác `must-write`.
5. **Đường trả về bình thường và ngoại lệ** có thể có effect khác nhau; cần mô hình hóa đúng thời điểm phép ghi và cleanup.
6. **Call graph, đa hình và đệ quy** quyết định summary nào được dùng và khi nào cần kết hợp/lặp đến điểm cố định.
7. **Summary bảo thủ** giúp không bỏ sót hành vi trong mô hình được hỗ trợ nhưng có thể tạo false positive; summary quá lạc quan có thể khiến **bỏ sót lỗi thật**.
8. Khi đọc cảnh báo liên phương thức, hãy hỏi: **callee yêu cầu gì, đảm bảo điều gì, có thể thay đổi gì, và caller đã cung cấp điều kiện nào?**

**Kết luận:** Một bộ phân tích tĩnh Java có thể hiểu hành vi trải qua nhiều phương thức nhờ những summary biểu diễn **điều kiện đầu vào → kết quả bình thường/ngoại lệ → tác dụng phụ**. Tính hữu ích của summary phụ thuộc khả năng giữ quan hệ cần thiết mà vẫn tái sử dụng được ở nhiều điểm gọi. Hiểu cách summary được xây dựng và áp dụng giúp đánh giá cảnh báo, nhận diện false positive, phát hiện nguy cơ bảo mật và lựa chọn cấu hình phân tích phù hợp cho IDE, build và CI.
