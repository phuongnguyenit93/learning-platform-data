# Verification và kiểm tra tính hợp lệ, an toàn kiểu của bytecode

## Mục tiêu bài học

Trước khi JVM thực thi bytecode, JVM cần xác định class file có đúng định dạng và các lệnh bên trong có tuân thủ quy tắc của máy ảo hay không. Một class file có thể được tạo bởi `javac`, compiler khác, bytecode generator hoặc công cụ instrumentation. Dù nguồn tạo ra là gì, bytecode vẫn phải đáp ứng các ràng buộc về kiểu dữ liệu, operand stack, local variables, nhánh điều khiển và lời gọi phương thức.

Giai đoạn **verification** trong linking kiểm tra những ràng buộc đó. Nó giúp JVM từ chối nhiều dạng bytecode sai cấu trúc hoặc sử dụng kiểu không hợp lệ trước khi mã được thực thi. Hiểu verifier giúp bạn đọc `VerifyError`, phân tích `StackMapTable` và điều tra lỗi do thư viện sinh bytecode hoặc công cụ biến đổi class file gây ra.

Sau bài học, bạn có thể:

- Phân biệt kiểm tra định dạng class file với bytecode verification.
- Giải thích verifier kiểm tra local variables, operand stack và kiểu tại các điểm điều khiển ra sao.
- Đọc vai trò của `StackMapTable`, `max_stack` và `max_locals` trong class file.
- Hiểu vì sao reference chưa khởi tạo trong constructor được verifier theo dõi riêng.
- Nhận diện các nguyên nhân phổ biến của `VerifyError` và chọn cách điều tra phù hợp.
- Phân biệt an toàn kiểu của bytecode với tính đúng đắn nghiệp vụ và bảo mật toàn hệ thống.

## 1. Verification nằm ở đâu trong vòng đời lớp?

Khi JVM cần sử dụng một lớp, lớp đó được nạp và liên kết. Linking gồm ba công việc khái quát: verification, preparation và resolution. Sau khi lớp được chuẩn bị và khởi tạo theo quy tắc Java, JVM mới thực thi các phương thức của lớp khi chương trình gọi chúng.

```mermaid
flowchart TD
    A["Class file được tìm thấy"] --> B["Loading: tạo định nghĩa Class"]
    B --> C["Linking"]
    C --> D["Verification: kiểm tra bytecode"]
    D --> E["Preparation: chuẩn bị dữ liệu static"]
    E --> F["Resolution: phân giải tham chiếu"]
    F --> G["Initialization: chạy khởi tạo static"]
    G --> H["Thực thi phương thức"]
```

Sơ đồ thể hiện thứ tự khái niệm. JVM có thể trì hoãn một số công việc linking, đặc biệt resolution, cho đến khi tham chiếu cần được sử dụng. Vì vậy, thời điểm một lỗi liên kết xuất hiện có thể phụ thuộc đường chạy. Tuy nhiên, bytecode cần được xác minh trước khi JVM cho phép thực thi các lệnh tương ứng.

Hãy phân biệt hai bước đầu:

- **Class file format checking:** kiểm tra class file có cấu trúc nhị phân hợp lệ hay không, ví dụ magic number, phiên bản, constant pool, thuộc tính và độ dài dữ liệu.
- **Bytecode verification:** kiểm tra mã lệnh trong thuộc tính `Code` có tuân thủ quy tắc kiểu và luồng điều khiển của JVM hay không.

Một class file bị sai cấu trúc có thể bị từ chối với `ClassFormatError`. Một class file có cấu trúc đọc được nhưng chứa bytecode vi phạm quy tắc có thể dẫn đến `VerifyError`. Hai lỗi xảy ra ở các tầng kiểm tra khác nhau.

## 2. Verifier cần bảo đảm điều gì?

Bytecode JVM là một tập lệnh có kiểu. Mỗi lệnh quy định loại giá trị mà nó lấy khỏi operand stack, loại giá trị nó đẩy vào stack và cách nó sử dụng local variables hoặc tham chiếu lớp. Verifier phân tích các đường điều khiển để kiểm tra rằng mọi lệnh đều được sử dụng với trạng thái kiểu hợp lệ.

Ví dụ, `iadd` cần hai giá trị kiểu `int` trên operand stack. Nếu bytecode đưa một reference lên stack rồi thực hiện `iadd`, trạng thái đó không hợp lệ. Tương tự, `getfield` cần một reference phù hợp với lớp khai báo trường; `ireturn` chỉ hợp lệ trong phương thức có kiểu trả về tương thích với `int`.

Verifier kiểm tra các nhóm ràng buộc chính:

1. **Cấu trúc lệnh:** opcode hợp lệ, toán hạng hợp lệ và các offset nhánh trỏ đến ranh giới lệnh đúng.
2. **Local variables:** mỗi slot được đọc phải có giá trị đã được thiết lập với kiểu phù hợp trên mọi đường đi có thể đến lệnh đó.
3. **Operand stack:** chiều cao và kiểu các giá trị phải phù hợp với từng opcode; stack không được thiếu toán hạng hoặc vượt giới hạn khai báo.
4. **Luồng điều khiển:** các đường nhánh hợp nhất phải có trạng thái kiểu tương thích; lệnh trả về hoặc ném ngoại lệ phải tuân thủ quy tắc phương thức.
5. **Lời gọi và truy cập thành viên:** receiver, đối số, kiểu trả về và tham chiếu trường/phương thức phải phù hợp với descriptor.
6. **Mảng và reference:** thao tác phải dùng đúng loại reference, chỉ số và kiểu phần tử theo quy tắc bytecode.
7. **Constructor:** reference chưa khởi tạo và `this` chưa hoàn tất constructor phải được sử dụng theo các quy tắc đặc biệt.
8. **Exception handler:** trạng thái kiểu tại điểm vào handler phải hợp lệ và operand stack bắt đầu với exception object thích hợp.

Verification không chạy thử chương trình với mọi dữ liệu đầu vào. Nó phân tích cấu trúc và trạng thái kiểu có thể suy ra từ bytecode; vì thế nó không thể chứng minh chương trình không có bug nghiệp vụ, deadlock, lỗi thuật toán hay truy cập trái phép ở tầng ứng dụng.

## 3. Kiểu dữ liệu mà verifier theo dõi

Verifier không chỉ nhìn tên biến trong mã nguồn. Tên biến có thể không còn trong class file nếu compiler không giữ debug metadata. Thay vào đó, verifier theo dõi kiểu của từng slot local variable và từng value trên operand stack.

Một số nhóm kiểu thường gặp trong mô hình verifier:

| Nhóm | Ví dụ | Ý nghĩa khi xác minh |
|---|---|---|
| Integer | `int`; các kiểu `boolean`, `byte`, `char`, `short` sau khi đưa vào operand stack | Dùng với nhóm lệnh `i*` |
| Float | `float` | Dùng với nhóm lệnh `f*` |
| Long | `long` | Giá trị category 2, chiếm hai slot local variable |
| Double | `double` | Giá trị category 2, chiếm hai slot local variable |
| Reference | instance, array, interface reference | Dùng với `aload`, `getfield`, invoke và các lệnh reference |
| Null | `null` | Có thể được gán cho reference; verifier xử lý riêng khi hợp nhất kiểu |
| Uninitialized reference | Giá trị từ `new` trước khi constructor hoàn tất | Chỉ được dùng theo các quy tắc khởi tạo đặc biệt |
| Top / unusable | Slot chưa có giá trị hợp lệ hoặc không thể sử dụng tại trạng thái hiện tại | Không được đọc như một giá trị thông thường |

Các kiểu nguyên thủy nhỏ như `byte`, `short`, `char` và `boolean` được xử lý trên operand stack theo dạng integer. `long` và `double` là category 2; nhiều kiểu còn lại là category 1. Chi tiết này quan trọng khi đọc các lệnh thao tác stack như `dup`, `dup2`, `pop` và `pop2`.

Ví dụ, phương thức:

```java
static int calculate(int count, long total) {
    int next = count + 1;
    return next;
}
```

Có các local variable slot cho `count`, `total` và `next`. Trong phương thức static, `count` bắt đầu ở slot 0; `long total` chiếm hai slot kế tiếp; `next` dùng slot tiếp theo sau `total`. Verifier phải biết slot nào chứa kiểu integer, slot nào chứa giá trị long và slot nào có thể được đọc ở mỗi lệnh.

## 4. Kiểm tra operand stack và local variables

### 4.1. Mỗi opcode có hợp đồng kiểu

Mỗi opcode có một hợp đồng về trạng thái trước và sau khi thực thi. Ví dụ:

| Opcode | Trạng thái cần có trước lệnh | Kết quả sau lệnh |
|---|---|---|
| `iload_0` | Local slot 0 chứa integer | Đẩy integer lên operand stack |
| `istore_1` | Operand stack có integer ở đỉnh | Lưu integer vào local slot 1 |
| `iadd` | Hai integer ở đỉnh stack | Thay hai integer bằng một integer kết quả |
| `aload_0` | Local slot 0 chứa reference phù hợp | Đẩy reference lên stack |
| `getfield` | Stack có object reference phù hợp | Lấy trường và đẩy giá trị theo descriptor |
| `putfield` | Stack có object reference và giá trị đúng kiểu | Ghi giá trị vào trường |
| `ireturn` | Phương thức trả `int`, stack có integer kết quả | Kết thúc frame và trả integer cho caller |

Ví dụ hợp lệ:

```text
iload_0
iconst_1
iadd
istore_1
```

Hai lệnh đầu đưa hai integer lên stack, `iadd` tạo integer mới, rồi `istore_1` lưu kết quả. Nếu thay `iconst_1` bằng một lệnh tạo reference mà vẫn giữ `iadd`, verifier phát hiện kiểu toán hạng không tương thích.

### 4.2. Local variable phải được khởi tạo trên mọi đường đi

Xét mã Java:

```java
static int choose(boolean condition) {
    int result;
    if (condition) {
        result = 10;
    } else {
        result = 20;
    }
    return result;
}
```

Compiler tạo bytecode sao cho cả hai nhánh đều ghi một integer vào local slot của `result` trước khi lệnh trả về đọc slot đó. Verifier kiểm tra trạng thái tại điểm hợp nhất và xác nhận slot có kiểu integer trên mọi đường đi.

Nếu một nhánh bỏ qua phép gán và vẫn đi đến `ireturn`, bytecode có thể bị từ chối vì local slot chưa có giá trị hợp lệ. Java compiler thông thường đã bắt lỗi biến local chưa khởi tạo ở thời điểm biên dịch; verifier là lớp kiểm tra độc lập ở runtime, đặc biệt quan trọng với class file được tạo hoặc biến đổi ngoài compiler Java.

### 4.3. Giới hạn stack và local variable

Thuộc tính `Code` trong class file khai báo:

- `max_stack`: độ sâu tối đa của operand stack trong phương thức.
- `max_locals`: số slot local variable cần thiết.
- `code_length` và mảng bytecode.
- Exception table và các thuộc tính bổ sung.

Bytecode không được truy cập local slot ngoài phạm vi `max_locals`, hoặc tạo trạng thái stack vượt `max_stack`. Các giới hạn này là một phần cấu trúc mà verifier và JVM sử dụng khi kiểm tra phương thức.

## 5. Kiểm tra các điểm hợp nhất luồng điều khiển

Một phương thức có thể có nhiều đường thực thi. Verifier phải kiểm tra trạng thái kiểu ở mỗi basic block và tại điểm nhiều nhánh đi vào cùng một offset.

Ví dụ:

```java
static Number select(boolean useInteger) {
    Number value;
    if (useInteger) {
        value = Integer.valueOf(10);
    } else {
        value = Double.valueOf(2.5);
    }
    return value;
}
```

Một nhánh đưa `Integer` lên local variable, nhánh kia đưa `Double`. Cả hai đều là subtype của `Number`. Ở điểm hợp nhất, verifier cần một kiểu trạng thái tương thích để lệnh tiếp theo có thể sử dụng local variable như `Number`.

Nếu hai nhánh đưa vào các kiểu không thể hợp nhất theo quy tắc verifier, hoặc một nhánh có stack cao hơn nhánh còn lại, class file có thể không hợp lệ. Trạng thái stack tại điểm hợp nhất phải có chiều cao phù hợp và kiểu tương ứng tương thích theo quy tắc JVM.

```mermaid
flowchart TD
    A["Đọc condition"] --> B{"Nhánh nào?"}
    B -->|"true"| C["Đẩy / lưu Integer"]
    B -->|"false"| D["Đẩy / lưu Double"]
    C --> E["Điểm hợp nhất: kiểu chung tương thích Number"]
    D --> E
    E --> F["Sử dụng như Number và trả về"]
```

Verifier không cần biết biến nguồn có tên `value`. Nó chỉ cần biết trạng thái kiểu của slot hoặc stack value tại offset tương ứng.

## 6. StackMapTable và stack map frame

### 6.1. Vai trò của StackMapTable

Trong class file hiện đại, thuộc tính `StackMapTable` cung cấp các frame mô tả trạng thái kiểu tại những điểm quan trọng của luồng điều khiển, thường là basic block bắt đầu ở đích nhánh hoặc handler. Mỗi frame mô tả kiểu local variables và operand stack tại offset tương ứng.

Thông tin frame giúp verifier kiểm tra bytecode hiệu quả và xác nhận các nhánh hội tụ có trạng thái tương thích. Verifier vẫn phải kiểm tra các lệnh giữa các frame; stack map không phải danh sách khẳng định rằng toàn bộ phương thức đã an toàn.

`StackMapTable` có thể dùng các dạng frame được nén để tránh lặp lại toàn bộ trạng thái local variables ở mỗi điểm. Các dạng thường gặp trong output `javap -v` gồm:

- `same_frame`: trạng thái local giống frame trước và operand stack rỗng.
- `same_locals_1_stack_item_frame`: local giống frame trước, operand stack có một value.
- `append_frame`: thêm một số local so với frame trước.
- `chop_frame`: bỏ một số local ở cuối so với frame trước.
- `full_frame`: mô tả đầy đủ local variables và operand stack.

Tên dạng frame thường xuất hiện trong output phân tích class file. Ở góc nhìn sử dụng, điều quan trọng là frame mô tả trạng thái kiểu tại offset; verifier so sánh nó với trạng thái suy ra khi đi qua các lệnh.

### 6.2. Xem StackMapTable bằng javap

Tạo ví dụ:

```java
public class BranchFrames {
    static Number choose(boolean flag) {
        if (flag) {
            return Integer.valueOf(7);
        }
        return Double.valueOf(3.5);
    }

    static int positiveOrZero(int value) {
        if (value > 0) {
            return value;
        }
        return 0;
    }
}
```

Biên dịch và xem class file:

```bash
javac BranchFrames.java
javap -c -v BranchFrames
```

Trong output, tìm phần `Code` của từng phương thức và các thuộc tính `StackMapTable`. Đối chiếu offset của frame với đích nhảy trong bytecode. Một phương thức đơn giản có thể có rất ít frame; phương thức có nhiều nhánh, handler và kiểu reference phức tạp thường có nhiều thông tin hơn.

Từ Java 6 class file version 50 trở đi, verifier kiểu mới dựa vào stack map frame là cơ chế xác minh chính theo đặc tả; các chi tiết tương thích của version 50 có ngoại lệ lịch sử. Với class file cũ hơn, JVM có thể dùng cơ chế type inference cũ. Khi xử lý bytecode do công cụ tạo ra, hãy đảm bảo frame được tạo hoặc cập nhật phù hợp với class file version mục tiêu.

### 6.3. Vì sao instrumentation dễ gây VerifyError?

Bytecode instrumentation có thể chèn lệnh trước hoặc sau một đoạn mã, đổi vị trí nhánh, thêm handler hoặc thay đổi kiểu trên stack. Nếu công cụ không cập nhật offset và stack map frame nhất quán, verifier có thể phát hiện sự khác biệt giữa trạng thái khai báo và trạng thái suy ra.

Ví dụ, một agent chèn lời gọi logging vào giữa đoạn mã có operand stack đang chứa reference và integer. Nếu lệnh chèn tiêu thụ sai value hoặc không khôi phục stack như trước, các lệnh tiếp theo có thể nhận kiểu không đúng. Nếu frame ở đích nhánh không được tính lại, bytecode cũng có thể bị từ chối dù đoạn mã được chèn trông có vẻ hợp lệ.

## 7. Reference chưa khởi tạo và constructor

Verifier theo dõi reference từ `new` trước khi constructor hoàn tất bằng một trạng thái kiểu đặc biệt. Đây là điểm quan trọng vì đối tượng chưa được khởi tạo đầy đủ không được sử dụng tùy ý như một instance bình thường.

Ví dụ Java:

```java
class Message {
    private final String text;

    Message(String text) {
        this.text = text;
    }
}

class MessageFactory {
    static Message create() {
        return new Message("hello");
    }
}
```

Bytecode của biểu thức tạo đối tượng thường có chuỗi:

```text
new           # Message
dup
ldc           # "hello"
invokespecial # Message.<init>(Ljava/lang/String;)V
astore_1
```

Sau `new`, reference được xem là chưa khởi tạo. `invokespecial` gọi constructor `<init>`. Khi constructor hoàn tất bình thường, reference tương ứng mới trở thành reference đã khởi tạo để sử dụng như đối tượng thông thường.

Trong constructor, `this` ban đầu cũng có trạng thái chưa khởi tạo (`uninitializedThis`). Constructor phải thực hiện lời gọi constructor phù hợp của lớp cha hoặc constructor khác trong cùng lớp theo quy tắc Java/JVM trước khi dùng `this` như một đối tượng đã khởi tạo. Điều này ngăn bytecode truy cập đối tượng trong trạng thái khởi tạo không hợp lệ.

Nếu constructor ném ngoại lệ, reference chưa khởi tạo không thể tiếp tục được dùng trên đường thực thi như thể constructor đã thành công. Verifier có quy tắc riêng cho trạng thái uninitialized và các đường exception phát sinh trong lúc khởi tạo.

## 8. Kiểm tra lời gọi phương thức, trường và mảng

Verifier dùng descriptor trong constant pool để kiểm tra kiểu của toán hạng khi gọi phương thức hoặc truy cập trường. Ví dụ:

```java
class Order {
    long id;

    long id() {
        return id;
    }

    static Order create(long id) {
        Order order = new Order();
        order.id = id;
        return order;
    }
}
```

Với `getfield Order.id:J`, descriptor `J` cho biết giá trị đọc ra là `long`. `putfield` cần một receiver phù hợp và một giá trị long. Khi gọi phương thức, verifier kiểm tra số lượng và kiểu đối số, receiver và kiểu trả về theo method descriptor.

Một số kiểm tra điển hình:

- `invokevirtual` và `invokeinterface` cần receiver reference phù hợp cùng các đối số đúng kiểu.
- `invokestatic` không cần receiver instance; các đối số vẫn phải khớp descriptor.
- `getfield`/`putfield` cần reference đối tượng; `getstatic`/`putstatic` tham chiếu trường static.
- `iaload` cần reference mảng có thành phần integer và chỉ số integer; `aaload` đọc reference từ mảng reference.
- `areturn` cần reference tương thích với kiểu trả về khai báo của phương thức.

Verifier kiểm tra tính hợp lệ kiểu tĩnh của bytecode. Một số điều kiện như reference runtime có phải `null`, chỉ số mảng có nằm trong giới hạn hay kiểu object thực tế có đúng với thao tác hay không vẫn có thể cần kiểm tra khi chạy. Vì vậy bytecode hợp lệ vẫn có thể ném `NullPointerException`, `ArrayIndexOutOfBoundsException` hoặc `ClassCastException` nếu dữ liệu runtime không phù hợp.

## 9. Exception handler cũng phải có trạng thái kiểu hợp lệ

Mỗi phương thức có thể khai báo exception table trong thuộc tính `Code`. Bảng này mô tả vùng bytecode được bảo vệ và handler tương ứng. Verifier kiểm tra các điểm vào handler để bảo đảm trạng thái local variables hợp lệ và operand stack có exception reference theo kiểu handler.

Ví dụ:

```java
static int parse(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

Khi exception handler được kích hoạt, JVM đặt exception object lên operand stack của handler. Bytecode handler có thể lưu nó bằng `astore` rồi xử lý. Stack của handler không đơn giản tiếp tục giữ mọi toán hạng đang có tại lệnh ném ngoại lệ; JVM chuyển sang trạng thái vào handler theo quy tắc exception handling.

Khi công cụ instrumentation thêm handler, cần tính đúng phạm vi bảo vệ, đích handler, kiểu exception và stack map frame. Một handler có offset đúng nhưng frame sai vẫn có thể khiến lớp không qua verification.

## 10. Verification không đồng nghĩa với bảo mật toàn diện

Tên gọi “an toàn kiểu” có thể khiến người học nghĩ verifier chứng minh một ứng dụng hoàn toàn an toàn. Điều đó không đúng. Verification kiểm tra bytecode tuân thủ các quy tắc cấu trúc và kiểu của JVM, góp phần bảo vệ tính toàn vẹn của runtime. Nó không chứng minh rằng:

- Chương trình không có lỗi logic hoặc xử lý sai dữ liệu.
- Ứng dụng không deadlock, không rò rỉ tài nguyên hoặc không dùng CPU quá mức.
- Người dùng chỉ truy cập dữ liệu mà họ được phép xem.
- Thư viện native hoặc mã JNI không làm hỏng bộ nhớ tiến trình.
- Các API được gọi không thực hiện hành động nguy hiểm.
- Ứng dụng chạy trong sandbox bảo mật hoàn chỉnh.

Class loader, module system, quyền của OS, cấu hình runtime và thiết kế ứng dụng đều tham gia vào bức tranh bảo mật. Không dùng việc “bytecode đã verify” làm lý do để chạy mã không tin cậy với quyền hệ thống rộng.

## 11. Lỗi thường gặp liên quan đến verification

| Lỗi | Tầng kiểm tra hoặc nguyên nhân thường gặp |
|---|---|
| `ClassFormatError` | Class file sai cấu trúc, constant pool hoặc thuộc tính không hợp lệ |
| `UnsupportedClassVersionError` | Runtime không hỗ trợ major version của class file |
| `VerifyError` | Bytecode vi phạm quy tắc kiểu, stack, nhánh, constructor hoặc stack map frame |
| `NoSuchMethodError` | Tham chiếu phương thức không tồn tại trong định nghĩa lớp runtime được nạp |
| `NoSuchFieldError` | Tham chiếu trường không tồn tại hoặc không còn tương thích |
| `IllegalAccessError` | Truy cập thành viên không hợp lệ theo quyền truy cập runtime |
| `IncompatibleClassChangeError` | Cách dùng thành viên không tương thích với định nghĩa runtime, ví dụ static/instance |
| `ClassCastException` | Ép kiểu reference thất bại tại runtime dù bytecode đã qua verification |

`VerifyError` thường gắn với bytecode không hợp lệ. Những lỗi linkage như `NoSuchMethodError` hoặc `NoSuchFieldError` có thể xuất hiện khi một class file đã biên dịch với phiên bản thư viện khác phiên bản được nạp lúc chạy. Không gộp tất cả lỗi trên thành một loại “sai bytecode”; hãy xác định chính xác giai đoạn và tham chiếu liên quan.

## 12. Quy trình điều tra VerifyError

Khi ứng dụng báo `java.lang.VerifyError`, hãy giữ lại đầy đủ stack trace và làm theo trình tự:

1. **Xác định lớp bị từ chối.** Đọc tên lớp, loader và thông tin method/bytecode offset trong thông báo nếu có.
2. **Xác định nguồn class file.** Kiểm tra JAR, thư mục build, class loader hoặc công cụ generate/instrument bytecode nào cung cấp lớp.
3. **Xem class file thực tế.** Dùng `javap -c -v` trên đúng class file được nạp, không chỉ xem source code.
4. **Kiểm tra `Code` attribute.** Xem `max_stack`, `max_locals`, bytecode offset, exception table và method descriptor.
5. **Đọc `StackMapTable`.** Đối chiếu frame ở đích nhánh và handler với kiểu suy ra từ các lệnh đi vào.
6. **Kiểm tra constructor và invoke.** Tìm reference chưa khởi tạo, `invokespecial <init>`, receiver và kiểu đối số.
7. **Kiểm tra class file version và toolchain.** Xác nhận JDK target, compiler, bytecode library, agent hoặc framework instrumentation tương thích.
8. **Tạo lại class file tối giản.** Nếu lỗi do code generation, giảm phương thức xuống một ví dụ nhỏ để xác định lệnh hoặc frame làm verifier từ chối.

Các lệnh hữu ích:

```bash
# Xem phiên bản JDK đang dùng
java -version
javac -version

# Xem bytecode và metadata chi tiết của lớp
javap -c -v -p -classpath app.jar com.example.Target

# Yêu cầu JVM xác minh các lớp trong quá trình chạy
java -Xverify:all -cp app.jar com.example.Main
```

`javap` cần trỏ đúng classpath hoặc JAR chứa class file cần kiểm tra. Nếu có nhiều phiên bản cùng tên, hãy xác nhận class loader thực sự nạp bản nào; xem một file khác trên đĩa sẽ không giải thích được lỗi của bản đang chạy.

Không tắt verification để né lỗi trong môi trường thật. Nếu một công cụ tạo bytecode sai, hãy sửa bước sinh hoặc biến đổi bytecode, cập nhật stack map frame và kiểm tra lại class file với đúng phiên bản runtime mục tiêu.

## 13. Bài thực hành: quan sát bytecode và verifier

Tạo file `VerifyDemo.java`:

```java
public class VerifyDemo {
    static Number choose(boolean flag) {
        Number result;
        if (flag) {
            result = Integer.valueOf(7);
        } else {
            result = Double.valueOf(3.5);
        }
        return result;
    }

    static int sumPositive(int[] values) {
        int sum = 0;
        for (int value : values) {
            if (value > 0) {
                sum += value;
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(choose(true));
        System.out.println(sumPositive(new int[] { 2, -1, 4 }));
    }
}
```

Thực hiện:

1. Biên dịch bằng `javac VerifyDemo.java`.
2. Chạy `javap -c -v VerifyDemo` và tìm `Code`, `StackMapTable`, `max_stack`, `max_locals` của các phương thức.
3. Đọc các nhánh trong `choose`. Xác định kiểu reference được tạo ở mỗi nhánh và kiểu tương thích tại điểm trả về.
4. Đọc vòng lặp trong `sumPositive`. Xác định local variable chứa mảng, phần tử hiện tại và tổng; tìm các nhánh điều kiện.
5. Chạy với `java -Xverify:all VerifyDemo` và quan sát chương trình chạy bình thường.
6. Nếu có thư viện instrumentation hoặc bytecode generator trong môi trường thử nghiệm, bật/tắt instrumentation cho lớp này và so sánh class file trước/sau bằng `javap -v`. Không sửa class file production để tạo lỗi thử nghiệm.

Hãy ghi lại một frame và giải thích: offset nào được mô tả, local variable nào có kiểu gì, operand stack có những value nào và vì sao các đường điều khiển đi vào offset đó tương thích.

## Ghi nhớ

Verification là phần của linking, kiểm tra bytecode có tuân thủ quy tắc kiểu và luồng điều khiển của JVM hay không. Verifier theo dõi local variables, operand stack, descriptor, nhánh, exception handler và reference chưa khởi tạo. `StackMapTable` mô tả trạng thái kiểu tại các điểm quan trọng để hỗ trợ xác minh class file hiện đại. `VerifyError` thường yêu cầu kiểm tra đúng class file runtime, bytecode offset và stack map frame. Bytecode qua verification vẫn có thể có lỗi nghiệp vụ hoặc lỗi runtime; an toàn kiểu không phải bảo đảm bảo mật toàn diện.
