# Cấu trúc class file, phiên bản major/minor và khả năng tương thích

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vai trò của class file trong quá trình JVM nạp và thực thi một lớp Java.
- Đọc được cấu trúc nhị phân cấp cao của một file `.class`, nhận biết constant pool, thông tin lớp, field, method và attribute.
- Xác định phiên bản class file từ hai trường `major_version` và `minor_version`.
- Giải thích vì sao một class file chạy được trên JVM này nhưng không chạy được trên JVM khác.
- Chọn cấu hình biên dịch phù hợp và chẩn đoán lỗi `UnsupportedClassVersionError` cùng những lỗi tương thích thường gặp.

## 1. Class file nằm ở đâu trong vòng đời JVM?

Class file là định dạng nhị phân chuẩn mô tả một lớp hoặc interface trên nền tảng Java. Trình biên dịch `javac` thường tạo file `.class` từ mã nguồn `.java`, nhưng định dạng này không phụ thuộc riêng vào Java: Kotlin, Scala, Groovy và các công cụ sinh bytecode cũng có thể tạo class file để JVM nạp.

Class file chứa thông tin mà JVM cần để định nghĩa lớp: tên lớp, lớp cha, interface được triển khai, field, method, bytecode và các metadata đi kèm. Nó không phải bản sao của mã nguồn. Tên biến cục bộ hoặc comment có thể không còn trong file nếu trình biên dịch không phát sinh metadata tương ứng.

Một luồng xử lý điển hình như sau:

```mermaid
flowchart TD
    A[Source code hoặc bytecode generator] --> B[Class file .class]
    B --> C[Class loader tìm và đọc bytes]
    C --> D[JVM kiểm tra định dạng và phiên bản]
    D --> E[Linking: verify, prepare, resolve]
    E --> F[Initialization]
    F --> G[Interpreter thực thi bytecode]
    G --> H[JIT biên dịch method nóng]
    H --> I[Native machine code]
```

Class loader có thể lấy byte của lớp từ thư mục, JAR, module, mạng hoặc nguồn do ứng dụng tự định nghĩa. Khi JVM định nghĩa lớp, nó kiểm tra cấu trúc và phiên bản class file, sau đó thực hiện các bước linking và initialization theo quy tắc của JVM. Bytecode trong method có thể được interpreter thực thi; những method đủ nóng có thể được JIT biên dịch thành mã máy.

Vì vậy, class file là đầu vào quan trọng của runtime. Nếu file có định dạng không hợp lệ hoặc phiên bản vượt quá khả năng của JVM, lớp có thể bị từ chối trước khi ứng dụng thực thi được method. Nếu file được chấp nhận, verifier tiếp tục kiểm tra tính hợp lệ của bytecode và các tham chiếu được liên kết trong quá trình chạy.

Class file cũng cần được phân biệt với dữ liệu runtime. File `.class` là biểu diễn lưu trữ; sau khi nạp, JVM tạo các cấu trúc runtime tương ứng. Trong HotSpot, metadata lớp thường được quản lý trong Metaspace; mỗi lần gọi method, JVM tạo frame trên stack của thread; interpreter và JIT sử dụng bytecode làm cơ sở thực thi. Heap, GC và trạng thái thread là các phần khác của runtime, không phải những vùng dữ liệu được đóng gói nguyên trạng trong file `.class`.

## 2. Cấu trúc nhị phân tổng thể

Class file có cấu trúc được quy định trong Java Virtual Machine Specification (JVMS), mục *The class File Format*. Các trường được lưu theo thứ tự big-endian: byte có trọng số cao xuất hiện trước.

Một số kiểu dữ liệu cơ bản thường gặp:

| Kiểu | Kích thước | Ý nghĩa |
|---|---:|---|
| `u1` | 1 byte | Số nguyên không dấu 8 bit |
| `u2` | 2 byte | Số nguyên không dấu 16 bit |
| `u4` | 4 byte | Số nguyên không dấu 32 bit |
| `u8` | 8 byte | Số nguyên không dấu 64 bit, dùng trong một số cấu trúc |

Các trường `u2` và `u4` không được đọc như chuỗi chữ số thập phân trong file. Chúng là các giá trị nhị phân; ví dụ hai byte `00 3D` biểu diễn số hex `0x003D`, tức số thập phân `61`.

Ở mức khái quát, một class file có thứ tự thành phần như sau:

| Thứ tự | Trường | Vai trò |
|---:|---|---|
| 1 | `magic` | Nhận diện file class bằng hằng số `0xCAFEBABE` |
| 2 | `minor_version` | Phiên bản phụ của định dạng class file |
| 3 | `major_version` | Phiên bản chính của định dạng class file |
| 4 | `constant_pool_count` | Số lượng vị trí trong constant pool, tính cả vị trí 0 được dành riêng |
| 5 | `constant_pool[]` | Chuỗi, tên lớp, descriptor, literal và các symbolic reference |
| 6 | `access_flags` | Các cờ mô tả quyền truy cập và đặc tính của lớp |
| 7 | `this_class` | Chỉ mục constant pool xác định lớp hiện tại |
| 8 | `super_class` | Chỉ mục constant pool xác định lớp cha |
| 9 | `interfaces_count`, `interfaces[]` | Số lượng và danh sách interface |
| 10 | `fields_count`, `fields[]` | Số lượng và mô tả các field |
| 11 | `methods_count`, `methods[]` | Số lượng và mô tả các method hoặc constructor |
| 12 | `attributes_count`, `attributes[]` | Metadata ở cấp lớp |

Các mảng có số lượng phần tử được xác định bởi trường `*_count` đứng trước. Cấu trúc thực tế có nhiều trường lồng nhau, nhưng thứ tự trên là bản đồ hữu ích khi đọc một file class.

### 2.1. Magic number và header

Bốn byte đầu tiên luôn là:

```text
CA FE BA BE
```

Giá trị này được gọi là *magic number*. Nếu bốn byte đầu không khớp, dữ liệu không có header class file hợp lệ. Sau `magic` là `minor_version` và `major_version`, mỗi trường dài hai byte.

Ví dụ header của một class file Java 17 thông thường:

```text
CA FE BA BE 00 00 00 3D
| magic    | minor | major |
```

Giải mã:

- `CA FE BA BE`: magic number.
- `00 00`: `minor_version = 0`.
- `00 3D`: `major_version = 61`.

Chỉ tám byte đầu đã cho biết đây là class file và phiên bản định dạng của nó. Chúng chưa đủ để kết luận class file có bytecode hợp lệ hay có thể chạy trong một ứng dụng cụ thể.

### 2.2. Constant pool

Constant pool là bảng các hằng và symbolic reference mà phần còn lại của class file sử dụng. Thay vì lặp lại tên lớp, tên method, descriptor hoặc chuỗi ký tự ở nhiều nơi, class file lưu chúng trong constant pool rồi tham chiếu bằng chỉ mục.

Một số loại entry thường gặp:

| Entry | Tag | Nội dung tiêu biểu |
|---|---:|---|
| `CONSTANT_Utf8` | 1 | Chuỗi được mã hóa theo modified UTF-8, thường dùng cho tên và descriptor |
| `CONSTANT_Integer` | 3 | Hằng số nguyên 32 bit |
| `CONSTANT_Float` | 4 | Hằng số dấu phẩy động 32 bit |
| `CONSTANT_Long` | 5 | Hằng số nguyên 64 bit |
| `CONSTANT_Double` | 6 | Hằng số dấu phẩy động 64 bit |
| `CONSTANT_Class` | 7 | Tham chiếu đến tên lớp hoặc interface |
| `CONSTANT_String` | 8 | Tham chiếu đến entry chứa chuỗi |
| `CONSTANT_Fieldref` | 9 | Tham chiếu symbolic đến field |
| `CONSTANT_Methodref` | 10 | Tham chiếu symbolic đến method của class |
| `CONSTANT_InterfaceMethodref` | 11 | Tham chiếu symbolic đến method của interface |
| `CONSTANT_NameAndType` | 12 | Ghép tên thành viên với descriptor |
| `CONSTANT_MethodHandle` | 15 | Mô tả method handle |
| `CONSTANT_MethodType` | 16 | Mô tả method type |
| `CONSTANT_Dynamic` | 17 | Hằng được liên kết động |
| `CONSTANT_InvokeDynamic` | 18 | Call site được liên kết động, thường liên quan đến lambda hoặc method reference |
| `CONSTANT_Module` | 19 | Tên module |
| `CONSTANT_Package` | 20 | Tên package |

Không phải mọi class file đều chứa tất cả các loại entry. Loại entry được nhận diện bằng `tag`; phần dữ liệu tiếp theo phụ thuộc vào tag đó. Một entry có thể tham chiếu đến entry khác, vì vậy cần đọc đúng cấu trúc thay vì coi constant pool là một danh sách chuỗi đơn giản.

Chỉ mục constant pool bắt đầu từ 1. Vị trí 0 được dành riêng và không đại diện cho entry hợp lệ. `constant_pool_count` là số vị trí của bảng, nên chỉ mục hợp lệ thông thường nằm trong khoảng từ 1 đến `constant_pool_count - 1`. `CONSTANT_Long` và `CONSTANT_Double` chiếm hai vị trí liên tiếp; vị trí thứ hai không thể được dùng như một entry độc lập. Quy tắc này thường gây nhầm lẫn khi tự viết công cụ phân tích class file.

Ví dụ về tên lớp và descriptor:

```text
java/lang/String       tên lớp ở dạng internal name
Ljava/lang/String;     descriptor của kiểu String
I                      descriptor của int
(I)Ljava/lang/String;  method nhận int và trả về String
()V                    method không nhận tham số và trả về void
```

Trong class file, tên lớp thường dùng dấu `/` để phân tách package. Descriptor mô tả kiểu dữ liệu ở mức JVM; nó không giống hoàn toàn cách khai báo trong mã nguồn Java.

### 2.3. Thông tin lớp và interface

Sau constant pool là `access_flags`, `this_class` và `super_class`.

- `access_flags` mô tả những đặc tính như `public`, `final`, `abstract`, `interface`, `annotation`, `enum` hoặc `module`.
- `this_class` trỏ đến entry `CONSTANT_Class` mô tả lớp hiện tại.
- `super_class` trỏ đến lớp cha. `java.lang.Object` là trường hợp đặc biệt không có lớp cha và dùng giá trị 0.
- `interfaces[]` chứa các chỉ mục đến những interface mà lớp triển khai.

Các trường này cho phép JVM xác định quan hệ kế thừa và kiểu của lớp mà không cần đọc lại mã nguồn. Khi nạp một lớp, JVM sử dụng thông tin này trong quá trình kiểm tra, liên kết và phân giải kiểu.

### 2.4. Field và method

Mỗi phần tử trong `fields[]` mô tả một field; mỗi phần tử trong `methods[]` mô tả một method hoặc constructor. Cả hai đều có dạng tổng quát gồm:

- `access_flags`: cờ như `private`, `protected`, `public`, `static`, `final`, `volatile`, `transient`, `synchronized`, `native` hoặc `abstract`, tùy loại thành viên.
- `name_index`: chỉ mục đến tên thành viên trong constant pool.
- `descriptor_index`: chỉ mục đến descriptor kiểu của field hoặc chữ ký tham số và kiểu trả về của method.
- `attributes_count` và `attributes[]`: các attribute mô tả bổ sung.

Ví dụ, field `private int count;` có descriptor `I`. Method `String find(int id)` có descriptor `(I)Ljava/lang/String;`. Constructor thường có tên đặc biệt `<init>`; static initializer của lớp có tên `<clinit>`.

### 2.5. Attribute và bytecode trong `Code`

Attribute là cơ chế mở rộng để gắn metadata vào class file. Mỗi attribute có tên được tham chiếu qua constant pool, độ dài dữ liệu và phần nội dung riêng. Attribute có thể xuất hiện ở cấp lớp, field, method hoặc bên trong một attribute khác.

Một số attribute quan trọng:

| Attribute | Vị trí thường gặp | Mục đích |
|---|---|---|
| `Code` | Method | Chứa bytecode và thông tin thực thi của method |
| `StackMapTable` | Bên trong `Code` | Cung cấp stack map frame hỗ trợ bytecode verification |
| `Exceptions` | Method | Liệt kê các checked exception được khai báo |
| `LineNumberTable` | Bên trong `Code` | Ánh xạ vị trí bytecode với số dòng nguồn để debug |
| `LocalVariableTable` | Bên trong `Code` | Metadata về biến cục bộ, nếu được phát sinh |
| `SourceFile` | Class | Tên file nguồn gốc, nếu có |
| `Signature` | Class, field hoặc method | Thông tin generic signature |
| `RuntimeVisibleAnnotations` | Nhiều vị trí | Annotation cần có mặt ở runtime |
| `BootstrapMethods` | Class | Thông tin bootstrap cho dynamic call site hoặc dynamic constant |
| `NestHost`, `NestMembers` | Class | Thông tin về nestmate access |
| `Record` | Class | Mô tả thành phần của record |
| `PermittedSubclasses` | Class | Danh sách lớp con được phép của sealed class |

Attribute `Code` là phần gắn trực tiếp class file với việc thực thi method. Cấu trúc của nó có các thành phần chính:

- `max_stack`: độ sâu tối đa của operand stack mà method cần.
- `max_locals`: số vị trí local variable cần cho frame của method, bao gồm vị trí dành cho tham số theo quy tắc JVM.
- `code_length` và `code[]`: độ dài và dãy bytecode instruction.
- `exception_table`: các vùng bắt exception và handler tương ứng.
- `attributes[]`: metadata bổ sung, chẳng hạn `StackMapTable` và bảng phục vụ debug.

Method có cờ `abstract` hoặc `native` không có bytecode `Code` theo cách của một method thông thường. Các method có phần thân được biên dịch thường có `Code` attribute.

Khi thực thi, JVM tạo frame cho lời gọi method. Operand stack và vùng local variable của frame tuân theo giới hạn được mô tả trong `Code`. Verifier kiểm tra các thao tác trên stack, kiểu dữ liệu và luồng điều khiển; sau đó interpreter hoặc JIT có thể thực thi phần bytecode đã được chấp nhận.

### 2.6. Attribute có thể thay đổi theo phiên bản

Khi Java bổ sung tính năng ngôn ngữ hoặc runtime, class file có thể có thêm loại constant pool entry, cờ hoặc attribute. Ví dụ, `BootstrapMethods` hỗ trợ cơ chế liên kết động; `NestHost` và `NestMembers` hỗ trợ truy cập giữa các nestmate; `Record` mô tả record; `PermittedSubclasses` mô tả sealed class; `Module` mô tả module.

Điều này giải thích vì sao chỉ sửa hai byte major version không thể biến một class file mới thành class file cũ tương thích. Một file mới có thể chứa tag, attribute, cờ hoặc bytecode mà JVM cũ không hiểu. Phiên bản là cam kết về toàn bộ định dạng và tính năng được sử dụng, không phải một nhãn có thể thay tùy ý.

## 3. Major version và minor version

`major_version` và `minor_version` là hai trường riêng biệt trong header. Cả hai đều là số nguyên không dấu 16 bit.

- **Major version** xác định phiên bản chính của định dạng class file và thường tăng theo từng bản phát hành Java.
- **Minor version** biểu diễn phiên bản phụ. Với class file Java thông thường của các bản phát hành hiện đại, giá trị thường là `0`.

Bảng dưới đây liệt kê các giá trị thường cần nhận biết khi làm việc với những phiên bản Java phổ biến:

| Java release | Major version |
|---:|---:|
| Java 5 | 49 |
| Java 6 | 50 |
| Java 7 | 51 |
| Java 8 | 52 |
| Java 9 | 53 |
| Java 10 | 54 |
| Java 11 | 55 |
| Java 12 | 56 |
| Java 13 | 57 |
| Java 14 | 58 |
| Java 15 | 59 |
| Java 16 | 60 |
| Java 17 | 61 |
| Java 18 | 62 |
| Java 19 | 63 |
| Java 20 | 64 |
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Với Java 5 trở đi, có thể ghi nhớ quy luật `major version = số phiên bản Java + 44`. Ví dụ Java 17 có major version 61, còn Java 21 có major version 65. Đây là cách tra nhanh; khi phân tích file thật, hãy xác nhận bằng công cụ thay vì chỉ suy luận từ tên thư mục hoặc tên dependency.

### 3.1. Minor version và preview feature

Từ Java 12, giá trị `minor_version = 65535` (`0xFFFF`) được dùng để đánh dấu class file phụ thuộc vào preview feature của đúng bản phát hành Java đó. Ví dụ, class file preview của Java 17 có cặp phiên bản `61.65535`, trong khi class file Java 17 thông thường có `61.0`.

Để chạy class file dùng preview feature, cần bật preview ở runtime bằng `--enable-preview` và dùng đúng bản phát hành Java tương ứng. Preview class file của một release không thể được xem như class file thông thường để chạy tùy ý trên release khác. Khi biên dịch mã dùng preview feature, cần bật preview ở compiler; khi chạy, cũng cần bật preview ở JVM.

Ví dụ header class file Java 17 dùng preview feature:

```text
CA FE BA BE FF FF 00 3D
| magic    | minor | major |
```

`FF FF` là 65535; `00 3D` vẫn là 61. Giá trị minor này không có nghĩa class file được biên dịch cho một phiên bản Java tương lai. Nó biểu thị ràng buộc preview của chính release được ghi ở major version.

## 4. JVM kiểm tra phiên bản và khả năng tương thích

JVM cần hiểu định dạng class file trước khi có thể định nghĩa lớp. Một runtime cũ thường không hỗ trợ major version được phát hành sau nó. Khi ứng dụng nạp class file có phiên bản vượt quá phạm vi hỗ trợ, JVM có thể ném `UnsupportedClassVersionError`.

Ví dụ thường gặp:

- Ứng dụng hoặc thư viện được biên dịch với JDK 21, tạo class file major 65.
- Môi trường triển khai lại chạy bằng Java 17, hỗ trợ class file đến major 61.
- Khi JVM nạp lớp đó, nó từ chối vì class file mới hơn định dạng mà runtime hỗ trợ.

Thông báo lỗi thường cho biết phiên bản class file được tìm thấy và phiên bản tối đa runtime nhận biết. Hãy đọc hai con số này để xác định hướng xử lý: nâng runtime lên phiên bản phù hợp hoặc biên dịch lại ứng dụng và các dependency cho target thấp hơn.

Một runtime mới hơn thường có thể chạy class file cũ hơn, miễn là file hợp lệ và các API, dependency cùng hành vi runtime mà ứng dụng cần vẫn tồn tại. Tuy nhiên, “class file version được hỗ trợ” chỉ là một điều kiện. Nó không bảo đảm ứng dụng tương thích hoàn toàn.

### 4.1. Phân biệt các lớp tương thích

Khi một ứng dụng không chạy được, hãy tách vấn đề thành những lớp sau:

| Lớp tương thích | Câu hỏi cần kiểm tra | Dấu hiệu lỗi có thể gặp |
|---|---|---|
| Định dạng class file | JVM có hỗ trợ major/minor và các cấu trúc file này không? | `UnsupportedClassVersionError`, `ClassFormatError` |
| Bytecode verification | Bytecode có hợp lệ về kiểu, stack và luồng điều khiển không? | `VerifyError` |
| Binary linkage và dependency | Các class, field, method được tham chiếu có tồn tại và có chữ ký phù hợp không? | `NoClassDefFoundError`, `NoSuchMethodError`, `NoSuchFieldError` |
| API/runtime | Runtime có cung cấp API mà chương trình gọi không? | Có thể gặp lỗi linkage hoặc lỗi khi chạy tùy điểm sử dụng |
| Hành vi ứng dụng | Cấu hình, quyền truy cập, native library và hành vi của nền tảng có phù hợp không? | Lỗi phụ thuộc môi trường, có thể xuất hiện sau khi class đã nạp |

Ví dụ: một thư viện có major version 61 có thể được JVM 21 nạp vì JVM 21 hỗ trợ class file đó. Nhưng nếu thư viện gọi một method không tồn tại trong phiên bản dependency đang có trên classpath, ứng dụng vẫn có thể gặp `NoSuchMethodError`. Lỗi này là vấn đề liên kết binary, không phải lỗi major version.

Một số lỗi thường bị nhầm lẫn:

- `UnsupportedClassVersionError`: phiên bản class file không được runtime hỗ trợ, thường do build bằng JDK mới hơn runtime triển khai.
- `ClassFormatError`: cấu trúc class file không hợp lệ hoặc không được chấp nhận.
- `VerifyError`: bytecode không vượt qua bước verification.
- `NoClassDefFoundError`: JVM cần một lớp nhưng không thể tìm thấy hoặc không thể định nghĩa lớp đó trong runtime.
- `NoSuchMethodError` và `NoSuchFieldError`: mã đã biên dịch tham chiếu đến method hoặc field không có trong phiên bản lớp thực tế được nạp.

Thông điệp lỗi và stack trace là bằng chứng để chọn nhánh điều tra. Không nên xử lý mọi lỗi nạp lớp bằng cách đổi JDK một cách máy móc.

### 4.2. Source compatibility, target compatibility và API compatibility

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Source compatibility**: mã nguồn có sử dụng cú pháp hoặc tính năng ngôn ngữ mà compiler được chọn hiểu hay không.
- **Target class file compatibility**: compiler phát sinh class file có major/minor phù hợp với runtime mục tiêu hay không.
- **API compatibility**: mã đã biên dịch có chỉ gọi các API thực sự tồn tại trên runtime mục tiêu hay không.

Trong JDK 9 trở lên, `javac --release N` là lựa chọn phù hợp khi cần biên dịch cho một release Java cụ thể. Tùy chọn này ràng buộc mức ngôn ngữ, target class file và tập API Java SE được cung cấp cho release đó.

Ví dụ, để build ứng dụng hướng đến Java 17 bằng JDK mới hơn:

```bash
javac --release 17 -d out src/com/example/Main.java
```

Hai tùy chọn cũ `-source` và `-target` điều khiển mức cú pháp và định dạng class file, nhưng riêng chúng không bảo đảm mã chỉ sử dụng API có mặt ở target release. Nếu biên dịch bằng JDK mới với `-source 17 -target 17`, mã vẫn có thể tham chiếu đến API chỉ xuất hiện trong JDK mới hơn. Vì vậy, khi có thể, hãy ưu tiên `--release`.

`--release` chỉ giải quyết phần API Java SE mà compiler quản lý. Nó không tự động biến mọi thư viện bên thứ ba thành dependency tương thích với Java 17. Mỗi dependency vẫn cần có class file và API phù hợp với runtime đích.

## 5. Kiểm tra class file và runtime bằng công cụ JDK

Khi gặp lỗi tương thích, hãy kiểm tra cả file `.class` lẫn JVM thực sự chạy ứng dụng. Máy phát triển có thể cài nhiều JDK; terminal, IDE, Maven, Gradle, service và container có thể đang sử dụng những runtime khác nhau.

### 5.1. Kiểm tra phiên bản compiler và runtime

```bash
java -version
javac -version
```

`java -version` cho biết runtime được gọi từ terminal hiện tại; `javac -version` cho biết compiler được gọi. Hai lệnh có thể trả về phiên bản khác nhau. Nếu ứng dụng chạy trong IDE, service, CI hoặc container, cần kiểm tra cấu hình Java của chính môi trường đó thay vì suy ra từ terminal cá nhân.

Với Maven hoặc Gradle, cũng nên kiểm tra JDK mà build tool đang sử dụng và cấu hình toolchain/compiler. Với ứng dụng chạy trong container, kiểm tra image runtime và lệnh khởi động thực tế. JDK dùng để build và JRE/JDK dùng để chạy không bắt buộc phải là cùng một cài đặt, nhưng target và dependency phải tương thích với runtime triển khai.

### 5.2. Dùng `javap -verbose` để đọc header và metadata

`javap` là công cụ đi kèm JDK để phân tích class file. Ví dụ:

```bash
javap -verbose -classpath target/classes com.example.Main
```

Hoặc chỉ rõ đường dẫn file:

```bash
javap -verbose target/classes/com/example/Main.class
```

Trong kết quả, tìm các dòng tương tự:

```text
minor version: 0
major version: 61
```

Hai dòng này xác nhận class file thông thường ở ví dụ trên là Java 17. Kết quả verbose còn hiển thị constant pool, cờ lớp, descriptor và attribute. Khi cần xem instruction bytecode, có thể kết hợp `-c`:

```bash
javap -c -verbose target/classes/com/example/Main.class
```

Nếu lệnh `javap` không tìm thấy lớp, hãy kiểm tra đường dẫn file, package và classpath. Đối với class nằm trong JAR, có thể dùng JAR đó trong classpath:

```bash
javap -verbose -classpath path/to/library.jar com.example.LibraryClass
```

Khi nghi ngờ một dependency gây lỗi, hãy kiểm tra chính class trong JAR đang được ứng dụng nạp. Xem phiên bản của class trong thư mục build của ứng dụng không đủ nếu runtime thực tế đang nạp một bản khác từ dependency hoặc classpath khác.

### 5.3. Quy trình chẩn đoán `UnsupportedClassVersionError`

Thực hiện theo thứ tự sau để thu hẹp nguyên nhân:

1. **Đọc lỗi đầy đủ.** Ghi lại tên lớp gây lỗi, major/minor được tìm thấy và mức tối đa runtime hỗ trợ nếu thông báo có nêu.
2. **Xác định JVM đang chạy ứng dụng.** Kiểm tra `java -version` trong đúng môi trường chạy; với IDE, service hoặc container, kiểm tra cấu hình hoặc image tương ứng.
3. **Kiểm tra class file gây lỗi.** Dùng `javap -verbose` trên đúng file hoặc JAR mà ứng dụng đang sử dụng.
4. **Xác định nguồn của lớp.** Lớp có thể thuộc ứng dụng, thư viện bên thứ ba, plugin, agent hoặc code được sinh động. Đừng chỉ kiểm tra class chính.
5. **Chọn cách sửa.** Nâng runtime nếu môi trường cho phép; nếu phải giữ runtime cũ, build lại ứng dụng bằng `--release` phù hợp và thay dependency bằng phiên bản hỗ trợ runtime đó.
6. **Kiểm tra lại toàn bộ đường chạy.** Chạy ứng dụng bằng đúng runtime triển khai và xác nhận những dependency cần thiết cũng tương thích.

Ví dụ, thông báo cho biết một lớp có major version 65 trong khi runtime chỉ hỗ trợ đến 61. Bảng phiên bản cho biết lớp được tạo theo định dạng Java 21 còn runtime hỗ trợ đến Java 17. Có hai hướng sửa chính:

- Triển khai bằng Java 21 hoặc runtime mới hơn có hỗ trợ định dạng đó, sau khi xác nhận môi trường và dependency đáp ứng yêu cầu.
- Nếu phải giữ Java 17, biên dịch mã nguồn với `--release 17` và sử dụng các phiên bản dependency hỗ trợ Java 17. Nếu một dependency chỉ cung cấp class file Java 21, cần chọn phiên bản cũ hơn tương thích hoặc thay thế dependency.

Không nên sửa trực tiếp hai byte phiên bản trong header bằng hex editor. Cách làm đó chỉ đổi con số được ghi trong file, không chuyển đổi bytecode, constant pool, attribute hoặc API mới về định dạng cũ. Kết quả có thể tiếp tục bị từ chối hoặc tạo ra lỗi verification/linkage khó chẩn đoán hơn. Hãy biên dịch lại từ nguồn hoặc lấy artifact được phát hành đúng target.

## 6. Những tình huống tương thích thường gặp

### 6.1. Máy cá nhân chạy được nhưng production lỗi

Một lập trình viên build bằng JDK 21 và chạy ứng dụng trên máy cá nhân có Java 21. Pipeline hoặc production lại sử dụng Java 17. Class file major 65 được tạo trong quá trình build không thể được runtime Java 17 hỗ trợ.

Điểm cần kiểm tra là cấu hình build và runtime của production. Nếu production phải dùng Java 17, đặt release target là 17 trong build, kiểm tra dependency và chạy kiểm thử bằng Java 17 trong CI hoặc môi trường tương đương.

### 6.2. Ứng dụng target cũ nhưng một dependency target mới

Ứng dụng chính được biên dịch bằng `--release 17`, nhưng một thư viện mới được thêm vào được biên dịch cho Java 21. Khi JVM 17 cần nạp lớp trong thư viện, ứng dụng vẫn có thể gặp `UnsupportedClassVersionError`.

Target của ứng dụng không tự động hạ phiên bản bytecode của các JAR phụ thuộc. Hãy kiểm tra class file bên trong các dependency và chọn phiên bản thư viện phù hợp với runtime mục tiêu.

### 6.3. Class file có major version phù hợp nhưng vẫn lỗi

Một class file có major version được runtime hỗ trợ vẫn có thể gặp lỗi vì thiếu class, sai chữ ký method, bytecode không hợp lệ, native library không tương thích hoặc cấu hình module/classpath sai. Khi đó, hãy phân loại lỗi theo thông báo và stack trace. Nâng runtime chỉ hữu ích nếu nguyên nhân thực sự liên quan đến phiên bản runtime.

### 6.4. Dùng preview feature

Một ứng dụng được biên dịch với preview feature có minor version `65535`. Runtime phải bật `--enable-preview` và đúng release đã tạo class file đó. Nếu chỉ thấy major version phù hợp mà bỏ qua minor version, quá trình chẩn đoán sẽ thiếu một điều kiện quan trọng.

### 6.5. JAR đa phiên bản (multi-release JAR)

Một JAR đa phiên bản có thể chứa các bản triển khai khác nhau của cùng một lớp trong `META-INF/versions/<N>/`, kèm khai báo `Multi-Release: true` trong manifest. Runtime chọn bản phù hợp với phiên bản Java đang chạy theo quy tắc của multi-release JAR. Cơ chế này giúp một thư viện cung cấp implementation khác nhau cho các release, nhưng từng class file vẫn phải tương thích với runtime sẽ chọn nó. Khi phân tích JAR loại này, cần xác định entry nào được runtime lựa chọn, không chỉ kiểm tra bản ở thư mục gốc.

## 7. Cấu hình build để kiểm soát target

Đặt target rõ ràng trong build giúp tránh việc phiên bản JDK trên máy lập trình viên vô tình quyết định định dạng artifact.

Với Maven Compiler Plugin, có thể khai báo release trong cấu hình dự án:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Với Gradle, cấu hình `options.release` cho Java compile task:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

Ví dụ trên đặt target Java 17. Dự án thực tế cần bảo đảm phiên bản plugin và Gradle hỗ trợ cách cấu hình đang dùng. Nếu dự án có nhiều module hoặc nhiều source set, hãy xác nhận tất cả đều dùng target nhất quán; một module bị bỏ sót có thể phát sinh class file mới hơn.

Một quy trình build ổn định thường có các đặc điểm sau:

- Quy định rõ phiên bản Java mục tiêu của sản phẩm.
- Dùng `--release` hoặc cấu hình tương đương để giới hạn API và class file.
- Kiểm soát phiên bản JDK bằng toolchain hoặc môi trường build đã chuẩn hóa.
- Kiểm tra các dependency, plugin và annotation processor có hỗ trợ runtime mục tiêu.
- Chạy test bằng đúng phiên bản runtime sẽ dùng khi triển khai.
- Ghi nhận phiên bản Java của build và runtime trong log triển khai để việc điều tra sau này có căn cứ.

## 8. Kết nối với các chủ đề runtime khác

Hiểu class file giúp đọc các tín hiệu runtime ở những phần khác của JVM:

- **Class loading và linking:** class loader cung cấp byte cho JVM; JVM đọc header, constant pool, quan hệ kế thừa và các thành viên trước khi hoàn tất việc định nghĩa lớp.
- **Bytecode verification:** `Code` và `StackMapTable` cung cấp dữ liệu để kiểm tra kiểu, operand stack và luồng điều khiển. Lỗi verification có thể khiến lớp không được chấp nhận.
- **JIT compilation:** bytecode của method là đầu vào cho interpreter và JIT. JIT có thể tối ưu method nóng, nhưng quá trình đó chỉ diễn ra sau khi lớp được nạp và các điều kiện runtime được đáp ứng.
- **Memory:** class file lưu trữ metadata; sau khi nạp, JVM tạo cấu trúc runtime. Trên HotSpot, metadata lớp thường nằm trong Metaspace, còn object được tạo trong quá trình thực thi thường nằm trên heap.
- **Thread và stack:** khi thread gọi method, frame sử dụng vùng local variable và operand stack theo mô tả của method. Các giới hạn này được thể hiện trong `Code` attribute.
- **GC và quản lý tài nguyên:** class file không chứa heap dump hay GC log. Tuy nhiên, bytecode và metadata của lớp giúp công cụ phân tích hiểu chương trình đang thực thi; khi điều tra, cần kết hợp class file với GC log, thread dump, heap dump hoặc Java Flight Recorder tùy loại vấn đề.

Do đó, khi đọc GC log, thread dump, heap dump hoặc bản ghi Java Flight Recorder, thông tin về lớp và method có thể dẫn ngược về class file tương ứng. Biết cách xác định đúng phiên bản class file giúp tránh phân tích nhầm artifact hoặc dependency khác với thứ đang chạy trong JVM.

## 9. Tự kiểm tra sau bài học

1. Một file bắt đầu bằng `CA FE BA BE 00 00 00 41`. Magic number, minor version và major version lần lượt là gì? Major version này tương ứng với Java release nào?
2. Vì sao `constant_pool_count` không có nghĩa là chỉ mục constant pool lớn nhất bằng chính giá trị đó?
3. `CONSTANT_Long` và `CONSTANT_Double` có điểm gì đặc biệt khi chiếm vị trí trong constant pool?
4. Một ứng dụng được build trên JDK 21 nhưng phải chạy trên Java 17. Vì sao `javac --release 17` thường phù hợp hơn chỉ dùng `-source 17 -target 17`?
5. Ứng dụng có class file major 61 nhưng gặp `NoSuchMethodError`. Vì sao nâng major version hoặc đổi header không phải cách xử lý đúng?
6. Class file có minor version `65535` cần điều kiện gì khi chạy?

## Ghi nhớ

Class file là hợp đồng nhị phân giữa công cụ tạo bytecode và JVM. Header `CAFEBABE`, hai trường major/minor, constant pool, thông tin lớp, field, method và attribute cùng mô tả cấu trúc mà runtime cần hiểu. Major version cho biết mức định dạng chính; minor version có thể mang ý nghĩa đặc biệt đối với preview feature. Để bảo đảm khả năng tương thích, hãy kiểm tra JVM thực sự chạy ứng dụng, class file của cả ứng dụng lẫn dependency, API được sử dụng và cấu hình target của build. Khi cần hỗ trợ runtime cũ, biên dịch lại với target phù hợp thay vì sửa trực tiếp header của class file.
