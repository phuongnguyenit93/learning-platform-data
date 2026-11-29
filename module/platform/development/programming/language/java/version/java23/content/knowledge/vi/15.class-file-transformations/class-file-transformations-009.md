# Nạp và chạy kết quả trong môi trường kiểm thử

Sau khi biến đổi class file, bước tiếp theo là kiểm tra byte array đầu ra, nạp lớp vào JVM và gọi hành vi cần kiểm thử. Với Class-File API ổn định từ Java 24, kết quả của `ClassFile.transformClass(...)` là `byte[]`; ta có thể xác minh bytecode trước, sau đó dùng một `ClassLoader` riêng để định nghĩa lớp và chạy thử mà không ghi đè file `.class` đang được ứng dụng sử dụng.

Class-File API được preview trong Java 22 (JEP 457), preview lần thứ hai trong Java 23 (JEP 466) và hoàn tất trong Java 24 (JEP 484). Ví dụ dưới đây dùng API chính thức Java 24 trở lên, không cần `--enable-preview`. Cơ chế nạp lớp bằng `ClassLoader` và `MethodHandles.Lookup` là API Java ổn định, không phải preview.

## 1. Luồng kiểm thử sau khi biến đổi

Một quy trình kiểm thử hợp lý có các bước:

1. Đọc class file đầu vào và áp dụng `ClassTransform` để nhận `byte[]` mới.
2. Gọi `ClassFile.verify(byte[])` để phát hiện lỗi cấu trúc và bytecode mà Class-File API có thể kiểm tra.
3. Nạp byte array bằng class loader thử nghiệm hoặc `MethodHandles.Lookup` phù hợp với yêu cầu package.
4. Khởi tạo đối tượng hoặc gọi phương thức để kích hoạt liên kết và khởi tạo lớp khi cần.
5. Kiểm tra kết quả, exception và side effect theo hợp đồng của ứng dụng.
6. Chạy lại trên đúng phiên bản JDK, class path/module path và dependency dự kiến triển khai.

`verify()` là bước kiểm tra sớm, không thay thế việc nạp và chạy lớp thật. JVM vẫn thực hiện kiểm tra, liên kết và phân giải dependency khi lớp được sử dụng. Một class file có thể qua bước verify nhưng vẫn thất bại lúc chạy do thiếu dependency, sai quyền truy cập module, thiếu method ở runtime hoặc lỗi trong static initializer.

## 2. Chuẩn bị một class để thử nghiệm

Tạo `src/demo/Greeter.java`:

```java
package demo;

public class Greeter {
    private final String prefix;

    public Greeter(String prefix) {
        this.prefix = prefix;
    }

    public String greet(String name, int count) {
        return prefix + ", " + name + " x" + count;
    }
}
```

Biên dịch class mẫu và chương trình kiểm thử ở phần tiếp theo bằng JDK 24 trở lên:

```bash
javac -d out src/demo/Greeter.java src/RunTransformedClass.java
```

Class mẫu chỉ phụ thuộc vào `java.lang.String`, vì vậy có thể nạp trong class loader thử nghiệm mà không cần chia sẻ các class nội bộ của package `demo` với class loader của ứng dụng.

## 3. Dùng class loader riêng để định nghĩa bytecode mới

`ClassLoader#defineClass(String, byte[], int, int)` biến byte array thành một `Class<?>`. Phương thức này là `protected`, nên ứng dụng thường tạo một lớp con để cung cấp hàm định nghĩa lớp cho mã kiểm thử:

```java
final class ByteArrayClassLoader extends ClassLoader {
    ByteArrayClassLoader(ClassLoader parent) {
        super(parent);
    }

    Class<?> define(String binaryName, byte[] classBytes) {
        Class<?> type = defineClass(
                binaryName, classBytes, 0, classBytes.length);
        resolveClass(type);
        return type;
    }
}
```

`binaryName` là tên nhị phân đầy đủ, ví dụ `demo.Greeter`; tên này phải khớp với `this_class` trong class file. Dùng overload có tên lớp giúp JVM kiểm tra rằng chương trình đang định nghĩa đúng lớp dự kiến. Không dùng overload `defineClass(byte[], int, int)`: overload này đã deprecated từ lâu và được thay bằng dạng nhận tên nhị phân.

Class loader mới có thể định nghĩa một lớp cùng tên nhị phân với lớp đã được loader khác định nghĩa. Hai lớp đó vẫn là hai kiểu khác nhau vì danh tính lớp được xác định bởi cả tên nhị phân lẫn defining class loader. Ví dụ, `demo.Greeter` do application loader nạp không thể ép kiểu trực tiếp sang `demo.Greeter` do `ByteArrayClassLoader` nạp.

Trong ví dụ, ta gọi trực tiếp `define(...)` để định nghĩa đúng byte array thử nghiệm. Nếu chỉ gọi `loadClass(name)` theo cơ chế mặc định, class loader thường hỏi parent trước; parent có thể trả về lớp cũ cùng tên và khiến bài kiểm thử vô tình chạy bytecode chưa biến đổi.

## 4. Chương trình hoàn chỉnh: biến đổi, verify, nạp và gọi method

Tạo `src/RunTransformedClass.java`. Để tập trung vào bước nạp và chạy, ví dụ dùng `ClassTransform.ACCEPT_ALL` làm phép round-trip giữ nguyên các phần tử class file. Trong dự án thực tế, thay biến `transform` bằng phép biến đổi đang cần kiểm thử từ bài trước; phần verify, nạp và assertion vẫn giữ nguyên.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.List;

public class RunTransformedClass {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: RunTransformedClass <class-file>");
            return;
        }

        Path input = Path.of(args[0]);
        ClassFile classFile = ClassFile.of();

        // 1. Parse class file gốc.
        ClassModel original = classFile.parse(input);
        String binaryName = original.thisClass()
                .asInternalName()
                .replace('/', '.');

        // 2. Áp dụng transform cần kiểm thử.
        ClassTransform transform = ClassTransform.ACCEPT_ALL;
        byte[] transformedBytes = classFile.transformClass(original, transform);

        // 3. Verify bytecode mới trước khi nạp.
        List<VerifyError> errors = classFile.verify(transformedBytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Transformed class failed verification: " + errors);
        }

        // 4. Nạp vào class loader mới để tách khỏi lớp cùng tên ở parent.
        ByteArrayClassLoader loader = new ByteArrayClassLoader(
                RunTransformedClass.class.getClassLoader());
        Class<?> transformedClass = loader.define(binaryName, transformedBytes);

        // 5. Tạo instance và gọi method bằng reflection.
        Constructor<?> constructor =
                transformedClass.getConstructor(String.class);
        Object instance = constructor.newInstance("Hello");

        Method greet = transformedClass.getMethod(
                "greet", String.class, int.class);
        Object actual = greet.invoke(instance, "Lan", 2);

        // 6. Assertion kiểm tra hành vi.
        String expected = "Hello, Lan x2";
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
        }

        System.out.println("Class: " + transformedClass.getName());
        System.out.println("Defining loader: "
                + transformedClass.getClassLoader());
        System.out.println("Result: " + actual);
        System.out.println("Transformed class test passed.");
    }

    static final class ByteArrayClassLoader extends ClassLoader {
        ByteArrayClassLoader(ClassLoader parent) {
            super(parent);
        }

        Class<?> define(String binaryName, byte[] classBytes) {
            Class<?> type = defineClass(
                    binaryName, classBytes, 0, classBytes.length);
            resolveClass(type);
            return type;
        }
    }
}
```

Chạy với class file vừa biên dịch:

```bash
java -cp out RunTransformedClass out/demo/Greeter.class
```

Kết quả mong đợi:

```text
Class: demo.Greeter
Defining loader: RunTransformedClass$ByteArrayClassLoader@...
Result: Hello, Lan x2
Transformed class test passed.
```

Phần địa chỉ sau dấu `@` của class loader thay đổi theo lần chạy. Constructor `newInstance()` là lần sử dụng chủ động đầu tiên trong ví dụ và sẽ kích hoạt khởi tạo lớp nếu lớp có static initializer. Việc gọi `defineClass()` hoặc `resolveClass()` tự nó không chạy `<clinit>`.

## 5. Tích hợp vào JUnit hoặc test framework

Trong JUnit, có thể đặt bước biến đổi và nạp trong từng test method, tạo class loader mới cho mỗi lần chạy:

```java
@Test
void transformedGreeterReturnsExpectedText() throws Exception {
    byte[] transformedBytes = transformGreeter();

    var errors = ClassFile.of().verify(transformedBytes);
    assertTrue(errors.isEmpty(), () -> errors.toString());

    var loader = new ByteArrayClassLoader(getClass().getClassLoader());
    Class<?> type = loader.define("demo.Greeter", transformedBytes);

    Object instance = type.getConstructor(String.class)
            .newInstance("Hello");
    Object result = type.getMethod("greet", String.class, int.class)
            .invoke(instance, "Lan", 2);

    assertEquals("Hello, Lan x2", result);
}
```

`transformGreeter()` và `ByteArrayClassLoader` là các helper của test fixture. Ví dụ minh họa cách tổ chức test; cần bổ sung import JUnit và helper thực tế theo framework mà dự án đang dùng.

Một số nguyên tắc khi đưa vào test suite:

- Tạo loader mới cho mỗi lần định nghĩa cùng tên lớp. Một loader không thể định nghĩa lại cùng binary name lần thứ hai; làm vậy gây `LinkageError`.
- Không giữ `Class`, instance, `Method` hoặc loader trong biến static nếu muốn JVM có thể thu hồi lớp sau khi test hoàn tất. Việc class unloading phụ thuộc GC, không xảy ra ngay khi test kết thúc.
- Kiểm tra cả kết quả đúng, exception dự kiến và các trường hợp đầu vào biên. Nếu phép biến đổi thêm instrumentation, kiểm tra số lần instrumentation được gọi và thứ tự side effect.
- Nếu lớp được biến đổi triển khai interface do test harness cung cấp, interface phải được nạp bởi loader cha chung để hai phía chia sẻ cùng một kiểu. Ưu tiên API interface `public` làm ranh giới giao tiếp.

## 6. Khi nào dùng `MethodHandles.Lookup.defineClass`?

Class loader riêng tạo runtime package riêng. Vì thế, dù hai lớp có cùng tên package, lớp do loader con định nghĩa không có package-private access với lớp cùng package do loader cha định nghĩa. Nếu class được biến đổi cần truy cập package-private member hoặc cần nằm trong cùng runtime package với một lớp có sẵn, cân nhắc `MethodHandles.Lookup#defineClass(byte[])`.

```java
import java.lang.invoke.MethodHandles;

// Phải gọi từ mã trong package mục tiêu hoặc dùng lookup có quyền phù hợp.
MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> generated = lookup.defineClass(transformedBytes);
```

`Lookup#defineClass` có các điều kiện:

- Lookup phải có quyền `PACKAGE`.
- Tên package trong class file phải trùng package của lookup class.
- Lớp mới dùng cùng class loader, runtime package và protection domain với lookup class.
- Phương thức không chạy class initializer; `<clinit>` chạy khi lớp được khởi tạo sau đó.

Nếu cần lookup cho một lớp mốc khác, `MethodHandles.privateLookupIn(anchorClass, MethodHandles.lookup())` có thể tạo lookup phù hợp khi quy tắc module cho phép. Module chứa package mục tiêu phải mở package theo yêu cầu truy cập; không nên thêm `opens` rộng nếu không cần thiết.

Chọn cách nạp theo mục tiêu:

| Cách nạp | Khi phù hợp | Giới hạn chính |
| --- | --- | --- |
| Custom `ClassLoader#defineClass` | Muốn cô lập class identity của bản thử nghiệm, định nghĩa nhiều phiên bản cùng tên trong các loader khác nhau | Runtime package tách biệt; không chia sẻ package-private access với parent loader |
| `MethodHandles.Lookup#defineClass` | Lớp mới cần cùng loader/package với lớp mốc và có thể cần package-private access | Cần lookup có quyền `PACKAGE`; class file phải cùng package với lookup class |
| `MethodHandles.Lookup#defineHiddenClass` | Framework tạo implementation phụ trợ không cần được tra cứu bằng binary name thông thường | Cần full-privilege lookup, cùng package; trả về `Lookup` cho hidden class thay vì nạp một lớp thông thường |

Hidden class phù hợp hơn cho runtime-generated implementation như proxy hoặc adapter nội bộ của framework. Với kiểm thử ứng dụng thông thường, custom class loader hoặc một JVM tiến trình riêng thường dễ quan sát và quản lý hơn.

## 7. Chạy trong JVM tiến trình riêng khi cần gần môi trường triển khai

Class loader riêng hữu ích để kiểm tra nhiều biến thể lớp trong cùng JVM. Tuy nhiên, nếu cần xác minh startup, class path/module path, cấu hình hệ thống, native library hoặc tương thích giữa các JDK, hãy ghi byte array vào thư mục đầu ra riêng và chạy test harness bằng một tiến trình JVM khác.

Một cách tổ chức thư mục:

```text
build/
├── classes/              # class file gốc của test harness
└── transformed-test/     # bytecode sau biến đổi
    └── demo/
        └── Greeter.class
```

Ghi byte array bằng `Files.createDirectories(...)` và `Files.write(...)`, sau đó chạy test harness bằng `ProcessBuilder` với JDK và class path/module path cần kiểm tra. Không ghi đè class file trong thư mục build hoặc thư mục triển khai đang được dùng bởi tiến trình khác.

Tiến trình riêng phù hợp khi:

- Cần chạy đúng JDK đích thay vì JDK đang chạy test suite.
- Cần xác minh module descriptor, `exports`, `opens`, service binding hoặc thứ tự class path.
- Muốn cô lập static state, system properties, shutdown hook và native state giữa các lần thử.
- Muốn kiểm tra hành vi khi JVM khởi động, nạp class và thoát tiến trình.

Với class file cần chạy trên JDK thấp hơn, hãy biên dịch và kiểm thử trên đúng JDK đó. Một JDK mới có thể parse được class file mới mà runtime cũ không thể nạp; việc parse thành công trên máy phát triển không chứng minh khả năng tương thích khi triển khai.

## 8. Phân biệt lỗi verify, lỗi load, lỗi link và lỗi chạy

Các lỗi thường xuất hiện ở các giai đoạn khác nhau:

| Giai đoạn | Ví dụ lỗi | Nguyên nhân thường gặp |
| --- | --- | --- |
| Parse/verify | `IllegalArgumentException`, danh sách `VerifyError` | Class file sai định dạng, bytecode hoặc metadata không hợp lệ |
| Define/load | `ClassFormatError`, `UnsupportedClassVersionError`, `NoClassDefFoundError` | Byte array không phải class file hợp lệ, major version quá mới, tên truyền vào không khớp hoặc thiếu dependency |
| Link/access | `VerifyError`, `LinkageError`, `IllegalAccessError`, `NoSuchMethodError` | Stack map, class hierarchy, API hoặc quyền truy cập không tương thích |
| Initialize | `ExceptionInInitializerError` | Static initializer ném exception |
| Invoke | `InvocationTargetException` khi gọi reflection | Method đích ném exception; xem `getCause()` để biết lỗi gốc |

Không gom mọi lỗi thành một thông báo "class file không hợp lệ". Hãy ghi lại tên lớp, JDK, class loader, giai đoạn thất bại và nguyên nhân gốc để khoanh vùng chính xác.

## 9. Những giới hạn và lưu ý bảo mật

- **Class loader không phải sandbox bảo mật.** Class được nạp bằng loader riêng vẫn chạy với quyền của tiến trình JVM và có thể truy cập tài nguyên mà tiến trình có quyền sử dụng. Không chạy bytecode không tin cậy trong cùng JVM chỉ vì đã dùng custom class loader.
- Với bytecode do người dùng hoặc hệ thống bên ngoài cung cấp, hãy chạy trong tiến trình/container riêng với quyền hệ điều hành tối thiểu, giới hạn CPU/bộ nhớ/thời gian, giới hạn filesystem và network phù hợp.
- `ClassFile.verify()` không chứng minh logic an toàn, không kiểm tra mọi side effect và không thay thế kiểm thử chức năng.
- Class loader mới làm thay đổi class identity. Tránh ép kiểu trực tiếp giữa hai phiên bản cùng tên nhưng do loader khác nhau định nghĩa; trao đổi qua interface hoặc DTO được nạp từ loader cha chung.
- Không định nghĩa lớp trong package `java.*`. Với `defineClass`, tên nhị phân truyền vào phải khớp với tên trong class file.
- Nếu lớp cần package-private access với lớp khác, phải đặt chúng trong cùng runtime package (cùng package và defining loader), hoặc dùng `Lookup#defineClass` với quyền thích hợp.
- Đừng nhầm linking với initialization: `resolveClass()` liên kết lớp; constructor hoặc lần sử dụng chủ động đầu tiên mới kích hoạt khởi tạo theo quy tắc JVM.

## 10. Checklist kiểm thử kết quả biến đổi

- [ ] Byte array được tạo bởi transform mong muốn và có kích thước hợp lý.
- [ ] `ClassFile.verify(bytes)` không trả lỗi.
- [ ] Tên nhị phân truyền cho `defineClass` khớp `this_class`.
- [ ] JDK đích hỗ trợ major/minor version của class file.
- [ ] Tất cả dependency có thể được tìm thấy bởi class loader và module layer.
- [ ] Lớp được định nghĩa trong loader phù hợp với yêu cầu về class identity và package access.
- [ ] Constructor/static initializer chạy đúng và không gây side effect ngoài ý muốn.
- [ ] Các method đã biến đổi trả kết quả mong đợi và xử lý exception đúng hợp đồng.
- [ ] Có test cho đường chạy thành công, đầu vào biên, dependency thiếu và lỗi runtime.
- [ ] Bytecode không tin cậy được thực thi trong môi trường tiến trình/container cách ly.

## Tài liệu tham khảo

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): `transformClass`, `verify` và các tùy chọn xử lý class file.
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html): `ACCEPT_ALL` và các phép biến đổi class.
- [ClassLoader — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html): `defineClass`, `loadClass`, `resolveClass` và mô hình delegation.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineClass`, `defineHiddenClass` và điều kiện lookup access.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): API chính thức từ Java 24 để parse, generate và transform class file.
