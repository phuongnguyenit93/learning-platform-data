# Ví dụ cùng đoạn mã nhưng các mô hình cho kết quả khác nhau

> **Bối cảnh:** Bài thuộc chương **Độ nhạy phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giải thích phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng tới phát hiện lỗi, nguy cơ bảo mật; hướng dẫn đọc cảnh báo, nhận diện false positive và triển khai công cụ vào IDE, build, CI. Bài này trả lời một câu hỏi thực tế: **Vì sao hai công cụ, hoặc hai cấu hình của cùng công cụ, có thể đưa ra kết luận khác nhau khi kiểm tra đúng một đoạn Java?**

Không phải mọi khác biệt đều do lỗi của công cụ. Các mô hình phân tích giữ lại những loại thông tin khác nhau: **thứ tự lệnh, điều kiện từng đường đi, ngữ cảnh gọi phương thức, danh tính đối tượng, tên field và chỉ số mảng**. Khi gộp thông tin quá sớm, mô hình có thể cho phép các trạng thái không thể xảy ra trong thực tế, từ đó sinh cảnh báo dư. Khi bỏ sót hành vi thật, mô hình có thể tạo kết luận thiếu an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khái niệm **độ nhạy** (*analysis sensitivity*) và phân biệt nó với **miền trừu tượng**, **mức độ soundness** và **phạm vi quy tắc**.
2. Mô phỏng cùng một phương thức Java bằng ba mô hình: **flow-insensitive**, **flow-sensitive nhưng path-insensitive**, và **path-sensitive**.
3. Nêu rõ tại sao một cảnh báo `Possible null dereference` có thể xuất hiện dưới mô hình thô nhưng biến mất dưới mô hình giữ tương quan điều kiện.
4. So sánh **context-insensitive/context-sensitive** ở nhiều call site; **object-sensitive/object-insensitive** trong Java hướng đối tượng.
5. So sánh **field-sensitive/field-insensitive**, **array-index-sensitive/index-insensitive**, và các mức xử lý **heap alias**.
6. Hiểu tại sao độ chính xác cao hơn thường tốn thêm thời gian/bộ nhớ; phân biệt **false positive** do xấp xỉ và **false negative** do mô hình thiếu.
7. Đọc trace cảnh báo từ IDE, build, CI và chọn cách sửa mã, cải thiện mô hình hoặc suppress có lý do.

## 1. Một chương trình, nhiều cách nhìn trừu tượng

Hãy xem chương trình là một tập các đường thực thi khả thi. Mỗi lần chạy cụ thể có một đầu vào, một chuỗi trạng thái và một kết quả. Phân tích tĩnh cần suy luận về nhiều đường cùng lúc, nên phải chọn cách **mã hóa thông tin**.

Ví dụ, trước một phép dereference `name.length()`, công cụ có thể biết:

- `name` được gán ở những câu lệnh nào;
- `name` có thể nhận `null` không;
- `name` chỉ nhận `null` khi `enabled == false` hay không;
- `enabled` hiện đang bằng `true` trên đường tới dereference hay không;
- `name` được trả từ lời gọi nào và đối số ở lời gọi đó là gì;
- `name` có nằm trong một field được chia sẻ bởi các tham chiếu khác không.

Một mô hình biết **nhiều mối quan hệ hơn** có thể chứng minh thêm các thuộc tính, nhưng không có nghĩa nó luôn chạy nhanh hoặc luôn tìm đủ mọi bug.

### 1.1. Những chiều phân biệt trạng thái

| Chiều phân tích | Câu hỏi mà mô hình cố gắng phân biệt | Ví dụ thông tin bị mất nếu gộp |
| --- | --- | --- |
| **Flow sensitivity** | Giá trị tại *thời điểm nào*, trước hay sau phép gán? | Giá trị `null` cũ và `"ready"` mới |
| **Path sensitivity** | Điều kiện nào đã đúng/sai trên đường hiện tại? | `enabled=true ⇒ name!=null` |
| **Context sensitivity** | Lời gọi phương thức này đến từ caller/call site nào? | `identity("ok")` và `identity(null)` |
| **Object sensitivity** | Receiver runtime/abstract object nào? | `good.name` và `bad.name` |
| **Field sensitivity** | Field nào trên cùng một object? | `profile.first` và `profile.second` |
| **Array-index sensitivity** | Phần tử nào của cùng một mảng? | `names[0]` và `names[1]` |
| **Heap/alias sensitivity** | Những biểu thức nào có thể trỏ cùng object? | Ghi qua `alias` có ảnh hưởng `owner` không? |
| **Exception sensitivity** (theo nghĩa khả năng mô hình hóa cạnh ngoại lệ) | Phép gọi hoàn thành bình thường hay ném lỗi? | Gán từ kết quả return dù lời gọi đã ném exception |

Những tên này là **các trục thiết kế**, không phải các cấp độ tuyến tính “thấp đến cao”. Một công cụ có thể flow-sensitive nhưng context-insensitive; field-sensitive nhưng array-index-insensitive; path-sensitive ở một số rule nhưng không ở rule khác.

**Lưu ý về thuật ngữ:** Một số tài liệu dùng những định nghĩa kỹ thuật hơi khác nhau cho *object sensitivity*, *heap sensitivity* hoặc *exception sensitivity*. Khi so sánh sản phẩm, cần đọc rõ mô hình của công cụ thay vì suy luận chỉ từ nhãn.

## 2. Ví dụ trung tâm: cùng Java nhưng ba mô hình báo khác nhau

Xét phương thức:

```java
static int displayLength(boolean enabled) {
    String label = null;

    if (enabled) {
        label = "ready";
    }

    if (enabled) {
        return label.length();
    }

    return 0;
}
```

**Sự thật theo ngữ nghĩa Java:** Phương thức này **không gây `NullPointerException`** tại `label.length()`. Chứng minh bằng hai đầu vào boolean:

| `enabled` | Sau `if` thứ nhất | Có vào `if` thứ hai? | Kết quả |
| --- | --- | --- | --- |
| `true` | `label = "ready"` | Có | Trả `5` |
| `false` | `label = null` | Không | Trả `0` |

Chỉ có hai đường khả thi:

```text
enabled = true:
  label = null
  label = "ready"
  return label.length()  // 5

enabled = false:
  label = null
  bỏ qua label = "ready"
  bỏ qua label.length()
  return 0
```

Không có đường nào vừa thỏa `enabled == true` tại lệnh `label.length()`, vừa giữ `label == null`.

### 2.1. CFG và điểm mất tương quan

```mermaid
flowchart TD
    A["Entry: label = null"] --> B{"enabled?"}
    B -->|"true"| C["label = ready"]
    B -->|"false"| D["Không gán label"]
    C --> E["Join sau if thứ nhất"]
    D --> E
    E --> F{"enabled?"}
    F -->|"true"| G["return label.length()"]
    F -->|"false"| H["return 0"]
```

Tại điểm join `E`, nếu bộ phân tích chỉ giữ hai thuộc tính **độc lập**:

```text
enabled ∈ {true, false}
label   ∈ {null, non-null}
```

nó đã tạo ra bốn tổ hợp, trong đó có tổ hợp **không khả thi**:

```text
(enabled = true, label = null)      // Không thể xảy ra ở join
(enabled = true, label = non-null)  // Có thể
(enabled = false, label = null)     // Có thể
(enabled = false, label = non-null) // Không thể xảy ra ở join
```

Tổ hợp giả `(true, null)` chính là nguyên nhân một mô hình thô có thể cảnh báo NPE ở nhánh `if (enabled)` thứ hai.

## 3. Mô hình A: flow-insensitive

**Flow-insensitive analysis** không phân biệt đầy đủ thứ tự cập nhật của một biến tại các vị trí trong phương thức. Một mô hình đơn giản có thể gom các giá trị từng được gán cho `label`:

```text
Assignments observed:
  label = null
  label = "ready"

Summary for label in method:
  label ∈ {Null, NonNull}
        = MaybeNull
```

Tại `label.length()`, mô hình này có thể kết luận:

```text
label may be null
=> possible null dereference
```

**Kết quả trong ví dụ:** cảnh báo có thể là **false positive**, vì không tồn tại đường thực thi nào đưa `null` đến phép gọi `length()`.

Tuy nhiên, không được phát biểu rằng *mọi* công cụ flow-insensitive sẽ luôn báo như vậy. Một scanner có thể kết hợp quy tắc cú pháp, chứng minh riêng cho điều kiện hoặc heuristic để loại cảnh báo, dù phần phân tích luồng dữ liệu chủ đạo không flow-sensitive. Ở đây, ta đang so sánh **mô hình giả định chỉ giữ tập giá trị được gán**.

### 3.1. Vì sao thông tin thứ tự quan trọng?

Ngay cả với mã không có nhánh:

```java
static int lengthAfterOverwrite() {
    String text = null;
    text = "ok";
    return text.length(); // An toàn theo Java
}
```

Một mô hình chỉ biết `text` từng nhận `null` và `"ok"` có thể báo dư. Một mô hình biết phép gán `"ok"` xảy ra **sau** phép gán `null`, trước khi đọc, có thể loại giá trị cũ.

## 4. Mô hình B: flow-sensitive nhưng path-insensitive

**Flow-sensitive analysis** tôn trọng thứ tự thực thi: phép gán mới có thể thay thế giá trị cũ trên một đường nhất định. Tuy nhiên, mô hình **path-insensitive** thường hợp nhất thông tin từ các nhánh tại join và không giữ đầy đủ quan hệ giữa điều kiện với dữ liệu.

Trên ví dụ `displayLength`:

**Trước `if` thứ nhất:**

```text
label = Null
enabled = UnknownBoolean
```

**Nhánh `enabled == true`:**

```text
label = NonNull
```

**Nhánh `enabled == false`:**

```text
label = Null
```

**Join trong miền nullability không giữ quan hệ:**

```text
Null ⊔ NonNull = MaybeNull
```

Tại `if (enabled)` thứ hai, một mô hình không còn biết rằng `enabled == true` luôn đi kèm `label != null`. Khi chọn nhánh `true`, nó chỉ có:

```text
enabled == true
label == MaybeNull
```

Và có thể cảnh báo:

```text
Possible null dereference at label.length()
```

**Kết quả:** mô hình đã tôn trọng thứ tự gán, nhưng **vẫn có thể sinh false positive** vì mất tương quan giữa `enabled` và `label`.

### 4.1. Phân biệt điều đang được chứng minh

Vấn đề không nằm ở lệnh gán `label = "ready"`. Mô hình biết nó tồn tại và xảy ra trên nhánh đúng. Vấn đề là **thông tin “nhánh đúng” không còn đi cùng giá trị sau join**.

Một analyzer vẫn có thể path-insensitive ở cấp tổng thể nhưng sử dụng quy tắc cục bộ, phân tích quan hệ hoặc *conditional refinement* đủ tốt để loại trường hợp này. Vì thế “flow-sensitive/path-insensitive” không cho phép dự đoán chính xác mọi cảnh báo nếu chưa biết miền trừu tượng và hàm chuyển của công cụ.

## 5. Mô hình C: path-sensitive

**Path-sensitive analysis** giữ thông tin của các đường hoặc điều kiện ràng buộc đường đi.

Trên ví dụ chính:

```text
Path P1:
  enabled = true
  label = "ready"
  if (enabled) = true
  label.length() = 5

Path P2:
  enabled = false
  label = null
  if (enabled) = false
  return 0
```

Khi xét `label.length()`, đường `P2` đã bị loại vì không đi vào nhánh. Trên đường `P1`, `label != null`.

Có thể viết điều kiện lỗi:

\[
(enabled = true) \land (label = null)
\]

kết hợp với quan hệ do đoạn mã tạo ra:

\[
enabled = true \Rightarrow label = \text{"ready"}
\]

Hai ràng buộc mâu thuẫn. Một symbolic executor hoặc analyzer giữ đủ tương quan có thể kết luận **không có đường NPE khả thi** tại đây.

### 5.1. Bảng ba mô hình trên đúng một đoạn mã

| Cấu hình mô hình minh họa | Trạng thái ở `label.length()` | Cảnh báo NPE? | Đánh giá |
| --- | --- | --- | --- |
| A — flow-insensitive, tập giá trị đơn giản | `MaybeNull` | Có thể báo | Dư vì không theo thứ tự |
| B — flow-sensitive, path-insensitive, nullability phi quan hệ | `MaybeNull` | Có thể báo | Dư vì mất tương quan nhánh |
| C — flow-sensitive, path-sensitive, giữ điều kiện | `NonNull` trên mọi đường tới sink | Không cần báo | Phù hợp hành vi thực |

**Câu chốt:** Cùng một dòng `label.length()`, kết quả khác nhau vì **mô hình giữ thông tin khác nhau**, không phải Java thay đổi cách thực thi.

## 6. Một mô hình path-sensitive cũng có chi phí và giới hạn

Nếu có nhiều nhánh độc lập:

```java
static int flags(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

Ba điều kiện độc lập tạo tối đa 8 tổ hợp. Với `n` nhánh boolean độc lập, số tổ hợp có thể lên đến `2^n`. Một symbolic executor duy trì từng đường riêng có thể tốn nhiều bộ nhớ và thời gian solver.

Các kỹ thuật thường dùng:

- Gộp các đường ở một số join để tiết kiệm tài nguyên;
- Dùng **path condition** loại những nhánh mâu thuẫn;
- Giới hạn độ sâu, số vòng lặp hoặc thời gian phân tích;
- Dùng invariant, summary hay abstract domain để giữ thông tin cần thiết thay vì mọi đường;
- Chọn độ nhạy cao cho một tập quy tắc nguy hiểm, thấp hơn cho những quy tắc còn lại.

Do vậy, **path-sensitive không đồng nghĩa toàn bộ đường đi đều được duyệt**. Cần xem giới hạn độ sâu, mô hình vòng lặp, thư viện và trạng thái solver.

### 6.1. Kết quả trừu tượng âm tính và dương tính

Với một phân tích **sound theo hướng over-approximation** trong phạm vi đã định nghĩa:

- Nếu mô hình chứng minh **không có trạng thái lỗi** tại vị trí xét, có thể kết luận an toàn đối với thuộc tính đó.
- Nếu mô hình chứa một trạng thái lỗi, chỉ mới biết **không loại trừ lỗi**; trạng thái dư có thể tạo false positive.

Một phân tích theo hướng chứng cứ thực thi như symbolic execution có thể tìm input cụ thể gây lỗi, nhưng một kết quả `SAT` của mô hình vẫn cần xác minh giả định/thư viện/ngữ nghĩa Java khi dùng làm chứng cứ hệ thống thật.

## 7. Flow sensitivity: so sánh hai phiên bản có cùng phép gán

Xét:

```java
static int safeOverwrite() {
    String value = null;
    value = "safe";
    return value.length();
}

static int unsafeOverwrite() {
    String value = "safe";
    value = null;
    return value.length();
}
```

Hai phương thức cùng chứa các phép gán `null` và `"safe"`, chỉ khác **thứ tự**.

| Mô hình | `safeOverwrite` | `unsafeOverwrite` |
| --- | --- | --- |
| Gộp giá trị trong toàn phương thức, không xét vị trí | Có thể kết luận cả hai `MaybeNull` | Có thể kết luận cả hai `MaybeNull` |
| Theo dõi luồng có strong update hợp lệ | `NonNull` tại nơi đọc | `Null` tại nơi đọc |

Kết luận thực tế:

- `safeOverwrite()` trả `4`.
- `unsafeOverwrite()` ném `NullPointerException`.

Một mô hình giữ thứ tự có thể phân biệt cả **trường hợp an toàn** lẫn **trường hợp lỗi thật**. Mô hình không nhạy theo luồng có thể tạo cảnh báo dư ở phương thức thứ nhất và thiếu khả năng khẳng định chắc chắn ở phương thức thứ hai.

### 7.1. Flow-sensitive không đồng nghĩa path-sensitive

`safeOverwrite` không có nhánh: flow sensitivity đã đủ. `displayLength` có **hai câu điều kiện tương quan**: flow sensitivity nhưng gộp nhánh quá sớm có thể chưa đủ.

Khi chọn giải pháp cho một false positive, cần chỉ ra **thông tin thiếu là thứ tự hay điều kiện đường đi**. Bật phân tích nhạy theo đường đi cho mọi rule khi chỉ cần strong update cục bộ có thể lãng phí tài nguyên.

## 8. Context sensitivity: cùng callee, hai caller khác nhau

Độ nhạy theo ngữ cảnh liên quan đến **phương thức được gọi bởi ai, tại vị trí nào và với những thông tin gì**.

```java
static String identity(String input) {
    return input;
}

static int safeCaller() {
    return identity("ok").length();
}

static int unsafeCaller() {
    return identity(null).length();
}
```

**Thực tế:**

- `safeCaller()` trả `2`.
- `unsafeCaller()` ném `NullPointerException`.

### 8.1. Context-insensitive summary thô

Nếu mọi lời gọi `identity` đều được gộp:

```text
Input observed across call sites:
  input ∈ {NonNull, Null}

Method summary (coarse):
  return ∈ {NonNull, Null} = MaybeNull
```

Áp dụng summary thô cho cả hai caller:

```text
safeCaller: identity("ok") returns MaybeNull  → possible NPE
unsafeCaller: identity(null) returns MaybeNull → possible NPE
```

Cảnh báo ở `safeCaller` là **false positive**. Cảnh báo ở `unsafeCaller` chỉ đúng về khả năng lỗi, nhưng summary chưa đủ để kết luận `null` chắc chắn xảy ra.

### 8.2. Context-sensitive analysis

Một mô hình giữ thông tin theo call site:

```text
Context of safeCaller:
  identity.input = NonNull
  identity.return = NonNull

Context of unsafeCaller:
  identity.input = Null
  identity.return = Null
```

Vì vậy:

| Nơi gọi | Return được suy luận | Cảnh báo |
| --- | --- | --- |
| `safeCaller` | `NonNull` | Không cần cảnh báo NPE |
| `unsafeCaller` | `Null` | Có lỗi NPE thực |

### 8.3. Summary có quan hệ có thể thay thế việc nhân bản context

Một summary tốt có thể biểu diễn:

```text
identity(arg0):
  return == arg0
```

Dù không phân tích thân `identity` riêng cho từng caller, công cụ vẫn áp dụng quan hệ **return bằng đối số** tại mỗi call site. Nó loại false positive ở `safeCaller` và xác định lỗi ở `unsafeCaller`.

**Điều cần nhớ:** Context sensitivity không phải biện pháp duy nhất. Mức độ biểu cảm của **method summary**, khả năng giữ quan hệ giữa input/return và chiến lược áp dụng summary quan trọng không kém.

## 9. Call string, object sensitivity và dynamic dispatch

Các thuật toán context-sensitive có thể phân biệt ngữ cảnh bằng nhiều cách:

- **Call-site sensitivity:** xét vị trí `call` dẫn tới phương thức.
- **Call-string sensitivity:** giữ chuỗi một số lời gọi gần nhất, thường giới hạn độ dài `k`.
- **Object sensitivity:** dùng thông tin về đối tượng receiver để phân biệt các ngữ cảnh phương thức instance.
- **Type/points-to sensitivity:** kết hợp tập đối tượng đích với call graph và heap.

Không nên mặc định hai công cụ cùng ghi “context-sensitive” đều phân biệt các chiều này giống nhau.

### 9.1. Receiver ảnh hưởng kết quả phương thức instance

```java
static final class Reader {
    private final String text;

    Reader(String text) {
        this.text = text;
    }

    String read() {
        return text;
    }
}

static int safeReader() {
    Reader safe = new Reader("data");
    return safe.read().length();
}

static int unsafeReader() {
    Reader unsafe = new Reader(null);
    return unsafe.read().length();
}
```

Nếu analyzer gộp trạng thái của các đối tượng `Reader` ở hai call site thành một abstract object có field `text = MaybeNull`, nó có thể báo NPE ở cả hai. Nếu phân biệt đối tượng/ngữ cảnh nhận lời gọi:

```text
Receiver r1: text = NonNull → read() returns NonNull
Receiver r2: text = Null    → read() returns Null
```

thì `safeReader` an toàn, còn `unsafeReader` lỗi thật.

**Phân biệt chính xác:** Object sensitivity có nhiều định nghĩa. Ví dụ này nhấn mạnh **phân biệt receiver/heap object**; một triển khai có thể làm việc đó bằng heap abstraction, context của instance method hoặc kết hợp cả hai, chứ không nhất thiết chỉ bằng một cờ “object-sensitive”.

### 9.2. Đích động làm thay đổi call graph

```java
interface Mapper {
    String map(String value);
}

final class SafeMapper implements Mapper {
    public String map(String value) {
        return value == null ? "" : value.trim();
    }
}

final class NullMapper implements Mapper {
    public String map(String value) {
        return null;
    }
}

static int mappedLength(Mapper mapper, String value) {
    return mapper.map(value).length();
}
```

Nếu `mapper` là `SafeMapper` khác null, đường return khác null. Nếu `mapper` là `NullMapper`, phép `length()` ném NPE. Nếu chính `mapper` là `null`, có thể ném NPE **ngay khi gọi `map`**, trước khi có giá trị trả về.

Một mô hình call graph:

- Quá rộng: cho rằng `NullMapper` có thể được gọi ở call site thực tế luôn nhận `SafeMapper` → có thể false positive.
- Quá hẹp: bỏ sót `NullMapper` ở call site có thể nhận cả hai → có thể false negative.
- Có phân tích points-to/dispatch chính xác hơn: phân biệt được tập receiver phù hợp từng nơi gọi.

**Call graph precision** liên quan chặt đến độ nhạy, nhưng không trùng khít với một chiều duy nhất.

## 10. Object sensitivity và phân biệt hai đối tượng có cùng field

Xét mã:

```java
static final class Profile {
    String name;
}

static int readKnownProfile() {
    Profile known = new Profile();
    Profile unknown = new Profile();

    known.name = "Ada";
    unknown.name = null;

    return known.name.length(); // 3
}
```

Hai đối tượng `Profile` được tạo ở hai lần `new` riêng. `known.name` khác `unknown.name` dù tên field giống nhau.

### 10.1. Heap model thô: trộn mọi object cùng lớp

Một mô hình **object-insensitive** cực giản có thể lưu:

```text
Profile.name ∈ {Null, NonNull}
```

Nó không phân biệt `known` với `unknown`, nên có thể báo NPE tại `known.name.length()`.

### 10.2. Heap model phân biệt object

Gọi `o1` là đối tượng của `known` và `o2` là đối tượng của `unknown`:

```text
Heap[o1, name] = NonNull
Heap[o2, name] = Null

PointsTo(known)   = {o1}
PointsTo(unknown) = {o2}
```

Tại `known.name.length()`, chỉ đọc `Heap[o1,name]`. Không còn lý do cảnh báo NPE.

**Đây là ví dụ của độ chính xác theo đối tượng trong heap analysis.** Không nên hiểu rằng phân tích theo allocation site luôn nhầm hai `new` ở hai vị trí khác nhau; một mô hình allocation-site-sensitive thông thường có thể phân biệt chúng. Cảnh báo dư ở đây phát sinh khi **mô hình đã chọn cố ý gộp cả hai đối tượng**.

## 11. Field sensitivity: cùng một object, hai field khác nhau

Một ví dụ khác giúp tách **object sensitivity** khỏi **field sensitivity**:

```java
static final class Person {
    String first;
    String middle;
}

static int firstLength() {
    Person person = new Person();

    person.first = "Linh";
    person.middle = null;

    return person.first.length(); // 4
}
```

Chỉ có **một object**. Phân biệt object không đủ: cần phân biệt **field `first` và `middle`**.

### 11.1. Field-insensitive model

Một mô hình rất thô có thể gộp cả hai field tham chiếu thành:

```text
Heap[person, any String field] = MaybeNull
```

Với mô hình ấy, phép đọc `person.first` có thể bị đánh giá thành `MaybeNull` và sinh cảnh báo dư.

### 11.2. Field-sensitive model

```text
Heap[person, first]  = NonNull
Heap[person, middle] = Null
```

Tại `person.first.length()`, giá trị chắc chắn khác `null`.

| Mô hình | Kết luận về `person.first` | Hệ quả |
| --- | --- | --- |
| Gộp field | Có thể `null` vì `person.middle` là `null` | Có thể false positive |
| Phân biệt field | `NonNull` | Không cần cảnh báo NPE |

**Một tình huống mở rộng:** Với `person.first.middle`, cần tiếp tục theo dõi receiver của từng bước dereference. Field-sensitive không tự động bảo đảm receiver khác null hoặc mọi tác dụng phụ liên phương thức đều đã được tính.

## 12. Array-index sensitivity: cùng mảng, hai phần tử

```java
static int firstNameLength() {
    String[] names = new String[2];

    names[0] = "Ada";
    names[1] = null;

    return names[0].length(); // 3
}
```

**Thực tế:** phần tử `0` khác null; phần tử `1` null; phương thức trả `3`.

### 12.1. Mô hình index-insensitive

Nếu toàn bộ phần tử mảng được gộp vào một ô:

```text
Array[a1, any index] = MaybeNull
```

mô hình có thể báo NPE tại `names[0].length()`.

### 12.2. Mô hình index-sensitive

```text
Array[a1, 0] = NonNull
Array[a1, 1] = Null
```

Mô hình này chứng minh truy cập `names[0].length()` an toàn về null.

### 12.3. Chỉ số ký hiệu làm mô hình phức tạp hơn

```java
static int readName(String[] names, int index) {
    return names[index].length();
}
```

Với `index` chưa biết, một công cụ có thể cần theo dõi đồng thời:

1. `names` có thể `null` không?
2. `0 <= index < names.length` có được bảo đảm không?
3. `names[index]` có thể `null` không?
4. Có đường nào ném ngoại lệ trước phép `length()` vì chỉ số sai không?

Một bộ phân tích index-sensitive có thể biết giá trị của `names[0]` và `names[1]` nhưng vẫn cần phân tích **range** hoặc **path conditions** để xác định index thực tế. Một nhãn “array-index-sensitive” không bảo đảm giải được mọi biểu thức chỉ số.

## 13. Alias, strong update và weak update

**Alias** xảy ra khi hai tham chiếu có thể trỏ cùng object. Một phép ghi trên heap cần xử lý khác nhau tùy có biết chắc **ô nhớ đích** hay không.

### 13.1. Một object chắc chắn: strong update

```java
static final class Box {
    String text;
}

static int safeWrite() {
    Box box = new Box();

    box.text = null;
    box.text = "ok";

    return box.text.length(); // 2
}
```

Nếu `box` là một object riêng biệt, analyzer biết phép ghi thứ hai chắc chắn thay thế field `text`:

```text
Heap[o1, text] = Null
Strong update with "ok":
Heap[o1, text] = NonNull
```

Một mô hình **flow-sensitive, field-sensitive, object-aware** có thể xác nhận an toàn.

### 13.2. Nhiều object khả dĩ: weak update

```java
static int chooseBox(boolean flag) {
    Box left = new Box();
    Box right = new Box();

    left.text = "L";
    right.text = null;

    Box selected = flag ? left : right;
    selected.text = "READY";

    return left.text.length();
}
```

Các đường thực:

| `flag` | Sau `selected.text = "READY"` | `left.text.length()` |
| --- | --- | --- |
| `true` | `left.text = "READY"` | `5` |
| `false` | `right.text = "READY"`; `left.text = "L"` | `1` |

Một mô hình không giữ hai đường riêng chỉ biết `selected` có thể trỏ `left` hoặc `right`. Tại phép ghi, cần bao phủ cả hai khả năng bằng **weak update**:

```text
Before:
  Heap[left, text]  = {"L"}
  Heap[right, text] = {null}

May points-to(selected) = {left, right}

After weak update:
  Heap[left, text]  = {"L", "READY"}
  Heap[right, text] = {null, "READY"}
```

Mặc dù mất quan hệ giữa `flag` và giá trị field, analyzer vẫn thấy `left.text` luôn khác `null` và có thể loại NPE ở `left.text.length()`.

**Bài học:** Không phải cứ weak update là chắc chắn có false positive. Chỉ khi thông tin bị mất liên quan đến thuộc tính cần chứng minh thì cảnh báo dư mới xuất hiện.

### 13.3. Khi nào không được dùng strong update?

Không nên ghi đè toàn bộ trạng thái một abstract object nếu nó đại diện **nhiều object runtime** và phép ghi chỉ tác động một trong số đó. Ví dụ, một allocation site `new Box()` trong vòng lặp có thể tạo nhiều object được gộp. Dù points-to set chỉ chứa một abstract object, một strong update thiếu kiểm tra tính duy nhất có thể làm **mất những giá trị thực sự còn tồn tại**, dẫn tới false negative.

Độ nhạy theo luồng, phân biệt object, alias và điều kiện strong update phải được xem xét cùng nhau.

## 14. Domain precision và sensitivity là hai vấn đề khác nhau

Khi nhìn cùng một đoạn mã nhưng công cụ báo khác nhau, không phải lúc nào nguyên nhân là path/context/field sensitivity. Có khi nguyên nhân là **miền trừu tượng (abstract domain)**.

```java
static int divideSafely(boolean positive) {
    int divisor = positive ? 1 : -1;
    return 10 / divisor;
}
```

Tập giá trị cụ thể của `divisor` là `{-1, 1}`.

### 14.1. Miền khoảng có thể tạo giá trị dư

Miền **interval** gộp hai nhánh:

```text
[-1, -1] ⊔ [1, 1] = [-1, 1]
```

`[-1,1]` chứa `0` dù runtime chỉ có `-1` và `1`. Một checker chỉ dùng khoảng có thể báo chia cho 0.

### 14.2. Miền tập rời hoặc thuộc tính khác 0 có thể chứng minh an toàn

Một miền giữ tập giá trị nhỏ:

```text
divisor ∈ {-1, 1}
```

hoặc thuộc tính:

```text
divisor is DefinitelyNonZero
```

có thể loại khả năng chia cho 0.

**Cả hai mô hình có thể flow-sensitive và path-insensitive như nhau**. Khác biệt nằm ở **cách miền biểu diễn tập giá trị sau join**, không nhất thiết ở độ nhạy theo đường đi.

### 14.3. Gợi ý phân loại nguyên nhân

| Cảnh báo dư | Loại thông tin bị mất có thể liên quan |
| --- | --- |
| Gán `null` rồi gán `"ok"` nhưng vẫn báo | Thứ tự lệnh, strong update (**flow sensitivity**) |
| Cùng `enabled` kiểm soát gán và đọc nhưng vẫn báo | Quan hệ điều kiện (**path/relational precision**) |
| `identity("ok")` bị trộn với `identity(null)` | Ngữ cảnh caller hoặc summary không giữ quan hệ |
| Hai object khác nhau bị gộp field | Heap/object abstraction |
| Field `first` bị trộn với `middle` | Field sensitivity |
| `names[0]` bị trộn với `names[1]` | Array-index sensitivity |
| Tập `{-1,1}` thành khoảng `[-1,1]` | Abstract domain/join precision |
| Bộ phân tích bỏ qua lời gọi/reflection | Call graph hoặc mô hình thiếu (không chỉ “độ nhạy thấp”) |

Việc **chẩn đoán đúng chiều thiếu thông tin** giúp chọn giải pháp hiệu quả, tránh bật những tùy chọn tốn kém nhưng không xử lý nguyên nhân.

## 15. Cạnh ngoại lệ cũng ảnh hưởng kết luận của cùng đoạn mã

Một ví dụ Java:

```java
static int parseOrDefault(String text) {
    int value = 10;

    try {
        value = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return value;
    }

    return value;
}
```

Hai loại đường:

- **Bình thường:** `parseInt` trả số; phép gán `value = result` hoàn tất; return số đã parse.
- **Ngoại lệ:** `parseInt` ném `NumberFormatException` trước khi hoàn tất phép gán; `catch` trả giá trị `10` ban đầu.

Với `text = "oops"`, `parseOrDefault` trả `10`.

Một analyzer xử lý đúng **exceptional flow** biết `value` không nhận “giá trị parse” trên cạnh ngoại lệ. Một mô hình bỏ qua ngoại lệ có thể:

- Bỏ sót đường trả `10`;
- Suy sai khoảng giá trị trả về;
- Hoặc báo điều kiện không khả thi vì trộn gán trước và sau lời gọi.

**Đây không chỉ là flow/path sensitivity:** cần mô hình hóa **exceptional edges** phù hợp với mục tiêu rule. `javac`, bytecode verifier và các bug checker có những trách nhiệm khác nhau; một checker bytecode có thể dựng handler edges từ exception table nhưng vẫn thiếu một số hành vi của thư viện nếu chưa có summary.

### 15.1. Ngữ nghĩa Java phải được giữ trong mô hình

Ngay cả với độ nhạy cao, một analyzer dùng sai ngữ nghĩa có thể kết luận sai. Ví dụ:

```java
static boolean wraps(int n) {
    return n + 1 < n;
}
```

Với `n = Integer.MAX_VALUE`, kết quả là `true` do overflow `int` Java. Mô hình số nguyên toán học không giới hạn sẽ cho rằng `n+1<n` luôn sai — một **false negative** nếu đang tìm hành vi wrap.

Tương tự, cần xét nullability, short-circuit, array bounds, cast, unchecked exceptions và các hiệu ứng heap nếu thuộc phạm vi quy tắc.

## 16. Một bảng kết quả xuyên suốt các ví dụ

Bảng dưới đây tóm tắt **kết quả có thể xảy ra của mô hình minh họa**, không phải lời hứa rằng mọi sản phẩm thuộc một nhãn đều sẽ cảnh báo tương tự.

| Mã cần phân tích | Mô hình thô | Mô hình giữ thông tin cần thiết | Sự thật runtime |
| --- | --- | --- | --- |
| `displayLength(enabled)` | Gộp hai nhánh, `label=MaybeNull` → có thể báo NPE | Giữ `enabled ⇒ label!=null` tại điểm đọc | Không NPE |
| `safeOverwrite()` | Gộp các giá trị từng được gán → có thể báo NPE | Flow-sensitive strong update | Không NPE |
| `unsafeOverwrite()` | Chỉ biết `MaybeNull` | Flow-sensitive kết luận `Null` tại chỗ đọc | NPE |
| `safeCaller()` gọi `identity("ok")` | Summary chung `MaybeNull` → có thể báo | Context/summary có quan hệ | Không NPE |
| `unsafeCaller()` gọi `identity(null)` | Summary chung `MaybeNull` | Context/summary có quan hệ | NPE |
| `readKnownProfile()` | Gộp mọi `Profile.name` → có thể báo | Phân biệt object `o1` và `o2` | Không NPE |
| `firstLength()` | Gộp `first` và `middle` → có thể báo | Field-sensitive | Không NPE |
| `firstNameLength()` | Gộp các phần tử mảng → có thể báo | Index-sensitive | Không NPE |
| `divideSafely()` | Miền khoảng chứa 0 → có thể báo chia cho 0 | Miền giữ tập `{-1,1}` hoặc `NonZero` | Không chia cho 0 |
| `parseOrDefault("oops")` | Không theo exception edge → kết quả sai | Có exceptional flow | Trả `10` |

Trong bảng, **có thể báo** là dự đoán có điều kiện về một mô hình cụ thể. Khi thực hành với công cụ, hãy kiểm tra rule, mức độ flow/path/context sensitivity và thực tế trace công cụ xuất ra.

## 17. Phân tích độ nhạy và quan hệ với false positive/false negative

Các kết luận thường được tổ chức thành bốn loại:

| Kết quả | Ý nghĩa |
| --- | --- |
| **True positive** | Cảnh báo phản ánh lỗi hoặc hành vi vi phạm hợp đồng thực tế |
| **False positive** | Cảnh báo nhưng đường/trạng thái bị coi là nguy hiểm không thể xảy ra thực |
| **False negative** | Có lỗi thực nhưng công cụ không phát hiện |
| **True negative** | Không có lỗi và công cụ không cảnh báo |

### 17.1. Tăng độ nhạy có thể giảm false positive

Trong ví dụ `displayLength`, giữ tương quan giữa `enabled` và `label` giúp loại trạng thái giả. Trong ví dụ `identity`, phân biệt call site hoặc dùng summary có quan hệ loại việc truyền `null` từ caller này sang caller khác.

### 17.2. Tăng độ nhạy không bảo đảm hết false positive

Dù path-sensitive:

- Call graph vẫn có thể bao gồm một đích không khả thi;
- Miền khoảng có thể thêm giá trị dư;
- Một thư viện có thể được mô hình hóa bằng return chưa biết;
- Heap abstraction vẫn có thể gộp nhiều object;
- Bộ phân tích có thể merge đường để giới hạn tài nguyên.

### 17.3. Một mô hình không bao phủ có thể tạo false negative

Giả sử analyzer bỏ qua override `NullMapper.map`, không xét unchecked exception hoặc không theo dõi field bị sửa trong callee. Đây là vấn đề **thiếu đường hành vi thật**, không đơn thuần là “quá ít context”.

Một phân tích lý thuyết sound theo hướng **over-approximation** phải bao phủ mọi hành vi trong phạm vi và giả định đã định nghĩa. Nhưng các công cụ thực tế có thể dùng heuristic, giới hạn tài nguyên và mô hình một phần; phải kiểm tra chính sách của từng rule.

### 17.4. Không cảnh báo chưa phải bằng chứng an toàn toàn hệ thống

Kết luận “không có cảnh báo ở build” chỉ mạnh khi rõ:

- Thuộc tính nào được kiểm tra?
- Phạm vi file, class, dependency và phiên bản công cụ nào được quét?
- Dynamic dispatch, reflection, native calls, concurrency và environment có nằm trong mô hình không?
- Engine có timeout hoặc dừng ở giới hạn độ sâu không?
- Phân tích có soundness guarantee nào, trong điều kiện nào?

Không nên suy rộng một bằng chứng cục bộ thành khẳng định tuyệt đối về phần mềm.

## 18. Đánh đổi chi phí: không phải càng nhạy càng tốt

Độ nhạy cao thường mang lại khả năng chứng minh chính xác hơn ở một số loại bug. Nhưng mô hình thường phải lưu nhiều dữ liệu và xử lý nhiều trường hợp.

| Nâng độ nhạy | Chi phí có thể tăng | Khi nào hữu ích |
| --- | --- | --- |
| Flow-sensitive | Trạng thái riêng theo điểm trong CFG, cập nhật đến fixpoint | Definite assignment, nullability sau gán lại |
| Path-sensitive | Số trạng thái/đường; solver; path merging | Điều kiện tương quan, tránh path giả |
| Context-sensitive | Call graph và summary theo nhiều caller | Cùng thư viện được gọi với tiền điều kiện khác nhau |
| Object-sensitive | Abstract objects và contexts nhiều hơn | Java polymorphism, factory, instance state |
| Field-sensitive | Ô heap theo field | Field được khởi tạo độc lập |
| Array-index-sensitive | Ô heap/giá trị theo chỉ số; ràng buộc index | Mảng nhỏ, chỉ số hằng/giới hạn rõ |
| Alias/heap precise | Points-to, summary heap và strong/weak update | Resource ownership, mutable object, taint qua field |
| Ngoại lệ chi tiết | Exception edges, handler matching, heap effects trên đường throw | Cleanup, parse/validation, API lỗi |
| Miền số học giàu hơn | Join/transfer phức tạp, memory/time | Bounds, overflow, divide-by-zero, invariant |

**Không có thứ tự “ưu tiên bật” chung cho mọi dự án.** Nếu lỗi chủ yếu nằm ở `field`, context sensitivity chưa chắc là điểm đòn bẩy. Nếu false positive xuất phát từ điều kiện đường đi, tăng độ chính xác của range domain chưa chắc loại được.

Với CI, ta còn phải cân bằng **thời gian chạy, mức cảnh báo được chấp nhận và độ tin cậy của rule**. Một phép phân tích có ích nếu đưa được cảnh báo đủ chất lượng để nhóm phát triển hành động, không chỉ vì nó sử dụng thuật toán phức tạp.

## 19. Cách đọc cùng một cảnh báo ở ba cấu hình

Giả sử một công cụ sinh thông báo minh họa:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Method: displayLength(boolean enabled)
Location: return label.length()
Abstract state: label = MaybeNull
Trace: entry -> first-if join -> second-if true -> dereference
```

Đây là ví dụ giả lập, không phải định dạng chuẩn của một sản phẩm.

### 19.1. Trường hợp cấu hình A

Analyzer chỉ ghi `label` đã từng nhận `null` và `"ready"`. Cảnh báo có thể là kết quả của flow-insensitive analysis.

**Bằng chứng cần tìm:** `"ready"` có luôn được gán trước đường đến `length()` không? Nếu có, cảnh báo dư vì không xét thứ tự.

### 19.2. Trường hợp cấu hình B

Analyzer giữ luồng, cho `label = MaybeNull` sau join, nhưng không giữ quan hệ giữa `enabled` và `label`.

**Bằng chứng cần tìm:** Nhánh nào làm `label != null`, điều kiện ở chỗ đọc có buộc nhánh đó đã chạy không? Nếu có, cảnh báo dư do mất tương quan.

### 19.3. Trường hợp cấu hình C

Analyzer giữ đường và condition. Một trace thực tới `label.length()` phải có `enabled == true` nên `label = "ready"`. Không có điều kiện NPE khả thi.

**Hành động:** Nếu code đã đúng và nhóm cần giữ một rule hữu ích cho các trường hợp khác, nên ưu tiên làm rõ bất biến bằng thiết kế hoặc cấu hình phù hợp, thay vì tắt rule trên toàn dự án. Ví dụ có thể viết lại để bảo toàn quan hệ theo một biểu thức cục bộ:

```java
static int displayLength(boolean enabled) {
    if (!enabled) {
        return 0;
    }

    String label = "ready";
    return label.length();
}
```

Mã mới tương đương về kết quả với ví dụ chính, đồng thời làm rõ `label` chỉ được tạo sau khi đã biết `enabled == true`. Một analyzer đơn giản hơn cũng dễ xác định `label != null`.

**Lưu ý:** Tái cấu trúc để làm rõ bất biến là hữu ích, nhưng không nên làm mã khó hiểu chỉ để “làm vừa lòng công cụ” nếu phân tích đang có giới hạn.

## 20. Quy trình triage cảnh báo trong IDE, build và CI

Khi gặp một cảnh báo phụ thuộc luồng dữ liệu, nên thực hiện theo trình tự:

1. **Xác định sink:** dereference, chia cho 0, truy cập mảng, dùng tài nguyên đã đóng hay thực thi SQL?
2. **Xác định trạng thái được công cụ báo:** `MaybeNull`, khoảng số, tainted, unknown, closed/open?
3. **Tìm nguồn và các phép gán:** trạng thái xuất hiện trước/sau câu lệnh nào? Có strong update hay weak update?
4. **Xem CFG:** join nào gộp các nhánh? Nhánh nào `return/throw` sớm nên không tới sink?
5. **Kiểm tra điều kiện đường đi:** có tương quan `flag ⇒ value!=null` hoặc guard loại trừ đường lỗi không?
6. **Xem call chain:** có nhiều caller cùng dùng callee, summary có gộp đối số/return không?
7. **Kiểm tra receiver và heap:** hai object/field/phần tử mảng có thực sự alias không?
8. **Kiểm tra ngoại lệ và API:** có đường throw làm phép gán chưa hoàn tất, hoặc thư viện được mô hình hóa quá thô không?
9. **Tìm witness:** có dữ liệu đầu vào và thứ tự gọi cụ thể tạo lỗi không? Nếu không, có chứng minh đường lỗi bất khả thi không?
10. **Xác định giải pháp:** sửa bug thật, cải thiện API/guard, điều chỉnh phân tích, hoặc suppress cục bộ với lý do cụ thể.
11. **Xác minh trong pipeline:** biên dịch, chạy test, so sánh cảnh báo trước/sau ở cùng phiên bản công cụ và cấu hình; giữ regression test khi có bug thật.

Đặc biệt phân biệt **“mô hình không đủ chính xác để chứng minh an toàn”** với **“chương trình thật sự có đường gây lỗi”**. Một trace chỉ chứa `MaybeNull` chưa tự chứng minh có đầu vào khiến tham chiếu bằng `null`.

### 20.1. Khi nào là bug thật?

```java
static int realBug(boolean flag) {
    String label = null;

    if (flag) {
        label = "ready";
    }

    return label.length(); // flag=false gây NPE
}
```

Khác với `displayLength`, phương thức này **luôn** đến phép dereference dù `flag` đúng hay sai.

Đầu vào `flag=false` là witness cho lỗi thật. Một mô hình path-sensitive sẽ cảnh báo đúng. Một mô hình thô cũng có thể cảnh báo đúng về **khả năng** lỗi, dù chưa chắc chỉ ra đường cụ thể.

Điều quan trọng trong review là **đối chiếu cảnh báo với điều kiện khả thi**, không đánh giá theo độ phức tạp của thuật toán.

### 20.2. Test xác minh hai trường hợp

Ví dụ JUnit 5 minh họa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class SensitivityExampleTest {
    static int displayLength(boolean enabled) {
        String label = null;
        if (enabled) {
            label = "ready";
        }
        if (enabled) {
            return label.length();
        }
        return 0;
    }

    static int realBug(boolean flag) {
        String label = null;
        if (flag) {
            label = "ready";
        }
        return label.length();
    }

    @Test
    void safeForBothBooleanInputs() {
        assertEquals(5, displayLength(true));
        assertEquals(0, displayLength(false));
    }

    @Test
    void realBugCanBeReproduced() {
        assertThrows(NullPointerException.class, () -> realBug(false));
    }
}
```

Với boolean chỉ có hai giá trị, test ở `displayLength` kiểm tra đủ hai trường hợp của tham số; nhưng trên một chương trình tổng quát với đầu vào lớn/heap/đồng thời, **test hữu hạn không chứng minh toàn bộ các hành vi an toàn**. Phân tích tĩnh và kiểm thử bổ sung cho nhau.

## 21. Chọn độ nhạy theo bài toán và ngân sách

Một hệ thống Java lớn có thể cần chiến lược nhiều lớp:

| Nhiệm vụ | Độ nhạy nên cân nhắc | Vì sao |
| --- | --- | --- |
| Kiểm tra nhanh khi gõ code | Phân tích flow-sensitive cục bộ, rule chi phí thấp | Phản hồi nhanh, dễ hiểu |
| Phân tích nullability qua API | Summary có quan hệ, context/points-to phù hợp | Giảm trộn các caller |
| Kiểm tra resource leak/use-after-close | Flow + alias + exceptional path + ownership | Trạng thái tài nguyên qua nhiều đường |
| Phân tích SQL injection/taint | Interprocedural, field/heap-aware, source-to-sink | Dữ liệu đi qua method/field/collection |
| Phân tích giá trị khoảng/bounds | Range domain, path refinement, vòng lặp/fixpoint | Cần chứng minh điều kiện về chỉ số |
| SAST chuyên sâu định kỳ | Đường đi/ngữ cảnh sâu hơn với ngân sách lớn | Tìm chuỗi lỗi dài khó xác minh |
| CI kiểm tra thay đổi mới | Rule ổn định, baseline và ngân sách rõ | Tránh cảnh báo ồn và giữ thời gian chạy phù hợp |

Đây là **gợi ý tổ chức**, không đồng nghĩa mỗi sản phẩm cho phép bật/tắt từng độ nhạy. Nhiều công cụ ấn định kỹ thuật ở cấp rule hoặc pipeline và không cung cấp công tắc cấu hình tương ứng.

### 21.1. Các chỉ số hữu ích khi so sánh cấu hình

- Số cảnh báo mới trên cùng commit, cùng tập file và dependency;
- Tỷ lệ cảnh báo có witness hoặc đường tái hiện;
- Tỷ lệ cảnh báo đã triage được xác nhận false positive;
- Số bug thật phát hiện được trên tập ví dụ kiểm chứng;
- Thời gian chạy, lượng bộ nhớ, số timeout/đường bị bỏ qua;
- Chất lượng trace và khả năng chỉ ra nguồn–đích;
- Tính ổn định kết quả qua các lần chạy cùng cấu hình.

**Không nên đánh giá bằng số cảnh báo thấp nhất**: một công cụ bỏ sót bug có thể trông “sạch” hơn, nhưng không bảo đảm an toàn hơn. Đồng thời, nhiều cảnh báo chưa được xác minh không có nghĩa công cụ phát hiện được nhiều lỗi thật hơn.

## 22. Bài tập thực hành

### Bài 1 — Phân biệt flow-insensitive và flow-sensitive

```java
static int example() {
    String message = null;
    message = "done";
    return message.length();
}
```

Phân tích nào cần giữ thông tin gì để chứng minh an toàn? Nếu chỉ gộp hai giá trị của `message`, kết quả có thể là gì?

### Bài 2 — Nhận diện path correlation

```java
static int example(boolean ready) {
    String token = null;
    if (ready) {
        token = "x";
    }
    if (ready) {
        return token.length();
    }
    return 0;
}
```

Có lỗi runtime không? Vì sao một phân tích flow-sensitive nhưng path-insensitive trong miền nullability đơn giản vẫn có thể báo?

### Bài 3 — Bẫy context-insensitive summary

```java
static String echo(String value) {
    return value;
}
static int valid() {
    return echo("ok").length();
}
static int invalid() {
    return echo(null).length();
}
```

Cảnh báo ở phương thức nào là false positive nếu summary chung trả `MaybeNull`? Viết một summary có quan hệ chính xác hơn.

### Bài 4 — Cùng object, khác field

```java
static final class Record {
    String id;
    String note;
}
static int example() {
    Record record = new Record();
    record.id = "A1";
    record.note = null;
    return record.id.length();
}
```

Công cụ cần field sensitivity hay object sensitivity để phân biệt `id` và `note` trong chính đối tượng này? Kết quả thực của phương thức là gì?

### Bài 5 — Cùng field, khác object

```java
static final class Record {
    String id;
}
static int example() {
    Record a = new Record();
    Record b = new Record();
    a.id = "A1";
    b.id = null;
    return a.id.length();
}
```

Nếu một heap model gộp hai object cùng lớp, cảnh báo có thể xuất hiện vì sao? Biện pháp chính xác nào phù hợp?

### Bài 6 — Chỉ số mảng và nullability

```java
static int example() {
    String[] labels = new String[2];
    labels[0] = "ok";
    labels[1] = null;
    return labels[0].length();
}
```

Tập giá trị của `labels[0]`, `labels[1]` là gì? Một mô hình index-insensitive có thể kết luận thế nào?

### Bài 7 — Domain hay path sensitivity?

```java
static int example(boolean flag) {
    int d = flag ? -2 : 2;
    return 10 / d;
}
```

Nếu một checker dùng khoảng `[-2,2]` và báo chia cho 0, nguyên nhân có nhất thiết là thiếu path sensitivity không? Nêu một miền có thể loại cảnh báo mà vẫn không cần giữ hai đường riêng.

### Bài 8 — Strong update và weak update

```java
static int example(boolean flag) {
    Box a = new Box();
    Box b = new Box();
    a.text = "A";
    b.text = null;

    Box selected = flag ? a : b;
    selected.text = "READY";
    return a.text.length();
}
```

Một mô hình flow-sensitive nhưng không phân biệt hai đường nên giữ những giá trị nào ở `a.text` và `b.text` sau phép ghi? Có NPE thực không?

### Bài 9 — Ngoại lệ

```java
static int parse(String text) {
    int result = 9;
    try {
        result = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return result;
    }
    return result;
}
```

Giá trị trả về với `text="bad"` là gì? Vì sao một analyzer bỏ qua exceptional edges có thể suy sai?

### Bài 10 — Triage cảnh báo

Một công cụ báo `POSSIBLE_NULL_DEREFERENCE` trong `safeCaller` khi `identity("ok").length()` được gọi. Report ghi input của `identity` là `MaybeNull` do “caller A and caller B merged”. Hãy xác định loại thông tin bị mất, bằng chứng false positive và hai hướng cải thiện.

### Bài 11 — Phân biệt bug thật và cảnh báo dư

```java
static int maybeCrash(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    return value.length();
}
```

Đưa ra đầu vào khiến lỗi xảy ra. Giải thích tại sao cả phân tích thô và phân tích chính xác đều có thể cảnh báo đúng.

### Bài 12 — Chọn độ nhạy cho kiểm tra bảo mật

Một luồng dữ liệu trong ứng dụng Java đi từ HTTP request, qua setter cập nhật field của đối tượng service, rồi được một phương thức khác đọc để nối vào câu SQL. Hãy nêu ít nhất ba thành phần phân tích cần có để theo dõi luồng này và cách sửa code để giảm nguy cơ SQL injection.

### Gợi ý đáp án

- **Bài 1:** Flow-sensitive giữ thứ tự và strong-update `message` thành `NonNull` trước `length()`. Gộp `null` và `"done"` có thể tạo `MaybeNull` và cảnh báo dư. Thực tế trả `4`.
- **Bài 2:** Không có NPE: `ready=true` thì `token="x"`; `false` không tới dereference. Mô hình join không giữ `ready=true ⇒ token!=null` có thể báo dư.
- **Bài 3:** Cảnh báo ở `valid` là false positive, ở `invalid` có lỗi thật. Summary tốt: `return == arg0`.
- **Bài 4:** Cần **field sensitivity**; object sensitivity đơn thuần không phân biệt `id`/`note`. Trả `2`.
- **Bài 5:** Cần **phân biệt object/heap location**; nếu gộp `a.id` và `b.id` thành một ô, giá trị null từ `b` làm cảnh báo dư. Kết quả thực `2`.
- **Bài 6:** `labels[0]=NonNull`, `labels[1]=Null`. Index-insensitive có thể tạo `MaybeNull` cho mọi phần tử và cảnh báo dư tại chỉ số 0.
- **Bài 7:** Không nhất thiết. Miền khoảng làm mất thông tin `d∈{-2,2}`; miền tập rời hoặc thuộc tính `DefinitelyNonZero` có thể loại cảnh báo mà không cần tách đường.
- **Bài 8:** Weak update cho `a.text∈{"A","READY"}`, `b.text∈{null,"READY"}`; `a.text` luôn khác null nên không có NPE tại phép đọc đó.
- **Bài 9:** Trả `9`. Phép gán từ `parseInt` không hoàn tất khi ném ngoại lệ, nên `result` giữ 9 trên đường vào `catch`.
- **Bài 10:** Mất ngữ cảnh caller hoặc summary không giữ quan hệ input–return. `"ok"` khác null và `identity` trả nguyên đối số. Có thể dùng summary `return==arg0` hoặc phân biệt context/call site; sau đó xác minh báo cáo.
- **Bài 11:** `enabled=false` khiến `value==null` tại `length()`, gây NPE thật. Độ nhạy cao hỗ trợ chỉ ra witness, không nhất thiết làm cảnh báo biến mất.
- **Bài 12:** Cần mô hình source HTTP, truyền dữ liệu liên phương thức, heap/field alias, taint flow tới SQL sink và thư viện JDBC; ưu tiên `PreparedStatement` có bind tham số, không ghép trực tiếp dữ liệu người dùng vào cú pháp SQL.

## 23. Tổng kết

- **Cùng đoạn Java nhưng khác mô hình có thể cho ra cảnh báo khác nhau**, vì mức độ thông tin về luồng, đường đi, caller, receiver, field, chỉ số và alias không giống nhau.
- **Flow sensitivity** giữ thứ tự gán; **path sensitivity** giữ tương quan điều kiện; **context sensitivity** phân biệt lời gọi; **object/field/array sensitivity** phân biệt ô nhớ.
- Ở `displayLength`, mô hình thô có thể báo NPE do `label=MaybeNull`, nhưng đường tới `label.length()` luôn thỏa `enabled=true` và `label="ready"` nên cảnh báo là **false positive**.
- **Miền trừu tượng** là một quyết định riêng: khoảng `[-1,1]` có thể thêm giá trị `0` dù tập thực là `{-1,1}`. Không phải mọi thiếu chính xác đều được chữa bằng tăng path sensitivity.
- Độ nhạy cao có thể giảm false positive nhưng **tăng chi phí** và không tự động sửa những thiếu sót về thư viện, exception, concurrency hoặc Java overflow.
- Cảnh báo có thể là lỗi thật hoặc đường đi giả; hãy tìm **đầu vào khả thi, trace, điều kiện, call chain, heap location và mô hình được dùng** trước khi quyết định.
- Khi đưa static analysis vào IDE/build/CI, so sánh cấu hình trên cùng mã nguồn và cùng rule, theo dõi **chất lượng phát hiện, số false positive, timeout và chi phí vận hành**, chứ không chỉ số lượng cảnh báo.

**Thuật ngữ:** analysis sensitivity, flow-sensitive, flow-insensitive, path-sensitive, path-insensitive, context-sensitive, context-insensitive, call-site sensitivity, object sensitivity, field sensitivity, array-index sensitivity, points-to, aliasing, strong update, weak update, abstract domain, relational invariant, false positive, false negative, soundness, precision, method summary, dynamic dispatch.

**Tham khảo nền tảng:** Những kỹ thuật trên thuộc lý thuyết phân tích luồng dữ liệu và diễn giải trừu tượng; có thể đối chiếu với *Java Language Specification* về điều kiện, lời gọi, null dereference, array access và exceptional completion. Bảng kết quả trong bài là **các mô hình giảng dạy được định nghĩa rõ**, không phải khẳng định bắt buộc về cấu hình hay thuật toán nội bộ của SpotBugs, PMD, Sonar hoặc một sản phẩm cụ thể.
