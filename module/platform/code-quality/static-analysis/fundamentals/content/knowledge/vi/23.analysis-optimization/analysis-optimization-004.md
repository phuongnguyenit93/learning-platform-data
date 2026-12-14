# Phụ thuộc giữa các phần khiến một thay đổi ảnh hưởng phạm vi rộng hơn

## Mục tiêu học tập

Trong một dự án Java, thay đổi một dòng mã ở phương thức A có thể làm phát sinh lỗi ở phương thức B, thậm chí ở một module không có tệp nguồn nào được sửa. Đây là thử thách của **phân tích tĩnh gia tăng** (*incremental static analysis*): để giảm thời gian quét, công cụ muốn chỉ tính toán lại phần bị ảnh hưởng, nhưng **phần bị ảnh hưởng về mặt ngữ nghĩa có thể rộng hơn tập tệp thay đổi trong Git**.

Bài này thuộc chương **Tối ưu phân tích** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Ta sẽ liên hệ đồ thị phụ thuộc với bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, phân tích liên phương thức, bug patterns, false positive/false negative và cách tổ chức IDE, build, CI sao cho tăng tốc mà không đánh mất cảnh báo cần thiết.

Sau bài học, bạn có thể:

1. Phân biệt **tệp thay đổi**, **phần phải biên dịch lại**, **phần phải phân tích lại** và **phần có thể xuất hiện finding mới**.
2. Vẽ đồ thị phụ thuộc giữa method, class, call site, field, contract, summary và cấu hình của một analyzer.
3. Giải thích **lan truyền ảnh hưởng ngược chiều lời gọi** khi summary của callee thay đổi.
4. Nhận diện những thay đổi có thể mở rộng phạm vi: API, class hierarchy, dynamic dispatch, alias/heap, annotation, rules, classpath và generated code.
5. Dùng **worklist**, so sánh summary và *strongly connected components* (SCC) để hình dung thuật toán phân tích gia tăng.
6. Thiết kế phép kiểm chứng incremental-vs-full scan, positive control và chính sách CI để hạn chế false negative do invalidation thiếu.

## 1. Câu hỏi cốt lõi: phần nào thực sự bị ảnh hưởng?

Giả sử một pull request chỉ chỉnh sửa:

```text
pricing/src/main/java/example/pricing/RateRules.java
```

Điều này **chỉ mô tả phạm vi diff của repository**. Nếu các lớp khác gọi `RateRules.divisor()`, sự thay đổi có thể làm thay đổi kết quả hoặc đường lỗi trong những lớp không xuất hiện ở diff.

Ta cần phân biệt bốn tập:

| Tập | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Changed files** | Tệp nào có nội dung khác giữa hai revision? | `RateRules.java` |
| **Build-affected outputs** | Artifact nào phải tái biên dịch/tạo lại theo mô hình của build system? | `RateRules.class`; có thể thêm caller khi ABI hoặc chiến lược compile yêu cầu |
| **Analysis-affected nodes** | Kết luận/summary nào có thể không còn hợp lệ sau thay đổi? | Summary của `RateRules.divisor`, caller `Billing.total` và caller cấp cao |
| **Changed findings** | Rule nào có thể sinh, xóa hoặc thay đổi issue khi phân tích với trạng thái mới? | Cảnh báo chia cho 0 tại `Billing.total` |

Không có quan hệ bằng nhau bắt buộc giữa bốn tập. Ví dụ **caller không cần biên dịch lại** khi chỉ đổi thân method mà chữ ký vẫn giữ nguyên, nhưng phân tích tĩnh ở caller vẫn có thể **phải tính lại** vì giá trị trả về của callee đã khác.

Một công cụ incremental an toàn cần có cơ chế theo dõi và vô hiệu hóa những kết quả phụ thuộc vào ngữ nghĩa đã thay đổi, không đơn giản chọn danh sách file có dấu `M` trong `git diff`.

### 1.1. Hai câu hỏi khác nhau

**Tối ưu build:** “Class nào phải biên dịch lại để artifact nhất quán?”

**Tối ưu phân tích:** “Kết luận nào dựa vào thông tin đã thay đổi, và rule nào phải được đánh giá lại?”

Hai bài toán có thể dùng các đồ thị khác nhau. Biên dịch gia tăng có thể bảo toàn bytecode caller sau một thay đổi thân method, trong khi analyzer cần tính lại kết luận về khả năng caller chia cho 0.

## 2. Đồ thị phụ thuộc: nút, cạnh và chiều ảnh hưởng

Một đồ thị có hướng `G=(V,E)` mô tả quan hệ giữa những phần của chương trình.

**Nút** có thể là:

- Tệp nguồn và class file.
- Method, constructor và call site.
- Field, property, global state hoặc abstract heap location.
- Interface, class hierarchy, generic type và annotation.
- Tóm tắt liên phương thức (*method summary*).
- Cấu hình tool, rule set, thư viện mô hình hóa hoặc entry point.

**Cạnh** có thể biểu diễn:

- **Call:** caller gọi callee.
- **Read/write:** method đọc hoặc sửa một field hoặc dữ liệu heap.
- **Type dependency:** class/method dựa vào chữ ký, kế thừa hoặc implementation.
- **Summary dependency:** kết luận của caller dùng summary của callee.
- **Control/data dependency:** một điều kiện hoặc giá trị chi phối một sink.
- **Configuration dependency:** lựa chọn rule, nguồn taint, classpath, JDK hay build profile ảnh hưởng analysis.

### 2.1. Chiều lời gọi và chiều lan truyền ảnh hưởng

Ta quy ước mũi tên **caller → callee** là cạnh lời gọi:

```text
CheckoutFacade.preview  → Billing.total → RateRules.divisor
```

Khi **`RateRules.divisor` thay đổi summary**, những phần cần cập nhật trước tiên có thể là **caller** của nó:

```text
RateRules.divisor
    └─ ảnh hưởng Billing.total
           └─ có thể ảnh hưởng CheckoutFacade.preview
```

Như vậy, việc **tìm các caller bị ảnh hưởng** đi **ngược chiều** cạnh caller → callee. Điều này không có nghĩa mọi thay đổi đều phải làm lại tất cả caller: một thuật toán có thể dừng lan truyền nếu chứng minh summary liên quan **không thay đổi**.

### 2.2. Đồ thị minh họa

```mermaid
flowchart LR
    F["CheckoutFacade.preview"] -->|calls| B["Billing.total"]
    B -->|calls| R["RateRules.divisor"]
    A["AuditLogger.record"] -->|independent| L["LogFormatter.format"]
    C["CI: rule set / classpath"] -.-> B
    C -.-> R
    R -.->|updated summary may invalidate| B
    B -.->|updated summary may invalidate| F
```

Đường `AuditLogger → LogFormatter` không liên quan đến `RateRules` trong đồ thị minh họa; **nó có thể là ứng viên không cần phân tích lại** nếu ta có đủ bằng chứng không tồn tại phụ thuộc khác như shared field, static initializer, reflection hay configuration.

**Cảnh báo:** đồ thị này là mô hình giảng dạy. Đồ thị phụ thuộc của analyzer thực tế có thể dày hơn call graph thông thường vì còn heap, exception flow, type hierarchy và rule configuration.

## 3. Case study Java: đổi một dòng ở callee, xuất hiện lỗi ở caller

Ta dùng ba lớp ở ba tệp riêng nhau. Ví dụ giả định Java 11+ nhưng chỉ dùng cú pháp cơ bản.

### 3.1. Phiên bản ban đầu: không chia cho 0

Tệp `RateRules.java`:

```java
package example.pricing;

public final class RateRules {
    private RateRules() {}

    public static int divisor(int tier) {
        return tier >= 2 ? 1 : 2;
    }
}
```

Tệp `Billing.java`:

```java
package example.billing;

import example.pricing.RateRules;

public final class Billing {
    private Billing() {}

    public static int total(int amount, int tier) {
        return amount / RateRules.divisor(tier);
    }
}
```

Tệp `CheckoutFacade.java`:

```java
package example.checkout;

import example.billing.Billing;

public final class CheckoutFacade {
    private CheckoutFacade() {}

    public static int preview(int amount, int tier) {
        return Billing.total(amount, tier);
    }
}
```

Với phiên bản ban đầu:

| Giá trị `tier` | `RateRules.divisor(tier)` | `Billing.total(100, tier)` |
| ---: | ---: | ---: |
| 0 | 2 | 50 |
| 1 | 2 | 50 |
| 2 | 1 | 100 |
| 5 | 1 | 100 |

Hợp đồng số học liên quan:

```text
Với mọi tier kiểu int:
    RateRules.divisor(tier) ∈ {1,2}
Do đó:
    RateRules.divisor(tier) != 0
```

Trên cơ sở này, phép chia trong `Billing.total` an toàn **về riêng thuộc tính mẫu số khác 0**. Điều đó không tự chứng minh mọi kết quả tính phí đều đúng nghiệp vụ.

### 3.2. Pull request chỉ sửa `RateRules.java`

```diff
 public static int divisor(int tier) {
-    return tier >= 2 ? 1 : 2;
+    return tier >= 2 ? 0 : 2;
 }
```

Chữ ký method **không đổi**: tên, tham số và kiểu trả về vẫn là `int`. Caller `Billing.total` không cần sửa source và có thể giữ nguyên class file đã biên dịch.

Nhưng method nay có:

```text
tier < 2   => return 2
tier >= 2  => return 0
```

Nên:

```java
CheckoutFacade.preview(100, 2);
// Billing.total(100, 2) gọi RateRules.divisor(2) = 0
// Phép chia 100 / 0 ném ArithmeticException.
```

**Đường lỗi thực nằm ở `Billing.total`, không nằm ở dòng vừa sửa.** Một workflow chỉ quét các method trong changed file có thể không xem lại sink `amount / ...` ở caller.

### 3.3. Thứ gì phải được invalidated?

| Thành phần | Trước thay đổi | Sau thay đổi | Có thể cần cập nhật? |
| --- | --- | --- | --- |
| Bytecode `RateRules.divisor` | Trả 1 hoặc 2 | Trả 0 hoặc 2 | **Có** |
| Chữ ký `RateRules.divisor` | `(int) → int` | Không đổi | Không đổi về ABI/chữ ký |
| Summary về giá trị trả về | `{1,2}` | `{0,2}` | **Có** |
| Kết luận “mẫu số khác 0” tại `Billing.total` | Đúng nếu dùng summary cũ | Sai với `tier>=2` | **Có** |
| Summary ngoại lệ của `Billing.total` | Không có chia cho 0 từ divisor này | Có thể ném `ArithmeticException` | **Có thể thay đổi** |
| Kết luận tại `CheckoutFacade.preview` | Dựa vào `Billing.total` | Có thể lan truyền exception | **Có thể thay đổi** |
| `AuditLogger.record` độc lập | Không liên quan | Không liên quan | Chỉ bỏ qua khi chứng minh không có dependency |

Với analyzer phát hiện chia cho 0, một finding **có thể xuất hiện tại caller** sau thay đổi. Nhưng không được khẳng định mọi phiên bản SpotBugs/PMD/analyzer đều tự động suy ra quan hệ này: **khả năng detector, độ sâu phân tích và summary** khác nhau giữa các công cụ.

### 3.4. Lần theo CFG và điều kiện gây lỗi

```mermaid
flowchart TD
    E["CheckoutFacade.preview(amount,tier)"] --> B["Billing.total(amount,tier)"]
    B --> R{"RateRules.divisor: tier >= 2?"}
    R -- "false" --> TWO["return 2"]
    R -- "true" --> ZERO["return 0 (mã mới)"]
    TWO --> D["Billing: amount / divisor"]
    ZERO --> D
    D --> C{"divisor == 0?"}
    C -- "yes" --> X["ArithmeticException"]
    C -- "no" --> OK["Trả kết quả số nguyên"]
```

Nút `divisor == 0?` là điều kiện người học thêm để giải thích tính an toàn, không phải lệnh `if` trong code.

```text
Điều kiện của đường lỗi:
    tier >= 2
    ∧ RateRules.divisor(tier) == 0

Witness:
    amount = 100
    tier = 2

Thực thi:
    preview(100,2)
      → total(100,2)
      → divisor(2) = 0
      → 100 / 0 → ArithmeticException
```

Khi phân tích tĩnh tối ưu, cần bảo đảm thay đổi ở `RateRules` khiến những kết luận phụ thuộc summary cũ **được xem lại**, dù dòng chứa phép chia không thay đổi.

## 4. Summary là cầu nối giữa các phương thức

Phân tích liên phương thức thường không thể nội tuyến vô hạn mọi callee vào mọi caller. Một kỹ thuật là lưu **summary** mô tả tác động liên quan của method.

Summary có thể chứa:

- Kiểu và miền giá trị trả về.
- Quan hệ giữa tham số và kết quả.
- Khả năng ném exception.
- Trạng thái nullness của kết quả.
- Field/heap có thể được đọc hoặc sửa.
- Taint propagation từ tham số sang kết quả hoặc sink.
- Resource ownership/transfer và lock effects.

Với `RateRules.divisor`:

```text
Summary cũ, thô:
    return ∈ {1,2}

Summary mới, thô:
    return ∈ {0,2}

Summary mới, chính xác theo đường:
    tier < 2  ⇒ return = 2
    tier >= 2 ⇒ return = 0
```

Summary mới cho phép analyzer xét chính xác nhánh làm mẫu số bằng 0. Một miền trừu tượng chỉ giữ “return là bất kỳ `int`” có thể không phân biệt được trước/sau; khi ấy tối ưu dựa trên so sánh summary rất thô có thể giữ cùng một kết luận **chưa đủ chính xác**. Việc không đổi summary thô không phải bằng chứng rằng **mọi thuộc tính thực** không đổi.

### 4.1. Lan truyền có điều kiện, không nhất thiết quét lại cả project

Một chiến lược incremental có thể:

1. Phân tích lại method bị sửa.
2. So sánh summary mới với summary cũ ở mức thông tin mà các caller đang dùng.
3. Nếu summary hoặc một dependency liên quan thay đổi, đưa caller vào hàng đợi.
4. Khi summary của caller thay đổi, tiếp tục đưa caller cấp trên vào hàng đợi.
5. Dừng ở những nút có kết luận được chứng minh vẫn hợp lệ và không có dependency khác bị thay.

Nhưng **không được chỉ so sánh một trường duy nhất** như kiểu trả về. Giữ nguyên `int` không nói gì về việc miền giá trị giờ chứa 0.

### 4.2. “Summary không đổi” phải hiểu trong phạm vi nào?

Giả sử rule đang kiểm tra NPE và method chỉ đổi cách tính giá trị `int` nhưng không thay nullness. Summary nullness có thể không đổi; việc bỏ qua phân tích lại caller **đối với đúng rule nullness** có thể hợp lý nếu cơ chế dependency đầy đủ.

Trong khi đó, rule chia cho 0 hoặc rule miền giá trị có thể cần phân tích lại. Vì vậy, cache/invalidation nên giữ **tính chất được sử dụng** chứ không chỉ đánh dấu cả method “đã phân tích”.

| Thuộc tính summary | Thay đổi vừa nêu | Rule cần quan tâm |
| --- | --- | --- |
| Kiểu trả về | Không | Type-based rules có thể không bị ảnh hưởng |
| Miền giá trị trả về | Có: bổ sung 0 | Chia cho 0, range validation |
| Khả năng ném do caller | Có thể tăng | Exception-flow/resource cleanup |
| Nullness của trả về primitive | Không có null | Null dereference trực tiếp trên return primitive không áp dụng |
| Taint/side effects | Không nhất thiết thay đổi | Chỉ quét lại khi phụ thuộc thực tế thay đổi |

**Tối ưu đúng phải là tối ưu theo bằng chứng phụ thuộc, không phải bỏ qua vì tệp caller không thay đổi.**

## 5. Phụ thuộc không chỉ là lời gọi trực tiếp

### 5.1. Lời gọi động qua interface

```java
package example.payment;

public interface DivisorPolicy {
    int divisor(int amount);
}
```

```java
package example.payment;

public final class SafePolicy implements DivisorPolicy {
    @Override
    public int divisor(int amount) {
        return amount == 0 ? 1 : amount;
    }
}
```

```java
package example.payment;

public final class ZeroPolicy implements DivisorPolicy {
    @Override
    public int divisor(int amount) {
        return amount;
    }
}
```

```java
package example.payment;

public final class PaymentService {
    public int calculate(DivisorPolicy policy, int amount) {
        return 100 / policy.divisor(amount);
    }
}
```

Nếu trước đây mọi caller luôn dùng `SafePolicy`, với `amount=0` method trả divisor 1. Nếu một plugin, module mới hoặc cấu hình dependency injection cho phép `ZeroPolicy` được truyền vào, cùng lời gọi `policy.divisor(0)` có thể trả 0 và làm phép chia trong `PaymentService` ném exception.

Tệp `PaymentService.java` **không cần thay đổi**. Thay đổi nằm ở **tập implementation khả thi** hoặc **cấu hình lựa chọn object**, nhưng kết luận ở call site phải được xem lại.

### 5.2. Thay đổi class hierarchy và call graph

Một analyzer có thể dùng đồ thị lớp và call graph để xấp xỉ các đích của lời gọi interface/virtual.

Khi có implementation mới:

- Tập đích tại một call site có thể **mở rộng**.
- Summary hợp nhất của lời gọi có thể trở nên kém chính xác hoặc chứa hành vi nguy hiểm mới.
- Caller cần phân tích lại nếu rule phụ thuộc hành vi đó.
- Một call site từng được coi chỉ gọi method an toàn có thể xuất hiện đường lỗi mới.

**Không mặc định mọi class implement interface đều được chọn ở runtime.** Nếu hệ thống có cấu hình deployment hạn chế tập implementation, analyzer cần mô hình phù hợp. Quét quá rộng có thể tạo false positive; quét thiếu đích khả thi có thể tạo false negative.

### 5.3. Thay đổi hợp đồng mà không đổi thân code

```java
// Hợp đồng API có thể được thể hiện bằng annotation do tool hỗ trợ.
String currentRegion();
```

Nếu một annotation hoặc external stub trước đây nói kết quả **non-null** nhưng giờ được sửa thành **nullable**, caller có đoạn:

```java
String region = service.currentRegion();
return region.length();
```

thì analyzer cần xem lại nguy cơ NPE. Không có method body nào của caller đổi, thậm chí code thư viện có thể nằm trong JAR không đổi; **hợp đồng cung cấp cho analyzer** đã khác.

Điều ngược lại cũng đáng chú ý: thêm annotation non-null sai sự thật có thể làm analyzer **bỏ sót** đường null thật. “Kết quả sạch hơn” chỉ có ý nghĩa nếu hợp đồng đúng với triển khai và các entry point.

## 6. Dependency qua field, heap, alias và side effect

Call graph không cho ta toàn bộ phụ thuộc dữ liệu. Hai method không gọi nhau trực tiếp vẫn có thể tương tác qua field hoặc object cùng được tham chiếu.

### 6.1. Ví dụ Java với shared state

```java
public final class QuotaState {
    private Integer limit = 10;

    public Integer limit() {
        return limit;
    }

    public void clearForMaintenance() {
        limit = null;
    }
}
```

```java
public final class QuotaView {
    private QuotaView() {}

    public static int remaining(QuotaState state, int used) {
        Integer limit = state.limit();
        return limit - used; // Auto-unboxing có thể NPE khi limit null.
    }
}
```

Nếu trước đây `QuotaState.limit` luôn non-null rồi một thay đổi ở `clearForMaintenance()` cho phép gán null, nguy cơ có thể xuất hiện ở `QuotaView.remaining` mặc dù không đổi một dòng trong lớp này.

Mối phụ thuộc có thể mô tả:

```text
QuotaState.clearForMaintenance
    └── writes field limit
QuotaState.limit
    └── reads field limit
QuotaView.remaining
    └── calls limit(), then unboxes result
```

Phân tích cần theo dõi **write/read dependency**, alias và điều kiện gọi. Một đồ thị chỉ lưu “`QuotaView` có gọi `clearForMaintenance` trực tiếp không?” sẽ bỏ sót khả năng trạng thái được đổi ở nơi khác.

### 6.2. Điều kiện đường đi và giả định môi trường

Có đường lỗi khi một object `QuotaState` đã bị clear rồi được truyền vào `remaining`:

```java
QuotaState state = new QuotaState();
state.clearForMaintenance();
QuotaView.remaining(state, 3); // NPE khi unbox limit.
```

Trường hợp này không cần đa luồng: thay đổi xảy ra tuần tự trước lời gọi. Trong hệ thống đa luồng, cần thêm Java Memory Model, synchronization và quyền sở hữu trạng thái để kết luận về những interleaving khả thi.

### 6.3. Tại sao một phép gộp heap có thể làm phạm vi rộng hơn?

Nếu analyzer không phân biệt các instance `QuotaState` theo allocation site/context, nó có thể gộp trạng thái của nhiều object. Thay đổi ở một instance lúc đó có thể ảnh hưởng summary của nhiều caller hơn thực tế.

Đây là đánh đổi:

- **Phân tích thô:** ít nút và cạnh, chạy nhanh nhưng có thể lan truyền ảnh hưởng rộng và sinh false positive.
- **Phân tích chính xác hơn:** giữ object/context/field sensitivity, giảm phụ thuộc giả nhưng tốn bộ nhớ và CPU.

Tối ưu không chỉ là “quét càng ít càng tốt”; một mô hình chính xác hơn đôi khi **tiết kiệm lần tái phân tích** bằng cách giảm những phụ thuộc giả.

## 7. Thay đổi chữ ký, kiểu và các nguồn invalidation toàn cục

Một thay đổi trong code không phải lúc nào cũng chỉ ảnh hưởng đến callee và caller.

| Loại thay đổi | Phụ thuộc cần xem lại | Phạm vi có thể rộng |
| --- | --- | --- |
| **Thân method** | Summary giá trị trả về, side effect, exception, taint | Caller trực tiếp và gián tiếp |
| **Chữ ký API** | Type checking, call sites, overload resolution | Nhiều module phụ thuộc |
| **Thứ bậc lớp/interface** | Dynamic dispatch, type hierarchy, call graph | Tất cả call site virtual liên quan |
| **Field hoặc static state** | Heap read/write, alias, initializer | Những method dùng trạng thái đó |
| **Annotation/contract** | Nullness, taint source/sink, ownership, thread safety | Callers và rules dùng contract |
| **Rule/filter/profile** | Tập detector, mức ưu tiên, suppression | Có thể toàn bộ target |
| **Dependency/JAR version** | Bytecode callee, hierarchy, API contract | Toàn bộ các call sites phụ thuộc |
| **JDK/compiler/toolchain** | API, bytecode, library model, ngữ nghĩa được hỗ trợ | Nhiều module và target |
| **Generated source/annotation processor** | Class mới, chữ ký và semantics | Những phần dùng code sinh |
| **Entry point/framework configuration** | Call graph, reachability, security taint | Call graph liên quan hoặc toàn ứng dụng |

### 7.1. Ví dụ đổi generic/type signature

Giả sử một helper đổi từ trả `List<String>` sang `List<Object>`. Tác động có thể xuất hiện ở:

- Compiler type checking của caller.
- Cast và unchecked warnings ở điểm chuyển kiểu.
- Những rule yêu cầu phần tử non-null hoặc kiểu bất biến.
- Summary của các method xử lý collection.

Một hệ thống incremental chỉ cache theo tên method sẽ không đủ, vì **khả năng overload resolution, generic constraints và compiler-produced bytecode** có thể thay đổi.

### 7.2. Không thay source vẫn phải chạy lại analysis

Ví dụ không có tệp Java nào đổi, nhưng:

- Nâng phiên bản SpotBugs hoặc plugin detector.
- Bật rule resource leak trước đây tắt.
- Sửa mô hình của một API có thể trả null.
- Thay dependency bytecode từ JAR cũ sang JAR mới.
- Đổi source set/exclusion của CI.

Kết quả analysis cache cũ có thể **không hợp lệ** dù diff nguồn là rỗng. Vì vậy cache key phải gồm đủ thông tin về tool/rules/configuration/dependencies/targets, không chỉ hash của tệp Java.

## 8. Phân tích gia tăng: tránh tính lại nhưng phải bảo toàn phụ thuộc

Ý tưởng tổng quát của incremental analysis:

1. Tính và lưu các kết quả có thể dùng lại, ví dụ summary của method.
2. Ghi nhận node nào đã **phụ thuộc** vào kết quả đó.
3. Khi đầu vào đổi, đánh dấu node gốc là **dirty**.
4. Tính lại node dirty.
5. Nếu kết luận mới làm thay đổi thông tin được consumers sử dụng, **lan truyền dirty** đến consumers.
6. Tiếp tục cho đến khi không còn node nào cần tính lại hoặc tới điều kiện giới hạn được công bố.

### 8.1. Pseudocode worklist

```text
changedInputs := detectChanges(oldInputs, newInputs)
dirty := invalidateDependents(changedInputs, dependencyGraph)
worklist := schedule(dirty)

while worklist not empty:
    node := worklist.pop()
    oldResult := cache[node]
    newResult := analyze(node, currentInputs, currentDependencyResults)
    cache[node] := newResult

    if relevantInformationChanged(oldResult, newResult):
        for consumer in dependencyGraph.dependentsOf(node):
            worklist.add(consumer)

finish only when pending work is exhausted or report incomplete
```

Đây là **pseudocode giải thích**, không phải thuật toán đầy đủ có thể áp dụng trực tiếp. Trong hệ thống thật cần xử lý:

- Dependency mới hoặc bị xóa trong khi tái phân tích.
- Kết quả cache không còn hợp lệ trước khi được so sánh.
- Sự hội tụ của dataflow trong các chu trình.
- Worklist có thể chứa node trùng, thứ tự xử lý và ngữ nghĩa invalidation.
- Tài nguyên, timeout và kết quả *unknown/incomplete*.
- Những trường hợp cần tính lại toàn bộ khi cấu trúc đồ thị thay đổi lớn.

### 8.2. Một bất biến quan trọng

Với tập thuộc tính mà analyzer tuyên bố bao phủ, **mọi kết quả tái sử dụng phải chỉ phụ thuộc vào những đầu vào/summary vẫn hợp lệ**. Nếu một node vẫn dựa trên kết luận `RateRules.divisor∈{1,2}` sau thay đổi cho phép 0, cache đó đã lỗi thời dù không có lỗi kỹ thuật khi đọc file cache.

Lưu cache giúp tăng tốc **chỉ khi** chính sách invalidation đủ để tránh bỏ sót thay đổi ngữ nghĩa.

### 8.3. Phân tích toàn bộ và phân tích gia tăng

| Chế độ | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- |
| **Full analysis** | Tính lại theo toàn bộ target/rule/config đang dùng; thường làm mốc đối chiếu | Tốn thời gian, bộ nhớ; vẫn chịu giới hạn detector/mô hình |
| **Incremental analysis** | Tái sử dụng phần không bị ảnh hưởng; phản hồi nhanh hơn | Phụ thuộc vào tính đầy đủ của graph, cache key và invalidation |
| **Changed-files-only scan** | Đơn giản, có thể rất nhanh | Dễ bỏ sink ở file không đổi nếu không có lan truyền dependency |
| **Hybrid** | Incremental trên PR, full scan định kỳ hoặc khi đồ thị thay đổi lớn | Cần quản lý so sánh, scope và trạng thái hoàn tất rõ ràng |

**Full analysis không tự bảo đảm tìm ra mọi lỗi.** Nó chỉ giúp loại trừ một loại rủi ro của incremental: bỏ qua code bị ảnh hưởng do danh sách tái phân tích không đầy đủ.

## 9. Các chu trình: khi phụ thuộc lan truyền qua nhiều lượt

Call graph có thể có **đệ quy** hoặc các method gọi lẫn nhau. Khi ấy đồ thị không còn là một DAG đơn giản.

```java
public final class RecursionExample {
    private RecursionExample() {}

    public static int evenScore(int n) {
        if (n <= 0) {
            return 2;
        }
        return oddScore(n - 1);
    }

    public static int oddScore(int n) {
        if (n <= 0) {
            return 1;
        }
        return evenScore(n - 1);
    }
}
```

Hai method tạo một **strongly connected component (SCC)** trong call graph:

```text
evenScore -> oddScore -> evenScore
```

Để có summary ổn định, một phương pháp thường là lặp phân tích trong SCC cho đến **điểm bất động** (*fixed point*) theo miền trừu tượng đang dùng. Nếu thông tin trừu tượng có chuỗi tăng vô hạn, analyzer có thể cần widening hoặc giới hạn khác để bảo đảm kết thúc.

### 9.1. Vì sao một thay đổi bên trong SCC có thể lan xa?

Nếu base case của `oddScore` đổi từ `return 1` thành `return 0`, kết luận của `evenScore` cũng có thể đổi với một số `n`, và thay đổi quay trở lại `oddScore` qua đệ quy.

Do đó, không đủ để:

```text
analyze(oddScore) một lần
mark evenScore unchanged
stop
```

Một analyzer gia tăng cần xử lý **dependency vòng**, thường theo SCC/worklist. Sau khi summary trong SCC ổn định, ảnh hưởng có thể tiếp tục lan tới caller **ngoài** SCC.

### 9.2. Xóa cạnh đôi khi khó hơn thêm cạnh

Khi thêm một đường gọi mới, một over-approximation có thể mở rộng tập hành vi. Khi **xóa một lời gọi hoặc bỏ một implementation**, những trạng thái trừu tượng cũ có thể cần **thu hẹp**.

Không phải thuật toán incremental nào cũng hỗ trợ thu hẹp chính xác bằng cách “trừ bớt finding”. Có thể cần **tính lại một vùng, SCC hoặc toàn bộ graph**. Một cache giữ lại dữ liệu cũ sau khi xóa cạnh có thể tạo false positive kéo dài; một cache bỏ nhầm cạnh mới có thể tạo false negative.

## 10. Build graph và analysis graph: ví dụ nhiều module

Giả sử project có:

```text
platform/
  pricing/
    src/main/java/example/pricing/RateRules.java
  billing/
    src/main/java/example/billing/Billing.java
  checkout/
    src/main/java/example/checkout/CheckoutFacade.java
  auditing/
    src/main/java/example/auditing/AuditLogger.java
```

Quan hệ build:

```text
checkout depends on billing
billing depends on pricing
auditing independent in this example
```

Khi `RateRules.java` đổi phần thân, build system có thể chỉ biên dịch lại `pricing` hoặc có chiến lược tái biên dịch thêm các consumer. Nhưng nếu analyzer sử dụng summary của `RateRules.divisor`, nó phải xem lại `Billing.total` và tùy rule có thể cả `CheckoutFacade.preview`.

### 10.1. Vì sao chỉ chạy task ở module thay đổi có thể thiếu?

Đoạn code nguy hiểm:

```java
// Trong module billing, không có diff:
return amount / RateRules.divisor(tier);
```

Rule kiểm tra chia cho 0 có thể tạo finding ở **billing**, không phải pricing. Nếu CI chỉ quét bytecode của module pricing sau thay đổi, nó có thể bỏ qua sink ở billing.

Cách tiếp cận vững hơn:

1. Xác định consumer modules theo graph.
2. Xem lớp/method nào dựa vào semantics thay đổi.
3. Bảo đảm artifact và dependencies được dựng đúng revision.
4. Chạy analyzer trên targets chịu ảnh hưởng hoặc toàn bộ scope khi không thể chứng minh tập ảnh hưởng.
5. So sánh finding theo đúng phương pháp hiển thị/baseline của pipeline.

### 10.2. Thay đổi dependency version cũng là thay đổi đầu vào

Nếu source của `billing` giữ nguyên nhưng JAR `pricing` được thay bằng phiên bản mới có divisor trả 0, **không có changed Java file nào trong billing** mà đường lỗi vẫn xuất hiện.

Những phần cần đưa vào dấu vết tính hợp lệ của cache:

- Version/hash artifact phụ thuộc và API surface.
- Class hierarchy, bytecode method liên quan.
- External annotation/summary/library models.
- Các dependency graph edges analyzer đã dùng.

**Không được dùng “module không sửa source” làm bằng chứng module không bị ảnh hưởng.**

## 11. Một số giới hạn của phép suy luận ảnh hưởng

### 11.1. Reflection và dynamic loading

```java
Class<?> plugin = Class.forName(configuredClassName);
Object instance = plugin.getDeclaredConstructor().newInstance();
```

Đích gọi phụ thuộc chuỗi runtime. Một call graph chỉ dựa vào static call sites có thể không thấy các implementation được nạp qua reflection hoặc `ServiceLoader`.

Khi thêm plugin mới, các consumer có thể chịu tác động dù không có cạnh gọi tĩnh hiện rõ. Biện pháp có thể gồm model cho framework, khai báo entry points/implementations, quét thêm artifact hoặc full scan thích hợp.

### 11.2. Annotation processor và generated code

Một thay đổi ở annotation hoặc processor có thể sinh class/method khác mà người review không thấy trong source gốc. Đồ thị phụ thuộc phải tính đến **generated outputs và processor version**; chỉ hash các tệp source viết tay có thể không đủ.

### 11.3. Native code và dữ liệu ngoài

Native method, SQL schema, configuration hoặc external service có thể ảnh hưởng đường lỗi mà static analyzer không mô hình hóa đầy đủ. Phạm vi gia tăng do code graph xác định không tự bao phủ mọi thay đổi vận hành. Các trường hợp thiếu model nên được ghi là **unknown/incomplete**, không tự coi như an toàn.

### 11.4. Concurrency

Thay đổi một method ghi shared field có thể ảnh hưởng các reader method khác qua race hoặc thay đổi locking discipline. Một phân tích tuần tự chỉ nối caller/callee có thể bỏ sót những phụ thuộc xuyên thread. Cần xác định analyzer có mô hình **happens-before**, lock và escape analysis hay không.

## 12. Điều kiện để incremental analysis được coi là đáng tin

Phân tích gia tăng lý tưởng muốn kết quả cho các thuộc tính đã hỗ trợ **tương đương với việc chạy lại full analysis** trên cùng version/config/inputs. Ta có thể dùng mệnh đề thực hành:

```text
Given:
    cùng revision, class targets, dependencies, rule set, analyzer version,
    cùng ngân sách và phương pháp biểu diễn findings tương đương

Expected:
    incremental findings ≈ full-analysis findings
    trong phạm vi thuộc tính mà incremental analysis tuyên bố hỗ trợ
```

Dấu `≈` nhấn mạnh rằng công cụ thực tế có thể có nondeterminism, issue fingerprint hoặc chính sách lưu kết quả khác nhau; **mục tiêu kiểm chứng phải định nghĩa rõ thế nào là cùng finding**.

### 12.1. Một quy trình đối chiếu

1. Chọn baseline và thay đổi có khả năng tạo dependency lan truyền.
2. Chạy incremental analysis với cache bình thường.
3. Chạy một full analysis độc lập trên **cùng source snapshot và configuration**.
4. So sánh findings sau khi chuẩn hóa định danh class/method/rule và loại trừ thay đổi chỉ do định dạng/đường dẫn.
5. Kiểm tra chênh lệch: là lỗi invalidation, thay đổi độ sâu, baseline/filter hay khác biệt runtime?
6. Ghi trạng thái run: completed, partial, skipped, timeout, cached.
7. Tạo regression fixture cho trường hợp bỏ sót để lần sau kiểm thử lại.

**Không được suy kết quả full scan là sự thật tuyệt đối.** Nó là một **mốc tham chiếu hữu ích để kiểm tra tính nhất quán** của incremental mode; cả hai vẫn có thể bỏ sót lỗi do detector/mô hình giới hạn.

### 12.2. Ma trận minh họa kiểm tra tính đầy đủ

| Thay đổi đầu vào | Finding có thể xuất hiện ở đâu? | Incremental phải cân nhắc gì? |
| --- | --- | --- |
| Đổi thân `RateRules.divisor` | `Billing.total` | Dependency từ caller tới summary callee |
| Thêm `ZeroPolicy` | `PaymentService.calculate` | Dynamic dispatch/call graph expansion |
| Gán null vào `QuotaState.limit` | `QuotaView.remaining` | Read/write/alias dependency |
| Sửa nullable annotation | Những caller dereference return | Contract/model invalidation |
| Nâng dependency JAR | Method trong các module dùng API | Binary/method summary/hierarchy |
| Bật rule mới | Bất kỳ class thuộc rule scope | Rule-set dependency, có thể quét rộng |
| Đổi detector/plugin version | Nhiều classes và patterns | Cache versioning/global invalidation |
| Xóa một virtual target | Call sites và summaries liên quan | Thu hẹp call graph, recompute |
| Đổi framework configuration | Đích gọi runtime | Entry point/plugin reachability |

## 13. Test Java: tái hiện lỗi lan qua module không đổi

JUnit 5 cho case study `RateRules`, `Billing` và `CheckoutFacade`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import example.checkout.CheckoutFacade;
import org.junit.jupiter.api.Test;

class ChangeImpactTest {
    @Test
    void unchangedCallerNowCanFail() {
        assertThrows(ArithmeticException.class,
                () -> CheckoutFacade.preview(100, 2));
    }

    @Test
    void otherBranchStillWorks() {
        assertEquals(50, CheckoutFacade.preview(100, 1));
    }
}
```

Test trên giả định **phiên bản mới** của `RateRules.divisor` trả 0 với `tier>=2`. Nếu chạy lại với bản cũ, test đầu sẽ thất bại vì không có exception; điều đó giúp minh họa sự thay đổi semantics từ callee đến caller.

### 13.1. Một test để xác minh bản sửa

Nếu nghiệp vụ yêu cầu divisor luôn dương, sửa nguyên nhân ở `RateRules`:

```java
package example.pricing;

public final class RateRulesFixed {
    private RateRulesFixed() {}

    public static int divisor(int tier) {
        if (tier < 0) {
            throw new IllegalArgumentException("tier must be nonnegative");
        }
        return tier >= 2 ? 1 : 2;
    }
}
```

Đoạn này mô tả **một lựa chọn hợp đồng**: tier âm không hợp lệ. Nó không thể thay thế `RateRules` trong caller mà không đổi tên hoặc wiring; khi áp dụng bản sửa thực tế, cần sửa đúng implementation được dùng và kiểm tra toàn bộ đường gọi.

### 13.2. Unit test không thay thế kiểm tra analysis scope

Một test chạy qua `CheckoutFacade.preview` chứng minh đường exception cho đầu vào cụ thể. Nhưng để đánh giá incremental analyzer:

- `Billing.class` có phải analysis target của task không?
- Rule chia cho 0 có bật và có hỗ trợ kiểu summary này không?
- Dependency `RateRules.class` đã cập nhật chưa?
- Job hoàn tất hay đã timeout/skip?
- Finding có bị suppression hoặc baseline ẩn không?

**Không xuất hiện finding không chứng minh thuật toán incremental sai** nếu công cụ không tuyên bố hỗ trợ bug pattern liên phương thức đó. Nó có thể phản ánh detector giới hạn, khác với lỗi invalidation trên một thuộc tính đã được hỗ trợ.

## 14. Thực hành với Gradle và CI: tối ưu có kiểm soát

Trong project nhiều module, build system và analyzer thường có cơ chế incremental/cache riêng. Khi thiết kế pipeline, nên phân biệt:

| Tầng | Ví dụ | Bằng chứng cần giữ |
| --- | --- | --- |
| **Compile cache** | Java compilation up-to-date | Source set, compiler/toolchain, dependency ABI và outputs |
| **Analysis cache** | Summary/CFG/detector result được dùng lại | Input/summary hashes, graph dependencies, analyzer/rule/model versions |
| **CI change detection** | Chọn module để chạy tasks | Build + semantic dependencies, merge base, target revision |
| **Report baseline** | Chỉ chặn finding mới | Raw findings, suppressions, fingerprints và scope |

Một lệnh build minh họa, **chỉ dùng khi các task đã tồn tại**:

```powershell
./gradlew :pricing:classes :billing:classes :checkout:classes
```

Với plugin phân tích bytecode phù hợp, chạy các task của module dự kiến quét; tên task và cấu hình phải kiểm tra theo project. Không suy rằng việc compile lại `pricing` tự động đồng nghĩa analyzer đã xem lại `billing`.

### 14.1. Thiết kế hai tầng kiểm tra

Một phương án triển khai thường có:

- **PR nhanh:** quét các vùng ảnh hưởng do dependency graph xác định, có đối chiếu scope, quy tắc và cache.
- **Quét đầy đủ định kỳ hoặc khi thay đổi lớn:** chạy full analysis để làm mốc và tìm chênh lệch incremental.
- **Quy tắc fallback:** nếu graph thiếu, invalidation không chắc chắn, class hierarchy đổi lớn hoặc rule/model đổi, mở rộng scan thay vì tự cho qua.

Đây là **các lựa chọn thiết kế**, không phải bảo đảm sẵn có của mọi plugin Gradle/Maven/SpotBugs. Mỗi công cụ có giới hạn riêng và phải kiểm tra tài liệu version đang dùng.

### 14.2. Một CI quality gate chỉ có ý nghĩa trong scope đã xác minh

Các trạng thái cần tách:

```text
FULL_COMPLETED
INCREMENTAL_COMPLETED_WITH_VERIFIED_DEPENDENCIES
INCREMENTAL_INCOMPLETE_OR_UNKNOWN
SKIPPED_OR_NOT_ANALYZED
```

Đây là nhãn **gợi ý cho báo cáo nội bộ**, không phải chuẩn trạng thái chung của analyzer.

Nếu công cụ chỉ quét changed file nhưng không thấy finding:

> Không có finding trong tập changed files đã quét.

Đó **không tương đương**:

> Không có bug pattern mới trong toàn bộ chương trình bị ảnh hưởng.

Muốn dùng tuyên bố thứ hai phải có cơ chế lan truyền phụ thuộc đủ mạnh cho phạm vi thuộc tính đã xác định.

## 15. Đo hiệu quả tối ưu mà không đánh đổi khả năng phát hiện

Một cách đo chỉ đếm thời gian CI là chưa đủ. Nên theo dõi:

| Chỉ số | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| **Thời gian wall-clock** | Tốc độ phản hồi | Quét ít code hơn đương nhiên nhanh nhưng có thể bỏ sót |
| **Số node phân tích lại** | Hiệu quả invalidation | Ít node không đồng nghĩa đúng |
| **Cache hit rate** | Mức tái sử dụng | Hit rate cao có thể do cache key thiếu dependency |
| **Chênh lệch incremental/full findings** | Tín hiệu về tính nhất quán | Cần chuẩn hóa fingerprint và xác minh scope |
| **Số runs incomplete/timeout** | Mức độ thiếu kết luận | Report rỗng khi timeout không phải an toàn |
| **Tỷ lệ findings có phản ví dụ** | Hỗ trợ đánh giá usefulness | Phụ thuộc chi phí triage và loại rule |
| **Số suppressions mới** | Nợ cảnh báo | Không dùng suppression để “tối ưu” thời gian review |

### 15.1. Reachability của đồ thị không phải chi phí phân tích toàn bộ

Nếu đồ thị dependency có `V` nút và `E` cạnh, **một phép duyệt reachability cơ bản** để tìm tập node liên quan có thể thực hiện trong `O(V+E)`. Nhưng đây **không phải** độ phức tạp của static analysis nói chung.

Tính summary, points-to, symbolic path, solver và SCC fixed point có thể tốn hơn nhiều; số trạng thái/đường đi còn có thể tăng theo hàm mũ trong tình huống xấu. Thế nên tiết kiệm thời gian phụ thuộc cả **phạm vi được quét lại** và **độ khó của từng node**.

### 15.2. Tránh tối ưu sai mục tiêu

Những tối ưu đáng nghi:

- Tắt detector gây chậm nhưng vẫn tuyên bố giữ nguyên mức bao phủ.
- Bỏ classpath dependencies để load nhanh nhưng khiến summaries sai.
- Giữ kết quả cache dù rule hoặc bytecode đã thay đổi.
- Chỉ quét file mới sửa và bỏ caller không đổi.
- Cắt bớt đường analysis khi quá ngân sách nhưng xuất trạng thái “safe”.

Nếu cần hy sinh độ sâu/phạm vi để đáp ứng thời gian, phải **công bố giới hạn** và giữ trạng thái incomplete/unknown khi không đủ bằng chứng.

## 16. Triage khi một finding xuất hiện xa tệp vừa sửa

Giả sử PR chỉ sửa `RateRules.divisor`, nhưng CI báo `Possible division by zero` ở `Billing.total`.

Quy trình đọc kết quả:

1. **Xác nhận tệp/caller** chứa sink chia cho 0, dù không có diff ở caller.
2. **Truy ngược giá trị mẫu số** qua lời gọi `RateRules.divisor`.
3. **Đối chiếu summary cũ/mới** và điều kiện `tier>=2`.
4. **Xác minh runtime witness** `tier=2` và amount tùy ý.
5. **Xem phạm vi CI**: đã phân tích `Billing.class` chưa, rule có bật và run hoàn tất không?
6. **Phân loại finding**: lỗi thật do thay đổi semantics hay trạng thái giả do analyzer gộp sai?
7. **Sửa theo hợp đồng**: divisor không được 0, hoặc caller phải xử lý zero theo nghiệp vụ.
8. **Bổ sung regression test** để nhánh mới được kiểm tra.
9. **Kiểm tra lại**: đầy đủ artifact, suppressions và phiên bản tool.
10. **Ghi nhận nguyên nhân lan truyền** để cải thiện quy tắc chọn vùng scan lần sau.

Nếu finding lại xuất hiện ở `Auditing` vốn được coi độc lập, cần điều tra hidden dependency như shared config hoặc static state, không lập tức khẳng định analyzer bị lỗi.

### 16.1. Mẫu phiếu review một thay đổi có ảnh hưởng lan truyền

```text
Change revision:
Changed source/class/method:
Old contract / summary:
New contract / summary:
Direct consumers:
Transitive consumers:
Dynamic dispatch / heap / config dependencies:
Rule IDs potentially affected:
Analysis targets selected:
Cache invalidation evidence:
Incremental run status:
Full comparison (if performed):
New or removed findings:
Concrete witness / counterproof:
Uncertain or unmodeled dependencies:
CI decision and regression tests:
```

Phiếu này hữu ích khi hai lần quét cùng commit cho số finding khác nhau do một lượt dùng cache còn lượt kia làm full analysis.

## 17. Những nhầm lẫn thường gặp

| Nhận định | Vì sao không đúng? | Cách nghĩ chính xác hơn |
| --- | --- | --- |
| “Một tệp đổi thì chỉ quét tệp đó.” | Caller/field readers có thể bị ảnh hưởng | Tìm phụ thuộc ngữ nghĩa xuyên file/module |
| “Method giữ nguyên chữ ký nên caller an toàn.” | Return range/exception/side effects có thể đổi | So sánh summary và thuộc tính rule dùng |
| “Dependency chỉ là call graph.” | Field, alias, annotation, hierarchy và config cũng quan trọng | Dùng dependency graph giàu ngữ nghĩa |
| “Có JAR trên classpath nghĩa nó được quét.” | Auxiliary classpath khác analysis target | Xác minh class/method targets |
| “Mọi caller phải quét lại vô điều kiện.” | Summary liên quan có thể không đổi | Lan truyền có điều kiện và chứng minh dừng |
| “Đồ thị SCC chỉ là vấn đề compile.” | Recursive summaries cần fixed point | Xử lý vòng phụ thuộc và cập nhật nhiều lượt |
| “Xóa một call edge chỉ cần xóa một finding.” | Invariant hoặc summary có thể phải thu hẹp/tính lại | Invalidate và recompute vùng chịu ảnh hưởng |
| “Không đổi source nên cache hợp lệ.” | Rule, JDK, dependencies, model có thể đổi | Cache key phải theo mọi input liên quan |
| “Incremental nhanh hơn nên tốt hơn.” | Có thể nhanh vì bỏ sót vùng ảnh hưởng | Đối chiếu full analysis và trạng thái run |
| “Full scan không có finding nghĩa không có lỗi.” | Detector và model vẫn có giới hạn | Kết luận gắn với rule/scope/version |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao sửa `RateRules.divisor` có thể gây lỗi trong `Billing.total` dù `Billing.java` không đổi?

**Đáp án:** Caller phụ thuộc **giá trị trả về** của callee. Bản mới có thể trả 0 với `tier>=2`, nên phép chia ở caller có thể ném `ArithmeticException`.

**Câu 2.** Trong đồ thị caller → callee, tìm caller bị ảnh hưởng đi theo chiều nào?

**Đáp án:** Thường đi **ngược chiều cạnh gọi**, từ callee sang những caller trực tiếp rồi tới caller gián tiếp, tùy summary và rule.

**Câu 3.** Chữ ký `(int) → int` không đổi có bảo đảm summary của method không đổi không?

**Đáp án:** Không. Miền trả về, điều kiện theo tham số, exceptions, side effects hoặc taint có thể thay đổi dù kiểu không đổi.

**Câu 4.** Nếu summary nullness không đổi nhưng miền số học đổi, rule chia cho 0 có thể cần quét lại không?

**Đáp án:** Có. Invalidation cần xem những **thuộc tính mà rule sử dụng**; không thể suy từ mỗi nullness summary.

**Câu 5.** Vì sao thêm một implementation mới của interface có thể ảnh hưởng class caller không sửa?

**Đáp án:** Tập đích dynamic dispatch có thể mở rộng; một implementation mới có thể trả giá trị khác hoặc có side effect mới, làm thay đổi kết luận ở call site.

**Câu 6.** Hai method không gọi nhau trực tiếp có thể phụ thuộc nhau không?

**Đáp án:** Có. Chúng có thể ghi và đọc cùng field, object qua alias, shared state hoặc phụ thuộc configuration/model chung.

**Câu 7.** Khi nào có thể dừng lan truyền ảnh hưởng ở một caller?

**Đáp án:** Khi phân tích và dependency model đủ mạnh để chứng minh summary/kết luận liên quan của caller vẫn hợp lệ, không có dependency khác bị thay.

**Câu 8.** SCC là gì và nó quan trọng tại sao?

**Đáp án:** SCC là thành phần liên thông mạnh của đồ thị, trong đó các node có đường tới nhau. Với lời gọi đệ quy, summary có thể cần được tính lặp cho đến fixed point.

**Câu 9.** Vì sao đổi plugin detector hoặc rule set có thể khiến cache invalid dù không đổi tệp Java?

**Đáp án:** Bộ luật và thuật toán phân tích là **đầu vào** của kết quả; cache chỉ có giá trị khi những đầu vào liên quan không thay đổi.

**Câu 10.** Một full scan có luôn là chứng minh chương trình an toàn không?

**Đáp án:** Không. Nó chỉ phân tích toàn bộ **target được cấu hình** theo các rule, model và ngân sách cụ thể, vẫn có thể false positive/false negative.

**Câu 11.** Vì sao chỉ so sánh số lượng findings của incremental và full scan chưa đủ?

**Đáp án:** Hai report có thể cùng tổng số nhưng chứa **finding khác nhau**. Cần so sánh pattern ID, class/method/location, fingerprint và scope sau chuẩn hóa.

**Câu 12.** Khi thay dependency JAR mà source caller không đổi, có cần xem lại summary của caller không?

**Đáp án:** Có thể cần, vì semantics hoặc class hierarchy của callee có thể khác; xác minh artifact, call targets và phụ thuộc liên quan.

**Câu 13.** Nếu một node không được phân tích vì timeout, có thể dùng cache cũ và khẳng định an toàn không?

**Đáp án:** Không, trừ khi chứng minh cache đó vẫn hợp lệ cho **tất cả** input phụ thuộc. Nếu không, trạng thái đúng là incomplete/unknown trong phạm vi chưa xét.

**Câu 14.** Khi đo hiệu năng của incremental analysis, tại sao cache hit rate cao chưa đủ?

**Đáp án:** Cache có thể đang tái sử dụng kết quả **lỗi thời**. Phải đo cả tính nhất quán với full scan, trạng thái run và finding coverage.

**Câu 15.** Một PR sửa một dòng trong thư viện chung có nên mặc định quét mỗi module thư viện không?

**Đáp án:** Không. Cần xem các consumer trực tiếp/gián tiếp, ngữ nghĩa và rule phụ thuộc. Nếu không thể xác minh graph đầy đủ, mở rộng phạm vi quét thay vì giả định an toàn.

## Ghi nhớ

- **Diff file nhỏ không đồng nghĩa vùng ảnh hưởng nhỏ**: thay đổi ở callee, field, interface, annotation hay dependency có thể tạo finding tại code không đổi.
- **Build dependency và analysis dependency khác nhau**: bytecode caller không phải biên dịch lại nhưng kết luận phân tích tại caller có thể đã lỗi thời.
- **Summary, call graph, heap/alias và rule/model inputs** là cơ sở để lan truyền invalidation đúng phạm vi.
- **Incremental analysis cần worklist, xử lý SCC và cache key đầy đủ**; nếu thiếu bằng chứng, ưu tiên tính lại vùng rộng hơn và báo rõ incomplete.
- Trong **IDE, build và CI**, xác minh targets/rules, so sánh incremental với full scan khi cần và lưu phản ví dụ, để tối ưu thời gian **không trở thành nguyên nhân bỏ sót lỗi**.
