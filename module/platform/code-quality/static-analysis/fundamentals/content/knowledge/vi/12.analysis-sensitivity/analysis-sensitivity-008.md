# Độ chính xác tăng cùng chi phí thời gian và bộ nhớ

Phân tích tĩnh Java cần trả lời nhiều câu hỏi khó: “Giá trị này có thể là `null` không?”, “Dữ liệu từ request có thể đi vào câu SQL không?”, “Một lời gọi khác có sửa trường đối tượng này không?” hoặc “Nhánh gây lỗi có thực sự chạy được không?”. Để trả lời chính xác hơn, bộ phân tích có thể phân biệt **thứ tự câu lệnh**, **những đường đi khác nhau**, **ngữ cảnh lời gọi**, **đối tượng trong heap** và **quan hệ giữa các biến**. Nhưng càng giữ nhiều khác biệt, công cụ càng cần thêm **trạng thái, thời gian xử lý và bộ nhớ**.

Chủ đề **“Độ chính xác tăng cùng chi phí thời gian và bộ nhớ”** thuộc chương **Độ nhạy phân tích** của module phân tích tĩnh mã nguồn và bytecode. Bài học giải thích vì sao có những cảnh báo *false positive* do mất thông tin, khi nào tăng độ nhạy có ích, tại sao không thể luôn bật cấu hình “mạnh nhất”, và cách cân bằng yêu cầu trong **IDE, build, CI**. Các ví dụ dùng Java, nhưng nguyên lý còn áp dụng cho nhiều bộ phân tích tĩnh khác.

> **Ý tưởng trọng tâm:** Muốn ít nhập nhằng hơn, công cụ thường phải phân biệt nhiều trạng thái hơn. Tuy nhiên, “tăng độ nhạy” không đảm bảo mọi cảnh báo đều biến mất, mọi kết quả đều chính xác hơn trong một triển khai thực tế, hay thời gian chạy luôn tăng theo cùng một tỷ lệ.

Sau bài học, bạn có thể:

1. Phân biệt **độ chính xác** (*precision*), **tính đúng đắn bảo thủ** (*soundness*) và **độ bao phủ** của một lượt quét.
2. Mô tả các chiều **flow-, path-, context-, object-, field-** và **heap-sensitivity**, cùng miền giá trị trừu tượng.
3. Tính tay ví dụ Java mà một phân tích thô báo dư nhưng phân tích nhạy hơn loại được đường giả.
4. Giải thích vì sao số trạng thái, ngữ cảnh, quan hệ heap hoặc truy vấn solver làm tăng chi phí.
5. Chọn độ nhạy theo tính chất cần kiểm tra, quy mô dự án, mục tiêu phản hồi và ngân sách tài nguyên.
6. Đọc cảnh báo và báo cáo benchmark mà không nhầm **không thấy cảnh báo** với **đã chứng minh an toàn**.

## 1. “Độ chính xác” ở đây là chính xác theo nghĩa nào?

Trong phân tích tĩnh, ta thường không tính chính xác toàn bộ tập trạng thái thực của một chương trình mà dùng **biểu diễn trừu tượng**. Giả sử `C(p)` là tập trạng thái cụ thể có thể tới điểm `p`, còn `A(p)` là trạng thái trừu tượng do công cụ suy ra. Nếu `γ` là hàm diễn giải trạng thái trừu tượng thành tập trạng thái cụ thể, một xấp xỉ bảo thủ đúng cần đáp ứng:

\[
C(p) \subseteq \gamma(A(p)).
\]

Nghĩa là các trạng thái thật phải nằm trong phạm vi mà công cụ mô tả. Công cụ có thể mô tả **thừa** các trạng thái không thể xảy ra: đây là một nguồn gây *false positive* khi kiểm tra một điều kiện nguy hiểm.

Nếu hai cách phân tích có các kết quả `A_1(p)` và `A_2(p)`, thì cách thứ hai **chính xác hơn tại điểm đó** khi:

\[
C(p) \subseteq \gamma(A_2(p)) \subseteq \gamma(A_1(p)).
\]

Ở đây `A_2` loại bớt khả năng giả nhưng vẫn giữ mọi trạng thái thật. Tuy nhiên, hai miền trừu tượng có thể **không so sánh được**: một miền biết giới hạn số, miền khác biết tính chẵn/lẻ. Không nên mặc định rằng mọi cấu hình “nâng cao” đều tạo kết quả là tập con của mọi cấu hình cũ.

| Khái niệm | Câu hỏi cần trả lời | Không nên nhầm với |
| --- | --- | --- |
| **Precision** | Phân tích phân biệt được bao nhiêu trường hợp/loại bỏ bao nhiêu khả năng giả? | Số dòng code hay số luật đã quét |
| **Soundness** | Mô hình có bao phủ các hành vi thật thuộc phạm vi đã cam kết không? | Không phát sinh false positive |
| **Coverage/độ bao phủ** | Những module, phương thức, đường đi hay loại hành vi nào đã được xem xét? | Độ chính xác của từng kết quả |
| **False positive** | Cảnh báo được phát ra nhưng tình huống lỗi không xảy ra theo hợp đồng/thực thi đang xét | Mọi cảnh báo khó tái hiện |
| **False negative** | Có lỗi thật thuộc phạm vi mục tiêu nhưng công cụ không cảnh báo | Chỉ xảy ra khi phân tích chạy chậm |
| **Chi phí** | CPU, thời gian, bộ nhớ, số trạng thái, lượng I/O/cache | Chỉ số cảnh báo cuối cùng |

**Quan hệ cần nhớ:** Nếu hai phân tích đều sound cho cùng một tính chất và mô hình, một phân tích chính xác hơn **có thể** loại thêm false positive. Nhưng nếu công cụ sử dụng timeout, giới hạn đường đi, bộ mô hình thư viện thiếu hoặc heuristic khác nhau, kết quả thực tế không nhất thiết tuân theo quan hệ đơn giản này.

## 2. Vì sao tăng độ nhạy thường làm tăng chi phí?

Mỗi lần phân biệt thêm một trường hợp, công cụ cần có chỗ lưu thông tin và cơ chế truyền thông tin đến các điểm liên quan. Những trường hợp đó đến từ nhiều nguồn:

- **Các điểm chương trình:** cùng một biến có thể mang trạng thái khác nhau trước/sau từng lệnh.
- **Nhánh điều khiển:** điều kiện `if`, `switch`, `try/catch` làm nảy sinh các đường đi khác nhau.
- **Lời gọi:** cùng một phương thức được gọi với tham số, receiver và tiền điều kiện khác nhau.
- **Heap và alias:** một trường như `box.value` có thể thuộc nhiều đối tượng khác nhau hoặc được ghi qua nhiều tham chiếu.
- **Miền giá trị:** khoảng, đồng dư, quan hệ giữa các biến, biểu thức ký hiệu hoặc đường taint có độ lớn khác nhau.

Sơ đồ trực giác:

```mermaid
flowchart TD
    A["Nhiều đường đi, caller, object, biến"] --> B["Muốn giảm nhập nhằng"]
    B --> C["Giữ trạng thái/ngữ cảnh/ràng buộc riêng"]
    C --> D["Tăng số bản ghi và thao tác phân tích"]
    D --> E["CPU, bộ nhớ, thời gian, truy vấn solver"]
    E --> F["Phải đặt ngân sách và chọn lọc"]
    F --> G["Có thể giảm false positive ở những luật phù hợp"]
```

**Không có một con số chi phí chung cho mọi kỹ thuật.** Hai bộ phân tích cùng gắn nhãn “context-sensitive” có thể sử dụng khóa ngữ cảnh, cache, summary và mô hình heap khác nhau, dẫn tới mức tiêu thụ tài nguyên rất khác.

## 3. Flow sensitivity: phân biệt trạng thái trước và sau câu lệnh

**Flow-sensitive analysis** lưu và truyền thông tin theo thứ tự điều khiển (CFG). **Flow-insensitive analysis** thường tổng hợp các khả năng trên một phạm vi mà không phân biệt đủ vị trí trước/sau câu lệnh.

```java
static int result() {
    int x = 0;        // d1
    x = 7;            // d2
    return 100 / x;   // u1
}
```

Tại `u1`, `x` chắc chắn bằng `7`; phép chia không gây lỗi chia cho 0. Một phân tích **không nhạy luồng** theo tập giá trị có thể ghi nhận `x ∈ {0,7}` cho phương thức và cảnh báo khả năng mẫu số bằng 0. Một phân tích **nhạy luồng** ghi:

| Điểm | Thông tin về `x` | Ý nghĩa |
| --- | --- | --- |
| Sau `d1` | `x = 0` | `d1` là phép gán hiện hành |
| Sau `d2` | `x = 7` | `d2` ghi đè `d1` |
| Trước `u1` | `x = 7` | Mẫu số không bằng 0 |

**Lưu ý:** Đây là ví dụ cho việc *một phân tích flow-insensitive đơn giản có thể mất thông tin*. Không phải mọi công cụ flow-insensitive đều chắc chắn cảnh báo; chúng có thể có các kỹ thuật riêng để phát hiện hằng số hay mẫu gán.

### 3.1. Chi phí phát sinh ở đâu?

Một bộ phân tích nhạy luồng thường cần trạng thái `IN/OUT` cho nhiều khối/lệnh, phép **join** tại điểm hợp nhánh và phép lặp tới **điểm cố định** khi có vòng lặp. Với mô hình thô, bộ nhớ tăng theo số **điểm chương trình × kích thước trạng thái**; chi phí truyền còn phụ thuộc số cạnh CFG và số lần cập nhật.

Phân tích flow-insensitive có thể lưu trạng thái chung cho cả phương thức hoặc chương trình, giúp giảm số vị trí thông tin, nhưng dễ hợp những giá trị đã bị ghi đè.

### 3.2. Nhạy luồng không đồng nghĩa nhạy đường đi

Ngay cả khi tính đúng thứ tự câu lệnh, một bộ phân tích vẫn có thể **hợp trạng thái sau `if`** và quên tương quan giữa các điều kiện. Đó là vấn đề của **path sensitivity**, chiều khác với flow sensitivity.

## 4. Path sensitivity: giữ tương quan giữa các nhánh

**Path-sensitive analysis** phân biệt những đường đi bởi ràng buộc điều kiện. **Path-insensitive analysis** thường hợp thông tin khi các nhánh gặp lại, có thể tạo những tổ hợp giá trị không thể xảy ra trên đường chạy thật.

### 4.1. Ví dụ cảnh báo NPE do mất tương quan

```java
static int guardedLength(boolean enabled) {
    String text = null;

    if (enabled) {
        text = "ready";
    }

    if (enabled) {
        return text.length();
    }
    return 0;
}
```

Giả sử `enabled` không bị thay đổi giữa hai câu `if`. Trên đường đi vào `text.length()`, điều kiện thứ hai đòi `enabled == true`; vì vậy nhánh thứ nhất đã gán `"ready"` cho `text`. **Không có NPE do `text == null`** ở lời gọi đó.

Một phân tích nullability nhạy luồng nhưng không giữ tương quan có thể làm:

```text
Sau câu if thứ nhất:
    text = MAYBE_NULL

Ở đầu câu if thứ hai:
    nếu không ghi nhớ quan hệ text với enabled
    text vẫn MAYBE_NULL

Tại text.length():
    cảnh báo NPE khả dĩ
```

Một phân tích nhạy đường đi giữ riêng:

| Đường | Điều kiện đường đi | Trạng thái `text` | Đi tới `length()`? |
| --- | --- | --- | --- |
| `P1` | `enabled == true` | `NON_NULL` | Có, an toàn về null |
| `P2` | `enabled == false` | `NULL` | Không, trả `0` |

Trong mô hình này, điều kiện `enabled == true ∧ enabled == false` là **bất khả thi**; path sensitivity hoặc một miền quan hệ đủ mạnh có thể loại tổ hợp giả.

### 4.2. Chi phí: số đường có thể tăng theo cấp số mũ

Với `n` điều kiện Boolean độc lập và mỗi điều kiện đều có hai nhánh khả thi, số tổ hợp có thể đạt:

\[
N_{\text{paths}} = 2^n.
\]

| Số nhánh độc lập | Số tổ hợp tiềm năng |
| ---: | ---: |
| 5 | 32 |
| 10 | 1.024 |
| 15 | 32.768 |
| 20 | 1.048.576 |

Đây là **trường hợp xấu**, không phải khẳng định mọi phương thức 20 nhánh tạo hơn một triệu trạng thái. Solver có thể loại đường bất khả thi; state merging, tóm tắt đường đi và ngân sách độ sâu có thể giảm số trạng thái. Nhưng những kỹ thuật đó cũng có chi phí riêng hoặc làm mất một phần thông tin.

### 4.3. Path sensitivity có nhất thiết cần SMT solver?

**Không.** Một công cụ có thể giữ trạng thái khác nhau trên các nhánh, dùng các điều kiện đơn giản (như `x != null`) để tinh chỉnh mà không cần SMT. Solver SAT/SMT hữu ích khi phải kiểm tra công thức phức tạp, quan hệ số hoặc đường đi dài, nhưng không phải điều kiện bắt buộc của mọi phân tích nhạy đường đi.

Khi solver trả `UNKNOWN` hoặc hết ngân sách, không được coi một đường là `UNSAT` chỉ vì engine chưa tìm được nhân chứng.

## 5. Context sensitivity: cùng phương thức nhưng caller khác nhau

**Context-sensitive analysis** phân biệt **ngữ cảnh gọi** khi phân tích cùng một phương thức. **Context-insensitive analysis** có thể dùng một summary/trạng thái tổng hợp cho nhiều lời gọi với đầu vào rất khác nhau.

```java
static String chooseLabel(boolean useDefault) {
    return useDefault ? "guest" : null;
}

static int knownSafe() {
    String s = chooseLabel(true);  // C1
    return s.length();
}

static int knownUnsafe() {
    String s = chooseLabel(false); // C2
    return s.length();            // NPE nếu lời gọi kết thúc bình thường
}
```

Theo ngữ nghĩa phương thức, `chooseLabel(true)` trả chuỗi không null, còn `chooseLabel(false)` trả null. Một summary thô:

```text
chooseLabel(boolean):
    return = MAYBE_NULL
```

có thể khiến công cụ **cảnh báo dư tại `knownSafe`**, dù cảnh báo tại `knownUnsafe` là đúng.

Phân tích theo ngữ cảnh có thể giữ hai bộ thông tin:

```text
Context C1:
    argument useDefault = true
    return = NON_NULL

Context C2:
    argument useDefault = false
    return = NULL
```

Tuy nhiên, **context sensitivity không phải cách duy nhất** để giải quyết: một summary **quan hệ** như `useDefault == true ⇒ return != null` có thể dùng lại trong nhiều ngữ cảnh mà vẫn đủ chính xác. Khi lựa chọn phương pháp, hãy hỏi *chiều thông tin nào thực sự bị mất*, chứ không chỉ nhìn tên kỹ thuật.

### 5.1. Các khóa ngữ cảnh phổ biến

| Chiến lược | Phân biệt dựa trên | Thường hữu ích với |
| --- | --- | --- |
| Call-site sensitivity / `k`-CFA | Chuỗi tối đa `k` điểm gọi trước đó | Cùng hàm được gọi từ nhiều nơi |
| Object sensitivity | Receiver hoặc chuỗi đối tượng receiver | Ứng dụng Java hướng đối tượng với nhiều instance |
| Type sensitivity | Kiểu receiver/ngữ cảnh liên quan | Cắt bớt đích gọi ảo khi kiểu có ích |
| Value/context specialization | Điều kiện hay thuộc tính tham số | Lời gọi có hợp đồng đầu vào thay đổi |

Những cách này có thể kết hợp; tên và cách thực thi phụ thuộc từng analyzer.

### 5.2. Vì sao số ngữ cảnh tăng nhanh?

Nếu tại mỗi tầng lời gọi có tối đa `c` khả năng điểm gọi khác nhau và phân biệt chuỗi dài `k`, số khóa ngữ cảnh tiềm năng ở trường hợp xấu có thể **tăng theo lũy thừa của `c` theo `k`** (một trực giác dạng `O(c^k)`, không phải công thức đo runtime chung).

Mỗi context có thể mang trạng thái đầu vào, kết quả, summary, tập đích gọi và thông tin heap riêng. Nếu nhiều caller khác nhau, cùng một phương thức phải được phân tích lại hoặc giữ nhiều phiên bản kết quả.

**Giới hạn:** Phân biệt theo call site không tự tách hai lần thực thi **cùng call site** trong vòng lặp; với đệ quy, chuỗi ngữ cảnh còn cần giới hạn hoặc cơ chế trừu tượng hóa.

## 6. Object sensitivity, heap và alias: cần phân biệt instance

Trong Java, dữ liệu không chỉ nằm ở biến cục bộ. Một phép ghi `a.value = 3` có thể ảnh hưởng mọi tham chiếu alias với `a`. Nếu bộ phân tích gộp nhiều instance thành **một đối tượng trừu tượng**, nó có thể mất tính phân biệt giữa chúng.

```java
final class Holder {
    String value;
    Holder(String value) { this.value = value; }
}

static Holder fresh(String text) {
    return new Holder(text); // Allocation site S1
}

static int check() {
    Holder safe = fresh("ok");
    Holder other = fresh(null);
    return safe.value.length();
}
```

Mỗi lần gọi `fresh` tạo một instance mới, nên `safe.value` là `"ok"` và lời gọi `length()` không gây NPE do receiver null. Nhưng một phân tích heap chỉ dùng **allocation site S1** và không phân biệt ngữ cảnh có thể tạo:

```text
PT(safe)  = {H_S1}
PT(other) = {H_S1}

H_S1.value = MAYBE_NULL
```

Thông tin null từ đối tượng `other` bị hợp với thông tin của `safe`. Cảnh báo NPE tại `safe.value.length()` có thể là **false positive do heap conflation**.

### 6.1. Những chiều tăng độ chính xác

- **Object sensitivity:** phân biệt một số lời gọi/hành vi theo receiver hoặc chuỗi receiver liên quan.
- **Context sensitivity khi phân tích allocation:** tạo đại diện khác nhau cho allocation site trong các ngữ cảnh gọi khác nhau, nếu mô hình có hỗ trợ.
- **Recency abstraction:** tách đối tượng vừa cấp phát gần nhất khỏi nhóm các đối tượng cũ cùng site trong điều kiện nhất định.
- **Uniqueness/escape analysis:** chứng minh một object được sở hữu duy nhất hoặc chưa thoát để cho phép cập nhật chính xác hơn.
- **Field sensitivity:** giữ thuộc tính riêng cho `H.value`, `H.id` thay vì gộp mọi trường.

**Phân biệt:** Object sensitivity và allocation-site heap sensitivity liên quan nhưng **không đồng nghĩa**. Chỉ bật một chế độ context-sensitive chưa chắc tách được mọi instance trong heap; phải xem analyzer định nghĩa khóa object và abstraction của allocation site như thế nào.

### 6.2. Strong update và weak update

Nếu công cụ chứng minh một phép ghi tác động **chính xác một vị trí cụ thể** (singleton concrete object với các giả định cần thiết), nó có thể **strong update**, thay thông tin trường cũ bằng mới. Khi `H_S1` đại diện **nhiều instance**, phép ghi thường cần **weak update**, giữ các khả năng cũ và mới vì không phải mọi instance đều được ghi.

```java
Holder a = fresh("A");
Holder b = fresh("B");
a.value = "C";
```

Trong thực thi cụ thể, `a.value == "C"` và `b.value == "B"`. Nếu `a` và `b` cùng trỏ tới một *summary object* trừu tượng `H_S1` thì việc thay `H_S1.value = "C"` một cách mạnh có thể loại mất giá trị thật `"B"` của `b`. Một phân tích sound phải giữ đủ khả năng; chính điều đó làm giảm độ chính xác và tăng số giá trị được lưu.

## 7. Field sensitivity: phân biệt các trường của cùng đối tượng

**Field-sensitive analysis** mô hình hóa từng trường như `p.token`, `p.note` riêng biệt. **Field-insensitive analysis** có thể gộp dữ liệu từ những trường cùng kiểu hoặc cùng vùng heap, tùy mức trừu tượng.

```java
final class Record {
    String token;
    String note;
}

static int readToken() {
    Record r = new Record();
    r.token = "ready";
    r.note = null;
    return r.token.length();
}
```

Tại điểm gọi, `r.token != null` nhưng `r.note == null`. Phân tích giữ hai trường riêng có thể chứng minh lời gọi `length()` an toàn với receiver đó. Một mô hình field-insensitive quá thô có thể hợp `null` từ `note` vào thông tin về `token`, sinh cảnh báo dư.

### 7.1. Field sensitivity không giải quyết mọi alias

Ngay cả khi lưu riêng `H_S1.token` và `H_S1.note`, hai instance khác nhau cùng site vẫn có thể bị gộp. Field sensitivity ngăn **nhiễm thông tin giữa các trường**, nhưng không tự động ngăn **nhiễm thông tin giữa các object**.

### 7.2. Chi phí với object graph

Nếu heap trừu tượng có `H` object và mỗi object có `F` trường được theo dõi, một biểu diễn field-sensitive có thể cần cỡ `H × F` mục thông tin (bỏ qua chi phí points-to/đồ thị tham chiếu). Field-insensitive có thể gọn hơn, nhưng khó phân biệt các phép ghi vào trường khác nhau. Đây chỉ là minh họa về **dung lượng trạng thái**, không phải công thức độ phức tạp của mọi analyzer Java.

## 8. Miền giá trị: đơn giản hay giữ quan hệ giữa biến?

**Độ nhạy** không chỉ là chia trạng thái theo đường hoặc caller. Mức **biểu đạt** của miền giá trị trừu tượng cũng ảnh hưởng độ chính xác, dù cần phân biệt đây là một trục thiết kế khác với flow/context sensitivity.

### 8.1. Khoảng giá trị có thể mất tương quan

```java
static boolean impossible(boolean first) {
    int x, y;
    if (first) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 2;
    }
    return y <= x;
}
```

Khi chương trình chạy, hai trạng thái tại điểm trả về là `(x=0,y=1)` và `(x=1,y=2)`. Cả hai đều thỏa `y = x + 1` nên hàm luôn trả `false`.

Một miền **interval không quan hệ** hợp hai nhánh thành:

```text
x in [0, 1]
y in [1, 2]
```

Nó vô tình cho phép trạng thái giả `(x=1,y=1)`, khiến điều kiện `y <= x` có vẻ khả thi. Miền **difference-bound** có thể giữ ràng buộc `y - x = 1` và loại khả năng giả này. Nhưng miền quan hệ cần lưu và tính các ràng buộc **giữa nhiều biến**, thường tốn tài nguyên hơn.

### 8.2. So sánh khả năng biểu diễn và chi phí

| Miền trừu tượng | Giữ lại thông tin | Chi phí/giới hạn thường gặp |
| --- | --- | --- |
| Dấu, nullability | Nhãn nhỏ theo biến | Rất gọn, không theo dõi quan hệ số |
| Khoảng (*interval*) | Cận dưới/trên mỗi biến | Gọn, nhưng mất tương quan |
| Đồng dư (*congruence*) | Tính chẵn/lẻ hoặc lớp số dư | Hữu ích với modulo, không tự giữ cận số |
| Difference-bound (DBM) | `x_i - x_j ≤ c` | Ma trận thường cỡ `O(v²)`; đóng điển hình `O(v³)` |
| Octagon | `±x_i ± x_j ≤ c` | Thêm quan hệ tổng/hiệu, tăng chi phí |
| Convex polyhedra | Hệ bất đẳng thức tuyến tính | Linh hoạt, nhưng có thao tác rất đắt ở trường hợp xấu |

Trong bảng, `v` là số biến được đưa vào miền số học quan hệ. **Miền mạnh hơn về quan hệ tuyến tính không tự xử lý được taint, nullability hay ngữ nghĩa overflow của `int`.** Phải chọn miền theo loại tính chất cần kiểm tra.

## 9. Đổi độ nhạy có thể thay đổi cả call graph và số đường dữ liệu

Các chiều độ nhạy không độc lập hoàn toàn. Một points-to analysis chính xác hơn có thể làm **ít đích gọi ảo hơn**; khi đó engine liên phương thức cần phân tích ít nhánh giả hơn. Vì vậy, tăng độ nhạy của **một thành phần** đôi khi **giảm** chi phí hoặc số cảnh báo ở thành phần sau.

```java
interface Policy {
    String label();
}

final class SafePolicy implements Policy {
    public String label() { return "ok"; }
}

final class NullPolicy implements Policy {
    public String label() { return null; }
}

static int display(Policy policy) {
    return policy.label().length();
}
```

Nếu caller đã chứng minh `policy` là `SafePolicy`, một call graph có đích chính xác chỉ cần xét `SafePolicy.label()` và không báo NPE do kết quả null. Một call graph quá rộng có thể hợp kết quả `NullPolicy.label()`, làm `return` ở lời gọi ảo thành `MAYBE_NULL`.

Nếu runtime thật sự có thể truyền `NullPolicy`, giữ cả hai đích là **đúng**; không thể xóa nhánh chỉ để giảm cảnh báo. Mục tiêu là loại **đích không thể xảy ra** theo thông tin kiểu/points-to, không phải loại những đích khó xử lý.

### Chi phí không luôn tăng đơn điệu

Tăng độ chính xác có thể tạo thêm trạng thái ở một giai đoạn nhưng giúp **prune** nhiều đường phi thực tế ở giai đoạn khác. Vì thế “độ nhạy cao hơn tốn kém hơn” là **xu hướng và đánh đổi thường gặp**, không phải định luật về mọi chương trình, mọi công cụ.

## 10. Bảng tổng hợp các chiều phân tích và hệ quả

| Chiều | Ít nhạy hơn | Nhạy hơn | Nguồn tăng chi phí | Trường hợp được lợi |
| --- | --- | --- | --- | --- |
| **Flow** | Gộp trạng thái bất kể thứ tự | Tách theo điểm CFG | Lưu `IN/OUT` và lặp dataflow | Biến bị ghi đè, kiểm tra sau gán |
| **Path** | Hợp nhánh sớm | Giữ điều kiện/đường riêng | Số path, trạng thái, solver | Loại nhánh mâu thuẫn/NPE giả |
| **Context** | Một summary chung | Phân biệt caller/call string | Nhiều summary, state và cache | Hàm trả kết quả tùy tham số/caller |
| **Object** | Gộp theo site/kiểu | Phân biệt theo receiver/ngữ cảnh | Nhiều heap object/context | Factory, polymorphism, alias |
| **Field** | Hợp dữ liệu các trường | Tách từng trường | Số ô heap trừu tượng | Null/taint trên trường cụ thể |
| **Value domain** | Dấu/interval | Miền quan hệ hoặc công thức | Số ràng buộc, ma trận, SMT | Bất biến giữa biến |
| **Call graph** | Nhiều đích giả | Lọc đích theo kiểu/points-to | Phân tích đích và heap chính xác hơn | Dynamic dispatch trong Java |

Các chiều có thể phối hợp theo nhiều cách. Chẳng hạn một bộ phân tích **flow-sensitive, context-insensitive, field-sensitive** là hoàn toàn có thể; “nhạy” không phải một cờ toàn cục chỉ có `true/false`.

## 11. Widening, join và ngân sách phân tích

Một cấu hình phân tích không chỉ được quyết định bởi mức độ nhạy ban đầu. Khi chạy, công cụ còn phải hợp nhánh, xử lý vòng lặp và giới hạn ngân sách.

### 11.1. Join làm mất thông tin

Giả sử một trạng thái ở nhánh trái có `x = 2` và nhánh phải có `x = 5`. Một miền interval hợp thành `x ∈ [2,5]`, cho phép cả `3` và `4` dù chúng không xảy ra ở điểm đó. Một miền tập hữu hạn `{2,5}` giữ được chi tiết hơn nhưng có thể tăng lớn khi gặp nhiều giá trị.

### 11.2. Widening giúp hội tụ nhưng có thể giảm precision

```java
static int increment(int limit) {
    int x = 0;
    while (x < limit && x < 100) {
        x++;
    }
    return x;
}
```

Trong đoạn mã này, `x` khởi đầu bằng 0 và chỉ tăng khi nhỏ hơn 100, nên trên đường kết thúc bình thường không tràn `int`. Một phân tích interval có thể cần nhiều bước nếu tăng dần cận `[0,0]`, `[0,1]`, `[0,2]` ... theo lượt. **Widening** có thể đẩy cận nhanh lên vô hạn trừu tượng; một bước tinh chỉnh (*narrowing*) hoặc việc tận dụng điều kiện vòng lặp có thể thu lại cận hữu ích, tùy thuật toán.

Không phải cứ tăng độ nhạy đường đi là loại được mất mát do widening. Nếu engine đặt số vòng lặp phân tích nhỏ, cùng một miền vẫn có thể cho kết quả thô hơn khi ngân sách khác nhau.

### 11.3. Timeout và cắt đường có thể ảnh hưởng soundness

| Cách xử lý khi hết ngân sách | Hệ quả đúng đắn |
| --- | --- |
| Trả trạng thái **Unknown / top** bảo thủ | Có thể nhiều false positive nhưng giữ bao phủ nếu thiết kế đúng |
| Giữ summary “callee có thể có effect chưa biết” | Thận trọng về heap và giá trị trả về |
| Chỉ tuyên bố **“chưa đủ kết quả”** | Trung thực về giới hạn phân tích |
| Im lặng bỏ các đường chưa khám phá rồi kết luận **“an toàn”** | Có thể gây false negative và không có cơ sở chứng minh |

Vì vậy khi so sánh hai cấu hình, phải kiểm tra **timeout, số đường bị cắt, đường ngoại lệ, mô hình thư viện**. Một cấu hình mạnh hơn nhưng không hoàn thành phân tích có thể không tạo báo cáo tốt hơn một cấu hình đơn giản nhưng bao phủ đầy đủ phần việc của nó.

## 12. Chọn cấu hình theo tính chất cần kiểm tra

Điểm xuất phát đúng không phải “bật tất cả option nâng độ nhạy”, mà là “luật này cần phân biệt gì để chứng minh lỗi hoặc loại cảnh báo giả?”.

| Câu hỏi kiểm tra | Thông tin quan trọng | Nâng độ nhạy nào có thể hữu ích? |
| --- | --- | --- |
| Giá trị bị ghi đè trước phép chia có còn 0? | Thứ tự định nghĩa và sử dụng | Flow sensitivity |
| Hai `if` dùng cùng điều kiện, NPE có khả thi không? | Tương quan đường đi | Path sensitivity hoặc miền giữ điều kiện |
| Hàm helper trả không null khi cờ `true`? | Quan hệ tham số–kết quả | Summary quan hệ hoặc context sensitivity |
| Hai object từ một factory có bị gộp? | Danh tính instance và alias | Context-sensitive allocation, recency, uniqueness |
| Cập nhật `record.note` có ảnh hưởng `record.token`? | Phân biệt trường | Field sensitivity |
| `index < length` vẫn đúng sau cập nhật? | Quan hệ giữa các biến | Miền quan hệ, invariant, path refinement |
| Dữ liệu request qua helper đến câu SQL? | Source, propagation, sink, call graph | Interprocedural taint, summary API, heap/alias |
| `close()` có chạy cả khi ném ngoại lệ? | CFG exceptional edges, resource state | Flow/exception-sensitive resource analysis |

**Ví dụ về API:** Một lời gọi `String.length()` chỉ an toàn với NPE nếu receiver khác null. Để chứng minh được điều này, công cụ cần biết **giá trị tại đúng điểm gọi**; phân biệt thêm caller hoặc object chỉ hữu ích nếu nguồn gốc mất thông tin nằm ở các trục đó.

### 12.1. Khác nhau giữa IDE, build và CI

| Ngữ cảnh | Mục tiêu vận hành | Cách cân bằng thường hợp lý |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh khi gõ/sửa code | Các phân tích cục bộ hoặc theo phương thức, nullability đơn giản, cache và cập nhật tăng dần |
| **Build** | Kiểm tra nhất quán trước khi đóng gói/test | Bật các rule quan trọng với classpath và bytecode đầy đủ; tái sử dụng summary |
| **CI / pull request** | Giảm rủi ro thay đổi mà không làm pipeline quá chậm | Phân tích theo diff, ưu tiên lỗi mới/độ nghiêm trọng cao, lưu số liệu thời gian/bộ nhớ |
| **Quét bảo mật chuyên sâu** | Tìm đường liên phương thức và alias phức tạp | Dành ngân sách lớn cho taint, path/context, solver; công bố phần chưa bao phủ |

Đây là chiến lược tổ chức, **không khẳng định** một công cụ cụ thể hỗ trợ mọi chế độ. `mvn verify` và `gradlew check` chỉ chạy các plugin/tác vụ thực sự được cấu hình; muốn thay đổi độ nhạy phải đọc tùy chọn mà analyzer đã chọn cung cấp.

## 13. Đo đánh đổi một cách có kiểm chứng

Muốn biết cấu hình nhạy hơn có đáng chi phí không, cần so sánh trên **cùng mã nguồn, cùng rule, cùng môi trường** và cùng đầu vào phân tích. Một benchmark hữu ích có thể theo dõi:

1. **Thời gian chạy:** toàn bộ lượt quét và thời gian phần phân tích chính, cân nhắc cache nóng/lạnh.
2. **Bộ nhớ:** mức sử dụng đỉnh, số trạng thái/context/summary lưu giữ nếu công cụ cung cấp.
3. **Số cảnh báo:** phân theo rule và mức độ, không chỉ tổng số.
4. **Chất lượng cảnh báo:** lấy mẫu và xác minh true positive/false positive, có tiêu chí đối chiếu rõ.
5. **Lỗi bỏ sót:** nếu có tập lỗi đã biết, kiểm tra xem cấu hình có tìm được không.
6. **Độ bao phủ:** số method, module, đường đi, điểm gọi đã thực sự được xử lý; timeout và skip.
7. **Tính lặp lại:** chạy cùng version, classpath, JVM, bộ quy tắc và máy hoặc tài nguyên tương đương.

### 13.1. Ví dụ bảng đo *giả định*

Các con số sau **chỉ để minh họa cách đánh giá**, không phải benchmark thực nghiệm hay số liệu của một sản phẩm:

| Cấu hình | Thời gian | RAM đỉnh | Cảnh báo | Cảnh báo xác nhận sai trong mẫu kiểm tra |
| --- | ---: | ---: | ---: | ---: |
| A – flow-sensitive, heap thô | 40 giây | 0,8 GB | 120 | 30/50 |
| B – thêm context-sensitive chọn lọc | 95 giây | 1,5 GB | 90 | 15/50 |
| C – thêm path-sensitive sâu | 310 giây | 3,8 GB | 75 | 10/50 |

Nếu mẫu 50 cảnh báo **không được chọn theo cùng phương pháp**, không nên kết luận rằng cấu hình C có tỉ lệ false positive chính xác bằng 20% cho toàn bộ dự án. Số cảnh báo ít hơn cũng không tự chứng minh C ít bỏ sót lỗi hơn. Phải xác định **cảnh báo nào mất đi**, vì sao mất, còn phần nào bị timeout.

### 13.2. Một thí nghiệm A/B hợp lý

1. Chọn vài phương thức có cảnh báo đã được xác minh, bao gồm cả lỗi thật và false positive.
2. Ghi lại phiên bản mã, classpath, phiên bản analyzer và cấu hình baseline.
3. Chỉ thay **một chiều độ nhạy** hoặc một nhóm cấu hình có chủ đích.
4. Đo thời gian, RAM, coverage và so sánh từng cảnh báo theo vị trí/đường chứng cứ.
5. Kiểm tra cảnh báo biến mất vì **loại đường bất khả thi** hay vì **bỏ sót/timeout**.
6. Chỉ mở rộng cho toàn dự án khi lợi ích trên các rule quan trọng bù chi phí vận hành.

Trong CI, các kết quả quét cần được **tái hiện được**. Một lỗi được chặn hôm nay nhưng biến mất ngày mai vì cấu hình thay đổi không kiểm soát sẽ làm giảm độ tin cậy của pipeline.

## 14. Những cách giảm chi phí mà vẫn giữ precision ở chỗ cần thiết

Các analyzer thường không chọn giữa “rất thô” và “rất chính xác” cho toàn bộ mã. Một số chiến lược kết hợp:

### 14.1. Demand-driven analysis

Chỉ phân tích sâu phần mã/quan hệ cần cho một **truy vấn cụ thể**. Khi kiểm tra `result.length()`, công cụ có thể bắt đầu từ nguồn của `result` và các phép gán liên quan, thay vì xây đầy đủ mọi quan hệ heap trên toàn chương trình.

Ưu điểm: giảm phạm vi công việc. Giới hạn: nếu truy vấn phụ thuộc rộng vào lời gọi/heap, phần phải khám phá vẫn có thể lớn.

### 14.2. Incremental analysis và cache

Khi chỉ một phần mã đổi, analyzer có thể tái sử dụng summary/CFG/points-to cho những phần không bị ảnh hưởng, rồi tính lại các phụ thuộc liên quan. Điều này đặc biệt hữu ích trong IDE và CI theo pull request.

**Rủi ro:** cache phải được vô hiệu hóa khi thay đổi classpath, kiểu, callee, cấu hình rule hoặc mô hình thư viện; summary cũ không còn hợp lệ có thể dẫn đến kết quả sai.

### 14.3. Selective refinement và counterexample-guided refinement

Chạy trước bằng miền thô; khi một cảnh báo quan trọng xuất hiện, kiểm tra **đường chứng cứ**. Nếu đường giả do mất một tương quan, chỉ nâng độ chính xác tại các điểm liên quan (thêm điều kiện path, phân biệt object, thêm ràng buộc số học).

Một họ kỹ thuật được gọi là **CEGAR** (*Counterexample-Guided Abstraction Refinement*): lặp lại giữa mô hình trừu tượng và việc kiểm tra phản ví dụ để tinh chỉnh khi phản ví dụ là giả. CEGAR không tự tạo phép màu: cần tiêu chí dừng, cơ chế kiểm tra đường và giới hạn chi phí.

### 14.4. Summaries và phân vùng

- Dùng **method summaries** thay phân tích lặp lại toàn thân ở mọi caller.
- Phân vùng heap/nhóm biến để chỉ lưu quan hệ cho những biến có liên quan.
- Dùng model thư viện và API contract đáng tin để tránh mở rộng những phần không cần thiết.
- Cho phép hạ mức trừu tượng theo ngân sách nhưng phải giữ trạng thái bảo thủ hoặc báo rõ tính chưa hoàn tất.

### 14.5. Kết hợp phân tích nhanh với kiểm chứng sâu

Một pipeline có thể:

```mermaid
flowchart TD
    A["Quét nhanh: rule và dataflow cơ bản"] --> B{"Có cảnh báo quan trọng?"}
    B -->|Không| C["Báo kết quả kèm phạm vi và giới hạn"]
    B -->|Có| D["Truy nguồn/đường lỗi"]
    D --> E["Tinh chỉnh path/context/heap hoặc hỏi SMT"]
    E --> F{"Đường lỗi khả thi theo mô hình?"}
    F -->|Có| G["Ưu tiên xác minh và sửa"]
    F -->|Không| H["Ghi false positive hoặc cải thiện rule"]
    F -->|Chưa biết| I["Báo chưa đủ bằng chứng/timeout"]
```

Mục tiêu là **dồn tài nguyên vào điểm cần quyết định**, không bắt mọi phương thức trong dự án chịu chi phí cao nhất. Nếu công cụ hỗ trợ báo đường đi, hãy giữ bằng chứng để reviewer hiểu vì sao cảnh báo được nâng/hạ mức ưu tiên.

## 15. Các hiểu lầm thường gặp

| Nhận định | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Bật mọi độ nhạy thì chắc chắn không còn false positive.” | Vẫn có join, widening, API chưa mô hình, solver unknown. | Độ nhạy hỗ trợ **một số** loại sai số; cần đánh giá theo rule. |
| “Chạy lâu nghĩa là sound hơn.” | Soundness là thuộc tính của mô hình và thuật toán, không chỉ thời gian. | Xem cam kết ngữ nghĩa và cách xử lý đường chưa phân tích. |
| “Points-to singleton trừu tượng chứng minh chỉ có một instance.” | Một allocation site có thể tóm tắt nhiều object runtime. | Cần uniqueness/must-target để strong update. |
| “Context-sensitive tự động giải quyết alias.” | Nhiều object vẫn có thể bị gộp trong cùng ngữ cảnh. | Xem cả heap abstraction và call graph. |
| “Path-sensitive nhất thiết phải dùng SMT.” | Có thể theo dõi điều kiện bằng miền đơn giản. | Solver chỉ là một kỹ thuật tăng khả năng suy luận. |
| “Không có cảnh báo sau timeout nghĩa là an toàn.” | Có thể do đường chưa xử lý hoặc kết quả bị bỏ. | Cần ghi unknown, coverage và ngân sách. |
| “Số cảnh báo giảm chứng minh chất lượng tăng.” | Cảnh báo có thể giảm vì mất coverage hoặc bỏ rule. | So sánh true/false positives và lỗi bỏ sót có bằng chứng. |
| “Miền quan hệ mạnh giải quyết mọi vấn đề Java.” | Không tự giải quyết null, taint, heap, reflection, overflow. | Chọn miền theo thuộc tính và ngữ nghĩa ngôn ngữ. |

## 16. Bài tập thực hành và đáp án

### Bài 1. Nhận diện lợi ích của flow sensitivity

```java
static int f() {
    int n = 0;
    n = 4;
    return 12 / n;
}
```

**Câu hỏi:** Tại phép chia, một bộ phân tích flow-sensitive biết gì? Vì sao một mô hình chỉ ghi tập giá trị cho cả phương thức có thể báo dư?

**Đáp án:** `n == 4` ở đúng điểm phép chia; không có đường chia cho 0. Một mô hình flow-insensitive dạng `n ∈ {0,4}` có thể giữ giá trị 0 dù phép gán thứ hai luôn chạy trước `return`, dẫn đến khả năng lỗi giả.

### Bài 2. Tương quan giữa hai `if`

```java
static int size(boolean ok) {
    String s = null;
    if (ok) s = "A";
    if (ok) return s.length();
    return 0;
}
```

**Câu hỏi:** Một cảnh báo NPE ở `s.length()` là đúng hay có thể là false positive? Cần giữ thông tin gì?

**Đáp án:** Trong mã đã cho, không có NPE do `s` null khi gọi `length()`, vì đường thứ hai `ok == true` buộc nhánh thứ nhất đã gán chuỗi. Một phân tích hợp mất tương quan `ok ↔ s` có thể báo dư. Path sensitivity hoặc một miền biểu diễn quan hệ này loại được đường giả.

### Bài 3. Context sensitivity và summary quan hệ

```java
static String label(boolean enabled) {
    return enabled ? "yes" : null;
}

static int caller() {
    return label(true).length();
}
```

**Câu hỏi:** Vì sao summary `return=MAYBE_NULL` có thể tạo cảnh báo dư? Hai hướng cải thiện là gì?

**Đáp án:** Summary gộp đường `enabled == true` và `false` nên mất thông tin. Có thể (1) dùng context/value-sensitive analysis cho lời gọi `label(true)`; (2) giữ summary quan hệ `enabled ⇒ return != null`. Cả hai cho phép suy ra kết quả tại caller là không null.

### Bài 4. Hai instance cùng allocation site

```java
static Holder create(String s) {
    return new Holder(s);
}

Holder a = create("text");
Holder b = create(null);
```

**Câu hỏi:** Nếu `PT(a) = PT(b) = {H_S}`, có thể khẳng định `a == b` ở runtime không? Phân tích cần gì để tránh hợp nhầm trường?

**Đáp án:** Không. Hai lần gọi `create` hoàn thành bình thường tạo hai instance mới; cùng đại diện trừu tượng chỉ thể hiện **may-alias theo mô hình**. Có thể dùng context-sensitive allocation, freshness/uniqueness hoặc một kỹ thuật tách instance phù hợp; field sensitivity đơn thuần không tách hai object cùng site.

### Bài 5. Chi phí đường đi

Một phương thức có 12 điều kiện Boolean độc lập, mỗi điều kiện có hai nhánh khả thi. Bộ phân tích tách đường ở cả 12 điều kiện.

**Câu hỏi:** Có bao nhiêu tổ hợp đường đi trong trường hợp xấu? Nếu cắt sau 100 đường và không thấy lỗi, đã chứng minh an toàn chưa?

**Đáp án:** `2^12 = 4096` tổ hợp. Khám phá 100 đường không chứng minh những đường còn lại an toàn. Cần biết những đường đã được loại bằng chứng `UNSAT`, những đường bị cắt, phạm vi kiểm tra và cách engine báo `UNKNOWN`/ngân sách.

### Bài 6. Chọn đúng chiều độ nhạy

Một cảnh báo cho rằng `order.note` có thể thay đổi giá trị `order.token` vì analyzer hợp thông tin của mọi trường cùng đối tượng. Hệ thống đang phân biệt tốt caller nhưng vẫn báo dư.

**Câu hỏi:** Nên ưu tiên chiều phân tích nào?

**Đáp án:** **Field sensitivity**, vì nguồn mất thông tin là nhập nhằng giữa hai trường. Chỉ tăng call-site context chưa giải quyết loại mất thông tin này. Nếu nhiều instance cùng site vẫn bị gộp, cần xem thêm heap/object sensitivity.

### Bài 7. Số liệu benchmark chưa đủ

Hai cấu hình phân tích cùng dự án: A báo 100 cảnh báo trong 30 giây, B báo 70 cảnh báo trong 120 giây.

**Câu hỏi:** Đã đủ kết luận B chính xác hơn chưa? Cần đo thêm gì?

**Đáp án:** Chưa. B có thể loại false positive, nhưng cũng có thể timeout, bỏ bớt rule hoặc bỏ sót đường. Cần giữ cùng rule và classpath; so sánh từng cảnh báo, xác minh true/false positive, xét lỗi đã biết, coverage, số đường bị cắt, RAM và tính lặp lại.

### Bài 8. Tăng độ nhạy nhưng tiết kiệm chi phí

Một bộ phân tích Java quét toàn dự án quá chậm khi bật SMT cho mọi phương thức. Một số rule NPE và dataflow cơ bản chạy nhanh, chỉ vài cảnh báo liên quan các nhánh số học phức tạp.

**Câu hỏi:** Đề xuất cách tổ chức pipeline.

**Đáp án:** Chạy quét flow-sensitive/nullability cơ bản trước; với cảnh báo quan trọng hoặc đường khó chứng minh, kích hoạt path refinement/SMT **có chọn lọc**. Dùng cache/summary, giới hạn ngân sách và báo rõ `UNKNOWN` khi không hoàn tất. Trong CI, đo thời gian và RAM, lưu đường chứng cứ và chỉ tăng độ sâu ở những rule có lợi ích đã xác minh.

### Bài 9. Soundness khi gặp lời gọi chưa biết

```java
static int afterPlugin(Box a, Plugin plugin) {
    int old = a.value;
    plugin.update(a);
    return a.value - old;
}
```

**Câu hỏi:** Nếu không có mã hay hợp đồng của `plugin.update`, có thể coi `a.value` không đổi để rút ngắn phân tích không?

**Đáp án:** Không có cơ sở. Plugin có thể ghi `a.value` qua tham chiếu, hoặc ném ngoại lệ. Một mô hình bảo thủ cần giữ hiệu ứng có thể xảy ra đối với heap khả đạt (phạm vi tùy alias/summary) hoặc báo chưa đủ thông tin. Giả định `no-op` để giảm thời gian có thể tạo false negative.

## 17. Tổng kết

1. **Precision** là khả năng loại bỏ trạng thái giả; **soundness** là khả năng bao phủ hành vi thật theo mô hình. Chúng liên quan nhưng không đồng nhất.
2. Flow, path, context, object, field và miền giá trị là **những chiều khác nhau**; mỗi chiều giải quyết một kiểu mất thông tin.
3. Tăng độ nhạy thường làm tăng số trạng thái, ngữ cảnh, quan hệ và truy vấn, nên có **chi phí CPU/RAM**. Tuy vậy, đôi khi nó còn giúp cắt đường hoặc đích gọi giả và giảm việc về sau.
4. Các nút **join**, vòng lặp, widening và giới hạn ngân sách vẫn có thể làm mất độ chính xác dù miền hoặc cách phân tích ban đầu mạnh.
5. Không nên đánh giá cấu hình chỉ bằng **số cảnh báo giảm**; phải xét độ bao phủ, false positive/negative được xác minh, thời gian, RAM và timeout.
6. Chọn mức phân tích theo **rule và thuộc tính cần chứng minh**; kết hợp quét nhanh, summary, cache và tinh chỉnh theo nhu cầu.
7. Với Java thực tế, kiểu dữ liệu, overflow, ngoại lệ, heap/alias, thư viện và lời gọi động quyết định tính hợp lệ của kết luận.

**Kết luận:** Một bộ phân tích tĩnh có thể suy luận chính xác hơn khi giữ riêng các trạng thái theo luồng, đường đi, caller, đối tượng và trường, nhưng cái giá thường là thêm tính toán và bộ nhớ. Cấu hình tốt nhất không phải cấu hình bật mọi độ nhạy, mà là cấu hình **đủ đúng, đủ chi tiết và đủ nhanh** để phát hiện những lỗi quan trọng, giải thích cảnh báo tin cậy và vận hành ổn định trong IDE, build và CI.
