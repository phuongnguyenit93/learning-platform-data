# Lệnh tạo đối tượng, truy cập trường và điều khiển luồng

## Mục tiêu bài học

Trong bytecode JVM, các thao tác quen thuộc như `new`, đọc/ghi thuộc tính, truy cập phần tử mảng, `if`, `for` và `switch` được biểu diễn bằng những lệnh cụ thể. Mỗi lệnh làm việc với local variable, operand stack hoặc tham chiếu đến cấu trúc lớp trong runtime. Khi đọc `javap -c`, bạn cần hiểu các lệnh này để lần theo cách JVM tạo đối tượng, thay đổi trạng thái và quyết định nhánh thực thi.

Bài học này tập trung vào ba nhóm thao tác: tạo đối tượng và mảng, truy cập trường và phần tử, điều khiển luồng bằng nhánh và bảng chuyển tiếp. Sau bài học, bạn có thể:

- Giải thích vai trò của `new`, `dup`, `invokespecial` và lệnh cấp phát mảng.
- Đọc các lệnh `getfield`, `putfield`, `getstatic`, `putstatic` và các lệnh load/store phần tử mảng.
- Theo dõi giá trị trên local variable và operand stack khi đọc bytecode.
- Nhận diện các lệnh rẽ nhánh, vòng lặp, `switch` và đường xử lý ngoại lệ.
- Dùng `javap -c -v` để liên hệ mã Java với bytecode mà compiler sinh ra.

## 1. Hai nơi chứa dữ liệu khi thực thi một phương thức

Mỗi lần gọi phương thức tạo một stack frame trên JVM stack của luồng đang gọi. Trong frame, hai vùng rất quan trọng khi đọc bytecode là **local variables** và **operand stack**.

- **Local variables** là các slot chứa tham số và biến cục bộ. Lệnh `iload`, `aload`, `istore` hoặc `astore` chuyển giá trị giữa local variable và operand stack.
- **Operand stack** là ngăn xếp thao tác mà các lệnh bytecode dùng để lấy toán hạng và đặt kết quả. Các lệnh số học, truy cập trường, gọi phương thức và rẽ nhánh thường tiêu thụ hoặc tạo giá trị trên stack này.

Ví dụ, phương thức Java:

```java
static int add(int left, int right) {
    return left + right;
}
```

Có thể được biểu diễn bằng bytecode tương đương:

```text
iload_0       // đưa local variable 0 lên operand stack
iload_1       // đưa local variable 1 lên operand stack
iadd          // lấy hai int, cộng và đẩy kết quả
ireturn       // trả int ở đỉnh stack về caller
```

Trong phương thức static này, hai tham số nằm ở slot 0 và 1. Với phương thức instance, slot 0 thường chứa `this`, nên tham số đầu tiên thường bắt đầu ở slot 1. Kiểu `long` và `double` chiếm hai slot local variable theo mô hình JVM; các kiểu còn lại như `int`, reference, `float` chiếm một slot. Operand stack được mô tả theo đơn vị value và kiểu của từng giá trị.

Sơ đồ đơn giản khi thực thi `iadd`:

```mermaid
flowchart LR
    A["Local 0: left"] --> C["iload_0"]
    B["Local 1: right"] --> D["iload_1"]
    C --> S["Operand stack: left, right"]
    D --> S
    S --> E["iadd"]
    E --> R["Operand stack: result"]
    R --> F["ireturn"]
```

Các lệnh bytecode được verifier kiểm tra về kiểu và chiều cao stack. Một đường thực thi không thể lấy một `int` như thể đó là reference hoặc kết thúc phương thức với stack không hợp lệ.

## 2. Tạo đối tượng: new, dup và invokespecial

### 2.1. Lệnh `new` cấp phát đối tượng

Trong mã Java, toán tử `new` thường vừa tạo đối tượng vừa gọi constructor:

```java
User user = new User("An");
```

Ở bytecode, hai việc đó là các bước riêng. Lệnh `new` tham chiếu đến một lớp trong constant pool và yêu cầu JVM tạo một đối tượng chưa hoàn tất khởi tạo. Giá trị reference chưa khởi tạo được đẩy lên operand stack. Constructor được gọi bằng `invokespecial` với tên phương thức đặc biệt `<init>`.

Một chuỗi bytecode thường gặp:

```text
new           # User
dup
ldc           # "An"
invokespecial # User.<init>(Ljava/lang/String;)V
astore_1
```

Giải thích từng lệnh:

1. `new User`: tạo đối tượng và đẩy reference chưa khởi tạo lên stack.
2. `dup`: nhân đôi reference trên đỉnh stack. Một bản được dùng làm receiver cho constructor, bản còn lại giữ lại để gán cho biến.
3. `ldc`: nạp hằng số chuỗi từ constant pool lên stack.
4. `invokespecial User.<init>`: gọi constructor của `User`.
5. `astore_1`: lấy reference đã khởi tạo khỏi stack và lưu vào local variable slot 1.

`dup` xuất hiện vì constructor trả về `void`. Sau `invokespecial`, không có giá trị trả về để giữ reference. Bản sao được tạo trước đó giúp reference của đối tượng còn lại trên stack.

Sơ đồ stack ở mức khái niệm:

```mermaid
flowchart TD
    A["new User: [ref chưa khởi tạo]"] --> B["dup: [ref, ref]"]
    B --> C["ldc 'An': [ref, ref, String]"]
    C --> D["invokespecial <init>: [ref đã khởi tạo]"]
    D --> E["astore_1: lưu ref vào local 1"]
```

Verifier theo dõi trạng thái đặc biệt của reference chưa khởi tạo. Mã không thể tùy ý dùng reference đó như một đối tượng bình thường trước khi constructor thích hợp hoàn tất. Nếu constructor ném ngoại lệ, đối tượng không được đưa vào sử dụng như một instance đã khởi tạo.

### 2.2. Constructor và `invokespecial`

Constructor trong class file có tên `<init>` và descriptor trả về `V` (void). Nó không phải phương thức thông thường được gọi bằng `invokevirtual`. `invokespecial` cũng được dùng cho một số lời gọi đặc biệt khác, chẳng hạn constructor của lớp cha hoặc lời gọi phương thức private/super theo quy tắc JVM.

Ví dụ:

```java
class Animal {
    Animal() {
        System.out.println("Animal constructed");
    }
}

class Dog extends Animal {
    Dog() {
        super();
        System.out.println("Dog constructed");
    }
}
```

Constructor `Dog()` gọi constructor của `Animal` bằng một lời gọi đặc biệt. Thứ tự khởi tạo lớp cha trước lớp con là một phần quan trọng của ngữ nghĩa Java. Khi đọc bytecode, hãy tìm `aload_0` (đưa `this` lên stack) rồi `invokespecial Animal.<init>()V` trong constructor của `Dog`.

### 2.3. Khởi tạo trường mặc định và phép gán trong constructor

Khi đối tượng được cấp phát, các trường instance nhận giá trị mặc định theo kiểu: số là 0, boolean là false, reference là null. Sau đó constructor và các bộ khởi tạo instance thực hiện các phép gán tường minh.

```java
class Counter {
    private int value;

    Counter(int initial) {
        value = initial;
    }
}
```

Phép gán `value = initial` trong constructor sẽ được biểu diễn bằng việc nạp `this`, nạp `initial`, rồi dùng `putfield`. Không có lệnh bytecode riêng tên “khởi tạo trường”; việc ghi trường vẫn dùng lệnh truy cập trường tương ứng.

## 3. Tạo và truy cập mảng

Mảng là đối tượng trong JVM. Mảng có độ dài cố định sau khi được tạo và các phần tử được truy cập bằng chỉ số bắt đầu từ 0.

### 3.1. Tạo mảng một chiều

Với mảng kiểu nguyên thủy, bytecode dùng `newarray`:

```java
int[] scores = new int[3];
```

Chuỗi bytecode thường gặp:

```text
iconst_3
newarray int
astore_1
```

`iconst_3` đẩy độ dài 3 lên stack. `newarray int` lấy độ dài, cấp phát mảng `int` và đẩy reference mảng lên stack. `astore_1` lưu reference vào local variable.

Với mảng reference, dùng `anewarray`:

```java
String[] names = new String[2];
```

```text
iconst_2
anewarray java/lang/String
astore_1
```

`multianewarray` được dùng khi tạo mảng nhiều chiều với nhiều kích thước được chỉ định trong một biểu thức, ví dụ `new int[2][3]`. Mảng nhiều chiều trong Java thực chất là mảng chứa các reference đến những mảng khác; các hàng có thể có độ dài khác nhau nếu được tạo riêng.

### 3.2. Đọc và ghi phần tử mảng

Bytecode dùng nhóm lệnh load/store theo kiểu phần tử:

| Kiểu phần tử | Đọc phần tử | Ghi phần tử |
|---|---|---|
| `int` | `iaload` | `iastore` |
| `long` | `laload` | `lastore` |
| `float` | `faload` | `fastore` |
| `double` | `daload` | `dastore` |
| reference | `aaload` | `aastore` |
| `byte` hoặc `boolean` | `baload` | `bastore` |
| `char` | `caload` | `castore` |
| `short` | `saload` | `sastore` |

Ví dụ:

```java
int[] scores = new int[3];
scores[1] = 95;
int result = scores[1];
```

Bytecode tương đương có dạng:

```text
iconst_3
newarray int
astore_1
aload_1
iconst_1
bipush 95
iastore
aload_1
iconst_1
iaload
istore_2
```

Để ghi phần tử, stack phải có reference mảng, chỉ số và giá trị theo đúng thứ tự mà lệnh yêu cầu. `iastore` tiêu thụ cả ba. Để đọc, `iaload` tiêu thụ reference và chỉ số rồi đẩy giá trị `int` lên stack.

### 3.3. Kiểm tra độ dài và lỗi khi truy cập mảng

Lệnh `arraylength` lấy độ dài của mảng. Ví dụ `scores.length` thường được biểu diễn bằng `aload` để nạp reference rồi `arraylength`.

Các lệnh truy cập mảng thực hiện kiểm tra null và giới hạn chỉ số theo ngữ nghĩa JVM. Nếu reference là `null`, thao tác gây `NullPointerException`. Nếu chỉ số âm hoặc lớn hơn hay bằng độ dài mảng, thao tác gây `ArrayIndexOutOfBoundsException`.

Với mảng reference, `aastore` còn kiểm tra kiểu phần tử được ghi có tương thích với kiểu thành phần runtime của mảng hay không. Nếu không tương thích, JVM ném `ArrayStoreException`.

## 4. Truy cập trường instance và static

Class file lưu mô tả trường trong bảng `fields`. Khi bytecode truy cập một trường, lệnh tham chiếu đến tên lớp, tên trường và descriptor trong constant pool. JVM phân giải tham chiếu đó và kiểm tra quyền truy cập theo quy tắc liên quan.

### 4.1. Trường instance: getfield và putfield

`getfield` đọc trường từ một đối tượng. `putfield` ghi giá trị vào trường của một đối tượng.

Ví dụ:

```java
class Account {
    private int balance;

    void deposit(int amount) {
        balance = balance + amount;
    }

    int getBalance() {
        return balance;
    }
}
```

Phần thân `deposit` thường có dạng tương đương:

```text
aload_0
dup
getfield      # Account.balance:I
iload_1
iadd
putfield      # Account.balance:I
return
```

Giải thích:

1. `aload_0` nạp `this` lên stack.
2. `dup` giữ lại một bản `this` để dùng cho phép ghi sau đó.
3. `getfield` lấy `balance` từ đối tượng và đẩy giá trị int lên stack.
4. `iload_1` nạp tham số `amount`.
5. `iadd` cộng hai giá trị.
6. `putfield` tiêu thụ reference đối tượng và giá trị mới để cập nhật trường.

Đây là lý do phép `balance += amount` không phải một thao tác nguyên tử. Nó gồm đọc, tính toán và ghi. Nếu nhiều thread cập nhật cùng trường mà không có đồng bộ hóa phù hợp, có thể xảy ra race condition và mất cập nhật.

`getfield` và `putfield` cần một reference đối tượng hợp lệ. Nếu reference là `null`, JVM ném `NullPointerException`.

### 4.2. Trường static: getstatic và putstatic

Trường static thuộc về lớp, không thuộc một instance cụ thể. Bytecode dùng `getstatic` để đọc và `putstatic` để ghi.

```java
class Metrics {
    static int total;

    static void increment() {
        total++;
    }
}
```

Phần thân `increment` thường có dạng:

```text
getstatic     # Metrics.total:I
iconst_1
iadd
putstatic     # Metrics.total:I
return
```

Lệnh không cần reference `this`; tham chiếu trường trong constant pool xác định lớp và trường static. Việc truy cập trường static là một trong các hành động có thể kích hoạt class initialization theo quy tắc Java, nếu lớp chưa được khởi tạo.

`total++` cũng không nguyên tử. Dùng `static` không tự động làm trường an toàn khi truy cập đồng thời. Nếu nhiều thread cập nhật, hãy cân nhắc `AtomicInteger`, `synchronized`, lock hoặc cơ chế đồng bộ phù hợp.

### 4.3. Descriptor của trường

Descriptor trong constant pool cho biết kiểu trường theo định dạng JVM:

| Kiểu Java | Descriptor |
|---|---|
| `boolean` | `Z` |
| `byte` | `B` |
| `char` | `C` |
| `short` | `S` |
| `int` | `I` |
| `long` | `J` |
| `float` | `F` |
| `double` | `D` |
| reference `java.lang.String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `String[]` | `[Ljava/lang/String;` |

Ví dụ `Account.balance:I` nghĩa là trường `balance` của lớp `Account` có descriptor `I`, tức `int`. Descriptor giúp JVM xác định chính xác tham chiếu trường trong quá trình linking và resolution.

## 5. Nhóm lệnh thao tác operand stack

Khi đọc bytecode, một số lệnh chỉ thay đổi thứ tự hoặc số lượng giá trị trên operand stack mà không truy cập heap hay gọi phương thức.

| Lệnh | Tác dụng khái quát |
|---|---|
| `dup` | Sao chép value ở đỉnh stack |
| `dup_x1`, `dup_x2` | Sao chép value ở đỉnh và chèn xuống dưới một hoặc nhiều value theo dạng operand hợp lệ |
| `dup2`, `dup2_x1`, `dup2_x2` | Biến thể thao tác với một value hai slot hoặc hai value một slot |
| `pop` | Loại bỏ một value một slot ở đỉnh |
| `pop2` | Loại bỏ một value hai slot hoặc hai value một slot |
| `swap` | Đổi chỗ hai value một slot ở đỉnh |

Các lệnh này có ràng buộc kiểu và dạng value; không thể áp dụng tùy ý lên mọi tổ hợp. Chúng thường xuất hiện trong bytecode do compiler sinh ra để giữ lại reference, sắp xếp receiver và đối số hoặc bỏ giá trị không cần dùng.

Ví dụ chuỗi `new`, `dup`, `invokespecial` ở phần 2 minh họa lý do `dup` hữu ích. Một ví dụ khác là khi compiler cần giữ một reference trên stack trong lúc tính giá trị trường mới.

Không cần thuộc lòng mọi biến thể `dup_x*` để bắt đầu đọc bytecode. Hãy theo dõi kiểu và thứ tự các value trên stack; dùng đặc tả JVM khi cần xác định chính xác dạng stack hợp lệ.

## 6. Điều khiển luồng bằng lệnh nhánh

Bytecode không lưu cấu trúc `if`, `while` hay `for` giống mã nguồn. Compiler chuyển chúng thành phép so sánh, lệnh nhảy có điều kiện và lệnh nhảy vô điều kiện. Mỗi nhánh thường tham chiếu đến một bytecode offset trong cùng phương thức.

### 6.1. Nhánh điều kiện với số nguyên

Các lệnh thường gặp:

| Lệnh | Điều kiện nhảy |
|---|---|
| `ifeq` | Giá trị int trên stack bằng 0 |
| `ifne` | Giá trị int khác 0 |
| `iflt` / `ifle` | Nhỏ hơn 0 / nhỏ hơn hoặc bằng 0 |
| `ifgt` / `ifge` | Lớn hơn 0 / lớn hơn hoặc bằng 0 |
| `if_icmpeq` | Hai int bằng nhau |
| `if_icmpne` | Hai int khác nhau |
| `if_icmplt` / `if_icmple` | Int thứ nhất nhỏ hơn / nhỏ hơn hoặc bằng int thứ hai |
| `if_icmpgt` / `if_icmpge` | Int thứ nhất lớn hơn / lớn hơn hoặc bằng int thứ hai |
| `goto` | Nhảy vô điều kiện |

Ví dụ:

```java
static String grade(int score) {
    if (score >= 60) {
        return "pass";
    }
    return "fail";
}
```

Bytecode có thể tương đương (offset bên dưới chỉ để minh họa; offset thực tế phụ thuộc constant pool và độ dài lệnh):

```text
iload_0
bipush        60
if_icmplt     L_fail
ldc           # "pass"
areturn
L_fail:
ldc           # "fail"
areturn
```

Offset cụ thể phụ thuộc class file và cách compiler bố trí lệnh. Đọc `javap -c`, hãy dùng nhãn offset ở đầu mỗi dòng để xác định đích nhảy thay vì dựa vào con số minh họa trong đoạn trên.

### 6.2. So sánh reference và null

Đối với reference, bytecode có các lệnh:

- `if_acmpeq` và `if_acmpne`: so sánh hai reference theo identity, tức có trỏ đến cùng đối tượng hay không.
- `ifnull` và `ifnonnull`: kiểm tra reference có phải `null` hay không.

So sánh `a == b` với hai reference thường dùng lệnh `if_acmp*`. Phương thức `a.equals(b)` là một lời gọi phương thức, thường là `invokevirtual` hoặc một dạng invoke thích hợp; nó không đồng nghĩa với so sánh reference identity.

### 6.3. Vòng lặp for và while

Ví dụ:

```java
static int sum(int[] values) {
    int result = 0;
    for (int i = 0; i < values.length; i++) {
        result += values[i];
    }
    return result;
}
```

Compiler thường sinh các bước:

1. Khởi tạo biến `i` trong local variable.
2. Kiểm tra `i` với `values.length`.
3. Nếu điều kiện sai, nhảy đến đoạn trả kết quả.
4. Nếu đúng, đọc phần tử mảng và cộng vào `result`.
5. Tăng `i` bằng `iinc`.
6. Dùng `goto` quay về vị trí kiểm tra điều kiện.

Các lệnh có thể thấy:

```text
iconst_0
istore_1       // result = 0
iconst_0
istore_2       // i = 0
...            // kiểm tra i < values.length
...            // đọc values[i] và cộng vào result
iinc 2, 1      // i++
goto ...       // quay lại điều kiện
...            // trả result
```

`iinc index, constant` tăng local variable kiểu int tại slot được chỉ định mà không cần đẩy giá trị lên operand stack. Đây là lệnh thường thấy trong vòng lặp đếm.

Sơ đồ điều khiển tương ứng:

```mermaid
flowchart TD
    A["Khởi tạo result và i"] --> B{"i < values.length?"}
    B -->|"Có"| C["Đọc values[i]"]
    C --> D["Cộng vào result"]
    D --> E["iinc: i++"]
    E --> B
    B -->|"Không"| F["ireturn result"]
```

Bytecode của `while` có hình dạng tương tự: kiểm tra điều kiện ở đầu hoặc cuối tùy cấu trúc mã nguồn, rồi dùng nhánh để lặp hoặc thoát. Compiler không bắt buộc phải giữ đúng hình thức cú pháp mà lập trình viên đã viết.

## 7. Lệnh switch: tableswitch và lookupswitch

Với `switch` trên `int`, `char`, `short`, `byte` hoặc một số biểu thức tương ứng, compiler có thể sinh `tableswitch` hoặc `lookupswitch`.

- **`tableswitch`:** phù hợp khi các key nằm trong một khoảng tương đối dày. Class file lưu một dải key liên tiếp và đích nhảy tương ứng; key không khớp đi đến nhánh default.
- **`lookupswitch`:** phù hợp khi các key thưa. Class file lưu các cặp key/đích nhảy đã sắp xếp; key không khớp đi đến default.

Ví dụ key liên tiếp:

```java
static String monthType(int month) {
    switch (month) {
        case 1:
        case 2:
        case 3:
            return "quarter-1";
        case 4:
        case 5:
        case 6:
            return "quarter-2";
        case 7:
        case 8:
        case 9:
            return "quarter-3";
        case 10:
        case 11:
        case 12:
            return "quarter-4";
        default:
            return "invalid";
    }
}
```

Với các key liên tiếp trong ví dụ, compiler thường có thể chọn `tableswitch`. Cách chọn cụ thể phụ thuộc compiler và hình dạng tập key. Với key số nguyên thưa như `10`, `500`, `9000`, compiler thường có lý do để chọn `lookupswitch`.

Ví dụ switch với key thưa:

```java
static String httpLabel(int status) {
    switch (status) {
        case 200: return "ok";
        case 404: return "not-found";
        case 503: return "unavailable";
        default: return "other";
    }
}
```

Không nên suy ra hiệu năng chỉ từ tên `tableswitch` hay `lookupswitch`. JIT có thể tối ưu đường chạy; hiệu năng thực tế phụ thuộc phân bố key, profile và implementation. Mục tiêu khi đọc bytecode là hiểu đường điều khiển và đích nhảy.

Switch trên `String` thường được biên dịch thành các bước tính hash, so sánh chuỗi và nhảy đến nhánh phù hợp; không nhất thiết có `tableswitch` trực tiếp trên object `String`. Switch trên enum cũng có thể có bước ánh xạ ordinal hoặc cấu trúc hỗ trợ do compiler sinh.

## 8. Điều khiển luồng khi có ngoại lệ

Ngoại lệ làm thay đổi luồng thực thi theo cơ chế khác với nhánh điều kiện. Lệnh `athrow` ném một exception object. JVM tìm exception handler phù hợp trong method hiện tại; nếu không có handler, frame bị unwound và việc tìm kiếm tiếp tục ở caller.

Ví dụ:

```java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

Trong class file, bảng exception table của phương thức mô tả vùng bytecode được bảo vệ và vị trí handler:

| Trường | Ý nghĩa |
|---|---|
| `start_pc` | Offset bắt đầu vùng được bảo vệ |
| `end_pc` | Offset kết thúc vùng, không bao gồm offset này |
| `handler_pc` | Offset bắt đầu mã xử lý ngoại lệ |
| `catch_type` | Kiểu ngoại lệ cần bắt; giá trị đặc biệt có thể đại diện handler bắt mọi loại phù hợp |

Khi handler được chọn, exception object được đặt lên operand stack của handler. Mã handler thường lưu nó vào local variable bằng `astore` hoặc dùng trực tiếp cho lời gọi tiếp theo.

`try`, `catch` và `finally` là cấu trúc ở ngôn ngữ Java. Compiler có thể sinh các vùng handler và đoạn cleanup tương ứng; bytecode không có một lệnh đơn giản tên `finally`. Trong các phiên bản Java mới, một số cấu trúc `try-with-resources` còn cần xử lý ngoại lệ chính và suppressed exception, nên bytecode có thể dài hơn nhiều so với mã nguồn.

## 9. Ví dụ tổng hợp và cách đọc bằng javap

Tạo file `BytecodeWalkthrough.java`:

```java
public class BytecodeWalkthrough {
    private int value;
    private static int created;

    public BytecodeWalkthrough(int initial) {
        this.value = initial;
        created++;
    }

    public int update(int delta) {
        value += delta;
        return value;
    }

    public static int sumPositive(int[] values) {
        int sum = 0;
        for (int i = 0; i < values.length; i++) {
            if (values[i] > 0) {
                sum += values[i];
            }
        }
        return sum;
    }

    public static String label(int code) {
        switch (code) {
            case 200: return "ok";
            case 404: return "not-found";
            case 503: return "unavailable";
            default: return "other";
        }
    }

    public static void main(String[] args) {
        BytecodeWalkthrough demo = new BytecodeWalkthrough(10);
        int[] values = { 4, -2, 7 };
        System.out.println(demo.update(5));
        System.out.println(sumPositive(values));
        System.out.println(label(404));
        System.out.println(created);
    }
}
```

Biên dịch và xem bytecode:

```bash
javac BytecodeWalkthrough.java
javap -c -p -v BytecodeWalkthrough
```

Các tùy chọn:

- `-c`: in bytecode của các phương thức.
- `-p`: hiển thị cả thành viên private.
- `-v`: hiển thị constant pool, descriptor, stack/local limits, exception table và metadata chi tiết.

Khi đọc kết quả, tìm từng phương thức và lần theo những nhóm lệnh sau:

| Mã Java | Lệnh bytecode thường gặp |
|---|---|
| `new BytecodeWalkthrough(10)` | `new`, `dup`, `bipush` hoặc `iconst`, `invokespecial`, `astore` |
| `this.value = initial` | `aload`, `iload`, `putfield` |
| `created++` | `getstatic`, `iconst_1`, `iadd`, `putstatic` |
| `value += delta` | `aload`, `dup`, `getfield`, `iload`, `iadd`, `putfield` |
| `values.length` | `aload`, `arraylength` |
| `values[i]` | `aload`, `iload`, `iaload` |
| `if (values[i] > 0)` | so sánh int và một lệnh `if_icmp*` hoặc dạng nhánh tương đương |
| `i++` | `iinc` |
| `switch (code)` | `lookupswitch` hoặc `tableswitch` tùy key và compiler |

Bytecode chính xác có thể thay đổi giữa các phiên bản `javac`, tùy chọn biên dịch và cách compiler tối ưu biểu thức. Hãy xem bảng trên như bản đồ nhận diện, không phải output cố định phải khớp từng offset.

## 10. Cách đọc bytecode có hệ thống

Khi phân tích một phương thức trong `javap -c`, hãy làm theo thứ tự:

1. **Đọc descriptor và access flags.** Xác định phương thức static hay instance, kiểu tham số và kiểu trả về. Nếu là instance, nhớ slot 0 thường là `this`.
2. **Xác định local variables.** Dùng `iload`, `aload`, `istore`, `astore`, `iinc` để theo dõi tham số và biến cục bộ.
3. **Theo dõi operand stack.** Với mỗi lệnh, ghi lại value được lấy khỏi stack và value được đẩy vào. Điều này đặc biệt hữu ích cho `dup`, lệnh field và invoke.
4. **Tìm tương tác với heap.** `new`, lệnh mảng, `getfield`, `putfield`, `getstatic`, `putstatic` thường đánh dấu điểm tạo hoặc truy cập dữ liệu.
5. **Tìm điểm chuyển điều khiển.** Đọc `if*`, `goto`, `tableswitch`, `lookupswitch`, `ireturn`, `areturn` và `athrow` để tái dựng các nhánh.
6. **Kiểm tra exception table.** Một đường thoát do ngoại lệ có thể không xuất hiện dưới dạng `goto` trong luồng chính.
7. **Đối chiếu offset.** Theo đích nhảy được ghi trong output, rồi kiểm tra kiểu stack tại các điểm hợp nhất đường điều khiển.

Với output `javap -v`, `StackMapTable` cung cấp stack map frame hỗ trợ bytecode verification. Ở điểm hợp nhất của nhiều nhánh, verifier cần biết local variable và operand stack có kiểu gì. Nếu các đường đi đưa đến trạng thái kiểu không tương thích, class file có thể bị từ chối trong quá trình verification.

## 11. Các lỗi thường gặp khi đọc hoặc thực thi bytecode

| Triệu chứng | Nguyên nhân có thể liên quan |
|---|---|
| `VerifyError` | Bytecode sai kiểu, stack không cân bằng hoặc vi phạm quy tắc verification |
| `NullPointerException` ở `getfield`/`putfield` hoặc lệnh mảng | Reference được dùng làm receiver/array là `null` |
| `ArrayIndexOutOfBoundsException` | Chỉ số truy cập mảng nằm ngoài `[0, length)` |
| `ArrayStoreException` | Ghi reference không tương thích với kiểu thành phần runtime của mảng |
| `NoSuchFieldError` | Tham chiếu trường trong bytecode không còn khớp với định nghĩa lớp lúc runtime |
| `IllegalAccessError` | Mã đã biên dịch tham chiếu thành viên nhưng runtime không cho phép truy cập |
| `IncompatibleClassChangeError` | Cách sử dụng thành viên không còn tương thích với định nghĩa lớp, ví dụ khác biệt static/instance |
| `ExceptionInInitializerError` | Lỗi phát sinh trong quá trình khởi tạo lớp, thường do static initializer |

Khi gặp lỗi linkage, hãy kiểm tra class file thực sự được nạp, phiên bản thư viện runtime và constant pool reference. Khi gặp lỗi dữ liệu, hãy xem reference, chỉ số và kiểu phần tử tại lệnh tương ứng. Đừng giả định lỗi trong mã nguồn luôn ánh xạ một-một với một lệnh bytecode duy nhất.

## 12. Bài thực hành

1. Biên dịch `BytecodeWalkthrough.java` bằng `javac`.
2. Chạy `javap -c -p BytecodeWalkthrough` và tìm constructor. Đánh dấu `new`, `dup`, `invokespecial`, `putfield` và `putstatic`.
3. Tìm phương thức `update`. Theo dõi operand stack qua `getfield`, `iadd` và `putfield`. Giải thích vì sao `value += delta` cần đọc rồi ghi trường.
4. Tìm `sumPositive`. Xác định lệnh tạo/đọc mảng, kiểm tra điều kiện, nhảy khi phần tử không dương và `iinc` của vòng lặp.
5. Tìm `label`. Xác định compiler đã dùng `tableswitch` hay `lookupswitch`, rồi liệt kê đích nhảy cho từng key.
6. Chạy `javap -c -v BytecodeWalkthrough`. Đọc descriptor của trường `value` và `created`; tìm `StackMapTable` và exception table nếu phương thức có xử lý ngoại lệ.
7. Thay một nhánh `if` bằng điều kiện khác, biên dịch lại và so sánh bytecode. Ghi nhận compiler có thể đổi offset hoặc cách sắp xếp lệnh.

Kết quả thực hành nên là một bản chú giải ngắn cho từng phương thức, trong đó bạn ghi được local variable nào chứa biến Java, stack nhận/trả giá trị nào, lệnh nào truy cập heap và nhánh nào quyết định đường chạy.

## Ghi nhớ

`new` tạo đối tượng; constructor `<init>` được gọi riêng bằng `invokespecial`. Mảng dùng `newarray`, `anewarray` hoặc `multianewarray`, còn phần tử được truy cập bằng nhóm `*aload` và `*astore`. Trường instance dùng `getfield`/`putfield`; trường static dùng `getstatic`/`putstatic`. Các cấu trúc `if`, vòng lặp và `switch` được chuyển thành lệnh so sánh, nhảy, `iinc`, `tableswitch` hoặc `lookupswitch`. Khi đọc bytecode, hãy theo dõi local variable, operand stack, tham chiếu heap, offset nhánh và exception table để tái dựng luồng thực thi.
