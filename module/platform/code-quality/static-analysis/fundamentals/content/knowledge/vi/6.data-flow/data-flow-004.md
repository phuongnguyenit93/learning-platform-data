# Chuỗi định nghĩa–sử dụng (def-use) và lần gán bị ghi đè

## Mục tiêu học tập

Một chương trình Java có thể biên dịch và chạy thành công nhưng vẫn chứa các phép gán không đem lại tác dụng, đọc nhầm giá trị hoặc sử dụng dữ liệu chưa được kiểm tra. Để phát hiện những tình huống này, phân tích tĩnh theo dõi **giá trị được tạo ở đâu, đi theo đường điều khiển nào và được đọc ở đâu**. Hai khái niệm nền tảng là **định nghĩa–sử dụng** (*definition–use*, viết tắt **def-use**) và **phép gán bị ghi đè trước khi được dùng** (*overwritten assignment*, thường gọi là **dead store** khi giá trị đã gán không còn được quan sát).

Sau bài học, bạn có thể:

- Phân biệt một **định nghĩa** (*definition/def*) với một **lần sử dụng** (*use*) của biến trong biểu thức Java hoặc biểu diễn trung gian.
- Xác định quan hệ **def-use** và **use-def**, kể cả khi nhiều phép gán có thể tới cùng một điểm đọc sau nhánh `if` hoặc vòng lặp.
- Vận dụng phân tích **reaching definitions** và **live variables** để giải thích vì sao một phép gán bị ghi đè hoặc không còn cần thiết.
- Phân biệt phép gán thừa với phép tính hay lời gọi có **tác dụng phụ**, ngoại lệ hoặc ảnh hưởng quan sát được.
- Đọc cảnh báo kiểu *dead store*, đánh giá *false positive*, viết ca kiểm thử và xử lý phát hiện trong IDE, build, CI của dự án Java.

Bài học thuộc chương **Luồng dữ liệu** của học phần phân tích tĩnh mã nguồn và bytecode Java. Các thuật ngữ def-use, reaching definitions và liveness được trình bày trên biến cục bộ và mã trung gian trước, sau đó mở rộng đến tham chiếu đối tượng, bytecode và việc phân tích qua phương thức.

## 1. Định nghĩa, sử dụng và ghi đè là gì?

### 1.1. Định nghĩa (*def*)

Một **định nghĩa** là thao tác tạo hoặc gán giá trị mới cho một vị trí lưu trữ được phân tích. Trong trường hợp đơn giản với biến cục bộ Java, các thao tác này bao gồm khởi tạo biến, phép gán, tăng/giảm giá trị hoặc tham số được nhận tại điểm vào phương thức.

```java
static int calculate(int input) { // input có giá trị khi phương thức được gọi
    int price = 100;              // d1: định nghĩa price
    price = input + 20;           // d2: định nghĩa mới cho price
    return price;                 // u1: sử dụng price
}
```

Để tiện phân tích, mỗi vị trí định nghĩa được gắn nhãn riêng **d1**, **d2**. Tại lệnh `return price`, giá trị đến từ **d2** trên đường thực thi bình thường của phương thức; d1 đã bị gán đè và không có điểm đọc nào ở giữa.

Lưu ý: thuật ngữ *definition* trong phân tích luồng dữ liệu có nghĩa rộng hơn câu lệnh khai báo biến của Java. Phép `price = input + 20` là **định nghĩa mới** dù không khai báo một biến Java mới.

### 1.2. Sử dụng (*use*)

Một **lần sử dụng** xuất hiện khi lệnh **đọc giá trị hiện tại** của một biến để tính biểu thức, kiểm tra điều kiện, truyền đối số, ghi dữ liệu hoặc trả về.

```java
int count = 3;             // d1: định nghĩa count
int doubled = count * 2;   // u1: đọc count; d2: định nghĩa doubled
if (doubled > 5) {         // u2: đọc doubled
    System.out.println(count); // u3: đọc count
}
```

Có hai loại thường gặp trong phân tích dữ liệu truyền thống:

- **c-use (*computational use*)**: dùng giá trị trong tính toán hoặc thao tác, như `count * 2`, truyền tham số, `return count`.
- **p-use (*predicate use*)**: dùng giá trị để quyết định điều kiện hoặc nhánh, như `if (doubled > 5)` hay điều kiện vòng lặp. Một số mô hình gắn p-use với **cạnh CFG** thay vì nút.

Cách phân loại c-use/p-use hữu ích khi thiết kế kiểm thử theo tiêu chí *all-defs/all-uses*, nhưng không nên nhầm nó với quy tắc cú pháp bắt buộc của ngôn ngữ Java.

### 1.3. Đọc và ghi có thể cùng xuất hiện trong một lệnh

```java
int total = 10; // d1
total += 5;     // u1: đọc total cũ, sau đó d2: ghi total mới
total++;        // u2: đọc total cũ, sau đó d3: ghi total mới
return total;   // u3
```

Lệnh `total += 5` tương đương về ý tưởng với `total = total + 5` đối với biến cục bộ kiểu `int` trong ví dụ. Nó **vừa sử dụng vừa định nghĩa** `total`. Vì vậy, không thể coi mọi phép gán là hành động chỉ ghi mà không đọc.

Với biểu thức phức tạp hơn, thứ tự đánh giá và các tác dụng phụ của Java rất quan trọng. Khi phân tích thực tế, công cụ thường hạ biểu thức thành nhiều thao tác trong biểu diễn trung gian (IR) để biết điểm đọc/ghi chính xác.

## 2. Chuỗi def-use và use-def

Một **liên kết def-use** nối một phép định nghĩa `d` với một lần sử dụng `u` nếu tồn tại **đường điều khiển khả thi theo mô hình** từ `d` tới `u` mà trên đoạn đường đó biến **không bị định nghĩa lại trước khi `u` đọc**.

Nói cách khác, giá trị được tạo tại `d` có thể là giá trị mà `u` quan sát.

Hai cách truy vấn có hướng ngược nhau:

| Khái niệm | Đi từ đâu tới đâu? | Câu hỏi |
| --- | --- | --- |
| **Def-use chain** | Từ một định nghĩa `d` tới các lần đọc `u` có thể nhận giá trị của `d` | “Giá trị được gán ở đây có thể được đọc tại những chỗ nào?” |
| **Use-def chain** | Từ một lần đọc `u` quay về các định nghĩa `d` có thể cấp giá trị | “Giá trị đọc ở đây có thể do phép gán nào tạo ra?” |

Với mã:

```java
int fee = 10;          // d1
int amount = fee + 5;  // u1 đọc fee; d2 gán amount
fee = 20;              // d3
return amount + fee;   // u2 đọc amount; u3 đọc fee
```

Ta có:

- **Def-use của `fee` tại d1:** d1 → u1. Nó **không** tới u3 vì d3 đã ghi đè.
- **Def-use của `fee` tại d3:** d3 → u3.
- **Use-def của `fee` tại u1:** chỉ d1.
- **Use-def của `fee` tại u3:** chỉ d3.
- **Def-use của `amount` tại d2:** d2 → u2.

Một biến có thể xuất hiện nhiều lần trong nguồn nhưng **từng phép định nghĩa có “vòng đời” khác nhau**. Phân tích def-use quan tâm giá trị của từng lần gán, không chỉ tên biến.

## 3. Ví dụ có nhánh: một lần đọc nhận giá trị từ nhiều định nghĩa

Xét phương thức tính số tiền phí cơ bản:

```java
static int calculateFee(int base, boolean vip) {
    int fee = 10;             // d1

    if (vip) {
        fee = 0;              // d2
    }

    int amount = base + fee;  // u1: đọc fee; d3: định nghĩa amount
    fee = 99;                 // d4: ghi đè fee
    return amount;            // u2: đọc amount
}
```

Cùng một vị trí đọc `fee` tại u1 có thể quan sát hai giá trị:

- Nếu `vip == false`: d1 → u1, nên `fee = 10`.
- Nếu `vip == true`: d1 được thực hiện, nhưng d2 ghi đè trước u1; do đó d2 → u1, nên `fee = 0`.

Mặc dù d1 bị ghi đè **trên nhánh VIP**, d1 **vẫn cần thiết trên nhánh không phải VIP**. Không được xóa d1 chỉ vì thấy một phép gán khác vào cùng biến.

Ngược lại, d4 (`fee = 99`) không có lần đọc `fee` nào sau đó trên đường thực thi bình thường: phương thức chỉ trả về `amount`. Với biến cục bộ `int` và phép gán hằng không có tác dụng phụ, đây là **dead store** có thể loại bỏ.

### 3.1. Dựng CFG ở mức khối cơ bản

Có thể biểu diễn phương thức bằng các khối:

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: fee = 10 (d1)<br/>if vip"]
    B1 -->|true| B2["B2: fee = 0 (d2)"]
    B1 -->|false| B3["B3: amount = base + fee (u1, d3)<br/>fee = 99 (d4)<br/>return amount (u2)"]
    B2 --> B3
    B3 --> X([Exit])
```

Tại điểm vào B3, có hai **tiền nhiệm**: B1 và B2. Để xác định định nghĩa nào có thể tới u1, bộ phân tích phải hợp nhất thông tin từ cả hai nhánh.

| Điểm đọc | Các định nghĩa có thể tới | Giải thích |
| --- | --- | --- |
| u1: đọc `fee` ở `base + fee` | d1 hoặc d2 | d1 trên nhánh `vip == false`, d2 trên nhánh `vip == true` |
| u2: đọc `amount` tại `return` | d3 | Không có phép gán `amount` khác |
| Sau d4, trước `return` | d4 là định nghĩa `fee` đang tới | Nhưng không còn lần sử dụng `fee` nào trước khi thoát |

**Một định nghĩa “đang tới được vị trí cuối” không có nghĩa giá trị của nó đang được dùng.** Đây là lý do cần phân biệt *reaching definitions* (định nghĩa nào có thể tới) với *liveness* (giá trị nào còn cần được đọc trong tương lai).

### 3.2. Ba thuộc tính cần giữ riêng

1. **Reachability:** Có đường điều khiển nào tới một lệnh/khối hay không?
2. **Reaching definition:** Một phép định nghĩa cụ thể có thể cung cấp giá trị tới điểm hiện tại mà không bị ghi đè dọc đường không?
3. **Liveness:** Giá trị hiện tại của một biến có khả năng được đọc trên một đường tiếp tục **trước khi biến bị gán lại** không?

Một lệnh có thể **reachable** và là định nghĩa **reaching** tại cuối phương thức nhưng vẫn là **dead store** vì giá trị không bao giờ được đọc.

## 4. Phân tích reaching definitions: các phương trình cơ bản

Để tính định nghĩa nào có thể tới một điểm, ta dùng **phân tích luồng dữ liệu tiến** (*forward data-flow analysis*) trên CFG.

Giả sử:

- `D` là tập các định nghĩa được quan tâm trong phương thức.
- `IN[B]` là tập định nghĩa có thể tới **đầu khối** B.
- `OUT[B]` là tập định nghĩa có thể tới **sau khối** B.
- `GEN[B]` là các định nghĩa cuối cùng trong B còn có thể tới cuối B.
- `KILL[B]` là các định nghĩa khác của những biến được định nghĩa lại trong B, bị các phép gán trong B loại khỏi trạng thái tới cuối khối.

Với các biến cục bộ đơn giản, không xét alias và ngoại lệ giữa các lệnh, phương trình là:

```text
IN[B]  = union(OUT[P]) với mọi predecessor P của B
OUT[B] = GEN[B] union (IN[B] - KILL[B])
```

Đây là phép hợp (*union*) vì reaching definitions là một **may-analysis**: chỉ cần có **một đường đi** cung cấp định nghĩa d đến B, d có thể nằm trong `IN[B]`.

Thông thường điểm vào phương thức được khởi tạo với các định nghĩa của tham số/giá trị đầu vào phù hợp mô hình; tập khởi tạo cụ thể phải được công cụ quy định rõ.

### 4.1. GEN/KILL trên khối đơn giản

```text
B:
    x = 1    // d1
    y = x+2  // u1, d2
    x = 3    // d3
```

Tại **cuối B**, định nghĩa `x` còn tới được là d3, không phải d1. Vì thế:

- `GEN[B]` chứa d2 và d3.
- `KILL[B]` chứa các định nghĩa khác của `x` và `y` có thể bị ghi đè khi đi qua B; cách lưu tập KILL cụ thể tùy quy ước IR.
- **Dù d1 không thuộc `GEN[B]`, nó vẫn tới u1 ngay bên trong B.** Vì thế khi tạo chuỗi def-use phải xử lý lệnh theo thứ tự trong khối, không chỉ dùng tập tại đầu/cuối khối.

Nếu một khối chứa nhiều lần gán cùng biến, phép định nghĩa cuối cùng có thể được truyền ra khỏi khối, còn những định nghĩa trước đó vẫn có thể cấp giá trị cho các lần đọc **nằm giữa**.

### 4.2. Tính từng bước trên ví dụ phí

Trong ví dụ `calculateFee`, xét riêng các định nghĩa của `fee`:

- B1 gán d1 nên sau B1: `OUT[B1] = {d1}`.
- B2 gán d2, ghi đè d1 nên sau B2: `OUT[B2] = {d2}`.
- B3 có hai tiền nhiệm; tại **đầu B3**, `IN[B3] = {d1, d2}`.
- Sau khi B3 đọc `fee` tại u1 và gán d4, tại **cuối B3**, định nghĩa của `fee` đang tới là d4.

Bảng tóm tắt:

| Khối | `IN` cho `fee` | Thao tác liên quan | `OUT` cho `fee` |
| --- | --- | --- | --- |
| B1 | Chưa có định nghĩa cục bộ `fee` | d1: `fee = 10` | {d1} |
| B2 | {d1} | d2: `fee = 0` | {d2} |
| B3 | {d1, d2} | u1 đọc `fee`, rồi d4 gán `fee = 99` | {d4} |

Tập {d1, d2} tại B3 **không có nghĩa** cả hai phép gán đều được thực thi để cung cấp giá trị u1 trong cùng một lần chạy. Nó có nghĩa **một trong hai** có thể là nguồn của lần đọc, phụ thuộc nhánh.

### 4.3. Vì sao cần điểm cố định trong vòng lặp?

```java
static int sum(int[] numbers) {
    int total = 0;                  // d1
    for (int n : numbers) {
        total = total + n;          // u1 đọc total; d2 gán total
    }
    return total;                   // u2 đọc total
}
```

Tại đầu vòng lặp, lần đầu giá trị `total` tới từ d1; các lần lặp sau tới từ d2 của **lần lặp trước**. Ở lần đọc u2 sau vòng lặp, d1 có thể tới nếu mảng rỗng, còn d2 có thể tới nếu đã lặp ít nhất một lần.

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: total = 0 (d1)"]
    B1 --> B2{"B2: còn phần tử?"}
    B2 -->|Có| B3["B3: đọc total (u1)<br/>total = total + n (d2)"]
    B3 --> B2
    B2 -->|Không| B4["B4: return total (u2)"]
    B4 --> X([Exit])
```

CFG có **cạnh quay lại** B3 → B2, nên thông tin tại B2 phụ thuộc chính kết quả của B3. Bộ phân tích thường lặp việc tính `IN/OUT` cho các khối đến khi các tập định nghĩa ổn định (**fixed point**). Do tập định nghĩa của một phương thức hữu hạn và phép hợp tăng đơn điệu trong bài toán này, thuật toán chuẩn có thể hội tụ.

Cần phân biệt **vị trí định nghĩa tĩnh d2** với **nhiều lần thực thi động** của cùng phép gán: một nhãn d2 mô tả vị trí lệnh trong chương trình, không tạo một định nghĩa tĩnh mới cho mỗi vòng lặp.

## 5. Phân tích liveness: lần gán nào có thể bị bỏ?

**Live variable analysis** là phân tích luồng dữ liệu **ngược** (*backward analysis*). Tại một điểm, biến `x` được coi là **live** nếu tồn tại đường thực thi tiếp tục mà giá trị hiện tại của `x` được đọc **trước lần ghi đè kế tiếp**.

Với biến cục bộ, công thức trên mỗi khối thường được viết:

```text
OUT[B] = union(IN[S]) với mọi successor S của B
IN[B]  = USE[B] union (OUT[B] - DEF[B])
```

Trong đó:

- `USE[B]` chứa các biến được **đọc trước khi được định nghĩa** trong B.
- `DEF[B]` chứa các biến được **định nghĩa** trong B.
- Phép hợp tương ứng với yêu cầu **có ít nhất một đường tiếp tục dùng giá trị**.

Tên `IN/OUT` ở đây là **tập biến live**, khác với `IN/OUT` trong reaching definitions vốn là **tập định nghĩa**. Hai bài toán dùng cùng ký hiệu nhưng khác miền dữ liệu và chiều truyền thông tin.

### 5.1. Từ điểm sử dụng quay ngược về phép gán

```java
static int compute() {
    int score = 5;    // d1
    score = 10;       // d2
    return score;     // u1
}
```

Bắt đầu tại `return score`, `score` là live trước u1. Đi ngược về d2, ta thấy d2 cung cấp giá trị cho u1. **Ngay trước d2**, giá trị cũ từ d1 không còn cần thiết vì d2 ghi đè trước khi có lần đọc nào. Do vậy d1 là dead store.

Bảng theo các điểm:

| Vị trí | Giá trị nào của `score` còn được đọc trong tương lai? | Kết luận |
| --- | --- | --- |
| Trước `return score` | Giá trị do d2 tạo | `score` live |
| Sau d2 | Giá trị do d2 tạo | d2 có sử dụng |
| Trước d2 | Giá trị do d1 tạo | Không live: d2 ghi đè |
| Sau d1 | Giá trị do d1 tạo | Không có lần đọc trước d2; d1 dead store |

Điều này không có nghĩa “biến `score` vô dụng”; **chỉ một lần định nghĩa d1 vô dụng** theo đường đi và quan sát được của ví dụ.

### 5.2. Định nghĩa bị ghi đè trên tất cả đường đi

```java
static int finalCount(boolean ready) {
    int count = 10;       // d1
    if (ready) {
        count = 20;       // d2
    } else {
        count = 30;       // d3
    }
    return count;         // u1
}
```

Mọi đường bình thường từ d1 tới u1 đều đi qua **d2 hoặc d3**, tức là có một định nghĩa mới của `count` trước lần đọc. Vì vậy, d1 là dead store, dù d2 và d3 không xuất hiện trong cùng một nhánh.

Ngược lại:

```java
static int finalCount(boolean ready) {
    int count = 10;       // d1
    if (ready) {
        count = 20;       // d2
    }
    return count;         // u1
}
```

Nếu `ready == false`, u1 đọc giá trị của d1. Do đó d1 **không phải dead store**. Phân tích chỉ nhìn “có phép gán sau đó vào `count`” mà bỏ qua điều kiện đường đi sẽ kết luận sai.

### 5.3. Những khái niệm thường bị nhầm

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Overwritten assignment** | Giá trị được gán lại trước khi có lần đọc liên quan trên một đường đi | `x = 1; x = 2;` |
| **Dead store** | Một phép lưu/gán tạo giá trị không được dùng theo các đường thực thi đang xét | `x = 1; x = 2; return x;` — phép gán đầu |
| **Dead code** | Đoạn mã không thể được thực thi, hoặc trong nghĩa tối ưu rộng hơn có thể bỏ mà không đổi hành vi quan sát được | Nhánh bất khả thi; phép tính thuần không được dùng |
| **Unused variable** | Tên biến không có lần đọc có ý nghĩa trong phạm vi đã kiểm tra | `int temp = 7; return 0;` |
| **Dead assignment có RHS gây hiệu ứng** | Giá trị gán không được dùng nhưng việc đánh giá vế phải có hiệu ứng phải giữ | `x = logAndFetch(); x = 2;` |

Phạm vi “dead store” có thể khác nhau giữa các công cụ. Một rule có thể chỉ báo biến cục bộ, trong khi một rule khác phân tích trường đối tượng, tài nguyên hoặc bộ nhớ thông qua alias. Khi đọc cảnh báo, phải xem **mô tả quy tắc cụ thể** thay vì suy diễn từ tên ngắn của nó.

## 6. Có thể xóa phép gán thừa trong trường hợp nào?

Xét:

```java
static int result() {
    int value = 1;
    value = 2;
    return value;
}
```

Phép gán `value = 1` có thể loại bỏ trong đoạn này nếu chỉ quan tâm hành vi của phương thức, vì:

1. `value` là biến cục bộ.
2. Không có lần đọc nào của giá trị 1.
3. `value = 1` không có tác dụng phụ hoặc ngoại lệ.
4. `value = 2` được thực thi trước mọi lần đọc `value`.

Ta có thể viết:

```java
static int result() {
    int value = 2;
    return value;
}
```

Tuy nhiên, **giá trị được ghi không dùng** chưa đủ để kết luận **toàn bộ lệnh có thể xóa**.

### 6.1. Vế phải có tác dụng phụ

```java
static int result() {
    int value = sendAuditEvent(); // Kết quả trả về bị bỏ, nhưng lời gọi có thể ghi log
    value = 2;
    return value;
}
```

Nếu xóa cả lời gọi `sendAuditEvent()`, ta có thể làm mất log, ghi cơ sở dữ liệu, thao tác I/O hoặc ngoại lệ có chủ ý. Nếu chỉ giá trị trả về là vô dụng, cách chuyển đổi có thể hợp lệ là:

```java
static int result() {
    sendAuditEvent(); // Giữ tác dụng phụ; chỉ bỏ việc lưu giá trị trả về
    return 2;
}
```

Điều này **chỉ an toàn sau khi xác nhận** việc thay đổi không phá vỡ yêu cầu về phạm vi biến, thứ tự đánh giá và các hiệu ứng liên quan. Một analyzer có thể đề nghị bỏ lưu giá trị nhưng không có quyền mặc nhiên loại bỏ toàn bộ lời gọi.

### 6.2. Vế phải có thể ném ngoại lệ

```java
static int result(int divisor) {
    int x = 100 / divisor; // Kết quả x không được dùng, nhưng divisor = 0 gây lỗi
    x = 5;
    return x;
}
```

Xóa phép chia sẽ thay đổi hành vi với `divisor == 0` từ ném `ArithmeticException` sang trả về 5. Vì vậy, việc “giá trị `x` bị ghi đè” không đồng nghĩa phép chia có thể được xóa mà vẫn bảo toàn ngữ nghĩa.

Một refactor đúng đắn phải phân biệt **tác dụng của việc tính biểu thức**, **giá trị được lưu** và **mục tiêu của chương trình**.

### 6.3. Ghi vào trường đối tượng, mảng hoặc dữ liệu chia sẻ

```java
static void update(Account account) {
    account.status = "PENDING";
    account.status = "ACTIVE";
}
```

Thoạt nhìn, phép gán đầu giống dead store. Nhưng với trường đối tượng, cần xét:

- Trường có thể bị quan sát giữa hai phép gán theo mô hình đồng thời và Java Memory Model hay không?
- Trường có phải `volatile` không? Hai lần ghi volatile là hai hành động bộ nhớ có ý nghĩa riêng và không được tùy tiện xóa.
- Có getter, callback, instrumented code hoặc thread khác được phép quan sát trạng thái trung gian không?
- Cách truy cập trường/mảng có thể gây ngoại lệ hoặc hiệu ứng khác không?

Một **phân tích alias và hiệu ứng** có thể cần thiết để đánh giá phép gán trên heap. Không áp dụng kết luận an toàn dành cho biến cục bộ `int` lên mọi phép gán vào đối tượng.

### 6.4. Sửa “dead store” nhưng bỏ mất ý định nghiệp vụ

```java
int tax = calculateTax(order);
tax = 0;
return subtotal;
```

Ngay cả khi giá trị `tax` không ảnh hưởng kết quả trả về, đây có thể là dấu hiệu **logic tính thuế bị bỏ sót**, không đơn thuần là câu lệnh dư thừa. Thay vì tự động xóa phép tính đầu, reviewer cần hỏi: “Thuế đáng lẽ có được cộng vào giá cuối không?”

Công cụ chỉ có thể nhận diện mối quan hệ sử dụng giá trị theo mô hình; **ý định nghiệp vụ** cần được xác nhận với hợp đồng, đặc tả và kiểm thử.

## 7. Def-use trên bytecode Java và SSA

Các phép phân tích thường không làm việc trực tiếp với từng dòng nguồn. Công cụ đọc bytecode như SpotBugs có thể xây CFG từ file `.class`, theo dõi các slot biến cục bộ và operand stack. Một lệnh Java có thể tương ứng với nhiều lệnh JVM.

### 7.1. Mã nguồn và chuỗi bytecode minh họa

```java
static int overwritten() {
    int number = 7;
    number = 9;
    return number;
}
```

Bytecode **minh họa** có thể trông như sau:

```text
0: bipush 7       // đẩy 7 lên operand stack
2: istore_0       // d1: ghi local slot 0
3: bipush 9       // đẩy 9 lên operand stack
5: istore_0       // d2: ghi cùng slot 0
6: iload_0        // u1: đọc local slot 0
7: ireturn
```

D1 không cấp giá trị cho `iload_0` vì đã có `istore_0` thứ hai trên đường đi. Đây là quan hệ def-use ở mức **slot trong bytecode**, không nhất thiết là số lượng biến/tên biến ở mã nguồn sau mọi phép tối ưu của compiler.

Đây là chuỗi lệnh mang tính minh họa; không khẳng định offset và tối ưu cụ thể giống mọi phiên bản `javac`. Nếu chỉ quan sát bytecode, tên biến nguồn cũng có thể không còn nếu thông tin debug đã bị loại bỏ.

### 7.2. SSA làm quan hệ định nghĩa dễ nhìn hơn

Trong biểu diễn **Static Single Assignment (SSA)**, mỗi tên biến SSA được định nghĩa **chính xác một lần**. Với đoạn:

```java
int fee = 10;
if (vip) {
    fee = 0;
}
return fee;
```

Một cách biểu diễn SSA ở mức khái niệm là:

```text
entry:
    fee_1 = 10
    if vip goto vip_block else goto join

vip_block:
    fee_2 = 0
    goto join

join:
    fee_3 = phi(fee_1 từ entry, fee_2 từ vip_block)
    return fee_3
```

Hàm `phi` là ký hiệu của IR trong SSA để **chọn giá trị tương ứng với cạnh tiền nhiệm thực sự đi vào khối**. Nó không phải hàm Java phải viết trong mã nguồn.

SSA giúp chỉ rõ mỗi lần đọc dựa trên phiên bản nào. Nhưng SSA **không tự xác nhận** mọi đường đi khả thi hoặc làm biến mất tác dụng phụ trên heap. Bộ phân tích vẫn phải hiểu CFG, alias và hiệu ứng khi cần.

## 8. Def-use là cơ sở của phân tích bảo mật và chất lượng mã

Quan hệ def-use không chỉ dùng để tìm phép gán thừa. Cùng ý tưởng “giá trị từ đâu và được đọc ở đâu” giúp theo dõi **nguồn dữ liệu không tin cậy** đến **điểm sử dụng nguy hiểm**.

### 8.1. Ví dụ: dữ liệu HTTP tới SQL sink

```java
String email = request.getParameter("email");  // source: dữ liệu ngoài
String sql = "SELECT id FROM users WHERE email='" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);   // sink: thực thi SQL
```

Một phân tích *taint* có thể đánh dấu giá trị `email` là không tin cậy, theo dõi phép nối chuỗi định nghĩa `sql`, rồi thấy `sql` được truyền vào lời gọi thực thi. Các cạnh def-use cho thấy đường truyền giá trị, còn mô hình API nói rằng `executeQuery` là sink cần chú ý.

Sửa bằng truy vấn tham số hóa:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rows = ps.executeQuery()) {
        // Xử lý kết quả
    }
}
```

Đây là biện pháp tách dữ liệu đầu vào khỏi **cấu trúc SQL**. Không nên cố “làm sạch” bằng cách nối chuỗi đã lọc thủ công rồi coi là tương đương tham số hóa.

### 8.2. Các ứng dụng khác của cùng nguyên lý

| Phân tích | Vai trò của def-use | Câu hỏi |
| --- | --- | --- |
| **Nullness** | Theo dõi giá trị `null` hoặc trạng thái đã kiểm tra tới điểm dereference | “Có đường tới `obj.method()` khi `obj` vẫn có thể `null` không?” |
| **Taint analysis** | Theo dõi nguồn không tin cậy qua định nghĩa và lần đọc | “Giá trị HTTP tới sink SQL bằng đường nào?” |
| **Constant propagation** | Xác định giá trị hằng đi từ định nghĩa tới sử dụng | “Có thể thay lần đọc bằng một hằng an toàn không?” |
| **Dead store** | Tìm định nghĩa không tới lần đọc có ý nghĩa nào trước khi bị ghi đè/thoát | “Phép gán này có thực sự cần không?” |
| **Def-use testing** | Thiết kế test kích hoạt đường từ định nghĩa tới lần sử dụng | “Bộ test đã kiểm tra các cặp định nghĩa–sử dụng nào?” |
| **Program slicing** | Lần ngược những định nghĩa ảnh hưởng tới một giá trị hoặc điểm quan sát | “Những câu lệnh nào có thể góp phần tạo kết quả sai?” |

Trong các bài toán liên hàm, một giá trị còn có thể được truyền qua tham số, giá trị trả về, field hoặc collection. Khi đó bộ phân tích cần **tóm tắt lời gọi, call graph, alias/points-to và mô hình thư viện**; quan hệ def-use của biến cục bộ trong một phương thức chưa đủ để suy luận toàn hệ thống.

## 9. Phân tích có thể sai ở đâu?

### 9.1. False positive: cảnh báo nhưng phép gán có ý nghĩa

Một công cụ có thể thiếu thông tin về thư viện, thread, reflection hoặc hiệu ứng I/O và cho rằng phép gán vào field không được dùng. Nhưng hành động có thể được một bộ phận khác quan sát. Cần xem **đường truy cập, phạm vi mô hình và hiệu ứng** trước khi coi đây là dead store thật.

Ví dụ với hai lần ghi `volatile`, không được tùy tiện xóa lần ghi đầu như thể đó là một biến cục bộ không chia sẻ.

### 9.2. False negative: bỏ sót đường sử dụng hoặc hiệu ứng

Nếu công cụ không mô hình hóa callback, reflection, native code hoặc alias đầy đủ, nó có thể bỏ sót một lần sử dụng quan trọng. Một checker chạy trên mã nguồn và một checker chạy trên bytecode có thể khác nhau về độ nhạy và thông tin còn giữ được.

Tương tự, một rule có thể chỉ kiểm tra **biến cục bộ** và không báo những lần ghi vào mảng/heap, dù về mặt khái niệm cũng có giá trị bị ghi đè.

### 9.3. Kết quả phân tích phụ thuộc câu hỏi

Reaching definitions là **may-analysis**: thu thập mọi định nghĩa có thể tới. Liveness cũng thường dùng tiêu chí “có đường đi tiếp tục đọc”. Nếu một công cụ xấp xỉ CFG quá rộng, nó có thể cho rằng một đường đọc không khả thi vẫn tồn tại, khiến phép gán không được đánh dấu dead store. Nếu bỏ sót cạnh quan trọng, nó có thể kết luận nguy hiểm theo chiều ngược lại.

Do đó:

1. Xác định rule, biến và **vị trí gán** bị cảnh báo.
2. Vẽ hoặc đọc CFG để tìm **các đường đi sau phép gán**.
3. Tìm tất cả **lần đọc giá trị đó trước khi có định nghĩa mới**.
4. Kiểm tra phép tính RHS, ngoại lệ, I/O, trạng thái chia sẻ và ý định nghiệp vụ.
5. Quyết định sửa, viết test, hoặc suppress có căn cứ và phạm vi hẹp.

**Không có cảnh báo** không có nghĩa công cụ đã chứng minh toàn chương trình không có lỗi hoặc không có gán dư thừa.

## 10. Đưa kiểm tra def-use vào IDE, build, CI

Phân tích biến sống và reaching definitions thường được thực hiện **bên trong** compiler, IDE hoặc analyzer; lập trình viên không cần tự viết phương trình cho từng biến trong dự án.

- **IDE:** dùng các cảnh báo về unused value/dead assignment để phát hiện lỗi tại chỗ. Khi auto-fix được đề xuất, kiểm tra việc sửa có giữ lại lời gọi và hiệu ứng cần thiết không.
- **Build:** các analyzer mã nguồn có thể dựng CFG từ AST/IR; công cụ đọc bytecode như SpotBugs cần các file `.class` đã biên dịch. Quy tắc cụ thể về dead store phụ thuộc phiên bản/cấu hình.
- **Pull request và CI:** hiển thị rule ID, vị trí, đường định nghĩa–sử dụng nếu công cụ hỗ trợ; ưu tiên các cảnh báo mới và tình huống có nguy cơ sai nghiệp vụ.
- **Code review:** hỏi vì sao có phép gán thứ hai, liệu phép gán đầu là tính toán bị quên dùng hay cố ý tạo hiệu ứng, và test có kiểm tra nhánh tương ứng không.
- **Bảo trì:** quản lý baseline, lý do suppression và thay đổi rule sau nâng cấp. Một suppression chỉ nên áp dụng tại phạm vi nhỏ nhất có thể.

Với Maven:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các bước và plugin được cấu hình/ràng buộc trong lifecycle. Nó **không tự bật** mọi rule dead-store của PMD, SpotBugs hoặc SonarJava. Khi dùng công cụ đọc bytecode, bước biên dịch phải xong trước phân tích. Với Gradle, cấu hình task và phụ thuộc theo cùng nguyên tắc.

Nếu chỉnh một dead store, nên chạy lại phân tích và bộ test phù hợp. Trường hợp có thay đổi logic, bổ sung **kiểm thử hồi quy** cho nhánh gây lỗi. Với thay đổi thuần túy là bỏ phép gán hằng không có hiệu ứng trên biến cục bộ, có thể không cần viết test mới chỉ để lặp lại điều mà phân tích và review đã chứng minh rõ.

## 11. Bài tập thực hành

### Bài tập 1 — Liệt kê chuỗi def-use

```java
static int score(boolean boosted) {
    int points = 4;       // d1
    if (boosted) {
        points = 9;       // d2
    }
    int result = points * 2; // u1 đọc points; d3 định nghĩa result
    return result;        // u2 đọc result
}
```

**Yêu cầu:** nêu các định nghĩa có thể tới u1, chuỗi def-use của d1/d2 và xác định d1 có phải dead store không.

**Gợi ý giải:** u1 có thể nhận d1 nếu `boosted == false` và d2 nếu `boosted == true`; d1 → u1 và d2 → u1 là hai liên kết tiềm năng theo hai đường khác nhau. d1 **không** là dead store vì còn nhánh không tăng điểm.

### Bài tập 2 — Phân biệt gán thừa và tác dụng phụ

```java
static int run() {
    int code = writeLogAndGetCode(); // d1
    code = 200;                      // d2
    return code;                     // u1
}
```

**Yêu cầu:** kết quả d1 có được đọc không? Có thể xóa cả lệnh đầu không?

**Gợi ý giải:** u1 chỉ đọc d2; giá trị do d1 tạo bị bỏ. Tuy nhiên, `writeLogAndGetCode()` có thể ghi log hoặc ném ngoại lệ. Không được xóa lời gọi nếu chưa chứng minh bỏ nó là đúng. Có thể giữ lời gọi và bỏ phép lưu biến khi ngữ nghĩa cho phép.

### Bài tập 3 — Nhánh có ghi đè toàn bộ

```java
static int choose(boolean left) {
    int value = 1;        // d1
    if (left) {
        value = 2;        // d2
    } else {
        value = 3;        // d3
    }
    return value;         // u1
}
```

**Yêu cầu:** d1 có tới u1 không? Chỉ ra một phiên bản refactor giữ hành vi.

**Gợi ý giải:** không có đường bình thường nào từ d1 đến u1 mà không qua d2 hoặc d3; d1 là dead store. Có thể viết:

```java
static int choose(boolean left) {
    int value;
    if (left) {
        value = 2;
    } else {
        value = 3;
    }
    return value;
}
```

Cả hai nhánh đều gán `value` nên Java chấp nhận quy tắc *definite assignment*. Một refactor ngắn hơn cũng có thể là `return left ? 2 : 3;`.

### Bài tập 4 — Vòng lặp và lần đọc của giá trị cũ

```java
static int sumFirstN(int n) {
    int total = 0;         // d1
    for (int i = 1; i <= n; i++) {
        total += i;        // u1 đọc total; d2 ghi total
    }
    return total;          // u2 đọc total
}
```

**Yêu cầu:** tại u2, định nghĩa nào của `total` có thể tới? Tại sao d1 không phải dead store?

**Gợi ý giải:** d1 tới u2 nếu không có vòng lặp (ví dụ `n <= 0`); d2 tới u2 nếu có lần lặp. D1 cũng tới u1 ở lần lặp đầu tiên. D2 được dùng ở lần lặp sau hoặc tại return; quan hệ giữa các lần thực thi động phải được mô hình hóa qua cạnh quay lại của CFG.

### Bài tập 5 — Cảnh báo nào đáng điều tra trước?

Giả sử analyzer báo dead store ở hai nơi:

1. `int retries = 1; retries = 3; return retries;`
2. `int status = sendPayment(); status = 0; return status;`

**Yêu cầu:** tình huống nào có khả năng là sửa đơn giản? Tình huống nào cần review nghiệp vụ và hiệu ứng?

**Gợi ý giải:** (1) phép gán `retries = 1` không có tác dụng phụ và luôn bị ghi đè trong ví dụ nên thường loại bỏ an toàn. (2) cần xem `sendPayment()` có chuyển tiền, ghi giao dịch, ném ngoại lệ hoặc giá trị status đáng lẽ được kiểm tra hay không. Lỗi này có thể phản ánh **bỏ qua kết quả giao dịch quan trọng**, không chỉ là code thừa.

## 12. Ghi nhớ

- **Def** tạo giá trị mới; **use** đọc giá trị hiện có. Một lệnh như `x += 1` đồng thời có use và def.
- **Def-use chain** trả lời “phép định nghĩa này có thể được đọc ở đâu?”; **use-def chain** trả lời “lần đọc này có thể nhận giá trị từ định nghĩa nào?”.
- **Reaching definitions** truyền tập định nghĩa theo chiều tiến qua CFG và gộp ở các nhánh. Một điểm đọc sau `if` có thể nhận giá trị từ **nhiều định nghĩa**.
- **Liveness** đi ngược chiều để xét giá trị hiện tại có còn được đọc trước khi bị ghi đè hay không. Đây là cơ sở quan trọng để tìm **dead store**.
- **Bị ghi đè trên một nhánh** chưa đủ để xóa phép gán ban đầu; phải xét **mọi đường liên quan** và lần sử dụng ở giữa.
- **Giá trị gán không được dùng** không có nghĩa **biểu thức vế phải** hoặc thao tác ghi có thể xóa an toàn: phải giữ tác dụng phụ, ngoại lệ, thứ tự thực thi và hành vi đồng thời.
- Def-use còn hỗ trợ **nullness, taint tracking, constant propagation, program slicing** và kiểm thử theo luồng dữ liệu.
- Khi gặp cảnh báo, hãy lần theo **định nghĩa → các đường CFG → lần đọc/ghi đè → tác dụng phụ → hợp đồng nghiệp vụ** trước khi sửa hoặc suppress.

Hiểu quan hệ giữa định nghĩa và sử dụng giúp bạn chuyển từ việc “nhìn thấy một phép gán có vẻ dư” sang **giải thích chính xác giá trị nào còn sống trên đường thực thi nào**. Đó là nền tảng để phân tích tĩnh mã nguồn và bytecode Java đáng tin cậy hơn, đồng thời giúp reviewer phân biệt tối ưu mã an toàn với việc vô tình xóa bỏ hành vi mà ứng dụng cần.
