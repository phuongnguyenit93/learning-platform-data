# Phân biệt biến cùng tên ở các phạm vi khác nhau

Trong Java, hai lần xuất hiện của cùng một tên như `count`, `value` hoặc `userInput` **không nhất thiết chỉ cùng một biến**. Một tên có thể dùng cho field của đối tượng, tham số phương thức, biến cục bộ trong block, hoặc một khai báo khác ở phương thức khác. Ngược lại, nhiều lần xuất hiện của một biến có thể nằm ở những dòng và nhánh điều khiển khác nhau nhưng vẫn tham chiếu cùng một khai báo.

Đây là vấn đề nền tảng của **biểu diễn chương trình** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Muốn phát hiện đúng lỗi null, dữ liệu chưa khởi tạo, dữ liệu không tin cậy chảy tới nơi nguy hiểm hoặc biến bị che khuất, bộ phân tích tĩnh phải **liên kết mỗi lần sử dụng tên với đúng khai báo** trước khi xây dựng luồng điều khiển, luồng dữ liệu và suy luận trạng thái. Nếu chỉ nhóm giá trị theo chuỗi ký tự `"count"`, công cụ có thể báo lỗi giả hoặc bỏ sót lỗi thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tên biến**, **khai báo biến**, **phạm vi nhìn thấy** (*scope*) và **định danh symbol**.
2. Xác định biến mà một biểu thức Java tham chiếu khi tên field, tham số và biến trong các block trùng nhau.
3. Nhận ra sự khác biệt giữa *shadowing/hiding*, các scope độc lập và trường hợp khai báo trùng tên bị Java cấm.
4. Giải thích cách AST, bảng symbol, bytecode, CFG và IR/SSA giữ riêng các biến dù chúng có cùng tên nguồn.
5. Đọc cảnh báo phân tích tĩnh theo **đúng khai báo và đúng đường đi**, đặc biệt với nullness và taint analysis.

## 1. Tên giống nhau chưa đủ để kết luận là cùng một biến

Xem lớp Java sau:

```java
class Meter {
    private int count = 5;           // Field: Meter.count

    void update(int count) {         // Parameter: Meter.update(int), tham số 0
        int oldCount = this.count;   // Đọc field

        if (count > 0) {             // Đọc parameter
            int increased = count + 1;
            this.count = increased;  // Ghi field
        }

        System.out.println(oldCount);
    }
}
```

Trong phương thức `update`, `count` không có tiền tố trỏ đến **tham số** `count`; `this.count` trỏ đến **field** `count` của đối tượng hiện tại. Hai biến có thể nhận giá trị khác nhau, được gán tại thời điểm khác nhau và cần được phân tích độc lập. `oldCount` và `increased` là các biến cục bộ khác với cả hai biến `count`.

Ta có thể biểu diễn quan hệ *sử dụng → khai báo* như sau:

| Biểu thức | Khai báo được tham chiếu | Vì sao? |
|---|---|---|
| `count > 0` | Tham số `update(int count)` | Tham số đang nằm trong scope của thân phương thức và che khuất field cùng tên |
| `count + 1` | Cùng tham số `update(int count)` | Vẫn là cùng một lần khai báo tham số |
| `this.count` ở phép gán `oldCount` | Field `Meter.count` | `this.` yêu cầu truy cập thành viên của đối tượng hiện tại |
| `this.count = increased` | Cùng field `Meter.count` | Vế trái là field; `increased` là biến cục bộ của block `if` |
| `oldCount` ở `println` | Biến cục bộ khai báo đầu `update` | Biến vẫn trong scope của phương thức |

**Phân biệt bốn khái niệm:**

- **Tên (*name*):** chuỗi văn bản `count` có thể xuất hiện ở nhiều nơi.
- **Khai báo (*declaration*):** vị trí giới thiệu thực thể, chẳng hạn `private int count` hoặc `int count` trong danh sách tham số.
- **Phạm vi (*scope*):** vùng chương trình mà khai báo có thể được tham chiếu theo quy tắc ngôn ngữ. Scope khác với **thời gian sống** (*lifetime*) của giá trị lúc chạy.
- **Symbol:** đại diện ngữ nghĩa của một khai báo trong trình biên dịch/trình phân tích; các lần dùng tên được nối tới symbol tương ứng. Hai symbol có thể có cùng tên hiển thị.

Để nhận diện một biến, công cụ có thể dùng định danh nội bộ như `Field:Meter.count` và `Parameter:Meter.update(int)#0`. Đây là **ký hiệu minh họa**, không phải tên chuẩn bắt buộc của Java hay JVM. Điều cốt lõi là định danh bám vào **khai báo và ngữ cảnh chủ sở hữu**, thay vì chỉ bám vào chữ `count`.

## 2. Các loại phạm vi thường gặp trong Java

Java có các quy tắc scope cụ thể; không thể suy luận đơn giản rằng cứ xuất hiện thêm `{ ... }` thì được phép khai báo lại mọi tên.

| Nơi khai báo | Vùng sử dụng điển hình | Trường hợp cần chú ý |
|---|---|---|
| Field của lớp | Qua truy cập thành viên của đối tượng/lớp, tùy quyền truy cập và ngữ cảnh | Có thể bị tham số, biến cục bộ hoặc field ở lớp con che khuất |
| Tham số phương thức | Thân phương thức | Che field cùng tên; không được khai báo biến cục bộ cùng tên trong block lồng bên trong khi scope tham số vẫn tồn tại |
| Biến cục bộ trong block `{}` | Phần block từ khai báo trở đi theo quy tắc Java | Hai block ngang hàng có thể dùng cùng tên; block lồng bên trong không được khai báo trùng local còn đang trong scope |
| Biến điều khiển `for` | Phần tương ứng của vòng lặp, gồm điều kiện/cập nhật/thân đối với dạng `for` thông thường | Không còn trong scope sau vòng lặp, nên có thể dùng lại tên ở đoạn sau |
| Tham số `catch` | Block xử lý ngoại lệ tương ứng | Các nhánh `catch` riêng có thể dùng cùng tên, như `e` |
| Tham số lambda | Thân lambda | Không được trùng với biến cục bộ hoặc tham số vẫn đang trong scope bao quanh; có thể trùng tên field |

### 2.1. Trùng tên ở các block độc lập: hợp lệ

```java
void showBoth() {
    {
        int result = 10;           // Khai báo A
        System.out.println(result); // Sử dụng A
    }

    {
        int result = 20;           // Khai báo B
        System.out.println(result); // Sử dụng B
    }
}
```

Hai block là **anh em**, scope của hai khai báo `result` không chồng lên nhau. Cả hai đều hợp lệ, nhưng bộ phân tích không được gộp A và B thành một giá trị luồng dữ liệu. `result` trong block thứ nhất in `10`, còn `result` ở block thứ hai in `20`.

### 2.2. Khai báo trùng tên local ở block lồng: không hợp lệ

```java
void invalid() {
    int result = 10;

    if (result > 0) {
        int result = 20; // Lỗi biên dịch: local variable trùng tên
        System.out.println(result);
    }
}
```

Java **không cho phép** khai báo một biến cục bộ có cùng tên với biến cục bộ hoặc tham số của phương thức khi scope của khai báo bên ngoài vẫn bao phủ chỗ khai báo bên trong. Vì vậy, trong Java thông thường, *local-shadowing-local* như ví dụ trên là lỗi biên dịch. Không nên dựa trên kinh nghiệm từ JavaScript hoặc ngôn ngữ khác để giả định rằng ví dụ này hợp lệ.

### 2.3. Tham số che khuất field: hợp lệ

```java
class Account {
    private String name;

    Account(String name) {
        this.name = name;
    }
}
```

Ở vế phải, `name` là tham số constructor; ở vế trái, `this.name` là field. Mẫu này rất phổ biến. Dùng `this.` làm rõ ý định truy cập field và tránh hiểu nhầm khi đọc cảnh báo, nhưng không làm thay đổi bản chất của hai khai báo.

### 2.4. Che khuất field kế thừa và field lớp bao

```java
class Base {
    protected int level = 1;
}

class Derived extends Base {
    private int level = 2;

    int combined() {
        return this.level + super.level; // 2 + 1
    }
}
```

Hai field `Base.level` và `Derived.level` là hai thực thể riêng. Khai báo field ở lớp con **che field cùng tên** ở lớp cha; nó không phải hành vi *override* như phương thức. `this.level` và `super.level` chọn hai khai báo khác nhau.

Với lớp trong không `static`, còn có thể dùng `Outer.this.field` để chỉ field của đối tượng lớp ngoài. Trong phương thức `static` không có `this`; việc phân biệt field `static` dùng tên lớp hoặc bộ phân giải symbol theo ngữ cảnh.

### 2.5. Scope của vòng lặp và lambda

```java
void loops() {
    for (int i = 0; i < 2; i++) {
        System.out.println(i); // i của vòng lặp
    }

    int i = 100;                 // Hợp lệ: i của for đã hết scope
    System.out.println(i);      // i mới
}
```

Một lambda không thể đặt tham số trùng tên với biến cục bộ bao quanh vẫn đang trong scope:

```java
void invalidLambda() {
    int amount = 5;
    java.util.function.IntUnaryOperator f = amount -> amount + 1;
    // Lỗi biên dịch: tham số lambda 'amount' trùng biến cục bộ bên ngoài.
}
```

Ví dụ hợp lệ sẽ dùng tên khác, chẳng hạn `n -> n + amount`; khi đó `amount` được lambda **capture** và phải là biến `final` hoặc *effectively final*. Hai quy tắc này quan trọng khi công cụ phân giải tên trong callback, nhưng không có nghĩa mỗi lambda luôn tạo một namespace cho phép khai báo trùng tên tự do.

### 2.6. Biến pattern: scope phụ thuộc luồng điều khiển

Với cú pháp `instanceof` có *pattern variable*, Java chỉ đưa biến mới vào scope ở những chỗ phép kiểm tra kiểu bảo đảm nó tồn tại:

```java
void inspect(Object first, Object second) {
    if (first instanceof String text) {
        System.out.println(text.length()); // Pattern variable A
    }

    if (second instanceof String text) {
        System.out.println(text.isEmpty()); // Pattern variable B
    }
}
```

Hai biến `text` được khai báo bởi **hai pattern khác nhau** và có scope hợp lệ độc lập trong hai nhánh `if`. Một bộ phân tích chỉ dựa vào số lượng dấu `{}` hoặc tên `text` có thể không mô hình hóa đúng *flow scoping* của pattern. Quy tắc phạm vi cụ thể còn phụ thuộc cấu trúc điều kiện, phủ định và đường đi `return`; nên dùng mô hình ngữ nghĩa phù hợp với phiên bản Java của dự án.

## 3. Bộ phân tích gắn tên với đúng khai báo như thế nào?

Ở mức mã nguồn, công cụ thường xây **AST** (*abstract syntax tree*), tạo môi trường symbol từ khai báo và dùng **name resolution** để ánh xạ từng lần tham chiếu đến đúng thực thể.

Một cách hiểu đơn giản:

```text
Source:  class Meter { int count; void update(int count) { this.count = count; } }

AST:
  ClassDeclaration Meter
  ├─ FieldDeclaration count             ──► symbol F = Meter.count
  └─ MethodDeclaration update
     ├─ Parameter count                 ──► symbol P = Meter.update(int)#0
     └─ Assignment
        ├─ FieldAccess this.count        ──► F
        └─ NameExpression count         ──► P
```

Trình phân giải xem xét cấu trúc biểu thức, khai báo hiện hành, scope của biến, kiểu của receiver, quyền truy cập, thành viên kế thừa và quy tắc chọn tên của Java. Quy trình trực giác có thể mô tả như sau:

1. **Gặp khai báo:** tạo symbol, ghi loại thực thể (field/parameter/local), kiểu, vị trí, phương thức hoặc lớp sở hữu và vùng scope hợp lệ.
2. **Gặp lần sử dụng:** dựa vào cú pháp (`name`, `this.name`, `super.name`, `object.name`) và môi trường ngữ nghĩa để tìm khai báo phù hợp.
3. **Gắn liên kết:** lưu con trỏ hoặc ID từ AST node sử dụng tới symbol khai báo; nếu không phân giải được, giữ trạng thái *unresolved* thay vì đoán bằng tên.
4. **Xây phân tích tiếp theo:** dùng symbol ID để tạo CFG, quan hệ đọc/ghi, tập biến sống, chuỗi định nghĩa–sử dụng và trạng thái luồng dữ liệu.

Phép tra cứu “ưu tiên khai báo gần nhất” là **trực giác hữu ích nhưng chưa đủ để cài đặt Java đầy đủ**: field, method, type, package có quy tắc tra cứu khác nhau; `this`, `super`, kiểu receiver và thành viên kế thừa làm thay đổi cách phân giải. Một trình phân tích nghiêm túc nên dùng semantic model/type resolver của Java hoặc framework đã hỗ trợ các quy tắc đó.

### Không dùng chuỗi tên làm khóa duy nhất

Giả sử bộ phân tích lưu trạng thái vào map:

```text
state["count"] = NON_NULL
```

Cách này mất thông tin chủ sở hữu. Với hai khai báo trùng tên, một phép gán có thể ghi đè trạng thái của biến kia. Cách đúng về ý tưởng là:

```text
state[SymbolId(Parameter:Meter.update(int)#0)] = KNOWN_VALUE
state[SymbolId(Field:Meter.count)]           = UNKNOWN_VALUE
```

`SymbolId(...)` ở đây chỉ biểu thị ID nội bộ; tên đầy đủ bên trong để người đọc dễ đối chiếu. Trong công cụ thật, ID có thể là object identity hoặc khóa duy nhất do compiler/framework cấp. **Tên hiển thị, số dòng và số cột chỉ là metadata báo cáo**; chúng không thay thế được identity của một khai báo.

## 4. Bytecode không buộc phải giữ nguyên tên biến nguồn

Sau biên dịch, JVM bytecode biểu diễn truy cập field khác với truy cập biến cục bộ/tham số. Xét lớp tối giản:

```java
class Gauge {
    int level;

    void setLevel(int level) {
        this.level = level;
    }
}
```

Phần bytecode cốt lõi của `setLevel` thường có dạng sau (đã lược bỏ offset và ký hiệu constant pool):

```text
aload_0                 // nạp tham chiếu this (local slot 0)
iload_1                 // nạp tham số int level (local slot 1)
putfield Gauge.level:I  // ghi field level của đối tượng
return
```

JVM phân biệt hai nơi lưu trữ ngay cả khi tên nguồn trùng nhau:

- **Field** được truy cập bằng lệnh như `getfield`/`putfield` với tham chiếu tới field của lớp (owner, tên, descriptor) và receiver thích hợp. Field `static` có lệnh `getstatic`/`putstatic`.
- **Tham số và local** của phương thức được lưu trong các **local-variable slot** thuộc frame của phương thức. Với phương thức instance, slot 0 thường giữ `this`; với phương thức `static`, không có `this` ngầm định. Kiểu `long`/`double` chiếm hai slot.
- **Tên local nguồn có thể không tồn tại** trong `.class`. `LocalVariableTable` chứa tên, slot và khoảng offset hiệu lực nếu được tạo, nhưng thuộc tính debug này không bắt buộc. Một slot có thể được tái sử dụng cho các giá trị khác nhau ở những khoảng lệnh không chồng lấn.

Vì vậy, **slot index không phải định danh toàn cục của biến nguồn**. Khi phân tích bytecode, phải xét ít nhất phương thức, vị trí lệnh, phạm vi hiệu lực, thông tin kiểu/stack và def–use để theo dõi chính xác các giá trị. Không thể kết luận rằng mọi `iload_1` ở hai phương thức là cùng một biến; cũng không nên giả định hai biến cùng tên trong `LocalVariableTable` là cùng một khai báo.

Lệnh kiểm tra ví dụ khi có JDK và file `Gauge.java`:

```bash
javac -g Gauge.java
javap -c -l -p Gauge
```

`-c` in bytecode, `-l` in bảng dòng/biến cục bộ nếu có, `-p` hiện các thành viên không public. Nếu biên dịch không kèm thông tin debug, công cụ vẫn đọc được bytecode và chữ ký field, nhưng việc đưa cảnh báo về **tên biến cục bộ trong source** có thể khó hơn. Đây là một nguồn gốc của khác biệt giữa cảnh báo trong IDE và cảnh báo khi quét `.class`/`.jar` ở CI.

## 5. CFG, IR và SSA bảo toàn danh tính của biến

**Control-flow graph** (CFG) thể hiện các block và cạnh có thể đi qua; **intermediate representation** (IR) giúp biến phép đọc/ghi thành thao tác rõ ràng. **Static single assignment** (SSA) gán mỗi phiên bản của một biến đúng một lần và nối các giá trị tại điểm hợp nhất bằng `phi`. Để làm đúng, IR phải giữ riêng **symbol nguồn** và **phiên bản giá trị**.

Một phân tích tốt phân biệt hai mức:

- **Định danh khai báo:** tham số `p`, field `f`, local `x` là các thực thể khác nhau, dù tên hiển thị trùng nhau.
- **Phiên bản giá trị:** sau các lần gán vào cùng một local, công cụ có thể tạo `x0`, `x1`, `x2`. Chúng là những giá trị khác nhau nhưng cùng xuất phát từ một khai báo local `x`. Với field, công cụ thường mô hình hóa phép đọc/ghi bộ nhớ và alias thay vì xem mỗi field như local SSA đơn giản.

Ví dụ Java:

```java
class Report {
    private String label; // Field có thể là null

    int length(String label) { // Tham số trùng tên field
        if (label != null) {
            return label.length();
        }
        return this.label.length();
    }
}
```

IR rút gọn, chỉ mang tính minh họa:

```text
p0 = PARAM(0)                  // Symbol: Report.length(String)#0
if p0 != null goto B1 else B2

B1:
    n1 = CALL String.length(p0)
    return n1

B2:
    f0 = LOAD_FIELD(this, Report.label)  // Symbol: Report.label
    n2 = CALL String.length(f0)
    return n2
```

Trong nhánh `B1`, kiểm tra `label != null` chứng minh **tham số** không null trên nhánh đó. Nó **không chứng minh** `this.label` không null. Ở nhánh `B2`, `f0` có thể null và `String.length()` có thể ném `NullPointerException` nếu field chưa được gán giá trị khác null. Điều đó vẫn đúng dù cả hai được viết dưới tên `label` trong source.

Chẳng hạn, một phép **diễn giải trừu tượng** (*abstract interpretation*) có thể lưu trạng thái null của tham số theo `p0 ∈ {NULL, NON_NULL, MAYBE_NULL}`. Trên cạnh đi tới `B1`, trạng thái được thu hẹp thành `NON_NULL`; còn trạng thái của field phải được lấy từ mô hình bộ nhớ riêng, thường vẫn là `MAYBE_NULL` nếu không có bằng chứng bảo đảm. Phép suy luận chỉ đúng khi trạng thái trừu tượng gắn với **đúng biến hoặc vị trí bộ nhớ**.

Nếu một bộ phân tích gộp trạng thái chỉ vì tên giống nhau, nó có thể:

1. **Báo giả (false positive):** lấy trạng thái `NULL` của tham số trong nhánh `B2` rồi gán nhầm cho field, dù field đã được chứng minh khác null nhờ ràng buộc riêng.
2. **Bỏ sót lỗi (false negative):** lấy trạng thái `NON_NULL` của tham số trong nhánh `B1` rồi dùng nhầm để coi field `this.label` an toàn.

Không phải mọi cảnh báo null trên field trong ví dụ đều sai: bản thân field thực sự có thể null. Cần phân biệt **cảnh báo đúng do dữ liệu field**, với **cảnh báo do nhầm identity**. Phân tích chính xác còn cần xét constructor, setter, alias, thay đổi trạng thái ở phương thức khác và các đường đi khả thi.

### Luồng dữ liệu và điểm hợp nhất

Với một local được gán trên các nhánh khác nhau, IR có thể dùng `phi`:

```java
int choose(boolean flag) {
    int result;
    if (flag) {
        result = 1;
    } else {
        result = 2;
    }
    return result;
}
```

```text
if flag goto B1 else B2
B1: result1 = 1; goto B3
B2: result2 = 2; goto B3
B3: result3 = phi(B1: result1, B2: result2)
    return result3
```

`result1`, `result2`, `result3` là **các phiên bản SSA của cùng khai báo `result`**, trong khi `this.label` và tham số `label` ở ví dụ trước thuộc **hai khai báo riêng**. `phi` là khái niệm của IR, không phải instruction JVM hay mã nguồn Java.

## 6. Tác động đến các quy tắc lỗi và bảo mật

| Loại kiểm tra | Nếu phân giải nhầm biến cùng tên | Cách khắc phục ở mô hình phân tích |
|---|---|---|
| Null dereference | Suy luận điều kiện `x != null` của tham số sang field `this.x` | Gắn nullness với symbol hoặc vị trí bộ nhớ đúng, refine theo từng nhánh CFG |
| Biến chưa khởi tạo / definite assignment | Lấy một phép gán vào biến A để kết luận biến B đã được gán | Theo dõi mỗi khai báo và trạng thái gán của nó; tuân thủ quy tắc definite assignment của Java |
| Unused variable / dead store | Thấy một biến `n` được đọc ở scope khác rồi cho rằng mọi `n` đều được sử dụng | Lập def–use và tập đọc/ghi theo symbol, basic block và phạm vi |
| Taint analysis | Trộn tham số đầu vào không tin cậy với field cùng tên có nguồn khác | Theo dõi nguồn–truyền–đích bằng value/heap abstraction, kết hợp alias, call graph và sanitizer |
| Rule về shadowing | Báo hai khai báo local trong hai block ngang hàng như một lỗi che khuất | Phân biệt khai báo cùng tên nhưng có scope rời nhau với field bị tham số che khuất |

Chẳng hạn, nếu phương thức nhận tham số `String message` từ request nhưng lớp cũng có field `message`, thì taint analysis phải coi `message` và `this.message` là **hai nguồn/trạng thái khác nhau**. Việc field đang có giá trị hằng ở một điểm của chương trình cũng không đủ khẳng định nó luôn an toàn nếu field có thể bị ghi lại; phải dựa trên hợp đồng chương trình và phép phân tích bộ nhớ thực tế.

Cũng cần phân biệt **trùng tên** với **aliasing**. `String a = input; String b = a;` có hai biến tên khác nhau nhưng cùng tham chiếu tới một đối tượng chuỗi tại thời điểm đó. Ngược lại, field và tham số cùng tên có thể chứa hai tham chiếu trỏ tới cùng một đối tượng. Bài toán *identity của biến* và *identity/alias của đối tượng trên heap* có liên quan nhưng không đồng nhất. Sau khi phân giải symbol đúng, bộ phân tích vẫn cần xét alias để theo dõi thay đổi qua tham chiếu và lời gọi phương thức.

## 7. Cách đọc và điều tra một cảnh báo thực tế

Khi gặp thông báo như “Possible null dereference of `value`”, “Unused variable `result`” hay “Variable `name` hides a field”, hãy kiểm tra:

1. **Khai báo nào?** Mở vị trí khai báo mà IDE/engine liên kết; phân biệt tham số, local, field, field kế thừa hoặc biến trong lambda. Sử dụng chức năng *Go to Declaration/Definition* nếu có.
2. **Lần đọc/ghi nào?** Xem phần biểu thức có `this.`, `super.`, receiver khác hay không; đừng chỉ đối chiếu theo tên trong thông báo.
3. **Scope có chồng lấn không?** Hai local `result` trong hai block ngang hàng không phải cùng một biến; khai báo trùng local trong block lồng nhau có thể là lỗi compiler, chưa tới bước kiểm tra SAST.
4. **Trạng thái đến từ đâu?** Với nullness hoặc taint, xác định điều kiện nhánh, nguồn dữ liệu, phép gán, sink và các lời gọi tác động lên đúng symbol/đối tượng.
5. **Đầu vào của công cụ có đủ không?** Với analyzer chạy trên source, kiểm tra khả năng phân giải kiểu và classpath; với bytecode, kiểm tra class, dependency, debug attributes và độ chính xác ánh xạ về dòng nguồn.
6. **Cảnh báo có khả thi không?** Chỉ kết luận false positive khi có bằng chứng luồng điều khiển/dữ liệu hoặc hợp đồng đã được bảo đảm. Nếu có lỗi thật, sửa logic; nếu cảnh báo do công cụ thiếu thông tin, cân nhắc bổ sung annotation/cấu hình trước khi suppress.

Ví dụ trong `Report.length`, một cảnh báo ở `this.label.length()` có thể là lỗi thực sự. Sửa hợp lệ tùy hợp đồng: khởi tạo và bảo đảm field luôn khác null, kiểm tra `this.label` trước khi gọi, hoặc dùng giá trị dự phòng đúng với nghiệp vụ. Thêm `if (label != null)` cho **tham số** không tự sửa lỗi của **field**.

### Tránh hiểu sai khi tích hợp IDE, build và CI

Một số quy tắc trên AST phát hiện dễ dàng rằng tham số `name` che field cùng tên. Phân tích bytecode lại thường không giữ đầy đủ tên local, nhưng vẫn biết lệnh đọc tham số qua slot và lệnh đọc field qua `getfield`. IR cho phép suy luận từng đường đi. Vì vậy, cảnh báo khác nhau giữa IDE và CI có thể liên quan đến **mô hình phân giải tên, classpath, phiên bản analyzer, cấu hình rule hoặc metadata sau biên dịch**. Không nên kết luận công cụ nào đúng chỉ từ số lượng cảnh báo; hãy đối chiếu symbol, vị trí và đường đi gây lỗi.

## 8. Bài tập tự kiểm tra

### Bài tập 1 — Xác định khai báo

Với đoạn Java sau, hãy cho biết từng lần dùng `size` truy cập field hay tham số, và dòng cuối có thể gây lỗi gì:

```java
class Box {
    private Integer size;

    int get(int size) {
        if (size > 0) {
            return size;
        }
        return this.size.intValue();
    }
}
```

### Bài tập 2 — Hợp lệ hay không?

Đánh giá ba trường hợp:

```java
// A
{ int x = 1; }
{ int x = 2; }

// B (nằm trong cùng một phương thức)
int x = 1;
{ int x = 2; }

// C
class C {
    int x;
    void set(int x) { this.x = x; }
}
```

### Bài tập 3 — Lập mô hình phân tích

Một analyzer lưu trạng thái theo khóa `"value"` và báo rằng `this.value` đã được kiểm tra non-null vì thấy điều kiện `if (value != null)`. Hãy nêu hai lý do khiến kết luận này không đáng tin cậy, và đề xuất loại khóa cần dùng thay thế.

### Gợi ý đáp án

- **Bài 1:** hai lần `size` không có `this.` (điều kiện và `return`) tham chiếu tham số; `this.size` là field `Box.size`. Nếu field còn `null` và luồng vào nhánh cuối, `intValue()` ném `NullPointerException`.
- **Bài 2:** A hợp lệ vì hai block ngang hàng; B không biên dịch do local được khai báo lại trong vùng scope đang chồng lấn; C hợp lệ vì tham số được phép che field và `this.x` truy cập field.
- **Bài 3:** điều kiện chỉ nói về tham số/local mang tên `value`, không chứng minh field cùng tên non-null; field còn có thể thay đổi từ những phép ghi khác và qua các lời gọi. Cần ánh xạ từng lần dùng tới **symbol ID của khai báo**; với field và heap còn phải phân tích receiver, alias và trạng thái bộ nhớ.

**Ghi nhớ:** tên biến là hình thức viết trong mã nguồn; **symbol mới xác định biến nào đang được nhắc tới**. Phạm vi quyết định chỗ khai báo có hiệu lực, còn CFG/IR/SSA cho biết các giá trị của khai báo đó thay đổi và lan truyền ra sao. Phân giải đúng các biến cùng tên là điều kiện cần để cảnh báo lỗi và bảo mật trong Java có ý nghĩa, đặc biệt khi phân tích chuyển qua lại giữa mã nguồn, bytecode, IDE, build và CI.
