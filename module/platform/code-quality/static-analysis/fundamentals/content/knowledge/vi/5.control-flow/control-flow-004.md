# Biểu diễn vòng lặp, cạnh quay lại, break và continue

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java để phát hiện lỗi, nguy cơ bảo mật và vấn đề chất lượng mã. Một phần cốt lõi của công việc đó là hiểu **đồ thị luồng điều khiển** (*control-flow graph*, CFG): công cụ cần biết sau một câu lệnh, chương trình **có thể chuyển sang câu lệnh nào**.

Vòng lặp làm CFG xuất hiện **chu trình**; `break` và `continue` tạo những lối chuyển điều khiển khác với đường đi tuần tự. Nếu dựng sai các cạnh này, công cụ có thể kết luận sai về khả năng đến được một dòng lệnh, giá trị biến tại một điểm, đường đóng tài nguyên hoặc tình trạng dữ liệu chưa được kiểm tra.

Bài học thuộc chương **Luồng điều khiển** này tập trung vào cách biểu diễn `while`, `do-while`, `for`, `for-each`, **cạnh quay lại** (*back edge*), `break`, `continue` và tác động của chúng tới phân tích Java.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chỉ ra các **basic block**, đỉnh kiểm tra điều kiện, cạnh vào/ra vòng lặp và cạnh quay lại của một CFG.
2. Vẽ CFG đúng cho bốn dạng vòng lặp phổ biến của Java.
3. Xác định chính xác đích của `break`, `continue`, bao gồm trường hợp có **nhãn** và nhiều vòng lặp lồng nhau.
4. Phân biệt **cạnh tạo chu trình**, **back edge theo quan hệ thống trị** và **đường thực thi thực sự khả thi**.
5. Giải thích vì sao phân tích luồng dữ liệu phải lặp tới điểm cố định, cách vòng lặp ảnh hưởng cảnh báo và cách kiểm chứng một kết quả từ IDE/build/CI.

## 2. Các thành phần của CFG có vòng lặp

Một CFG là đồ thị có hướng `G = (V, E)`: mỗi đỉnh thường là một lệnh hoặc một **basic block** (khối lệnh được thực hiện liên tiếp trong mô hình), mỗi cạnh biểu diễn khả năng **chuyển quyền điều khiển** từ đỉnh này sang đỉnh khác.

Một vòng lặp có điều kiện thường chứa:

| Thành phần | Vai trò |
| --- | --- |
| **Entry / preheader** | Đường tới vòng lặp, đôi khi chứa lệnh khởi tạo |
| **Header (H)** | Điểm vào của vòng lặp, thường kiểm tra điều kiện hoặc có nhiệm vụ tập hợp luồng đi vào |
| **Body (B)** | Những khối chạy trong một lượt lặp |
| **Latch (L)** | Khối cuối trên đường quay lại header; một vòng lặp có thể có nhiều latch |
| **Back edge** | Cạnh trở về header theo tiêu chí phân tích đồ thị cụ thể |
| **Exit / follow block (X)** | Nơi điều khiển đi tới khi kết thúc vòng lặp bình thường hoặc qua `break` |

**Không phải vòng lặp nào cũng có một khối duy nhất cho từng vai trò.** Compiler, IR và độ chi tiết của CFG quyết định cách chia block. Ví dụ, điều kiện và phép cập nhật có thể được đặt ở các block riêng; nhiều nhánh `continue` có thể quay về các điểm khác nhau trước header.

Hãy hình dung khung đơn giản của `while`:

```mermaid
flowchart TD
    E["Entry"] --> H{"H: điều kiện?"}
    H -->|true| B["B: thân vòng lặp"]
    B -->|"quay lại"| H
    H -->|false| X["X: sau vòng lặp"]
```

Vì tồn tại đường `H → B → H`, CFG có **chu trình**. Việc biểu diễn chu trình là cần thiết: cùng một câu lệnh có thể được thực hiện 0, 1 hoặc nhiều lần khi chương trình chạy.

## 3. Ví dụ Java xuyên suốt: for, break và continue

Xét phương thức cộng các **giá trị dương lẻ** cho đến khi gặp phần tử âm:

```java
static int sumOddUntilNegative(int[] values) {
    int sum = 0;

    for (int i = 0; i < values.length; i++) {
        int value = values[i];

        if (value < 0) {
            break;
        }
        if (value % 2 == 0) {
            continue;
        }

        sum += value;
    }

    return sum;
}
```

Giả sử `values` khác `null`. Ý nghĩa các nhánh:

- Phần tử âm: **`break`** kết thúc vòng lặp; những phần tử phía sau không được xét.
- Phần tử chẵn không âm: **`continue`** bỏ qua phép cộng của lượt hiện tại, rồi thực hiện bước `i++` trước khi kiểm tra điều kiện vòng lặp lần tiếp theo.
- Phần tử lẻ dương: cộng vào `sum`, thực hiện `i++`, rồi kiểm tra điều kiện.
- `i >= values.length`: điều kiện của `for` sai, thoát vòng lặp bình thường.

### 3.1. CFG rút gọn của ví dụ

```mermaid
flowchart TD
    E["E: sum = 0; i = 0"] --> H{"H: i < values.length?"}
    H -->|false| X["X: return sum"]
    H -->|true| R["R: value = values[i]"]
    R --> N{"N: value < 0?"}
    N -->|"true: break"| X
    N -->|false| C{"C: value % 2 == 0?"}
    C -->|"true: continue"| U["U: i++"]
    C -->|false| A["A: sum += value"]
    A --> U
    U -->|"back edge"| H
```

Ở đây, các khối `E`, `H`, `R`, `N`, `C`, `U`, `A`, `X` là **nhãn minh họa**, không phải tên block cố định mà mọi trình phân tích đều sử dụng.

Điểm quan trọng nhất của sơ đồ:

1. Cạnh `N → X` biểu diễn **`break`**, không đi qua `U`, vì vậy không thực hiện `i++` của `for` khi đã quyết định `break`.
2. Cạnh `C → U` biểu diễn **`continue`**; nó bỏ qua `A` nhưng **không bỏ qua `i++`**.
3. Cạnh `U → H` là cạnh quay lại điển hình, khép kín chu trình của vòng lặp.
4. Cạnh `H → X` là đường **thoát bình thường** khi điều kiện sai.

### 3.2. Đối chiếu với vết thực thi

Với `values = {4, 3, 2, -1, 7}`:

| `i` | `value` | Nhánh thực hiện | `sum` sau lượt | Bước tiếp theo |
| ---: | ---: | --- | ---: | --- |
| 0 | 4 | `continue` vì chẵn | 0 | `i++`, kiểm tra `H` |
| 1 | 3 | Cộng `3` | 3 | `i++`, kiểm tra `H` |
| 2 | 2 | `continue` vì chẵn | 3 | `i++`, kiểm tra `H` |
| 3 | -1 | `break` | 3 | Đi thẳng tới `return sum` |
| 4 | 7 | Không chạy tới | — | — |

Kết quả trả về là **3**. Một CFG được xây chính xác phải cho phép đường đi tương ứng; nó có thể chứa **thêm những đường khác** cho các mảng đầu vào khác.

## 4. Biểu diễn từng dạng vòng lặp Java

### 4.1. `while`: kiểm tra trước, thân có thể chạy 0 lần

```java
int i = 0;
while (i < limit) {
    process(i);
    i++;
}
```

Đường đi bình thường:

```text
Entry → i = 0 → H: i < limit?
                ├─ false → Exit
                └─ true  → Body: process(i); i++
                                      │
                                      └────→ H
```

Trong sơ đồ chữ, đường quay lại thực tế là từ `i++` về **H**. Nếu `limit <= 0`, thân không chạy lần nào. Nếu thân có `continue`, đích của nó là **điểm kiểm tra điều kiện H** (trừ các bước dọn dẹp bắt buộc do `finally`).

### 4.2. `do-while`: thân chạy trước khi kiểm tra

```java
int attempts = 0;
do {
    attempts++;
} while (attempts < 3);
```

```mermaid
flowchart TD
    E["Entry"] --> B["B: attempts++"]
    B --> H{"H: attempts < 3?"}
    H -->|true| B
    H -->|false| X["Exit"]
```

Khi điều khiển thực sự vào vòng lặp, **thân được thực hiện ít nhất một lượt**, trừ khi xảy ra lệnh chuyển điều khiển đột ngột ngay trong thân khiến nó không tới điều kiện. `continue` trong `do-while` chuyển đến **điểm kiểm tra điều kiện ở cuối**, chứ không trực tiếp quay lên đầu thân.

### 4.3. `for`: có bước cập nhật riêng

```java
for (int i = 0; i < limit; i++) {
    process(i);
}
```

Đường bình thường là:

```text
Khởi tạo → H: điều kiện?
              ├─ false → Exit
              └─ true  → Body → Update → H
```

**Đích của `continue` là phần `Update`** (nếu có), rồi tới phép kiểm tra điều kiện. Đây là điểm dễ nhầm nhất khi chuyển một `for` thành `while`.

Một `for (;;)` có thể thiếu cả khởi tạo, điều kiện và cập nhật. Khi không có điều kiện, mô hình luồng bình thường của vòng lặp không có cạnh `false` để thoát; chỉ `break`, `return`, `throw` hay tác động tương tự mới có thể đưa điều khiển ra ngoài (nếu tồn tại).

### 4.4. Enhanced `for` / `for-each`

```java
for (String name : names) {
    if (name.isBlank()) {
        continue;
    }
    consume(name);
}
```

Về mặt luồng điều khiển, có một bước **kiểm tra còn phần tử**, một bước **lấy phần tử** và thân. Với `Iterable`, compiler có thể dùng `Iterator.hasNext()` và `Iterator.next()`; với mảng, có thể dùng chỉ số. `continue` chuyển sang quá trình lấy lượt tiếp theo. Kiểu `names` và cách biên dịch ảnh hưởng chi tiết bytecode; nếu `names == null`, ví dụ có thể ném `NullPointerException` trước khi duyệt.

### 4.5. Bảng đích chuyển điều khiển

| Dạng vòng lặp | Khi bắt đầu | `continue` tới đâu? | `break` tới đâu? |
| --- | --- | --- | --- |
| `while (condition)` | Kiểm tra `condition` | Kiểm tra `condition` | Sau vòng lặp |
| `do { ... } while (condition)` | Thực hiện thân | Kiểm tra `condition` ở cuối | Sau vòng lặp |
| `for (init; condition; update)` | `init`, rồi `condition` | `update`, rồi `condition` | Sau vòng lặp, bỏ qua `update` |
| `for (T x : iterable)` | Chuẩn bị đối tượng duyệt | Chuẩn bị/kiểm tra phần tử kế | Sau vòng lặp |

Bảng mô tả **chuyển điều khiển bình thường**. Khi có `try`/`finally` hoặc ngoại lệ, CFG đầy đủ cần thêm những bước tương ứng.

## 5. Cạnh quay lại (back edge) và vòng lặp tự nhiên

Trong phân tích CFG, **không nên định nghĩa back edge chỉ là “mũi tên vẽ hướng lên trên màn hình”**. Vị trí hình học của node không có ý nghĩa ngữ nghĩa.

### 5.1. Quan hệ thống trị (dominator)

Trong CFG có entry, đỉnh `D` **thống trị** (*dominates*) đỉnh `N` khi **mọi đường đi từ entry đến N đều đi qua D**. Mỗi đỉnh đạt tới được tự thống trị chính nó.

Trong một CFG có cấu trúc vòng lặp thông thường, cạnh `L → H` được gọi là **back edge theo tiêu chí dominator** khi:

- `H` là đích của cạnh.
- `H` thống trị `L`.

Với CFG ví dụ `sumOddUntilNegative`, `H` thống trị `U`: để tới `U`, mọi đường đi từ entry đều phải đi qua `H`. Do đó, `U → H` là back edge.

**Chú ý về thuật ngữ:** Trong duyệt DFS cũng có loại cạnh gọi là *back edge* theo quan hệ tổ tiên trên cây DFS. Hai cách định nghĩa dùng cho những mục đích khác nhau; khi nghiên cứu thuật toán nhận diện vòng lặp tự nhiên, cần xác định rõ đang dùng tiêu chí **dominator**.

### 5.2. Vòng lặp tự nhiên (natural loop)

Với back edge `L → H`, **natural loop** tương ứng gồm:

1. `H` và `L`.
2. Các đỉnh có thể đi ngược từ `L` qua quan hệ tiền nhiệm **mà không đi xuyên qua H**.

Có thể dùng cách thu thập đơn giản:

```text
loop = {H, L}
worklist = [L]
while worklist chưa rỗng:
    n = lấy một đỉnh khỏi worklist
    với mỗi tiền nhiệm p của n:
        nếu p chưa thuộc loop:
            thêm p vào loop
            nếu p != H: thêm p vào worklist
```

Trong CFG ví dụ, vòng lặp chứa `H`, `R`, `N`, `C`, `A`, `U` (với các cạnh và cách chia block đang dùng). `E` là phần khởi tạo trước vòng lặp; `X` là nơi thoát, không thuộc natural loop này.

### 5.3. Back edge không phải mọi cạnh có liên quan tới vòng lặp

- Cạnh `H → R` đi **vào thân** khi điều kiện đúng.
- Cạnh `C → U` do `continue` đi tới bước cập nhật; nó thuộc đường của vòng lặp nhưng **không phải** back edge `U → H`.
- Cạnh `N → X` do `break` rời vòng lặp.
- Cạnh `U → H` đóng chu trình và là back edge theo tiêu chí dominator.

Một vòng lặp có thể có nhiều back edge; những CFG không quy giản (*irreducible*) hoặc mã bytecode phức tạp có thể không phân rã hoàn toàn thành những natural loop đơn giản. Với mã nguồn Java có cấu trúc thông thường, khái niệm header/dominator vẫn rất hữu ích.

## 6. `break`: thoát khỏi cấu trúc đang bao

Một `break` **không có nhãn** bên trong vòng lặp kết thúc **vòng lặp gần nhất bao nó**, sau đó tiếp tục tại câu lệnh phía sau vòng lặp. Khi nằm trong `switch`, `break` không nhãn kết thúc `switch` gần nhất phù hợp; không phải lúc nào cũng thoát khỏi vòng lặp bao bên ngoài.

### 6.1. Hai vòng lặp lồng nhau

```java
static int firstRowContainingZero(int[][] grid) {
    int foundRow = -1;

    outer:
    for (int row = 0; row < grid.length; row++) {
        for (int col = 0; col < grid[row].length; col++) {
            if (grid[row][col] == 0) {
                foundRow = row;
                break outer;
            }
        }
    }

    return foundRow;
}
```

Giả sử `grid` và các hàng dùng tới không phải `null`. Khi gặp `0`, **`break outer`** rời **cả hai vòng lặp** vì nhãn `outer` gắn với vòng lặp ngoài. Nếu đổi thành `break;`, chỉ vòng lặp `col` kết thúc; vòng `row` vẫn có thể tiếp tục ở hàng kế.

CFG có nhãn phải biểu diễn cạnh từ khối chứa `break outer` tới **khối sau vòng lặp ngoài**, không đưa về lệnh cập nhật của `row` hoặc `col`. Nếu có các khối `finally` cần thực thi khi đi ra, chúng nằm trên đường chuyển điều khiển này.

### 6.2. `break` trong `switch` khác `break` trong vòng lặp

```java
for (int code : codes) {
    switch (code) {
        case 0:
            break; // Chỉ kết thúc switch này.
        default:
            handle(code);
    }
    afterSwitch();
}
```

Khi `code == 0`, `afterSwitch()` **vẫn chạy**. Nếu vẽ một cạnh `break` từ `case 0` ra khỏi toàn bộ vòng `for`, CFG sẽ sai. Mẫu ví dụ sử dụng `switch` kiểu statement truyền thống; các cú pháp switch expression có ngữ nghĩa kết quả riêng.

## 7. `continue`: kết thúc lượt hiện tại và chuyển tới lượt kế

`continue` **không kết thúc vòng lặp**. Nó bỏ qua phần còn lại của thân trong lượt hiện tại và chuyển tới bước tiếp theo tương ứng với loại vòng lặp.

### 7.1. Vì sao `continue` trong `for` vẫn thực hiện cập nhật?

Xét:

```java
for (int i = 0; i < 5; i++) {
    if (i == 2) {
        continue;
    }
    System.out.println(i);
}
```

Kết quả in: `0`, `1`, `3`, `4`. Tại `i == 2`, cạnh `continue` đi tới **`i++`**, rồi về điều kiện `i < 5`. Không bị kẹt ở `i == 2`.

### 7.2. Lỗi khi đổi `for` thành `while`

Đoạn `while` sau có thể bị lặp vô hạn:

```java
int i = 0;
while (i < values.length) {
    if (values[i] == 0) {
        continue; // i không đổi.
    }
    i++;
}
```

Nếu `values[0] == 0`, nhánh `continue` quay tới điều kiện, `i` vẫn bằng 0 và điều kiện vẫn đúng. Đó là một chu trình **không có tiến triển của biến điều khiển**.

Một cách sửa là cập nhật chỉ số **trước** khi có thể `continue`:

```java
int i = 0;
int sum = 0;
while (i < values.length) {
    int value = values[i++];
    if (value == 0) {
        continue;
    }
    sum += value;
}
```

Ví dụ giả định `values` là mảng hợp lệ; kết quả có thể tràn `int` nếu dữ liệu lớn. Về CFG, phép tăng `i` trong `values[i++]` nằm **trước nhánh `continue`**, vì vậy mọi lượt đã lấy phần tử đều tiến chỉ số.

Không thể luôn kết luận vòng lặp sẽ kết thúc chỉ nhờ thấy `i++`; cần xét điều kiện, overflow, giá trị được các luồng khác thay đổi và tác dụng phụ của lời gọi.

### 7.3. `continue` có nhãn trong vòng lặp lồng nhau

```java
outer:
for (int row = 0; row < grid.length; row++) {
    for (int col = 0; col < grid[row].length; col++) {
        if (grid[row][col] < 0) {
            continue outer;
        }
        total += grid[row][col];
    }
}
```

`continue outer` kết thúc lượt `row` hiện tại, **bỏ qua phần còn lại của vòng lặp `col`** và chuyển đến bước cập nhật `row++` của vòng ngoài. Nó **không** chỉ bắt đầu lượt `col` kế tiếp.

Trong Java, đích của `continue` có nhãn phải là một **câu lệnh vòng lặp** được gắn nhãn; `continue` không thể dùng để chuyển tới một block thông thường không phải vòng lặp.

## 8. Ngoại lệ, finally và các lối thoát khác

CFG đơn giản chỉ thể hiện cạnh `true`/`false` và chuyển điều khiển bình thường. Java còn có **luồng thoát đột ngột** (*abrupt completion*) qua `break`, `continue`, `return` và `throw`.

Khi `break` hoặc `continue` chuyển ra khỏi phần `try` có `finally`, Java thực hiện những khối `finally` cần thiết **trước khi hoàn tất chuyển điều khiển**:

```java
int count = 0;

for (int i = 0; i < 3; i++) {
    try {
        if (i == 1) {
            continue;
        }
        count++;
    } finally {
        System.out.println("cleanup: " + i);
    }
}
```

Với đường thực thi bình thường, `cleanup: 0`, `cleanup: 1`, `cleanup: 2` đều được in, và `count == 2`. `continue` ở `i == 1` **không bỏ qua `finally`**. Sau `finally`, bước `i++` của `for` mới diễn ra.

Nếu chính `finally` ném ngoại lệ hoặc kết thúc đột ngột, đường `break`/`continue` đang chờ có thể bị thay thế bởi sự kết thúc đó. Quy tắc tương tự áp dụng cho việc giải phóng tài nguyên trong `try-with-resources`: hành động đóng tài nguyên khi rời phạm vi cần được phản ánh trong mô hình.

Trong CFG chi tiết, các công cụ có thể tạo:

- Cạnh **normal** cho điều kiện, cập nhật, `break` và `continue`.
- Cạnh **exceptional** từ lệnh có thể ném ngoại lệ tới handler hoặc đường thoát bất thường.
- Những block hoặc cạnh đại diện cho `finally`/cleanup.

Thiếu cạnh ngoại lệ có thể làm sai kết luận kiểu “tài nguyên luôn được đóng” hoặc “lệnh này chắc chắn được thực hiện”.

## 9. Vòng lặp làm phân tích luồng dữ liệu phức tạp thế nào?

Phân tích tĩnh thường phải tính xem trạng thái nào **có thể** hoặc **bắt buộc** đúng ở từng điểm CFG. Vòng lặp tạo chu trình, vì vậy kết quả ở header phụ thuộc cả:

1. **Trạng thái từ trước vòng lặp đi vào**.
2. **Trạng thái của các lượt lặp trước quay về** qua back edge.

Với một bài toán phân tích tiến (*forward analysis*) đơn giản:

```text
IN[H] = JOIN(OUT[preheader], OUT[các cạnh quay về H])
OUT[B] = transfer_B(IN[B])
```

`JOIN` tùy loại bài toán: có thể là phép hợp cho thông tin “có thể xảy ra”, hoặc phép giao cho thông tin “đúng trên mọi đường”. Thuật toán **worklist** thăm lại các block chịu ảnh hưởng cho đến khi trạng thái không đổi (*fixed point*).

### 9.1. Ví dụ: giá trị có thể đạt tới sau nhiều lượt

```java
int counter = 0;
while (counter < limit) {
    counter++;
}
use(counter);
```

Tại header, `counter` có thể bằng `0` ở lượt đầu hoặc bằng giá trị đã được tăng ở những lượt trước. Không thể phân tích header như thể chỉ được chạy đúng một lần. Một phân tích khoảng giá trị (*interval analysis*) có thể cố gắng suy ra cận của `counter`; miền trừu tượng không hữu hạn có thể cần kỹ thuật như **widening** để bảo đảm hội tụ.

Một công cụ muốn chứng minh **luôn kết thúc** phải kiểm tra thêm điều kiện tiến triển, miền số, tác dụng phụ và giới hạn của phép tính; có back edge tự nó không chứng minh chương trình chạy vô hạn.

### 9.2. Vòng lặp có thể chạy 0 lượt

Với `while` hoặc `for` kiểm tra điều kiện trước, trạng thái ở sau vòng lặp phải xét đường **không chạy thân lần nào**. Ví dụ:

```java
int result = -1;
for (int value : values) {
    result = value;
    break;
}
System.out.println(result);
```

Nếu mảng rỗng, `result` vẫn bằng `-1`. Nếu không rỗng, `result` là phần tử đầu. Một phân tích đúng phải giữ cả hai khả năng, trừ khi có tiền điều kiện chứng minh mảng luôn có phần tử.

### 9.3. Ảnh hưởng của break và continue tới kết quả phân tích

| Hiện tượng | Hệ quả với CFG/data-flow | Ví dụ loại cảnh báo |
| --- | --- | --- |
| `break` đi thẳng ra ngoài | Có thêm đường tới khối sau vòng lặp, có thể bỏ qua cập nhật | Biến/tài nguyên có trạng thái chưa mong đợi sau vòng lặp |
| `continue` bỏ qua phần còn lại thân | Một phép gán hoặc kiểm tra có thể không chạy | Giá trị chưa được chuẩn hóa hoặc kiểm tra trên mọi đường |
| `continue` trong `for` đi qua `update` | Bước tiến vòng lặp vẫn thực thi | Loại bỏ cảnh báo sai về không tăng biến đếm |
| `continue` trong `while` bỏ qua phép tăng viết cuối thân | Có chu trình không làm thay đổi điều kiện | Nguy cơ vòng lặp không tiến triển |
| Nhánh ngoại lệ trong thân | Có thể thoát trước khi đến `update` hoặc `return` bình thường | Không đóng tài nguyên, đường `finally`, exception handling |
| Nhiều back edge/latch | Nhiều trạng thái quay về header cần hợp nhất | Nullness, reaching definitions, taint và interval |

Các công cụ thực tế có thể sử dụng AST, bytecode và một biểu diễn trung gian (IR) khác nhau; không phải mọi rule đều phân tích đầy đủ đường đi và trạng thái heap.

## 10. Cách dựng CFG chính xác từng bước

Khi gặp mã có vòng lặp, hãy dựng CFG theo trình tự:

1. **Xác định entry và các điểm kết thúc.** Ghi cả `return` và `throw` khi cần.
2. **Chia basic block.** Bắt đầu block mới ở điều kiện nhánh, đích nhảy hoặc điểm sau lệnh có thể làm thay đổi luồng điều khiển.
3. **Tách ba phần của `for`.** Phân biệt `init`, `condition`, `update`; đừng nối `continue` trực tiếp tới `condition` khi `update` tồn tại.
4. **Thêm cạnh nhánh.** Với `if`, `switch`, vòng lặp và các điểm kết hợp.
5. **Giải quyết `break` và `continue` theo cấu trúc đích.** Kiểm tra vòng lặp gần nhất và nhãn; phân biệt `switch`.
6. **Bổ sung đường ngoại lệ/`finally`** nếu đang phân tích tài nguyên, lỗi hoặc bảo mật cần xét các lối thoát bất thường.
7. **Tìm dominator và back edge.** Xác định header, latch và natural loop khi cần phân tích cấu trúc vòng lặp.
8. **Kiểm thử sơ đồ bằng vài vết thực thi.** Dùng đầu vào cho trường hợp 0 lượt, nhiều lượt, `break` sớm, `continue`, và vòng lặp lồng nhau.

Một điểm kiểm tra rất hữu ích: **mỗi câu lệnh `break`/`continue` phải có đích xác định đúng theo Java**, kể cả khi đích thực tế đi qua một phần dọn dẹp trước khi tới block cuối.

## 11. Đọc kết quả của công cụ phân tích Java

Trong IDE, build hoặc CI, cảnh báo như “potential infinite loop”, “resource may not be closed”, “unreachable statement” hay “possible null dereference” có thể phụ thuộc cách công cụ dựng CFG và hợp nhất trạng thái tại header.

Khi kiểm tra một cảnh báo có liên quan tới vòng lặp:

- **Xem đường trong CFG:** Có cạnh cập nhật từ `continue` không? `break` có trỏ đúng ra ngoài? Các nhánh sau `switch` được nối đúng chưa?
- **Xem nguồn và miền giá trị:** Điều kiện thoát phụ thuộc biến nào? Biến có thể thay đổi qua lời gọi, alias, shared state hoặc callback không?
- **Xem vùng quét và ngữ nghĩa:** Rule đang phân tích nguồn hay bytecode? Đã có classpath, mô hình thư viện, `finally` và luồng ngoại lệ phù hợp chưa?
- **Phân biệt loại kết luận:** Một chu trình trên CFG là điều kiện cần để mô hình hóa một vòng lặp bình thường; nó **không đủ** để khẳng định chương trình sẽ lặp vô hạn.
- **Xác minh bằng test khi thích hợp:** Bao gồm đầu vào biên, mảng rỗng, `break` sớm và đường `continue`; profiler hoặc quan sát runtime có thể bổ sung bằng chứng về hiệu năng.

**False positive** có thể xuất hiện khi analyzer không biết điều kiện nào đảm bảo vòng lặp kết thúc hoặc ghép những đường không khả thi. **False negative** có thể xuất hiện khi thiếu mô hình lời gọi động, cạnh ngoại lệ, hoặc bỏ qua module. Một báo cáo **0 cảnh báo** không tự chứng minh mọi đường đã được kiểm tra.

## 12. Bài tập tự kiểm tra

Xét:

```java
static int countBeforeNegative(int[] values) {
    int count = 0;

    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            break;
        }
        if (values[i] == 0) {
            continue;
        }
        count++;
    }
    return count;
}
```

Giả sử `values` không phải `null`.

**Câu hỏi:**

1. Hãy đặt nhãn `H`, `B`, `U`, `X` cho điểm kiểm tra `i < values.length`, thân vòng lặp, `i++`, và `return count`.
2. Vẽ cạnh từ `break` và từ `continue`. Cạnh nào là back edge nếu dùng tiêu chí dominator?
3. Với `values = {0, 2, -1, 5}`, kết quả là bao nhiêu? Giá trị `5` có được xử lý không?
4. Với `values = {}`, thân vòng lặp có chạy không?
5. Nếu chuyển mã sang `while` và đặt `i++` cuối thân, việc giữ nguyên `continue` gây ra nguy cơ gì?
6. Nếu có `try`/`finally` bao quanh phần kiểm tra `values[i]`, việc `continue` có bỏ qua `finally` không?

**Đáp án và giải thích:**

1. `H` kiểm tra điều kiện; `B` chứa hai nhánh điều kiện và `count++`; `U` là `i++`; `X` là câu lệnh trả về sau vòng lặp.
2. `break → X`; `continue → U`; `U → H` là back edge trong CFG rút gọn vì `H` thống trị `U`.
3. Kết quả **1**: `0` bị bỏ qua, `2` làm tăng `count` lên 1, `-1` gây `break`; `5` không được xử lý.
4. Không; điều kiện `i < 0` sai ngay lần kiểm tra đầu.
5. Nếu `continue` đi trước `i++`, chỉ số có thể đứng yên trên phần tử `0`, gây vòng lặp không tiến triển.
6. Không. Khi điều khiển chuyển ra khỏi phần `try`, khối `finally` có liên quan được thực hiện trước khi tiếp tục chuyển điều khiển; nếu `finally` kết thúc đột ngột thì đường đi có thể thay đổi.

### Bài tập mở rộng: vòng lặp lồng nhau

Với đoạn:

```java
outer:
for (int r = 0; r < grid.length; r++) {
    for (int c = 0; c < grid[r].length; c++) {
        if (grid[r][c] < 0) {
            continue outer;
        }
        if (grid[r][c] == 0) {
            break;
        }
        use(grid[r][c]);
    }
}
```

Hãy mô tả đích của hai lệnh nhảy:

- `continue outer` đi tới **bước cập nhật `r++`** của vòng ngoài, bỏ toàn bộ phần còn lại của hàng hiện tại.
- `break` không nhãn chỉ thoát vòng `c`, rồi đi tới **bước cập nhật `r++`** của vòng ngoài.

Tuy đôi khi hai đường đều tới `r++`, **ý nghĩa khác nhau**: `continue outer` nhắm trực tiếp vòng ngoài, còn `break` kết thúc vòng trong. Nếu có mã ở sau vòng `c` nhưng vẫn nằm trong thân vòng `r`, `break` sẽ đi qua mã đó còn `continue outer` sẽ bỏ qua. Nếu có `finally`, cũng phải tính các đường dọn dẹp trước khi chuyển tới đích.

## 13. Ghi nhớ

- Vòng lặp được biểu diễn bằng **header, thân, cạnh quay lại và một hoặc nhiều đường thoát**; thân `while`/`for` có thể không chạy lượt nào.
- Trong **`for`**, `continue` đi qua **bước cập nhật**; trong **`while`**, nó quay về **kiểm tra điều kiện**; trong **`do-while`**, nó đi tới **điều kiện cuối vòng**.
- **`break`** kết thúc vòng lặp hoặc cấu trúc `switch` gần nhất phù hợp; **nhãn** có thể thay đổi đích chuyển điều khiển ở vòng lặp lồng nhau.
- **Back edge** thường được xác định bằng quan hệ **dominator**, không phải vị trí nét vẽ. Cạnh `break` và `continue` không tự động là back edge.
- Luồng dữ liệu qua vòng lặp cần xét **0 hoặc nhiều lượt**, trạng thái quay lại header, ngoại lệ và `finally`; các thuật toán thường tính đến **điểm cố định**.
- Đọc cảnh báo Java về vòng lặp phải kiểm tra đích nhảy, điều kiện thoát, phạm vi phân tích và dữ liệu thực tế trước khi kết luận có lỗi hay không.
