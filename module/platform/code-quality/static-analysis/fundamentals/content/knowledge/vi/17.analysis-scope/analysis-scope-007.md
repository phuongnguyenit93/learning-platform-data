# Phạm vi liên tệp, liên module và ranh giới thư viện

Trong chương **Phạm vi phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một câu hỏi quan trọng là: **bộ phân tích tĩnh thực sự nhìn thấy bao nhiêu phần của chương trình Java?** Một cảnh báo có thể liên quan tới phương thức trong tệp hiện tại, phương thức của package khác, dependency thuộc Gradle/Maven module khác hoặc API trong JAR mà mã nguồn không có trong repository.

Phạm vi ảnh hưởng trực tiếp đến **độ chính xác**, **khả năng phát hiện lỗi**, **chi phí**, và cách diễn giải lời khẳng định “không có cảnh báo”. Khi một caller gọi `repository.find(id)` nhưng implementation nằm trong thư viện chưa được phân tích, công cụ không thể tự biết kết quả có thể null không, có thay đổi heap không, hoặc dữ liệu có đi tới sink bảo mật không. Công cụ có thể sử dụng **method summary** hoặc **hợp đồng** để nối thông tin qua ranh giới này; nếu thiếu, kết quả cần được xem là có điều kiện.

Bài học kết nối phạm vi phân tích với **CFG, data flow, diễn giải trừu tượng, liên phương thức, points-to, taint, phát hiện lỗi và nguy cơ bảo mật**, cũng như quy trình đọc cảnh báo, xử lý *false positive* và tích hợp phân tích Java vào **IDE, build, CI**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phạm vi **một phương thức**, **một tệp**, **nhiều tệp**, **nhiều module** và **thư viện ngoài**.
2. Không nhầm **Gradle/Maven module**, **JPMS module**, **package**, **JAR** với “đơn vị phân tích” do công cụ chọn.
3. Xác định thông tin cần chuyển qua ranh giới **caller/callee**, bao gồm tham số, return, heap effects và ngoại lệ.
4. Biết sự khác nhau giữa **có source**, **có bytecode**, **chỉ có API signature** và **có summary**.
5. Diễn giải tại sao **classpath, module path, class loading, DI, reflection và dynamic dispatch** ảnh hưởng call graph.
6. Phân biệt giả định **closed-world** với **open-world** và hiểu giới hạn chứng minh an toàn của một phân tích chỉ thấy một phần chương trình.
7. Đọc một cảnh báo nullness, resource leak hoặc source-to-sink taint xuyên modules, kiểm tra các nguyên nhân gây false positive/false negative.
8. Thiết kế phạm vi quét và cách ghi kết quả trong IDE, build và CI.

## 2. Phạm vi phân tích có những chiều nào?

Một phép phân tích có thể chỉ chạy trên **một method**, hoặc đi qua **nhiều phương thức và artifact**. Nhưng cần phân biệt ba chiều:

- **Đơn vị code được đọc:** biểu thức, phương thức, lớp, tệp, package, project, module, JAR.
- **Hành vi được mô hình hóa:** lời gọi động, ngoại lệ, field, alias, callback, thread, native calls, giao tiếp dịch vụ ngoài.
- **Tính chất được kiểm tra:** null dereference, bounds, resource ownership, dữ liệu không tin cậy, API misuse hoặc style.

| Phạm vi | Câu hỏi phù hợp | Thông tin có thể còn thiếu |
|---|---|---|
| Một biểu thức/AST node | Có dùng API bị cấm? | Ngữ nghĩa dòng dữ liệu dài |
| Một phương thức và CFG | Local có thể null sau guard không? | Return/side effect của callee |
| Nhiều tệp | Giá trị từ `Validator.java` ảnh hưởng `Service.java` thế nào? | Thư viện ngoài project |
| Nhiều build modules | Request từ `web` đi tới `persistence` không? | Implementation động hoặc module ngoài |
| Mã ứng dụng + JAR | API thư viện có trả null, ghi field hoặc gọi sink? | Native code, reflection, mạng |
| Whole-program theo mô hình | Có đường lỗi xuyên toàn tập entry points được biết? | Môi trường runtime/open-world assumptions |
| Demand-driven | Giá trị tại sink cụ thể này đến từ đâu? | Những đường ngoài vùng truy vấn/budget |

**Đọc nhiều tệp không đồng nghĩa phân tích liên phương thức.** Một công cụ có thể mở mọi tệp nhưng vẫn chạy checker riêng cho từng method. Ngược lại, một công cụ chỉ có summary của thư viện vẫn có thể suy luận liên phương thức chính xác tại call site.

## 3. Java có nhiều loại “module”

### 3.1. Tệp `.java` và package

`.java` là đơn vị source. Các lớp trong cùng package có thể nằm ở nhiều tệp. Package là namespace và một phần access control; **nó không phải ranh giới thực thi hoặc ranh giới bắt buộc của phân tích**.

~~~text
src/main/java/com/acme/
    web/OrderController.java
    service/OrderService.java
    db/OrderRepository.java
~~~

Lời gọi `controller → service → repository` có thể vượt qua ba tệp và ba package. Cần nối method symbols và luồng tham số/return.

### 3.2. Gradle subproject hoặc Maven module

Một Gradle/Maven module là đơn vị cấu hình build, có source sets, dependencies, tasks và artifact. Ví dụ:

~~~text
project/
    web/
    domain/
    persistence/
    shared-api/
~~~

Dependency graph có thể cho phép `web` tham chiếu `domain`, nhưng **không khẳng định mọi lời gọi runtime trong `web` đều tới mọi method của `domain`**.

### 3.3. Java Platform Module System (JPMS)

JPMS dùng `module-info.java` với các khai báo như:

~~~java
module com.acme.web {
    requires com.acme.domain;
}
~~~

JPMS là mô hình module của Java, khác với đơn vị Gradle/Maven. `requires` xác lập dependency module, `exports` liên quan API package có thể truy cập, và `opens` liên quan một số kiểu truy cập phản xạ. Không nên suy ra cứ có nhiều Gradle modules là có JPMS.

### 3.4. JAR và đơn vị phân tích

JAR là gói class files/resources. Một JAR có thể chứa cả trăm classes và nhiều package. JAR có thể được dùng trên **classpath** hoặc **module path**, tùy cách ứng dụng được tổ chức.

| Khái niệm | Công dụng chính | Đừng tự suy ra |
|---|---|---|
| `.java` | Chứa source | Là đơn vị ngữ nghĩa độc lập |
| `.class` | Chứa JVM bytecode và metadata | Luôn có source locations đầy đủ |
| Package | Nhóm tên lớp/kiểm soát truy cập | Trùng build module |
| Gradle/Maven module | Build/dependency/artifact | Là JPMS module |
| JPMS module | Module resolution và encapsulation | Analyzer có body mọi callee |
| JAR | Phân phối compiled classes | Bắt buộc là hộp đen |
| Analysis unit | Đơn vị do engine chọn | Đồng nhất với bất kỳ cấu trúc nào bên trên |

Khi một kết quả ghi **“module đã phân tích”**, phải biết module ấy là khái niệm nào.

## 4. Ví dụ Java chạy được: ba tệp cùng tham gia một lỗi

Tạo thư mục:

~~~text
src/
  org/demo/
    lib/TokenSource.java
    service/TokenService.java
    app/App.java
~~~

**Tệp `src/org/demo/lib/TokenSource.java`**

~~~java
package org.demo.lib;

public final class TokenSource {
    public String read(boolean present) {
        return present ? "ready" : null;
    }
}
~~~

**Tệp `src/org/demo/service/TokenService.java`**

~~~java
package org.demo.service;

import org.demo.lib.TokenSource;

public final class TokenService {
    private final TokenSource source = new TokenSource();

    public int lengthOrZero(boolean present) {
        String token = source.read(present);
        if (token == null) {
            return 0;
        }
        return token.length();
    }

    public int lengthUnchecked(boolean present) {
        String token = source.read(present);
        return token.length();
    }
}
~~~

**Tệp `src/org/demo/app/App.java`**

~~~java
package org.demo.app;

import org.demo.service.TokenService;

public final class App {
    public static void main(String[] args) {
        TokenService service = new TokenService();
        System.out.println(service.lengthOrZero(true));
        System.out.println(service.lengthOrZero(false));

        try {
            System.out.println(service.lengthUnchecked(false));
        } catch (NullPointerException exception) {
            System.out.println("Null return reached dereference");
        }
    }
}
~~~

Biên dịch/chạy bằng JDK 11+ từ thư mục chứa `src`:

~~~bash
javac -d out src/org/demo/lib/TokenSource.java src/org/demo/service/TokenService.java src/org/demo/app/App.java
java -cp out org.demo.app.App
~~~

Kết quả dự kiến:

~~~text
5
0
Null return reached dereference
~~~

### 4.1. Vì sao đây là một vấn đề liên tệp?

Trong `TokenService.java`, ta chỉ thấy:

~~~java
String token = source.read(present);
return token.length();
~~~

Nếu không có body hoặc summary của `TokenSource.read`, công cụ có thể không biết return có thể là `null`. Nếu đọc thêm `TokenSource.java`, nó thấy:

~~~text
present == true  -> return "ready" (NON_NULL)
present == false -> return null (NULL)
~~~

Một checker liên phương thức có thể nối:

~~~mermaid
flowchart TD
    A["App.main: false"] --> B["TokenService.lengthUnchecked"]
    B --> C["TokenSource.read(false)"]
    C --> D["return null"]
    D --> E["token.length()"]
    E --> F["NullPointerException"]
~~~

Còn `lengthOrZero` dùng guard đúng đường nên không dereference null. Bài học không phải rằng “lệnh gọi thư viện luôn nguy hiểm”, mà là **điểm dereference ở caller phụ thuộc vào thông tin trả về của callee trong tệp khác**.

### 4.2. Không phải công cụ nào cũng phát hiện giống nhau

Kết quả của checker phụ thuộc rule nullness, call graph, sensitivity và mức nhìn thấy callee. Nó có thể:

- Cảnh báo **potential null dereference** do return chưa biết;
- Chứng minh nhánh lỗi khi phân tích được `read(false)`;
- Chỉ kiểm tra nội phương thức nên không liên kết được nguồn return;
- Không báo gì vì rule chưa bật hoặc vì annotation/assumptions khác.

Không được kết luận “không có cảnh báo = đã chứng minh không có NullPointerException”.

## 5. Di chuyển một method vào JAR không đổi bản chất hành vi

Đóng gói `TokenSource` thành thư viện:

~~~bash
javac -d lib-out src/org/demo/lib/TokenSource.java
jar --create --file token-lib.jar -C lib-out .
javac -cp token-lib.jar -d app-out src/org/demo/service/TokenService.java src/org/demo/app/App.java
~~~

Trên Windows:

~~~powershell
java -cp "token-lib.jar;app-out" org.demo.app.App
~~~

Trên hệ dùng dấu hai chấm phân cách classpath:

~~~bash
java -cp "token-lib.jar:app-out" org.demo.app.App
~~~

Chương trình vẫn có cùng logic. Nhưng **tập thông tin được analyzer sử dụng** có thể đổi:

| Dữ liệu về `TokenSource` | Có thể suy luận được | Giới hạn |
|---|---|---|
| Full source | AST, CFG, return paths, source location | Phụ thuộc ngữ nghĩa/solver |
| Full bytecode trong JAR | Lệnh JVM, branch, return, field/method descriptors | Phải có bytecode analyzer, debug info có thể thiếu |
| Chữ ký + method summary | Return nullness/taint/effects theo hợp đồng | Summary có thể sai hoặc quá thô |
| Chỉ chữ ký | Kiểu `String` và method `read(boolean)` | Không biết nullness/side effects từ chữ ký |
| Không có dependency | Symbol có thể không resolve | Có thể phải báo lỗi cấu hình hoặc UNKNOWN |

**Không có source** không đồng nghĩa **không thể phân tích**; nhưng cũng không được mặc định mọi static analyzer sẽ mở và phân tích toàn bộ bytecode thư viện.

## 6. Source analysis và bytecode analysis

Đối với Java source:

- AST thể hiện biến, lời gọi, toán tử, điều kiện và cấu trúc ngôn ngữ.
- Compiler semantic model giải quyết kiểu, overload, override, symbol và classpath.
- Vị trí source hỗ trợ gắn cảnh báo theo dòng/cột.

Đối với bytecode JVM:

- Phân tích operand stack, local slots, `getfield`/`putfield` và các instructions `invoke*`.
- Dựng CFG từ nhánh và exception table.
- Đọc class hierarchy, method descriptors, annotations được giữ lại theo retention.
- Các phép nối chuỗi/lambda có thể dùng `invokedynamic` hoặc các cấu trúc compiler sinh.

Một source checker có thể nhìn thấy annotation với retention `SOURCE`, trong khi công cụ chỉ đọc JAR có thể không thấy nó. Một annotation có tồn tại trong class file **vẫn cần analyzer hiểu đúng semantic của package đó**.

### 6.1. Classpath và module path

Nếu thiếu dependency hoặc dùng sai version:

- Một method call có thể không được phân giải chính xác.
- Override/callee thực tế có thể bị bỏ sót.
- Return/heap summary có thể không khớp.
- Bytecode được quét có thể không phải bản sẽ deploy.

**Đủ classpath không tự bảo đảm phân tích đầy đủ.** Nó chỉ cung cấp điều kiện cần cho việc giải quyết nhiều symbols và classes.

## 7. Phân tích liên module: dependency graph khác call graph

Giả sử các build modules có quan hệ:

~~~text
web ──> domain ──> shared-api
          |
          v
      persistence ──> JDBC library
~~~

Đây là **dependency graph** ở mức khái niệm. Nó cho biết cấu trúc tham chiếu artifact. Để suy ra đường thực thi, analyzer cần **call graph**:

~~~text
Controller.handle
    -> Service.find
        -> Repository.search
            -> Statement.executeQuery
~~~

Và để theo dõi dữ liệu, còn cần **data-flow graph**:

~~~text
requestName actual
    -> rawName formal
    -> trimmed local
    -> name formal
    -> SQL text
    -> executeQuery(String) argument
~~~

**Có cạnh dependency không chứng minh có cạnh call**, và có cạnh call không chứng minh input tại caller truyền tới đúng đối số sink.

### 7.1. Một interface ở module API

~~~java
public interface UserRepository {
    String findName(String id);
}
~~~

Khi chỉ có interface, analyzer biết chữ ký, nhưng không biết mọi implementation có thể trả null hay không. Nó cần một hoặc nhiều nguồn:

1. Implementation body trong module khác;
2. Bytecode của implementation trong JAR;
3. Hợp đồng nullness/summary của API;
4. Các giả định được ghi rõ và kiểm tra ở boundary.

Nếu các implementations được chọn theo dependency injection hoặc runtime plugin, việc biết một class triển khai trong repository **chưa chứng minh đó là đích duy nhất**.

## 8. Method summary: cầu nối qua ranh giới

**Method summary** là bản tóm tắt ảnh hưởng của method lên trạng thái caller, không nhất thiết mở body ở từng lời gọi.

Ví dụ mô hình:

~~~text
identity(x):
    normalReturn == x
    return.taint == x.taint
    heapEffects: none

requireNonNull(x):
    normalReturn != null
    normalReturn == x
    mayThrow if x == null

mutate(account, delta):
    mayWrite(account.balance)
    normalReturn: void
~~~

Đây là ký pháp minh họa, không phải syntax của một công cụ cụ thể. Summary có thể chứa:

- **Precondition** trên formal parameters, receiver hoặc heap;
- **Postcondition** khi return bình thường;
- **Return data/taint/nullness** phụ thuộc input;
- **Heap field/array effects** và alias;
- **Exceptional exit**;
- **External side effects** (I/O, database, network);
- **Một giả định về library version**.

### 8.1. Summary quan hệ tốt hơn nhãn return cố định

~~~java
String a = identity("fixed");
String b = identity(requestValue);
~~~

Nếu summary chỉ nói `identity` trả `MAYBE_TAINTED` cho mọi call site, dữ liệu từ `requestValue` có thể làm `a` bị coi tainted giả. Summary `return.taint = argument.taint` áp dụng riêng ở từng lời gọi giữ chính xác hơn.

### 8.2. Summary sai có thể nguy hiểm

Nếu thư viện thực sự có đường `return null` nhưng summary ghi non-null, checker tin summary có thể bỏ sót lỗi. Cần xác thực summary với **đúng phiên bản implementation**, hoặc coi nó là giả định được công bố. Việc thêm annotation chỉ để xóa cảnh báo mà không có chứng cứ có thể tạo false negative.

## 9. Thư viện không biết body: phải xử lý thế nào?

~~~java
String token = VendorSdk.fetch();
System.out.println(token.length());
~~~

Khi không biết body của `fetch`, các cách tiếp cận gồm:

| Chiến lược | Ý tưởng | Hệ quả |
|---|---|---|
| Bảo thủ/unknown | Có thể trả `null` nếu chưa chứng minh khác | Có thể cảnh báo dư |
| Summary từ API | Tin hợp đồng return/taint/effects có kiểm chứng | Nhanh, nhưng phụ thuộc hợp đồng |
| Phân tích bytecode | Dựng CFG và xem return paths | Cần JAR phù hợp, chi phí cao hơn |
| Phân tích theo call site | Đưa assumptions từ caller vào callee | Chính xác hơn nhưng tốn ngữ cảnh |
| Giới hạn phạm vi | Trả UNKNOWN hoặc không đưa ra kết luận | Phải diễn đạt rõ chưa kiểm tra |

### 9.1. Không được mặc định lời gọi unknown là pure

~~~java
UnknownLibrary.update(account);
int balance = account.balance();
~~~

Callee có thể sửa field trên object `account`, thay static state hoặc ném exception. Nếu công cụ coi unknown call không có side effects, nó có thể đưa ra một kết luận quá lạc quan.

Một lựa chọn bảo thủ là **havoc** những vị trí có thể bị callee thay đổi. Nhưng havoc **mọi field trong chương trình** sẽ quá thô và gây false positive. Muốn thu hẹp vùng tác động, cần mô hình kiểu, receiver/argument points-to, ownership và library summary phù hợp.

### 9.2. Heap effect qua hai module

~~~java
class Holder {
    String value;
}

static void caller(Holder h, String input) {
    ExternalLib.fill(h, input);
    use(h.value);
}
~~~

Chữ ký `void fill(Holder, String)` không cho biết `fill` có ghi `h.value` hay không. Một analyzer taint phải đọc body hoặc summary để nối `input → h.value → use`. **Void không đồng nghĩa không có data flow**.

## 10. Closed-world và open-world assumptions

**Closed-world analysis** giả định rằng tập classes, implementations và entry points liên quan được biết đầy đủ trong phạm vi mô hình. Trong ứng dụng đóng gói rõ ràng, nó có thể cho call graph/points-to chính xác hơn.

**Open-world analysis** phải tính đến code có thể xuất hiện ngoài phạm vi:

- Public library được gọi từ ứng dụng khác;
- Interface có implementation trong plugin runtime;
- Framework gọi callback được phát hiện qua metadata;
- Class được nạp bằng reflection;
- Service provider từ JAR khác;
- Native/JNI code không được biểu diễn bằng Java bytecode.

~~~java
interface PricingRule {
    int price(int input);
}
~~~

Nếu công cụ chỉ nhìn thấy một implementation trả số không âm, nó **không được** kết luận mọi caller có thể cung cấp implementation khác đều trả không âm, trừ khi có contract chung được kiểm tra hoặc môi trường runtime được xác định đóng.

### 10.1. Public API cần coi caller unknown là một khả năng

~~~java
public int length(String input) {
    return input.length();
}
~~~

Ngay cả khi mọi caller hiện tại trong repository truyền non-null, public API vẫn có thể nhận `null` từ caller bên ngoài nếu không có precondition được kiểm tra/tuân thủ. Một kết luận closed-world cho đúng ứng dụng không tự trở thành bảo đảm open-world cho thư viện công khai.

## 11. Reflection, DI và lời gọi động

Một call graph dựa trên các lời gọi source rõ ràng có thể bỏ sót:

~~~java
Class<?> type = Class.forName(configuredName);
Object obj = type.getDeclaredConstructor().newInstance();
~~~

Những cơ chế đáng lưu ý:

| Cơ chế | Vì sao khó phân tích? |
|---|---|
| Reflection | Method/class target phụ thuộc chuỗi hoặc runtime metadata |
| Dependency injection | Implementation của interface phụ thuộc cấu hình container |
| Dynamic proxy | Lời gọi đi qua invocation handler |
| `ServiceLoader` | Provider phụ thuộc module path/classpath và metadata |
| Lambda/method reference | Đường gọi được tạo qua functional interface/`invokedynamic` |
| Native/JNI | Không có Java bytecode body của native method |
| Runtime plugins | JAR có thể chỉ được nạp lúc chạy |
| Framework callbacks | Controller/listener được gọi theo annotation/configuration |

Một kết quả thiếu cạnh reflection **không có nghĩa** đường thực thi không tồn tại. Công cụ cần mô hình hóa, yêu cầu cấu hình target hoặc ghi limitation.

### 11.1. ServiceLoader và phạm vi deploy

~~~java
ServiceLoader<Processor> implementations =
    ServiceLoader.load(Processor.class);

for (Processor processor : implementations) {
    processor.process(input);
}
~~~

Provider có thể nằm trong JAR không thuộc repository hiện tại. Vì vậy, **tập artifact deploy** có thể lớn hơn **tập module đang build**. Một checker chỉ nhìn source code nội bộ sẽ không tự thấy mọi implementation runtime.

## 12. Taint xuyên các module: web → service → persistence

Giả sử `submittedName` là dữ liệu từ HTTP request:

~~~text
web:
    Controller.handle(submittedName)
         |
         v
service:
    UserService.search(rawName)
         |
         v
persistence:
    UserRepository.find(name)
         |
         v
JDBC:
    Statement.executeQuery(sql)
~~~

Mã minh họa chia theo các lớp/modules, không phải một file độc lập:

~~~java
// Web layer:
void handle(Connection db, String submittedName) throws SQLException {
    service.search(db, submittedName);
}

// Service layer:
void search(Connection db, String rawName) throws SQLException {
    if (rawName == null) {
        return;
    }
    repository.find(db, rawName.trim());
}

// Persistence layer:
void find(Connection db, String name) throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = db.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong(1));
        }
    }
}
~~~

Đường dữ liệu cần chứng minh:

~~~text
Source: HTTP request parameter
  -> Web actual submittedName
  -> Service formal rawName
  -> trim() return
  -> Repository formal name
  -> SQL string concatenation
  -> Statement.executeQuery(String) sink
~~~

### 12.1. Từng module riêng có thể thiếu một nửa bằng chứng

Nếu chỉ quét `web`, tool có thể nhận diện source nhưng **không thấy sink**. Nếu chỉ quét `persistence`, nó thấy phép ghép SQL nhưng không biết tham số `name` có bắt nguồn từ request không. Phân tích liên module hoặc summaries có thể nối hai phía.

**Tên biến `submittedName` không đủ chứng minh là source.** Analyzer phải xác định framework/caller thực hoặc dùng một giả định đầu vào được công bố.

### 12.2. Biện pháp bảo vệ đúng sink context

~~~java
void find(Connection db, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, name);
        try (ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }
}
~~~

Dùng `PreparedStatement` với parameter binding cho **giá trị SQL** tách input khỏi **cú pháp truy vấn**. Dữ liệu vẫn từ nguồn không tin cậy, nhưng nó được truyền như giá trị. Placeholder không trực tiếp thay thế tên bảng/cột; với cấu trúc SQL động, cần allowlist cho các định danh được phép.

### 12.3. Sink model có thể đủ, không cần mở JDBC driver

Để xác định nguy cơ raw SQL, analyzer có thể dùng **summary của `Statement.executeQuery(String)`** thay vì phân tích toàn bộ bytecode JDBC driver. Đây là ví dụ phân tích modular hữu ích: đôi khi API contract tốt giá trị hơn việc mở hàng nghìn classes thư viện.

## 13. Phạm vi và false positive

Một cảnh báo có thể là false positive vì:

1. **Unknown return:** thư viện thực luôn trả non-null nhưng tool không có hợp đồng và dùng `MAYBE_NULL`.
2. **Call graph quá rộng:** nhiều implementation được coi có thể chạy nhưng runtime chỉ dùng một.
3. **Context-insensitive summary:** dữ liệu bẩn của call site B làm return ở call site A bị đánh dấu.
4. **Heap abstraction quá thô:** các objects khác nhau bị gộp thành một allocation-site abstract object.
5. **Thiếu sanitizer summary:** JDBC parameter binding đúng bị coi như nối chuỗi raw SQL.
6. **Path-insensitive:** hai điều kiện nhánh mâu thuẫn bị gộp thành một đường giả.

Ví dụ:

~~~java
String output;
if (flag) {
    output = "fixed";
} else {
    output = "SELECT " + input;
}

if (flag) {
    executeRawSql(output);
}
~~~

Khi sink chạy, `flag` đúng, nên output là hằng; khi output có input, sink không chạy. Một phân tích gộp trạng thái `output` mà không giữ tương quan với `flag` có thể báo đường giả.

**Đọc đủ tệp không tự sửa lỗi mất tương quan đường đi**; còn cần path sensitivity hoặc tinh chỉnh điều kiện.

## 14. Phạm vi và false negative

| Thiếu sót | Nguy cơ |
|---|---|
| Không quét module chứa sink | Bỏ sót source-to-sink flow |
| Không quét module chứa source | Không nhận dữ liệu không tin cậy |
| Missing JAR/classpath | Call graph/summary không đúng |
| Coi unknown callee là không có tác dụng | Bỏ sót heap write, exception, return taint |
| Reflection/DI thiếu target | Bỏ sót implementation nguy hiểm |
| Annotation/contract sai | Tin return non-null dù runtime có null |
| Strong update không sound | Xóa trạng thái tainted còn tồn tại |
| Quét nhầm dependency version | Nhầm API behavior trong production |
| Bỏ qua generated code | Không thấy wrapper/entry point |
| Timeout/path cap bị che giấu | Có đường chưa xét nhưng báo 0 findings |

False negative do thiếu phạm vi có thể nghiêm trọng trong phân tích bảo mật. Một công cụ thận trọng thường mở rộng xấp xỉ khi thiếu dữ liệu; điều đó giảm nguy cơ bỏ sót nhưng có thể tăng false positive. **Không có một điểm cân bằng phù hợp cho mọi bài toán.**

## 15. Whole-program, modular và demand-driven

| Chiến lược | Phương pháp | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Local/intraprocedural | Xét một method với contracts của calls | Nhanh cho IDE | Khó truy nguồn xuyên module |
| Whole-program | Dựng call graph/points-to toàn phạm vi app | Tìm trace dài end-to-end | CPU/bộ nhớ và dynamic calls |
| Modular/summary-based | Phân tích module riêng, xuất summaries | Tái dùng trong CI/build | Đòi summary chính xác và versioned |
| Demand-driven | Bắt đầu từ sink/query, tìm các dependency liên quan | Tiết kiệm cho cảnh báo cụ thể | Scope theo truy vấn, cần ghi độ bao phủ |
| Hybrid | Kết hợp summaries, scan rộng và mở sâu theo nhu cầu | Linh hoạt | Phức tạp hơn để cấu hình/debug |

**Whole-program** thường nghĩa là toàn **chương trình đã mô hình hóa**, không có nghĩa bao phủ database, các remote services, native libraries hoặc plugins không được cung cấp.

Một thư viện public nên có **hợp đồng open-world**, thay vì chỉ dựa vào những caller hiện tại trong repository. Một ứng dụng đóng với deployment cố định có thể có closed-world assumptions mạnh hơn, nhưng phải nêu rõ.

## 16. Test sources, generated code và production artifacts

~~~text
src/main/java/...
src/test/java/...
build/generated/sources/...
build/classes/java/main/...
build/classes/java/test/...
~~~

Một analyzer có thể chọn:

- Source production;
- Test code và test dependencies;
- Generated classes từ annotation processors;
- Bytecode đã biên dịch;
- Một subset do include/exclude hoặc CI diff quyết định.

Quét riêng `src/main/java` chưa chắc thấy generated code. Quét `build/classes/java/main` có thể thấy generated classes nhưng thiếu annotation với retention `SOURCE` hoặc metadata source đầy đủ.

### 16.1. Runtime artifact phải khớp artifact được quét

Khi deploy dùng JAR phiên bản v2 nhưng CI phân tích v1, kết luận nullness/side effects có thể sai. Cần lưu **dependency resolution**, JDK version, artifact hash/version và config analyzer. Một kết quả “PASS” trên một artifact khác không tự là bằng chứng cho artifact đang chạy.

### 16.2. Test classpath không phải production classpath

Test scope có thể có mock implementations hoặc dependencies không tồn tại trong production. Một call graph xây trên test classpath có thể chứa những đích không khả thi trong deployment thật, hoặc bỏ qua các plugin chỉ có ở runtime. Xem mục tiêu phân tích trước khi chọn tập dependencies.

## 17. Chạy phân tích trong IDE, build, CI

### 17.1. IDE

IDE cần phản hồi nhanh nên có thể chỉ phân tích source đang mở, project index hoặc summaries đã cache. Nếu code chưa hoàn chỉnh và classpath chưa sẵn, một cảnh báo unknown hoặc không có finding phải được diễn giải theo hạn chế đó.

### 17.2. Build

Phân tích cùng compiler/JDK/dependency graph giúp symbol resolution và source/bytecode alignment tốt hơn. Nhưng **build thành công không đồng nghĩa** toàn bộ call graph được kiểm tra. Công cụ có thể chỉ bật một số rule nội phương thức.

### 17.3. CI

Báo cáo cần lưu:

~~~yaml
analysis:
  tool: ExampleAnalyzer
  version: "<actual-version>"
  jdk: "<actual-jdk>"
  artifact: "<actual-build-artifact>"
  scope:
    modules_analyzed:
      - web
      - service
      - persistence
    modules_excluded: []
    libraries:
      - "selected JAR bytecode"
      - "JDBC API model"
  dynamic_calls:
    reflection: "partial"
    dependency_injection: "configured"
  result:
    new_findings: 0
    analysis_complete: "<actual-status>"
    proof_status: "NOT_CLAIMED"
~~~

Đây chỉ là **định dạng đề xuất để đọc hiểu**, không phải schema chính thức. Phải thay placeholders bằng dữ kiện thật. Đừng tự ghi `analysis_complete: true` nếu tool đã timeout.

### 17.4. Quality gate khác chứng minh an toàn

Một CI gate `PASS` có thể chỉ có nghĩa **không có finding mới ở mức chặn merge**. Nó không nói gì về findings đã baseline, code excluded hay những properties chưa được kiểm tra.

Phân biệt:

- **NO_WARNINGS:** không có finding hiển thị theo cấu hình;
- **NO_BUG_FOUND:** không tìm thấy witness trong phạm vi khảo sát;
- **SAFE_FOR_PROPERTY:** có chứng minh sound cho tính chất cụ thể dưới giả định đã nêu;
- **UNKNOWN/INCOMPLETE:** chưa đủ bằng chứng để kết luận.

## 18. Ma trận chọn phạm vi theo mục tiêu

| Mục tiêu | Kiến thức tối thiểu thường cần | Vì sao |
|---|---|---|
| Phát hiện import không dùng | AST/source và symbol context | Đa số kiểm tra cục bộ |
| Nullness sau guard local | CFG và contracts của calls | Điều kiện nhánh trong một method |
| Return của repository có thể null | Callee summary/body + caller | Đi qua return |
| Tài nguyên đóng ở helper khác | Helper effects và exceptional flow | Ownership xuyên method |
| Input HTTP tới JDBC sink | Framework source + nhiều modules + sink model | End-to-end taint |
| Interface call chạy implementation nào | Type hierarchy, points-to, runtime classes | Dynamic dispatch |
| Thư viện có thể sửa object không | Heap effect summary hoặc body | Alias/field mutation |
| Plugin runtime có target nào | Deployment metadata/open-world assumptions | Source repository không đủ |
| Dữ liệu database đưa ra HTML | Trust model của storage + output context | Luồng qua nhiều phiên |

Phạm vi tối thiểu phải **đủ cho câu hỏi**. Mở mọi JAR có thể tăng chi phí mà không giải quyết được thiếu sanitizer model hoặc thiếu thông tin về plugin.

## 19. Triage cảnh báo xuyên module

Giả sử tool ghi:

~~~text
POSSIBLE_NULL_DEREFERENCE
web/OrderController.java:42
  -> service/OrderService.getLabel()
  -> vendor-lib.jar: LabelProvider.find()
  -> return MAYBE_NULL
  -> label.length()

Library body: not analyzed
Library summary: unknown return nullness
Feasibility: not fully verified
~~~

Hãy kiểm tra:

1. **Rule:** loại lỗi gì và dòng dereference nào?
2. **Entry point:** caller có thể chạy không?
3. **Call chain:** từng call edge đã đúng symbol/overload/receiver chưa?
4. **Scope:** module nào đã được đọc; body `LabelProvider.find` có sẵn không?
5. **Version:** vendor JAR được quét có khớp runtime?
6. **Contracts:** nullness annotations hoặc API documentation có đáng tin?
7. **Guard:** caller có kiểm tra đúng kết quả trước khi dereference?
8. **Exception paths:** đường gọi có thể ném và không return bình thường không?
9. **Abstraction:** có trộn nhiều callers/implementations/heap objects không?
10. **Verdict:** lỗi xác nhận, potential issue, false positive có bằng chứng hay chưa xác định?

Không nên suppress chỉ vì method thuộc thư viện. Nếu thư viện thực sự luôn trả non-null, có thể thêm **summary đã kiểm chứng và gắn version** hoặc cho analyzer đọc bytecode tương ứng.

## 20. Bài tập tự kiểm tra

### Bài 1 — Hai tệp

~~~java
// A.java
class A {
    String load(B b) { return b.name(); }
}
// B.java
class B {
    String name() { return null; }
}
~~~

Chỉ đọc AST của `A.java` mà không có body/summary `B.name`, có thể chứng minh return luôn null không? Cần bổ sung gì?

### Bài 2 — Signature và nullness

JAR khai `String lookup(String key)` nhưng không có annotation hoặc body cho analyzer. Có thể khẳng định non-null không? Một warning `MAYBE_NULL` có nghĩa gì?

### Bài 3 — Gradle vs JPMS

Project có ba Gradle subprojects, không có `module-info.java`. Có thể gọi chúng là ba JPMS modules không? Analyzer chạy trên một subproject có tự thấy implementation các subproject còn lại không?

### Bài 4 — Quét source và sink độc lập

HTTP input nằm trong `web`; chuỗi SQL ghép user input nằm trong `persistence`. Vì sao quét riêng từng module có thể không tạo đường source-to-sink? Cần nối những quan hệ nào?

### Bài 5 — Chuyển sang JAR

Cùng method trước có source, sau chỉ còn bytecode trong JAR. Runtime behavior có đổi không? Việc đọc annotation/source location/CFG có thể đổi ra sao?

### Bài 6 — Unknown side effects

~~~java
UnknownLibrary.adjust(account);
int current = account.balance();
~~~

Vì sao không được giả định method unknown không ghi heap? Vì sao mô hình havoc quá rộng gây false positive?

### Bài 7 — Plugin và dynamic dispatch

~~~java
interface Storage { String read(); }
Storage s = obtainRuntimeProvider();
String result = s.read();
~~~

Điều gì phải biết để xây call graph? Nếu implementation từ plugin ngoài repo, closed-world assumption còn hợp lệ không?

### Bài 8 — Public library

Một public API dereference tham số không guard; mọi caller trong repo hiện tại đều truyền non-null. Vì sao điều đó chưa chứng minh public API không thể nhận null?

### Bài 9 — CI PASS thiếu module

~~~text
Analyzed: web, domain
Excluded: persistence
Findings: 0
Gate: PASS
~~~

Có thể kết luận toàn ứng dụng không có SQL injection không? Hãy viết báo cáo chuẩn xác.

### Bài 10 — Resource ownership

~~~java
InputStream stream = open();
helper.consume(stream);
~~~

Để biết stream có được đóng trên mọi đường không, summary `helper.consume` cần thông tin gì ngoài return type?

### Bài 11 — Reflection

~~~java
Class<?> c = Class.forName(configuredClass);
Runnable r = (Runnable) c.getDeclaredConstructor().newInstance();
r.run();
~~~

Nếu `configuredClass` chỉ có khi chạy, analyzer có thể thiếu những method targets nào? Nên báo giới hạn gì?

### Bài 12 — Chọn chiến lược

Chọn cách phù hợp cho: (a) import unused ở IDE; (b) taint từ HTTP tới JDBC trên toàn app; (c) tái sử dụng kết quả cho thư viện lớn; (d) điều tra một sink cụ thể. Nêu đánh đổi.

### Bài 13 — False positive từ thư viện

Checker dùng `MAYBE_NULL` do chỉ có signature, nhưng implementation JAR đúng version luôn trả non-null trên normal return. Có thể xử lý thế nào mà không biến giả định sai thành false negative?

### Bài 14 — Khác dependency version

IDE phân tích source dependency v1, CI phân tích bytecode dependency v2 và cảnh báo khác nhau. Cần đối chiếu dữ kiện gì?

### Bài 15 — Proof chỉ ở domain

Verifier chứng minh không có null dereference trong module `domain` với giả định contracts thư viện đúng. Có được nói toàn ứng dụng không có NullPointerException không?

## 21. Gợi ý đáp án

1. Không. Cần body hoặc summary của `B.name` cùng phân giải symbol chính xác.
2. Không. Chữ ký `String` không tự bảo đảm non-null. `MAYBE_NULL` là khả năng chưa loại được, chưa phải witness method đã trả null.
3. Không. Gradle modules khác JPMS. Khả năng nhìn thấy implementation phụ thuộc inputs, dependencies và engine.
4. Source và sink ở hai scope khác nhau. Cần actual/formal, return/heap flow, call graph và đúng source/sink models.
5. Logic không đổi; thông tin source AST chuyển thành bytecode, có thể thiếu source-retention annotations hoặc debug locations.
6. Callee có thể sửa object qua tham số. Havoc bảo thủ nhưng quá rộng làm nhiều field thành unknown và tăng cảnh báo dư.
7. Cần type hierarchy, receiver points-to và provider set. Nếu plugin không có trong scope nhưng có thể tải runtime, closed-world assumption thiếu cơ sở.
8. Public API có caller bên ngoài. Cần contract/precondition được enforce hoặc giới hạn rõ kết luận cho caller đã xét.
9. Không. “CI không phát finding theo ruleset trên `web`/`domain`; `persistence` chưa phân tích, không có kết luận về sink ở đó.”
10. Summary cần close/ownership transfer, heap effects, normal/exceptional returns và trạng thái tài nguyên trên các đường.
11. Có thể thiếu constructor implementation và `run` targets. Ghi reflection/dynamic class loading unresolved; không tuyên bố call graph đầy đủ.
12. (a) Local AST analysis, nhanh; (b) cross-module whole-program/hybrid taint, tốn chi phí; (c) modular summaries, cần kiểm chứng; (d) demand-driven, tiết kiệm nhưng scope giới hạn.
13. Kiểm tra exact JAR/version, all normal returns, dùng summary đáng tin hoặc phân tích bytecode và thêm regression tests; không ép NON_NULL khi chưa có chứng cứ.
14. Version, JDK, compiler options, source/classpath/module path, annotation retention, bytecode, ruleset, tool version và summaries.
15. Không. Chỉ được nói SAFE cho property trong `domain` dưới giả định contracts phù hợp; các modules và đường khác chưa được bao phủ.

## 22. Checklist trước khi tin một báo cáo

1. Module trong báo cáo là **Gradle/Maven**, **JPMS** hay đơn vị phân tích?
2. Analyzer đã đọc **tệp nào, JAR nào, bytecode nào**?
3. Có đủ **entry points, callers, callees và dynamic targets** không?
4. Symbol/overload/receiver resolution có đúng không?
5. Thư viện có **body, annotation, summary** hay chỉ signature?
6. Summary có cùng **artifact/version** và được kiểm chứng không?
7. External/native/reflection/DI/plugin effects có bị bỏ qua không?
8. Dòng dữ liệu actual/formal, return, heap/field/alias đã nối đầy đủ không?
9. CFG, exception paths và đường đi có đủ chính xác cho rule không?
10. Scope có **excluded modules, suppressed findings và baseline** không?
11. Tool hoàn thành, partial, timeout hay UNKNOWN?
12. Kết quả là **potential warning**, **witness**, hay **proof cho một property**?
13. Artifact deploy có khớp artifact đã phân tích không?

## 23. Tổng kết

- **Liên tệp** nghĩa là dữ liệu/hành vi đi qua các compilation units; việc đọc đủ tệp không tự bảo đảm solver đã nối data flow liên phương thức.
- **Liên module** phải xác định rõ loại module; dependency graph không phải call graph.
- **Ranh giới JAR** có thể vượt qua bằng source, bytecode hoặc method summaries, nhưng chỉ có signature thường không đủ xác định return/nullness/taint/heap effects.
- **Closed-world và open-world** là giả định về tập entry points, implementations và code runtime, đặc biệt quan trọng với public APIs, plugins và reflection.
- **Whole-program, modular summary-based và demand-driven** mang những đánh đổi khác nhau về phạm vi, precision và chi phí.
- **Phạm vi quá hẹp hoặc library models quá lạc quan** có thể gây false negative; **unknown models và call graph quá rộng** có thể gây false positive.
- **0 finding** ở một module không phải chứng minh toàn ứng dụng an toàn.
- Trong **IDE, build, CI**, cần ghi chính xác phạm vi source/bytecode/JAR, versions, config, limitations và trạng thái phân tích.

Câu hỏi cuối cùng khi đọc bất kỳ cảnh báo nào là: **“Công cụ đã thực sự thấy những method, module và thư viện nào — và từ ranh giới nào nó đang dùng một giả định thay cho chứng cứ?”**
