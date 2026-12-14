# Vai trò của ký hiệu và kiểu khi so sánh hai lời gọi API

Trong chương **Kiểu và ngữ nghĩa** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một câu hỏi nền tảng là: **hai lời gọi nhìn giống nhau trong mã Java có thật sự gọi cùng một API không?** Ngược lại, hai lời gọi được viết khác nhau có thể cùng trỏ tới một phương thức hay không?

Để trả lời, bộ phân tích tĩnh phải nhìn xa hơn văn bản, token và hình dạng cây cú pháp (**AST**): nó cần **ký hiệu** (*symbol*) đã được phân giải, **kiểu** (*type*) của biểu thức và các quy tắc chọn phương thức của Java. Thông tin này là nền tảng cho việc phát hiện lỗi và nguy cơ bảo mật trong mã nguồn hoặc bytecode, đọc cảnh báo, phân biệt *false positive*, và đưa công cụ phân tích Java vào IDE, build, CI.

## 1. Mục tiêu học tập và vấn đề thực tế

Sau bài học, bạn có thể:

1. Phân biệt **tên xuất hiện trong nguồn**, **ký hiệu khai báo**, **kiểu tĩnh** và **phương thức được thực thi lúc chạy**.
2. Giải thích vì sao một quy tắc chỉ so khớp tên `save`, `executeQuery` hay `println` dễ đánh đồng các API khác nhau.
3. So sánh hai lời gọi theo **khai báo phương thức được phân giải**; biết khi nào còn cần xét overload, override, generic, kiểu của tham số và luồng dữ liệu.
4. Đọc một cảnh báo Java với đủ bối cảnh để phân biệt lỗi thực, báo sai và trường hợp công cụ không đủ thông tin.

Xem ví dụ tối giản:

```java
class Sender {
    void send(String text) { /* gửi văn bản */ }
    void send(byte[] bytes) { /* gửi dữ liệu nhị phân */ }

    void demo() {
        send("hello");
        send(new byte[] {1, 2});
    }
}
```

Hai dòng đều chứa tên `send`, nhưng Java chọn **hai khai báo overload khác nhau**. Nếu bộ phân tích muốn kiểm tra việc gửi dữ liệu nhị phân, so sánh riêng văn bản `send` là không đủ; nó cần biết các đối số có kiểu gì và lời gọi đã được liên kết tới phương thức nào.

Đây là các **cấp độ nhận diện** cần tách bạch:

| Câu hỏi | Thông tin cần dùng | Điều có thể kết luận |
|---|---|---|
| Hai đoạn nguồn có chữ `send` giống nhau? | Văn bản / token | Chỉ giống tên được viết |
| Hai lời gọi có hình dạng `send(x)` giống nhau? | AST | Giống dạng cú pháp và số đối số |
| Hai lời gọi tham chiếu cùng **khai báo phương thức**? | Phân giải ký hiệu và kiểu | Cùng phương thức được chọn tại thời điểm biên dịch |
| Hai lời gọi có thể chạy cùng **triển khai cụ thể**? | Kiểu runtime, quan hệ override và khả năng dispatch | Tập đích gọi có thể trùng nhau hoặc khác nhau |
| Hai lời gọi có **cùng hành vi/kết quả**? | Giá trị đối số, trạng thái, hợp đồng API và luồng điều khiển/dữ liệu | Cần phân tích sâu hơn; không suy ra chỉ từ ký hiệu |

**Nguyên tắc:** *trùng tên* không đồng nghĩa *trùng phương thức*; *trùng ký hiệu phương thức* cũng không đồng nghĩa *trùng tác động khi chạy*.

## 2. Ký hiệu (symbol) là gì?

Một **ký hiệu** trong mô hình ngữ nghĩa của Java đại diện cho một thực thể được khai báo hoặc có thể tham chiếu: lớp, interface, field, biến cục bộ, tham số, constructor hay phương thức. Khi parser dựng AST, nó có thể tạo node mang tên `send`; bước **name/symbol resolution** dùng phạm vi, import, kiểu và các quy tắc Java để nối node đó với khai báo phù hợp.

```java
class Example {
    private String label = "field";

    String read() {
        String label = "local";
        return label;
    }
}
```

Trong `return label`, tên `label` được phân giải thành **biến cục bộ**, không phải field `Example.label`. Hai tên giống hệt nhau nhưng là **hai ký hiệu** khác nhau. Điều này gọi là *shadowing* (che khuất tên).

Tương tự, trong lời gọi API, một biểu thức có thể gồm nhiều liên kết ký hiệu:

```java
service.save(document);
```

- `service` tham chiếu một biến/field và có **kiểu tĩnh** nhất định.
- `save` phải được phân giải thành một phương thức có thể gọi từ kiểu nhận (*receiver type*) đó.
- `document` là một biểu thức có kiểu; kiểu của nó ảnh hưởng việc chọn overload.
- Toàn bộ `service.save(document)` là một **method invocation**, có kiểu kết quả do phương thức được chọn xác định và có thể được tinh chỉnh bởi suy luận kiểu của generic.

Đối với quy tắc so sánh API, một định danh phương thức đã phân giải thường được mô tả bằng **kiểu khai báo/chủ sở hữu** (declaring type), **tên phương thức** và **các kiểu tham số của khai báo**. Trong API trình biên dịch còn có một thực thể ký hiệu/element đại diện cho chính khai báo ấy. **Kiểu trả về không dùng để phân biệt các phương thức chỉ khác return type trong cơ chế overload Java**; không thể khai báo hai phương thức Java cùng tên và danh sách tham số chỉ khác kiểu trả về.

Chú ý khác biệt thuật ngữ:

- **Ký hiệu của khai báo**: phương thức đã được chọn về mặt ngôn ngữ, ví dụ `Sender.send(String)`.
- **Kiểu tại vị trí lời gọi**: có thể chịu ảnh hưởng generic, kiểu đối tượng nhận và kiểu đích; ví dụ `List<String>.get(0)` có kiểu biểu thức `String`.
- **Đích triển khai runtime**: có thể là phương thức override của lớp con; không phải lúc nào trùng với lớp khai báo được chọn ở mã nguồn.

## 3. Hai lời gọi viết giống nhau nhưng trỏ đến hai phương thức khác nhau

### 3.1. Overload: kiểu tĩnh của đối số quyết định lựa chọn

```java
class Printer {
    void print(Object value) {
        System.out.println("object");
    }

    void print(String value) {
        System.out.println("string");
    }

    void demo() {
        String str = "hello";
        Object obj = str;

        print(str);          // chọn print(String)
        print(obj);          // chọn print(Object)
        print(null);         // chọn print(String): cụ thể hơn Object
        print((Object) null); // chọn print(Object): kiểu được ép rõ ràng
    }
}
```

Ở thời điểm chạy, `str` và `obj` cùng giữ tham chiếu tới một đối tượng `String`, nhưng **chọn overload xảy ra tại thời điểm biên dịch theo kiểu tĩnh của biểu thức đối số**. Vì vậy, nếu công cụ chỉ lấy kiểu runtime mà không xét quy tắc overload, nó có thể dự đoán sai lời gọi.

Với nhiều overload áp dụng được, Java dùng các giai đoạn kiểm tra tính thích hợp và tính cụ thể hơn; các cơ chế như **widening**, **boxing/unboxing**, **varargs** và **suy luận kiểu generic** có thể ảnh hưởng kết quả. Ví dụ:

```java
class Metrics {
    void record(long number) { }
    void record(Integer number) { }

    void demo() {
        int i = 1;
        Integer boxed = 1;
        record(i);       // chọn record(long): primitive widening được ưu tiên
        record(boxed);   // chọn record(Integer): khớp trực tiếp
    }
}
```

Đừng suy luận rằng phương thức có tham số trông “gần” hơn theo trực giác sẽ luôn được chọn. Hãy dùng kết quả phân giải của compiler hoặc semantic API. Nếu các ứng viên không có phương thức cụ thể nhất, lời gọi có thể **không biên dịch được**:

```java
class Ambiguous {
    void use(String x) { }
    void use(Integer x) { }

    void demo() {
        // use(null); // lỗi biên dịch: String và Integer không có overload cụ thể hơn nhau
        use((String) null); // hợp lệ, chọn use(String)
    }
}
```

### 3.2. Cùng tên và số đối số vẫn có thể là hai API khác nhau

```java
import java.util.List;
import java.util.Set;

class FactoryDemo {
    void demo() {
        List<String> a = List.of("x"); // java.util.List.of(...)
        Set<String> b = Set.of("x");   // java.util.Set.of(...)
    }
}
```

Hai lời gọi có cùng tên `of`, một đối số chuỗi và hình dạng AST tương tự, nhưng **receiver và chủ sở hữu phương thức khác nhau**. Một rule dành cho `List.of` mà chỉ dò `of(...)` sẽ báo cả `Set.of`, tạo *false positive*.

Ngay cả tên đủ điều kiện cũng có thể bị che khuất hoặc thay đổi theo import. Trong trường hợp phức tạp, **đừng chỉ ghép tên được viết**; hãy phân giải thành ký hiệu khai báo thực sự.

## 4. Hai lời gọi viết khác nhau nhưng cùng ký hiệu API

Sự khác biệt về import hoặc cách viết không nhất thiết tạo ra hai phương thức.

```java
import java.util.Collections;
import java.util.List;
import static java.util.Collections.emptyList;

class Lists {
    List<String> first() {
        return Collections.emptyList();
    }

    List<String> second() {
        return emptyList();
    }
}
```

Trong cả hai trường hợp, compiler đều phân giải đến **cùng khai báo** `java.util.Collections.emptyList()`. Lời gọi thứ nhất viết rõ tên lớp; lời gọi thứ hai dùng static import. Nếu quy tắc chỉ tìm chuỗi `Collections.emptyList(`, nó sẽ **bỏ sót** lời gọi thứ hai (*false negative*).

Một trường hợp khác:

```java
class Counter {
    void increment() { }

    void demo(Counter other) {
        increment();      // this.increment()
        this.increment(); // cùng khai báo Counter.increment()
        other.increment();// cùng khai báo Counter.increment()
    }
}
```

Cả ba lời gọi có thể cùng **ký hiệu phương thức**, nhưng `other.increment()` gọi trên **một đối tượng nhận khác**. Trong một ứng dụng có trạng thái, hiệu ứng có thể khác dù khai báo giống nhau. Phân tích phải tách khái niệm “cùng API được tham chiếu” khỏi “cùng đối tượng và cùng tác động”.

## 5. Kiểu của receiver và dispatch lúc chạy

So sánh hai lời gọi không dừng ở compile-time nếu quy tắc hỏi **mã nào có thể được thực thi**.

```java
class BaseFormatter {
    String format(Object value) {
        return "base:" + value;
    }
}

class JsonFormatter extends BaseFormatter {
    @Override
    String format(Object value) {
        return "json:" + value;
    }
}

class Demo {
    void run() {
        BaseFormatter a = new BaseFormatter();
        BaseFormatter b = new JsonFormatter();

        System.out.println(a.format(42)); // chạy BaseFormatter.format
        System.out.println(b.format(42)); // chạy JsonFormatter.format
    }
}
```

Ở cả hai dòng, kiểu tĩnh của receiver là `BaseFormatter`. Phân giải tại thời điểm biên dịch chọn khai báo `BaseFormatter.format(Object)`. Nhưng với phương thức instance được override, **dynamic dispatch** chọn triển khai theo lớp thực tế của đối tượng nhận lúc chạy.

```mermaid
flowchart TD
    A["AST: a.format(42) và b.format(42)"] --> B["Phân giải tĩnh: BaseFormatter.format(Object)"]
    B --> C{"Kiểu thực của receiver?"}
    C -->|BaseFormatter| D["BaseFormatter.format(Object)"]
    C -->|JsonFormatter| E["JsonFormatter.format(Object)"]
```

Trong phân tích tĩnh, công cụ có thể dùng phân tích phân cấp lớp, kiểu nhận, tập đối tượng có thể được tạo, hoặc call graph để xấp xỉ **các đích runtime khả dĩ**. Khi kiểu nhận là interface hoặc lớp cha và có nhiều triển khai, tập đích có thể nhiều hơn một.

Điểm quan trọng:

- **Overload** chọn giữa các khai báo khác chữ ký, chủ yếu theo kiểu tĩnh khi biên dịch.
- **Override** chọn triển khai của cùng dạng phương thức instance thông qua runtime dispatch, theo lớp đối tượng thực.
- **Phương thức static** được chọn theo kiểu/tên lớp ở thời điểm biên dịch, không có dynamic dispatch như phương thức instance được override; phương thức static cùng tên ở lớp con là *method hiding* chứ không phải override.
- Phương thức `private`, `final`, constructor và các trường hợp gọi đặc biệt có quy tắc liên kết riêng; không nên áp dụng một giả định dispatch cho mọi lời gọi.

Vì vậy, kết luận “hai lời gọi có cùng `ExecutableElement`/method symbol” chỉ trả lời một câu hỏi **về liên kết ở mã nguồn**, chưa chứng minh chúng luôn chạy cùng code, nhận cùng dữ liệu hoặc sinh cùng kết quả.

## 6. Generic làm thay đổi kiểu tại vị trí lời gọi

Xem hai lời gọi `get(0)`:

```java
import java.util.List;

class GenericDemo {
    void demo(List<String> names, List<Integer> scores) {
        String name = names.get(0);
        Integer score = scores.get(0);
    }
}
```

Hai lời gọi tham chiếu tới cùng **khai báo generic** `List<E>.get(int)`, nhưng trong ngữ cảnh `List<String>` và `List<Integer>`, kiểu kết quả đã được thay thế lần lượt thành `String` và `Integer`. Nếu một rule xử lý kết quả chuỗi, chỉ so sánh symbol của `get` là chưa đủ: nó còn cần **kiểu của toàn bộ biểu thức tại vị trí gọi**.

Java dùng **type erasure** khi biên dịch generic; những thông tin kiểu nguồn có thể không còn giữ nguyên như một phần của descriptor bytecode. Đối với thao tác đọc `List.get(int)`, bytecode thường dùng phương thức trả về `Object` ở mức erasure rồi có thể có phép kiểm tra/ép kiểu do compiler chèn vào. Vì vậy, một công cụ phân tích bytecode muốn hiểu `String` và `Integer` theo cách người lập trình nhìn thấy cần tận dụng metadata kiểu generic khi có, các phép cast và luồng dữ liệu.

Lưu ý thêm về **suy luận kiểu**:

```java
import java.util.Collections;
import java.util.List;

class TargetTyping {
    List<String> strings() {
        return Collections.emptyList();
    }

    List<Integer> numbers() {
        return Collections.emptyList();
    }
}
```

Hai lời gọi dùng cùng ký hiệu `Collections.emptyList()`, nhưng kiểu đích khác nhau khiến phương thức generic được suy luận với tham số kiểu khác nhau. **Cùng symbol không đồng nghĩa cùng kiểu biểu thức đã chuyên biệt hóa.**

## 7. Quy tắc so sánh API nên định nghĩa “cùng” theo nghĩa nào?

Trước khi viết quy tắc, cần xác định mục đích. Các tiêu chí “cùng” dưới đây không thể tự động thay thế cho nhau:

| Mục đích | Cách so sánh nên dùng | Ví dụ |
|---|---|---|
| Nhận diện đúng một overload | Ký hiệu phương thức đã phân giải, owner và tham số | `print(String)` khác `print(Object)` |
| Nhận diện một API bất kể cách import | Ký hiệu phương thức | `Collections.emptyList()` và `emptyList()` |
| Nhận diện cả họ phương thức trong interface | Symbol + quan hệ kế thừa/override hoặc hợp đồng API | Những triển khai của một phương thức service |
| Cấm API cụ thể với dữ liệu không tin cậy | Ký hiệu sink + phân tích luồng dữ liệu | Nối input vào `Statement.executeQuery(String)` |
| Kiểm tra kiểu giá trị trả về | Kiểu của biểu thức lời gọi, gồm generic inference | `List<String>.get(0)` |
| Chứng minh hai lời gọi có cùng hiệu ứng | Đối tượng nhận, đối số, trạng thái, đường chạy và semantics | Hai lần `counter.increment()` có thể tăng khác đối tượng |

**Đừng tự xây “định danh phương thức” bằng cách nối chuỗi tên và số đối số** rồi coi đó là quan hệ ký hiệu. Kiểu owner, overload, kế thừa, generic, lời gọi qua import và phiên bản thư viện có thể làm phép nối chuỗi sai.

Một quy tắc AST có phân giải ngữ nghĩa thường đi theo luồng:

```mermaid
flowchart TD
    A["Tìm MethodInvocation trong AST"] --> B["Lấy scope, receiver và kiểu đối số"]
    B --> C["Phân giải overload và symbol của phương thức"]
    C --> D{"Có đủ thông tin kiểu/classpath?"}
    D -->|Không| E["Kết quả chưa xác định, giữ giới hạn chứng cứ"]
    D -->|Có| F{"Rule hỏi về điều gì?"}
    F -->|Khai báo API| G["So sánh symbol/owner/signature"]
    F -->|Triển khai runtime| H["Xét override và đích gọi khả dĩ"]
    F -->|Tác động bảo mật| I["Xét CFG, source, propagation, sink"]
    G --> J["Cảnh báo kèm vị trí và lý do"]
    H --> J
    I --> J
```

Nếu không phân giải được symbol vì thiếu classpath hoặc mã lỗi cú pháp, kết quả đúng thường là **“chưa biết”**, không nên âm thầm coi tên trùng nhau là cùng API. Một số rule cố ý sử dụng heuristic theo tên để chạy nhẹ, nhưng thông báo nên phản ánh mức chắc chắn của heuristic ấy.

## 8. Ví dụ bảo mật JDBC: tên gần giống nhưng hợp đồng API khác

Trường hợp thường gặp trong phân tích tĩnh bảo mật Java là phân biệt cách thực thi SQL qua `Statement` và `PreparedStatement`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

class UserSearch {
    void unsafe(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement st = db.createStatement();
             ResultSet rows = st.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }

    void parameterized(Connection db, String name) throws SQLException {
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
}
```

Điểm cần phân biệt:

| Lời gọi | API được chọn | Vai trò dữ liệu |
|---|---|---|
| `st.executeQuery(sql)` | `java.sql.Statement.executeQuery(String)` | Nhận một chuỗi câu lệnh SQL hoàn chỉnh |
| `ps.executeQuery()` | `java.sql.PreparedStatement.executeQuery()` | Thực thi câu SQL đã chuẩn bị trước với các giá trị đã bind |
| `ps.setString(1, name)` | `PreparedStatement.setString(int, String)` | Bind giá trị `name` như tham số dữ liệu |

Hai lời gọi `executeQuery` nhìn gần giống nhau, nhưng **khác khai báo phương thức và số tham số**. Nếu `name` là dữ liệu do người dùng kiểm soát, phiên bản nối chuỗi trong `unsafe` có nguy cơ SQL injection. Phiên bản `parameterized` dùng placeholder và binding dữ liệu để tránh diễn giải `name` như cú pháp SQL trong vị trí giá trị.

Với một rule bảo mật đúng nghĩa, **symbol chỉ giúp xác định đúng sink hoặc thao tác API**. Kết luận có injection hay không còn cần kiểm tra **nguồn dữ liệu**, các phép truyền/nối chuỗi, khả năng khử nguy cơ và đường thực thi (*taint analysis*). Một truy vấn dùng `PreparedStatement` vẫn có thể nguy hiểm nếu trước đó nối dữ liệu không tin cậy vào **cấu trúc SQL** thay vì dùng placeholder cho giá trị; việc gọi `prepareStatement` tự nó không bảo đảm an toàn.

Ngược lại, cảnh báo mọi lời gọi có tên `executeQuery` là nguy hiểm sẽ tạo nhiều *false positive*. Một số API tự định nghĩa cũng có thể đặt tên `executeQuery`; chỉ khi phân giải owner/ký hiệu mới biết đó có phải JDBC hay không.

## 9. Từ AST đến mã Java thực tế: lấy ký hiệu lời gọi

API `com.sun.source.tree` và `com.sun.source.util` của **JDK** cho phép duyệt AST; `javax.lang.model.element` cho phép truy cập các **element** đã phân giải khi compiler có đủ bối cảnh. Ví dụ sau minh họa việc lấy owner và khai báo phương thức từ từng lời gọi trong một tệp nguồn.

```java
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.util.List;
import javax.lang.model.element.Element;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class InspectCalls {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java InspectCalls <source.java>");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Cần chạy bằng JDK có javac");
        }

        try (StandardJavaFileManager files =
                 compiler.getStandardFileManager(null, null, null)) {
            Iterable<? extends JavaFileObject> sources =
                files.getJavaFileObjects(args[0]);
            JavacTask task = (JavacTask) compiler.getTask(
                null, files, null, List.of("-proc:none"), null, sources);

            Iterable<? extends CompilationUnitTree> units = task.parse();
            task.analyze(); // phân giải tên và kiểm tra kiểu
            Trees trees = Trees.instance(task);

            for (CompilationUnitTree unit : units) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void visitMethodInvocation(MethodInvocationTree call,
                                                      Void unused) {
                        TreePath selectPath = new TreePath(
                            getCurrentPath(), call.getMethodSelect());
                        Element method = trees.getElement(selectPath);
                        if (method == null) {
                            System.out.println(call + " -> chưa phân giải");
                        } else {
                            System.out.println(call + " -> "
                                + method.getEnclosingElement() + "." + method);
                        }
                        return super.visitMethodInvocation(call, unused);
                    }
                }.scan(unit, null);
            }
        }
    }
}
```

Ví dụ tệp `Demo.java` để quan sát:

```java
class Demo {
    static void send(String s) { }
    static void send(Object o) { }

    void run() {
        String text = "hello";
        Object any = text;
        send(text); // Demo.send(java.lang.String)
        send(any);  // Demo.send(java.lang.Object)
    }
}
```

Có thể biên dịch và chạy với **JDK 11+**:

```bash
javac InspectCalls.java
java InspectCalls Demo.java
```

Đầu ra thể hiện các chữ ký gắn với owner, ví dụ về ý nghĩa:

```text
send(text) -> Demo.send(java.lang.String)
send(any) -> Demo.send(java.lang.Object)
```

Trong thực tế, `toString()` của `Element` và định dạng dòng có thể thay đổi tùy API/phiên bản; **không nên phân tích ngược chuỗi in ra để làm định danh ổn định**. Khi triển khai quy tắc, hãy làm việc trực tiếp với các đối tượng `ExecutableElement`, `TypeElement`, `TypeMirror` và API compiler. Cần xử lý lỗi phân giải, mã nguồn chưa biên dịch được, classpath, module path, phiên bản JDK và các trường hợp sinh mã. Đoạn chương trình chỉ là ví dụ học tập, chưa phải bộ phân tích đầy đủ.

Để so sánh hai lời gọi trong một đợt phân tích, ý tưởng là:

```text
callA -> resolveMethodSymbol(callA)
callB -> resolveMethodSymbol(callB)

if both symbols are resolved:
    compare their declaration identities
else:
    report "unknown" / insufficient type context

if the rule concerns runtime behavior:
    also inspect possible dynamic targets, receivers and argument flows
```

Khi so sánh các khai báo từ **hai môi trường biên dịch khác nhau**, không giả định rằng so sánh tham chiếu đối tượng compiler (`==`) có ý nghĩa xuyên phiên. Cần so sánh theo hợp đồng API và thông tin định danh được chuẩn hóa trong cùng ngữ cảnh phụ thuộc; đặc biệt phải lưu ý generic, kế thừa và các bản thư viện khác phiên bản.

## 10. Mã nguồn, bytecode và bối cảnh dự án

Trong mã nguồn, AST cho biết `MethodInvocation`; phân giải ngữ nghĩa xác định phương thức và kiểu. Trong bytecode, JVM thường thể hiện lời gọi bằng các chỉ thị như `invokestatic`, `invokevirtual`, `invokeinterface` hoặc `invokespecial` (và có `invokedynamic` cho cơ chế liên kết động). Thông tin về tên lớp, tên phương thức và **descriptor** trong constant pool giúp công cụ nhận diện liên kết ở mức JVM, nhưng vẫn cần xét dispatch để biết triển khai có thể chạy.

Ví dụ về việc overload `send(String)` và `send(Object)` được phân biệt tại JVM (minh họa dạng descriptor):

```text
send(Ljava/lang/String;)V
send(Ljava/lang/Object;)V
```

Ở descriptor JVM, `V` nghĩa là trả về `void`; khác với khái niệm *method signature* trong quy tắc overload Java, **descriptor bytecode có chứa kiểu trả về**. Khi phân tích `.class`, kiểu generic đã bị erasure có thể đòi hỏi đọc thêm chữ ký generic/metadata. Việc so sánh descriptor bytecode và symbol nguồn vì thế cần nêu rõ **cấp độ** so sánh.

Các yếu tố bối cảnh dễ làm kết quả phân tích thay đổi:

- **Classpath và phiên bản dependency:** một phương thức mới, API nạp chồng hoặc thay đổi trong thư viện có thể làm việc phân giải khác đi; thiếu dependency khiến symbol không xác định được.
- **Import và scope:** cách viết ngắn không đủ để biết owner, nhất là khi nhiều tên giống nhau.
- **Kế thừa và interface:** lời gọi có thể được liên kết với phương thức kế thừa; đối tượng runtime quyết định override cụ thể.
- **Generic và kiểu đích:** cùng một khai báo generic có thể có kiểu biểu thức khác nhau tại mỗi lời gọi.
- **Reflection, proxy, dynamic loading, dependency injection:** không thể luôn tìm được đích runtime chính xác chỉ từ biểu thức nguồn; cần mô hình bổ sung và nêu giới hạn.
- **Mã chưa hoàn chỉnh trong IDE:** phân giải có thể tạm thời thất bại, trong khi build/CI với classpath đầy đủ lại cho kết luận rõ hơn.

## 11. Đọc cảnh báo và tránh false positive

Giả sử một rule báo:

```text
UserSearch.java:12: API_CALL_RISK
Call executeQuery may receive concatenated user input.
Resolved target: java.sql.Statement.executeQuery(java.lang.String)
Evidence: parameter name -> string concatenation -> sql -> executeQuery
```

Đây là định dạng **minh họa**, không phải một mã cảnh báo chuẩn của công cụ cụ thể. Khi triage, đọc theo thứ tự:

1. **Đúng ký hiệu API chưa?** `executeQuery` thuộc `java.sql.Statement` hay một class tự định nghĩa? Đang gọi overload nào?
2. **Đúng kiểu và receiver chưa?** Có thông tin classpath và kiểu tham số không? Có thể đang gọi `PreparedStatement.executeQuery()` với dữ liệu đã bind?
3. **Rule thực sự kết luận gì?** “Gọi API này” khác với “có đường dữ liệu không tin cậy đến API này”.
4. **Bằng chứng về đường đi có đủ không?** Nguồn dữ liệu, các phép nối, nhánh, chỗ sanitize và sink có thực sự nối nhau trên một đường chạy khả dĩ?
5. **Cần hành động gì?** Nếu nguy cơ được xác nhận, sửa bằng tham số hóa truy vấn đúng cách; nếu báo sai, ghi lý do và dùng suppression hẹp có giải thích khi cần.

| Hiện tượng | Nguyên nhân phân tích phổ biến | Cách cải thiện |
|---|---|---|
| Báo `print(String)` khi rule chỉ nhắm `print(Object)` | So khớp tên/số đối số | Phân giải overload bằng kiểu |
| Bỏ sót `emptyList()` sau static import | Tìm chuỗi `Collections.emptyList` | So sánh symbol được phân giải |
| Báo API tự định nghĩa là JDBC | Không kiểm tra owner/ký hiệu | Kiểm tra declaring type thực sự |
| Bỏ sót hành vi nguy hiểm của override | Chỉ kiểm tra khai báo lớp cha | Phân tích các đích dispatch khả dĩ |
| Báo cùng lỗi bất kể kiểu generic | Chỉ so sánh generic declaration | Đọc kiểu tại vị trí lời gọi |
| Không phân giải được lời gọi trong CI | Thiếu classpath, module path hoặc JDK phù hợp | Đồng bộ môi trường phân tích với build |

Ngược lại, dùng phân giải symbol vẫn không loại bỏ hết báo sai: taint analysis có thể không biết một bước xử lý an toàn; call graph có thể xấp xỉ quá rộng; hoặc quy tắc áp dụng cho một trường hợp ngoại lệ có chủ đích. **Độ chính xác của quy tắc phụ thuộc câu hỏi được đặt và bằng chứng mà bộ phân tích thật sự có.**

## 12. Đưa quy tắc vào IDE, build và CI

Một quy trình triển khai thực dụng cho dự án Java:

1. **Viết hợp đồng rule:** xác định rõ so sánh theo tên, symbol của khai báo, nhóm override hay hành vi nguy hiểm. Định nghĩa ví dụ phải cảnh báo và ví dụ không được cảnh báo.
2. **Dùng API ngữ nghĩa phù hợp:** với code chạy trong biên dịch Java, sử dụng AST + compiler symbol/type; với bytecode, nhận diện lời gọi và descriptor rồi bổ sung phân tích dispatch/luồng dữ liệu nếu cần. Chọn đúng API theo công cụ (ví dụ Error Prone, PMD, SpotBugs có cơ chế khác nhau).
3. **Bảo đảm cấu hình nhất quán:** dùng đúng JDK, language level, dependencies, annotation processing và module/classpath giữa IDE, build và CI; sai bối cảnh có thể khiến rule phân giải sai hoặc kết quả biến động.
4. **Tạo cảnh báo giải thích được:** ghi quy tắc, vị trí nguồn, owner và chữ ký được phân giải, cùng đường chứng cứ khi rule dựa vào luồng dữ liệu. Không đưa ra thông báo chắc chắn nếu chưa giải được symbol.
5. **Quản lý cảnh báo mới:** ưu tiên lỗi mới, mức nghiêm trọng và cảnh báo có chứng cứ tốt; đánh giá *false positive* bằng review, cải tiến rule hoặc suppression có lý do. Chạy lại phân tích sau khi sửa.

Tích hợp nên hỗ trợ nhà phát triển hiểu **vì sao** hai lời gọi được coi là giống hoặc khác nhau. Một thông báo tốt hữu ích hơn việc chỉ in “API xấu” mà không chỉ ra phương thức đích.

## 13. Bài tập tự kiểm tra

### Bài 1: Overload theo kiểu tĩnh

```java
class Api {
    static void log(Object x) { }
    static void log(String x) { }

    void test() {
        Object a = "ok";
        String b = "ok";
        log(a);
        log(b);
    }
}
```

**Hỏi:** Hai lời gọi cùng ký hiệu không? Vì sao giá trị runtime của `a` không quyết định overload?

### Bài 2: Static import

```java
import static java.util.Collections.emptyList;
import java.util.Collections;

class Demo {
    void use() {
        System.out.println(emptyList());
        System.out.println(Collections.emptyList());
    }
}
```

**Hỏi:** Hai lời gọi `emptyList` có cùng khai báo không? Quy tắc so khớp chuỗi sẽ bỏ sót gì?

### Bài 3: Override

```java
class Parent { void run() { } }
class Child extends Parent { @Override void run() { } }

class Demo {
    void call(Parent first, Parent second) {
        first.run();
        second.run();
    }
}
```

**Hỏi:** Hai lời gọi có cùng phương thức được phân giải về mặt tĩnh không? Có chắc chạy cùng implementation không?

### Bài 4: JDBC

**Hỏi:** `Statement.executeQuery(String)` và `PreparedStatement.executeQuery()` có cùng symbol không? Điều gì còn phải biết trước khi kết luận có SQL injection?

### Bài 5: Generic

**Hỏi:** `List<String>.get(0)` và `List<Integer>.get(0)` có thể cùng khai báo `List.get(int)` không? Tại sao rule về kiểu giá trị trả về vẫn cần phân tích thêm?

### Gợi ý đáp án

1. **Khác ký hiệu overload**: `log(Object)` và `log(String)`. Java chọn overload dựa vào kiểu tĩnh `Object`/`String` tại vị trí lời gọi, dù runtime `a` giữ đối tượng `String`.
2. **Cùng khai báo** `Collections.emptyList()`. Tìm riêng văn bản `Collections.emptyList(` bỏ sót lời gọi thông qua static import.
3. **Cùng khai báo tĩnh** `Parent.run()` (trong ngữ cảnh `Parent`). Nhưng đối tượng nhận có thể là `Child`, nên runtime có thể thực thi override `Child.run()`.
4. **Khác ký hiệu**, khác danh sách tham số. Muốn kết luận injection cần biết nguồn input có tin cậy không, câu SQL hình thành thế nào, dữ liệu truyền qua đâu và có parameter binding đúng cách không.
5. **Có thể cùng khai báo generic** `List<E>.get(int)`; kiểu ở vị trí gọi lần lượt là `String` và `Integer`, nên rule còn cần kiểu biểu thức sau khi thế tham số generic.

**Ghi nhớ:** khi so sánh hai lời gọi API, trước tiên hãy hỏi **đang so sánh cách viết, khai báo được phân giải, triển khai runtime hay hành vi?** Symbol và kiểu trả lời chính xác câu hỏi về liên kết API ở thời điểm biên dịch; để suy luận lỗi và bảo mật, cần nối thêm receiver, đối số, CFG, luồng dữ liệu và các giả định của bộ phân tích.
