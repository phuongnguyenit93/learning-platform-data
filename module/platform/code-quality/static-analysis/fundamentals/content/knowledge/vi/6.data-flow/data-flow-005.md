# Biến còn cần dùng (liveness) và giá trị không bao giờ được đọc

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **liveness** của biến tại một điểm trong chương trình và vì sao một giá trị được ghi nhưng không bao giờ được đọc có thể là dấu hiệu của **dead store**.
- Tính các tập **USE**, **DEF**, **IN**, **OUT** trên đồ thị luồng điều khiển (CFG) bằng hai phương trình phân tích luồng dữ liệu **ngược** (*backward data-flow analysis*).
- Phân biệt biến không bao giờ được sử dụng, phép gán bị ghi đè trước khi đọc, giá trị còn cần dùng trên một số nhánh và mã không thể tới.
- Phân tích vòng lặp bằng cách lặp tới **điểm bất động** (*fixed point*), nhận diện tình huống kiểm tra từng dòng không đủ chính xác.
- Đọc cảnh báo Java về giá trị không được sử dụng mà vẫn bảo toàn **tác dụng phụ**, ngoại lệ và hành vi của chương trình khi sửa.

Bài thuộc chương **Luồng dữ liệu** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Phạm vi mô-đun là phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng đến phát hiện lỗi, nguy cơ bảo mật, đánh giá false positive và tích hợp công cụ vào IDE, build, CI. Liveness là một bài toán luồng dữ liệu kinh điển: nó trả lời **“giá trị hiện tại của biến còn có thể được sử dụng trước khi bị thay thế không?”**

## 1. “Biến sống” là thông tin về tương lai của giá trị

Một biến `v` được gọi là **live (còn cần dùng)** tại điểm `p` nếu tồn tại **ít nhất một đường đi thực thi khả thi trong mô hình đang xét** từ `p` đến một lần **đọc giá trị hiện tại của `v`**, mà trên đoạn đường ấy `v` chưa bị gán lại. Nếu không có đường đi như vậy, `v` là **dead (không còn cần dùng)** tại `p`.

Hãy chú ý ba thành phần của định nghĩa:

1. Đây là tính chất **tại một vị trí**, không phải nhãn cố định cho cả biến.
2. Nó xét **giá trị hiện tại**: sau một phép gán mới, giá trị cũ có thể không còn cần nữa dù cùng tên biến vẫn được dùng.
3. Với phân tích *may-liveness* thông dụng, **chỉ cần có một đường đi có thể đọc giá trị** thì biến được coi là live; không đòi mọi đường đi đều đọc nó.

Ví dụ:

```java
static int example() {
    int count = 10;   // Ghi giá trị 10
    count = 20;       // Ghi đè 10 mà không đọc 10
    return count;     // Đọc giá trị 20
}
```

Ngay sau `count = 10`, giá trị **10** không còn cần dùng: mọi đường đi bình thường đến `return count` đều đi qua `count = 20`. Ngay sau `count = 20`, giá trị **20** lại live vì `return` đọc nó. Đây là một ví dụ **dead store** (phép ghi tạo ra giá trị không bao giờ được đọc).

Vì `10` là literal không có tác dụng phụ, ví dụ trên có thể viết đơn giản:

```java
static int example() {
    int count = 20;
    return count;
}
```

Tuy nhiên, không phải mọi phép ghi có kết quả không được đọc đều có thể xóa nguyên dòng; ta sẽ kiểm tra ngoại lệ và tác dụng phụ ở phần sau.

### Liveness không đồng nghĩa “đã từng được đọc”

```java
int score = 5;
System.out.println(score);
score = 8;
```

Giá trị `5` **được đọc**, nhưng sau lời gọi `println` và trước phép gán `score = 8`, nó **không còn live** nếu không còn lần đọc nào của giá trị cũ. Ngược lại, khi đang ở trước `println`, giá trị `5` là live. Phân tích phải xét **điểm đặt câu hỏi**, không chỉ đếm số lần tên biến xuất hiện trong toàn phương thức.

## 2. Ba vấn đề dễ nhầm: unused variable, dead store, unreachable code

| Khái niệm | Công cụ đang nghi ngờ điều gì? | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **Unused variable** – biến không được dùng | Tên biến được khai báo nhưng không có lần đọc hữu ích trong phạm vi phân tích | `int scratch = 2;` rồi không dùng `scratch` | Có thể bỏ biến hoặc viết sai tên biến định dùng. |
| **Dead store** – phép ghi vô ích | Một lần gán tạo giá trị mà không đường đi nào đọc giá trị đó trước khi nó bị thay thế/kết thúc | `x = 1; x = 2; return x;` | Biến `x` vẫn được dùng, nhưng giá trị từ lần gán đầu không được dùng. |
| **Unreachable code** – mã không thể tới | Không có đường đi điều khiển hợp lệ đến câu lệnh | Câu lệnh đặt sau `return` vô điều kiện | Vấn đề khả năng tới được, khác việc một giá trị có được đọc hay không. |

Ví dụ độc lập:

```java
static int unusedVariable() {
    int temporary = 123;
    return 7;
}

static int deadStore(boolean flag) {
    int result = 0;
    if (flag) {
        result = 1;
    } else {
        result = 2;
    }
    return result;
}
```

Ở `unusedVariable()`, biến `temporary` không được đọc. Ở `deadStore()`, biến `result` **có được đọc** trong `return`, nhưng giá trị **0** gán ban đầu không được đọc vì mọi đường đi bình thường đến `return` đều ghi lại `result`. Phải xác định **phép gán nào** là đối tượng của cảnh báo.

Không phải cảnh báo nào cũng chứng minh chương trình có lỗi chức năng. Một dead store có thể là dấu hiệu mã thừa, phép tính tốn kém, thiếu một lần sử dụng giá trị, hoặc logic được sửa dở. Việc phân loại phải dựa vào ý định chương trình và ngữ cảnh.

## 3. Đọc và ghi biến: USE, DEF

Trong phân tích liveness truyền thống, ta theo dõi các biến hoặc các giá trị được biểu diễn như biến trong một dạng trung gian (IR).

- **USE**: chương trình cần **đọc** giá trị hiện tại của biến.
- **DEF**: chương trình **gán/định nghĩa giá trị mới** cho biến.

Với các câu lệnh đơn giản:

| Câu lệnh | USE | DEF | Giải thích |
|---|---|---|---|
| `x = 5;` | ∅ | {`x`} | Ghi giá trị mới cho `x`. |
| `y = x + 1;` | {`x`} | {`y`} | Đọc `x`, định nghĩa `y`. |
| `x = x + 1;` | {`x`} | {`x`} | Đọc giá trị cũ rồi ghi giá trị mới cho cùng biến. |
| `x++;` | {`x`} | {`x`} | Phép tăng dùng giá trị cũ của `x`. |
| `if (x > 0) ...` | {`x`} | ∅ | Điều kiện đọc `x`. |
| `return y;` | {`y`} | ∅ | Đọc `y` để tạo kết quả trả về. |
| `System.out.println(x);` | {`x`} | ∅ | Đọc `x` để truyền cho lời gọi; lời gọi còn có thể có tác dụng phụ. |

Ký hiệu **∅** là tập rỗng. Bảng dùng giả thiết các biến là biến cục bộ đơn giản và biểu thức không có tác dụng phụ khác. Trong Java thực tế, một câu lệnh như `array[index++] = compute();` vừa đọc vừa ghi `index`, đọc `array` và có thể phát sinh ngoại lệ; công cụ cần tách thành những thao tác thích hợp.

### USE và DEF của một basic block

Giả sử basic block chứa:

```java
int y = x + 1;
int z = y * 2;
```

Ta lấy **USE của block** là các biến bị đọc **trước khi được định nghĩa trong chính block**. Vì `y` được gán trước khi `z` đọc nó:

```text
USE[B] = {x}
DEF[B] = {y, z}
```

Điều đó không có nghĩa `y` “không được dùng”. Nó được dùng **bên trong block**, nhưng không cần giá trị `y` đi vào block từ bên ngoài. Phân biệt USE theo từng câu lệnh với **USE[B]** theo cả basic block giúp đọc chính xác phương trình liveness.

## 4. Phương trình liveness trên CFG

Với mỗi basic block `B`, đặt:

- **IN[B]**: tập biến có giá trị cần được giữ **ngay trước khi vào B**.
- **OUT[B]**: tập biến có giá trị cần được giữ **ngay sau khi ra B**.
- **USE[B]**: biến được đọc trong B trước khi B định nghĩa chúng.
- **DEF[B]**: biến được B định nghĩa.
- **succ(B)**: các block kế tiếp có cạnh điều khiển đi từ B.

Đối với **may-liveness**, trong mô hình luồng điều khiển bình thường:

\[
\operatorname{OUT}[B] =
\bigcup_{S\in\operatorname{succ}(B)} \operatorname{IN}[S]
\]

\[
\operatorname{IN}[B] =
\operatorname{USE}[B] \cup
\left(\operatorname{OUT}[B]\setminus\operatorname{DEF}[B]\right)
\]

Đọc phương trình:

1. Một giá trị cần sống **sau B** nếu có **bất kỳ block kế tiếp nào** cần giá trị đó khi đi vào.
2. Một giá trị cần sống **trước B** nếu chính B đọc nó trước khi định nghĩa, hoặc giá trị đó cần sống sau B mà B không ghi đè.

Với điểm thoát phương thức và chỉ theo dõi **biến cục bộ**, ta thường đặt `OUT[Exit] = ∅`: không có lần đọc biến cục bộ nào sau khi phương thức đã kết thúc. Kết quả trả về và các tác dụng phụ phải được phản ánh bằng USE tại câu lệnh phù hợp **trước Exit**.

**Đây là phân tích đi ngược** (*backward analysis*) vì thông tin từ các block kế tiếp truyền ngược về những block đứng trước. Ngược lại, *reaching definitions* thường truyền thông tin từ các định nghĩa về phía trước. Tên “liveness” nói về việc giá trị **có thể được cần trong tương lai**, chứ không phải trạng thái đối tượng còn tồn tại trên heap hay bộ thu gom rác Java.

### Ý nghĩa của phép hợp ∪

Với một `if/else`, nếu **một** nhánh có thể đọc giá trị hiện tại, giá trị ấy được coi là live tại nơi phân nhánh. Đây là phép hợp **may**:

```java
static void logWhenEnabled(boolean enabled) {
    int code = 7;
    if (enabled) {
        System.out.println(code);
    }
}
```

Ngay sau `code = 7`, giá trị `7` vẫn **live** vì tồn tại đường `enabled == true` đến `println(code)` mà không ghi đè `code`, mặc dù nhánh `false` không đọc nó.

Nếu thay `∪` bằng giao tập trong bài toán này, ta có thể kết luận sai rằng `code` không live vì không phải mọi nhánh đều đọc. Một bài toán **must-liveness** khác có thể có nghĩa riêng, nhưng đó không phải phương trình may-liveness đang học.

## 5. Ví dụ tính tay IN/OUT với `if/else`

Xét hàm:

```java
static int finalPrice(boolean premium) {
    int discount = 0;       // Lần ghi D0
    int total = 100;

    if (premium) {
        discount = 20;      // D1
    } else {
        discount = 5;       // D2
    }

    int result = total - discount;
    return result;
}
```

Đây là CFG rút gọn, **chỉ có đường đi bình thường**:

```text
       [B0: discount=0; total=100]
                    |
             [B1: premium ?]
               /         \
            true         false
             |             |
             v             v
    [B2: discount=20] [B3: discount=5]
              \           /
               \         /
                v       v
 [B4: result=total-discount; return result]
                    |
                  [Exit]
```

Tạo các tập USE, DEF theo định nghĩa **cả block**:

| Block | USE | DEF | Kế tiếp |
|---|---|---|---|
| B0 | ∅ | {`discount`, `total`} | B1 |
| B1 | {`premium`} | ∅ | B2, B3 |
| B2 | ∅ | {`discount`} | B4 |
| B3 | ∅ | {`discount`} | B4 |
| B4 | {`total`, `discount`} | {`result`} | Exit |

Ở B4, `return result` có **đọc `result`**, nhưng `result` đã được định nghĩa ngay trước đó **trong B4**, nên `result` không nằm trong **USE[B4]**. Điều này không làm phép gán `result` trở thành dead store: `return` sử dụng chính giá trị đó bên trong block.

Bắt đầu từ Exit rồi tính ngược:

1. Sau B4 không có lần dùng biến cục bộ nữa: `OUT[B4] = ∅`; do đó `IN[B4] = {total, discount}`.
2. B2/B3 phải giữ giá trị `total` vì B4 cần nó, nhưng chúng **định nghĩa lại `discount`**: `IN[B2] = IN[B3] = {total}`.
3. B1 có hai nhánh; hợp của cả hai là `{total}`. Vì điều kiện đọc `premium`, `IN[B1] = {premium, total}`.
4. B0 đi tới B1. Trước B0, nó định nghĩa `total` và `discount` nhưng không định nghĩa `premium`, nên `IN[B0] = {premium}`.

Bảng kết quả:

| Block | IN | OUT |
|---|---|---|
| **B0** | {`premium`} | {`premium`, `total`} |
| **B1** | {`premium`, `total`} | {`total`} |
| **B2** | {`total`} | {`total`, `discount`} |
| **B3** | {`total`} | {`total`, `discount`} |
| **B4** | {`total`, `discount`} | ∅ |

### Kết luận chính xác về lần ghi D0

`discount` **không nằm trong OUT[B0]**. Mọi đường đi bình thường từ B0 đến B4 đều đi qua B2 hoặc B3, nơi `discount` được định nghĩa lại trước khi được đọc. Vì vậy **giá trị `0` từ D0 là dead store**.

Một cách sửa là chỉ khai báo mà chưa khởi tạo:

```java
static int finalPrice(boolean premium) {
    int discount;
    int total = 100;

    if (premium) {
        discount = 20;
    } else {
        discount = 5;
    }

    int result = total - discount;
    return result;
}
```

Java vẫn chấp nhận mã vì `discount` **được gán trên mọi đường đi bình thường trước khi đọc**. Liveness trả lời giá trị cũ có được cần hay không; kiểm tra **definite assignment** trả lời mỗi lần đọc đã có định nghĩa trên mọi đường đi hay chưa. Đây là hai câu hỏi khác nhau.

Lưu ý: một công cụ có thể chạy thêm constant propagation và rút gọn `total = 100`, nhưng điều đó **không biến phép gán `total` thành dead store theo liveness của mã nguồn trên**. B4 thực sự đọc giá trị `total`.

## 6. Một nhánh còn cần giá trị: không được xóa phép gán đầu

Xét thay đổi nhỏ:

```java
static int finalPrice(boolean premium) {
    int discount = 0;
    if (premium) {
        discount = 20;
    }
    return 100 - discount;
}
```

Nếu `premium == false`, giá trị `0` đi thẳng tới `return` và được đọc. Nếu `premium == true`, nó bị ghi đè thành `20`. Trong phân tích may-liveness, **giá trị ban đầu là live** vì còn đường đi đọc nó.

| Đường đi | Giá trị `discount` tại `return` | Lần gán được dùng |
|---|---:|---|
| `premium == false` | 0 | Gán ban đầu |
| `premium == true` | 20 | Gán trong `if` |

Đây là lý do quy tắc “thấy biến được gán hai lần thì bỏ lần đầu” **không đúng**. Công cụ cần CFG và phân tích theo đường đi. Nếu chỉ dựa vào tìm kiếm văn bản, nó dễ tạo false positive.

### Thêm một nhánh có `return`

```java
static int f(boolean stop) {
    int value = 5;
    if (stop) {
        return 0;
    }
    return value;
}
```

Với `stop == true`, giá trị `5` không được đọc; với `stop == false`, nó được đọc. Vì vẫn có đường đi dùng giá trị nên **không phải dead store**. Một cảnh báo chỉ xem đường đi trả về sớm rồi kết luận `value = 5` vô ích sẽ thiếu nhánh còn lại.

## 7. Vòng lặp và điểm bất động

CFG của vòng lặp chứa **cạnh quay lại** (*back edge*), khiến thông tin liveness từ thân vòng lặp có thể ảnh hưởng đến điều kiện vòng lặp và những lần lặp trước. Không thể luôn tính xong bằng một lượt quét mã từ cuối lên đầu.

Ví dụ:

```java
static int sumUpTo(int n) {
    int sum = 0;
    int i = 0;

    while (i < n) {
        sum = sum + i;
        i = i + 1;
    }

    return sum;
}
```

Trong thân vòng lặp, `sum = sum + i` có **USE {sum, i}** và **DEF {sum}**; `i = i + 1` cũng **đọc giá trị cũ** rồi mới ghi mới. Vì thế `sum` và `i` có thể live trên cạnh quay lại: giá trị của vòng lặp trước ảnh hưởng vòng lặp sau. Đồng thời, giá trị `sum` sau vòng lặp được đọc trong `return sum`.

CFG giản lược:

```text
        [sum=0; i=0]
              |
         [i < n ?] <-------------+
          /       \              |
        true      false          |
         |          |            |
         v          v            |
  [sum=sum+i]  [return sum]       |
         |                       |
       [i=i+1] ------------------+
```

### Cách giải bằng phép lặp

Cho mỗi block, khởi tạo `IN = OUT = ∅`. Sau đó liên tục cập nhật:

```text
OUT[B] = union(IN[S] for S in successors(B))
IN[B]  = USE[B] union (OUT[B] - DEF[B])
```

Lặp đến khi **không tập nào thay đổi**. Đây gọi là **điểm bất động** (*fixed point*). Với tập biến hữu hạn và các hàm chuyển đổi đơn điệu kiểu hợp tập như trên, phép lặp từ rỗng sẽ dừng ở **điểm bất động nhỏ nhất** theo quan hệ bao hàm tập hợp. Trong cài đặt thực tế, worklist chỉ tính lại các block có thể bị ảnh hưởng; khởi tạo hoặc thứ tự thăm block có thể tác động tốc độ, không thay đổi nghiệm khi giải cùng một hệ phương trình.

**Lưu ý về độ chính xác:** Liveness kinh điển giải trên các cạnh **có trong CFG**, thường giả định mỗi cạnh đó có thể xảy ra. CFG có thể chứa đường đi không khả thi do các điều kiện phụ thuộc nhau; khi ấy kết quả may-liveness **bảo thủ**: có thể đánh dấu một giá trị là live dù trong thực thi thực tế không có lần đọc tương ứng. Phân tích nhạy theo đường đi hoặc suy luận điều kiện có thể giảm cảnh báo sai, nhưng tốn tài nguyên hơn.

### Giá trị khởi tạo trước vòng lặp có phải dead store không?

Xét:

```java
static int lastOrMinusOne(int[] values) {
    int last = -1;
    for (int value : values) {
        last = value;
    }
    return last;
}
```

Nếu `values` là mảng rỗng, vòng lặp không chạy và `return last` đọc **-1**; nếu có phần tử, mỗi lần lặp lại ghi `last`, rồi kết quả cuối được đọc. Do đó **khởi tạo `last = -1` không phải dead store**. Trong những lần lặp trước lần cuối, một số giá trị ghi vào `last` bị ghi đè trước khi đọc, nhưng điều này khác với khẳng định “toàn bộ câu lệnh gán trong vòng lặp vô ích” vì lần gán cuối tạo kết quả trả về.

## 8. Dead store và tác dụng phụ: không xóa biểu thức một cách máy móc

Liveness phân tích xem **giá trị đã gán vào biến** có được đọc hay không. Nó **không tự chứng minh rằng biểu thức tạo ra giá trị đó có thể bỏ qua**.

### Biểu thức có thể ném ngoại lệ

```java
static void validateInput(String raw) {
    int parsed = Integer.parseInt(raw);
    System.out.println("validated");
}
```

Biến `parsed` không được đọc sau lần gán. Nhưng `Integer.parseInt(raw)` có thể ném `NumberFormatException` khi chuỗi không biểu diễn số nguyên hợp lệ. Xóa cả câu `int parsed = ...` làm mất việc xác thực và thay đổi hành vi.

Nếu ý định thật sự là xác nhận chuỗi có thể parse và không cần kết quả, có thể xem xét:

```java
static void validateInput(String raw) {
    Integer.parseInt(raw); // Duy trì hành vi có thể ném ngoại lệ.
    System.out.println("validated");
}
```

Vì `parseInt` trả về giá trị nhưng lời gọi được dùng dưới dạng **expression statement**, đoạn mã vẫn hợp lệ trong Java. Tuy nhiên cần xem xét liệu việc không sử dụng giá trị parse có thực sự phù hợp thiết kế. Với code sản xuất, kiểm thử hành vi không hợp lệ trước và sau sửa.

### Biểu thức có tác dụng phụ

```java
static void sendAudit() {
    System.out.println("AUDIT");
}

static void process() {
    boolean unused = recordAndCheck();
    System.out.println("DONE");
}

static boolean recordAndCheck() {
    sendAudit();
    return true;
}
```

Giá trị trả về gán cho `unused` không được đọc, nhưng `recordAndCheck()` có tác dụng phụ **ghi nhật ký**. Nếu đúng là chỉ muốn gọi vì tác dụng phụ, có thể viết `recordAndCheck();` và bỏ biến. Không được bỏ cả lời gọi nếu hệ thống còn cần thao tác audit đó.

Các loại hành vi cần xét trước khi xóa phép gán:

| Loại tác động | Ví dụ | Nguy cơ nếu xóa cả dòng |
|---|---|---|
| **Ngoại lệ** | `Integer.parseInt(raw)` | Mất bước kiểm tra, thay đổi lỗi đầu ra |
| **I/O, cơ sở dữ liệu** | `repository.save(entity)` | Không còn ghi dữ liệu |
| **Thay đổi trạng thái** | `counter.incrementAndGet()`, `list.remove(0)` | Trạng thái không còn được cập nhật |
| **Đồng bộ và luồng** | Lời gọi khóa, chờ, signal | Thay đổi thứ tự/hành vi đồng thời |
| **Đọc/ghi volatile** | Truy cập trường `volatile` | Có thể thay đổi tính quan sát và thứ tự bộ nhớ |
| **Cấp phát, khởi tạo lớp** | Khởi tạo đối tượng hoặc truy cập `static` trong tình huống có khởi tạo lớp | Thay đổi ngoại lệ hoặc tác dụng phụ khởi tạo |

Ví dụ `int ignored = expensive();` là dead store **về giá trị trả về**, nhưng không đủ để biết liệu `expensive()` có thuần khiết (*pure*) hay không. Chỉ sau khi chứng minh biểu thức không có tác dụng quan sát được (và không vi phạm yêu cầu khác), ta mới có thể cân nhắc xóa hoàn toàn.

### Biến cục bộ khác trường, heap và đối tượng dùng chung

```java
class Job {
    volatile boolean finished;

    void complete() {
        finished = true;
    }
}
```

Một lần ghi `finished = true` không có lần đọc trong cùng phương thức **không có nghĩa là dead store**: các phương thức hoặc luồng khác có thể đọc trường đó. Phân tích trường/heap cần biết **alias**, phạm vi nhìn thấy, tính đồng thời và quy tắc bộ nhớ Java. Phân tích liveness cơ bản ở trên chủ yếu áp dụng dễ hiểu nhất cho **biến cục bộ** hoặc các biến tạm trong IR; không tự động kết luận cho mọi ghi trường hay ghi mảng.

Ngay cả với biến cục bộ chứa tham chiếu:

```java
java.util.List<String> items = new java.util.ArrayList<>();
items.add("A");
items = new java.util.ArrayList<>();
```

Phép gán lại tham chiếu `items` không làm thao tác `add("A")` trở nên không từng xảy ra; đối tượng cũ có thể liên quan tác dụng phụ khác hoặc còn được tham chiếu ở nơi khác nếu đã được chia sẻ. Muốn tối ưu hoặc sửa cấu trúc như vậy phải kiểm tra **đối tượng** và **dấu vết tác dụng phụ**, không chỉ tập biến live.

## 9. Kết hợp liveness với các phân tích tĩnh khác

Liveness là một **may-analysis** về nhu cầu sử dụng giá trị trong tương lai. Nó có liên hệ nhưng không thay thế các phân tích sau:

| Phân tích | Chiều phân tích thường gặp | Câu hỏi chính |
|---|---|---|
| **Liveness** | Ngược | Giá trị hiện tại có thể được đọc trước khi bị ghi đè không? |
| **Reaching definitions** | Xuôi | Những lần định nghĩa nào có thể đưa giá trị tới điểm đọc? |
| **Definite assignment** | Xuôi, dùng lập luận “phải được gán” | Có phải biến chắc chắn đã được gán trước lần đọc không? |
| **Constant propagation** | Xuôi | Tại vị trí này, biến có giá trị hằng nào suy ra được? |
| **Nullness analysis** | Có thể xuôi và/hoặc liên thủ tục | Tham chiếu ở đây chắc chắn `null`, khác `null` hay có thể `null`? |
| **Taint analysis** | Thường xuôi qua các luồng dữ liệu | Dữ liệu không tin cậy có thể tới một điểm nhạy cảm không? |

Ví dụ:

```java
int limit = 10;
limit = 20;
System.out.println(limit);
```

- **Liveness**: giá trị `10` là dead ngay sau lần gán đầu.
- **Reaching definitions**: định nghĩa `limit = 20` đưa giá trị tới lời gọi `println`; định nghĩa `limit = 10` không tới lời đọc ấy.
- **Constant propagation**: ở `println`, có thể suy ra `limit == 20`.

Các phân tích có thể hỗ trợ lẫn nhau. Đặc biệt, **cảnh báo dead store** không đồng nghĩa **cảnh báo biến chưa được khởi tạo**. Xóa một giá trị khởi tạo chỉ hợp lý khi những đường đi đọc biến còn lại đã được khởi tạo hợp lệ.

## 10. Cảnh báo về giá trị không được đọc trong Java: cách phân loại

Một cảnh báo minh họa có thể trông như sau (không phải định dạng bắt buộc của bất kỳ công cụ cụ thể nào):

```text
File: src/main/java/example/OrderService.java
Line: 38
Rule: UNUSED_ASSIGNMENT
Message: Value assigned to "status" is never read before reassignment.
Severity: Medium
```

Hãy điều tra theo trình tự:

1. **Xác định chính xác lần ghi nào** được đánh dấu. Một biến được đọc ở nơi khác không phủ định rằng *lần ghi cụ thể này* vô ích.
2. **Tìm mọi đường đi bình thường** từ sau lần ghi đến một lần đọc, một lần ghi đè hoặc điểm thoát phương thức.
3. **Đọc CFG quanh các nhánh và vòng lặp**: có đường không vào `if`, không vào vòng lặp, `break`, `continue`, `return` hoặc `throw` không?
4. **Kiểm tra biểu thức vế phải**: có ngoại lệ, I/O, ghi dữ liệu, side effect, volatile hoặc thao tác đồng thời không?
5. **Kiểm tra mô hình của công cụ**: nó có hiểu phương thức thư viện, alias, generics, lambda, ngoại lệ và đường gọi liên thủ tục liên quan không?
6. **Chọn cách sửa theo ý định**: bỏ phép gán dư, giữ lời gọi cần tác dụng phụ, sửa biến thực sự cần được đọc, hoặc ghi chú/suppress một false positive có bằng chứng.
7. **Kiểm chứng**: chạy phân tích lại và kiểm thử phù hợp cho các đường điều kiện, nhất là trường hợp giá trị đầu vào không hợp lệ.

### Cảnh báo là tín hiệu, chưa phải kết luận về bug

Một cảnh báo `unused assignment` có thể là:

- **True positive đối với quy tắc dead store**, nhưng **không gây lỗi chức năng**: ví dụ gán hằng `10` rồi gán đè `20`.
- **True positive và là dấu hiệu lỗi logic**: người viết tính kết quả vào một biến nhưng trả về nhầm biến khác.
- **False positive**: CFG hoặc mô hình dữ liệu của công cụ bỏ sót đường đọc khả thi; chẳng hạn lời đọc ở nhánh khác mà bộ phân tích không theo dõi đúng.
- **Chưa đủ bằng chứng**: lời gọi vế phải và đối tượng được tham chiếu có tác dụng phụ nhưng công cụ chỉ phát cảnh báo về giá trị bị bỏ qua. Phải đọc đúng **điều rule khẳng định**; việc có side effect không tự chứng minh cảnh báo “giá trị trả về không dùng” là sai.

Phân biệt **severity** với **confidence**: độ quan trọng của một nghi vấn không phải độ chắc chắn nó là lỗi. Trong CI, không nên biến mọi gợi ý dead store thành kết luận “production bug”.

## 11. Từ mã nguồn tới bytecode và công cụ phân tích

Với Java, trình biên dịch có thể biểu diễn truy cập biến cục bộ bằng các chỉ thị nạp/lưu giá trị vào *local variable slots* của JVM (ví dụ họ chỉ thị `iload`, `istore` cho kiểu nguyên thích hợp). Công cụ phân tích bytecode có thể dựng CFG từ các nhánh bytecode rồi thực hiện liveness trên các slot hoặc trên IR chuyển đổi từ bytecode.

Tuy nhiên có những điểm cần lưu ý:

- Trình biên dịch có thể tạo biến tạm, thay đổi hình thức biểu diễn và tối ưu theo cách riêng; **không thể suy từ một cảnh báo bytecode rằng mã nguồn có đúng một biến tương ứng**.
- Thông tin tên biến cục bộ phục vụ debug có thể không có trong tệp `.class`, nên kết quả phân tích cần ánh xạ hợp lý về dòng mã nguồn.
- Một slot có thể được tái sử dụng cho nhiều biến ở những phạm vi sống khác nhau; công cụ bytecode cần xét **phạm vi và cấu trúc IR**, không coi mỗi slot là một biến nguồn mãi mãi.
- Ngoại lệ, đồng bộ, lời gọi thư viện và luồng dữ liệu qua heap có thể tạo cạnh hoặc hành vi không được phản ánh đầy đủ bởi mô hình liveness chỉ xét các biến cục bộ trên đường bình thường.

Công cụ phân tích **mã nguồn** có thể có AST, ràng buộc tên/kiểu và vị trí khai báo rõ ràng hơn; công cụ **bytecode** có thể áp dụng cho thư viện đã biên dịch và các thao tác sau khi compiler hạ xuống IR. Trong cả hai trường hợp, điều quan trọng vẫn là **mô hình giá trị nào được đọc, phép ghi nào thay thế giá trị và những đường đi nào thực sự được xét**.

Trong **IDE**, cảnh báo dead store hữu ích vì người viết đang có đủ ngữ cảnh để sửa nhầm lẫn. Trong **build và CI**, đội ngũ nên cấu hình rule, phạm vi và baseline rõ ràng; ưu tiên phát hiện mới đáng chú ý, giải thích ngoại lệ và tránh dùng số cảnh báo thuần túy thay cho đánh giá rủi ro.

## 12. Bài tập tự kiểm tra

Mỗi bài giả sử là một phương thức hoặc đoạn mã Java hợp lệ trong ngữ cảnh phù hợp. Xét **giá trị của lần gán được hỏi**, không chỉ tên biến có xuất hiện ở câu lệnh khác hay không.

### Tình huống A — Ghi đè vô điều kiện

```java
static int a() {
    int x = 3;  // A1
    x = 8;      // A2
    return x;
}
```

Hỏi: A1 có phải dead store không? Giá trị nào live trước `return`?

### Tình huống B — Nhánh có thể bỏ qua

```java
static int b(boolean special) {
    int x = 3;       // B1
    if (special) {
        x = 8;       // B2
    }
    return x;
}
```

Hỏi: B1 có phải dead store không?

### Tình huống C — Chỉ đọc trong nhánh

```java
static void c(boolean enabled) {
    int code = 42;
    if (enabled) {
        System.out.println(code);
    }
}
```

Hỏi: `code` có live ngay sau lần khởi tạo không, dù khi `enabled == false` thì không được đọc?

### Tình huống D — Giá trị không dùng nhưng có ngoại lệ

```java
static void d(String input) {
    int ignored = Integer.parseInt(input);
    System.out.println("OK");
}
```

Hỏi: có thể xóa toàn bộ câu lệnh gán mà không làm đổi hành vi không?

### Tình huống E — Vòng lặp có thể không chạy

```java
static int e(int[] values) {
    int last = -1;  // E1
    for (int value : values) {
        last = value;
    }
    return last;
}
```

Hỏi: E1 là dead store hay có đường đi dùng `-1`?

### Tình huống F — Đọc trước khi tự ghi lại

```java
static int f(int initial) {
    int count = initial;
    count += 2;
    return count;
}
```

Hỏi: giá trị `initial` được gán ban đầu có bị coi là dead trước `count += 2` không?

### Tình huống G — Hai định nghĩa và một lần đọc

```java
static int g(boolean choose) {
    int value;
    if (choose) {
        value = 10;
    } else {
        value = 20;
    }
    return value;
}
```

Hỏi: ở điểm hợp lưu trước `return`, `value` có live không? Hai phép gán có thể bỏ một phép gán tùy ý không?

### Đáp án có giải thích

| Bài | Đáp án |
|---|---|
| **A** | A1 là **dead store** vì `x = 8` ghi đè vô điều kiện trước `return`. Giá trị **8** live ngay trước lần đọc. |
| **B** | B1 **không** là dead store: nhánh `special == false` đến `return x` mà không ghi đè; giá trị **3** vẫn có thể được đọc. |
| **C** | **Có**. Đây là **may-liveness**: chỉ cần đường `enabled == true` là đủ để `code` live. |
| **D** | **Không thể tự động xóa cả dòng**: `parseInt` có thể ném `NumberFormatException`. Có thể xem xét giữ lời gọi như một câu lệnh độc lập nếu phù hợp hợp đồng. |
| **E** | E1 **không** là dead store: mảng có thể rỗng nên vòng lặp không chạy; khi đó `return last` đọc **-1**. |
| **F** | **Không**. `count += 2` đọc giá trị cũ `count` rồi ghi giá trị mới; giá trị khởi tạo là cần thiết. |
| **G** | `value` **live** trước `return`. Tại điểm hợp lưu, giá trị có thể là **10** hoặc **20**. Hai nhánh được chọn độc lập theo `choose`; bỏ một phép gán khiến biến có thể chưa được khởi tạo và thay đổi hành vi. |

## 13. Checklist khi xử lý cảnh báo dead store

- **Cảnh báo nói về biến hay về một lần gán cụ thể?** Biến có thể vẫn được dùng sau khi một giá trị cũ đã chết.
- **Từ sau phép gán, có đường nào đọc giá trị trước khi bị ghi đè?** Xem mọi cạnh `if`, `switch`, vòng lặp và điểm thoát.
- **Biến được đọc trước hay sau khi định nghĩa trong cùng basic block?** Xác định USE[B] đúng thứ tự.
- **Một nhánh không đọc có đủ để kết luận dead không?** Không: với may-liveness, chỉ cần **một đường đi đọc**.
- **Biểu thức được gán có side effect hoặc ném ngoại lệ không?** Nếu có, sửa giá trị đích không được vô tình xóa tác dụng của biểu thức.
- **Đây là biến cục bộ hay trường/đối tượng dùng chung?** Trường và heap có thể được đọc bên ngoài phạm vi đang xem.
- **Khi sửa, các lần đọc còn lại đã được khởi tạo hợp lệ chưa?** Kiểm tra definite assignment và kiểm thử trường hợp biên.
- **Kết quả dựa trên nguồn hay bytecode?** Đối chiếu phiên bản Java, CFG và nguồn biểu diễn của cảnh báo.

**Ghi nhớ:** liveness là phân tích luồng dữ liệu **ngược**: thông tin nhu cầu đọc đi từ tương lai về quá khứ qua CFG. Một lần gán là dead store khi **giá trị do chính lần gán ấy tạo ra** không thể được đọc trước khi bị thay thế hoặc kết thúc phạm vi xét. Phát hiện này giúp làm sạch mã và tìm lỗi logic, nhưng quyết định xóa hay sửa vẫn cần xem **đường đi khả thi, tác dụng phụ, ngoại lệ và hợp đồng chương trình**.
