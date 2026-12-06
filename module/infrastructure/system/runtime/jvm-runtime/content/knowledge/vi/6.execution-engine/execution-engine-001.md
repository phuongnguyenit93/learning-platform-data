# Tạo và kết thúc stack frame theo vòng đời lời gọi phương thức

Trong JVM, mỗi lần một phương thức được gọi sẽ có một **khung ngăn xếp** (*stack frame*) đại diện cho lần thực thi đó. Khung chứa dữ liệu cần thiết để phương thức chạy: các tham số và biến cục bộ, ngăn xếp toán hạng, cùng thông tin phục vụ liên kết động. Khi phương thức trả về hoặc kết thúc vì một ngoại lệ không được xử lý tại đó, khung của lần gọi ấy được loại khỏi ngăn xếp của luồng.

Vòng đời này là một phần cốt lõi của **khung thực thi** (*execution frame*) trong JVM. Nó giải thích vì sao lời gọi lồng nhau có thể quay lại đúng vị trí, vì sao đệ quy tạo ra nhiều ngữ cảnh thực thi riêng, và vì sao một ngoại lệ có thể làm nhiều phương thức kết thúc liên tiếp. Đây cũng là nền tảng để đọc stack trace, thread dump và dữ liệu thực thi khi phân tích sự cố runtime.

Sau bài học, bạn có thể:

- Mô tả quan hệ giữa JVM stack, thread và stack frame.
- Giải thích dữ liệu được đặt vào frame khi gọi phương thức.
- Theo dõi quá trình tạo frame, thực thi, trả về và gỡ frame khi ngoại lệ lan truyền.
- Phân biệt vòng đời frame với vòng đời đối tượng trên heap.
- Dùng bytecode, stack trace, thread dump và Java Flight Recorder để kiểm tra một đường gọi phương thức.

## 1. JVM stack và stack frame

Mỗi luồng JVM (*thread*) có một ngăn xếp JVM riêng. Ngăn xếp này lưu các frame của những lần gọi phương thức đang hoạt động trên luồng đó. Khi một phương thức gọi phương thức khác, frame của phương thức được gọi được đặt lên trên frame của phương thức gọi. Khi phương thức bên trong kết thúc, frame trên cùng được gỡ bỏ và luồng tiếp tục từ frame của phương thức gọi.

Ngăn xếp hoạt động theo nguyên tắc **vào sau, ra trước** (*Last In, First Out – LIFO*): frame được tạo gần nhất thường là frame kết thúc trước. Vì mỗi luồng có stack riêng, hai luồng có thể cùng thực thi một phương thức nhưng vẫn có các frame, tham số và biến cục bộ độc lập.

```mermaid
flowchart TD
    A[Luồng main bắt đầu] --> B[Tạo frame main]
    B --> C[main gọi outer]
    C --> D[Đẩy frame outer lên stack]
    D --> E[outer gọi inner]
    E --> F[Đẩy frame inner lên đỉnh stack]
    F --> G[inner trả về và frame inner bị gỡ]
    G --> H[outer tiếp tục rồi trả về]
    H --> I[Frame outer bị gỡ]
    I --> J[main tiếp tục]
```

Stack frame là mô hình thực thi của JVM, không phải một đối tượng Java thông thường được tạo bằng `new`. Đặc tả JVM mô tả mỗi frame gắn với một lần gọi phương thức và thuộc về stack của luồng thực hiện lần gọi đó. Cách một JVM cụ thể bố trí dữ liệu frame trong bộ nhớ là chi tiết triển khai. Vì vậy, không nên đồng nhất khái niệm JVM stack với heap, cũng không nên giả định mọi frame logic luôn tương ứng với một vùng nhớ vật lý cố định.

## 2. Một frame chứa những gì?

Theo mô hình của đặc tả JVM, một frame có ba thành phần quan trọng: mảng biến cục bộ, ngăn xếp toán hạng và tham chiếu đến runtime constant pool của lớp chứa phương thức đang chạy. JVM triển khai có thể lưu thêm dữ liệu nội bộ để quản lý điều khiển và tối ưu thực thi.

### 2.1. Mảng biến cục bộ (*local variables*)

Mảng biến cục bộ chứa tham số và các biến cục bộ được bytecode sử dụng. Mỗi vị trí trong mảng được gọi là một *slot*. Bytecode truy cập chúng bằng chỉ số, chẳng hạn `iload_0` đọc một giá trị số nguyên từ slot 0, còn `aload_1` đọc một tham chiếu từ slot 1.

Với phương thức instance, slot 0 thường chứa tham chiếu `this`; các tham số tiếp theo nằm ở những slot kế tiếp. Phương thức `static` không có `this`, nên slot đầu tiên dành cho tham số đầu tiên. Trong mô hình slot của JVM, giá trị kiểu `long` và `double` chiếm hai slot liên tiếp; các kiểu còn lại chiếm một slot.

Ví dụ:

```java
class Calculator {
    int add(int left, int right) {
        int result = left + right;
        return result;
    }

    static int twice(int value) {
        return value * 2;
    }
}
```

Trong lần gọi `calculator.add(3, 4)`, frame của `add` có `this` ở slot 0, `left` ở slot 1, `right` ở slot 2 và có thể dùng một slot khác cho `result`, tùy cách trình biên dịch bố trí biến. Với lần gọi `Calculator.twice(5)`, frame không có slot `this`; `value` là tham số đầu tiên.

Slot không đồng nghĩa hoàn toàn với biến nguồn trong mã Java. Trình biên dịch có thể tái sử dụng slot cho các biến có vòng đời không giao nhau. Khi tối ưu, JIT còn có thể giữ giá trị trong thanh ghi hoặc loại bỏ một số giá trị không còn cần thiết. Do đó, không phải mọi biến trong mã nguồn đều luôn tồn tại như một ô nhớ độc lập trong frame vật lý.

### 2.2. Ngăn xếp toán hạng (*operand stack*)

Bytecode JVM thực hiện phần lớn phép tính bằng cách lấy toán hạng từ operand stack và đẩy kết quả trở lại stack. Ví dụ, `iload_1` đẩy một giá trị lên stack; `iadd` lấy hai giá trị số nguyên trên đỉnh, cộng chúng và đẩy tổng trở lại.

```text
Trước iadd:       Sau iadd:
  ...               ...
  3                 7
  4
```

Operand stack cũng được dùng để chuẩn bị đối số cho lời gọi phương thức. Bytecode đẩy receiver (nếu có) và các đối số lên stack của frame gọi. Khi lời gọi được thực hiện, các giá trị này được dùng để khởi tạo tham số tương ứng trong frame mới. Những giá trị khác đang nằm bên dưới chúng có thể tiếp tục được giữ trên operand stack của frame gọi trong lúc phương thức con chạy.

Độ sâu tối đa của operand stack được xác định trong metadata bytecode của phương thức, qua thuộc tính `max_stack` trong `Code` attribute. Tương tự, `max_locals` cho biết số slot cần cho mảng biến cục bộ. Bộ xác minh bytecode kiểm tra tính hợp lệ của thao tác trên stack và kiểu dữ liệu trước khi bytecode được thực thi trong các điều kiện tương ứng.

### 2.3. Tham chiếu runtime constant pool

Frame có tham chiếu đến runtime constant pool của lớp chứa phương thức hiện tại. Runtime constant pool lưu các hằng và thông tin biểu tượng được tạo từ constant pool trong class file. Những tham chiếu biểu tượng đến lớp, trường và phương thức có thể được phân giải khi cần trong quá trình liên kết động (*dynamic linking*).

Nhờ thông tin này, bytecode có thể tham chiếu đến phương thức hoặc trường bằng các chỉ mục trong constant pool thay vì phải chứa địa chỉ bộ nhớ cố định. Cơ chế phân giải và liên kết cho phép JVM xác định đích thực thi phù hợp tại runtime, bao gồm các tình huống gọi phương thức đa hình hoặc call site của `invokedynamic`.

### 2.4. Dữ liệu điều khiển và thông tin triển khai

JVM cần biết bytecode nào đang được thực thi và cách tiếp tục sau khi lời gọi hoàn tất. Đặc tả mô tả bộ đếm chương trình (*pc register*) ở cấp luồng; khi một phương thức Java đang chạy, nó chỉ đến lệnh bytecode hiện tại. Khi phương thức kết thúc, luồng tiếp tục tại lệnh sau lệnh gọi trong phương thức gọi. JVM có thể lưu thông tin điều khiển bổ sung trong cấu trúc frame nội bộ.

Đặc tả không bắt buộc mọi JVM phải dùng cùng một cấu trúc vật lý hay một trường dữ liệu cụ thể cho địa chỉ quay về. Khi đọc mô hình frame, hãy tập trung vào hành vi quan sát được: lời gọi tạo một ngữ cảnh mới, ngữ cảnh đó có dữ liệu riêng, và khi kết thúc thì quyền thực thi trở lại frame gọi.

## 3. Frame được tạo khi gọi phương thức

Một lời gọi phương thức trong mã Java được biên dịch thành một trong các lệnh gọi bytecode. Các lệnh thường gặp gồm:

| Lệnh bytecode | Mục đích điển hình |
|---|---|
| `invokestatic` | Gọi phương thức `static`. |
| `invokevirtual` | Gọi phương thức instance với cơ chế phân giải đích động theo lớp thực tế của receiver. |
| `invokeinterface` | Gọi phương thức thông qua kiểu interface. |
| `invokespecial` | Gọi các trường hợp đặc biệt như constructor, phương thức private hoặc lời gọi `super` phù hợp. |
| `invokedynamic` | Gọi thông qua call site được liên kết động, thường gặp trong lambda và nối chuỗi được biên dịch theo cơ chế này. |

Các bước khái niệm khi một phương thức được gọi:

1. **Chuẩn bị receiver và đối số.** Frame gọi thực thi các lệnh đẩy receiver (nếu có) và đối số lên operand stack.
2. **Thực hiện lệnh gọi.** JVM xác định phương thức đích theo loại lệnh gọi và quy tắc phân giải tương ứng.
3. **Tạo frame cho lần gọi mới.** Frame mới có mảng biến cục bộ, operand stack và tham chiếu runtime constant pool phù hợp với phương thức được gọi.
4. **Đưa tham số vào local variables.** Receiver của phương thức instance được đặt ở slot 0; các tham số được đặt vào các slot tiếp theo theo descriptor của phương thức. Phương thức `static` không có receiver.
5. **Chuyển quyền thực thi.** Frame mới trở thành frame hiện hành của luồng; bytecode của phương thức được gọi bắt đầu chạy.

Frame của phương thức gọi vẫn còn trên stack. Nó tạm ngừng thực thi tại lời gọi và giữ trạng thái cần thiết để tiếp tục sau khi phương thức con kết thúc. Vì vậy, một lời gọi lồng nhau không ghi đè biến cục bộ của phương thức gọi bằng biến cục bộ của phương thức được gọi.

### Ví dụ: lời gọi lồng nhau

```java
public class FrameDemo {
    static int inner(int n) {
        int doubled = n * 2;
        return doubled;
    }

    static int outer(int x) {
        int result = inner(x);
        return result + 1;
    }

    public static void main(String[] args) {
        int answer = outer(10);
        System.out.println(answer);
    }
}
```

Khi `main` gọi `outer(10)`, stack của luồng `main` có thể được hình dung như sau (frame trên cùng là frame hiện hành):

```text
Đỉnh stack
┌──────────────────────────────┐
│ outer(x = 10)                │  đang chạy trước khi gọi inner
├──────────────────────────────┤
│ main(args = ...)             │  đang tạm dừng tại lời gọi outer
└──────────────────────────────┘
Đáy stack
```

Khi `outer` gọi `inner(10)`, JVM tạo thêm frame `inner`:

```text
Đỉnh stack
┌──────────────────────────────┐
│ inner(n = 10)                │  frame hiện hành
├──────────────────────────────┤
│ outer(x = 10, ...)           │  chờ inner trả về
├──────────────────────────────┤
│ main(args = ...)             │  chờ outer trả về
└──────────────────────────────┘
Đáy stack
```

`inner` tính `20` rồi trả về. Frame `inner` bị gỡ; giá trị trả về được đặt lên operand stack của `outer`. `outer` tiếp tục, cộng thêm `1`, trả về `21` và frame `outer` bị gỡ. Cuối cùng, `main` tiếp tục với `answer = 21`.

Mỗi lần gọi `inner` đều có frame riêng. Nếu `inner` được gọi đồng thời bởi nhiều luồng, mỗi luồng có frame riêng trên stack của chính nó; các frame không được chia sẻ giữa các luồng.

## 4. Frame kết thúc khi phương thức trả về bình thường

Một phương thức có thể kết thúc bình thường bằng lệnh return phù hợp với kiểu trả về:

| Lệnh | Kiểu trả về |
|---|---|
| `ireturn` | Các kiểu dùng nhóm giá trị int trong bytecode: `int`, `boolean`, `byte`, `char`, `short`. |
| `lreturn` | `long`. |
| `freturn` | `float`. |
| `dreturn` | `double`. |
| `areturn` | Tham chiếu đối tượng hoặc mảng. |
| `return` | `void`. |

Khi lệnh return hoàn tất, JVM kết thúc lần gọi hiện tại và gỡ frame tương ứng khỏi stack của luồng. Nếu phương thức có giá trị trả về, giá trị đó được chuyển về operand stack của frame gọi. Frame gọi trở thành frame hiện hành và tiếp tục từ lệnh sau lệnh gọi.

Ví dụ, với `int value = outer(10);`, frame `main` chờ ở lời gọi `outer`. Khi `outer` thực hiện `ireturn`, giá trị trả về được đưa về ngữ cảnh gọi trong `main`; frame `main` tiếp tục thực thi các bytecode tiếp theo.

Nếu phương thức trả về `void`, lệnh `return` kết thúc frame mà không chuyển giá trị kết quả. Việc trả về khỏi constructor cũng dùng `return` sau khi phần thân constructor hoàn tất.

Lưu ý: frame của phương thức gọi không bị tạo lại khi phương thức con trả về. Nó vẫn là frame cũ, với các biến cục bộ và trạng thái operand stack đã được bảo toàn trong thời gian chờ.

## 5. Frame kết thúc khi ngoại lệ lan truyền

Một phương thức cũng có thể kết thúc bất thường (*abrupt completion*) khi một ngoại lệ được ném ra và không có handler phù hợp trong chính phương thức đó. Bytecode `athrow` có thể chủ động ném một đối tượng ngoại lệ; nhiều lệnh khác cũng có thể gây ngoại lệ, chẳng hạn truy cập tham chiếu `null`, chia số nguyên cho 0 hoặc truy cập mảng ngoài phạm vi.

Khi ngoại lệ phát sinh, JVM kiểm tra exception table của phương thức hiện tại để tìm exception handler có vùng bảo vệ bao phủ vị trí bytecode đang thực thi và có kiểu ngoại lệ tương thích.

- **Tìm thấy handler trong frame hiện tại:** JVM chuyển điều khiển đến handler đó. Operand stack của frame được xóa, đối tượng ngoại lệ được đặt lên operand stack, và frame tiếp tục thực thi tại handler. Frame chưa bị gỡ.
- **Không tìm thấy handler:** lần gọi hiện tại kết thúc bất thường. JVM gỡ frame đó và tiếp tục tìm handler trong frame của phương thức gọi.
- **Không có handler ở bất kỳ frame nào:** ngoại lệ thoát khỏi luồng; JVM chuyển nó đến cơ chế xử lý ngoại lệ không được bắt của luồng.

Quá trình lần lượt gỡ các frame khi ngoại lệ truyền ngược lên được gọi là **gỡ ngăn xếp** (*stack unwinding*). Nó làm cho các phương thức đã bị thoát do ngoại lệ không tiếp tục chạy những lệnh còn lại sau điểm phát sinh lỗi.

### Ví dụ: ngoại lệ được bắt ở frame gọi

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return -1;
    }
}

static void process() {
    int value = parseOrDefault("not-a-number");
    System.out.println(value);
}
```

Khi `Integer.parseInt` ném `NumberFormatException`, JVM tìm handler trong lần gọi `parseInt`. Nếu không có handler phù hợp, frame của lần gọi đó bị gỡ và ngoại lệ truyền về `parseOrDefault`. Handler `catch` của `parseOrDefault` phù hợp nên JVM chuyển đến handler trong frame này; frame `parseOrDefault` vẫn tồn tại, nhận đối tượng ngoại lệ trên operand stack và thực thi `return -1`. Sau đó `process` tiếp tục.

### `finally` và try-with-resources

JVM không có một lệnh bytecode riêng tên là `finally`. Trình biên dịch biến các nhánh kết thúc bình thường và bất thường thành bytecode cùng các exception handler cần thiết để chạy phần dọn dẹp theo ngữ nghĩa Java. Vì vậy, khi đọc bytecode hoặc stack trace, hãy nhớ rằng việc thực thi `finally` là kết quả của mã đã biên dịch và cơ chế xử lý ngoại lệ.

Tương tự, try-with-resources được biên dịch thành các lời gọi đóng tài nguyên và logic xử lý ngoại lệ tương ứng. Nếu phương thức kết thúc do ngoại lệ, các thao tác đóng tài nguyên được biên dịch vẫn có thể chạy trước khi frame của phương thức bị gỡ hoàn toàn.

## 6. Frame và phương thức `synchronized`

Với phương thức instance được khai báo `synchronized`, luồng phải lấy monitor của đối tượng receiver trước khi thực thi phần thân phương thức. Với phương thức `static synchronized`, monitor thuộc đối tượng `Class` tương ứng. Khi phương thức hoàn tất bình thường hoặc bất thường, monitor được nhả tự động theo ngữ nghĩa của lời gọi synchronized.

Nếu luồng chưa lấy được monitor, nó phải chờ trước khi tiếp tục thực thi phần thân phương thức. Khi phân tích thread dump, trạng thái chờ monitor có thể giúp xác định luồng đang bị chặn ở đâu và luồng nào đang giữ khóa.

Khối `synchronized` trong thân phương thức được biểu diễn bằng các lệnh bytecode như `monitorenter` và `monitorexit`. Trình biên dịch tạo logic xử lý để bảo đảm monitor được nhả khi luồng rời khối theo các đường điều khiển thông thường và ngoại lệ.

Monitor gắn với ngữ nghĩa đồng bộ hóa của lần gọi hoặc khối synchronized; không nên hiểu rằng đối tượng khóa được lưu như một biến cục bộ thông thường trong frame.

## 7. Đệ quy: nhiều frame cho cùng một phương thức

Đệ quy xảy ra khi một phương thức gọi lại chính nó, trực tiếp hoặc gián tiếp. Mỗi lần gọi tạo một frame mới với tham số và biến cục bộ riêng, kể cả khi tất cả frame thuộc cùng một phương thức.

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

Khi gọi `factorial(4)`, các lần gọi đang hoạt động lần lượt là `factorial(4)`, `factorial(3)`, `factorial(2)` và `factorial(1)`. Mỗi frame giữ giá trị `n` của riêng lần gọi. Frame `factorial(1)` trả về trước; sau đó các frame phía dưới lần lượt tiếp tục phép nhân và trả về theo thứ tự LIFO.

Đệ quy không có điều kiện dừng phù hợp hoặc có độ sâu quá lớn có thể làm stack của luồng vượt giới hạn và gây `StackOverflowError`. Một phương thức có frame lớn cũng có thể làm stack tăng nhanh hơn dự kiến. Khi gặp lỗi này, cần kiểm tra cả độ sâu lời gọi lẫn đường đi đệ quy, không chỉ tìm một vòng lặp trong mã nguồn.

## 8. Quan hệ giữa frame, heap và JIT

Frame và đối tượng trên heap có vòng đời khác nhau.

- Frame thuộc một lần gọi phương thức và kết thúc khi lần gọi đó kết thúc.
- Đối tượng được tạo bằng `new` thường được cấp phát trên heap và có thể tồn tại sau khi phương thức tạo ra nó đã trả về, miễn là vẫn còn đường tham chiếu đến đối tượng.
- Một slot trong local variables có thể chứa tham chiếu đến đối tượng trên heap. Khi frame bị gỡ, tham chiếu nằm trong frame đó không còn được giữ bởi frame; đối tượng chỉ có thể được thu gom nếu không còn đường tham chiếu sống nào khác.

Ví dụ:

```java
static User createUser() {
    User user = new User("Lan");
    return user;
}

User current = createUser();
```

Frame của `createUser` kết thúc sau khi trả về. Đối tượng `User` vẫn có thể tồn tại vì tham chiếu trả về được lưu vào `current` trong frame của phương thức gọi. Việc frame kết thúc không đồng nghĩa đối tượng mà frame từng tham chiếu bị xóa khỏi heap.

Các tham chiếu còn sống trong stack là một phần của tập gốc mà bộ thu gom rác (*garbage collector – GC*) cần xem xét, cùng với các gốc khác như biến toàn cục và tham chiếu nội bộ của JVM. Trong mã đã tối ưu, JVM dùng thông tin liveness và bản đồ thanh ghi để xác định tham chiếu nào thực sự còn sống; một biến trong mã nguồn không nhất thiết giữ đối tượng sống đến hết phạm vi cú pháp của biến.

JIT (*Just-In-Time compiler*) có thể biên dịch bytecode thành mã máy và tối ưu lời gọi bằng cách inline phương thức. Khi inline, một lời gọi Java logic có thể không tạo ra một frame vật lý độc lập tương ứng trên native stack. JVM vẫn phải duy trì hành vi Java có thể quan sát được; khi cần, runtime có thể tái dựng thông tin frame logic cho stack trace hoặc deoptimization. Vì vậy, stack trace là biểu diễn của đường gọi logic và không phải lúc nào cũng là bản sao trực tiếp từng frame vật lý.

Một số runtime hiện đại còn có thể dùng cách lưu stack khác nhau cho các loại luồng khác nhau. Khi phân tích bộ nhớ, hãy phân biệt mô hình JVM stack trong đặc tả với cách một phiên bản JVM cụ thể triển khai nó.

## 9. Giới hạn stack và lỗi thường gặp

Stack của một luồng có giới hạn. Tùy triển khai JVM, stack có thể có kích thước cố định hoặc được mở rộng trong giới hạn tài nguyên. Khi không thể đáp ứng nhu cầu stack, JVM có thể phát sinh các lỗi sau:

| Lỗi | Tình huống điển hình | Hướng kiểm tra |
|---|---|---|
| `StackOverflowError` | Một luồng cần thêm stack nhưng vượt giới hạn, thường do đệ quy sâu hoặc chuỗi gọi quá sâu. | Đọc stack trace, tìm chuỗi frame lặp lại, kiểm tra điều kiện dừng và độ sâu lời gọi. |
| `OutOfMemoryError` liên quan đến stack | JVM cần mở rộng stack nhưng không thể cấp phát thêm tài nguyên. | Kiểm tra giới hạn bộ nhớ, số lượng luồng và cấu hình stack của JVM. |
| Không tạo được luồng mới | Hệ điều hành hoặc JVM không còn đủ tài nguyên để tạo luồng và stack tương ứng. | Kiểm tra số luồng, tài nguyên tiến trình, giới hạn hệ điều hành và kích thước stack cấu hình. |

Trong HotSpot, `-Xss` thường được dùng để cấu hình kích thước stack cho platform thread. Giá trị mặc định phụ thuộc nền tảng và bản dựng JVM; tăng `-Xss` có thể cho phép mỗi luồng đi sâu hơn nhưng cũng làm tăng tài nguyên cần thiết cho nhiều luồng. Hãy đo và kiểm tra theo môi trường thực tế trước khi thay đổi cấu hình.

Không nên mặc định mọi `OutOfMemoryError` đều liên quan đến heap. Heap exhaustion, metaspace exhaustion, không tạo được native thread và không thể mở rộng stack là những tình huống khác nhau, cần đối chiếu thông báo lỗi và dữ liệu runtime tương ứng.

## 10. Quan sát vòng đời frame trong thực tế

Mỗi công cụ runtime cho một góc nhìn khác nhau. Không có một loại dump nào thể hiện toàn bộ vòng đời frame, biến cục bộ và trạng thái heap cùng lúc.

### 10.1. Xem bytecode của lời gọi và lệnh return

Biên dịch lớp rồi dùng `javap` để xem bytecode:

```bash
javac FrameDemo.java
javap -c -p FrameDemo
```

Với một phương thức dạng:

```java
static int twice(int x) {
    return inner(x) * 2;
}
```

bytecode có thể có dạng khái quát:

```text
0: iload_0
1: invokestatic  #...  // inner:(I)I
4: iconst_2
5: imul
6: ireturn
```

`iload_0` đẩy đối số lên operand stack. `invokestatic` thực hiện lời gọi `inner`; frame của `twice` tạm dừng trong khi frame của `inner` chạy. Khi `inner` trả về, kết quả nằm trên operand stack của `twice`; `iconst_2` đẩy số 2, `imul` nhân hai giá trị và `ireturn` kết thúc frame `twice`.

Bytecode thực tế có thể khác về chỉ số constant pool, vị trí lệnh và cách trình biên dịch sắp xếp thao tác. Hãy dùng đầu ra `javap` của chính class file đang điều tra thay vì dựa vào một đoạn minh họa cố định.

### 10.2. Đọc stack trace và thread dump

Stack trace thể hiện chuỗi lời gọi logic tại thời điểm ngoại lệ được tạo hoặc tại thời điểm stack được chụp. Frame ở đầu danh sách thường là vị trí đang thực thi gần nhất; các dòng tiếp theo là những phương thức gọi phía dưới.

Ví dụ:

```text
Exception in thread "main" java.lang.IllegalArgumentException
    at app.Parser.parse(Parser.java:42)
    at app.Service.load(Service.java:18)
    at app.Main.main(Main.java:9)
```

Có thể đọc từ trên xuống: `main` gọi `Service.load`, `load` gọi `Parser.parse`, và ngoại lệ được ném tại `parse`. Khi không có handler phù hợp trong `parse`, ngoại lệ có thể lan truyền về `load`, rồi `main`.

Để chụp thread dump của một tiến trình Java đang chạy, có thể dùng:

```bash
jcmd <pid> Thread.print
```

hoặc:

```bash
jstack <pid>
```

Thread dump giúp trả lời: luồng đang chạy ở phương thức nào, đang chờ monitor hay tài nguyên nào, có nhiều luồng cùng mắc ở một đường gọi hay không, và có chuỗi lời gọi lặp lại bất thường hay không. Chụp nhiều thread dump cách nhau một khoảng thời gian có thể giúp phân biệt một luồng chỉ đang bận nhất thời với một luồng bị kẹt lâu.

### 10.3. Kết hợp Java Flight Recorder

Java Flight Recorder (JFR) thu thập sự kiện runtime với chi phí thường thấp khi dùng cấu hình phù hợp. Các sự kiện như execution sample, allocation và monitor contention có thể đi kèm stack trace, giúp liên hệ một đường gọi phương thức với CPU, cấp phát đối tượng hoặc thời gian chờ khóa.

Ví dụ, có thể ghi một bản profile ngắn bằng `jcmd`:

```bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=60s filename=runtime-profile.jfr
```

Sau khi ghi xong, mở file JFR bằng Java Mission Control hoặc dùng công cụ `jfr` để xem các sự kiện. Stack trace trong JFR cho biết đường gọi liên quan đến sự kiện; nó không phải nhật ký ghi lại mọi lần push và pop frame.

### 10.4. Phân biệt thread dump, heap dump và GC log

| Dữ liệu | Trả lời tốt câu hỏi nào? | Giới hạn khi điều tra frame |
|---|---|---|
| Thread dump | Luồng đang ở đâu, đang chờ gì, chuỗi gọi hiện tại ra sao? | Là ảnh chụp tại một thời điểm; không ghi lại mọi lần gọi và trả về trong quá khứ. |
| Heap dump | Đối tượng nào đang tồn tại, tham chiếu giữ chúng sống và cấu trúc heap ra sao? | Không phải bản ghi đầy đủ các frame đang hoạt động hay lịch sử lời gọi phương thức. |
| GC log | GC xảy ra khi nào, pause và áp lực bộ nhớ có biểu hiện gì? | Không trực tiếp mô tả việc tạo hoặc gỡ frame. |
| JFR | Sự kiện runtime nào xảy ra và các stack trace liên quan là gì? | Chỉ có các sự kiện được cấu hình/ghi nhận; không phải trace đầy đủ từng lệnh bytecode. |

Nếu nghi ngờ một phương thức giữ tham chiếu khiến đối tượng không được thu gom, hãy kết hợp heap dump với đường tham chiếu và thông tin stack/root phù hợp. Nếu nghi ngờ luồng bị treo hoặc đệ quy sâu, thread dump thường là điểm bắt đầu trực tiếp hơn. Nếu nghi ngờ một đường gọi tiêu tốn CPU hoặc tạo nhiều đối tượng, JFR có thể cung cấp bằng chứng theo thời gian. GC log bổ sung bối cảnh về hoạt động bộ nhớ, nhưng không thay thế stack trace.

## 11. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Mỗi phương thức chỉ có một frame. | Mỗi **lần gọi** phương thức có một frame logic riêng. Đệ quy tạo nhiều frame cho cùng phương thức. |
| Frame được lưu trên heap như một object Java. | Frame thuộc mô hình stack của luồng; cách bố trí vật lý là chi tiết triển khai JVM. |
| Khi phương thức con trả về, frame của phương thức gọi cũng được tạo lại. | Frame gọi vẫn tồn tại và tiếp tục từ trạng thái đã lưu. |
| Mọi ngoại lệ đều làm frame hiện tại bị gỡ ngay. | Nếu handler phù hợp nằm trong chính frame hiện tại, JVM chuyển đến handler và frame tiếp tục chạy. |
| Frame kết thúc thì các object mà nó tham chiếu bị xóa. | Đối tượng chỉ có thể được GC thu gom khi không còn đường tham chiếu sống nào giữ nó. |
| Mỗi frame logic luôn là một frame vật lý riêng trong mã máy. | JIT có thể inline và tối ưu frame vật lý; runtime vẫn phải duy trì hành vi Java có thể quan sát. |
| Heap dump cho biết chính xác phương thức nào đang chạy. | Thread dump và stack trace phù hợp hơn để xem chuỗi gọi của luồng; heap dump tập trung vào đối tượng và tham chiếu. |

## 12. Quy trình phân tích một vấn đề liên quan đến stack frame

Khi điều tra sự cố, hãy bắt đầu từ biểu hiện và chọn dữ liệu tương ứng:

1. **Nếu gặp `StackOverflowError`:** đọc stack trace, tìm các frame lặp lại, lần theo điều kiện dừng và xác định đầu vào làm tăng độ sâu gọi.
2. **Nếu luồng bị treo hoặc chờ lâu:** chụp thread dump, xác định trạng thái luồng, frame hiện tại và monitor/tài nguyên mà luồng đang chờ. Nếu cần, chụp thêm dump để so sánh.
3. **Nếu một đường gọi tiêu tốn CPU:** dùng JFR hoặc profiler để xem execution samples và stack trace, sau đó đối chiếu với mã nguồn và bytecode.
4. **Nếu nghi ngờ tham chiếu sống quá lâu:** kiểm tra heap dump và đường tham chiếu từ GC root; dùng thread dump/JFR để bổ sung bối cảnh thực thi.
5. **Nếu cần hiểu chính xác cách gọi được biên dịch:** dùng `javap -c -v` để xem lệnh gọi, kiểu trả về, exception table và metadata của phương thức.

Không kết luận chỉ từ một ảnh chụp. Một thread dump là trạng thái tại một thời điểm; một mẫu JFR là bằng chứng lấy mẫu; heap dump phản ánh đối tượng tại thời điểm chụp. Đối chiếu nhiều nguồn giúp phân biệt nguyên nhân thực sự với triệu chứng nhất thời.

## 13. Tự kiểm tra

**Tình huống 1:** `main` gọi `A`, `A` gọi `B`. Khi `B` trả về bình thường, frame nào bị gỡ và frame nào tiếp tục chạy?

**Gợi ý:** Chỉ frame của lần gọi `B` bị gỡ. Frame `A` vẫn tồn tại và tiếp tục sau lệnh gọi `B`.

**Tình huống 2:** `B` ném ngoại lệ. `A` có `catch` phù hợp bao quanh lời gọi `B`. Frame nào bị gỡ?

**Gợi ý:** Nếu ngoại lệ không được bắt trong `B`, frame `B` bị gỡ khi ngoại lệ lan truyền. Handler trong `A` nhận ngoại lệ; frame `A` vẫn tồn tại và tiếp tục tại handler.

**Tình huống 3:** Một phương thức tạo đối tượng, trả về tham chiếu rồi kết thúc. Đối tượng có bị thu gom ngay khi frame kết thúc không?

**Gợi ý:** Không. Nếu frame gọi lưu tham chiếu trả về, đối tượng vẫn còn được tham chiếu và chưa đủ điều kiện để GC thu gom.

**Tình huống 4:** Một thread dump cho thấy hàng trăm frame của cùng một phương thức. Điều đó gợi ý điều gì?

**Gợi ý:** Có thể có đệ quy sâu hoặc chuỗi gọi lặp. Hãy kiểm tra điều kiện dừng, dữ liệu đầu vào và xem các dump khác có cùng mẫu hay không.

## Kết luận

Stack frame là ngữ cảnh thực thi của một lần gọi phương thức. JVM tạo frame khi phương thức được gọi, dùng local variables và operand stack để thực thi bytecode, rồi gỡ frame khi phương thức trả về hoặc kết thúc bất thường. Nếu có handler trong frame hiện tại, ngoại lệ được xử lý ngay tại đó; nếu không, frame bị gỡ và ngoại lệ lan truyền về caller. Hiểu đúng vòng đời này giúp giải thích lời gọi lồng nhau, đệ quy, stack trace, đồng bộ hóa và các lỗi liên quan đến stack, đồng thời chọn đúng công cụ runtime để điều tra.
