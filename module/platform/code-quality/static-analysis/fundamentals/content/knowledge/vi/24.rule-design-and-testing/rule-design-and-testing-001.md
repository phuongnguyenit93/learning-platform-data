# Chuyển yêu cầu chất lượng thành thuộc tính kiểm tra cụ thể

## Mục tiêu học tập

“Code phải an toàn”, “không có lỗi null”, “kiến trúc phải sạch” hoặc “không để dữ liệu người dùng lọt vào SQL” là những mong muốn quan trọng, nhưng **chưa phải những quy tắc phân tích tĩnh có thể thực thi và kiểm tra kết quả**. Một công cụ không thể tự biết “sạch” nghĩa là gì trong dự án; người thiết kế phải chỉ ra đối tượng cần kiểm tra, trạng thái bị cấm, phạm vi, ngoại lệ, loại bằng chứng và mức bảo đảm mong muốn.

Bài thuộc chương **Thiết kế và kiểm thử luật** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Trọng tâm là quy trình chuyển **yêu cầu chất lượng → thuộc tính kỹ thuật → luật phân tích → bộ ca kiểm thử → cảnh báo và chính sách CI**, trên mã nguồn và bytecode Java. Bài nối các khái niệm về AST, CFG, luồng dữ liệu, diễn giải trừu tượng, đường gọi liên phương thức, quy tắc phát hiện lỗi và đọc false positive.

Sau bài này, bạn có thể:

- Phân biệt **mục tiêu chất lượng**, **đặc tả thuộc tính**, **luật phát hiện** và **chính sách xử lý cảnh báo**.
- Viết một thuộc tính dưới dạng **điều kiện rõ ràng, có phạm vi và phản ví dụ**, thay vì khẩu hiệu khó kiểm chứng.
- Xác định **đối tượng, sự kiện, đường đi, tiền điều kiện, giả định, ngoại lệ và tiêu chí vi phạm** của một rule.
- Chọn lớp phân tích phù hợp: token/AST, kiểu và symbol, bytecode, CFG, luồng dữ liệu, points-to, taint hoặc liên phương thức.
- Thiết kế bộ kiểm thử gồm **ca vi phạm, ca hợp lệ, ca biên, ca gây nhiễu và trường hợp ngoài phạm vi**.
- Giải thích khác biệt giữa **false positive**, **false negative**, **soundness**, **completeness**, **precision** và **recall**.
- Đánh giá kết quả thử rule trong IDE, Maven/Gradle và CI, tránh nhầm **“không có cảnh báo”** với **“thuộc tính đã được chứng minh đúng”**.
- Ghi nhận yêu cầu, rule ID, phiên bản, bằng chứng và quyết định ngoại lệ để bảo trì lâu dài.

## 1. Bốn tầng từ nhu cầu tới kết quả kiểm tra

Xét một mong muốn: “Không để domain phụ thuộc cơ sở dữ liệu cụ thể”.

Nó cần được chuyển thành nhiều tầng:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục tiêu chất lượng** | Tại sao cần thay đổi? | Giữ domain độc lập công nghệ lưu trữ |
| **Thuộc tính kiểm tra** | Phải đúng/không được xảy ra điều gì? | Không class nào trong `..domain..` phụ thuộc tĩnh vào `..infrastructure.persistence..` |
| **Luật phân tích** | Công cụ kiểm tra thuộc tính qua mô hình nào? | Import bytecode; phát hiện dependency từ class nguồn tới class đích |
| **Chính sách kết quả** | Vi phạm dẫn đến hành động gì? | Cảnh báo trong IDE, architecture test fail khi có dependency mới |

Nếu chỉ nói “domain sạch”, analyzer không có tiêu chí quyết định. Nếu chỉ bật một rule dựa trên **tên package** mà không hiểu kiến trúc, rule có thể bỏ qua một adapter nằm sai package hoặc báo sai một lớp composition root được phép ghép nối thành phần.

### 1.1. Chuỗi chuyển đổi có thể truy vết

```mermaid
flowchart TD
    B["Mục tiêu nghiệp vụ / chất lượng"] --> P["Thuộc tính có thể kiểm tra"]
    P --> S["Phạm vi, ngữ nghĩa, giả định"]
    S --> M["Mô hình AST / bytecode / CFG / data flow"]
    M --> R["Rule và điều kiện tạo finding"]
    R --> T["Fixture: hợp lệ, vi phạm, biên, gây nhiễu"]
    T --> O["Kết quả test rule và bằng chứng"]
    O --> G["Severity, triage, IDE / build / CI"]
    G --> F["Phản hồi để sửa đặc tả / rule"]
    F --> P
```

Điểm mấu chốt: **công cụ và ngưỡng là phương tiện**, không phải định nghĩa của thuộc tính cần bảo vệ. Nếu requirement đổi, phải xem lại rule; nếu rule đổi, phải xem liệu nó vẫn hiện thực đúng requirement hay không.

### 1.2. Phân biệt câu hỏi “có đúng?” và “đã được công cụ tìm thấy?”

Một thuộc tính có thể bị vi phạm dù analyzer không phát hiện: đó là **false negative** nếu trường hợp nằm trong phạm vi cam kết và có ground truth. Ngược lại, analyzer có thể báo đường vi phạm không khả thi: đó có thể là **false positive**.

Cả hai tình huống nhắc rằng **thuộc tính của chương trình** và **kết quả phân tích** không phải cùng một đối tượng.

## 2. Viết yêu cầu sao cho có thể bác bỏ

Một phát biểu có thể kiểm tra cần nêu một tình huống cụ thể mà nếu xảy ra, phát biểu sẽ **sai**.

**Quá mơ hồ:**

> “Dịch vụ không được có lỗi liên quan null.”

**Cụ thể hơn:**

> “Trong các phương thức production thuộc `com.example.orders.service..`, không tồn tại đường thực thi khả thi từ entrypoint được xét đến một phép dereference mà receiver có thể bằng `null`, theo hợp đồng nullness của tham số, trường và phương thức gọi.”

Câu này đã chỉ ra:

- **Phạm vi:** package và các phương thức production.
- **Đối tượng:** receiver tại một phép dereference.
- **Thuộc tính:** receiver không bằng null trên mọi đường khả thi đến phép dùng.
- **Giả định:** các hợp đồng nullness được tin cậy.
- **Bằng chứng phản ví dụ:** một đầu vào và đường đi khiến receiver null rồi bị dereference.

Vẫn cần làm rõ “entrypoint được xét”, ngoại lệ, reflection, code generated và mô hình các thư viện. Một rule tốt không nhất thiết kiểm chứng toàn bộ phát biểu mạnh nhất; nhưng **đặc tả phải minh bạch phần nào tool làm được**.

### 2.1. Mẫu câu hữu ích

```text
Trong [PHẠM VI],
với mọi [ĐỐI TƯỢNG hoặc ĐƯỜNG ĐI] thỏa [TIỀN ĐIỀU KIỆN],
không được [SỰ KIỆN/TRẠNG THÁI BỊ CẤM],
trừ [NGOẠI LỆ CÓ ĐỊNH NGHĨA],
theo [NGỮ NGHĨA VÀ MÔ HÌNH ĐƯỢC DÙNG].

Một phản ví dụ gồm [WITNESS] đủ để xác nhận vi phạm.
```

Ví dụ cho resource:

> “Với mọi resource `AutoCloseable` mà phương thức tạo ra và còn sở hữu, trên mỗi đường thoát bình thường hoặc ngoại lệ trong phạm vi kiểm tra, resource phải được đóng hoặc chuyển quyền sở hữu theo hợp đồng đã định.”

Đây là phát biểu mạnh hơn “mọi stream phải có lệnh `close()`” vì xét đường ngoại lệ và ownership.

### 2.2. Đừng dùng một phương tiện làm thay đặc tả

“Bắt buộc dùng `try-with-resources`” là một **quy tắc về mẫu code**. “Không rò rỉ tài nguyên do phương thức sở hữu” là một **thuộc tính vòng đời**. Hai điều liên quan nhưng không tương đương:

- Một method có thể đóng resource an toàn bằng cơ chế khác.
- `try-with-resources` giúp quản lý close nhưng không tự chứng minh mọi lần `close()` thành công.
- Một phương thức dùng resource do caller sở hữu không nên tự động đóng nếu hợp đồng quy định chỉ mượn.
- Một method có `close()` cuối thân vẫn có thể rò trên đường ném exception.

Chọn rule theo **mục tiêu thực**, rồi quyết định có áp convention mạnh hơn để dễ enforce hay không.

## 3. Thuộc tính kiểm tra phải có ngữ nghĩa và lượng từ

Một đặc tả kỹ thuật nên trả lời: **kiểm tra tồn tại một lỗi hay yêu cầu mọi trường hợp đều an toàn?**

### 3.1. Thuộc tính phổ quát

Giả sử `D` là tập class trong domain, `I` là tập class infrastructure, `Depends(c,d)` biểu diễn dependency tĩnh được mô hình hóa.

Thuộc tính kiến trúc:

\[
\forall c \in D,\ \forall d \in I:\ \neg Depends(c,d)
\]

**Phản ví dụ:** chỉ cần một cặp `(c,d)` với `c ∈ D`, `d ∈ I` và `Depends(c,d)`.

Đây là loại luật phù hợp với kiểm tra đồ thị dependency bytecode.

### 3.2. Thuộc tính trên đường chạy

Với dereference:

\[
\forall p\in Paths(entry, deref),\
Feasible(p) \Rightarrow receiver(p)\neq null
\]

Phản ví dụ cần ít nhất một đường `p` khả thi mà receiver null tại phép dereference. Analyzer có thể dùng CFG, luồng dữ liệu và miền trừu tượng để **xấp xỉ** các trạng thái đó.

### 3.3. Một rule cấm khác rule yêu cầu

- **Cấm:** “Không package domain nào phụ thuộc adapter.”
- **Yêu cầu:** “Mọi controller đều có kiểm tra quyền trước thao tác nhạy cảm.”
- **Tồn tại:** “Mỗi public API phải có ít nhất một test mô tả hợp đồng.”
- **Giới hạn số:** “Một method không vượt quá ngưỡng complexity do nhóm định nghĩa.”

Các loại này cần mô hình khác nhau. Đặc biệt, “phải có annotation `@PreAuthorize`” chưa chắc tương đương “mọi đường thực thi đã được authorization đúng đối tượng”; đó chỉ là một **proxy convention** của thuộc tính bảo mật.

### 3.4. Tên lượng từ quan trọng khi đọc cảnh báo

Nếu rule chọn **mọi class** nhưng một phần code nằm ngoài tập import, phát biểu `∀` chỉ đúng trên tập được xét. Nếu rule kiểm tra **có một method** mang annotation mà tập method rỗng, behavior cần được quy định rõ, không để test xanh do không có đối tượng nào được kiểm tra.

## 4. Định nghĩa phạm vi và biên hệ thống trước khi viết detector

Một rule không tồn tại ngoài ngữ cảnh. Ít nhất cần xác định:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Module | Repo/module nào thuộc phạm vi? | `orders-service` |
| Nguồn | Production hay test/generated code? | `src/main/java` |
| Kiểu đầu vào | Java source, bytecode hay cả hai? | `.class` đã biên dịch |
| Entry point | Những nơi nào bắt đầu phân tích? | REST handler, message consumer |
| Dependency | Phân tích class nội bộ, JAR nào? | Cả code trong module và API thư viện liên quan |
| Cấu hình | Feature flag, profile, DI wiring nào? | Production profile |
| Ngôn ngữ | Java/JDK semantics, annotation nào? | Java 17+, nullness contract |
| Ngoại lệ | Package/class nào được phép? | Composition root đã review |
| Giới hạn | Call depth, timeout, reflection? | Không theo dõi plugin nạp động |
| Kết quả | Có báo `potential`/`confirmed` không? | Possible null dereference |

### 4.1. Một rule đúng chạy sai phạm vi vẫn có thể vô dụng

Ví dụ rule cấm domain → infrastructure chạy chỉ trên `com.example.web..`. Nếu không có class domain nào trong tập đầu vào, rule có thể không phát hiện điều gì.

Một số framework rule kiểm tra **tập chọn rỗng** như lỗi cấu hình; công cụ khác có thể coi câu lượng từ phổ quát là đúng một cách trống (*vacuously true*). Khi thiết kế rule cần **cố ý quyết định** chính sách empty selection, không mặc định build xanh là thành công.

### 4.2. Scope cần ghi cả phần bị loại

Ví dụ:

```yaml
# Đặc tả minh họa, KHÔNG phải cấu hình trực tiếp của một tool.
scope:
  repository: orders-service
  included:
    - src/main/java
  excluded:
    - target/generated-sources
  external_libraries: modeled_by_summaries
  reflection: not_modeled
  runtime_profiles:
    - production
```

Kết luận sau khi phân tích chỉ nên nói về scope này. Không có finding ở `src/main/java` không chứng minh một job trong `src/test/java`, script deploy hoặc plugin runtime không chứa vấn đề.

## 5. Từ mệnh đề tới “witness” phản ví dụ

Một rule dễ kiểm thử khi đã biết **một vi phạm nhỏ nhất phải trông như thế nào**. Đây là *counterexample* hoặc *witness*.

### 5.1. Ví dụ kiến trúc

Yêu cầu:

> Class thuộc `com.example.orders.domain..` không được phụ thuộc class thuộc `com.example.orders.infrastructure..`.

Vi phạm mẫu:

```java
// com.example.orders.domain.PricePolicy
package com.example.orders.domain;

import com.example.orders.infrastructure.JdbcPriceRepository;

public final class PricePolicy {
    private final JdbcPriceRepository repository;

    public PricePolicy(JdbcPriceRepository repository) {
        this.repository = repository;
    }
}
```

Witness là cặp dependency cụ thể:

```text
Source: com.example.orders.domain.PricePolicy
Target: com.example.orders.infrastructure.JdbcPriceRepository
Relation: field/constructor parameter type dependency
```

Nếu rule import bytecode và đánh giá kiểu phụ thuộc trên phạm vi đúng, witness này phải bị báo.

### 5.2. Ví dụ nullness

```java
static int length(String name) {
    return name.length();
}
```

Nếu hợp đồng đầu vào **cho phép null**, witness là `name = null` và đường tới `name.length()`. Nếu hợp đồng caller bảo đảm non-null và được thực thi đúng trên mọi entrypoint đang xét, cùng thân method có thể không có đường lỗi trong scope ấy.

Như vậy **đầu vào hợp lệ** và **phạm vi caller** là một phần của đặc tả; chỉ nhìn một dòng code không đủ.

### 5.3. Không cần payload khai thác để xác minh mọi rule

Với rule bảo mật, witness có thể là **đường source-to-sink đáng ngờ** trong fixture cô lập, không cần dựng payload làm hỏng database. Khi kết luận exploitability, cần thêm attacker control, path feasibility, sink semantics và defense. Đừng cố tạo một lỗ hổng deploy được chỉ để test detector.

## 6. Từ yêu cầu “không dùng console logging” tới rule AST

Đây là ví dụ đơn giản để thấy sự khác nhau giữa **chuỗi ký tự** và **cấu trúc cú pháp**.

Yêu cầu vận hành:

> Trong production code, không được ghi log bằng `System.out.println` trực tiếp; hãy dùng cơ chế logging đã thống nhất.

### 6.1. Phiên bản sai: tìm chuỗi văn bản

Một detector dùng `contains("System.out.println")` trên source có thể báo nhầm:

```java
final class DocumentationExample {
    // Không dùng System.out.println trong production.
    String example = "System.out.println(\"sample\")";
}
```

Cả comment và string literal đều chứa đoạn ký tự, nhưng **không có lời gọi method** tương ứng. Đây là false positive của cách dò text nếu mục tiêu là lời gọi thực.

### 6.2. Vi phạm thật ở mức cú pháp

```java
final class ConsoleLoggerExample {
    void handle() {
        System.out.println("started");
    }
}
```

Một rule AST có thể tìm `MethodInvocation`, xác định tên method, receiver và symbol/kiểu đích. Nếu compiler symbol resolution đầy đủ, cách này tốt hơn so khớp text thuần.

### 6.3. Nơi regex hoặc AST đơn giản có thể bỏ sót

```java
import java.io.PrintStream;

final class IndirectConsoleUse {
    void handle() {
        PrintStream output = System.out;
        output.println("started");
    }
}
```

Nếu requirement thật sự là “không ghi ra stdout bằng mọi alias”, rule chỉ bắt **lời gọi trực tiếp `System.out.println`** sẽ bỏ sót. Muốn kiểm tra mục tiêu mạnh hơn cần mô hình **field access, alias và luồng dữ liệu**, không chỉ AST method invocation.

**Bài học:** phải chọn độ mạnh của thuộc tính trước khi chọn detector. Nếu chỉ cam kết “cấm lời gọi trực tiếp”, hãy ghi rõ giới hạn; nếu cam kết “không ghi stdout” thì cần thiết kế khác.

### 6.4. Bản đặc tả tối thiểu

```yaml
# Ví dụ đặc tả, không phải schema của PMD, Checkstyle hay SonarJava.
rule:
  id: JAVA-CONSOLE-001
  statement: "Không gọi trực tiếp System.out.println trong production"
  scope: "src/main/java"
  source_model: "resolved Java method invocation"
  violation:
    target_receiver: "java.lang.System.out"
    target_method: "println"
  exclusions:
    - "approved bootstrap entry point"
  severity_policy: "review required"
  known_limitations:
    - "Không bắt mọi alias của System.out"
    - "Không kiểm tra output ghi qua native code"
```

## 7. Từ ranh giới kiến trúc tới rule trên bytecode

Với yêu cầu domain không phụ thuộc infrastructure, **bytecode** thường là mô hình tự nhiên vì quan hệ kiểu, field, method call và inheritance được thể hiện trong class files.

Ví dụ với ArchUnit:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

public final class ArchitectureRuleExample {

    public static void verify() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.example.orders");

        ArchRule rule = noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("..infrastructure..")
                .because("Domain không phụ thuộc implementation hạ tầng");

        rule.check(classes);
    }
}
```

### 7.1. Thuộc tính được thực thi là gì?

Rule đang kiểm tra **dependency tĩnh được import và mô hình hóa**, không chứng minh toàn bộ quan hệ runtime. Nếu code tìm tên lớp qua reflection hoặc kết nối module qua message bus, phụ thuộc động đó có thể không tạo cạnh kiểu tĩnh tương ứng.

### 7.2. Phản ví dụ phải được kiểm tra bằng fixture

Để test rule:

- **Vi phạm:** một class domain có field kiểu infrastructure.
- **Hợp lệ:** domain dùng interface thuộc domain; adapter infrastructure implements interface.
- **Biên:** package `..domain.internal..` vẫn thuộc phạm vi theo pattern.
- **Gây nhiễu:** source chỉ chứa `import` không sử dụng; import không nhất thiết tạo dependency bytecode.
- **Ngoài scope:** một class test có thể không được nhập nếu rule chỉ xét production.

Nếu không test một ca vi phạm có chủ đích, test architecture luôn xanh có thể chỉ vì package pattern không match class nào.

### 7.3. Đừng đưa chính sách kiến trúc sai vào DSL

Nếu một service là **composition root** được phép biết cả domain và infrastructure, rule blanket “mọi service không được phụ thuộc infrastructure” có thể quá rộng. Cần sửa scope hoặc mô hình layer, không suppress mọi warning của một module.

## 8. Từ yêu cầu “không dereference null” tới rule theo CFG và data flow

Một rule về NPE cần nhiều hơn việc tìm `x.method()` trong AST. Phải biết **trạng thái của x tại điểm dereference** trên những đường thực thi khả thi.

### 8.1. Ví dụ nguy hiểm

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Đây là ví dụ **hợp lệ** cho dereference sau guard. Nếu một detector chỉ thấy method call `input.length()` rồi báo null do tham số không được annotate, đó là mẫu false positive.

### 8.2. Ví dụ lỗi do nhánh guard thiếu

```java
static int brokenLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
```

Ở đây guard không `return` hoặc ném exception. Với `input = null`, đường tiếp tục tới dereference, tạo `NullPointerException`.

### 8.3. Mô tả luồng điều khiển

```mermaid
flowchart TD
    A["Entry: input có thể null"] --> B{"input == null?"}
    B -->|"true"| C["Ghi missing"]
    B -->|"false"| D["Bỏ qua nhánh"]
    C --> E["input.length()"]
    D --> E
    E --> F["Yêu cầu input != null"]
```

Rule phải theo dõi trạng thái sau nhánh và tại điểm nhập lại (*join*). Một miền nullness đơn giản:

```text
Nullness = {NULL, NONNULL, MAYBE_NULL}
```

Có thể coi:

- `input == null` ở nhánh true ⇒ `NULL`.
- `input != null` ở nhánh false ⇒ `NONNULL`.
- Join hai nhánh nếu cùng tới dereference ⇒ `MAYBE_NULL`.

### 8.4. Điều kiện vi phạm

Một đặc tả kiểu *may-error*:

> Báo khi tồn tại đường được mô hình hóa tới dereference mà receiver **có thể null**.

Một đặc tả kiểu *definite-error*:

> Báo khi mọi trạng thái khả thi tại dereference đều khiến receiver null, hoặc có bằng chứng một đường chắc chắn gây lỗi theo tiền điều kiện xác định.

Hai chế độ có thể có mức nhiễu khác nhau. Không được đặt nhãn `definite` chỉ vì tool có confidence cao; phải xem cách rule định nghĩa tính chắc chắn.

### 8.5. Alias và lời gọi làm bài toán khó hơn

```java
static int size(StringBuilder input) {
    StringBuilder alias = input;
    if (alias == null) {
        return 0;
    }
    return input.length();
}
```

Guard trên `alias` cũng ràng buộc `input` vì hai tham chiếu trỏ cùng object ở thời điểm đó. Analyzer thiếu alias analysis có thể báo false positive.

Ngược lại, nếu field có thể bị thay đổi qua thread khác hoặc callback, check-before-use chưa chắc đủ. Một rule muốn bảo đảm mạnh phải nêu giả định về trạng thái heap và concurrency.

## 9. Từ yêu cầu “không SQL injection” tới thuộc tính taint có ngữ cảnh

Yêu cầu:

> Không để dữ liệu không tin cậy làm thay đổi cấu trúc truy vấn SQL được thực thi.

Chia thành:

- **Source:** API lấy giá trị request, message, file hoặc dữ liệu lưu trữ từ người dùng.
- **Propagation:** assignment, nối chuỗi, return, method call, field và collection.
- **Sink:** API thực thi SQL nhận câu truy vấn.
- **Defense:** parameterization hoặc validation/allowlist đúng ngữ cảnh.
- **Scope:** phương thức/module/entrypoint và thư viện được mô hình hóa.
- **Witness:** đường nguồn → sink, có điều kiện khả thi và dữ liệu ảnh hưởng cú pháp.

### 9.1. Ví dụ đáng ngờ

```java
static ResultSet find(Connection connection, String username)
        throws SQLException {
    String query =
            "SELECT id FROM users WHERE name = '" + username + "'";
    return connection.createStatement().executeQuery(query);
}
```

Nếu `username` do attacker kiểm soát và tới được API này, nó được nối vào cấu trúc SQL. Rule taint có thể báo đường source-to-sink. Nhưng đoạn này là **helper**: để kết luận nguy cơ khai thác, cần xác nhận caller và nguồn dữ liệu, điều kiện triển khai và quyền liên quan.

### 9.2. Ví dụ bảo vệ bằng parameterization

```java
static List<Long> find(Connection connection, String username)
        throws SQLException {
    String query = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = connection.prepareStatement(query)) {
        ps.setString(1, username);

        try (ResultSet rows = ps.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (rows.next()) {
                ids.add(rows.getLong("id"));
            }
            return ids;
        }
    }
}
```

`username` được bind như **giá trị**, không nối vào syntax SQL. Nhưng identifier như tên bảng/cột hoặc `ORDER BY` động không thể an toàn chỉ bằng `?` dành cho giá trị; chúng thường cần allowlist cố định.

### 9.3. Vì sao một sanitizer duy nhất là đặc tả tồi?

Một helper `trim()` không làm dữ liệu an toàn cho SQL, HTML, JavaScript, shell, filesystem và URL cùng lúc. Nếu mô hình analyzer đánh dấu nó là “sanitize all”, rule có thể **bỏ qua lỗi thật**.

Hãy thiết kế sanitizer **theo sink/context**, chỉ đánh dấu khi phương thức thực sự bảo đảm điều cần bảo vệ. Các function model cũng cần test khi thư viện nâng phiên bản.

### 9.4. Rule taint không tự chứng minh exploitability

Một đường source-to-sink có thể không khả thi, hoặc sink dùng dữ liệu như giá trị được bind riêng. Báo cáo phải phân biệt:

- **Potential source-to-sink flow:** đường có thể theo mô hình.
- **Confirmed unsafe construction:** có bằng chứng dữ liệu ảnh hưởng cú pháp nguy hiểm.
- **Exploitable in deployment:** có thêm bằng chứng attacker control, reachability, privilege và impact.

Đặc tả rule không nên gọi mọi taint propagation là “lỗ hổng khai thác chắc chắn”.

## 10. Resource leak: trạng thái tài nguyên là một thuộc tính theo đường đi

Yêu cầu:

> Tài nguyên do method tạo và sở hữu phải được đóng hoặc chuyển quyền sở hữu trên mọi đường kết thúc phù hợp với hợp đồng.

### 10.1. Pattern dễ báo nhưng không đủ

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

Có `close()` nhưng nếu `readAllBytes()` ném `IOException`, lệnh đóng có thể không chạy. Một rule chỉ kiểm tra “có `close` trong cùng method” sẽ bỏ sót đường ngoại lệ.

### 10.2. Cách xử lý hợp đồng thông dụng

```java
static String read(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        byte[] bytes = in.readAllBytes();
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
```

`try-with-resources` đảm bảo **gọi cơ chế đóng** theo semantics Java khi rời block bình thường hoặc do exception, nhưng không bảo đảm `close()` không ném exception hay mọi hiệu ứng bên ngoài đã hoàn thành.

### 10.3. Mô hình typestate tối thiểu

```text
UNACQUIRED -> OPEN -> CLOSED
                   \-> TRANSFERRED
                   \-> ESCAPED_OR_UNKNOWN
```

Một rule phải phân biệt:

- Resource do **callee tạo rồi trả về cho caller**: có thể là transfer, không phải leak.
- Stream do caller truyền vào để đọc: method **borrow**, không nhất thiết được đóng.
- Wrapper `BufferedInputStream`: đóng wrapper thường đóng stream bọc, nhưng cần mô hình đúng.
- `close` trong `finally` hay `try-with-resources`: xử lý nhiều đường thoát.
- Alias và field escape: một resource có thể tiếp tục được quản lý ở nơi khác.

Thuộc tính “mọi `new InputStream` phải có `close` trong cùng method” sẽ sinh false positive trên các factory API chuyển ownership hợp lệ.

## 11. Quy tắc kiến trúc, chất lượng và bảo mật có mức bảo đảm khác nhau

Một số luật chỉ cần cấu trúc tĩnh; số khác cần suy luận về trạng thái hoặc môi trường:

| Thuộc tính | Dữ liệu tối thiểu | Đường vi phạm | Giới hạn nổi bật |
| --- | --- | --- | --- |
| Không wildcard import | AST/source tokens | `import java.util.*` | Không phải lỗi runtime |
| Không domain → infrastructure | Bytecode dependency graph | Một cặp class vi phạm | Reflection/DI runtime |
| Method complexity ≤ ngưỡng | CFG hoặc metric syntax theo rule | Metric vượt ngưỡng | Metric không chứng minh lỗi |
| Không dereference null | CFG + nullness dataflow | Đường tới dereference với receiver null | Alias, callee, exception |
| Không resource leak | CFG + typestate + ownership | Resource OPEN khi path thoát | Transfer, alias, close semantics |
| Không SQL injection | Taint + source/sink/context model | Dữ liệu ảnh hưởng syntax SQL | Path feasibility, sanitizer, runtime |
| Comparator giữ bắc cầu | Mô hình giá trị/logic hoặc test nhiều bộ ba | Một bộ ba phản ví dụ | Miền giá trị rộng, trạng thái mutable |
| Không chu trình package | Dependency graph/slices | Chu trình cụ thể | Package grouping, dynamic links |

**Không có một thuật toán kiểm tra đơn giản phù hợp cho mọi thuộc tính.** Khi chọn công cụ, xem câu hỏi cần trả lời và dữ liệu công cụ thực sự có, không chỉ tên rule có vẻ tương đồng.

## 12. Chọn mức phân tích phù hợp với chi phí

Các lựa chọn kỹ thuật thường có đánh đổi:

### 12.1. Token/regex

- Nhanh, dễ viết cho một số convention.
- Có thể nhầm comment/string và không hiểu symbol.
- Hợp với kiểm tra text format đơn giản hơn là kiểm tra ngữ nghĩa Java.

### 12.2. AST và symbol resolution

- Phân biệt phương thức, kiểu, annotation, import được dùng và cấu trúc câu lệnh.
- Có thể phát hiện một số pattern API dễ sai.
- Không tự chứng minh đường đi thực thi hoặc trạng thái heap nếu không có dataflow.

### 12.3. Bytecode, class graph

- Thấy dependency type/call sau compile; phù hợp kiến trúc và rule đọc class.
- Có thể khác source do compiler, annotation processing, mã sinh.
- Reflection và cấu hình động có thể nằm ngoài mô hình.

### 12.4. CFG và luồng dữ liệu nội phương thức

- Biết nhánh, early return, exceptional edges, dữ liệu trước điểm dùng.
- Có thể tìm đường dereference, uninitialized value, nullness.
- Thiếu thông tin caller/callee khi liên phương thức.

### 12.5. Liên phương thức, points-to và taint

- Theo luồng qua lời gọi, object/field, source và sink.
- Phát hiện lớp vấn đề bảo mật hoặc ownership phức tạp.
- Tốn tài nguyên, phụ thuộc call graph/summaries, có thể xấp xỉ gây false positive/negative.

### 12.6. Symbolic execution/SMT

- Dùng path conditions để tìm mẫu phản ví dụ hoặc chứng minh một công thức UNSAT.
- Cần mô hình đúng về `int`/`long` overflow, heap, string, library, recursion và loop.
- `UNKNOWN`, timeout hoặc bounded search phải được ghi rõ.

**Nguyên tắc chọn công cụ:** dùng mô hình **đủ mạnh cho thuộc tính**, nhưng không giả vờ mọi mô hình đều có khả năng chứng minh an toàn tuyệt đối.

## 13. Soundness, completeness và phạm vi: cách đặt kỳ vọng đúng

Trong phân tích tĩnh, từ “sound” thường mang nghĩa **không bỏ sót một loại hành vi trong mô hình đã tuyên bố**, theo hướng bảo thủ phù hợp. Một bộ phân tích sound cho thuộc tính “không có lỗi” có thể báo nhiều đường *may-error* vì nó giữ cả trạng thái có thể xảy ra theo xấp xỉ.

### 13.1. Hai kiểu hỏng khác nhau

- **False positive (FP):** công cụ báo vi phạm nhưng thực tế không vi phạm thuộc tính trong phạm vi ground truth.
- **False negative (FN):** thực tế có vi phạm trong phạm vi cam kết nhưng công cụ không báo.

Khi “rule không tìm thấy lỗi”, ta cần xem liệu:

1. Rule đã chạy trên đúng scope.
2. Thuộc tính được mô hình đúng.
3. Có hay không những loại đường mà tool bỏ qua.
4. Phân tích hoàn tất.
5. Bằng chứng mạnh tới mức nào.

### 13.2. Soundness luôn gắn với giả định

Nếu analyzer coi method thư viện không biết là “không thay đổi giá trị” nhưng thực tế method có side effect, kết luận nullness/ownership có thể sai. Nếu không mô hình reflection/callback, một lời hứa “đã xem mọi đường thực thi” có thể quá mạnh.

Cần ghi:

```text
Property:
  Không dereference receiver null tại những vị trí được phân tích.

Assumptions:
  Hợp đồng thư viện X đúng, không có mutation từ thread khác,
  các entrypoint thuộc tập đã cấu hình.

Coverage:
  Production class trong module A và B;
  reflection/externally loaded plugins không được phân giải đầy đủ.

Status:
  Complete within stated scope / Incomplete / Unknown.
```

### 13.3. Soundness không đồng nghĩa “ít false positive”

Một phân tích bảo thủ có thể sound nhưng báo nhiều cảnh báo giả do over-approximation. Một rule rất ít cảnh báo có thể chỉ vì bỏ sót đa số các đường lỗi. **Số finding thấp không tự là dấu hiệu rule tốt**.

## 14. Precision và recall: đo rule bằng bộ mẫu có nhãn

Khi thiết kế quy tắc phát hiện mẫu lỗi, nên dùng tập fixture có **nhãn kỳ vọng được review**:

- **TP (true positive):** vi phạm thật được rule phát hiện.
- **FP (false positive):** ca hợp lệ bị rule báo.
- **FN (false negative):** vi phạm thật bị bỏ sót.
- **TN (true negative):** ca hợp lệ không bị báo.

Hai chỉ số phổ biến:

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 14.1. Ví dụ tính toán

Giả sử một tập đánh giá có 20 ca **đã được người kiểm tra gắn nhãn**, trong đó 10 ca thật sự vi phạm:

| Ground truth | Rule báo | Rule không báo | Tổng |
| --- | ---: | ---: | ---: |
| Vi phạm thật | TP = 9 | FN = 1 | 10 |
| Không vi phạm | FP = 2 | TN = 8 | 10 |
| Tổng | 11 | 9 | 20 |

Khi đó:

\[
Precision = \frac{9}{9+2} \approx 81.8\%
\]

\[
Recall = \frac{9}{9+1} = 90\%
\]

Đây là số **minh họa**, không phải đánh giá thực nghiệm của một công cụ Java cụ thể.

### 14.2. Kết quả phụ thuộc bộ mẫu

Nếu chỉ chọn các ca vi phạm đơn giản, recall có thể cao giả tạo. Nếu chọn chủ yếu ca đã bị analyzer nghi ngờ, precision của mẫu không phản ánh production. Nên có:

- Mẫu vi phạm trực tiếp.
- Mẫu vi phạm qua helper, alias hoặc nhánh.
- Mẫu an toàn gần giống vi phạm.
- Mẫu dùng API/framework thực tế.
- Input và kiểu giá trị biên.
- Regression từ false positive/false negative đã gặp.
- Phiên bản JDK và thư viện mà hệ thống hỗ trợ.

Với một số thuộc tính không có nhãn đầy đủ, **không thể tự tính precision/recall đáng tin**. Khi đó báo riêng tỷ lệ trên **tập đã review**, không suy rộng cho toàn bộ codebase.

### 14.3. Bỏ sót lỗi thường có chi phí khác báo nhầm

Một rule style báo nhầm nhiều có thể gây phiền và mất niềm tin. Một rule security bỏ sót đường quan trọng có thể nguy hiểm hơn. Chọn điểm cân bằng dựa trên mục đích và **chi phí FP/FN**, không áp một ngưỡng universal cho mọi rule.

## 15. Ngưỡng và severity phải được tách khỏi định nghĩa thuộc tính

Ví dụ một rule complexity:

> Method có `cyclomatic complexity > 12` cần review.

Ngưỡng `12` chỉ có nghĩa khi ta định nghĩa **metric cụ thể và cách tính**. Các tool có thể khác nhau về `switch`, logical operators, `catch`, lambda và nhánh trong expression.

### 15.1. Thử ranh giới ngưỡng

Với chính sách `metric > 12`:

| Metric | Kỳ vọng |
| ---: | --- |
| 11 | Không finding |
| 12 | Không finding |
| 13 | Có finding |

Với `metric >= 12`, trường hợp `12` sẽ có finding. Đây là logic ngưỡng **minh họa**; phải kiểm tra cách tool triển khai phép so sánh và tính metric.

### 15.2. Severity không sửa logic

Nếu một null dereference có thể tái hiện, hạ finding từ `error` xuống `info` chỉ có thể thay cách hiển thị hoặc chặn build — **không làm code an toàn hơn**.

Một hồ sơ thiết kế rule nên tách:

```text
DETECTION:
  Điều kiện nào tạo finding?

CLASSIFICATION:
  Finding được gắn severity/confidence nào?

GATE:
  Finding nào chặn PR theo chính sách?

SUPPRESSION:
  Ngoại lệ cụ thể nào được cho phép?
```

### 15.3. Không tối ưu rule bằng cách tăng ngưỡng vô hạn

Nếu nhiều method vi phạm complexity rule, tăng ngưỡng để số cảnh báo về 0 **không chứng minh maintainability tăng**. Muốn tune, dùng dữ liệu codebase, ca đã review, số FP/FN và mục tiêu cụ thể.

## 16. Ngoại lệ là một phần đặc tả, không phải bản vá sau cùng

Nhiều rule có ngoại lệ hợp lý: composition root được phép phụ thuộc adapter; code generated có thể được loại khỏi style rule; một API legacy có cơ chế ownership riêng.

Nhưng ngoại lệ phải đủ hẹp để không che vi phạm mới.

### 16.1. Mẫu ngoại lệ có thể kiểm tra lại

```yaml
# Ví dụ metadata quản trị, KHÔNG phải cấu hình chung của một analyzer.
exception:
  id: RULE-EXC-042
  rule_id: ARCH-DOMAIN-001
  scope:
    class: com.example.orders.bootstrap.ApplicationWiring
  justification: "Composition root chủ đích ghép port và adapter."
  evidence: "Link tới quyết định kiến trúc và code review thực tế"
  owner: "Nhóm sở hữu module"
  expires_or_review_at: "Ngày được tổ chức thống nhất"
  reopen_when: "Đổi cấu trúc package hoặc DI wiring"
```

Không biến một ngoại lệ của một class thành loại trừ `..orders..` toàn bộ.

### 16.2. Ba nhãn không được đánh đồng

- **False positive:** rule báo sai trong scope đã chứng minh.
- **Accepted risk:** vi phạm có thể thật nhưng người có thẩm quyền chấp nhận tạm.
- **Suppression/baseline:** cơ chế làm kết quả không xuất hiện hoặc không chặn theo chính sách.

Một finding bị suppress **không tự được chứng minh an toàn**. Một finding cũ nằm baseline không có nghĩa đã được sửa.

### 16.3. Test cả ngoài vùng ngoại lệ

Khi thêm ngoại lệ cho `ApplicationWiring`, phải có ca chứng minh:

1. Dependency được cho phép tại đúng class đã ghi.
2. Dependency tương tự ở class domain khác **vẫn bị báo**.
3. Rule không mất tác dụng do package pattern quá rộng.

## 17. Bộ kiểm thử rule: cần nhiều loại hơn pass/fail đơn giản

Một bộ test tốt có tối thiểu các nhóm:

| Loại fixture | Mục đích | Ví dụ |
| --- | --- | --- |
| **Vi phạm rõ** | Kiểm tra detector còn hoạt động | `System.out.println` trực tiếp trong production |
| **Hợp lệ rõ** | Không báo ở ca an toàn | Dùng logger chuẩn |
| **Vi phạm gián tiếp** | Kiểm tra propagation/alias | `System.out` qua `PrintStream` alias |
| **Hợp lệ gần giống** | Kiểm tra giảm FP | Chuỗi chứa chữ `System.out.println` |
| **Biên ngưỡng** | Kiểm tra toán tử/ngưỡng | Metric 11/12/13 |
| **Biên scope** | Kiểm tra package/module | `domain.internal` và `src/test` |
| **Đường ngoại lệ** | Kiểm tra CFG exceptional edges | Stream read ném exception trước close |
| **Library/framework** | Kiểm tra summary/model | PreparedStatement, DI, wrapper |
| **Generated/bytecode** | Kiểm tra nguồn thực tế | Record, annotation processor |
| **Incomplete** | Kiểm tra trạng thái không kết luận | Timeout hoặc missing classpath |
| **Regression** | Ngăn lỗi rule tái phát | Ca FP/FN đã sửa |
| **Canary CI** | Xác nhận rule thực sự chặn | Một vi phạm mới trong PR sandbox |

### 17.1. Không dùng một test duy nhất làm chứng minh rule đúng

Nếu test có một ca vi phạm direct call và rule bắt đúng, vẫn có thể xảy ra:

- Rule báo nhầm comment.
- Rule bỏ qua alias.
- Rule không chạy trên module khác.
- Rule bị suppress rộng.
- Rule không làm CI fail khi policy yêu cầu.

Một rule chất lượng cần thử cả **tính chính xác của nhận diện** và **tính vận hành của pipeline**.

### 17.2. Label phải dựa trên đặc tả

Một ca có `System.out` qua alias chỉ được gắn **FN** nếu rule **cam kết bắt mọi đường ghi stdout**, không phải nếu đặc tả chỉ cấm **lời gọi trực tiếp**. Đừng đánh giá công cụ bằng một nhãn “lỗi” rộng hơn phạm vi rule đã công bố.

## 18. Thiết kế test fixture cho Java sao cho độc lập và dễ hiểu

Các fixture nên nhỏ, có một nguyên nhân chính và giữ metadata kỳ vọng cùng rule ID.

### 18.1. Cặp ca đơn giản cho nullness

**Vi phạm mong đợi:**

```java
final class NullRulePositive {
    static int length(String value) {
        if (value == null) {
            System.out.println("missing");
        }
        return value.length();
    }
}
```

**Hợp lệ mong đợi:**

```java
final class NullRuleNegative {
    static int length(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Điều kiện: `value` có thể null theo hợp đồng của test. Nếu tool mặc định coi tham số non-null, cần cấu hình/annotation thích hợp cho fixture. **Bằng chứng rule chạy đúng không chỉ là tên class Positive/Negative**, mà là chẩn đoán theo kỳ vọng.

### 18.2. Cặp ca cho SQL

**Đáng ngờ khi caller truyền dữ liệu không tin cậy:**

```java
static void unsafe(Connection connection, String input)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name='" + input + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

**Tách giá trị khỏi cú pháp:**

```java
static void safer(Connection connection, String input)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name=?";
    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, input);
        statement.executeQuery();
    }
}
```

Nếu rule là **taint từ HTTP request tới SQL**, hai phương thức trên **chưa đủ** làm fixture hoàn chỉnh vì tham số `input` không tự được đánh dấu source trong mọi analyzer. Cần thêm caller nhận request hoặc mô hình source phù hợp, và nêu rõ đó là test của **source-sink flow** hay chỉ **mẫu nối chuỗi SQL**.

### 18.3. Ngoại lệ không đồng nghĩa “không có lỗi”

Nếu exception handling trong fixture che mất lỗi bằng cách catch chung rồi tiếp tục, test có thể thành công mà không xác minh thuộc tính. Luôn nêu **sự kiện phải quan sát**: finding ID, vị trí, số finding, exit code hoặc hành vi JUnit đúng nghĩa.

## 19. Viết test cho chính rule chứ không chỉ cho ứng dụng

Giả sử có một API thử rule:

```java
interface RuleEngine {
    List<Finding> analyze(String javaSource);
}

record Finding(String ruleId, int line, String message) {}
```

Đây là **interface minh họa để mô tả test harness**, không phải API sẵn có của Checkstyle, PMD, SpotBugs hay SonarJava.

Với test harness giả định:

```java
@Test
void directConsoleCallIsReported() {
    String source = """
            class Example {
                void run() {
                    System.out.println("ok");
                }
            }
            """;

    List<Finding> findings = engine.analyze(source);
    assertTrue(findings.stream().anyMatch(
            f -> f.ruleId().equals("JAVA-CONSOLE-001")));
}

@Test
void textMentionDoesNotTriggerRule() {
    String source = """
            class Example {
                String doc = "System.out.println";
            }
            """;

    List<Finding> findings = engine.analyze(source);
    assertFalse(findings.stream().anyMatch(
            f -> f.ruleId().equals("JAVA-CONSOLE-001")));
}
```

Trong project thật phải hiện thực `engine`, thêm JUnit imports, xử lý parse errors và kiểm tra cả **vị trí chẩn đoán**, không chỉ có/không có finding. Không sao chép đoạn này như một bộ test chạy ngay nếu chưa có implementation.

### 19.1. Assert chính xác nhưng tránh giòn

Nên assert:

- Rule ID đúng.
- Dòng/cấu trúc mục tiêu được báo.
- Số finding kỳ vọng nếu rule có contract rõ.
- Không báo finding ở ca negative.
- Context/trace chứa những bước quyết định nếu rule cung cấp.

Tránh assert toàn bộ chuỗi message chứa phiên bản hoặc đường dẫn tuyệt đối nếu những chi tiết không phải contract ổn định. Một message thay dấu câu không nên khiến test semantics fail, trừ khi format chính là thứ cần kiểm.

### 19.2. Golden tests và snapshot

Một số analyzer lưu output JSON/SARIF/text cho fixture rồi so sánh với snapshot. Đây là cách tốt để phát hiện thay đổi ngoài ý muốn, nhưng có rủi ro:

- Snapshot được “approve all” sau một refactor có thể hợp thức hóa FN.
- Số dòng hoặc format thay đổi khiến test fail dù semantics không đổi.
- Tool version thay đổi dẫn tới khác message/fingerprint.

Khi cập nhật snapshot, hãy review **finding nào thêm, mất hoặc đổi đường**, không chỉ ghi đè file kỳ vọng.

### 19.3. Mutation test của rule

Có thể kiểm tra rule đủ nhạy bằng cách chủ động:

- Xóa guard null ở một fixture an toàn.
- Đổi `PreparedStatement` sang nối chuỗi trong fixture.
- Thêm dependency domain → infrastructure.
- Thêm wildcard import vào file thuộc scope.

Nếu biến đổi **đáng lẽ tạo vi phạm** mà analyzer vẫn pass, đó là tín hiệu rule hoặc pipeline chưa đủ khả năng. Việc mutate phải thực hiện trong fixture/sandbox, không đưa lỗi thật vào mã sản phẩm.

## 20. Bộ ca thử biến hình (*metamorphic testing*)

Khi không có oracle đầy đủ cho mọi input, một số biến đổi giữ nguyên hoặc thay đổi thuộc tính theo cách dự đoán được.

Ví dụ với rule cấm direct `System.out.println`:

| Biến đổi | Dự đoán nếu rule dựa trên symbol/AST | Điều đang thử |
| --- | --- | --- |
| Thêm comment chứa chữ `System.out.println` | Không thêm finding | Không nhầm comment |
| Thêm string literal chứa chữ tương tự | Không thêm finding | Không nhầm chuỗi |
| Đổi tên biến cục bộ không liên quan | Finding không đổi | Không phụ thuộc text vô nghĩa |
| Đưa lời gọi direct vào method khác cùng scope | Finding xuất hiện ở vị trí mới | Scope và detector |
| Di chuyển source sang package bị loại có chủ ý | Theo chính sách exclude | Phạm vi |
| Thay lời gọi direct bằng logger chuẩn | Finding mất | Rule mục tiêu |
| Đổi Java whitespace/formatting | Kết quả semantics không đổi | Chống brittleness |

### 20.1. Không dùng quan hệ biến hình sai

Nếu requirement là **cấm mọi ghi stdout**, thay `System.out.println` bằng `PrintStream out = System.out; out.println` vẫn phải bị báo. Nếu rule chỉ cấm direct-call, đó có thể là trường hợp ngoài phạm vi.

Kỳ vọng biến hình luôn phụ thuộc **đặc tả đã viết**, không phụ thuộc mong muốn sau khi xem output.

## 21. Triage và cải tiến rule dựa trên phản ví dụ

Khi rule báo sai, đừng sửa bằng cách tắt toàn bộ rule. Phải xác định loại vấn đề:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Báo comment/string | Text matching quá thô | Dùng AST/symbol |
| Không báo alias | Thiếu dataflow | Mở rộng alias model hoặc giảm claim |
| Báo null sau guard | Mất path sensitivity | Cải thiện transfer/join hoặc ghi giới hạn |
| Không báo leak khi throw | Thiếu exceptional CFG | Bổ sung exceptional edges và test |
| Báo trên generated code | Scope/exclusion chưa thống nhất | Định nghĩa rõ chính sách generated |
| Không thấy SQL source | Thiếu source model/framework | Bổ sung source và test integration |
| Báo mọi `PreparedStatement` như injection | Sink/sanitizer semantics quá thô | Phân biệt SQL syntax với bind values |
| Rule pass khi không chọn class nào | Empty selection/scope | Kiểm tra import và fail-on-empty |
| Finding biến mất sau upgrade | Rule/config/coverage thay đổi | So sánh cùng revision và các case vàng |

### 21.1. Ca regression là tài sản của rule

Mỗi FP/FN đã được xác nhận nên tạo một fixture nhỏ với:

```text
TEST_CASE_ID:
RULE_ID:
SOURCE_REVISION_OR_FIXTURE:
EXPECTED_FINDINGS:
GROUND_TRUTH_REASON:
MINIMAL_REPRODUCTION:
ANALYZER_VERSION:
LIMITATIONS:
```

Nên giữ test này lâu dài để tránh regression trong các lần refactor rule hoặc nâng cấp parser/compiler model.

### 21.2. Khi nào không nên sửa rule?

Nếu ca nằm **ngoài phạm vi hợp đồng công bố** (ví dụ một thư viện native mà tool không tuyên bố phân tích), có thể không cần triển khai ngay. Tuy nhiên, phải ghi rõ giới hạn để người sử dụng không suy diễn rule bao phủ tình huống đó.

Nếu một cảnh báo là **lỗi thật** nhưng nhóm chưa thể sửa ngay, đó là accepted risk/baseline có quản trị, không phải false positive.

## 22. Quy trình đưa rule vào IDE, build và CI

Một rule có thể đúng trên fixture nhưng không chạy trong pipeline thật. Cần kiểm tra toàn bộ đường vận hành:

```mermaid
flowchart LR
    Q["Đặc tả + rule ID"] --> V["Rule fixtures"]
    V --> C["Compile / import đúng source"]
    C --> A["Analyzer được gọi"]
    A --> F["Findings + analysis status"]
    F --> E["Severity / gate policy"]
    E --> J["CI job kết luận"]
    J --> M["PR review / required check"]
```

### 22.1. IDE

- Dùng plugin/inspection profile đúng phiên bản.
- Mở một fixture vi phạm và xác nhận rule xuất hiện.
- Kiểm tra suggestion/quick fix không thay đổi nghĩa code ngoài dự kiến.
- Nếu IDE không báo, kiểm tra project index/classpath, source scope và rule configuration.

### 22.2. Maven

Ví dụ:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy analyzer **đã được cấu hình và ràng buộc vào lifecycle**. Nó không tự bật mọi PMD, SpotBugs, Checkstyle, Error Prone hoặc taint scanner.

Kiểm tra:

- Plugin và version.
- Goal/phase.
- Rule profile/ruleset và properties.
- Classpath/JDK, source set.
- Log rule thực sự chạy.
- Build fail có liên quan finding hay không.

### 22.3. Gradle

Tương tự, cần biết task analyzer được đăng ký và **thực sự nằm trong task graph** của lệnh CI. Một `gradle test` không tự chứng minh task custom static analysis đã chạy.

### 22.4. Canary: cố ý tạo vi phạm nhỏ

Trong repo/nhánh thử có quyền:

1. Chạy phiên bản sạch.
2. Chèn vi phạm thuộc rule đang kiểm tra.
3. Chạy **cùng command**.
4. Xác nhận đúng finding ID/location.
5. Xác nhận exit code/job fail nếu policy yêu cầu.
6. Xác nhận required check chặn merge nếu đó là lời hứa của gate.
7. Revert fixture và xác nhận job sạch.

Không dùng lỗi compilation làm bằng chứng một analyzer đã hoạt động. Không đưa payload bảo mật nguy hiểm vào mã deploy chỉ để thử rule.

### 22.5. Incomplete analysis không được xem là zero defects

Nếu scanner timeout, thiếu classpath hoặc bỏ module, kết quả phải được ghi **INCOMPLETE/UNKNOWN** theo chính sách. Job xanh do wrapper nuốt exit code hoặc bỏ qua scanner không phải kết luận “mọi thuộc tính đã đạt”.

## 23. Mẫu tài liệu thiết kế rule có thể tái sử dụng

```yaml
# Ví dụ tài liệu đặc tả, KHÔNG phải schema của một công cụ cụ thể.
rule:
  id: JAVA-NULL-001
  title: "Không dereference receiver có thể null"
  motivation: "Giảm NPE ở đường xử lý request"

  quality_requirement: >
    Tránh NullPointerException do dereference mà input hợp lệ
    hoặc đường gọi hợp lệ có thể đưa receiver về null.

  property:
    subject: "Method dereference receiver"
    quantifier: "for_all_feasible_paths"
    forbidden_state: "receiver == null"

  scope:
    module: "orders-service"
    source_set: "production"
    entrypoints: "configured_and_reviewed"
    library_models: "versioned_summaries"

  analysis:
    representation:
      - "CFG"
      - "nullness dataflow"
      - "interprocedural summaries when available"
    exceptional_edges: "included"
    alias_precision: "documented"

  finding:
    trigger: "may_be_null_at_dereference"
    classification: "potential_issue"
    evidence:
      - "source_or_callsite"
      - "path_constraints"
      - "dereference_location"

  exceptions:
    require_reason: true
    require_scope: true
    require_review: true

  test_plan:
    positive: ["missing_guard", "guard_without_return"]
    negative: ["guard_then_return", "non_null_parameter_contract"]
    adversarial: ["alias_guard", "library_return", "exceptional_path"]
    incomplete: ["missing_summary", "timeout"]
```

Mẫu này gắn **yêu cầu → mô hình → finding → test**. Các khóa YAML chỉ để minh họa cách viết spec; phải chuyển thành config/API của analyzer thật khi triển khai.

### 23.1. Một rule spec tốt có tiêu chí chấp nhận

Ví dụ:

```text
Acceptance criteria:
  AC1: Bắt được fixture missing_guard.
  AC2: Không báo fixture guard_then_return.
  AC3: Báo rõ location và path summary.
  AC4: Không PASS khi import scope rỗng vì cấu hình sai.
  AC5: Trong CI, thêm fixture vi phạm mới làm job không đạt.
  AC6: Nếu thiếu library summary, ghi giới hạn/inconclusive.
  AC7: Exception không che finding ngoài class được phép.
```

Các tiêu chí này có thể được review và kiểm thử độc lập; tốt hơn “rule cần chính xác”.

## 24. Quy trình review rule trước khi đưa vào dùng thật

Một trình tự thiết kế/thẩm định thực tế:

1. **Xác định động cơ:** hậu quả của việc vi phạm thuộc tính là gì?
2. **Viết phát biểu có phản ví dụ:** một trạng thái hay một dependency nào khiến requirement sai?
3. **Chốt phạm vi:** module, entrypoint, Java version, test/generated code và dependencies.
4. **Chọn ngữ nghĩa và mô hình:** AST, bytecode, CFG, dataflow, taint, ownership, solver.
5. **Định nghĩa rule trigger:** mức may/must, loại finding, rule ID, evidence cần xuất.
6. **Tạo fixture dương/âm:** ít nhất một ca rõ ràng cho mỗi chiều.
7. **Tạo ca khó và ca biên:** alias, exception, null, overflow, reflection, wrapper.
8. **Chạy test trên tool version cố định:** kiểm tra diagnostic và trạng thái hoàn tất.
9. **Đo trên mẫu có ground truth:** precision/recall nếu dữ liệu đủ; phân tích FP/FN cụ thể.
10. **Review ngoại lệ:** phạm vi nhỏ, bằng chứng, owner và ngày review lại.
11. **Thử canary end-to-end:** detector → report → build → CI → gate.
12. **Version và giám sát:** lưu config, baseline, regression và điều kiện mở lại spec.

### 24.1. Không chờ đạt “không có false positive” mới triển khai

Đối với nhiều thuộc tính chương trình, **đạt cả precision và recall hoàn hảo trên mọi code Java tổng quát là không thực tế**. Có thể triển khai rule ở chế độ tư vấn (*advisory*) trước, thu thập phản hồi rồi mới dùng làm gate.

Điều kiện quan trọng là nói thật về **phạm vi, giới hạn và cách xử lý cảnh báo**. Một rule với precision chưa cao nhưng giúp review các đường bảo mật tiềm năng vẫn có giá trị nếu người dùng hiểu nó **không tự xác nhận exploitability**.

## 25. Bài tập thực hành có lời giải

### Bài 1 — Biến khẩu hiệu thành thuộc tính

**Đề:** “Code phải dễ bảo trì.”

**Yêu cầu:** viết một thuộc tính cụ thể có thể kiểm tra.

**Gợi ý đáp án:** “Trong `src/main/java`, method có cognitive complexity vượt ngưỡng đã định nghĩa của rule phải được báo để review.” Cần chọn metric/phiên bản, scope và ranh giới `>` hay `>=`. Đây là **proxy đo khả năng bảo trì**, không chứng minh method có lỗi.

### Bài 2 — Lượng từ và phản ví dụ

**Đề:** “Không có class domain nào phụ thuộc implementation infrastructure.”

**Yêu cầu:** viết phản ví dụ tối thiểu.

**Gợi ý đáp án:** một cặp `DomainPolicy` trong package domain có field hoặc constructor parameter kiểu `JdbcRepository` trong infrastructure là đủ bác bỏ thuộc tính `∀ c∈Domain, d∈Infrastructure: ¬Depends(c,d)`.

### Bài 3 — AST hay dataflow?

**Đề:** detector báo mọi source file chứa chữ `System.out.println`, kể cả trong comment.

**Yêu cầu:** giải thích FP và cách cải thiện.

**Gợi ý đáp án:** text matching không phân biệt comment/string với lời gọi. Dùng AST và symbol resolution cho **direct-call rule**. Nếu mục tiêu là mọi output qua alias, cần dataflow; không được tuyên bố AST direct-call bao phủ alias.

### Bài 4 — Rule NPE quá thô

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

**Yêu cầu:** có nên báo possible null dereference tại `length()` không?

**Gợi ý đáp án:** không theo đường thực thi được mô tả: nhánh `null` đã return, mọi đường còn lại giữ `value != null`. Nếu tool báo, cần xem nullness semantics, path sensitivity và hợp đồng các đoạn code khác.

### Bài 5 — Thiếu ngoại lệ của CFG

```java
InputStream in = Files.newInputStream(path);
in.readAllBytes();
in.close();
```

**Yêu cầu:** vì sao rule “method có close là an toàn” sai?

**Gợi ý đáp án:** `readAllBytes` có thể ném exception trước `close`. Cần xét exceptional CFG, ownership và trạng thái OPEN trên đường thoát. `try-with-resources` là hướng sửa điển hình.

### Bài 6 — False negative do nguồn taint thiếu

**Đề:** analyzer chỉ đánh dấu HTTP query parameter là source, nhưng dữ liệu không tin cậy còn đi từ message queue.

**Yêu cầu:** sửa đặc tả/rule thế nào?

**Gợi ý đáp án:** xác định source trong threat model, bổ sung mô hình queue consumer và fixture tương ứng, rồi chạy regression. Không dùng “không có finding” để chứng minh các consumer an toàn.

### Bài 7 — Phân biệt severity và phát hiện

**Đề:** rule phát hiện đúng SQL injection pattern nhưng severity bị hạ từ high xuống info.

**Yêu cầu:** việc hạ mức có sửa vi phạm không?

**Gợi ý đáp án:** không. Nó có thể đổi hiển thị và quality gate, nhưng không đổi ngữ nghĩa code. Phải sửa SQL construction hoặc đánh giá cảnh báo có đúng/khả thi không, rồi ghi quyết định.

### Bài 8 — Đánh giá precision/recall

**Đề:** trên tập 20 ca có nhãn, rule có TP=9, FP=2, FN=1, TN=8.

**Yêu cầu:** tính precision, recall.

**Gợi ý đáp án:** precision `9/(9+2)=9/11≈81,8%`; recall `9/(9+1)=9/10=90%`. Đây chỉ là số trên tập có nhãn; không suy rộng khi mẫu không đại diện.

### Bài 9 — Test chỉ có positive case

**Đề:** rule bắt đúng một `System.out.println` trực tiếp, nhưng không có negative fixtures.

**Yêu cầu:** còn thiếu gì?

**Gợi ý đáp án:** thêm comment/string literal, logger chuẩn, code ngoài scope, alias (nếu cam kết hỗ trợ), case thiếu symbol và test vị trí finding. Chỉ bắt được một positive không chứng minh rule không báo giả.

### Bài 10 — Tập chọn rỗng

**Đề:** một architecture rule chọn `..domain..` nhưng code đã refactor sang `..core..`, tool không báo.

**Yêu cầu:** kết luận nào hợp lý?

**Gợi ý đáp án:** phải kiểm tra import/class selection, không coi là kiến trúc đã đạt. Cập nhật pattern hoặc làm rule fail khi nhóm class bắt buộc rỗng; thử lại bằng dependency vi phạm có chủ đích.

### Bài 11 — SQL parameterization

**Đề:** một rule cấm mọi giá trị request đến bất kỳ `PreparedStatement` nào.

**Yêu cầu:** tại sao đặc tả dễ gây FP?

**Gợi ý đáp án:** dữ liệu request được bind vào placeholder SQL như **giá trị** là cơ chế bảo vệ quan trọng. Rule cần phân biệt chuỗi SQL được dựng động với parameter được bind riêng, và hiểu identifier không thể bind như giá trị thông thường.

### Bài 12 — Exception quá rộng

**Đề:** để bỏ qua một composition root, nhóm exclude toàn bộ `..application..` khỏi architecture rule.

**Yêu cầu:** vấn đề và cách sửa?

**Gợi ý đáp án:** scope ngoại lệ quá rộng có thể che dependency sai mới ở nhiều class. Chọn ngoại lệ theo class/dependency cụ thể, kèm lý do, owner, review date; test một vi phạm tương tự ngoài vùng ngoại lệ vẫn bị bắt.

### Bài 13 — Canary không chứng minh gate

**Đề:** chèn vi phạm đúng rule, analyzer báo finding, nhưng CI job vẫn xanh và PR vẫn merge được.

**Yêu cầu:** kết luận gì?

**Gợi ý đáp án:** detector có thể hoạt động, **blocking gate chưa được chứng minh**. Kiểm tra severity threshold, failOnViolation hoặc mapping exit code, step continue-on-error, required check và branch protection; chạy lại sau sửa.

### Bài 14 — UNKNOWN không phải an toàn

**Đề:** solver timeout, không xuất phản ví dụ và pipeline in “0 issues”.

**Yêu cầu:** nên ghi trạng thái nào?

**Gợi ý đáp án:** `INCONCLUSIVE/INCOMPLETE` theo taxonomy, kèm timeout và scope; không tự nâng thành `PROVED SAFE`. Cần chạy lại hoặc bổ sung phương pháp kiểm tra.

### Bài 15 — Chọn giữa rule cú pháp và thuộc tính ngữ nghĩa

**Đề:** nhóm muốn “mọi resource do method sở hữu được đóng”, nhưng rule hiện bắt “mọi method phải có chữ `close`”.

**Yêu cầu:** sửa khái niệm nào trước?

**Gợi ý đáp án:** sửa **đặc tả thuộc tính và mô hình ownership** trước; sau đó thiết kế typestate theo CFG/exception/transfer. Tìm chữ `close` là proxy quá thô, vừa báo giả vừa bỏ sót.

### Bài 16 — Kết luận sau test

**Đề:** rule phát hiện 100% trong 20 fixture đơn giản, CI pass. Người dùng tuyên bố “rule luôn đúng trên mọi Java program”.

**Yêu cầu:** nhận xét.

**Gợi ý đáp án:** không hợp lý. Bộ mẫu hữu hạn chứng minh kết quả trên mẫu, không phải mọi đường có reflection, alias, concurrency, dynamic loading và thư viện. Cần ghi tool/version, phạm vi, giới hạn, chưa xét và bổ sung test đại diện.

## 26. Checklist trước khi chấp nhận một rule mới

- [ ] Mục tiêu chất lượng được viết rõ, không chỉ slogan.
- [ ] Thuộc tính có **đối tượng, lượng từ, điều kiện và phản ví dụ**.
- [ ] Phạm vi module/source set/entrypoint đã xác định.
- [ ] Có ngữ nghĩa Java và hợp đồng thư viện phù hợp.
- [ ] Chọn mô hình đúng độ mạnh: AST, bytecode, CFG, dataflow, taint hoặc symbolic.
- [ ] Nêu rõ giới hạn alias, reflection, callback, concurrency, native code nếu liên quan.
- [ ] Rule ID, severity và trigger không bị nhầm với quality gate.
- [ ] Có ca **vi phạm trực tiếp** và **hợp lệ trực tiếp**.
- [ ] Có ca **near-miss**, biên ngưỡng, đường ngoại lệ hoặc interprocedural khi phù hợp.
- [ ] Có ca xác minh rule không vô tình pass khi scope rỗng.
- [ ] Có regression cho FP/FN đã gặp.
- [ ] Bằng chứng đánh giá không tự gán nhãn khi chưa review ground truth.
- [ ] Precision/recall nếu báo phải ghi tập mẫu và cách chọn mẫu.
- [ ] Exception/suppression có phạm vi nhỏ và lý do truy xuất được.
- [ ] Phân tích incomplete/unknown không được coi là “không có lỗi”.
- [ ] IDE, build và CI thực sự chạy rule trên đúng source/classpath.
- [ ] Canary chứng minh cả finding, exit status và gate nếu là rule bắt buộc.
- [ ] Có chủ sở hữu, version và quy trình cập nhật đặc tả sau thay đổi code/tool.

## 27. Tổng kết

1. **Yêu cầu chất lượng không tự biến thành luật.** Phải mô tả thuộc tính có phạm vi, ngữ nghĩa, lượng từ và một dạng phản ví dụ cụ thể.
2. **Đặc tả thuộc tính khác rule implementation.** Rule có thể chỉ phát hiện một phần lớp vi phạm; phải ghi đúng mức bao phủ.
3. **Chọn mô hình theo thuộc tính:** AST cho cấu trúc, bytecode cho dependency, CFG/dataflow cho trạng thái, taint cho nguồn–đích và symbolic execution cho path conditions.
4. **Tính đúng phải gắn với giả định:** caller, library, nullness, alias, exception, thread, reflection và cấu hình runtime có thể làm thay đổi kết luận.
5. **Kiểm thử rule phải có positive, negative, biên, near-miss, regression và ca canary**; một ca vi phạm bị bắt không chứng minh rule hoàn hảo.
6. **False positive và false negative đều cần được đo và phân tích.** Số finding thấp hoặc tỷ lệ trên một tập mẫu thiên lệch không tự đánh giá chất lượng rule.
7. **Ngưỡng, severity, baseline, suppression và quality gate là các lớp khác nhau.** Sửa cấu hình để hết cảnh báo không làm code tự an toàn.
8. **Kết quả incomplete/UNKNOWN cần được giữ nguyên tính chưa xác định**. Không có báo cáo lỗi chỉ có ý nghĩa trong phạm vi analyzer đã thật sự chạy và hoàn tất.
9. **Rule cần sống cùng codebase:** version hóa đặc tả, lưu bằng chứng, ngoại lệ hẹp, regression tests và kiểm chứng hoạt động thật trong IDE/build/CI.

Câu hỏi quan trọng nhất khi thiết kế một quy tắc phân tích tĩnh không phải “công cụ có sẵn rule nào?”, mà là **“Thuộc tính nào của mã Java cần đúng, một phản ví dụ trông ra sao, mô hình nào đủ để tìm nó và những ca kiểm thử nào sẽ bác bỏ một implementation rule sai?”**. Khi trả lời được những câu hỏi đó, nhóm có thể chuyển khẩu hiệu chất lượng thành những kiểm tra cụ thể, có thể bảo trì và có giới hạn được công bố rõ ràng.
