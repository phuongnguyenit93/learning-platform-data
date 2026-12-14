# Khởi tạo trạng thái và điều kiện biên của bài toán phân tích

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **trạng thái khởi tạo của thuật toán** với **điều kiện biên do ngữ nghĩa chương trình quy định** (*boundary condition*).
- Chọn giá trị ban đầu đúng cho phân tích **may** và **must**, hiểu vai trò của `\bot` (*bottom*), `\top` (*top*), phép hợp (*join*) và giao (*meet*).
- Thiết lập phương trình `IN`/`OUT` cho phân tích tiến (*forward*) và ngược (*backward*) trên đồ thị luồng điều khiển (CFG).
- Tính tay quá trình hội tụ tới **điểm bất động** (*fixed point*) với ví dụ *reaching definitions*, *liveness* và *definite assignment* trong Java.
- Giải thích vì sao khởi tạo sai, chọn nhầm điểm biên hoặc không mô hình hóa cạnh ngoại lệ có thể tạo cảnh báo sai hoặc bỏ sót vấn đề.
- Liên hệ cách khởi tạo và điều kiện biên với diễn giải trừu tượng (*abstract interpretation*), mã nguồn/bytecode Java và công cụ trong IDE, build, CI.

Bài thuộc chương **Điểm cố định** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tập trung vào nguyên lý phân tích tĩnh mã nguồn và bytecode Java: từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi, nguy cơ bảo mật, đọc cảnh báo, xác định false positive và tích hợp kiểm tra vào quy trình phát triển.

Điểm cốt lõi của bài này là: **phương trình phân tích đúng vẫn có thể cho kết quả không phù hợp nếu đặt sai trạng thái bắt đầu hoặc sai ràng buộc ở điểm vào/ra chương trình**.

## 1. Vì sao điểm bắt đầu lại quan trọng?

Xét:

```java
static int calculate(boolean enabled) {
    int result;
    if (enabled) {
        result = 10;
    } else {
        result = 20;
    }
    return result;
}
```

Một bộ phân tích cần biết rằng khi bắt đầu phương thức, biến cục bộ `result` **chưa được gán**; sau hai nhánh, trên mọi đường đi bình thường đến `return`, `result` **đã được gán**. Nếu công cụ tự giả định từ đầu rằng `result` đã được gán, nó có thể bỏ sót trường hợp thiếu nhánh `else`. Nếu nó quên hợp thông tin của hai nhánh, nó có thể báo sai dù cả hai nhánh đều gán.

Một câu hỏi khác:

```java
static int duplicate() {
    int x = 1;
    x = 2;
    return x;
}
```

Phân tích *liveness* bắt đầu từ **điểm ra** phương thức, đi ngược tới các lệnh gán, rồi xác định giá trị `1` đã bị ghi đè trước khi được đọc. Liveness cần điều kiện biên ở **đầu ra**, còn phân tích biến đã được gán thường dùng điều kiện biên ở **đầu vào**.

Hai ví dụ cho thấy bài toán không chỉ là “chạy vòng lặp đến khi không đổi”: còn phải hỏi **thông tin nào đã biết ở ranh giới**, **tính chất đang đo thuộc loại may hay must**, và **trạng thái thuật toán nên bắt đầu ở đâu**.

## 2. Mô hình chung: CFG, trạng thái, hàm chuyển

Một **đồ thị luồng điều khiển** `G=(N,E)` có các nút hoặc basic block và những cạnh biểu diễn chuyển điều khiển. Ta ký hiệu:

- `pred(B)`: các khối tiền nhiệm của khối `B`.
- `succ(B)`: các khối kế nhiệm của khối `B`.
- `IN[B]`: thông tin ngay trước khi thực thi `B`.
- `OUT[B]`: thông tin ngay sau khi thực thi `B`.
- `F_B`: **hàm chuyển** (*transfer function*) mô tả hiệu ứng của `B` lên thông tin phân tích.

Với phân tích tiến, mẫu phương trình là:

\[
\operatorname{IN}[B]
  = \bigsqcup_{P\in pred(B)}\operatorname{OUT}[P],
\qquad
\operatorname{OUT}[B] = F_B(\operatorname{IN}[B]).
\]

Với phân tích ngược:

\[
\operatorname{OUT}[B]
  = \bigsqcup_{S\in succ(B)}\operatorname{IN}[S],
\qquad
\operatorname{IN}[B] = F_B(\operatorname{OUT}[B]).
\]

Ký hiệu `\bigsqcup` ở đây đại diện cho phép **gộp thông tin tại các cạnh**, có thể là hợp tập, giao tập hoặc một phép kết hợp trên miền trừu tượng, tùy thứ tự thông tin của bài toán. **Không được tự động thay bằng phép hợp tập cho tất cả phân tích**.

Sơ đồ:

```text
            PHÂN TÍCH TIẾN

 pred(B) ---> [ IN[B] ] ---> F_B ---> [ OUT[B] ] ---> succ(B)

            PHÂN TÍCH NGƯỢC

 pred(B) <--- [ IN[B] ] <--- F_B <--- [ OUT[B] ] <--- succ(B)
```

Hàm chuyển và phép gộp cần được định nghĩa trên một **miền dữ liệu**. Ví dụ miền có thể là tập định nghĩa đạt tới (*reaching definitions*), tập biến còn sống (*liveness*), tập biến chắc chắn đã được gán hoặc miền trừu tượng biểu diễn khả năng `null`.

### Tại sao có điểm bất động?

Một vòng lặp Java tạo **cạnh quay lại** trong CFG. Thông tin tại đầu vòng lặp phụ thuộc thân vòng lặp, nhưng thân vòng lặp lại phụ thuộc đầu vòng lặp. Do đó các phương trình phụ thuộc lẫn nhau và cần được giải đồng thời:

\[
X=F(X).
\]

**Điểm bất động** là bộ trạng thái `X` mà khi áp dụng các phương trình thêm lần nữa, kết quả không thay đổi. Trong nhiều phân tích luồng dữ liệu hữu hạn, ta giải bằng cách lặp cập nhật cho đến khi hội tụ. Tuy nhiên, **nghiệm nào** được tìm thấy phụ thuộc thứ tự trên miền, giá trị khởi tạo và ràng buộc biên.

## 3. Phân biệt hai khái niệm thường bị gọi chung là “initialization”

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Điều kiện biên** (*boundary condition*) | Ngay khi bắt đầu/ra khỏi phạm vi phân tích, **ngữ nghĩa bài toán buộc ta biết gì**? | Trước câu lệnh đầu tiên trong phương thức, chưa có định nghĩa nào **trong thân phương thức** có thể tới đó. |
| **Khởi tạo thuật toán** (*solver initialization*) | Trước khi lặp phương trình, ta **đặt giá trị tạm thời nào cho mọi nút** để đi tới nghiệm mong muốn? | Với phân tích may dùng hợp tập, bắt đầu các tập tạm thời bằng `\varnothing`. |

Điều kiện biên là **ràng buộc phải giữ**, còn khởi tạo solver là **giá trị ban đầu phục vụ phép lặp**. Trong một số bài toán, hai giá trị trùng nhau, nhưng điều đó không có nghĩa chúng là cùng khái niệm.

Ví dụ, trong phân tích *reaching definitions* của các phép gán bên trong phương thức:

```text
Điều kiện biên:   IN[Entry] = {}
Khởi tạo solver:  IN[B] = OUT[B] = {} cho các block khác
```

Trong phân tích *definite assignment* dạng must:

```text
Điều kiện biên:   IN[Entry] = {} với các biến cục bộ chưa gán
Khởi tạo solver:  trạng thái nội bộ của các block khác = TOP
                 (tập toàn bộ biến đang được theo dõi)
```

Nếu nhầm khởi tạo solver bằng `\varnothing` ở mọi block trong bài toán must có vòng lặp, ta có thể hội tụ vào **nghiệm quá yếu**: không chứng minh được một biến chắc chắn đã được gán dù trên mọi đường đi thực sự nó đã được gán.

### Entry và Exit là điểm biên nào?

- Với **phân tích tiến**, điểm biên thường ở **Entry**; ta quy định thông tin ngay khi luồng điều khiển vào phạm vi phân tích.
- Với **phân tích ngược**, điểm biên thường ở **Exit**; ta quy định nhu cầu thông tin sau khi phạm vi phân tích kết thúc.
- Một phương thức có nhiều `return`, `throw` hoặc đường kết thúc khác nhau có thể được mô hình hóa bằng **nút Exit tổng hợp** hoặc nhiều nút thoát. Điều kiện biên phải phù hợp loại thoát và tính chất được phân tích.

**Không mặc định `IN[Entry]=\varnothing` hay `OUT[Exit]=\varnothing` cho mọi bài toán.** Chúng chỉ đúng khi ý nghĩa miền và giả định phạm vi thực sự dẫn tới tập rỗng. Một tham số Java có thể nhận giá trị `null` ngay lúc bắt đầu phương thức; trạng thái nullness ban đầu của tham số ấy thường là **có thể null hoặc không null**, không phải “không có trạng thái nào”.

## 4. May, must, `\bot` và `\top`

Hai loại bài toán luồng dữ liệu thường gặp:

**May-analysis (có thể xảy ra):** tính chất được giữ nếu tồn tại **ít nhất một đường đi** mang thông tin ấy tới vị trí. Ví dụ: “định nghĩa `x=1` **có thể** tới câu lệnh này không?” hoặc “giá trị `x` **có thể** được đọc về sau không?”.

**Must-analysis (chắc chắn xảy ra):** tính chất được giữ nếu đúng trên **mọi đường đi khả thi** đến vị trí. Ví dụ: “biến này **chắc chắn** được gán trước lần đọc chưa?”.

Với miền là các tập con của một vũ trụ hữu hạn `U`:

| Khía cạnh | May với tập hợp | Must với tập hợp |
|---|---|---|
| Gộp tại nhiều đường đi | Hợp `\cup` | Giao `\cap` |
| Phần tử trung hòa của phép gộp | `\varnothing` | `U` |
| Khởi tạo lặp kinh điển cho các nút nội bộ | Tập rỗng `\varnothing` | Tập đầy đủ `U` |
| Câu hỏi điển hình | “Có đường đi nào chứa thông tin này?” | “Mọi đường đi đều có thông tin này?” |

Trong các bài toán **tập hợp với thứ tự bao hàm thông thường**, `\varnothing` là `\bot` và `U` là `\top`. Thuật toán may tăng dần từ dưới lên để tìm nghiệm nhỏ nhất. Thuật toán must thường đi từ `U` xuống để tìm nghiệm lớn nhất thích hợp cho hệ phương trình gộp bằng giao.

**Cẩn thận với ngôn ngữ lattice:** Trong diễn giải trừu tượng, có thể dùng thứ tự thông tin khác với bao hàm tập trực tiếp. Vì thế “luôn khởi tạo may bằng bottom, must bằng top” là quy tắc kinh điển **cho những miền tập hợp và phép gộp đang mô tả**, không phải công thức máy móc áp dụng cho mọi cấu trúc hoặc mọi cách biểu diễn.

### Ví dụ trực giác tại điểm hợp lưu

```java
static int select(boolean flag) {
    int value;
    if (flag) {
        value = 5;
    } else {
        value = 9;
    }
    return value;
}
```

Nếu theo dõi **những giá trị có thể** của `value`, hợp hai nhánh là `\{5\}\cup\{9\}=\{5,9\}`: đó là cách nhìn **may**. Nếu theo dõi thuộc tính “`value` đã được gán”, cả hai nhánh đều có `\{value\}`, nên giao cũng cho `\{value\}`: đó là cách nhìn **must**. Một phép hợp giá trị và một phép giao thuộc tính có thể cùng đúng vì chúng trả lời **những câu hỏi khác nhau**.

## 5. Ví dụ phân tích tiến: reaching definitions

**Reaching definitions (định nghĩa đạt tới)** hỏi: tại điểm này, những lần gán nào **có thể** cung cấp giá trị hiện tại của biến, theo ít nhất một đường đi **không gán lại biến ấy**?

Xét:

```java
static int choose(boolean premium) {
    int fee = 0;       // d0
    if (premium) {
        fee = 10;      // d1
    } else {
        fee = 20;      // d2
    }
    return fee;
}
```

CFG rút gọn:

```text
           [B0: fee=0 (d0)]
                    |
             [B1: premium?]
                /       \
              true      false
               |          |
         [B2: d1]     [B3: d2]
                \        /
                 [B4: return fee]
                         |
                       [Exit]
```

Với từng block, xác định:

- `GEN[B]`: những định nghĩa mới do block tạo ra và vẫn có thể đạt tới cuối block.
- `KILL[B]`: những định nghĩa khác của cùng biến bị ghi đè bởi các định nghĩa sinh trong block.

Phương trình:

\[
\operatorname{IN}[B]
=\bigcup_{P\in pred(B)}\operatorname{OUT}[P],
\]
\[
\operatorname{OUT}[B]
=\operatorname{GEN}[B]\cup
\big(\operatorname{IN}[B]\setminus\operatorname{KILL}[B]\big).
\]

Theo dõi **chỉ các định nghĩa trong thân phương thức** `U=\{d0,d1,d2\}`. Trước Entry chưa có định nghĩa nào trong vũ trụ này nên:

\[
\boxed{\operatorname{IN}[Entry]=\varnothing}.
\]

Khởi tạo các tập của block nội bộ bằng `\varnothing`, rồi tính tiến:

| Block | GEN | KILL | IN | OUT |
|---|---|---|---|---|
| B0 | {d0} | {d1,d2} | ∅ | {d0} |
| B1 | ∅ | ∅ | {d0} | {d0} |
| B2 | {d1} | {d0,d2} | {d0} | {d1} |
| B3 | {d2} | {d0,d1} | {d0} | {d2} |
| B4 | ∅ | ∅ | {d1,d2} | {d1,d2} |

Định nghĩa `d0` **không đạt tới lần đọc `fee` trong `return`**: mọi đường đi qua nhánh đúng hoặc sai đều thay thế nó bằng `d1` hoặc `d2`. Đây là bằng chứng gợi ý giá trị khởi tạo `0` là **dead store** trên các đường bình thường. Nó không có nghĩa **biến `fee` không được dùng**; biến vẫn được đọc, chỉ giá trị của lần gán `d0` không được đọc.

Nếu bỏ nhánh `else`, có đường đi từ B1 đến `return` mà không ghi đè `fee`. Lúc đó `d0` **có thể** đạt tới lần đọc, nên không được tự động xóa lần khởi tạo ấy.

### Khởi tạo sai sẽ gây tác hại gì?

Giả sử ta khởi tạo mọi block bằng `U=\{d0,d1,d2\}` trong bài toán may này mà không thực hiện quy trình giải phù hợp. Các định nghĩa chưa xuất hiện trên đường chạy có thể bị coi là “đã đạt tới”. Thậm chí nếu một thuật toán hội tụ trong một số CFG cụ thể, **khởi tạo không theo nghiệm nhỏ nhất** có thể giữ thông tin vô căn cứ trong chu trình. Với phép hợp, bắt đầu `\varnothing` và chỉ thêm định nghĩa có bằng chứng là lựa chọn chuẩn.

## 6. Ví dụ phân tích ngược: liveness và điều kiện biên ở Exit

**Liveness** hỏi liệu giá trị hiện tại của biến còn có thể được **đọc** trước khi bị ghi đè hay không. Đây là một phân tích ngược và thường thuộc loại **may**.

Xét:

```java
static int twice(boolean enabled) {
    int amount = 10;            // a0
    if (enabled) {
        amount = amount * 2;    // a1: đọc giá trị cũ rồi gán lại
    }
    return amount;              // đọc amount
}
```

Với biến cục bộ `amount`, sau khi phương thức đã trả về thì không còn câu lệnh nào của phương thức đọc biến đó. Do đó điều kiện biên ở điểm ra là:

\[
\boxed{\operatorname{OUT}[Exit]=\varnothing}.
\]

Định nghĩa `USE[B]` là các biến được đọc trong `B` trước khi được định nghĩa trong chính `B`; `DEF[B]` là các biến được định nghĩa trong `B`. Phương trình:

\[
\operatorname{OUT}[B]
=\bigcup_{S\in succ(B)}\operatorname{IN}[S],
\]
\[
\operatorname{IN}[B]
=\operatorname{USE}[B]\cup
\big(\operatorname{OUT}[B]\setminus\operatorname{DEF}[B]\big).
\]

CFG:

```text
         [B0: amount=10]
                  |
            [B1: enabled?]
              /       \
            true     false
              |        |
        [B2: amount=amount*2]
              \        /
              [B3: return amount]
                      |
                    [Exit]
```

Nếu chỉ theo dõi biến cục bộ `amount`, kết quả:

| Block | USE | DEF | IN | OUT |
|---|---|---|---|---|
| B0 | ∅ | {amount} | ∅ | {amount} |
| B1 | ∅ | ∅ | {amount} | {amount} |
| B2 | {amount} | {amount} | {amount} | {amount} |
| B3 | {amount} | ∅ | {amount} | ∅ |

**Giải thích:** Ở B3, `return amount` đọc giá trị nên `IN[B3]=\{amount\}`. B2 đọc giá trị cũ trước khi gán lại, vì vậy `amount` phải live ngay trước B2. Trên nhánh không vào B2, `return` cũng cần giá trị được khởi tạo tại B0. Do đó giá trị khởi tạo `10` **không phải dead store**.

Nếu ta đặt sai `OUT[Exit]=\{amount\}`, thì ngay cả những giá trị chỉ bị gán rồi bỏ đi cũng có thể bị xem là còn được đọc sau khi thoát phương thức. Một bộ phân tích liveness chính xác phải phản ánh **người tiêu thụ cuối cùng** của giá trị theo phạm vi đang xét, không phải tự tưởng tượng thêm lần đọc ngoài chương trình.

> Bảng trên không liệt kê tham số `enabled` vì ta chỉ theo dõi `amount`. Nếu vũ trụ biến gồm cả `enabled`, điều kiện ở B1 sẽ có `USE[B1]=\{enabled\}` và các tập `IN` tương ứng sẽ chứa nó.

## 7. Phân tích must: definite assignment và bẫy khởi tạo vòng lặp

Một bài toán khác là **definite assignment**: biến đã **chắc chắn** được gán trước khi đọc trên mọi đường đi bình thường khả thi chưa?

Với tập biến cục bộ cần theo dõi `U`, ta có thể chọn dữ liệu tại mỗi điểm là **tập biến chắc chắn đã được gán**. Ở điểm hợp lưu của nhiều đường đi, cần lấy **giao**:

\[
\operatorname{IN}[B]
=\bigcap_{P\in pred(B)}\operatorname{OUT}[P].
\]

Nếu block `B` chắc chắn gán một tập biến `DEF[B]` và không có cấu trúc nhánh bên trong block, mô hình đơn giản dùng:

\[
\operatorname{OUT}[B]
=\operatorname{IN}[B]\cup \operatorname{DEF}[B].
\]

Đây là biểu diễn giáo khoa cho các **biến cục bộ đơn giản**. Đặc tả Java về definite assignment có các quy tắc tinh vi hơn cho short-circuit, biểu thức điều kiện, pattern và các tình huống khác.

### Điều kiện biên của must phụ thuộc những gì đã được gán ở Entry

Với biến cục bộ `x` chỉ được **khai báo nhưng chưa khởi tạo** ở đầu đoạn, `x` không nằm trong tập ban đầu. Tham số phương thức thì được truyền giá trị khi gọi và được xem là đã khởi tạo; vì vậy tập biên **không nhất thiết rỗng nếu theo dõi cả tham số**.

Ví dụ:

```java
static int choose(boolean flag) {
    int x;
    if (flag) {
        x = 1;
    } else {
        x = 2;
    }
    return x;
}
```

Nếu chỉ theo dõi `x`, đặt `U=\{x\}`, điều kiện biên `IN[Entry]=\varnothing`. Nhánh đúng và sai đều đưa `x` vào tập đã gán, nên tại điểm hợp lưu:

\[
\{x\}\cap\{x\}=\{x\}.
\]

Vì vậy có thể đọc `x` tại `return`. Nếu không có nhánh `else`, điểm hợp lưu nhận `\{x\}` từ nhánh đúng và `\varnothing` từ nhánh sai:

\[
\{x\}\cap\varnothing=\varnothing.
\]

Biến không được bảo đảm đã gán trên mọi đường đi. Trong Java, một phép đọc biến cục bộ trong tình huống này dẫn tới lỗi biên dịch.

### Vì sao các nút nội bộ của phân tích must thường bắt đầu ở `U`?

Xét mã **hợp lệ**:

```java
static int loop(int repeats) {
    int x = 1;
    while (repeats > 0) {
        System.out.println(x);
        repeats--;
    }
    return x;
}
```

Thân vòng lặp đọc `x` và `x` được gán **trước khi vào vòng**. Với CFG vòng lặp có thể quay lại, tập “chắc chắn đã gán” tại đầu vòng phải có `x`. Nếu khởi tạo mọi nút nội bộ bằng `\varnothing` và gộp bằng phép giao, một cạnh quay lại chưa được tính có thể kéo kết quả về `\varnothing`, khiến solver mắc kẹt ở nghiệm quá yếu.

Để nhìn rõ bẫy của vòng quay lại, xét **CFG khái niệm**:

```text
        [B0: x=1]
             |
             v
     +-->[B1: repeats > 0 ?]--false-->[B3: return x]-->[Exit]
     |           |
     |          true
     |           v
     +----[B2: use x; repeats--]
```

Theo dõi `U=\{x\}`. Với phân tích must, `IN[B1]=OUT[B0]\cap OUT[B2]`. Nếu `OUT[B2]` bắt đầu `\varnothing` và B2 không định nghĩa lại `x`, ta có:

```text
OUT[B0] = {x}
OUT[B2] = {}
IN[B1]  = {x} intersection {} = {}
IN[B2]  = IN[B1] = {}
OUT[B2] = {}
```

Hệ phương trình có thể đứng yên với kết quả **quá yếu**. Thay vào đó, khởi tạo các nút nội bộ từ `U=\{x\}`, rồi dùng phép giao để **loại dần** biến không được bảo đảm đã gán. Khi đó:

```text
OUT[B0] = {x}
OUT[B2] = {x} (trạng thái khởi tạo trên vòng)
IN[B1]  = {x} intersection {x} = {x}
```

Sau khi hội tụ, kết luận `x` chắc chắn đã được gán ở đầu vòng và trước lần đọc là đúng. Không cần thực sự chạy vòng lặp vô hạn; solver làm việc trên tập trạng thái.

**Bài học:** Khởi tạo solver không đúng phía của lattice có thể khiến một bài toán must chọn **điểm bất động khác**. Với miền tập hữu hạn, phép giao và điều kiện biên như trên, thông thường giải từ **tập đầy đủ `U`** để tìm **nghiệm lớn nhất** tương ứng, sau đó giảm dần thông tin.

## 8. Tính điểm bất động từng vòng với reaching definitions

Ví dụ có vòng lặp:

```java
static int accumulate(int n) {
    int sum = 0;              // d0
    int i = 0;                // d1
    while (i < n) {
        sum = sum + i;        // d2
        i = i + 1;            // d3
    }
    return sum;
}
```

Rút gọn CFG thành:

```text
      [B0: d0,d1]
            |
            v
     +-->[B1: i < n ?]--false-->[B3: return sum]-->[Exit]
     |        |
     |       true
     |        v
     +----[B2: d2,d3]
```

**Cạnh từ B2 quay lại B1**, còn B3 chuyển đến Exit. Ta chỉ theo dõi các định nghĩa `U=\{d0,d1,d2,d3\}` trong thân phương thức.

- `GEN[B0]=\{d0,d1\}`, `KILL[B0]=\{d2,d3\}`.
- `GEN[B2]=\{d2,d3\}`, `KILL[B2]=\{d0,d1\}`.
- B1 và B3 không định nghĩa lại `sum`, `i`.
- `IN[B1]=OUT[B0]\cup OUT[B2]` do có hai cạnh vào.

Với khởi tạo các tập nội bộ bằng `\varnothing`, cập nhật theo lượt:

| Lượt | `OUT[B0]` | `IN[B1]` và `OUT[B1]` | `OUT[B2]` | `IN[B3]` |
|---|---|---|---|---|
| 0 – khởi tạo | ∅ | ∅ | ∅ | ∅ |
| 1 | {d0,d1} | {d0,d1} | {d2,d3} | {d0,d1} |
| 2 | {d0,d1} | {d0,d1,d2,d3} | {d2,d3} | {d0,d1,d2,d3} |
| 3 | {d0,d1} | {d0,d1,d2,d3} | {d2,d3} | {d0,d1,d2,d3} |

Từ lượt 2 sang lượt 3 không có thay đổi: solver đã tới **điểm bất động**.

**Vì sao B1 có cả `d0` và `d2`?** Ở lần đầu vào điều kiện vòng lặp, `sum` nhận định nghĩa `d0`. Khi quay lại từ thân vòng lặp, nó nhận định nghĩa `d2`. Phân tích may giữ **cả hai khả năng**, vì một lần đánh giá điều kiện có thể nằm ở lần lặp đầu hoặc lần lặp tiếp theo.

**Vì sao B2 chỉ còn `d2,d3` ở OUT?** Khi thân vòng lặp đã gán lại cả `sum` và `i`, các định nghĩa cũ cùng biến bị kill. Dù đầu B2 có nhiều định nghĩa đạt tới, sau B2 chỉ các định nghĩa mới còn đạt tới.

### Một minh họa về thứ tự cập nhật

Bảng trên dùng thứ tự tính B0 → B1 → B2 → B3 và ghi giá trị **đã có tại thời điểm cập nhật** trong mỗi lượt. Nếu dùng thuật toán đồng bộ chỉ cập nhật sau khi tính xong mọi block hoặc thay thứ tự thăm nút, số lượt để hội tụ có thể khác. **Nghiệm cuối không đổi** khi dùng cùng phương trình, điều kiện biên, phép gộp và quy trình lặp đúng.

Trong cài đặt, thường dùng **worklist**: sau khi OUT của một block thay đổi, đưa những block bị ảnh hưởng vào hàng đợi. Phương pháp này giảm lượt tính lại nhưng không đổi bản chất điểm bất động.

## 9. Khởi tạo trong diễn giải trừu tượng: không chỉ là tập rỗng

Với miền trừu tượng (*abstract domain*), mỗi phần tử diễn tả một **tập trạng thái cụ thể**. Ví dụ miền nullness:

```text
BOTTOM    = {}
NULL      = {null}
NON_NULL  = {non-null}
TOP       = {null, non-null}
```

Giả sử phân tích:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu **không có hợp đồng đầu vào** bảo đảm `value` khác `null`, trạng thái **ngữ nghĩa ở Entry** phải bao phủ cả hai khả năng `NULL` và `NON_NULL`, tức là `TOP` trong miền này. Đây là **điều kiện biên của phân tích tham số**, không có nghĩa thuật toán đã suy ra rằng mọi đường chạy đều hiện hữu.

Ở cạnh `value == null` đúng, ta lọc trạng thái thành `NULL`. Ở cạnh sai, ta lọc thành `NON_NULL`. Vì nhánh đúng `return`, đường đi tới `value.length()` được mô tả bằng `NON_NULL`.

Nếu công cụ đặt sai `value=NON_NULL` ngay ở Entry mà không có hợp đồng được kiểm chứng, nó có thể **bỏ sót `NullPointerException`** trong những phương thức không kiểm tra `null`. Đặt `BOTTOM` làm **điều kiện biên ngữ nghĩa** còn sai hơn: điều đó nói rằng không có bất kỳ lời gọi nào tới phương thức.

**Phân biệt:** một thuật toán có thể **khởi tạo các nút chưa tới được** bằng `BOTTOM` để giải phép hợp trạng thái từ các đường đi, trong khi vẫn gieo **Entry bằng `TOP`** do giá trị tham số chưa biết. Sự khác nhau giữa “không có trạng thái nào tới nút” và “có trạng thái nhưng chưa biết giá trị” là nền tảng để duy trì soundness.

### Ví dụ miền dấu

```java
static int halve(int n) {
    if (n > 0) {
        return n / 2;
    }
    return 0;
}
```

Nếu theo dõi dấu `NEG`, `ZERO`, `POS`, tham số `n` ở Entry thường là `TOP`. Điều kiện `n>0` tinh chỉnh thành `POS` ở nhánh đúng và `NON_POS` ở nhánh sai. Vì chia cho hằng `2` khác 0 nên không có nguy cơ chia cho 0, nhưng dấu kết quả ở nhánh đúng có thể là `ZERO` **hoặc `POS`** do chia nguyên (ví dụ `n=1` cho 0). Nếu tự đặt trạng thái ban đầu `n=POS` hoặc suy diễn `n/2` chắc chắn dương, phân tích sẽ kém sound cho những lời gọi hợp lệ.

## 10. Ranh giới phân tích không phải lúc nào cũng là đầu và cuối tệp

Trong thực tế, công cụ có thể phân tích **một phương thức**, **một nhóm phương thức**, **cả dự án** hoặc một đoạn mã có các giả định bên ngoài. Điều kiện biên phải tương ứng đúng với phạm vi:

| Phạm vi | Điều kiện biên cần chú ý | Ví dụ |
|---|---|---|
| **Trong một phương thức** | Tham số, `this`, trường có thể đọc/ghi từ bên ngoài; các nút `return`/`throw` | `String value` có thể `null` nếu không được bảo đảm |
| **Liên thủ tục** | Thông tin truyền từ caller, tóm tắt hàm, giá trị trả về, ngoại lệ | Một caller đã kiểm tra `null` trước khi gọi |
| **Phân tích thư viện** | Phương thức có thể được gọi từ mã không quan sát được | Không thể mặc định tất cả caller đều kiểm tra đầu vào |
| **Phân tích bytecode** | Trạng thái operand stack, local slots và thông tin còn giữ trong `.class` | Slot tham số đã nhận giá trị ở đầu phương thức |
| **Phân tích taint** | Tham số hay dữ liệu nguồn nào phải được xem là không tin cậy | HTTP request, file, input bên ngoài |

Với **taint analysis**, giả sử một phương thức nhận dữ liệu bên ngoài:

```java
static String normalize(String userInput) {
    return userInput.trim();
}
```

Nếu `userInput` có thể do người dùng cung cấp, một phân tích bảo mật cần trạng thái biên phản ánh **nguồn dữ liệu chưa tin cậy**, không mặc nhiên “untainted”. Tuy nhiên, **tainted** và **nullable** là hai tính chất độc lập; một tham số có thể không đáng tin cậy mà vẫn khác `null` hoặc ngược lại.

### Exit bình thường và Exit ngoại lệ

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

Ở đường bình thường, `parseInt` trả một `int`. Với đầu vào không hợp lệ, nó có thể ném `NumberFormatException`. Một CFG chỉ có cạnh bình thường sẽ bỏ qua luồng ngoại lệ này. Nếu mục tiêu là chứng minh “phương thức có thể kết thúc bằng ngoại lệ không?”, mô hình cần thêm đường thoát hoặc xử lý ngoại lệ, và **điều kiện biên** phải bao gồm đúng kết quả mà bài toán muốn theo dõi.

Với liveness của **biến cục bộ**, cả các kiểu Exit đều có thể có `OUT[Exit]=\varnothing` nếu không còn thao tác đọc biến sau khi ra khỏi phương thức. Nhưng với phân tích tác dụng phụ, trạng thái heap, luồng ngoại lệ hoặc tài nguyên chưa đóng, các điều kiện biên cần mô tả các nghĩa vụ và kết quả tương ứng, không thể mặc định tập rỗng.

## 11. Công thức thuật toán worklist và cách giữ điều kiện biên

Một phiên bản rút gọn của solver **forward may** với tập hợp và phép hợp:

```text
for B in blocks:
    IN[B]  = {}
    OUT[B] = {}

IN[Entry] = boundaryValue
worklist = all reachable blocks

while worklist is not empty:
    B = removeOne(worklist)

    if B == Entry:
        newIn = boundaryValue
    else:
        newIn = union(OUT[P] for P in predecessors(B))

    newOut = transfer(B, newIn)

    if newIn != IN[B] or newOut != OUT[B]:
        IN[B] = newIn
        OUT[B] = newOut
        add successors(B) to worklist
```

Đây là **mã giả**, không phải Java, và giả sử Entry không có cạnh quay lại từ bên trong phạm vi; nếu có, có thể dùng nút Entry tổng hợp hoặc xử lý hợp biên một cách tường minh. Khi `boundaryValue` là tập định nghĩa tại đầu phạm vi, ta chỉ chọn `\varnothing` nếu thật sự không có định nghĩa nào thuộc vũ trụ phân tích đến từ bên ngoài.

Với **backward may**, hoán đổi hướng truyền thông tin: giữ `OUT[Exit]=boundaryValue`, gộp `IN` của các block kế tiếp, rồi tính `IN` bằng transfer ngược; khi thay đổi, đưa **các block tiền nhiệm** vào worklist.

Với **must analysis** biểu diễn bằng tập hợp và phép giao, thay `union` bằng `intersection`, khởi tạo trạng thái nội bộ bằng `U`, và giữ điều kiện biên thích hợp. Cần đặc biệt xử lý block **không thể tới**: giao trên một tiền nhiệm thực tế không thể tới có thể làm kết luận sai nếu công cụ không tách thông tin reachability.

### Bất biến và điều kiện dừng

Một solver đúng cần duy trì:

1. **Điều kiện biên được cố định hoặc đưa vào phép gộp đúng cách** qua mọi lượt tính.
2. **Transfer function đơn điệu** theo thứ tự thông tin đã chọn để việc lặp có cơ sở hội tụ.
3. **Phép gộp phù hợp may/must** và mô hình CFG.
4. **Không đổi trạng thái khi đã đạt điểm bất động**: chạy thêm lượt không làm thay đổi bất kỳ `IN/OUT` nào.

Nếu miền hữu hạn và mỗi phép cập nhật tiến theo một thứ tự đơn điệu hữu hạn, thuật toán đạt điểm bất động. Với miền có chuỗi vô hạn như **miền khoảng** trên số nguyên toán học, có thể cần **widening** để bảo đảm hoặc tăng tốc hội tụ; widening đổi độ chính xác nhưng không được phá tính bao phủ của xấp xỉ.

## 12. Các lỗi triển khai phổ biến khi đặt trạng thái ban đầu

| Sai lầm | Hệ quả có thể xảy ra | Cách kiểm tra |
|---|---|---|
| Coi `\varnothing` là “không biết gì” cho mọi miền | Nhầm trạng thái **không tới được** với trạng thái **giá trị chưa biết** | Đọc ý nghĩa `\bot` và `\top` của miền cụ thể |
| Đặt `IN[Entry]=\varnothing` cho tham số có thể `null` | Bỏ sót đường chạy hợp lệ nếu `\varnothing` nghĩa là không có trạng thái | Kiểm tra hợp đồng đầu vào và `γ` của giá trị biên |
| May analysis dùng giao tại nhánh | Bỏ sót khả năng chỉ xuất hiện trên một đường đi | Kiểm tra định nghĩa “tồn tại đường đi” |
| Must analysis dùng hợp tại nhánh | Kết luận một thuộc tính “chắc chắn” dù chỉ đúng trên một nhánh | Kiểm tra định nghĩa “mọi đường đi” |
| Must solver khởi tạo nội bộ bằng đáy khi phải giải nghiệm lớn nhất | Có thể mắc ở nghiệm quá yếu trong chu trình | Kiểm tra chiều lặp và điểm bất động mong muốn |
| Quên giữ điều kiện biên ở Entry/Exit | Trạng thái biên bị ghi đè khi tính từ các hàng xóm | Ghi rõ seed và kiểm tra nó qua mỗi lượt |
| Bỏ qua cạnh ngoại lệ hoặc đường thoát sớm | Mất đường đi ảnh hưởng đến thuộc tính phân tích | Đối chiếu CFG với `return`, `throw`, lời gọi có ngoại lệ |
| Lấy giao với trạng thái của block không thể tới | Có thể tạo kết quả quá lạc quan hoặc quá bi quan tùy cách dùng đại diện | Theo dõi reachability riêng hoặc chuẩn hóa trạng thái |
| Giữ thông tin từ tệp `.class` cũ | Cảnh báo không khớp mã nguồn hiện tại | Đảm bảo artifact biên dịch và mã nguồn cùng phiên bản |

Một lỗi đặc biệt nguy hiểm là **thay đổi giả định ở Entry mà không thay đổi thông báo cảnh báo**. Ví dụ, nếu công cụ mặc nhiên tin annotation `@NonNull` của caller dù thực tế lời gọi từ reflection hoặc thư viện bên ngoài không tuân hợp đồng, phân tích có thể kết luận sai rằng dereference an toàn. Cần phân biệt **hợp đồng tin cậy** với **kiểm tra runtime đã diễn ra**.

## 13. Thực hành: đánh giá một cảnh báo dựa vào boundary

Xét:

```java
class ProfileService {
    static String label(String nickname) {
        if (nickname == null) {
            return "(unknown)";
        }
        return nickname.strip();
    }
}
```

Một công cụ phân tích nullness lý tưởng bắt đầu với trạng thái Entry `nickname\in\{NULL,NON_NULL\}` nếu không có hợp đồng đầu vào. Nó tách đường đi:

```text
     Entry: nickname = TOP
                |
      [nickname == null?]
         /            \
       true           false
        |               |
     nickname        nickname
       NULL           NON_NULL
        |               |
  return "(unknown)"  nickname.strip()
                        |
                    return String
```

Ở nhánh sai, việc gọi `strip()` an toàn về mặt **khả năng null của receiver**. Nếu công cụ cảnh báo receiver có thể `null` chỉ vì Entry là TOP, nó đã bỏ qua **phép lọc theo nhánh** hoặc mô hình đường đi và cảnh báo ấy là một *false positive* cụ thể.

Ngược lại, nếu thay hàm bằng:

```java
static String unsafeLabel(String nickname) {
    return nickname.strip();
}
```

thì điều kiện biên `TOP` cho phép `nickname==null`, dẫn đến một đường đi có thể ném `NullPointerException`. Đặt Entry bằng NON_NULL không có bằng chứng sẽ tạo nguy cơ **false negative**.

### Cách đọc kết quả trong IDE, build và CI

Khi một cảnh báo liên quan nullness, definite assignment, dead store hoặc taint có vẻ bất thường, hãy hỏi:

1. **Công cụ phân tích tiến hay ngược?** Điểm biên được đặt tại Entry hay Exit?
2. **Công cụ theo dõi tính chất may hay must?** Phép gộp ở nhánh là hợp hay giao?
3. **Giá trị tại ranh giới thực sự biết đến đâu?** Có hợp đồng, kiểm tra runtime, tóm tắt caller hay chỉ là giả định?
4. **Trong vòng lặp, solver khởi tạo từ phía nào của miền?** Kết quả đang tăng, giảm, hay dùng widening?
5. **Công cụ đã xét đường return/throw, trường, alias hoặc input liên thủ tục chưa?** Thiếu mô hình có thể làm kết luận không còn áp dụng.
6. **Cảnh báo có đường đi cụ thể chứng minh không?** Việc mô hình xấp xỉ chưa chứng minh được an toàn không đồng nghĩa chắc chắn có lỗi thực tế.

Ở bước review, ghi lại **quy tắc, điều kiện biên, đường đi và bằng chứng** quan trọng hơn việc chỉ copy severity của công cụ. Trong CI, một quality gate nên phân biệt lỗi có bằng chứng với cảnh báo bị ảnh hưởng bởi giả định Entry hoặc độ chính xác của miền phân tích.

## 14. Bài tập tự kiểm tra

### Câu 1 — Nhận diện hướng và điều kiện biên

Bài toán A hỏi “những định nghĩa nào có thể tới điểm đọc?”. Bài toán B hỏi “giá trị hiện tại có thể được dùng ở câu lệnh phía sau không?”. Với biến cục bộ và phạm vi một phương thức, xác định hướng phân tích, loại may/must và giá trị biên điển hình.

### Câu 2 — Phân biệt boundary và initialization

Trong reaching definitions theo dõi các lần gán **bên trong** phương thức, vì sao `IN[Entry]=\varnothing` là điều kiện biên có nghĩa, còn khởi tạo mọi `OUT[B]=\varnothing` chỉ là lựa chọn khởi đầu của solver?

### Câu 3 — Biến chắc chắn đã được gán

```java
static int f(boolean enabled) {
    int x;
    if (enabled) {
        x = 5;
    }
    return x; // Có hợp lệ không?
}
```

Với vũ trụ `U=\{x\}`, hãy tính tập biến chắc chắn đã gán tại điểm hợp lưu trước `return`.

### Câu 4 — Thay nhánh `else`

Nếu thêm `else { x = 7; }` vào câu 3, tập chắc chắn đã gán tại điểm hợp lưu thay đổi thế nào?

### Câu 5 — Vòng lặp và reaching definitions

Trong ví dụ `accumulate`, tại điều kiện `while (i < n)`, định nghĩa `sum=0` và `sum=sum+i` có thể cùng đạt tới không? Vì sao?

### Câu 6 — Khởi tạo từ đáy hay đỉnh?

Một solver may dùng phép hợp các tập định nghĩa. Một solver must dùng phép giao các tập biến đã được gán. Với miền tập hữu hạn `\mathcal P(U)` theo thứ tự bao hàm, nên khởi tạo trạng thái **nội bộ** của hai solver từ `\varnothing` hay `U`?

### Câu 7 — Nullness của tham số

```java
static int length(String s) {
    return s.length();
}
```

Không có hợp đồng đầu vào. Nếu miền nullness gồm NULL, NON_NULL, TOP và BOTTOM, nên gán trạng thái **ngữ nghĩa tại Entry** cho `s` là gì? Đặt BOTTOM có nghĩa gì?

### Câu 8 — Ngoại lệ và boundary

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

Vì sao chỉ dựng CFG cho đường trả về bình thường có thể không đủ khi muốn kiểm tra thuộc tính “phương thức có thể ném ngoại lệ vì dữ liệu đầu vào”?

### Câu 9 — Liveness và giá trị ghi đè

```java
static int g() {
    int n = 1;
    n = 2;
    return n;
}
```

Điều kiện biên liveness của biến cục bộ ở Exit là gì? Lần gán `n=1` có tạo giá trị live đến `return` không?

### Đáp án và giải thích

| Câu | Đáp án |
|---|---|
| **1** | A là **forward may**, thường `IN[Entry]=\varnothing` nếu chỉ theo dõi định nghĩa trong thân phương thức. B là **backward may**, thường `OUT[Exit]=\varnothing` cho các biến cục bộ. |
| **2** | `IN[Entry]=\varnothing` phát biểu rằng chưa có lần gán nào **trong thân phương thức** xảy ra trước Entry. `OUT[B]=\varnothing` lúc khởi tạo chỉ là giả định tạm thời để thuật toán thêm các định nghĩa khi lặp; các block sẽ được cập nhật theo CFG. |
| **3** | Nhánh đúng có `\{x\}`, nhánh sai không gán có `\varnothing`. Giao thành `\varnothing`; `return x` **không hợp lệ** với Java vì biến cục bộ có thể chưa được khởi tạo. |
| **4** | Hai nhánh đều trả `\{x\}`, giao thành `\{x\}`. Biến được gán trên mọi đường đi bình thường tới `return`. |
| **5** | **Có**. Tại lần kiểm tra đầu, định nghĩa khởi tạo `d0` có thể tới đó; tại các lần kiểm tra sau khi chạy thân vòng lặp, `d2` có thể tới đó. May-analysis giữ cả hai. |
| **6** | May với hợp tập: bắt đầu nội bộ bằng `\varnothing` để tăng tới nghiệm nhỏ nhất. Must với giao tập: bắt đầu nội bộ bằng `U` để giảm tới nghiệm lớn nhất; phải đặt riêng điều kiện biên thực. |
| **7** | `TOP` vì tham số có thể null hoặc không null. `BOTTOM` nghĩa là không có trạng thái/lời gọi nào tới Entry, không phải “chưa biết giá trị”. |
| **8** | `Integer.parseInt` có thể ném `NumberFormatException`, cần mô hình đường ngoại lệ hoặc kết quả ngoại lệ mới xem xét đầy đủ thuộc tính đang hỏi. |
| **9** | `OUT[Exit]=\varnothing` đối với biến cục bộ. Giá trị `1` bị ghi đè bằng `2` trước lần đọc, nên phép gán đầu là một **dead store**. |

## 15. Checklist và ghi nhớ

Khi thiết kế hoặc đọc một bài toán phân tích điểm cố định, hãy kiểm tra:

- **Miền là gì?** Tập định nghĩa, tập biến, miền dấu, miền khoảng hay nullness? `\bot` và `\top` có ý nghĩa nào?
- **Phân tích tiến hay ngược?** Phần thông tin đi từ Entry tới Exit hay ngược lại?
- **May hay must?** “Có ít nhất một đường đi” dùng khác “mọi đường đi”; phép gộp phải đúng.
- **Điều kiện biên nói điều gì về chương trình?** Chỉ có định nghĩa trong thân hàm, tham số đã khởi tạo, tham số có thể `null`, hay kết quả tại Exit?
- **Khởi tạo solver có nằm về đúng phía của lattice không?** May/hợp và must/giao cần nghiệm phù hợp; đừng sao chép `\varnothing` cho mọi bài toán.
- **Vòng lặp có được giải tới điểm bất động không?** Có cạnh quay lại, thứ tự cập nhật hoặc widening ảnh hưởng độ chính xác không?
- **Các đường đi có được mô hình đầy đủ?** Đường bình thường, `return`, `throw`, alias, heap và tóm tắt liên thủ tục có thể ảnh hưởng thuộc tính.
- **Kết quả có thể kiểm chứng bằng đường đi cụ thể không?** Dùng ví dụ hoặc kiểm thử để phân biệt cảnh báo đúng, nguy cơ cần xác minh và false positive.

**Ghi nhớ:** **điều kiện biên** phát biểu tri thức được phép giả định ở ranh giới phân tích; **trạng thái khởi tạo** là điểm mà solver bắt đầu lặp; **điểm bất động** là kết quả không còn thay đổi dưới các phương trình. Cần chọn cả ba phù hợp **miền, chiều phân tích, may/must và ngữ nghĩa Java**, vì một khởi tạo sai có thể làm công cụ báo lỗi không có thật hoặc bỏ sót đường đi nguy hiểm.
