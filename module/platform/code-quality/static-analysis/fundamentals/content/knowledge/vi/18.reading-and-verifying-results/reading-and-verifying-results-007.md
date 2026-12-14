# Tạo ví dụ tái hiện tối thiểu và bổ sung ca kiểm thử

## 1. Từ một cảnh báo trên dashboard tới bằng chứng có thể kiểm tra

Một static analyzer báo:

```text
Rule: possible null dereference
Location: OrderService.java:143
Path: HTTP handler → order service → normalize → length()
```

Nhà phát triển mở dòng 143 nhưng thấy hàng loạt controller, lớp dependency injection, repository và nhánh điều kiện. Câu hỏi quan trọng chưa phải “tắt warning này thế nào?”, mà là:

1. **Cảnh báo có thực sự xuất hiện** khi chạy lại công cụ với cùng mã, cùng cấu hình và dependencies không?
2. **Lỗi runtime có thật không**, hay công cụ đang gộp những đường thực thi bất khả thi?
3. Đoạn mã và đầu vào **nhỏ nhất vẫn giữ đúng bản chất** của vấn đề là gì?
4. Sau khi sửa, có **test hồi quy** để lỗi không quay lại không?
5. Nếu kết luận false positive, có bằng chứng đủ mạnh để ghi nhận, cấu hình rule hoặc suppression với phạm vi nhỏ không?

Trong chương **Đọc và xác minh kết quả** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, đây là bước biến đầu ra phân tích tĩnh mã nguồn/bytecode Java thành một **phát hiện có thể tái lập, giải thích và hành động**. Học phần bao gồm luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, cách nhận diện false positive cũng như tích hợp công cụ vào IDE, build và CI. Bài học tập trung vào **tạo ví dụ tái hiện tối thiểu (minimal reproducible example — MRE)** và **bổ sung ca kiểm thử (regression tests)** cho những cảnh báo đó.

### Mục tiêu sau bài học

Người học cần:

- Phân biệt **tái hiện cảnh báo** với **tái hiện hành vi sai của Java/JVM** và với **chứng minh lỗi/false positive**.
- Thu thập đủ thông tin để người khác tái hiện cùng kết quả: commit, JDK, dependency, rule ID, analyzer version, classpath, cấu hình và input.
- Rút gọn chương trình bằng cách giữ **đường gọi, điều kiện nhánh, alias, heap effects và giả định thư viện** quan trọng, loại bỏ phần không liên quan.
- Viết test mô tả hành vi **trước sửa**, test hồi quy **sau sửa** và ca đối chứng an toàn.
- Kiểm tra các biên: `null`, rỗng, overflow, ngoại lệ, alias, tài nguyên, luồng dữ liệu không tin cậy và concurrency.
- Trình bày bằng chứng cùng giới hạn, không suy diễn “test chạy qua” thành “đã chứng minh toàn bộ chương trình an toàn”.

## 2. Ba loại “tái hiện” phải tách riêng

| Loại | Câu hỏi | Bằng chứng tối thiểu | Hạn chế |
| --- | --- | --- | --- |
| **Tái hiện cảnh báo (finding reproduction)** | Có nhận lại cùng cảnh báo từ analyzer không? | Mã tối thiểu, build/rule config, output có rule ID và vị trí | Công cụ có thể cảnh báo thừa hoặc bỏ sót lỗi thật |
| **Tái hiện lỗi runtime (behavior reproduction)** | Có đầu vào/đường chạy khiến JVM thể hiện hành vi sai không? | Input, command/test, exception hoặc kết quả quan sát được | Một lỗi có thể khó kích hoạt hoặc không thuộc loại quan sát trực tiếp |
| **Tái hiện cơ sở kết luận (reasoning reproduction)** | Tại sao một đường nguy hiểm khả thi/bất khả thi theo ngữ nghĩa? | CFG/path condition, contracts, alias, call targets, assumption | Lập luận phụ thuộc mô hình/giả định đúng |

Một test `assertThrows(NullPointerException.class, ...)` có thể chứng minh **một input cụ thể** thực sự gây NPE. Nó không chứng minh **mọi input đều gây NPE**. Ngược lại, việc không tạo được NPE trong vài test **không chứng minh** cảnh báo là false positive.

### Hai kịch bản đối lập

**Kịch bản A — True positive**

```java
static int labelLength(String label) {
    return label.trim().length();
}
```

Với `label == null`, `trim()` ném `NullPointerException`. Nếu caller có thể truyền `null` thì cảnh báo tương ứng có đường tái hiện rõ ràng.

**Kịch bản B — Cảnh báo có thể là false positive**

```java
static int safeLength(String label) {
    if (label == null) {
        return 0;
    }
    return label.trim().length();
}
```

Trên mọi đường bình thường đi tới `label.trim()` trong đoạn này, `label != null`. Một analyzer bỏ mất điều kiện nhánh có thể báo possible NPE. Để kết luận false positive, cần kiểm tra đoạn rút gọn **giữ nguyên đường dữ liệu** và không còn lối khác khiến tham chiếu thành null; trong chương trình có đa luồng/heap shared, lập luận có thể phải phức tạp hơn.

## 3. Một MRE tốt phải “tối thiểu” theo nghĩa nào?

**MRE** là một đơn vị mã và cấu hình đủ nhỏ để người khác chạy lại **đúng hiện tượng cần điều tra**, không cần toàn bộ dự án và dữ liệu production. Tối thiểu không đồng nghĩa:

- Chỉ còn một dòng mã nhưng không biên dịch được.
- Xóa luôn lời gọi/branch gây nguy cơ.
- Thay dependency thực bằng stub có ngữ nghĩa khác.
- Bỏ classpath/analyzer rule rồi tuyên bố “cảnh báo biến mất”.
- Chỉ gửi ảnh dashboard mà không có cách tái chạy.

Một MRE có ít nhất **bốn đặc tính**:

| Tiêu chí | Diễn giải |
| --- | --- |
| **Reproducible (tái lập)** | Có thể thực thi/scan với input và môi trường xác định |
| **Representative (đại diện)** | Giữ điều kiện/quan hệ gây hiện tượng, không đổi bản chất bug |
| **Small (gọn)** | Bỏ chi tiết không quyết định hiện tượng |
| **Explainable (giải thích được)** | Có expected/actual, đường đi, nguyên nhân giả định |

Nếu một vấn đề chỉ xuất hiện dưới class loader, driver hoặc interceptor cụ thể, **giữ dependency đó** có thể là điều kiện bắt buộc; MRE lúc ấy nhỏ nhất về **số thành phần cần thiết**, chứ không nhất thiết là một file Java.

## 4. Trước khi rút gọn: đóng băng hiện trạng

Việc rút gọn mà chưa ghi lại hiện trạng khiến người review không biết cảnh báo thay đổi vì **mã**, **cấu hình** hay **công cụ**. Trước tiên, lập một hồ sơ:

```text
Finding:
  Tool / version:
  Rule ID / checker:
  Severity / message:
  File / method / line:
  Commit / branch:

Build:
  JDK / javac / bytecode target:
  Maven or Gradle version:
  Classpath / module path:
  Dependency versions:
  Source set / generated sources:
  Analyzer flags / exclusions / timeout:

Observed:
  Exact reproduction command:
  Expected result:
  Actual result:
  Trace / log / counterexample:
  Inputs and runtime assumptions:
```

**Không ghi bí mật vào MRE**: API key, token, password, thông tin khách hàng, URL nội bộ nhạy cảm hoặc dữ liệu cá nhân. Thay bằng dữ liệu giả có **cấu trúc/thuộc tính gây lỗi tương đương**, và nêu điều kiện cần thiết mà không công bố nội dung nhạy cảm.

### Nên lưu ba mốc kết quả

1. **Baseline trước khi rút gọn:** finding xuất hiện trên mã ban đầu ở commit nào?
2. **MRE sau khi rút gọn:** hiện tượng vẫn xuất hiện không, theo cách quan sát nào?
3. **Sau sửa:** cùng input và kiểm thử, kết quả đổi đúng hướng không?

Nếu các mốc chạy với **JDK, rule set hoặc dependency khác nhau**, không thể quy mọi thay đổi kết quả cho phần mã được sửa.

## 5. Từ cảnh báo tới “điều kiện kích hoạt”

Một cảnh báo không đơn thuần nằm ở dòng có phép toán; nó thường cần một **điều kiện đường đi**.

Ví dụ:

```java
static int total(String text, boolean enabled) {
    if (!enabled) {
        return 0;
    }
    return text.length();
}
```

Để NPE xảy ra tại `text.length()` cần:

```text
PC_error =
    enabled == true
    ∧ text == null
```

Chỉ dùng input `text = null` chưa đủ nếu `enabled = false`. Đây là lý do MRE phải lưu **điều kiện nhánh** cùng dữ liệu liên quan.

### Mẫu từ một trace liên thủ tục

```text
main:
  raw = null
  enabled = true
          |
          v
OrderHandler.handle(raw, enabled)
          |
          v
OrderService.total(raw, enabled)
          |
          v
enabled ? text.length() : 0
          |
          v
NullPointerException
```

Khi rút gọn, có thể bỏ lớp handler nếu nó **chỉ chuyển tiếp tham số** và bug không phụ thuộc annotation/framework; nhưng phải giữ lời gọi tương đương truyền đúng `raw` và `enabled`. Nếu vấn đề là chính annotation request binding không chạy, **không được bỏ handler**.

## 6. Sơ đồ quy trình từ finding đến regression test

```text
                  Cảnh báo ban đầu
                          |
                          v
             Ghi commit + tool + rule
                          |
                          v
              Tái hiện cảnh báo gốc
                          |
                 Có tái hiện được?
                    /          \
                  Có           Không
                  |              |
                  v              v
          Xác định đường đi   Kiểm tra khác biệt
          và giả định        JDK/classpath/scope
                  |              |
                  v              |
           Rút gọn có kiểm tra <--+
                  |
                  v
         MRE vẫn giữ hiện tượng?
                    /       \
                  Có        Không
                  |           |
                  v           v
         Test/lập luận      Hoàn tác bước
         phân loại lỗi     rút gọn gần nhất
                  |
                  v
         Fix code/contract/model
                  |
                  v
       Positive + negative regression tests
                  |
                  v
       Chạy lại analyzer với scope thống nhất
                  |
                  v
        Báo cáo kết luận và giới hạn
```

Một MRE có thể kết thúc với kết luận **“needs investigation”** nếu thiếu code thư viện, input runtime hoặc công cụ chưa hoàn thành quét. Không được ép mọi finding thành true/false positive chỉ để “đóng ticket”.

## 7. Rút gọn thủ công: đi từ sink ngược về source

Quy tắc thực dụng: **tìm thao tác nguy hiểm (sink) trước**, rồi lần ngược các giá trị và điều kiện có thể làm thao tác đó nguy hiểm.

Ví dụ:

```java
static int calculate(String text, boolean active, int unused) {
    String title = "Order";
    int counter = 100;
    if (active) {
        counter++;
    }
    String normalized = text == null ? null : text.trim();
    if (active) {
        return normalized.length() + 1;
    }
    System.out.println(title + counter);
    return 0;
}
```

Đối với NPE ở `normalized.length()`, các yếu tố quan trọng là:

- `text` có thể null.
- `normalized` giữ null khi `text` null.
- Nhánh `active` quyết định có tới dereference không.
- Phép `+ 1` xảy ra **sau** `length()`, không phải nguyên nhân NPE.

Một MRE giữ cùng hiện tượng:

```java
static int repro(String text, boolean active) {
    String normalized = text == null ? null : text.trim();
    if (active) {
        return normalized.length();
    }
    return 0;
}
```

Đầu vào `repro(null, true)` vẫn ném NPE. Có thể tiếp tục rút thành `return text.length()` nếu mục tiêu chỉ là kiểm tra quy tắc **dereference null nói chung**. Nhưng nếu finding ban đầu liên quan **analyzer bỏ mất null qua phép gán điều kiện**, bản rút quá mức đó **không còn kiểm tra đúng hạn chế cần điều tra**. Mục tiêu cụ thể quyết định mức “tối thiểu”.

### Bảng “giữ hoặc bỏ”

| Thành phần | Giữ khi nào? | Có thể bỏ khi nào? |
| --- | --- | --- |
| Caller/controller | Khi có binding/validation/context quan trọng | Khi chỉ forwarding dữ liệu |
| Nhánh `if` | Khi thay đổi reachability của sink | Khi chứng minh không liên quan |
| Helper method | Khi interprocedural analysis là trọng tâm | Khi chỉ đổi tên/không ảnh hưởng hành vi |
| Object alias | Khi lỗi phụ thuộc heap hoặc shared reference | Khi đối tượng không tham gia hiện tượng |
| Dependency/JAR | Khi API contract/implementation ảnh hưởng finding | Khi chỉ là mã không liên quan và bản thay thế giữ semantics |
| Log, metrics, UI | Khi là một phần side effect/đồng bộ quan trọng | Khi không đổi đường, giá trị và scheduler |
| Build config | Khi compiler/analyzer cần để tái hiện | Chỉ bỏ khi xác minh output còn tương đương |

## 8. Delta debugging: rút gọn từng nhóm mà không làm mất hiện tượng

**Delta debugging** là kỹ thuật tự động hoặc bán tự động loại bỏ các phần đầu vào/chương trình và kiểm tra một **oracle**: hiện tượng còn xuất hiện không?

Ý tưởng:

```text
input: candidate (file/mã/test/config)

while còn có thể giản lược:
    chia candidate thành các phần
    thử bỏ từng phần hoặc nhóm phần
    nếu candidate mới vẫn hợp lệ và oracle còn true:
        chấp nhận bản rút gọn
    nếu không:
        giữ lại phần đó, thử nhóm nhỏ hơn

return candidate nhỏ hơn nhưng giữ hiện tượng
```

**Oracle** là hàm quyết định candidate còn đạt điều kiện tái hiện không. Ví dụ:

```text
oracle(candidate) =
    compiles(candidate)
    AND analyzer_reports(rule R, target condition)
```

hoặc:

```text
oracle(candidate) =
    compiles(candidate)
    AND runtime_test_throws_expected_exception(candidate)
```

Hai oracle **không tương đương**. Một chương trình có thể gây NPE thực tế nhưng analyzer không phát warning; hoặc analyzer phát warning trên đường không thể xảy ra.

### Những bẫy khi làm delta debugging

1. **Không kiểm tra biên dịch:** bản mã thiếu phương thức, oracle thất bại chỉ vì lỗi syntax.
2. **Chỉ so số lượng warning:** warning mới ở dòng khác bị nhầm với finding cũ.
3. **Không cố định cấu hình:** một nhánh xóa dependency làm rule không chạy, tưởng đã loại bug.
4. **Không xử lý nondeterminism:** cảnh báo/concurrency test xuất hiện không đều, oracle không ổn định.
5. **Xóa quá sâu:** bản mã còn một NPE nhưng không còn call chain/alias quan trọng của lỗi ban đầu.

Vì vậy oracle tốt thường kiểm tra **rule ID, loại sink, giá trị input/exception, sự tồn tại của những bước dữ liệu cốt lõi**, chứ không chỉ một dòng text trùng khớp.

## 9. Static slicing: chỉ giữ những lệnh có liên hệ tới lỗi

**Program slicing** tìm các lệnh có thể ảnh hưởng tới một điểm quan sát (*slicing criterion*). Với nullness, tiêu chí có thể là giá trị receiver tại dereference. Với taint, là argument tại sink. Với race, là các đọc/ghi cùng vùng nhớ.

Ví dụ:

```java
static int process(String input, int discount) {
    int auditVersion = 3;
    String normalized = input == null ? null : input.strip();
    int effectiveDiscount = Math.max(0, discount);
    System.out.println("audit=" + auditVersion);
    return normalized.length() + effectiveDiscount;
}
```

Slicing theo **khả năng NPE ở `normalized.length()`** cần `input` và phép gán `normalized`; `discount`/`auditVersion` có thể không quyết định tính nullness. Nhưng nếu mục tiêu là **chính xác output khi không lỗi**, `effectiveDiscount` vẫn liên quan. Tiêu chí slicing phải phù hợp với mục tiêu xác minh.

### Backward slice và forward slice

- **Backward slice:** những lệnh có thể ảnh hưởng giá trị/điều kiện tại sink. Dùng khi truy nguồn NPE, SQL argument hoặc giá trị array index.
- **Forward slice:** những lệnh có thể bị ảnh hưởng bởi một input/source. Dùng khi truy HTTP parameter qua helper, collection, cache và repository.

Trong chương trình Java, việc slicing đúng cần để ý:

- **Data dependence:** phép gán, return value, parameter passing.
- **Control dependence:** nhánh nào quyết định sink có được thực thi.
- **Heap dependence:** object fields, arrays, mutable collections.
- **Interprocedural dependence:** caller/callee, dynamic dispatch.
- **Exceptional dependence:** exception edges và `finally`.

Một slicing đơn giản chỉ trên local variables thường chưa đủ cho lỗi alias và resource lifecycle.

## 10. Java lab chạy độc lập: giữ một NPE thật, một đường an toàn và một alias

Tạo file `MinimalReproLab.java`. Mã bên dưới **cố ý chứa một hàm có lỗi** để dùng trong ví dụ, cùng cách sửa an toàn riêng biệt:

```java
public final class MinimalReproLab {
    private MinimalReproLab() {}

    static String normalize(String raw) {
        return raw == null ? null : raw.trim();
    }

    // Cố ý lỗi khi raw == null.
    static int unsafeLength(String raw) {
        return normalize(raw).length();
    }

    // Bản sửa đề xuất cho hợp đồng "null được xem là chuỗi rỗng".
    static int safeLength(String raw) {
        String value = normalize(raw);
        return value == null ? 0 : value.length();
    }

    static final class Box {
        String value;

        Box(String value) {
            this.value = value;
        }
    }

    static void clear(Box box) {
        box.value = null;
    }

    // Lỗi tiềm ẩn do hai reference alias cùng một Box.
    static boolean aliasExample() {
        Box first = new Box("initial");
        Box second = first;
        clear(second);
        return first.value == null;
    }

    static int wrappedIncrement() {
        return Integer.MAX_VALUE + 1;
    }

    public static void main(String[] args) {
        System.out.println(safeLength(" abc ")); // 3
        System.out.println(safeLength(null));    // 0

        try {
            unsafeLength(null);
        } catch (NullPointerException ex) {
            System.out.println("NPE reproduced");
        }

        System.out.println(aliasExample());      // true
        System.out.println(wrappedIncrement());  // -2147483648
    }
}
```

Chạy trên JDK hỗ trợ cú pháp cơ bản của chương trình:

```bash
javac MinimalReproLab.java
java MinimalReproLab
```

Đầu ra dự kiến:

```text
3
0
NPE reproduced
true
-2147483648
```

**Vì sao lab này hữu ích?**

1. `unsafeLength(null)` cho một **runtime counterexample rõ ràng** với NPE.
2. `safeLength(null)` là **đường đối chứng** cho hợp đồng muốn chấp nhận null.
3. `aliasExample()` chứng minh việc sửa object qua alias có thể ảnh hưởng đọc ở alias khác.
4. `wrappedIncrement()` nhắc rằng kết luận số học phải mô hình `int` Java, không dùng số nguyên toán học vô hạn.

Không tự khẳng định bất kỳ analyzer cụ thể nào chắc chắn phát warning cho cả bốn trường hợp: detector, rule, phạm vi và cấu hình khác nhau. Với một rule nullness, MRE nhỏ nhất có thể chỉ cần `normalize`, `unsafeLength` và một caller; các method còn lại là **tình huống tập luyện độc lập**.

## 11. Từ test phát hiện lỗi tới test hồi quy theo chu trình red–green

Giả sử yêu cầu nghiệp vụ là: “Nếu input null, độ dài trả về bằng 0.” Code hiện tại:

```java
static int unsafeLength(String raw) {
    return normalize(raw).length();
}
```

Một regression test mong muốn **phải thất bại trước sửa**:

```java
@Test
void nullInputHasZeroLength() {
    assertEquals(0, MinimalReproLab.unsafeLength(null));
}
```

Lúc này nó thất bại vì NPE, làm bằng chứng rằng implementation **không thỏa contract**. Sau đó sửa phương thức:

```java
static int unsafeLength(String raw) {
    String normalized = normalize(raw);
    return normalized == null ? 0 : normalized.length();
}
```

Giữ tên `unsafeLength` trong ví dụ chỉ để minh họa bản diff; trong code production nên đổi tên thành `lengthOrZero` hoặc tên phản ánh hành vi đã sửa.

### Red–green–refactor

| Giai đoạn | Việc làm | Kết quả mong đợi |
| --- | --- | --- |
| **Red** | Viết test theo contract trên code lỗi | Test fail vì NPE |
| **Green** | Sửa null-handling theo contract | Test pass |
| **Refactor** | Đặt tên, giảm lặp, làm rõ contract | Test vẫn pass |
| **Static re-scan** | Chạy lại rule với cấu hình đã chốt | Finding tại đường đã sửa biến mất hoặc được giải thích |

Một test thay thế chỉ viết:

```java
assertThrows(NullPointerException.class,
    () -> MinimalReproLab.unsafeLength(null));
```

có thể hữu ích để **ghi nhận hành vi lỗi trước sửa**, nhưng nếu giữ lâu dài như “test mong muốn”, nó lại **bảo vệ bug** khỏi bị sửa. Chỉ dùng `assertThrows` như contract regression nếu ngoại lệ thực sự là **hành vi được thiết kế** cho input không hợp lệ.

## 12. Bộ kiểm thử JUnit Jupiter minh họa

Các ví dụ dưới dùng **JUnit Jupiter (JUnit 5 API)**. Cần có dependency và test runner của dự án; đây là mẫu test Java riêng, không phải một phần của file `MinimalReproLab.java`.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class MinimalReproLabTest {
    @Test
    void nullInputIsAcceptedBySafeMethod() {
        assertEquals(0, MinimalReproLab.safeLength(null));
    }

    @Test
    void normalInputReturnsTrimmedLength() {
        assertEquals(3, MinimalReproLab.safeLength(" abc "));
    }

    @Test
    void emptyAndWhitespaceInputProduceZero() {
        assertEquals(0, MinimalReproLab.safeLength(""));
        assertEquals(0, MinimalReproLab.safeLength("   "));
    }

    @Test
    void badMethodHasRuntimeCounterexample() {
        assertThrows(NullPointerException.class,
            () -> MinimalReproLab.unsafeLength(null));
    }

    @Test
    void mutationThroughAliasIsVisible() {
        assertTrue(MinimalReproLab.aliasExample());
    }

    @Test
    void integerOverflowMatchesJavaSemantics() {
        assertEquals(Integer.MIN_VALUE,
            MinimalReproLab.wrappedIncrement());
    }
}
```

Sau khi thay thế `unsafeLength` bằng bản sửa và đổi hợp đồng, **phải đổi test tương ứng**: xóa test mong đợi NPE hoặc thay bằng `assertEquals(0, ...)`. Không giữ cả hai kỳ vọng mâu thuẫn.

### Ca dương và ca âm

Với một rule:

- **Ca dương (*positive test*):** mã/tham số phải khiến rule phát hiện vi phạm hoặc runtime lỗi.
- **Ca âm (*negative test*):** trường hợp gần giống nhưng hợp lệ, rule không nên báo hoặc runtime không lỗi.

Không nhầm **test pass** với “positive” trong ý nghĩa bộ kiểm thử analyzer: positive của một rule có thể là chương trình **cố ý chứa lỗi**, nhưng test harness cho rule được kỳ vọng **phát warning**, nên bản thân test harness vẫn pass.

## 13. Giữ điều kiện đường đi khi rút gọn cảnh báo nullness

Cho:

```java
static int compute(String input, boolean required) {
    if (!required) {
        return 0;
    }
    String cleaned = input == null ? null : input.trim();
    return cleaned.length();
}
```

Các input quan trọng:

| `required` | `input` | Có đi tới dereference? | Hành vi runtime |
| --- | --- | --- | --- |
| `false` | `null` | Không | Trả 0 |
| `false` | `"ok"` | Không | Trả 0 |
| `true` | `" ok "` | Có | Trả 2 |
| `true` | `null` | Có | NPE |

Nếu chỉ test `compute(null, false)`, bạn **không tái hiện bug**, dù đã dùng input null. Cần test cả `compute(null, true)`. Nếu một analyzer báo NPE cho **nhánh `required=false`** mà không báo phân biệt đường, hãy xem trace, điều kiện đường đi và khả năng path sensitivity; nó có thể báo toàn method “có thể NPE” thay vì từng call site.

### Đừng bỏ guard khi mục tiêu là chứng minh false positive

```java
static int guarded(String input) {
    if (input == null) {
        return -1;
    }
    return input.length();
}
```

Nếu rút gọn bằng cách **xóa guard**, bạn tạo một NPE **mới** không có trong code gốc. Một MRE cho false positive phải giữ guard và tái hiện **warning thừa** trên mã được bảo vệ, không phải chế ra một chương trình dễ ném NPE hơn.

## 14. Giữ quan hệ alias và heap khi tối giản

Ví dụ:

```java
final class Holder {
    String value;
    Holder(String value) { this.value = value; }
}

static void reset(Holder h) {
    h.value = null;
}

static int aliasNpe() {
    Holder first = new Holder("ok");
    Holder second = first;
    reset(second);
    return first.value.length();
}
```

Để giữ bug, phải giữ **ba quan hệ**:

1. `first` và `second` trỏ tới cùng `Holder`.
2. `reset` thay đổi **trường `value` của object**, không chỉ tham số local.
3. `first.value.length()` đọc sau tác dụng phụ.

Nếu thay `second = first` bằng `second = new Holder("ok")`, bạn **phá alias** và lỗi có thể biến mất. Nếu inlining `reset` thành `second.value = null` vẫn giữ alias, một MRE mới có thể còn đúng với runtime nhưng **không còn kiểm tra interprocedural analysis** nếu finding ban đầu liên quan summary của helper.

### Mô hình heap tối thiểu

```text
rho(first)  = @H
rho(second) = @H

heap(@H).value = "ok"
       |
       | reset(second)
       v
heap(@H).value = null
       |
       | first.value.length()
       v
NPE
```

Với lỗi phụ thuộc alias, test nên bao gồm **ca alias** và **ca không alias** để xác minh đúng nguyên nhân:

```java
Holder a = new Holder("ok");
Holder b = new Holder("ok");
reset(b);
// a.value vẫn là "ok": hai object độc lập.
```

Điều này giúp phân biệt “phương thức reset luôn khiến mọi Holder hỏng” với “reset chỉ sửa object được truyền, và alias làm lộ ảnh hưởng”.

## 15. Cảnh báo liên thủ tục: không loại mất caller quan trọng

Ví dụ:

```java
static String identity(String input) {
    return input;
}

static String wrapper(String input) {
    return identity(input);
}

static void caller() {
    String safe = wrapper("ready");
    String risky = wrapper(null);
    System.out.println(safe.length());
    // risky.length() sẽ NPE nếu bỏ comment.
}
```

Một phân tích **context-insensitive** và summary nullness thô có thể gộp hai lời gọi `wrapper`, khiến `safe` bị coi `MAYBE_NULL`, dù runtime ở dòng `safe.length()` luôn an toàn. Nếu bạn rút gọn chỉ còn `identity("ready")`, warning có thể biến mất vì không còn lời gọi thứ hai để trộn. Nếu thay `wrapper` bằng inlining, bạn có thể bỏ mất chính đặc tính **call-context** đang đánh giá.

Vì vậy MRE cho một false positive do context sensitivity phải giữ:

- Hai call sites với trạng thái đầu vào khác nhau.
- Cùng chuỗi helper/summary khiến dữ liệu bị gộp.
- Vị trí dereference đáng lẽ an toàn.
- Cấu hình analyzer có khả năng tái hiện warning ban đầu.

### Một bản rút gọn đúng có thể là 15 dòng, không phải 2 dòng

Tối thiểu nên đo bằng **điều kiện phân tích bắt buộc còn lại**, không chỉ line count. Bản mã 2 dòng phát hiện NPE khác chưa chứng minh lý do warning ban đầu.

## 16. Taint HTTP → SQL: MRE phải giữ source, propagation và sink

Ví dụ **cố ý minh họa mẫu không an toàn**, cần môi trường JDBC để chạy:

```java
// request.getParameter("q") minh họa HTTP source.
String queryValue = request.getParameter("q");
String sql = "SELECT id FROM products WHERE name = '"
    + queryValue + "'";
java.sql.Statement statement = connection.createStatement();
statement.executeQuery(sql);
```

Một cảnh báo SQL injection cần chứng minh **đường dữ liệu** từ `getParameter` tới phần **cú pháp SQL** do `executeQuery` thực thi. Một MRE theo rule taint có thể chưa cần database chạy thật nếu analyzer chỉ kiểm tra mẫu source→sink trên source/bytecode; tuy nhiên muốn kiểm chứng hành vi runtime/JDBC cần một môi trường DB/driver kiểm soát.

### Giữ đúng loại sink và loại giá trị

Phiên bản sửa:

```java
static void queryByName(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id FROM products WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                rows.getLong(1);
            }
        }
    }
}
```

Điểm kiểm thử quan trọng là **giá trị dữ liệu được bind** qua API, không ghép vào SQL text. Test nên phân biệt:

- **Vùng dữ liệu:** ký tự đặc biệt trong tên sản phẩm phải được đối xử như data value.
- **Cấu trúc truy vấn:** tên bảng/cột do client chọn cần allowlist riêng; placeholders không thay cho SQL identifiers.
- **Authorization:** query an toàn về injection chưa chứng minh người dùng được quyền xem kết quả.

Không cần gửi chuỗi khai thác thực tế hoặc dùng database production để kiểm chứng rủi ro; một test đơn vị kiểm tra cách tạo câu truy vấn và test tích hợp trên DB test với dữ liệu giả thường đủ cho nhiều trường hợp. **Không kết luận false positive chỉ vì chưa làm ứng dụng ném ngoại lệ**: injection có thể làm thay đổi kết quả mà không ném lỗi.

### Phân biệt hai mục tiêu

| Mục tiêu | Oracle | Cần môi trường |
| --- | --- | --- |
| Tái hiện finding taint | Rule phát hiện source→sink | Analyzer + framework/library model |
| Chứng minh query đã parameterize | API `prepareStatement` và bind được gọi đúng | Unit/integration test hoặc review API |
| Chứng minh kiểm soát phân quyền | User A không xem được dữ liệu của B | Integration test có identity/authorization |

## 17. Resource leak: phải giữ đường ngoại lệ và trách nhiệm đóng

Ví dụ:

```java
static byte[] readAll(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.readAllBytes(); // Không đóng in: có nguy cơ leak.
}
```

Để sửa bằng cơ chế ngôn ngữ:

```java
static byte[] readAllSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(path)) {
        return in.readAllBytes();
    }
}
```

Với resource leak, **MRE không được bỏ đường có exception**, vì tài nguyên có thể rò rỉ khi các bước trung gian ném. Một test chỉ kiểm tra bytes trả về chưa chứng minh stream đã đóng trên mọi lối ra.

### Kiểm thử vòng đời bằng fake

Có thể tạo `InputStream` giả ghi lại số lần `close()`, cho phép tạo đường đọc thành công và đường đọc ném `IOException`; sau đó assert `close` được gọi trong cả hai tình huống. Cần mô phỏng đúng contract của `InputStream` và test song song với tích hợp thực tế nếu library có xử lý đặc biệt.

**Lưu ý:** `try-with-resources` bảo đảm gọi `close` khi rời scope theo ngữ nghĩa Java, nhưng `close` cũng có thể ném ngoại lệ; một test cần phân biệt **đã cố gắng đóng** với **đã giải phóng hoàn toàn tài nguyên ngoài JVM**.

## 18. Concurrency: làm cho test ít ngẫu nhiên hơn

Một cảnh báo data race có thể phụ thuộc lịch chạy các thread. Test chỉ gọi method vài nghìn lần và dùng `Thread.sleep` đôi khi vẫn pass dù bug có thật.

Ví dụ không nguyên tử:

```java
final class PlainCounter {
    int value;
    void increment() {
        value++;
    }
}
```

`value++` tương ứng thao tác đọc–tính–ghi, có thể **lost update** nếu nhiều thread dùng cùng đối tượng mà không đồng bộ. Trong Java Memory Model, test không đồng bộ còn chịu ảnh hưởng của visibility/happens-before; kết quả phụ thuộc thứ tự thực thi.

### Không thay lịch trình bằng may rủi

Nếu mục tiêu chứng minh lost update theo cơ chế **read–write tách rời**, có thể dùng một **mô hình thí nghiệm** cố ý tách bước:

```java
final class SplitCounter {
    int value;

    int read() {
        return value;
    }

    void write(int next) {
        value = next;
    }
}

// Mô phỏng schedule tuần tự hợp lệ của hai thread:
SplitCounter c = new SplitCounter();
int readByA = c.read(); // 0
int readByB = c.read(); // 0
c.write(readByA + 1);
c.write(readByB + 1);
System.out.println(c.value); // 1, thay vì 2
```

Đây là **mô hình hóa một interleaving**, chưa phải test tự thân chứng minh mọi lịch chạy của `value++`; nó chỉ làm cơ chế lost update rõ ràng và tái lập. Với test thực tế, có thể dùng `CountDownLatch`/`CyclicBarrier` để điều phối các bước trong **code được thiết kế testability**, bảo đảm timeout và không làm deadlock suite. Nếu cơ chế lỗi phụ thuộc thao tác thực của compiler/JIT, việc tách method thay đổi code cần được ghi rõ.

Đối với sửa lỗi:

```java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger(0);

counter.incrementAndGet();
```

`AtomicInteger` cung cấp thao tác tăng nguyên tử trong phạm vi API tương ứng; test nên kiểm tra **hành vi đồng thời cần thiết**, không chỉ chạy đúng một thread.

## 19. Những thông tin môi trường không được “tối giản” mất

Với static analysis Java, nhiều kết luận phụ thuộc:

| Yếu tố | Ví dụ sai lệch nếu bỏ | Cách giữ trong MRE |
| --- | --- | --- |
| JDK/`--release` | Thay đổi API, bytecode hoặc semantics checker hỗ trợ | Ghi JDK và compiler flags |
| Classpath/module path | Mất interface, annotation hoặc implementation | Giữ dependency tối thiểu và phiên bản |
| Annotation processor | Mất generated mapper/contract | Giữ processor configuration và output |
| Framework model | Không nhận HTTP source, callback hoặc lifecycle | Giữ endpoint/framework shim đúng semantics |
| Runtime config | Đường đi chỉ xảy ra ở một profile/feature flag | Ghi profile và giá trị điều kiện |
| Locale/timezone | String processing và dữ liệu thời gian thay đổi | Truyền `Locale`/`Clock` rõ khi test |
| File/DB/network | Exception và external state chỉ xuất hiện lúc chạy | Dùng fixture cô lập hoặc testcontainer/mocked boundary phù hợp |
| Concurrency | Scheduler/locks quyết định đường lỗi | Mô tả schedule, race preconditions và sync |

Một **stub quá lạc quan** của thư viện có thể biến một lỗi thật thành “an toàn”. Một stub quá bảo thủ có thể tạo warning mà dependency thật không gây. Nếu thay library bằng fake, cần phát biểu **hợp đồng fake đã giữ lại những gì**.

## 20. Dùng lệnh javac, java và javap khi cần xác minh Java

Với MRE độc lập ở mục 10:

```bash
javac MinimalReproLab.java
java MinimalReproLab
javap -c -p MinimalReproLab
```

`javap` giúp nhìn chỉ thị bytecode, chẳng hạn `invokevirtual` cho phép gọi `String.length()`; nhưng **hiển thị bytecode không tự thực hiện phân tích tĩnh**. Một analyzer bytecode cần classpath, rule set và mô hình riêng.

Nếu IDE báo khác CI, hãy ghi lại:

```bash
java -version
javac -version
```

Với Maven:

```bash
mvn test
```

Với Gradle:

```bash
./gradlew test
```

Trên Windows dùng `gradlew.bat test` nếu dự án có wrapper. Các lệnh này là **ví dụ cách tự kiểm tra trong dự án đã cấu hình**, không phải lệnh đã chạy cho bài học; Maven/Gradle cần plugin, dependency và source-set đúng.

### Tái hiện rule tĩnh cần thêm gì?

Không có một lệnh chung bảo đảm tái hiện mọi rule. Cần biết:

1. Tên và phiên bản analyzer (SpotBugs, PMD, Error Prone, plugin rule của nền tảng…).
2. Rule ID, severity, suppression config.
3. Công cụ đọc source, bytecode hay cả hai.
4. JDK/classpath, target, generated code, annotations được hiểu.
5. Input artifact và cách gọi task/CLI thực tế của **phiên bản đang dùng**.

**Không bịa một rule ID hoặc một câu lệnh CLI** chỉ để bài MRE trông hoàn chỉnh. Ghi đường chạy đã kiểm chứng từ dự án hoặc tài liệu chính thức của phiên bản đó.

## 21. Test nên có ít nhất ba nhóm trường hợp

Với một hàm xử lý chuỗi:

```java
static int lengthOrZero(String input) {
    return input == null ? 0 : input.trim().length();
}
```

### Nhóm 1 — Đường lỗi/điểm biên được phát hiện

- `null`.
- Chuỗi rỗng.
- Chuỗi chỉ chứa khoảng trắng.
- Input gây nhánh hiếm hoặc ngoại lệ.

### Nhóm 2 — Đường bình thường

- Chuỗi ngắn.
- Chuỗi có khoảng trắng đầu/cuối.
- Unicode với ngữ nghĩa độ dài **theo Java String** (UTF-16 code units).
- Input dài trong giới hạn nghiệp vụ.

### Nhóm 3 — Đường không được ảnh hưởng sau fix

- Caller khác sử dụng cùng helper.
- Dữ liệu không null phải vẫn giữ hợp đồng cũ.
- Không thay đổi side effects, quyền, transaction hoặc resource ownership ngoài ý định.

**Một fix không chỉ cần loại bug**, mà còn phải tránh regression ở các đường trước đây hoạt động đúng.

### Một chi tiết về `String.length()`

`String.length()` trả **số đơn vị mã UTF-16**, không nhất thiết là số “ký tự người dùng nhìn thấy”. Nếu hợp đồng của hàm là số grapheme clusters, test cần quy tắc Unicode/phân đoạn phù hợp. MRE phải phản ánh **thuộc tính thực sự được kiểm tra**, không dùng khái niệm “độ dài” mơ hồ.

## 22. Bảng test theo phân hoạch tương đương và giá trị biên

Giả sử contract nghiệp vụ: ID số nguyên dương trong đoạn 1 đến 9999.

```java
static int parseId(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]{0,3}")) {
        throw new IllegalArgumentException("Invalid ID");
    }
    return Integer.parseInt(raw);
}
```

| Phân hoạch | Input | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ nhỏ nhất | `"1"` | 1 |
| Hợp lệ lớn nhất | `"9999"` | 9999 |
| Không hợp lệ: null | `null` | `IllegalArgumentException` |
| Không hợp lệ: zero | `"0"` | `IllegalArgumentException` |
| Không hợp lệ: số âm | `"-1"` | `IllegalArgumentException` |
| Không hợp lệ: vượt biên | `"10000"` | `IllegalArgumentException` |
| Không hợp lệ: chữ | `"abc"` | `IllegalArgumentException` |
| Không hợp lệ: khoảng trắng | `" 2 "` | `IllegalArgumentException` theo contract đã nêu |

Trong code này, các giá trị được regex chấp nhận có tối đa 4 chữ số và bắt đầu 1–9, vì thế `Integer.parseInt` không tràn. Nhưng không được copy regex này sang một ID có miền khác hoặc thay kiểu số rồi cho rằng thuộc tính vẫn đúng.

Đối với rule array bounds, hãy lập bảng `index = -1, 0, length-1, length`; với phép chia, kiểm tra mẫu số `0` và các biên `int`; với nullness, kiểm tra `null` cùng các nhánh bypass. **Giá trị biên phát hiện nhiều sai lầm hơn chỉ test input “đẹp”.**

## 23. Parametrized tests và property-based tests

Với JUnit Jupiter, có thể nhóm nhiều trường hợp:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

final class ParseIdTest {
    @ParameterizedTest
    @CsvSource({
        "1, 1",
        "12, 12",
        "9999, 9999"
    })
    void acceptsValidIds(String raw, int expected) {
        assertEquals(expected, parseId(raw));
    }
}
```

Ví dụ này là **mẫu test**, cần JUnit Jupiter Params dependency và method `parseId` có thể truy cập trong fixture thực tế. Không phải một file chạy độc lập nếu thiếu lớp bao quanh hoặc import phù hợp.

### Property-based testing

Thay vì liệt kê vài input, một property có thể phát biểu:

```text
Với mọi chuỗi raw khác null được parseId chấp nhận:
  1 <= parseId(raw) <= 9999
```

Một framework property-based testing (chẳng hạn jqwik hoặc công cụ tương đương khi dự án sử dụng) có thể sinh nhiều input và **thu nhỏ counterexample** khi property fail. Nhưng property-based testing vẫn cần **generator, miền giá trị và oracle đúng**; nó không tự chứng minh mọi trạng thái Java/JVM hoặc mọi môi trường.

### Metamorphic testing

Nếu một phép chuẩn hóa được thiết kế idempotent, có thể kiểm tra:

```text
normalize(normalize(x)) == normalize(x)
```

Tuy nhiên điều kiện này chỉ hợp lệ nếu **đặc tả phép chuẩn hóa** thật sự đòi idempotence, và so sánh đúng về mặt null/kiểu. Đừng bịa thuộc tính rồi coi test pass là chứng minh yêu cầu nghiệp vụ.

## 24. Mutation testing: bộ test có thực sự bắt được lỗi không?

Một cách đánh giá sức mạnh regression test là **mutation testing**: cố ý thay đổi nhỏ trong code để xem test có phát hiện:

| Mutation giả định | Test nào cần fail? |
| --- | --- |
| Xóa kiểm tra `input == null` | Test input null |
| Đổi `<= 0` thành `< 0` | Test giá trị 0 |
| Đổi ranh giới `9999` thành `10000` | Test giá trị lớn nhất và vượt biên |
| Xóa lệnh `close()` / bỏ try-with-resources | Test resource lifecycle |
| Thay bind SQL bằng nối chuỗi | Test cấu trúc query và kiểm tra taint |
| Xóa branch authorization | Test user không có quyền |

Không phải mutant nào sống sót cũng có nghĩa test tệ: có thể mutation không thay đổi hành vi thuộc contract, hoặc code không reachable. Ngược lại, chỉ “giết” nhiều mutant không bảo đảm đã bao phủ bug security ngoài mô hình.

Mutation testing giúp kiểm tra một câu hỏi thực dụng: **“Nếu lỗi quay lại, test có fail không?”**

## 25. Khi nào dùng mock, fake, stub hoặc test tích hợp?

| Loại | Khi hữu ích | Rủi ro |
| --- | --- | --- |
| **Unit test thuần Java** | Logic nội bộ, nullness, bounds, overflow | Không thấy framework/interceptor/runtime dependency |
| **Stub trả kết quả cố định** | Kiểm tra các nhánh caller và exceptional outcomes | Có thể giả định sai contract thư viện |
| **Fake có trạng thái** | Kiểm tra resource ownership, repository behavior, callback | Có thể khác DB/JDBC hoặc thread semantics thật |
| **Mock interaction** | Kiểm tra API được gọi với tham số nào | “Đã gọi hàm” chưa chứng minh downstream thực thi đúng |
| **Integration test** | Xác minh binding HTTP, JDBC, DI, authorization, transaction | Chạy chậm và phụ thuộc fixture/môi trường |
| **Analyzer fixture test** | Kiểm tra rule báo trên mã có lỗi và không báo trên mã an toàn | Kết quả phụ thuộc phiên bản/tool configuration |

### Tránh mock mất chính lỗi đang điều tra

Nếu finding liên quan một JDBC driver dùng sai `PreparedStatement`, mock luôn trả dữ liệu thành công có thể làm **biến mất điều kiện cần tái hiện**. Nếu bug do Spring proxy không intercept lời gọi `this.method()`, unit test gọi thẳng method không chứng minh đường đi production.

Hãy chọn **mức test thấp nhất vẫn giữ được thành phần quyết định hiện tượng**, không phải luôn chọn unit test bằng mọi giá.

## 26. Tối thiểu hóa dữ liệu và tránh lộ thông tin nhạy cảm

MRE trong doanh nghiệp thường bắt đầu từ dữ liệu production: request, log, payload, bảng DB, URL hoặc stack trace. Trước khi gửi cho người khác:

1. Thay token/credential thật bằng dummy value; không đưa secrets vào source/test logs.
2. Thay dữ liệu cá nhân bằng fixture tổng hợp nhưng giữ **độ dài, dạng mã hóa, nullness, ký tự Unicode hoặc kiểu cấu trúc** nếu chúng quyết định bug.
3. Thay hostname/path nội bộ nhạy cảm bằng placeholder, giữ sơ đồ mạng/loại giao thức nếu cần.
4. Không chạy những test có tác động ghi/xóa ngoài môi trường cô lập.
5. Ghi rõ phần nào đã được thay thế và **điều kiện nào vẫn đại diện**.

Nếu bug liên quan encoding đa byte, thay payload bằng `"abc"` có thể làm mất bug. Một fixture vô hại có cùng đặc tính mã hóa hoặc biên độ kích thước thường phù hợp hơn.

## 27. Trường hợp cảnh báo là false positive: MRE cũng phải giữ warning

Giả sử analyzer báo possible NPE:

```java
static String choose(boolean enabled, String maybeNull) {
    if (enabled) {
        return "fallback";
    }
    if (maybeNull == null) {
        return "empty";
    }
    return maybeNull;
}

static int length(boolean enabled, String maybeNull) {
    return choose(enabled, maybeNull).length();
}
```

Trên mọi đường hoàn thành bình thường của `choose`, kết quả non-null. Một analyzer thiếu path sensitivity hoặc summary chính xác **có thể** báo false positive. Nếu MRE không còn warning khi tách code khỏi framework, cần điều tra:

- Rule có phân tích MRE được không, hay file mới nằm ngoài scope?
- Nó có yêu cầu hai nơi gọi để trộn trạng thái không?
- Source vs bytecode khác nhau?
- Annotation nullness/default hoặc dependency đã biến mất?
- Detector có ngưỡng kích thước/độ sâu liên thủ tục không?

**Không được** tuyên bố “false positive đã được chứng minh” chỉ vì rút gọn xong warning không còn: MRE có thể đã **mất điều kiện kích hoạt của analyzer**.

### Kết luận false positive đòi hai bằng chứng

1. **Warning thực sự được tái hiện** trong môi trường/điều kiện đã nêu.
2. **Lập luận hoặc phép thử xác minh** cho thấy đường nguy hiểm được báo không khả thi theo ngữ nghĩa chương trình và phạm vi cần đánh giá.

Nếu chỉ có (1), finding có thể đúng. Nếu chỉ có (2) mà warning đã biến mất do đổi build, không biết chắc nó là cùng issue với finding ban đầu.

## 28. Nếu không tái hiện được: đặt câu hỏi đúng trước khi bỏ cuộc

| Triệu chứng | Các giả thuyết cần kiểm tra |
| --- | --- |
| Rule không chạy trong MRE | Source set, rule set, analyzer plugin, file exclusion |
| Java không biên dịch | Thiếu classpath, module exports, source level, generated code |
| Cảnh báo mất sau khi inlining | Context sensitivity, method summary hoặc interprocedural depth |
| Lỗi chỉ xuất hiện ở CI | JDK, bytecode, dependencies, cache, profile, path/OS case-sensitivity |
| Test chỉ fail đôi lúc | Race, clock, random, external state, shared fixture |
| SQL/security finding biến mất | Thiếu source/sink model, mất framework binding hoặc library version |
| NPE runtime không xảy ra | Sai input, guard, exception swallowed, method target khác |
| Kết quả khác sau dependency upgrade | API contract, annotations, class loader, analyzer support |

Một lần tái hiện thất bại nên ghi **“not reproduced under configuration X”**, không tự kết luận “bug không tồn tại”. Có thể cần MRE hai module hoặc integration fixture vì một file Java độc lập không đủ giữ cơ chế.

## 29. Bằng chứng cần đính kèm khi gửi ticket hoặc pull request

Một phiếu điều tra hữu dụng:

```text
Finding ID / rule:
Tool / version:
Original commit / method / line:
Original source-to-sink or call path:
Runtime environment / JDK:
Dependency and build conditions:

Minimal reproduction:
  Files / classes:
  Run or scan command:
  Input / assumptions:
  Expected:
  Actual:
  Reproduction frequency:

Root-cause hypothesis:
Confirmed by:
Fix:

Regression tests:
  Positive:
  Negative:
  Boundary:
  Integration (if required):

Static re-scan result:
Remaining uncertainty:
```

### Chỉ báo cáo điều đã xác minh

| Nhận định | Cần bằng chứng |
| --- | --- |
| “Có thể tái hiện cảnh báo” | Lệnh scan, rule ID và finding khớp |
| “Có lỗi runtime” | Input, stack trace, output/exception trong môi trường có thể lặp lại |
| “Đã sửa bug” | Test red→green và đường sử dụng thật phù hợp |
| “Không còn finding ở bản sửa” | Re-scan với cùng rule/scope và mã đã sửa |
| “False positive” | Chứng minh đường lỗi không khả thi, kể cả hợp đồng liên quan |
| “Không thể kết luận” | Danh sách thiếu dữ kiện: dependency, environment, solver, scope |

Nếu kết quả chỉ là kiểm tra kỹ thuật viết file học liệu, **không được ghi** “đã biên dịch Java” hoặc “đã chạy JUnit” trừ khi thực sự làm các bước đó. Trong quy trình nội dung ở đây, các lệnh chỉ là hướng dẫn thực hành cho người học.

## 30. Tích hợp kiểm thử và analyzer vào build, IDE, CI

Mục tiêu không chỉ giải quyết một lần, mà tạo **hàng rào chống tái phát**:

### Trong IDE

- Theo call hierarchy và dataflow trace từ warning.
- Viết MRE nhỏ trong khu vực test/sandbox của dự án.
- Chạy test đúng ca gây lỗi và ca đối chứng.
- Đảm bảo IDE có cùng JDK, classpath, annotation support tương ứng build.

### Trong build

- Đưa regression test vào source set thích hợp.
- Chạy các checker/rule tĩnh đã dùng để phát hiện issue.
- Không phụ thuộc cache cũ khi so sánh trước/sau; làm rõ input artifact thực sự đã được quét.
- Với tool phân tích bytecode, kiểm tra class file được sinh từ commit và compiler version mong muốn.

### Trong CI

- Chạy deterministic unit tests thường xuyên; integration tests theo điều kiện phù hợp.
- Lưu report của static analyzer, artifact/test results, JDK/tool versions.
- Quản lý warning baseline, suppression và quality gate có review.
- Phân biệt **“test fail”**, **“scanner incomplete”** và **“không có finding”** thành trạng thái báo cáo khác nhau.
- Khi sửa issue security, giữ bộ test bảo vệ cơ chế ở sink cùng kiểm tra authorization nếu cần.

Một bộ regression test có thể pass trong CI nhưng một cảnh báo khác vẫn tồn tại; hoặc analyzer có thể hết thời gian và không trả kết quả đầy đủ. Pipeline nên hiển thị rõ **analysis completion**, không coi tác vụ bị bỏ qua là đạt chất lượng.

## 31. Đánh giá chất lượng MRE bằng checklist

| Câu hỏi | Đạt khi |
| --- | --- |
| Có commit và rule ID? | Người khác biết đang điều tra finding nào |
| Có command/run config? | Có thể tái tạo công cụ và runtime input |
| Có expected vs actual? | Phân biệt kết quả quan sát và kỳ vọng |
| Có giữ điều kiện đường đi? | Branch/guard liên quan chưa bị xóa nhầm |
| Có giữ ràng buộc heap/alias? | Đường ghi/đọc gây lỗi không đổi |
| Có giữ library/framework semantics? | Stub/dependency không đổi bản chất finding |
| Có ca lỗi và ca an toàn? | Không chỉ “cố chứng minh bug” |
| Có regression test sau fix? | Bug quay lại sẽ làm test fail |
| Có boundary/exception cases? | Null, empty, overflow, resource/permission khi thích hợp |
| Có re-scan tĩnh? | Kiểm tra finding trên mã đã sửa |
| Có ghi giới hạn? | Không tuyên bố đảm bảo vượt scope |
| Không lộ dữ liệu nhạy cảm? | Fixture tổng hợp và bí mật không nằm trong repo/log |

**Lưu ý:** checklist là công cụ chuẩn hóa bằng chứng, không tự thay thế việc hiểu quy tắc cụ thể. Với một rule đòi concurrency hay reflection, có thể cần thêm môi trường test mà checklist tổng quát chưa liệt kê.

## 32. Bài tập áp dụng

### Bài A — Rút gọn NPE và giữ đường đi

Cho:

```java
static int evaluate(String text, boolean enabled) {
    int unused = 7;
    String title = "audit";
    if (!enabled) return unused;
    String normalized = text == null ? null : text.trim();
    System.out.println(title);
    return normalized.length();
}
```

1. Xác định sink, input và path condition gây NPE.
2. Loại bỏ các dòng không cần để tái hiện, nhưng giữ điều kiện gây lỗi.
3. Viết ca test gây lỗi và ca test an toàn.
4. Nếu mục tiêu là đánh giá khả năng theo dõi null qua `normalized`, vì sao không nên thay toàn bộ thành `text.length()`?

### Bài B — Viết test red–green

Hợp đồng yêu cầu `lengthOrZero(null) == 0`. Code hiện tại trực tiếp gọi `input.length()`. Hãy:

1. Viết test **fail trước sửa**.
2. Sửa code theo contract.
3. Viết thêm test cho chuỗi rỗng và chuỗi khác null.
4. Chạy lại analyzer và mô tả điều cần so sánh với baseline.

### Bài C — Alias

Với `Holder` ở mục 14:

1. Vẽ các reference tới heap object trước/sau `reset`.
2. Tạo hai ca đối chứng: alias và non-alias.
3. Giải thích vì sao bỏ `second = first` có thể làm MRE không còn đại diện cho lỗi.
4. Nếu detector liên thủ tục báo ở `reset`, điều gì thay đổi khi inline hàm?

### Bài D — Context sensitivity và false positive

Với `wrapper` ở mục 15:

1. Vì sao `safe.length()` an toàn tại runtime?
2. Một summary gộp hai lời gọi có thể phát `MAYBE_NULL` ở đâu?
3. Bạn cần giữ tối thiểu mấy call site để khảo sát giả thuyết đó?
4. Vì sao “warning biến mất sau khi xóa risky call” chưa chứng minh analyzer đã sai?

### Bài E — Taint và sink

Xét HTTP parameter được ghép vào SQL tại repository. Hãy dựng một MRE:

1. Giữ source, lời gọi service, propagation và sink.
2. Tạo phiên bản sửa với `PreparedStatement` bind parameter.
3. Viết test kết quả truy vấn đúng với các giá trị dữ liệu hợp lệ.
4. Nêu giới hạn của test nếu không có DB driver/schema đúng.

### Bài F — Resource lifecycle

Một phương thức mở stream, sau đó đọc và trả bytes mà không đóng. Hãy:

1. Xác định đường bình thường và exceptional exit.
2. Viết fake stream ghi nhận `close`.
3. Dùng try-with-resources để sửa.
4. Kiểm tra cả read thành công và read ném `IOException`.

### Bài G — Concurrency

Hai thread tăng cùng biến `int` bằng `value++`. Hãy:

1. Giải thích read–modify–write không nguyên tử.
2. Vẽ một schedule lost update.
3. Nêu lý do 1.000 lần chạy test mà không thấy race **không loại trừ race**.
4. Đề xuất sửa bằng cơ chế thread-safe phù hợp và test hồi quy.

### Bài H — Thiết kế test boundary

Với `parseId` ở mục 22, điền đủ bảng test cho null, rỗng, zero, số âm, max 9999, vượt max 10000, ký tự lạ và khoảng trắng. Chọn assertion chính xác cho từng trường hợp. Bổ sung một property mà mọi input được chấp nhận phải thỏa.

### Bài I — Hồ sơ MRE cho finding thật

Chọn một finding Java đã có trong dự án (nếu chưa có, dùng NPE của `MinimalReproLab`). Ghi phiếu mục 29 và checklist mục 31. Không cần công bố thông tin nội bộ hay bí mật; dùng fixture tổng hợp. Kết luận:

```text
Reproduced finding: yes / no / unknown
Reproduced runtime behavior: yes / no / not applicable
Verdict: true positive / false positive / needs investigation
Regression test: added / not yet
Analyzer re-scan: done / not yet
Remaining assumptions: ...
```

Chỉ đánh dấu `done` khi thực sự đã thực hiện trong dự án; không bịa công cụ/rule ID.

## 33. Những sai lầm thường gặp

1. **“Chỉ cần thấy warning trong IDE là đã tái hiện lỗi.”** Đó mới là tái hiện finding, chưa chứng minh runtime.
2. **“Không viết được test gây lỗi nghĩa là false positive.”** Có thể sai đầu vào, sai môi trường hoặc đường chạy khó kích hoạt.
3. **“MRE càng ít dòng càng tốt.”** Nếu xóa điều kiện branch/alias/framework, ví dụ có thể không còn đại diện.
4. **“Xóa một lời gọi khiến warning biến mất tức là đã fix.”** Có thể chỉ làm mất context mà analyzer dùng.
5. **“Test mong đợi exception của bug là regression đúng.”** Chỉ đúng nếu exception là hợp đồng mong muốn.
6. **“Mọi input null đều kích hoạt NPE.”** Guard hoặc nhánh điều kiện có thể tránh dereference.
7. **“Test một input bình thường là đủ.”** Cần cả biên, đối chứng và đường ngoại lệ.
8. **“Mock library luôn tương đương library thật.”** Nó có thể thay đổi contract, callback, side effects và môi trường.
9. **“Một phép normalize path chứng minh filesystem an toàn.”** Symlink và race có thể cần phân tích khác.
10. **“Một prepared statement test chứng minh mọi chính sách quyền đều đúng.”** Injection và authorization là hai thuộc tính.
11. **“Chạy nhiều lần không thấy race tức là không có race.”** Scheduling không bảo đảm gặp interleaving nguy hiểm.
12. **“Tất cả static analyzer đều dùng cùng một bộ rule.”** Version, plugin và analysis scope khác nhau.
13. **“Giảm số warning sau fix luôn là do mã an toàn hơn.”** Có thể scanner bị tắt, timeout hoặc bỏ scope.
14. **“Bắt được một mutant nghĩa là test suite toàn diện.”** Cần xem properties, coverage và mutant tương đương.
15. **“Regression test chỉ cần kiểm tra happy path.”** Lỗi thường nằm ở null, biên, exception và alias.
16. **“Không cần lưu JDK/dependency.”** Những thứ đó có thể đổi cả bytecode và kết quả checker.
17. **“MRE nên dùng nguyên dữ liệu production.”** Phải bảo vệ bí mật/dữ liệu cá nhân và chỉ giữ đặc tính cần thiết.
18. **“SAT của symbolic execution chứng minh exploit thực tế.”** Cần xác minh mô hình và runtime semantics.

## 34. Câu hỏi tự kiểm tra cuối bài

1. Ba mục tiêu khác nhau của “tái hiện cảnh báo”, “tái hiện lỗi runtime” và “tái hiện lập luận” là gì?
2. Khi nào một ví dụ chỉ có một file Java là đủ? Khi nào cần giữ framework/JAR/DB?
3. Vì sao phải chốt commit, rule ID, JDK và classpath trước khi rút gọn?
4. Đối với NPE ở `text.length()`, những biến/branch nào xác định điều kiện lỗi?
5. Một oracle dùng trong delta debugging phải kiểm tra gì ngoài việc chương trình compile?
6. Backward slicing và forward slicing khác nhau ra sao khi truy từ HTTP source tới SQL sink?
7. Khi nào xóa một helper hoặc inlining làm MRE mất khả năng tái hiện vấn đề context sensitivity?
8. Vì sao cần giữ đường exceptional exit đối với resource leak?
9. Ca “dương” của một rule checker khác ca “pass” của JUnit harness như thế nào?
10. Tại sao `assertThrows(NPE)` không phải test hồi quy thích hợp khi hợp đồng yêu cầu input null được chấp nhận?
11. Những thuộc tính nào cần được giữ nếu lỗi phụ thuộc hai biến alias cùng object?
12. Một trường hợp concurrency có thể được tái hiện có kiểm soát tốt hơn bằng cách nào, và giới hạn của mô phỏng schedule là gì?
13. Khi nào nên viết test tích hợp thay vì unit test với mock?
14. Vì sao phải kiểm thử ca an toàn để tránh false positive hoặc regression ngoài ý định?
15. Một warning biến mất sau khi đổi classpath đã đủ chứng minh sửa lỗi chưa?
16. Cần những thông tin gì để người khác chạy lại một finding trong CI?
17. Nếu MRE cần dữ liệu production, phải bảo vệ thông tin nhạy cảm như thế nào mà vẫn giữ đặc tính gây lỗi?
18. Khi nào được ghi “false positive”, và khi nào nên ghi “needs investigation”?

**Ghi nhớ:** Một cảnh báo tĩnh chỉ thực sự hữu ích khi chuyển được thành **bằng chứng tái lập**. Hãy chốt môi trường và rule, tìm sink và điều kiện đường đi, rút gọn nhưng giữ những yếu tố quyết định (control-flow, data-flow, alias, caller/context, thư viện), xác minh riêng **warning** và **hành vi runtime**, rồi viết test **red–green** cùng các trường hợp bình thường, biên và ngoại lệ. Sau sửa, chạy lại checker với scope thống nhất, lưu hồ sơ finding và nêu giới hạn còn chưa biết. **MRE tối thiểu không phải mã ngắn nhất; nó là mã nhỏ nhất vẫn kể đúng câu chuyện của lỗi.**
