# Bytecode Java và ánh xạ về vị trí mã nguồn

## Mục tiêu học tập

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, phân tích tĩnh có thể làm việc với mã nguồn Java hoặc bytecode đã biên dịch. Nhiều cảnh báo phát hiện được ở cấp bytecode nhưng người lập trình lại phải sửa ở file `.java`. Vì vậy, cần hiểu bytecode biểu diễn chương trình ra sao và công cụ tìm lại **file, phương thức, dòng mã nguồn** bằng cách nào.

Sau bài này, bạn có thể:

1. Phân biệt Java source, class file, bytecode, instruction offset và các thông tin gỡ lỗi.
2. Đọc các phần cơ bản của kết quả `javap -c -l`, đặc biệt là `Code`, `LineNumberTable` và `LocalVariableTable`.
3. Lần theo một cảnh báo từ lệnh bytecode đến vị trí tương ứng trong file Java, đồng thời hiểu giới hạn của ánh xạ.
4. Giải thích nguyên nhân vị trí cảnh báo lệch hoặc mất thông tin khi code được sinh, biến đổi, làm rối, đóng gói hoặc biên dịch thiếu debug metadata.
5. Đưa ra các bước kiểm chứng artifact và source tương ứng trong IDE, build và CI để giảm thời gian xử lý cảnh báo.

## 1. Ba lớp cần phân biệt

Một chương trình Java thường đi qua chuỗi sau:

```mermaid
flowchart LR
    SRC["Mã nguồn .java"] -->|javac / compiler| CLASS["Tệp .class"]
    CLASS --> BC["Bytecode, constant pool, thuộc tính"]
    BC -->|class loader và JVM| RUN["Thực thi / JIT"]
    BC -->|bộ phân tích tĩnh| FIND["Cảnh báo tại class, method, instruction"]
    CLASS -->|SourceFile / LineNumberTable| MAP["Ánh xạ vị trí"]
    MAP --> FIND
    FIND --> CODE["Đối chiếu về mã nguồn .java"]
```

| Thành phần | Chứa gì? | Dùng để làm gì? |
| --- | --- | --- |
| **Mã nguồn Java** | Khai báo lớp, phương thức, biểu thức, biến, câu lệnh và chú thích | Tác giả viết, review và sửa lỗi |
| **Class file (`.class`)** | Định dạng nhị phân có cấu trúc: constant pool, khai báo field/method, thuộc tính class và code | Đầu vào để JVM nạp lớp; cũng là đầu vào của công cụ phân tích bytecode |
| **Bytecode** | Các opcode với toán hạng, thường được lưu trong thuộc tính `Code` của phương thức có phần thân | Mô tả thao tác trên operand stack, local variables, luồng điều khiển và lời gọi |
| **Debug metadata** | Ví dụ: `SourceFile`, `LineNumberTable`, `LocalVariableTable` | Giúp công cụ, debugger và stack trace nối bytecode với thông tin nguồn |
| **Hành vi runtime** | Những lệnh thực tế được JVM thực thi trong một môi trường và tập đầu vào cụ thể | Kiểm thử, giám sát và tái hiện lỗi |

**Phân tích bytecode vẫn là phân tích tĩnh** nếu công cụ đọc cấu trúc `.class` để suy luận mà không cần chạy ứng dụng. Không nên nhầm bytecode với mã máy CPU: JVM có thể thông dịch hoặc biên dịch JIT các đoạn bytecode trong khi thực thi.

## 2. Bytecode biểu diễn điều gì?

Java bytecode vận hành trên một **máy ảo dựa trên ngăn xếp** (*stack-based virtual machine*). Đa số opcode lấy giá trị từ hoặc đẩy giá trị lên **operand stack**; mỗi phương thức còn có vùng **local variables** đánh số theo *slot*. File `.class` đồng thời chứa **constant pool** để lưu hoặc tham chiếu tên lớp, tên phương thức, chuỗi hằng, mô tả kiểu và các mục liên quan.

Một số nhóm lệnh tiêu biểu:

| Lệnh | Ý nghĩa giản lược | Vai trò trong phân tích tĩnh |
| --- | --- | --- |
| `iload_0`, `istore_2` | Đọc/ghi một biến `int` tại slot cục bộ | Truy vết giá trị của tham số và biến |
| `iadd`, `idiv` | Cộng/chia số nguyên trên stack | Tìm phép toán có thể tràn số hoặc chia cho 0 |
| `ifge`, `ifeq`, `goto` | Rẽ nhánh hoặc nhảy đến instruction khác | Xây dựng đồ thị luồng điều khiển (CFG) |
| `getfield`, `putfield` | Đọc/ghi trường của đối tượng | Theo dõi trạng thái, null dereference và alias |
| `invokevirtual`, `invokestatic`, `invokeinterface` | Gọi phương thức với cơ chế dispatch tương ứng | Xây call graph và luồng dữ liệu liên phương thức |
| `invokedynamic` | Gọi qua điểm liên kết động | Cần mô hình đặc thù, ví dụ với lambda hoặc string concatenation |
| `new`, `dup`, `athrow` | Tạo đối tượng, nhân đôi phần tử stack, ném ngoại lệ | Theo dõi tạo đối tượng và đường đi ngoại lệ |
| `ireturn`, `areturn`, `return` | Trả về giá trị hoặc kết thúc phương thức | Tính kết quả phân tích và trạng thái sau lời gọi |

Mỗi opcode có vị trí tính theo **byte offset** trong mảng mã của phương thức; công cụ thường gọi vị trí này là *bytecode offset* hoặc *program counter* (PC). Ví dụ, `5: ifge 18` nghĩa là instruction bắt đầu ở byte offset 5, nhảy đến offset 18 khi điều kiện thỏa; **5 không phải số dòng của file Java**.

Bytecode còn có **method descriptor**: ví dụ `(II)I` biểu diễn phương thức nhận hai `int` và trả một `int`. Descriptor giúp công cụ nhận diện chữ ký ở cấp JVM, song không mang tên biến hay mô tả đầy đủ hợp đồng nghiệp vụ.

## 3. Ví dụ: từ Java source tới bytecode và dòng nguồn

Tạo file `BytecodeMapDemo.java` với nội dung sau. Số dòng ở bảng tiếp theo tính từ dòng đầu tiên của khối mã này:

```java
public final class BytecodeMapDemo {
    public static int sumPositive(int a, int b) {
        int total = a + b;
        if (total < 0) {
            throw new IllegalArgumentException("negative");
        }
        return total;
    }
}
```

Biên dịch với thông tin gỡ lỗi gồm file, dòng và biến cục bộ, rồi xem bytecode:

```bash
javac -g:lines,source,vars BytecodeMapDemo.java
javap -c -l -p BytecodeMapDemo
```

Đầu ra minh họa rút gọn dưới đây thể hiện ý chính; **chỉ số constant pool và một số chi tiết có thể khác theo JDK/compiler**:

```text
public static int sumPositive(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ifge          18
     8: new           #7   // class java/lang/IllegalArgumentException
    11: dup
    12: ldc           #9   // String negative
    14: invokespecial #11  // IllegalArgumentException.<init>
    17: athrow
    18: iload_2
    19: ireturn

  LineNumberTable:
    line 3: 0
    line 4: 4
    line 5: 8
    line 7: 18

  LocalVariableTable:
    Start  Length  Slot  Name   Signature
        0      20     0  a      I
        0      20     1  b      I
        4      16     2  total  I
```

Diễn giải phần `Code`:

1. Tại offset **0–3**, JVM tải `a`, tải `b`, cộng rồi lưu vào slot 2 (`total`).
2. Offset **4–5** kiểm tra `total`: `ifge 18` đi đến offset 18 khi `total >= 0`.
3. Nếu `total < 0`, các offset **8–17** tạo rồi ném `IllegalArgumentException`.
4. Offset **18–19** tải `total` và trả kết quả bình thường.

`LineNumberTable` cho biết offset bắt đầu tương ứng với dòng nào của file nguồn:

| Địa chỉ bytecode (PC) | Dòng Java được gán | Câu lệnh Java | Ý nghĩa |
| ---: | ---: | --- | --- |
| 0–3 | 3 | `int total = a + b;` | Nạp, cộng, lưu biến |
| 4–7 | 4 | `if (total < 0)` | Kiểm tra và rẽ nhánh |
| 8–17 | 5 | `throw new IllegalArgumentException(...)` | Khởi tạo và ném ngoại lệ |
| 18–19 | 7 | `return total;` | Trả về `int` |

Đây là một cách đọc thuận tiện cho ví dụ: mỗi entry ghi **offset bắt đầu** của vùng được gắn dòng; ánh xạ có hiệu lực cho các instruction tiếp theo cho đến khi entry kế tiếp bắt đầu. Bảng dòng không liệt kê riêng từng opcode. Với các phép biến đổi mã phức tạp, ranh giới và cách compiler gán dòng có thể khác nhiều so với ví dụ này.

### 3.1. CFG ở cấp bytecode

```mermaid
flowchart TD
    A["PC 0–3: total = a + b"] --> B{"PC 4–5: total >= 0?"}
    B -- "Đúng" --> C["PC 18–19: trả total"]
    B -- "Sai" --> D["PC 8–17: tạo và ném ngoại lệ"]
    C --> E["Kết thúc bình thường"]
    D --> F["Kết thúc bất thường"]
```

Ở cấp source, ta thấy `if` và `throw`; ở cấp bytecode, analyzer dựng các cạnh từ lệnh nhảy `ifge` và các lệnh kết thúc `athrow`/`ireturn`. Công cụ phân tích luồng dữ liệu có thể tiếp tục suy luận điều kiện `total < 0` trên đường gây ngoại lệ.

**Lưu ý về phép cộng:** `iadd` dùng quy tắc số nguyên `int` của Java, trong đó tràn số xảy ra theo phép toán số nguyên 32-bit. Vì vậy tên `sumPositive` không tự chứng minh phép cộng không tràn; một analyzer vẫn cần ngữ nghĩa bytecode và ràng buộc đầu vào.

## 4. Các thuộc tính giúp ánh xạ từ bytecode về source

Không phải mọi thông tin trong class file đều để hỗ trợ gỡ lỗi. Cần phân biệt vai trò các thuộc tính:

| Thuộc tính | Cấp lưu trữ thường gặp | Thông tin chính | Có dùng để xác định dòng Java? |
| --- | --- | --- | --- |
| `SourceFile` | Class | Tên file nguồn, ví dụ `BytecodeMapDemo.java` | **Có**, nhưng chỉ là tên file; không chứa toàn bộ path hoặc dòng |
| `LineNumberTable` | Bên trong `Code` của phương thức | Ghép `start_pc` với `line_number` | **Có**, là thành phần chính cho vị trí dòng |
| `LocalVariableTable` | Bên trong `Code` | Tên biến, slot, phạm vi còn hiệu lực và descriptor | **Không trực tiếp**; giúp giải thích biến liên quan đến cảnh báo |
| `LocalVariableTypeTable` | Bên trong `Code` khi có dữ liệu tương ứng | Chữ ký kiểu tổng quát của biến cục bộ | Không trực tiếp |
| `MethodParameters` | Method | Tên/flag của tham số nếu compiler phát sinh | Không trực tiếp; hữu ích khi hiện tên tham số |
| `StackMapTable` | Bên trong `Code` ở class file tương ứng | Các frame kiểu để hỗ trợ bước xác minh bytecode | **Không** phải bản đồ source; không thay thế `LineNumberTable` |
| `SourceDebugExtension` | Class, khi có | Thông tin debug mở rộng, ví dụ SMAP để gắn các file nguồn được sinh | **Có thể**, nếu tool hiểu đúng định dạng và compiler/framework dùng |

Điểm quan trọng: **`SourceFile` không chỉ đến một tệp duy nhất trên toàn hệ thống**. Nó thường chỉ ghi tên ngắn. Analyzer phải kết hợp đường class/package, source root, build artifact và thông tin phiên bản để tìm đúng file nguồn. Hai module khác nhau có thể chứa hai file trùng tên.

### 4.1. LineNumberTable ánh xạ theo hướng nào?

Trong class file, `LineNumberTable` thường lưu cặp `(start_pc, line_number)`. Khi biết instruction offset, công cụ có thể tra entry phù hợp để tìm dòng nguồn. Tuy nhiên, một dòng nguồn có thể sinh **nhiều opcode**, và nhiều dòng nguồn có thể góp phần vào cùng một đoạn thao tác hoặc một cấu trúc được compiler chuyển đổi.

Không có cam kết ánh xạ **một–một**:

- Một câu lệnh Java có thể tạo nhiều instruction.
- Nhiều instruction liên tiếp có thể cùng trỏ về một dòng.
- Một dòng có nhiều biểu thức có thể tạo các đường đi khác nhau.
- Compiler có thể gán những instruction được sinh tự động vào dòng gần nhất hoặc gán không đầy đủ.
- Khi thiếu thuộc tính dòng, công cụ có thể biết method nhưng không xác định được chính xác dòng nguồn.

Vì thế, **dòng báo lỗi là điểm bắt đầu để điều tra**, không phải lúc nào cũng là toàn bộ vị trí biểu thức gây lỗi. Một cảnh báo luồng dữ liệu có thể cần xem nhiều dòng và nhiều phương thức.

### 4.2. LocalVariableTable giúp gì?

Trong ví dụ, `istore_2` ghi slot 2; nhờ `LocalVariableTable`, công cụ có thể hiển thị tên biến `total` thay vì chỉ `local slot 2`. Các khoảng `Start` và `Length` cho biết phạm vi gắn tên vào slot, vì compiler có thể **tái sử dụng slot** ở các phạm vi sống khác nhau.

Một analyzer vẫn có thể suy luận từ kiểu và opcode khi tên biến bị loại bỏ. Thiếu `LocalVariableTable` thường làm **thông điệp khó đọc hơn**, không có nghĩa mọi phân tích luồng dữ liệu đều dừng lại.

### 4.3. Cấu hình debug khi biên dịch

Với `javac`, các lựa chọn tiêu biểu là:

```bash
javac -g BytecodeMapDemo.java
javac -g:lines,source,vars BytecodeMapDemo.java
javac -g:none BytecodeMapDemo.java
```

- `-g`: tạo đầy đủ thông tin gỡ lỗi thuộc phạm vi tùy chọn của `javac`.
- `-g:lines,source,vars`: yêu cầu rõ thông tin dòng, tên file nguồn và biến cục bộ.
- `-g:none`: không tạo thông tin debug tương ứng, khiến định vị theo dòng/tên biến có thể không còn.

Theo cấu hình mặc định thường gặp của `javac`, thông tin **dòng và file nguồn** được tạo, còn thông tin **biến cục bộ** cần cấu hình phù hợp. Trình biên dịch hoặc công cụ xử lý bytecode khác có thể dùng mặc định riêng; tốt nhất hãy **kiểm tra class file cuối cùng bằng `javap`**.

## 5. Từ cảnh báo phân tích tĩnh đến vị trí sửa lỗi

Giả sử một analyzer bytecode phát hiện:

```text
Class:   com.example.billing.InvoiceService
Method:  calculate(Ljava/lang/String;)I
PC:      42
Rule:    Possible null dereference
Source:  InvoiceService.java:87
```

Đây là **mẫu thông điệp giả định**, không phải định dạng cố định của một sản phẩm. Có thể hiểu:

1. Analyzer phân tích một instruction tại offset **42** trong một phương thức có descriptor `(Ljava/lang/String;)I`.
2. Công cụ biết class/method từ cấu trúc class file; vị trí dòng **87** được suy ra từ `LineNumberTable` và tên file từ metadata/source lookup tương ứng.
3. Kỹ sư mở `InvoiceService.java` đúng phiên bản của artifact, kiểm tra biểu thức tại hoặc gần dòng 87, rồi truy ngược nơi giá trị có thể `null`.
4. Nếu dòng 87 chỉ chứa lời gọi helper, cần lần theo đường dữ liệu hoặc call chain. Điểm báo được ánh xạ **không nhất thiết là nơi dữ liệu xấu được tạo ra**.

```mermaid
flowchart LR
    BYTE["Instruction PC 42"] --> META["LineNumberTable: line 87"]
    META --> FILE["SourceFile + source roots"]
    FILE --> SRC["InvoiceService.java dòng 87"]
    BYTE --> DATA["Luồng dữ liệu / CFG"]
    DATA --> WHY["Điều kiện có thể null"]
    SRC --> REVIEW["Đối chiếu biểu thức"]
    WHY --> REVIEW
```

Trong thực hành, **vị trí** và **nguyên nhân** là hai chiều khác nhau. Một `LineNumberTable` chính xác chỉ trả lời bytecode được compiler gắn với dòng nào; nó không chứng minh cảnh báo có phải *true positive*. Tính khả thi của đường đi vẫn cần phân tích luồng điều khiển, dữ liệu, hợp đồng của thư viện và điều kiện đầu vào.

### 5.1. Stack trace dùng cùng loại thông tin

Khi một ngoại lệ xảy ra, stack trace thường có dạng:

```text
java.lang.IllegalArgumentException: negative
    at BytecodeMapDemo.sumPositive(BytecodeMapDemo.java:5)
```

Dòng `BytecodeMapDemo.java:5` thường được hình thành từ metadata file/dòng trong class được thực thi. Nếu thông tin không có hoặc không thể nhận diện, stack trace có thể hiển thị `Unknown Source` hoặc tên phương thức mà không có số dòng hữu ích.

Stack trace là bằng chứng **đã có lần thực thi gây ngoại lệ**; cảnh báo phân tích tĩnh lại mô tả **khả năng xảy ra** theo mô hình. Cả hai có thể dùng chung cơ chế ánh xạ dòng nhưng ý nghĩa chứng cứ hoàn toàn khác nhau.

## 6. Vì sao ánh xạ có thể không chính xác hoặc biến mất?

### 6.1. Compiler hạ cấp các cấu trúc ngôn ngữ

Một biểu thức lambda, `try-with-resources`, `switch`, `record`, `assert` hoặc xử lý chuỗi có thể được compiler chuyển thành nhiều instruction, method tổng hợp hoặc nhánh xử lý phụ. Ví dụ `try-with-resources` có thể sinh logic đóng tài nguyên và xử lý ngoại lệ bị ức chế (*suppressed exception*). Khi cảnh báo liên quan đường đóng tài nguyên, dòng được gắn có thể là câu lệnh `try` chứ không phải một lời gọi `close()` xuất hiện rõ ràng trong source.

Trường hợp tương tự xuất hiện với phương thức `synthetic` hoặc `bridge` (chẳng hạn để bảo đảm tính tương thích kiểu sau generic type erasure). Một công cụ biết compiler pattern có thể chuyển cảnh báo về vị trí source hợp lý hơn; công cụ không biết pattern có thể hiển thị tên method do compiler sinh.

### 6.2. Mã nguồn được sinh hoặc biến đổi

Annotation processor, trình sinh mã, JSP compiler hoặc các phép biến đổi bytecode có thể tạo class không tương ứng trực tiếp với một file Java do lập trình viên viết. Khi có thông tin **SMAP/JSR-45** hoặc bảng ánh xạ riêng, một số công cụ có thể đưa vị trí về file gốc; nhưng không nên mặc định mọi analyzer đều đọc hoặc hiểu thông tin này.

Instrumentation/coverage tool có thể thêm instruction sau biên dịch. Một số công cụ giữ hoặc hiệu chỉnh bảng dòng; công cụ khác làm vị trí ít rõ ràng hơn. Nếu analyzer quét bản class đã biến đổi, hãy xác định **đúng công đoạn build** tạo artifact đó.

### 6.3. Obfuscation, shading và đóng gói

Minifier/obfuscator có thể đổi tên class/method, xóa bảng dòng hoặc sắp xếp lại các thành phần. Với hệ thống có obfuscation, cần lưu **mapping file đúng phiên bản** (nếu công cụ tạo ra) để hoàn nguyên tên và có thể cả vị trí. Phép đóng gói/shading hoặc nhiều bản dependency cũng khiến analyzer trỏ tới class cùng tên nhưng khác artifact với source đang mở.

### 6.4. Sai phiên bản source so với class

Đây là nguyên nhân thực tế dễ bị nhầm:

- Developer mở nhánh Git mới trong khi CI phân tích artifact từ commit cũ.
- Build dùng class đã cache hoặc dependency `jar` được phát hành trước đó.
- Module có nhiều lớp trùng tên ở các package hoặc version khác nhau.
- Một bản Java đa phiên bản (*multi-release JAR*) có class thay thế trong thư mục phiên bản, khiến bytecode được phân tích khác dự kiến.

Ngay cả bảng `LineNumberTable` đúng cũng dẫn đến dòng “sai” khi file được đối chiếu không phải nguồn đã sinh ra class. **Source và bytecode phải cùng một build/revision** trước khi kết luận vị trí thực sự lệch.

## 7. Quy trình điều tra một cảnh báo bytecode

1. **Xác nhận artifact.** Ghi lại JAR hoặc class directory đang bị quét, commit/build ID, phiên bản compiler, dependency và cấu hình biến đổi bytecode.
2. **Xác định class và method thật.** Đối chiếu full qualified class name, tên method và descriptor. Với overload, tên phương thức giống nhau chưa đủ để chọn đúng phần thân.
3. **Đọc disassembly.** Chạy `javap -c -l -p` cho class tương ứng; nếu cần constant pool và attributes chi tiết, dùng `javap -v`.
4. **Tìm instruction/PC và đường đi.** Xem những opcode ngay trước/sau vị trí, cạnh nhảy, exception handler và các lời gọi có liên quan.
5. **Tra metadata dòng.** Dùng `LineNumberTable` tìm dòng được gán, `SourceFile` tìm tên nguồn; dùng `LocalVariableTable` nếu có để đọc tên slot. Nếu báo cáo không có PC, tìm vị trí tương ứng theo method, rule và luồng dữ liệu.
6. **Kiểm chứng source cùng phiên bản.** Đối chiếu classpath, source root, Git revision và các bước generate/transform. Không mặc định file đang mở trong IDE đúng bản build đã quét.
7. **Đánh giá quy tắc.** Dựng đường dữ liệu để phân biệt cảnh báo có đường thực thi khả thi với false positive do phân tích xấp xỉ hoặc thiếu ngữ cảnh.
8. **Phản hồi có căn cứ.** Sửa mã, bổ sung test và phân tích lại cùng pipeline; nếu metadata thiếu, điều chỉnh cấu hình build/giữ mapping phù hợp trước khi suppress chỉ vì vị trí khó xác định.

Ví dụ thao tác trực tiếp trên artifact:

```bash
# Ví dụ khi class đã có trong thư mục build/classes:
javap -classpath build/classes -c -l -p com.example.billing.InvoiceService

# Xem thuộc tính class và constant pool đầy đủ hơn:
javap -classpath build/classes -v com.example.billing.InvoiceService

# Đọc trực tiếp class bên trong JAR đúng phiên bản:
javap -classpath app.jar -c -l -p com.example.billing.InvoiceService
```

Các lệnh chỉ có ý nghĩa nếu đường classpath và artifact tồn tại trong dự án cụ thể. `javap` **giúp kiểm tra biểu diễn bytecode**, chứ không tự động đánh giá mọi lỗi luồng dữ liệu hoặc bảo mật như một analyzer chuyên dụng.

## 8. Đưa ánh xạ đáng tin cậy vào IDE, build và CI

Đối với bộ công cụ Java thường gặp:

- **IDE** thường hiển thị cảnh báo gắn với source và có thể dùng kết quả biên dịch hoặc indexing. Khi vị trí lệch, kiểm tra module, source root, annotation processing và cache build trước.
- **Build** nên sinh artifact có metadata gỡ lỗi phù hợp mục tiêu, đồng thời bảo đảm bytecode analyzer và mã nguồn xuất phát từ cùng đợt build. Khi tạo release có bước tối ưu/làm rối, xác định quét trước hay sau bước đó.
- **CI** nên lưu build ID/commit, phiên bản JDK, nguồn classpath, analyzer/rule version, báo cáo, và mapping cần thiết để tái hiện; đường dẫn trong báo cáo phải quy về source repository phù hợp.

Chẳng hạn, một quy tắc **SpotBugs** có thể phát hiện vấn đề từ bytecode, còn **Error Prone** làm việc trong quá trình biên dịch Java từ source. Điểm tích hợp khác nhau nên loại vị trí báo và nhu cầu thông tin debug cũng khác nhau. Đừng đánh đồng việc chạy được công cụ với việc báo cáo luôn có vị trí chính xác trong mọi trường hợp.

Một số định dạng báo cáo như **SARIF** có thể chứa file, vùng dòng/cột và chuỗi bước liên quan để hệ thống review hiển thị; mức thông tin thực có sẵn vẫn phụ thuộc analyzer và metadata đầu vào. Với lỗi interprocedural, nên hiển thị cả đường source → sink hoặc chuỗi lời gọi khi công cụ hỗ trợ, thay vì chỉ một dòng cuối.

## 9. Những nhầm lẫn thường gặp

| Nhận định | Vì sao chưa đúng? | Cách hiểu đúng |
| --- | --- | --- |
| “Offset 42 là dòng 42.” | Offset đếm byte trong mảng code của phương thức. | Tra `LineNumberTable` để tìm line number. |
| “Có `SourceFile` là biết đúng đường dẫn nguồn.” | Thuộc tính thường chỉ có tên ngắn, không có Git revision hay path tuyệt đối. | Kết hợp package, source root và artifact/version. |
| “Một dòng Java tương ứng một bytecode instruction.” | Một dòng có thể sinh nhiều opcode, nhánh hoặc method tổng hợp. | Ánh xạ nhiều–một và có thể không đầy đủ. |
| “Thiếu `LocalVariableTable` thì không phân tích được.” | Opcode và slot vẫn tồn tại; mất chủ yếu tên và phạm vi biến. | Công cụ có thể phân tích nhưng hiển thị kém rõ ràng. |
| “`StackMapTable` là bảng dòng.” | Nó lưu thông tin frame kiểu phục vụ xác minh bytecode. | Bảng dòng là `LineNumberTable`. |
| “Báo cáo từ bytecode là lỗi đã xảy ra.” | Static analysis suy luận khả năng; chưa cần thực thi. | Dùng test/log để đối chiếu với hành vi đã quan sát. |
| “Dòng hiển thị sai là lỗi analyzer.” | Có thể do metadata thiếu, compiler sinh code, artifact cũ hoặc phép biến đổi. | Kiểm tra bytecode, bảng dòng và phiên bản source trước. |

## 10. Tự kiểm tra

**Câu 1.** Trong kết quả `javap`, `5: ifge 18` cho biết điều gì?

**Trả lời:** Lệnh `ifge` bắt đầu tại byte offset 5 và có thể chuyển điều khiển đến byte offset 18. Đây là địa chỉ instruction, không phải số dòng Java.

**Câu 2.** Làm thế nào công cụ biết lệnh `athrow` ở offset 17 gắn với `throw` tại dòng 5 trong ví dụ?

**Trả lời:** `LineNumberTable` có entry `line 5: 8`; các instruction trong đoạn từ offset 8 đến trước entry `line 7: 18` được gán về dòng 5, bao gồm `athrow` tại offset 17.

**Câu 3.** Khi `javac -g:none`, cảnh báo bytecode có thể mất những thông tin gì?

**Trả lời:** Các thuộc tính gỡ lỗi về tên file nguồn, dòng và biến cục bộ có thể bị loại bỏ; analyzer vẫn có thể thấy class/method/opcode nhưng khó chuyển về dòng và tên biến tương ứng.

**Câu 4.** Vì sao cùng một class và PC, IDE có thể mở ra dòng không liên quan?

**Trả lời:** Thường cần kiểm tra liệu IDE đang mở source của đúng artifact/revision, có class được sinh hay biến đổi, và class file có `LineNumberTable` phù hợp hay không.

**Câu 5.** Cảnh báo được gắn đúng vào `InvoiceService.java:87` đã chứng minh có lỗi thật chưa?

**Trả lời:** Chưa. Metadata chỉ ánh xạ vị trí; tính khả thi của cảnh báo phải được kiểm chứng bằng điều kiện đường đi, luồng dữ liệu, hợp đồng API và bằng chứng phù hợp.

## Ghi nhớ

- **Bytecode Java** là chuỗi instruction và cấu trúc trong class file, không phải bản sao từng dòng source.
- **`SourceFile` + `LineNumberTable`** hỗ trợ tra tên file và dòng; **`LocalVariableTable`** giúp giải thích tên biến và phạm vi, còn **`StackMapTable`** phục vụ xác minh kiểu.
- **PC/bytecode offset khác line number**; ánh xạ thường nhiều–một, có thể thiếu hoặc không hoàn toàn trực quan với mã compiler sinh.
- **Cảnh báo tĩnh** chỉ đúng vị trí khi bytecode, metadata và source tương ứng cùng phiên bản; đúng vị trí cũng chưa đủ kết luận lỗi có thể tái hiện.
- Khi cấu hình phân tích Java trong **IDE, build và CI**, hãy kiểm tra artifact thực tế, giữ metadata/mapping cần thiết và đối chiếu đường dữ liệu để đưa ra quyết định sửa lỗi có căn cứ.
