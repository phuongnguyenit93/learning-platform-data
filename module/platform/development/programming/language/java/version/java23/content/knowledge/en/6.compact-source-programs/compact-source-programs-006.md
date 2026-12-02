# Quy tắc chọn `main` và tạo đối tượng khi khởi chạy

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Chương trình gọn.
>
> **Mục tiêu:** hiểu launcher chọn một phương thức `main` nào nếu có nhiều dạng hợp lệ, khi nào phải tạo instance của lớp khởi chạy, thứ tự khởi tạo class/object và các lỗi xảy ra do signature hoặc constructor. Áp dụng những quy tắc này cho **compact source files** và **ordinary classes** bằng JDK hiện đại.
>
> **Mốc kiến thức:** 29/11/2026. Tính năng ban đầu mang tên *Implicitly Declared Classes and Instance Main Methods* được thử nghiệm ở **Java 23** (JEP 477, lần preview thứ ba). Qua Java 24 (JEP 495, preview thứ tư), nó trở thành **Compact Source Files and Instance Main Methods**, tính năng **chuẩn từ Java 25** (JEP 512). Khi viết code mới trên JDK 25/26/27, **không dùng `--enable-preview` chỉ để sử dụng `void main()` hoặc compact source file**. Chỉ nghiên cứu cơ chế preview Java 23 để giải thích lịch sử, không áp dụng hướng dẫn preview cũ cho dự án hiện đại.

## 1. `main` là điểm vào, không nhất thiết phải là `public static void main(String[] args)`

Trong Java truyền thống, người học thường bắt đầu với:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chào");
    }
}
~~~

Kiểu này **vẫn hoàn toàn hợp lệ và hữu ích** cho các ứng dụng lớn. Tuy nhiên, từ Java 25, một lớp còn có thể có phương thức khởi chạy:

~~~java
class Hello {
    void main() {
        System.out.println("Xin chào");
    }
}
~~~

Và compact source file `Hello.java` thậm chí có thể bỏ hẳn khai báo lớp:

~~~java
void main() {
    System.out.println("Xin chào");
}
~~~

Dù cú pháp đã gọn hơn, **Java vẫn có một lớp thật ở runtime**. Trong file compact, compiler khai báo lớp *ngầm định* (implicitly declared class), còn launcher áp dụng quy tắc chọn `main`, tạo đối tượng nếu `main` là instance method, rồi mới thực thi thân phương thức.

**Tách biệt hai câu hỏi:**

1. **Chọn phương thức nào?** Xét tên, khả năng truy cập, kiểu trả về và danh sách tham số; ưu tiên bản nhận `String[]`.
2. **Gọi phương thức đó ra sao?** Nếu `static`, gọi trên class. Nếu **instance**, tạo một đối tượng của lớp khởi chạy bằng constructor không tham số rồi gọi trên đối tượng đó.

Cơ sở đặc tả hiện hành: [JLS Java SE 27 `12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4).

## 2. Một `main` hợp lệ để launcher chọn cần thỏa điều kiện nào?

Theo JLS `12.1.4, một **candidate main method** trong class/interface được chọn khởi chạy phải có tất cả các điều kiện:

- Tên **chính xác** là `main` (Java phân biệt chữ hoa/thường).
- Trả về **`void`**.
- Có **một tham số kiểu `String[]`/`String...`** hoặc **không có tham số**.
- Mức truy cập `public`, `protected` hoặc **package-private** (không viết modifier); **không `private`**.
- Có thể là `static` **hoặc instance method** (không có `static`).
- Có thể khai báo `throws`; đây không phải yếu tố làm mất tư cách candidate.
- Phương thức có thể **được khai báo trong lớp** hoặc **được kế thừa** theo luật thành viên Java, trừ khi tình huống là compact source file cần trực tiếp khai báo candidate `main`.

### Bảng kiểm tra nhanh

| Khai báo trong class phù hợp | Candidate? | Giải thích |
| --- | --- | --- |
| `public static void main(String[] args)` | **Có** | Dạng truyền thống |
| `static void main(String... args)` | **Có** | Varargs `String...` cùng kiểu tham số mảng `String[]` |
| `protected static void main()` | **Có** | `static`, không tham số, không `private` |
| `void main(String[] args)` | **Có** | Instance method có tham số |
| `void main()` | **Có** | Instance method không tham số |
| `public void main() throws Exception` | **Có** | `throws` được phép |
| `private static void main(String[] args)` | **Không** | `private` không được chọn |
| `private void main()` | **Không** | `private` không được chọn |
| `static int main(String[] args)` | **Không** | Trả về `int` thay vì `void` |
| `void Main()` | **Không** | Tên khác `main` |
| `void main(int[] args)` | **Không** | Sai loại tham số |
| `void main(String first)` | **Không** | Tham số đơn `String`, không phải `String[]` |
| `void main(String[] a, String[] b)` | **Không** | Có hai tham số |

**Đừng nhầm method overload thông thường với entry point:** bạn có thể định nghĩa `main(int x)` làm một helper hợp lệ trong Java, nhưng launcher **không chọn** nó làm điểm vào. Tương tự, một method `private main` có thể được gọi từ code bên trong lớp, nhưng không phải candidate của giao thức khởi chạy.

`String... args` và `String[] args` là **cùng signature** cho mục đích này; không thể khai báo hai overload chỉ khác cách viết `...` và `[]`. Không thể cùng tồn tại `static void main()` và `void main()` trong cùng lớp vì Java cũng không cho phép overload chỉ khác modifier `static`.

## 3. Thuật toán chọn `main`: có tham số `String[]` trước

JLS quy định một thứ tự **xét chữ ký phương thức**, không phải thứ tự khai báo trong file:

1. Tìm **candidate main có một tham số `String[]`** (tương đương `String...`). Nếu có, **chọn phương thức đó**.
2. Nếu không có, tìm **candidate main không tham số**. Nếu có, **chọn phương thức đó**.
3. Nếu không có candidate, **khởi chạy thất bại**; thông báo cụ thể của launcher có thể thay đổi theo JDK.
4. Sau khi chọn: `static` thì gọi trực tiếp; **instance** thì tạo object rồi gọi.

~~~text
                  Lớp/interface được chọn chạy
                              │
                 Có main(String[]) hợp lệ?
                     ┌────────┴────────┐
                    CÓ                KHÔNG
                     │                  │
             Chọn main(String[])   Có main() hợp lệ?
                                    ┌──┴──┐
                                   CÓ    KHÔNG
                                    │      │
                               Chọn main() Lỗi
                     └──────────────┘
                              │
                      main là static?
                         ┌────┴────┐
                        CÓ       KHÔNG
                         │          │
                   Gọi trực tiếp   Tạo instance
                                    bằng constructor ()
                                        │
                                    Gọi main
~~~

**Không có quy tắc “static thắng instance”.** Ví dụ một class chứa `static void main()` và `void main(String[] args)` thì launcher chọn **instance main(String[])**, vì bản có tham số ưu tiên.

Sự ưu tiên này **không** phụ thuộc tên biến `args`, số lượng argument thực tế người dùng truyền, thứ tự khai báo phương thức hay modifier `public` so với package-private.

### 3.1. Ví dụ quan trọng: instance có tham số thắng static không tham số

Tạo `Priority.java`:

~~~java
public class Priority {
    static {
        System.out.println("1. static initializer");
    }

    Priority() {
        System.out.println("2. constructor");
    }

    static void main() {
        System.out.println("KHONG CHAY: static main()");
    }

    void main(String[] args) {
        System.out.println("3. instance main(String[])");
        System.out.println("arguments=" + args.length);
    }
}
~~~

Dùng JDK 25+:

~~~bash
javac --release 25 Priority.java
java Priority mot hai
~~~

Output:

~~~text
1. static initializer
2. constructor
3. instance main(String[])
arguments=2
~~~

Giải thích: cả hai `main` đều là candidate, nhưng bản nhận `String[]` **ưu tiên hơn**. Vì bản được chọn **không static**, launcher phải tạo một `Priority` bằng constructor không tham số. Đó là lý do dòng `constructor` xuất hiện. Dòng `KHONG CHAY` không bao giờ xuất hiện trong lần khởi chạy này.

### 3.2. Ngược lại: static có tham số thắng instance không tham số

Tạo `StaticWins.java`:

~~~java
public class StaticWins {
    static {
        System.out.println("1. static initializer");
    }

    StaticWins() {
        System.out.println("KHONG CHAY: constructor");
    }

    static void main(String[] args) {
        System.out.println("2. static main(String[])");
        System.out.println("arguments=" + args.length);
    }

    void main() {
        System.out.println("KHONG CHAY: instance main()");
    }
}
~~~

~~~bash
javac --release 25 StaticWins.java
java StaticWins mot hai
~~~

Output:

~~~text
1. static initializer
2. static main(String[])
arguments=2
~~~

`static main(String[])` được chọn; launcher **không tạo `new StaticWins()`**. Class vẫn phải được khởi tạo (`static initializer` chạy), nhưng **constructor và instance main không chạy**.

### 3.3. Khi chỉ có `main()`, arguments đi đâu?

~~~java
public class IgnoreArguments {
    static void main() {
        System.out.println("main khong co tham so");
    }
}
~~~

~~~bash
javac --release 25 IgnoreArguments.java
java IgnoreArguments mot hai ba
~~~

Kết quả:

~~~text
main khong co tham so
~~~

Launcher không truyền `String[]` cho `main()` vì chữ ký của nó **không có tham số**. Việc người dùng truyền ba command-line arguments **không khiến Java tự chọn một overload không hợp lệ** hay tạo mảng gán vào biến không có trong source. Nếu cần xử lý arguments, khai báo `main(String[] args)` (hoặc `main(String... args)`).

## 4. Khi nào JVM phải tạo object trước khi chạy `main`?

Đối với `instance main`, launcher **tạo một instance của chính lớp được chọn khởi chạy**, không mặc định tạo một instance của lớp cha định nghĩa method. Quá trình này về mặt ngữ nghĩa tương đương với một **class instance creation expression không tham số** cho lớp khởi chạy.

Điều kiện thực hành quan trọng:

- Lớp được chọn khởi chạy cần **có thể khởi tạo** (không phải abstract class hay interface).
- Cần có **constructor không tham số** sử dụng được cho giao thức khởi chạy, với quyền `public`, `protected` hoặc package-private; constructor `private` không đáp ứng nhu cầu đó của launcher.
- Nếu không khai báo constructor nào trong một **ordinary class**, Java thường sinh **default constructor không tham số** với quyền truy cập phù hợp với class.
- Nếu đã khai báo constructor có tham số, Java **không tự sinh thêm** constructor không tham số. Muốn dùng instance `main`, phải tự tạo constructor không tham số phù hợp.
- Nếu constructor ném exception, object initialization thất bại; launcher không thể gọi instance `main` như bình thường.
- Với **compact source file**, implicit class **luôn có default constructor không tham số** và **không cho phép tự khai báo constructor khác**.

### 4.1. Quan sát field initializer trước instance `main`

Tạo `InstanceOrder.java`:

~~~java
public class InstanceOrder {
    static {
        System.out.println("1. class init");
    }

    String message = buildMessage();

    String buildMessage() {
        System.out.println("2. instance field initializer");
        return "Xin chao";
    }

    InstanceOrder() {
        System.out.println("3. constructor body");
    }

    void main() {
        System.out.println("4. instance main: " + message);
    }
}
~~~

~~~bash
javac --release 25 InstanceOrder.java
java InstanceOrder
~~~

Output:

~~~text
1. class init
2. instance field initializer
3. constructor body
4. instance main: Xin chao
~~~

Dòng `class init` thuộc quá trình **khởi tạo class**, không chứng minh đã tạo object. Các dòng `instance field initializer` và `constructor body` chứng minh launcher đã tạo đối tượng trước khi gọi instance `main`.

Với chương trình có superclass, thứ tự đầy đủ còn bao gồm **khởi tạo class của cha, constructor của cha** và luật thực thi initializer. Để diễn giải hành vi phức tạp, tra [JLS SE 27 `12.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4) và [`12.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.5), thay vì dựa vào những sơ đồ giản lược.

### 4.2. Trường hợp không có constructor phù hợp

Ví dụ `NoDefaultConstructor.java`:

~~~java
public class NoDefaultConstructor {
    public NoDefaultConstructor(String label) {
        System.out.println(label);
    }

    void main() {
        System.out.println("instance main");
    }
}
~~~

`javac` có thể biên dịch class hợp lệ về mặt Java, nhưng khi chạy `java NoDefaultConstructor`, launcher **không có cách tạo object bằng constructor không tham số**, nên **khởi chạy không thành công**. Compiler không có nghĩa vụ sinh constructor `NoDefaultConstructor()` khi đã thấy constructor `NoDefaultConstructor(String)`.

Cách sửa:

~~~java
public class NoDefaultConstructor {
    public NoDefaultConstructor() {
        this("default");
    }

    public NoDefaultConstructor(String label) {
        System.out.println(label);
    }

    void main() {
        System.out.println("instance main");
    }
}
~~~

Lúc này launcher có thể tạo đối tượng, lần lượt in `default` rồi `instance main`. Đừng thêm constructor không tham số chỉ để qua lỗi nếu thiết kế lớp đòi tham số bắt buộc; trong trường hợp đó có thể giữ `static main(String[] args)`, validate input rồi **tự tạo instance** bằng constructor phù hợp.

### 4.3. Constructor `private` không phải lối tắt cho launcher

~~~java
public class PrivateConstructor {
    private PrivateConstructor() {}

    void main() {
        System.out.println("instance main");
    }
}
~~~

Ở Java, một method `main()` có thể là candidate nhưng launcher **không thể dùng constructor private theo quy tắc khởi chạy instance main**. Việc lớp có một method candidate chưa đủ; cần **khởi tạo thành công một đối tượng**.

Nếu muốn lớp utility không thể tạo instance, cách thường dùng là giữ **static main**, hoặc tách entry point sang một class khác.

### 4.4. `private main` không phải candidate

~~~java
public class PrivateMain {
    private static void main(String[] args) {
        System.out.println("Khong phai entry point");
    }
}
~~~

Khai báo này hợp lệ về cú pháp Java, nhưng `private main` **không** thuộc tập candidate. Chạy `java PrivateMain` sẽ không chọn phương thức đó và báo lỗi theo thông báo của launcher.

Phân biệt **lỗi không tìm được candidate** với **lỗi tạo instance của candidate đã chọn**: hai tình huống cần cách xử lý khác nhau.

## 5. Compact source file: lớp không cần viết ra nhưng object vẫn tồn tại

Từ Java 25, **compact source file** cho phép khai báo các method/field mà không bọc bên trong `class`. Ví dụ `Greeting.java`:

~~~java
String greeting = prepare();

String prepare() {
    System.out.println("1. tao trang thai");
    return "Xin chao tu compact source file";
}

void main() {
    System.out.println("2. instance main: " + greeting);
}
~~~

Chạy với JDK 25+:

~~~bash
java Greeting.java
~~~

Kết quả:

~~~text
1. tao trang thai
2. instance main: Xin chao tu compact source file
~~~

Lệnh `java Greeting.java` dùng **source-file mode**: launcher biên dịch nguồn rồi chạy trong một thao tác. Không cần khai báo lớp, nhưng compiler **ngầm định tạo một class** chứa `greeting`, `prepare()` và `main()`; `main` là instance method nên launcher tạo đối tượng, khởi tạo field rồi gọi method. Đây **không phải** script ngoài Java và không phải “top-level functions” có thể gọi từ mọi file.

### 5.1. Lớp implicit có những đặc điểm nào?

Theo [JLS Java SE 27 `8.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8):

- Là **top-level final class**, thuộc **unnamed package** và **unnamed module**, không do người viết khai báo tên class trong source.
- Trực tiếp kế thừa `Object`, không khai báo `extends` hay `implements` tùy ý.
- Các field, method và member types trong file là members của lớp implicit; có thể có `static` hoặc instance modifiers theo luật member thông thường.
- **Có default constructor không tham số**, **không thể khai báo constructor khác** trong compact source file.
- Phải **trực tiếp khai báo ít nhất một candidate `main`**; nếu không, compiler báo lỗi.
- **Không thể tham chiếu tên lớp implicit từ Java source** để tự viết `new Greeting()`, dù compiler/JVM có thể đặt tên lớp từ tên file như một chi tiết triển khai.
- Dùng `this` trong instance method được; nhưng đây không phải một public API class có thể được các package khác import và khai thác như type thông thường.

**Phân biệt file nguồn và classfile:** lệnh `javac Greeting.java` trên JDK 25+ có thể tạo `Greeting.class` theo quy ước file name, và `java Greeting` thường có thể khởi chạy classfile đó. Điều này không biến tên `Greeting` của implicit class thành **tên type hợp lệ được gọi từ source file khác**. JavaDoc cũng không tạo tài liệu public class API cho implicit class theo cách thông thường vì class không được tham chiếu bằng tên từ bên ngoài.

### 5.2. Vì sao không thể tự viết constructor trong file compact?

Một compact compilation unit **không cho phép khai báo constructor, instance initializer block hoặc static initializer block ở cấp file**; những thành phần như **field initialization** và phương thức vẫn dùng được. Không biết tên source-level của implicit class thì cũng không có cách khai báo constructor theo quy tắc tên Java như ordinary class.

Ví dụ không hợp lệ:

~~~java
// Sai trong compact source file: không có khai báo class Greeting.
// Không được viết constructor tường minh kiểu này.
Greeting() {
    System.out.println("Khoi tao");
}

void main() {
    System.out.println("Hello");
}
~~~

Nếu cần validate tham số khởi tạo, khai báo constructor, kế thừa hoặc triển khai interface, **chuyển sang ordinary class**. Compact source file được thiết kế cho chương trình nhỏ và điểm vào đơn giản, không phải công cụ thay thế cấu trúc ứng dụng lớn.

### 5.3. Compact source file vẫn có thể nhận command-line arguments

Tạo `CompactArgs.java`:

~~~java
void main(String[] args) {
    System.out.println("So tham so: " + args.length);
    for (String arg : args) {
        System.out.println("> " + arg);
    }
}
~~~

~~~bash
java CompactArgs.java do xanh
~~~

Output:

~~~text
So tham so: 2
> do
> xanh
~~~

Tham số sau tên file `CompactArgs.java` được launcher chuyển vào mảng `String[]` của instance `main`. Nếu khai báo `void main()` thay thế, ứng dụng không nhận được biến `args` trong phương thức.

### 5.4. Import tự động của `java.base` và API `IO`

Compact source files Java 25+ **tự động import on demand các public top-level types** trong các package được module `java.base` export, tương đương ý nghĩa của `import module java.base;` ở đầu file.

Do đó, một compact source file có thể viết:

~~~java
void main() {
    List<String> names = List.of("Lan", "Minh");
    LocalDate date = LocalDate.of(2026, 11, 29);
    System.out.println(names + " | " + date);
}
~~~

mà **không cần** `import java.util.List;` và `import java.time.LocalDate;`. Cơ chế này dành cho **compact source files**, không phải mọi ordinary class Java.

JDK 25 cũng cung cấp **`java.lang.IO`** cho các thao tác I/O console cơ bản. Ví dụ:

~~~java
void main() {
    IO.println("Xin chao");
}
~~~

Lưu ý: `IO` được truy cập như một **type trong `java.lang`**; các static methods của `IO` **không tự động được static-import** trong Java 25. Dùng `IO.println(...)` hoặc explicit static import nếu muốn gọi `println(...)` trần. Đừng sao chép mù quáng code preview Java 23 từng dựa vào một tập import tự động khác.

Để ví dụ chạy ổn định giữa nhiều loại file và nhiều JDK khi không cần `IO`, `System.out.println(...)` vẫn là lựa chọn rõ ràng.

## 6. `main` thuộc ordinary class và `main` thuộc compact file: điểm giống, khác

| Khía cạnh | Ordinary class | Compact source file |
| --- | --- | --- |
| Có `class Name {...}` trong source | **Có** | **Không**; implicit class do compiler tạo |
| Có thể chọn `static main` hoặc instance `main` | **Có** từ Java 25 | **Có** từ Java 25 |
| Ưu tiên `main(String[])` trước `main()` | **Có** | **Có** |
| Có thể tự khai báo constructor | **Có** | **Không** |
| Constructor mặc định không tham số | Nếu **không khai báo constructor nào** | **Luôn có** default constructor |
| Có thể tham chiếu class bằng tên trong source khác | Khi type accessible | **Không** |
| Có thể đặt trong named package/module | **Có** | Implicit class ở unnamed package/module |
| Có thể kế thừa hoặc implements interface | Theo quy tắc Java | Implicit class không khai báo supertype/interface |
| Phải có candidate `main` ở file | Không cần nếu class chỉ là thành phần của thư viện | **Có**, bắt buộc khi biên dịch compact source |
| Tự import types từ exported packages của `java.base` | **Không** nói chung, trừ `java.lang` theo luật bình thường | **Có**, như `import module java.base;` |

**Quan trọng:** quy tắc **chọn candidate `main`** của launcher không chỉ áp dụng cho compact files; nó có hiệu lực với **ordinary classes** (và trong phạm vi đặc tả với interface) được chọn làm điểm khởi chạy. Phần **tạo implicit class** mới là điểm riêng của compact source files.

## 7. `main` được kế thừa: chọn method của ai, tạo đối tượng nào?

JLS `12.1.4 tính cả candidate methods **được kế thừa** bởi class/interface đang khởi chạy. Vì vậy một class không nhất thiết khai báo `main` của riêng nó mới có thể được chạy, nếu kế thừa một candidate hợp lệ.

Tạo `Child.java`:

~~~java
class Parent {
    void main(String[] args) {
        System.out.println("Main khai bao o Parent");
        System.out.println("Object runtime: " + getClass().getSimpleName());
        System.out.println("So args: " + args.length);
    }
}

public class Child extends Parent {
    Child() {
        System.out.println("Tao Child");
    }
}
~~~

~~~bash
javac --release 25 Child.java
java Child xanh do
~~~

Output:

~~~text
Tao Child
Main khai bao o Parent
Object runtime: Child
So args: 2
~~~

**Vì sao?** `Child` kế thừa instance `Parent.main(String[])`. Launcher chọn **lớp khởi chạy là `Child`**, tạo object **`Child`** qua constructor không tham số, rồi invoke inherited `main` trên object ấy. Nó **không** tạo `new Parent()` chỉ vì method được định nghĩa ở `Parent`.

Có thể gặp candidate từ inherited default method của interface, nhưng đó là trường hợp nâng cao cần tuân theo toàn bộ luật kế thừa/override Java. Với chương trình CLI thực tế, nên đặt entry point rõ ràng trong class khởi chạy để người bảo trì dễ hiểu hơn.

**Đừng áp dụng ví dụ này cho compact file:** implicit class là `final`, không khai báo `extends`/`implements`; moreover file compact phải tự khai báo candidate `main` theo luật compile.

## 8. Thứ tự khởi chạy: class initialization khác instance creation

Có thể mô hình hóa quy trình ở mức khái niệm:

~~~text
Chọn class/interface khởi chạy
           │
           ▼
Load + link class/interface
           │
           ▼
Initialize class/interface
(static fields và static initializers;
có thể phải initialize superclass)
           │
           ▼
Tìm candidate main theo JLS `12.1.4
(String[] trước, không tham số sau)
           │
           ▼
Candidate main là static?
    ┌──────┴──────┐
    │             │
   CÓ            KHÔNG
    │             │
    │           Tạo instance của class khởi chạy
    │           (superclass constructors, instance
    │            field initializers, constructor body)
    │             │
    ▼             ▼
      Gọi main được chọn
           │
           ▼
     Chương trình thực thi
~~~

Sơ đồ này là **cách hiểu nhân quả**, không cố mô tả từng chi tiết triển khai JVM và thời điểm nội bộ mà launcher tra metadata của main. Theo đặc tả, class/interface phải được khởi tạo trước khi invoke candidate; đối với instance `main` phải tạo instance thành công. Runtime errors lúc load/link/init/constructor **có thể xảy ra trước khi thân `main` chạy**.

### 8.1. Static `main` không có nghĩa là không có class initialization

Một chương trình chỉ có static `main` vẫn có thể in log từ static initializer trước khi in từ `main`. Điều đó **không** có nghĩa launcher đã tạo một object. Hãy phân biệt:

- **Class initialization:** static fields, static initializer blocks.
- **Object initialization:** constructor chain, instance field initializers, instance initializer blocks trong ordinary classes.

Trong compact source file có instance field initializer nhưng không được tự khai báo instance initializer block/constructor ở cấp file; việc chạy field initializer vẫn xảy ra khi implicit object được tạo.

### 8.2. Constructor ném exception: `main` không chạy

~~~java
public class BrokenStartup {
    BrokenStartup() {
        throw new IllegalStateException("Khong khoi tao duoc");
    }

    void main() {
        System.out.println("KHONG CHAY");
    }
}
~~~

~~~bash
javac --release 25 BrokenStartup.java
java BrokenStartup
~~~

Launcher chọn instance `main()` nhưng thất bại khi tạo `BrokenStartup`. Stack trace cụ thể có thể phụ thuộc JDK/launcher; **điểm cần kiểm chứng** là `main` không in `KHONG CHAY`. Khi chẩn đoán, đừng kết luận “không tìm thấy main” nếu thực tế lỗi đến từ constructor.

## 9. Chạy trực tiếp và biên dịch trước: hai đường vào hợp lệ

Với JDK 25+ và một compact file `Greeting.java`:

**Cách A — chạy source file trực tiếp:**

~~~bash
java Greeting.java
~~~

Launcher thực hiện bước biên dịch source trong chế độ source-file, sau đó khởi chạy implicit class.

**Cách B — biên dịch classfile rồi chạy:**

~~~bash
javac --release 25 Greeting.java
java Greeting
~~~

Ở triển khai JDK thông thường, tên classfile được chọn dựa trên tên file và `java Greeting` khởi chạy kết quả đó. Tuy nhiên, **tên của implicit class là chi tiết của host system**, không phải tên type để chương trình Java khác nhập vào bằng `import` hoặc dùng `new Greeting()`.

**Khi so sánh lỗi giữa hai máy, ghi riêng:**

- `java --version` và `javac --version`; JDK chạy trực tiếp source và JDK compile classfile có thể khác nhau.
- `--release` đích ở bước `javac`, hoặc source level/JDK khi launcher chạy source trực tiếp.
- Có dùng thêm `--enable-preview` không; đối với **chỉ** tính năng đã chuẩn hóa ở Java 25 là **không cần**.
- File nguồn, command-line args, classpath/module path, dependencies và working directory.

Ví dụ bản Java 25 compile classfile thông thường có **major 69, minor 0**. Java 21/23 không thể chạy classfile major 69 trực tiếp. Nếu muốn hỗ trợ các runtime cũ, giữ **ordinary class + public static main(String[])** và mã/API tương thích với mức `--release` mục tiêu.

### Chỉ để hiểu lịch sử Java 23

Trong **JDK 23**, cơ chế này là **preview** JEP 477 và cần cờ của đúng release khi nghiên cứu lại. Điều đó **không** có nghĩa phải giữ `--enable-preview` trên Java 25/27. Nếu có classfile **phụ thuộc preview của JDK 23** với minor `65535`, JVM mới không thể nạp trực tiếp; chuyển source sang cú pháp chuẩn và **biên dịch lại** thay vì sửa bytecode header.

| Release | Trạng thái của compact/implicit source và instance main |
| --- | --- |
| Java 21 | Preview đầu tiên, JEP 445 (tên gọi ban đầu khác) |
| Java 22 | Second Preview, JEP 463 |
| Java 23 | Third Preview, JEP 477 |
| Java 24 | Fourth Preview, JEP 495 |
| **Java 25** | **Tính năng chuẩn**, JEP 512 |
| Java 26/27 | Tính năng **đã chuẩn** theo JLS/JDK đích |

## 10. Những lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân điển hình | Hướng xử lý |
| --- | --- | --- |
| `void main()` không compile trên JDK 21 | Instance main mới là preview ở bản cũ và chuẩn từ 25 | Với dự án mới dùng JDK 25+; nếu phải chạy JDK 21, dùng entry point truyền thống |
| `java App` báo không có main | Không có candidate hợp lệ (tên/cấu trúc/visibility/signature không đúng) | Kiểm tra `void`, tên `main`, tham số rỗng hoặc `String[]`, không `private` |
| `private void main()` trong compact file gây lỗi biên dịch | Implicit class phải khai báo **candidate main**, `private` bị loại | Chuyển thành package-private/public/protected và kiểm tra signature |
| `static void main()` không được gọi, dù vẫn khai báo | Có một candidate `main(String[])` ưu tiên hơn | Đọc đủ các overload, xác minh `String[]` được chọn trước |
| `main()` không nhận tham số CLI | `main()` không có tham số để nhận `String[]` | Dùng `main(String[] args)` hoặc `main(String... args)` |
| Instance main được chọn nhưng app không chạy | Không tạo được object: thiếu/inaccessible constructor không tham số, abstract class, exception trong constructor | Kiểm tra constructor và log init, hoặc chọn static entry point |
| Thấy static initializer chạy rồi nghĩ launcher tạo object | Static initialization của class khác object construction | Ghi log riêng trong constructor/instance field initializer |
| Không thể khai báo `Greeting()` trong compact file | Implicit class không có source-level name và không cho explicit constructor | Chuyển sang ordinary class |
| Source khác không truy cập được type `Greeting` của compact file | Implicit class không được gọi bằng tên trong Java source | Dùng ordinary class có tên và quyền truy cập rõ ràng |
| `List` dùng trong compact file nhưng lỗi ở ordinary class | Import `java.base` ngầm dành cho compact file | Thêm `import java.util.List;` trong ordinary class |
| Java 25+ báo lỗi với `println(...)` trần | Không có static import tự động của `IO.println` trong dạng chuẩn | Dùng `IO.println(...)` hoặc `System.out.println(...)` |
| Artifact JDK 25 không chạy trên JVM 23 | Classfile major 69 mới hơn runtime | Chọn runtime 25+, hoặc hạ source/API và target thích hợp |

### Checklist chẩn đoán nhanh

1. Ghi `java --version`, `javac --version` và lệnh chạy đầy đủ.
2. Xác định **initial class**: file `App.java` chạy trực tiếp hay class name `App` chạy từ classpath?
3. Liệt kê toàn bộ `main` được khai báo hoặc được kế thừa.
4. Loại những method **không phải candidate** theo bảng mục 2.
5. Chọn `main(String[])` trước, nếu không có thì `main()`.
6. Nếu instance `main`, kiểm tra **constructor không tham số**, accessibility, superclasses và ngoại lệ lúc khởi tạo.
7. Đối chiếu expected output theo thứ tự static initializer → tạo object (nếu có) → main.
8. Với compact file, kiểm tra **không có explicit constructor**, có ít nhất một candidate `main` và target Java 25+.

## 11. Khi nào nên dùng compact source file?

**Nên dùng** cho bài học đầu tiên, thử nghiệm thuật toán, tiện ích nhỏ, ví dụ một file, thử API, hoặc công cụ ad hoc không cần cấu trúc package/module hay DI framework.

**Nên chuyển sang ordinary class/package** khi chương trình có API dùng lại, cần constructor riêng, inheritance/interfaces, nhiều module, cấu trúc dependency phức tạp, package naming, test fixtures nhiều thành phần hoặc muốn xuất bản thư viện.

Ví dụ phát triển từ compact file:

~~~java
String greeting = "Xin chao";

void main() {
    System.out.println(greeting);
}
~~~

sang class rõ ràng:

~~~java
public final class GreetingApp {
    private final String greeting = "Xin chao";

    public static void main(String[] args) {
        new GreetingApp().run(args);
    }

    private void run(String[] args) {
        System.out.println(greeting);
    }
}
~~~

Cách thứ hai dùng được trong nhiều môi trường Java lâu đời (khi lựa chọn API và `--release` cũng tương thích), và tách rõ phương thức entry point `static` khỏi state/behavior instance.

**Đừng hiểu “compact” là tối ưu tốc độ**: tính năng chủ yếu giảm cú pháp không cần thiết cho chương trình nhỏ. Không có đảm bảo rằng cùng thuật toán sẽ nhanh hơn, nhẹ RAM hơn hay khởi động nhanh hơn chỉ vì bỏ khai báo class.

## 12. Bài thực hành có đáp án dự kiến

### Bài A — dự đoán `main` nào được gọi

Tạo `ExerciseA.java`:

~~~java
public class ExerciseA {
    static void main() {
        System.out.println("STATIC");
    }

    void main(String[] args) {
        System.out.println("INSTANCE " + args.length);
    }
}
~~~

Chạy `java ExerciseA xanh do` bằng JDK 25+. **Dự đoán:** `INSTANCE 2` vì bản `String[]` được ưu tiên. Đối chiếu bằng cách thêm log trong constructor để xem instance thực sự được tạo.

### Bài B — đổi ưu tiên bằng chữ ký

Tạo `ExerciseB.java`:

~~~java
public class ExerciseB {
    static void main(String[] args) {
        System.out.println("STATIC " + args.length);
    }

    void main() {
        System.out.println("INSTANCE");
    }
}
~~~

Chạy với một argument. **Dự đoán:** `STATIC 1`, không cần tạo instance. Hãy giải thích vì sao điều đó **không** chứng minh Java luôn ưu tiên `static`.

### Bài C — phân biệt field initializer với `main`

Tạo compact file `ExerciseC.java`:

~~~java
String state = initialize();

String initialize() {
    System.out.println("FIELD");
    return "ready";
}

void main() {
    System.out.println("MAIN " + state);
}
~~~

Chạy `java ExerciseC.java` trên JDK 25+. **Dự đoán:** hai dòng `FIELD` rồi `MAIN ready`. Giải thích tại sao class implicit cần object cho instance method.

### Bài D — lỗi không tạo được object

Tạo ordinary class có `void main()` và constructor duy nhất `App(String name)`. Biên dịch rồi chạy: ghi lại triệu chứng. Thêm constructor không tham số thích hợp và chạy lại. Nêu khác biệt giữa **thiếu candidate** và **thiếu constructor**.

### Bài E — lỗi private

So sánh hai trường hợp:

- Ordinary class có **chỉ** `private static void main(String[] args)`.
- Compact source file có **chỉ** `private void main()`.

Trường hợp thứ nhất có thể compile nhưng không có launchable candidate; trường hợp thứ hai vi phạm yêu cầu **implicit class phải trực tiếp khai báo candidate main**. Phân biệt lỗi ở bước build với lỗi ở bước launcher.

### Câu hỏi tự kiểm tra

- Những dạng tham số nào được xem là candidate main?
- Nếu tồn tại `static void main()` và `void main(String[] args)`, phương thức nào chạy? Vì sao?
- Có thể khai báo `main(String[])` cùng `main(String...)` như hai overload không?
- `public` và `static` còn bắt buộc trong Java 25+ không?
- Tại sao class có instance `main` cần constructor không tham số?
- Khi một `main` được kế thừa, launcher tạo object của lớp nào?
- Compact source file có thực sự không có class không?
- Trong compact file, tại sao không viết constructor tùy ý?
- `java Greeting.java` và `javac Greeting.java` rồi `java Greeting` khác gì về quy trình?
- Vì sao không dùng classfile preview Java 23 trực tiếp trên JVM Java 27?

## 13. Nguồn chính thức để kiểm chứng theo release

- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): chuẩn hóa tại JDK 25.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): mốc Java 23 để hiểu lịch sử, không phải giao thức cần bật preview trên JDK mới.
- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): giai đoạn Java 24.
- [JLS Java SE 27 `12.1.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.1.4): quy tắc candidate, chọn `String[]` trước, gọi static hoặc tạo instance.
- [JLS Java SE 27 `8.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.8): implicit class, default constructor, unnamed package/module.
- [JLS Java SE 27 `12.4–12.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4): class initialization và object creation.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): cách viết/chạy compact file, `java.lang.IO`, tự động import `java.base`, quy tắc chọn `main`.
- [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html): phạm vi preview trong Java 23.
- [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) và [javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): cách chọn source/class launch và chọn target release.

**Ghi nhớ:** chọn `main` bằng **signature hợp lệ, ưu tiên `String[]` rồi mới tới không tham số**; phân biệt `static` với **instance** để quyết định có tạo object hay không; hiểu constructor/field initializers có thể thất bại **trước khi `main` chạy**; dùng tính năng **đã chuẩn hóa từ JDK 25** thay vì duy trì cấu hình preview Java 23.
