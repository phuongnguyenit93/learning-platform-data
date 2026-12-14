# Đệ quy và việc tính kết quả trên chu trình lời gọi

## Mục tiêu học tập

Phân tích tĩnh một phương thức Java thường chưa đủ để biết dữ liệu có thể bằng `null` hay không, ngoại lệ có thể lan tới người gọi hay không, hoặc đầu vào chưa tin cậy có đi đến một API nguy hiểm hay không. Giá trị và hiệu ứng có thể truyền qua **nhiều phương thức**. Đặc biệt, khi phương thức gọi lại chính nó hoặc hai phương thức gọi qua lại, các kết quả phân tích **phụ thuộc vòng vào nhau**: không thể tính xong một phương thức rồi mới tính phương thức còn lại theo một lượt tuyến tính.

Bài học này giải thích cách xử lý tình huống đó bằng **đồ thị lời gọi** (*call graph*), **thành phần liên thông mạnh** (*strongly connected component — SCC*), **bản tóm tắt phương thức** (*method summary*) và **phép lặp tới điểm cố định** (*fixed point*).

Sau bài học, bạn có thể:

- Phân biệt **phân tích nội phương thức** (*intraprocedural*) với **phân tích liên phương thức** (*interprocedural*).
- Nhận ra đệ quy trực tiếp, đệ quy gián tiếp và **chu trình** trong call graph.
- Tính tay kết quả của một hệ tóm tắt phương thức có phụ thuộc vòng bằng phép lặp từ `⊥` đến khi ổn định.
- Giải thích vì sao SCC cho phép tổ chức thứ tự phân tích và vì sao cần **worklist**, **join**, đôi khi cần **widening**.
- Đánh giá ảnh hưởng của **call context**, đối số, virtual dispatch, heap/alias và thư viện tới kết quả.
- Đọc cảnh báo Java có đường gọi đệ quy mà không nhầm **hội tụ của phân tích** với **kết thúc thực thi** hay bảo đảm không xảy ra lỗi.

Bài thuộc chương **Liên phương thức** của học phần phân tích tĩnh mã nguồn và bytecode Java. Trọng tâm là cách **tính kết quả phân tích khi các phương thức tạo thành chu trình lời gọi**, cùng ứng dụng cho nullness, luồng dữ liệu, bảo mật, IDE, build và CI.

## 1. Vì sao phải phân tích qua ranh giới phương thức?

Xét một đoạn mã Java:

```java
final class NameService {
    static String getName(String input) {
        return normalize(input);
    }

    private static String normalize(String input) {
        return input == null ? "guest" : input.trim();
    }
}
```

Nếu chỉ xem thân `getName`, ta thấy giá trị trả về đến từ lời gọi `normalize`. Muốn biết kết quả có thể bằng `null` hay không, phải tìm hiểu **hành vi trả về của phương thức được gọi**.

Phân tích nội phương thức có thể tạm coi lời gọi là một thao tác không rõ kết quả, dẫn đến nhận định bảo thủ `MAYBE_NULL`. Phân tích liên phương thức có thể dùng hợp đồng hoặc phân tích thân `normalize` để biết phương thức này trả về chuỗi khác `null` trên mọi đường bình thường, với mô hình Java phù hợp.

Tương tự, khi kiểm tra SQL injection, một phương thức controller có thể gọi service, service gọi repository, và repository thực thi SQL. Đường dữ liệu **source → sink** đi qua nhiều lời gọi, nên phân tích riêng từng phương thức dễ bỏ sót liên hệ quan trọng.

### 1.1. Hai phạm vi phân tích

| Tiêu chí | Nội phương thức | Liên phương thức |
| --- | --- | --- |
| Phạm vi | Một phương thức cùng CFG của nó | Nhiều phương thức cùng quan hệ gọi/trả về |
| Đối số | Có thể xem là giá trị không biết hoặc theo tiền điều kiện | Có thể truyền trạng thái từ người gọi tới tham số |
| Giá trị trả về | Có thể dùng hợp đồng/giả định mặc định | Có thể dùng bản tóm tắt hoặc phân tích thân callee |
| Tác dụng phụ | Thường khó suy ra từ lời gọi không được mô hình hóa | Có thể theo dõi ghi field, ngoại lệ, taint và hiệu ứng |
| Chi phí | Thường thấp hơn | Cần xử lý call graph, nhiều ngữ cảnh và đệ quy |
| Rủi ro | Thiếu thông tin hoặc cảnh báo giả | Có thể bùng nổ số ngữ cảnh/đường gọi, phụ thuộc mô hình dispatch |

Phân tích liên phương thức **không có nghĩa** luôn đi sâu vô hạn vào mọi hàm. Công cụ thực tế dùng call graph, tóm tắt, giới hạn ngữ cảnh hoặc mô hình thư viện để kiểm soát chi phí.

## 2. Call graph: mô hình hóa ai có thể gọi ai

**Call graph** là đồ thị có hướng:

- **Nút** biểu diễn phương thức hoặc một phiên bản phương thức gắn với ngữ cảnh phân tích.
- **Cạnh `A → B`** nghĩa là phương thức A có một vị trí gọi **có thể gọi** B theo mô hình của công cụ.

Ở ví dụ thông thường:

```java
static int start(int x) {
    return calculate(x);
}

static int calculate(int x) {
    return adjust(x) + 1;
}

static int adjust(int x) {
    return x * 2;
}
```

Call graph có dạng `start → calculate → adjust`. Nếu không có chu trình và đã xác định được các callee, ta có thể phân tích `adjust` trước, tóm tắt kết quả rồi dùng trong `calculate` và cuối cùng `start`.

### 2.1. Đệ quy trực tiếp và gián tiếp

**Đệ quy trực tiếp**: phương thức gọi lại chính nó.

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

Call graph có cạnh `countdown → countdown` (**self-loop**).

**Đệ quy gián tiếp**: các phương thức gọi qua lại.

```java
static boolean isEven(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n == 0) {
        return true;
    }
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n == 0) {
        return false;
    }
    return isEven(n - 1);
}
```

Call graph chứa `isEven → isOdd` và `isOdd → isEven`. Đây là **chu trình hai nút**. Ví dụ có điều kiện cơ sở `n == 0`; với đầu vào không âm, tham số giảm về 0 về mặt toán học. Tuy nhiên, đối với `n` rất lớn, JVM vẫn có thể hết ngăn xếp trước khi kết thúc và ném `StackOverflowError`. Chứng minh có bước giảm không tự động bảo đảm an toàn tài nguyên runtime.

### 2.2. Call graph là một mô hình, không phải nhật ký chạy thực tế

Java có đa hình và dispatch động:

```java
interface Decoder {
    String decode(String raw);
}

static String read(Decoder decoder, String raw) {
    return decoder.decode(raw);
}
```

Đích của `decoder.decode(raw)` phụ thuộc lớp đối tượng thực tế. Một call graph **bảo thủ** có thể chứa cạnh tới nhiều triển khai `decode`; chỉ một trong chúng được gọi ở một lần chạy cụ thể. Reflection, dependency injection, proxy, dynamic class loading và native code còn có thể làm việc xác định cạnh khó hơn.

Do đó:

- **Thừa cạnh** làm analyzer xét đường gọi không khả thi → có thể tăng *false positive*.
- **Thiếu cạnh** làm bỏ sót phương thức được gọi thật → có thể gây *false negative*.
- Một chu trình trong call graph bảo thủ không nhất thiết được thực thi lặp lại trong mọi lần chạy.

## 3. Thành phần liên thông mạnh (SCC) giúp tìm chu trình

Trong đồ thị có hướng, một **SCC** là một tập nút lớn nhất sao cho từ mỗi nút trong tập đều có đường tới mọi nút khác trong tập.

Một SCC chứa từ hai phương thức trở lên tạo thành vùng có thể gọi qua lại. SCC chỉ có một phương thức cũng được xem là **đệ quy** nếu nút có **self-loop**. Một nút đơn không có self-loop là SCC tầm thường, không phải chu trình đệ quy.

Ví dụ call graph:

```mermaid
flowchart TD
    API["Controller.handle"] --> A["Parser.parse"]
    A --> B["Parser.parseNode"]
    B --> A
    B --> H["Tokenizer.next"]
    API --> L["Logger.record"]
```

Các SCC là:

- `{Parser.parse, Parser.parseNode}`: một SCC đệ quy do hai phương thức gọi qua lại.
- `{Controller.handle}`, `{Tokenizer.next}` và `{Logger.record}`: các SCC một nút, giả sử không có self-loop khác.

### 3.1. Đồ thị co SCC (*condensation graph*)

Nếu thay mỗi SCC bằng một nút và giữ cạnh giữa các SCC, ta thu được **đồ thị không chu trình có hướng (DAG)**:

```mermaid
flowchart LR
    API["Controller.handle"] --> P["SCC: parse + parseNode"]
    P --> T["Tokenizer.next"]
    API --> L["Logger.record"]
```

Điều này cho phép tổ chức phân tích:

1. Xác định call graph với phạm vi và độ chính xác đã chọn.
2. Tìm SCC bằng thuật toán đồ thị như Tarjan hoặc Kosaraju.
3. Với bài toán tóm tắt phụ thuộc vào callee, tính các SCC được gọi bên dưới trước khi dùng tóm tắt của chúng ở SCC gọi phía trên.
4. **Bên trong SCC đệ quy**, các tóm tắt phụ thuộc lẫn nhau nên phải giải **đồng thời bằng lặp tới điểm cố định**.
5. Nếu tóm tắt thay đổi hoặc call graph được mở rộng, đánh giá lại các SCC/người gọi bị ảnh hưởng.

Không thể đặt `parse` “trước” `parseNode` theo nghĩa cả hai đều có kết quả cuối trước khi phân tích phương thức còn lại. Đó chính là điểm khác biệt giữa một DAG lời gọi và một chu trình.

## 4. Ví dụ xuyên suốt: hai phương thức gọi qua lại

Để minh họa cách tính kết quả, ta dùng hàm Java trả về số 1 nếu chẵn và 0 nếu lẻ:

```java
final class Parity {
    static int even(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n");
        }
        if (n == 0) {
            return 1;
        }
        return odd(n - 1);
    }

    static int odd(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n");
        }
        if (n == 0) {
            return 0;
        }
        return even(n - 1);
    }
}
```

Chọn **thuộc tính cần phân tích**:

> Với đầu vào không âm và chỉ xét những lần gọi **kết thúc bình thường**, giá trị trả về của mỗi phương thức có thể thuộc tập nào?

Ta cố ý dùng miền đơn giản **tập giá trị trả về có thể có**, không giữ chính xác quan hệ giữa `n` và tính chẵn/lẻ. Đây là **may-analysis** trên hai giá trị `{0,1}`.

### 4.1. Bản tóm tắt phương thức (*method summary*)

Một summary là mô tả gọn về hành vi của phương thức mà người gọi có thể sử dụng mà không cần phân tích lại toàn bộ thân mỗi lần. Trong ví dụ, ta dùng:

```text
R_even = tập giá trị int có thể trả về bình thường từ even(n)
R_odd  = tập giá trị int có thể trả về bình thường từ odd(n)
         (n được xét trong miền không âm)
```

Chú ý:

- Summary ở đây **bỏ thông tin cụ thể về n**; nó gộp tất cả đầu vào hợp lệ lại.
- Các giá trị là **kết quả có thể xảy ra**, không phải giá trị của một lần gọi xác định.
- Để tập trung vào đường trả về bình thường, ta **không** đưa `IllegalArgumentException` hoặc `StackOverflowError` vào miền kết quả này. Một analyzer theo dõi ngoại lệ/tài nguyên phải dùng summary giàu thông tin hơn.

### 4.2. Viết hệ phương trình cho summary

Trong `even`:

- Nhánh `n == 0` trả về 1.
- Nhánh `n > 0` gọi `odd(n-1)`, nên nhận kết quả có thể trả về của `odd`.

Trong `odd`:

- Nhánh `n == 0` trả về 0.
- Nhánh `n > 0` gọi `even(n-1)`.

Khi bỏ quan hệ tham số như đã định nghĩa, ta có hệ:

```text
R_even = {1} ∪ R_odd
R_odd  = {0} ∪ R_even
```

Hai biến tóm tắt xuất hiện ở cả hai vế. Nếu chưa biết `R_odd`, không thể tính xong `R_even`; nhưng `R_odd` cũng phụ thuộc `R_even`.

### 4.3. Lặp từ bottom tới khi ổn định

Miền là tập con của `{0,1}`, thứ tự là quan hệ bao hàm `⊆`, phần tử nhỏ nhất `⊥ = ∅`, phép join là hợp tập `∪`.

Khởi tạo:

```text
R_even(0) = ∅
R_odd(0)  = ∅
```

Rồi cập nhật đồng thời theo phương trình:

| Lượt | `R_even` | `R_odd` | Giải thích |
| --- | --- | --- | --- |
| 0 | `∅` | `∅` | Chưa lan truyền thông tin |
| 1 | `{1}` | `{0}` | Thu được kết quả từ hai nhánh cơ sở |
| 2 | `{0, 1}` | `{0, 1}` | Kết quả của callee đi ngược qua hai lời gọi |
| 3 | `{0, 1}` | `{0, 1}` | Không còn thay đổi → **điểm cố định** |

Kết quả:

```text
R_even = {0, 1}
R_odd  = {0, 1}
```

Đây là nghiệm nhỏ nhất cho hệ phương trình trong miền đã chọn.

### 4.4. Vì sao kết quả này không vô nghĩa?

Mỗi phương thức thật sự có thể trả về cả 0 lẫn 1 **khi xét tất cả đầu vào không âm**:

| Lời gọi | Đường gọi điển hình | Kết quả |
| --- | --- | --- |
| `even(0)` | Nhánh cơ sở | 1 |
| `even(1)` | `even(1) → odd(0)` | 0 |
| `even(2)` | `even(2) → odd(1) → even(0)` | 1 |
| `odd(0)` | Nhánh cơ sở | 0 |
| `odd(1)` | `odd(1) → even(0)` | 1 |
| `odd(2)` | `odd(2) → even(1) → odd(0)` | 0 |

Nghiệm `{0,1}` là đúng cho câu hỏi “**có thể trả những giá trị nào trên mọi đầu vào hợp lệ?**”, nhưng quá thô nếu câu hỏi là “**`even(10)` trả về gì?**”. Muốn trả lời chính xác ở một call site, cần giữ thông tin về tham số, ví dụ tính chẵn/lẻ của `n`.

## 5. Điểm cố định trên chu trình lời gọi

Gọi vector các summary của một SCC là:

```text
S = (S_A, S_B, ..., S_k)
```

Phân tích thân mỗi phương thức dùng summary hiện có của những phương thức được gọi, rồi tạo ra summary mới. Toàn bộ SCC được mô tả bằng một hàm:

```text
F(S) = (analyze(A, S), analyze(B, S), ..., analyze(k, S))
```

Một **điểm cố định** thỏa:

```text
F(S) = S
```

Trong phân tích *may* trên miền hữu hạn, ta thường khởi tạo từ `⊥` và lặp phép chuyển **đơn điệu** cho tới **điểm cố định nhỏ nhất (least fixed point — LFP)**. Với bài toán cần bao trùm hành vi, tính chất sound còn phụ thuộc mô hình CFG, call graph, ngữ nghĩa Java và phép chuyển, chứ không chỉ việc thuật toán hội tụ.

### 5.1. Phân biệt ba khái niệm quan trọng

| Khái niệm | Ý nghĩa | Sai lầm phổ biến |
| --- | --- | --- |
| **Chu trình call graph** | Có đường từ một phương thức quay lại nó qua các cạnh lời gọi | Cho rằng mỗi lần chạy chắc chắn lặp vô hạn |
| **Điểm cố định của phân tích** | Summary không đổi khi giải lại hệ phương trình | Cho rằng chương trình đã kết thúc thực thi |
| **Điều kiện dừng của đệ quy** | Quy tắc runtime khiến một chuỗi gọi cụ thể có thể kết thúc | Cho rằng tồn tại base case là đủ để an toàn với mọi đầu vào và stack |

Ví dụ `Parity` có base case và giảm tham số trên miền `n >= 0`, nhưng `even(Integer.MAX_VALUE)` không thực tế để thực thi bằng một ngăn xếp lời gọi Java hữu hạn. Ngược lại, bộ phân tích tập kết quả `{0,1}` có thể hội tụ chỉ sau vài lượt dù một lần chạy cụ thể cần rất nhiều lần gọi.

### 5.2. Khi nào cần widening?

Trong ví dụ, miền tập kết quả chỉ có bốn phần tử: `∅`, `{0}`, `{1}`, `{0,1}`. Chuỗi tăng chỉ có hữu hạn bước nên không cần widening.

Nếu summary chứa **khoảng số nguyên toán học**, kích thước heap hoặc thông tin số lần lặp, quá trình lặp có thể tạo chuỗi:

```text
[0,0] → [0,1] → [0,2] → ...
```

Một bộ phân tích có thể dùng **widening** để hội tụ nhanh bằng cách tạo xấp xỉ rộng hơn, rồi đôi khi dùng **narrowing** để tinh chỉnh. Trong phân tích sound, kết quả có thể là **post-fixpoint** đủ bao phủ (`F#(S) ⊑ S`), không nhất thiết LFP chính xác nhất.

Cần mô hình hóa số nguyên Java theo ngữ nghĩa độ rộng bit, tràn số và ngoại lệ tương ứng; phép xấp xỉ trong miền số nguyên toán học không tự bảo đảm đúng cho mọi biểu thức `int`/`long`.

## 6. Thuật toán xử lý SCC bằng worklist

Ý tưởng triển khai ở mức khái niệm:

1. Xây call graph và xác định các SCC.
2. Tạo đồ thị co SCC dạng DAG.
3. Phân tích các SCC callee trước SCC caller nếu bài toán tóm tắt phụ thuộc vào kết quả callee và cách tính cho phép.
4. Trong mỗi SCC đệ quy, khởi tạo summary theo phần tử biên/bottom phù hợp với bài toán.
5. Đưa các phương thức của SCC vào **worklist**.
6. Khi summary của một phương thức thay đổi, đưa những phương thức trong SCC **phụ thuộc vào summary đó** trở lại worklist.
7. Lặp cho tới khi worklist rỗng hoặc đạt một điều kiện dừng có căn cứ như post-fixpoint đủ an toàn.
8. Sau khi SCC ổn định, chuyển summary tới các SCC người gọi; nếu call graph hoặc các giả thiết thay đổi, đánh giá lại phần phụ thuộc.

### 6.1. Pseudocode minh họa

```text
callGraph = buildPossibleCallGraph(program)
components = stronglyConnectedComponents(callGraph)

for component in calleeBeforeCallerOrder(components):
    for method in component:
        summary[method] = initialSummary(method)

    worklist = allMethods(component)

    while worklist is not empty:
        method = pop(worklist)

        inferred = analyzeBodyUsingCurrentSummaries(
            method, summary, callGraph
        )

        updated = join(summary[method], inferred)

        if updated != summary[method]:
            summary[method] = updated

            for caller in callersInsideComponent(method):
                enqueueIfAbsent(worklist, caller)
```

Đây là **giả mã minh họa cho bài toán may-analysis tăng đơn điệu**. Không nên sao chép nguyên xi cho mọi loại phân tích:

- Phần tử khởi tạo của *must analysis* có thể khác `⊥` kiểu tập rỗng.
- Một số summary là **hàm từ trạng thái đầu vào sang đầu ra**, không phải tập giá trị đơn giản.
- Thay đổi tập đích của **virtual call** có thể làm call graph thay đổi và phải tính lại SCC.
- Widening có thể cần thiết nếu miền không có chiều cao hữu hạn.
- Ngoại lệ, heap và tác dụng phụ có thể đòi hỏi nhiều thành phần summary và thứ tự xử lý khác.

### 6.2. Ví dụ truyền thay đổi trong SCC hai nút

Với `even ↔ odd`:

```text
Khởi đầu: even = ∅, odd = ∅
Phân tích even: phát hiện {1} → cập nhật even, đưa odd trở lại queue
Phân tích odd: phát hiện {0} ∪ {1} = {0,1} → cập nhật odd, đưa even vào queue
Phân tích even lại: {1} ∪ {0,1} = {0,1} → cập nhật even
Phân tích odd lại: không đổi
=> SCC ổn định
```

Lịch trên là **bất đồng bộ**, còn bảng ở mục 4 dùng cập nhật **đồng thời theo lượt**. Số bước có thể khác nhau, nhưng với miền hữu hạn, phép chuyển đơn điệu và xử lý công bằng, cả hai có thể hội tụ về cùng LFP.

## 7. Bản tóm tắt phương thức nên giữ thông tin gì?

Không có một dạng summary duy nhất phù hợp mọi mục tiêu. Ta có thể cần:

| Thuộc tính | Summary có thể mô tả | Người gọi dùng để làm gì? |
| --- | --- | --- |
| **Giá trị trả về** | Hằng số, khoảng, tập giá trị, nullness | Biết `return` có thể bằng gì |
| **Tiền/hậu điều kiện** | Ràng buộc đầu vào và đảm bảo đầu ra | Chứng minh guard hoặc điều kiện API |
| **Ngoại lệ** | Loại ngoại lệ có thể thoát khỏi method | Đánh giá đường lỗi và lời gọi chưa xử lý |
| **Taint** | Quan hệ từ tham số/source tới return, field hoặc sink | Tìm đường dữ liệu không tin cậy xuyên nhiều lớp |
| **Hiệu ứng heap** | Trường, phần tử mảng hoặc đối tượng có thể bị đọc/ghi | Phân tích alias, trạng thái chia sẻ và tối ưu |
| **Tài nguyên** | Mở/đóng file, kết nối; trạng thái sau lời gọi | Tìm rò rỉ tài nguyên qua nhiều phương thức |
| **Điều kiện dừng** | Bất biến giảm, giới hạn lời gọi hoặc chưa chứng minh | Phát hiện nguy cơ đệ quy không kết thúc |

Summary càng giàu thông tin thì càng có thể cho kết luận chính xác, nhưng chi phí tạo, lưu và kết hợp cũng cao hơn.

### 7.1. Summary quá thô làm mất quan hệ tham số

Với `even`, summary “có thể trả 0 hoặc 1” không giúp chứng minh `even(10) == 1`. Một summary **nhạy tham số** có thể nói:

```text
Với n không âm:
even(n) = 1 nếu n chẵn, 0 nếu n lẻ
odd(n)  = 0 nếu n chẵn, 1 nếu n lẻ
```

Đây là quan hệ toán học cho kết quả trên những lần gọi kết thúc bình thường; để mô hình JVM chính xác ở `n` cực lớn, vẫn cần xét `StackOverflowError` và tài nguyên thực thi. Một phân tích có thể giữ tính chẵn/lẻ của `n` thay vì gộp mọi giá trị lại.

### 7.2. Context-insensitive và context-sensitive

**Context-insensitive analysis** thường tạo một summary gộp cho nhiều nơi gọi cùng phương thức. Nó tiết kiệm tài nguyên, nhưng có thể làm lẫn trạng thái từ những call site không liên quan.

**Context-sensitive analysis** phân biệt một số ngữ cảnh, chẳng hạn:

- **Call string**: lưu `k` vị trí gọi gần nhất.
- **Object sensitivity**: dùng thông tin đối tượng nhận lời gọi để phân biệt ngữ cảnh.
- **Value/parameter sensitivity**: tách theo thuộc tính đầu vào như nullness hoặc một khoảng giá trị.
- **Summary theo quan hệ đầu vào–đầu ra**: giữ điều kiện dạng “nếu đầu vào thỏa P thì đầu ra thỏa Q”.

Với đệ quy, chuỗi lời gọi có thể dài tùy ý. Nếu giữ toàn bộ call stack mà không giới hạn hoặc không có kỹ thuật hội tụ, số ngữ cảnh sẽ bùng nổ. Vì vậy, phân tích nhạy ngữ cảnh cần **giới hạn, hợp nhất hoặc cơ chế tóm tắt đệ quy**.

## 8. Ví dụ: cảnh báo nullness qua một lời gọi đệ quy

Xét:

```java
final class TextOps {
    static String normalize(String text, int remaining) {
        if (remaining <= 0) {
            return text;
        }

        String next = text == null ? "" : text.trim();
        return normalize(next, remaining - 1);
    }

    static int normalizedLength(String text) {
        return normalize(text, 1).length();
    }
}
```

Ở mức summary **không nhạy đối số**, `normalize` có thể trả `null`: gọi `normalize(null, 0)` đi vào base case và trả `null`. Một analyzer bảo thủ dùng summary chung `MAYBE_NULL` có thể cảnh báo tại `normalize(text, 1).length()`.

Nhưng với lời gọi **đúng bằng `remaining = 1`** ở `normalizedLength`:

1. Kiểm tra `remaining <= 0` là **sai**.
2. Biến `next` luôn khác `null`: nếu `text` null thì `next = ""`; nếu không thì `text.trim()` trả chuỗi khác `null`.
3. Lời gọi đệ quy tiếp theo là `normalize(next, 0)`, rơi vào base case và trả chính `next`.
4. Do đó kết quả ở call site này khác `null` trên đường hoàn tất bình thường.

### 8.1. Bảng so sánh hai mức chính xác

| Câu hỏi | Phân tích gộp mọi ngữ cảnh | Phân tích có quan hệ tham số/đường đi |
| --- | --- | --- |
| `normalize` có **bao giờ** trả `null` không? | Có thể | Có, ví dụ `normalize(null, 0)` |
| `normalize(text, 1)` có trả `null` trên đường bình thường không? | Có thể cảnh báo `MAYBE_NULL` | Có thể chứng minh `NON_NULL` |
| `normalizedLength` có NPE **do kết quả normalize bằng null** không? | Có thể cảnh báo giả | Có thể loại cảnh báo này trên call site đã chứng minh |

Không nên suy rằng `normalize` hoàn toàn an toàn với mọi đầu vào: với `remaining` rất lớn, độ sâu đệ quy vẫn có thể vượt giới hạn stack. **Loại trừ NPE tại một điểm** không đồng nghĩa loại trừ mọi ngoại lệ hay vấn đề tài nguyên.

### 8.2. Vì sao thêm ngữ cảnh giúp giảm false positive?

Summary chung chỉ biết “có ít nhất một trường hợp trả null”, rồi áp dụng khả năng đó cho mọi lời gọi. Summary nhạy tham số biết trường hợp trả null đòi hỏi một điều kiện không thỏa tại call site cụ thể.

Tuy nhiên, độ chính xác tốt hơn đòi hỏi công cụ theo dõi quan hệ giữa đối số và giá trị trả về qua **chu trình gọi chính phương thức đó**, có thể tốn tài nguyên hơn.

## 9. Theo dấu dữ liệu không tin cậy qua các lời gọi đệ quy

Giả sử dịch vụ web nhận một chuỗi do người dùng cung cấp, rồi gọi helper đệ quy để xử lý khoảng trắng:

```java
static String trimRepeatedly(String value, int remaining) {
    if (remaining <= 0 || value == null) {
        return value;
    }
    return trimRepeatedly(value.trim(), remaining - 1);
}
```

Nếu `value` đến từ `request.getParameter("name")`, phép gọi `trim()` **không phải sanitizer SQL**. Kết quả trả về vẫn có thể chứa dữ liệu không tin cậy; một phân tích taint đúng phải giữ thông tin đó qua lời gọi đệ quy.

Ví dụ sử dụng chưa an toàn:

```java
String userInput = request.getParameter("name");
String normalized = trimRepeatedly(userInput, 2);

String sql =
        "SELECT id FROM users WHERE name = '" + normalized + "'";

try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Xử lý dữ liệu.
}
```

Đường dữ liệu có thể là:

```text
HTTP parameter (source)
    → trimRepeatedly(value, 2)
    → trimRepeatedly(value.trim(), 1)
    → trimRepeatedly(value.trim(), 0)
    → returned string
    → SQL string concatenation
    → Statement.executeQuery(sql) (sink)
```

Trong chu trình lời gọi, summary của `trimRepeatedly` có thể biểu diễn **taint từ tham số truyền tới giá trị trả về**. Tính summary đệ quy bằng lặp giúp không bỏ qua tác động chỉ vì hàm gọi lại chính nó.

### 9.1. Cách sửa là tách dữ liệu khỏi cấu trúc SQL

```java
String userInput = request.getParameter("name");
String normalized = trimRepeatedly(userInput, 2);

String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, normalized);

    try (ResultSet rows = ps.executeQuery()) {
        // Xử lý dữ liệu.
    }
}
```

Tham số hóa giúp giá trị được truyền như **dữ liệu**, không ghép vào cú pháp của câu SQL. Không được xem việc cắt khoảng trắng, kiểm tra `null` hoặc giới hạn độ sâu đệ quy là biện pháp thay thế cho tham số hóa.

**Lưu ý về mô hình:** một analyzer chỉ biết `String` và hai phép gọi có thể không đủ; cần có source/sink và quy tắc lan truyền qua thư viện, lời gọi, giá trị trả về. Nếu thiếu mô hình, nó có thể báo “không phát hiện” dù đường nguy hiểm tồn tại.

## 10. Đệ quy, tính dừng và tính an toàn tài nguyên là các bài toán riêng

Ví dụ:

```java
static int sumTo(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
```

Call graph chỉ có một self-loop. Có điều kiện cơ sở; với `n > 0`, đối số giảm về 0. Nhưng hai vấn đề độc lập vẫn tồn tại:

1. **Tràn số `int`:** `sumTo(65_536)` tính tổng lớn hơn `Integer.MAX_VALUE`, nên giá trị trả về không còn tương ứng tổng số học thông thường theo kiểu `int`.
2. **Độ sâu stack:** mỗi lời gọi đệ quy có thể cần stack frame; với `n` đủ lớn, JVM có thể ném `StackOverflowError` trước khi tới base case.

Một summary kiểu “giá trị trả về là `int`” quá thô để chứng minh đúng công thức. Ngay cả khi chứng minh về mặt toán học rằng chuỗi đệ quy có cơ sở, điều đó cũng không bảo đảm runtime có đủ stack.

### 10.1. Cần phân biệt các câu hỏi

| Câu hỏi | Thuộc tính cần phân tích |
| --- | --- |
| Có chu trình trong call graph không? | Cấu trúc gọi |
| Một lời gọi có thể đi qua bao nhiêu tầng đệ quy? | Độ sâu, bất biến giảm, giới hạn đầu vào |
| Mọi đầu vào hợp lệ có kết thúc không? | Tính dừng (*termination*) trong mô hình |
| Có thể xảy ra `StackOverflowError` không? | Tài nguyên runtime, độ sâu stack |
| Có thể tràn `int`/`long` không? | Ngữ nghĩa số học và miền giá trị |
| Giá trị trả về có đúng nghiệp vụ không? | Đặc tả và hậu điều kiện |

**Điểm cố định của summary** chỉ bảo đảm **trạng thái phân tích đã ổn định** theo hệ phương trình. Nó không tự trả lời tất cả các câu hỏi trong bảng.

### 10.2. Đệ quy qua thư viện và callback

Đệ quy không chỉ xảy ra khi nguồn có một lệnh `method()` gọi chính nó. Ví dụ một framework gọi callback, callback gọi lại service và service kích hoạt framework. Nếu call graph không mô hình hóa callback này, chu trình thực có thể bị bỏ sót.

Với ứng dụng Java sử dụng reflection, proxy, dependency injection, listener hoặc event bus, cần kiểm tra cách analyzer xây call graph và các mô hình framework đã bật. Khi thiếu thông tin, **không có SCC** trong call graph của công cụ chưa chắc là bằng chứng **không có vòng gọi** khi chạy thật.

## 11. Những nguồn mất độ chính xác cần nhận biết

| Vấn đề | Hệ quả trong phân tích liên phương thức | Cách điều tra |
| --- | --- | --- |
| **Summary chung cho nhiều call site** | Kết hợp đầu vào không liên quan; cảnh báo `MAYBE_NULL` dù một call site bảo đảm non-null | Xem precondition, context sensitivity, annotation |
| **Virtual dispatch quá rộng** | Thêm callee không thể xảy ra; SCC giả, đường taint giả | Xác nhận lớp đối tượng/cấu hình DI thực tế |
| **Thiếu đích gọi** | Bỏ qua phương thức có lỗi hoặc sink bảo mật | Kiểm tra reflection, proxy, dynamic loading, call graph |
| **Heap/alias chưa chính xác** | Không biết hai tham chiếu có cùng trỏ một đối tượng; gộp hiệu ứng sai | Xem points-to, field sensitivity, escape assumptions |
| **Cắt ngữ cảnh đệ quy** | Bỏ quan hệ tham số–kết quả sau nhiều lời gọi | Xem giới hạn call string, summary recursion |
| **Widening quá sớm** | Khoảng/taint quá rộng, tăng false positive | Kiểm tra miền trừu tượng và bước tinh chỉnh |
| **Timeout hoặc hết ngân sách** | Chưa hoàn tất SCC hoặc chưa phân tích đủ đường | Báo trạng thái *incomplete*, không coi là chứng minh an toàn |
| **Mô hình thư viện thiếu** | Hiệu ứng của API hoặc exception bị bỏ sót | Bổ sung hợp đồng, stub hoặc rule phù hợp |

Khi đọc một báo cáo, hãy tách bốn vấn đề:

1. **Đường gọi có thể xảy ra thật không?**
2. **Thông tin được truyền qua lời gọi và trở về có chính xác không?**
3. **Chu trình đã được giải tới trạng thái ổn định đủ tin cậy chưa?**
4. **Thuộc tính mà công cụ kiểm tra có khớp yêu cầu nghiệp vụ/bảo mật không?**

Một cảnh báo sai có thể do bước 1 hoặc 2, dù phép lặp fixed point ở bước 3 hoàn toàn chính xác.

## 12. Ứng dụng trong IDE, build, CI và review Java

### 12.1. IDE: lần theo chuỗi gọi, không chỉ nhìn dòng cảnh báo

Nếu IDE báo `Possible null dereference` hoặc `Untrusted input reaches SQL query`:

- Mở **vị trí cảnh báo** và xem giá trị đến từ phương thức nào.
- Lần theo caller/callee và đường dữ liệu (nếu công cụ hiển thị).
- Kiểm tra guard, tiền điều kiện và giá trị trả về trên **đúng call site**.
- Với recursion, xác định base case và các đối số đổi ra sao sau mỗi lần gọi.

Không nên tắt cảnh báo chỉ vì “ở đây có kiểm tra `null`”: việc kiểm tra phải nằm trên **mọi đường liên quan** và phải bảo vệ đúng giá trị được dùng.

### 12.2. Build: phân tích nguồn và bytecode có góc nhìn khác nhau

Các công cụ như PMD hoặc SonarJava có thể sử dụng AST và các phép phân tích ngữ nghĩa của mã nguồn; SpotBugs phân tích bytecode sau khi biên dịch. **Không phải mọi rule đều là phân tích liên phương thức**, và không phải mọi công cụ đều mô hình hóa đệ quy, callback hoặc dynamic dispatch với cùng độ chính xác.

Trong dự án Maven, lệnh:

```bash
mvn -B clean verify
```

chỉ chạy những plugin/goal đã được cấu hình hoặc gắn vào vòng đời build. Lệnh này **không tự bật** toàn bộ công cụ phân tích tĩnh hoặc chế độ kiểm tra liên phương thức; bộ phân tích bytecode cần có file `.class` được biên dịch trước.

### 12.3. CI: minh bạch về giới hạn

Với quy tắc có mức độ nghiêm trọng cao, ví dụ nguồn dữ liệu không tin cậy đến sink SQL:

1. Ghi **rule ID, phiên bản công cụ, cấu hình** và phạm vi phân tích.
2. Xem **chuỗi caller/callee**, các tham số, kết quả trả về và điểm sink.
3. Phân loại lỗi tái hiện được, false positive có chứng cứ hay kết quả **chưa xác định** do giới hạn.
4. Thêm kiểm thử hồi quy thích hợp và xác nhận bản sửa.
5. Chỉ suppress với giải thích cụ thể, tránh làm mất các cảnh báo cùng loại ở vị trí khác.

Với SCC lớn hoặc recursion phức tạp, một analyzer có thể áp dụng giới hạn độ sâu hoặc timeout. Nếu phân tích **chưa hoàn tất**, CI nên hiển thị trạng thái đó như một thông tin riêng, không biến nó thành “đã chứng minh sạch lỗi”.

### 12.4. Code review: xác nhận ý định ngoài mô hình

Reviewer nên kiểm tra: đệ quy có cần thiết không, base case bao phủ đầu vào nào, trạng thái nào thay đổi, dữ liệu ra khỏi hàm có giữ hợp đồng không, và có lựa chọn lặp (*iterative*) hoặc cấu trúc dữ liệu an toàn hơn khi độ sâu quá lớn không.

Ví dụ với cây dữ liệu do người dùng gửi, một cấu trúc được gọi là “tree” có thể chứa vòng tham chiếu nếu không được kiểm soát. Phương thức duyệt đệ quy không có kiểm tra đối tượng đã thăm có thể chạy vô hạn theo logic cấu trúc hoặc tràn stack; đây là thuộc tính dữ liệu/heap, không chỉ là hình dạng call graph.

## 13. Bài tập thực hành

### Bài 1 — Tìm SCC trong call graph

Cho các cạnh:

```text
A → B
B → C
C → B
C → D
D → E
E → E
```

**Yêu cầu:** liệt kê các SCC, xác định SCC nào có đệ quy và nêu thứ tự xử lý hợp lý khi summary caller phụ thuộc vào callee.

**Gợi ý giải:** các SCC là `{A}`, `{B,C}`, `{D}` và `{E}`. `{B,C}` là đệ quy gián tiếp; `{E}` có self-loop nên đệ quy trực tiếp. Với chiều phụ thuộc vào callee, xử lý `{E}` trước `{D}`, rồi `{B,C}`, cuối cùng `{A}`. Trong `{B,C}` phải lặp tới ổn định.

### Bài 2 — Giải hệ tóm tắt bằng tập hợp

Cho:

```text
S_A = {ok} ∪ S_B
S_B = {warn} ∪ S_A
```

Miền là tập con của `{ok,warn}`, khởi tạo cả hai bằng `∅`.

**Yêu cầu:** tính hai lượt và nghiệm ổn định.

**Gợi ý giải:** lượt 1: `S_A={ok}`, `S_B={warn}`. Lượt 2: cả hai là `{ok,warn}`. Lượt 3 không đổi. Đây là LFP theo thứ tự bao hàm trên miền tập hữu hạn.

### Bài 3 — Phân biệt summary chung với summary theo tham số

```java
static String normalize(String text, int n) {
    if (n <= 0) return text;
    return normalize(text == null ? "" : text, n - 1);
}
```

**Câu hỏi:** tại sao summary không nhạy ngữ cảnh có thể báo kết quả `MAYBE_NULL`, dù `normalize(null, 1)` trả chuỗi khác null trên đường bình thường?

**Gợi ý giải:** `normalize(null, 0)` trả `null`, nên summary chung giữ trường hợp đó. Nhưng `normalize(null, 1)` chọn nhánh đệ quy với đối số chuỗi rỗng và n=0; kết quả khác null. Cần giữ quan hệ giữa đối số và đường đi để loại cảnh báo giả tại call site.

### Bài 4 — Đệ quy có base case đã đủ an toàn chưa?

```java
static int sumTo(int n) {
    if (n <= 0) return 0;
    return n + sumTo(n - 1);
}
```

**Câu hỏi:** với `n > 0`, có thể coi kết quả luôn đúng tổng toán học và không bao giờ ném lỗi không?

**Gợi ý giải:** không. Với `n` đủ lớn, tổng vượt miền `int` và có thể tràn; độ sâu đệ quy có thể gây `StackOverflowError`. Tính dừng toán học, tính đúng số học và an toàn tài nguyên là các câu hỏi riêng.

### Bài 5 — Virtual dispatch và false positive

Một call site gọi `decoder.decode(raw)` qua interface. Analyzer cho rằng hai implementation đều có thể gọi; một triển khai trả `null`, còn cấu hình runtime chỉ đăng ký triển khai luôn trả khác null.

**Câu hỏi:** vì sao có cảnh báo `MAYBE_NULL`? Có thể xóa cạnh call graph ngay không?

**Gợi ý giải:** mô hình đa hình bảo thủ bao gồm cả implementation có thể trả null. Muốn chứng minh cảnh báo giả, cần căn cứ chắc chắn về loại đối tượng, DI/cấu hình và môi trường chạy. Không tùy ý bỏ cạnh chỉ vì trong một bài test nó không xuất hiện.

### Bài 6 — Taint qua helper đệ quy

Một hàm đệ quy chỉ gọi `trim()` trên chuỗi HTTP rồi trả về chuỗi; người gọi nối kết quả vào SQL.

**Câu hỏi:** dữ liệu đã an toàn để ghép vào SQL chưa? Summary nào cần theo dõi?

**Gợi ý giải:** chưa. `trim()` không phải sanitizer SQL. Summary cần biểu diễn đường lan truyền `tainted input → tainted return`, rồi nối tới SQL sink. Sửa bằng truy vấn tham số hóa.

### Bài 7 — Hội tụ không đồng nghĩa chương trình kết thúc

Bộ phân tích tính tóm tắt `R_even=R_odd={0,1}` sau ba lượt, trong khi lời gọi `even` với đối số rất lớn có thể làm JVM tràn stack.

**Câu hỏi:** có mâu thuẫn không?

**Gợi ý giải:** không. Fixed point là sự ổn định của **summary trừu tượng**; thực thi runtime vẫn có thể cần nhiều stack frame, gặp giới hạn tài nguyên hoặc ném exception. Summary tập giá trị trả về chỉ nói về **các lần trả về bình thường**, không phải mọi hiệu ứng.

### Bài 8 — Kết quả chưa hoàn tất

Một analyzer dừng trong khi xử lý SCC do hết thời gian và không báo đường taint tới sink.

**Câu hỏi:** có thể kết luận không có SQL injection trong SCC đó không?

**Gợi ý giải:** không. Việc chưa đạt trạng thái phân tích ổn định hoặc chưa duyệt đủ đường có thể che giấu lỗi. Cần ghi trạng thái *incomplete*, tăng ngân sách hoặc cải thiện mô hình, kết hợp kiểm thử và review. “Không tìm thấy cảnh báo” không đồng nghĩa “đã chứng minh không có lỗi”.

## 14. Những điểm cần nhớ

1. **Phân tích liên phương thức** nối dữ liệu và hiệu ứng qua caller/callee. Một CFG nội phương thức không tự biết đầy đủ hành vi của mọi lời gọi.
2. **Call graph** là mô hình các đích gọi có thể xảy ra. Đệ quy trực tiếp tạo self-loop; đệ quy gián tiếp tạo chu trình qua nhiều phương thức.
3. **SCC** gom các phương thức gọi qua lại. Đồ thị co SCC là DAG, nên có thể xử lý callee trước caller; bên trong SCC đệ quy phải giải phụ thuộc vòng.
4. **Method summary** mô tả kết quả hoặc hiệu ứng theo thuộc tính cần kiểm tra. Summary có thể chứa nullness, taint, khoảng giá trị, ngoại lệ hoặc quan hệ tham số–kết quả.
5. **Fixed point** là trạng thái summary không đổi khi tính lại hệ phương trình. Với miền hữu hạn, chuyển đơn điệu và worklist đúng, có thể tính nghiệm nhỏ nhất từ khởi tạo phù hợp.
6. **Context sensitivity** giúp tránh trộn kết quả các call site khác nhau, nhưng tạo thêm ngữ cảnh, đặc biệt tốn kém trong chu trình đệ quy.
7. **Hội tụ của phân tích không chứng minh chương trình dừng hay không tràn stack.** Số học, tài nguyên, heap, alias và ngoại lệ vẫn cần mô hình riêng.
8. **Độ tin cậy của cảnh báo** phụ thuộc cả khả năng bao phủ call graph, độ chính xác summary, mô hình thư viện và giới hạn phân tích. SCC được tính ổn định trên đồ thị thiếu cạnh vẫn có thể bỏ sót lỗi.

Khi phân tích một cảnh báo xuyên nhiều phương thức Java, hãy đặt câu hỏi theo thứ tự: **Lời gọi thật có thể đi tới những phương thức nào? Chúng tạo SCC hay không? Thông tin nào phải truyền qua tham số, giá trị trả về và heap? Summary đã hội tụ với giả thiết nào? Đường bị cảnh báo có khả thi theo runtime và đúng thuộc tính đang kiểm tra không?** Trả lời được các câu hỏi này là nền tảng để hiểu đệ quy và xử lý kết quả phân tích liên phương thức một cách có căn cứ.
