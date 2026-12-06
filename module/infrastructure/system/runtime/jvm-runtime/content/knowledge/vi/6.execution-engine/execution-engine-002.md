# Local variable slot, operand stack và dữ liệu của từng lần gọi

Mỗi lần một phương thức Java được gọi, JVM tạo một **stack frame** (khung ngăn xếp) để giữ trạng thái của lần gọi đó. Frame chứa vùng biến cục bộ, operand stack và dữ liệu hỗ trợ thực thi phương thức. Khi phương thức trả về hoặc exception thoát khỏi phương thức, frame tương ứng được loại khỏi JVM stack của thread đang chạy.

Hai cấu trúc cần hiểu rõ nhất trong frame là **local variables** và **operand stack**. Local variables lưu tham số cùng biến cục bộ theo các slot có chỉ số. Operand stack là ngăn xếp tạm thời mà bytecode dùng để lấy toán hạng, thực hiện phép tính, truyền đối số khi gọi phương thức và nhận kết quả trả về.

Mỗi invocation có trạng thái riêng. Vì vậy, khi một phương thức gọi chính nó theo kiểu đệ quy, mỗi lần gọi có một frame độc lập với các giá trị tham số và biến cục bộ riêng. Các frame thuộc về thread; những đối tượng mà biến tham chiếu trỏ tới thường được lưu trong heap và có thể được nhiều thread cùng truy cập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò và vòng đời của một stack frame trong JVM.
2. Xác định cách tham số và biến cục bộ được ánh xạ vào local variable slot.
3. Phân biệt slot của phương thức static và phương thức instance.
4. Giải thích vì sao long và double chiếm hai slot trong local variable array.
5. Theo dõi sự thay đổi của operand stack qua các lệnh bytecode.
6. Mô tả cách lời gọi phương thức, giá trị trả về và exception sử dụng frame.
7. Phân biệt dữ liệu của một invocation với đối tượng trên heap và metadata của lớp.
8. Liên hệ frame, local variable và operand stack với đệ quy, StackOverflowError, thread dump và JIT.

## 1. Stack frame là gì?

### 1.1. Một lần gọi phương thức tạo một frame

JVM sử dụng JVM stack riêng cho từng thread. Khi thread gọi một phương thức Java, JVM tạo một frame mới cho invocation đó và đặt frame lên đỉnh stack. Frame của phương thức gọi vẫn tồn tại bên dưới trong khi phương thức được gọi đang chạy.

Khi phương thức được gọi kết thúc bình thường, frame của nó bị loại khỏi stack và quyền điều khiển trở lại phương thức gọi. Nếu exception không được xử lý trong phương thức hiện tại, JVM tháo frame đó và tiếp tục tìm exception handler ở frame của caller.

~~~text
Một thread đang chạy:

Đỉnh stack
+------------------------------+
| Frame: calculate()           |  <- phương thức đang chạy
|   local variables            |
|   operand stack              |
+------------------------------+
| Frame: processOrder()        |  <- caller
|   local variables            |
|   operand stack              |
+------------------------------+
| Frame: main()                |
|   local variables            |
|   operand stack              |
+------------------------------+
Đáy stack
~~~

Mỗi thread có JVM stack riêng. Hai thread có thể cùng gọi một phương thức nhưng mỗi lần gọi tạo frame thuộc stack của thread tương ứng. Chúng không dùng chung local variable slot hay operand stack của nhau.

### 1.2. Những thành phần logic của frame

Theo mô hình JVM, một frame có các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| Local variable array | Chứa tham số và biến cục bộ được đánh địa chỉ bằng slot. |
| Operand stack | Chứa các giá trị tạm thời để bytecode thực hiện phép toán và gọi phương thức. |
| Runtime constant pool reference | Liên kết frame với runtime constant pool của lớp khai báo phương thức hiện tại, hỗ trợ dynamic linking. |
| Dữ liệu thực thi khác | Thông tin triển khai cần thiết để trả về phương thức gọi, xử lý exception và các hoạt động runtime. |

Local variable array và operand stack là hai cấu trúc được bytecode sử dụng trực tiếp. Phần dữ liệu hỗ trợ có thể được tổ chức khác nhau giữa các JVM.

Frame là khái niệm logic của đặc tả JVM. Không nên hình dung rằng mỗi frame luôn là một đối tượng Java có thể truy cập từ chương trình. JVM có thể dùng vùng nhớ nội bộ và tối ưu hóa để thực thi frame.

### 1.3. Vòng đời của frame

~~~mermaid
flowchart TD
    A["Thread thực thi phương thức caller"] --> B["Gặp lệnh gọi phương thức"]
    B --> C["Tạo frame cho invocation mới"]
    C --> D["Khởi tạo tham số và local variables"]
    D --> E["Thực thi bytecode trên operand stack"]
    E --> F{"Phương thức kết thúc?"}
    F -->|"Return bình thường"| G["Lấy giá trị trả về nếu có"]
    G --> H["Loại frame hiện tại"]
    H --> I["Tiếp tục caller"]
    F -->|"Exception chưa được xử lý"| J["Tìm exception handler"]
    J -->|"Có handler trong frame"| K["Chuyển tới handler"]
    J -->|"Không có handler"| L["Unwind frame"]
    L --> M["Tìm handler ở caller"]
~~~

Frame tồn tại trong thời gian invocation cần nó. Một lời gọi đệ quy tạo thêm frame cho mỗi mức gọi. Khi đệ quy quay lui, các frame được loại bỏ theo thứ tự ngược lại.

### 1.4. Dữ liệu invocation khác với dữ liệu của lớp và đối tượng

Cần phân biệt ba phạm vi dữ liệu:

- **Dữ liệu invocation:** tham số, biến cục bộ và giá trị trung gian của một lần gọi; được biểu diễn trong frame.
- **Dữ liệu đối tượng:** field của một object và trạng thái mà các thread có thể cùng tham chiếu; thường được lưu trong heap.
- **Dữ liệu lớp:** metadata, thông tin phương thức, runtime constant pool và dữ liệu static; thuộc cấu trúc runtime của lớp.

Ví dụ:

~~~java
class Counter {
    static int totalCreated;

    int value;

    int add(int delta) {
        int result = value + delta;
        return result;
    }
}
~~~

Trong lời gọi add:

- this và delta là tham số trong local variable slot.
- result là biến cục bộ trong frame.
- value là field của đối tượng Counter.
- totalCreated là field static gắn với lớp Counter.

Biến result của hai lần gọi add là hai giá trị độc lập trong hai frame. Field value thuộc đối tượng được tham chiếu bởi this. Nếu hai thread cùng gọi phương thức trên cùng một object, chúng có frame riêng nhưng có thể cùng đọc hoặc ghi field value; khi đó cần xét đồng bộ và Java Memory Model.

## 2. Local variable array và slot

### 2.1. Slot là gì?

Local variable array là vùng chứa các giá trị được đánh địa chỉ bằng chỉ số nguyên không âm, bắt đầu từ 0. Mỗi vị trí được gọi là một **slot**.

Bytecode không truy cập biến theo tên Java như count hoặc result. Nó đọc và ghi theo slot, ví dụ:

- iload_0: tải số nguyên từ slot 0 lên operand stack.
- aload_1: tải tham chiếu từ slot 1 lên operand stack.
- istore_2: lấy số nguyên trên operand stack và lưu vào slot 2.
- astore_3: lấy tham chiếu trên operand stack và lưu vào slot 3.

Tên biến trong mã nguồn chủ yếu phục vụ người lập trình và công cụ debug. Thông tin tên biến có thể xuất hiện trong LocalVariableTable của class file nếu compiler phát sinh metadata debug, nhưng bytecode vận hành dựa trên slot.

### 2.2. Phương thức static không có slot this

Với phương thức static, slot đầu tiên được dùng cho tham số đầu tiên. Không có tham số this vì phương thức không được gọi trên một instance cụ thể.

~~~java
static int multiply(int left, int right) {
    int result = left * right;
    return result;
}
~~~

Một bố trí slot điển hình:

| Slot | Giá trị |
|---:|---|
| 0 | left |
| 1 | right |
| 2 | result |

Đây là cách bố trí phù hợp với phương thức minh họa. Compiler có thể tái sử dụng slot cho các biến có khoảng thời gian sống không chồng lấn; vì vậy không nên suy ra rằng mỗi biến nguồn luôn có một slot riêng tồn tại suốt phương thức.

### 2.3. Phương thức instance có slot this

Với phương thức instance, slot 0 chứa tham chiếu this. Các tham số được đặt sau this theo thứ tự khai báo và theo số slot mà kiểu dữ liệu chiếm dụng.

~~~java
class Account {
    private int balance;

    int deposit(int amount) {
        int updated = balance + amount;
        balance = updated;
        return updated;
    }
}
~~~

Bố trí local variable slot thường gặp:

| Slot | Giá trị |
|---:|---|
| 0 | this |
| 1 | amount |
| 2 | updated |

Khi bytecode cần đọc field balance, nó tải this lên operand stack rồi dùng lệnh truy cập field. Field balance không nằm trong local variable array của frame; nó là trạng thái của đối tượng Account.

### 2.4. Kiểu dữ liệu ảnh hưởng số slot

Trong mô hình local variable array của JVM:

- int, float và các kiểu boolean, byte, char, short sau khi biểu diễn trên operand stack dùng một slot.
- Tham chiếu object hoặc array dùng một slot.
- long và double chiếm hai slot liên tiếp.

Ví dụ phương thức static:

~~~java
static long calculate(int count, long offset, double factor, Object marker) {
    long result = offset + count;
    if (marker != null) {
        result += (long) factor;
    }
    return result;
}
~~~

Bố trí tham số:

| Slot | Nội dung |
|---:|---|
| 0 | count (int) |
| 1–2 | offset (long) |
| 3–4 | factor (double) |
| 5 | marker (reference) |
| 6–7 | result (long), trong một bố trí compiler điển hình |

Phương thức này cần ít nhất 8 slot nếu result được đặt tại slot 6–7. Bố trí local variable thực tế do compiler sinh ra; hãy dùng javap để xem slot và giới hạn max_locals trong Code attribute của phương thức.

Hai slot của long hoặc double biểu diễn một giá trị logic. Không thể coi mỗi slot là một biến độc lập có thể đọc bằng lệnh int thông thường.

### 2.5. max_locals và phạm vi slot

Trong Code attribute của một phương thức, class file chứa max_locals, là số slot trong local variable array cần cho phương thức đó.

max_locals phải đủ cho các tham số và biến cục bộ mà bytecode sử dụng. Với phương thức instance, slot this cũng được tính. Long và double chiếm hai slot nên làm tăng số lượng slot cần thiết.

Một slot có thể được dùng lại cho biến khác khi khoảng thời gian sống của hai biến không chồng lấn. Điều này giải thích vì sao hai biến khác tên trong mã nguồn có thể xuất hiện ở cùng một slot trong các đoạn bytecode khác nhau.

Ví dụ:

~~~java
static void example(boolean condition) {
    if (condition) {
        int first = 10;
        System.out.println(first);
    } else {
        int second = 20;
        System.out.println(second);
    }
}
~~~

first và second không đồng thời cần tồn tại. Compiler có thể bố trí chúng cùng slot nếu cách sinh bytecode cho phép. Tên biến không quyết định slot; liveness và chiến lược cấp phát slot của compiler mới ảnh hưởng bố trí thực tế.

### 2.6. Các lệnh đọc và ghi local variable

Các lệnh bytecode phổ biến:

| Lệnh | Chức năng |
|---|---|
| iload, iload_n | Đọc int từ local variable slot. |
| lload, lload_n | Đọc long. |
| fload, fload_n | Đọc float. |
| dload, dload_n | Đọc double. |
| aload, aload_n | Đọc reference. |
| istore, istore_n | Ghi int. |
| lstore, lstore_n | Ghi long. |
| fstore, fstore_n | Ghi float. |
| dstore, dstore_n | Ghi double. |
| astore, astore_n | Ghi reference. |
| iinc | Tăng hoặc giảm một local int bằng hằng số có dấu. |

Hậu tố _0, _1, _2, _3 là dạng lệnh ngắn cho một số slot phổ biến. Với chỉ số lớn hơn hoặc giá trị tăng ngoài phạm vi lệnh ngắn, bytecode có thể dùng dạng tổng quát hoặc tiền tố wide.

~~~text
iload_0
iload_1
iadd
istore_2
~~~

Chuỗi lệnh trên đọc hai số nguyên ở slot 0 và 1, cộng trên operand stack rồi lưu kết quả vào slot 2.

### 2.7. Local variable slot không phải thanh ghi CPU

Slot là khái niệm của bytecode JVM, không phải thanh ghi vật lý của CPU. Khi interpreter chạy, JVM quản lý local variable theo mô hình frame. Khi JIT biên dịch, giá trị có thể được đặt trong thanh ghi CPU, lưu trong stack native, loại bỏ nếu không còn cần hoặc tái tạo khi deoptimization.

Vì vậy, không nên suy luận từ slot 0 rằng giá trị đó luôn nằm trong thanh ghi CPU đầu tiên hoặc tại một offset cố định trong bộ nhớ. Slot xác định cách bytecode tham chiếu tới giá trị trong mô hình JVM.

## 3. Operand stack

### 3.1. Operand stack là ngăn xếp tạm thời

Mỗi frame có operand stack riêng. Khi phương thức bắt đầu, operand stack rỗng. Các lệnh bytecode đẩy giá trị lên stack, lấy giá trị khỏi stack hoặc thay thế một nhóm giá trị bằng kết quả.

Operand stack hoạt động theo nguyên tắc LIFO (Last In, First Out): giá trị được đẩy sau cùng thường là giá trị được lấy ra trước.

Ví dụ:

~~~text
Stack rỗng:       []
iconst_2:         [2]
iconst_3:         [2, 3]
iadd:             [5]
istore_0:         []
~~~

Sau iconst_2 và iconst_3, hai số nguyên nằm trên stack. iadd lấy hai giá trị đó, cộng lại và đẩy kết quả 5 lên stack. istore_0 lấy kết quả và ghi vào local variable slot 0.

### 3.2. max_stack

Code attribute của phương thức có max_stack, mô tả độ sâu tối đa cần thiết của operand stack trong đơn vị slot theo mô hình JVM.

Ví dụ:

~~~java
static int add(int a, int b) {
    return a + b;
}
~~~

Một chuỗi bytecode điển hình:

~~~text
0: iload_0
1: iload_1
2: iadd
3: ireturn
~~~

Operand stack sâu nhất là 2 giá trị int trước khi thực hiện iadd. Vì vậy max_stack ít nhất bằng 2 cho phương thức đơn giản này. Giá trị cụ thể trong class file do compiler sinh ra.

Với long và double, cần nhớ quy tắc giá trị category 2 và cách JVM tính độ sâu stack theo slot. Khi phân tích bytecode, không nên chỉ đếm số phần tử trực quan mà bỏ qua kích thước theo mô hình JVM.

### 3.3. Các lệnh thao tác operand stack

Một số lệnh quan trọng:

| Lệnh | Tác dụng khái quát |
|---|---|
| pop | Loại bỏ một giá trị category 1 ở đỉnh stack. |
| pop2 | Loại bỏ một giá trị category 2 hoặc hai giá trị category 1 theo dạng hợp lệ. |
| dup | Nhân đôi giá trị category 1 trên đỉnh stack. |
| dup2 | Nhân đôi một giá trị category 2 hoặc hai giá trị category 1 theo dạng hợp lệ. |
| swap | Hoán đổi hai giá trị category 1 trên đỉnh stack. |
| iadd, ladd, fadd, dadd | Cộng hai giá trị cùng nhóm kiểu và đẩy kết quả. |
| getfield | Lấy object reference, đọc field và đẩy giá trị field. |
| putfield | Lấy object reference và giá trị, ghi field. |

Các lệnh thao tác stack có ràng buộc kiểu và category. Không thể dùng pop hoặc swap tùy ý với mọi tổ hợp giá trị. Bytecode verifier kiểm tra stack shape và kiểu dữ liệu tại các điểm điều khiển.

### 3.4. Category 1 và category 2

Trong mô hình operand stack của JVM:

- Category 1 gồm các giá trị như int, float, reference và các kiểu nguyên thủy nhỏ được biểu diễn như int.
- Category 2 gồm long và double.

Sự phân loại này quan trọng với các lệnh như dup, pop2 và dup2. Ví dụ, dup chỉ nhân đôi giá trị category 1. Nếu đỉnh stack là long, bytecode phải dùng dạng lệnh phù hợp với category 2.

### 3.5. Stack phải nhất quán trên các nhánh điều khiển

Xét đoạn mã:

~~~java
static int choose(boolean flag, int a, int b) {
    if (flag) {
        return a + 1;
    }
    return b + 2;
}
~~~

Bytecode có thể rẽ nhánh. Tại các điểm hợp nhất của luồng điều khiển, verifier cần xác định kiểu và trạng thái stack hợp lệ. Một nhánh không thể để lại một giá trị thừa trên operand stack trong khi nhánh kia để stack rỗng nếu điểm hợp nhất yêu cầu cùng một trạng thái.

Đây là một trong những lý do bytecode không thể chỉ là một chuỗi lệnh tùy ý. Stack depth và kiểu giá trị cần phù hợp trên các đường điều khiển hợp lệ.

## 4. Theo dõi một phương thức qua local variables và operand stack

### 4.1. Ví dụ phép cộng đơn giản

~~~java
static int sum(int left, int right) {
    int result = left + right;
    return result;
}
~~~

Bố trí slot:

| Slot | Nội dung |
|---:|---|
| 0 | left |
| 1 | right |
| 2 | result |

Bytecode thường gặp:

~~~text
0: iload_0
1: iload_1
2: iadd
3: istore_2
4: iload_2
5: ireturn
~~~

Diễn tiến:

| Lệnh | Local variables | Operand stack |
|---|---|---|
| Bắt đầu | left=a, right=b, result chưa có giá trị | [] |
| iload_0 | Không đổi | [a] |
| iload_1 | Không đổi | [a, b] |
| iadd | Không đổi | [a+b] |
| istore_2 | result=a+b | [] |
| iload_2 | Không đổi | [a+b] |
| ireturn | Frame sắp kết thúc | Giá trị int được trả về caller |

Ví dụ này cho thấy local variables là nơi giữ dữ liệu có tên hoặc tham số của invocation, còn operand stack là nơi các lệnh thao tác tạm thời.

### 4.2. Phương thức instance đọc field

~~~java
class Cart {
    private int itemCount;

    int addItems(int quantity) {
        return itemCount + quantity;
    }
}
~~~

Bố trí tham số:

| Slot | Nội dung |
|---:|---|
| 0 | this |
| 1 | quantity |

Một chuỗi bytecode khái niệm:

~~~text
aload_0
getfield Cart.itemCount
iload_1
iadd
ireturn
~~~

Diễn giải:

1. aload_0 tải tham chiếu this lên operand stack.
2. getfield lấy tham chiếu đối tượng, đọc itemCount và đẩy giá trị int lên stack.
3. iload_1 tải quantity lên stack.
4. iadd cộng hai số nguyên.
5. ireturn trả kết quả về caller.

Field itemCount nằm trong đối tượng Cart trên heap. Frame chỉ giữ tham chiếu this và giá trị tham số quantity cùng các giá trị tạm thời cần thiết.

### 4.3. Tham chiếu được truyền theo giá trị

Khi gọi một phương thức với đối số là object, giá trị tham chiếu được truyền vào local variable của callee. JVM không sao chép toàn bộ object sang frame mới.

~~~java
static void rename(StringBuilder builder) {
    builder.append("-updated");
}
~~~

Frame của rename chứa một tham chiếu tới StringBuilder. Đối tượng StringBuilder vẫn là đối tượng trên heap. Nếu caller và callee cùng giữ tham chiếu tới cùng object, thay đổi trạng thái object có thể được caller quan sát sau khi phương thức trả về.

Việc gán lại biến builder trong callee chỉ thay đổi slot cục bộ của frame đó; nó không tự động thay đổi biến tham chiếu của caller.

### 4.4. Gọi phương thức tạo frame mới

Xét:

~~~java
static int increment(int value) {
    return value + 1;
}

static int calculate(int base) {
    int next = increment(base);
    return next * 2;
}
~~~

Khi calculate gọi increment:

- Frame calculate vẫn nằm trên JVM stack.
- JVM tạo frame increment ở đỉnh stack.
- Giá trị đối số base được đưa vào local variable slot của increment.
- increment thực thi trên operand stack riêng.
- Khi increment trả về, frame của nó bị loại.
- Giá trị trả về được đặt vào operand stack của calculate để lệnh tiếp theo sử dụng.

~~~mermaid
sequenceDiagram
    participant T as Thread
    participant C as Frame calculate
    participant I as Frame increment
    T->>C: Gọi calculate(base)
    C->>I: invoke increment(base)
    Note over C: Frame calculate được giữ lại
    Note over I: local slot 0 = value
    I->>I: Tính value + 1
    I-->>C: ireturn kết quả
    Note over I: Frame increment bị loại
    C->>C: Nhân kết quả với 2
    C-->>T: Trả kết quả
~~~

Caller không bị mất trạng thái khi callee chạy. Frame caller vẫn giữ local variables và operand stack riêng; sau khi callee trả về, caller tiếp tục từ vị trí lời gọi.

## 5. Dữ liệu của từng invocation và đệ quy

### 5.1. Mỗi lần đệ quy có frame riêng

Ví dụ:

~~~java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

Khi gọi factorial(3), các invocation có tham số khác nhau:

~~~text
Đỉnh stack
+------------------------------+
| factorial(1)                 |
| local slot 0: n = 1          |
+------------------------------+
| factorial(2)                 |
| local slot 0: n = 2          |
+------------------------------+
| factorial(3)                 |
| local slot 0: n = 3          |
+------------------------------+
| caller                       |
+------------------------------+
Đáy stack
~~~

Mỗi frame giữ n riêng. Khi factorial(1) trả về 1, frame đó bị loại; factorial(2) tiếp tục và tính 2 * 1; sau đó factorial(3) tính 3 * 2.

Các frame của cùng một phương thức có thể chứa cùng một slot index, nhưng đó là các vùng dữ liệu khác nhau vì chúng thuộc các invocation khác nhau.

### 5.2. StackOverflowError

Đệ quy không có điều kiện dừng hoặc chuỗi lời gọi quá sâu có thể làm JVM stack vượt giới hạn. Khi không thể tạo thêm frame, JVM có thể ném StackOverflowError.

~~~java
static void recurse() {
    recurse();
}
~~~

Mỗi lần recurse gọi lại chính nó, một invocation mới được tạo. Vì không có điều kiện dừng, frame tiếp tục được thêm vào stack cho đến khi đạt giới hạn.

StackOverflowError thường là dấu hiệu của:

- Đệ quy vô hạn.
- Đệ quy có độ sâu lớn hơn dự kiến.
- Chuỗi lời gọi lồng nhau quá sâu.
- Callback hoặc event handler tạo vòng gọi lặp.

Tăng kích thước stack bằng tùy chọn JVM như -Xss có thể làm thay đổi ngưỡng, nhưng không sửa lỗi logic đệ quy vô hạn. Ngoài ra, stack lớn hơn trên mỗi thread có thể làm tăng mức tiêu thụ bộ nhớ khi ứng dụng tạo nhiều thread.

### 5.3. Stack frame không phải heap object

Frame thuộc JVM stack của thread. Nó không được quản lý như một object thông thường trong Java heap. Khi frame kết thúc, trạng thái invocation tương ứng không còn được dùng theo mô hình thực thi.

Tuy nhiên, một local variable có thể chứa tham chiếu tới object trên heap. Khi tham chiếu đó còn sống và được JVM coi là cần thiết, object có thể còn reachable từ thread stack. Sau khi invocation kết thúc, nếu không còn đường tham chiếu nào khác, object có thể trở thành ứng viên thu gom bởi GC.

Không nên kết luận mọi slot local đều luôn là GC root trong toàn bộ thời gian frame tồn tại. JVM dùng thông tin liveness và metadata nội bộ để xác định tham chiếu nào cần được xem xét ở các điểm an toàn.

## 6. Lời gọi phương thức, đối số và giá trị trả về

### 6.1. Đối số đi từ operand stack sang local variables

Trước một lệnh gọi phương thức, bytecode đặt receiver (đối với phương thức instance) và các đối số lên operand stack theo thứ tự yêu cầu của lệnh gọi. Descriptor của phương thức xác định số lượng và kiểu đối số.

Khi lời gọi được thực hiện, JVM tạo frame callee và khởi tạo các local variable slot tương ứng từ receiver và đối số. Các giá trị này trở thành tham số của invocation mới.

Ví dụ:

~~~java
static int combine(int a, int b) {
    return a * 10 + b;
}

static int run() {
    return combine(4, 7);
}
~~~

Trong run, bytecode cần đặt hai đối số lên operand stack trước khi gọi combine. Khi combine bắt đầu, frame mới có slot 0 chứa 4 và slot 1 chứa 7.

### 6.2. Các lệnh invoke

Một số lệnh gọi phương thức JVM:

| Lệnh | Trường hợp sử dụng phổ biến |
|---|---|
| invokestatic | Gọi phương thức static. |
| invokevirtual | Gọi phương thức instance theo cơ chế dispatch virtual. |
| invokeinterface | Gọi phương thức qua interface. |
| invokespecial | Một số lời gọi đặc biệt như constructor, private method hoặc lời gọi phù hợp tới phương thức lớp cha. |
| invokedynamic | Lời gọi được liên kết động qua bootstrap method, thường được dùng bởi lambda và một số cơ chế ngôn ngữ/runtime. |

Các lệnh invoke lấy receiver và đối số khỏi operand stack theo descriptor, thực hiện quá trình gọi phù hợp, rồi tiếp tục caller khi callee kết thúc.

Không phải tất cả lời gọi đều giống nhau về dispatch. invokestatic không có receiver; invokevirtual và invokeinterface cần xác định implementation phù hợp với kiểu đối tượng runtime; invokespecial có quy tắc lựa chọn đích riêng; invokedynamic dựa trên cơ chế liên kết động.

### 6.3. Giá trị trả về quay lại caller

Một phương thức có kiểu trả về khác void sẽ dùng lệnh return phù hợp:

| Lệnh | Kiểu kết quả |
|---|---|
| ireturn | int và các kiểu nhỏ được biểu diễn như int |
| lreturn | long |
| freturn | float |
| dreturn | double |
| areturn | reference |
| return | void |

Khi callee thực hiện lệnh return, frame của callee bị loại. Nếu có kết quả, giá trị đó được đặt vào operand stack của caller để caller tiếp tục sử dụng.

~~~text
Frame caller:
    operand stack trước invoke: [arg1, arg2]

Gọi callee:
    tạo frame mới
    local variables nhận arg1, arg2
    callee thực thi

Callee return:
    loại frame callee
    đẩy result lên operand stack caller

Frame caller:
    operand stack sau invoke: [result]
~~~

Nếu phương thức trả về void, không có giá trị kết quả được đẩy lên operand stack caller.

## 7. Exception và quá trình tháo frame

### 7.1. Exception được xử lý trong frame hiện tại trước

Khi một exception được ném, JVM tìm exception handler phù hợp trong phương thức đang chạy. Class file có exception table mô tả vùng bytecode được bảo vệ, loại exception có thể bắt và vị trí handler.

Nếu tìm thấy handler phù hợp, JVM chuyển điều khiển tới handler trong frame hiện tại. Operand stack tại điểm vào handler được thiết lập theo quy tắc exception handler; throwable được đặt trên stack để bytecode handler xử lý.

Ví dụ:

~~~java
static int parseOrDefault(String value) {
    try {
        return Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
~~~

Nếu parse thành công, phương thức trả về số nguyên. Nếu ném NumberFormatException, JVM tìm handler tương ứng và chuyển tới đoạn mã xử lý exception trong cùng invocation.

### 7.2. Unwinding khi không có handler

Nếu frame hiện tại không có handler phù hợp:

1. JVM loại frame hiện tại khỏi stack.
2. Exception được truyền tới phương thức gọi.
3. JVM tìm handler trong frame của caller.
4. Quá trình lặp lại cho tới khi tìm thấy handler hoặc exception thoát khỏi thread.

~~~mermaid
flowchart TD
    A["Exception được ném trong frame hiện tại"] --> B{"Có handler phù hợp?"}
    B -->|Có| C["Đưa throwable lên operand stack"]
    C --> D["Chạy handler trong frame hiện tại"]
    B -->|Không| E["Loại frame hiện tại"]
    E --> F{"Còn frame caller?"}
    F -->|Có| G["Tìm handler ở caller"]
    G --> B
    F -->|Không| H["Exception thoát khỏi thread"]
~~~

Quá trình này được gọi là stack unwinding. Nó giải thích vì sao stack trace hiển thị chuỗi lời gọi từ điểm exception đi ngược về caller.

### 7.3. finally và cleanup

Compiler Java cần bảo đảm khối finally được thực hiện theo ngữ nghĩa ngôn ngữ khi luồng điều khiển rời khỏi try/catch bình thường hoặc do exception được xử lý theo cách phù hợp. Bytecode có thể chứa nhiều đường cleanup hoặc metadata để hỗ trợ xử lý.

Tuy nhiên, finally không phải cơ chế bảo đảm cleanup khi tiến trình bị dừng cưỡng bức, JVM crash hoặc gọi Runtime.halt(). Cũng không nên nhầm finally với shutdown hook: finally gắn với luồng điều khiển của một lần gọi; shutdown hook gắn với quá trình shutdown bình thường của toàn JVM.

## 8. Frame, thread và bộ nhớ

### 8.1. Mỗi thread có stack riêng

Mỗi thread Java có JVM stack riêng. Do đó:

- Local variable slot của thread A không dùng chung với thread B.
- Operand stack của một invocation không được thread khác truy cập trực tiếp.
- Mỗi thread có chuỗi frame phản ánh các lời gọi đang hoạt động của chính nó.

Nhưng object trên heap có thể được nhiều thread cùng tham chiếu. Local variable riêng không có nghĩa object được tham chiếu là riêng.

~~~text
Thread A                         Thread B
+----------------------+         +----------------------+
| Frame processA       |         | Frame processB       |
| local slot 0: ref ---+----+    | local slot 0: ref ---+---+
| operand stack        |    |    | operand stack        |   |
+----------------------+    |    +----------------------+   |
                            |                               |
                            v                               v
                     +-------------------------------------------+
                     | Heap: SharedOrder                         |
                     | state = ...                               |
                     +-------------------------------------------+
~~~

Nếu hai thread thay đổi cùng một object mà không có đồng bộ phù hợp, ứng dụng có thể gặp race condition. JVM stack riêng không thay thế synchronized, volatile, lock hoặc cấu trúc đồng thời.

### 8.2. Tham chiếu trong frame và garbage collection

Tham chiếu tới object có thể xuất hiện trong local variable slot hoặc operand stack. JVM cần nhận diện các tham chiếu còn sống để GC không thu hồi nhầm object đang được sử dụng.

Các JVM tối ưu có thể dùng metadata như OopMap để mô tả vị trí tham chiếu tại các safepoint. Khi JIT đã loại bỏ hoặc chuyển giá trị khỏi slot theo mô hình bytecode, metadata debug và liveness giúp JVM xác định trạng thái tương ứng.

Do đó, heap dump có thể cho thấy một object còn được giữ bởi thread hoặc một đường tham chiếu runtime, nhưng không phải lúc nào cũng hiển thị trực tiếp mọi giá trị local variable như trong mã nguồn. Khả năng xem local variable phụ thuộc debug information, công cụ và trạng thái JVM.

### 8.3. Frame và native method

Mô hình frame trong bài học tập trung vào phương thức Java. Khi thread đi vào phương thức native, JVM sử dụng cơ chế native phù hợp với triển khai. Native code có thể có stack frame ở cấp native thread và quản lý tài nguyên ngoài Java heap.

Vì vậy, stack trace Java có thể không giải thích đầy đủ mọi hoạt động native. Khi lỗi liên quan JNI hoặc thư viện native, cần xem thêm native stack, crash log và công cụ phân tích tiến trình.

## 9. Frame trong JVM đã tối ưu

### 9.1. Mô hình bytecode và hiện thực JIT

Đặc tả JVM mô tả mỗi invocation Java có frame logic. Nhưng khi JIT tối ưu, một số phương thức có thể được inline vào phương thức gọi. Khi đó, mã máy có thể không tạo một frame vật lý riêng tương ứng với từng lời gọi Java như cách nhìn bytecode.

Ví dụ:

~~~java
static int square(int value) {
    return value * value;
}

static int total(int value) {
    return square(value) + 10;
}
~~~

Nếu JIT inline square vào total, mã máy có thể thực hiện phép nhân ngay trong phần mã của total. Lời gọi square không còn cần một lần chuyển điều khiển riêng trong mã máy đã tối ưu.

Điều này không thay đổi ngữ nghĩa chương trình. JVM lưu metadata đủ để hỗ trợ stack walking, exception, GC và deoptimization. Khi cần, JVM có thể tái tạo logical frame để công cụ runtime hiển thị stack trace phù hợp.

### 9.2. Deoptimization có thể tái tạo trạng thái frame

JIT có thể tối ưu bằng cách giữ một số giá trị trong thanh ghi, loại bỏ biến trung gian hoặc inline phương thức. Nếu giả định tối ưu không còn đúng, JVM có thể deoptimize và khôi phục trạng thái Java cần thiết.

Trạng thái cần khôi phục có thể bao gồm:

- Giá trị local variable còn sống.
- Giá trị trên operand stack tại điểm chuyển đổi.
- Vị trí bytecode cần tiếp tục.
- Các logical frame đã bị inline.

Vì vậy, frame là mô hình quan trọng ngay cả khi mã máy không giữ nguyên cấu trúc frame như bytecode.

### 9.3. Stack trace không nhất thiết là bản sao vật lý của stack

Stack trace biểu diễn chuỗi lời gọi logic mà JVM có thể quan sát. Khi JIT inline phương thức, stack trace vẫn có thể thể hiện các phương thức logic đã inline nhờ metadata. Ngược lại, một số thông tin local variable có thể không còn sẵn nếu compiler tối ưu loại bỏ hoặc không có debug metadata tương ứng.

Khi phân tích thread dump, cần phân biệt:

- Chuỗi phương thức logic hiển thị trong stack trace.
- Frame thực thi ở mức triển khai.
- Giá trị local variable mà debugger có thể hoặc không thể khôi phục.

## 10. Quan sát slot và operand stack bằng công cụ JDK

### 10.1. Dùng javap

Tạo lớp ví dụ:

~~~java
public class SlotDemo {
    static long calculate(int count, long offset, double factor, Object marker) {
        long result = offset + count;
        if (marker != null) {
            result += (long) factor;
        }
        return result;
    }

    int addTo(int delta) {
        return delta + 1;
    }
}
~~~

Biên dịch và xem bytecode:

~~~bash
javac SlotDemo.java
javap -c -v -p SlotDemo
~~~

Các phần cần chú ý:

- max_locals: số slot local variable mà phương thức cần.
- max_stack: độ sâu tối đa của operand stack theo đơn vị slot.
- iload, lload, dload, aload: cách bytecode đọc tham số/biến.
- istore, lstore, dstore, astore: cách bytecode ghi biến.
- getfield/putfield: thao tác trên field instance.
- invoke*: cách bytecode gọi phương thức.
- ireturn/lreturn/areturn/return: cách kết thúc invocation.

Với tùy chọn -v, javap hiển thị thêm Code attribute, exception table và metadata class file. Tên biến có thể xuất hiện nếu class file có LocalVariableTable.

### 10.2. Xem thread dump

Khi ứng dụng đang chạy, có thể lấy thread dump bằng:

~~~bash
jcmd PID Thread.print
~~~

Thay PID bằng process ID thực tế. Thread dump cho thấy trạng thái thread và chuỗi stack trace. Nó hữu ích để:

- Tìm thread đang thực hiện một chuỗi lời gọi quá sâu.
- Xác định thread bị block hoặc chờ lock.
- Nhận diện đệ quy hoặc vòng gọi bất thường.
- Xem phương thức nào đang hoạt động khi hệ thống bị treo.

Thread dump thường không hiển thị toàn bộ local variable value. Muốn xem giá trị biến, cần debugger hoặc công cụ có khả năng đọc local variable và thông tin debug tương ứng.

### 10.3. Dùng JFR để xem stack trace runtime

Java Flight Recorder có thể ghi stack trace cho các sự kiện như allocation, lock contention, thread park và một số hoạt động runtime. Stack trace giúp liên hệ một sự kiện với chuỗi lời gọi đang hoạt động.

Ví dụ, khi điều tra allocation tăng cao, JFR có thể cho biết phương thức nào tạo object và chuỗi caller dẫn tới cấp phát. Dữ liệu này giúp phân biệt object được tạo từ một invocation cụ thể với dữ liệu sống lâu trong heap.

Sự kiện và mức chi tiết phụ thuộc cấu hình recording cùng phiên bản JDK. Không phải mọi local variable đều được ghi trong JFR.

### 10.4. Đọc lỗi theo cấu trúc frame

| Triệu chứng | Thành phần liên quan | Hướng điều tra |
|---|---|---|
| StackOverflowError | JVM stack và chuỗi frame | Kiểm tra đệ quy, vòng gọi và độ sâu lời gọi. |
| VerifyError | Bytecode, local variable và operand stack | Kiểm tra kiểu giá trị, stack depth và bytecode instrumentation. |
| ClassCastException | Giá trị reference trong frame và kiểu object | Kiểm tra kiểu runtime của object và defining class loader. |
| NullPointerException | Reference trong local variable, operand stack hoặc field | Xác định giá trị null tại lệnh gây lỗi và đường gọi liên quan. |
| Thread bị BLOCKED | Frame hiện tại và lock ownership | Xem stack trace, monitor/lock mà thread đang chờ. |
| Object sống lâu ngoài dự kiến | Reference từ frame hoặc đường tham chiếu khác | Dùng heap dump và phân tích GC root/retained path. |
| Giá trị local khó xem trong debugger | Tối ưu JIT và debug metadata | Kiểm tra debug symbols, inline và trạng thái deoptimization. |

## 11. Những nhầm lẫn cần tránh

1. **Cho rằng một phương thức chỉ có một frame trong toàn JVM.** Mỗi invocation có frame riêng; hai thread gọi cùng phương thức có frame riêng, và đệ quy tạo nhiều frame.
2. **Cho rằng slot 0 luôn là tham số đầu tiên.** Với phương thức instance, slot 0 chứa this; với phương thức static, slot 0 thường là tham số đầu tiên.
3. **Cho rằng long và double chiếm một slot.** Trong local variable array, chúng chiếm hai slot liên tiếp.
4. **Cho rằng tên biến Java là thứ bytecode dùng để truy cập.** Bytecode dùng chỉ số slot; tên biến chỉ có thể được lưu thêm trong metadata debug.
5. **Cho rằng local variable slot là thanh ghi CPU.** Slot thuộc mô hình bytecode; JIT có thể đặt giá trị vào thanh ghi hoặc tối ưu loại bỏ biến.
6. **Cho rằng object được lưu trong frame khi biến cục bộ tham chiếu tới nó.** Frame lưu giá trị tham chiếu; object thường nằm trong heap.
7. **Cho rằng operand stack có thể truy cập tùy ý như array.** Operand stack tuân theo LIFO và các lệnh bytecode có quy tắc kiểu/category.
8. **Cho rằng stack frame luôn có hình dạng vật lý giống mô hình đặc tả.** JVM có thể inline và tối ưu, nhưng vẫn phải giữ ngữ nghĩa và khả năng khôi phục trạng thái logic.
9. **Cho rằng thread stack riêng làm cho object thread-safe.** Các thread vẫn có thể chia sẻ object trên heap.
10. **Cho rằng thread dump luôn hiển thị mọi giá trị biến cục bộ.** Stack trace thường hiển thị phương thức và vị trí; local variable value cần debugger và metadata phù hợp.

## Kết luận

Local variable array và operand stack là hai cấu trúc cốt lõi trong stack frame của JVM. Local variable slot lưu tham số và biến cục bộ theo chỉ số; operand stack giữ các giá trị tạm thời để bytecode thực hiện phép tính, truy cập field, gọi phương thức và trả kết quả. Với phương thức instance, slot 0 chứa this; long và double chiếm hai slot liên tiếp.

Mỗi lần gọi phương thức tạo một frame logic riêng trong JVM stack của thread. Frame caller được giữ lại trong khi callee chạy, rồi tiếp tục khi callee trả về. Exception có thể làm JVM tháo frame theo chuỗi caller cho đến khi tìm được handler. Khi đọc bytecode, thread dump hoặc phân tích lỗi StackOverflowError, hãy lần theo local variable slot, operand stack và vòng đời của từng invocation để hiểu chính xác trạng thái thực thi.
