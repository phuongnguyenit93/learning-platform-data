# Đọc class file

## Xử lý dữ liệu đầu vào sai hoặc phiên bản không hỗ trợ

Khi đọc một file `.class`, cần phân biệt ít nhất ba tình huống: dữ liệu không đúng cấu trúc class file, class file dùng phiên bản mà runtime hiện tại không hỗ trợ, và bytecode có lỗi kiểm tra verifier. Các tình huống này xuất hiện ở những bước khác nhau và không dùng chung một loại exception.

Trên JDK 24 trở lên, nên dùng **Class-File API công khai** trong `java.lang.classfile`. API đã ổn định từ Java 24 theo [JEP 484](https://openjdk.org/jeps/484), vì vậy dùng được trên JDK 24–27 mà không bật preview. Java 23 chỉ là lần preview thứ hai của API này ([JEP 466](https://openjdk.org/jeps/466)); không dùng các chữ ký preview cũ cho mã hiện tại.

### Phân biệt lỗi đọc, lỗi định dạng và lỗi nạp class

| Tình huống | Khi dùng Class-File API | Khi JVM nạp class |
|---|---|---|
| File không đọc được, không có quyền hoặc đường dẫn sai | `IOException` từ thao tác file hoặc `parse(Path)` | Chưa đến bước nạp class. |
| Header sai, file bị cắt, constant pool/attribute không hợp lệ | `ClassFile.parse(...)` ném `IllegalArgumentException`; do parse lazy, accessor của `ClassModel` cũng có thể ném lỗi này | Thường là `ClassFormatError`. |
| Major/minor version không được runtime hỗ trợ | `ClassFile.parse(...)` ném `IllegalArgumentException`; cần đọc header để phân loại nguyên nhân cụ thể | `UnsupportedClassVersionError`, là lớp con của `ClassFormatError`. |
| Bytecode vi phạm quy tắc kiểm tra kiểu hoặc cấu trúc lệnh | `ClassFile.verify(...)` trả về danh sách `VerifyError` tìm được | JVM ném `VerifyError` khi xác minh class. |
| Thiếu dependency hoặc tham chiếu không thể liên kết | Không phải lỗi đọc cấu trúc đơn thuần; có thể cần phân tích constant pool và dependency | Có thể phát sinh lỗi liên kết như `NoClassDefFoundError` hoặc các `LinkageError` khác. |

Điểm quan trọng: **Class-File API không ném `ClassFormatError` hay `UnsupportedClassVersionError` để báo lỗi từ `parse`**. Hai loại error đó thuộc đường nạp class của JVM. Với API đọc file, exception được công bố cho dữ liệu sai định dạng hoặc version không hỗ trợ là `IllegalArgumentException`.

### Nhận diện header và class-file version

Theo JVMS §4.1, phần đầu của một class file có cấu trúc:

| Offset | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 4 byte | `magic` | Luôn là `0xCAFEBABE`, nhận diện class file. |
| 4 | 2 byte | `minor_version` | Phiên bản phụ. |
| 6 | 2 byte | `major_version` | Phiên bản chính. |
| 8 | 2 byte | `constant_pool_count` | Số lượng mục constant pool cộng một. |

Các trường nhiều byte được lưu theo thứ tự big-endian. Vì vậy, khi đọc header thủ công bằng `ByteBuffer`, phải đặt `ByteOrder.BIG_ENDIAN` và dùng chuyển đổi unsigned cho hai trường `u2`.

Major version thường gặp:

| Java | Major version |
|---|---:|
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Java 27 hỗ trợ major version từ 45 đến 71. Không nên viết cứng `71` làm giới hạn cho mọi runtime. Dùng `ClassFile.latestMajorVersion()` để lấy major version mới nhất mà runtime đang chạy hỗ trợ; `ClassFile.latestMinorVersion()` trả về minor version thông thường mới nhất. API cũng cung cấp `ClassFile.MAGIC_NUMBER`, `ClassFile.JAVA_27_VERSION` và `ClassFile.PREVIEW_MINOR_VERSION`.

Với class file từ Java 12 trở lên (major từ 56), `minor_version` hợp lệ là `0` hoặc `65535`:

- `0`: class file thông thường.
- `65535`: class file phụ thuộc preview features của đúng bản Java có major version tương ứng.

Ví dụ, class file `71.65535` phụ thuộc preview features của Java 27. JVM chỉ được nạp file này trên Java 27 khi preview được bật. Class file preview của bản cũ hơn, chẳng hạn `67.65535` từ Java 23, không thể nạp trên Java 27 kể cả khi bật `--enable-preview`, vì preview được gắn với đúng release. Đây là quy tắc của JVM; việc Class-File API có đọc được hay không còn phụ thuộc version mà parser hiện tại hỗ trợ.

### Dùng Class-File API để parse an toàn

`ClassFile.of()` tạo context đọc class file. `parse(byte[])` đọc từ mảng byte; `parse(Path)` đọc trực tiếp từ đường dẫn và khai báo `IOException` cho lỗi I/O. Cả hai có thể ném `IllegalArgumentException` nếu file sai định dạng hoặc version không được runtime hỗ trợ.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClass {
    public static void main(String[] args) throws Exception {
        Path path = Path.of(args[0]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(path);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Version: "
            + model.majorVersion() + "." + model.minorVersion());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

Tên lớp trong `ClassEntry.asInternalName()` dùng dấu `/` để phân cách package, ví dụ `java/lang/String`. Đây là binary name ở dạng nội bộ của class file, không phải dạng tên Java có dấu chấm.

### Parse có tính lazy: bắt lỗi quanh cả quá trình truy cập

Class-File API không nhất thiết giải mã toàn bộ nội dung ngay trong lời gọi `parse`. Các phần như constant pool entry, attribute và instruction có thể được đọc khi ứng dụng truy cập chúng. Vì vậy, đoạn code chỉ bắt `IllegalArgumentException` quanh `parse` có thể bỏ sót lỗi xuất hiện ở `model.methods()`, `method.methodName()` hoặc lúc đọc bytecode.

Hãy đặt cả thao tác parse và phần duyệt model trong cùng vùng xử lý lỗi:

```java
try {
    ClassModel model = ClassFile.of().parse(bytes);

    String className = model.thisClass().asInternalName();
    for (var method : model.methods()) {
        String methodName = method.methodName().stringValue();
        System.out.println(className + "#" + methodName);
    }
} catch (IllegalArgumentException ex) {
    System.err.println("Class file sai định dạng hoặc version không được hỗ trợ: "
        + ex.getMessage());
}
```

Tài liệu API cũng lưu ý rằng lỗi parse lazy có thể xuất hiện ở bất kỳ accessor nào trong cây model. Ví dụ, lấy được một instruction object chưa đảm bảo operand của instruction đó hợp lệ; lỗi constant pool index có thể chỉ xuất hiện khi gọi accessor lấy operand.

### Kiểm tra dữ liệu trước khi parse

Nếu class file đến từ upload, artifact bên ngoài hoặc nguồn không tin cậy, nên kiểm tra kích thước và header trước khi parse. `Files.readAllBytes()` có thể cấp phát bộ nhớ theo kích thước file; một file quá lớn có thể gây áp lực bộ nhớ trước khi parser kịp báo lỗi. Ví dụ dưới đây giới hạn số byte đọc vào bộ nhớ, kiểm tra header và dùng API version động.

```java
import java.io.IOException;
import java.io.InputStream;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

record ClassHeader(int major, int minor) { }

record ClassSummary(
    String name,
    int major,
    int minor,
    List<String> methods
) { }

public class SafeClassReader {
    // Giới hạn của ứng dụng; chọn theo loại artifact thực tế.
    private static final int MAX_CLASS_BYTES = 16 * 1024 * 1024;

    static byte[] readBounded(Path path) throws IOException {
        try (InputStream in = Files.newInputStream(path)) {
            byte[] bytes = in.readNBytes(MAX_CLASS_BYTES + 1);
            if (bytes.length > MAX_CLASS_BYTES) {
                throw new IOException("Class file vượt giới hạn kích thước");
            }
            return bytes;
        }
    }

    static ClassHeader readHeader(byte[] bytes) throws IOException {
        // Header cố định gồm magic, minor, major và constant_pool_count.
        if (bytes.length < 10) {
            throw new IOException("Class file bị cắt trước khi hoàn tất header");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
        int magic = buffer.getInt();
        if (magic != ClassFile.MAGIC_NUMBER) {
            throw new IOException("Magic number không phải 0xCAFEBABE");
        }

        int minor = Short.toUnsignedInt(buffer.getShort());
        int major = Short.toUnsignedInt(buffer.getShort());
        return new ClassHeader(major, minor);
    }

    static void checkVersion(ClassHeader header) throws IOException {
        int major = header.major();
        int minor = header.minor();
        int latestMajor = ClassFile.latestMajorVersion();

        if (major < ClassFile.JAVA_1_VERSION) {
            throw new IOException("Major version không hợp lệ: " + major);
        }
        if (major > latestMajor) {
            throw new IOException("Class file cần JDK mới hơn: major=" + major
                + ", runtime hỗ trợ đến " + latestMajor);
        }

        // Từ Java 12 (major 56), minor chỉ có thể là 0 hoặc 65535.
        if (major >= ClassFile.JAVA_12_VERSION
                && minor != 0
                && minor != ClassFile.PREVIEW_MINOR_VERSION) {
            throw new IOException("Minor version không hợp lệ: " + minor);
        }

        if (major >= ClassFile.JAVA_12_VERSION
                && minor == ClassFile.PREVIEW_MINOR_VERSION
                && major < latestMajor) {
            System.err.println("Cảnh báo: class file dùng preview của release cũ; "
                + "JVM hiện tại không thể nạp nó.");
        }
    }

    static ClassSummary inspect(Path path) throws IOException {
        byte[] bytes = readBounded(path);
        ClassHeader header = readHeader(bytes);
        checkVersion(header);

        try {
            ClassFile classFile = ClassFile.of();
            ClassModel model = classFile.parse(bytes);

            String name = model.thisClass().asInternalName().replace('/', '.');
            List<String> methods = model.methods().stream()
                .map(method -> method.methodName().stringValue())
                .toList();

            return new ClassSummary(name, header.major(), header.minor(), methods);
        } catch (IllegalArgumentException ex) {
            throw new IOException(
                "Không parse được class file: dữ liệu có thể bị hỏng "
                    + "hoặc version không được parser hỗ trợ",
                ex
            );
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: SafeClassReader <file.class>");
            return;
        }

        try {
            ClassSummary summary = inspect(Path.of(args[0]));
            System.out.println("Class: " + summary.name());
            System.out.println("Version: " + summary.major() + "." + summary.minor());
            summary.methods().forEach(name -> System.out.println("Method: " + name));
        } catch (IOException ex) {
            System.err.println("Không đọc được class file: " + ex.getMessage());
        }
    }
}
```

Giới hạn 16 MiB trong ví dụ là chính sách của ứng dụng, không phải giới hạn của JVMS. Hãy điều chỉnh theo kích thước artifact hợp lệ trong hệ thống. Nếu cần xử lý file rất lớn hoặc luồng dữ liệu từ mạng, dùng cơ chế đọc có giới hạn tương đương thay vì tải không kiểm soát toàn bộ dữ liệu vào heap.

`checkVersion` chỉ kiểm tra header cơ bản. Nó không thay thế parser: constant pool, attribute, descriptor và bytecode vẫn cần được Class-File API kiểm tra. `ClassFile.latestMajorVersion()` thay đổi theo runtime; trên JDK 27, giá trị là `71`. Không nên dùng một hằng số cố định làm ngưỡng cho chương trình chạy trên nhiều JDK.

### Phân loại preview class file

`ClassFile.PREVIEW_MINOR_VERSION` có giá trị `65535`. Khi major từ 56 trở lên, minor `65535` đánh dấu class file phụ thuộc preview của release tương ứng.

| Header | Ý nghĩa trên JDK 27 | Có thể nạp bằng JDK 27? |
|---|---|---|
| `67.0` | Class file thông thường từ Java 23 | Có, nếu cấu trúc và bytecode hợp lệ. |
| `67.65535` | Class file dùng preview Java 23 | Không, kể cả bật preview trên JDK 27. |
| `71.0` | Class file thông thường Java 27 | Có, nếu cấu trúc và bytecode hợp lệ. |
| `71.65535` | Class file phụ thuộc preview Java 27 | Chỉ khi chạy đúng JDK 27 và bật preview. |
| `72.0` | Class file của release mới hơn JDK 27 | Không được JDK 27 hỗ trợ; cần runtime mới hơn. |

`ClassFile.latestMinorVersion()` không trả về `65535`, kể cả khi preview được bật. Đây là minor đặc biệt cho preview, không phải minor thông thường mới nhất. Với ứng dụng hỗ trợ nhiều JDK, hãy dùng `latestMajorVersion()` và `latestMinorVersion()` để kiểm tra runtime hiện tại, đồng thời xử lý riêng `PREVIEW_MINOR_VERSION`.

### Kiểm tra bytecode sau khi parse

Parse thành công có nghĩa là API có thể tạo model từ cấu trúc class file. Điều đó không đồng nghĩa mọi bytecode đều vượt qua kiểm tra verifier. Có thể dùng `ClassFile.verify(...)` để lấy các lỗi xác minh:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

// bytes được lấy bằng hàm readBounded(...) ở ví dụ trước.
List<VerifyError> errors = ClassFile.of().verify(bytes);

if (errors.isEmpty()) {
    System.out.println("Không phát hiện lỗi verifier");
} else {
    errors.forEach(error -> System.err.println(error.getMessage()));
}
```

`verify` trả về danh sách `VerifyError`; danh sách rỗng nghĩa là không phát hiện lỗi verifier. Nếu đầu vào sai định dạng hoặc version không được hỗ trợ, thao tác vẫn có thể ném `IllegalArgumentException`. Với file không tin cậy, hãy áp dụng giới hạn kích thước và kiểm tra header trước khi gọi `verify` như khi parse.

Format checking và bytecode verification là hai bước khác nhau trong JVMS. Format checking kiểm tra cấu trúc như độ dài attribute, constant pool index, file bị cắt hoặc có byte thừa ở cuối. Verification kiểm tra thêm các ràng buộc của bytecode, ví dụ loại dữ liệu trên operand stack, kiểu của biến cục bộ và đích nhảy. Đọc được tên method không chứng minh code của method đó an toàn hoặc có thể chạy thành công.

### Khi JVM nạp class, exception khác với parser API

Nếu ứng dụng thực sự định nghĩa hoặc nạp class, JVM có các lỗi liên kết riêng:

```java
try {
    // Ví dụ minh họa đường nạp class; không dùng để phân tích file không tin cậy.
    Class<?> type = Class.forName("example.Plugin", false,
        Thread.currentThread().getContextClassLoader());
} catch (UnsupportedClassVersionError ex) {
    System.err.println("Class file được biên dịch cho JDK không tương thích");
} catch (ClassFormatError ex) {
    System.err.println("Class file sai định dạng");
} catch (VerifyError ex) {
    System.err.println("Bytecode không vượt qua verifier");
} catch (LinkageError ex) {
    System.err.println("Lỗi liên kết class: " + ex);
} catch (ClassNotFoundException ex) {
    System.err.println("Không tìm thấy class: " + ex.getMessage());
}
```

`UnsupportedClassVersionError` là lớp con của `ClassFormatError`, vì vậy phải bắt nó trước `ClassFormatError` nếu cần thông báo riêng. `VerifyError` và các lỗi liên kết khác xảy ra ở các bước sau của quá trình nạp/link class. Đoạn code trên chỉ minh họa việc phân loại lỗi của JVM; để kiểm tra artifact đầu vào, hãy dùng Class-File API mà không nạp hoặc khởi tạo class.

### Dùng `javap` để chẩn đoán nhanh

Khi cần xem nhanh thông tin file từ command line, `javap` là công cụ đi kèm JDK:

```bash
javap -verbose Example.class
```

Trong output, tìm `minor version`, `major version`, `Constant pool`, `this_class`, `super_class`, `interfaces`, `fields`, `methods` và các attribute. Với JDK 27, `major version: 71` tương ứng Java 27. Nếu `javap` báo class file version mới hơn tool đang chạy, hãy dùng `javap` từ JDK phù hợp để đọc file.

`javap` phù hợp cho kiểm tra thủ công và debug. Class-File API phù hợp khi cần tích hợp việc đọc, phân tích hoặc biến đổi class file vào chương trình Java. Không cần tự viết parser byte-by-byte cho toàn bộ constant pool và attribute khi API chuẩn đã hỗ trợ các cấu trúc này.

### Lịch sử và trạng thái API

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | Class-File API preview lần đầu. |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần thứ hai; API tiếp tục được điều chỉnh. |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | API được hoàn tất và trở thành API ổn định. |
| Java 25–27 | Java SE API | `java.lang.classfile` tiếp tục là API công khai, ổn định; không cần `--enable-preview`. |

Vì API đã ổn định từ Java 24, mã mới nên dùng `java.lang.classfile` trên JDK 24 trở lên. Nếu ứng dụng bắt buộc chạy trên JDK 23, phiên bản API ở JDK 23 vẫn là preview và có chữ ký khác; cần tách riêng implementation theo phiên bản thay vì lấy ví dụ hiện tại rồi bật preview một cách máy móc.

### Biên dịch và chạy

Ví dụ `SafeClassReader.java` dùng Class-File API ổn định từ Java 24:

```bash
javac --release 24 SafeClassReader.java
java SafeClassReader path/to/Example.class
```

Trên JDK 27, thay `24` bằng `27`. Không cần `--enable-preview`; `java.lang.classfile` thuộc module `java.base`.

### Quy trình xử lý lỗi đề xuất

1. Giới hạn kích thước đầu vào trước khi đọc vào bộ nhớ; xử lý `IOException` riêng.
2. Kiểm tra file đủ header, magic number đúng và đọc major/minor theo big-endian.
3. So sánh major với `ClassFile.latestMajorVersion()`; nhận diện riêng minor `65535` để giải thích preview và quy tắc gắn với release.
4. Gọi `ClassFile.of().parse(...)`; xử lý `IllegalArgumentException` cho cấu trúc sai hoặc version không được parser hiện tại hỗ trợ.
5. Giữ phần truy cập `ClassModel`, constant pool, attribute và instruction trong cùng phạm vi xử lý lỗi vì parse là lazy.
6. Nếu cần kiểm tra bytecode, gọi `ClassFile.verify(...)` và xử lý danh sách `VerifyError` riêng với lỗi parse.
7. Chỉ nạp class khi hệ thống thực sự cần thực thi và đã có chính sách tin cậy, kiểm soát class loader và dependency phù hợp.

### Tài liệu tham khảo chính thức

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [ClassFileVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html)
- [ClassFileFormatVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileFormatVersion.html)
- [ClassFormatError — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassFormatError.html)
- [UnsupportedClassVersionError — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/UnsupportedClassVersionError.html)
- [JVMS Java SE 27, Chapter 4: The Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
- [JVMS Java SE 27, Chapter 5: Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html)
- [JEP 484: Class-File API](https://openjdk.org/jeps/484)
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457)
