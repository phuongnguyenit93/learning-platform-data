# Độ nhạy theo thứ tự lệnh (flow sensitivity)

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java qua đồ thị luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng để phát hiện lỗi, nguy cơ bảo mật và những vấn đề chất lượng mã. Một lựa chọn thiết kế rất quan trọng của bộ phân tích là **có phân biệt trạng thái của biến tại những điểm khác nhau trong chương trình hay không**.

**Độ nhạy theo thứ tự lệnh** (*flow sensitivity*) có nghĩa là phép phân tích xét **thứ tự thực thi có thể xảy ra** của các lệnh và giữ thông tin tại các vị trí chương trình khác nhau. Ví dụ, một tham chiếu có thể `null` trước phép gán, nhưng chắc chắn khác `null` sau phép gán; một tài nguyên có thể đang mở rồi được đóng; một biến nhận đầu vào không tin cậy có thể được gán lại bằng giá trị cố định trước khi đưa tới thao tác nhạy cảm.

Đối lập với nó, **phân tích không nhạy theo thứ tự lệnh** (*flow-insensitive analysis*) thường tổng hợp thông tin cho một biến hoặc một đối tượng trên phạm vi phân tích mà không phân biệt chính xác trạng thái **trước/sau** từng phép gán. Cách này thường rẻ hơn, nhưng có thể gộp những giá trị không cùng tồn tại tại một thời điểm.

Bài học thuộc chương **Độ nhạy phân tích** tập trung vào flow sensitivity trong Java, từ ví dụ, CFG, phương trình `IN/OUT`, điểm hợp luồng, vòng lặp đến ứng dụng trong nullness, taint và typestate. Cuối bài, bạn có thể đọc những cảnh báo từ IDE, build hoặc CI và giải thích giới hạn của chúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **flow-sensitive** và **flow-insensitive** bằng một ví dụ có nhiều phép gán.
2. Theo dõi trạng thái trừu tượng của một biến **tại từng điểm** trên CFG, kể cả trước và sau nhánh.
3. Viết các phương trình luồng dữ liệu `IN[B]`, `OUT[B]` và hiểu vai trò của **transfer**, **join**, **GEN/KILL**.
4. Giải thích vì sao **flow sensitivity không đồng nghĩa path sensitivity**, context sensitivity hoặc field sensitivity.
5. Liên hệ thứ tự lệnh với **null dereference, chia cho 0, taint, tài nguyên và bất biến vòng lặp**.
6. Hiểu chi phí, giới hạn và các tình huống Java làm việc theo dõi trạng thái khó hơn.

## 2. Một biến, nhiều trạng thái theo thời gian

Xét đoạn mã:

```java
static int example() {
    int divisor = 0;
    divisor = 5;
    return 100 / divisor;
}
```

Ở đây có hai lần định nghĩa `divisor`, nhưng phép chia chỉ có thể dùng **giá trị từ lần gán thứ hai**.

| Vị trí | Lệnh vừa thực hiện | Giá trị `divisor` trong phân tích nhạy theo luồng |
| --- | --- | --- |
| Trước phép gán đầu tiên | Chưa xét một giá trị của local | Chưa được gán trong mã nguồn |
| Sau `divisor = 0` | Định nghĩa thứ nhất | `CONST(0)` |
| Sau `divisor = 5` | Định nghĩa thứ hai | `CONST(5)` |
| Tại `100 / divisor` | Sử dụng biến | `CONST(5)` |

Một bộ phân tích **flow-sensitive** có thể chứng minh tại phép chia rằng mẫu số bằng `5`, do đó **không có lỗi chia nguyên cho 0 ở lệnh này**.

Một bộ phân tích **flow-insensitive** ở mức tập giá trị có thể gộp các định nghĩa `0` và `5` thành `{0,5}` cho cùng biến. Khi đọc phép chia, nó không có thông tin thứ tự để loại `0`, nên có thể báo **nguy cơ chia cho 0** dù giá trị `0` đã bị ghi đè.

Điều này **không có nghĩa mọi bộ phân tích flow-insensitive đều báo cùng một lỗi**; một rule có thể áp dụng kỹ thuật khác, nhưng ví dụ cho thấy nguồn mất độ chính xác do gộp trạng thái.

### 2.1. Đảo thứ tự lệnh làm thay đổi kết luận

```java
static int unsafeExample() {
    int divisor = 5;
    divisor = 0;
    return 100 / divisor;
}
```

Lần này, lệnh cuối trước phép chia gán `0`, nên phép chia số nguyên sẽ ném `ArithmeticException` nếu chạy tới đó. Một phân tích nhạy theo luồng xác định được **`CONST(0)` tại đúng call site**. Nếu chỉ gộp thành `{0,5}` cho cả hai ví dụ, ta đánh mất khác biệt quyết định giữa mã an toàn với lỗi này và mã lỗi.

**Điểm mấu chốt:** Flow sensitivity quan tâm **giá trị nào có thể tới một điểm** và **phép gán nào có thể ghi đè phép gán nào**, không chỉ tìm tất cả giá trị từng được viết trong phương thức.

## 3. Cụ thể hơn: trạng thái ở từng điểm chương trình

Một cách hình thức, ta ký hiệu:

```text
State[p] = thông tin trừu tượng tại điểm chương trình p
```

Với biến `x` và một miền hằng:

```text
State[before assignment](x) = UNKNOWN
State[after x = 3](x)       = CONST(3)
State[after x = 7](x)       = CONST(7)
```

Thông tin **nhạy theo thứ tự lệnh** vì nó gắn với **vị trí** `p`. Trong cách tiếp cận không nhạy theo luồng, cùng phạm vi có thể sử dụng một trạng thái tổng hợp:

```text
PossibleValues(x) = {3, 7}
```

Trạng thái này vẫn có ích cho những câu hỏi như “x từng có thể mang giá trị âm không?” hoặc “biến nào có thể trỏ tới những đối tượng nào?”, nhưng không tự trả lời “giá trị `x` chắc chắn bằng gì **ngay trước lệnh này**?”.

### 3.1. “Flow” là luồng điều khiển, không phải chỉ luồng dữ liệu

Từ *flow* trong **flow sensitivity** chỉ việc tôn trọng **luồng điều khiển và thứ tự lệnh** của chương trình. Nó không phải đồng nghĩa với “có data-flow graph” hoặc “phân tích có đọc biến”.

Một bộ phân tích có thể dùng luồng dữ liệu nhưng **flow-insensitive** nếu các phép gán được thu thập và giải ràng buộc không phân biệt thứ tự. Ngược lại, phân tích flow-sensitive thường chạy trên CFG hoặc một biểu diễn tương đương để biết **những đường lệnh nào có thể dẫn tới một điểm**.

### 3.2. Tính an toàn và độ chính xác

Đối với một **may-analysis** cố gắng bao phủ những gì có thể xảy ra:

- **Flow-insensitive** thường giữ nhiều khả năng hơn cần thiết tại một vị trí → dễ xuất hiện *false positive*.
- **Flow-sensitive** có thể loại những định nghĩa đã bị ghi đè, giảm cảnh báo dư.
- **Cả hai vẫn có thể là xấp xỉ an toàn** nếu hàm truyền, hợp trạng thái và mô hình chương trình bảo toàn mọi hành vi thực liên quan.

Không nên nói “flow-insensitive luôn sai” hay “flow-sensitive tự động không còn false positive”. Độ tin cậy còn phụ thuộc miền trừu tượng, sự phụ thuộc giữa các nhánh, lời gọi thư viện, heap, ngoại lệ và phạm vi quét.

## 4. CFG là nền tảng để theo dõi thứ tự lệnh

Xét một phép tính có nhánh:

```java
static int compute(boolean discount) {
    int fee = 10;

    if (discount) {
        fee = 3;
    }

    int result = fee * 2;
    return result;
}
```

Đồ thị luồng điều khiển (CFG) rút gọn:

```mermaid
flowchart TD
    E["E: fee = 10"] --> C{"C: discount?"}
    C -->|true| T["T: fee = 3"]
    C -->|false| J["J: hợp luồng"]
    T --> J
    J --> R["R: result = fee * 2; return"]
```

Tại điểm `J`, có hai nguồn thông tin:

- Nhánh `discount == false`: không gán lại, nên `fee = 10`.
- Nhánh `discount == true`: gán `fee = 3`.

Nếu dùng miền tập giá trị, `fee ∈ {3,10}`, nên `result ∈ {6,20}`. Nếu dùng miền lan truyền hằng chỉ giữ được **một hằng duy nhất**, `fee` trở thành `UNKNOWN` ở `J`, mặc dù có đúng hai giá trị thực khả dĩ.

**Lưu ý:** Flow-sensitive không có nghĩa mỗi điểm luôn giữ chính xác **một** giá trị. Nó có thể cần **hợp trạng thái từ nhiều nhánh** để không bỏ sót khả năng.

### 4.1. Nhánh không đi qua phép gán

Đường `false` đi từ `C` thẳng tới `J`, vì vậy định nghĩa `fee = 10` **vẫn đạt tới** `J` trên đường đó. Một sơ đồ hay thuật toán sai nếu mặc định cả hai nhánh đều đi qua `fee = 3` sẽ đưa ra kết luận `fee = 3` luôn đúng — và có thể che một lỗi.

### 4.2. Đường trả về và ngoại lệ

CFG đầy đủ còn phải biểu diễn `return`, `throw`, `break`, `continue`, `try`/`catch`/`finally` và những lời gọi có thể ném ngoại lệ. Nếu một nhánh `return` trước điểm `J`, thông tin từ nhánh đó **không** được hợp vào `J` theo luồng bình thường. Nếu có ngoại lệ và handler, trạng thái có thể chảy theo các cạnh bất thường tương ứng.

## 5. Phương trình luồng dữ liệu của phân tích flow-sensitive

Trong cách trình bày theo basic block, mỗi khối `B` thường có:

- `IN[B]`: trạng thái trừu tượng **ngay trước** block.
- `OUT[B]`: trạng thái trừu tượng **sau khi** block hoàn tất bình thường.
- `TRANSFER_B`: tác động của các lệnh trong block lên trạng thái.
- `JOIN`: cách gộp thông tin từ các tiền nhiệm của `B`.

Đối với phân tích tiến (*forward analysis*):

```text
IN[B]  = JOIN(OUT[P] của những tiền nhiệm P đi vào B)
OUT[B] = TRANSFER_B(IN[B])
```

Thông tin ở **entry** do các tham số, hợp đồng, môi trường hoặc giá trị khởi tạo cung cấp. Khi có điều kiện nhánh, các phiên bản chính xác hơn sử dụng **trạng thái đã lọc trên cạnh** rồi mới `JOIN` ở đích.

### 5.1. Ví dụ hàm truyền theo thứ tự câu lệnh

```java
int x = 2;
int y = x + 5;
x = 8;
int z = y + x;
```

Giả sử miền lan truyền hằng có khả năng tính toán các biểu thức đơn giản:

| Sau lệnh | `x` | `y` | `z` |
| --- | --- | --- | --- |
| `x = 2` | `2` | — | — |
| `y = x + 5` | `2` | `7` | — |
| `x = 8` | `8` | `7` | — |
| `z = y + x` | `8` | `7` | `15` |

Việc thay đổi `x` **không làm `y` đổi từ 7 thành 13** vì `y` đã được tính từ giá trị `x` trước đó. Đây là thứ tự lệnh ở mức biểu thức và phép gán, không chỉ cấu trúc của một biến.

### 5.2. GEN/KILL trong reaching definitions

Một phép phân tích điển hình là **reaching definitions**: ở điểm `p`, những lệnh gán nào **có thể** tạo giá trị đang được dùng?

Với một block `B`, công thức phổ biến:

```text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
```

Trong đó:

- `GEN[B]` gồm các định nghĩa được tạo trong `B` và còn có thể đạt tới cuối block.
- `KILL[B]` gồm các định nghĩa cũ bị ghi đè.
- `IN[B]` là phép hợp tập `OUT` từ các tiền nhiệm, vì đây là câu hỏi **có thể** xảy ra.

Ví dụ:

```java
int value = 1;      // d1
value = 4;          // d2
consume(value);     // use
```

Đến `consume(value)`, định nghĩa `d2` đạt tới `use`; định nghĩa `d1` đã bị `d2` **kill** trên mọi đường trong đoạn mã này. Không thể nói một cách chính xác rằng `use` có thể nhận `1` chỉ vì `1` từng được gán.

Trong Java có alias/heap, “kill” cần mô hình chính xác hơn: ghi vào `a.field` có thể ảnh hưởng `b.field` nếu `a` và `b` cùng trỏ một đối tượng; không thể áp dụng quy tắc local đơn giản cho mọi lệnh ghi field.

### 5.3. May-analysis và must-analysis dùng phép hợp khác nhau

Với **reaching definitions**, ta hỏi định nghĩa nào **có thể** tới một điểm: thường dùng phép **hợp**.

Với một bài toán **must-analysis**, chẳng hạn “biểu thức đã được tính trên **mọi** đường tới điểm này chưa?”, phép hợp các đường có thể dùng **giao**. Lựa chọn phụ thuộc **thứ tự thông tin và bài toán**; không phải mọi phân tích flow-sensitive đều dùng phép hợp tập.

## 6. Ví dụ về nullness: trước và sau guard

Xét:

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Tại đầu phương thức, nếu không có ràng buộc nào, `input` có thể là `NULL` hoặc `NONNULL`. Đường `input == null` trả về ngay; đường còn lại đến `input.length()` với thông tin `input != null`.

```mermaid
flowchart TD
    E["Entry: input = MAYBE_NULL"] --> C{"input == null?"}
    C -->|true: NULL| T["return 0"]
    C -->|false: NONNULL| F["input.length()"]
    F --> R["return length"]
```

Một phân tích nhạy theo CFG và **lọc điều kiện trên cạnh** có thể chứng minh không có null dereference trên đường tới `length()`.

Tuy nhiên, **độ nhạy theo thứ tự lệnh** và **khả năng lọc theo điều kiện** là hai tính năng có liên hệ, không hoàn toàn đồng nhất. Có analyzer giữ trạng thái tại từng điểm nhưng lọc guard yếu, hoặc không mô hình đầy đủ điều kiện, nên vẫn cảnh báo tại lệnh an toàn.

### 6.1. Phép gán có thể sửa một trạng thái nguy hiểm

```java
static int safeAfterAssignment(String input) {
    String value = input;   // MAYBE_NULL
    value = "ready";        // NONNULL
    return value.length();  // an toàn về null
}
```

Việc theo dõi **trước/sau phép gán lại** cho biết `value` khác null tại `length()`. Một phân tích flow-insensitive chỉ lưu tổng hợp `value ∈ {NULL, NONNULL}` có thể bỏ qua sự bảo đảm này.

### 6.2. Không phải guard nào cũng giữ giá trị ổn định

```java
static int unsafeField(Holder holder) {
    if (holder.value != null) {
        externalMutation(holder);
        return holder.value.length();
    }
    return 0;
}
```

Với:

```java
final class Holder {
    String value;
}
```

Nếu `externalMutation(holder)` có thể đặt `holder.value = null`, điều kiện ở trước **không đủ bảo đảm** cho lần đọc field ở sau. Một phân tích flow-sensitive an toàn phải xét **side effect và alias**, không được giữ thông tin `NONNULL` vô thời hạn qua lời gọi có thể thay đổi field.

Với mã đa luồng, giá trị field còn có thể thay đổi do luồng khác theo các quy tắc đồng bộ/bộ nhớ Java; phân tích tuần tự đơn thuần thường phải nêu rõ giả định về concurrency.

## 7. Ví dụ về taint: dữ liệu không tin cậy bị ghi đè

Giả sử một phương thức nhận tham số người dùng:

```java
static void query(
        java.sql.Statement statement,
        String untrustedSql) throws java.sql.SQLException {

    String sql = untrustedSql;              // có thể TAINTED
    sql = "SELECT id FROM public_items";    // hằng cố định

    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Xử lý các dòng kết quả.
        }
    }
}
```

Ở lần gán đầu tiên, `sql` phụ thuộc dữ liệu không tin cậy. Ở lần gán thứ hai, nội dung cũ **bị ghi đè** bằng câu SQL cố định. Tại `executeQuery(sql)`, dữ liệu `untrustedSql` **không còn đi qua biến `sql` đến đối số sink này** theo đoạn mã đã cho.

Một **taint analysis flow-sensitive** có thể cho:

```text
Sau sql = untrustedSql:                  TAINTED
Sau sql = "SELECT id FROM public_items": CLEAN (đối với nguồn taint đang xét)
Tại executeQuery(sql):                  CLEAN
```

Một phép phân tích flow-insensitive có thể gộp `TAINTED` và `CLEAN` rồi báo cảnh báo SQL injection dư, nếu nó không biết phép gán sạch xảy ra **sau** phép gán nhiễm.

**Giới hạn quan trọng:** Kết luận `CLEAN` ở đây **chỉ nói** rằng đối số truy vấn không còn phụ thuộc vào `untrustedSql`; nó không tự chứng minh quyền truy cập dữ liệu, cấu hình database hoặc toàn bộ logic ứng dụng an toàn. Với SQL có giá trị động, cách sửa phù hợp thường là **tham số hóa bằng `PreparedStatement`**, thay vì tự ghép chuỗi.

### 7.1. Đảo thứ tự sẽ tạo nguy cơ thật

```java
String sql = "SELECT id FROM public_items";
sql = untrustedSql;
statement.executeQuery(sql);
```

Bây giờ sink có thể nhận chính chuỗi không tin cậy. Nếu chỉ nhìn tập các phép gán `{constant, untrusted}` mà không xét thứ tự, ta không phân biệt được hai tình huống dù rủi ro hoàn toàn khác nhau.

### 7.2. Taint qua chuỗi lời gọi

Trong phân tích liên phương thức:

```text
HTTP input → controller → service → formatter → repository → SQL sink
```

Độ nhạy theo luồng tại từng phương thức phải được kết hợp với **call graph**, quan hệ truyền đối số–kết quả, tác dụng phụ và các summary thư viện. Flow sensitivity trong một phương thức **không tự động** có nghĩa công cụ nhìn thấy toàn bộ đường liên phương thức.

## 8. Ví dụ về typestate: mở, đóng, sử dụng tài nguyên

Trạng thái tài nguyên phụ thuộc mạnh vào thứ tự lệnh:

```java
static int wrongOrder(java.io.InputStream input)
        throws java.io.IOException {
    input.close();
    return input.read();
}
```

Một mô hình typestate đơn giản có thể xét:

```text
Trước close():      trạng thái có thể OPEN / CLOSED / UNKNOWN
Sau close():        CLOSED (theo hợp đồng được mô hình hóa)
Tại read():         thao tác đọc trên trạng thái CLOSED
```

Nhiều implementation `InputStream` sẽ ném `IOException` khi đọc sau khi đóng, nhưng **không nên phát biểu mọi subclass của `InputStream` luôn có cùng hành vi**: tác dụng cụ thể của `close()` và `read()` phụ thuộc implementation và hợp đồng. Một rule phải mô hình đúng lớp/API cụ thể trước khi kết luận đây là lỗi chắc chắn.

Đoạn dùng tài nguyên điển hình:

```java
static int firstByte(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
                 java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

`try-with-resources` bảo đảm logic đóng tài nguyên được thực hiện khi rời khối theo quy tắc Java, kể cả khi `return` hoặc ném ngoại lệ. Một CFG/typestate analyzer flow-sensitive cần xét đúng thứ tự **mở → đọc → đóng** và các cạnh ngoại lệ/cleanup.

### 8.1. Flow-sensitive không đủ nếu không biết ai sở hữu tài nguyên

Nếu phương thức thư viện nhận `InputStream` rồi có thể tự đóng nó, caller có thể không biết trạng thái sau lời gọi. Cần kết hợp **ownership**, **method summary** và hiệu ứng heap. Chỉ xét thứ tự lệnh trong mã nguồn hiện diện không đủ kết luận.

## 9. Flow sensitivity và vòng lặp

Vòng lặp khiến cùng một lệnh được thực hiện nhiều lần. Flow-sensitive analysis phải hợp:

1. Trạng thái từ **trước vòng lặp** đi vào header.
2. Trạng thái từ **các lượt lặp trước** đi ngược qua back edge.

Ví dụ:

```java
static int lastOrDefault(int[] values) {
    int last = -1;
    for (int value : values) {
        last = value;
    }
    return last;
}
```

Nếu `values` là mảng rỗng, `last = -1`; nếu có phần tử, `last` là phần tử cuối. Một analyzer flow-sensitive vẫn cần giữ cả hai khả năng khi **chưa biết độ dài và nội dung mảng**.

### 9.1. Điểm cố định cho chu trình

Giả sử phân tích reaching definitions của `last`:

```text
d0: last = -1  (trước vòng lặp)
d1: last = value  (trong vòng lặp)
```

Ở đầu vòng lặp, `d0` có thể đạt tới ở lần đầu, còn `d1` có thể đạt tới sau một lượt. Tại điểm `return`, tùy số lần lặp, định nghĩa đạt tới là `d0` hoặc `d1`.

Trong CFG, các phương trình thường được lặp bằng **worklist** đến **điểm cố định**:

```text
Khởi tạo trạng thái ở entry.
Đưa block bị ảnh hưởng vào worklist.

Trong khi worklist chưa rỗng:
    lấy block B
    tính IN[B] từ các tiền nhiệm
    tính OUT[B] theo các lệnh trong B
    nếu trạng thái thay đổi:
        cập nhật và xét lại các block kế tiếp
```

Trong miền hữu hạn với phép truyền và cập nhật đơn điệu thích hợp, chuỗi trạng thái sẽ ổn định. Với miền giá trị vô hạn hoặc khoảng có chuỗi tăng dài, analyzer có thể dùng **widening** hoặc kỹ thuật hội tụ khác. **Solver hội tụ** không đồng nghĩa chương trình Java chắc chắn kết thúc.

### 9.2. Back edge, break và continue

Với `for`, `continue` đưa điều khiển tới **bước cập nhật** rồi mới kiểm tra điều kiện; `break` đi tới điểm sau vòng lặp, bỏ qua bước cập nhật của lượt đó. Hai cạnh mang trạng thái khác nhau tới những điểm khác nhau trên CFG.

Một analyzer chỉ xử lý luồng tuần tự mà bỏ nhánh `break` hoặc `continue` có thể mất những đường hợp lệ và suy sai giá trị tại `return`.

## 10. So sánh với path sensitivity

**Flow sensitivity** hỏi: “Trạng thái ở **vị trí này** khác trạng thái ở **vị trí khác** thế nào?” 

**Path sensitivity** hỏi: “Những điều kiện nào phải **đồng thời đúng trên cùng một đường thực thi** để tới vị trí này?”

Hai tính năng bổ sung cho nhau, nhưng không đồng nhất.

### 10.1. Ví dụ mất tương quan tại điểm hợp

```java
static boolean impossiblePair(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }
    return x == 1 && y == 1;
}
```

Kết quả thực **luôn là `false`**: không có đường đi nào đồng thời gán `x = 1` và `y = 1`.

Một phân tích **flow-sensitive nhưng path-insensitive** dùng miền giá trị riêng cho từng biến có thể hợp tại điểm `return` thành:

```text
x ∈ {0, 1}
y ∈ {0, 1}
```

Nếu không giữ quan hệ giữa `x` và `y`, phép phân tích có thể tạo tổ hợp giả `(1,1)` và **không chứng minh được `return` luôn false**. Một phân tích path-sensitive, hoặc miền quan hệ giữ cặp:

```text
(x, y) ∈ {(1,0), (0,1)}
```

có thể loại tổ hợp không khả thi.

**Kết luận:** Phân biệt trạng thái giữa các điểm **không tự bảo đảm** giữ tương quan giữa biến trên các nhánh sau khi hợp luồng.

### 10.2. Flow sensitivity cũng khác context sensitivity

Với:

```java
static String identity(String value) {
    return value;
}
```

Nếu một caller truyền chuỗi khác null, caller khác truyền `null`, một phân tích liên phương thức **context-insensitive** có thể gộp đầu vào của `identity` thành `MAYBE_NULL`. **Context-sensitive** có thể phân biệt hai lời gọi.

Điều này khác với flow sensitivity: một analyzer có thể nhạy theo thứ tự lệnh **bên trong `identity`** nhưng vẫn không phân biệt các ngữ cảnh caller.

## 11. Một số chiều độ nhạy thường bị nhầm

| Khía cạnh | Phân biệt điều gì? | Ví dụ |
| --- | --- | --- |
| **Flow sensitivity** | Trạng thái ở các điểm trong thứ tự điều khiển | `x = 0; x = 5;` tại phép chia chỉ còn `5` |
| **Path sensitivity** | Các điều kiện và quan hệ trên từng đường | `x=1` đi cùng `y=0`, không ghép thành `(1,1)` |
| **Context sensitivity** | Một callee được gọi từ các call site/ngữ cảnh khác nhau | Hai caller truyền tham số có nullness khác nhau |
| **Field sensitivity** | Các trường khác nhau của đối tượng | `user.name` khác `user.token` |
| **Object sensitivity / heap sensitivity** | Các đối tượng/heap location khác nhau | Hai `User` không bị gộp nhầm |
| **Exception sensitivity / awareness** | Trạng thái theo đường thoát bình thường và bất thường | `close()` trong `finally` |

Các công cụ có thể kết hợp một số chiều nhưng không phải tất cả. Tăng độ chính xác thường làm tăng số trạng thái, bộ nhớ và thời gian.

### 11.1. Flow-sensitive và flow-insensitive có thể cùng tồn tại

Một bộ phân tích có thể dùng **points-to analysis flow-insensitive** để tìm tập đối tượng có thể nhận, sau đó dùng **nullness/typestate flow-sensitive** trên CFG để kiểm tra rule cụ thể. Do đó, gọi một công cụ là “flow-sensitive” cho **toàn bộ tính năng** mà không xét từng rule hoặc từng giai đoạn có thể gây hiểu lầm.

## 12. SSA giúp biểu diễn thứ tự định nghĩa–sử dụng

Một biểu diễn trung gian phổ biến là **Static Single Assignment (SSA)**: mỗi biến phiên bản trong IR được định nghĩa đúng một lần.

Mã:

```java
int a = 3;
a = a + 2;
int b = a * 4;
```

có thể biểu diễn khái niệm như:

```text
a_1 = 3
a_2 = a_1 + 2
b_1 = a_2 * 4
```

Ở đây `b_1 = 20`, không có sự mơ hồ `a` phiên bản nào đến phép nhân. Với nhánh:

```java
int x;
if (flag) {
    x = 1;
} else {
    x = 2;
}
use(x);
```

SSA có thể dùng:

```text
if flag:
    x_1 = 1
else:
    x_2 = 2
x_3 = phi(x_1, x_2)
use(x_3)
```

`phi` (`φ`) là phép chọn giá trị theo **cạnh tiền nhiệm đi vào điểm hợp** trong IR, không phải lời gọi Java được thực thi. SSA thường làm luồng **def-use** rõ hơn; tuy nhiên, **dùng SSA không tự động khiến toàn bộ analyzer path-sensitive hoặc flow-sensitive cho heap**.

### 12.1. Source và bytecode

Trình phân tích nguồn có thể bắt đầu từ AST rồi tạo IR/CFG. Trình phân tích bytecode có thể chuyển các lệnh `.class` (gán qua local slot, operand stack, nhánh và lời gọi) thành một IR dạng SSA hoặc dạng khác.

Phép biên dịch có thể thay đổi cấu trúc block, tạo mã hỗ trợ lambda/switch và ảnh hưởng vị trí hiển thị cảnh báo. Tuy vậy, quan hệ **“định nghĩa nào đạt tới phép sử dụng nào”** vẫn là nội dung mà phân tích cần bảo toàn theo ngữ nghĩa Java.

## 13. Trường hợp khó: alias, heap, lời gọi và đồng thời

### 13.1. Alias làm phép ghi ảnh hưởng nhiều tên

```java
final class Box {
    int number;
}

static int afterMutation(Box a, Box b) {
    a.number = 0;
    b.number = 7;
    return a.number;
}
```

Nếu `a == b`, giá trị trả về là `7`; nếu `a != b`, kết quả là `0`. Một analyzer flow-sensitive vẫn cần **points-to/alias analysis** để biết `b.number = 7` có thể ghi đè lên dữ liệu nhìn qua `a.number` hay không.

Với field/array, một phân tích đơn giản giữ lại `a.number = 0` sau mọi lời gọi hoặc mọi phép ghi qua alias sẽ không an toàn.

### 13.2. Lời gọi thư viện opaque

```java
String name = "ready";
externalService.updateState();
use(name);
```

Nếu `name` là local tham chiếu không bị gán lại, lời gọi `updateState` không thể **gán lại chính biến local** của caller bằng cơ chế gọi phương thức Java thông thường. Nhưng thư viện có thể thay đổi **đối tượng mutable mà một biến khác trỏ tới**, trạng thái static, hoặc dữ liệu mà một lời gọi sau đọc.

Điều quan trọng là không havoc một cách vô tội vạ **mọi local immutable**, nhưng cũng không giả định mọi trạng thái heap đều giữ nguyên khi không thấy thân callee. Method summary cần mô hình đúng **đối tượng bị ảnh hưởng**, tác dụng phụ và ngoại lệ.

### 13.3. Đồng thời và memory model

Giữa kiểm tra một field và lần sử dụng kế tiếp, luồng khác có thể thay đổi field nếu chương trình có chia sẻ dữ liệu. Phân tích flow-sensitive **trong một luồng** không tự động chứng minh bất biến giữa các luồng.

Khi review warning, phải phân biệt:

- Giả định phân tích **tuần tự/một luồng**.
- Chương trình thực sự **có đồng thời** và có hay không các ràng buộc đồng bộ/happens-before.
- Liệu analyzer có mô hình hiệu ứng bất đồng bộ hoặc chỉ xét đường gọi trực tiếp.

## 14. Chi phí và lựa chọn đánh đổi

| Tiêu chí | Flow-insensitive | Flow-sensitive |
| --- | --- | --- |
| **Thông tin lưu trữ** | Thường một trạng thái tổng hợp cho phạm vi đang xét | Thông tin ở nhiều điểm hoặc basic block |
| **Thứ tự phép gán** | Thường không phân biệt trước/sau | Phân biệt các định nghĩa bị ghi đè |
| **Nhánh, vòng lặp** | Thường ít chi tiết hơn | Dùng CFG, join và điểm cố định |
| **Độ chính xác tại use** | Có thể chứa giá trị từ lệnh trước/sau không liên quan | Thường loại được giá trị không thể tới vị trí này |
| **Chi phí** | Thường thấp hơn | Thường tăng thời gian/bộ nhớ, nhất là với heap/liên thủ tục |
| **Ứng dụng điển hình** | Xấp xỉ nhanh tập đối tượng, tiền xử lý | Nullness, taint, typestate, nhiều rule cần đường đi |

Không phải một cách tiếp cận luôn tối ưu. Trong dự án lớn, lựa chọn thích hợp phụ thuộc **quy mô codebase, câu hỏi kiểm tra, yêu cầu CI, ngân sách và mức false positive chấp nhận được**.

### 14.1. Độ chính xác cao hơn vẫn có giới hạn

Flow-sensitive không có nghĩa solver chứng minh được mọi đường khả thi. Các giới hạn còn lại có thể bao gồm:

- **Path explosion** khi giữ nhiều nhánh và đường thực thi.
- **Gộp trạng thái** làm mất quan hệ giữa biến.
- **Độ sâu phân tích liên phương thức** và thư viện thiếu implementation.
- **Hạn chế miền trừu tượng**: dấu, hằng, khoảng và taint giữ thông tin khác nhau.
- **Điều kiện hội tụ và widening** trong vòng lặp có thể nới trạng thái quá rộng.
- **Ngữ nghĩa Java**: overflow `int`/`long`, exception, reflection, proxy, native code và concurrency.

Vì thế, cảnh báo hợp lý cần đi kèm bằng chứng, giả định và giới hạn công cụ chứ không chỉ một nhãn “flow-sensitive”.

## 15. Đọc cảnh báo và kiểm chứng trong IDE, build, CI

Giả sử một báo cáo minh họa:

```text
Rule: possible-null-dereference
Method: ReportService.render
Location: call to value.length()
Abstract value: MAYBE_NULL
Analysis: flow-sensitive, path-insensitive
Library models: partially available
```

Để kiểm tra:

1. **Xác định điểm đang báo:** giá trị của `value` **ngay trước `length()`** là gì? Đừng chỉ xem các lần gán ở đầu file.
2. **Truy ngược định nghĩa:** có phép gán `NONNULL` trên **mọi đường** tới use không? Có đường `return` hoặc ngoại lệ khiến một phép gán không chạy?
3. **Xem điểm hợp:** hai nhánh có gán khác nhau không? Kết quả `MAYBE_NULL` có phải do gộp những đường mà thực tế không thể cùng xảy ra?
4. **Kiểm tra lời gọi:** giá trị có thể bị đổi qua alias, field, callback hoặc thư viện thiếu model không?
5. **Đối chiếu loại phân tích:** rule có thực sự theo dõi CFG, lọc điều kiện nhánh, phân biệt call context và xử lý ngoại lệ không?
6. **Kiểm tra phạm vi chạy:** source/bytecode, classpath, phiên bản JDK, rule profile, module được quét và trạng thái CI có đúng không?
7. **Xác minh rồi sửa:** dùng test cho đầu vào gây lỗi, sửa guard hoặc hợp đồng API; nếu cảnh báo dư, ghi rõ bằng chứng trước khi suppression.

**False positive** có thể đến từ một mô hình quá rộng (gộp các giá trị không thể tới use hoặc mất quan hệ đường đi). **False negative** có thể đến từ mô hình không an toàn, alias không được xử lý, lời gọi bị bỏ sót, nhánh ngoại lệ không được xét hoặc phần mã không được quét.

Thông báo **0 cảnh báo** không chứng minh chương trình Java không còn lỗi. Cần xác nhận job hoàn thành thật, rule đang bật, phạm vi quét đủ và kết quả không bị lọc hoặc baseline che khuất.

## 16. Thực hành tự kiểm tra

### Bài A — Thứ tự gán và phép chia

```java
static int a() {
    int d = 0;
    d = 4;
    return 20 / d;
}

static int b() {
    int d = 4;
    d = 0;
    return 20 / d;
}
```

**Câu hỏi:** Một phân tích flow-sensitive suy ra gì về `d` tại hai phép chia? Vì sao tổng hợp `{0,4}` không phân biệt tốt hai phương thức?

**Đáp án:** Với `a`, `d = 4` tại phép chia và kết quả là `5`. Với `b`, `d = 0` tại phép chia nên ném `ArithmeticException`. Miền không xét thứ tự có thể lưu `{0,4}` cho cả hai và không nhận ra khác biệt.

### Bài B — Điểm hợp CFG

```java
static int c(boolean flag) {
    int x = 9;
    if (flag) {
        x = 2;
    }
    return x;
}
```

**Câu hỏi:** Những định nghĩa nào của `x` có thể đạt tới `return`? Giá trị trả về thuộc tập nào?

**Đáp án:** Đường `flag=false` giữ `x=9`; đường `flag=true` ghi đè bằng `x=2`. Cả hai định nghĩa có thể đạt tới `return` theo những đường khác nhau, nên giá trị thuộc **`{2,9}`**.

### Bài C — Flow-sensitive nhưng chưa path-sensitive

```java
static boolean d(boolean flag) {
    int left;
    int right;
    if (flag) {
        left = 1;
        right = 0;
    } else {
        left = 0;
        right = 1;
    }
    return left == 1 && right == 1;
}
```

**Câu hỏi:** Phép gộp tập giá trị riêng từng biến ở `return` tạo khả năng dư nào? Phân tích giữ tương quan cần giữ tập cặp nào?

**Đáp án:** Nếu lưu riêng, `left ∈ {0,1}`, `right ∈ {0,1}`; có thể xuất hiện tổ hợp giả `(1,1)`. Trạng thái giữ quan hệ chỉ gồm **`(1,0)` và `(0,1)`**, nên kết quả trả về chắc chắn `false`.

### Bài D — Lời gọi thay đổi heap

```java
final class Cell {
    String text;
}

static int e(Cell a, Cell b) {
    a.text = "ok";
    b.text = null;
    return a.text.length();
}
```

**Câu hỏi:** Chỉ dựa vào thứ tự gán có đủ chứng minh `a.text` khác null tại `length()` không?

**Đáp án:** **Không**. Nếu `a == b`, phép gán `b.text = null` cũng thay đổi `a.text`, gây NPE. Nếu hai đối tượng khác nhau, `a.text` vẫn là `"ok"`. Cần alias/points-to analysis kết hợp flow sensitivity.

### Bài E — Taint trước và sau phép gán lại

```java
String sql = userInput;
sql = "SELECT id FROM accounts";
statement.executeQuery(sql);
```

**Câu hỏi:** Có đường dữ liệu từ `userInput` đến đối số của `executeQuery` theo đoạn mã này không? Nếu đảo hai phép gán thì sao?

**Đáp án:** Không, sau khi gán lại bằng hằng, đối số sink không còn phụ thuộc `userInput`. Nếu đảo thứ tự và phép gán `sql = userInput` xảy ra cuối cùng, đầu vào không tin cậy có thể tới sink. Kết luận chỉ xét đường dữ liệu cụ thể, không chứng minh toàn bộ hệ thống không có lỗ hổng.

### Bài F — Vòng lặp

```java
static int f(int[] values) {
    int x = 0;
    for (int value : values) {
        x = value;
    }
    return x;
}
```

**Câu hỏi:** Nếu `values` là mảng rỗng hoặc có một phần tử, các kết quả nào có thể xảy ra? Vì sao solver cần xét cả đường không lặp?

**Đáp án:** Mảng rỗng trả `0`; mảng có một phần tử trả chính phần tử đó. Với độ dài bất kỳ, kết quả là `0` nếu rỗng, hoặc phần tử cuối nếu không rỗng. Đường thoát trước lượt lặp đầu tiên vẫn tới `return`, vì thế không được coi `x` luôn đã bị gán trong thân.

### Bài G — Chọn chiều độ nhạy

Một dự án có hai caller cùng gọi `parse(String)`. Caller thứ nhất luôn truyền giá trị khác null; caller thứ hai có thể truyền null. Trong thân `parse`, có nhiều phép gán lại và guard.

**Câu hỏi:** Cần chiều độ nhạy nào để (a) phân biệt trạng thái trước/sau gán, (b) phân biệt đầu vào hai caller, (c) giữ các điều kiện tương quan sau nhánh?

**Đáp án:** (a) **flow sensitivity**, (b) **context sensitivity**, (c) **path sensitivity** hoặc miền quan hệ thích hợp. Những chiều này hỗ trợ nhau nhưng không thay thế nhau.

## 17. Ghi nhớ

- **Flow sensitivity** phân biệt trạng thái **tại từng điểm trong luồng điều khiển**, nên nhận ra phép gán sau có thể ghi đè giá trị cũ trước một use.
- **Flow-insensitive** thường lưu thông tin tổng hợp theo phạm vi, có thể rẻ hơn nhưng dễ giữ những giá trị không thể tới đúng vị trí đang xét.
- Trên **CFG**, `IN[B]` hợp thông tin từ các tiền nhiệm và `OUT[B]` được tính qua **hàm truyền**; vòng lặp đòi lặp tới **điểm cố định**.
- **Flow-sensitive không đồng nghĩa path-sensitive**: giữ trạng thái ở các điểm khác nhau chưa bảo đảm giữ tương quan giữa các nhánh hoặc các biến.
- **Alias/heap, side effect, call graph, ngoại lệ và concurrency** vẫn quyết định tính đúng đắn của phân tích Java, ngay cả khi đã nhạy theo luồng.
- Trong **nullness, taint, typestate và chia cho 0**, thứ tự gán/kiểm tra có thể là yếu tố quyết định cảnh báo có căn cứ hay không.
- Khi đọc kết quả trong **IDE, build và CI**, luôn hỏi **trạng thái tại đúng lệnh**, những đường đi có thể tới lệnh đó, giả định của rule và phạm vi phân tích; **không có cảnh báo** không có nghĩa đã chứng minh không có lỗi.
