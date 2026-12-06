# Tìm biểu diễn lớp và tạo lớp trong JVM

Khi một chương trình Java sử dụng một kiểu lần đầu, JVM phải tìm được định nghĩa nhị phân của kiểu đó, tạo ra biểu diễn lớp trong runtime và làm cho biểu diễn ấy sẵn sàng để kiểm tra, liên kết và thực thi. Công việc này thuộc quá trình **nạp lớp (class loading)** và **liên kết lớp (linking)**.

Một lớp Java tồn tại ở nhiều dạng trong suốt vòng đời của nó: mã nguồn `.java`, tệp lớp `.class`, cấu trúc metadata mà JVM quản lý, đối tượng `java.lang.Class` mà chương trình có thể truy cập và cuối cùng là các đối tượng được tạo từ lớp. Những dạng này liên quan với nhau nhưng không phải cùng một thứ. Hiểu rõ chúng giúp giải thích vì sao hai lớp trùng tên vẫn có thể là hai kiểu khác nhau, vì sao nạp lớp không đồng nghĩa với chạy khối `static`, và vì sao một ứng dụng có thể gặp lỗi nạp lớp dù tệp JAR vẫn tồn tại.

## 1. Từ mã nguồn đến biểu diễn nhị phân

Trình biên dịch `javac` chuyển mã nguồn Java thành tệp lớp. Ví dụ, mã nguồn:

```java
package com.acme.billing;

public class InvoiceService {
    private final String currency;

    public InvoiceService(String currency) {
        this.currency = currency;
    }

    public String currency() {
        return currency;
    }
}
```

sẽ tạo ra biểu diễn nhị phân trong `com/acme/billing/InvoiceService.class` (nếu dùng cách biên dịch và cấu trúc thư mục thông thường). Tệp `.class` không chỉ chứa các lệnh bytecode. Nó còn có thông tin về phiên bản định dạng, cờ truy cập, tên lớp và lớp cha, constant pool, trường, phương thức, descriptor, cùng các thuộc tính như thông tin debug, annotation, generic signature và mã bytecode của phương thức.

JVM làm việc với định dạng class file theo đặc tả JVM. Nó không cần biết mã nguồn ban đầu được viết thế nào, cũng không cần biết tệp bytecode đến từ thư mục, JAR, mạng hay được sinh ra trong bộ nhớ. Điều JVM cần là một biểu diễn nhị phân hợp lệ có thể được định nghĩa thành lớp.

Hai cách viết tên thường gặp cần được phân biệt:

| Khái niệm | Ví dụ | Nơi thường gặp |
|---|---|---|
| Tên nhị phân (binary name) | `com.acme.billing.InvoiceService` | API Java như `Class.forName` và `ClassLoader.loadClass` |
| Tên nội bộ (internal name) | `com/acme/billing/InvoiceService` | Cấu trúc class file và descriptor trong bytecode |

Tên nhị phân xác định kiểu theo quy ước Java; tên nội bộ dùng dấu `/` để phân cách package trong biểu diễn class file. Khi gọi API nạp lớp, thông thường ta truyền tên nhị phân có dấu chấm.

## 2. ClassLoader tìm và định nghĩa lớp

JVM phối hợp với một đối tượng `ClassLoader` để tìm định nghĩa của lớp. Class loader có thể lấy byte từ nhiều nguồn: thư mục classpath, tệp JAR, module, kho lưu trữ riêng, mạng, hoặc một bộ sinh bytecode. Một class loader tùy biến cũng có thể tạo bytecode rồi định nghĩa lớp trực tiếp từ mảng `byte[]`.

### 2.1 Các class loader thường gặp

Trong các JDK hiện đại, ứng dụng thường tương tác với các nhóm loader sau:

| Class loader | Vai trò khái quát |
|---|---|
| Bootstrap ClassLoader | Nạp các lớp nền tảng cốt lõi của runtime, chẳng hạn nhiều lớp trong `java.base`. Đây là loader được JVM triển khai đặc biệt; `Class.getClassLoader()` trả về `null` đối với lớp do bootstrap loader định nghĩa. |
| Platform ClassLoader | Nạp các lớp nền tảng thuộc các module của nền tảng Java mà bootstrap loader không nạp. Có thể lấy bằng `ClassLoader.getPlatformClassLoader()` từ Java 9. |
| Application/System ClassLoader | Nạp các lớp ứng dụng theo cấu hình classpath hoặc module path. Có thể lấy bằng `ClassLoader.getSystemClassLoader()`. |
| Custom ClassLoader | Loader do ứng dụng hoặc framework tạo để nạp lớp từ nguồn hay theo chính sách riêng. |

Trong mô hình parent delegation mặc định, loader con hỏi loader cha trước. Nếu cha tìm được lớp, loader con sử dụng chính định nghĩa đó. Nếu cha không tìm được, loader con mới tự tìm. Cơ chế này giúp các lớp nền tảng được dùng nhất quán và giảm nguy cơ ứng dụng vô tình thay thế những kiểu cốt lõi.

### 2.2 Trình tự `loadClass`

Triển khai mặc định của `ClassLoader.loadClass` có thể được mô tả rút gọn như sau. Đây là mã giả để thể hiện luồng xử lý; một số chi tiết nội bộ phụ thuộc phiên bản JDK và loại loader.

```java
Class<?> loadClass(String name, boolean resolve)
        throws ClassNotFoundException {
    synchronized (getClassLoadingLock(name)) {
        // 1. Kiểm tra loader này đã nạp lớp chưa.
        Class<?> type = findLoadedClass(name);

        if (type == null) {
            // 2. Thử nhờ parent (hoặc bootstrap loader) trước.
            try {
                ClassLoader parent = getParent();
                if (parent != null) {
                    type = parent.loadClass(name);
                } else {
                    type = findBootstrapClassOrNull(name);
                }
            } catch (ClassNotFoundException ignored) {
                // Parent không tìm thấy; loader hiện tại sẽ thử tiếp.
            }

            // 3. Tự tìm và định nghĩa lớp nếu parent không có.
            if (type == null) {
                type = findClass(name);
            }
        }

        // 4. Liên kết lớp khi caller yêu cầu resolve.
        if (resolve) {
            resolveClass(type);
        }
        return type;
    }
}
```

Các điểm quan trọng trong luồng này:

1. `findLoadedClass` tránh định nghĩa lặp cùng một tên trong cùng loader.
2. `getParent()` thể hiện quan hệ cha-con của loader. Với bootstrap loader, parent được biểu diễn bằng `null`.
3. `findClass` là điểm mở rộng thường được custom loader ghi đè để tìm bytecode.
4. `resolveClass` yêu cầu JVM liên kết lớp. Nhiều tham chiếu biểu tượng có thể được giải quyết khi cần, nên thời điểm giải quyết cụ thể không nhất thiết trùng với thời điểm gọi `loadClass`.

Parent delegation là hành vi mặc định, không phải quy tắc bắt buộc cho mọi loader. Một số framework, máy chủ ứng dụng hoặc plugin system dùng chính sách child-first trong một phạm vi nhất định để cô lập phiên bản thư viện. Khi ghi đè `loadClass`, cần giữ đúng cơ chế đồng bộ, kiểm tra lớp đã nạp và quy tắc dành cho các package nền tảng; nếu không, ứng dụng có thể tạo ra nhiều phiên bản kiểu không tương thích hoặc phá vỡ giả định của runtime.

### 2.3 Định nghĩa lớp từ bytecode

Một custom loader thường ghi đè `findClass`, lấy bytecode rồi gọi `defineClass`. Ví dụ tối giản:

```java
import java.util.Map;

public final class ByteArrayClassLoader extends ClassLoader {
    private final Map<String, byte[]> definitions;

    public ByteArrayClassLoader(
            ClassLoader parent,
            Map<String, byte[]> definitions) {
        super(parent);
        this.definitions = definitions;
    }

    @Override
    protected Class<?> findClass(String name)
            throws ClassNotFoundException {
        byte[] bytecode = definitions.get(name);
        if (bytecode == null) {
            throw new ClassNotFoundException(name);
        }

        return defineClass(name, bytecode, 0, bytecode.length);
    }
}
```

`defineClass` yêu cầu byte đầu vào có cấu trúc class file hợp lệ. Tên lớp khai báo trong class file phải phù hợp với tên được truyền vào API; bytecode sai định dạng, sai phiên bản hoặc không vượt qua kiểm tra có thể làm phát sinh lỗi liên kết. Ví dụ trên chỉ minh họa cách định nghĩa lớp từ byte array; trong ứng dụng thực tế, loader còn phải xử lý nguồn bytecode, package, quyền truy cập, đồng thời và vòng đời của dữ liệu.

## 3. Tên lớp, class loader và danh tính kiểu

Một quy tắc nền tảng của JVM là danh tính runtime của một lớp được xác định bởi **tên nhị phân và defining class loader** (loader thực sự định nghĩa lớp đó).

Vì vậy, hai lớp cùng tên `com.acme.Plugin` nhưng được định nghĩa bởi hai class loader khác nhau là hai kiểu runtime khác nhau. Một đối tượng của lớp thứ nhất không thể tự động được xem là đối tượng của lớp thứ hai, dù hai tệp class có nội dung giống hệt nhau.

```java
Class<?> first = loaderA.loadClass("com.acme.Plugin");
Class<?> second = loaderB.loadClass("com.acme.Plugin");

System.out.println(first == second); // Có thể là false
System.out.println(first.getName());
System.out.println(first.getClassLoader());
```

Điều này thường xuất hiện trong hệ thống plugin, máy chủ ứng dụng, môi trường kiểm thử cô lập hoặc khi cùng một thư viện được đóng gói ở nhiều nơi. Nó cũng giải thích lỗi `ClassCastException` có vẻ khó hiểu: hai đối tượng có thể in ra cùng tên lớp nhưng vẫn không ép kiểu qua lại được vì chúng thuộc hai định nghĩa khác nhau.

Đặc tả JVM còn phân biệt **initiating loader** và **defining loader**. Initiating loader là loader tham gia yêu cầu nạp lớp; defining loader là loader thực sự tạo định nghĩa lớp. Ví dụ, loader con gọi `loadClass`, nhưng loader cha tìm thấy và định nghĩa lớp. Khi đó loader con là initiating loader, còn loader cha là defining loader. API `Class.getClassLoader()` cho biết defining loader.

Một loader không được định nghĩa lại cùng một lớp có cùng tên nhị phân trong chính namespace của nó. Việc cố định nghĩa trùng thường dẫn đến `LinkageError`. JVM cũng áp dụng các loading constraint trong những tình huống cần bảo đảm các kiểu có cùng tên được nhìn nhận nhất quán qua ranh giới loader, chẳng hạn khi chúng xuất hiện trong kiểu tham số hoặc kiểu trả về của phương thức được liên kết.

## 4. JVM tạo biểu diễn runtime của lớp

Sau khi tìm được bytecode, JVM tạo một định nghĩa lớp và quản lý thông tin cần thiết để kiểm tra, liên kết, phản chiếu và thực thi lớp. Có thể hình dung tiến trình ở mức khái niệm như sau:

```mermaid
flowchart TD
    A[Ứng dụng yêu cầu một kiểu] --> B{Loader đã nạp kiểu này?}
    B -- Có --> C[Trả về Class object đã có]
    B -- Chưa --> D[Thử bootstrap hoặc parent loader]
    D -- Tìm thấy --> E[Dùng định nghĩa do loader cha cung cấp]
    D -- Không tìm thấy --> F[findClass: lấy bytecode]
    F --> G[defineClass: tạo định nghĩa lớp]
    E --> H[Liên kết khi cần]
    G --> H
    H --> I[Class object và metadata runtime sẵn sàng]
    I --> J[Khởi tạo khi có yêu cầu chủ động]
```

### 4.1 Đối tượng `java.lang.Class`

Với mỗi kiểu đã được JVM định nghĩa, chương trình Java có thể truy cập một đối tượng đại diện kiểu đó thông qua `java.lang.Class`. Ví dụ:

```java
Class<InvoiceService> type = InvoiceService.class;

System.out.println(type.getName());
System.out.println(type.getSuperclass());
System.out.println(type.getDeclaredMethods().length);
System.out.println(type.getClassLoader());
```

Đối tượng `Class` là cổng truy cập từ Java đến thông tin kiểu: tên, lớp cha, interface, constructor, field, method, annotation và class loader. Reflection sử dụng thông tin này. `Class` cũng cho phép tạo instance qua reflection, kiểm tra khả năng gán kiểu và truy vấn tài nguyên liên quan.

Không nên đồng nhất đối tượng `Class` với toàn bộ dữ liệu nội bộ mà JVM cần để thực thi. `Class` là biểu diễn ở cấp Java; JVM còn quản lý metadata và cấu trúc runtime riêng.

### 4.2 Metadata trong JVM và ví dụ HotSpot

Đặc tả JVM mô tả hành vi và định dạng cần tuân thủ, nhưng không bắt buộc mọi JVM phải dùng cùng cấu trúc bộ nhớ nội bộ. Trong HotSpot, có thể hình dung hai phần liên quan:

- **Class metadata** lưu thông tin về lớp như quan hệ kế thừa, constant pool runtime, mô tả field và method, bảng dispatch và dữ liệu cần cho kiểm tra/liên kết. Phần metadata này được HotSpot quản lý trong vùng **Metaspace**, vốn sử dụng bộ nhớ native.
- **Class mirror** là đối tượng `java.lang.Class` nằm trên Java heap, gắn với metadata của lớp và được Java code nhìn thấy qua các biểu thức như `InvoiceService.class`.

Trong HotSpot, các giá trị field `static` được gắn với class mirror trên heap, còn thông tin mô tả field và lớp nằm trong metadata. Chi tiết bố trí có thể thay đổi theo JVM và phiên bản; Metaspace là thuật ngữ gắn với HotSpot, không phải một vùng bộ nhớ được đặc tả JVM bắt buộc mọi triển khai phải có.

Một instance như `new InvoiceService("VND")` là một đối tượng riêng trên heap. Nó có object header và vùng lưu các field instance theo bố trí do JVM quyết định. Instance tham chiếu đến metadata của lớp để JVM biết kiểu đối tượng và cách gọi phương thức. Bytecode và metadata phương thức không được sao chép vào từng instance.

### 4.3 Trường hợp đặc biệt: kiểu nguyên thủy và mảng

Không phải mọi kiểu đều được tìm bằng cách đọc một tệp `.class` thông thường:

- Các kiểu nguyên thủy như `int`, `boolean`, `long` và `void` có đối tượng `Class` tương ứng, nhưng không phải lớp do một class loader ứng dụng định nghĩa. `int.class.getClassLoader()` trả về `null`.
- Lớp mảng được JVM tạo khi cần, không cần một tệp class file riêng cho từng kiểu mảng. Ví dụ, `InvoiceService[]` là một kiểu mảng.
- Với mảng tham chiếu, defining loader của lớp mảng gắn với defining loader của kiểu phần tử. Mảng kiểu nguyên thủy thuộc nhóm được bootstrap loader định nghĩa.

Vì vậy, việc tìm `InvoiceService.class` và việc JVM tạo kiểu `InvoiceService[]` là hai tình huống khác nhau, dù cả hai đều có thể được quan sát qua đối tượng `Class`.

## 5. Phân biệt nạp, liên kết và khởi tạo

Nạp lớp, liên kết và khởi tạo là các giai đoạn liên quan nhưng có ý nghĩa khác nhau. Phân biệt chúng đặc biệt quan trọng khi điều tra lỗi khởi động chậm, lỗi thiếu class hoặc hành vi của biến `static`.

### 5.1 Nạp lớp (loading)

Ở mức khái niệm, nạp lớp gồm việc tìm biểu diễn nhị phân của lớp và tạo định nghĩa lớp trong JVM. Kết quả là JVM có một kiểu runtime và đối tượng `Class` tương ứng. Đối với lớp thông thường, class loader tham gia tìm và định nghĩa bytecode.

Một lớp có thể được nạp trước khi chương trình tạo bất kỳ instance nào của lớp đó. Ngược lại, việc một tệp `.class` nằm trên classpath không có nghĩa JVM đã nạp nó: loader chỉ tìm đến lớp khi có yêu cầu phù hợp.

### 5.2 Liên kết (linking)

Liên kết chuẩn bị định nghĩa lớp để JVM có thể sử dụng an toàn. Theo mô hình của đặc tả, liên kết gồm ba hoạt động:

1. **Verification (xác minh):** kiểm tra cấu trúc class file, tính hợp lệ của bytecode, kiểu dữ liệu và các ràng buộc an toàn. Ví dụ, JVM kiểm tra luồng toán hạng có nhất quán về kiểu và lệnh nhảy không đi vào vị trí bytecode không hợp lệ.
2. **Preparation (chuẩn bị):** tạo vùng lưu trữ cho các field `static` và gán giá trị mặc định theo kiểu; field hằng có thuộc tính `ConstantValue` được gán giá trị hằng theo quy tắc của class file. Ở giai đoạn này, biểu thức khởi tạo cần chạy bằng mã Java như `static int limit = computeLimit()` chưa được thực thi; phần mã đó thuộc giai đoạn initialization.
3. **Resolution (giải quyết tham chiếu):** chuyển các symbolic reference trong runtime constant pool thành tham chiếu trực tiếp đến lớp, field hoặc method được chỉ ra. JVM có thể thực hiện việc này sớm hoặc trì hoãn đến khi tham chiếu được sử dụng, tùy triển khai và ngữ cảnh.

Ví dụ, bytecode của một phương thức có thể chứa symbolic reference đến `java/lang/String.length:()I`. Khi tham chiếu đó được giải quyết, JVM xác định method tương ứng theo quy tắc tra cứu và kiểm tra quyền truy cập của ngôn ngữ/runtime.

### 5.3 Khởi tạo (initialization)

Khởi tạo là lúc JVM thực thi mã khởi tạo lớp, chủ yếu là phương thức đặc biệt `<clinit>` do compiler tạo từ các initializer của field `static` và khối `static`.

```java
public class CacheConfig {
    static final int DEFAULT_SIZE = 128;
    static int currentSize;

    static {
        currentSize = DEFAULT_SIZE * 2;
        System.out.println("CacheConfig initialized");
    }
}
```

Preparation đặt `currentSize` về giá trị mặc định `0`. Khi lớp được khởi tạo, `<clinit>` chạy và gán `currentSize = 256`. Do đó, nạp hoặc liên kết một lớp không tự động đồng nghĩa với việc khối `static` đã chạy.

Initialization thường được kích hoạt bởi các thao tác chủ động như tạo instance, gọi phương thức `static`, đọc/ghi field `static` không phải hằng số compile-time theo quy tắc của JVM, hoặc gọi `Class.forName` với chế độ khởi tạo mặc định. Trước khi khởi tạo một class, JVM bảo đảm superclass cần thiết đã được khởi tạo; các superinterface khai báo default method cũng có quy tắc thứ tự riêng trong đặc tả.

So sánh hai cách gọi sau:

```java
// Nạp lớp qua loader; không yêu cầu khởi tạo lớp.
Class<?> a = ClassLoader.getSystemClassLoader()
        .loadClass("com.acme.billing.InvoiceService");

// Nạp lớp nhưng không khởi tạo lớp.
Class<?> b = Class.forName(
        "com.acme.billing.InvoiceService",
        false,
        ClassLoader.getSystemClassLoader());

// Dạng một tham số mặc định yêu cầu khởi tạo lớp.
Class<?> c = Class.forName("com.acme.billing.InvoiceService");
```

`ClassLoader.loadClass` theo hợp đồng thông thường không chủ động chạy initializer. `Class.forName(String)` tương đương yêu cầu khởi tạo; overload có tham số `initialize` cho phép chọn rõ hành vi.

## 6. Vòng đời lớp và bộ nhớ

Trong một class loader, một định nghĩa lớp đã nạp thường được tái sử dụng cho các lần yêu cầu tiếp theo. JVM không tạo một bản metadata mới mỗi khi chương trình gọi `new`; mỗi lần `new` chỉ tạo một instance mới của kiểu đã được định nghĩa.

Với HotSpot, class metadata được quản lý trong Metaspace, object instance và class mirror nằm trên Java heap, còn mã máy do JIT biên dịch được quản lý trong Code Cache. Đây là các vùng phục vụ mục đích khác nhau:

| Thành phần | Nội dung tiêu biểu | Vùng quản lý trong HotSpot |
|---|---|---|
| Class metadata | Thông tin lớp, method, constant pool runtime | Metaspace (native memory) |
| Class mirror | Đối tượng `java.lang.Class`, dữ liệu gắn với lớp ở cấp Java | Java heap |
| Instance | Object header và field của từng đối tượng | Java heap |
| Mã máy JIT | Mã đã biên dịch để thực thi nhanh | Code Cache |

Một class loader có thể được thu hồi khi không còn đường tham chiếu có thể truy cập đến nó và các điều kiện thu hồi lớp được đáp ứng. Khi loader đủ điều kiện thu hồi, các lớp do nó định nghĩa có thể được unload; việc này thường được thực hiện cùng một chu kỳ GC có hỗ trợ class unloading. Không nên dựa vào thời điểm unload chính xác vì JVM quyết định thời điểm thu hồi.

Class loader leak xảy ra khi ứng dụng vô tình giữ loader sống lâu hơn dự kiến. Ví dụ thường gặp là thread sống lâu giữ context class loader cũ, `ThreadLocal` giữ đối tượng từ plugin, cache static giữ `Class` hoặc instance của plugin, hoặc listener không được tháo khi ứng dụng được redeploy. Hậu quả có thể là lớp không được unload, Metaspace tăng dần và cuối cùng dẫn đến lỗi thiếu bộ nhớ native.

## 7. Quan sát hoạt động nạp lớp

Khi cần biết lớp được nạp từ đâu hoặc loader nào định nghĩa nó, có thể bắt đầu từ các công cụ tích hợp của JDK.

### 7.1 Bật log nạp và unload lớp

Với JDK hiện đại, Unified Logging cho phép bật log ngay khi khởi chạy JVM:

```bash
java -Xlog:class+load=info,class+unload=info \
     -cp app.jar com.acme.Main
```

Log class load cho biết lớp nào được nạp và thường kèm thông tin nguồn/loader tùy phiên bản JDK. Log class unload giúp xác nhận lớp có được thu hồi hay không. Trên các JDK cũ chưa có Unified Logging, có thể dùng `-verbose:class`.

### 7.2 Kiểm tra class loader trong chương trình

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.println("name   = " + type.getName());
    System.out.println("loader = " + loader);
    System.out.println("module = " + type.getModule());
}
```

Nếu `loader` là `null`, lớp được bootstrap loader định nghĩa. Khi debug plugin hoặc ứng dụng máy chủ, nên kiểm tra cả class loader của lớp giao diện và lớp triển khai; cùng một tên lớp chưa đủ để chứng minh chúng thuộc cùng một kiểu runtime.

### 7.3 Xem thống kê loader của tiến trình

Có thể dùng `jcmd` để truy vấn tiến trình Java đang chạy:

```bash
jcmd <pid> VM.classloader_stats
```

Lệnh này cung cấp thống kê về các class loader và lượng metadata liên quan trên những JDK hỗ trợ. Tập lệnh chẩn đoán có thể khác nhau theo phiên bản và bản phân phối; dùng `jcmd <pid> help` để xem lệnh khả dụng trên tiến trình cụ thể. Java Flight Recorder cũng có sự kiện liên quan đến nạp lớp, hữu ích khi cần đặt hoạt động nạp lớp vào dòng thời gian cùng CPU, GC và thread.

## 8. Lỗi thường gặp và cách định hướng điều tra

| Lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` | Một thao tác nạp lớp tường minh không tìm được tên được yêu cầu. | Kiểm tra tên nhị phân, classpath/module path, nguồn bytecode và loader đang được gọi. |
| `NoClassDefFoundError` | JVM cần một định nghĩa lớp nhưng không thể sử dụng định nghĩa đó; có thể do thiếu dependency lúc chạy hoặc lỗi trong quá trình khởi tạo trước đó. | Đọc toàn bộ cause và log trước lỗi đầu tiên; xác minh dependency có mặt trong runtime. |
| `UnsupportedClassVersionError` | Phiên bản class file mới hơn khả năng hỗ trợ của JVM đang chạy. | So sánh JDK biên dịch với JDK runtime; biên dịch target phù hợp hoặc nâng runtime. |
| `ClassFormatError` / `VerifyError` | Class file sai định dạng hoặc bytecode không vượt qua xác minh. | Kiểm tra bytecode được sinh/biến đổi bởi compiler, bytecode enhancer hoặc agent. |
| `LinkageError` | Có xung đột khi định nghĩa hoặc liên kết lớp, field hay method. | Kiểm tra các bản JAR trùng, phiên bản API không tương thích và quan hệ class loader. |
| `ClassCastException` dù tên lớp giống nhau | Hai lớp cùng tên được định nghĩa bởi các loader khác nhau. | In `getClassLoader()` cho cả hai kiểu và xác định nơi tạo từng loader. |

Một quy trình điều tra thực tế có thể đi theo thứ tự sau:

1. Ghi lại tên nhị phân đầy đủ của lớp trong exception.
2. Xác định thao tác gây lỗi là `loadClass`, reflection, tạo instance hay liên kết một method/field.
3. In class loader của lớp gọi và lớp liên quan; nếu dùng plugin, kiểm tra context class loader của thread.
4. Bật log `class+load` để biết JVM đã nạp lớp từ nguồn nào.
5. Kiểm tra dependency và phiên bản bytecode trong artifact thực sự được triển khai.
6. Nếu vấn đề xuất hiện sau nhiều lần deploy, kiểm tra class loader còn sống, thread, `ThreadLocal`, cache và listener có giữ tham chiếu đến ứng dụng cũ hay không.

## 9. Những điều cần ghi nhớ

- Class loader tìm biểu diễn nhị phân và định nghĩa lớp trong JVM; nguồn bytecode có thể là file, JAR, mạng hoặc dữ liệu được sinh trong bộ nhớ.
- Trong mô hình mặc định, loader con ủy quyền cho parent trước, sau đó mới tìm lớp bằng `findClass` và định nghĩa bằng `defineClass`.
- Danh tính một lớp runtime phụ thuộc vào tên nhị phân và defining class loader. Hai lớp cùng tên nhưng khác defining loader là hai kiểu khác nhau.
- Đối tượng `java.lang.Class` là giao diện Java để quan sát kiểu; HotSpot còn quản lý metadata riêng, thường trong Metaspace.
- Nạp lớp, liên kết và khởi tạo là các giai đoạn khác nhau. Khối `static` chạy trong initialization, không phải chỉ vì tệp class đã được tìm thấy.
- Log class loading, `Class.getClassLoader()`, `jcmd` và Java Flight Recorder giúp truy tìm nguồn lớp, xung đột loader và rò rỉ class loader.

Khi gặp một lỗi liên quan đến lớp, hãy lần theo cả ba yếu tố: **tên lớp**, **nguồn bytecode** và **class loader định nghĩa lớp**. Ba thông tin này thường cho biết vấn đề nằm ở việc tìm bytecode, định nghĩa kiểu, liên kết tham chiếu hay vòng đời của loader.
