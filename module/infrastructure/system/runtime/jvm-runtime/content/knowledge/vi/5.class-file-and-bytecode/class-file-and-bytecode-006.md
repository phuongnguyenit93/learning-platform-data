# Phân biệt `invokevirtual`, `invokeinterface`, `invokestatic` và `invokespecial`

Trong bytecode JVM, bốn lệnh `invokevirtual`, `invokeinterface`, `invokestatic` và `invokespecial` đều gọi phương thức, nhưng chúng biểu diễn bốn kiểu lời gọi khác nhau. Sự khác biệt quan trọng nhất nằm ở việc lời gọi có receiver hay không, JVM chọn phương thức đích theo quy tắc nào và lời gọi có dùng dispatch động hay không.

Hiểu đúng các lệnh này giúp bạn đọc bytecode do `javac` sinh ra, giải thích tính đa hình, phân tích lời gọi `super`, constructor, phương thức `static` và lỗi liên kết khi thay đổi thư viện. Đây là một phần nền tảng của chương **Class file và bytecode** trong module RUNTIME_JVM_RUNTIME, nơi bạn tìm hiểu cách JVM nạp và thực thi class file.

Sau bài học, bạn có thể:

- Giải thích vai trò của bốn opcode và phân biệt lời gọi instance với lời gọi static.
- Mô tả receiver, đối số và giá trị trả về đi qua operand stack như thế nào.
- Giải thích quan hệ giữa constant pool reference, method descriptor, resolution và method selection.
- Dự đoán opcode thường được sinh ra từ lời gọi class, interface, static, constructor và `super`.
- Dùng `javap -c -v` để đối chiếu mã Java với bytecode.
- Nhận diện các lỗi runtime thường gặp khi lời gọi không khớp với class file hoặc cấu trúc lớp thực tế.

## 1. Vì sao JVM có nhiều lệnh gọi phương thức?

Java hỗ trợ nhiều kiểu lời gọi: gọi phương thức instance qua một lớp, gọi qua interface, gọi phương thức `static`, gọi constructor và gọi triển khai của lớp cha. JVM cần biểu diễn rõ loại lời gọi để thực hiện đúng quy tắc phân giải và chọn phương thức.

Ví dụ:

```java
interface Renderer {
    void render();
}

class TextRenderer implements Renderer {
    @Override
    public void render() {
        System.out.println("text");
    }
}

class BaseJob {
    void execute() {
        System.out.println("base");
    }
}

class ReportJob extends BaseJob {
    @Override
    void execute() {
        System.out.println("report");
    }

    static int version() {
        return 1;
    }

    void run(Renderer renderer) {
        renderer.render();
        this.execute();
        super.execute();
        int v = ReportJob.version();
    }
}
```

Trong `run`:

- `renderer.render()` gọi một phương thức instance thông qua kiểu interface.
- `this.execute()` gọi phương thức instance qua kiểu lớp.
- `super.execute()` yêu cầu gọi triển khai của lớp cha theo ngữ nghĩa `super`.
- `ReportJob.version()` gọi phương thức `static`, không cần receiver.

JVM dùng opcode khác nhau cho các trường hợp này. Điểm cần nhớ là opcode được chọn dựa trên ngữ nghĩa lời gọi và kiểu tham chiếu tại thời điểm biên dịch; đối với lời gọi instance động, lớp thực tế của receiver còn ảnh hưởng đến phương thức được chọn lúc chạy.

## 2. Bảng so sánh nhanh

| Opcode | Loại tham chiếu trong constant pool | Receiver trên operand stack? | Cách chọn phương thức điển hình |
|---|---|---:|---|
| `invokevirtual` | `CONSTANT_Methodref` | Có | Dựa trên lớp runtime của receiver và quy tắc chọn phương thức của lớp. |
| `invokeinterface` | `CONSTANT_InterfaceMethodref` | Có | Dựa trên lớp runtime của receiver và việc lớp đó hiện thực interface. |
| `invokestatic` | `CONSTANT_Methodref` hoặc `CONSTANT_InterfaceMethodref` trong class file phù hợp | Không | Gọi phương thức `static` đã được phân giải; không có virtual dispatch. |
| `invokespecial` | `CONSTANT_Methodref` hoặc `CONSTANT_InterfaceMethodref` trong class file phù hợp | Có | Dùng quy tắc gọi đặc biệt, như constructor, lời gọi lớp cha hoặc interface-super. |

Nhìn theo mục đích:

- `invokevirtual`: gọi phương thức instance qua lớp.
- `invokeinterface`: gọi phương thức instance qua interface.
- `invokestatic`: gọi phương thức tĩnh.
- `invokespecial`: gọi theo ngữ nghĩa đặc biệt, thường gặp ở constructor và lời gọi `super`.

`invokevirtual` và `invokeinterface` thường được gọi là các lệnh invocation có dispatch động. `invokestatic` và `invokespecial` không thực hiện kiểu chọn implementation theo receiver như hai lệnh đó.

## 3. Dữ liệu lời gọi đi qua operand stack

Trước khi JVM thực hiện một lời gọi, bytecode đã đánh giá receiver và các đối số theo thứ tự của biểu thức Java rồi đẩy chúng lên operand stack của frame gọi.

Với ba lệnh gọi instance (`invokevirtual`, `invokeinterface`, `invokespecial`), stack chứa:

1. Receiver (`objectref`).
2. Các đối số theo thứ tự tham số trong method descriptor.

Receiver được đẩy trước các đối số; đối số cuối cùng thường nằm trên đỉnh stack ngay trước lệnh gọi. Với `invokestatic`, stack chỉ chứa các đối số vì không có receiver.

Ví dụ, descriptor:

```text
(Ljava/lang/String;I)Z
```

biểu diễn phương thức nhận một `String`, một `int` và trả về `boolean`. Với lời gọi instance, operand stack trước lệnh gọi có receiver, rồi giá trị `String`, rồi giá trị `int`. Với lời gọi static, stack chỉ có `String` và `int`.

Khi lời gọi hoàn tất, các receiver/đối số đã tiêu thụ khỏi operand stack của frame gọi. Nếu phương thức trả về giá trị, giá trị đó được đẩy lên operand stack của caller; nếu trả về `void`, không có giá trị kết quả được đẩy.

`long` và `double` là kiểu giá trị hai slot trong mô hình operand stack. Vì vậy, khi tính kích thước đối số trong một số metadata bytecode, cần đếm slot chứ không chỉ đếm số tham số. Điều này đặc biệt quan trọng với byte `count` của lệnh `invokeinterface`.

## 4. `invokevirtual`: gọi phương thức instance qua lớp

`invokevirtual` được dùng phổ biến khi mã Java gọi phương thức instance thông qua một kiểu lớp. Lệnh tham chiếu đến một phương thức trong constant pool bằng `CONSTANT_Methodref`, gồm lớp sở hữu tham chiếu, tên phương thức và descriptor.

Ví dụ:

```java
class Animal {
    void speak() {
        System.out.println("animal");
    }
}

class Dog extends Animal {
    @Override
    void speak() {
        System.out.println("dog");
    }
}

Animal animal = new Dog();
animal.speak();
```

Kiểu khai báo của biến `animal` là `Animal`, nên bytecode tham chiếu phương thức `Animal.speak`. Nhưng object thực tế là `Dog`. Khi thực hiện `invokevirtual`, JVM chọn implementation phù hợp dựa trên lớp runtime của receiver; kết quả là `Dog.speak()` được gọi.

Quá trình khái quát:

1. JVM phân giải symbolic reference trong constant pool để xác định phương thức được tham chiếu.
2. Lệnh lấy receiver từ operand stack.
3. JVM xét lớp runtime của receiver và áp dụng quy tắc method selection.
4. Phương thức được chọn được thực thi.

Đây là cơ chế hỗ trợ overriding và đa hình trong Java. Nếu receiver là `null`, lời gọi sẽ ném `NullPointerException` khi thực hiện.

### Overload và override khác nhau ở đâu?

- **Overload** được quyết định khi biên dịch dựa trên kiểu khai báo, danh sách đối số và method descriptor. JVM nhận một symbolic reference đã ghi tên và descriptor cụ thể.
- **Override** được chọn khi chạy đối với lời gọi instance động, dựa trên lớp thực tế của receiver.

Ví dụ, nếu `Dog` có thêm `speak(String language)` thì compiler chọn overload theo kiểu và đối số trong mã nguồn. `invokevirtual` sau đó áp dụng dispatch cho descriptor đã chọn; nó không tự tìm lại overload theo kiểu object runtime.

### Lưu ý về phương thức private

Quy tắc bytecode và lựa chọn opcode cho private instance method đã có những chi tiết thay đổi theo phiên bản class file và quy tắc truy cập, đặc biệt khi JVM hỗ trợ nestmate. Vì vậy, không nên kết luận rằng cứ thấy modifier `private` là luôn có một opcode duy nhất. Khi cần biết compiler cụ thể đã sinh gì, hãy kiểm tra bằng `javap`.

## 5. `invokeinterface`: gọi phương thức instance qua interface

`invokeinterface` biểu diễn lời gọi phương thức instance thông qua một interface. Constant pool reference là `CONSTANT_InterfaceMethodref`, chứa interface, tên phương thức và descriptor.

Ví dụ:

```java
interface Storage {
    void save(String value);
}

class FileStorage implements Storage {
    @Override
    public void save(String value) {
        System.out.println("save to file: " + value);
    }
}

Storage storage = new FileStorage();
storage.save("report");
```

Compiler ghi tham chiếu đến `Storage.save(String)` và dùng `invokeinterface`. Khi chạy, JVM xét lớp runtime của receiver (`FileStorage`) để chọn implementation phù hợp.

### Interface có default method

Từ Java 8, interface có thể khai báo `default` method:

```java
interface Auditable {
    default void audit() {
        System.out.println("default audit");
    }
}

class OrderService implements Auditable {
}

Auditable service = new OrderService();
service.audit();
```

Lời gọi qua biến kiểu `Auditable` vẫn dùng `invokeinterface`. Nếu lớp thực tế không cung cấp override, quy tắc method selection có thể chọn default method phù hợp từ interface. Nếu không tìm được implementation cụ thể hợp lệ, runtime có thể ném `AbstractMethodError`; trường hợp có xung đột phương thức hoặc cấu trúc class/interface không tương thích có thể dẫn đến lỗi liên kết khác.

### Hai byte cuối trong lệnh `invokeinterface`

Trong định dạng bytecode, `invokeinterface` có dạng khái quát:

```text
invokeinterface indexbyte1 indexbyte2 count 0
```

- Hai byte `indexbyte1` và `indexbyte2` tạo chỉ số constant pool.
- `count` là số slot đối số được dùng, bao gồm cả receiver; `long` và `double` đóng góp hai slot.
- Byte cuối được dành riêng và phải bằng `0`.

Trong đầu ra `javap`, bạn thường thấy cách hiển thị ngắn như `invokeinterface #... , 2`, tùy phiên bản công cụ. Giá trị `2` trong ví dụ một receiver cộng một tham số tham chiếu là số slot, không phải số tham số Java thuần túy.

## 6. `invokestatic`: gọi phương thức static

`invokestatic` gọi phương thức `static`. Không có receiver trên operand stack; chỉ có các đối số của phương thức. Phương thức được xác định từ symbolic reference đã phân giải, không phụ thuộc lớp runtime của một object receiver.

Ví dụ:

```java
class Converter {
    static int toNumber(String value) {
        return Integer.parseInt(value);
    }
}

int result = Converter.toNumber("42");
```

Bytecode dùng `invokestatic` cho lời gọi `Converter.toNumber`. Phương thức `static` không được override theo cơ chế virtual dispatch. Nếu lớp con khai báo static method cùng chữ ký, đó là *method hiding*; việc chọn phương thức dựa trên kiểu tham chiếu được dùng khi biên dịch.

### Static method trong interface

Interface cũng có thể khai báo static method từ Java 8:

```java
interface IdFactory {
    static String create() {
        return "ID-1";
    }
}

String id = IdFactory.create();
```

Lời gọi này dùng `invokestatic`. Trong class file phù hợp, tham chiếu đến static method của interface là `CONSTANT_InterfaceMethodref`. Điều này cho thấy không phải mọi `invokestatic` đều tham chiếu đến `CONSTANT_Methodref` của một class.

### Khởi tạo class/interface

Trước khi phương thức static được gọi, JVM bảo đảm class hoặc interface khai báo phương thức đã được khởi tạo theo quy tắc initialization của JVMS nếu chưa được khởi tạo. Vì vậy, một lời gọi `invokestatic` có thể là điểm kích hoạt static initializer (`<clinit>`) của kiểu khai báo phương thức đã phân giải.

Nếu quá trình khởi tạo thất bại, lỗi có thể xuất hiện trước hoặc trong lúc thực hiện lời gọi, thường liên quan đến `ExceptionInInitializerError` hoặc trạng thái khởi tạo lớp không thành công ở lần truy cập sau. Đây là một khác biệt quan trọng so với lời gọi instance thông thường.

## 7. `invokespecial`: lời gọi theo ngữ nghĩa đặc biệt

`invokespecial` gọi một phương thức instance theo quy tắc đặc biệt thay vì dispatch thông thường theo lớp runtime của receiver. Những trường hợp tiêu biểu gồm:

- Gọi constructor `<init>`.
- Gọi phương thức của lớp cha bằng `super.method()`.
- Gọi default method của interface cha trực tiếp bằng `InterfaceName.super.method()`.
- Một số dạng lời gọi private instance method theo quy tắc class file và JVM tương ứng.

### 7.1. Gọi constructor

Ví dụ:

```java
class Connection {
    Connection() {
        System.out.println("created");
    }
}

Connection connection = new Connection();
```

Bytecode thường có dạng minh họa:

```text
new           #...  // class Connection
dup
invokespecial #...  // Method Connection."<init>":()V
```

- `new` tạo một tham chiếu object chưa khởi tạo theo trạng thái verifier.
- `dup` giữ lại một bản tham chiếu để sau khi constructor chạy, biểu thức `new Connection()` vẫn có object reference làm kết quả.
- `invokespecial` gọi `<init>` của lớp được chỉ định.

Constructor không được gọi bằng `invokevirtual`; constructor không phải phương thức instance thông thường và không tham gia override. Trong Java, `this(...)` và `super(...)` ở đầu constructor cũng được biên dịch thành lời gọi constructor đặc biệt.

`<clinit>` là phương thức khởi tạo class do JVM quản lý; mã Java không gọi nó trực tiếp bằng `invokespecial`. Đừng nhầm `<init>` với `<clinit>`.

### 7.2. Gọi phương thức lớp cha bằng `super`

```java
class Parent {
    void print() {
        System.out.println("parent");
    }
}

class Child extends Parent {
    @Override
    void print() {
        System.out.println("child");
    }

    void printParent() {
        super.print();
    }
}
```

`super.print()` cần gọi triển khai của `Parent`. Nếu dùng dispatch động thông thường, receiver có lớp runtime `Child` có thể chọn lại `Child.print()`. `invokespecial` áp dụng quy tắc special selection để thực hiện đúng ý nghĩa của `super`.

### 7.3. Gọi default method của interface cha

```java
interface Named {
    default String name() {
        return "named";
    }
}

class User implements Named {
    String inheritedName() {
        return Named.super.name();
    }
}
```

`Named.super.name()` là lời gọi đến default method của superinterface trực tiếp. Trong class file phù hợp, compiler dùng `invokespecial` với tham chiếu interface method. Quy tắc này khác với gọi `user.name()` thông thường qua biến kiểu `Named`, vốn dùng `invokeinterface`.

### 7.4. Receiver vẫn tồn tại

`invokespecial` là lời gọi instance nên có receiver trên operand stack, cùng các đối số. Khi receiver là `null` trong một lời gọi không phải constructor, lệnh có thể ném `NullPointerException`. Khác biệt chính với `invokevirtual`/`invokeinterface` là quy tắc chọn đích gọi, không phải việc có hay không có receiver.

## 8. Method descriptor và constant pool reference

Các opcode invocation không chứa tên phương thức và kiểu tham số dưới dạng chuỗi trực tiếp trong lệnh. Thay vào đó, lệnh tham chiếu đến một entry trong constant pool của class file.

Ví dụ descriptor:

| Descriptor | Ý nghĩa |
|---|---|
| `()V` | Không tham số, trả về `void`. |
| `(I)I` | Nhận `int`, trả về `int`. |
| `(Ljava/lang/String;)Z` | Nhận `String`, trả về `boolean`. |
| `(JD)Ljava/lang/String;` | Nhận `long` và `double`, trả về `String`. |
| `([B)[B` | Nhận byte array, trả về byte array. |

Constant pool reference xác định symbolic owner, tên và descriptor. JVM thực hiện **method resolution** để xác định phương thức mà tham chiếu biểu tượng chỉ đến. Với lệnh có dispatch động, JVM tiếp tục thực hiện **method selection** dựa trên receiver và quy tắc của opcode.

Phân biệt hai khái niệm:

- **Resolution:** giải quyết tham chiếu biểu tượng trong constant pool thành phương thức cụ thể theo quy tắc JVMS.
- **Selection:** chọn phương thức thực thi cho một lời gọi instance dựa trên receiver và quy tắc invocation tương ứng.

Đây là lý do cùng một phương thức biểu tượng có thể dẫn đến implementation khác nhau khi receiver có lớp runtime khác nhau đối với `invokevirtual` hoặc `invokeinterface`.

### Kiểu constant pool reference theo opcode

| Opcode | Constant pool entry thường dùng |
|---|---|
| `invokevirtual` | `CONSTANT_Methodref` |
| `invokeinterface` | `CONSTANT_InterfaceMethodref` |
| `invokestatic` | `CONSTANT_Methodref`; `CONSTANT_InterfaceMethodref` cho static interface method trong class file phù hợp. |
| `invokespecial` | `CONSTANT_Methodref`; `CONSTANT_InterfaceMethodref` cho một số lời gọi interface đặc biệt như interface-super trong class file phù hợp. |

Các khả năng liên quan đến interface method reference phụ thuộc class-file version. Từ Java 8, class file hỗ trợ static và default interface method nên quy tắc constant pool và invocation được mở rộng tương ứng.

## 9. Ví dụ tổng hợp và cách đọc bằng `javap`

Xét mã nguồn:

```java
interface Encoder {
    byte[] encode(String text);

    static Encoder utf8() {
        return new Utf8Encoder();
    }
}

class Utf8Encoder implements Encoder {
    @Override
    public byte[] encode(String text) {
        return text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}

class BaseTask {
    void process() {
        System.out.println("base process");
    }
}

class ExportTask extends BaseTask {
    @Override
    void process() {
        System.out.println("export process");
    }

    void run(Encoder encoder) {
        byte[] first = encoder.encode("hello");
        this.process();
        super.process();
        Encoder selected = Encoder.utf8();
    }
}
```

Biên dịch và xem bytecode:

```bash
javac ExportTask.java
javap -c -p ExportTask
javap -c -p Encoder
javap -c -p Utf8Encoder
```

Đầu ra thực tế phụ thuộc phiên bản compiler và cách sắp xếp constant pool. Một phần bytecode trong `ExportTask.run` có thể có dạng khái quát:

```text
aload_1
ldc           #...  // String hello
invokeinterface #..., 2
astore_2

aload_0
invokevirtual #...  // Method process:()V

aload_0
invokespecial #...  // Method BaseTask.process:()V

invokestatic  #...  // InterfaceMethod Encoder.utf8:()LEncoder;
astore_3
return
```

Đọc từng đoạn:

1. `aload_1` đẩy receiver `encoder`; `ldc` đẩy chuỗi `hello`; `invokeinterface` gọi `Encoder.encode(String)`. Count `2` là một slot receiver cộng một slot tham số `String`.
2. `aload_0` đẩy `this`; `invokevirtual` gọi `process()` theo quy tắc instance dispatch.
3. `aload_0` đẩy `this`; `invokespecial` gọi triển khai `BaseTask.process()` theo ngữ nghĩa `super`.
4. `invokestatic` gọi static method của interface `Encoder`; không có receiver trên stack. Kết quả tham chiếu được lưu vào local variable bằng `astore_3`.

Để xem constructor, kiểm tra bytecode của `Utf8Encoder`:

```text
new           #...  // class Utf8Encoder
dup
invokespecial #...  // Method Utf8Encoder."<init>":()V
```

Các chỉ số `#...` chỉ là vị trí minh họa. Hãy đọc constant pool trong đầu ra `javap -v` của chính class file để biết entry cụ thể.

## 10. Lỗi runtime có thể phát sinh từ lời gọi phương thức

Khi class file được biên dịch với một phiên bản thư viện nhưng chạy cùng một thư viện đã thay đổi, symbolic reference có thể không còn tương thích. Lỗi thường xuất hiện khi JVM phân giải hoặc thực thi lời gọi.

| Lỗi | Nguyên nhân thường gặp |
|---|---|
| `NullPointerException` | Receiver của lời gọi instance là `null`. |
| `NoSuchMethodError` | Không tìm thấy phương thức tương ứng với owner, tên và descriptor mà class file tham chiếu. |
| `AbstractMethodError` | Phương thức được chọn không có implementation cụ thể phù hợp trong runtime class hierarchy. |
| `IncompatibleClassChangeError` | Cấu trúc class/interface hoặc kiểu static/instance của phương thức không khớp với kỳ vọng trong bytecode. |
| `IllegalAccessError` | Phương thức tồn tại nhưng quyền truy cập runtime không cho phép lời gọi theo class file. |
| `VerifyError` | Bytecode không vượt qua kiểm tra tính hợp lệ, ví dụ kiểu trên operand stack hoặc trạng thái object chưa khởi tạo không phù hợp. |
| `ExceptionInInitializerError` | Static initialization thất bại trong quá trình kích hoạt lời gọi static hoặc active use khác. |

Ví dụ, nếu một thư viện thay phương thức instance thành static nhưng ứng dụng cũ vẫn chứa opcode gọi instance, JVM có thể ném `IncompatibleClassChangeError`. Nếu phương thức bị xóa hoặc descriptor thay đổi, có thể gặp `NoSuchMethodError`.

Để điều tra, hãy ghi nhận đầy đủ stack trace, phiên bản JDK, phiên bản JAR và class loader đã nạp class. Dùng `javap -c -v` trên class file đang chạy để kiểm tra symbolic owner, descriptor và opcode. Đừng chỉ kiểm tra mã nguồn mới nhất trong repository; tiến trình có thể đang chạy một artifact khác.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `invokevirtual` và `invokeinterface` khác nhau ở chỗ một lệnh có dispatch động còn lệnh kia không. | Cả hai đều hỗ trợ dispatch động; khác nhau ở loại symbolic reference và quy tắc invocation qua class hay interface. |
| `invokestatic` có receiver giống lời gọi instance. | Không. Stack chỉ chứa các đối số; không có `objectref`. |
| Gọi `super.method()` dùng `invokevirtual`. | Thông thường dùng `invokespecial` để giữ ngữ nghĩa gọi triển khai lớp cha. |
| Constructor là một phương thức instance thông thường. | `<init>` là instance initialization method và được gọi bằng `invokespecial`; nó không tham gia override. |
| Static method được override theo runtime class. | Static method được hide; lựa chọn dựa trên kiểu tham chiếu ở thời điểm biên dịch. |
| `invokeinterface` chỉ gọi abstract method. | Nó có thể dẫn đến implementation của class hoặc default method phù hợp. |
| Constant pool lưu địa chỉ máy cố định của phương thức. | Nó lưu symbolic reference và descriptor; JVM thực hiện resolution và có thể dùng cơ chế runtime nội bộ. |
| `invokeinterface` count là số tham số Java. | Count tính số slot đối số, gồm receiver; `long` và `double` chiếm hai slot. |
| Mã nguồn luôn ánh xạ một-một sang opcode giống nhau ở mọi compiler. | Compiler, class-file version và ngữ nghĩa truy cập có thể ảnh hưởng bytecode; hãy xác minh bằng `javap`. |

## 12. Quy trình đọc một lời gọi trong bytecode

Khi gặp một opcode invocation trong `javap`, hãy đọc theo trình tự sau:

1. **Xác định opcode.** Đó là `invokevirtual`, `invokeinterface`, `invokestatic` hay `invokespecial`?
2. **Tìm constant pool entry.** Dùng `javap -v` để xác định `Methodref` hay `InterfaceMethodref`, symbolic owner, tên và descriptor.
3. **Đọc descriptor.** Xác định kiểu và số lượng tham số, kiểu trả về và số slot nếu cần.
4. **Theo dõi operand stack.** Xác định receiver có được đẩy không, đối số đến từ lệnh nào và kết quả được lưu hoặc sử dụng ở đâu.
5. **Xác định quy tắc chọn đích.** Với `invokevirtual`/`invokeinterface`, xem kiểu runtime của receiver; với `invokestatic`, xem static method đã phân giải; với `invokespecial`, xác định constructor, `super`, interface-super hoặc trường hợp special khác.
6. **Đối chiếu class file và runtime.** Nếu có lỗi, xác nhận đúng JAR, class loader, JDK và phiên bản thư viện thực tế.

## 13. Tự kiểm tra

**Tình huống 1:** `Shape shape = new Circle(); shape.draw();` thường dùng opcode nào nếu `draw` là phương thức instance được khai báo trong class `Shape`?

**Gợi ý:** `invokevirtual`. Symbolic reference dựa trên kiểu lớp `Shape`; method selection có thể chọn `Circle.draw()` theo lớp runtime của receiver.

**Tình huống 2:** `List<String> names = new ArrayList<>(); names.add("A");` thường dùng opcode nào cho `add`?

**Gợi ý:** `invokeinterface`, vì lời gọi được thực hiện qua kiểu khai báo `List`.

**Tình huống 3:** `Math.max(3, 7)` thường dùng opcode nào?

**Gợi ý:** `invokestatic`, vì `max` là static method và không có receiver.

**Tình huống 4:** Trong constructor lớp con, `super()` được gọi bằng opcode nào?

**Gợi ý:** `invokespecial`, vì đây là lời gọi constructor đặc biệt.

**Tình huống 5:** Một static method trong interface được gọi bằng `InterfaceName.create()`. Opcode nào phù hợp?

**Gợi ý:** `invokestatic`; constant pool reference có thể là `CONSTANT_InterfaceMethodref` trong class file phù hợp.

**Tình huống 6:** Một lời gọi `invokeinterface` nhận receiver là `null`. Điều gì xảy ra?

**Gợi ý:** JVM ném `NullPointerException` khi thực hiện lời gọi.

## Kết luận

Bốn opcode invocation thể hiện bốn kiểu gọi phương thức với quy tắc khác nhau. `invokevirtual` và `invokeinterface` gọi phương thức instance với dispatch dựa trên receiver; `invokestatic` gọi phương thức tĩnh mà không cần receiver; `invokespecial` thực hiện những lời gọi đặc biệt như constructor và `super`. Đọc được opcode cùng constant pool reference, descriptor và operand stack giúp bạn hiểu bytecode thực sự làm gì, giải thích đa hình và phát hiện lỗi tương thích giữa class file với thư viện runtime.
