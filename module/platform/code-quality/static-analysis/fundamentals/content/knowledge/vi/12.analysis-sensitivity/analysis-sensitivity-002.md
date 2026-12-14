# Độ nhạy theo đường đi (path sensitivity)

## 1. Vấn đề: cùng một dòng mã, nhưng các đường đi mang thông tin khác nhau

Trong Java, một dòng lệnh có thể được thực thi sau nhiều nhánh `if`, vòng lặp hoặc lời gọi phương thức. Nếu bộ phân tích tĩnh gộp mọi trạng thái tại một điểm thành một trạng thái tổng quát, nó có thể **quên mối quan hệ giữa các quyết định nhánh**. Điều này ảnh hưởng đến cảnh báo truy cập `null`, chia cho `0`, chỉ số mảng, điều kiện không thể thỏa và cả đường lan truyền dữ liệu không tin cậy đến vị trí nguy hiểm.

**Độ nhạy theo đường đi (path sensitivity)** là khả năng của một phép phân tích **phân biệt những đường thực thi khác nhau** và sử dụng điều kiện đã xảy ra trên từng đường để suy luận tại điểm cần kiểm tra. Ngược lại, phân tích **không nhạy theo đường đi (path-insensitive)** thường hợp nhất thông tin từ các nhánh mà không giữ đủ mối liên hệ giữa các quyết định.

Bài học thuộc chương **Độ nhạy phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, hướng tới việc hiểu phân tích tĩnh mã nguồn và bytecode Java từ CFG, data-flow, diễn giải trừu tượng đến cảnh báo bảo mật. Path sensitivity có thể giúp giảm **false positive** khi dùng công cụ trong IDE, build và CI; tuy nhiên nó cũng làm tăng số trạng thái cần xem và không tự bảo đảm mọi lỗi đều được phát hiện.

Sau bài học, bạn cần có thể:

1. Giải thích path-sensitive và path-insensitive khác nhau ở điểm nào, không nhầm với flow sensitivity hoặc context sensitivity.
2. Viết **điều kiện đường đi (path condition)** cho một chuỗi nhánh, nhận ra đường khả thi và đường không khả thi.
3. Theo dõi trạng thái biến theo từng đường và giải thích tại sao phép **join** có thể làm mất tương quan.
4. Phân tích các trường hợp Java liên quan đến `null`, short-circuit, gán lại, ngoại lệ, vòng lặp và tác dụng phụ.
5. Biết giới hạn của phân tích nhạy đường đi, các chiến lược cân bằng hiệu năng và cách đánh giá một cảnh báo thực tế.

## 2. Ví dụ cốt lõi: cảnh báo NPE sai vì gộp hai nhánh

Xét đoạn mã sau:

```java
static int lengthIfReady(boolean ready) {
    String message;
    int status;

    if (ready) {
        message = "ok";
        status = 1;
    } else {
        message = null;
        status = 0;
    }

    if (status == 1) {
        return message.length();
    }
    return 0;
}
```

Xét các đầu vào hợp lệ của `ready`:

| `ready` | `message` sau nhánh đầu | `status` sau nhánh đầu | Có chạy `message.length()`? | Có NPE tại dòng đó? |
| --- | --- | ---: | --- | --- |
| `true` | `"ok"`, khác `null` | `1` | Có | Không |
| `false` | `null` | `0` | Không | Không |

**Không tồn tại đường thực thi** nào trong ví dụ khiến `status == 1` và `message == null` đồng thời đúng tại dòng `message.length()`. Vậy phép đọc độ dài này an toàn về khả năng `null` trên mọi đường đi của chính phương thức được nêu.

Tuy nhiên, một bộ phân tích **không nhạy đường đi** có thể thu được tại chỗ nhập hai nhánh:

```text
message = MaybeNull       // có thể null hoặc khác null
status  = [0, 1]          // khoảng giá trị bao cả 0 và 1
```

Đến `if (status == 1)`, miền khoảng thu hẹp được `status = [1, 1]`, nhưng **không tự suy ra `message = NonNull`**, vì thông tin về quan hệ `status == 1 ⇒ message != null` đã mất trong phép hợp các trạng thái độc lập. Công cụ có thể phát cảnh báo *possible null dereference*: đó là một **false positive do mất tương quan**, với giả định mã đúng như ví dụ và không có tác dụng phụ ngoài những gì nhìn thấy.

Phân tích **nhạy đường đi** giữ lại ít nhất hai trường hợp:

```text
Đường A: ready == true  ∧ status == 1 ∧ message != null
Đường B: ready == false ∧ status == 0 ∧ message == null
```

Khi đi theo cạnh `status == 1`, đường B bị loại vì mâu thuẫn, chỉ còn đường A. Đây là lợi ích trực tiếp của path sensitivity.

## 3. Các loại "độ nhạy" khác nhau

Đừng đánh đồng path sensitivity với những thuộc tính phân tích gần nhau:

| Khái niệm | Phân biệt điều gì? | Câu hỏi tiêu biểu |
| --- | --- | --- |
| **Flow sensitivity** | Trạng thái ở **những vị trí khác nhau** theo thứ tự luồng điều khiển | Giá trị `x` trước và sau `x = null` có khác nhau không? |
| **Path sensitivity** | Trạng thái của **những đường nhánh khác nhau** đi tới cùng vị trí | Sau `if/else`, quan hệ giữa `flag` và `x` còn được giữ không? |
| **Context sensitivity** | Các **ngữ cảnh gọi** cùng một phương thức | `identity(x)` trả lại thuộc tính của đúng đối số ở mỗi lần gọi không? |
| **Object sensitivity** | Ngữ cảnh dựa trên **đối tượng nhận** ở lời gọi instance | Lời gọi `service.run()` trên hai receiver có được phân biệt không? |
| **Field sensitivity** | Các **trường khác nhau** của một đối tượng | `user.name` và `user.token` có bị gộp thành cùng trạng thái không? |

Ví dụ của **flow sensitivity**:

```java
String value = "hello"; // value = NonNull tại đây
value = null;           // value = Null sau phép gán
```

Một phân tích flow-sensitive nhận ra trạng thái trước/sau phép gán khác nhau. Nhưng nó vẫn có thể **path-insensitive** nếu tại điểm nhập hai nhánh, nó gộp thông tin thành `MaybeNull` mà không nhớ mỗi nhánh gắn với điều kiện gì.

Tương tự, một công cụ có thể **path-sensitive trong nội bộ một phương thức nhưng context-insensitive khi đi qua lời gọi**. Khi ấy, các đường bên trong hàm được phân biệt nhưng giá trị trả về của nhiều lần gọi khác nhau vẫn bị gộp. Độ chính xác cần đánh giá theo **từng chiều** của phân tích, không chỉ nhãn chung "sensitive".

## 4. CFG và điều kiện đường đi (path condition)

### 4.1. Từ cạnh CFG đến một phép hội điều kiện

Một đồ thị luồng điều khiển (CFG) mô tả những khả năng chuyển giữa basic block; mỗi nhánh có thể gắn với điều kiện đúng/sai. Một **đường đi (path)** là chuỗi cạnh từ điểm vào tới một nút. **Path condition, viết tắt `PC`**, là phép hội các ràng buộc cần đúng để thực thi theo đường ấy.

```java
static String decide(int x) {
    if (x >= 10) {
        if (x < 20) {
            return "middle";
        }
        return "high";
    }
    return "low";
}
```

```mermaid
flowchart TD
    E["Entry: x = x₀"] --> A{"x >= 10?"}
    A -- "true" --> B{"x < 20?"}
    A -- "false" --> L["return low"]
    B -- "true" --> M["return middle"]
    B -- "false" --> H["return high"]
```

| Điểm kết thúc | Path condition | Giá trị mẫu chứng minh khả thi |
| --- | --- | --- |
| `"low"` | `x₀ < 10` | `x₀ = 3` |
| `"middle"` | `x₀ >= 10 ∧ x₀ < 20` | `x₀ = 15` |
| `"high"` | `x₀ >= 10 ∧ x₀ >= 20` | `x₀ = 25` |

Mỗi điều kiện trên **có nghiệm**, nên ba đường đều khả thi theo ngữ nghĩa Java. Chỉ việc có một chuỗi cạnh CFG **không bảo đảm** đường ấy có nghiệm; cần kiểm tra ràng buộc đường đi.

### 4.2. Đường có trong CFG nhưng không khả thi

```java
static void impossible(int count) {
    if (count > 100) {
        if (count < 0) {
            System.out.println("never reached");
        }
    }
}
```

CFG thô có chuỗi hai cạnh `true` dẫn tới `println`. Tuy nhiên:

```text
PC = (count > 100) ∧ (count < 0)
```

Không một giá trị `int` nào thỏa cả hai điều kiện, nên PC là **UNSAT**: đường không khả thi. Một bộ phân tích chỉ dựa vào sự tồn tại của cạnh CFG mà không kết hợp ràng buộc có thể cho rằng khối in là reachable và tạo báo cáo không cần thiết.

**Phân biệt:** *không có đường cấu trúc trong CFG* (ví dụ sau `return` vô điều kiện) và *có đường CFG nhưng PC mâu thuẫn* là hai lý do khác nhau khiến mã không chạy. Các thông báo `unreachable code` của trình biên dịch Java và các kết luận của analyzer có thể dựa trên những quy tắc không hoàn toàn giống nhau.

### 4.3. SAT, UNSAT và UNKNOWN

Khi analyzer dùng solver, một câu hỏi thường có dạng: "Có nghiệm cho `PC ∧ điều_kiện_lỗi` không?".

| Trạng thái solver | Ý nghĩa | Hệ quả phù hợp |
| --- | --- | --- |
| **SAT** | Công thức được mô hình hóa có một nghiệm | Có đường ứng viên; cần xem nghiệm có phản ánh đúng môi trường Java không. |
| **UNSAT** | Không có nghiệm trong mô hình | Có thể loại đường nếu mô hình và giả định chính xác. |
| **UNKNOWN / timeout** | Solver chưa kết luận | Không được coi là UNSAT hay tự suy ra chương trình an toàn. |

Phân tích path-sensitive **không bắt buộc phải dùng SMT**: công cụ cũng có thể dùng suy luận khoảng giá trị, nullness, các miền quan hệ, quy tắc logic hoặc giữ riêng những nhánh đã đi qua. Solver chỉ là một cách xác định tính khả thi của đường.

## 5. Trạng thái nhạy đường đi được biểu diễn như thế nào?

Một biểu diễn đơn giản là cặp `(PC, σ#)` trong đó:

- `PC` lưu điều kiện đường đi như `ready == true` hoặc `x >= 10 ∧ x < 20`.
- `σ#` là **môi trường trừu tượng**, ánh xạ biến tới thông tin như `x ∈ [0, 9]`, `name = NonNull` hay giá trị ký hiệu `x₀ + 1`.

```text
State A = (PC: ready,     message: NonNull, status: [1,1])
State B = (PC: ¬ready,    message: Null,    status: [0,0])
```

Khi gặp `if (status == 1)`, công cụ có thể tạo thêm điều kiện:

```text
State A + (status == 1): khả thi
State B + (status == 1): không khả thi → loại đường
```

Đây là **path splitting**. Nếu gộp hai trạng thái tại điểm join bằng một phép hợp không giữ nhánh riêng, công cụ có thể mất quan hệ giữa `ready`, `message` và `status`.

### 5.1. Phép join và mất tương quan

Trong miền tích đơn giản `Interval × Nullness`:

```text
([1,1], NonNull) ⊔ ([0,0], Null)
    = ([0,1], MaybeNull)
```

Kết quả chứa cả tổ hợp giả `status == 1, message == null`. Đây là xấp xỉ **bao trên**: mọi trạng thái thật vẫn được chứa, nhưng các trạng thái **không thể xảy ra** cũng có thể xuất hiện. Mất độ chính xác là hệ quả của miền và phép join, **không phải chứng cứ code thật sự bị lỗi**.

### 5.2. Disjunctive states và trace partitioning

Thay vì chỉ giữ một trạng thái sau join, công cụ có thể giữ một **tập trạng thái** (*disjunctive analysis*) hoặc phân vùng theo một vài điều kiện quan trọng (*trace partitioning*):

```text
Tại điểm join:
  { (ready, NonNull, status=1), (¬ready, Null, status=0) }
```

Khi gặp `status == 1`, nó loại trạng thái thứ hai, không cảnh báo NPE sai. Tuy nhiên, không phải mọi phân tích được gọi là path-sensitive đều giữ **toàn bộ** đường đi tới mọi nút. Một công cụ có thể giữ tối đa `k` trạng thái, chỉ phân biệt những nhánh gần đây hoặc gộp lại khi chạm giới hạn tài nguyên.

### 5.3. SSA và biến phiên bản hỗ trợ theo dõi đường

Trong một dạng biểu diễn trung gian **Static Single Assignment (SSA)**, mỗi lần gán tạo một phiên bản biến riêng. Hai nhánh:

```java
int v;
if (flag) v = 1;
else v = 2;
use(v);
```

có thể được mô tả khái niệm:

```text
if (flag) v1 = 1;
else      v2 = 2;
v3 = φ(v1, v2)
use(v3)
```

Hàm `φ` chọn giá trị từ tiền nhiệm tương ứng, **không phải một phương thức Java được thực thi**. SSA giúp lần theo nguồn gốc giá trị và cấu trúc nhập nhánh. Tuy nhiên, **chỉ chuyển sang SSA không tự làm một phân tích thành path-sensitive**: nếu phân tích vẫn hợp `v3` thành khoảng `[1,2]` và quên điều kiện `flag`, tương quan vẫn có thể mất.

## 6. Path sensitivity với `null` và các toán tử của Java

### 6.1. Nhánh thoát sớm giúp loại NPE

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Ở entry, `text` có thể là `null` hoặc khác `null`. Có hai đường:

```text
P1: text == null  → return 0
P2: text != null  → text.length()
```

Do P1 kết thúc trước lời gọi `length()`, **mọi đường đến lời gọi đều có `text != null`**. Một phân tích flow-sensitive đơn giản với lọc cạnh cũng có thể chứng minh điều này; không nhất thiết phải lưu một PC phức tạp. Đây là ví dụ quan trọng: **path sensitivity giúp giữ ràng buộc nhánh, nhưng mức độ kỹ thuật cần thiết phụ thuộc cấu trúc mã**.

### 6.2. Short-circuit: `&&` và `||` tạo đường đánh giá khác nhau

```java
static boolean valid(String name) {
    return name != null && !name.isBlank();
}
```

Trong Java, `&&` **không đánh giá vế phải** khi vế trái là `false`. Vì vậy, tại lời gọi `name.isBlank()` đã có điều kiện `name != null` từ vế trái. Không có đường mà `name == null` và vẫn thực hiện lời gọi này.

So sánh:

```java
static boolean unsafe(String name) {
    return name != null & !name.isBlank(); // '&' trên boolean đánh giá cả hai vế
}
```

`&` với toán hạng kiểu boolean là toán tử AND **không ngắn mạch**, nên `name == null` vẫn có thể dẫn đến `name.isBlank()` và gây `NullPointerException`. Phân tích chỉ nhìn biểu thức kết quả mà bỏ qua **thứ tự đánh giá** sẽ sai về đường có thể thực thi.

Tương tự, với `if (name == null || name.isEmpty())`, vế phải chỉ chạy khi `name != null`. Nhưng đổi `||` thành `|` kiểu boolean sẽ khiến cả hai vế được đánh giá.

### 6.3. Gán lại biến làm thay đổi điều kiện hợp lệ

```java
static int resetAndRead(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

Kiểm tra đầu tiên bảo đảm `text != null` **ngay sau** nhánh thoát. Nhưng khi `reset == true`, phép gán `text = null` làm thông tin cũ không còn đúng. Đường gây lỗi là:

```text
text_initial != null ∧ reset == true
  → text_after_assignment == null
  → text.length() ném NullPointerException
```

Chỉ giữ điều kiện `text != null` từ đầu mà **không cập nhật trạng thái khi gán** sẽ bỏ sót NPE. Trong symbolic execution, các phiên bản `text₀` và `text₁` giúp diễn đạt rằng phép gán đã tạo một giá trị mới. Với phân tích luồng dữ liệu thông thường, transfer function của phép gán phải cập nhật đúng nullness.

### 6.4. Boxing và unboxing có thể tạo lỗi trước phép so sánh

```java
static boolean enabled(Boolean flag) {
    return flag && true;
}
```

`flag` là kiểu tham chiếu `Boolean`; toán tử `&&` cần unbox thành `boolean`. Khi `flag == null`, lỗi có thể xảy ra **ngay lúc đánh giá vế trái**, trước khi có bất kỳ nhánh `true`/`false` nào để đi tiếp. Một phân tích nhạy đường đi phải tính cả những **phép chuyển kiểu ngầm** của Java, không chỉ các lời gọi phương thức xuất hiện rõ trên source.

### 6.5. Tràn số nguyên: không thể tùy tiện áp dụng đại số vô hạn

```java
static boolean isLarger(int x) {
    return x + 1 > x;
}
```

Với số nguyên toán học, điều kiện trên luôn đúng. Nhưng với `int` Java, khi `x == Integer.MAX_VALUE`, `x + 1` tràn thành `Integer.MIN_VALUE`; biểu thức trả `false`. Vậy đường `false` **khả thi**. Một analyzer dùng solver trên số nguyên không chặn rồi loại đường ấy như `UNSAT` có thể tạo **false negative** vì mô hình ngữ nghĩa sai, bất kể nó có path-sensitive đến đâu.

Khi mô hình bytecode JVM, cần xét chính xác độ rộng và dấu của kiểu nguyên thủy, phép cast, phép toán mảng, ngoại lệ và trạng thái heap. **Nhiều điều kiện đường đi không có nghĩa là mô hình đúng nếu phép toán bên trong không đúng với Java.**

## 7. Giữ tương quan qua nhiều biến, object và tác dụng phụ

### 7.1. Tính nhất quán của những lần đọc

```java
static void readTwice(java.util.concurrent.atomic.AtomicInteger counter) {
    if (counter.getAndIncrement() == 0) {
        if (counter.getAndIncrement() == 1) {
            System.out.println("Có thể in");
        }
    }
}
```

Nếu `counter` không `null`, ở một lần chạy đơn luồng bắt đầu với giá trị `0`, lời gọi đầu trả `0` rồi tăng thành `1`; lời gọi sau trả `1` rồi tăng thành `2`, nên cả hai điều kiện đều có thể đúng. Không thể xem hai kết quả của `getAndIncrement()` như **cùng một biến bất biến** chỉ vì cú pháp gọi giống nhau. Với môi trường có nhiều luồng, còn cần xét các khả năng tương tác theo ngữ nghĩa concurrency của Java.

Phân tích path-sensitive phải duy trì **trạng thái mới sau tác dụng phụ**. Nếu một công cụ giả định nhầm các lời gọi `getter` hoặc native là thuần túy, nó có thể cắt sai đường hoặc kết luận sai về giá trị.

### 7.2. Một điều kiện trên trường đối tượng có thể mất hiệu lực sau lời gọi

```java
class Holder {
    String text;

    void clear() {
        text = null;
    }

    int lengthAfterClear() {
        if (text == null) return 0;
        clear();
        return text.length();
    }
}
```

Trên đường qua phép kiểm tra đầu, `text != null`. Nhưng `clear()` thay đổi trường thành `null`, và lời gọi `text.length()` gây NPE. Nếu phân tích không theo dõi **heap effects** của lời gọi, nó có thể ghi nhớ giả định cũ rồi **bỏ sót lỗi**.

Với trường có thể bị luồng khác thay đổi, ví dụ dữ liệu chia sẻ không có bảo đảm đồng bộ phù hợp, ngay cả hai lần đọc liên tiếp cũng cần xét khả năng trạng thái thay đổi. Một biến local giữ cùng tham chiếu sẽ có những bảo đảm khác với đọc lại một trường mutable.

### 7.3. Aliasing: hai tên tham chiếu có thể chỉ một object

```java
class Box {
    String value;
}

static int access(Box first, Box second) {
    if (first == null || second == null) return 0;
    first.value = "ready";
    second.value = null;
    return first.value.length();
}
```

Nếu `first == second`, hai biến trỏ vào **cùng một `Box`**. Phép gán `second.value = null` sẽ làm `first.value` bằng `null`, gây NPE tại dòng cuối. Nếu hai biến trỏ đối tượng khác nhau, dòng cuối an toàn về null.

Đây là ví dụ về việc **path sensitivity thôi chưa đủ**: cần biết khả năng alias giữa receiver, tức thông tin **points-to/alias analysis**. Khi kiểm tra điều kiện đường đi, có thể cần phân biệt thêm hai trường hợp `first == second` và `first != second` hoặc duy trì tóm tắt heap đủ bảo thủ.

### 7.4. Khi gộp path đúng lúc vẫn an toàn

Giữ mỗi đường thành một trạng thái riêng vô hạn không phải điều kiện cần để phân tích chính xác. Ví dụ:

```java
static int simple(boolean flag) {
    int x;
    if (flag) x = 10;
    else x = 20;
    return x + 1;
}
```

Nếu mục tiêu chỉ là chứng minh `x > 0` tại `return` và phép cộng không tràn trong khoảng này, gộp `x ∈ [10, 20]` vẫn **đủ chính xác** cho thuộc tính đang xét. Phân tích có thể hợp nhánh một cách có chọn lọc thay vì giữ đầy đủ `flag` ở mọi bước. **Độ nhạy phù hợp phụ thuộc câu hỏi cần trả lời**, không chỉ số đường được lưu.

## 8. Vòng lặp và bùng nổ đường đi

### 8.1. Mỗi lượt lặp có thể nhân đôi lựa chọn

```java
static int positives(int[] values) {
    int count = 0;
    for (int x : values) {
        if (x > 0) count++;
    }
    return count;
}
```

Nếu mảng có `n` phần tử độc lập về dấu, riêng các nhánh `x > 0` có thể tạo đến `2^n` tổ hợp đường. Với `n = 20`, đã có tới **1.048.576** tổ hợp theo cách đếm này. Một analyzer path-sensitive không thể kỳ vọng lưu vĩnh viễn từng đường của mọi vòng lặp trong một chương trình lớn.

### 8.2. Một ví dụ cần bất biến vòng lặp

```java
static void scan(int[] data) {
    if (data == null) return;
    for (int i = 0; i < data.length; i++) {
        if (i < 0) {
            System.out.println("Nhánh không khả thi");
        }
    }
}
```

Trên đường vào thân mỗi lượt lặp, `i` khởi đầu tại `0` và chỉ tăng khi còn nhỏ hơn `data.length`. Vì `data.length` là một số nguyên không âm và không vượt quá `Integer.MAX_VALUE`, `i` không âm trong mọi lượt thực sự vào thân vòng ở ví dụ này. **Bất biến `i >= 0`** giúp chứng minh nhánh `i < 0` không khả thi.

Nếu chỉ **mở vòng (loop unrolling)** vài lần rồi dừng, công cụ có thể xác minh một số lượt nhưng không tự chứng minh bất biến cho mọi lượt. **Diễn giải trừu tượng và tính điểm cố định (fixed point)** có thể cung cấp cách suy luận không cần liệt kê mọi đường.

### 8.3. Các kỹ thuật chống bùng nổ

| Chiến lược | Cách hoạt động | Đánh đổi chính |
| --- | --- | --- |
| **Path pruning** | Loại đường đã chứng minh điều kiện mâu thuẫn (`UNSAT`). | Chi phí kiểm tra tính khả thi; cần mô hình Java đúng. |
| **State merging** | Gộp trạng thái tại điểm nhập nhánh. | Tiết kiệm số trạng thái nhưng có thể mất tương quan hoặc tạo công thức lớn. |
| **Trace partitioning** | Giữ một số nhóm đường quan trọng theo predicate. | Độ chính xác phụ thuộc cách chọn điều kiện phân vùng. |
| **Bounded path exploration** | Giới hạn bước, nhánh, độ sâu hoặc số lượt lặp. | Có thể bỏ sót lỗi nằm ngoài phạm vi đã duyệt. |
| **Widening/narrowing** | Xấp xỉ trạng thái vòng lặp để đạt fixed point rồi thu hẹp có chọn lọc. | Có thể mất độ chính xác, tăng false positive. |
| **Summary / invariant** | Thay chuỗi lặp hay lời gọi dài bằng thuộc tính đã chứng minh. | Phụ thuộc tính đúng và độ mạnh của summary/bất biến. |

**Không nhầm:** `UNSAT` là kết luận về ràng buộc; **cắt vì hết budget** là quyết định thực thi công cụ. Khi dừng do timeout hoặc giới hạn đường, việc không tìm thấy lỗi không chứng minh mọi đường còn lại an toàn.

### 8.4. Đường đi dài có thể làm thay đổi phát hiện

```java
static void deepCheck(int[] a) {
    if (a == null || a.length < 9) return;
    for (int i = 0; i < a.length; i++) {
        if (i == 8 && a[i] == 0) {
            System.out.println(100 / a[i]);
        }
    }
}
```

Đầu vào `new int[9]` là một trường hợp gây `ArithmeticException` ở lượt `i == 8`. Nếu công cụ chỉ mở **8 lượt thân vòng**, tính từ `i == 0` đến `i == 7`, và không có suy luận vòng lặp thay thế, nó có thể bỏ sót đường gây lỗi. Đây là nguy cơ **false negative do giới hạn khám phá**, chứ không phải do công thức đường đi vô nghiệm.

## 9. Ngoại lệ và lời gọi phương thức cũng tạo các đường cần phân biệt

### 9.1. Cạnh ngoại lệ không phải nhánh thông thường

```java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

Với `text = "123"`, lời gọi có thể trả `123`; với `text = "abc"`, nó ném `NumberFormatException`, và đường `catch` trả `0`. Một CFG phục vụ phân tích Java phải thể hiện những **cạnh ngoại lệ** phù hợp. Nếu bỏ qua cạnh ngoại lệ, kết quả về những đường tới `return 0` sẽ thiếu, ngay cả khi công cụ tự gọi là path-sensitive.

`finally` cũng có thể thực thi khi rời `try` bằng `return` hay `throw`, và có thể thay đổi trạng thái hoặc kết quả điều khiển. Lời gọi thư viện có thể ném ngoại lệ không khai báo dưới dạng checked exception (ví dụ runtime exception). **Mô hình đường đi phải phản ánh các dạng thoát phù hợp với thuộc tính đang xét.**

### 9.2. Summary có điều kiện thay cho việc theo mọi thân hàm

```java
static String requireText(String input) {
    if (input == null) {
        throw new IllegalArgumentException("input missing");
    }
    return input;
}

static int run(String input) {
    String accepted = requireText(input);
    return accepted.length();
}
```

Một **summary** chính xác có thể ghi: `requireText` ném ngoại lệ khi `input == null`; **nếu trả về bình thường**, kết quả khác `null` và bằng tham chiếu đầu vào. Khi áp dụng summary ở `run`, analyzer có thể suy ra `accepted = NonNull` trên đường tiếp tục, dù không mở lại thân hàm cho mỗi lời gọi.

Nếu summary chỉ nói "có thể trả `null` hoặc khác `null`", độ chính xác suy giảm, có thể sinh cảnh báo NPE. Nếu summary sai, ví dụ khẳng định **luôn trả khác `null`** trong khi triển khai thực có một nhánh trả `null`, nó có thể gây false negative. Context sensitivity, summary có điều kiện và path sensitivity có thể kết hợp nhau nhưng không đồng nhất.

### 9.3. Dynamic dispatch, reflection và đường gọi chưa biết

```java
interface Supplier {
    String get();
}

static int measure(Supplier supplier) {
    return supplier.get().length();
}
```

Nếu `supplier` không `null`, việc `get()` trả `null` hay không còn tùy implementation. Phân tích nhạy đường đi trong `measure` **không giải quyết được** vấn đề nếu call graph chưa xác định những implementation có thể gọi. Với reflection, nạp lớp động hoặc lời gọi native, thân phương thức cũng có thể không sẵn cho analyzer. Khi ấy, cần mô hình bảo thủ, summary thư viện, thông tin classpath và các giả định rõ ràng về phạm vi code.

Path sensitivity có thể loại đường mâu thuẫn **trong tập đường mà công cụ biết**; nó không tự tạo được những cạnh liên phương thức bị thiếu. Đây là một giới hạn thực tế khi diễn giải kết quả của một bộ phân tích tĩnh Java.

## 10. Path sensitivity trong phát hiện lỗ hổng bảo mật

Phân tích taint tìm những đường dữ liệu **không đáng tin cậy (source)** truyền tới **đích nguy hiểm (sink)**. Một công cụ không nhạy đường đi có thể thấy source và sink liên quan trong CFG, nhưng chưa đủ thông tin để chứng minh chúng **có thể cùng nằm trên một đường thực thi**. Cần phân biệt hai tình huống: một đường taint **thật sự khả thi** và một đường **bị loại bởi điều kiện**.

### 10.1. Đường đến câu SQL động không khả thi

```java
import java.sql.SQLException;
import java.sql.Statement;

static void search(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) {
        return;
    }

    if (accessLevel < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Giả sử `userInput` là dữ liệu không tin cậy. Phép nối chuỗi vào SQL là **mẫu không an toàn** nếu thực thi được. Tuy nhiên, điều kiện đường đi đến `executeQuery` là:

```text
(accessLevel > 0) ∧ (accessLevel < 0)
```

PC là **UNSAT**. Trong đoạn code đã cho, đường dẫn từ `userInput` đến lời gọi `executeQuery` **không thể thực thi**, nên báo cáo khẳng định rằng sink đó đang nhận dữ liệu ở runtime có thể là một false positive. Một analyzer path-sensitive có thể chứng minh mâu thuẫn và loại đường.

Nhưng không nên coi đây là **biện pháp phòng vệ SQL injection**: nếu ai đó thay đổi một điều kiện, nhánh có thể hoạt động trở lại. Việc nhận diện đường không khả thi cho mục đích triage khác với việc thiết kế câu SQL an toàn.

### 10.2. Khi đường tới sink thật sự khả thi

```java
static void unsafeSearch(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) return;

    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

PC đến sink đơn giản là `accessLevel > 0`, **có nghiệm** (ví dụ `accessLevel = 1`). Điều kiện cho phép truy cập **không tự khử taint trong `userInput`**. Nếu chuỗi đến từ nguồn không tin cậy, một quy tắc SQL injection có lý do để cảnh báo. Path sensitivity không được loại cảnh báo chỉ vì có nhánh xác thực hoặc kiểm tra `null` không liên quan đến nội dung SQL.

Biện pháp an toàn hơn là **tham số hóa giá trị** thay vì nối vào SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void safeSearch(String userInput, Connection connection)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Đây là ví dụ dùng placeholder cho **giá trị** cần tra cứu. Khi điều tra cảnh báo taint, phải xem cả **khả năng tới sink**, **nguồn dữ liệu**, **quá trình xử lý an toàn** và **mô hình API của analyzer**. Path sensitivity là một phần của bức tranh, không thay thế việc hiểu lời gọi thư viện.

### 10.3. Đường nhạy bảo mật liên phương thức

```java
interface Handler {
    void handle(String input);
}

static void dispatch(Handler handler, String input, boolean enabled) {
    if (!enabled) return;
    handler.handle(input);
}
```

Để biết `input` đến sink nào, analyzer phải theo luồng qua `handler.handle`. Path sensitivity biết lời gọi chỉ được thực hiện khi `enabled == true`, nhưng **không tự cho biết implementation nào** sẽ chạy hoặc có callback/reflective call nào tiếp tục nhận dữ liệu. Phân tích taint hiệu quả cần phối hợp **call graph, phân tích alias, dữ liệu, path condition và summary liên thủ tục**.

## 11. Phân tích ở source và bytecode: điều kiện nhánh nằm ở đâu?

### 11.1. Từ AST tới CFG

Một analyzer mã nguồn Java thường đọc AST, phân giải kiểu/phương thức rồi tạo CFG. Biểu thức:

```java
static int size(String value) {
    if (value == null) return 0;
    return value.length();
}
```

có thể trở thành một CFG với cạnh **`value == null`** và **`value != null`**. Trên cạnh thứ hai, `value = NonNull`. Một bộ phân tích dựa trên **bytecode JVM** cũng có thể khôi phục điều kiện tương đương từ các lệnh kiểm tra `null`, ví dụ `ifnull` hoặc `ifnonnull`, tùy cách compiler sinh mã.

```mermaid
flowchart TD
    A["Entry: value = MaybeNull"] --> B{"value == null?"}
    B -- "true" --> C["return 0"]
    B -- "false" --> D["value = NonNull"]
    D --> E["value.length()"]
    E --> F["return length"]
```

**Điểm giống nhau:** cả hai cách đều phải suy luận theo cạnh tương ứng và tính tác động của phép gán/lời gọi. **Điểm khác nhau:** analyzer bytecode có thể phải khôi phục liên hệ với biến nguồn, biểu thức điều kiện và dòng source từ lệnh JVM; analyzer source có thể có annotation và cấu trúc cú pháp rõ hơn, nhưng cần classpath và symbol resolution phù hợp.

### 11.2. Ngữ nghĩa Java quan trọng hơn dạng biểu diễn

Một số tình huống phải được mô hình hóa ở cả hai dạng phân tích:

| Tình huống | Điều path-sensitive analysis phải giữ đúng |
| --- | --- |
| `&&` / `||` | Vế phải chỉ được đánh giá trên cạnh phù hợp của vế trái. |
| `Boolean` autounboxing | Có thể phát sinh NPE khi chuyển `Boolean` `null` sang `boolean`. |
| `int` overflow | Mô hình toán học phải tương thích với số nguyên 32 bit của Java. |
| `try`/`catch`/`finally` | Các đường ném/bắt ngoại lệ và khối `finally` được liên kết đúng. |
| Overload/override | Đích tĩnh đã chọn và các implementation động có thể chạy phải được xét phù hợp. |
| Alias và heap mutation | Cập nhật qua một tham chiếu có thể ảnh hưởng tham chiếu khác cùng trỏ vào object. |
| Reflection/native | Nếu thân hoặc target không biết, phải ghi nhận hoặc mô hình hóa hiệu ứng chưa biết. |

Một công cụ có thể nói nó "path-sensitive" nhưng chỉ hỗ trợ tốt những phép toán và mẫu thư viện nhất định. Không nên xem nhãn thuật toán như **cam kết bao phủ toàn bộ ngữ nghĩa Java**.

## 12. Độ chính xác, chi phí và tính soundness

### 12.1. Càng giữ nhiều đường, chi phí có thể càng tăng

Số trạng thái có thể tăng **theo hàm mũ** khi có nhiều nhánh độc lập. Thậm chí một phương thức ngắn với nhiều boolean đầu vào có thể tạo rất nhiều tổ hợp. Chi phí không chỉ nằm ở số cạnh CFG mà còn ở thời gian giải điều kiện đường đi, heap, lời gọi liên thủ tục và bộ nhớ lưu trạng thái.

| Mức phân tích khái niệm | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Flow-sensitive, path-insensitive | Chạy nhanh, phù hợp nhiều rule dữ liệu cơ bản. | Gộp nhánh có thể tạo tổ hợp biến không thể xảy ra. |
| Path-sensitive trong một phương thức | Giữ guard và quan hệ giữa nhánh; giảm nhiều false positive. | Nhiều trạng thái, khó với vòng lặp và dữ liệu heap. |
| Path-sensitive có phân vùng chọn lọc | Ưu tiên điều kiện liên quan đến lỗi. | Chất lượng tùy cách chọn predicate/nhánh. |
| Path-sensitive liên thủ tục | Có thể theo nguồn dữ liệu và điều kiện qua phương thức. | Phụ thuộc call graph, summary và context; chi phí tăng. |
| Symbolic execution với solver | Có thể sinh witness và chứng minh PC vô nghiệm. | Dễ gặp path explosion và solver timeout. |

### 12.2. False positive và false negative đến từ những lý do khác nhau

**False positive:** phân tích xấp xỉ bao trên gộp nhánh quá rộng, giữ một đường không thực sự khả thi. Ví dụ `lengthIfReady` bị báo NPE dù không có đường đồng thời `status == 1` và `message == null`.

**False negative:** có lỗi thật nhưng công cụ bỏ sót do không khám phá đường đủ sâu, cắt đường khi hết budget, thiếu đích call graph hoặc **mô hình sai** (như giả định `int` không tràn). Một phân tích giữ PC rất chi tiết vẫn có thể bỏ sót lỗi nếu nó loại nhầm đường hoặc thiếu thông tin về native/reflective calls.

Với **over-approximation sound** trong phạm vi giả định, việc mất độ chính xác thường dẫn tới **cảnh báo thừa**, không được tùy ý bỏ những trạng thái có thể xảy ra. Nhưng nhiều công cụ thực tế dùng heuristic, giới hạn độ sâu hoặc mô hình thư viện chưa đầy đủ; không nên khẳng định tính sound tổng quát chỉ từ việc công cụ hỗ trợ path sensitivity.

### 12.3. Trạng thái solver và trạng thái kết thúc quét

Một log có thể có:

```text
Method: Example.process
Path states explored: 1,250
Pruned as UNSAT: 170
Cut by depth budget: 24
Solver UNKNOWN / timeout: 3
Analysis status: INCOMPLETE
```

Đây là **output giả định để học cách đọc báo cáo**, không phải định dạng chuẩn của một sản phẩm. Những đường `UNSAT` đã có lý do mô hình để loại. Các đường bị **cut by depth** hoặc truy vấn `UNKNOWN` chưa được xác minh như vậy. Nếu một lượt quét dừng sớm, nhãn `0 findings` chỉ nói chưa báo được lỗi; **không chứng minh toàn bộ đường đi đều an toàn**.

### 12.4. Cấu hình ngân sách theo mục tiêu

Trong IDE, cần phản hồi đủ nhanh để không cản trở lập trình. Trong CI, nên giữ thời gian quét ổn định và ghi rõ kết quả chưa hoàn tất. Các lượt phân tích chuyên sâu có thể tăng budget đường, loop unrolling hoặc solver timeout ở module quan trọng. Tuy nhiên, **tăng mọi ngưỡng** không luôn cải thiện độ bao phủ: công cụ có thể dành thêm thời gian cho một nhánh dài và không tới những nhánh khác.

Chiến lược hợp lý là xem loại đường bị cắt, đổi **một tham số có lý do** rồi so sánh số trạng thái, timeout, lỗi có witness và thời gian/bộ nhớ. Nếu nguyên nhân là **thiếu classpath hoặc method summary**, tăng giới hạn thời gian không tự khôi phục đích gọi bị mất.

## 13. Quy trình đọc cảnh báo path-sensitive trong thực tế

Khi công cụ Java báo *possible null dereference*, *division by zero*, *out of bounds*, *unreachable condition* hoặc taint flow, hãy điều tra theo thứ tự:

| Bước | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| 1. Xác định rule | Thuộc tính cần kiểm tra là gì? | Rule ID, vị trí code, thông điệp. |
| 2. Dựng đường điều khiển | Có những cạnh nào dẫn tới dòng được báo? | CFG, `if`, `return`, `throw`, vòng lặp. |
| 3. Viết PC | Những điều kiện nào phải cùng đúng? | Ràng buộc true/false của từng nhánh. |
| 4. Theo dõi thời điểm gán | Biến có bị gán lại sau kiểm tra không? | Def-use, phiên bản giá trị, transfer function. |
| 5. Kiểm tra tương quan | Cảnh báo có cần quan hệ giữa hai biến? | Các nhánh gán đi cùng nhau, join, alias. |
| 6. Xét lời gọi/heap | Có lời gọi làm đổi trạng thái, ném ngoại lệ hoặc gọi đa hình? | Summary, call graph, points-to, classpath. |
| 7. Đối chiếu ngữ nghĩa Java | Có overflow, short-circuit, autounboxing hoặc concurrency? | Kiểu tĩnh, phép tính, điều kiện đánh giá. |
| 8. Kiểm tra phạm vi quét | Có trạng thái bị cắt hay solver `UNKNOWN` không? | Timeout, path depth, incomplete report. |
| 9. Quyết định | Lỗi có witness hay đường là `UNSAT`? | Đầu vào tái hiện, chứng minh điều kiện, giả định môi trường. |

### 13.1. Mẫu ghi chú khi xác nhận một false positive

Ví dụ với `lengthIfReady`:

```text
Call site: message.length()
Điều kiện tới call site: status == 1
Trạng thái nguồn:
  ready=true  -> status=1, message="ok"
  ready=false -> status=0, message=null
Không có đường: status=1 && message=null
Kết luận: NPE không khả thi tại dòng này trong mã hiện tại.
Giới hạn: giả định chỉ có các phép gán hiển thị, không có đột biến ngoài.
```

Một kết luận có **đường đi và lập luận** đáng tin hơn câu "đã chạy thử và không lỗi". Ngược lại, nếu phát hiện đầu vào có thể tới trạng thái lỗi, nên tái hiện bằng test tối thiểu và khắc phục thay vì suppress cảnh báo.

### 13.2. So sánh kết quả giữa IDE, build và CI

Kết quả có thể khác nhau dù cùng một đoạn code nếu khác **JDK**, source level, classpath, phiên bản/rule analyzer, annotation/hợp đồng, giới hạn đường hoặc hỗ trợ framework. Khi kiểm tra bất nhất, ghi lại những yếu tố đó trước khi kết luận công cụ này "path-sensitive hơn" công cụ kia.

Một số rule có thể dùng symbolic execution, số khác chỉ dùng data-flow hay cú pháp. Vì vậy, **không suy ra mọi rule trong cùng một công cụ có mức độ path sensitivity như nhau**; hãy kiểm tra cơ chế và giới hạn của rule đang được áp dụng.

## 14. Thí nghiệm Java: so sánh đường an toàn và đường có lỗi

Đoạn mã sau minh họa một trường hợp **có thể bị báo sai khi mất tương quan** và một trường hợp **NPE thật sự xảy ra**:

```java
public class PathSensitivityDemo {
    static int correlated(boolean ready) {
        String message;
        int status;

        if (ready) {
            message = "ok";
            status = 1;
        } else {
            message = null;
            status = 0;
        }

        if (status == 1) {
            return message.length();
        }
        return 0;
    }

    static int genuinelyUnsafe(boolean reset) {
        String message = "ok";
        if (reset) {
            message = null;
        }
        return message.length();
    }

    public static void main(String[] args) {
        System.out.println(correlated(true));  // 2
        System.out.println(correlated(false)); // 0

        try {
            System.out.println(genuinelyUnsafe(true));
        } catch (NullPointerException ex) {
            System.out.println("Caught NullPointerException");
        }
    }
}
```

Lưu thành `PathSensitivityDemo.java` trong dự án thử nghiệm với JDK phù hợp rồi chạy:

```bash
javac PathSensitivityDemo.java
java PathSensitivityDemo
```

Kết quả dự kiến:

```text
2
0
Caught NullPointerException
```

**Cách giải thích:** `correlated(true)` có `status == 1` và `message = "ok"`; `correlated(false)` có `status == 0` nên không đọc `message.length()`. Trong `genuinelyUnsafe(true)`, phép gán `message = null` thực sự nằm trước lời gọi `length()` trên cùng đường chạy. Kết quả từ một vài lần chạy là minh họa hữu ích, nhưng **không thay thế phân tích các điều kiện trên mọi đường hợp lệ** đối với chương trình tổng quát.

### 14.1. Một lần chạy không thể kiểm thử hết các đường

Ví dụ `correlated` chỉ có tham số boolean nên việc kiểm tra hai giá trị dễ thực hiện. Nhưng với đầu vào là mảng dài, đồ thị đối tượng, luồng đồng thời hoặc nhiều phương thức, số trường hợp có thể rất lớn. Một test không ném NPE cho một đầu vào **không có nghĩa** tất cả PC khác đều không dẫn tới lỗi. Phân tích path-sensitive giúp hệ thống hóa điều kiện, còn kiểm thử động giúp xác nhận các **witness** do phân tích đề xuất.

## 15. Bài tập tự kiểm tra

Hãy xác định **đường thực tế**, **điều kiện đường đi** và **thông tin có nguy cơ mất khi join** trước khi xem lời giải.

### Bài 1 — Tương quan giữa cờ và tham chiếu

```java
static int f(boolean enabled) {
    String s = null;
    int mode = 0;
    if (enabled) {
        s = "yes";
        mode = 1;
    }
    if (mode == 1) {
        return s.length();
    }
    return 0;
}
```

Lời gọi `s.length()` có thể gặp NPE không? Vì sao trạng thái độc lập `s = MaybeNull`, `mode ∈ [0,1]` có thể chưa đủ để chứng minh an toàn?

### Bài 2 — Điều kiện đường đi vô nghiệm

```java
static void g(int score) {
    if (score >= 50) {
        if (score < 20) {
            System.out.println("X");
        }
    }
}
```

Viết PC đến `println`. CFG có đường cấu trúc đến câu lệnh đó không? Đường có khả thi không?

### Bài 3 — Short-circuit và toán tử không ngắn mạch

```java
static boolean a(String value) {
    return value != null && value.length() > 0;
}

static boolean b(String value) {
    return value != null & value.length() > 0;
}
```

Với `value = null`, phương thức nào ném NPE? Giải thích đường đánh giá vế phải.

### Bài 4 — Sau guard có gán lại

```java
static int h(String s, boolean change) {
    if (s == null) return 0;
    if (change) s = null;
    return s.length();
}
```

Nêu một đầu vào gây NPE và chỉ ra thông tin nullness thay đổi ở vị trí nào.

### Bài 5 — Path sensitivity có thay thế alias analysis?

```java
class Item { String label; }

static int inspect(Item a, Item b) {
    if (a == null || b == null) return 0;
    a.label = "ok";
    b.label = null;
    return a.label.length();
}
```

Khi nào lời gọi cuối gây NPE? Muốn kết luận chính xác hơn cần thông tin gì ngoài những điều kiện nhánh?

### Bài 6 — `int` không phải số nguyên vô hạn

```java
static boolean grows(int x) {
    return x + 1 > x;
}
```

Một analyzer dùng đại số nguyên vô hạn kết luận đường trả `false` là `UNSAT`. Có đúng đối với Java không? Nêu witness.

### Bài 7 — Cảnh báo bảo mật với đường mâu thuẫn

```java
static void find(Statement stmt, String userInput, int access)
        throws SQLException {
    if (access <= 0) return;
    if (access < 0) {
        stmt.executeQuery(
            "SELECT * FROM users WHERE name = '" + userInput + "'");
    }
}
```

Giả sử dữ liệu đầu vào chưa tin cậy. Có đường thực thi tới `executeQuery` không? Nếu sửa nhánh thứ hai thành `if (access > 0)`, kết luận thay đổi thế nào? Mã có nên tiếp tục ghép SQL động không?

### Bài 8 — Tính độ bao phủ và giới hạn vòng lặp

Một công cụ path-sensitive chỉ mở 4 lượt thân vòng và không sử dụng bất biến hoặc summary. Một lỗi chỉ xuất hiện ở lượt thứ 7. Có thể kết luận gì khi quét báo `0 findings`? Đường bị cắt có được gọi là `UNSAT` không?

### Bài 9 — Context sensitivity khác path sensitivity

```java
static String identity(String x) {
    return x;
}

static void use() {
    String one = identity("ok");
    String two = identity(null);
    System.out.println(one.length());
}
```

Lời gọi `one.length()` có NPE không? Một summary context-insensitive gộp kết quả từ hai lời gọi có thể làm mất thông tin gì, dù `identity` không có nhánh nào?

### Bài 10 — Kiểm tra độ đủ của thông tin trước khi loại cảnh báo

```java
interface Provider { String get(); }

static int length(Provider provider) {
    if (provider == null) return 0;
    return provider.get().length();
}
```

Guard đã chứng minh điều gì? Cần thêm thông tin nào để kết luận `provider.get().length()` an toàn? Path sensitivity trong riêng phương thức này có đủ không?

<details>
<summary>Đáp án và diễn giải</summary>

1. Trong mã đã cho không có đường NPE ở `s.length()`: nếu `mode == 1` thì `enabled == true`, và `s` đã nhận `"yes"`. Join độc lập có thể tạo tổ hợp giả `mode == 1 && s == null`; cần giữ quan hệ hoặc đường nhánh để loại nó.
2. `PC = (score >= 50) ∧ (score < 20)` là `UNSAT`. CFG thô có đường qua hai nhánh đúng, nhưng đường không khả thi theo ngữ nghĩa; câu lệnh không thực thi được.
3. Với `value = null`, `a` trả `false`: toán tử `&&` bỏ vế phải. `b` ném NPE do toán tử `&` trên boolean vẫn đánh giá `value.length()` khi vế trái sai.
4. `s = "ok", change = true` đi qua guard đầu với `s = NonNull`, sau đó gán `s = null` và gây NPE. Phải cập nhật nullness ở phép gán, không giữ kết luận cũ vĩnh viễn.
5. Nếu `a` và `b` khác `null` nhưng **cùng trỏ** một `Item`, gán `b.label = null` làm `a.label` bằng `null`. Phân tích cần thông tin alias/points-to và trạng thái heap; chỉ biết các nhánh của `if` là chưa đủ.
6. Sai. Với `x = Integer.MAX_VALUE`, `int` cộng `1` tràn thành `Integer.MIN_VALUE`, nên biểu thức trả `false`. Một mô hình đúng phải giữ đường này.
7. Với mã ban đầu, PC `access > 0 ∧ access < 0` là UNSAT; đường đến sink không khả thi. Đổi thành `access > 0` tạo đường khả thi. SQL nối chuỗi chưa tin cậy vẫn là mẫu không an toàn; nên dùng `PreparedStatement` tham số hóa cho giá trị.
8. `0 findings` chỉ có nghĩa chưa báo lỗi trong phạm vi đã khám phá. Lỗi ở lượt 7 có thể bị bỏ sót; đường vượt quá giới hạn **chưa được kiểm tra**, không phải đường đã chứng minh UNSAT.
9. `one` nhận đúng chuỗi `"ok"`, nên `one.length()` an toàn trong chương trình này. Nếu summary gộp giá trị trả về của tất cả lần gọi thành `MaybeNull` mà không phân biệt ngữ cảnh hoặc quan hệ trả về–đối số, nó có thể cảnh báo sai. Phân tích theo ngữ cảnh hoặc summary quan hệ `return == argument` có thể giúp; path sensitivity nội thủ tục không tự giải quyết.
10. Guard chỉ chứng minh receiver `provider != null` trên đường tiếp tục. Nó **không chứng minh `provider.get()` trả về khác `null`**. Cần phân giải implementation, hợp đồng trả về, summary thư viện và các đường ngoại lệ/tác dụng phụ thích hợp; path sensitivity trong riêng phương thức chưa đủ.

</details>

## 16. Tổng kết

**Path sensitivity** là khả năng phân biệt các đường thực thi và giữ ràng buộc gắn với mỗi đường. Nó giúp hiểu tại sao `status == 1` có thể suy ra một tham chiếu khác `null`, tại sao một đường CFG có thể mang PC mâu thuẫn, và vì sao phép `join` mất tương quan có thể tạo false positive. Đồng thời, một phân tích path-sensitive phải cập nhật đúng trạng thái qua phép gán, short-circuit, ngoại lệ, heap và lời gọi theo **ngữ nghĩa Java thực tế**.

Giữ mọi đường riêng biệt không luôn khả thi: vòng lặp và nhánh khiến số trạng thái bùng nổ. Công cụ cần kết hợp lọc đường `UNSAT`, phân vùng trạng thái, join chọn lọc, bất biến, summary và ngân sách tài nguyên. **Hết ngân sách hoặc thiếu thông tin về đích gọi không đồng nghĩa với đã chứng minh an toàn**.

Khi đọc cảnh báo phân tích tĩnh trong IDE, build hoặc CI, hãy bắt đầu từ đường điều khiển tới dòng được báo, viết path condition, xét trạng thái biến tại đúng thời điểm và kiểm tra những tương quan có thể bị mất. Một lời giải thích rõ **đường nào có thể chạy, đường nào không thể chạy và do giả định nào** là nền tảng để phân biệt lỗi thực tế với false positive một cách có căn cứ.
