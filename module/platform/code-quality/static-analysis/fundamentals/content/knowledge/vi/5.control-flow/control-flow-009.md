# Quan hệ thống trị (dominance) và ý nghĩa đối với suy luận

## 1. Vì sao một điểm trong chương trình cần “thống trị” điểm khác?

Giả sử trình phân tích tĩnh đang đọc Java:

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Để giải thích vì sao lời gọi `text.length()` an toàn về `null`, ta phải trả lời ít nhất hai câu hỏi:

1. Có đường thực thi nào đi tới `text.length()` mà **không đi qua** phép kiểm tra `text == null` hay không?
2. Trong số những đường đi qua phép kiểm tra, **nhánh nào** có thể tiếp tục tới `text.length()`, và trạng thái của `text` trên nhánh đó là gì?

Câu hỏi thứ nhất liên quan trực tiếp tới **quan hệ thống trị (dominance)** trên đồ thị luồng điều khiển. Câu hỏi thứ hai cần thêm thông tin về nhánh và **phân tích luồng dữ liệu**. Hai câu hỏi thường đi cùng nhau, nhưng trả lời được câu thứ nhất chưa đủ để chứng minh chương trình an toàn.

Trong chương **Luồng điều khiển** thuộc học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, dominance là một khái niệm nền tảng để:

- Xác định điểm chương trình mà mọi đường đến một vị trí khác đều phải đi qua.
- Xây dựng **cây thống trị (dominator tree)** và nhận biết cấu trúc vòng lặp.
- Đặt phép hợp nhất `φ` khi chuyển sang biểu diễn **Static Single Assignment (SSA)**.
- Kiểm tra các quan hệ định nghĩa–sử dụng (*def-use*) và giúp tối ưu hóa chương trình.
- Giải thích điều kiện bảo vệ, giá trị có thể là `null`, dữ liệu không tin cậy và giới hạn của cảnh báo phân tích tĩnh trên mã nguồn hoặc bytecode Java.

Học phần còn nghiên cứu diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, cũng như cách đọc cảnh báo, nhận diện false positive và tích hợp công cụ Java vào IDE, build, CI. Bài này tập trung vào **dominance như một thuộc tính của CFG**, rồi chỉ ra cách dùng thuộc tính đó trong các hoạt động ấy.

Sau bài học, bạn cần có khả năng **tự dựng CFG**, tính tập thống trị, tìm *immediate dominator*, phân biệt dominance và *post-dominance*, đọc *dominance frontier* trong một ví dụ SSA và giải thích tại sao một kiểm tra trước đó có hoặc không chứng minh được tính an toàn của một thao tác.

## 2. Ôn nền tảng: CFG gồm những gì?

**Control-Flow Graph (CFG)** mô hình hóa các đường chuyển điều khiển có thể xảy ra khi chạy chương trình:

- **Nút (node):** thường là một *basic block* — dãy lệnh có một điểm vào và một điểm ra theo luồng điều khiển thông thường. Một số công cụ dùng nút nhỏ hơn, chẳng hạn mỗi câu lệnh.
- **Cạnh (edge):** khả năng chuyển từ nút này sang nút khác; có thể tương ứng nhánh đúng/sai, vòng lặp, trở về, ném ngoại lệ hoặc chuyển qua `finally`.
- **Entry:** nút bắt đầu phân tích một phương thức hoặc một vùng CFG.
- **Exit:** nút kết thúc; một số công cụ tạo **exit tổng hợp** để nối các lối ra khác nhau.
- **Đường đi (path):** chuỗi nút/cạnh nối từ điểm xuất phát đến điểm đích theo CFG.

Một **basic block** là đơn vị của CFG, không nhất thiết tương đương với block có dấu ngoặc `{ }` trong mã Java. Chẳng hạn một câu lệnh `if` tạo ra nhiều basic block dù toàn bộ thân phương thức chỉ có một cặp ngoặc bao ngoài.

### Ví dụ rẽ nhánh hình thoi (diamond)

```java
static int finalPrice(int amount, boolean premium) {
    int price;
    if (premium) {
        price = amount - 10;
    } else {
        price = amount;
    }
    return Math.max(price, 0);
}
```

CFG giản lược (chỉ xét luồng đi qua thân phương thức một cách bình thường):

```text
         B0: entry
             |
             v
      B1: if (premium)
         /        \
       true       false
        v           v
  B2: price =    B3: price =
      amount-10      amount
        \           /
         v         v
     B4: return max(price, 0)
                 |
                 v
              B5: exit
```

Danh sách cạnh:

```text
B0 -> B1
B1 -> B2    (premium == true)
B1 -> B3    (premium == false)
B2 -> B4
B3 -> B4
B4 -> B5
```

`B4` là **điểm nhập luồng (merge/join)**: có hai đường đến đó, đi từ `B2` hoặc `B3`. Muốn biết một nút có thống trị `B4` hay không, ta phải kiểm tra **cả hai đường**, không chỉ đường vừa nhìn thấy khi đọc mã theo thứ tự từ trên xuống.

## 3. Định nghĩa chính xác của dominance

Trong CFG với một entry `E`, đối với các nút **có thể đạt tới từ E**:

> Nút `d` **thống trị** nút `n` (ký hiệu `d dom n`) nếu **mọi đường đi từ entry `E` đến `n` đều đi qua `d`**.

Một nút được xem là nằm trên đường đi đến chính nó; vì vậy dominance **có tính phản xạ**.

Ví dụ ngay trên CFG hình thoi:

- `B0` thống trị mọi nút reachable: đường đi nào từ entry cũng bắt đầu ở `B0`.
- `B1` thống trị `B2`, `B3`, `B4`, `B5` vì mọi đường tới chúng đều qua phép kiểm tra ở `B1`.
- `B2` **không** thống trị `B4`: có đường `B0 → B1 → B3 → B4` tránh `B2`.
- `B3` **không** thống trị `B4` vì tồn tại đường qua `B2`.
- `B4` thống trị `B5` vì mọi đường ra `B5` đều qua `B4`.

### Những thuật ngữ thường gặp

| Thuật ngữ | Định nghĩa | Ý nghĩa thực hành |
| --- | --- | --- |
| **Dominator** | `d` nằm trên mọi đường từ entry đến `n` | Điểm bắt buộc trước khi tới `n` |
| **Strict dominator** | `d dom n` và `d ≠ n` | Loại trường hợp nút tự thống trị |
| **Dominator set — Dom(n)** | Tập mọi nút thống trị `n` (bao gồm `n`) | Dùng để tính toán và chứng minh |
| **Immediate dominator — idom(n)** | Strict dominator gần `n` nhất trong quan hệ thống trị | Nút cha của `n` trên dominator tree |
| **Dominator tree** | Cây có cạnh `idom(n) → n` | Biểu diễn cấu trúc điểm bắt buộc đi qua |
| **Dominance frontier — DF(d)** | Các điểm nối mà quyền thống trị của `d` không còn được bảo đảm theo điều kiện hình thức | Dẫn đến nơi đặt `φ` trong SSA |
| **Post-dominator** | Đối ngẫu theo hướng đi **tới exit** | Dùng phân tích cấu trúc kết thúc và phụ thuộc điều khiển |

**Một nút không phải dominator chỉ vì nó xuất hiện ở dòng mã phía trước.** Các nhánh, lệnh `return`, vòng lặp và cạnh ngoại lệ quyết định có đường đi nào bỏ qua nút đó hay không.

### Các tính chất hữu ích

- **Entry thống trị mọi nút reachable** trong CFG có một entry.
- **Mỗi nút thống trị chính nó**.
- Nếu `a dom b` và `b dom c` thì `a dom c` (tính bắc cầu).
- Với nút reachable khác entry, `idom(n)` là strict dominator duy nhất gần `n` nhất. Trong CFG thông thường có entry duy nhất, ta xây được một **cây** rooted tại entry.
- Quan hệ dominance được xác định trên **đồ thị đã dựng**. Thay đổi cách mô hình hóa ngoại lệ, gọi hàm hoặc điểm entry có thể làm thay đổi các kết quả.

Với những nút **không reachable** từ entry, định nghĩa “mọi đường đi từ entry” dễ gây kết luận trống rỗng. Trong thực hành, ta thường loại chúng khỏi bài toán dominance hoặc xử lý bằng quy ước riêng. Không tự đánh dấu mọi nút là dominator của mã chết.

## 4. Tính tập thống trị bằng tay

Trở lại CFG `B0–B5` ở mục 2. Với từng nút, liệt kê tất cả nút bắt buộc phải đi qua:

| Nút `n` | `Dom(n)` | `idom(n)` |
| --- | --- | --- |
| `B0` | `{B0}` | Không có (entry) |
| `B1` | `{B0, B1}` | `B0` |
| `B2` | `{B0, B1, B2}` | `B1` |
| `B3` | `{B0, B1, B3}` | `B1` |
| `B4` | `{B0, B1, B4}` | `B1` |
| `B5` | `{B0, B1, B4, B5}` | `B4` |

Tại `B4`, vì có hai predecessor `B2` và `B3`, những dominator bắt buộc chung của hai đường chỉ còn `B0` và `B1`; thêm chính `B4`:

```text
Dom(B4) = {B4} ∪ (Dom(B2) ∩ Dom(B3))
        = {B4} ∪ ({B0,B1,B2} ∩ {B0,B1,B3})
        = {B0,B1,B4}
```

Do đó `B2` và `B3` đều **không thống trị** `B4`, dù `price` đã được gán trên mỗi đường. **Tính chất biến chắc chắn được gán** là một kết luận dữ liệu từ **hợp của hai lựa chọn gán**; không có một lệnh gán đơn lẻ tại `B2` hay `B3` thống trị `B4`.

### Thuật toán lặp đến điểm cố định

Với tập nút reachable `V` và tập predecessor `Pred(n)`, phương trình kinh điển là:

```text
Dom(entry) = {entry}
Dom(n) = {n} ∪ intersection(Dom(p) for p in Pred(n)), n != entry
```

Cách hiện thực đơn giản:

```text
for each reachable node n:
    if n == entry:
        Dom[n] = {entry}
    else:
        Dom[n] = V

repeat:
    changed = false
    for each reachable n != entry:
        newDom = {n} union intersection(Dom[p] for p in Pred(n))
        if newDom != Dom[n]:
            Dom[n] = newDom
            changed = true
until not changed
```

Khởi tạo tập lớn cho các nút khác entry giúp phép lặp **thu hẹp** dần các khả năng thống trị. Với vòng lặp trong CFG, các kết quả có thể cần nhiều lượt cập nhật trước khi ổn định.

Thuật toán lặp này rất phù hợp để học và kiểm tra CFG nhỏ. Với CFG quy mô lớn, công cụ biên dịch có thể dùng các thuật toán tìm dominator hiệu quả hơn (chẳng hạn họ thuật toán Lengauer–Tarjan) tùy yêu cầu về hiệu năng và biểu diễn.

**Lưu ý:** ở đây ta đang tính **dominator của các nút CFG**, không mô phỏng chạy Java với đầu vào cụ thể. Một nhánh có vẻ hiếm xảy ra vẫn được tính nếu CFG xem nó là đường đi khả thi. Khi phân tích chứng minh rằng một nhánh là bất khả thi, kết quả trên đồ thị được tinh chỉnh có thể khác.

## 5. Cây thống trị (dominator tree) nói lên điều gì?

Từ cột `idom` phía trên, tạo các cạnh cha–con:

```text
B0
└── B1
    ├── B2
    ├── B3
    └── B4
        └── B5
```

Mỗi nhánh từ gốc tới nút cho biết **chuỗi các dominator** của nút đó. Chẳng hạn đường trên cây tới `B5` là `B0 → B1 → B4 → B5`, nên đúng bốn nút này là các thành viên của `Dom(B5)`.

Đừng nhầm **cạnh trong dominator tree** với **cạnh của CFG**:

- CFG có các cạnh `B2 → B4` và `B3 → B4`.
- Dominator tree có cạnh `B1 → B4` vì `B1` là immediate dominator của `B4`.

Không nhất thiết tồn tại cạnh CFG trực tiếp giữa một nút và immediate dominator của nó. Dominator tree trả lời **“phải đi qua những điểm nào?”**, còn CFG trả lời **“có thể chuyển điều khiển trực tiếp đến đâu?”**.

### Câu hỏi kiểm chứng nhanh

1. `B2` có thống trị `B5` không? Không: đường qua `B3` cũng tới `B5`.
2. `B1` có thống trị `B4` không? Có: cả hai nhánh từ điều kiện đi tới `B4`.
3. `B4` có thống trị `B1` không? Không: `B1` được đi tới trước `B4`.
4. Một nút có thể có hai immediate dominator không? Không, với giả định CFG một entry và chỉ xét reachable nodes.

## 6. Dominance hỗ trợ nhận diện vòng lặp

Xét phương thức:

```java
static int sumPositive(int[] values) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            sum += values[i];
        }
    }
    return sum;
}
```

Một CFG giản lược:

```text
L0: sum=0; i=0
         |
         v
L1: i < values.length ? <----------+
       /     \                    |
    true     false                |
     v         v                  |
L2: values[i]>0?  L5: return sum  |
    /       \                     |
  true     false                  |
    v        |                    |
L3: sum += values[i]              |
    \        /                    |
     v      v                     |
      L4: i++ --------------------+
```

Đường `L4 → L1` là **cạnh ngược (back edge)** trong nghĩa dùng cho CFG: đích `L1` **thống trị** nguồn `L4`. Trên mọi đường tới `L4`, chương trình phải qua điều kiện vòng lặp ở `L1`. Cạnh ngược như vậy giúp nhận diện một **natural loop** có header `L1` với các nút lặp `L1, L2, L3, L4`.

Chú ý:

- `L1` thống trị `L2`, `L3`, `L4` và `L5` (trong CFG giản lược này).
- `L2` **không** thống trị `L5`, vì vòng lặp có thể không thực hiện lần nào.
- `L3` **không** thống trị `L4`, vì điều kiện `values[i] > 0` có thể sai.
- `L4` **không** thống trị `L1`, vì có đường từ entry đến `L1` trước lần lặp đầu tiên.

Không phải mọi vòng trong CFG đều là natural loop có một header thống trị tất cả phần thân. Một **vòng không khả quy (irreducible loop)** có thể có nhiều đường vào; các công cụ cần thuật toán bổ sung để xử lý. Ngoài ra, Java có `break`, `continue`, `return` và ngoại lệ làm cho CFG thực tế phức tạp hơn sơ đồ học tập.

### Sự khác nhau giữa “header thống trị body” và “body luôn chạy”

Header của vòng lặp có thể bắt buộc xuất hiện trên đường đến body, nhưng **body không nhất thiết chạy**. `L1` thống trị `L2`, còn chiều ngược lại sai. Sự bất đối xứng này rất quan trọng khi tìm nơi an toàn để đặt một phép kiểm tra hoặc khi xác định liệu một biến có chắc chắn được khởi tạo bởi vòng lặp hay không.

## 7. Dominance là nền tảng của SSA và quan hệ định nghĩa–sử dụng

Trong biểu diễn **Static Single Assignment (SSA)**, mỗi phiên bản biến được gán một lần. Một nguyên tắc trực giác là định nghĩa cung cấp giá trị phải hiện diện hợp lệ trên mọi đường đến nơi dùng; với SSA, định nghĩa của một giá trị thông thường **thống trị** lần sử dụng giá trị đó. Các đối số của `φ` được xét theo **cạnh predecessor tương ứng**, nên có quy tắc đặc biệt.

Trở lại phương thức `finalPrice`:

```java
int price;
if (premium) {
    price = amount - 10;
} else {
    price = amount;
}
return Math.max(price, 0);
```

Dạng SSA khái niệm:

```text
B1: if premium goto B2 else B3

B2: price_1 = amount - 10
    goto B4

B3: price_2 = amount
    goto B4

B4: price_3 = phi(B2:price_1, B3:price_2)
    return max(price_3, 0)
```

`price_1` được tạo ở `B2`, `price_2` ở `B3`; không định nghĩa nào trong hai định nghĩa **thống trị B4**. Phép `φ` ở `B4` hợp nhất **theo đường đi được chọn** thành `price_3`. Định nghĩa `price_3` đứng trước lời dùng trong cùng block và cung cấp một giá trị hợp lệ bất kể nhánh nào trước đó chạy.

`φ` là ký pháp của IR, **không phải lời gọi phương thức Java sẽ chạy**. Trong bytecode JVM, trình biên dịch thường diễn đạt lựa chọn giá trị bằng các lệnh ghi/nạp biến và chuyển điều khiển; không cần có opcode `phi`.

### Dominance frontier: nơi các đường giá trị bắt đầu gặp nhau

Về mặt trực giác, **dominance frontier** của nút `d` là những điểm mà ảnh hưởng của nhánh đi qua `d` gặp một đường khác, nên `d` không còn thống trị điểm nhập đó.

Với đồ thị có thể có vòng lặp, định nghĩa thường dùng là:

```text
DF(d) = { y | tồn tại p thuộc Pred(y):
                d dom p
                và d không strictly-dominate y }
```

Trong ví dụ hình thoi:

```text
DF(B2) = {B4}
DF(B3) = {B4}
DF(B1) = {}
```

Tại `B4`, `B2` thống trị predecessor `B2` (bản thân nó), nhưng `B2` không strictly dominate `B4` vì có đường đến `B4` qua `B3`; tương tự đối với `B3`. Do đó `B4` là nơi tự nhiên để cân nhắc đặt phép `φ` cho biến được gán ở hai nhánh.

Trong các thuật toán SSA, người ta dùng *iterated dominance frontier* kết hợp tập vị trí định nghĩa để xác định nơi cần đặt các `φ`. **Không phải mọi nút nằm trong frontier đều tự động cần `φ` cho mọi biến**; kết quả còn phụ thuộc biến nào được định nghĩa và có giá trị sống (*liveness*) tại điểm nối hay không.

### Vòng lặp cũng có thể cần `φ`

```java
int i = 0;
while (i < limit) {
    i++;
}
use(i);
```

Khái niệm SSA:

```text
entry:  i_0 = 0
header: i_1 = phi(entry:i_0, backedge:i_2)
        if i_1 < limit goto body else exit
body:   i_2 = i_1 + 1
        goto header
exit:   use(i_1)
```

Header nhận giá trị ban đầu từ entry và giá trị mới từ cạnh quay lại. Nếu không hợp nhất hai nguồn đó, phân tích lặp có thể dùng sai phiên bản biến. Đây là lý do dominance, back edge và SSA thường được học cùng nhau.

## 8. Dominance giúp suy luận điều kiện bảo vệ như thế nào?

### 8.1. Guard với early return: an toàn khi kết hợp thông tin nhánh

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

CFG giản lược:

```text
        G0: entry
            |
            v
     G1: input == null?
        /           \
      true          false
       |              |
 G2: return 0    G3: input.length()
       |              |
       +------> G4: exit
```

`G1` thống trị `G3`: mọi đường từ entry tới lời gọi đều đi qua phép kiểm tra. Tuy nhiên, để chứng minh lời gọi an toàn còn phải biết **chỉ nhánh false của `input == null` mới tới G3**. Phân tích luồng dữ liệu gắn trạng thái `NON_NULL` cho `input` trên cạnh false, rồi chuyển trạng thái tới `G3`.

Tóm tắt:

```text
Dominance:       G1 xuất hiện trên mọi đường tới G3.
Thông tin nhánh: đến G3 chỉ bằng cạnh (input != null).
Data-flow:       input tại G3 là NON_NULL.
Kết luận:        input.length() an toàn về null trong ví dụ.
```

Ở đây chúng ta còn ngầm dùng tính chất `input` là biến tham số cục bộ và **không bị gán lại** giữa kiểm tra và lời gọi. Đối với trường mutable hoặc đối tượng dùng chung giữa các thread, cần kiểm tra thêm side effect và mô hình đồng thời.

### 8.2. Một kiểm tra có thống trị lời dùng vẫn có thể không bảo vệ được

```java
static int unsafeLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length(); // Có thể NullPointerException
}
```

Nút điều kiện vẫn thống trị `input.length()`, nhưng **cả nhánh true lẫn false** cùng đến lời gọi. Trên nhánh true, `input` là `NULL`; sau khi hợp nhất, trạng thái có thể là `MAYBE_NULL`. Do đó, suy luận “đã có kiểm tra null ở phía trên nên an toàn” là sai.

### 8.3. Phải kiểm tra đúng biến và đúng giá trị

```java
class Holder {
    String value;

    int size(String value) {
        if (value == null) {
            return 0;
        }
        return this.value.length(); // Trường chưa được kiểm tra
    }
}
```

Phép kiểm tra `value == null` thống trị lời dùng, nhưng chỉ cập nhật trạng thái **tham số `value`**. `this.value` là **trường khác symbol**, có thể đang `null`. Dominance trên CFG đúng vẫn không sửa được một phép phân giải tên/alias sai.

### 8.4. Điều kiện bảo mật: cần kiểm tra điều gì?

```java
void perform(String userInput) {
    if (!isAllowed(userInput)) {
        return;
    }
    sensitiveOperation(userInput);
}
```

Nếu `isAllowed` thực sự kiểm tra đúng điều kiện cần bảo vệ và biến không bị thay đổi trước lời gọi, mọi đường tới `sensitiveOperation` đều đi qua phép kiểm tra và qua nhánh được phép. Nhưng **dominance chỉ nói về đường đi**; nó không chứng minh `isAllowed` là trình xác thực đúng, hay dữ liệu đã được loại bỏ mọi nguy cơ. Đối với SQL injection, ví dụ, kiểm tra quyền truy cập không thay thế truy vấn tham số hóa.

Một lỗi phổ biến khác:

```java
void performUnsafe(String userInput) {
    if (isAllowed(userInput)) {
        audit(userInput);
    }
    sensitiveOperation(userInput); // Vẫn tới được khi !isAllowed
}
```

Nút gọi `isAllowed` nằm trên đường đến `sensitiveOperation` nhưng nhánh từ chối **không chặn** thao tác nhạy cảm. Phải phân biệt *presence of a check* với *enforcement of a check*.

## 9. Post-dominance và phụ thuộc điều khiển

**Post-dominance** xét các đường theo hướng ngược với dominance:

> Nút `p` **post-dominate** nút `n` nếu mọi đường từ `n` tới **exit thích hợp** đều đi qua `p`.

Trong CFG hình thoi không có lối ra khác ở mục 2, `B4` post-dominate `B1`, `B2` và `B3`: từ ba nút ấy, mọi đường kết thúc bình thường đều phải tới `B4`. Ngược lại, `B2` không post-dominate `B1` do có nhánh qua `B3`.

Phân biệt:

| Quan hệ | Xét những đường nào? | Câu hỏi |
| --- | --- | --- |
| `d dom n` | Từ **entry đến n** | “Muốn đến `n` có buộc qua `d` không?” |
| `p postdom n` | Từ **n đến exit** | “Sau `n`, muốn kết thúc có buộc qua `p` không?” |
| **Control dependence** | Nhánh quyết định nút khác có chạy không | “Sự thật/giả của điều kiện nào quyết định việc đi đến thao tác này?” |

Các phép phân tích **phụ thuộc điều khiển** (*control dependence*) thường được suy ra từ CFG và post-dominator. Ví dụ ở `if (premium)`, lệnh gán trong `B2` chỉ chạy nếu nhánh true được chọn; lệnh trong `B3` phụ thuộc nhánh false. Điểm nối `B4` ở cả hai nhánh nên không phụ thuộc vào quyết định chọn true hay false theo cách tương tự.

### Lưu ý về exit, exception và vòng lặp vô hạn

Nếu phương thức có nhiều `return`, công cụ có thể thêm exit tổng hợp. Với ngoại lệ không được xử lý, cần quyết định có nối đường thoát bằng ngoại lệ tới exit đó hay không. Với nút mà từ đó có thể lặp vô hạn **không tới exit**, định nghĩa post-dominance phải được áp dụng theo quy ước về những đường kết thúc và tập nút có thể tới exit; công cụ có thể dùng các biến thể để tránh kết luận không hữu ích.

Vì vậy, khi hai công cụ đưa ra post-dominator/control dependence khác nhau, hãy so sánh **CFG và chính sách xử lý exceptional/nonterminating paths** trước khi kết luận một công cụ sai.

## 10. Những cạnh CFG dễ bị bỏ sót khi tính dominance Java

### 10.1. Short-circuit trong `&&` và `||`

```java
if (service != null && service.isReady()) {
    service.execute();
}
```

Java chỉ gọi `service.isReady()` khi `service != null` là true. Đây là một phần của **luồng điều khiển bên trong biểu thức điều kiện**. CFG dùng cho phân tích null phải phản ánh cạnh short-circuit; nếu coi `&&` như hai toán hạng luôn được đánh giá thì có thể báo sai nguy cơ dereference.

### 10.2. `switch` và các nhánh hợp lưu

```java
int mode = obtainMode();
switch (mode) {
    case 1 -> runA();
    case 2 -> runB();
    default -> runDefault();
}
afterSwitch();
```

Với `switch` theo cú pháp mũi tên, ba nhánh riêng có thể hợp lại trước `afterSwitch()` (nếu không có return/throw từ nhánh). Không nhánh riêng nào thống trị `afterSwitch()`; nút dispatch của `switch` có thể thống trị nó. Cần xét cả nhánh default và những trường hợp hoàn tất đột ngột.

### 10.3. Ngoại lệ và `finally`

```java
static void write(java.io.Writer writer, String value)
        throws java.io.IOException {
    try {
        writer.write(value);
    } finally {
        System.out.println("done");
    }
}
```

Lời gọi `writer.write(value)` có thể hoàn tất bình thường hoặc ném ngoại lệ. `finally` được thực hiện khi rời `try` theo những cách phù hợp với ngữ nghĩa Java, nhưng thứ tự lệnh và đường đi ngoại lệ khác với trường hợp tuyến tính đơn giản. Nếu bỏ các exceptional edges, bộ phân tích có thể kết luận sai rằng một thao tác dọn dẹp được đi qua hoặc bị bỏ qua.

Đối với `try-with-resources`, compiler còn sinh logic đóng tài nguyên và xử lý *suppressed exceptions*. Dominance ở mức bytecode có thể trông khác so với biểu diễn AST có những cấu trúc Java cấp cao này.

### 10.4. `break`, `continue`, `return` và đường chết

`break` có thể thoát vòng sớm; `continue` có thể bỏ qua phần cuối thân vòng; `return` có thể bỏ qua nhiều nút phía sau. Những đường đi đó làm thay đổi tập predecessor và vì vậy thay đổi tập dominator.

Đối với mã **không thể đạt tới entry**, hãy báo rõ đó là mã unreachable, không âm thầm gộp vào bảng `Dom` của các nút reachable.

### 10.5. Lời gọi phương thức, callback và đa hình

CFG nội bộ một phương thức thường biểu diễn lời gọi như một nút/cạnh tóm tắt và có thể thêm đường ngoại lệ. Khi cần suy luận qua nhiều phương thức, bộ phân tích phải cân nhắc **call graph**, các triển khai override, callback và phản xạ. Quan hệ dominance trong một CFG nội thủ tục **không tự động** nói lên mọi đường đi ở toàn bộ chương trình.

## 11. Dominance có thể chứng minh gì và chưa thể chứng minh gì?

| Câu hỏi | Dominance giúp gì? | Cần kết hợp gì? |
| --- | --- | --- |
| “Kiểm tra có luôn được thực hiện trước lời dùng?” | Xác định nút kiểm tra có thống trị nút dùng không | Cạnh true/false và giá trị trên cạnh |
| “Biến đã chắc chắn được gán?” | Xác định định nghĩa đơn lẻ có bắt buộc xuất hiện trước use không | Definite assignment, hợp nhất các định nghĩa theo nhánh, SSA |
| “Vòng lặp có header nào?” | Back edge khi header thống trị nguồn cạnh | Phát hiện natural loop, xử lý irreducible CFG |
| “Nhánh nào quyết định một lệnh có chạy?” | Dùng cấu trúc CFG và dominator như ngữ cảnh | Post-dominator và control dependence |
| “Dữ liệu không tin cậy có đến sink?” | Nhận biết checkpoint bắt buộc trên đường tới sink | Taint analysis, alias, side effect, call graph và sanitizer chính xác |
| “Một cảnh báo là false positive?” | Chứng minh đường đi bắt buộc hoặc không thể đi qua một nút | Bằng chứng về điều kiện, kiểu, hợp đồng, trạng thái tại sink |
| “Một lệnh có thể chuyển lên trước nhánh?” | Kiểm tra cấu trúc đường đi và các định nghĩa liên quan | Phụ thuộc dữ liệu, hiệu ứng phụ, ngoại lệ, tính quan sát được |

Tóm lại, dominance là một **mệnh đề về vị trí trên đường đi**, không tự chứng minh một biến khác `null`, một phép gán không có side effect hay một lời gọi bảo mật là đúng.

Đây cũng là cách giải thích kết quả phân tích tĩnh một cách có trách nhiệm: không nói “rule phát hiện sai” chỉ vì đã thấy một dòng kiểm tra phía trên; cần xác minh **đúng nút CFG, đúng nhánh và đúng symbol**. Ngược lại, không có cảnh báo không bảo đảm công cụ đã mô hình hóa đủ mọi đường đi hoặc thư viện liên quan.

## 12. Một thuật toán luyện tập tìm `idom` và frontier

Sau khi tính `Dom(n)`, có thể tìm `idom(n)` bằng cách xét các strict dominator của `n`. `idom(n)` là strict dominator **gần n nhất**: mọi strict dominator khác của `n` đều thống trị `idom(n)`.

Với `B5`:

```text
StrictDom(B5) = {B0, B1, B4}
B0 dom B1, B1 dom B4
=> idom(B5) = B4
```

Với `B4`:

```text
StrictDom(B4) = {B0, B1}
B0 dom B1
=> idom(B4) = B1
```

Để thực hành frontier mà không cần hiện thực compiler, làm các bước:

1. Với mỗi nút `y` có **từ hai predecessor trở lên**, xem từng predecessor `p`.
2. Với một ứng viên `d`, kiểm tra `d dom p`.
3. Nếu `d` **không strictly dominate y**, đưa `y` vào `DF(d)`.
4. Với CFG có vòng lặp, vẫn phải kiểm tra nút quay lại như một điểm frontier; định nghĩa không chỉ áp dụng cho các join có hai nhánh nhìn thấy rõ.

Đối với `B4` có predecessor `B2` và `B3`:

| Ứng viên `d` | `d dom B2` hoặc `d dom B3`? | `d strict-dom B4`? | `B4 ∈ DF(d)`? |
| --- | --- | --- | --- |
| `B0` | Có | Có | Không |
| `B1` | Có | Có | Không |
| `B2` | Có, qua `B2` | Không | Có |
| `B3` | Có, qua `B3` | Không | Có |

Trong các đồ thị không có cạnh đặc biệt khác, kết quả khớp với ví dụ `DF(B2) = DF(B3) = {B4}`. Bảng trên giúp kiểm tra một cách cơ học thay vì chỉ nhìn sơ đồ và đoán điểm nhập.

## 13. Thực hành trọn vẹn với Java và công cụ phân tích tĩnh

### 13.1. Chuẩn bị một tệp Java có hai tình huống

Tạo `DominanceLab.java`:

```java
public final class DominanceLab {
    private DominanceLab() {}

    static int finalPrice(int amount, boolean premium) {
        int price;
        if (premium) {
            price = amount - 10;
        } else {
            price = amount;
        }
        return Math.max(price, 0);
    }

    static int safeLength(String input) {
        if (input == null) {
            return 0;
        }
        return input.length();
    }

    static int unsafeLength(String input) {
        if (input == null) {
            System.out.println("missing");
        }
        return input.length();
    }

    public static void main(String[] args) {
        System.out.println(finalPrice(50, true));  // 40
        System.out.println(finalPrice(50, false)); // 50
        System.out.println(safeLength(null));      // 0
        // unsafeLength(null); // Bỏ comment để quan sát NPE
    }
}
```

Với JDK đã cài:

```bash
javac DominanceLab.java
java DominanceLab
javap -c -p DominanceLab
```

Hai lệnh đầu biên dịch và chạy ví dụ; `javap` giúp quan sát các lệnh rẽ nhánh ở bytecode. Địa chỉ offset bytecode có thể khác theo phiên bản trình biên dịch; khi vẽ CFG từ bytecode, dùng các target rẽ nhánh và luồng fall-through thực tế thay vì đoán theo số dòng Java.

### 13.2. Phiếu thực hành

**Bài 1 — Dựng CFG.** Vẽ CFG của `finalPrice` với entry, điều kiện, hai block gán, điểm nối, exit. Ghi rõ mọi cạnh và điều kiện cạnh.

**Bài 2 — Tính dominance.** Lập bảng `Dom(n)` và `idom(n)` cho các block; kiểm tra bằng phương trình giao predecessor. Lý giải vì sao không block gán nào thống trị điểm `return`.

**Bài 3 — SSA.** Viết `price_1`, `price_2` và `price_3 = phi(...)` ở vị trí hợp lệ. Chỉ rõ điều kiện mỗi toán hạng được chọn.

**Bài 4 — Tìm guard thật.** Vẽ CFG cho `safeLength` và `unsafeLength`; với mỗi lời gọi `length()`, cho biết nút kiểm tra có thống trị lời gọi hay không, sau đó thêm thông tin true/false để suy ra nullness tại lời gọi.

**Bài 5 — Vòng lặp.** Dựng CFG `sumPositive` ở mục 6, tìm cạnh ngược và tập nút của natural loop. Nêu rõ vì sao body không thống trị câu lệnh `return` sau vòng.

**Bài 6 — Đọc kết quả công cụ.** Nếu trong dự án đã có PMD, Error Prone, SpotBugs hoặc một công cụ phân tích Java khác, dùng **đúng cấu hình đang bật** để quét ví dụ hoặc mô-đun tương ứng. Ghi tên, phiên bản, phạm vi, rule ID và vị trí cảnh báo **thực sự xuất hiện**. Đối chiếu một cảnh báo với CFG tự dựng; nếu công cụ không báo, ghi nhận giới hạn/bộ quy tắc hiện tại, không tự dựng báo cáo hay rule ID giả.

**Bài 7 — Khả năng tái lập.** Khi đưa việc quét vào IDE/build/CI, ghi JDK, phiên bản công cụ, classpath, rule set, commit và cách xử lý mã sinh tự động. So sánh báo cáo giữa các môi trường chỉ khi phạm vi và cấu hình tương đương.

### 13.3. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng đạt yêu cầu |
| --- | --- |
| CFG chính xác | Có entry, exit, cạnh true/false và điểm join |
| Dominator | Tính đúng `Dom(B4) = {B0,B1,B4}` theo CFG mẫu |
| Immediate dominator | Vẽ đúng cạnh cây `B1 → B4` và `B4 → B5` |
| Loop | Chỉ ra back edge theo quy tắc header thống trị nguồn |
| SSA/frontier | Đặt `φ` ở điểm nối và gắn đúng toán hạng theo predecessor |
| Guard/nullness | Phân biệt “check thống trị use” với “nhánh đi đến use bảo đảm non-null” |
| Cảnh báo công cụ | Có cấu hình, đường đi và bằng chứng thực tế để phân loại |

## 14. Các sai lầm dễ gặp

1. **Nhầm dominance với thứ tự mã nguồn:** dòng nằm trước không có nghĩa nó nằm trên mọi đường tới dòng sau.
2. **Nhầm CFG và dominator tree:** cạnh cha–con của cây là quan hệ điểm bắt buộc đi qua, không phải cạnh chuyển điều khiển trực tiếp.
3. **Cho rằng nhánh true thống trị điểm join:** khi nhánh false cũng tới join, nhánh true không thống trị điểm đó.
4. **Dùng sự hiện diện của điều kiện làm bằng chứng an toàn:** phải xem nhánh nào đi tiếp và trạng thái dữ liệu nào được mang theo.
5. **Bỏ qua trường hợp vòng lặp 0 lần:** body không được bảo đảm đã thực thi trước lệnh sau vòng.
6. **Bỏ exceptional edges:** một lời gọi có thể ném ngoại lệ và làm thay đổi đường đi, nhất là với `try`/`finally`.
7. **Cho rằng `φ` được thực thi như phương thức Java:** `φ` là phép hợp nhất của IR dùng khi xây SSA.
8. **Xếp cảnh báo chưa hiểu thành false positive:** phải có bằng chứng rằng đường đi nguy hiểm là bất khả thi hoặc tác động đã được loại trừ.
9. **Suy luận xuyên phương thức chỉ bằng CFG cục bộ:** override, callback, reflection và thư viện ngoài cần thêm call graph/mô hình tương ứng.

## 15. Câu hỏi tự kiểm tra

1. Nếu `A` nằm trước `B` trong tệp Java, điều kiện nào đủ để nói `A dom B` trên CFG? Trường hợp `if/else` nào phản ví dụ?
2. Vì sao `Dom(entry) = {entry}` và vì sao `Dom(n)` luôn chứa `n` đối với nút reachable?
3. Trong CFG hình thoi, `B2` và `B3` có thống trị `B4` không? Nút nào là `idom(B4)`?
4. Khi nào một cạnh `u → v` được xem là back edge theo dominance, và nó gợi ý điều gì về natural loop?
5. Vì sao `if (text == null) return;` thường bảo vệ `text.length()`, nhưng `if (text == null) log();` thì không?
6. Vì sao `price_1` từ một nhánh không thể thay thế trực tiếp `price_3 = phi(...)` tại điểm join của SSA?
7. `DF(B2)` trong CFG `finalPrice` chứa nút nào? Nó nói lên điều gì về nơi giá trị từ các nhánh gặp nhau?
8. Dominance khác post-dominance ở hướng đường đi như thế nào? Khi có `return` sớm và ngoại lệ, bạn cần làm rõ điều gì?
9. Một null check thống trị lời gọi trên trường của đối tượng, nhưng cảnh báo vẫn đúng: những giả thuyết nào liên quan đến symbol, alias, side effects hoặc đồng thời cần kiểm tra?
10. Khi báo cáo IDE và CI không giống nhau, những khác biệt về CFG, bytecode, dependency, rule set và phiên bản nào cần xác minh trước?

**Ghi nhớ:** `d dom n` nghĩa là **mọi đường từ entry đến `n` phải qua `d`**. Đây là một bảo đảm về **cấu trúc đường đi**; muốn suy luận đúng về giá trị, tính an toàn hoặc lỗ hổng, còn cần thông tin về **nhánh đã chọn, dữ liệu, symbol, tác dụng phụ và mô hình chương trình**. Khi ghép dominance với CFG, SSA và phân tích luồng dữ liệu, bạn có cơ sở vững chắc để đọc và kiểm chứng cảnh báo phân tích tĩnh trong dự án Java.
