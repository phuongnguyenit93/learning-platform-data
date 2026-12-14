# Khối cơ bản và chuỗi lệnh không phân nhánh

## Mục tiêu học tập

Trong phân tích tĩnh Java, muốn hiểu một cảnh báo về nhánh chương trình, giá trị có thể bằng `null` hoặc dữ liệu đi tới lệnh SQL, trước hết cần biết chương trình **có thể đi theo những đường nào**. Đồ thị luồng điều khiển (*control-flow graph*, CFG) mô tả những đường đi đó. **Khối cơ bản** (*basic block*) là đơn vị cấu thành quan trọng của CFG.

Sau bài này, bạn có thể:

- Định nghĩa chính xác **chuỗi lệnh không phân nhánh** và **khối cơ bản**, kể cả trường hợp khối kết thúc bằng một lệnh rẽ nhánh.
- Xác định **lệnh đầu khối** (*leader*), chia một đoạn mã trung gian thành các khối cơ bản và nối chúng bằng các cạnh CFG.
- Giải thích các loại luồng đi tới: tuần tự, rẽ nhánh có điều kiện, nhảy không điều kiện, vòng lặp, `return` và ngoại lệ.
- Liên hệ khối cơ bản trong mã Java với lệnh bytecode; hiểu vì sao một biểu thức nguồn có thể tạo nhiều khối.
- Dùng CFG và luồng dữ liệu để giải thích cảnh báo phân tích tĩnh, đồng thời nhận biết giới hạn của mô hình và khả năng *false positive*.

Chủ đề thuộc phần **Luồng điều khiển** trong học phần phân tích tĩnh mã nguồn và bytecode Java. Các ví dụ minh họa bằng lệnh giả lập kiểu ba địa chỉ để tập trung vào cấu trúc luồng điều khiển, sau đó đối chiếu với bytecode của JVM.

## 1. Chuỗi lệnh không phân nhánh là gì?

**Chuỗi lệnh không phân nhánh** (*straight-line sequence*) là các thao tác thực hiện theo thứ tự từ trên xuống dưới trên một đường thực thi thông thường, không có điểm chọn đường đi ở giữa chuỗi.

Ví dụ:

```java
int base = 100;
int tax = base / 10;
int total = base + tax;
System.out.println(total);
```

Trong một mô hình chỉ xét **luồng điều khiển bình thường**, các phép gán và phép cộng/chia trên có thể được đặt trong một khối, với điều kiện mô hình không coi lời gọi `println` hay khả năng phát sinh ngoại lệ là điểm cắt riêng.

Nhưng xét đoạn mã:

```java
int fee = 0;
if (subtotal < 100) {
    fee = 15;
}
return fee;
```

Lệnh `fee = 15` **không phải luôn được thực thi** sau `fee = 0`: điều kiện `subtotal < 100` quyết định có đi vào nhánh này hay không. Vì vậy, khi dựng CFG, không thể đặt toàn bộ các lệnh vào một khối cơ bản duy nhất.

Điều quan trọng là một khối có thể chứa nhiều lệnh liên tiếp nhưng **không chứa một điểm rẽ nhánh ở giữa**. Nếu có rẽ nhánh, nó nằm tại cuối khối.

## 2. Khối cơ bản: một điểm vào, một điểm kết thúc

**Khối cơ bản (basic block)** là một dãy lệnh liên tiếp **lớn nhất** trong biểu diễn được xét sao cho:

1. Luồng điều khiển bình thường **chỉ có thể đi vào ở lệnh đầu tiên**; không có cạnh nhảy trực tiếp vào giữa khối.
2. Nếu bắt đầu thực hiện khối và không có sự chuyển điều khiển bất thường, các lệnh của khối được thực hiện theo thứ tự; **không có nhánh làm rời khối trước lệnh cuối**.
3. Khối là **tối đại** (*maximal*) theo hai ràng buộc trên: không thể nối thêm lệnh liền kề mà vẫn giữ các điều kiện.

Cách diễn đạt “một điểm vào, một điểm ra” dễ gây nhầm. **Một điểm ra** có nghĩa là *vị trí kết thúc khối nằm ở cuối*, không có nghĩa khối chỉ có một **cạnh đi ra**. Nếu lệnh cuối là `if`, khối có thể có **hai cạnh kế tiếp** (nhánh đúng và nhánh sai). Với `switch`, một khối có thể có nhiều cạnh đi ra.

| Tình huống | Khối có thể có bao nhiêu cạnh đi ra bình thường? | Ghi chú |
| --- | --- | --- |
| Kết thúc bằng phép gán/lệnh thường, còn lệnh tiếp theo | 1 | **Fall-through** sang khối kế tiếp |
| Kết thúc bằng nhánh điều kiện `if` | Tối đa 2 | Nhánh đúng/sai; có thể cùng dẫn tới một đích trong một số biểu diễn |
| Kết thúc bằng `goto` | 1 | Chỉ đi tới đích nhảy |
| Kết thúc bằng `switch` | Có thể nhiều | Tùy các giá trị nhánh; nhiều nhánh có thể cùng đích |
| Kết thúc bằng `return` | 0 | Ra khỏi phương thức theo luồng bình thường |
| Kết thúc bằng `throw` | 0 trong CFG chỉ xét luồng bình thường | CFG có xét ngoại lệ có thể có cạnh tới handler hoặc nút thoát ngoại lệ |

**Khối cơ bản phụ thuộc vào biểu diễn và mức chi tiết của CFG.** Nếu CFG mô hình hóa cạnh ngoại lệ từ một lệnh có thể ném exception, bộ dựng có thể tách khối ngay tại lệnh đó, dù mã nguồn không có `if` hay `goto`.

### 2.1. Khối cơ bản khác khối ngoặc nhọn `{ ... }`

Trong Java, cặp ngoặc nhọn tạo **block ở cấp cú pháp**, dùng để nhóm câu lệnh và xác định phạm vi biến. Nó không tự động tương ứng với một basic block trong CFG.

```java
{
    int x = 1;
    if (enabled) {
        x = 2;
    }
    use(x);
}
```

Toàn bộ phần mã nằm trong một cặp ngoặc bên ngoài, nhưng có rẽ nhánh tại `if`. Ngược lại, một basic block ở cấp bytecode có thể chứa những lệnh xuất phát từ nhiều câu lệnh Java khác nhau. Không nên dựa vào thụt lề hoặc ngoặc nhọn để chia CFG.

## 3. Quy tắc xác định lệnh đầu khối (*leader*)

Để chia một danh sách lệnh thành basic block, ta có thể dùng thuật toán kinh điển trên **biểu diễn trung gian tuần tự** (ví dụ mã ba địa chỉ):

1. **Lệnh đầu tiên** của đoạn/method được phân tích là một leader.
2. **Lệnh đích** của bất kỳ lệnh nhảy có điều kiện hay không điều kiện nào là leader.
3. **Lệnh ngay sau** một lệnh chuyển điều khiển (`if`, `goto`, `return`, `throw`...) là leader nếu nó tồn tại. Một lệnh như vậy có thể không tới được trên luồng bình thường, nhưng vẫn cần phân ranh giới nếu nằm trong danh sách lệnh.
4. Nếu dùng **CFG có xét ngoại lệ**, bổ sung các điểm đầu của exception handler và các ranh giới cần thiết để biểu diễn cạnh ngoại lệ.

Sau khi đánh dấu tất cả leader, **mỗi khối bắt đầu tại một leader và kéo dài tới ngay trước leader kế tiếp** hoặc tới cuối đoạn được xét.

Quy tắc này dành cho **danh sách lệnh đã được làm rõ đích nhảy**. Trong mã nguồn Java, một biểu thức ngắn mạch, một vòng lặp hoặc một câu lệnh `switch` có thể được hạ thành nhiều lệnh nhảy. Vì vậy, để phân khối một cách cơ học, ta thường bắt đầu từ AST đã được chuyển thành CFG/IR hoặc từ bytecode, không chỉ đếm dòng mã nguồn.

### 3.1. Vì sao lệnh ngay sau một nhánh là leader?

Xét:

```text
01  if condition goto L1
02  x = 10
03  y = x + 1
04  L1: return y
```

Nếu không tách tại `02`, đường đi khi `condition` đúng sẽ bỏ qua một phần lệnh bên trong khối, vi phạm đặc tính “vào đầu khối thì không nhảy vào/ra giữa khối”. Các đích nhảy và vị trí fall-through buộc phải là ranh giới.

Ví dụ trên chỉ để giải thích vị trí leader; biến `y` có thể chưa được khởi tạo trên đường nhảy đến `L1`. Trong Java nguồn, nếu dùng biến cục bộ như vậy, trình biên dịch có thể từ chối theo quy tắc *definite assignment*. Bài toán chia khối vẫn áp dụng cho IR tổng quát và có thể cho thấy chính đường đi gây vấn đề.

## 4. Từng bước chia khối: ví dụ tính phí giao hàng

Đặc tả giả định: phí giao hàng mặc định bằng 0; nếu tổng đơn hàng dưới 100 thì cộng phí cơ bản 15; nếu giao ưu tiên thì cộng thêm 5.

### 4.1. Mã Java ban đầu

```java
static int shippingFee(int subtotal, boolean priority) {
    int fee = 0;

    if (subtotal < 100) {
        fee = 15;
    }

    if (priority) {
        fee += 5;
    }

    return fee;
}
```

Mã này có hai `if` độc lập nên các nhánh có thể kết hợp theo bốn trường hợp.

### 4.2. Hạ xuống lệnh giả lập có nhãn

Để phân tích, giả sử công cụ tạo IR kiểu ba địa chỉ như sau. **Đây là giả mã**, không phải output bytecode chính xác của `javac`.

```text
01  fee = 0
02  if subtotal >= 100 goto L_priority
03  fee = 15
04  L_priority: if priority == false goto L_return
05  fee = fee + 5
06  L_return: return fee
```

Điều kiện ở dòng 02 đã được **đảo chiều** so với `subtotal < 100` trong Java để nhảy thẳng qua lệnh gán phí khi subtotal đủ lớn. Việc đổi hướng nhánh này **không thay đổi hành vi**.

### 4.3. Đánh dấu leader

- Dòng **01**: lệnh đầu tiên.
- Dòng **04**: đích `L_priority` của nhánh ở dòng 02.
- Dòng **06**: đích `L_return` của nhánh ở dòng 04.
- Dòng **03**: lệnh ngay sau nhánh ở dòng 02.
- Dòng **05**: lệnh ngay sau nhánh ở dòng 04.

Vậy tập leader là **{01, 03, 04, 05, 06}**.

### 4.4. Gom thành các khối cơ bản

| Khối | Dòng IR | Nội dung | Cách thoát khỏi khối |
| --- | --- | --- | --- |
| **B1** | 01–02 | `fee = 0`; kiểm tra `subtotal >= 100` | Đúng → B3; sai → B2 |
| **B2** | 03 | `fee = 15` | Đi tiếp → B3 |
| **B3** | 04 | Kiểm tra `priority == false` | Đúng → B5; sai → B4 |
| **B4** | 05 | `fee = fee + 5` | Đi tiếp → B5 |
| **B5** | 06 | `return fee` | Trả về, không có successor bình thường |

Sơ đồ CFG tương ứng:

```mermaid
flowchart TD
    Entry([Entry]) --> B1["B1: fee = 0<br/>if subtotal >= 100"]
    B1 -->|Đúng| B3{"B3: priority == false?"}
    B1 -->|Sai| B2["B2: fee = 15"]
    B2 --> B3
    B3 -->|Đúng| B5["B5: return fee"]
    B3 -->|Sai| B4["B4: fee = fee + 5"]
    B4 --> B5
    B5 --> Exit([Exit])
```

Trong hình, nút B3 được vẽ dạng hình thoi để dễ đọc điều kiện, nhưng **B3 vẫn là một basic block**, giống B1, B2, B4 và B5.

### 4.5. Kiểm tra từng đường đi

| `subtotal` | `priority` | Đường qua các khối | Phí trả về |
| --- | --- | --- | --- |
| 120 | `false` | B1 → B3 → B5 | 0 |
| 120 | `true` | B1 → B3 → B4 → B5 | 5 |
| 80 | `false` | B1 → B2 → B3 → B5 | 15 |
| 80 | `true` | B1 → B2 → B3 → B4 → B5 | 20 |

Đường đi cho thấy khác biệt giữa **khối** và **lệnh**: B1 có hai lệnh nhưng luôn thực hiện cả hai khi được vào trên đường bình thường; B3 có một lệnh điều kiện và quyết định khối nào sẽ tới tiếp theo. Không một cạnh nào nhảy thẳng vào giữa B1.

## 5. Các loại cạnh trong CFG

Một CFG thường được viết là **G = (V, E)**, trong đó:

- **V**: tập nút, mỗi nút thường biểu diễn một basic block; đôi khi có thêm nút `Entry` và `Exit`.
- **E**: tập cạnh có hướng biểu diễn khả năng truyền điều khiển từ khối này sang khối khác.

Một cạnh nghĩa là có **quan hệ chuyển điều khiển được mô hình hóa**, chưa bảo đảm rằng mọi chuỗi cạnh tùy chọn đều là đường thực thi **khả thi** với dữ liệu thật.

| Loại cạnh | Lệnh/nguồn điển hình | Ý nghĩa |
| --- | --- | --- |
| **Fall-through** | Hết khối không có nhảy rời luồng | Chạy khối kế tiếp theo thứ tự |
| **True/false** | `if`, phép so sánh | Chọn một trong hai đích theo điều kiện |
| **Unconditional** | `goto` ở IR/bytecode | Luôn chuyển tới đích nhảy |
| **Back edge** | Lệnh nhảy quay về điều kiện vòng lặp | Tạo chu trình trong CFG |
| **Exit** | `return` | Trở về caller; có thể nối nút thoát giả định |
| **Exceptional** | `throw`, truy cập mảng, lời gọi có thể ném ngoại lệ | Sang handler hoặc thoát bất thường, nếu CFG biểu diễn ngoại lệ |

**Tiền nhiệm** (*predecessor*) của khối B là khối có cạnh đi tới B; **kế nhiệm** (*successor*) là khối mà B có cạnh đi tới.

Trong ví dụ phí giao hàng, B3 có hai tiền nhiệm B1 và B2. Đây là **điểm hội tụ** (*join point*): thông tin về `fee` có thể đến từ nhiều đường đi.

## 6. Vòng lặp: basic block vẫn thẳng, nhưng CFG có chu trình

Một **khối cơ bản không tự chứa vòng lặp điều khiển**: lệnh bên trong được thực hiện tuần tự cho tới cuối khối. Tuy nhiên, **các cạnh giữa nhiều khối** có thể tạo thành chu trình, khiến cùng một khối được vào nhiều lần.

Xét hàm cộng các phần tử dương:

```java
static int sumPositive(int[] values) {
    int total = 0;
    int i = 0;

    while (i < values.length) {
        int current = values[i];
        if (current > 0) {
            total += current;
        }
        i++;
    }

    return total;
}
```

Giả sử `values` không `null` và xét luồng bình thường. Có thể hạ thành IR:

```text
01  total = 0
02  i = 0
03  L_test: if i >= length(values) goto L_end
04  current = values[i]
05  if current <= 0 goto L_next
06  total = total + current
07  L_next: i = i + 1
08  goto L_test
09  L_end: return total
```

### 6.1. Tập leader và các khối

Tập leader là **{01, 03, 04, 06, 07, 09}**.

| Khối | Các dòng | Successors |
| --- | --- | --- |
| **B1** | 01–02: khởi tạo | B2 |
| **B2** | 03: kiểm tra điều kiện vòng lặp | B6 nếu hết phần tử; B3 nếu còn |
| **B3** | 04–05: đọc phần tử, kiểm tra dương | B5 nếu không dương; B4 nếu dương |
| **B4** | 06: cộng vào tổng | B5 |
| **B5** | 07–08: tăng chỉ số, nhảy về điều kiện | B2 |
| **B6** | 09: trả về | Không có successor bình thường |

```mermaid
flowchart TD
    Entry([Entry]) --> B1["B1: total = 0; i = 0"]
    B1 --> B2{"B2: i >= length?"}
    B2 -->|Đúng| B6["B6: return total"]
    B2 -->|Sai| B3{"B3: current = values[i]<br/>current <= 0?"}
    B3 -->|Đúng| B5["B5: i++; goto L_test"]
    B3 -->|Sai| B4["B4: total += current"]
    B4 --> B5
    B5 -->|Quay lại| B2
    B6 --> Exit([Exit])
```

Cạnh **B5 → B2** quay về điểm kiểm tra vòng lặp. Trong ngữ cảnh vòng lặp cấu trúc điển hình, ta gọi đó là **back edge**. Khi phân tích dữ liệu, bộ phân tích phải gộp thông tin từ B1 (lần đầu vào) và B5 (các lần lặp) tại B2.

### 6.2. Vì sao vòng lặp làm phân tích khó hơn?

Giá trị `total` có thể thay đổi sau mỗi lần lặp; không thể đơn giản mô phỏng một lần rồi kết luận cho mọi độ dài mảng.

Công cụ phân tích tĩnh thường tính **điểm cố định (fixed point)** cho trạng thái trừu tượng: liên tục truyền thông tin qua các cạnh và hợp nhất cho đến khi không còn thay đổi cần thiết. Một số miền trừu tượng cần phép **widening** để hội tụ khi dãy giá trị có thể tăng vô hạn trong mô hình.

Điều này khác với việc “chạy vòng lặp trong đầu” bằng vài giá trị mẫu: bộ phân tích cố gắng mô tả tập trạng thái của **nhiều lần lặp**, theo khả năng và giả thiết của mô hình.

**Lưu ý thực thi:** nếu `values == null`, lệnh đọc `values.length` có thể ném `NullPointerException`. Nếu độ dài và chỉ số không được suy luận chính xác trong biến thể khác, phép đọc `values[i]` cũng có thể gây lỗi biên mảng. CFG chỉ xét luồng bình thường phía trên chưa vẽ các cạnh ngoại lệ này.

## 7. Basic block của Java source và của bytecode

Các công cụ có thể tạo CFG từ AST của mã nguồn, từ mã trung gian sau khi hạ cấu trúc điều khiển, hoặc từ **bytecode JVM** trong file `.class`. Kết quả có thể không có đúng cùng số khối vì lựa chọn biểu diễn khác nhau.

### 7.1. Ví dụ bytecode tối giản

Xét mã nguồn:

```java
static int baseFee(int subtotal) {
    int fee = 0;
    if (subtotal < 100) {
        fee = 15;
    }
    return fee;
}
```

Một chuỗi bytecode **minh họa có cú pháp giống đầu ra `javap -c`** có thể là:

```text
0:  iconst_0
1:  istore_1
2:  iload_0
3:  bipush       100
5:  if_icmpge    11
8:  bipush       15
10: istore_1
11: iload_1
12: ireturn
```

Các offset và cách sinh lệnh là **ví dụ hợp lệ để minh họa**, không cam kết bytecode chính xác của mọi phiên bản trình biên dịch.

- `iconst_0` đẩy giá trị 0 lên operand stack; `istore_1` lưu vào biến cục bộ `fee`.
- `iload_0` và `bipush 100` đưa hai số lên stack.
- `if_icmpge 11` lấy hai số khỏi stack, so sánh và nhảy tới offset 11 nếu `subtotal >= 100`.
- Nếu điều kiện sai, các lệnh ở offset 8 và 10 ghi `fee = 15`.
- `iload_1` nạp kết quả để `ireturn` trả về.

Theo quy tắc leader:

| Bytecode block | Offset | Vì sao tách tại đây? |
| --- | --- | --- |
| **B1** | 0, 1, 2, 3, 5 | Offset 0 là entry; offset 5 kết thúc bằng nhánh điều kiện |
| **B2** | 8, 10 | Offset 8 là lệnh sau nhánh (fall-through) |
| **B3** | 11, 12 | Offset 11 là đích của `if_icmpge` và điểm hội tụ trước `ireturn` |

CFG là **B1 → B2 → B3** trên đường `subtotal < 100` và **B1 → B3** trên đường `subtotal >= 100`.

Ở đây `if_icmpge` là một **lệnh điều khiển rõ ràng của JVM**. Các biểu thức bậc cao như `if`, `while`, `&&` hoặc `?:` trong Java thường được hạ thành các chuỗi thao tác stack và lệnh điều kiện.

### 7.2. Không có `if` trong mã nguồn vẫn có thể có nhánh

Ví dụ toán tử ngắn mạch `&&`:

```java
static boolean permitted(String role, boolean enabled) {
    return enabled && role.startsWith("ADMIN");
}
```

Nếu `enabled == false`, Java **không đánh giá** vế `role.startsWith("ADMIN")`. Nếu `enabled == true`, vế phải mới được gọi. Vì vậy CFG cần mô hình hóa hai đường đi, dù mã nguồn chỉ có một lệnh `return`.

Nếu `role == null`, `enabled == false` trả về `false` an toàn, còn `enabled == true` có thể ném `NullPointerException`. Phân tích tĩnh phải xét **điều kiện đường đi** để đánh giá cảnh báo dereference, không chỉ nhìn từ khóa `if`.

## 8. Ngoại lệ: ranh giới của định nghĩa “chạy tuần tự”

Trong Java, ngay cả một câu lệnh trông thẳng cũng có thể kết thúc bất thường:

```java
static int lookup(int[] values, int index) {
    int selected = values[index];
    int doubled = selected * 2;
    return doubled;
}
```

Về **luồng bình thường**, các lệnh đọc mảng, nhân và trả về có thể nằm trong một chuỗi tuyến tính. Nhưng thao tác `values[index]` có thể ném `NullPointerException` hoặc `ArrayIndexOutOfBoundsException`. Khi điều đó xảy ra, lệnh nhân và `return` sẽ không chạy.

Bởi vậy, cần hỏi **CFG đang xét loại cạnh nào?**

- **Normal CFG:** mô hình hóa các rẽ nhánh và kết thúc theo luồng bình thường. Nó phù hợp để bắt đầu hiểu cấu trúc nhưng không thể hiện mọi cách thoát bất thường.
- **Exceptional CFG:** bổ sung cạnh từ những lệnh có thể ném ngoại lệ đến `catch`/handler phù hợp hoặc nút thoát bất thường. Để mỗi basic block giữ đặc tính tuyến tính trong mô hình này, công cụ có thể phải **cắt khối trước/sau lệnh có thể ném**.
- **CFG liên hàm:** nếu muốn theo luồng điều khiển sang phương thức được gọi, cần thêm thông tin về call/return, call graph hoặc mô hình tóm tắt hàm; một CFG nội hàm không tự hiển thị toàn bộ bên trong mọi lời gọi.

Xét `try/catch`:

```java
static int safeRead(int[] values, int index) {
    try {
        return values[index];
    } catch (ArrayIndexOutOfBoundsException ex) {
        return -1;
    }
}
```

Phân tích ở mức ngoại lệ cần có đường đi tới handler cho `ArrayIndexOutOfBoundsException`. Tuy nhiên, nếu `values == null` thì phát sinh `NullPointerException`, **không bị `catch` trên bắt**, nên vẫn có thể thoát bất thường.

Đối với phân tích bảo mật và độ an toàn, không được coi “không có nhánh trong mã nguồn” là bằng chứng “không thể thất bại trước khi đến cuối khối”.

## 9. Khối cơ bản là nơi tính luồng dữ liệu

Khi đã có CFG, bộ phân tích thường gắn **trạng thái trừu tượng** với điểm vào và điểm ra của từng khối:

- `IN[B]`: thông tin đến **trước** khi chạy block B.
- `OUT[B]`: thông tin **sau** khi áp dụng các lệnh trong block B.
- `F_B`: hàm chuyển (*transfer function*) của block B, tổng hợp tác động từ các lệnh bên trong.

Với phân tích luồng dữ liệu tiến (*forward analysis*) có thể biểu diễn ở mức khái niệm:

```text
IN[B]  = merge(OUT[P] với mọi predecessor P của B)
OUT[B] = F_B(IN[B])
```

Phép `merge` phụ thuộc loại thuộc tính cần tìm: một bài toán **có thể xảy ra** (*may analysis*) thường hợp thông tin từ nhiều đường; một bài toán **phải đúng trên mọi đường** (*must analysis*) dùng quy tắc hội tụ tương ứng, không thể tùy tiện dùng cùng phép gộp.

### 9.1. Minh họa tại điểm hội tụ

Quay lại ví dụ giao hàng:

```text
B1: fee = 0
B2: fee = 15
B3: if priority == false goto B5
```

B3 có thể nhận `fee = 0` từ B1 hoặc `fee = 15` từ B2. Tại đầu B3, một miền giá trị đủ chính xác có thể giữ tập **{0, 15}**. Một phân tích khoảng (*interval analysis*) đơn giản có thể gộp thành **[0, 15]**, rộng hơn tập giá trị thật.

Cảnh báo được tạo từ trạng thái xấp xỉ có thể bao gồm một trạng thái vốn **không khả thi**, dẫn đến *false positive*. Nhưng bỏ một tiền nhiệm hợp lệ có thể gây *false negative*. Do đó, việc dựng đúng ranh giới khối và cạnh của CFG là nền tảng cho kết quả phân tích đáng tin cậy.

### 9.2. Guard `null` và cảnh báo theo đường đi

```java
static boolean hasBearerPrefix(String token) {
    if (token == null) {
        return false;
    }
    return token.startsWith("Bearer ");
}
```

CFG có nhánh kết thúc sớm tại `return false` và một nhánh tiếp tục tới `startsWith`. Trên **nhánh tiếp tục**, điều kiện `token != null` đã được xác lập.

Bộ phân tích nhạy đường đi (*path-sensitive*) có thể dùng guard này để loại cảnh báo `NullPointerException` tại `startsWith`. Bộ phân tích làm mất thông tin điều kiện khi gộp nhánh có thể cảnh báo quá mức. Tuy nhiên, hành vi và độ chính xác thực tế phụ thuộc cách mỗi công cụ triển khai.

### 9.3. CFG cũng hỗ trợ các phép phân tích khác

| Phân tích | Thông tin dựa trên các khối/cạnh | Ứng dụng |
| --- | --- | --- |
| **Reachability** | Khối có đường từ entry tới không? | Tìm mã không thể tới trong mô hình |
| **Definite assignment** | Biến được gán trên mọi đường trước khi dùng chưa? | Kiểm tra compile-time của Java |
| **Nullness** | Biến có thể bằng `null` tại vị trí dereference không? | Cảnh báo NPE |
| **Taint tracking** | Dữ liệu từ nguồn không tin cậy đến sink theo đường nào? | Phát hiện rủi ro SQL injection, command injection |
| **Liveness** | Giá trị hiện tại còn được đọc trước khi bị ghi đè không? | Hỗ trợ tối ưu hoặc phát hiện gán thừa |
| **Dominance** | Mọi đường từ entry tới B có đi qua A không? | Hỗ trợ SSA, đặt phi, phân tích vòng lặp |
| **Path coverage** | Những nhánh/cạnh nào được test thực thi? | Thiết kế ca kiểm thử phù hợp |

CFG mô tả **khả năng chuyển điều khiển**, không tự mang nội dung “câu SQL này an toàn” hay “công thức này đúng nghiệp vụ”. Để phân tích bảo mật hoặc tính đúng đắn, cần thêm mô hình dữ liệu, hợp đồng API và quy tắc cần kiểm tra.

## 10. Các lỗi thường gặp khi chia basic block

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Mỗi cặp ngoặc `{ }` là một basic block.” | Khối cú pháp và khối CFG có vai trò khác nhau; một khối cú pháp có thể chứa nhiều basic block. |
| “Khối có một lối ra nên chỉ có một successor.” | Lệnh điều kiện **ở cuối khối** có thể dẫn tới hai successor; `switch` còn có thể nhiều hơn. |
| “Sau `goto` thì mọi lệnh kế tiếp thuộc cùng khối.” | Lệnh tiếp theo phải bắt đầu khối khác nếu tồn tại; khối đó có thể không reachable trên luồng bình thường. |
| “Một vòng lặp là một basic block.” | Vòng lặp thường là nhiều khối nối bằng **cạnh quay lại**. |
| “Không có `if` là không có rẽ nhánh.” | Toán tử ngắn mạch, toán tử ba ngôi, `switch`, exception và bytecode có thể tạo đường đi khác nhau. |
| “Một cạnh CFG có nghĩa đường đi chắc chắn xảy ra.” | Cạnh thường là **khả năng theo mô hình**; có thể bất khả thi vì điều kiện dữ liệu. |
| “Không có cảnh báo trên CFG nghĩa là mã an toàn.” | Còn phụ thuộc rule, độ nhạy đường đi, ngoại lệ, thư viện được mô hình hóa và yêu cầu nghiệp vụ. |
| “Khối cơ bản luôn chứa nhiều lệnh.” | Một khối có thể chỉ chứa **một lệnh**, ví dụ `return` hoặc phép kiểm tra điều kiện. |

### 10.1. Lệnh sau `return` thì sao?

Ở IR tổng quát, một lệnh xuất hiện sau `return` (nếu có) phải bắt đầu khối riêng theo thuật toán leader, nhưng có thể là **khối không reachable**. Trong mã nguồn Java, một số cấu trúc chứa câu lệnh chắc chắn không thể tới sẽ bị `javac` từ chối theo quy tắc *unreachable statements*. Vì vậy, không được suy diễn rằng mọi dãy lệnh IR minh họa đều là chương trình Java nguồn hợp lệ.

### 10.2. Cảnh báo giả do đồ thị quá bảo thủ

Một CFG ban đầu có thể giữ cả hai cạnh của `if` ngay cả khi điều kiện thực sự không thể sai theo một invariant. Phân tích không nhạy đường đi có thể ghép những giá trị xuất phát từ các nhánh loại trừ nhau và báo lỗi không thể tái hiện.

Khi gặp cảnh báo, hãy truy lại **những cạnh và tiền điều kiện tạo nên đường tới điểm lỗi**. Đừng suppress chỉ vì “trường hợp này ít xảy ra”; cần chứng minh đường đó bất khả thi hoặc sửa nguyên nhân.

## 11. Ứng dụng trong IDE, build và CI của dự án Java

Khối cơ bản và CFG thường là **cơ chế bên trong**, người lập trình ít khi cần tự vẽ chúng cho mọi phương thức. Tuy vậy, hiểu cấu trúc giúp đọc thông báo của công cụ:

1. **IDE:** khi thấy cảnh báo `Possible null dereference`, xem nhánh nào làm giá trị có thể `null`; guard có nằm trên **mọi đường tới** thao tác hay không.
2. **Build:** công cụ phân tích nguồn có thể dựng CFG từ AST/IR; công cụ phân tích bytecode như SpotBugs cần biên dịch tạo `.class` trước. Lựa chọn công cụ phải phù hợp loại lỗi cần kiểm tra.
3. **CI:** gắn báo cáo với rule ID, file, dòng và đường đi dữ liệu nếu có. Tập trung vào phát hiện mới và lỗi có hậu quả rõ ràng; không xem mọi cảnh báo là chứng minh chắc chắn.
4. **Review:** khi sửa một nhánh, kiểm tra cả đường đi mới, đường đi cũ và trường hợp thoát sớm; bổ sung test cho các nhánh quan trọng.
5. **Bảo mật:** kiểm tra luồng từ nguồn không tin cậy đến sink; guard kiểm tra `null` không tự thay thế thao tác tham số hóa SQL, kiểm tra quyền truy cập hoặc ràng buộc nghiệp vụ.

Ví dụ lệnh Maven phổ biến:

```bash
mvn -B clean verify
```

Lệnh trên **không tự kích hoạt** mọi analyzer. Những plugin như SpotBugs hoặc PMD cần được khai báo và ràng buộc goal phù hợp trong `pom.xml`/quy trình CI. Kết quả do checker sinh ra cần được đối chiếu với hành vi thực khi sửa lỗi, thay vì chỉ điều chỉnh ngưỡng để build xanh.

## 12. Bài tập thực hành

### Bài tập 1 — Tìm leader và chia khối

Cho IR:

```text
01  x = 0
02  if flag goto L_true
03  x = 1
04  goto L_end
05  L_true: x = 2
06  L_end: return x
```

**Yêu cầu:** xác định leader, các basic block và cạnh CFG.

**Lời giải gợi ý:**

- Leader: **01** (entry), **03** (sau lệnh nhảy điều kiện), **05** (đích `L_true`; đồng thời sau `goto`), **06** (đích `L_end`).
- **B1 = {01, 02}**, **B2 = {03, 04}**, **B3 = {05}**, **B4 = {06}**.
- Cạnh: B1 → B3 khi `flag` đúng; B1 → B2 khi sai; B2 → B4; B3 → B4.
- B4 trả về nên không có successor bình thường.

Kiểm tra: `flag = true` trả 2; `flag = false` trả 1. Không có cạnh nào nhảy vào giữa một block.

### Bài tập 2 — Vòng lặp và cạnh quay lại

Cho giả mã:

```text
01  i = 0
02  L_test: if i >= limit goto L_exit
03  process(i)
04  i = i + 1
05  goto L_test
06  L_exit: return
```

**Câu hỏi:** dòng nào là leader? Cạnh nào tạo vòng lặp?

**Lời giải gợi ý:** leader là **01, 02, 03, 06**. Các khối: B1 = {01}, B2 = {02}, B3 = {03, 04, 05}, B4 = {06}. B3 → B2 là cạnh quay lại; B2 → B3 khi `i < limit`, B2 → B4 khi `i >= limit`. Nếu mô hình hóa khả năng `process(i)` ném ngoại lệ, có thể cần chia B3 thành các khối nhỏ hơn.

### Bài tập 3 — Nhánh ngắn mạch và dereference

```java
static boolean isValid(String text, boolean required) {
    return !required || text.length() > 0;
}
```

**Câu hỏi:** khi nào `text.length()` được thực thi? Nếu `text == null`, có phải mọi lời gọi đều ném `NullPointerException`?

**Lời giải gợi ý:** `||` là toán tử ngắn mạch. Khi `required == false`, `!required` là `true` và vế phải **không** được đánh giá. Khi `required == true`, `text.length()` được gọi và có thể ném NPE nếu `text == null`. CFG phải giữ đúng sự khác nhau giữa hai đường đi. Để sửa, cần xác nhận hợp đồng: chuỗi `null` là không hợp lệ hay được phép trong trường hợp nào.

### Bài tập 4 — Phân tích dữ liệu tại điểm hội tụ

Tại đầu một block B có hai predecessor. Đường thứ nhất cho `value = 0`, đường thứ hai cho `value = 10`.

**Câu hỏi:** tập giá trị chính xác tại B là gì nếu không còn biến đổi? Phân tích khoảng đơn giản có thể mô tả bằng gì? Vì sao khác biệt này quan trọng?

**Lời giải gợi ý:** tập chính xác là **{0, 10}**; khoảng **[0, 10]** còn bao gồm các giá trị 1…9. Xấp xỉ kiểu khoảng thuận tiện nhưng có thể mất độ chính xác và dẫn tới cảnh báo trên trạng thái không xảy ra.

## 13. Tóm tắt cần nhớ

- **Basic block là dãy lệnh tối đại** có một điểm vào ở đầu và không có rẽ nhánh trước lệnh cuối; lệnh cuối **có thể** có nhiều successor.
- Chia khối bằng cách tìm **entry**, **đích nhảy** và **lệnh sau lệnh chuyển điều khiển**; bổ sung ranh giới ngoại lệ khi mô hình cần.
- **CFG = các basic block + cạnh**; nhánh, vòng lặp, `return` và exception quyết định hình dạng đồ thị.
- **Ngoặc nhọn Java không phải basic block**. Các biểu thức ngắn mạch có thể tạo nhánh dù không có `if` hiển thị.
- Trong phân tích tĩnh, trạng thái đi theo cạnh CFG, được **gộp ở điểm hội tụ** và cập nhật bằng các lệnh trong block. Đây là nền tảng của nullness, taint, reachability và nhiều phân tích tối ưu.
- Một CFG là **mô hình**: phải hiểu nó có xét ngoại lệ, lời gọi và đường đi bất khả thi hay không trước khi kết luận từ cảnh báo.

Cách suy nghĩ thực dụng khi xem mã Java là: **điểm nào có thể rẽ nhánh → các lệnh nào luôn đi cùng nhau → mỗi nhánh dẫn tới khối nào → trạng thái nào có thể đến điểm cần kiểm tra**. Thành thạo bốn câu hỏi này sẽ giúp bạn đọc cảnh báo phân tích tĩnh chính xác và thiết kế kiểm thử cho các nhánh quan trọng hơn.
