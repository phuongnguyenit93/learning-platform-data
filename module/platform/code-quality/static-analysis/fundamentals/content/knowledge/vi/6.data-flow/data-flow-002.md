# Sự kiện khai báo, gán, đọc và sử dụng giá trị

Trong chương **Luồng dữ liệu**, một câu hỏi nền tảng của phân tích tĩnh là: *Giá trị đang được dùng tại đây đến từ đâu?* Để trả lời, công cụ cần nhận diện những **sự kiện** xảy ra trên biến, trường đối tượng hoặc phần tử mảng: khai báo, tạo/ghi giá trị, đọc giá trị, truyền giá trị và sử dụng giá trị trong một phép tính hay quyết định. Trên cơ sở đó, công cụ có thể suy luận về biến chưa được khởi tạo, phép gán không còn tác dụng, khả năng `null`, giá trị nguy hiểm đi từ input tới API nhạy cảm, hoặc điều kiện chỉ có thể nhận một kết quả.

Bài học thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, nơi mã nguồn hoặc bytecode Java được mô hình hóa qua đồ thị luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi/bảo mật. Nội dung tập trung vào **ý nghĩa của một sự kiện**, quan hệ giữa các sự kiện và giới hạn của suy luận, thay vì cú pháp cấu hình một công cụ cụ thể.

Sau bài học, bạn có thể phân biệt *declaration*, *definition*, *assignment*, *read* và *use*; tự gắn nhãn sự kiện cho đoạn Java; giải thích **definition–use chain**, **reaching definitions**, **GEN/KILL**, phép hợp tại nhánh rẽ và ý tưởng **SSA**; nhận diện những trường hợp cần phân tích alias, heap, đường đi hay ngữ nghĩa framework; và đọc cảnh báo theo chuỗi nguyên nhân có thể kiểm chứng.

## 1. Sự kiện là gì trong luồng dữ liệu?

Một công cụ phân tích không chỉ đọc những ký tự xuất hiện trong mã. Nó thường gắn mỗi biểu thức/câu lệnh với các thao tác trên **vị trí lưu trữ** (*storage location*) hoặc giá trị được tạo ra. Với biến cục bộ Java, có thể bắt đầu bằng năm khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Khai báo** (*declaration*) | Giới thiệu tên, kiểu và phạm vi của một biến | `int amount;` | Khai báo biến cục bộ có thể **chưa** cho biến một giá trị sử dụng được |
| **Định nghĩa giá trị** (*definition*, thường viết **def**) | Một điểm tạo/gán phiên bản giá trị cho một vị trí mà phân tích theo dõi | `amount = 5;` | Một `def` không nhất thiết là “khai báo”; tham số hàm có giá trị ở điểm vào |
| **Gán** (*assignment*) | Thao tác ghi giá trị mới vào bên trái sau khi đánh giá các thành phần cần thiết | `amount = price + tax;` | Bên phải thường chứa **read**; phép gán phức hợp còn đọc giá trị cũ bên trái |
| **Đọc** (*read*) | Lấy giá trị hiện có từ một biến/vị trí lưu trữ | `total = amount * 2;` đọc `amount` | Việc tên xuất hiện trong mã chưa đủ để kết luận đang đọc |
| **Sử dụng** (*use*) | Giá trị được dùng để tính toán, quyết định nhánh, truyền đối số, trả về... | `if (amount > 0)`, `return amount;` | **Use** thường dựa trên **read**, nhưng còn có ý nghĩa “dùng vào mục đích gì” |

Trong nhiều tài liệu phân tích dữ liệu, **write** và **definition** được dùng gần nhau với biến vô hướng; còn **use** được dùng như nhãn tổng quát cho lần đọc giá trị. Cần đọc cách định nghĩa chính xác của công cụ: chẳng hạn, “sự kiện tạo đối tượng” và “sự kiện gán tham chiếu” là hai việc khác nhau khi phân tích heap.

### Một ví dụ có đầy đủ sự kiện

```java
static int calculate(int input) {
    int base;                 // (1) Khai báo base, chưa khởi tạo
    base = input + 1;         // (2) Đọc input, ghi/định nghĩa base
    int total = base * 2;     // (3) Khai báo + định nghĩa total; đọc base
    total += input;           // (4) Đọc total cũ và input, ghi total mới
    return total;             // (5) Đọc total để tạo giá trị trả về
}
```

Ở **điểm vào phương thức**, tham số `input` đã nhận giá trị do bên gọi truyền, nên có thể coi đây là một **definition ban đầu** trong mô hình phân tích liên thủ tục. Dòng (1) **không** tạo ra một giá trị `int` mặc định bằng 0 cho biến cục bộ `base`; Java yêu cầu nó được gán chắc chắn trước lần sử dụng. Dòng (2) là **def của `base`** và **use của `input`**. Dòng (4) phải được phân tích là **read–modify–write**: lấy `total` cũ, tính tổng, rồi ghi kết quả mới.

Một bảng sự kiện giản lược:

| Điểm | Definition / write | Read / use |
| --- | --- | --- |
| Vào hàm | `input₀` từ đối số | Chưa có |
| `int base;` | Chỉ khai báo | Chưa có |
| `base = input + 1;` | `base₁` | `input₀` |
| `int total = base * 2;` | `total₁` | `base₁` |
| `total += input;` | `total₂` | `total₁` và `input₀` |
| `return total;` | Giá trị trả về tại điểm thoát | `total₂` |

Các chỉ số ₀, ₁, ₂ là **nhãn phiên bản giá trị để giải thích**, không phải cú pháp biến của Java.

## 2. Phải xác định đúng **biến nào** trước khi nối def với use

Tên biến là thông tin cú pháp, còn **ký hiệu đã được phân giải** (*resolved symbol*) mới là thực thể cần theo dõi. Hai chỗ cùng viết `value` có thể chỉ các biến ở **phạm vi khác nhau**:

```java
class Report {
    private int value = 10;        // Field của đối tượng

    int compute(int value) {       // Tham số che khuất tên field
        int result = value + 1;    // Đọc tham số
        return result + this.value; // Đọc result và field
    }
}
```

Trong `compute`, `value` và `this.value` là **hai vị trí lưu trữ khác nhau**. Nếu một analyzer nối mọi lần xuất hiện chuỗi “value” thành cùng một def–use chain, kết quả sẽ sai. Tương tự, biến trong hai phương thức khác nhau có thể trùng tên mà không liên quan.

AST giúp phân biệt khai báo, lời gọi và biểu thức; **symbol resolution** bổ sung loại biến, phạm vi, kiểu và danh tính. Khi chỉ có bytecode, các local slot có thể được tái sử dụng ở những khoảng sống khác nhau, vì vậy phân tích cũng cần chú ý đến phạm vi và vị trí lệnh.

**Quy tắc thực hành:** trước khi hỏi “giá trị nào tới được điểm đọc?”, phải biết điểm đọc tham chiếu đến **đúng biến/trường/phần tử nào**.

## 3. Không phải cứ xuất hiện ở bên trái là chỉ có ghi

### Gán đơn: bên phải được đánh giá trước khi có giá trị mới

```java
int x = 5;        // Definition x₁
x = x + 2;        // Read x₁, sau đó definition x₂
System.out.println(x); // Read x₂
```

Lệnh `x = x + 2` là **use + def** của cùng biến; nếu quy tắc chỉ liệt kê các dòng gán, nó có thể bỏ sót việc dùng giá trị cũ. Với `x = compute()`, kết quả gán chỉ được ghi nếu phần đánh giá cần thiết hoàn tất bình thường; nếu `compute()` ném exception, phép gán mới không được thực hiện trên đường ngoại lệ đó.

### Phép gán phức hợp và toán tử tăng/giảm

```java
int count = 3;
count += 4;     // Read count cũ, cộng 4, write count mới
count++;        // Read count cũ, write count mới
int old = count++; // old nhận giá trị count trước khi tăng
int now = ++count; // now nhận giá trị count sau khi tăng
```

Cả `count += 4` và `count++` tạo **definition mới**, nhưng cũng **đọc definition trước đó**. Phân tích không được coi chúng tương đương câu lệnh “ghi hằng số vào count”. Với `x += expression`, phải tôn trọng quy tắc đánh giá, chuyển kiểu và tác dụng phụ theo Java; về trực giác đây là đọc rồi ghi, nhưng không thể tùy tiện thay thế bằng `x = x + expression` trong mọi ngữ cảnh.

### Field và array: đọc tham chiếu để ghi tới nơi khác

```java
int[] scores = {2, 4, 6};
int index = 1;
scores[index] = 8;           // Đọc scores và index, ghi phần tử scores[1]
int selected = scores[index]; // Đọc scores, index và giá trị phần tử
scores[index]++;             // Đọc và ghi phần tử, đồng thời đọc tham chiếu/chỉ số
```

Lệnh `scores[index] = 8` **không** gán lại biến cục bộ `scores`; nó ghi vào **ô nhớ trong đối tượng mảng** đang được `scores` tham chiếu. Đối với `obj.field = value`, phân tích cũng cần phân biệt **đọc tham chiếu `obj`** với **ghi field của đối tượng**. Những thao tác này đòi hỏi mô hình heap khi theo dõi dữ liệu xuyên qua alias.

### Chỉ khai báo không đồng nghĩa có definition hợp lệ

```java
static int choose(boolean enabled) {
    int result;
    if (enabled) {
        result = 42;
    }
    return result; // Lỗi biên dịch: result có thể chưa được gán
}
```

Java có quy tắc **definite assignment**: biến cục bộ phải được compiler chứng minh đã gán trước khi đọc. Vì đường `enabled == false` không gán `result`, ví dụ trên không biên dịch. Đây là một phép kiểm tra dựa trên phân tích luồng điều khiển ở mức ngôn ngữ.

Ngược lại, **field** và **phần tử mảng** có giá trị mặc định khi đối tượng/mảng được tạo:

```java
class Box {
    int quantity;       // Giá trị mặc định là 0
    String description; // Giá trị mặc định là null
}
```

Đó là các quy tắc khởi tạo Java, không cho phép suy ra rằng mọi **biến cục bộ** cũng mặc định 0 hoặc `null`. Khi dùng mô hình phân tích, hãy đặt definitions khởi tạo mặc định của heap ở đúng thời điểm đối tượng/mảng được tạo.

## 4. Các dạng sử dụng giá trị: tính toán và điều kiện

Một số giáo trình phân loại **use** thành:

- **Computational use (c-use):** giá trị tham gia tính toán, truyền vào hàm, phép gán khác, xuất ra hoặc trả về.
- **Predicate use (p-use):** giá trị dùng để chọn nhánh điều khiển, như điều kiện `if`, `while`, `for`, hoặc điều kiện của biểu thức ba ngôi.

```java
static int fee(int total) {
    int discounted = total - 10; // c-use(total), def(discounted)

    if (discounted > 100) {       // p-use(discounted)
        return discounted / 2;    // c-use(discounted)
    }
    return discounted;            // c-use(discounted)
}
```

Phân loại này hữu ích trong **data-flow testing**: một definition có được kiểm tra qua những lần sử dụng trong phép tính hoặc ở nhánh quyết định hay chưa? Tuy nhiên, các công cụ có thể đặt tên khác nhau; “p-use trên cạnh CFG” hay “p-use tại nút điều kiện” là lựa chọn mô hình biểu diễn.

Điểm chính là **một biến xuất hiện trong điều kiện vẫn là read/use**. Không phải chỉ các đối số hàm hoặc toán hạng gán mới được xem là sử dụng dữ liệu.

## 5. Luồng điều khiển quyết định definition nào có thể tới một use

Cùng một biến có thể nhận giá trị trên nhiều nhánh:

```java
static int bucket(int score) {
    int level;
    if (score >= 60) {
        level = 2; // d1
    } else {
        level = 1; // d2
    }
    return level;  // u1
}
```

Sơ đồ CFG ở mức khái niệm:

```mermaid
flowchart TD
    A[Điểm vào: score có giá trị] --> B{score >= 60?}
    B -->|true| C[def d1: level = 2]
    B -->|false| D[def d2: level = 1]
    C --> E[use u1: return level]
    D --> E
```

Tại `return level`, definition **có thể tới** (*may reach*) là **d1 hoặc d2**. Trên **mỗi** lần chạy thực tế tới `return`, một nhánh được chọn và một trong hai definition là nguồn của giá trị; trong phân tích tĩnh không biết `score` cụ thể, tập kết quả cần chứa cả hai.

Nếu xóa nhánh `else` và vẫn giữ `int level;`, có một đường không gán `level` trước `return`; compiler Java từ chối. Phân biệt hai câu hỏi:

1. **Reaching definitions:** *những definition nào có thể tạo ra giá trị tại use này?* Câu trả lời thường là một **tập hợp**.
2. **Definite assignment:** *mọi đường đi hợp lệ đến use này đã thực hiện một phép gán thích hợp hay chưa?* Đây là yêu cầu có tính **mọi đường đi**.

Hai phép phân tích có thể dùng cùng CFG nhưng **ý nghĩa của phép hợp** và miền kết quả khác nhau.

### Ghi đè definition trên cùng đường đi: kill

```java
int points = 2;   // d1
points = 5;       // d2
send(points);     // u1: d2 tới được, d1 bị ghi đè trước khi dùng
```

Với biến cục bộ `points`, `d2` **kill** `d1` theo nghĩa d1 không còn là definition tới được `u1`. Điều này có thể gợi ý một **dead store**: phép gán `points = 2` không ảnh hưởng đến giá trị cuối cùng được đọc. Nhưng khi đánh giá tác dụng phụ, phải cẩn thận:

```java
int points = expensiveCall(); // Giá trị trả về bị ghi đè...
points = 5;
send(points);
```

Giá trị được lưu vào `points` có thể không được dùng, nhưng **lời gọi `expensiveCall()` vẫn có thể có side effect hoặc ném exception**. Không được đề xuất xóa nguyên câu lệnh một cách máy móc nếu chưa xét các hành vi đó.

## 6. Công thức GEN/KILL và reaching definitions

Một bài toán data-flow kinh điển là **reaching definitions**: với mỗi điểm chương trình, xác định các phép gán có thể đi tới điểm đó mà trên đường đi **không bị ghi đè bởi một phép gán khác vào cùng vị trí**.

Đặt:
- `IN[B]` là tập definitions có thể tới **trước** basic block `B`.
- `OUT[B]` là tập definitions có thể tới **sau** basic block `B`.
- `GEN[B]` là những definitions được tạo trong `B` và chưa bị ghi đè trước cuối block.
- `KILL[B]` là những definitions của cùng biến bị ghi đè bởi các lệnh trong `B`.

Phương trình quen thuộc cho phân tích reaching definitions **tiến (forward), dạng may-analysis**, trên mô hình definitions của biến cục bộ là:

\[
IN[B] = \bigcup_{P \in pred(B)} OUT[P]
\]

\[
OUT[B] = GEN[B] \cup (IN[B] \setminus KILL[B])
\]

Tại điểm hợp nhánh, dùng **phép hợp (union)** vì một definition chỉ cần đi tới theo **ít nhất một đường** là được xem là “có thể tới”. Với vòng lặp, các tập này thường được tính lặp cho tới **điểm bất động** (*fixed point*) trên đồ thị luồng điều khiển, thay vì duyệt một lần theo thứ tự dòng.

Ví dụ một basic block:

```java
int count = 1; // d1
count = 4;     // d2
result = count; // u
```

Khi xét definition của `count` ở cuối block, `GEN` chứa `d2`, còn `d1` đã bị ghi đè. Tại `u`, chỉ `d2` tới được trên đường bình thường. Trong phân tích toàn chương trình, các definitions khác của `result` cũng phải được xử lý theo các biến riêng.

**Phạm vi của công thức:** hình thức GEN/KILL đơn giản thích hợp cho vị trí có danh tính xác định, như biến cục bộ vô hướng. Với field, mảng, alias hoặc phép gọi hàm có side effect, việc xác định **có ghi cùng ô nhớ không** phức tạp hơn; có thể cần **weak update** hay tóm tắt ảnh hưởng của lời gọi thay vì kill tuyệt đối.

## 7. Definition–use chain: nối nguyên nhân đến nơi tiêu thụ

Một **def–use (DU) chain** nối một definition tới các use mà nó có thể ảnh hưởng. Ngược lại, **use–def (UD) chain** liệt kê các definition có thể cấp giá trị cho một use.

Xét:

```java
static int total(int subtotal, boolean member) {
    int price = subtotal;      // d1
    if (member) {
        price = subtotal - 5;  // d2, đọc subtotal
    }
    return price;              // u1
}
```

- Ở `u1`, UD chain của `price` gồm **d1 và d2** nếu chưa biết `member`.
- DU chain từ `d1` tới `u1` tồn tại theo nhánh `member == false`.
- DU chain từ `d2` tới `u1` tồn tại theo nhánh `member == true`.
- `subtotal` là tham số có definition tại đầu vào phương thức; nó được dùng khi khởi tạo `price` và khi tính giá giảm.

Các liên kết DU/UD là nguyên liệu cho:
- **Constant propagation:** nếu mọi definition tới use đều mang cùng hằng số, có thể suy ra giá trị đó trong những điều kiện phù hợp.
- **Dead store detection:** một phép gán có giá trị không bao giờ được dùng sau đó là ứng viên rà soát.
- **Nullness:** nguồn gán `null` và các đường kiểm tra có thể dẫn tới dereference hay không.
- **Taint analysis:** dữ liệu không tin cậy truyền từ source qua các bước gán/biến đổi tới sink nào.
- **Chẩn đoán giải thích được:** cảnh báo có thể dẫn người đọc theo từng bước “giá trị được tạo → biến đổi → sử dụng”.

“Có DU chain” không tự nói lên **lỗi**: nó chỉ mô tả quan hệ dữ liệu. Muốn phát hiện bug, cần gắn thêm điều kiện, mô hình API và quy tắc mong đợi.

## 8. SSA: nhìn mỗi definition như một phiên bản mới

**Static Single Assignment (SSA)** là dạng biểu diễn trung gian trong đó **mỗi tên biến SSA được gán một lần**. Nó giúp công cụ nhận diện phiên bản nào đang được đọc mà không phải suy luận qua nhiều lần ghi đè cùng tên.

Ví dụ Java:

```java
int selected;
if (premium) {
    selected = 100;
} else {
    selected = 50;
}
print(selected);
```

Biểu diễn ý tưởng theo SSA (không phải Java có thể biên dịch):

```text
if premium:
    selected_1 = 100
else:
    selected_2 = 50

selected_3 = φ(selected_1, selected_2)
print(selected_3)
```

Hàm `φ` (*phi*) ở điểm nhập nhánh chọn phiên bản đến từ **cạnh CFG vừa được đi qua**. Không phải một lời gọi Java thực sự lấy cùng lúc hai giá trị; nó là ký pháp biểu diễn dòng dữ liệu tại điểm hợp nhánh.

SSA biến thao tác `selected = ...` thành những definition duy nhất, nhưng **không tự giải quyết alias hoặc cập nhật heap**. Những IR phân tích toàn diện có thể có thêm *memory SSA*, biểu diễn store/load và tóm tắt tác dụng phụ của hàm.

### Vòng lặp cần hợp cả giá trị đầu vào và giá trị vòng trước

```java
int i = 0;             // d0
while (i < 3) {        // p-use(i)
    i = i + 1;         // read(i) + def(i)
}
System.out.println(i); // use(i)
```

Tại điều kiện `i < 3`, `i` có thể đến từ **d0 ở vòng đầu** hoặc từ **definition trong thân vòng lặp** ở các vòng sau. CFG có **back edge**, vì vậy reaching definitions cần lan truyền tập kết quả đến khi ổn định.

Khi phân tích luồng dữ liệu qua vòng lặp, việc giả định “chỉ cần duyệt mã một lần từ trên xuống” là sai. Phân tích hằng số, khoảng giá trị hoặc nullness có thể cần miền trừu tượng và cơ chế hội tụ phù hợp.

## 9. Đường đi và ngoại lệ có thể thay đổi sự kiện nào xảy ra

Một phân tích chính xác phải tôn trọng **điều kiện thực thi** thay vì xem mọi dòng văn bản đều chạy.

### Short-circuit trong điều kiện

```java
static int safeLength(String text) {
    if (text == null || text.isBlank()) {
        return 0;
    }
    return text.length();
}
```

- Với `text == null`, nhánh trái của `||` là `true`; `text.isBlank()` **không được đánh giá**.
- Chỉ khi `text != null` mới có lần đọc receiver để gọi `isBlank()`.
- Đường đến `return text.length()` là trường hợp hai điều kiện đều `false`, từ đó `text` không null.

Nếu một công cụ không mô hình hóa phép toán ngắn mạch, nó có thể cảnh báo false positive ở `isBlank()` hoặc bỏ qua thông tin nullness giúp chứng minh `length()` an toàn.

### Exception khiến definition không diễn ra

```java
int retries = 2;                // d1
retries = parseRetries(input);  // Có thể ghi d2 nếu lời gọi hoàn tất
use(retries);                   // Chỉ được gọi trên đường bình thường
```

Nếu `parseRetries(input)` ném exception, phép gán vào `retries` **không hoàn tất**, và lệnh `use(retries)` nằm sau nó cũng không được chạy theo luồng bình thường. Khi có `try/catch/finally`, các cạnh ngoại lệ trong CFG trở nên quan trọng; một handler có thể đọc giá trị cũ nếu phép gán chưa hoàn tất.

Những quy tắc đọc/ghi dùng cho an toàn tài nguyên cũng cần xem các đường này: việc tạo resource rồi ném exception có thể yêu cầu cleanup tùy cách cấu trúc `try-with-resources`.

## 10. Alias và heap: cùng một đối tượng, nhiều tham chiếu

Theo dõi biến cục bộ chưa đủ để biết nội dung của đối tượng được sử dụng:

```java
StringBuilder original = new StringBuilder(); // Def của biến original
StringBuilder alias = original;                // Đọc original, def alias
alias.append("A");                             // Sửa trạng thái đối tượng
int length = original.length();                // Đọc nội dung đối tượng
```

`original` và `alias` chứa **cùng một tham chiếu đối tượng** trong đoạn này. `alias.append("A")` không định nghĩa lại biến `original`, nhưng làm thay đổi **trạng thái heap** mà `original.length()` quan sát được.

Nếu chỉ lập DU chain cho tên biến, công cụ sẽ không thấy luồng dữ liệu “append qua alias → đọc qua original”. Phân tích thực tế có thể dùng:
- **Points-to analysis:** tập đối tượng mà mỗi tham chiếu có thể trỏ đến.
- **Alias analysis:** hai biểu thức tham chiếu có thể chỉ cùng vị trí hay không.
- **Heap abstraction:** đại diện cho field hoặc phần tử mảng, có thể gom nhiều đối tượng thành một vị trí trừu tượng.
- **Strong update / weak update:** chỉ kill trạng thái cũ một cách chắc chắn nếu biết đang ghi vào đúng một vị trí duy nhất; nếu có nhiều khả năng alias, thường phải bảo toàn nhiều trạng thái có thể xảy ra.

Ví dụ:

```java
User first = new User();
User second = first;
second.name = "Lan";        // Ghi field của đối tượng
String result = first.name; // Đọc lại field qua alias
```

Nếu `first` và `second` chắc chắn cùng đối tượng, data-flow có thể nối write với read. Nếu alias chỉ là **có khả năng**, analyzer cần biểu diễn sự không chắc chắn; nếu giả định chúng chắc chắn khác nhau sẽ có nguy cơ **false negative**.

### Phân biệt “đọc tham chiếu” và “đọc giá trị của field”

Trong `obj.name`, việc đánh giá `obj` là một lần đọc **tham chiếu**; đọc `name` là một lần truy xuất **field**. Nếu `obj` là `null`, truy xuất field thất bại trước khi trả về giá trị field. Điều này ảnh hưởng đến nullness, exception flow, điểm đọc và điều kiện gắn cảnh báo.

## 11. Từ sự kiện tới cảnh báo chất lượng và bảo mật

### Dùng giá trị chưa được khởi tạo

Ví dụ `int value; return value;` bị Java compiler từ chối do definite assignment. Với ngôn ngữ khác, hoặc khi phân tích bytecode/mã tạo tự động, công cụ có thể dùng những thuật toán phù hợp để phát hiện khả năng đọc trước khi ghi. Đối với **Java source**, không nên giới thiệu đây như một bug runtime mà compiler thông thường vẫn cho phép đi qua.

### Gán xong không dùng

```java
int response = 200;  // Có thể là dead store
response = 404;
log(response);
```

Definition đầu bị ghi đè trên mọi đường tới use. Quy tắc có thể báo “giá trị gán ban đầu không được sử dụng”; cần xét tác dụng phụ của vế phải và vai trò chủ đích của việc khởi tạo.

### Đọc giá trị có thể null

```java
String name = findName(id);       // Definition name; có thể null
int size = name.length();        // Read/use name, dereference
```

Cần biết hợp đồng của `findName` hoặc các đường trả về. Nếu không biết, một phân tích nullness bảo thủ có thể báo nguy cơ thay vì khẳng định lỗi chắc chắn. Cảnh báo tốt nên nêu **definition nguồn** và **use gây dereference**, nếu có thể kèm điều kiện đường đi.

### Theo dõi nguồn dữ liệu không tin cậy

```java
String user = request.getParameter("user"); // Source: đầu vào từ request
String trimmed = user == null ? "" : user.trim(); // Truyền dữ liệu/biến đổi
String sql = "SELECT id FROM users WHERE name = '" + trimmed + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql); // Sink SQL
```

Mô hình **taint analysis** theo dõi định nghĩa của `user` qua lần đọc, phép biến đổi, definition của `trimmed`, phép nối chuỗi và argument của `executeQuery`. Lệnh `trim()` chỉ loại bỏ khoảng trắng đầu/cuối; nó **không phải cơ chế bảo vệ SQL injection**. Do đó, có thể tồn tại đường nguồn–đích nguy hiểm.

Cách sửa an toàn hơn cho **giá trị** truy vấn là:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, trimmed);
    try (ResultSet rows = statement.executeQuery()) {
        // Xử lý kết quả
    }
}
```

Tại đây, ta phải kết hợp **data-flow** với **mô hình thư viện JDBC**: placeholder và `setString` đưa dữ liệu vào vị trí tham số của truy vấn, khác với ghép thẳng chuỗi SQL. Chỉ nhìn số lượng lần gán/đọc không đủ để phân loại lỗ hổng; phải biết **source, propagation, sink và contract của API**.

### Ảnh hưởng của framework

Framework có thể gán giá trị cho field qua dependency injection, gắn tham số từ HTTP request hoặc gọi phương thức bằng proxy/reflection. Một analyzer chỉ thấy `@Autowired` không thể mặc định kết luận field luôn non-null trên **mọi** đường khởi tạo; đối tượng có thể được tạo trực tiếp bằng `new`. Ngược lại, bỏ qua entrypoint từ controller có thể khiến công cụ không nhận diện dữ liệu HTTP như source. Cần ghi rõ **giả định framework và cấu hình** khi nối các sự kiện luồng dữ liệu.

## 12. Cách đọc một cảnh báo có chuỗi definition–use

Giả sử SAST báo:

> Possible null dereference: `name` may be null when calling `name.length()`.

Thay vì chỉ xem dòng cuối, hãy kiểm tra theo trình tự:

1. **Use gây lỗi:** thao tác nào thật sự đọc `name`, và ngôn ngữ Java làm gì nếu receiver `null`?
2. **Definition có thể tới:** giá trị được tạo ở đâu: tham số, phép gán, field, giá trị trả về của hàm hay framework?
3. **CFG và điều kiện:** có nhánh kiểm tra `null`, phép gán ghi đè hoặc đường không thể thực thi không?
4. **Alias/heap:** có thể thay đổi qua một tham chiếu khác hoặc qua phương thức được gọi không?
5. **Hợp đồng thư viện/framework:** hàm trả về có thể `null` không? Annotation có được thực thi hay chỉ để mô tả?
6. **Độ chắc chắn:** đây là đường lỗi chắc chắn, chỉ *may be*, hay công cụ thiếu mô hình và sinh false positive?
7. **Hành động:** sửa nguyên nhân, thêm test/kiểm tra đầu vào, cải thiện mô hình, hoặc giới hạn suppression có giải thích.

Một cảnh báo **“may be null”** biểu thị khả năng trong mô hình phân tích; nó không tự chứng minh lỗi sẽ xảy ra trong mọi lần chạy. Ngược lại, im lặng không chứng minh mã đúng nếu công cụ đã bỏ sót entrypoint, alias, đường ngoại lệ hoặc quy tắc liên thủ tục.

## 13. Tích hợp luồng dữ liệu vào IDE, build và CI

| Bước | Phân tích thường hữu ích | Cách sử dụng kết quả |
| --- | --- | --- |
| **IDE** | Kiểm tra kiểu, đọc trước khi gán, nullness tại phạm vi nhỏ, dead assignment | Hiển thị vị trí def/use và gợi ý thay đổi ngay khi viết mã |
| **Compile/build** | Definite assignment của Java compiler; quy tắc source/bytecode từ công cụ được tích hợp | Phân biệt lỗi compiler bảo đảm với cảnh báo heuristic của analyzer |
| **Pull request CI** | Kiểm tra luồng dữ liệu liên thủ tục, nullness, dead store, source–sink security | Ưu tiên cảnh báo mới, có đường đi và tác động rõ ràng |
| **Integration test** | Chạy đường đi thực tế, đối chiếu giả định về framework và dữ liệu vào | Bổ sung chứng cứ để xác nhận hoặc bác bỏ cảnh báo |
| **Rà soát mô hình** | Theo dõi thư viện, alias, đường ngoại lệ, cấu hình Java và framework | Giảm false positive mà không che mất false negative |

Một số công cụ Java như Error Prone, SpotBugs, PMD hay các engine phân tích bảo mật chuyên sâu có **khả năng và mức độ phân tích luồng dữ liệu khác nhau**. Không nên mặc định một công cụ có đầy đủ giải thuật reaching definitions, taint analysis hoặc points-to analysis chỉ vì nó được gọi là “static analyzer”. Trong CI, cần xem **rule cụ thể**, phạm vi file/bytecode, mô hình dependency và báo cáo vị trí/đường đi.

## 14. Bài tập tự kiểm tra

**Bài 1 – Gắn nhãn sự kiện.**

```java
static int demo(int x) {
    int y;
    y = x * 2;
    y++;
    return y;
}
```

Hãy chỉ ra khai báo, definition ban đầu của tham số, các use và các definition mới của `y`.

**Bài 2 – Hai nhánh.**

```java
int amount = 1;       // d1
if (discount) {
    amount = 2;       // d2
}
System.out.println(amount); // u1
```

Tại `u1`, definition nào *có thể tới*? Khi nào `d1` thực sự được dùng?

**Bài 3 – Đường lỗi.**

```java
int out = 0;
out = parse(raw);
consume(out);
```

Nếu `parse(raw)` ném exception, definition nào của `out` tồn tại trên đường ngoại lệ và `consume(out)` có chạy không?

**Bài 4 – Alias.**

```java
StringBuilder a = new StringBuilder();
StringBuilder b = a;
b.append("ok");
System.out.println(a.length());
```

Vì sao chỉ nối definition–use theo biến `a` chưa đủ để suy ra kết quả của `a.length()`?

**Bài 5 – Chọn nhận định đúng.**

Một analyzer phát hiện `String s` có thể `null` tại `s.length()`, nhưng handler Spring có annotation validation. Có nên tự động loại bỏ cảnh báo chỉ dựa trên annotation không? Thêm những bằng chứng nào để kết luận?

### Gợi ý lời giải

1. `x` có definition ở điểm vào hàm; `int y;` chỉ khai báo. `y = x * 2` đọc `x` và tạo definition đầu cho `y`. `y++` vừa đọc `y` cũ vừa ghi `y` mới. `return y` đọc phiên bản `y` sau tăng.
2. `u1` có thể nhận `d1` khi `discount == false` hoặc `d2` khi `discount == true`. Definition `d1` bị kill trên đường đi qua nhánh gán `d2`, nhưng còn tới được trên nhánh không gán.
3. `out = parse(raw)` chưa hoàn tất việc gán nếu `parse` ném exception; `d1` từ `out = 0` vẫn là definition gần nhất của biến trên đường đó nếu một handler đọc được nó. `consume(out)` phía sau không chạy trên đường ngoại lệ chưa được bắt tại điểm thích hợp.
4. `b` và `a` trỏ cùng đối tượng. `append` làm thay đổi trạng thái heap qua `b`, còn `length` đọc trạng thái ấy qua `a`. Cần mô hình alias và heap, không chỉ phiên bản của biến cục bộ.
5. **Không.** Cần kiểm tra annotation được xử lý bởi thành phần nào, validation có thực thi trên **mọi đường gọi liên quan** không, và biến có thể bị thay đổi sau validation không. Lời gọi trực tiếp ngoài container có thể bỏ qua validation; kết quả cần ghi rõ giả định và độ tin cậy.

**Ghi nhớ:** **Khai báo** tạo danh tính biến; **definition/assignment** tạo phiên bản giá trị; **read/use** lấy và tiêu thụ giá trị; **CFG** quyết định definition nào tới được use; **alias và heap** mở rộng phân tích qua đối tượng; **luồng dữ liệu kết hợp quy tắc ngữ nghĩa** mới cho ra cảnh báo có ý nghĩa. Một đường def–use đúng là nền tảng để phân tích tĩnh Java phát hiện vấn đề, giải thích nguyên nhân và xử lý false positive một cách có cơ sở.
