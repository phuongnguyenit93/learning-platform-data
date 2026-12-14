# Định nghĩa có thể tới điểm sử dụng (reaching definitions)

Trong phân tích tĩnh Java, một biến có thể được gán giá trị ở nhiều nơi rồi được đọc ở một dòng khác. Muốn hiểu dòng đọc đó nhận giá trị từ đâu, công cụ cần theo dõi **những phép gán nào có thể truyền giá trị đến điểm đọc mà không bị một phép gán khác ghi đè**. Bài toán này được gọi là **reaching definitions** – phân tích *các định nghĩa có thể tới*.

Đây là một phân tích luồng dữ liệu (*data-flow analysis*) cơ bản, thường làm việc trên **đồ thị luồng điều khiển (CFG)** của mã nguồn hoặc biểu diễn trung gian (IR)/bytecode. Nó hỗ trợ xây dựng quan hệ giữa phép gán và điểm sử dụng, từ đó phục vụ kiểm tra lỗi, tối ưu hóa, hiểu cảnh báo và những phân tích phức tạp hơn. Trong module phân tích tĩnh mã nguồn và bytecode Java, nắm vững reaching definitions giúp phân biệt một dữ kiện về **nguồn gốc giá trị** với kết luận mạnh hơn về **giá trị thực tế, độ an toàn hoặc hợp đồng API**.

Sau bài học, bạn có thể:

- Xác định **definition** và **use** của biến trong mã Java, kể cả phép gán kép như `x += 1`.
- Phân biệt “**có thể tới**” với “**chắc chắn tới**” và hiểu ý nghĩa của phép hợp (*union*) ở điểm nhập nhánh.
- Dựng CFG, tính các tập `GEN`, `KILL`, `IN`, `OUT` và giải bài toán bằng cách lặp đến điểm cố định.
- Lập các liên kết *use–definition* và giải thích cảnh báo/giới hạn khi có vòng lặp, ngoại lệ, trường đối tượng, alias hoặc lời gọi hàm.
- Liên hệ reaching definitions với SSA, definite assignment, liveness, constant propagation và phân tích bảo mật mà không nhầm lẫn mục tiêu của từng kỹ thuật.

## 1. Definition và use là gì?

**Definition (định nghĩa)** trong bài này là một **vị trí mã tạo hoặc gán giá trị cho một biến**. **Use (điểm sử dụng)** là nơi chương trình đọc giá trị đó để tính toán, kiểm tra điều kiện, truyền tham số hoặc trả về. Từ “định nghĩa” ở đây nói về một *phép gán tại điểm chương trình*, không chỉ là khai báo biến hay định nghĩa lớp/phương thức trong Java.

```java
static int total(int price, boolean premium) {
    int fee = 10;            // d1: định nghĩa fee
    if (premium) {           // use của premium
        fee = 0;             // d2: định nghĩa lại fee
    }
    return price + fee;      // use của price và fee
}
```

Ở dòng `return`, `fee` có thể được tạo bởi `d1` (khách thường) hoặc `d2` (khách premium). Điều quan trọng là không có phép gán `fee` nào khác giữa định nghĩa tương ứng và điểm `return` trên đường đi được xét.

| Biểu thức Java | Phân loại đối với `x` | Giải thích |
| --- | --- | --- |
| `int x = 3;` | Definition | Khai báo có khởi tạo, gán giá trị cho `x`. |
| `int x;` | Chưa tạo giá trị cho `x` | Chỉ khai báo biến cục bộ, chưa có phép gán. |
| `x = read();` | Definition | Giá trị mới của `x` được tạo sau khi đánh giá vế phải. |
| `print(x);` | Use | Đọc giá trị hiện tại của `x`. |
| `if (x > 0) ...` | Use | Điều kiện đọc `x`. |
| `x += 2;` | Use **và** definition | Đọc giá trị cũ rồi gán giá trị mới. |
| `x++;` | Use **và** definition | Đọc `x`, cập nhật `x`; giá trị biểu thức phụ thuộc dạng tiền/hậu tố. |
| `int y = x;` | Use của `x`, definition của `y` | `y` nhận giá trị đọc từ `x`. |

Tham số phương thức như `price`, `premium` thường được mô hình hóa như **định nghĩa ban đầu ở điểm vào phương thức** khi công cụ cần theo dõi chúng. Với trường đối tượng, phần tử mảng hoặc vị trí bộ nhớ, định nghĩa còn phức tạp hơn vì cần biết các biểu thức truy cập nào có thể trỏ tới cùng vị trí. Phần đầu bài sẽ chỉ theo dõi **biến cục bộ đơn giản** để thấy rõ thuật toán cơ bản.

## 2. Khi nào một định nghĩa “tới được” một điểm?

Cho định nghĩa `d` của biến `x` và một điểm chương trình `p`. Ta nói **`d` reaches `p`** nếu **tồn tại ít nhất một đường đi có thể có trong CFG** từ ngay sau `d` đến `p` mà không đi qua một định nghĩa khác ghi lại chính `x`.

Điều kiện này có ba phần:

1. Định nghĩa `d` phải được thực thi trên đường đi đang xét.
2. Đường đi đó dẫn đến điểm `p` theo các cạnh điều khiển có thể có.
3. Trên đoạn đường từ `d` tới `p`, không có phép gán khác cho cùng vị trí giá trị `x` **ghi đè** định nghĩa đó.

Ví dụ không có nhánh:

```java
int level = 1;        // d1
level = 2;            // d2: ghi đè d1
System.out.println(level); // u1
```

Tại `u1`, chỉ `d2` có thể tới; `d1` bị **kill** bởi `d2`. Trong ví dụ này, kết quả dễ nhìn bằng mắt. Khi có điều kiện và vòng lặp, nhiều định nghĩa có thể tồn tại như **các nguồn thay thế** ở cùng một điểm.

### “Có thể tới” không có nghĩa tất cả cùng được dùng

```java
int count = 1;        // d1
if (urgent) {
    count = 9;        // d2
}
use(count);            // u1
```

Ở `u1`, tập reaching definitions là `{d1, d2}`: khi `urgent == false` dùng `d1`, khi `urgent == true` dùng `d2`. **Không có lần chạy nào dùng đồng thời cả hai giá trị của `count` ở cùng một lần đọc.** Tập kết quả nêu tất cả **định nghĩa khả dĩ** trên các đường đi; nó không nói một định nghĩa xuất hiện với xác suất bao nhiêu và cũng không cho biết giá trị số một cách đầy đủ.

Khi diễn giải CFG theo cách bảo thủ, tập kết quả còn có thể bao gồm định nghĩa trên những đường đi mà phân tích cơ bản **không đủ thông tin để loại trừ** dù điều kiện thực tế tương quan với nhau. Đó là một nguồn giảm độ chính xác (*over-approximation*) của phân tích tĩnh.

## 3. Ví dụ xuyên suốt: tính reaching definitions theo CFG

Xét một hàm tính phụ phí minh họa:

```java
static int shippingFee(boolean vip, boolean weekend) {
    int fee = 20;              // d1
    if (vip) {
        fee = 0;               // d2
    }
    if (weekend) {
        fee = fee + 5;         // d3: vế phải đọc fee trước khi gán
    }
    return fee;                // u2
}
```

Hai câu hỏi cần giải là: **(a)** Khi thực hiện vế phải của `fee = fee + 5`, giá trị `fee` có thể đến từ định nghĩa nào? **(b)** Khi `return fee`, giá trị này có thể đến từ đâu?

### 3.1. Chia thành khối cơ bản

Một biểu diễn CFG giản lược:

```text
B0: fee = 20             // d1
    goto B1

B1: if (vip) goto B2 else B3

B2: fee = 0              // d2
    goto B3

B3: if (weekend) goto B4 else B5

B4: fee = fee + 5        // use u1 ở vế phải, definition d3 sau đó
    goto B5

B5: return fee           // use u2
```

```mermaid
flowchart TD
    B0["B0: fee = 20 (d1)"] --> B1{"B1: vip?"}
    B1 -->|Có| B2["B2: fee = 0 (d2)"]
    B1 -->|Không| B3{"B3: weekend?"}
    B2 --> B3
    B3 -->|Có| B4["B4: fee = fee + 5 (u1, d3)"]
    B3 -->|Không| B5["B5: return fee (u2)"]
    B4 --> B5
```

Các đỉnh `B0`–`B5` là **khối cơ bản**: nhóm thao tác có luồng điều khiển tuần tự, kết thúc bằng nhánh hoặc chuyển sang khối kế tiếp. `B3` và `B5` là **điểm hợp lưu** của các đường đi.

### 3.2. Xác định các tập reaching definitions

Ở đây, **vũ trụ định nghĩa** đối với biến `fee` là `D = {d1, d2, d3}`. Với từng khối `B`:

- `IN[B]`: các định nghĩa có thể tới **ngay trước khi** bắt đầu khối `B`.
- `OUT[B]`: các định nghĩa có thể tới **ngay sau khi** kết thúc khối `B`.
- `GEN[B]`: các định nghĩa được tạo trong `B` và **còn hiệu lực ở cuối khối** (không bị phép gán sau cùng khối ghi đè).
- `KILL[B]`: các định nghĩa khác của **cùng vị trí biến** bị những phép gán trong `B` ghi đè khi luồng đi qua khối.

Đối với khối chỉ có một phép gán `fee`, minh họa `GEN/KILL` là:

| Khối | `GEN` | `KILL` | Ý nghĩa |
| --- | --- | --- | --- |
| `B0` (`d1`) | `{d1}` | `{d2, d3}` | Sau phép gán ở B0, nguồn hiện hành của `fee` là `d1`. |
| `B1` | `∅` | `∅` | Chỉ kiểm tra `vip`, không gán `fee`. |
| `B2` (`d2`) | `{d2}` | `{d1, d3}` | Nếu B2 được chạy, `fee = 0` thay thế định nghĩa cũ. |
| `B3` | `∅` | `∅` | Chỉ kiểm tra `weekend`. |
| `B4` (`d3`) | `{d3}` | `{d1, d2}` | Sau B4, `fee` mang giá trị vừa tính và gán ở `d3`. |
| `B5` | `∅` | `∅` | Chỉ đọc rồi trả `fee`. |

`KILL[B0]` có chứa những định nghĩa **xuất hiện ở phía sau trong văn bản mã** vì tập này được xây dựng trên toàn bộ vũ trụ `D`: nó chỉ nói nếu một định nghĩa khác của `fee` đang nằm trong tập đầu vào thì phép gán ở `B0` sẽ loại bỏ nó. Điều này không có nghĩa `d2` hay `d3` đã chạy trước `d1` trong ví dụ không vòng lặp.

### 3.3. Phương trình truyền dữ liệu

Reaching definitions là một bài toán **phân tích xuôi** (*forward data-flow*) và **may-analysis** (thu thập tất cả nguồn *có thể* xảy ra). Trong dạng bài cơ bản, các phương trình là:

```text
IN[B]  = UNION(OUT[P]) với mọi P là khối tiền nhiệm của B
OUT[B] = GEN[B] UNION (IN[B] - KILL[B])
```

Viết bằng ký hiệu tập hợp:

\[
\operatorname{IN}[B] = \bigcup_{P \in \operatorname{Pred}(B)} \operatorname{OUT}[P]
\]

\[
\operatorname{OUT}[B] = \operatorname{GEN}[B] \cup (\operatorname{IN}[B] \setminus \operatorname{KILL}[B])
\]

Đầu vào tại điểm vào phương thức được khởi tạo `∅` đối với ba định nghĩa cục bộ `d1`, `d2`, `d3` vì chưa có phép gán nào cho `fee`. Nếu bài toán theo dõi cả tham số hoặc các định nghĩa ban đầu của môi trường, cần mô hình riêng cho những nguồn đó.

**Vì sao dùng hợp (`∪`) mà không phải giao (`∩`)?** Chỉ cần **một** đường đi đưa một định nghĩa đến điểm sử dụng là định nghĩa đó thuộc tập kết quả của may-analysis. Phép giao dùng để giữ thông tin đúng trên **mọi** đường đi là một dạng bài toán khác.

### 3.4. Tính tay từng khối

Áp dụng phương trình vào CFG trên:

| Khối | `IN` | `OUT` | Diễn giải |
| --- | --- | --- | --- |
| `B0` | `∅` | `{d1}` | Khởi tạo `fee = 20`. |
| `B1` | `{d1}` | `{d1}` | Điều kiện `vip` không thay `fee`. |
| `B2` | `{d1}` | `{d2}` | Nhánh VIP ghi đè `d1`. |
| `B3` | `{d1, d2}` | `{d1, d2}` | Có đường bỏ qua B2 và đường đi qua B2. |
| `B4` | `{d1, d2}` | `{d3}` | Vế phải đọc nguồn cũ; sau phép gán chỉ còn `d3`. |
| `B5` | `{d1, d2, d3}` | `{d1, d2, d3}` | Có đường bỏ qua cả hai `if`, qua riêng VIP, hoặc qua nhánh weekend. |

Do đó, đáp án là:

- Ở **use `u1`**, vế phải của `fee = fee + 5`: tập reaching definitions `{d1, d2}`.
- Ở **use `u2`**, `return fee`: tập reaching definitions `{d1, d2, d3}`.

Đặc biệt, **đọc vế phải xảy ra trước khi phép gán `d3` tạo giá trị mới**. Nếu xem nguyên cả câu `fee = fee + 5` là một definition và áp dụng `KILL` trước điểm đọc, ta sẽ kết luận sai rằng `u1` dùng `d3` của cùng lượt thực thi. Khi tính kết quả ở mức lệnh, cần giữ đúng thứ tự **đọc → tính → gán**.

### 3.5. So với các lần chạy cụ thể

| `vip` | `weekend` | Định nghĩa cung cấp giá trị cho `return fee` | Kết quả trả về |
| --- | --- | --- | --- |
| `false` | `false` | `d1` | `20` |
| `true` | `false` | `d2` | `0` |
| `false` | `true` | `d3` (tính từ `d1`) | `25` |
| `true` | `true` | `d3` (tính từ `d2`) | `5` |

Tập `{d1, d2, d3}` mô tả **nguồn định nghĩa cuối cùng có thể đến `return`** trên mọi lần chạy, không biểu diễn giá trị `{0, 5, 20, 25}` và cũng không mã hóa quan hệ giữa các điều kiện. Muốn dự đoán giá trị cụ thể, cần thêm thông tin điều kiện, phép toán và miền giá trị (ví dụ constant propagation hoặc interval analysis).

## 4. Từ tập định nghĩa tới liên kết use–def

Từ kết quả reaching definitions, công cụ có thể tạo **use–def chain**: tại mỗi điểm đọc một biến, liệt kê những định nghĩa có thể cung cấp giá trị cho điểm đọc đó. Ngược lại, **def–use chain** liệt kê các điểm đọc mà một định nghĩa có thể đi đến mà không bị ghi đè.

Trong ví dụ `shippingFee`:

```text
d1: fee = 20 ----------\
                       +--> u1: RHS của fee = fee + 5
d2: fee = 0  ----------/

d1 -------------------\
d2 --------------------+--> u2: return fee
d3: fee = fee + 5 ----/
```

Liên kết từ `d1` hoặc `d2` đến `u1` không phải là một cạnh CFG trực tiếp; đó là **quan hệ nguồn-đích dữ liệu** được suy ra bằng cách đi qua CFG. Tương tự, trong biểu thức `fee = fee + 5`, `d3` không nối ngược đến `u1` của **chính lần thực thi ấy**.

Những liên kết này có ích để:

1. **Điều tra cảnh báo:** truy ngược giá trị tại chỗ chia số, gọi phương thức hay sử dụng kết quả API để tìm các phép gán liên quan.
2. **Tìm phép gán không được sử dụng:** nếu một định nghĩa không thể tới điểm đọc nào trước khi bị ghi đè, đó có thể là một *dead store* cần xem xét.
3. **Chuẩn bị các phân tích giá trị:** truyền hằng, lan truyền nhãn bảo mật, phân tích nullability hoặc khoảng giá trị dựa trên vị trí nguồn và các phép biến đổi.
4. **Hỗ trợ hiểu mã và tối ưu hóa:** dựng đồ thị phụ thuộc giữa định nghĩa và điểm sử dụng, cung cấp dữ kiện cho biến đổi chương trình.

### Ví dụ dead store và điều kiện an toàn khi sửa

```java
int retry = 1; // d1
retry = 3;     // d2
submit(retry); // use chỉ nhận d2
```

`d1` không thể tới lời gọi `submit`; phép gán đầu là ứng viên *dead store*. Nhưng đừng tự động xóa mọi phép gán bị ghi đè khi **biểu thức vế phải có hiệu ứng phụ**:

```java
int retry = readAndRecord(); // Giá trị gán bị ghi đè nhưng lời gọi có thể có tác dụng.
retry = 3;
submit(retry);
```

Kết quả của `readAndRecord()` có thể không được dùng, song bản thân lời gọi có thể ghi log, thao tác I/O, thay đổi trạng thái hoặc ném ngoại lệ. Reaching definitions theo biến `retry` **không đủ** để kết luận có thể xóa cả lệnh một cách an toàn.

## 5. Vì sao phải lặp đến điểm cố định khi có vòng lặp?

Với CFG không có chu trình, ta thường truyền trạng thái theo thứ tự topo. **Vòng lặp** tạo cạnh quay lại một khối đã xét; thông tin về một định nghĩa ở thân vòng lặp có thể trở lại đầu vòng lặp và ảnh hưởng lần lặp tiếp theo.

```java
static int sum(int[] values) {
    int total = 0;               // d1
    int i = 0;
    while (i < values.length) {
        total = total + values[i]; // d2: đọc total rồi gán lại
        i++;
    }
    return total;                // u2
}
```

`d2` chỉ là **một vị trí định nghĩa trong văn bản**, dù câu lệnh có thể chạy nhiều lần. Ở vế phải `total + values[i]`, lần lặp đầu đọc giá trị từ `d1`; các lần lặp sau có thể đọc giá trị từ **lần thực thi trước của `d2`**. Vì vậy, sau khi xét cạnh quay lại, tập định nghĩa tới đầu thân vòng lặp là `{d1, d2}`. Ở `return total`, nếu vòng lặp không chạy thì giá trị đến từ `d1`; nếu chạy ít nhất một lần thì định nghĩa cuối là `d2`.

```mermaid
flowchart TD
    A["Khởi tạo total = 0 (d1)"] --> B{"i < values.length?"}
    B -->|Có| C["total = total + values[i] (d2)"]
    C --> D["i++"]
    D --> B
    B -->|Không| E["return total (u2)"]
```

Một thuật toán **worklist** điển hình:

```text
Với mọi khối B:
    IN[B]  = rỗng
    OUT[B] = rỗng

Đưa các khối vào hàng đợi công việc.

Khi còn khối B cần xét:
    newIn  = hợp OUT của các tiền nhiệm B
    newOut = GEN[B] hợp (newIn trừ KILL[B])

    Nếu trạng thái của B thay đổi:
        lưu IN[B] = newIn, OUT[B] = newOut
        đưa các khối kế tiếp của B vào hàng đợi
```

Trong thực thi thật, phải khởi tạo và xử lý riêng **giá trị biên tại entry**, theo dõi thay đổi cả `IN/OUT` và xử lý điểm không tới được nếu cần; đoạn trên là giả mã minh họa. Với bài toán reaching definitions thông thường, các tập hữu hạn được xây trên toàn bộ vị trí định nghĩa trong phương thức, phép hợp là `∪` và thông tin chỉ tăng từ `∅`. Vì vậy quá trình lặp trên CFG hữu hạn sẽ đạt **điểm cố định** (*fixed point*).

### Minh họa truyền trạng thái trong vòng lặp

Nếu chỉ quan tâm `total`, khởi tạo và cập nhật liên tiếp sẽ cho:

| Giai đoạn | Tập có thể tới điều kiện `while` | Giải thích |
| --- | --- | --- |
| Trước khi xét cạnh quay lại | `{d1}` | Có đường từ khởi tạo vào điều kiện. |
| Sau khi truyền từ thân vòng lặp trở lại | `{d1, d2}` | Có thêm đường đi qua phép gán `d2` ở vòng trước. |
| Lần lặp tiếp theo | `{d1, d2}` | Không có định nghĩa mới ở vị trí mã khác, đã ổn định. |

**Lưu ý:** đây là một ví dụ ở mức vị trí mã, không phải mô phỏng vô hạn số lần lặp. Phân tích không tạo `d2_1`, `d2_2`, ... cho từng lần chạy. Nó cần kết quả hữu hạn để phục vụ kiểm tra mã tĩnh.

## 6. Reaching definitions khác những phân tích nào?

Các kỹ thuật dataflow có thể dùng cùng CFG nhưng đặt câu hỏi khác nhau, đi theo hướng khác nhau và dùng phép hợp khác nhau.

| Kỹ thuật | Câu hỏi chính | Hướng/phép hợp điển hình | Phân biệt với reaching definitions |
| --- | --- | --- | --- |
| **Reaching definitions** | Phép gán **nào** có thể cấp giá trị tại điểm `p`? | Xuôi, **may**, hợp `∪` | Kết quả là tập **vị trí định nghĩa**. |
| **Definite assignment** | Biến đã chắc chắn được gán trên **mọi** đường tới điểm dùng chưa? | Xuôi, thường là **must** | Quan tâm tính chắc chắn; Java compiler kiểm tra việc gán biến cục bộ trước khi đọc. |
| **Liveness** | Giá trị hiện tại có thể được đọc về sau trước khi ghi đè không? | Ngược, thường là **may** | Quan tâm tương lai; không truy nguồn định nghĩa đã tới. |
| **Available expressions** | Biểu thức đã được tính trên mọi đường tới điểm `p` và các toán hạng chưa bị thay đổi chưa? | Xuôi, thường là **must**, giao `∩` | Theo dõi biểu thức tái sử dụng, không phải nguồn gán. |
| **Constant propagation** | Giá trị của biến tại `p` là hằng nào (nếu suy ra được)? | Xuôi, miền giá trị trừu tượng | Cần tính giá trị, không chỉ biết định nghĩa đến từ đâu. |
| **Taint analysis** | Dữ liệu không tin cậy có thể đi tới sink nhạy cảm không? | Thường xuôi theo luồng dữ liệu; tùy mô hình | Cần nhãn nguồn/đường lan truyền và mô hình API, không suy ra chỉ từ tập definition. |

### Ví dụ phân biệt “may” và “must”

```java
static int choose(boolean enabled) {
    int result;
    if (enabled) {
        result = 42; // d1
    }
    return result;     // Lỗi biên dịch: có đường chưa gán result.
}
```

Java không chấp nhận phương thức này vì có đường tới `return` mà `result` chưa được gán. Kiểm tra này liên quan đến **definite assignment** của ngôn ngữ. Nếu chỉ xây tập reaching definitions và tìm thấy `{d1}`, ta mới biết **tồn tại đường** tới `return` có một định nghĩa; điều đó **không chứng minh mọi đường** đều có định nghĩa. Đây là lý do không thể thay thế một phân tích *must* bằng kết quả của một phân tích *may*.

### Quan hệ với SSA

Trong dạng **Static Single Assignment (SSA)**, mỗi tên biến phiên bản hóa được gán một lần. Đối với trường hợp:

```java
int n;
if (condition) {
    n = 10;
} else {
    n = 20;
}
use(n);
```

IR SSA có thể biểu diễn ý tưởng:

```text
B_true:  n1 = 10; goto B_join
B_false: n2 = 20; goto B_join
B_join: n3 = φ(B_true: n1, B_false: n2)
        use(n3)
```

Điểm hợp lưu `φ` (*phi*) chọn định nghĩa theo cạnh tiền nhiệm. Trong biểu diễn không ở SSA, reaching definitions tại `use(n)` gồm hai phép gán gốc `{d1, d2}`. **SSA và reaching definitions có liên hệ chặt**, nhưng không đồng nghĩa: SSA là hình thức biểu diễn giá trị, còn reaching definitions là một bài toán phân tích luồng dữ liệu. Một analyzer có thể thực hiện reaching definitions mà không chuyển sang SSA.

## 7. Giới hạn khi áp dụng trên Java thực tế

Các phương trình trên chính xác theo mô hình **biến cục bộ đơn giản** mà ta đã chọn. Java thực tế có heap, tham chiếu, ngoại lệ và lời gọi động. Khi mở rộng sang những vị trí lưu trữ này, khái niệm “cùng một biến bị ghi đè” trở nên khó hơn.

### 7.1. Trường đối tượng và alias

```java
static void update(Box first, Box second) {
    first.value = 10;  // w1: ghi một trường đối tượng
    second.value = 20; // w2: ghi một trường đối tượng
    System.out.println(first.value); // r1
}
```

Nếu `first` và `second` tham chiếu **cùng một đối tượng**, `w2` ghi đè vị trí mà `r1` sẽ đọc; nếu chúng khác đối tượng, `w2` không ghi đè giá trị từ `w1` của `first`. Phân tích dựa trên *tên biến* `first`/`second` đơn thuần không phân biệt được hai khả năng. Công cụ cần mô hình **points-to/alias analysis**, heap và read/write của trường để quyết định quan hệ giữa các vị trí bộ nhớ.

Nguyên tắc tương tự áp dụng với `array[i]`, `array[j]`, collection và trường được cập nhật qua helper. Nếu không chứng minh được hai biểu thức truy cập là vị trí khác nhau, phân tích bảo thủ có thể phải giữ nhiều khả năng; kết quả có thể kém chính xác hơn nhưng tránh loại bỏ nhầm đường đi gây lỗi.

### 7.2. Lời gọi phương thức

```java
static int sample(State state) {
    state.value = 1;
    modify(state);  // Có thể sửa state.value.
    return state.value;
}
```

Muốn biết phép ghi nào có thể tới `return state.value`, analyzer phải hiểu `modify` có thể ghi trường nào, đặc biệt khi nó gọi hàm khác, sử dụng interface hoặc bị override. Một bộ phân tích liên thủ tục có thể dùng *function summary* mô tả vùng bộ nhớ bị thay đổi, hoặc đặt giả định bảo thủ cho các lời gọi chưa biết. Nếu chỉ bỏ qua lời gọi vì không thấy phép gán trong cùng phương thức, ta có thể bỏ sót các định nghĩa quan trọng.

### 7.3. Ngoại lệ và lối thoát

```java
static int load(InputStream input) throws IOException {
    int code = 0;          // d1
    code = input.read();   // d2 nếu read() trả về bình thường
    return code;           // use khi read() hoàn tất bình thường
}
```

Nếu `input.read()` ném `IOException`, đường đó rời phương thức thay vì đi tới `return`. Vì vậy, khi phân tích điểm sử dụng sau lời gọi, không thể tùy tiện giả định lệnh gọi luôn thành công hoặc mọi đường đều nhập lại. Một CFG dùng cho phân tích tài nguyên, nullability hay ngoại lệ cần biểu diễn đúng những cạnh exception liên quan.

### 7.4. Nhánh phụ thuộc tương quan điều kiện

```java
int value = 0;       // d1
if (flag) {
    value = 7;       // d2
}
if (!flag) {
    inspect(value);  // Chỉ có đường khả thi từ d1 nếu flag không đổi.
}
```

Một reaching-definitions cơ bản không nhạy điều kiện có thể đưa **cả `d1` lẫn `d2`** đến lời gọi `inspect` vì nó hợp luồng trước câu `if (!flag)`. Trong lần chạy thực tế với `flag` không thay đổi, đi vào `inspect` đồng nghĩa `flag == false`, nên nhánh `d2` không được thực thi. Phân tích **path-sensitive** có thể loại trừ sự kết hợp không khả thi này; đổi lại, thời gian/bộ nhớ có thể tăng.

Điều này không làm thuật toán reaching definitions cơ bản “sai”: nó trả lời câu hỏi theo CFG và mức trừu tượng đã chọn, có thể báo nhiều khả năng hơn thực tế để duy trì tính bảo thủ.

## 8. Đọc cảnh báo Java với tư duy reaching definitions

Giả sử IDE hoặc CI báo khả năng `NullPointerException`:

```java
static int length(String input, boolean clear) {
    String text = input; // d1, có thể null theo hợp đồng đầu vào
    if (clear) {
        text = null;     // d2
    }
    return text.length(); // u1
}
```

Reaching definitions tại `u1` cho biết `text` có thể đến từ `{d1, d2}`. Tuy nhiên, để cảnh báo NPE, công cụ còn cần **ngữ nghĩa giá trị**:

- `d1` nhận `input`: cần biết đầu vào có được phép `null` hay không.
- `d2` gán hằng `null`: đường `clear == true` dẫn đến `u1` và chắc chắn gây NPE tại đó.
- `text.length()` là lời gọi trên receiver `text`, đòi hỏi tham chiếu không null tại điểm gọi.

Vì vậy, reaching definitions **hỗ trợ truy nguồn** nhưng tự nó không nói rằng một định nghĩa chứa `null`, dữ liệu không tin cậy hoặc giá trị `0`. Những kết luận đó cần thêm miền dữ liệu trừu tượng và các hàm truyền tương ứng (nullability, taint, constant/interval, v.v.).

Một hướng sửa khi `clear` có nghĩa là trả chuỗi rỗng:

```java
static int length(String input, boolean clear) {
    String text = clear ? "" : input;
    return text == null ? 0 : text.length();
}
```

Nếu hợp đồng nghiệp vụ yêu cầu từ chối đầu vào null hoặc coi `clear` là trạng thái không hợp lệ, cần xử lý theo hợp đồng thay vì dùng giá trị mặc định. Cảnh báo là cơ hội làm rõ hợp đồng của phương thức, không phải mệnh lệnh sửa bằng một mẫu duy nhất.

### Áp dụng trong IDE, build và CI

| Bối cảnh | Vai trò của thông tin reaching definitions | Việc nên làm khi đọc kết quả |
| --- | --- | --- |
| **IDE** | Dẫn từ vị trí sử dụng đến những phép gán liên quan; hỗ trợ kiểm tra lỗi ngay khi sửa. | Mở đường đi và xác nhận điều kiện nào kích hoạt cảnh báo. |
| **Build** | Các analyzer mã nguồn hoặc bytecode có thể dùng dataflow trong từng phương thức. | Bảo đảm công cụ và classpath phù hợp với mã đang biên dịch. |
| **CI / review** | Tìm vấn đề mới theo đường dữ liệu, kể cả khi phép gán nằm xa điểm dùng. | Ưu tiên lỗi có đường đi, hợp đồng và tác động rõ; ghi lý do nếu suppress. |

Không phải công cụ nào cũng công khai tập `IN/OUT` hay triển khai reaching definitions bằng đúng thuật toán trong bài. Một số dùng SSA, symbolic execution, abstract interpretation hoặc engine chuyên biệt. Lệnh `mvn verify`/`gradlew check` chỉ chạy những bước đã được cấu hình vào build; muốn có cảnh báo dataflow cần kích hoạt bộ phân tích hỗ trợ và cung cấp mã/bytecode cùng phụ thuộc cần thiết.

## 9. Tự luyện tập: dựng tập và giải thích kết quả

### Bài 1. Hai nhánh ghi cùng biến

```java
static int choose(boolean test) {
    int x = 3;      // d1
    if (test) {
        x = 5;      // d2
    } else {
        x = 8;      // d3
    }
    return x;       // u1
}
```

**Câu hỏi:** Tập reaching definitions của `x` tại `u1` là gì? `d1` có tới `u1` không?

**Đáp án:** `{d2, d3}`. Mỗi đường đi vào `return` đều đi qua **một** trong hai phép gán ở nhánh `if/else`, nên `d1` bị ghi đè trên mọi đường tới điểm dùng. Tập này **không** chứa `d1` dù định nghĩa đó xuất hiện ở đầu phương thức.

### Bài 2. Phép gán vừa đọc vừa viết

```java
int x = 2;  // d1
if (boost) {
    x = 10; // d2
}
x += 4;    // u1 rồi d3
print(x);  // u2
```

**Câu hỏi:** Nguồn của `x` ở `u1` và `u2` là những định nghĩa nào?

**Đáp án:** Tại `u1`, tập `{d1, d2}`. Sau `x += 4` – vì phép gán luôn chạy trên đường đến `u2` – tập tại `u2` chỉ là `{d3}`. `u1` phải được xét **trước** khi `d3` loại bỏ định nghĩa cũ.

### Bài 3. Cạnh vòng lặp

```java
int result = 1;     // d1
while (keepGoing()) {
    result = result * 2; // d2, vừa đọc vừa gán
}
consume(result);   // u2
```

**Câu hỏi:** Tập reaching definitions tại vế phải của `d2` và tại `consume(result)` là gì?

**Đáp án:** Cả hai điểm đều có `{d1, d2}` theo phân tích tĩnh cơ bản. Ở vế phải `d2`, `d1` cung cấp giá trị cho lần lặp đầu, còn `d2` của lần lặp trước có thể cung cấp giá trị cho lần sau. Tại `consume`, `d1` tương ứng vòng lặp chạy 0 lần, `d2` tương ứng vòng lặp đã chạy. Một định nghĩa tại vị trí `d2` có thể trở lại chính vị trí đó qua **cạnh quay lại**.

### Bài 4. May khác must

```java
int result;
if (enabled) {
    result = 1; // d1
}
System.out.println(result); // Java từ chối biên dịch
```

**Câu hỏi:** Vì sao nói “`d1` có thể tới điểm đọc” không đủ để chấp nhận chương trình?

**Đáp án:** Vì có đường `enabled == false` không hề gán `result`. Reaching definitions (may-analysis) chỉ cần tồn tại **một** đường có định nghĩa. Java definite assignment yêu cầu việc gán được bảo đảm trên **mọi** đường đến điểm đọc.

### Bài 5. Alias thay đổi cách hiểu phép ghi

```java
static int value(Box a, Box b) {
    a.value = 4; // w1
    b.value = 6; // w2
    return a.value;
}
```

**Câu hỏi:** Tại `return`, `a.value` chắc chắn được tạo bởi `w1` không?

**Đáp án:** Không. Nếu `a` và `b` là cùng đối tượng, `w2` ghi đè trường mà `return` đọc; nếu khác đối tượng, `w1` vẫn có hiệu lực. Cần phân tích alias/points-to hoặc hợp đồng về tính độc lập của tham chiếu để kết luận chính xác.

## 10. Tóm tắt kiến thức cốt lõi

1. **Reaching definitions trả lời “phép gán nào *có thể* đưa giá trị đến điểm dùng?”** Nó không tự tính giá trị cụ thể hoặc xác nhận lỗi bảo mật.
2. Mỗi phép gán tạo definition; các lệnh đọc là use; toán tử ghép như `+=` và `++` tạo **cả use lẫn definition**.
3. Với CFG cơ bản: `IN[B]` hợp `OUT` của tiền nhiệm; `OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])`. Đây là phân tích **xuôi, may, dùng hợp tập hợp**.
4. Một phép gán loại bỏ (*kill*) các định nghĩa cũ của cùng biến trên đường đi qua nó; điểm hợp lưu giữ các nguồn có thể đến từ những nhánh khác nhau.
5. Vòng lặp cần truyền dữ liệu đến **điểm cố định**; cùng một vị trí định nghĩa có thể được thực thi nhiều lần nhưng được biểu diễn bằng một phần tử trong tập.
6. Kết quả là cơ sở cho use–def/def–use và nhiều phân tích khác; **definite assignment, liveness, SSA, constant propagation và taint** vẫn có mục tiêu riêng.
7. Với Java thực tế, phải tính đến **alias, heap, lời gọi thư viện, đường ngoại lệ và độ khả thi của nhánh**. Một kết quả bảo thủ có thể gồm những nguồn không xảy ra trên một đường chạy cụ thể.

**Kết luận:** Khi đọc cảnh báo phân tích tĩnh, hãy tìm nơi biến được gán, những đường nào đưa phép gán đó đến điểm đọc và nơi nào có thể ghi đè nó. Reaching definitions cung cấp bộ khung chính xác để truy vết **nguồn định nghĩa**; kết hợp với kiểu, hợp đồng API và các miền phân tích trừu tượng mới tạo nên những kết luận hữu ích về lỗi Java và nguy cơ bảo mật.
