# Trạng thái IN, OUT và hàm chuyển trạng thái của câu lệnh

Phân tích tĩnh không cần chạy chương trình với mọi bộ dữ liệu để biết một biến **có thể** mang giá trị gì, một phép gán **có thể** tới điểm sử dụng nào hoặc một lời gọi **có nguy cơ** nhận giá trị `null`. Thay vì mô phỏng từng lần chạy, công cụ lưu thông tin tóm tắt tại các điểm của chương trình rồi **truyền thông tin qua từng câu lệnh và cạnh điều khiển**.

Ba khái niệm cốt lõi của phương pháp này là **`IN`**, **`OUT`** và **hàm chuyển trạng thái** (*transfer function*). Chúng là nền móng của nhiều phân tích luồng dữ liệu (*data-flow analysis*), từ reaching definitions và liveness đến suy luận nullability, constant propagation, tài nguyên và những phân tích bảo mật phức tạp hơn.

Bài học thuộc chương **Luồng dữ liệu** của module phân tích tĩnh mã nguồn và bytecode Java. Mục tiêu là hiểu *cách thông tin được tính và lan truyền*, vì sao thuật toán phải hợp nhất nhánh hoặc lặp đến điểm cố định, và những giả định cần kiểm tra khi đọc cảnh báo trong IDE, build hoặc CI.

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái trừu tượng** với giá trị chương trình khi chạy, đồng thời đọc đúng `IN`/`OUT` ở mức câu lệnh và khối cơ bản.
2. Viết và áp dụng `OUT = F(IN)` cho phân tích xuôi, hoặc `IN = F(OUT)` cho phân tích ngược.
3. Hiểu vai trò của **hàm hợp nhất** (*join/meet*), thông tin biên, `GEN/KILL` và điểm cố định (*fixed point*).
4. Tính tay một ví dụ Java có nhánh, kiểm tra null và vòng lặp.
5. Nhận biết giới hạn của việc mô hình hóa ngoại lệ, lời gọi hàm, bộ nhớ heap và các đường đi khó xác định.

## 1. `IN` và `OUT` là trạng thái tại hai phía của một điểm mã

Hãy xét đoạn Java:

```java
int quantity = 1;
quantity = quantity + 2;
System.out.println(quantity);
```

Tại câu lệnh `quantity = quantity + 2`, chúng ta cần biết `quantity` bằng bao nhiêu **trước** khi đọc vế phải, rồi trạng thái ra sao **sau** phép gán. Đó là trực giác của `IN` và `OUT`.

| Thuật ngữ | Vị trí | Ý nghĩa |
| --- | --- | --- |
| `IN[s]` | Ngay **trước** câu lệnh `s` | Thông tin trừu tượng mà phân tích có tại điểm đi vào câu lệnh. |
| `OUT[s]` | Ngay **sau** câu lệnh `s` | Thông tin trừu tượng sau khi áp dụng hiệu ứng của câu lệnh. |
| `IN[B]` | Đầu **khối cơ bản** `B` | Thông tin thu được từ các đường đi có thể vào khối. |
| `OUT[B]` | Cuối khối `B` | Thông tin sau khi xử lý các câu lệnh của khối. |

`IN` và `OUT` **không phải** đối số vào hay giá trị trả về của phương thức Java. Chúng là tập thông tin do *bộ phân tích* gắn cho những vị trí trong biểu diễn chương trình.

```text
        IN[s]
          |
          v
    [ câu lệnh s ]
          |
       F_s(...)
          |
          v
        OUT[s]
```

**Trạng thái** ở đây là một biểu diễn trừu tượng (*abstract state*). Với cùng đoạn mã, mỗi bài toán lưu một loại thông tin khác nhau:

| Bài toán | Ví dụ nội dung trong trạng thái |
| --- | --- |
| Reaching definitions | Tập `{d1, d3}` các vị trí gán có thể tới. |
| Nullability | `reference = NULL`, `NON_NULL` hoặc `MAYBE_NULL`. |
| Constant propagation | `count = Const(3)` hoặc `count = Unknown`. |
| Liveness | Tập biến mà giá trị hiện tại có thể được đọc ở tương lai. |
| Phân tích tài nguyên | Tài nguyên ở trạng thái `OPEN`, `CLOSED`, `MAYBE_OPEN` tùy mô hình. |
| Taint analysis | Dữ liệu có thể mang nhãn nguồn không tin cậy hay đã qua thao tác xử lý nào. |

Vì vậy, phát biểu “`OUT[B]` chứa `x`” chỉ có nghĩa khi biết **miền thông tin** (*abstract domain*) mà phân tích sử dụng: tập biến sống, tập định nghĩa hay tập giá trị có thể bị nhiễm dữ liệu đều khác nhau.

## 2. Hàm chuyển trạng thái mô tả hiệu ứng của câu lệnh

Với **phân tích xuôi** (*forward analysis*), hàm chuyển trạng thái của câu lệnh `s` được ký hiệu `F_s`:

\[
\operatorname{OUT}[s] = F_s(\operatorname{IN}[s]).
\]

Đây là một hàm trên **trạng thái trừu tượng**, không nhất thiết là thao tác tính giá trị thật của Java. Công cụ định nghĩa `F_s` khác nhau theo câu hỏi mà nó muốn trả lời.

### 2.1. Ví dụ với trạng thái hằng số

Giả sử trạng thái ghi nhận các hằng số nguyên suy ra được:

```java
int x = 5;       // s1
int y = x + 2;   // s2
x = y * 3;      // s3
```

Nếu xét đường thực thi tuần tự và chưa có phép gán nào khác:

| Câu lệnh | `IN` liên quan | `F_s` thực hiện | `OUT` liên quan |
| --- | --- | --- | --- |
| `s1: x = 5` | `x` chưa được gán | Gán `x := Const(5)` | `x = 5` |
| `s2: y = x + 2` | `x = 5` | Tính biểu thức bằng thông tin của `x`, gán cho `y` | `x = 5, y = 7` |
| `s3: x = y * 3` | `x = 5, y = 7` | Tính `y * 3`, thay giá trị trừu tượng của `x` | `x = 21, y = 7` |

Không có phép tính toán bí ẩn: mỗi `F_s` **đọc trạng thái cũ**, áp dụng quy tắc cho câu lệnh và **sinh trạng thái mới**. Trong Java thật, kết quả phải tôn trọng ngữ nghĩa kiểu (`int` 32-bit, tràn số, ép kiểu, ngoại lệ, thứ tự đánh giá). Phân tích chỉ có thể kết luận `Const(v)` nếu các giả định đủ mạnh; với đầu vào chưa biết, nó thường ghi `Unknown`.

### 2.2. Ví dụ với nullability

Một miền nullability đơn giản có thể biểu diễn một tham chiếu bằng:

| Giá trị trừu tượng | Ý nghĩa |
| --- | --- |
| `NULL` | Chắc chắn là `null` trên đường đang xét. |
| `NON_NULL` | Chắc chắn khác `null`. |
| `MAYBE_NULL` | Có thể `null`, có thể khác `null`, hoặc chưa đủ thông tin. |
| `⊥` (*bottom*) | Trạng thái không tới được; dùng trong mô hình miền có phần tử này. |

Ví dụ:

```java
String label = input;   // input có thể null
label = "anonymous";  // label chắc chắn khác null sau khi gán
```

Với miền đã chọn, câu lệnh đầu đặt `label := MAYBE_NULL`; câu lệnh sau đặt `label := NON_NULL`. **Không cần biết** chuỗi thật của `input` để suy ra rằng tham chiếu sau phép gán thứ hai không null.

### 2.3. Bảng hàm chuyển cho các kiểu câu lệnh

| Cấu trúc Java | Một quy tắc chuyển trạng thái có thể dùng | Điều cần cẩn trọng |
| --- | --- | --- |
| `x = 7;` | Thay thông tin của `x` bằng `Const(7)`. | Miền phân tích phải hỗ trợ hằng số và kiểu tương ứng. |
| `x = y;` | Sao chép thông tin trừu tượng của `y` sang `x`. | Với tham chiếu mutable, hai biến có thể alias cùng đối tượng. |
| `x = x + 1;` | **Đọc** trạng thái cũ của `x`, tính rồi **ghi** trạng thái mới. | Đặc biệt quan trọng ở bài toán reaching definitions và liveness. |
| `x = null;` | Trong nullability: đặt `x := NULL`. | Không tác động trực tiếp trạng thái của mọi biến khác. |
| `if (x != null)` | Tinh chỉnh `x` trên **hai cạnh điều khiển** khác nhau. | Một phép chuyển duy nhất sau `if` có thể mất độ chính xác. |
| `invoke foo(...)` | Áp dụng hợp đồng hoặc tóm tắt của lời gọi, có thể cập nhật bộ nhớ. | Không biết thân hàm thì không được giả định nó vô hại. |
| `return`, `throw` | Chuyển điều khiển đến nút kết thúc hoặc handler thích hợp. | Không có cạnh đi tiếp tuần tự như một lệnh thông thường. |

**Lưu ý về tên:** `F_s` còn được gọi là *transfer function*, *transfer operator* hoặc *hàm truyền*. “Trạng thái” không nhất thiết là một map `tên biến → giá trị`; có thuật toán chỉ lưu tập bit, có thuật toán lưu miền khoảng số, trạng thái tài nguyên hay quan hệ phức tạp giữa các biến.

## 3. Từ câu lệnh sang khối cơ bản và CFG

**Khối cơ bản** (*basic block*) là một chuỗi thao tác có một điểm đi vào, thực hiện tuần tự tới cuối khối mà không rẽ nhánh ở giữa. Trong IR, khối có thể chứa nhiều lệnh nhỏ hơn một câu Java. Một **CFG** nối các khối bằng cạnh biểu thị đường chuyển điều khiển khả dĩ.

Cho khối `B` gồm ba câu `s1`, `s2`, `s3`:

```text
IN[B] -> s1 -> s2 -> s3 -> OUT[B]
```

Phân tích xuôi áp dụng các hàm theo thứ tự chạy:

\[
F_B = F_{s3} \circ F_{s2} \circ F_{s1}, \qquad
\operatorname{OUT}[B] = F_B(\operatorname{IN}[B]).
\]

Điều này có nghĩa `F_s1` được áp dụng **đầu tiên**, rồi đến `F_s2`, cuối cùng `F_s3`. Ký hiệu hợp thành hàm có thể gây nhầm nếu đọc từ trái sang phải, vì vậy có thể ghi thành các bước:

```text
state = IN[B]
state = F_s1(state)
state = F_s2(state)
state = F_s3(state)
OUT[B] = state
```

Nếu một khối có nhiều cạnh ra do điều kiện, trạng thái trước điều kiện có thể phải được **tinh chỉnh riêng theo từng cạnh**. Với một số phân tích cổ điển, mọi cạnh ra nhận cùng `OUT[B]`; với phân tích nullability có phân biệt nhánh, ta dùng `OUT[B → successor]` hoặc hàm lọc điều kiện cho từng cạnh.

### 3.1. Hợp nhất trạng thái ở điểm nhiều đường đi cùng đến

Ở đầu khối `B` có nhiều tiền nhiệm, phân tích xuôi phải tổng hợp thông tin từ từng tiền nhiệm. Công thức tổng quát là:

\[
\operatorname{IN}[B] = \bigsqcup_{P\in\operatorname{Pred}(B)}
\operatorname{OUT}[P].
\]

Ký hiệu `⊔` (join) biểu diễn **phép hợp nhất theo miền trừu tượng**, không luôn là hợp tập hợp thông thường. Với phân tích dạng tập các khả năng (*may analysis*), join thường là phép hợp `∪`. Với một miền có thứ tự khác, phép join được định nghĩa theo ý nghĩa và quan hệ thứ tự của chính miền đó.

Ví dụ cho nullability:

```text
NULL     ⊔ NON_NULL  = MAYBE_NULL
NON_NULL ⊔ NON_NULL  = NON_NULL
NULL     ⊔ NULL      = NULL
⊥        ⊔ NON_NULL  = NON_NULL
```

Nghĩa là: nếu một đường đến mang `NULL` và một đường đến mang `NON_NULL`, sau khi nhập nhánh phải giữ khả năng **cả hai**. Nếu chỉ giữ `NON_NULL`, phân tích có thể bỏ sót NPE. Nếu chỉ giữ `NULL`, nó có thể sinh cảnh báo không phản ánh các đường khác.

### 3.2. Thông tin biên ở đầu phương thức

Không thể tính `IN[entry]` bằng cách hợp các tiền nhiệm nếu khối entry **không có tiền nhiệm**. Phân tích cần đặt **điều kiện biên** (*boundary condition*): chẳng hạn `input` có thể null, các tham số có giá trị không xác định, tài nguyên chưa mở hoặc các định nghĩa tham số đã tồn tại tại entry.

Phải phân biệt:

- **`⊥`:** trạng thái không tới được trong một số miền; thường dùng để khởi tạo phần CFG chưa khám phá.
- **`Unknown`/`MAYBE_NULL`/`⊤`:** điểm tới được nhưng thông tin quá thô; không đồng nghĩa không thể tới.
- **Giá trị biên:** giả định được cung cấp tại entry, có thể bao gồm hợp đồng `@NonNull`, giá trị tham số hoặc trạng thái ngoài hàm.

Khởi tạo mọi biến thành “chắc chắn không null” chỉ để có ít cảnh báo sẽ **không đúng** khi hợp đồng thực tế cho phép `null`. Ngược lại, mọi tham số `String` đều bị coi chắc chắn `null` cũng sai. Đầu vào phải dựa vào kiểu và hợp đồng được hỗ trợ.

## 4. Ví dụ Java có hai nhánh: tính `IN`, `OUT` và tinh chỉnh theo điều kiện

Xét hàm Java 11+ dưới đây:

```java
static int displayLength(String input, boolean fallback) {
    String text = input;          // s1
    if (fallback) {
        text = "anonymous";       // s2
    }
    if (text == null) {           // s3
        return 0;
    }
    return text.length();         // s4
}
```

Giả sử **không có hợp đồng** bảo đảm `input` khác null. Ta dùng miền `NULL`, `NON_NULL`, `MAYBE_NULL` và chỉ quan tâm trạng thái nullability của `text`. Khi bắt đầu, `input = MAYBE_NULL`.

### 4.1. Dựng CFG

```text
B0: text = input                // s1
    if (fallback) goto B1 else B2

B1: text = "anonymous"         // s2
    goto B2

B2: if (text == null) goto B3 else B4  // s3

B3: return 0

B4: return text.length()       // s4
```

```mermaid
flowchart TD
    B0["B0: text = input"] --> C{"fallback?"}
    C -->|Đúng| B1["B1: text = anonymous"]
    C -->|Sai| B2{"B2: text == null?"}
    B1 --> B2
    B2 -->|Đúng| B3["B3: return 0"]
    B2 -->|Sai| B4["B4: text.length()"]
```

### 4.2. Tính trạng thái qua từng khối

Trước `s1`, `text` chưa được khởi tạo, nên không có trạng thái nullability hữu ích cho chính biến đó; câu lệnh `s1` tạo trạng thái của `text` từ `input`. Các bước quan trọng:

| Điểm | Trạng thái của `text` | Lý do |
| --- | --- | --- |
| Sau `B0` | `MAYBE_NULL` | `s1` sao chép trạng thái của `input`. |
| `IN[B1]` | `MAYBE_NULL` | Nhánh `fallback == true` không làm thay đổi `text` trước `B1`. |
| `OUT[B1]` | `NON_NULL` | `s2` gán một chuỗi literal khác null. |
| `IN[B2]` | `MAYBE_NULL` | Hợp nhánh bỏ qua `B1` (`MAYBE_NULL`) và nhánh qua `B1` (`NON_NULL`). |
| Cạnh `B2 → B3` | `NULL` | Đường mà `text == null` đúng. |
| Cạnh `B2 → B4` | `NON_NULL` | Đường mà `text == null` sai. |
| `IN[B4]` | `NON_NULL` | `B4` chỉ nhận điều khiển từ cạnh không null. |

Điểm đáng chú ý: **`IN[B2] = MAYBE_NULL` không có nghĩa lời gọi `text.length()` không an toàn**. Lời gọi nằm ở `B4`, sau điều kiện đã chia thành hai cạnh. Khi đến `B4`, `text` được biết là `NON_NULL`, nên đây không phải đường gây NPE do `text` null trong mô hình này.

Nếu một analyzer dùng cùng `OUT[B2] = MAYBE_NULL` cho cả hai cạnh mà không tinh chỉnh theo nhánh, nó có thể cảnh báo NPE sai ở `B4`. Một bộ phân tích *path-sensitive* hoặc ít nhất có **edge refinement** cho điều kiện `text == null` có thể loại bỏ cảnh báo đó.

### 4.3. Thay đổi mã để thấy `F_s` tác động tới cảnh báo

Giờ xét phiên bản đã thay điều kiện:

```java
static int unsafeDisplayLength(String input, boolean fallback) {
    String text = input;
    if (fallback) {
        text = null;        // F_s đặt text := NULL, khác hoàn toàn literal trước.
    }
    return text.length();  // Có đường tới đây với text == NULL.
}
```

`OUT` của nhánh `fallback == true` nay là `NULL`, còn nhánh `false` mang `MAYBE_NULL`. Trạng thái nhập nhánh vẫn `MAYBE_NULL`, và **không có phép kiểm tra null bảo vệ** lời gọi cuối. Vì vậy, cảnh báo NPE là có cơ sở. Chỉ một phép gán khác đã thay đổi hàm chuyển trạng thái, kéo theo kết luận cuối cùng.

## 5. `GEN/KILL` là một dạng hàm chuyển trạng thái chuyên biệt

Không phải mọi phân tích đều dùng `GEN/KILL`, nhưng cặp tập này rất phổ biến trong những phân tích cổ điển như **reaching definitions**.

Đối với biến cục bộ đơn giản, `GEN[B]` là những định nghĩa được tạo trong khối `B` và còn hiệu lực ở cuối khối. `KILL[B]` là các định nghĩa khác cho cùng biến mà phép gán trong `B` ghi đè. Hàm truyền khối là:

\[
\operatorname{OUT}[B] = \operatorname{GEN}[B] \cup
\left(\operatorname{IN}[B] \setminus \operatorname{KILL}[B]\right).
\]

Trong reaching definitions cơ bản, trạng thái là **tập vị trí định nghĩa**, nên phép hợp nhất tiền nhiệm là `∪`:

\[
\operatorname{IN}[B] = \bigcup_{P\in\operatorname{Pred}(B)}\operatorname{OUT}[P].
\]

### 5.1. Ví dụ tính tay

```java
static int selectLimit(boolean strict) {
    int limit = 4;      // d1
    if (strict) {
        limit = 2;      // d2
    }
    return limit;       // u1
}
```

Chia thành bốn khối:

```text
B0: limit = 4  (d1) ---> B1: if (strict)
                               | Đúng           | Sai
                               v                |
                          B2: limit = 2 (d2)    |
                               |                |
                               +------v---------+
                                   B3: return limit (u1)
```

Tập tất cả định nghĩa cho `limit` là `D = {d1, d2}`:

| Khối | `GEN` | `KILL` | `IN` | `OUT` |
| --- | --- | --- | --- | --- |
| `B0` | `{d1}` | `{d2}` | `∅` | `{d1}` |
| `B1` | `∅` | `∅` | `{d1}` | `{d1}` |
| `B2` | `{d2}` | `{d1}` | `{d1}` | `{d2}` |
| `B3` | `∅` | `∅` | `{d1, d2}` | `{d1, d2}` |

Tại `B3`, `IN` phải chứa cả `{d1, d2}`: nếu `strict` sai, định nghĩa `d1` tới `return`; nếu đúng, `d2` tới `return`. **Không thể** chỉ lấy trạng thái của khối vừa xuất hiện ngay trước `return` trong văn bản. Thứ tự dòng không thay cho CFG.

Lưu ý: `KILL[B0] = {d2}` là định nghĩa trên **toàn vũ trụ** của biến `limit`, dù `d2` nằm ở dòng sau. Ý nghĩa của `KILL` chỉ là: nếu một định nghĩa khác cho `limit` có trong trạng thái đi vào khối thì phép gán của khối sẽ loại bỏ nó. Điều đó không ngụ ý `d2` thực sự chạy trước `d1`.

### 5.2. Đọc trước, ghi sau

```java
int count = 3;       // d1
count = count + 1;   // u1 ở vế phải, sau đó mới tới d2 ở vế trái
System.out.println(count); // u2
```

Tại `u1`, định nghĩa có thể tới là `{d1}`. Sau phép gán `d2`, trạng thái là `{d2}`, và đó là nguồn tới `u2`. Nếu một engine áp dụng `KILL` **trước khi** xử lý vế phải của phép gán và cho rằng `u1` đọc `d2` mới, engine đã mô hình hóa sai thứ tự đánh giá.

## 6. Phân tích ngược: `IN` và `OUT` vẫn chỉ vị trí trước/sau

Một số câu hỏi cần suy luận **từ tương lai về quá khứ**. Chẳng hạn, liveness hỏi: “Giá trị hiện có của biến này **có thể được đọc về sau** trước khi bị ghi đè không?”. Phân tích liveness thường là **phân tích ngược** (*backward analysis*).

**Điểm dễ nhầm:** trong phân tích ngược, `IN[B]` vẫn là trạng thái **trước** khối và `OUT[B]` vẫn là trạng thái **sau** khối. Chỉ có *hướng truyền thông tin* và vai trò đầu vào của hàm truyền là thay đổi.

Với phân tích ngược:

\[
\operatorname{OUT}[B] = \bigsqcup_{S\in\operatorname{Succ}(B)}\operatorname{IN}[S],
\qquad
\operatorname{IN}[B] = F_B(\operatorname{OUT}[B]).
\]

Đối với **liveness** theo tập biến:

\[
\operatorname{IN}[B] = \operatorname{USE}[B] \cup
\left(\operatorname{OUT}[B] \setminus \operatorname{DEF}[B]\right).
\]

`USE[B]` gồm biến được đọc trước khi có định nghĩa nào của nó trong khối; `DEF[B]` gồm biến được định nghĩa trong khối theo cách phù hợp với quy tắc của phân tích. Công thức này được dùng với việc tính các tập `USE/DEF` nhất quán, không đơn giản là mọi chữ xuất hiện ở khối.

### 6.1. Ví dụ tính ngược từng câu lệnh

```java
int x = 10;      // s1
int y = x + 1;   // s2
consume(y);      // s3
```

Chỉ theo dõi hai biến cục bộ `x`, `y`; giả sử không có lệnh sau `s3` sử dụng chúng. Ta bắt đầu bằng tập biến sống sau `s3` là `∅`, rồi đi ngược:

| Câu lệnh | `OUT[s]` (sống sau câu lệnh) | `IN[s]` (sống trước câu lệnh) | Lý do |
| --- | --- | --- | --- |
| `s3: consume(y)` | `∅` | `{y}` | Lời gọi cần đọc `y`. |
| `s2: y = x + 1` | `{y}` | `{x}` | Ghi `y` loại giá trị cũ của `y`; vế phải đọc `x`. |
| `s1: x = 10` | `{x}` | `∅` | Ghi `x` tạo giá trị mới; giá trị cũ không còn cần. |

Tại `s2`, nếu chỉ đọc trạng thái xuôi mà dùng công thức liveness sai hướng, ta sẽ kết luận sai biến nào cần giữ. **Định hướng bài toán** quyết định phương trình, dù nhãn `IN/OUT` vẫn nhất quán với vị trí trong chương trình.

### 6.2. Bảng so sánh nhanh

| Đặc điểm | Phân tích xuôi | Phân tích ngược |
| --- | --- | --- |
| Hướng lan truyền | Từ entry về phía exit | Từ exit về phía entry |
| Hợp nhất ở đâu? | `IN[B]` từ `OUT` của tiền nhiệm | `OUT[B]` từ `IN` của kế nhiệm |
| Hàm truyền khối | `OUT[B] = F_B(IN[B])` | `IN[B] = F_B(OUT[B])` |
| Ví dụ | Reaching definitions, một số phân tích nullability, taint | Liveness, một số phân tích dữ liệu cần thiết |
| Cách duyệt câu lệnh trong khối | Theo thứ tự thực thi | Theo thứ tự ngược để tính thông tin cần trước mỗi lệnh |

Trong các tài liệu lý thuyết, **meet operator** có thể dùng làm tên tổng quát cho phép kết hợp tại điểm nhập luồng. Đừng suy ra “meet” luôn là giao tập hợp. Cần đọc **miền trừu tượng, quan hệ thứ tự và bài toán may/must** trước khi chọn `∪`, `∩` hay phép kết hợp khác.

## 7. Vòng lặp và điểm cố định: vì sao phải tính nhiều lượt?

CFG có vòng lặp tạo **cạnh quay lại**. Thông tin ở đầu vòng lặp vừa đến từ điểm khởi tạo vừa có thể đến từ lần lặp trước. Một lượt duyệt tuần tự thường không đủ.

```java
static int countSteps(java.util.function.BooleanSupplier keepGoing) {
    int steps = 0;                 // d0
    while (keepGoing.getAsBoolean()) {
        steps = steps + 1;         // d1: vừa đọc vừa gán steps
    }
    return steps;
}
```

Để minh họa **reaching definitions**, ta bỏ qua các biến không liên quan và chỉ xét hai vị trí định nghĩa của `steps`: `d0`, `d1`. CFG tối giản:

```mermaid
flowchart TD
    E["B0: steps = 0 (d0)"] --> H{"B1: keepGoing?"}
    H -->|Đúng| L["B2: steps = steps + 1 (d1)"]
    L --> H
    H -->|Sai| X["B3: return steps"]
```

Áp dụng `GEN/KILL`:

```text
B0: GEN={d0}, KILL={d1}  -> OUT[B0]={d0}
B1: GEN=∅,    KILL=∅     -> OUT[B1]=IN[B1]
B2: GEN={d1}, KILL={d0}  -> OUT[B2]={d1}
B3: GEN=∅,    KILL=∅     -> OUT[B3]=IN[B3]
```

Tại đầu `B1`, có hai tiền nhiệm: `B0` (lần đến đầu tiên) và `B2` (đường quay lại). Vì vậy:

\[
\operatorname{IN}[B1] = \operatorname{OUT}[B0]\cup\operatorname{OUT}[B2].
\]

| Lượt lan truyền | `IN[B1]` | Diễn giải |
| --- | --- | --- |
| Ban đầu sau khi tính `B0` | `{d0}` | Chưa nhận kết quả từ cạnh quay lại. |
| Sau khi tính được `OUT[B2]` | `{d0, d1}` | Có thêm khả năng `steps` đã được gán trong thân vòng lặp. |
| Lặp tiếp đến ổn định | `{d0, d1}` | Không xuất hiện định nghĩa mới; đạt điểm cố định. |

Ở vế phải của `steps = steps + 1`, `steps` có thể đến từ `d0` ở lượt đầu hoặc từ `d1` của lần lặp trước. Ở `return`, `steps` có thể đến từ `d0` (vòng lặp chạy 0 lần) hoặc `d1` (chạy một hay nhiều lần). Kết quả của bài toán là **tập vị trí gán**, không phải số lượt lặp hay giá trị chính xác của `steps`.

### 7.1. Giả mã worklist cho phân tích xuôi

```text
Khởi tạo trạng thái IN/OUT của các khối theo miền phân tích.
Thiết lập giá trị biên cho entry.
Đưa các khối cần xử lý vào worklist.

while worklist chưa rỗng:
    B = lấy một khối ra
    newIN = join(OUT[tiền_nhiệm])
    nếu B là entry: kết hợp đúng điều kiện biên của bài toán
    newOUT = F_B(newIN)

    nếu IN[B] hoặc OUT[B] thay đổi:
        lưu trạng thái mới
        đưa các khối kế nhiệm chịu ảnh hưởng vào worklist
```

Khi dùng hàm chuyển theo cạnh, `join` sẽ lấy **trạng thái trên từng cạnh tiền nhiệm** thay vì một `OUT` chung. Với phân tích ngược, hướng lan truyền worklist và cách tính `IN/OUT` được đảo tương ứng.

Một bài toán trên **miền hữu hạn**, với hàm truyền đơn điệu (*monotone*) và cách khởi tạo/hợp nhất thích hợp, có thể hội tụ đến điểm cố định. Với các miền như khoảng số có vô hạn giá trị, bộ phân tích có thể cần **widening** hoặc chiến lược khác để bảo đảm kết thúc. Không nên tuyên bố mọi phép lặp trạng thái đều tự hội tụ trong thời gian hữu hạn mà không xét miền và thuật toán.

### 7.2. Vì sao hàm truyền cần đơn điệu?

Một hàm `F` được gọi là **đơn điệu** nếu khi thông tin trừu tượng đầu vào tăng theo thứ tự đã chọn, kết quả không đi ngược thứ tự đó:

\[
a \sqsubseteq b \Longrightarrow F(a) \sqsubseteq F(b).
\]

Ở đây `⊑` là thứ tự của **miền trừu tượng**, thường thể hiện độ bao phủ hoặc mức độ chính xác của tập trạng thái có thể xảy ra. Tính đơn điệu hỗ trợ thuật toán lặp đạt điểm cố định ổn định; **nó không đồng nghĩa** kết quả sẽ không bao giờ có false positive. Độ chính xác còn phụ thuộc mức trừu tượng và mô hình ngữ nghĩa chương trình.

## 8. Các phép hợp nhất khác nhau: may, must, hằng số và khoảng giá trị

**Không có một phép `join` cố định cho mọi phân tích.** Cần xác định câu hỏi của bài toán trước khi áp dụng công thức.

### 8.1. Bài toán may và must

- **May analysis:** quan tâm “điều này **có thể** xảy ra trên ít nhất một đường đi không?”. Với tập khả năng, phép hợp ở điểm nhập nhánh thường là `∪`. Reaching definitions và liveness là ví dụ kinh điển.
- **Must analysis:** quan tâm “điều này **chắc chắn đúng trên mọi đường đi** đến đây không?”. Với tập sự kiện chắc chắn, phép kết hợp thường là `∩`, cùng điều kiện biên và phép khởi tạo phù hợp. Available expressions là một ví dụ.

Với **definite assignment** của biến cục bộ Java, một nhánh có gán biến nhưng nhánh còn lại không có thì không được đọc biến sau điểm nhập nhánh; muốn cho phép đọc, phải bảo đảm **mọi đường điều khiển hợp lệ** đều đã gán.

```java
static int invalid(boolean enabled) {
    int value;
    if (enabled) {
        value = 10;
    }
    return value; // Java báo lỗi: value có thể chưa được khởi tạo.
}
```

Không thể dùng tập may định nghĩa `{value = 10}` để kết luận `value` chắc chắn đã được gán ở dòng `return`.

### 8.2. Truyền hằng và miền giá trị

Một miền truyền hằng có thể dùng các phần tử:

```text
⊥             : chưa có trạng thái thực thi tới điểm này
Const(v)       : chắc chắn mang hằng v
⊤ / Unknown    : không suy ra một hằng duy nhất
```

Khi hai nhánh nhập lại:

```text
Const(5) ⊔ Const(5) = Const(5)
Const(5) ⊔ Const(7) = Unknown
⊥        ⊔ Const(5) = Const(5)
```

Ví dụ:

```java
int amount;
if (promo) {
    amount = 5;
} else {
    amount = 7;
}
consume(amount);
```

Ở điểm `consume(amount)`, reaching definitions giữ **hai phép gán**, trong khi miền constant propagation giản lược trả `Unknown` vì không có hằng duy nhất. Nếu dùng miền **khoảng số**, ta có thể suy ra `amount ∈ [5, 7]`. Miền khoảng này cũng chứa `6` dù trong ví dụ đó `6` không xảy ra: đó là một phép xấp xỉ có kiểm soát.

Một bài toán **quan hệ** giữa các biến, chẳng hạn `x < y`, có thể cần miền trừu tượng phức tạp hơn từng biến độc lập. Khả năng kết luận do **miền và hàm truyền** quyết định, không chỉ do công cụ có CFG.

## 9. Áp dụng vào cảnh báo Java, tài nguyên và bảo mật

### 9.1. Cảnh báo null và false positive

```java
static int lengthOrZero(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Một bộ phân tích chỉ hợp mọi nhánh thành `MAYBE_NULL` trước khi xem điều kiện có thể cảnh báo NPE tại `.length()` dù nhánh null đã `return`. Để tránh false positive đó, nó phải mô hình hóa **điều kiện nhánh, cạnh ra và đường không thể đi tiếp**.

Ngược lại:

```java
static int unsafe(String value, boolean reset) {
    if (value == null) {
        return 0;
    }
    if (reset) {
        value = null;
    }
    return value.length();
}
```

Hàm truyền tại `value = null` đưa `value` trở lại `NULL` trên một đường đi. Nếu chỉ tìm xem đã có `if (value == null)` ở đâu đó, công cụ sẽ bỏ sót trường hợp `reset == true`. Dataflow phải tính trạng thái **tại đúng điểm gọi**.

### 9.2. Tài nguyên và cạnh ngoại lệ

```java
static String readLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Nếu `readLine()` ném `IOException`, điều khiển rời hàm trước khi `close()` chạy. Phân tích tài nguyên cần một miền trạng thái như `OPEN/CLOSED`, các hàm truyền cho `newBufferedReader`, `close` và **cạnh ngoại lệ** của lời gọi.

```java
static String readLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` bảo đảm lời gọi đóng theo cấu trúc ngôn ngữ sau khi tài nguyên được tạo thành công, kể cả khi có ngoại lệ. Phân tích không thể kết luận tài nguyên đã được giải phóng đúng trên mọi đường nếu IR bỏ qua đường ngoại lệ hoặc không hiểu cơ chế cleanup.

### 9.3. Taint analysis: trạng thái đi qua nhiều vị trí

```java
String userId = request.getParameter("id");
String sql = "SELECT * FROM users WHERE id = '" + userId + "'";
statement.executeQuery(sql);
```

Một phân tích taint có thể mô hình hóa:

```text
IN tại getParameter  : chưa có nhãn cho userId
OUT sau getParameter : userId = TAINTED
OUT sau nối chuỗi    : sql = TAINTED
IN tại executeQuery  : sql = TAINTED
```

Cảnh báo SQL injection có cơ sở khi công cụ biết nguồn dữ liệu từ request, quy tắc lan truyền qua nối chuỗi và `Statement.executeQuery(String)` là sink nhạy cảm. Chỉ tính IN/OUT của các biến **không đủ** nếu thiếu thông tin về API, kiểu dữ liệu và hợp đồng bảo mật.

Cách xử lý điển hình với **giá trị** của tham số SQL là dùng `PreparedStatement` và placeholder, ví dụ `WHERE id = ?` kết hợp `setString(1, userId)`. Không nên chỉ xóa nhãn taint vì một hàm có tên `sanitize` nếu chưa chứng minh nó xử lý đúng ngữ cảnh sink. Taint analysis qua nhiều phương thức còn cần tóm tắt lời gọi, mô hình framework và theo dõi kết quả trả về.

## 10. Giới hạn khi mô hình hóa trạng thái Java thực tế

Mô hình “mỗi biến cục bộ có một giá trị trừu tượng” là bước đầu dễ học. Một bộ phân tích dùng trong dự án thật phải cân nhắc:

| Vấn đề | Tác động đến `F`, `IN/OUT` và phép hợp nhất |
| --- | --- |
| **Alias và heap** | `a.value` và `b.value` có thể là cùng một vị trí nếu `a == b`; một phép ghi có thể đổi trạng thái mà lời gọi khác đọc. |
| **Lời gọi không thấy thân** | Hàm có thể thay đổi tham số mutable, trường hoặc tài nguyên; cần contract/summary hay mô hình bảo thủ. |
| **Đa hình, reflection, thư viện** | Có nhiều đích gọi hoặc đích chưa xác định; không thể luôn dùng một `F` chính xác tuyệt đối. |
| **Ngoại lệ** | Một câu lệnh có thể đưa điều khiển tới nhiều handler/exit; mỗi cạnh cần trạng thái phù hợp. |
| **Ngắn mạch `&&`, `||`** | Vế phải có thể không chạy; phải giữ nhánh tương ứng trong CFG/IR. |
| **`finally`, tài nguyên** | Cleanup tác động tới trạng thái cả khi `return` hay `throw`. |
| **Vòng lặp và độ lớn miền** | Cần thuật toán hội tụ, đôi khi dùng widening; tính toán chính xác mọi giá trị có thể không khả thi. |
| **Đồng thời** | Các thread có thể làm thay đổi trạng thái chia sẻ; phân tích tuần tự phải nêu rõ giả định về interleaving và bộ nhớ. |
| **Bytecode JVM** | Operand stack, biến cục bộ theo slot, nhánh và bảng ngoại lệ phải được chuyển thành trạng thái/IR phù hợp. |

Ví dụ alias:

```java
static void example(Box a, Box b) {
    a.value = 10;
    b.value = 20;
    System.out.println(a.value);
}
```

Nếu `a` và `b` trỏ cùng đối tượng, giá trị đọc cuối là `20`; nếu khác đối tượng, là `10`. `F_s` cho lệnh `b.value = 20` không thể chỉ cập nhật “biến b” như một biến số độc lập; nó cần mô hình vị trí bộ nhớ và quan hệ alias. Công cụ bảo thủ có thể kết hợp cả khả năng khi chưa chứng minh được đối tượng khác nhau.

**Thực hành đọc cảnh báo:** kiểm tra miền phân tích nào đang dùng, `IN/OUT` ở đâu, nhánh nào có thể tới dòng bị báo, hàm truyền của phép gán/lời gọi ra sao và liệu mô hình thư viện có đầy đủ. Đây là cách đánh giá xem cảnh báo là lỗi thật, false positive do hợp nhất quá thô hay false negative do thiếu đường dữ liệu. Không có cảnh báo **không chứng minh** chương trình an toàn.

## 11. Triển khai trong IDE, build và CI

Những khái niệm `IN/OUT` là kiến thức nền của engine phân tích; người dùng công cụ không nhất thiết nhìn thấy chúng trực tiếp trong giao diện. Thay vào đó, báo cáo có thể hiển thị vị trí cảnh báo, chuỗi phép gán, đường đi từ nguồn dữ liệu đến điểm lỗi hoặc ghi chú về hợp đồng API.

| Nơi dùng | Điều nên kiểm tra | Ý nghĩa của việc hiểu IN/OUT |
| --- | --- | --- |
| **IDE** | Cảnh báo tại lời gọi, nhánh bảo vệ, các phép gán liên quan | Giúp tự kiểm tra trạng thái trước lệnh bị báo, tránh sửa một dòng mà không xét nhánh. |
| **Build** | Công cụ đã được cấu hình và nhận đủ source/classpath/bytecode chưa | Thiếu mô hình kiểu/lời gọi có thể làm kết quả dataflow không đầy đủ. |
| **CI** | Quy tắc nào chặn thay đổi, bằng chứng nào cho vấn đề mới | Đánh giá cảnh báo có đường đi và hợp đồng rõ trước khi fail build hoặc suppress. |

Một lệnh như `mvn verify` hoặc `gradlew check` **không tự kích hoạt mọi dạng dataflow analysis**. Các plugin hay tác vụ kiểm tra phải được cấu hình vào lifecycle/task graph. Những công cụ khác nhau có thể dùng SSA, symbolic execution, abstract interpretation hoặc solver khác nhau, và không phải công cụ nào cũng trình bày tập `IN/OUT` công khai.

Với một cảnh báo quan trọng, hãy dùng test nhằm tái hiện trường hợp nghi ngờ (nếu khả thi), sửa nguyên nhân, chạy lại analyzer cùng cấu hình và ghi lý do rõ ràng nếu phải chấp nhận ngoại lệ. Mục đích là bảo đảm hành vi và hợp đồng, không chỉ giảm số cảnh báo bằng mọi giá.

## 12. Bài tập có đáp án

### Bài 1. Phân biệt trạng thái trước và sau phép gán

```java
int x = 3;    // s1
x = x + 2;   // s2
consume(x);  // s3
```

Giả sử phân tích truyền hằng và không có ngoại lệ. **Tại `s2`, `IN` và `OUT` của `x` là gì?**

**Đáp án:** `IN[s2]` là `Const(3)`; vế phải đọc giá trị `3`, cộng `2`, và `OUT[s2]` là `Const(5)`. Ở `s3`, giá trị suy ra được là `5`. Phải dùng trạng thái trước phép gán để đánh giá vế phải.

### Bài 2. Hợp nhất hai đường điều khiển

```java
String name;
if (useDefault) {
    name = "guest";
} else {
    name = input;
}
consume(name);
```

Biết `input = MAYBE_NULL`. **Trạng thái nullability `IN` tại `consume(name)` là gì?**

**Đáp án:** Nhánh `useDefault` gán `NON_NULL`, nhánh còn lại gán `MAYBE_NULL`; hợp nhất `NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL`. Nếu `consume` đòi hỏi đối số không null, cần kiểm tra hoặc thay hợp đồng/luồng xử lý; một cảnh báo có thể có căn cứ.

### Bài 3. Phương trình `GEN/KILL`

Giả sử `D = {d1, d2}`, khối `B` có `IN[B] = {d1, d2}`, `GEN[B] = {d2}`, `KILL[B] = {d1}`. **Tính `OUT[B]`.**

**Đáp án:** `OUT[B] = {d2} ∪ ({d1, d2} − {d1}) = {d2}`. `d1` bị loại vì khối ghi đè cùng biến; `d2` còn hiệu lực ở cuối khối.

### Bài 4. Phân tích ngược

```java
int a = 4;     // s1
int b = a * 2; // s2
print(b);      // s3
```

Chỉ xét `a`, `b` và giả sử không có điểm dùng nào sau `s3`. **Trong liveness, `OUT[s2]` và `IN[s2]` là gì?**

**Đáp án:** `OUT[s2] = {b}` vì `s3` đọc `b`; `IN[s2] = {a}` vì `s2` dùng `a` để tính và định nghĩa lại `b`. Phân tích đi ngược nhưng `IN` vẫn là vị trí trước câu lệnh.

### Bài 5. Vì sao vòng lặp cần lặp thuật toán?

```java
int n = 0;            // d0
while (more()) {
    n = n + 1;        // d1
}
return n;
```

**Tập reaching definitions của `n` ở đầu thân vòng lặp và tại `return n` là gì?**

**Đáp án:** Khi tính đến cạnh quay lại, cả hai điểm đều có thể nhận `{d0, d1}`. `d0` cấp giá trị ở lần lặp đầu (và tại `return` nếu vòng lặp không chạy), `d1` có thể cấp giá trị ở những lần lặp sau (và tại `return` nếu đã chạy). Một lượt truyền thông tin chưa xét cạnh quay lại sẽ thiếu `d1`.

### Bài 6. Phát hiện lỗi theo nhánh

```java
static int score(String text, boolean erase) {
    if (text == null) {
        return 0;
    }
    if (erase) {
        text = null;
    }
    return text.length();
}
```

**Một công cụ chỉ kiểm tra xem từng có nhánh `text == null` sẽ bỏ sót điều gì?**

**Đáp án:** Sau nhánh đầu, `text = NON_NULL`; trên đường `erase == true`, hàm truyền của phép gán đưa nó thành `NULL`. Đến dòng cuối, hai đường nhập lại làm trạng thái `MAYBE_NULL`. Có đường ném `NullPointerException`; muốn phát hiện phải tính `IN/OUT` theo từng phép gán và nhánh.

## 13. Ghi nhớ

1. `IN` là trạng thái **trước**, `OUT` là trạng thái **sau** một câu lệnh/khối, dù phân tích tiến hành xuôi hay ngược.
2. Hàm chuyển `F_s` mô tả **tác động trừu tượng** của câu lệnh lên trạng thái; hàm truyền khối là hợp thành các hàm của những lệnh bên trong.
3. Điểm nhập nhánh cần phép hợp nhất theo **miền trừu tượng**. `∪`, `∩`, phép `join` nullability hoặc join hằng số đều phục vụ những câu hỏi khác nhau.
4. Với **phân tích xuôi**, `IN` nhận thông tin từ tiền nhiệm và `OUT = F(IN)`. Với **phân tích ngược**, `OUT` nhận thông tin từ kế nhiệm và `IN = F(OUT)`.
5. `GEN/KILL` là cách viết đặc biệt của hàm truyền cho một số phân tích dạng tập, không phải khuôn mẫu bắt buộc của mọi analyzer.
6. Vòng lặp cần tính đến **cạnh quay lại và điểm cố định**; điều kiện biên, tính đơn điệu, miền hữu hạn hoặc kỹ thuật widening giúp điều khiển việc hội tụ.
7. Tính đúng và độ chính xác phụ thuộc **kiểu, nhánh, lời gọi, ngoại lệ, alias và mô hình API**, đặc biệt khi phát hiện NPE, rò rỉ tài nguyên hoặc đường dữ liệu bảo mật.

**Kết luận:** Hiểu `IN`, `OUT` và hàm chuyển trạng thái giúp đọc một chương trình như quá trình truyền thông tin qua CFG: **trạng thái đến từ đâu, câu lệnh biến đổi nó thế nào và điều gì còn đúng sau khi các nhánh hợp lại**. Đây là cách tư duy nền tảng để giải thích cảnh báo phân tích tĩnh Java, nhận diện giới hạn của công cụ và đưa kiểm tra chất lượng vào IDE, build và CI một cách có cơ sở.
