# Biểu diễn trung gian (IR) và mục đích chuẩn hóa thao tác

Trong phân tích tĩnh Java, công cụ không nhất thiết suy luận trực tiếp trên từng ký tự của mã nguồn. Thay vào đó, nó thường chuyển mã nguồn hoặc bytecode sang một **biểu diễn trung gian** (*Intermediate Representation*, viết tắt là **IR**) để làm rõ các thao tác, giá trị và đường thực thi mà luật kiểm tra cần quan sát.

IR là một phần quan trọng của chương **Biểu diễn chương trình**: nó giải thích cầu nối giữa cú pháp Java mà lập trình viên viết và những mô hình như đồ thị luồng điều khiển (CFG), phân tích luồng dữ liệu, diễn giải trừu tượng hoặc phát hiện dữ liệu không tin cậy (*taint analysis*). Bài này tập trung vào lý do phải **chuẩn hóa thao tác** và cách đọc những dạng IR phổ biến; không yêu cầu bạn xây dựng compiler hoàn chỉnh.

Sau bài này, bạn có thể:

- Giải thích IR là gì, vì sao AST và bytecode chưa phải lúc nào cũng thuận tiện cho mọi luật phân tích tĩnh.
- Đọc biểu diễn dạng **ba địa chỉ** (*three-address code*), **khối cơ bản** (*basic block*) và **SSA** (*Static Single Assignment*).
- Chuyển một đoạn Java có nhánh thành các thao tác đơn giản và hiểu vai trò của nút `φ` (*phi*).
- Nhận biết những ngữ nghĩa phải giữ khi chuẩn hóa: thứ tự đánh giá, hiệu ứng phụ, nhánh ngắn mạch, ngoại lệ và kiểu số.
- Hiểu IR giúp công cụ tìm lỗi, kiểm tra hợp đồng API và báo cảnh báo về đúng dòng nguồn như thế nào.

## 1. IR là gì và nằm ở đâu trong quá trình phân tích?

**IR là cấu trúc dữ liệu mô tả chương trình ở dạng phù hợp cho một hoặc nhiều bước xử lý tiếp theo.** Nó có thể là danh sách lệnh đơn giản, đồ thị các khối, cấu trúc mang thông tin kiểu hoặc một dạng gán đơn tĩnh. Không có một định dạng IR duy nhất áp dụng cho mọi compiler hay static analyzer.

Một quy trình điển hình khi phân tích mã nguồn:

```mermaid
flowchart LR
    A[Mã nguồn Java] --> B[Phân tích cú pháp và kiểu]
    B --> C[AST hoặc cây đã gắn kiểu]
    C --> D[Lowering và chuẩn hóa]
    D --> E[IR và CFG]
    E --> F[Dataflow / abstract interpretation]
    F --> G[Cảnh báo và vị trí nguồn]
```

Một công cụ khác có thể bắt đầu từ bytecode:

```mermaid
flowchart LR
    A[Tệp .class / bytecode JVM] --> B[Giải mã lệnh và thông tin kiểu]
    B --> C[Dựng CFG và chuyển stack thành giá trị trung gian]
    C --> D[IR dùng để phân tích]
    D --> E[Luật phát hiện lỗi / bảo mật]
```

Hai sơ đồ là **mô hình khái quát**, không phải thứ tự bước bắt buộc cho mọi công cụ. Một số luật cú pháp chạy trực tiếp trên AST; một số phân tích bytecode trực tiếp trên lệnh JVM; một hệ thống có thể sở hữu nhiều dạng IR ở các giai đoạn khác nhau.

### So sánh các cách biểu diễn

| Biểu diễn | Thông tin nổi bật | Thuận lợi | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Mã nguồn** | Cú pháp do người viết, tên biến, comment | Dễ liên hệ ý định và dòng báo lỗi | Nhiều cách viết có thể diễn đạt cùng một hành vi |
| **AST** (*Abstract Syntax Tree*) | Cấu trúc biểu thức, câu lệnh, toán tử | Tốt cho luật cú pháp, kiểm tra kiểu, quy ước mã | Luồng nhảy, giá trị trung gian và đường ngoại lệ có thể chưa tường minh |
| **Bytecode JVM** | Lệnh chạy trên máy ảo, operand stack, local slots | Phân tích được lớp đã biên dịch, kể cả nhiều thư viện | Tên và cấu trúc nguồn có thể bị mất/biến đổi; thao tác dựa trên stack |
| **IR dạng lệnh** | Các thao tác nhỏ và biến tạm | Thuận tiện cho theo dõi giá trị, phép gán, lời gọi | Phải xác định cách biểu diễn hiệu ứng phụ và ngoại lệ |
| **CFG/SSA** | Đường điều khiển, giá trị được định nghĩa và sử dụng | Phù hợp với dataflow, suy luận theo nhánh, tối ưu hóa | Cần mô hình chính xác cho bộ nhớ, vòng lặp, alias và lời gọi |

IR không tự động “chi tiết hơn” mọi biểu diễn khác. IR được **thiết kế theo mục tiêu**: có dạng giữ gần cú pháp nguồn để báo lỗi dễ hiểu, có dạng hạ thấp về thao tác máy để phân tích luồng và có dạng dành riêng cho kiểm chứng một thuộc tính.

## 2. Tại sao phải chuẩn hóa thao tác?

Java cung cấp nhiều cấu trúc viết ngắn gọn: toán tử ba ngôi, `&&`, `||`, `++`, `+=`, biểu thức lồng nhau, lời gọi hàm trong biểu thức, vòng lặp nâng cao và `try-with-resources`. Với người đọc mã, chúng rất tiện; với một thuật toán muốn hỏi “giá trị này đến từ đâu?” hoặc “nhánh nào có thể tới lời gọi này?”, việc chuyển chúng thành một tập thao tác đơn giản giúp xử lý nhất quán hơn.

**Chuẩn hóa** (*normalization*) có thể bao gồm các bước sau:

| Cấu trúc nguồn | Dạng IR có thể dùng | Mục đích phân tích |
| --- | --- | --- |
| `result = (a + b) * c` | `t1 = a + b; t2 = t1 * c; result = t2` | Mỗi phép toán và giá trị tạm có điểm định nghĩa rõ |
| `if (condition) ... else ...` | Lệnh nhảy có điều kiện + các khối + cạnh hợp lưu | Dựng CFG và phân tích theo đường đi |
| `a != null && a.isReady()` | Kiểm tra null; chỉ gọi `isReady()` trên nhánh còn lại | Bảo toàn đánh giá ngắn mạch, suy luận nullability |
| `x = object.field` | Thao tác đọc trường có đối tượng cơ sở | Theo dõi trạng thái heap và quan hệ tham chiếu |
| `foo(bar())` | Tách các lời gọi theo thứ tự được đánh giá | Theo dõi ngoại lệ, hiệu ứng phụ và nguồn dữ liệu |
| `try`/`catch`/`finally` | Cạnh ngoại lệ và các đường điều khiển bắt buộc | Tìm đường thoát thiếu giải phóng tài nguyên |

**Quan trọng:** các dòng IR dưới đây là *giả mã giải thích*, không phải cú pháp Java có thể biên dịch hay định dạng chuẩn của một công cụ cụ thể. Việc chuyển đổi phải bảo toàn ngữ nghĩa Java ở mức cần phân tích; không được tự ý đổi thứ tự lời gọi hoặc biến nhánh ngắn mạch thành đánh giá vô điều kiện.

### 2.1. Tách biểu thức thành thao tác nhỏ

Mã Java:

```java
int total = (price + shipping) * quantity;
```

IR ba địa chỉ đơn giản:

```text
t1 = price + shipping
t2 = t1 * quantity
total = t2
```

Mỗi câu lệnh thực hiện một thao tác chính, và điểm tạo giá trị `t1`, `t2` rất rõ. Tên **three-address code** xuất phát từ dạng lệnh thường có một đích và tối đa hai toán hạng nguồn; không phải mọi lệnh IR đều bắt buộc có đúng ba địa chỉ.

Phân tích khoảng giá trị có thể truyền trạng thái qua từng lệnh: từ miền giá trị của `price` và `shipping` đến `t1`, rồi kết hợp với `quantity` để suy ra `t2`. Nếu mục tiêu là cảnh báo tràn số nguyên Java, analyzer phải dùng quy tắc phù hợp với `int` 32-bit của Java, không mặc nhiên sử dụng số nguyên toán học vô hạn.

### 2.2. Làm rõ điều kiện có đánh giá ngắn mạch

```java
static boolean eligible(Account account) {
    return account != null && account.isActive();
}
```

Với `&&`, Java chỉ đánh giá `account.isActive()` nếu `account != null` là `true`. IR dạng khối có thể biểu diễn:

```text
B0:
    t0 = (account != null)
    if t0 goto B1 else B_false

B1:
    t1 = invoke account.isActive()
    if t1 goto B_true else B_false

B_true:
    return true

B_false:
    return false
```

Nếu công cụ lại mô hình hóa như `t0 = (account != null); t1 = account.isActive(); return t0 && t1`, nó đã tự tạo đường gọi `isActive()` khi `account == null`. Phân tích sai như vậy có thể sinh **false positive** về null dereference, và quan trọng hơn là mô tả sai hành vi thực tế.

### 2.3. Làm rõ thứ tự và hiệu ứng phụ

```java
int result = nextId() + computePrice();
```

Trong Java, toán hạng được đánh giá từ trái sang phải. Nếu `nextId()` hoặc `computePrice()` thay đổi trạng thái, thứ tự đó có thể ảnh hưởng kết quả. Một biểu diễn thích hợp là:

```text
t0 = invoke nextId()
t1 = invoke computePrice()
t2 = t0 + t1
result = t2
```

Không được tự ý đổi hai lời gọi chỉ vì phép cộng hai giá trị đã tính có tính giao hoán. Tương tự, `x++` có giá trị biểu thức là **giá trị cũ** của `x` nhưng cập nhật `x` sau đó; `++x` trả giá trị mới. IR phải giữ chính xác điều này nếu được dùng để suy luận hành vi.

## 3. Ví dụ xuyên suốt: từ Java sang IR ba địa chỉ và CFG

Xét phương thức sau:

```java
static int adjustedScore(int raw) {
    int normalized;
    if (raw < 0) {
        normalized = 0;
    } else {
        normalized = raw;
    }
    return normalized * 2;
}
```

Thuật toán muốn biết `normalized` có thể mang giá trị nào tại phép nhân. Cấu trúc `if` của Java có thể được chuyển sang các **khối cơ bản**: một chuỗi lệnh không có nhánh vào giữa và không rẽ nhánh trước khi kết thúc khối.

```text
B0 (entry):
    t0 = raw < 0
    if t0 goto B1 else B2

B1 (negative):
    normalized = 0
    goto B3

B2 (nonnegative):
    normalized = raw
    goto B3

B3 (join):
    t1 = normalized * 2
    return t1
```

Đồ thị luồng điều khiển tương ứng:

```mermaid
flowchart TD
    B0["B0: raw < 0 ?"] -->|Đúng| B1["B1: normalized = 0"]
    B0 -->|Sai| B2["B2: normalized = raw"]
    B1 --> B3["B3: return normalized * 2"]
    B2 --> B3
```

**Cạnh** trong CFG biểu diễn khả năng chuyển điều khiển giữa các khối. Khối `B3` có hai tiền nhiệm (`B1` và `B2`), nên phân tích tại `B3` phải kết hợp thông tin đến từ cả hai đường đi. CFG có thể bổ sung cạnh ngoại lệ khi những thao tác trong khối có khả năng ném ngoại lệ và công cụ cần xét đến chúng.

Từ ví dụ, ta thấy IR giúp chuẩn hóa ba điều:

1. Điều kiện `raw < 0` trở thành một thao tác và một nhánh tường minh.
2. Hai phép gán `normalized` xảy ra ở **hai đường đi khác nhau**.
3. Vị trí dùng `normalized` nằm tại một điểm hợp lưu; công cụ có cơ sở để tổng hợp giá trị đến đó.

Việc biểu diễn rõ đường đi hỗ trợ phát hiện trường hợp thiếu khởi tạo trên một nhánh, đường đi không thể tới hoặc phép toán không an toàn. Với biến cục bộ Java, trình biên dịch đã thực hiện kiểm tra *definite assignment* nhất định; phân tích tĩnh mở rộng hữu ích khi dữ liệu đi qua trường, lời gọi hoặc các quan hệ phức tạp hơn.

## 4. SSA: mỗi giá trị được định nghĩa một lần

Trong dạng **Static Single Assignment (SSA)**, mỗi tên biến phiên bản hóa được gán đúng một lần trong IR. Nếu mã nguồn gán `normalized` ở cả hai nhánh, SSA tạo ra các phiên bản khác nhau và một phép hợp lưu.

```text
B0:
    raw0 = parameter(raw)
    cond0 = raw0 < 0
    if cond0 goto B1 else B2

B1:
    normalized1 = 0
    goto B3

B2:
    normalized2 = raw0
    goto B3

B3:
    normalized3 = φ(B1: normalized1, B2: normalized2)
    result0 = normalized3 * 2
    return result0
```

`φ` (*phi*) ở đầu `B3` có nghĩa: nếu điều khiển tới từ `B1`, dùng `normalized1`; nếu tới từ `B2`, dùng `normalized2`. Nó là **khái niệm hợp lưu các định nghĩa theo cạnh CFG**, không phải lời gọi hàm `phi(...)` trong mã Java. Ở một số hệ IR, các tham số khối (*block parameters*) hoặc cách đặt tên khác có thể thay thế cú pháp phi mà vẫn thể hiện cùng ý tưởng.

| Vấn đề | IR có phép gán lặp | SSA |
| --- | --- | --- |
| Phép gán trong hai nhánh | `normalized = 0` hoặc `normalized = raw` | `normalized1`, `normalized2` được định nghĩa riêng |
| Giá trị tại điểm nhập nhánh | Phải truy ngược các phép gán có thể tới được | `normalized3 = φ(...)` biểu thị các nguồn giá trị |
| Tìm nơi tạo giá trị | Có thể có nhiều câu lệnh gán cùng tên | Mỗi tên SSA có một điểm định nghĩa |
| Phù hợp | Nhiều thuật toán dữ liệu cổ điển | Dễ tạo chuỗi definition–use và tối ưu hóa/suy luận scalar |

**Phân biệt hai cách “hợp”:** `φ` trong SSA chọn *giá trị cụ thể theo nhánh tiền nhiệm*; toán tử *join* trong phân tích trừu tượng kết hợp *thông tin gần đúng* của các trạng thái. Một bộ phân tích dataflow có thể hoạt động mà không cần SSA, và có SSA cũng không tự động mang lại phân tích nullability hoặc taint.

Đặc biệt, SSA của biến cục bộ **không đồng nghĩa** toàn bộ trạng thái heap chỉ được ghi một lần. Ví dụ `order.status = "PAID"` thay đổi trạng thái đối tượng, và hai tham chiếu có thể trỏ cùng đối tượng. Phân tích thay đổi heap cần mô hình tải/lưu trường, alias và đôi khi memory SSA hoặc trạng thái bộ nhớ trừu tượng riêng.

## 5. Bytecode JVM và nhu cầu chuyển về IR dễ suy luận

Bytecode JVM hoạt động chủ yếu bằng **operand stack**: lệnh đẩy giá trị lên stack, lấy giá trị ra để tính toán, gọi phương thức hoặc trả về. Điều này thuận lợi cho máy ảo, nhưng thuật toán muốn theo dõi nguồn gốc giá trị thường thấy IR với biến tạm trực quan hơn.

Ví dụ Java:

```java
static int increment(int x) {
    return x + 1;
}
```

Bytecode mô tả ý tưởng (minh họa cho phương thức `static` với `x` nằm ở slot 0):

```text
iload_0     // Đẩy int từ local slot 0 lên operand stack
iconst_1    // Đẩy hằng 1 lên stack
iadd        // Lấy hai int trên stack, cộng theo ngữ nghĩa int của JVM
ireturn     // Trả int ở đỉnh stack
```

Một IR dạng biến tạm tương ứng:

```text
t0 = x + 1
return t0
```

Công cụ phân tích bytecode có thể dựng các quan hệ *definition–use*: `t0` được tạo từ tham số `x` và hằng `1`; lệnh `return` dùng `t0`. Với mã phức tạp, công cụ phải xử lý merge của stack tại nhánh điều khiển, bảng ngoại lệ, dispatch lời gọi và tính hợp lệ về kiểu.

**Không nên xem bytecode là bản sao nguyên vẹn của mã nguồn.** Biên dịch có thể thêm lệnh tổng hợp, chuyển biểu thức thành nhánh, áp dụng cơ chế xóa kiểu generic (*type erasure*) và hạ thấp các cấu trúc như lambda. Tên biến cục bộ hoặc thông tin dòng nguồn phụ thuộc metadata biên dịch. Do đó cảnh báo trên bytecode có thể chỉ đến vị trí khó hiểu hơn trong mã nguồn nếu thiếu thông tin ánh xạ.

Việc phân tích từ `.class` cũng không bảo đảm công cụ hiểu toàn bộ runtime: reflection, `invokedynamic`, native code, thư viện không có đủ mô hình hay nạp lớp động có thể làm suy luận liên thủ tục khó khăn.

## 6. IR phục vụ luồng dữ liệu và diễn giải trừu tượng như thế nào?

Sau khi biểu diễn chương trình bằng các khối và phép toán, bộ phân tích có thể cập nhật **trạng thái trừu tượng** tại mỗi điểm. Ví dụ, để tìm lời gọi trên giá trị có thể `null`, một miền nullability đơn giản có ba trạng thái:

| Trạng thái trừu tượng | Ý nghĩa |
| --- | --- |
| `NULL` | Giá trị chắc chắn null trên đường đang xét |
| `NON_NULL` | Giá trị chắc chắn khác null |
| `MAYBE_NULL` | Có thể null hoặc khác null, hoặc chưa biết đủ |

Xét:

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

IR dạng CFG:

```text
B0:
    c0 = text == null
    if c0 goto B_null else B_present

B_null:
    return 0

B_present:
    t0 = invoke text.length()
    return t0
```

Giả sử trước `B0`, `text` là `MAYBE_NULL`. Trên cạnh đến `B_null`, điều kiện cho phép kết luận `text == NULL`; nhánh này trả về ngay. Trên cạnh đến `B_present`, phân tích tinh chỉnh `text == NON_NULL` trước lời gọi `length()`, nên có thể kết luận tại điểm này không có dereference null nếu điều kiện được mô hình hóa đúng.

Nếu hai đường với trạng thái `NULL` và `NON_NULL` nhập lại trước một dereference, phép **join** thường cho trạng thái `MAYBE_NULL`:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
```

Đó là lý do cấu trúc CFG và thao tác điều kiện rõ ràng hỗ trợ phân tích chính xác hơn việc chỉ quét dòng có `.length()`.

Về mặt thuật toán, nhiều phân tích gán cho mỗi khối trạng thái đầu vào/đầu ra, áp dụng **hàm truyền** (*transfer function*) của các lệnh, sau đó truyền trạng thái qua cạnh CFG và lặp đến khi không còn thay đổi đáng kể (*fixed point*). Khi có vòng lặp, phân tích có thể cần hợp nhất hoặc mở rộng (*widening*) để bảo đảm kết thúc. Đây là cách hiểu nền tảng; mỗi engine có miền trừu tượng, thuật toán và giới hạn khác nhau.

### IR và phân tích nguồn dữ liệu không tin cậy

Các thao tác rõ ràng giúp taint analysis đi theo giá trị qua phép gán, biểu thức, lời gọi và kết quả trả về:

```java
String name = request.getParameter("name");
String command = "process " + name;
new ProcessBuilder("sh", "-c", command).start(); // Shell xử lý nội dung lệnh.
```

IR giản lược:

```text
t0 = invoke request.getParameter("name")  // source
t1 = concat("process ", t0)                // propagation
invoke ProcessBuilder("sh", "-c", t1).start() // sink
```

Nếu công cụ có mô hình tương ứng cho Servlet API, phép nối chuỗi và việc chạy trình thông dịch shell POSIX qua `sh -c`, nó có thể báo đường đi từ source tới sink. Tuy nhiên, chỉ chuẩn hóa thành IR **không tự động** phát hiện lỗ hổng; còn phải có quy tắc, mô hình API và chính sách phân tích phù hợp. Với dữ liệu không tin cậy đưa vào lệnh hệ điều hành, ưu tiên không đưa dữ liệu đó vào câu lệnh shell: chọn lệnh cố định, truyền dữ liệu thành đối số riêng qua API phù hợp và kiểm tra giá trị theo hợp đồng. Không nên tự suy ra rằng một phép lọc chuỗi đơn giản sẽ đủ.

## 7. Giữ ngữ nghĩa khi hạ thấp biểu diễn

Chuẩn hóa thao tác hữu ích vì cấu trúc đồng nhất hơn, nhưng nếu làm mất ngữ nghĩa quan trọng thì kết quả phân tích có thể sai. Những điểm thường cần kiểm tra trong Java:

| Ngữ nghĩa cần giữ | Ví dụ rủi ro nếu mô hình hóa sai | Hệ quả với phân tích |
| --- | --- | --- |
| **Thứ tự đánh giá** | Đổi chỗ hai lời gọi có hiệu ứng phụ | Sai dữ liệu và điều kiện lỗi |
| **Ngắn mạch** | Luôn gọi vế phải của `&&` hoặc `||` | Cảnh báo null sai, bỏ sót điều kiện chặn |
| **Ngoại lệ** | Không có cạnh khi `read()`, `parse()` hoặc lời gọi API ném ngoại lệ | Bỏ sót đường thoát và rò rỉ tài nguyên |
| **`finally` và `try-with-resources`** | Không biểu diễn cleanup khi `return` hoặc `throw` | Đánh giá sai quyền sở hữu và giải phóng tài nguyên |
| **Tràn số, ép kiểu** | Coi `int` là số nguyên vô hạn hoặc quên chuyển `long`/`int` | Suy luận khoảng giá trị sai |
| **Đọc/ghi heap và alias** | Coi hai tham chiếu như hai đối tượng độc lập | Bỏ sót thay đổi trạng thái qua alias |
| **Đồng thời và bộ nhớ** | Bỏ qua `volatile`, khóa, thứ tự bộ nhớ hoặc tương tác luồng | Kết luận không hợp lệ về race/visibility |
| **Lời gọi động/thư viện** | Cho rằng mọi đích gọi đều đã biết | False negative hoặc kết luận quá mạnh |

### Trường hợp ngoại lệ ảnh hưởng phân tích tài nguyên

```java
static String readLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Ngay cả khi dòng `reader.close()` hiện diện, `readLine()` có thể ném `IOException` khiến việc đóng bị bỏ qua. Một IR dùng để phát hiện rò rỉ tài nguyên phải có khả năng xét **cạnh ngoại lệ** từ lời gọi `readLine()` ra ngoài phương thức. Đường sửa đơn giản, thể hiện ý định rõ hơn:

```java
static String readLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Ở đây ngôn ngữ bảo đảm cơ chế đóng thông qua `try-with-resources`. Mô hình IR có thể hạ thấp thành dạng `try/finally` hoặc thao tác cleanup khác; biểu diễn chi tiết tùy compiler/analyzer. Đừng giả định rằng lệnh `close()` được gọi sẽ luôn **thành công** hoặc rằng tài nguyên bên dưới không bao giờ gặp lỗi; lập luận ở đây là nghĩa vụ gọi đóng được bảo đảm theo cấu trúc.

### Chuẩn hóa không đồng nghĩa với tối ưu hóa

- **Chuẩn hóa/lowering:** chuyển cấu trúc sang dạng thao tác rõ hơn để phân tích; mục tiêu là giữ hành vi có liên quan.
- **Tối ưu hóa:** cố biến đổi chương trình nhằm cải thiện thuộc tính như tốc độ/kích thước, trong phạm vi được phép bảo toàn ngữ nghĩa.
- **Trừu tượng hóa:** cố tình lược bớt chi tiết không cần cho thuộc tính đang phân tích để có trạng thái hữu hạn hoặc tính toán khả thi.

Một công cụ có thể áp dụng cả ba, nhưng chúng trả lời các câu hỏi khác nhau. Đặc biệt, **trừu tượng hóa** có thể làm mất độ chính xác một cách có kiểm soát: ví dụ chỉ biết giá trị `MAYBE_NULL` thay vì chính xác từng giá trị chuỗi.

## 8. IR có liên quan thế nào đến cảnh báo của công cụ Java?

Ở mức lý thuyết, luật thường gắn với **điểm trong IR**, nhưng lập trình viên cần đọc cảnh báo ở **dòng mã nguồn**. Công cụ vì thế thường lưu ánh xạ giữa lệnh/khối IR với token, AST node, số dòng hoặc vị trí bytecode; với phân tích nhiều bước, cảnh báo có thể kèm chuỗi vị trí chứng minh vấn đề.

Ví dụ `account != null && account.isActive()`:

1. **Vị trí nguồn:** biểu thức `account.isActive()` trong mã Java.
2. **Vị trí IR:** lệnh gọi nằm trong khối chỉ có thể tới khi `account != null`.
3. **Kết luận phân tích:** trên đường vào khối gọi, `account` là `NON_NULL`; không nên báo NPE do bản thân biểu thức này.

Trong ví dụ tài nguyên, một cảnh báo rò rỉ có thể trỏ tới dòng mở `Files.newBufferedReader(path)` hoặc một lối thoát; bằng chứng thật là **một đường CFG đi từ mở tài nguyên đến thoát phương thức mà không bảo đảm đã đóng**.

Khi điều tra cảnh báo, hãy hỏi:

1. Cảnh báo ở vị trí nguồn nào và nó tương ứng với thao tác gì (gọi hàm, chia số, đọc trường, trả về)?
2. Những nhánh/điều kiện nào có thể đi tới thao tác đó?
3. Giá trị được tạo ở đâu? Nó đi qua biến tạm, phép gán, phi hoặc lời gọi nào?
4. Có ngoại lệ, hiệu ứng phụ, trạng thái heap hay lời gọi thư viện làm thay đổi kết luận không?
5. Cảnh báo phản ánh lỗi thực, một giả định còn thiếu trong mô hình, hay một trường hợp chưa thể kết luận?

Đây cũng là cơ sở nhận diện **false positive** (công cụ cảnh báo một nguy cơ không xảy ra trong các điều kiện được bảo đảm) và **false negative** (lỗi có thật nhưng không được cảnh báo). Ví dụ, bỏ qua cạnh null-check có thể tạo false positive; bỏ qua lời gọi qua reflection có thể khiến mất đường dữ liệu gây false negative. Bản thân IR chưa đủ: hiệu quả phụ thuộc chất lượng xây dựng IR, mô hình thư viện và thuật toán của từng luật.

Khi tích hợp IDE, build hoặc CI, nên nhớ các bộ phân tích có điểm bắt đầu khác nhau. Luật cú pháp có thể chỉ cần AST; phân tích bytecode cần tệp `.class`; phân tích luồng dữ liệu quy mô lớn có thể cần classpath, hợp đồng thư viện và cấu hình chuyên biệt. Không thể suy ra rằng chỉ chạy `mvn verify` hay `gradlew check` là mọi kiểu phân tích đã được bật; dự án phải cấu hình công cụ và gắn vào quy trình tương ứng.

## 9. Thực hành: tự chuẩn hóa và kiểm tra ý nghĩa

### Bài 1: chuyển điều kiện thành các khối

Cho Java:

```java
static int nonNegativeLength(String text) {
    if (text == null || text.isEmpty()) {
        return 0;
    }
    return text.length();
}
```

Hãy phác thảo IR dạng các khối và chỉ rõ khi nào `text.isEmpty()` được đánh giá. Vì sao một luật chỉ quét `.isEmpty()` mà không xét điều kiện ngắn mạch dễ kết luận sai?

**Đáp án tham khảo:**

```text
B0:
    c0 = text == null
    if c0 goto B_zero else B_checkEmpty

B_checkEmpty:
    c1 = invoke text.isEmpty()
    if c1 goto B_zero else B_len

B_zero:
    return 0

B_len:
    t0 = invoke text.length()
    return t0
```

`text.isEmpty()` chỉ chạy khi `text != null`, vì `||` chỉ tính vế phải khi vế trái là `false`. Nếu bỏ cạnh bảo vệ này, analyzer có thể báo NPE sai. Tại `B_len`, có thể suy ra `text != null` và `text` không rỗng (theo mô hình `String.isEmpty()`).

### Bài 2: dùng SSA để đọc điểm hợp lưu

Cho Java:

```java
static int choose(int a, int b, boolean preferA) {
    int chosen = preferA ? a : b;
    return chosen + 1;
}
```

Viết IR SSA với hai nhánh và một phép phi. Cho biết `chosen` tại điểm trả về có thể đến từ đâu.

**Đáp án tham khảo:**

```text
B0:
    if preferA goto B1 else B2
B1:
    chosen1 = a
    goto B3
B2:
    chosen2 = b
    goto B3
B3:
    chosen3 = φ(B1: chosen1, B2: chosen2)
    result0 = chosen3 + 1
    return result0
```

`chosen3` lấy giá trị từ `a` hoặc `b` tùy nhánh điều khiển. Phép cộng với `1` dùng kiểu `int`, nên có thể tràn theo ngữ nghĩa Java nếu giá trị được chọn là `Integer.MAX_VALUE`; SSA tự nó không chứng minh rằng phép cộng an toàn.

### Bài 3: tìm giới hạn của một mô hình IR

Một bộ phân tích cho rằng lời gọi `readLine()` không ném ngoại lệ và thấy có `close()` sau đó. Nó kết luận không thể rò rỉ tài nguyên. Kết luận có đáng tin không?

**Đáp án:** Chưa. Nếu `readLine()` thực tế ném ngoại lệ, luồng điều khiển có thể rời hàm trước khi `close()` chạy. Thiếu cạnh ngoại lệ trong IR hoặc trong mô hình API dẫn đến bỏ sót nguy cơ. Cần xem lại mô hình các đường thoát và cân nhắc `try-with-resources`.

## 10. Những điểm cần nhớ

- IR là **hình thức biểu diễn để tính toán và suy luận**, không phải một ngôn ngữ cố định. Công cụ có thể dùng nhiều IR cho những mục tiêu khác nhau.
- Chuẩn hóa làm rõ phép toán, giá trị tạm, nhánh, lời gọi và điểm hợp lưu; từ đó đơn giản hóa CFG, dataflow và luật phát hiện lỗi.
- Three-address code tách biểu thức phức tạp; CFG mô tả khả năng chuyển điều khiển; SSA tạo một điểm định nghĩa cho mỗi tên giá trị và dùng phi để nối đường đi.
- SSA phi khác với phép join trên trạng thái trừu tượng. IR tốt vẫn cần thêm miền trạng thái, hàm truyền và mô hình thư viện để trả lời câu hỏi về lỗi hoặc bảo mật.
- Thứ tự đánh giá, ngắn mạch, ngoại lệ, kiểu số, heap/alias và đồng thời là những ngữ nghĩa không được bỏ qua tùy tiện.
- Khi đọc cảnh báo, hãy lần từ **vị trí nguồn → thao tác IR → đường điều khiển/dữ liệu → giả định của luật** để xác minh trước khi sửa hay suppress.

**Kết luận:** IR giúp chuyển nhiều cách diễn đạt khác nhau của Java thành một mô hình thao tác có cấu trúc, tạo điều kiện để phân tích tĩnh mã nguồn và bytecode hoạt động nhất quán. Hiểu vì sao phải chuẩn hóa và phải giữ những ngữ nghĩa nào là nền tảng để học sâu hơn về CFG, dataflow, diễn giải trừu tượng và các cảnh báo trong IDE, build và CI.
