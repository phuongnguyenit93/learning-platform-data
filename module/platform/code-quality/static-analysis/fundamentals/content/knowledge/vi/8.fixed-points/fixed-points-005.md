# Thuật toán danh sách công việc (worklist) ở mức cơ bản

## 1. Vì sao phân tích tĩnh cần thuật toán worklist?

Khi xem một phương thức Java, công cụ phân tích tĩnh phải chuyển thông tin qua các câu lệnh và nhánh. Ví dụ, trước `value.length()` nó cần biết `value` có thể là `null` không; trước `array[index]` nó cần biết chỉ số có hợp lệ không. Với chương trình chỉ chạy thẳng, có thể lần lượt đọc các câu lệnh. Nhưng khi gặp `if`, `switch` và đặc biệt là **vòng lặp**, trạng thái tại một vị trí có thể phụ thuộc vào kết quả phân tích ở chính vị trí ấy từ một vòng trước.

**Thuật toán danh sách công việc (worklist algorithm)** là cách tính thông tin tại các nút của **đồ thị luồng điều khiển (Control-Flow Graph, CFG)**: bắt đầu ở điểm vào, truyền trạng thái theo cạnh, ghi nhận thay đổi và **chỉ phân tích lại những nút bị ảnh hưởng**. Nó thường được dùng để tìm **điểm cố định (fixed point)** của hệ phương trình phân tích luồng dữ liệu.

Bài học nằm trong chương **Điểm cố định** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Worklist giúp hiện thực các phân tích như *reaching definitions*, *liveness*, lan truyền hằng, khả năng `null`, khoảng giá trị và các phân tích làm nền cho quy tắc phát hiện lỗi hoặc nguy cơ bảo mật trong Java. Hiểu thuật toán sẽ giúp bạn đọc cảnh báo, nhận diện false positive và hiểu một bộ phân tích hoạt động khi chạy trong IDE, build hoặc CI.

**Mục tiêu:** sau bài này, bạn có thể giải thích `IN`/`OUT`, `join`, `transfer`, worklist và fixed point; tự chạy vài vòng lặp phân tích trên một CFG nhỏ; phân biệt *hội tụ* với *chính xác tuyệt đối*; và nhận ra lúc cần thêm `widening`.

## 2. Những thành phần cần có trước khi chạy worklist

### 2.1. CFG: nút và cạnh luồng điều khiển

Mỗi **nút** CFG có thể đại diện cho một câu lệnh hoặc một **basic block** (chuỗi câu lệnh có một điểm vào và một điểm ra trong luồng bình thường). **Cạnh** cho biết điều khiển có thể chuyển từ nút này tới nút khác. Nhánh tạo hai hoặc nhiều cạnh; vòng lặp tạo cạnh quay lại.

```java
static int choose(int x, boolean enabled) {
    int result = x;
    if (enabled) {
        result = 10;
    }
    return result;
}
```

```mermaid
flowchart TD
    A["B0: result = x"] --> B{"B1: enabled?"}
    B -- "true" --> C["B2: result = 10"]
    B -- "false" --> D["B3: nhập nhánh"]
    C --> D
    D --> E["B4: return result"]
```

Để phân tích các giá trị có thể đi đến `return`, trạng thái từ nhánh `true` và nhánh `false` phải được **gộp** tại `B3`. Thứ tự xử lý CFG có thể khác thứ tự văn bản nguồn, nhất là khi có vòng lặp.

### 2.2. Trạng thái và miền trừu tượng

Một **trạng thái trừu tượng (abstract state)** mô tả thông tin công cụ biết ở một điểm chương trình. Ví dụ:

| Loại phân tích | Trạng thái ví dụ | Ý nghĩa |
| --- | --- | --- |
| Khả năng `null` | `value = NonNull`, `other = MaybeNull` | `value` chắc chắn khác `null`; `other` chưa loại trừ được `null`. |
| Khoảng giá trị | `index ∈ [0, 9]` | Mọi giá trị thực tế của `index` được bao bởi khoảng này. |
| Reaching definitions | `x ← {d0, d1}` | Hai vị trí gán `d0`, `d1` có thể là định nghĩa gần nhất của `x` trên một số đường tới đây. |
| Liveness | `{x, y}` | Giá trị hiện tại của `x`, `y` có thể còn được đọc trước khi bị ghi đè. |

**Miền trừu tượng** quy định trạng thái hợp lệ, quan hệ thứ tự độ chính xác và các phép toán cần thiết. Bài này dùng mô hình xấp xỉ bao trên: thông tin phải chứa **mọi trường hợp thật sự khả thi** trong phạm vi giả định, dù có thể chứa thêm trường hợp không xảy ra.

### 2.3. `⊥`, `⊤`, `join` và thứ tự `⊑`

Gọi `a ⊑ b` khi `a` **chính xác hơn hoặc bằng** `b` (tập trạng thái cụ thể do `a` đại diện là tập con của tập do `b` đại diện).

- **`⊥` (*bottom*)**: không có trạng thái nào được biểu diễn; thường khởi tạo cho một nút chưa nhận thông tin từ đường vào.
- **`⊤` (*top*)**: không có ràng buộc hữu ích trong miền đang xét; ví dụ biến tham chiếu có thể là `null` hoặc khác `null`.
- **`a ⊔ b` (*join*)**: xấp xỉ hợp thông tin từ hai đường, có độ chính xác **không cao hơn** từng đầu vào (`a ⊑ a ⊔ b`, `b ⊑ a ⊔ b`).

Ví dụ với **miền nullness**:

```text
Null ⊔ NonNull = MaybeNull
NonNull ⊔ NonNull = NonNull
⊥ ⊔ Null = Null
```

Ví dụ với **miền khoảng** trên số nguyên toán học:

```text
[1, 3] ⊔ [7, 9] = [1, 9]
[0, 4] ⊔ [2, 6] = [0, 6]
⊥ ⊔ [2, 2] = [2, 2]
```

`join` có thể **mất độ chính xác**: tập kết quả thật `{1, 2, 3, 7, 8, 9}` được thay bằng `[1, 9]`, bao gồm cả `4`, `5`, `6`. Điều này giải thích một nguồn false positive, nhưng không có nghĩa phép `join` được quyền bỏ bớt giá trị thật.

### 2.4. Hàm chuyển (*transfer function*)

**Transfer function** mô tả tác động của một nút lên trạng thái. Ví dụ:

```java
int count = 3;       // Sau phép gán: count = [3, 3]
count = count + 2;   // Nếu không tràn int: count = [5, 5]
```

Với phân tích nullness:

```java
String text = null;       // text = Null
text = "ready";           // text = NonNull
```

Ở **cạnh điều kiện**, transfer có thể **lọc trạng thái (branch refinement)**:

```java
if (text == null) {
    // text = Null trên cạnh true
} else {
    // text = NonNull trên cạnh false
}
```

Khi dùng mô hình đơn giản, mỗi basic block có một `transfer`; khi cần xét ràng buộc nhánh, có thể đặt transfer riêng cho **từng cạnh**. Một phân tích Java thực tế còn phải xét ngoại lệ, tác dụng phụ của lời gọi và ngữ nghĩa tràn số nguyên.

## 3. Fixed point là gì?

**Điểm cố định** là trạng thái mà việc áp dụng tiếp các phép cập nhật của bộ phân tích **không còn làm thay đổi kết quả**. Trong chương trình có vòng lặp, trạng thái ở đầu vòng được tạo bởi cả đường từ bên ngoài và cạnh quay lại từ thân vòng.

Ví dụ mô tả bằng hệ phương trình của phân tích **tiến** (*forward analysis*):

\[
IN[n] = \bigsqcup_{p \in Pred(n)} OUT[p]
\]

\[
OUT[n] = F_n(IN[n])
\]

Trong đó `Pred(n)` là tập tiền nhiệm của nút `n`, `F_n` là transfer của nút. Tại **entry**, trạng thái ban đầu phải được đưa vào như một nguồn riêng; không được vô tình ghi đè bằng `⊥` khi chưa có tiền nhiệm. Với các cạnh có điều kiện, công thức tổng quát hơn dùng `F_(p→n)` và gộp **trạng thái đã được lọc theo cạnh**.

Tại fixed point, giải lại các phương trình theo cách ấy không tạo thông tin mới. Điều này **không** có nghĩa mọi giá trị cụ thể đều đã được tính chính xác: fixed point của miền khoảng có thể vẫn bao gồm các trạng thái không khả thi.

### 3.1. Vì sao chỉ duyệt mỗi nút đúng một lần thường không đủ?

```java
static int accumulate(int n) {
    int total = 0;
    while (n > 0) {
        total += n;
        n--;
    }
    return total;
}
```

Đường quay lại từ thân `while` có thể đem thông tin mới tới điều kiện vòng lặp, và sau đó thông tin ấy lại tác động đến đường thoát vòng. Nếu chỉ duyệt mỗi nút một lần, trạng thái ở điểm `return` có thể thiếu khả năng được sinh ra bởi những lượt lặp sau.

```mermaid
flowchart TD
    A["B0: total = 0"] --> B{"B1: n > 0?"}
    B -- "true" --> C["B2: total += n; n--"]
    C --> B
    B -- "false" --> D["B3: return total"]
```

**Worklist** giải quyết chuyện này bằng cách đưa `B1` trở lại hàng đợi khi `B2` cung cấp một trạng thái mới. Việc cập nhật có thể lặp nhiều lần cho đến khi không còn sự thay đổi nào cần truyền đi.

## 4. Thuật toán worklist tiến: từng bước

Ta xem `state[n]` là trạng thái **đi vào nút `n`**. Với một CFG đã xây dựng và một trạng thái ban đầu `initial`, thuật toán cơ bản như sau:

```text
for each node n:
    state[n] = ⊥

state[Entry] = initial
worklist = [Entry]

while worklist is not empty:
    n = worklist.pop()

    for each successor s of n:
        # Tác động của n và điều kiện cạnh n -> s
        candidate = transferEdge(n, s, state[n])

        # Hợp thông tin với các đường đã đi tới s trước đó
        merged = join(state[s], candidate)

        if merged != state[s]:
            state[s] = merged
            worklist.push(s)   # có thể tránh thêm s trùng trong hàng đợi
```

Đây là **giả mã cho phân tích tiến theo kiểu lan truyền qua cạnh**. `transferEdge` gồm các hiệu ứng trong nút và ràng buộc của cạnh. Giả mã xem `Entry` là nút nhân tạo không có cạnh quay ngược về, còn `initial` chứa thông tin đầu vào; những công cụ có nhiều điểm vào hoặc mô hình ngoại lệ sẽ cần quy tắc khởi tạo tương ứng.

Các bước cần nhớ:

1. **Khởi tạo:** mọi nút chưa được tới có trạng thái `⊥`; `Entry` nhận `initial`.
2. **Lấy một công việc:** chọn nút có trạng thái đầu vào vừa được thay đổi (hoặc đang chờ xử lý ban đầu).
3. **Tính tác động:** áp dụng transfer và điều kiện trên từng cạnh đi ra.
4. **Join:** gộp kết quả mới với trạng thái đang lưu ở nút đích.
5. **Chỉ xếp lại khi cần:** nếu trạng thái đích thay đổi, đưa nút đó vào worklist.
6. **Dừng:** danh sách rỗng nghĩa là không còn thay đổi đang chờ lan truyền; đã đạt một fixed point đối với các phép cập nhật đang dùng.

**Quan trọng:** worklist là **cơ chế lập lịch và lan truyền**. Nó không tự quyết định trạng thái biểu diễn gì, không tự chứng minh đường đi khả thi và không tự bảo đảm một cảnh báo là đúng; chất lượng kết quả đến từ **miền trừu tượng, transfer, join và mô hình Java**.

### 4.1. Vì sao `if merged != state[s]` là điểm tiết kiệm chi phí?

Không phải cứ ghé thăm một cạnh là thông tin đích phải thay đổi. Ví dụ:

```text
state[s]  = [0, 10]
candidate = [3, 5]
join      = [0, 10]   # không đổi
```

Khi không đổi, chạy lại các nút sau `s` sẽ không giúp thu được thông tin mới trong thuật toán lan truyền đơn điệu thông thường. Trái lại, nếu `candidate = [8, 20]`, join thành `[0, 20]`, cần đưa `s` vào hàng đợi để truyền phần thông tin tăng thêm.

### 4.2. Hàng đợi là một tập các công việc đang chờ

Có thể dùng hàng đợi FIFO, stack LIFO hoặc hàng đợi ưu tiên. Khi một nút đã nằm trong hàng đợi, thường **không cần thêm bản sao** của nút ấy: trạng thái mới đã được lưu trong `state[n]`; lúc xử lý sẽ đọc trạng thái mới nhất. Thao tác *enqueue-if-absent* thường tiết kiệm tài nguyên nhưng không thay đổi nghiệm mục tiêu nếu thuật toán và các phép chuyển vẫn hợp lệ.

Tránh hiểu nhầm rằng **FIFO luôn tốt nhất**. Thứ tự duyệt có thể ảnh hưởng mạnh đến số lần phân tích lại; tính chất fixed point phụ thuộc tính đơn điệu, miền và điều kiện kết thúc, chứ không phụ thuộc việc nhất định phải dùng FIFO.

## 5. Tính worklist bằng tay với bài toán reaching definitions

Để nhìn rõ cơ chế lập lịch mà không phải xử lý phép toán phức tạp, ta dùng phân tích **những định nghĩa có thể đi tới một lần đọc** (*reaching definitions*). Xét:

```java
static int lastAssigned(int n) {
    int x = 0;       // d0: định nghĩa x lần đầu
    while (n > 0) {
        x = n;       // d1: định nghĩa x trong vòng lặp
        n--;
    }
    return x;        // đọc x
}
```

Với riêng biến `x`, trạng thái là **tập các vị trí định nghĩa** có thể là phép gán gần nhất trước một điểm chương trình:

```text
Miền: 𝒫({d0, d1}) = {∅, {d0}, {d1}, {d0,d1}}
bottom: ∅
join:   hợp tập hợp (∪)

Tác động B0 (x = 0): thay tập định nghĩa của x bằng {d0}
Tác động B2 (x = n): thay tập định nghĩa của x bằng {d1}
Tác động B1/B3:     giữ nguyên tập định nghĩa của x
```

Một phép gán mới vào `x` **giết (kill)** những định nghĩa cũ của `x` trên đường hiện tại và **sinh (gen)** định nghĩa mới. Các định nghĩa của biến khác như `n` được lược bỏ khỏi ví dụ này để tập trung vào cơ chế worklist.

CFG tương ứng:

```mermaid
flowchart TD
    B0["B0: x = 0 (d0)"] --> B1{"B1: n > 0?"}
    B1 -- "true" --> B2["B2: x = n (d1); n--"]
    B2 --> B1
    B1 -- "false" --> B3["B3: return x"]
```

### 5.1. Theo dõi các thay đổi quan trọng

Giả sử đầu vào `n` chưa biết nên ở ví dụ **chỉ theo reaching definitions**, cả cạnh `true` và `false` của điều kiện vòng lặp đều được xét. Bảng sau ghi các **sự kiện cập nhật chính**; một hàng không nhất thiết là đúng một vòng lặp xử lý trong một cách sắp lịch cụ thể.

| Sự kiện | Nút được xử lý / cạnh | Thông tin mới | Vì sao phải xử lý tiếp? |
| --- | --- | --- | --- |
| 1 | `B0 → B1` | `IN[B1] = {d0}` | Khởi tạo `x` làm `d0` có thể đi vào điều kiện vòng. |
| 2 | `B1 → B2` | `IN[B2] = {d0}` | Vòng lặp có thể chạy lượt đầu. |
| 3 | `B1 → B3` | `IN[B3] = {d0}` | Nếu không vào vòng, `return` thấy định nghĩa `d0`. |
| 4 | `B2 → B1` | `OUT[B2] = {d1}`; `IN[B1] = {d0,d1}` | Cạnh quay lại bổ sung khả năng `d1`, nên **đưa `B1` lại vào worklist**. |
| 5 | Xử lý lại `B1` | `IN[B2]` và `IN[B3]` mở rộng thành `{d0,d1}` | Các đích từ `B1` nhận thêm định nghĩa đến từ lượt lặp trước. |
| 6 | Xử lý lại `B2` | `OUT[B2]` vẫn là `{d1}` | Không có thay đổi mới tới `B1`; vòng lan truyền này dừng. |

Ở điểm `return x`, kết quả là:

```text
IN[B3] = {d0, d1}
```

Điều này khớp với Java: `n <= 0` ngay từ đầu thì `x` giữ giá trị từ `d0`; `n > 0` thì đã ít nhất một lần gán tại `d1` trước khi ra vòng. **Kết quả phân tích là tập vị trí gán có thể tới**, không phải một tập giá trị `int` của `x`: giá trị từ `d1` còn phụ thuộc `n` tại thời điểm gán.

### 5.2. Lượt duyệt sau cùng không phát sinh thông tin mới

Trong phân tích reaching definitions này, `B2` luôn thực hiện `x = n`, nên dù nhận `{d0}`, `{d1}` hay `{d0,d1}`, sau `B2` tập định nghĩa của `x` vẫn là `{d1}`. Khi `B1` đã chứa `{d0,d1}`, join thêm `{d1}` sẽ không thay đổi gì:

```text
IN[B1] = {d0,d1}
candidate từ B2 = {d1}
join = {d0,d1} ∪ {d1} = {d0,d1}
```

Danh sách công việc dần rỗng. Đây là một **fixed point** của phân tích đã định nghĩa. Nhờ trạng thái chỉ có tối đa bốn phần tử trong miền lũy thừa này, không thể có chuỗi mở rộng nghiêm ngặt vô hạn.

## 6. Ví dụ thứ hai: phân tích nullness theo từng cạnh

Trong ứng dụng Java, worklist cũng được dùng với miền thông tin `null`. Xét:

```java
static int safeLength(String input, boolean replace) {
    String value = input;
    if (replace) {
        value = "guest";
    }
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu không có hợp đồng `@NonNull` nào cho `input`, ta bắt đầu với `input = MaybeNull` và `value = MaybeNull` sau phép gán. Mô hình đơn giản:

```text
Null       : chắc chắn bằng null
NonNull    : chắc chắn khác null
MaybeNull  : có thể null hoặc khác null
⊥          : không có đường thực thi tới vị trí đó
```

| Điểm CFG | Trạng thái của `value` | Giải thích |
| --- | --- | --- |
| Sau `value = input` | `MaybeNull` | Chưa biết `input` có `null` không. |
| Nhánh `replace == true` sau `value = "guest"` | `NonNull` | Literal chuỗi chắc chắn không `null`. |
| Nhánh `replace == false` | `MaybeNull` | Giữ nguyên giá trị đầu vào. |
| Điểm nhập hai nhánh | `NonNull ⊔ MaybeNull = MaybeNull` | Join phải giữ khả năng `null` từ nhánh `false`. |
| Cạnh `value == null` đúng | `Null` | Đi tới `return 0`; không tới `value.length()`. |
| Cạnh `value == null` sai | `NonNull` | Đây là đường duy nhất tới `value.length()`. |

Tại câu `value.length()`, trạng thái `NonNull` đã được chứng minh theo các cạnh điều khiển của ví dụ. Một bộ dò chỉ nhìn kết quả join `MaybeNull` mà **không lọc nhánh sau đó** có thể báo NPE sai. Ngược lại, nếu bỏ hẳn câu `if (value == null)`, đường `replace == false && input == null` sẽ thực sự gây `NullPointerException`.

Từ ví dụ này có thể thấy **cùng một phép join** đôi khi mất thông tin, nhưng transfer trên các cạnh về sau có thể khôi phục đủ thông tin để kiểm tra một vị trí cụ thể.

## 7. Viết một phiên bản Java đơn giản để tự quan sát worklist

Đoạn chương trình sau minh họa đúng bài toán reaching definitions ở mục 5. Nó sử dụng **`EnumSet`** làm miền tập định nghĩa của riêng `x` và **`ArrayDeque`** làm worklist. Các chỉ số `0`, `1`, `2`, `3` tương ứng với `B0`, `B1`, `B2`, `B3` trong CFG.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.EnumSet;
import java.util.List;

public class WorklistDemo {
    enum Definition { D0, D1 }

    private static final List<List<Integer>> NEXT = List.of(
            List.of(1),    // B0 -> B1
            List.of(2, 3), // B1 -> B2 hoặc B3
            List.of(1),    // B2 -> B1 (back edge)
            List.of()      // B3: exit
    );

    static EnumSet<Definition> transfer(int block, EnumSet<Definition> input) {
        if (block == 0) {
            return EnumSet.of(Definition.D0); // x = 0
        }
        if (block == 2) {
            return EnumSet.of(Definition.D1); // x = n, kill D0
        }
        return input.clone();                  // giữ nguyên tại B1/B3
    }

    public static void main(String[] args) {
        List<EnumSet<Definition>> in = new ArrayList<>();
        for (int i = 0; i < NEXT.size(); i++) {
            in.add(EnumSet.noneOf(Definition.class));
        }

        Deque<Integer> queue = new ArrayDeque<>();
        boolean[] queued = new boolean[NEXT.size()];
        queue.addLast(0); // đưa entry vào dù state ban đầu rỗng
        queued[0] = true;

        while (!queue.isEmpty()) {
            int block = queue.removeFirst();
            queued[block] = false;
            EnumSet<Definition> after = transfer(block, in.get(block));

            for (int successor : NEXT.get(block)) {
                // Join = hợp tập hợp. Chỉ cập nhật khi thêm được định nghĩa mới.
                if (in.get(successor).addAll(after) && !queued[successor]) {
                    queue.addLast(successor);
                    queued[successor] = true;
                }
            }
        }

        System.out.println(in.get(3)); // [D0, D1]
    }
}
```

Lưu thành `WorklistDemo.java` trong một dự án Java riêng để thử (JDK 9+ vì dùng `List.of`), rồi có thể chạy:

```bash
javac WorklistDemo.java
java WorklistDemo
```

Mẫu code cố ý **chưa** theo dõi điều kiện `n > 0`, chưa xét ngoại lệ và chưa phân biệt một nút tới được nhưng có tập reaching definitions rỗng với nút chưa tới được. Nó đủ để nhìn thấy **hàng đợi + transfer + join + chỉ xếp lịch khi có thay đổi**. Trong analyzer thực tế, hãy dùng trạng thái `⊥` tách biệt cho tình huống unreachable khi miền tập định nghĩa rỗng cũng là một trạng thái có thể xảy ra.

### 7.1. Kiểm tra kết quả thủ công

- Ngay sau `B0`, `x` chỉ có định nghĩa `D0`.
- Sau ít nhất một lượt chạy `B2`, định nghĩa gần nhất của `x` là `D1`.
- Ở `B3`, cả hai khả năng đều phải được giữ, nên kết quả là `[D0, D1]` (thứ tự hiển thị theo enum).
- Chạy lại `B2` sau khi nhận thêm `D1` không thay đổi đầu ra; vòng lặp worklist dừng.

Nhìn vào code, chỗ dùng `addAll(after)` vừa thực hiện **join** vừa trả kết quả **có thay đổi hay không**. Đây là cách hiện thực trực tiếp điều kiện `if merged != state[successor]` của thuật toán tổng quát.

## 8. Khi nào worklist chắc chắn dừng?

Một worklist hữu hạn **không tự động bảo đảm hội tụ**: dù CFG có ít nút, trạng thái tại một nút vẫn có thể thay đổi vô hạn lần trong mô hình được chọn. Để có bảo đảm kết thúc với thuật toán lan truyền cơ bản, thường xét các điều kiện sau:

1. **CFG hữu hạn** với tập nút/cạnh đang phân tích hữu hạn.
2. **Miền có chiều cao hữu hạn** (*finite height*), hoặc có cơ chế thúc đẩy hội tụ như *widening*.
3. **Transfer và join đơn điệu** theo thứ tự trừu tượng: thêm khả năng đầu vào không được làm mất một khả năng đầu ra cần giữ.
4. **Cập nhật tăng theo thứ tự `⊑`**: `state[n]` chỉ được thay bằng `state[n] ⊔ candidate` (hoặc một phép mở rộng bảo thủ phù hợp).
5. **Lập lịch công bằng**: mọi nút được đánh dấu thay đổi cuối cùng đều được xử lý; không bỏ quên công việc trong hàng đợi.

Nếu miền có chiều cao hữu hạn, mỗi nút chỉ có hữu hạn lần **tăng nghiêm ngặt**. Khi không còn tăng, danh sách công việc sẽ rỗng. Với một hệ phương trình luồng dữ liệu đơn điệu và khởi tạo phù hợp từ `⊥`, thuật toán tìm **điểm cố định bé nhất theo thứ tự độ chính xác** thỏa các ràng buộc truyền trạng thái của mô hình đã chọn.

Điều đó khác với việc tìm **chính xác mọi trạng thái runtime**. Ví dụ, reaching definitions có thể có điểm cố định `{d0,d1}` dù không ghi nhận mối liên hệ giữa giá trị `n` và định nghĩa được dùng trên từng đường.

### 8.1. Miền tập định nghĩa hữu hạn khác miền khoảng

Với `k` vị trí gán trong chương trình, miền tập định nghĩa là `𝒫(Defs)`, gồm `2^k` tập nhưng mỗi trạng thái chỉ có thể tăng bằng cách bổ sung các định nghĩa hữu hạn. Worklist vì thế có bảo đảm hội tụ mà không cần widening.

Ngược lại, xét khoảng trên **số nguyên toán học**:

```text
[0, 0] ⊑ [0, 1] ⊑ [0, 2] ⊑ [0, 3] ⊑ ...
```

Chuỗi này có thể tăng không có điểm dừng trong miền khoảng có `+∞`. Với biến Java `int`, miền số cụ thể là hữu hạn, nhưng số mức tăng có thể vẫn quá lớn để chờ hội tụ bằng cách tăng từng đơn vị. Vì vậy **widening** vẫn có ích về hiệu năng và khả năng mở rộng.

### 8.2. Widening: nới nhanh tới xấp xỉ ổn định

```java
static int countToHundred() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

Nếu theo dõi khoảng của `i` tại điểm kiểm tra vòng, kết quả có thể tăng từ `[0,0]` qua `[0,1]`, `[0,2]`... và cuối cùng đến `[0,100]`. Đối với một vòng có giới hạn lớn hoặc không biết trước, lặp như thế có thể tốn nhiều lần.

Một **quy tắc widening khoảng minh họa** phát hiện cận trên đang tăng và thay bằng `+∞`:

```text
Trạng thái cũ:       [0, 0]
Trạng thái mới:      [0, 1]
Widening cho ra:     [0, +∞]
```

`+∞` là ký hiệu trừu tượng “chưa có cận trên hữu ích”, **không phải giá trị `int` của Java**. Sau đó, bộ phân tích có thể dùng điều kiện `i < 100` hoặc **narrowing** để thu hẹp ở những điểm thích hợp. Widening phải được thiết kế để vẫn **bao tất cả giá trị thực tế**; không được giả định `int` không tràn trong những đoạn code có thể overflow.

Widening thường được áp dụng tại một số vị trí như **đầu vòng lặp (loop header)**, không nhất thiết ở mọi cạnh. Dùng widening quá sớm có thể làm mất cận cần thiết để chứng minh chỉ số mảng hợp lệ; dùng quá muộn có thể khiến build/CI phân tích rất chậm.

### 8.3. Fixpoint, widening và narrowing khác nhau thế nào?

| Khái niệm | Vai trò | Lưu ý |
| --- | --- | --- |
| **Fixed point** | Trạng thái ổn định với phép cập nhật của bài toán phân tích. | Không đồng nghĩa tập trạng thái thật chính xác. |
| **Widening (`▽`)** | Đẩy nhanh hội tụ bằng cách nới xấp xỉ, thường ở vòng lặp. | Có thể bỏ mất cận và giữ thêm trường hợp không xảy ra. |
| **Narrowing (`△`)** | Cố gắng lấy lại một phần độ chính xác sau widening. | Không bảo đảm khôi phục toàn bộ thông tin đã mất. |
| **Join (`⊔`)** | Gộp các khả năng từ những đường đi. | Cần giữ mọi khả năng thật nhưng có thể tạo tổ hợp giả. |

Với bài toán reaching definitions ở mục 5, miền hữu hạn nên **không cần widening**. Đây là điểm quan trọng khi mới học: worklist có thể dùng cho nhiều miền; *widening là kỹ thuật đi kèm khi cần*, không phải bước bắt buộc trong mọi worklist.

## 9. Worklist cũng giải được phân tích ngược

Các ví dụ trước đều truyền thông tin theo **chiều tiến** từ đầu phương thức tới cuối. Nhưng **liveness analysis** là một ví dụ truyền thông tin theo **chiều ngược**: biến hiện tại còn “sống” nếu giá trị của nó có thể được đọc về sau trước khi bị gán lại.

```java
static void example() {
    int a = 1;
    int b = 2;
    System.out.println(a);
}
```

Giá trị của `a` còn cần cho lệnh `println(a)`, còn giá trị gán vào `b` không bao giờ được đọc. Phân tích liveness từ cuối phương thức ngược lên đầu dùng:

\[
OUT[n] = \bigcup_{s \in Succ(n)} IN[s]
\]

\[
IN[n] = USE[n] \cup (OUT[n] \setminus DEF[n])
\]

Trong đó `USE[n]` là các biến được đọc trước khi được định nghĩa tại nút, còn `DEF[n]` là những biến được gán làm giá trị cũ không còn cần nữa.

Thay vì đưa các **nút kế tiếp** vào hàng đợi khi `OUT` thay đổi, phân tích ngược thường đưa các **nút tiền nhiệm** vào worklist khi `IN` thay đổi. Cơ chế chung vẫn vậy: **lấy một nút, chạy transfer, join với láng giềng, xếp lại nếu có thay đổi**.

| Phân tích | Hướng truyền chính | Ví dụ thuộc tính |
| --- | --- | --- |
| Forward | Tiền nhiệm → nút hiện tại → kế tiếp | Reaching definitions, nullness, khoảng giá trị, một số dạng taint flow |
| Backward | Nút kế tiếp → nút hiện tại → tiền nhiệm | Liveness, phép tính giá trị còn cần, một số phân tích tiền điều kiện |

Không có lý do buộc mọi bộ phân tích chỉ dùng một hướng. Một công cụ Java thực tế có thể kết hợp phân tích tiến/ngược hoặc dùng **vòng ngoài** để phối hợp kết quả của nhiều phân tích.

## 10. Các quyết định triển khai ảnh hưởng hiệu năng và độ chính xác

### 10.1. Thứ tự duyệt và xử lý vòng lặp

Đối với phân tích tiến, xử lý các nút gần theo **thứ tự đồ thị ưu tiên tiền nhiệm trước hậu nhiệm** có thể giúp trạng thái hữu ích lan xa trong một lượt. Một lựa chọn phổ biến là **reverse postorder (RPO)** trên CFG; phân tích ngược có thể dùng thứ tự thích hợp theo chiều đảo.

Với vòng lặp, cạnh quay lại vẫn làm một số nút phải được tính lại. Sử dụng RPO, hàng đợi ưu tiên hoặc chiến lược xử lý theo các **thành phần liên thông mạnh (SCC)** có thể giảm số lần chạy transfer trong nhiều trường hợp. Đó là **tối ưu lịch trình**, không phải thay đổi ngữ nghĩa Java hay quy tắc suy luận.

### 10.2. Tránh bỏ lỡ những cập nhật nhỏ

Một lỗi triển khai phổ biến là chỉ xếp lại nút khi **kiểu** của trạng thái thay đổi, nhưng bỏ qua thay đổi **nội dung**:

```text
old: {d0}
new: {d0, d1}
```

Cả hai đều là `Set<Definition>`, nhưng có thêm `d1`, nên phải truyền lại. Với khoảng, `[0, 10]` và `[0, 20]` cùng là `Interval` nhưng khác cận trên. **So sánh thay đổi phải dựa trên ngữ nghĩa trạng thái trừu tượng**, không chỉ dựa vào kiểu đối tượng hoặc cùng tham chiếu bộ nhớ.

Nếu trạng thái là đối tượng mutable, việc sửa trực tiếp `state[s]` rồi dùng so sánh tham chiếu có thể gây lỗi không phát hiện sự thay đổi. Hãy dùng trạng thái bất biến hoặc cập nhật theo cách có thể xác định rõ `old` và `merged`.

### 10.3. Đừng quên nhánh bất thường

```java
static int parse(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

CFG đầy đủ có **cạnh ngoại lệ** từ lời gọi `parseInt` sang nhánh `catch` (với những điều kiện phù hợp về loại ngoại lệ). Nếu chỉ xếp lịch cạnh trả về bình thường, worklist sẽ không lan truyền thông tin tới `catch` và có thể kết luận sai rằng `return 0` không bao giờ chạy. Các cạnh từ `finally`, `throw`, `break`, `continue` cũng cần phản ánh đúng luồng điều khiển được phân tích.

### 10.4. Worklist theo phương thức và toàn chương trình

Một analyzer có thể chạy worklist **nội thủ tục** trên CFG của từng phương thức, dùng các *summary* cho lời gọi. Phân tích **liên thủ tục** còn có thể duy trì worklist cho những phương thức hoặc ngữ cảnh gọi bị ảnh hưởng khi thông tin truyền qua call graph thay đổi.

Với **lời gọi đa hình**, việc xác định những implementation có thể được gọi tác động trực tiếp đến tập cạnh của phân tích liên thủ tục. Nếu mô hình call graph quá rộng, các trạng thái từ nhiều triển khai có thể bị join và sinh false positive; nếu bỏ sót triển khai có thể chạy, phân tích có thể bỏ sót lỗi.

### 10.5. Phạm vi và giới hạn của bộ giải

Đối với dự án Java lớn, thời gian phân tích còn phụ thuộc số nút CFG, số cạnh, kích thước trạng thái, chi phí transfer/join, số lần nút bị đưa lại vào worklist và số ngữ cảnh lời gọi. Một quy tắc quá đắt có thể bị công cụ giới hạn thời gian, số trạng thái hoặc số vòng lặp phân tích.

Khi bộ giải dừng vì **giới hạn tài nguyên** thay vì worklist rỗng, **không được gọi kết quả là đã hội tụ**. Một công cụ có thể chọn nâng trạng thái lên `⊤`, báo kết quả chưa đầy đủ hoặc áp dụng heuristic; cách xử lý cụ thể phụ thuộc công cụ và ảnh hưởng đến ý nghĩa cảnh báo.

## 11. Liên hệ worklist với cảnh báo và false positive

Worklist vận chuyển thông tin đã được định nghĩa bởi một bộ phân tích. Nếu miền quá thô hoặc join mất quan hệ giữa biến, kết quả **vẫn có thể hội tụ đúng theo mô hình** nhưng không phản ánh được một sự bảo đảm có thật trong chương trình.

### 11.1. Fixed point đã hội tụ nhưng vẫn báo nhầm NPE

```java
static int lengthWhenEnabled(boolean enabled) {
    String name;
    int mode;

    if (enabled) {
        name = "active";
        mode = 1;
    } else {
        name = null;
        mode = 0;
    }

    if (mode == 1) {
        return name.length();
    }
    return 0;
}
```

Trong mọi lần chạy tới `name.length()`, `mode == 1` chỉ xảy ra khi `enabled` đúng, vì thế `name = "active"` và không có NPE tại vị trí ấy. Tuy nhiên, nếu analyzer dùng **miền nullness cho `name`** và **miền khoảng cho `mode`** rồi gộp hai nhánh độc lập, có thể thu được:

```text
name = MaybeNull
mode = [0, 1]
```

Lọc theo `mode == 1` biến khoảng thành `[1,1]`, nhưng không tự biến `name` thành `NonNull`. Worklist có thể kết thúc và báo *possible null dereference* vì miền phân tích đã mất tương quan `mode == 1 ⇒ name != null`.

Đây là một **false positive có thể xảy ra do độ chính xác của miền**, không phải do worklist chưa chạy đủ lượt. Những giải pháp phân tích nâng cao như *trace partitioning*, *path-sensitive analysis* hoặc miền quan hệ có thể giữ các trạng thái khác nhau qua nhánh, đổi lại thời gian và bộ nhớ tăng.

### 11.2. Khi mô hình thiếu cạnh, không thể tin một kết luận “an toàn”

```java
interface Source {
    String read();
}

static int report(Source source) {
    String text = source.read();
    return text.length();
}
```

Nếu `source` có thể là `null`, lời gọi `source.read()` có thể ném NPE. Ngay cả khi `source` khác `null`, kết quả `read()` cũng có thể là `null` tùy triển khai. Một analyzer chỉ phân tích một implementation trả chuỗi khác `null` có thể kết luận không chính xác. Worklist không thể tự phát hiện những implementation **không có trong mô hình call graph**; nó chỉ lan truyền trạng thái theo các cạnh được cung cấp.

Điều này quan trọng với code dùng dependency injection, plugin, reflection và API thư viện. Một bộ phân tích tĩnh cần mô hình đủ bảo thủ về đích gọi, ngoại lệ và tác dụng phụ, đồng thời có thể có false positive khi phải gộp nhiều trường hợp.

### 11.3. Ứng dụng vào luồng dữ liệu bảo mật

Một analyzer theo dấu dữ liệu không tin cậy (*taint analysis*) cũng có thể chạy worklist. Trạng thái của nó mô tả giá trị nào còn bị đánh dấu **tainted**, truyền qua phép gán/lời gọi, gộp ở nhánh và tiếp tục qua vòng lặp. Khi dữ liệu có thể đến **sink** nhạy cảm, ví dụ một lệnh thực thi SQL ghép chuỗi trực tiếp, công cụ có cơ sở đưa ra cảnh báo.

```java
import java.sql.Statement;
import java.sql.SQLException;

static void unsafeQuery(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Nếu `userInput` đến từ đầu vào không đáng tin cậy, cần cân nhắc **SQL injection**. Việc worklist hội tụ cho biết **tập luồng dữ liệu theo mô hình đã ổn định**, chưa chứng minh đường từ source đến sink luôn khả thi trong thực tế. Bộ phân tích cần thêm điều kiện đường, mô hình lời gọi và các phép xử lý an toàn như tham số hóa với `PreparedStatement` để giảm cảnh báo sai và bỏ sót.

### 11.4. Quy trình kiểm tra một cảnh báo trong IDE, build, CI

| Câu hỏi | Ý nghĩa đối với worklist / fixed point |
| --- | --- |
| Cảnh báo thuộc vị trí CFG nào? | Xác định nút và những cạnh thực sự có thể đi tới đó. |
| Trạng thái tại đó được join từ những đường nào? | Kiểm tra khả năng giả xuất hiện do gộp nhánh. |
| Có điều kiện bảo vệ trước điểm sử dụng không? | Kiểm tra transfer trên cạnh `true`/`false` có được áp dụng. |
| Tham chiếu có thể bị sửa bởi phương thức hoặc alias không? | Kiểm tra tóm tắt lời gọi, heap và luồng dữ liệu. |
| Kết quả phân tích đã hội tụ hay bị cắt bởi giới hạn tài nguyên? | Phân biệt fixed point đạt được với kết quả chưa hoàn tất. |
| JDK, classpath, annotation và rule có nhất quán giữa IDE và CI? | Mô hình đầu vào khác nhau làm kết quả và độ chính xác khác nhau. |

**Không có cảnh báo** không phải một bảo đảm rằng chương trình không lỗi. **Có cảnh báo** cũng chưa chứng minh đầu vào gây lỗi tồn tại; cần xem đường thực thi và khả năng mất thông tin của miền trừu tượng. Khi xác định false positive, ghi lại bằng chứng về nhánh, điều kiện và hợp đồng, rồi mới cân nhắc sửa mã hoặc suppress đúng phạm vi.

## 12. Các lỗi thường gặp khi tự cài đặt worklist

| Sai sót | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xử lý mỗi nút một lần | Không truyền được thông tin từ cạnh quay lại của vòng lặp | Đưa nút vào hàng đợi lại khi trạng thái đổi. |
| Quên đưa `Entry` vào hàng đợi | Không có trạng thái nào được lan truyền | Khởi tạo rõ trạng thái đầu vào và lịch xử lý `Entry`. |
| Khởi tạo mọi nút thành `⊤` cho phân tích may kiểu bao trên | Có thể mất mọi độ chính xác ngay từ đầu | Dùng `⊥` cho nút chưa tới, đặt điều kiện biên đúng tại entry. |
| Dùng phép giao thay vì join ở điểm nhập nhánh trong phân tích may | Có thể làm mất một đường thực tế, bỏ sót lỗi | Xác định rõ lattice và phép gộp đúng của miền. |
| Không có transfer của cạnh điều kiện | Giữ cả nhánh không khả thi, báo thừa | Lọc trạng thái theo nhánh đúng/sai khi được hỗ trợ. |
| Tái xếp lịch mọi nút không cần kiểm tra thay đổi | Lặp vô ích, hiệu năng kém | So sánh trạng thái cũ và kết quả join mới. |
| So sánh mutable state bằng cùng tham chiếu | Không phát hiện thay đổi nội dung | So sánh theo giá trị hoặc dùng trạng thái bất biến. |
| Giả định vòng lặp luôn kết thúc sau vài lượt | Thiếu thông tin và kết luận sai | Dùng điều kiện hội tụ hợp lệ hoặc widening khi cần. |
| Bỏ qua overflow, ngoại lệ, aliasing | Xấp xỉ có thể sai, bỏ sót lỗi | Mô hình hóa đúng ngữ nghĩa Java và dependency. |

Một nguyên tắc chẩn đoán hữu ích: nếu công cụ **bỏ sót khả năng** có thể xảy ra, hãy tìm lỗi ở *đường CFG, transfer, join hoặc điều kiện kết thúc*. Nếu công cụ **báo thêm khả năng không thể xảy ra**, hãy xem *miền có quá thô, join mất quan hệ hoặc thiếu ràng buộc đường đi* hay không.

## 13. Tự luyện tập worklist và fixed point

Thử trả lời trước khi mở lời giải. Giả sử các phân tích dưới đây là **phân tích tiến kiểu may**, dùng join bao trên; chỉ xét những điều kiện được nêu trong đề.

### Bài 1 — Khi nào đưa nút vào hàng đợi?

Trạng thái hiện tại ở `B` là tập định nghĩa `{d0,d1}`. Tiền nhiệm `A` gửi thêm tập `{d1}`. Phép `join` cho kết quả gì? Có cần đưa `B` lại vào worklist không?

### Bài 2 — Một lượt chưa đủ

```java
static int foo(int n) {
    int x = 0;       // d0
    while (n > 0) {
        x = n;       // d1
        n--;
    }
    return x;
}
```

Trong reaching definitions của `x`, vì sao `IN` tại đầu vòng lặp phải chứa cả `d0` và `d1` khi đã đạt fixed point? Sau khi `B2` gán `x = n`, đầu ra của `B2` chứa những định nghĩa nào của `x`?

### Bài 3 — Join hai trạng thái nullness

Một nhánh cho `reference = NonNull`, nhánh khác cho `reference = Null`. Tại điểm nhập nhánh, trạng thái là gì? Có thể kết luận `reference.length()` an toàn ở ngay sau điểm nhập không?

### Bài 4 — Phân biệt hội tụ và chính xác

```java
static int pick(boolean flag) {
    int x = flag ? 2 : 9;
    return x;
}
```

Sau join với miền khoảng, `x` được biểu diễn bằng khoảng nào? Có thể xảy ra `x == 5` khi chạy thực không? Nếu worklist đã rỗng thì sự khác nhau này còn tồn tại không?

### Bài 5 — Forward hay backward?

Muốn kiểm tra giá trị hiện tại của biến `b` có được sử dụng trước lần ghi đè tiếp theo không, nên nghĩ tới loại phân tích nào? Nó lan truyền qua cạnh theo hướng nào?

### Bài 6 — Fixed point có bảo đảm kết thúc không?

Một vòng phân tích khoảng tạo các trạng thái `[0,0]`, `[0,1]`, `[0,2]`, ... trên miền số nguyên toán học không chặn. Vì sao chỉ dùng join có thể không hội tụ trong hữu hạn bước? Kỹ thuật nào có thể hỗ trợ?

### Bài 7 — Phát hiện lỗi lập lịch

Người triển khai có đoạn giả mã:

```text
if type(newState) != type(oldState):
    queue.add(successor)
```

Nếu `oldState = [0, 8]` và `newState = [0, 30]`, điều gì sai? Điều kiện cập nhật hợp lý hơn là gì?

### Bài 8 — Xác định tác động của guard

```java
static int guarded(String value) {
    if (value == null) return 0;
    return value.length();
}
```

Một công cụ nullness cho `value = MaybeNull` tại entry. Trạng thái trên đường tới `value.length()` phải là gì? Nếu kết quả cuối cùng vẫn là `MaybeNull`, nên kiểm tra bước nào của mô hình worklist?

<details>
<summary>Đáp án và giải thích</summary>

1. `{d0,d1} ∪ {d1} = {d0,d1}` nên trạng thái không đổi; **không cần** xếp lại `B`.
2. `d0` tới đầu vòng từ trước lượt đầu; `d1` tới đầu vòng qua cạnh quay lại sau một lượt. `B2` gán lại `x`, giết mọi định nghĩa cũ của `x`, nên đầu ra chỉ là `{d1}`.
3. `NonNull ⊔ Null = MaybeNull`. Chưa có phép kiểm tra bảo vệ nên không thể kết luận lời gọi an toàn; `reference` có thể bằng `null` trên một đường.
4. Khoảng là `[2,9]`, dù giá trị thực chỉ `2` hoặc `9`; `5` không thể xảy ra. Worklist rỗng chỉ cho thấy đã hội tụ theo miền khoảng, **không** loại được các giá trị giả nằm giữa hai giá trị đó.
5. Dùng **liveness analysis**, thường truyền thông tin **ngược** từ hậu nhiệm về tiền nhiệm.
6. Mỗi bước tăng cận trên, có thể tạo chuỗi tăng vô hạn nên worklist không rỗng. Có thể dùng **widening** để nới tới khoảng ổn định như `[0,+∞]`, sau đó narrowing nếu phù hợp.
7. Cả hai trạng thái cùng kiểu `Interval` nhưng khác cận trên, nên phải phát hiện thay đổi. So sánh **nội dung/quan hệ giá trị của trạng thái trừu tượng**, truyền khi `join` thật sự làm trạng thái khác đi.
8. Trên cạnh `value == null` sai, `value = NonNull` và chỉ cạnh ấy dẫn tới `value.length()`. Nếu không suy ra được, kiểm tra transfer/refinement của cạnh điều kiện và cách ghép các đường vào nút sử dụng.

</details>

## 14. Ghi nhớ khi đọc hoặc viết một bộ giải worklist

Worklist gồm bốn ý tưởng xuyên suốt: **trạng thái ở nút**, **hàm chuyển của câu lệnh/cạnh**, **join các đường đến** và **chỉ xếp lại công việc khi kết quả thay đổi**. Vòng lặp khiến một nút có thể phải phân tích nhiều lần; **fixed point** là thời điểm các lần phân tích lại không còn tạo thông tin mới. Miền hữu hạn chiều cao cùng các phép cập nhật đơn điệu thường bảo đảm hội tụ; với miền có chuỗi tăng dài hoặc vô hạn, **widening** có thể cần thiết.

Khi ứng dụng vào phân tích tĩnh Java, cần mô hình đúng nhánh, ngoại lệ, lời gọi phương thức, tràn số, `null` và tác dụng phụ. Một fixed point đạt được **chỉ xác nhận kết quả ổn định trong mô hình đã chọn**; độ tin cậy của cảnh báo còn phụ thuộc tính đầy đủ của CFG, độ chính xác của miền và các giả định về chương trình. Hiểu điều này giúp giải thích đúng false positive và chọn cách kiểm tra, cấu hình công cụ phù hợp trong IDE, build và CI.
