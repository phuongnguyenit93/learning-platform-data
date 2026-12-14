# Ranh giới với luật kiến trúc, phân tích dependency và phát hiện mã trùng

Khi nhắc tới **phân tích tĩnh** (*static analysis*), người học thường nghĩ đến những cảnh báo như dereference `null`, tài nguyên chưa đóng hoặc dữ liệu không tin cậy đi tới một API nguy hiểm. Tuy nhiên, trong một dự án Java, các công cụ cùng xuất hiện trong IDE, build và CI còn có thể báo **module phụ thuộc sai tầng**, **dependency tạo vòng**, **thư viện bên ngoài không được phép dùng**, hoặc **hai đoạn mã giống nhau đáng kể**.

Các loại kết quả đó có liên hệ với phân tích tĩnh nhưng **không phải cùng một bài toán**. Một vi phạm luật kiến trúc chưa chắc là bug runtime. Một cạnh dependency không nhất thiết là một lời gọi phương thức xảy ra lúc chạy. Hai hàm giống nhau về văn bản không nhất thiết có cùng hành vi; còn hai hàm làm cùng một việc có thể không bị detector mã trùng tìm thấy.

Bài thuộc chương **Luật và mẫu lỗi** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là thiết lập ranh giới rõ giữa **rule phát hiện bug**, **luật kiến trúc**, **phân tích phụ thuộc** và **phát hiện mã trùng**, đồng thời chỉ ra cách kết hợp chúng để hiểu rủi ro kỹ thuật, kiểm tra kết quả, giảm false positive và thiết kế quality gate cho dự án Java.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt bốn câu hỏi: **chương trình có thể gặp lỗi gì**, **mã đang vi phạm cấu trúc nào**, **thành phần nào phụ thuộc thành phần nào** và **mã nào giống nhau**.
2. Nhận dạng các loại đồ thị khác nhau: **CFG**, **call graph**, **dependency graph** và đồ thị quan hệ clone.
3. Giải thích cơ chế của các luật tầng kiến trúc (*layer rules*), ranh giới package/module, dependency cycle và dependency hướng vào domain.
4. Biết phân biệt **dependency khai báo** trong build với **phụ thuộc thực tế được tham chiếu** trong source/bytecode; hiểu giới hạn reflection, classpath và code sinh.
5. Phân biệt các kiểu mã trùng **Type-1, Type-2, Type-3** và **Type-4**, cùng mức chắc chắn khác nhau của kết quả.
6. Phân loại finding, điều tra false positive/false negative, và cấu hình riêng **bug gate**, **architecture gate**, **dependency gate**, **duplication gate** trong IDE, build và CI.

## 1. Bốn câu hỏi, bốn mục tiêu khác nhau

Hãy tưởng tượng một ứng dụng Java xử lý đơn hàng có các package `web`, `application`, `domain` và `infrastructure`.

- Một controller dùng `request.getCustomerId().length()` khi `getCustomerId()` có thể trả `null`: đây là câu hỏi về **lỗi runtime**.
- Lớp thuộc `domain` import trực tiếp lớp repository của `infrastructure`: đây có thể là **vi phạm luật kiến trúc**.
- Module `checkout` phụ thuộc `orders`, và `orders` lại phụ thuộc `checkout`: đây là vấn đề **đồ thị phụ thuộc có chu trình**.
- Hai service chứa 30 dòng xử lý tương tự, chỉ khác tên biến: đây là ứng viên **mã trùng**.

Một báo cáo tổng hợp có thể đưa cả bốn mục vào cùng bảng “Code Quality”, nhưng để quyết định mức độ nghiêm trọng và cách sửa, ta cần hiểu **cơ chế phát hiện**.

| Nhóm | Câu hỏi chính | Dữ liệu thường dùng | Kết quả điển hình |
|---|---|---|---|
| **Bug-pattern / semantic SAST rule** | Có đường thực thi nào vi phạm thuộc tính an toàn không? | AST, CFG, data flow, abstract interpretation, call graph, hợp đồng API | Possible NPE, resource leak, taint tới sink |
| **Architecture conformance** | Cấu trúc mã có tuân theo quy tắc thiết kế được khai báo không? | Package, class, annotation, module, bytecode dependency, kiến trúc chuẩn | Domain phụ thuộc infrastructure; sai chiều tầng |
| **Dependency analysis** | Những thành phần nào tham chiếu, yêu cầu hoặc kéo theo nhau? | Manifest build, classpath, symbol, bytecode, module graph | Cycle, dependency không cần thiết, module/library coupling |
| **Clone / duplication detection** | Những đoạn mã nào giống nhau theo thước đo được chọn? | Text, token, AST, cấu trúc hoặc biểu diễn ngữ nghĩa | Clone group, duplicate blocks, duplication ratio |

Cả bốn đều có thể dùng kỹ thuật phân tích tĩnh vì **không cần chạy chương trình với input cụ thể** để tạo ra một số kết quả. Nhưng “static” chỉ mô tả **thời điểm/cách quan sát mã**, không biến mọi loại kết quả thành chứng minh bug runtime.

### 1.1. Phân biệt “không hợp quy tắc” với “có đường gây lỗi”

Một luật kiến trúc có thể nêu:

> “Lớp trong `domain` không được phụ thuộc trực tiếp vào lớp trong `infrastructure`.”

Nếu phát hiện `domain.OrderService` import `infrastructure.JpaOrderRepository`, công cụ có thể chứng minh **có tham chiếu trái luật** theo mô hình dependency đã chọn. Nó không nhất thiết chứng minh chương trình sẽ throw exception hoặc bị tấn công.

Ngược lại, một phương thức không vi phạm bất kỳ luật package nào vẫn có thể dereference `null`. Chất lượng thiết kế và an toàn thực thi hỗ trợ nhau nhưng **không bao hàm lẫn nhau**.

## 2. Định nghĩa chính xác của một “rule” phụ thuộc nhóm kiểm tra

Một rule cần tối thiểu:

1. **Đối tượng kiểm tra:** lệnh, biểu thức, method, class, package, module, dependency hay đoạn mã.
2. **Tiêu chí vi phạm:** nullness, quan hệ phụ thuộc, chu trình, mức tương tự, hay một hợp đồng cụ thể.
3. **Phạm vi:** source set, module, classpath, rule set, version, generated code, test hay production.
4. **Chứng cứ:** đường data flow, cạnh đồ thị, cặp đoạn mã hoặc lời giải thích về hợp đồng.
5. **Chính sách xử lý:** bug thực sự cần sửa, vi phạm cấu trúc cần refactor, cảnh báo nâng cao cần triage, hoặc chỉ số cần theo dõi.

Ví dụ cùng một statement:

```java
auditRepository.save(event);
```

Có thể được diễn giải theo nhiều hướng:

- **Bug pattern:** `auditRepository` có thể `null` không?
- **Architecture:** lớp đang chứa câu lệnh có được phép tham chiếu `AuditRepository` không?
- **Dependency:** câu lệnh tạo một tham chiếu tĩnh đến những class/method nào? Module nào cung cấp `AuditRepository`?
- **Duplication:** đoạn lệnh và các lệnh xung quanh có giống một block khác không?

Mỗi công cụ có thể cung cấp một phần kết quả. Không nên tự động gắn cùng một nhãn severity, bằng chứng hay giả định soundness cho mọi nhóm.

## 3. Phân biệt CFG, call graph và dependency graph

Các đồ thị này liên quan nhưng **đỉnh/cạnh có ý nghĩa khác nhau**.

| Đồ thị | Đỉnh | Cạnh có nghĩa là | Điều không thể suy ra trực tiếp |
|---|---|---|---|
| **Control-flow graph (CFG)** | Basic block hoặc instruction trong một phương thức | Điều khiển có thể chuyển từ điểm này sang điểm khác | Một phương thức ngoài sẽ được gọi bao nhiêu lần |
| **Call graph** | Method hoặc cặp method–context | Một call site có thể gọi một callee | Callee chắc chắn chạy trong mọi lần thực thi |
| **Class/package dependency graph** | Class, package hoặc module | Một thành phần có quan hệ tham chiếu/phụ thuộc được định nghĩa | Có một đường thực thi đi qua cạnh đó |
| **Build dependency graph** | Artifact, module build và configuration | Artifact/module đòi hỏi thành phần khác để build hoặc chạy | Mã ứng dụng có trực tiếp gọi API của thành phần đó |
| **Clone graph** | Đoạn mã hoặc nhóm clone | Hai đoạn đủ giống theo metric/thuật toán | Hai đoạn tương đương ngữ nghĩa hoặc luôn có cùng bug |

Ví dụ:

```text
A.java imports B           => class dependency A ---> B
B.java calls C.run()        => call edge B.run ---> C.run (nếu dispatch phù hợp)
if (flag) C.run()           => CFG giữ cạnh true/false tới call site
Snippet S1 ~ Snippet S2     => clone/similarity relationship S1 --- S2
```

Dấu `A → B` chỉ có ý nghĩa khi biết **loại đồ thị**. Trong dependency graph, chiều mũi tên thường được quy ước là **thành phần sử dụng → thành phần được sử dụng**; trong một số công cụ báo cáo, chiều có thể ngược. Cần xác minh quy ước trước khi đọc chu trình hoặc đánh giá mức coupling.

### 3.1. Dependency không đồng nghĩa khả đạt runtime

```java
import com.example.payments.PaymentClient;

final class Checkout {
    PaymentClient client;

    void optionalPayment(boolean usePayment) {
        if (usePayment) {
            client.charge(100);
        }
    }
}
```

Lớp `Checkout` có **phụ thuộc kiểu** `PaymentClient` qua khai báo field và lời gọi. Nhưng nếu `usePayment == false`, lần gọi `optionalPayment` này không thực thi `charge`.

Thậm chí field khai báo mà không bao giờ được dùng vẫn có thể tạo một quan hệ class dependency tùy tiêu chí công cụ, trong khi call graph không có cạnh gọi method tương ứng. Đây là lý do không nên dùng “có import/phụ thuộc” để khẳng định “đường xử lý này chắc chắn chạy”.

## 4. Luật kiến trúc: biến quyết định thiết kế thành ràng buộc kiểm tra

Kiến trúc phần mềm thường đặt ra những bất biến cấu trúc:

- **Tầng trình bày** được gọi tầng ứng dụng, nhưng không truy cập trực tiếp persistence.
- **Domain** không phụ thuộc chi tiết HTTP, ORM, logging hoặc framework bên ngoài theo chính sách đã định.
- Các lớp trong một package chỉ được truy cập từ danh sách module cho phép.
- Không có **dependency cycle** giữa các module ở ranh giới kiến trúc.
- Một nhóm service chỉ tương tác với nhau qua API công khai, không import lớp nội bộ.
- Các adapter phụ thuộc vào port/interface thuộc tầng trong, không để tầng trong phụ thuộc trực tiếp adapter cụ thể.

Đây là các **quy tắc do nhóm chọn**, không phải những định luật chung của Java. Một dự án nhỏ có thể chấp nhận cấu trúc khác; một kiến trúc hexagonal áp dụng chính sách nghiêm hơn.

### 4.1. Ví dụ vi phạm hướng phụ thuộc

Giả sử cấu trúc mong muốn:

```text
com.example.shop
  web
  application
  domain
  infrastructure
```

Một luật thiết kế:

```text
web ----------> application ----------> domain
                       ^                  ^
                       |                  |
               infrastructure ------------+
           (infrastructure được phép phụ thuộc domain/ports)

Cấm: domain --------------------------> infrastructure
```

Một ví dụ vi phạm (mỗi khai báo thuộc file/package phù hợp):

```java
// Trong com.example.shop.domain.OrderService.java
package com.example.shop.domain;

import com.example.shop.infrastructure.JpaOrderRepository;

public final class OrderService {
    private final JpaOrderRepository repository;

    public OrderService(JpaOrderRepository repository) {
        this.repository = repository;
    }
}
```

Nếu chính sách là domain không biết infrastructure, field và constructor ở đây đã đưa một **concrete adapter type** vào domain. Chương trình có thể hoạt động bình thường, nhưng coupling làm domain khó kiểm thử riêng, khó thay đổi persistence và phá ranh giới cần giữ.

Một cách thiết kế khác là để domain hoặc application định nghĩa một **port**:

```java
// Trong com.example.shop.domain.OrderRepository.java
package com.example.shop.domain;

public interface OrderRepository {
    void save(String orderId);
}
```

```java
// Trong com.example.shop.domain.OrderService.java
package com.example.shop.domain;

public final class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public void place(String id) {
        repository.save(id);
    }
}
```

```java
// Trong com.example.shop.infrastructure.JpaOrderRepository.java
package com.example.shop.infrastructure;

import com.example.shop.domain.OrderRepository;

public final class JpaOrderRepository implements OrderRepository {
    @Override
    public void save(String orderId) {
        // Triển khai truy cập dữ liệu, rút gọn để minh họa.
    }
}
```

Sau thay đổi:

```text
OrderService (domain) ------> OrderRepository (domain port)
JpaOrderRepository (infra) -> OrderRepository (domain port)
```

**Đây là sửa cấu trúc phụ thuộc**; nó không tự sửa lỗi kiểm tra input, tài nguyên chưa đóng hay giao dịch không nhất quán trong implementation. Vẫn cần bug-pattern analysis và kiểm thử hành vi.

## 5. Luật kiến trúc có thể kiểm tra tự động như thế nào?

Trong Java, một hướng phổ biến là viết **architecture tests** trên classpath/bytecode. Ví dụ dạng minh họa bằng API của **ArchUnit**: import các class cần kiểm tra, chọn một quy tắc và để test runner báo vi phạm.

Đoạn ví dụ cho dự án có hỗ trợ ArchUnit với JUnit 5:

```java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.shop")
class LayerRules {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_infrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..", "..web..");
}
```

Điều cần hiểu:

1. `@AnalyzeClasses` chọn phạm vi class import cho kiến trúc test.
2. `noClasses().that()...should()...` định nghĩa bất biến cấu trúc.
3. `dependOnClassesThat()` nói về **class dependencies** theo cách ArchUnit mô hình, không phải chỉ một lời gọi runtime.
4. Muốn chạy cần dependency/test engine và cấu hình build tương ứng; **đoạn code không tự khiến mọi source set được quét**.
5. Pattern package phải khớp cấu trúc dự án. Nếu package bị đổi tên hoặc nằm ngoài scope import, một test có thể **không thấy vi phạm**.

Đây là một ví dụ API nhằm học ý tưởng. Cách import rule và cú pháp có thể thay đổi theo phiên bản công cụ; khi triển khai cần đối chiếu tài liệu version đang dùng.

### 5.1. Luật cấm phụ thuộc cần xác định mức độ

Một luật có thể chỉ cấm **phụ thuộc trực tiếp**, hoặc cấm cả phụ thuộc **gián tiếp** qua chuỗi dài. Hai cách có ý nghĩa khác nhau:

```text
A -> B -> C
```

- Nếu luật chỉ cấm A **trực tiếp** phụ thuộc C, graph trên **không có cạnh A → C**.
- Nếu luật cấm A **có đường đi phụ thuộc đến** C, graph trên **vi phạm**.

Đừng tự diễn giải một API “depend on” theo nghĩa transitive nếu nó chỉ kiểm tra những dependency gắn trực tiếp với class. Với giới hạn kiến trúc theo tầng, cách lựa chọn **direct/transitive** quyết định kết quả.

### 5.2. Test kiến trúc không thay thế source-level rule

Architecture test thường thấy cấu trúc đã được biên dịch/nhập vào. Nó có thể bỏ qua **phần mềm chưa compile**, class trong dependency không được import hoặc các tương tác động chưa mô hình. Trong khi đó, một rule source-level có thể phát hiện import không hợp lệ ngay khi sửa file.

Hai cách có thể bổ trợ: source lint phản hồi nhanh và kiểm tra class-level sau compile xác nhận trên artifact. Cả hai đều cần ghi rõ **scope**.

## 6. Phân tích dependency có nhiều tầng nghĩa

Một câu “module A phụ thuộc module B” có thể chỉ ít nhất bốn loại quan hệ:

| Loại dependency | Dữ liệu phát sinh | Ví dụ | Câu hỏi |
|---|---|---|---|
| **Khai báo trong build** | Maven POM, Gradle configuration | Module `checkout` khai báo `orders` | Build yêu cầu artifact nào? |
| **Transitive dependency** | Đồ thị giải quyết dependency của build tool | `checkout → framework-A → library-B` | Artifact nào bị kéo vào classpath? |
| **Static code dependency** | Import, extends/implements, chữ ký, annotation, bytecode reference | `OrderService` dùng `OrderRepository` | Class/package nào thực sự tham chiếu kiểu nào? |
| **Runtime/dynamic dependency** | Reflection, DI config, ServiceLoader, plugin loading, RPC | Cấu hình chọn implementation khi chạy | Thành phần nào có thể được nạp/gọi lúc runtime? |

Một analyzer dependency tốt phải nói rõ nó đang trả lời câu nào. **Build dependency graph** không tự là **call graph** hay bằng chứng một lỗ hổng thư viện có thể bị khai thác.

### 6.1. Declared, resolved, used và unused không đồng nghĩa

Xem một cấu hình Gradle dạng minh họa:

```gradle
dependencies {
    implementation(project(":orders"))
    implementation("com.example:library-a:1.0")
    testImplementation("org.example:test-helper:2.0")
}
```

- **Declared:** cấu hình có ba entry.
- **Resolved:** các entry có thể kéo thêm dependency bắc cầu theo metadata và cấu hình.
- **Referenced by bytecode:** chỉ những class mà bytecode thực sự dùng được thể hiện theo cách phân tích tĩnh thông thường.
- **Used at runtime:** ứng dụng có thể load code qua reflection/ServiceLoader hoặc cơ chế khác, dù không có call site tĩnh nhìn thấy.

Vì thế, nếu tool báo một dependency **không được dùng theo bytecode**, cần cân nhắc liệu thư viện có phục vụ **runtime registration, annotation processing, plugin loading hoặc cấu hình framework** không trước khi xóa.

### 6.2. Các loại scope/configuration làm thay đổi đồ thị

Trong JVM ecosystem, phụ thuộc có thể có scope compile, runtime, test, annotation processor hoặc source set khác. Nếu chỉ phân tích `main compileClasspath`, ta có thể không thấy dependency chỉ tồn tại ở `testRuntimeClasspath`; nếu chỉ quét test source, ngược lại có thể bỏ sót class production.

**Câu hỏi bắt buộc:** “Đồ thị này được dựng từ configuration nào và cho artifact/source set nào?” Một dashboard có một con số `N dependencies` mà không chỉ ra scope chưa đủ để kết luận mức coupling của cả dự án.

## 7. Minh họa công cụ phân tích dependency Java

Các lệnh sau mang tính **tham khảo cách thu thập dữ liệu**, không giả định dự án nào cũng dùng cùng build tool hoặc cài sẵn mọi plugin.

### 7.1. Maven: dependency tree

Trong dự án Maven có cấu hình/plugin cần thiết, có thể xem đồ thị dependency đã giải quyết:

```bash
mvn dependency:tree
```

Báo cáo giúp xác định artifact trực tiếp và bắc cầu theo quy tắc Maven đang dùng. Nó **không chứng minh** code thực sự gọi vào một class nào của dependency đó.

### 7.2. Gradle: dependency configuration

Trong dự án Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Đồ thị này phù hợp để hỏi những artifact nào được giải quyết cho `runtimeClasspath` của project/task đang xét. Với multi-project build, cần chọn đúng subproject; source set khác có configuration khác.

**Lưu ý:** kết quả có thể khác giữa nền tảng, version Gradle, dependency locking và cấu hình build. Không dùng một bản log cũ làm bằng chứng cho build ở commit mới.

### 7.3. JDK `jdeps`: class/module dependency

Đối với mã đã biên dịch thành JAR, JDK cung cấp `jdeps` để kiểm tra phụ thuộc tĩnh trong bytecode. Ví dụ:

```bash
jdeps --summary --recursive build/libs/application.jar
```

Tên artifact là minh họa. `jdeps` có thể cho biết dependency ở mức package/module/class theo tùy chọn, nhưng:

- Cần cung cấp module path hoặc classpath phù hợp để phân giải dependency ngoài.
- **Không** suy ra mọi lớp có thể được load qua reflection, JNI hoặc cấu hình runtime.
- Không thay thế đồ thị Maven/Gradle ở mức **artifact resolution**.
- Báo cáo bytecode phụ thuộc **bản build thực tế**, không nhất thiết khớp với source đang mở chưa compile.

Nếu tool báo class không tìm được, kết quả cần gắn trạng thái **thiếu dependency**, không được coi đường tham chiếu đó tự nhiên biến mất.

## 8. Chu trình dependency và coupling khác bug như thế nào?

Giả sử:

```text
checkout ------> orders
    ^               |
    |               v
    +------------- shared
```

Sơ đồ trên tạo chu trình `checkout → orders → shared → checkout`. Một công cụ dependency-cycle có thể phát hiện nó bằng thuật toán đồ thị, ví dụ tìm **strongly connected components (SCCs)** hoặc duyệt DFS.

### 8.1. Định nghĩa chu trình

Một chu trình có dạng:

\[
M_1\to M_2\to\cdots\to M_k\to M_1.
\]

Với `M_i` là module hoặc package được định nghĩa trong phạm vi phân tích. Chu trình có thể:

- Làm việc thay đổi một module kéo theo build/test của module khác.
- Khó phân tách ownership hay ranh giới phát hành.
- Tăng khó khăn khi trích xuất một module độc lập.
- Làm các quy tắc hướng phụ thuộc của kiến trúc tầng bị vi phạm.

Nhưng chu trình **không tự chứng minh có deadlock** hoặc chương trình lặp vô hạn. Một dependency cycle là hiện tượng **cấu trúc**; deadlock và infinite recursion liên quan **đường thực thi, lock state hoặc call stack**, đòi hỏi phân tích riêng.

### 8.2. Chu trình ở mức nào?

- Class cycle: `ClassA` và `ClassB` tham chiếu nhau.
- Package cycle: package A tham chiếu B và ngược lại.
- Module/build cycle: các project/artifact phụ thuộc qua lại trong đồ thị build.
- Runtime/service cycle: các service gọi nhau qua mạng, có thể có hoặc không có phụ thuộc compile.

Một **package cycle** chưa chắc tương đương một **build-module cycle**: nhiều package có thể nằm trong một artifact; ngược lại một module có thể chứa nhiều package. Khi báo “cycle”, luôn ghi **node kind và tập cạnh**.

## 9. Phụ thuộc hướng vào domain: giới hạn và ngoại lệ hợp lý

Trong kiến trúc hướng domain, thường muốn giữ **business model và quy tắc cốt lõi** độc lập với cách lưu trữ, HTTP, messaging hoặc framework. Nhưng điều này là một **ràng buộc thiết kế**, không phải thuật toán phát hiện nullness.

Ví dụ:

```text
web controller -> application service -> domain port
database adapter ---------------------> domain port
```

Nếu domain cần truy cập cơ sở dữ liệu, nó có thể gọi **interface port** được định nghĩa ở phía trong; adapter ở phía ngoài implement port. Điều này giúp đảo chiều phụ thuộc trong source.

Tuy nhiên:

- Không phải mọi `domain` đều phải hoàn toàn không import thư viện nào. Nhóm cần **allowlist/denylist** phù hợp.
- Một thư viện kiểu số, logging abstraction hoặc annotation có thể được chấp nhận nếu policy cho phép.
- Một adapter đưa dữ liệu không hợp lệ vào domain vẫn có thể gây bug dù dependency direction đúng.
- Một hệ thống chạy đúng trên mọi test vẫn có thể vi phạm kiến trúc và khiến bảo trì khó hơn.

**Điểm phân biệt:** architecture rule kết luận “vi phạm mô hình tổ chức mã”; SAST bug rule kết luận “có thể vi phạm một thuộc tính hành vi”. Cả hai cần bằng chứng nhưng tính chất được chứng minh khác nhau.

## 10. Phát hiện mã trùng: similarity không phải dependency

**Clone detection** tìm các đoạn mã đủ giống theo một tiêu chí. Một đoạn mã có thể trùng vì copy–paste, sinh mã, triển khai cùng một template hay đơn giản làm một việc tương tự.

Ví dụ hai phương thức:

```java
static int subtotalA(int unitPrice, int count) {
    int amount = unitPrice * count;
    if (amount < 0) {
        return 0;
    }
    return amount;
}

static int subtotalB(int price, int quantity) {
    int sum = price * quantity;
    if (sum < 0) {
        return 0;
    }
    return sum;
}
```

Hai đoạn khác tên biến nhưng cấu trúc gần như đồng nhất. Một detector token/AST đã chuẩn hóa identifier có thể đưa chúng vào một **clone group**.

Điều đó chưa chứng minh cả hai đáng được gom thành một hàm: cần kiểm tra **ngữ nghĩa nghiệp vụ**, kiểu dữ liệu, chính sách overflow, yêu cầu thay đổi độc lập và API ownership. Một refactor thiếu cân nhắc có thể làm hai luồng nghiệp vụ vốn độc lập bị buộc thay đổi cùng nhau.

### 10.1. Các loại clone thông dụng

| Kiểu | Mô tả | Ví dụ | Khả năng tìm bằng phương pháp |
|---|---|---|---|
| **Type-1** | Giống nhau về mã, chỉ khác khoảng trắng/comment/format | Hai block giống gần như nguyên văn | So sánh text sau chuẩn hóa |
| **Type-2** | Giống cấu trúc, khác tên biến, literal hoặc tên kiểu tùy định nghĩa | `unitPrice * count` vs `price * quantity` | Token/AST normalization |
| **Type-3** | Đoạn tương tự nhưng có thêm/xóa/sửa statement | Một bản thêm logging hoặc guard | Near-miss/token/AST matching |
| **Type-4** | Tương tự về chức năng/ngữ nghĩa nhưng khác đáng kể về cú pháp | Loop cộng tổng vs Stream API cho tổng theo điều kiện tương đương | Phân tích ngữ nghĩa, heuristic, test/symbolic reasoning |

Cách gọi Type-1 đến Type-4 là **phân loại thường gặp**, nhưng mỗi detector có ngưỡng và định nghĩa riêng. Đặc biệt, phát hiện Type-4 **khó hơn nhiều**; một mô hình similarity cao không phải chứng minh chương trình có cùng ngữ nghĩa trên mọi input.

### 10.2. “Mã giống” có thể cùng bug nhưng không mặc định

Hai đoạn copy cùng một điều kiện sai có thể lặp lại bug. Khi sửa một bug ở bản A, nên tìm những đoạn tương tự ở bản B và kiểm tra. Đây là một giá trị thiết thực của clone detection.

Tuy nhiên, một warning mã trùng **không tương đương bug finding**: để kết luận có lỗi phải kiểm tra hành vi hoặc quy tắc bị vi phạm trong từng đoạn.

## 11. Thuật toán phát hiện mã trùng và trade-off

Có nhiều cấp độ biểu diễn mã dùng cho clone detection.

### 11.1. So sánh văn bản hoặc dòng

- Chia source thành dòng/block rồi chuẩn hóa khoảng trắng, comment.
- So sánh đoạn liên tiếp hoặc tính hash cho các mảnh.

**Ưu điểm:** đơn giản, nhanh, dễ giải thích. **Hạn chế:** thay tên biến hoặc chèn một lệnh có thể khiến clone bị bỏ sót.

### 11.2. So sánh token

- Dùng lexer biến code thành chuỗi token.
- Có thể chuẩn hóa identifier/literal để phát hiện Type-2.
- Dùng hashing, suffix structures hoặc tìm chuỗi con tương tự.

**Ưu điểm:** chịu được thay đổi định dạng và một phần đổi tên. **Hạn chế:** khi chuẩn hóa quá mạnh, các đoạn có nghĩa khác nhau bị coi là giống nhau.

### 11.3. So sánh AST/cấu trúc

- Parse code thành AST, so sánh subtree hoặc cấu trúc node.
- Có thể bỏ khác biệt nhỏ ở tên biến và literal.

**Ưu điểm:** hiểu hình thức cú pháp tốt hơn text. **Hạn chế:** phụ thuộc parser và version ngôn ngữ; code cùng nghĩa nhưng cấu trúc khác xa vẫn có thể không match.

### 11.4. So sánh PDG hoặc ngữ nghĩa gần đúng

Một số kỹ thuật nghiên cứu dùng **program dependence graph (PDG)**, biểu diễn embedding hoặc quan hệ dữ liệu/điều khiển để tìm các đoạn tương tự về hành vi.

**Ưu điểm:** có thể nhận ra những mối tương đồng khó thấy qua token. **Hạn chế:** tốn chi phí, dễ phụ thuộc heuristic; tương đồng ngữ nghĩa tổng quát của chương trình là bài toán khó và không thể được giải đầy đủ cho mọi chương trình bằng một detector thực dụng.

### 11.5. Ngưỡng similarity không mang nghĩa phổ quát

Một detector có thể dùng số token liên tiếp tối thiểu, chiều dài clone, tỷ lệ dòng trùng hoặc một score similarity. Tham số khác nhau khiến cùng repository cho ra số lượng finding rất khác.

| Khi hạ ngưỡng | Khi nâng ngưỡng |
|---|---|
| Tìm nhiều đoạn nhỏ/tương tự yếu hơn | Chỉ giữ đoạn giống mạnh hoặc dài hơn |
| Tăng khả năng bắt clone gần đúng | Có thể bỏ sót clone nhỏ |
| Thường có thêm candidate cần review | Dễ bỏ qua những trùng lặp cần xử lý ở đoạn ngắn |

Không có quy tắc “mọi đoạn giống trên 70% đều phải refactor”. Quyết định cần xét **chi phí duy trì thay đổi đồng bộ, mức độ độc lập nghiệp vụ, kích thước, ownership và nguy cơ tái phát bug**.

## 12. False positive và false negative ở luật mã trùng

Ví dụ:

```java
// Hai lớp dùng cùng mẫu validate nhưng khác chính sách nghiệp vụ.
if (amount <= 0) {
    throw new IllegalArgumentException("amount");
}
```

Nhiều module có thể cố ý có guard giống nhau. Detector tìm được sự trùng lặp cú pháp, nhưng việc tạo shared helper cho mọi trường hợp có thể làm tăng coupling hoặc làm lu mờ ngữ nghĩa cục bộ.

### 12.1. False positive theo mục tiêu review

Với clone detection, nhãn “false positive” thường có nghĩa **đoạn mã được detector cho là giống nhưng không đáng xử lý theo chính sách**, không nhất thiết detector tính similarity sai.

Các tình huống:

- Code sinh từ schema/template, được cập nhật tự động.
- Hai đoạn giống vì quy định API bắt buộc boilerplate.
- Hai luồng nghiệp vụ cần khả năng thay đổi **độc lập**.
- Đoạn quá ngắn hoặc chỉ chứa cấu trúc thông dụng như getter/check null.
- Mã kiểm thử có fixture/setup lặp lại nhưng việc trừu tượng hóa làm giảm khả năng đọc.

### 12.2. False negative theo khả năng phát hiện

- Đoạn copy có thêm các câu lệnh, đổi cấu trúc control flow hoặc đặt lại biểu thức.
- Đoạn giống về nghiệp vụ nhưng dùng thuật toán khác.
- Detector chỉ quét `src/main/java` nhưng bản copy nằm ở `test` hoặc module khác.
- Parser không hỗ trợ syntax mới, hoặc tệp bị skip/timeout.
- Ngưỡng tối thiểu quá cao.

Một lần quét “0 duplicated blocks” chỉ có ý nghĩa **trong phạm vi, thuật toán và ngưỡng similarity được công bố**. Nó không chứng minh repository không có logic lặp ở mức khái niệm.

## 13. Tại sao một thay đổi có thể tác động cả ba loại kiểm tra?

Xét hai class lặp code gọi trực tiếp lớp persistence trong `domain`. Một đề xuất refactor là tạo helper dùng chung.

Ta cần đánh giá ba chiều:

1. **Duplication:** helper có giảm việc sửa cùng logic ở nhiều nơi không?
2. **Architecture:** helper mới sẽ thuộc package/tầng nào? Nếu đặt trong `domain` nhưng import `JpaRepository`, nó có thể **tạo vi phạm kiến trúc mới**.
3. **Bug semantics:** sau refactor, guard nullness, thứ tự đóng tài nguyên, transaction boundary và exception behavior có được giữ nguyên không?

Ví dụ refactor thiếu cân nhắc:

```text
Trước:
    domain.A  -> logic kiểm tra đơn hàng riêng
    domain.B  -> logic kiểm tra đơn hàng tương tự

Sau:
    domain.A  -> infrastructure.CommonJpaHelper
    domain.B  -> infrastructure.CommonJpaHelper

Duplication giảm,
nhưng domain trực tiếp phụ thuộc infrastructure tăng.
```

Một phương án khác có thể tách phần **quy tắc domain thuần** thành helper/service trong domain, còn xử lý persistence ở adapter phù hợp. **Không phải mọi duplication đều nên trừu tượng hóa**; quan trọng là giảm chi phí và rủi ro tổng thể, không chỉ tối thiểu hóa một metric.

### 13.1. Duplicate code và duplicate dependency là hai hiện tượng khác nhau

- **Duplicate code:** nhiều đoạn source giống nhau.
- **Duplicate dependency/artifact versions:** classpath/build có nhiều dependency hoặc nhiều version liên quan; đây là vấn đề dependency management.
- **Diamond dependency:** hai nhánh transitively kéo cùng library; chưa chắc có source code trùng.
- **Shaded/relocated classes:** một JAR có thể chứa bản sao class được đóng gói lại; cần kiểm tra artifact/package riêng.

Các thuật ngữ “duplicate” giống nhau nhưng đối tượng đo **không giống nhau**. Không dùng một clone detector source code để kết luận một hệ thống có xung đột version dependency hay không.

## 14. Ranh giới với kiểm tra lỗ hổng dependency (SCA)

**Software Composition Analysis (SCA)** thường quan tâm **thành phần/phụ thuộc bên thứ ba**, phiên bản, metadata thành phần, license hoặc lỗ hổng đã biết, thay vì chỉ phân tích đường dữ liệu trong code ứng dụng.

Ví dụ:

```text
app -> library-A:1.x -> library-B:2.y
```

Nếu `library-B` có advisory bảo mật phù hợp phiên bản, SCA có thể cảnh báo **component vulnerable**. Điều đó không tự chứng minh ứng dụng gọi đúng API dễ bị khai thác, cũng không chứng minh có đường tấn công từ đầu vào người dùng.

Ngược lại, một rule taint/SAST có thể chứng minh **đường input ngoài tới sink nguy hiểm** trong code ứng dụng mà không cần dependency nào có CVE.

| Câu hỏi | Cách tiếp cận chính |
|---|---|
| Thư viện bên thứ ba nào hiện diện trong artifact? | Dependency resolution, SBOM, SCA |
| Phiên bản nào liên quan một advisory đã biết? | SCA + nguồn advisory được cập nhật |
| Có đường thực thi thực sự dùng code bị ảnh hưởng? | Reachability, call graph, SAST/triage bổ sung |
| Dữ liệu ngoài có thể đến sink nguy hiểm trong code nội bộ? | Data-flow/taint SAST |
| Quy tắc không được phụ thuộc trực tiếp một library có bị vi phạm? | Architecture/dependency policy |

**Lưu ý:** một thành phần có advisory không phải lúc nào cũng khai thác được trong ứng dụng; nhưng không nên tự bỏ cảnh báo chỉ vì không thấy một call site tĩnh. Reflection, plugin, native code hoặc khởi tạo động có thể làm reachability phức tạp.

## 15. Các tiêu chí soundness và precision khác nhau theo từng công cụ

Không thể đánh giá cả bốn nhóm bằng cùng một khái niệm “soundness”.

### 15.1. Rule bug theo phân tích dữ liệu

Với mục tiêu tìm mọi đường có thể gây NPE, một phân tích bao trên muốn giữ đủ hành vi runtime để **không bỏ sót** trong mô hình. Nó có thể báo false positive vì state trừu tượng bao gồm đường không xảy ra.

### 15.2. Luật kiến trúc

Nếu quy tắc nói “không class nào trong `domain` tham chiếu trực tiếp tới `infrastructure`”, việc phân tích chính xác **toàn bộ class dependency theo định nghĩa đã chọn** có thể xác định vi phạm cấu trúc rõ ràng.

Nhưng nếu tool không import một module, bỏ qua generated bytecode hoặc không mô hình reflection, kết quả “không vi phạm” **chỉ đúng với phần quan sát được**.

### 15.3. Dependency analysis

Một resolved dependency graph có thể chính xác với **metadata build trong một configuration**, nhưng chưa phản ánh đầy đủ runtime class loading. Một bytecode graph có thể ghi đúng static references trong các class được quét nhưng không mô tả mọi dependency tải động.

### 15.4. Clone detection

Clone detector thường được đánh giá bằng **precision và recall trên tập clone theo định nghĩa/ground truth được chọn**, không bằng lập luận soundness về mọi đường thực thi. Với Type-4, tính tương đương ngữ nghĩa tổng quát của chương trình không được bảo đảm chỉ bằng similarity score.

| Nhóm | Bằng chứng dương tính thường mạnh ở đâu? | Khi nào “không có finding” dễ gây hiểu nhầm? |
|---|---|---|
| Bug rule | Data-flow trace từ nguồn đến sink cùng điều kiện | Timeout, thiếu summary, rule chưa bật |
| Architecture rule | Cạnh reference cụ thể vi phạm chính sách | Thiếu class/package, quy tắc package không bao phủ |
| Dependency analysis | Cạnh build/class reference có nguồn rõ | Scope sai, classpath thiếu, dynamic load |
| Clone detection | Hai vùng mã đạt metric tương tự | Ngưỡng cao, khác cú pháp, generated/excluded scope |

**Một công cụ có thể chạy thành công nhưng không kiểm tra toàn bộ hệ thống**. Cần phân biệt “0 finding trên phần đã phân tích” với “toàn bộ ranh giới đã được kiểm chứng”.

## 16. Ví dụ tổng hợp trên dự án Java nhiều module

Giả sử hệ thống `shop` được chia thành:

```text
shop/
  domain/
  checkout/
  persistence/
  web/
```

Chính sách nhóm đặt ra:

- `domain` không phụ thuộc `persistence` hoặc `web`.
- `checkout` chỉ dùng `domain` qua API được phép.
- Không có dependency cycle giữa các module production.
- Phải xử lý cảnh báo nullness, resource leak và SQL injection.
- Mã trùng vượt ngưỡng được review, không tự động kết luận bug.

Trong một lần phân tích, có bốn báo cáo:

| Finding | Công cụ/ý nghĩa | Hành động đầu tiên |
|---|---|---|
| `checkout.Payments.process` có thể dereference `null` | Bug-pattern/data-flow | Kiểm tra trace, guard, input, đường khả thi |
| `domain.OrderService → persistence.JpaOrderRepository` | Vi phạm luật kiến trúc | Kiểm tra chính sách và sửa hướng phụ thuộc/port |
| `checkout → persistence → checkout` | Chu trình dependency | Xác minh node/cạnh và tìm cách tách ranh giới |
| Hai block `calculateDiscount` giống ~85% theo detector | Clone candidate | So sánh nghiệp vụ, xác định có cần refactor không |

Giả sử nhóm chỉ sửa lỗi NPE. Pipeline có thể hết bug finding nhưng vẫn chưa đạt **architecture gate**. Giả sử nhóm xóa duplicate bằng helper đặt trong `persistence`; duplication giảm nhưng kiến trúc có thể tệ hơn.

Bởi vậy **mỗi finding cần trạng thái xử lý và owner thích hợp**, không chỉ một nút “Fix All”.

### 16.1. Khi phân loại cảnh báo, hãy hỏi

- **Có bằng chứng đường thực thi gây lỗi?** Nếu có, ưu tiên phân tích hành vi.
- **Có quy tắc thiết kế chính thức bị vi phạm?** Nếu có, đánh giá kiến trúc.
- **Có một cạnh đồ thị làm tăng coupling/cycle?** Nếu có, xem cấp độ dependency.
- **Chỉ có tỷ lệ giống mã cao?** Nếu có, đây là vấn đề similarity và maintainability cần review.
- **Có nhiều nhóm cùng báo?** Có thể sửa được nhiều vấn đề với một thay đổi, nhưng phải kiểm tra **ảnh hưởng chéo**.

## 17. Thiết kế quality gate cho từng loại kết quả

Một pipeline CI nên tách **trạng thái thực thi** với **chính sách đạt/chưa đạt**. Các gate có thể khác nhau:

| Gate | Điều kiện PASS minh họa | Điều cần tránh |
|---|---|---|
| **Bug gate** | Analyzer hoàn tất; không có finding vượt severity/policy | Xem 0 finding khi rule timeout là sạch |
| **Architecture gate** | Những quy tắc bắt buộc được kiểm tra trên đủ class/module; không vi phạm chưa được chấp nhận | Import nhầm package rồi báo “tuân thủ” |
| **Dependency gate** | Không có cycle/banned dependency theo graph và scope đã duyệt | Đọc build graph như call graph runtime |
| **Duplication gate** | Không có clone vượt ngưỡng review hoặc có ngoại lệ được phê duyệt | Coi mọi clone là bug và bắt refactor máy móc |

Một chính sách thực tế có thể quyết định **chặn CI** khi vi phạm architecture bắt buộc, **cảnh báo review** với clone mới, và **chặn release** khi có finding bảo mật nghiêm trọng. Đây là lựa chọn quản trị dự án, không phải quy luật chung của các công cụ.

### 17.1. Không để “skipped” trở thành “green”

Một lần quét rỗng có thể xuất phát từ:

- Task không được gọi.
- Test kiến trúc không import package bắt buộc.
- Project/module mới chưa được thêm vào scope.
- Dependency resolver thất bại.
- Clone detector bỏ qua generated hoặc test files nhưng nhóm lại yêu cầu xét những phần ấy.
- Parser không hỗ trợ Java syntax mới.
- Analyzer timeout, thiếu report hoặc upload lỗi.

Nên giữ ba trạng thái riêng:

```text
PASS       = scope/rule hoàn tất, đáp ứng policy
FAIL       = có finding vi phạm policy
INCOMPLETE = không chứng minh được scope/rule đã chạy đủ
```

Nếu có cả finding và incomplete, phải **giữ cả hai**. Một rule báo vi phạm thật trong 80 class không bù cho việc 20 class còn lại chưa được xét.

### 17.2. Manifest và provenance

Trước khi tin vào báo cáo tổng hợp, cần biết:

- Commit, JDK, compiler, plugin và tool version.
- Module/source set/classpath thực tế.
- Include/exclude, generated code policy.
- Rule set, ngưỡng clone, architecture baselines và suppressions.
- Số lượng đơn vị dự kiến và số lượng được phân tích thành công.
- Lỗi parse, timeout, skipped, unresolved dependency.
- Report có thật sự thuộc commit và configuration hiện tại không?

Một dashboard chỉ ghi `bugs=0, cycles=0, duplicates=0` mà không có **trạng thái hoàn tất** chưa đủ căn cứ để kết luận cả ba thuộc tính đều đạt.

## 18. Phân tích false positive và cách xử lý đúng loại

### 18.1. Vi phạm kiến trúc có thể bị báo do policy quá rộng

Giả sử rule cấm package `..infra..` và một package chứa **DTO thuần** vô tình có đoạn tên khớp pattern. Tool có thể báo một class không liên quan. Cần kiểm tra:

1. Định nghĩa package và đường dẫn chính xác.
2. Rule có áp dụng **mọi class** hay chỉ production class?
3. Vi phạm có thực sự trái chính sách không?
4. Cần sửa ranh giới code hay sửa rule pattern?

Nếu chính sách đúng nhưng code trái, không nên suppress chỉ vì chương trình hiện vẫn chạy.

### 18.2. Dependency “không dùng” có thể được load động

Nếu resolver/bytecode tool không thấy ai import một dependency, thư viện ấy vẫn có thể được gọi qua reflection, SPI, plugin framework hoặc cấu hình runtime. Kiểm tra **runtime registration và thử nghiệm tích hợp** trước khi xóa artifact.

Một bằng chứng mạnh hơn là tìm được toàn bộ đường tạo object, cấu hình và cơ chế nạp ở phạm vi vận hành. Dù vậy, một phép quét tĩnh thông thường không thể khẳng định phủ hết code động.

### 18.3. Mã trùng có thể nên giữ nguyên

Hai handler tương tự nhưng thuộc hai nghiệp vụ thay đổi độc lập có thể **không nên** chia sẻ một helper. Khi nhận clone warning, hãy trả lời:

- Chúng có cùng **khái niệm nghiệp vụ** hay chỉ giống cú pháp?
- Khi yêu cầu thay đổi, chúng có luôn phải đổi **cùng lúc**?
- Refactor có làm tăng coupling, khó đọc hoặc phá ranh giới module?
- Có bug cụ thể đang lặp lại không?
- Đây là mã sinh/test fixture hay source sở hữu trực tiếp?

Một quyết định “chấp nhận duplication” có lý do là kết quả review hợp lệ, dù metric không về 0.

### 18.4. Bug finding vẫn cần trace

Một bug rule có thể báo NPE trên đường thật không khả thi do thiếu path sensitivity. Để xác nhận, tìm **nguồn null, phép gán, guard, alias, callee, exception và sink**.

Không dùng câu “module đã đúng kiến trúc” hoặc “đã xóa duplicate” để bác bỏ NPE; hai loại kết luận không liên quan trực tiếp.

## 19. Chiến lược kết hợp công cụ theo chi phí

Không cần ép một analyzer làm mọi việc. Các công cụ chuyên biệt có thể dùng **các nguồn dữ liệu chung** như source AST, classfile, dependency metadata nhưng kiểm tra những thuộc tính khác nhau.

Một chiến lược theo tầng:

1. **IDE:** rule cú pháp, bug pattern nhanh, một phần lint/import restrictions; phản hồi gần vị trí sửa.
2. **Build local:** biên dịch, architecture tests, dependency insight, SAST/bytecode checks theo thời gian phù hợp.
3. **Pull request CI:** chạy rule quan trọng cho phạm vi thay đổi và toàn bộ scope bắt buộc theo policy; báo clone mới, module cycle mới.
4. **Release CI:** kiểm tra phạm vi production hoàn chỉnh, dependency graph, security scanning, kiến trúc và báo cáo chính thức.
5. **Định kỳ:** xem lại baseline, exception và các khoản nợ kỹ thuật như duplicated logic, cycles, rủi ro dependency.

Cần nhất quán về **cùng version và cùng phạm vi** giữa nơi hiển thị finding và nơi chặn merge/release. Nếu IDE chỉ quét file mở, đừng trình bày kết quả IDE như bằng chứng rằng toàn repository không vi phạm kiến trúc.

### 19.1. Một cảnh báo có thể được đưa qua đúng người xử lý

| Kết quả | Người/nhóm thường có đủ ngữ cảnh | Đích sửa điển hình |
|---|---|---|
| NPE hoặc resource leak | Người sở hữu method/module | Guard, ownership, exception flow, API contract |
| Vi phạm hướng dependency | Người sở hữu kiến trúc và module | Port/interface, di chuyển class, phân ranh giới |
| Cycle hoặc dependency không cần thiết | Người quản lý build/module | Build configuration, tách API, module split |
| Code clone | Người sở hữu cả các đoạn mã và review kiến trúc | Trừu tượng hóa có mục đích hoặc chấp nhận duplication |
| Dependency vulnerability | Security + owner của dependency | Đánh giá phạm vi ảnh hưởng, nâng version/giảm bề mặt |

Cùng một thay đổi có thể cần review của nhiều nhóm. Cách phân loại đúng giúp tránh sửa nhanh một metric rồi gây regression ở kiến trúc hoặc hành vi.

## 20. Bài tập thực hành

### Bài 1 — Phân loại finding

Xác định mỗi thông báo là **bug pattern**, **architecture rule**, **dependency analysis** hay **clone detection** (có thể hơn một nhóm):

1. `service.process()` có thể gọi trên receiver `null`.
2. `domain.CustomerService` import `web.HttpRequest`.
3. Module `payment` và `billing` phụ thuộc lẫn nhau.
4. Hai service có 45 dòng chỉ khác tên biến.
5. Thư viện A được khai báo trong build nhưng không có static reference trong bytecode đã quét.
6. Input không tin cậy tới `Statement.executeQuery` sau phép nối chuỗi.

### Bài 2 — Trực tiếp và gián tiếp

Cho `A → B` và `B → C` nhưng không có `A → C`. Luật cấm **direct dependency** của A tới C có bị vi phạm không? Luật cấm **transitive reachability** từ A tới C thì sao?

### Bài 3 — Ranh giới kiến trúc

Trong kiến trúc ports-and-adapters, một class `domain.OrderService` có field kiểu `infrastructure.JpaOrderRepository`. Đề xuất cách đổi hướng dependency để vẫn lưu đơn hàng nhưng domain không biết adapter cụ thể.

### Bài 4 — Dependency graph và call graph

Một lớp Java có field `PaymentService paymentService` nhưng không có phương thức nào dùng nó. Có thể tồn tại class dependency không? Có thể suy ra runtime có call đến `PaymentService` không? Vì sao?

### Bài 5 — Classpath thiếu

Một tool đọc classfile không tìm được dependency cung cấp `ExternalRepository`. Nó báo “0 architecture violations”. Có thể kết luận mọi lớp đã tuân thủ policy không? Hãy chỉ ra dữ liệu cần kiểm tra.

### Bài 6 — Loại clone

Phân loại gần đúng:

1. Hai block giống hệt, khác comment.
2. Hai block giống cấu trúc nhưng đổi tên biến và literal.
3. Một block được copy rồi thêm logging và một guard.
4. Hai thuật toán khác hình thức nhưng cùng ý nghĩa cho tập input xác định.

Tại sao loại thứ 4 cần thận trọng đặc biệt?

### Bài 7 — Chỉ số duplication

Một detector báo 25% dòng nằm trong clone group, nhưng 70% số dòng được đánh dấu là generated code theo cấu hình cho phép. Có thể kết luận 25% logic handwritten bắt buộc phải refactor không? Nêu ít nhất hai câu hỏi cần kiểm tra.

### Bài 8 — Refactor có thể gây regression

Hai class trong `domain` trùng logic kiểm tra giá. Một PR gom chúng thành helper `infrastructure.PriceUtility`. Clone finding biến mất nhưng rule kiến trúc báo vi phạm. Cần quyết định thế nào?

### Bài 9 — Security dependency và SAST

Một thư viện bị báo có advisory. Call graph tĩnh không thấy gọi API bị ảnh hưởng. Có thể kết luận chắc chắn không rủi ro không? Vì sao? Khi nào ta cần SCA, khi nào cần SAST/taint analysis?

### Bài 10 — Tính hoàn tất

Một PR có báo cáo `0 bug, 0 architecture violation, 0 clone` nhưng task của module mới bị skip. Quality gate nên là PASS, FAIL hay INCOMPLETE? Cần sửa pipeline theo nguyên tắc nào?

### Bài 11 — Đọc chu trình

Cho đồ thị:

```text
A -> B
B -> C
C -> A
C -> D
D -> E
```

Những module nào tạo một SCC chứa cycle? `D` và `E` có thuộc chu trình đó không? Một tool chỉ báo độ dài chu trình mà không nêu cạnh có đủ để sửa không?

### Bài 12 — Xây một bộ policy nhỏ

Đề xuất bốn rule cho một dịch vụ Java mới:

- Một rule runtime bug.
- Một rule kiến trúc.
- Một rule dependency.
- Một rule code duplication.

Với mỗi rule, hãy mô tả **phạm vi, điều kiện vi phạm, bằng chứng cần lưu và hành động khi tool không hoàn tất**.

### Gợi ý đáp án

- **Bài 1:** (1) bug pattern; (2) architecture; (3) dependency/architecture cycle theo policy; (4) clone; (5) dependency analysis với điều kiện scope; (6) taint/security bug pattern.
- **Bài 2:** Luật direct không vi phạm vì không có cạnh trực tiếp `A → C`. Luật transitive vi phạm vì có đường `A → B → C`.
- **Bài 3:** Định nghĩa interface `OrderRepository` trong domain/application theo kiến trúc đã chọn, cho `JpaOrderRepository` implement interface ấy, inject interface vào service; kiểm tra adapter còn được nối đúng ở composition root.
- **Bài 4:** Có class dependency qua field type. Không tự suy ra có invocation runtime; call site phải tồn tại/khả thi và receiver/callee được giải quyết phù hợp.
- **Bài 5:** Không. Phải xem danh sách class import thành công, classpath/module path, parser/resolver errors, các rule đã chạy và scope bắt buộc.
- **Bài 6:** Type-1, Type-2, Type-3, Type-4. Type-4 có thể cùng nghĩa trên một input subset nhưng khác trên input khác; similarity không phải bằng chứng tương đương cho mọi lần chạy.
- **Bài 7:** Không. Cần biết detector tính mẫu số thế nào, generated files có bị loại không, clone group thuộc module nào, mã còn lại có chung ý định nghiệp vụ hay không.
- **Bài 8:** Không chấp nhận helper sai tầng chỉ để giảm metric. Xem có thể đặt abstraction thuần trong domain hoặc giữ duplicate có chủ đích; test hành vi sau refactor.
- **Bài 9:** Không chắc chắn; có thể có reflection, dynamic loading, code path không nhìn thấy hoặc tính dễ bị khai thác phụ thuộc cấu hình. SCA nhận diện thành phần/advisory; SAST phân tích đường code/data flow và các sink.
- **Bài 10:** INCOMPLETE vì scope bắt buộc chưa được quét. Thêm module vào danh sách task, xác minh report và manifest; không để skip thành PASS.
- **Bài 11:** `A,B,C` tạo SCC có chu trình; `D,E` chỉ là nút downstream theo các cạnh đã nêu, không thuộc cycle đó. Cần danh sách node/cạnh để chọn vị trí phá cycle.
- **Bài 12:** Ví dụ NPE rule phân tích toàn bộ production method; domain không depend infra; module graph không cycle; clone block trên ngưỡng được review. Mỗi rule cần đủ manifest và report; timeout/skip/error báo INCOMPLETE thay vì clean.

## 21. Checklist khi đọc một báo cáo “code quality”

- [ ] Tôi đã xác định cảnh báo thuộc **hành vi runtime, luật kiến trúc, dependency graph hay clone similarity**.
- [ ] Tôi hiểu **đỉnh/cạnh/đoạn mã** mà tool dùng làm đơn vị phân tích.
- [ ] Tôi biết kết quả là **vi phạm chắc chắn của một rule cấu trúc** hay **khả năng nguy hiểm được xấp xỉ**.
- [ ] Tôi biết các **entry point, module, package, source set, classpath, rule set** đã được xét.
- [ ] Tôi phân biệt **direct dependency**, **transitive dependency**, **runtime dispatch** và **build artifact resolution**.
- [ ] Với kiến trúc, tôi có **chính sách được duyệt** chứ không chỉ một quy ước không rõ.
- [ ] Với clone, tôi biết **kiểu clone, ngưỡng similarity, phạm vi generated/test code**.
- [ ] Với bug, tôi kiểm tra **CFG/data-flow trace, guard, alias, callee và exception path**.
- [ ] Với dependency bên ngoài, tôi không đồng nhất **có advisory** với **có exploit path đã chứng minh**.
- [ ] Tôi kiểm tra **timeout, skipped files, parser/resolution failures và report provenance**.
- [ ] Tôi biết một refactor để sửa finding này có thể **tạo regression** ở nhóm kiểm tra khác.
- [ ] Tôi đưa ra hành động dựa trên **chi phí, rủi ro và mục tiêu kiến trúc**, không chỉ số lượng cảnh báo.

## 22. Tổng kết

**Bug-pattern analysis** hỏi về điều kiện gây lỗi trên những đường thực thi; **luật kiến trúc** hỏi mã có tuân thủ mô hình tổ chức và hướng phụ thuộc đã thống nhất; **dependency analysis** dựng và kiểm tra quan hệ phụ thuộc ở mức build, class, package hoặc runtime; **clone detection** tìm vùng mã giống nhau theo thước đo và ngưỡng được chọn.

Chúng có thể cùng chạy trong quy trình **phân tích tĩnh Java**, dùng chung source/bytecode và báo cáo về cùng một file, nhưng **không thể thay thế kết luận cho nhau**. Mã đúng kiến trúc vẫn có thể bị NPE; mã không có duplicate vẫn có thể phụ thuộc sai tầng; đồ thị build không phải trace runtime; clone similarity không phải bằng chứng có bug.

Khi đánh giá chất lượng hệ thống, hãy làm rõ **mục tiêu rule, mô hình, phạm vi, mức chắc chắn và trạng thái hoàn tất**. Sau đó tổ chức gate riêng cho bug, kiến trúc, dependency và duplication, kết hợp code review và kiểm thử. Cách tiếp cận này giúp dùng kết quả static analysis để cải thiện thực sự **an toàn, khả năng bảo trì và tính nhất quán của kiến trúc**, thay vì tối ưu hóa những con số thiếu bối cảnh.
