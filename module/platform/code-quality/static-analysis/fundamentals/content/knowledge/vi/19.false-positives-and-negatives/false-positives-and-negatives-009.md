# Tạo hồi quy cho cả cảnh báo sai và lỗi từng bị bỏ sót

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kiểm thử hồi quy của công cụ phân tích tĩnh** với **kiểm thử hồi quy hành vi ứng dụng** sau khi sửa lỗi Java.
- Xây dựng hai loại fixture đối xứng: đoạn mã **an toàn nhưng từng bị cảnh báo sai** phải không nhận finding tương ứng; đoạn mã **có lỗi thật nhưng từng bị bỏ sót** phải nhận finding tương ứng.
- Ghi rõ **thuộc tính/rule**, tiền điều kiện, phạm vi đầu vào, đường đi, vị trí, mức bằng chứng và **oracle** trước khi gắn nhãn false positive (FP) hoặc false negative (FN).
- Tạo test Java/JUnit để chứng minh một phản ví dụ cụ thể hoặc một trường hợp an toàn đủ nhỏ, đồng thời không nhầm việc chạy test với việc chạy chính analyzer.
- Thiết kế **bộ kiểm thử analyzer** có kỳ vọng theo rule ID, method/vị trí và path; tránh chỉ so tổng số cảnh báo hoặc chụp snapshot không kiểm soát.
- Dùng các ca về **mất tương quan giữa nhánh, alias/heap, tràn số `int`, lời gọi liên phương thức và dữ liệu không tin cậy** để kiểm tra cả hai chiều sai lệch.
- Xử lý regression khi rule, dependency, JDK, bytecode, scope, baseline hoặc cấu hình CI đổi, và phân biệt **đã kiểm tra xong** với **bị skip/timeout/UNKNOWN**.
- Tổ chức quality gate có **positive control** và **negative control** để lỗi không “biến mất” chỉ vì rule đã bị tắt hoặc công cụ không phân tích file.

Bài thuộc chương **Cảnh báo sai và bỏ sót** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java qua luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật, nhận diện false positive, và đưa công cụ vào IDE, build, CI. Khi một cảnh báo được sửa hoặc một lỗi từng bị bỏ sót được phát hiện, bài học quan trọng là **biến phát hiện đó thành kiểm thử tự động** để bản cập nhật analyzer hoặc cấu hình sau này không lặp lại sai lầm.

> **Nguyên tắc:** Không chỉ viết test chứng minh “analyzer không còn báo sai”; phải có test chứng minh “analyzer vẫn báo đúng khi gặp lỗi thật”. Hai chiều này kiểm tra **precision** và **khả năng phát hiện**, không cho phép một quy tắc bị tắt rồi vô tình được xem là “đã hết false positive”.

## 1. “Hồi quy” ở đây có hai đối tượng khác nhau

Từ *regression* dễ gây nhầm vì có ít nhất hai hệ thống cần được kiểm thử.

| Đối tượng hồi quy | Điều cần bảo vệ | Ví dụ |
|---|---|---|
| **Ứng dụng Java** | Một bug đã sửa **không xuất hiện trở lại** trong hành vi người dùng | Sau khi xử lý `null`, gọi hàm với đầu vào hợp lệ không còn NPE |
| **Analyzer / rule** | Một kết quả phân tích đã được xác minh **không suy giảm** khi nâng tool, sửa model, đổi profile | Đoạn an toàn không bị báo NPE; đoạn lỗi thật vẫn được báo |
| **Tích hợp IDE/build/CI** | Cấu hình và phạm vi quét được duy trì; report được thu đầy đủ | Rule không bị tắt, file fixture không bị exclude, job không silent-skip |
| **Quy trình triage** | Một finding có nhãn và bằng chứng có thể kiểm chứng lại | Lưu rule ID, phạm vi, đường đi, artifact, lý do phân loại |

**Ví dụ:** Một checker từng cảnh báo NPE tại dòng chắc chắn an toàn. Nhóm sửa thuật toán phân tích để không báo nữa. Nếu không có test **trên trường hợp có NPE thật**, một thay đổi sai có thể làm checker ngừng báo **tất cả** NPE. Khi đó số FP giảm về 0 nhưng FN tăng rất lớn.

Ngược lại, sau khi sửa một false negative bằng cách “mở rộng mọi khả năng”, checker có thể báo trên cả những đường không khả thi. Vì vậy mỗi lần sửa thường nên kèm **một cặp hoặc một nhóm ca phân biệt**.

## 2. Quy ước đúng/sai của finding phải được xác định

Giả sử ta đã định nghĩa một rule `R` và một tập trường hợp kiểm tra `U`.

- `D\subseteq U`: các trường hợp **thực sự vi phạm `R`** theo ngữ nghĩa và phạm vi đầu vào đã nêu.
- `A\subseteq U`: các trường hợp được analyzer **phát cảnh báo `R`**.

Khi đó:

\[
TP=A\cap D,\quad FP=A\setminus D,
\]

\[
FN=D\setminus A,\quad TN=U\setminus(A\cup D).
\]

| Có vi phạm thật theo `R`? | Analyzer cảnh báo? | Phân loại | Kỳ vọng hồi quy đúng |
|---|---|---|---|
| Có | Có | True positive (TP) | **Giữ cảnh báo**, đúng rule/vị trí |
| Không | Có | False positive (FP) | **Không cảnh báo** sau khi khắc phục FP |
| Có | Không | False negative (FN) | **Phải cảnh báo** sau khi khắc phục FN |
| Không | Không | True negative (TN) | **Tiếp tục không cảnh báo** |

Ở đây **positive** nghĩa là *analyzer phát finding*, **negative** nghĩa là *không phát finding*. Không đồng nhất “positive test” với “code tốt”. Một **positive fixture** cho rule NPE thường là **đoạn Java thật sự có NPE**.

### Xác định rule trước khi xác định ground truth

Một đoạn:

```java
static int unusedAssignment() {
    int x = 10;
    x = 20;
    return x;
}
```

có **dead store** ở phép gán `x=10`. Cảnh báo `UNUSED_ASSIGNMENT` có thể **đúng** dù chương trình không lỗi chức năng. Nếu rule đang kiểm là “mẫu gán bị ghi đè mà không được đọc”, đừng gắn nhãn FP chỉ vì “chạy không crash”.

Ngược lại, rule `POSSIBLE_NULL_DEREFERENCE` cần có **một đường khả thi** làm receiver null tại dereference (theo phạm vi rule). Đường giả do xấp xỉ không đủ để khẳng định có NPE runtime.

**Điều kiện để có oracle tốt:** một mô tả cụ thể về **thuộc tính, đầu vào, ngữ nghĩa Java, vị trí phát hiện và cách diễn giải cảnh báo**.

## 3. Phác thảo bộ fixture: giữ ca an toàn và ca có lỗi cạnh nhau

Một **fixture** là đoạn mã hoặc một dự án Java nhỏ được viết để thử một thuộc tính nhất định của analyzer. Bộ regression tối thiểu cho một lần khắc phục có thể gồm:

1. **Ca FP cũ**: chương trình an toàn mà analyzer từng phát cảnh báo; kỳ vọng mới là **không có finding của rule đó tại vị trí ấy**.
2. **Ca FN cũ**: chương trình có lỗi thật nhưng analyzer từng bỏ sót; kỳ vọng mới là **có finding của rule đó tại vị trí ấy**.
3. **Ca TP đối chứng**: trường hợp lỗi rõ ràng, giúp phát hiện rule bị tắt hoặc bộ phân tích không chạy.
4. **Ca TN đối chứng**: trường hợp an toàn rõ ràng, giúp phát hiện model mở rộng quá mức.
5. **Biến thể biên**: đổi điều kiện, alias, caller hay kiểu số để phân biệt chính xác trường hợp an toàn và nguy hiểm.

Một sơ đồ kỳ vọng:

```text
               Analyzer version mới
                         |
             +-----------+-----------+
             |                       |
        Safe fixture            Buggy fixture
       (FP từng có)             (FN từng có)
             |                       |
         NO finding             FINDING R
             |                       |
        kiểm precision        kiểm detection
             +-----------+-----------+
                         |
              Scope, rule và job
                 đều hoàn chỉnh?
                         |
                  PASS / FAIL
```

**Không nên chỉ giữ một fixture an toàn**. Nếu rule bị vô hiệu hóa, nó sẽ luôn đạt test “không báo”. Cặp fixture đối chứng kiểm tra được việc analyzer vẫn hoạt động.

## 4. Ca false positive điển hình: mất tương quan giữa nhánh

Xét:

```java
final class GuardCorrelation {
    static int safe(boolean useFallback) {
        String value = useFallback ? null : "ready";
        if (useFallback) {
            return 0;
        }
        return value.length(); // Không có NPE do value null.
    }
}
```

Phân tích từng đầu vào:

| `useFallback` | `value` | Đường đi | Kết quả |
|---|---|---|---|
| `true` | `null` | Trả sớm ở `if` | 0; không dereference |
| `false` | `"ready"` | Đi tới `value.length()` | 5; receiver non-null |

Trước `value.length()`, điều kiện đường đi gồm:

\[
PC=(useFallback=false).
\]

Từ phép gán ban đầu:

\[
useFallback=false\Longrightarrow value=\text{"ready"}.
\]

Do đó:

\[
PC\land(value=null)=\mathrm{UNSAT}.
\]

Một analyzer **gộp hai nhánh** trước khi xử lý `if` có thể thấy `value=MAYBE_NULL` rồi báo NPE tại `length()`, dù trạng thái `value=null` **không bao giờ tới lời gọi này**. Đây là **false positive** nếu rule khẳng định có đường null dereference khả thi.

### Hồi quy cần bảo vệ điều gì?

- **Input:** nguyên vẹn phương thức `safe` với hai nhánh có tương quan.
- **Oracle:** không có `POSSIBLE_NULL_DEREFERENCE` tại `value.length()`.
- **Giải thích:** guard loại đường giữ giá trị null.
- **Đối chứng:** một biến thể thay guard để thực sự có NPE phải được báo.

Không nên “sửa” ca này bằng cách thêm `Objects.requireNonNull(value)` ngay trước `length()` chỉ để làm scanner im lặng. Điều đó **che mất lỗi của analyzer**, khiến regression không còn kiểm tra khả năng giữ tương quan nhánh.

### Biến thể có lỗi thật, chỉ khác điều kiện

```java
static int unsafe(boolean useFallback) {
    String value = useFallback ? null : "ready";
    if (!useFallback) {
        return 0;
    }
    return value.length(); // NPE khi useFallback == true.
}
```

Nếu checker sau khi sửa FP của `safe` lại bỏ luôn warning ở `unsafe`, nó đã **overfit vào mẫu cú pháp** thay vì suy luận điều kiện đường đi.

## 5. Ca false negative điển hình: mất quan hệ alias trên heap

Xét lớp Java:

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}

final class AliasRegression {
    static int realBug() {
        Box first = new Box("ready");
        Box second = first;
        second.text = null;
        return first.text.length(); // NPE thực sự.
    }
}
```

`first` và `second` tham chiếu đến **cùng một đối tượng**:

```text
first  -----+
            v
           [Box #1] --text--> "ready"
            ^
second -----+

second.text = null
           [Box #1] --text--> null

first.text.length() -> NullPointerException
```

Nếu analyzer chỉ theo dõi `second.text` như một vị trí riêng với `first.text`, nó có thể suy `first.text=NON_NULL` và **không cảnh báo**: đây là **false negative** đối với rule null dereference.

### Hồi quy phải kiểm tra thông tin nào?

- **Input:** phép gán alias `second = first` và phép ghi qua `second.text`.
- **Oracle:** có `POSSIBLE_NULL_DEREFERENCE` ở `first.text.length()`.
- **Bằng chứng runtime:** gọi `realBug()` ném `NullPointerException`.
- **Tính phân biệt:** trường hợp hai đối tượng riêng phải **không** bị báo do cùng một phép ghi.

Biến thể an toàn:

```java
static int independentObjects() {
    Box first = new Box("ready");
    Box second = new Box("other");
    second.text = null;
    return first.text.length(); // 5.
}
```

Lỗi phân tích đối xứng là **gộp nhầm hai đối tượng `new` khác nhau**, gây FP tại `independentObjects`. Vì vậy một nhóm fixture đủ mạnh có cả **must-alias** (đảm bảo warning) và **no-alias** (không warning).

## 6. Bộ ví dụ Java tự chứa cho hai hướng regression

Để dễ tái sử dụng trong bài học, có thể đặt hai hướng vào một lớp minh họa. Đây là Java bình thường, không phụ thuộc API analyzer cụ thể:

```java
final class AnalyzerRegressionFixtures {
    static int safeCorrelation(boolean flag) {
        String value = flag ? null : "ready";
        if (flag) {
            return 0;
        }
        return value.length(); // EXPECT-NO-WARN: NULL_DEREFERENCE
    }

    static int unsafeCorrelation(boolean flag) {
        String value = flag ? null : "ready";
        if (!flag) {
            return 0;
        }
        return value.length(); // EXPECT-WARN: NULL_DEREFERENCE
    }

    static final class Box {
        String text;
        Box(String text) { this.text = text; }
    }

    static int unsafeAlias() {
        Box first = new Box("ready");
        Box alias = first;
        alias.text = null;
        return first.text.length(); // EXPECT-WARN: NULL_DEREFERENCE
    }

    static int safeNoAlias() {
        Box first = new Box("ready");
        Box other = new Box("other");
        other.text = null;
        return first.text.length(); // EXPECT-NO-WARN: NULL_DEREFERENCE
    }

    static int repairedAlias() {
        Box first = new Box("ready");
        Box alias = first;
        alias.text = null;
        String snapshot = first.text;
        return snapshot == null ? 0 : snapshot.length();
        // EXPECT-NO-WARN: NULL_DEREFERENCE
    }
}
```

**Các comment `EXPECT-WARN` và `EXPECT-NO-WARN` là quy ước của bộ test giả định**, không phải annotation hay chỉ thị mà một analyzer Java bất kỳ tự hiểu. Hệ thống kiểm thử phải **đọc và đối chiếu kỳ vọng** hoặc định nghĩa một manifest tương đương.

Một nhóm kết quả mong đợi:

| Phương thức | Chạy Java có NPE do receiver null? | Kỳ vọng rule `NULL_DEREFERENCE` |
|---|---|---|
| `safeCorrelation` | Không, với cả hai giá trị `boolean` | **0 finding** tại dereference |
| `unsafeCorrelation` | Có, khi `flag=true` | **Có finding** tại dereference |
| `unsafeAlias` | Có, không cần tham số | **Có finding** |
| `safeNoAlias` | Không | **0 finding** |
| `repairedAlias` | Không, dùng guard trước dereference | **0 finding** |

Đối với rule “possible NPE”, kỳ vọng **có finding** không có nghĩa every invocation đều lỗi: `unsafeCorrelation(false)` trả 0 mà không ném ngoại lệ. Chỉ cần **tồn tại một đường hợp lệ** gây NPE.

## 7. Tách kiểm thử hành vi Java khỏi kiểm thử bộ phát hiện

Ta có thể viết JUnit Jupiter 5 để kiểm tra **hành vi runtime của fixture**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AnalyzerRegressionFixturesRuntimeTest {
    @Test
    void safeBranchNeverDereferencesNull() {
        assertEquals(0, AnalyzerRegressionFixtures.safeCorrelation(true));
        assertEquals(5, AnalyzerRegressionFixtures.safeCorrelation(false));
    }

    @Test
    void realCounterexamplesThrow() {
        assertThrows(
            NullPointerException.class,
            () -> AnalyzerRegressionFixtures.unsafeCorrelation(true)
        );
        assertThrows(
            NullPointerException.class,
            () -> AnalyzerRegressionFixtures.unsafeAlias()
        );
    }

    @Test
    void independentAndRepairedCasesAreSafe() {
        assertEquals(5, AnalyzerRegressionFixtures.safeNoAlias());
        assertEquals(0, AnalyzerRegressionFixtures.repairedAlias());
    }
}
```

Đây là **kiểm thử chứng cứ**:

- `safeCorrelation` dùng đầu vào `boolean`, chỉ có hai giá trị; cùng với mã không có dữ liệu ngoại sinh, test bao phủ toàn bộ miền tham số của phương thức nhỏ này.
- `assertThrows` chứng minh một đường gây lỗi thực ở các phương thức buggy.
- `repairedAlias` minh họa một hợp đồng sửa lỗi: khi `text=null`, trả 0. Trong dự án thật phải định nghĩa **kết quả mong muốn** trước khi chọn giá trị fallback.

**Nhưng JUnit này chưa kiểm thử analyzer.** Nếu analyzer bị tắt hoàn toàn, mọi test JUnit vẫn có thể PASS. Muốn tạo hồi quy cho FP/FN, bắt buộc có **một bước chạy scanner và so findings với oracle**.

### Hai lớp test không thể thay thế nhau

```text
     Mã Java của fixture
          /       \
         v         v
   Runtime tests   Analyzer tests
     (JUnit)        (rule/flow)
         |              |
    Lỗi thật?       Có warning đúng?
         \              /
          v            v
       Đối chiếu bằng chứng
```

Trong ứng dụng production đã sửa, test hồi quy lý tưởng xác nhận **hành vi đúng sau sửa**. Trong bộ kiểm thử chính analyzer, **giữ một fixture cố ý có bug** là cần thiết để đo khả năng phát hiện.

## 8. Oracle cho analyzer: không chỉ “có bao nhiêu cảnh báo”

Một **oracle** là quy tắc xác định kết quả mong đợi. Với analyzer, một oracle yếu kiểu:

```text
expected_findings_total = 2
```

không đủ. Nếu checker bỏ sót hai lỗi thật và báo hai cảnh báo dư ở vị trí khác, tổng vẫn là 2.

Oracle hữu ích hơn phải ràng buộc:

1. **Rule ID hoặc họ rule** được kiểm.
2. **Phạm vi fixture/method** mà finding phải xuất hiện hoặc không xuất hiện.
3. **Vị trí/biểu thức** được cảnh báo, lý tưởng bằng anchor bền vững hơn số dòng.
4. **Loại luồng**, nếu có, như nullness receiver hoặc source→sink.
5. **Trạng thái chạy hoàn chỉnh**: analyzer thực sự đã xử lý fixture.
6. **Phiên bản cấu hình** để ý nghĩa rule không bị đổi ngầm.

### Ví dụ manifest kỳ vọng (định dạng do bộ harness tự định nghĩa)

```yaml
# Đây là mẫu oracle, KHÔNG phải config chuẩn của một sản phẩm.
suite: "java-nullness-regression"
rule: "NULL_DEREFERENCE"
source: "AnalyzerRegressionFixtures.java"
require_analysis_complete: true

cases:
  - method: "safeCorrelation(boolean)"
    expected: "absent"
    anchor: "return value.length()"
    reason: "guard preserves relation with flag"

  - method: "unsafeCorrelation(boolean)"
    expected: "present"
    anchor: "return value.length()"
    reason: "flag=true yields null receiver"

  - method: "unsafeAlias()"
    expected: "present"
    anchor: "return first.text.length()"
    reason: "alias writes same heap object"

  - method: "safeNoAlias()"
    expected: "absent"
    anchor: "return first.text.length()"
    reason: "two distinct runtime objects"

  - method: "repairedAlias()"
    expected: "absent"
    anchor: "snapshot.length()"
    reason: "null guard before dereference"
```

Trong ví dụ có những `anchor` giống nhau ở các phương thức khác. Vì vậy **không được match bằng chuỗi anchor một mình**; cần kết hợp **phương thức, file và rule** để tránh nhầm.

### Khi analyzer xuất báo cáo có cấu trúc

Nếu công cụ có JSON/SARIF/XML, bộ test có thể parse các trường thích hợp. Một finding lý tưởng có:

```text
ruleId
sourcePath
methodOrSymbol
primaryLocation
message
flowPath (nếu rule hỗ trợ)
suppressionState
analysisCompletion
```

Không phải công cụ nào cũng cung cấp tất cả trường. Khi thiếu method/symbol, harness có thể ánh xạ vị trí code vào phạm vi method dựa trên AST hoặc line span cố định của fixture. **Đừng giả định schema chung của mọi sản phẩm**.

## 9. Thiết kế bộ so khớp finding để tránh PASS giả

Một bộ kiểm thử chất lượng có thể dùng logic khái niệm:

```text
INPUT:
  source fixture F
  oracle O
  analyzer executable + config C

1. Build/resolve F theo đúng JDK, dependencies.
2. Chạy analyzer với C; thu report và trạng thái hoàn thành.
3. Nếu error, timeout, skipped, thiếu classpath -> FAIL/INCOMPLETE.
4. Parse diagnostics, chuẩn hóa path và rule ID.
5. Với mỗi case:
   - expected PRESENT: tìm finding R đúng method/anchor.
   - expected ABSENT: xác nhận không có finding R đúng method/anchor.
6. Đảm bảo rule thật sự ENABLED và scope chứa fixture.
7. Kiểm tra positive control để phát hiện scanner im lặng.
8. Báo PASS khi mọi điều kiện đều đúng.
```

**Đây là pseudocode mô tả harness**, không phải lệnh hay API có sẵn của bất kỳ analyzer nào.

### Ba tình huống cần làm test FAIL dù báo cáo rỗng

1. **Rule bị tắt:** các test `expected: absent` sẽ pass giả.
2. **File bị exclude:** analyzer không đọc fixture nên không có warning.
3. **Analyzer timeout hoặc parse lỗi nhưng trả report rỗng:** thiếu findings không được xem là chứng minh an toàn.

Một harness đúng phải phân biệt **“đã phân tích và không phát warning”** với **“không có dữ liệu phân tích”**.

### Vị trí có thể di chuyển nhưng ý nghĩa vẫn giữ nguyên

Nếu chỉ kiểm “dòng 42 phải có warning”, thêm một comment trên đầu file có thể làm test hỏng dù analyzer vẫn đúng. Có thể:

- Match bằng **rule + symbol + expression anchor**.
- Dùng marker/comment được harness chuyển thành vùng code.
- Dùng fingerprint có cấu trúc của finding nếu công cụ hỗ trợ.
- Kiểm cụ thể đường nullness hay source→sink để giảm nhầm từ finding khác.

Khi test đã bảo vệ đúng ngữ nghĩa, **không nên làm yếu kỳ vọng chỉ vì output format thay đổi**; hãy cập nhật bộ chuyển đổi report một cách có kiểm soát.

## 10. Bộ ma trận nhiều loại lỗi giúp kiểm tra hai chiều

Một rule đơn giản không đại diện toàn bộ analyzer. Nên mở rộng bộ fixture theo **nguyên nhân gốc**:

| Chủ đề | Ca an toàn — expected absent | Ca có lỗi — expected present | Lỗi của analyzer thường được phát hiện |
|---|---|---|---|
| **Nullness / guard** | Nhánh null trả sớm trước dereference | Đường thật đi đến `s.length()` khi `s=null` | Quên điều kiện đường đi |
| **Heap / alias** | Hai `new` riêng, sửa một đối tượng | `b=a` rồi sửa qua `b` và đọc qua `a` | Gộp dư hoặc bỏ mất alias |
| **Mảng** | `a[0]=null`, `a[1]="ok"`, chỉ đọc `a[1]` | Đọc `a[0].length()` | Gộp phần tử hoặc strong update sai |
| **Tràn số `int`** | Nhánh lỗi bị guard loại thật | Tràn số làm nhánh lỗi trở nên khả thi | Dùng số nguyên toán học sai JVM |
| **Interprocedural** | Caller ràng buộc non-null trước callee | Callee thực có thể trả null cho một input | Summary/call graph quá lạc quan |
| **Đa hình** | Caller chỉ nhận implementation an toàn đã chứng minh | Caller nhận implementation trả null | CHA/RTA/points-to quá rộng hoặc quá hẹp |
| **Resource** | Mở và đóng cùng resource qua alias | Đường thoát thật bỏ sót `close()` | Mất ownership/alias/exception edge |
| **Taint/SQL** | `PreparedStatement` bind giá trị | Nối input không tin cậy thành cú pháp SQL | Mô hình source/sink/sanitizer |
| **Concurrency** | Thread confinement hoặc happens-before rõ | Hai luồng truy cập xung đột không HB | Thiếu mô hình thread/lock/alias |

Không nhất thiết thêm hàng trăm fixture từ đầu. **Một cặp nhỏ, độc lập và có giải thích rõ** cho mỗi lần sửa analyzer sẽ tạo bộ regression ngày càng có giá trị.

### Chọn ca “biên sát nhau”

Hai case chỉ khác một chi tiết mang tính quyết định thường có **giá trị chẩn đoán cao**:

```java
// An toàn theo nullness cho đường này:
if (value == null) return 0;
return value.length();

// Có đường NPE:
if (value != null) return 0;
return value.length();
```

Nếu cả hai đều bị báo, checker quá bảo thủ. Nếu cả hai đều im lặng, checker có thể bỏ sót bug. Một cặp giúp nhìn ra **hướng sai**, không chỉ trạng thái PASS/FAIL.

## 11. Hồi quy cho false negative do tràn số nguyên Java

Ví dụ thường bị bỏ sót nếu analyzer mô hình `int` như số nguyên không tràn:

```java
final class OverflowDetection {
    static int trulyUnsafe(int value) {
        if (value + 1 < value) {
            int divisor = 0;
            return 10 / divisor; // Có thể tới trong Java int.
        }
        return 1;
    }

    static int trulySafe(int value) {
        if (value > 0 && value < 100) {
            int divisor = value + 1;
            return 10 / divisor; // divisor trong [2,100].
        }
        return 0;
    }
}
```

Ở `trulyUnsafe(Integer.MAX_VALUE)`:

```text
value     =  2147483647
value + 1 = -2147483648
(value + 1 < value) == true
10 / 0 -> ArithmeticException
```

Kỳ vọng:

- `trulyUnsafe`: **có finding** `DIVIDE_BY_ZERO` ở biểu thức `10/0` vì có đường thực tới đó.
- `trulySafe`: **không finding chia cho 0** ở `10/divisor` trong nhánh với ràng buộc đã nêu.

Nếu solver chỉ dùng `\mathbb Z`, điều kiện `value+1<value` bị coi là không thể và checker bỏ sót FN. Fixture phải nêu **ngữ nghĩa số nguyên 32-bit của Java**, không chỉ tên rule.

### Kiểm thử runtime cho điểm biên

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class OverflowDetectionRuntimeTest {
    @Test
    void maxIntIsAConcreteCounterexample() {
        assertThrows(
            ArithmeticException.class,
            () -> OverflowDetection.trulyUnsafe(Integer.MAX_VALUE)
        );
    }
}
```

Test này xác nhận một witness thật. Nó **không phải** kiểm thử analyzer; vẫn cần oracle expected-present khi chạy scanner.

## 12. Hồi quy cho cảnh báo bảo mật: source, sink và mô hình thư viện

Trong phân tích dữ liệu không tin cậy, nhãn FP/FN phụ thuộc **rule**. Ví dụ với rule:

> “Phát cảnh báo khi chuỗi không tin cậy được dùng để xây dựng **cú pháp SQL động** tại sink JDBC.”

Một cặp:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlFixtures {
    // Negative case cho rule SQL injection ở thao tác bind tham số:
    static void parameterized(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }

    // Positive case: input đi vào cú pháp SQL qua nối chuỗi.
    static void concatenated(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

**Giả định của oracle:** `rawId` là dữ liệu không tin cậy, ví dụ truyền từ HTTP request tới hai phương thức. Nếu analyzer chỉ quét hai phương thức với tham số thông thường và không gắn nhãn source cho `rawId`, nó có thể không báo; điều đó phản ánh **thiếu khai báo nguồn trong fixture**, không tự là FN của engine.

Kỳ vọng cho rule trên:

| Ca | Kỳ vọng | Lý do |
|---|---|---|
| `parameterized` | **Absent** | Giá trị được bind vào placeholder, không nối thành cú pháp SQL ở vị trí này |
| `concatenated` | **Present** | Dữ liệu không tin cậy tham gia câu SQL động tại sink |

**Không kết luận quá mức:** `PreparedStatement` không tự giải quyết authorization; một taint finding đúng rule không đồng nghĩa đã chứng minh exploit thành công trên production. Nếu đổi rule sang “mọi truy vấn có dùng dữ liệu nhạy cảm mà chưa kiểm quyền”, oracle sẽ khác.

### Muốn kiểm thử xuyên module?

Có thể đưa source vào module `api`, bước truyền `rawId` vào `service` và sink vào `repository`. Khi đó fixture phải giữ:

- Cấu trúc module và quan hệ build.
- Summary/call graph đủ theo lời gọi.
- Model source/sink của framework và JDBC.
- Dependency/JDK tương ứng.

Không nên chỉ thêm đường truyền tên biến rồi giả định analyzer **tự suy ra source không tin cậy**. Oracle phải nêu input và trust boundary.

## 13. Hồi quy lỗi tài nguyên và ngoại lệ

Một số FN chỉ xuất hiện trên **đường ngoại lệ**, không phải đường return bình thường:

```java
import java.io.IOException;
import java.io.InputStream;

final class ResourceFixture {
    static int unsafeRead(InputStream input) throws IOException {
        int first = input.read();
        if (first == -1) {
            throw new IOException("empty");
        }
        input.close();
        return first;
    }
}
```

**Cần định nghĩa hợp đồng ownership:** giả sử phương thức **nhận quyền sở hữu `input` và phải đóng nó trên mọi đường**. Khi `read()` trả `-1`, đường ném ngoại lệ **không đi tới `close()`**. Ngoài ra, bản thân `read()` có thể ném `IOException` trước khi gọi `close()`.

Đây là fixture dương cho một rule “resource owner phải được close trên mọi đường thoát”.

Biến thể minh họa cách duy trì close trên đường bình thường và ngoại lệ:

```java
static int safeRead(InputStream input) throws IOException {
    try (InputStream owned = input) {
        int first = owned.read();
        if (first == -1) {
            throw new IOException("empty");
        }
        return first;
    }
}
```

`try-with-resources` đóng resource theo cơ chế Java ngay cả khi thân ném ngoại lệ, với giả định `input` hợp lệ và sở hữu được chuyển cho method. Không nhầm “có lời gọi close” với việc **đóng thành công mọi tài nguyên trong mọi trường hợp hệ thống**: `close()` có thể ném lỗi, quyền sở hữu có thể khác và rule có thể được định nghĩa khác.

### Giá trị hồi quy của cặp này

- **Present** ở `unsafeRead` với contract ownership.
- **Absent** ở `safeRead` cho rule tương ứng.
- Gắn cặp với một đường runtime/exception test nếu cần kiểm chứng hành vi.
- Nếu tool chỉ phân tích đường hoàn tất bình thường, positive fixture có thể phát hiện một false negative của engine.

## 14. Hồi quy concurrency: không dựa vào may rủi của scheduler

Các bug concurrency có thể không xảy ra trong hàng trăm lần kiểm thử dù mã vẫn thiếu đồng bộ.

```java
final class CounterFixture {
    private int count;

    void increment() {
        count++; // Read-modify-write không atomic.
    }

    int get() {
        return count;
    }
}
```

Với nhiều luồng dùng **cùng một `CounterFixture`**, đây là ca dương cho rule lost update hoặc shared-field data race nếu mô hình luồng phù hợp.

Nhưng một test:

```text
start two threads
each calls increment()
assert count == 1
```

**không phải hồi quy runtime đáng tin**: có lịch cho kết quả 2, có lịch cho kết quả 1. Một test không tìm thấy lost update không chứng minh mã an toàn.

### Hai hướng kiểm chứng

1. **Regression tĩnh:** fixture có entry point tạo các luồng dùng chung đối tượng; oracle yêu cầu analyzer phát đúng rule về race/lost update.
2. **Kiểm thử điều khiển lịch:** dùng `CountDownLatch`, barrier hoặc scheduler thử nghiệm để ép hai luồng cùng đọc giá trị cũ trước khi ghi, rồi xác nhận một lịch gây lost update.

Một ca an toàn tương ứng có thể dùng `AtomicInteger.incrementAndGet()`. Tuy nhiên chỉ kiểm trên một biến atomic **không chứng minh an toàn cho bất biến nhiều biến**.

**False positive concurrency** thường xuất hiện khi công cụ tưởng một đối tượng thread-confined được chia sẻ, hoặc không nhận ra quan hệ `join` / monitor / volatile. Bộ fixture cần nêu rõ **thread entry points, alias và synchronization** chứ không chỉ copy một phương thức vào test.

## 15. Tránh “sửa FP bằng cách tắt rule” và “sửa FN bằng báo mọi nơi”

Hai lỗi xử lý phổ biến:

**Sai lầm A — Dập false positive:**

```text
Trước: safeCorrelation bị báo, unsafeCorrelation được báo
Sửa:  tắt toàn bộ NULL_DEREFERENCE
Sau:  không ca nào bị báo
```

Kiểm thử chỉ có `safeCorrelation` sẽ **PASS giả**. Kiểm thử thêm `unsafeCorrelation` hoặc `unsafeAlias` sẽ **FAIL**, vì mất cảnh báo thật.

**Sai lầm B — Dập false negative:**

```text
Trước: realBug không được báo
Sửa:  đánh dấu mọi .length() là có thể NPE
Sau:  realBug được báo; safeCorrelation cũng bị báo
```

Kiểm thử chỉ có `realBug` sẽ **PASS giả**. Khi kèm safe fixture, test sẽ **FAIL**, vì độ chính xác giảm.

### Ma trận yêu cầu sau khi sửa

| Ca | Trước khắc phục giả định | Sau khi khắc phục đúng |
|---|---|---|
| Safe từng có FP | Cảnh báo sai | **Không cảnh báo** |
| Bug từng có FN | Không cảnh báo | **Có cảnh báo** |
| Bug đã được phát hiện đúng | Có cảnh báo | **Vẫn có cảnh báo** |
| Case an toàn khác | Không cảnh báo | **Vẫn không cảnh báo** |

Việc so sánh phải dựa trên **rule và vị trí liên quan**, không chỉ tổng số findings của toàn repository.

## 16. Tăng sức mạnh bằng kiểm thử biến hình (*metamorphic testing*)

Nhiều khi ta khó tạo ground truth cho mọi chương trình lớn. **Metamorphic testing** sử dụng một biến đổi mà ta biết nó giữ nguyên hoặc thay đổi một thuộc tính theo cách dự đoán được.

Ví dụ các phép biến đổi hữu ích:

| Biến đổi | Kỳ vọng | Điều kiện phải giữ |
|---|---|---|
| Đổi tên biến cục bộ | Kỳ vọng rule không thay đổi | Không làm đổi binding hoặc reflection dựa tên |
| Thêm comment/đổi định dạng | Cùng finding theo rule/vị trí logic | Không đổi ngữ nghĩa code |
| Đổi `if (flag) return 0;` thành nhánh tương đương | Case safe vẫn không cảnh báo | Giữ nguyên điều kiện đường đi |
| Trích xuất logic ra phương thức con | Kỳ vọng NPE vẫn được phát hiện | Giữ nguyên hợp đồng, side effect và entry point |
| Đổi hai `new` riêng thành `b=a` | Kỳ vọng **thay đổi** từ no-alias sang alias | Phép ghi/đọc cùng trường được giữ |
| Thêm guard `if (s==null) return;` trước dereference | Kỳ vọng warning được loại | Không có cập nhật lại `s` giữa guard và đọc |

Không phải biến đổi nào trông “tương đương” cũng giữ ngữ nghĩa Java:

- Đổi thứ tự biểu thức có **side effect** có thể thay hành vi.
- Thay toán tử số học có thể đổi **overflow**.
- Refactor gọi phương thức có thể đổi **dynamic dispatch**.
- Thêm `synchronized` thay đổi lịch chạy đa luồng.

Vì vậy, mỗi metamorphic relation phải dựa trên **ngữ nghĩa thực**, không chỉ cảm giác cú pháp tương đương.

### Một test biến hình cho alias

Xuất phát từ:

```java
Box a = new Box("ready");
Box b = new Box("other");
b.text = null;
return a.text.length();
```

và đổi **duy nhất** dòng tạo `b`:

```java
Box b = a;
```

Khi ấy `b.text=null` bắt đầu ảnh hưởng `a.text`. Nếu analyzer không thay đổi kết luận nullness, có khả năng engine **không phân biệt no-alias với must-alias** đúng như cần thiết.

## 17. Mutation testing cho chính bộ rule

Trong kiểm thử ứng dụng, *mutation testing* thường cố ý sửa mã để xem test có phát hiện khác biệt hay không. Với static analyzer, ta cũng có thể:

1. Bắt đầu từ **fixture an toàn**.
2. Tạo một bản **cố ý đưa vi phạm vào** trong môi trường thử nghiệm.
3. Xác minh analyzer phát hiện finding phù hợp.
4. Giữ nguyên bản an toàn làm negative control.

Ví dụ:

```java
// Bản an toàn:
if (name == null) return 0;
return name.length();

// Mutation có chủ đích:
if (name != null) return 0;
return name.length();
```

Phiên bản thứ hai **có thể NPE khi `name=null`**. Nếu analyzer vẫn không báo, mutation đã “sống sót” qua rule: có thể là một FN hoặc phạm vi test chưa được cấu hình đúng.

**Không đưa mutant nguy hiểm vào artifact production**. Giữ mutation trong fixture kiểm thử được cô lập và đảm bảo job báo rõ bản nào là nguồn, bản nào là biến thể cố ý sai.

### Mutation score không thay thế soundness/completeness

Tỷ lệ mutant được phát hiện phản ánh một tập biến đổi **cụ thể**. Nó không chứng minh engine phát hiện mọi bug Java hoặc không có false positive. Tập mutant không hợp lệ, không compile hoặc không thể tới cũng cần được loại/ghi riêng.

## 18. Khi test cần cập nhật vì tool, JDK hoặc rule thay đổi

Một regression có thể thất bại dù source fixture không đổi. Trước khi quyết định sửa oracle, hãy so:

- **Commit/snapshot** của fixture và trạng thái working tree.
- **JDK dùng compile** và JDK chạy analyzer; Java language level.
- **Analyzer engine, plugin, rule pack, annotation model** và profile.
- **Resolved dependencies/JAR** và nguồn code generated.
- **Detection scope**: full/incremental, source/bytecode, module, entry point.
- **Reporting scope**: findings được ẩn do baseline, suppression hoặc chỉ mã thay đổi.
- **Giới hạn thời gian/bộ nhớ**, timeout, các phần bị skip và trạng thái cache.
- **Cơ sở dữ liệu security rule/advisory** nếu scanner lấy dữ liệu cập nhật từ server.

### Vì sao chỉ so số dòng dễ sinh nhiễu?

```text
Run 1: warning tại dòng 40
Run 2: warning tại dòng 42 (do thêm hai dòng comment)
```

Nếu rule/method và biểu thức nguy hiểm giữ nguyên, đây có thể chỉ là **thay đổi tọa độ nguồn**. Bộ so finding nên dùng symbol/anchor phù hợp thay vì kết luận warning đã mất và có warning mới.

### Khi nào được đổi oracle?

**Có**, khi:

1. **Đặc tả rule thay đổi có chủ đích**, có phê duyệt và migration rõ ràng.
2. Phân tích sâu hơn chứng minh nhãn ground truth cũ sai.
3. Phiên bản Java hoặc hợp đồng thư viện thay đổi làm **bản chất ca thử** khác đi.

**Không nên** đổi oracle chỉ để làm CI xanh khi:

- Scanner bỏ sót warning cũ mà không có lý giải.
- Rule bị disable hoặc file bị exclude.
- Report không đầy đủ, timeout, parser error.
- Baseline mới đã vô tình suppress chính finding regression.

Một kiểm thử đáng tin nên lưu **lý do/issue** khi expectation được thay đổi.

## 19. Tổ chức pipeline CI cho regression analyzer

Một pipeline minh họa:

```text
Checkout pinned fixture commit
            |
            v
Resolve JDK + dependencies + build
            |
            v
JUnit: xác nhận witness và safe cases
            |
            v
Static analyzer: FULL scan bộ fixtures
            |
            v
Parse report + verify run COMPLETE
            |
            v
Assert EXPECT-PRESENT / EXPECT-ABSENT
            |
            v
Store report + manifest + rule versions
            |
        PASS / FAIL
```

Nếu dự án dùng Gradle, các lệnh **minh họa**, không phải task Gradle built-in bắt buộc:

```bash
# Giả sử dự án đã cấu hình JUnit và một task analyzer:
./gradlew --no-daemon clean test
./gradlew --no-daemon staticAnalysisRegression
```

Không chạy những lệnh này trong bài học. `staticAnalysisRegression` chỉ là **tên task giả định**, phải được cấu hình bởi dự án hoặc thay bằng CLI thực tế của công cụ.

### Quality gate đề xuất

Cho bộ fixture nhỏ và chuyên biệt, một gate nghiêm ngặt có thể yêu cầu:

1. Mọi fixture **compile và được analyzer xử lý**.
2. Analyzer **hoàn tất**, không timeout/incomplete.
3. Mọi **expected-present** xuất hiện đúng rule/vị trí.
4. Mọi **expected-absent** không xuất hiện finding tương ứng.
5. Không có **rule disable, hidden suppression hoặc filter** làm sai phép đánh giá.
6. Báo cáo và metadata được lưu để giải thích thất bại.

**Tách regression suite khỏi policy changed-code gate:** một negative fixture không được coi là “không có warning” chỉ vì code của nó không nằm trong PR. Suite regression cần đọc **đầy đủ** các fixture.

### Những chỉ số có thể theo dõi

| Chỉ số | Cách hiểu | Không suy ra được |
|---|---|---|
| Số regression fixtures PASS | Bộ tình huống đã có oracle hoạt động như kỳ vọng | Analyzer đúng với mọi chương trình |
| FP regression failures | Cảnh báo quay lại trên ca an toàn | Mọi cảnh báo khác là FP |
| FN regression failures | Finding biến mất trên ca lỗi thật | Mọi lỗi còn lại đều được phát hiện |
| Coverage của rule/kiểu tình huống | Những họ semantic đã có test | Formal soundness/completeness |
| Số case skipped/UNKNOWN | Phần chưa được xác minh | Không thể coi là PASS |

## 20. Khi nào giữ một lỗi chưa sửa dưới dạng known limitation?

Trong thực tế, có thể có một FN rất khó sửa ngay hoặc một FP đòi mô hình heap tốn chi phí. Điều quan trọng là **không làm nó biến mất khỏi quá trình theo dõi**.

Các trạng thái nên phân biệt:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Active regression** | Hành vi đã sửa; mỗi lần chạy phải đạt oracle | CI fail khi mất kết quả |
| **Known false positive** | Case an toàn đã xác minh nhưng chưa có bản sửa engine | Ghi issue, model limitation, phạm vi |
| **Known false negative** | Case lỗi thật nhưng engine hiện không bắt được | Ghi issue và ưu tiên, tránh tuyên bố coverage đầy đủ |
| **Expected failure** | Test được đánh dấu tạm thời chưa đạt, có issue theo dõi | Khi bất ngờ PASS, phải xem xét và chuyển thành active |
| **Unsupported/incomplete** | Tool chưa hỗ trợ ngữ nghĩa hoặc không hoàn tất | Không thống kê như TP/TN đã xác minh |

Một test từng biết đang fail có thể được lưu **tách khỏi gate chính**; nhưng phải có cảnh báo khi nó bất ngờ bắt đầu PASS hoặc khi tình trạng kéo dài mà không được đánh giá lại.

### Không dùng suppression để giả làm sửa lỗi

Một annotation suppress hoặc baseline có thể ẩn finding nhưng không chứng minh mô hình đã chính xác hơn. Đặc biệt, đối với **FN regression**, suppression không liên quan đến việc phát hiện lỗi thật; còn với **FP regression**, suppression có thể làm test “expected absent” pass giả.

Nên chạy suite bằng profile đã kiểm soát suppression hoặc ghi rõ rằng test đang kiểm tra **một cơ chế suppress riêng**, không kiểm tra độ chính xác phát hiện.

## 21. Bài tập tự kiểm tra

Với mỗi tình huống, hãy nêu **kỳ vọng của analyzer**, **bằng chứng cần lưu** và **loại lỗi hồi quy** nếu kết quả đổi.

### Bài A — Cảnh báo sai do guard

```java
static int a(boolean flag) {
    String value = flag ? null : "ok";
    if (flag) return 0;
    return value.length();
}
```

Analyzer từng báo NPE ở `value.length()`. Sau khi sửa engine, regression nên yêu cầu gì?

### Bài B — Đối chứng cho bài A

```java
static int b(boolean flag) {
    String value = flag ? null : "ok";
    if (!flag) return 0;
    return value.length();
}
```

Có input gây NPE không? Nếu không còn finding sau khi sửa bài A, điều đó báo hiệu gì?

### Bài C — Alias bị bỏ sót

```java
static int c() {
    Box a = new Box("ok");
    Box b = a;
    b.text = null;
    return a.text.length();
}
```

Ca này kỳ vọng present hay absent? Kiểm thử runtime nào xác nhận ground truth?

### Bài D — Hai đối tượng độc lập

```java
static int d() {
    Box a = new Box("ok");
    Box b = new Box("other");
    b.text = null;
    return a.text.length();
}
```

Nếu công cụ phát NPE tại `a.text.length()` vì gộp đối tượng, đó là regression theo chiều nào?

### Bài E — Cùng số lượng finding

Hai run đều có đúng 2 finding. Run đầu báo đúng `unsafeAlias` và `unsafeCorrelation`; run sau báo `safeCorrelation` và `safeNoAlias`. Bộ test chỉ so tổng số có phát hiện lỗi không?

### Bài F — Rule bị tắt

Sau một cập nhật profile, mọi positive fixture và negative fixture đều không có warning. Nếu suite chỉ chứa `expected absent` thì kết quả ra sao? Vì sao nguy hiểm?

### Bài G — Analyzer timeout

Scanner dừng trước khi phân tích `unsafeAlias` và tạo báo cáo rỗng. Có được coi test `safeCorrelation expected absent` là PASS hoàn chỉnh không?

### Bài H — Overflow

```java
static int h(int x) {
    if (x + 1 < x) return 10 / 0;
    return 1;
}
```

Với Java `int`, input nào gây lỗi? Bộ rule dùng số nguyên vô hạn có thể phát sinh FN thế nào?

### Bài I — Tại sao JUnit chưa đủ?

Một JUnit test dùng `assertThrows(NullPointerException.class, AliasRegression::realBug)` đạt. Có thể kết luận analyzer đã sửa FN không?

### Bài J — Prepared statement

Một analyzer báo SQL injection ở `PreparedStatement.setString(1, rawId)` cho truy vấn có `?` hợp lệ, trong khi rule định nghĩa nguy cơ **nối input vào cú pháp SQL**. Hãy xác định kỳ vọng regression; cần bổ sung case nào?

### Bài K — Đổi annotation/suppression

Một test “không warning” bắt đầu PASS sau khi thêm suppression. Vì sao đây chưa phải bằng chứng analyzer khắc phục FP?

### Bài L — Metamorphic test

Đổi `Box b = new Box("other")` thành `Box b = a` nhưng giữ `b.text=null; a.text.length();`. Kỳ vọng về khả năng NPE thay đổi thế nào?

### Bài M — Changed-code gate

CI chỉ hiển thị finding trên dòng sửa, còn toàn bộ fixture không đổi. Vì sao cần phân biệt changed-code gate với regression suite?

### Bài N — Runtime bug đã sửa

Sau khi sửa `unsafeAlias` bằng cách xử lý `null`, nên giữ test nào trong bộ kiểm thử ứng dụng và test nào trong bộ kiểm thử analyzer?

### Bài O — “Không tìm thấy lỗi” không phải oracle

Một nhóm không có tài liệu hợp đồng, không biết input có thể null hay không, nhưng gắn nhãn warning là FP vì các test hiện có không crash. Thiếu bước nào trước khi tạo regression?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Absent** cho rule NPE tại dereference này. Hai nhánh chứng minh `flag=false` khi tới `length()` nên `value="ok"`. |
| **B** | `flag=true` gây NPE. Regression **present**; nếu warning biến mất, engine có nguy cơ **FN** hoặc rule bị tắt. |
| **C** | **Present**. `b==a`; ghi null qua `b` rồi đọc qua `a` gây NPE. `assertThrows` chứng minh witness runtime. |
| **D** | **Absent**. Hai đối tượng độc lập; báo NPE ở `a` do gộp heap là **FP regression**. |
| **E** | **Không**. Tổng bằng nhau nhưng hai TP biến mất và hai FP xuất hiện. Phải so rule/method/anchor. |
| **F** | Suite âm tính có thể **PASS giả**. Cần positive control và xác minh rule enabled/scope complete. |
| **G** | **Không**. Report rỗng khi chưa phân tích xong là **INCOMPLETE/FAIL**, không phải chứng minh absent. |
| **H** | `Integer.MAX_VALUE`. `x+1` tràn về `Integer.MIN_VALUE` và nhánh đúng; mô hình `\mathbb Z` có thể loại sai nhánh, gây FN. |
| **I** | **Không**. JUnit chứng minh mã có lỗi; chỉ chạy **analyzer và assert finding** mới kiểm chứng việc sửa FN của engine. |
| **J** | **Absent** ở case bind parameter cho rule đã định; kèm **present** ở case nối chuỗi raw input vào `Statement.executeQuery`. |
| **K** | Suppression chỉ ẩn alert; chưa chứng minh transfer function/path analysis đã cải thiện. Cần chạy không suppression hoặc kiểm riêng cơ chế suppress. |
| **L** | Chuyển từ **an toàn** (hai đối tượng) sang **NPE thật** (must-alias). Kỳ vọng chuyển absent→present cho rule nullness. |
| **M** | Gate có thể ẩn finding chỉ vì fixture không đổi. Regression phải scan **toàn bộ fixture** và so report trước lọc theo changed lines. |
| **N** | Ứng dụng: test **hành vi mong muốn sau sửa**. Analyzer: giữ fixture buggy có chủ đích **expected present**, cùng bản an toàn **expected absent**. |
| **O** | Thiếu **ground truth và đặc tả rule/phạm vi**. Không crash trong test hữu hạn chưa chứng minh không có đường lỗi. |

## 22. Checklist kết thúc: một regression thực sự đáng tin có gì?

Trước khi gộp một bản sửa analyzer, hãy kiểm tra:

1. **Rule `R` được định nghĩa chính xác chưa?** Đang phát hiện lỗi runtime, mẫu code smell hay nguồn–sink bảo mật?
2. **Ground truth có bằng chứng độc lập chưa?** Đường đi, chứng minh an toàn nhỏ, ca JUnit tái hiện hoặc đặc tả nghiệp vụ.
3. **Có ca FP cũ expected-absent không?** Nó phải giữ nguyên nguyên nhân từng tạo cảnh báo sai.
4. **Có ca FN cũ expected-present không?** Nó phải giữ nguyên đường lỗi thật từng bị bỏ qua.
5. **Có positive control và negative control khác không?** Tránh tắt rule hoặc báo mọi nơi mà vẫn pass.
6. **Oracle có đủ rule + method + anchor/flow không?** Không chỉ tổng số warning hay số dòng dễ dịch chuyển.
7. **Fixture có được compile, nạp đúng classpath và quét đầy đủ không?** Skipped/timeout/UNKNOWN phải được phân biệt.
8. **Mọi annotation, summary, source/sink model có đúng tool và version không?** Không giả định các tên chung tự có tác dụng.
9. **Đã tách runtime tests khỏi analyzer tests chưa?** `assertThrows` không thay thế expected-present ở report.
10. **Có biến thể gần nhau để đo đúng nguyên nhân chưa?** Guard đảo chiều, must-alias/no-alias, query bind/nối chuỗi.
11. **Báo cáo đã chuẩn hóa nhưng giữ provenance chưa?** Commit, analyzer/rules version, source/bytecode, JDK, scope.
12. **Suite có bị baseline, suppression hoặc changed-code filter che finding không?** Kiểm theo dữ liệu phân tích đầy đủ.
13. **Trường hợp chưa sửa có theo dõi issue riêng không?** Không tính known FN/FP hay incomplete như PASS.
14. **Có regression lâu dài trong CI không?** Mỗi lần nâng engine, đổi rule, dependency hoặc config đều chạy lại.
15. **Khi thay oracle có ghi lý do không?** Ground truth thay đổi phải có bằng chứng, không làm CI xanh bằng cách sửa expectation vô căn cứ.

**Ghi nhớ:** Hồi quy của **false positive** yêu cầu **không có finding đúng rule trên đoạn mã đã chứng minh an toàn**; hồi quy của **false negative** yêu cầu **có finding đúng rule tại đường lỗi thật trước đây bị bỏ qua**. Hai hướng phải được kiểm cùng nhau, bên cạnh kiểm thử hành vi Java, trạng thái hoàn thành của analyzer và cấu hình CI. Nhờ vậy một thay đổi không thể được coi là thành công chỉ vì **giảm số cảnh báo** hoặc **tăng số cảnh báo**: nó phải bảo vệ đồng thời **độ chính xác của cảnh báo, khả năng phát hiện lỗi thật và bằng chứng có thể tái lập**.
