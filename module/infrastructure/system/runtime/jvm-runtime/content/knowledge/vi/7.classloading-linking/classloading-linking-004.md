# Resolution và chuyển tham chiếu tượng trưng thành liên kết runtime

Trong class file, bytecode thường không chứa địa chỉ máy của lớp, field hay method mà nó sử dụng. Thay vào đó, bytecode tham chiếu đến các mục trong **constant pool**. Những mục này lưu tên lớp, tên thành viên và descriptor theo dạng ký hiệu (symbolic reference). Khi lớp được nạp và liên kết, JVM phải xác định tham chiếu đó trỏ đến kiểu hoặc thành viên thực tế nào trong môi trường runtime. Quá trình này được gọi là **resolution** (phân giải tham chiếu).

Resolution là một phần của linking. Nó kết nối thông tin trong class file với các lớp và thành viên đã được JVM nạp, đồng thời kiểm tra các điều kiện như loại lớp, sự tồn tại của thành viên và quyền truy cập. Nếu thư viện lúc biên dịch khác thư viện lúc chạy, một symbolic reference có thể không còn hợp lệ và gây ra các lỗi như `NoSuchMethodError`, `NoSuchFieldError` hoặc `IncompatibleClassChangeError`.

Hiểu resolution giúp đọc constant pool, phân tích lỗi tương thích thư viện, giải thích ảnh hưởng của class loader và phân biệt việc nạp lớp, liên kết, khởi tạo lớp với dispatch phương thức.

## 1. Symbolic reference là gì?

Giả sử ứng dụng có hai lớp:

~~~java
package com.example;

public class PriceService {
    public long calculate(long amount, int taxPercent) {
        return amount + amount * taxPercent / 100;
    }
}
~~~

~~~java
package com.example;

public class Checkout {
    public long total(PriceService service, long amount) {
        return service.calculate(amount, 8);
    }
}
~~~

Khi biên dịch `Checkout`, compiler ghi một tham chiếu đến phương thức `calculate` trong constant pool. Tham chiếu đó mô tả:

- Lớp sở hữu: `com/example/PriceService`.
- Tên phương thức: `calculate`.
- Descriptor: `(JI)J`, nghĩa là nhận `long`, `int` và trả về `long`.

Một entry `CONSTANT_Methodref` liên kết `CONSTANT_Class` với `CONSTANT_NameAndType`. Nó không lưu địa chỉ mã máy hoặc địa chỉ đối tượng. Nó là mô tả ký hiệu để JVM tìm và kiểm tra phương thức phù hợp khi liên kết.

~~~mermaid
flowchart TD
    A["Bytecode invoke... #index"] --> B["CONSTANT_Methodref"]
    B --> C["CONSTANT_Class"]
    B --> D["CONSTANT_NameAndType"]
    C --> E["Internal class name"]
    D --> F["Method name"]
    D --> G["Method descriptor"]
    E --> H["Tìm lớp trong namespace của class loader"]
    F --> I["Tìm thành viên phù hợp"]
    G --> I
    H --> J["Kiểu runtime được phân giải"]
    I --> K["Method runtime được phân giải"]
    J --> L["Liên kết và kiểm tra truy cập"]
    K --> L
~~~

Tên và descriptor phải khớp theo quy tắc JVM. Chỉ có cùng tên phương thức là chưa đủ; overload có descriptor khác nhau là các phương thức khác nhau đối với liên kết bytecode.

## 2. Resolution nằm ở đâu trong quá trình linking?

Vòng đời lớp thường được mô tả qua ba giai đoạn lớn:

1. **Loading:** JVM tìm biểu diễn bytecode và tạo biểu diễn runtime của lớp.
2. **Linking:** JVM xác minh, chuẩn bị và phân giải các tham chiếu.
3. **Initialization:** JVM thực thi các bộ khởi tạo tĩnh của lớp.

Trong linking, có ba bước khái niệm:

- **Verification:** kiểm tra cấu trúc class file và tính hợp lệ của bytecode.
- **Preparation:** tạo cấu trúc cho các biến static và gán giá trị mặc định theo kiểu.
- **Resolution:** chuyển symbolic reference trong runtime constant pool thành liên kết đến lớp, field, method hoặc kiểu runtime tương ứng.

~~~mermaid
flowchart TD
    A["Class file"] --> B["Loading"]
    B --> C["Linking"]
    C --> D["Verification"]
    D --> E["Preparation"]
    E --> F["Resolution"]
    F --> G["Initialization"]
    G --> H["Sử dụng lớp và thành viên"]
~~~

Đây là cách trình bày logic. Đặc tả JVM cho phép một số công việc resolution được thực hiện sớm hoặc trì hoãn đến khi cần. Vì vậy, không phải mọi symbolic reference đều nhất thiết được phân giải ngay khi class loader đọc xong một class file.

### Resolution không đồng nghĩa với initialization

Resolution xác định symbolic reference trỏ đến lớp hoặc thành viên nào. Initialization thực thi các initializer tĩnh của lớp. Hai hoạt động có quan hệ nhưng khác nhau:

- JVM có thể nạp và phân giải một lớp mà chưa chạy static initializer của lớp đó.
- Một lệnh sử dụng chủ động như `new`, `getstatic`, `putstatic` hoặc `invokestatic` có thể kích hoạt initialization theo quy tắc Java.
- Một class literal như `PriceService.class` hoặc việc kiểm tra kiểu không đồng nghĩa với việc chạy static initializer.

Khi điều tra lỗi, cần phân biệt lỗi resolution như `NoSuchMethodError` với lỗi trong static initializer như `ExceptionInInitializerError`.

## 3. Runtime constant pool

Mỗi lớp hoặc interface có một runtime constant pool trong biểu diễn runtime của nó. Runtime constant pool được xây dựng từ constant pool của class file khi lớp hoặc interface được tạo trong JVM.

Runtime constant pool chứa thông tin cần cho thực thi, bao gồm:

- Hằng số nguyên thủy và chuỗi.
- Tham chiếu ký hiệu đến lớp, interface, field và method.
- Thông tin method handle và method type.
- Hằng động và call site động.

Trong quá trình resolution, JVM có thể thay thế hoặc bổ sung trạng thái liên kết cho các mục tham chiếu. Chi tiết cách lưu cache, con trỏ hoặc cấu trúc đã phân giải là phụ thuộc triển khai. Không nên coi index constant pool trong class file là địa chỉ runtime ổn định.

Ví dụ một lệnh:

~~~text
invokevirtual #18
~~~

`#18` là index của một mục trong constant pool của lớp chứa bytecode. Mục đó có thể là `CONSTANT_Methodref`, mô tả lớp, tên và descriptor của phương thức cần gọi. JVM phân giải tham chiếu này theo class loader và quy tắc method resolution.

## 4. JVM phân giải tham chiếu lớp như thế nào?

Một `CONSTANT_Class` chứa tên nội bộ (internal name) của lớp hoặc kiểu mảng. Khi cần phân giải, JVM xác định kiểu tương ứng trong namespace của class loader gắn với lớp đang tham chiếu.

Ví dụ:

~~~text
CONSTANT_Class
  name = "com/example/PriceService"
~~~

JVM cần xác định lớp `com.example.PriceService` nào được định nghĩa trong ngữ cảnh class loader đó. Quá trình có thể yêu cầu class loader nạp lớp nếu lớp chưa được nạp. Nếu lớp không thể được tìm thấy hoặc định nghĩa hợp lệ, resolution thất bại.

### 4.1. Class identity phụ thuộc class loader

Trong Java, hai lớp có cùng binary name nhưng được định nghĩa bởi hai class loader khác nhau có thể là hai kiểu runtime khác nhau.

Có thể hình dung danh tính của một lớp bằng cặp:

~~~text
(binary name, defining class loader)
~~~

Ví dụ, hai plugin có thể cùng chứa `com.example.PluginConfig`. Nếu mỗi plugin được nạp bởi một defining class loader riêng, hai kiểu `PluginConfig` không tự động tương thích với nhau chỉ vì tên giống nhau.

Điều này rất quan trọng trong máy chủ ứng dụng, hệ thống plugin, hot reload và môi trường chạy nhiều phiên bản thư viện. Một lỗi ép kiểu hoặc `ClassCastException` có thể hiển thị cùng tên lớp ở cả hai phía nhưng khác class loader.

### 4.2. Initiating loader và defining loader

Class loader gọi `loadClass` và khởi động quá trình tìm lớp được gọi là initiating loader. Class loader thực sự tạo định nghĩa runtime của lớp bằng `defineClass` được gọi là defining loader.

Do cơ chế delegation, một loader con có thể yêu cầu loader cha nạp lớp. Khi đó, loader con là initiating loader nhưng loader cha là defining loader. Việc phân biệt hai vai trò này giúp giải thích vì sao một lớp được yêu cầu từ plugin nhưng lại được định nghĩa bởi loader dùng chung.

### 4.3. Ràng buộc giữa các class loader

JVM có các loading constraint để bảo đảm những kiểu được dùng ở các ranh giới phương thức tương thích theo quy tắc định danh lớp. Ví dụ, hai loader có thể cùng cần đồng thuận rằng kiểu tham số `com.example.Message` của một phương thức có cùng định nghĩa runtime.

Nếu các loader định nghĩa cùng tên kiểu theo cách xung đột với ràng buộc này, JVM có thể ném `LinkageError`. Cơ chế này ngăn bytecode được liên kết với các định nghĩa kiểu không nhất quán.

## 5. Phân giải tham chiếu field

Một `CONSTANT_Fieldref` gồm:

- `class_index`: lớp hoặc interface được nêu trong symbolic reference.
- `name_and_type_index`: tên field và field descriptor.

JVM tìm field theo tên và descriptor, bắt đầu từ lớp được tham chiếu. Quy tắc tìm kiếm không chỉ giới hạn ở những field được khai báo trực tiếp trong lớp đó.

Quy trình khái quát:

1. Nếu lớp hiện tại khai báo field có tên và descriptor khớp, chọn field đó.
2. Nếu không, tìm trong các superinterface trực tiếp và các superinterface của chúng theo quy tắc resolution.
3. Nếu chưa tìm thấy, tiếp tục tìm trong superclass.
4. Nếu không có field phù hợp, ném `NoSuchFieldError`.

Thứ tự và quy tắc đầy đủ được quy định trong đặc tả JVM; sơ đồ trên giúp hình dung việc tìm kiếm qua lớp, interface và lớp cha.

Ví dụ:

~~~java
interface HasCode {
    int CODE = 7;
}

class BaseRecord {
    protected long id;
}

class OrderRecord extends BaseRecord implements HasCode {
}
~~~

Khi bytecode tham chiếu đến `OrderRecord.id:J`, JVM có thể phân giải field được khai báo trong `BaseRecord`. Khi tham chiếu `OrderRecord.CODE:I`, việc tìm kiếm có thể tìm thấy field được khai báo trong superinterface `HasCode`.

### Resolution field và cách truy cập

Sau khi xác định field, JVM còn phải kiểm tra quyền truy cập và tính tương thích với opcode sử dụng:

- Field private chỉ được truy cập theo các quy tắc quyền truy cập của JVM.
- Truy cập field static bằng opcode instance hoặc ngược lại có thể gây `IncompatibleClassChangeError`.
- Nếu field không tồn tại với đúng tên và descriptor, có thể xảy ra `NoSuchFieldError`.
- Nếu field tồn tại nhưng không được phép truy cập, có thể xảy ra `IllegalAccessError`.

Resolution tìm ra thành viên theo symbolic reference; opcode `getfield`, `putfield`, `getstatic` hoặc `putstatic` thực hiện thao tác tương ứng trong lúc chạy.

## 6. Phân giải tham chiếu method của class

Một `CONSTANT_Methodref` mô tả method của một class. JVM dùng tên lớp, tên phương thức và method descriptor để tìm phương thức phù hợp.

Quy trình khái quát cho class:

1. Kiểm tra lớp được tham chiếu có phải class phù hợp theo yêu cầu của Methodref hay không.
2. Tìm phương thức được khai báo trực tiếp trong lớp có tên và descriptor khớp.
3. Nếu không có, tìm theo superclass chain.
4. Nếu vẫn chưa tìm thấy, xem xét các phương thức maximally-specific trong superinterface theo quy tắc JVM.
5. Nếu không tìm được phương thức hợp lệ, resolution thất bại, thường với `NoSuchMethodError`.

Ví dụ:

~~~java
class Parent {
    Number value() {
        return 1;
    }
}

class Child extends Parent {
}
~~~

Nếu bytecode tham chiếu `Child.value:()Ljava/lang/Number;`, JVM có thể tìm thấy phương thức được kế thừa từ `Parent`.

### 6.1. Method resolution không phải method dispatch

Đây là khác biệt rất quan trọng:

- **Method resolution** xác định symbolic reference trong constant pool trỏ đến phương thức khai báo nào.
- **Method selection/dispatch** xác định implementation nào được thực thi cho một receiver cụ thể khi chạy lệnh gọi instance.

Ví dụ:

~~~java
class Animal {
    void speak() {
        System.out.println("Animal");
    }
}

class Cat extends Animal {
    @Override
    void speak() {
        System.out.println("Cat");
    }
}

Animal animal = new Cat();
animal.speak();
~~~

Symbolic reference được biên dịch dựa trên kiểu khai báo `Animal` và method descriptor `()V`. Khi thực thi `invokevirtual`, JVM chọn implementation override phù hợp với lớp thực tế của receiver, nên kết quả là `Cat`.

Resolution không thay đổi theo từng đối tượng. Dispatch mới xét lớp runtime của receiver. Việc JIT có thể tối ưu hoặc inline lời gọi không làm thay đổi quy tắc ngữ nghĩa này.

## 7. Phân giải tham chiếu method của interface

Một `CONSTANT_InterfaceMethodref` mô tả phương thức được tham chiếu qua interface. JVM xác định interface và tìm phương thức theo quy tắc interface method resolution.

Quy trình khái quát:

1. Kiểm tra kiểu được tham chiếu thực sự là interface.
2. Tìm phương thức được khai báo trực tiếp trong interface với tên và descriptor tương ứng.
3. Nếu không có, một số phương thức public instance của `java.lang.Object` có thể được tìm thấy theo quy tắc đặc tả.
4. Nếu vẫn chưa có, xem xét các phương thức maximally-specific trong superinterface.
5. Nếu không có phương thức phù hợp, resolution có thể thất bại với `NoSuchMethodError`.

Ví dụ:

~~~java
interface Identifiable {
    String id();
}

class User implements Identifiable {
    @Override
    public String id() {
        return "u-100";
    }
}

static String readId(Identifiable value) {
    return value.id();
}
~~~

Bytecode của `readId` thường dùng `invokeinterface`. Symbolic reference mô tả `Identifiable.id:()Ljava/lang/String;`; khi chạy với một `User`, JVM chọn implementation `User.id()`.

### Default method và xung đột interface

Interface có thể khai báo default method. Nếu nhiều superinterface cung cấp các phương thức cùng chữ ký, quy tắc maximally-specific xác định phương thức có thể được dùng. Nếu có nhiều default method không thể phân định theo quy tắc, lớp triển khai có thể phải override để giải quyết xung đột.

Khi phân tích lỗi liên quan default method, hãy xem toàn bộ quan hệ kế thừa interface và phương thức được khai báo ở lớp triển khai, thay vì chỉ tìm một tên method trong một interface.

## 8. Quyền truy cập là một phần của liên kết

Tìm thấy thành viên không đồng nghĩa mã gọi được phép truy cập thành viên đó. JVM thực hiện kiểm tra access theo cờ truy cập, quan hệ lớp, package runtime, module và các quy tắc đặc tả.

Các mức truy cập thường gặp:

- `public`: có thể truy cập rộng rãi nếu các điều kiện liên quan khác được thỏa mãn.
- `protected`: có quy tắc truy cập theo package và quan hệ kế thừa.
- package-private: phụ thuộc cùng runtime package.
- `private`: chỉ được truy cập trong phạm vi được quy tắc private access cho phép, gồm các cơ chế nestmate trong Java hiện đại.

Runtime package không chỉ được xác định bằng chuỗi package name. Định nghĩa lớp và class loader cũng có vai trò. Hai lớp cùng tên package nhưng do loader khác nhau định nghĩa không mặc nhiên thuộc cùng runtime package.

Nếu tham chiếu được phân giải đến thành viên nhưng quyền truy cập không hợp lệ, JVM có thể ném `IllegalAccessError`. Với module system, việc package không được export hoặc module không đọc được cũng có thể ảnh hưởng khả năng truy cập và dẫn đến lỗi liên kết hoặc lỗi truy cập tùy đường gọi.

## 9. Kiểm tra tính tương thích giữa opcode và thành viên

Bytecode gọi thành viên bằng opcode phù hợp với loại thành viên. Nếu API thay đổi giữa compile time và runtime, opcode trong bytecode có thể không còn tương thích với định nghĩa được nạp.

Ví dụ, ứng dụng được biên dịch khi phương thức là instance method:

~~~java
class Config {
    public String name() {
        return "default";
    }
}
~~~

Sau đó thư viện runtime thay đổi phương thức thành static:

~~~java
class Config {
    public static String name() {
        return "default";
    }
}
~~~

Bytecode cũ có thể dùng `invokevirtual`, trong khi định nghĩa runtime mới là static. Sự không tương thích này có thể dẫn đến `IncompatibleClassChangeError`.

Các thay đổi tương tự có thể xảy ra khi:

- Class được đổi thành interface hoặc interface được đổi thành class.
- Field static đổi thành instance field hoặc ngược lại.
- Method static đổi thành instance method hoặc ngược lại.
- Một method bị xóa hoặc đổi descriptor.
- Quyền truy cập bị thu hẹp.
- Thay đổi default method làm xuất hiện xung đột.

Vì vậy, kiểm tra tên API bằng mắt là chưa đủ. Cần so sánh descriptor, access flags, loại class/interface và bytecode caller.

## 10. Method handle và resolution

Constant pool có thể chứa `CONSTANT_MethodHandle` và `CONSTANT_MethodType`. Method handle là một tham chiếu có kiểu đến thao tác trên field hoặc method, còn method type mô tả chữ ký kiểu của lời gọi.

Một method handle constant có:

- `reference_kind`: loại thao tác, ví dụ get field, invoke virtual, invoke static, invoke special hoặc invoke constructor.
- `reference_index`: tham chiếu đến một Fieldref, Methodref hoặc InterfaceMethodref thích hợp.

Khi JVM phân giải method handle, nó kiểm tra loại tham chiếu, thành viên mục tiêu, quyền truy cập và tính tương thích giữa reference kind với thành viên. Nếu không hợp lệ, resolution có thể phát sinh lỗi liên kết tương ứng.

Method handle được dùng rộng rãi trong `java.lang.invoke`, lambda, method reference, dynamic language runtime và framework cần gọi phương thức theo kiểu dữ liệu động.

## 11. invokedynamic và bootstrap method

`invokedynamic` là cơ chế để class file mô tả một call site được liên kết động. Khác với `invokevirtual` hay `invokeinterface`, JVM không chỉ tìm một method theo quy tắc dispatch truyền thống; nó gọi bootstrap method để tạo một `CallSite` phù hợp với descriptor của call site.

Quá trình khái quát:

1. Bytecode chứa `invokedynamic` trỏ đến `CONSTANT_InvokeDynamic`.
2. Entry đó tham chiếu một mục `BootstrapMethods` và một `NameAndType`.
3. JVM phân giải method handle của bootstrap method cùng các bootstrap argument.
4. JVM gọi bootstrap method với thông tin lookup, tên call site, method type và các đối số bootstrap.
5. Bootstrap method trả về một `CallSite` có target tương thích với method type.
6. JVM liên kết call site; các lần gọi sau dùng target đã được liên kết theo quy tắc của CallSite.

~~~mermaid
flowchart TD
    A["invokedynamic #index"] --> B["CONSTANT_InvokeDynamic"]
    B --> C["BootstrapMethods entry"]
    C --> D["Bootstrap method handle"]
    C --> E["Bootstrap arguments"]
    B --> F["NameAndType: tên + descriptor"]
    D --> G["Gọi bootstrap method"]
    E --> G
    F --> G
    G --> H["CallSite"]
    H --> I["Target MethodHandle"]
    I --> J["Các lần gọi call site"]
~~~

### Ví dụ: lambda

~~~java
Runnable task = () -> System.out.println("run");
task.run();
~~~

Compiler có thể biểu diễn việc tạo lambda bằng `invokedynamic`. Bootstrap method thường liên quan đến `LambdaMetafactory`, nhận method handle của phần thân lambda và tạo call site thích hợp. Cách triển khai bytecode cụ thể phụ thuộc compiler và phiên bản JDK.

### Ví dụ: nối chuỗi

Từ Java 9, javac thường dùng `invokedynamic` và `StringConcatFactory` cho nhiều biểu thức nối chuỗi. Khi xem `javap -v`, có thể thấy các entry InvokeDynamic cùng bootstrap method thay vì chuỗi lệnh tạo StringBuilder theo cách cũ.

Nếu bootstrap method thất bại, JVM có thể báo `BootstrapMethodError`. Lỗi gốc có thể nằm trong bootstrap method, bootstrap argument hoặc quá trình tạo target call site.

## 12. CONSTANT_Dynamic

`CONSTANT_Dynamic` (thường gọi là condy) biểu diễn một hằng được tính toán hoặc phân giải động bằng bootstrap method. Nó tương tự `invokedynamic` ở việc sử dụng bootstrap method, nhưng kết quả là một giá trị hằng có kiểu được mô tả bằng field descriptor, không phải một call site.

Quy trình khái quát:

1. Bytecode tham chiếu một `CONSTANT_Dynamic`.
2. JVM tìm bootstrap method và các bootstrap argument.
3. Bootstrap method được gọi để tạo giá trị.
4. Giá trị trả về phải tương thích với kiểu được mô tả bởi descriptor.
5. Kết quả phân giải được lưu để sử dụng cho các lần tham chiếu tiếp theo theo quy tắc JVM.

Condy giúp compiler và runtime biểu diễn các hằng phức tạp, trì hoãn việc tạo giá trị đến lúc cần và tái sử dụng kết quả đã phân giải.

## 13. Resolution sớm và resolution trì hoãn

Đặc tả JVM cho phép implementation thực hiện resolution sớm hoặc trì hoãn đến khi một symbolic reference thực sự được sử dụng, miễn là vẫn giữ hành vi quan sát được theo quy tắc đặc tả.

Ví dụ:

- Một JVM có thể phân giải một số tham chiếu khi liên kết lớp.
- Một JVM khác có thể chỉ phân giải tham chiếu method khi bytecode lần đầu gọi phương thức.
- Một hằng động hoặc call site động thường chỉ cần bootstrap khi được yêu cầu lần đầu.

Do đó, lỗi có thể xuất hiện ở thời điểm ứng dụng đi vào một đường code cụ thể. Tuy nhiên, không nên dựa vào thứ tự hoặc thời điểm resolution nội bộ của một JVM cụ thể như một hợp đồng ứng dụng.

Nếu resolution thất bại, JVM ném lỗi liên kết tại điểm thực thi có sử dụng trực tiếp hoặc gián tiếp symbolic reference đó. Các lỗi liên kết thường là subclass của `LinkageError`.

## 14. Các lỗi resolution và linkage thường gặp

| Lỗi | Ý nghĩa | Nguyên nhân thường gặp |
|---|---|---|
| `NoClassDefFoundError` | JVM không thể tìm/định nghĩa lớp cần thiết khi liên kết hoặc sử dụng | Thiếu class runtime, class loader không tìm thấy lớp hoặc lớp trước đó đã khởi tạo thất bại. |
| `NoSuchFieldError` | Không tìm thấy field theo tên và descriptor | Phiên bản thư viện runtime đã xóa field hoặc thay đổi kiểu field. |
| `NoSuchMethodError` | Không tìm thấy method theo tên và descriptor | API bị xóa, đổi chữ ký hoặc runtime nạp JAR khác phiên bản. |
| `IncompatibleClassChangeError` | Cấu trúc class/interface hoặc kiểu thành viên không tương thích với bytecode | Static/instance thay đổi, class/interface thay đổi hoặc quan hệ kế thừa không tương thích. |
| `IllegalAccessError` | Thành viên tồn tại nhưng mã gọi không có quyền truy cập | Quyền truy cập, runtime package hoặc module access thay đổi. |
| `AbstractMethodError` | Lời gọi runtime không tìm được implementation concrete phù hợp | Class triển khai không còn khớp interface/superclass mà caller được biên dịch dựa trên đó. |
| `BootstrapMethodError` | Bootstrap method của condy hoặc invokedynamic thất bại | Bootstrap ném lỗi, trả sai kiểu hoặc tạo call site không hợp lệ. |
| `VerifyError` | Bytecode không vượt qua verification | Bytecode sai cấu trúc hoặc không tương thích với kiểu/tham chiếu được liên kết. |

### ClassNotFoundException và NoClassDefFoundError

Hai lỗi này thường bị nhầm:

- `ClassNotFoundException` là checked exception, thường xuất hiện khi ứng dụng gọi API nạp lớp tường minh như `Class.forName(name)` hoặc `ClassLoader.loadClass(name)` và không tìm được lớp.
- `NoClassDefFoundError` là `LinkageError`, có thể xuất hiện khi JVM cần một lớp trong quá trình liên kết hoặc thực thi nhưng không thể định nghĩa lớp đó. Nó cũng có thể xuất hiện sau khi một lớp đã thất bại trong quá trình initialization.

Khi gặp `NoClassDefFoundError: Could not initialize class ...`, hãy tìm lỗi đầu tiên trong static initializer, thường là `ExceptionInInitializerError`, thay vì chỉ kiểm tra class path.

## 15. Ví dụ lỗi do lệch phiên bản thư viện

Giả sử phiên bản 1 của thư viện có:

~~~java
package com.example.lib;

public class Formatter {
    public String format(String value) {
        return "[" + value + "]";
    }
}
~~~

Ứng dụng được biên dịch với phiên bản này:

~~~java
import com.example.lib.Formatter;

public class Client {
    public static void main(String[] args) {
        System.out.println(new Formatter().format("hello"));
    }
}
~~~

Sau đó, phiên bản 2 của thư viện xóa `format(String)` hoặc đổi descriptor thành `format(Object)`. Ứng dụng cũ vẫn chứa symbolic reference:

~~~text
com/example/lib/Formatter.format:(Ljava/lang/String;)Ljava/lang/String;
~~~

Khi chạy với phiên bản 2, JVM không tìm được method khớp tên và descriptor. Kết quả có thể là `NoSuchMethodError`.

Quy trình chẩn đoán:

1. Xác định JAR thực tế được nạp tại runtime.
2. Dùng `javap -classpath ... -s -p com.example.lib.Formatter` để xem descriptor của thư viện đang chạy.
3. Dùng `javap -v -p Client` để xem Methodref mà client đã biên dịch.
4. So sánh internal class name, method name và descriptor.
5. Kiểm tra dependency tree, class path/module path và class loader.

Đây là lỗi binary compatibility: mã caller đã được biên dịch dựa trên một cấu trúc API nhưng runtime cung cấp cấu trúc khác.

## 16. Class loader và resolution trong ứng dụng plugin

Trong máy chủ ứng dụng hoặc hệ thống plugin, mỗi plugin có thể dùng class loader riêng. Một symbolic reference được phân giải trong ngữ cảnh loader của lớp chứa bytecode, nên cùng một tên lớp có thể dẫn đến các định nghĩa khác nhau.

Các vấn đề thường gặp:

- Hai plugin đóng gói hai phiên bản khác nhau của cùng thư viện.
- Loader con không ủy quyền đúng cho API dùng chung.
- Một kiểu được truyền qua biên plugin nhưng hai phía dùng định nghĩa khác nhau.
- Class loader giữ tham chiếu đến lớp khiến lớp không thể unload.
- Thay đổi class loader làm một symbolic reference mới được phân giải đến phiên bản khác với phiên bản trước.

Một số nguyên tắc thiết kế:

- Đặt API chia sẻ ở loader cha hoặc module dùng chung.
- Tránh đóng gói trùng các kiểu phải đi qua biên plugin.
- Xác định rõ parent-first hay child-first delegation theo yêu cầu.
- Quản lý vòng đời plugin và đóng tài nguyên trước khi bỏ class loader.
- Log tên lớp cùng defining class loader khi điều tra lỗi cast hoặc linkage.

## 17. Quan sát resolution và linkage

Không có một lệnh duy nhất hiển thị toàn bộ trạng thái resolution của mọi JVM. Hãy kết hợp class file, log nạp lớp và dữ liệu runtime.

### 17.1. Dùng javap xem symbolic reference

~~~bash
# Xem constant pool, descriptor, attributes và bytecode
javap -v -p -classpath app.jar com.example.Client

# Xem descriptor của API thư viện
javap -s -p -classpath lib-v2.jar com.example.lib.Formatter

# Xem bytecode caller và opcode sử dụng symbolic reference
javap -c -p -classpath app.jar com.example.Client
~~~

Khi đọc output:

1. Tìm lệnh `invokevirtual`, `invokeinterface`, `invokestatic`, `getfield` hoặc lệnh liên quan.
2. Ghi lại index constant pool mà lệnh tham chiếu.
3. Lần theo Methodref/InterfaceMethodref/Fieldref.
4. Đọc Class, NameAndType, tên và descriptor.
5. So sánh với class file của thư viện runtime.

### 17.2. Theo dõi class loading bằng unified logging

Trên HotSpot, có thể bật log nạp và khởi tạo lớp:

~~~bash
java -Xlog:class+load=info,class+init=info -jar app.jar
~~~

`class+load` giúp xác định lớp được nạp từ nguồn nào; `class+init` ghi nhận hoạt động khởi tạo. Các log này không phải bản ghi đầy đủ mọi symbolic reference đã được resolve, nhưng hữu ích để tìm đúng JAR, class loader và thời điểm lớp xuất hiện.

Có thể kiểm tra các tag logging được JVM hiện tại hỗ trợ bằng:

~~~bash
java -Xlog:help
~~~

Một số bản HotSpot cung cấp tag log liên quan đến resolve hoặc verification; tên tag và mức chi tiết phụ thuộc phiên bản. Chỉ bật tag sau khi xác nhận nó có trong danh sách hỗ trợ của chính runtime đang điều tra.

### 17.3. Kiểm tra class loader và JFR

Với HotSpot, `jcmd` cung cấp các lệnh chẩn đoán hữu ích:

~~~bash
jcmd -l
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.command_line
~~~

`VM.classloader_stats` có thể cho biết số lượng class loader, lớp và một số thống kê liên quan. Tên lệnh hỗ trợ tùy phiên bản JDK; dùng `jcmd <pid> help` để xem các lệnh có sẵn.

Java Flight Recorder có thể ghi sự kiện class load, class define và class unload cùng thông tin thời gian, loader hoặc nguồn lớp tùy phiên bản. JFR hữu ích để tương quan hoạt động nạp lớp với thời điểm lỗi, nhưng không thay thế việc đọc constant pool và descriptor khi cần xác định chính xác symbolic reference nào thất bại.

## 18. Checklist điều tra lỗi resolution

Khi gặp `LinkageError`, hãy thu thập bằng chứng theo thứ tự:

1. **Ghi lỗi gốc:** toàn bộ exception type, message và stack trace đầu tiên.
2. **Xác định caller:** lớp và phương thức chứa bytecode sử dụng symbolic reference.
3. **Đọc constant pool:** tên lớp, tên thành viên và descriptor của tham chiếu.
4. **Xác định lớp runtime:** đường dẫn JAR/module và defining class loader thực tế.
5. **So sánh API:** kiểm tra thành viên runtime có cùng descriptor, loại static/instance và quyền truy cập.
6. **Kiểm tra namespace:** nếu có nhiều class loader, xác định loader nào định nghĩa từng kiểu.
7. **Phân biệt initialization:** nếu lỗi là `ExceptionInInitializerError` hoặc `NoClassDefFoundError: Could not initialize class`, tìm nguyên nhân trong initializer.
8. **Kiểm tra dynamic linkage:** nếu lỗi là `BootstrapMethodError`, xem bootstrap method và nguyên nhân lồng bên trong.

Không nên chỉ thay JAR ngẫu nhiên hoặc xóa cache trước khi xác định symbolic reference nào bị lệch. Điều đó có thể che giấu lỗi dependency hoặc tạo ra một tổ hợp phiên bản mới khó tái hiện.

## Ghi nhớ

Resolution chuyển symbolic reference trong constant pool thành liên kết runtime đến lớp, field, method, method handle hoặc call site. Quá trình này dựa trên tên, descriptor, loại class/interface, class loader và quyền truy cập. Resolution khác với initialization; method resolution cũng khác với dispatch theo lớp thực tế của receiver.

Khi bytecode chạy với thư viện khác phiên bản, một tham chiếu từng hợp lệ lúc biên dịch có thể thất bại lúc runtime. Hãy đọc index constant pool, lần theo internal name và descriptor, xác định defining class loader, rồi so sánh với định nghĩa thực tế được nạp. Kết hợp `javap`, unified logging, `jcmd`, JFR và stack trace sẽ giúp khoanh vùng lỗi linkage có căn cứ.
