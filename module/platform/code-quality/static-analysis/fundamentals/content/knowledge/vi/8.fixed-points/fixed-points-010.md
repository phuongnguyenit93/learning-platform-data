# Mô phỏng vài vòng cập nhật trên CFG nhỏ

> **Bối cảnh:** Bài học thuộc chương **Điểm cố định** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giới thiệu cách phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào IDE, build, CI. Bài này tập trung vào một kỹ năng cụ thể: **tự tính vài lượt lan truyền thông tin qua đồ thị luồng điều khiển (CFG), nhìn thấy khi nào các trạng thái ngừng thay đổi và hiểu vì sao đó là một điểm cố định**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển một vòng lặp Java ngắn thành CFG có cạnh vào, cạnh quay lại (*back edge*) và cạnh thoát.
2. Phân biệt **lần lặp chương trình thực thi** với **lượt cập nhật thông tin của bộ phân tích tĩnh**.
3. Xác định miền trừu tượng, phần tử đáy `⊥`, phép hợp nhất `⊔`, trạng thái `IN/OUT` và hàm chuyển của mỗi nút.
4. Tính bằng tay ít nhất ba lượt cập nhật liên tiếp trên CFG và xác định trạng thái **ổn định**.
5. Hiểu phương trình điểm cố định, **điểm cố định nhỏ nhất** và tác dụng của thuật toán *worklist*.
6. Biết khi nào cần **widening**, vì sao dùng widening có thể khiến cảnh báo kém chính xác hơn, và cách kiểm tra điều kiện để giảm false positive.
7. Liên hệ quá trình này với phân tích luồng dữ liệu Java như nullability, khởi tạo biến, range analysis và bảo mật.

## 1. Điểm cố định trong phân tích chương trình là gì?

Khi đọc một đoạn mã không có vòng lặp, nhiều công cụ có thể truyền thông tin theo thứ tự từ đầu đến cuối: đầu ra của khối trước trở thành đầu vào của khối sau. Nhưng **vòng lặp tạo một cạnh quay lại**. Trạng thái tại đầu vòng lặp phụ thuộc cả dữ liệu lúc đi vào lần đầu lẫn dữ liệu đi ra từ thân vòng lặp rồi quay lại.

Nếu gọi `X` là thông tin đang giữ tại một vị trí và `F` là phép cập nhật thông tin do toàn bộ các đường điều khiển tác động, ta tìm trạng thái thỏa:

\[
F(X^*) = X^*
\]

`X*` là **điểm cố định** (*fixed point*): cập nhật thêm một lượt không làm thay đổi kết quả.

Với các phép phân tích nhằm thu thập mọi trạng thái có thể xảy ra, mục tiêu thường là **điểm cố định nhỏ nhất theo thứ tự thông tin của miền phân tích**. “Nhỏ nhất” ở đây có nghĩa biểu diễn **ít hành vi hơn nhưng vẫn bao phủ những hành vi thực cần xét**, không phải giá trị biến có số học nhỏ nhất.

> **Lưu ý:** Một chương trình chạy vòng lặp hai lần không có nghĩa bộ phân tích chỉ cần cập nhật CFG hai lượt. Số lượt cập nhật là công việc của thuật toán phân tích, phụ thuộc miền trừu tượng, thứ tự duyệt, cách hợp nhất và lịch xử lý worklist.

### Những thành phần cơ bản

| Thành phần | Ý nghĩa khi tính bằng tay |
| --- | --- |
| **CFG** | Đồ thị các khối lệnh với cạnh biểu diễn đường điều khiển có thể đi qua |
| **Trạng thái phân tích** | Những giá trị/tính chất mà công cụ đang xem là có thể tại một nút |
| **Hàm chuyển** | Cách câu lệnh cập nhật thông tin, ví dụ `x++` biến mỗi giá trị `v` thành `v+1` |
| **Phép hợp nhất (join)** | Kết hợp thông tin từ các cạnh đi vào một nút |
| **Phần tử đáy `⊥`** | Chưa có trạng thái nào được biết là có thể tới vị trí đó; không phải giá trị số 0 |
| **Cạnh quay lại** | Cạnh đưa thông tin sau thân vòng lặp về điều kiện lặp |
| **Điểm cố định** | Trạng thái không đổi sau khi áp dụng thêm các phép chuyển và join |

## 2. Ví dụ Java: một vòng lặp chỉ tăng từ 0 đến 2

Xét phương thức:

```java
static int countToTwo() {
    int x = 0;
    while (x < 2) {
        x++;
    }
    return x;
}
```

Khi chạy thực tế, phương thức tăng `x` từ 0 tới 1 rồi 2, sau đó điều kiện `x < 2` sai; kết quả trả về là **`2`**.

Nhưng phân tích tĩnh phải tìm cách biểu diễn **tất cả trạng thái có thể tới được** ở mỗi vị trí mà không giả định sẵn rằng một lệnh đã chạy bao nhiêu lần. Ta sẽ mô phỏng phép tính trên CFG và suy ra kết quả từ các quy tắc chuyển thông tin.

### 2.1. Tách thành bốn khối

- **E – Entry:** thực hiện `x = 0`.
- **H – Header:** kiểm tra `x < 2`, chọn nhánh đúng vào thân hoặc nhánh sai ra khỏi vòng.
- **B – Body:** thực hiện `x++` rồi quay lại `H`.
- **R – Return:** đọc và trả `x` ở nhánh thoát.

```mermaid
flowchart TD
    E["E: x = 0"] --> H{"H: x < 2 ?"}
    H -->|"true"| B["B: x = x + 1"]
    B -->|"back edge"| H
    H -->|"false"| R["R: return x"]
```

**Điểm cốt lõi:** `H` có **hai tiền nhiệm**: một từ `E` và một từ `B`. Nếu chỉ tính thông tin một lần theo thứ tự dòng mã, ta sẽ bỏ qua những giá trị xuất hiện khi vòng lặp quay lại.

### 2.2. Chọn miền dữ liệu đơn giản để mô phỏng

Trong ví dụ này, ta dùng **tập các giá trị nguyên có thể xảy ra** của `x` tại mỗi khối. Đây là miền tập hợp (*powerset*) đơn giản để học cách cập nhật; một công cụ thực tế thường phải dùng biểu diễn rút gọn vì tập giá trị có thể rất lớn.

Ký hiệu:

```text
{0}       : x có thể là 0
{0, 1}    : x có thể là 0 hoặc 1
{0, 1, 2} : x có thể là 0, 1 hoặc 2
∅         : chưa có giá trị/trạng thái nào có thể tới vị trí này
```

Với miền này:

- **`⊥ = ∅`**.
- **Join là hợp tập hợp:** `{0} ⊔ {1} = {0,1}`.
- **Chuyển qua `x++`:** `Inc(S) = {v+1 | v ∈ S}`.
- **Lọc nhánh đúng:** `True(S) = {v ∈ S | v < 2}`.
- **Lọc nhánh sai:** `False(S) = {v ∈ S | v ≥ 2}`.

Tập `∅` khác với `{0}`: `∅` đại diện không có trạng thái có thể tới, còn `{0}` là có trạng thái với giá trị bằng 0.

Vì bắt đầu từ `0` và chỉ tăng khi `x < 2`, các giá trị thực có thể tới tại đầu vòng chỉ nằm trong `{0,1,2}`. Ta không cần mô hình overflow của `int` trong riêng ví dụ này: trước `x++`, `x` chỉ có thể là 0 hoặc 1.

## 3. Viết phương trình trước khi cập nhật

Đặt `H` là tập giá trị của `x` **ngay trước khi đánh giá điều kiện vòng lặp**. Hai nguồn đưa giá trị tới `H` là:

1. Đường từ `E`, cung cấp `{0}`.
2. Đường từ `B` quay lại, cung cấp những giá trị nhận được sau khi tăng các giá trị đã đi vào nhánh đúng.

Do đó:

\[
H = \{0\} \cup \{v+1 \mid v \in H,\ v < 2\}
\]

Nếu gọi toán tử ở vế phải là `F`, ta có:

\[
F(S) = \{0\} \cup \{v+1 \mid v \in S,\ v < 2\}
\]

Và muốn tìm:

\[
H^* = F(H^*)
\]

Đây là phương trình điểm cố định cho dữ liệu tại header. Nó đồng thời chứa **giá trị khởi tạo**, **điều kiện rẽ nhánh** và **cạnh quay lại**.

Đường thoát tới `R` được tính riêng:

\[
R = \{v \in H \mid v \ge 2\}
\]

**Không được quên lọc theo cạnh:** nếu cứ đẩy mọi giá trị của `H` sang thân `B` mà không kiểm tra `x < 2`, ta sẽ mô hình hóa cả những lượt tăng không thể xảy ra.

## 4. Mô phỏng bốn lượt cập nhật tại header

Bắt đầu từ đáy `H₀ = ∅`. Ở mỗi lượt, dùng trạng thái của lượt trước để tính trạng thái mới:

\[
H_{k+1} = F(H_k)
\]

### Lượt 0: chưa thu thập thông tin

```text
H₀ = ∅

True(H₀)  = ∅
Inc(∅)    = ∅
False(H₀) = ∅
```

Đây là **trạng thái bắt đầu của phép tính**, không phải trạng thái chương trình sau khi chạy. Giá trị `0` sẽ được đưa vào bởi cạnh khởi tạo ở lần cập nhật đầu.

### Lượt 1: nhận giá trị từ Entry

```text
H₁ = {0} ∪ Inc(True(H₀))
   = {0} ∪ ∅
   = {0}
```

Đến header, ta đã biết `x = 0`. Vì `0 < 2`, nhánh đúng có thể đi vào thân vòng lặp:

```text
True(H₁)  = {0}
Inc({0})  = {1}
False(H₁) = ∅
```

Giá trị `1` từ thân `B` sẽ được chuyển về `H` ở lượt cập nhật tiếp theo.

### Lượt 2: nhận giá trị từ một lần quay lại

```text
H₂ = {0} ∪ Inc(True(H₁))
   = {0} ∪ {1}
   = {0,1}
```

Tại header giờ có hai trạng thái khả dĩ. Cả `0` lẫn `1` đều thỏa `x < 2`:

```text
True(H₂)  = {0,1}
Inc({0,1}) = {1,2}
False(H₂) = ∅
```

Thân vòng đã tạo thêm khả năng `x = 2` khi quay lại. Giá trị đó chưa nằm trong `H₂`; nó sẽ đi vào `H₃`.

### Lượt 3: thêm giá trị 2 và tìm đường thoát

```text
H₃ = {0} ∪ Inc(True(H₂))
   = {0} ∪ {1,2}
   = {0,1,2}
```

Kiểm tra điều kiện với ba giá trị:

```text
True(H₃)   = {0,1}
Inc({0,1}) = {1,2}

False(H₃)  = {2}
```

Giá trị `2` **không** quay lại thân vòng, vì `2 < 2` sai. Nó đi theo cạnh `false` tới `return x`.

### Lượt 4: kiểm tra đã ổn định chưa

```text
H₄ = {0} ∪ Inc(True(H₃))
   = {0} ∪ {1,2}
   = {0,1,2}

H₄ = H₃
```

Kết quả không thay đổi. Vì tất cả thông tin mới từ cạnh quay lại đã được hợp nhất, ta có **điểm cố định**:

\[
H^* = \{0,1,2\}
\]

Với nhánh thoát:

\[
R^* = \{2\}
\]

Bộ phân tích đã suy ra giá trị trả về của phương thức là **`2`** trong mô hình này.

### Bảng tổng hợp

| Lượt `k` | `Hₖ` tại đầu vòng | Nhánh `true`: `x < 2` | Sau `x++` | Nhánh `false` tới return |
| --- | --- | --- | --- | --- |
| 0 | `∅` | `∅` | `∅` | `∅` |
| 1 | `{0}` | `{0}` | `{1}` | `∅` |
| 2 | `{0,1}` | `{0,1}` | `{1,2}` | `∅` |
| 3 | `{0,1,2}` | `{0,1}` | `{1,2}` | `{2}` |
| 4 | `{0,1,2}` | `{0,1}` | `{1,2}` | `{2}` |

Đọc hàng 3 và 4: tập tại header không tăng thêm, nên không cần tiếp tục lan truyền. Các trạng thái trên cạnh `true`, cạnh quay lại và cạnh thoát cũng đã ổn định.

> **Đừng nhầm:** Dù bảng có bốn lượt cập nhật `H₁…H₄`, chương trình thực tế chỉ chạy thân vòng hai lần. “Lượt” ở bảng là lượt tính của bộ phân tích tĩnh, không phải số vòng của `while` lúc runtime.

## 5. Vì sao đây là điểm cố định nhỏ nhất?

Không chỉ có thể tồn tại một tập thỏa `F(S) = S`. Chẳng hạn, với hàm `F` được định nghĩa ở mục 3, tập `{0,1,2,9}` **không** là điểm cố định vì sau lọc và tăng, số 9 không được sinh lại. Nhưng một số điểm cố định lớn hơn có thể tồn tại nếu miền và phép chuyển cho phép thêm những trạng thái tự duy trì.

Trong mô hình đang xét, việc bắt đầu từ **`⊥ = ∅`** và lặp một phép chuyển **đơn điệu** cho chuỗi tăng:

```text
∅ ⊆ {0} ⊆ {0,1} ⊆ {0,1,2}
```

Tập `{0,1,2}` là tập nhỏ nhất chứa giá trị vào `0` và **đóng** dưới quy tắc “nếu `v < 2` thì quay lại với `v+1`”. Không cần thêm giá trị nào khác để giải thích hành vi khả dĩ.

Để giải thích cách chứng minh, ta có thể kiểm tra trực tiếp:

```text
F({0,1,2})
= {0} ∪ {v+1 | v ∈ {0,1,2}, v < 2}
= {0} ∪ {1,2}
= {0,1,2}
```

Vì vậy, `{0,1,2}` thực sự là điểm cố định. Nó cũng chứa mọi giá trị bắt buộc phải có: từ `0` sinh `1`, từ `1` sinh `2`. Bỏ bất cứ phần tử nào trong ba phần tử đó đều không còn là nghiệm đóng của phương trình.

Ở miền tập con hữu hạn của `{0,1,2}`, phép cập nhật đơn điệu từ đáy sẽ kết thúc. Trong phân tích tổng quát có miền vô hạn hoặc chuỗi trạng thái tăng không chặn, quá trình này có thể không dừng nếu không dùng kỹ thuật gia tốc.

## 6. Từ một phương trình đến phân tích mọi nút CFG

Ở mục 4 ta gộp hoạt động của CFG thành một hàm `F` tại header để dễ tính. Một công cụ thực tế thường duy trì thông tin ở **nhiều nút hoặc cạnh**.

Ký hiệu thông dụng:

- `IN[B]`: trạng thái khi đi vào khối `B`.
- `OUT[B]`: trạng thái sau khi thực hiện các lệnh của `B`.
- `Pred(B)`: những khối có cạnh dẫn tới `B`.
- `transfer_B`: hàm chuyển của khối `B`.

Với phân tích xuôi (*forward analysis*) và một phép join phù hợp:

\[
IN[B] = \bigsqcup_{P \in Pred(B)} OUT[P]
\]

\[
OUT[B] = transfer_B(IN[B])
\]

Khi có điều kiện rẽ nhánh, trạng thái gửi theo các cạnh khác nhau phải được **lọc bởi guard**. Có thể dùng một hàm chuyển riêng cho từng cạnh thay vì chỉ `OUT[B]` chung.

Trong ví dụ `countToTwo`:

| Khối/cạnh | Hàm chuyển cho tập giá trị |
| --- | --- |
| `E`: `x = 0` | Tạo tập `{0}` |
| `H → B` (điều kiện đúng) | Giữ `v < 2` |
| `B`: `x++` | Đổi mỗi `v` thành `v+1` |
| `B → H` | Chuyển tập sau `B` về header |
| `H → R` (điều kiện sai) | Giữ `v ≥ 2` |
| `R`: `return x` | Đọc các giá trị trên cạnh thoát |

Đặc biệt, **join ở header** không phải cộng các giá trị hay lấy trung bình. Nó gộp **các khả năng**. Với miền tập hợp, join là phép hợp. Với miền khoảng, join là khoảng nhỏ nhất chứa cả hai khoảng. Với nullability, join giữa `Null` và `NonNull` thường là `MaybeNull`.

### Nút không tới được phải xử lý ra sao?

Nếu một cạnh không thể xảy ra, trạng thái của cạnh là `⊥`. Khi tính join:

```text
{0} ⊔ ∅ = {0}
```

Điều này thể hiện đường không tới được **không thêm** khả năng mới. Không được nhầm `⊥` với “biến bằng 0”: trong ví dụ đầu, `{0}` là một trạng thái có thể xảy ra, còn `∅` là không có trạng thái.

## 7. Thuật toán worklist: chỉ cập nhật nơi có thay đổi

Bảng ở mục 4 dùng **các lượt đồng bộ** tại header: `Hₖ₊₁` được tính từ `Hₖ`. Cách này dễ học, nhưng một bộ phân tích thực tế thường dùng **worklist** để tránh duyệt lại những phần không thay đổi.

Ý tưởng:

1. Đặt trạng thái mọi nút về `⊥`.
2. Đưa thông tin khởi tạo từ `Entry` vào hàng đợi.
3. Lấy một mục ra, hợp nhất vào trạng thái của nút đích.
4. Nếu trạng thái **không thay đổi**, không cần lan truyền từ nút đó.
5. Nếu trạng thái **thay đổi**, áp dụng hàm chuyển và chuyển kết quả qua các cạnh đi ra.
6. Tiếp tục cho tới khi hàng đợi trống.

Mã giả:

```text
for each node:
    state[node] = BOTTOM

worklist.push((ENTRY, initialState))

while worklist is not empty:
    (node, incoming) = worklist.pop()
    updated = join(state[node], incoming)

    if updated == state[node]:
        continue

    state[node] = updated

    for each edge from node to successor:
        outgoing = edgeTransfer(edge, transfer(node, updated))
        worklist.push((successor, outgoing))

return state
```

Đây là **mô tả khái niệm**, chưa phải một framework tổng quát xử lý mọi loại CFG, exception và miền trừu tượng. Với bài toán xuôi, nó cho thấy yếu tố quyết định: **một nút chỉ kích hoạt tính tiếp khi thông tin mới thực sự thay đổi trạng thái**.

### Worklist có thể xử lý cùng nút nhiều lần

Một chuỗi cập nhật có thể trông như:

```text
E gửi {0}      → H đổi từ ∅ thành {0}
H nhánh true   → B nhận {0}
B gửi {1}      → H đổi thành {0,1}
H nhánh true   → B nhận {0,1}
B gửi {1,2}    → H đổi thành {0,1,2}
H nhánh false  → R nhận {2}
B gửi lại      → H không đổi: không cần xử lý tiếp
```

Thứ tự chính xác phụ thuộc cách hàng đợi được tổ chức (FIFO, LIFO, thứ tự duyệt CFG...) và cách công cụ lưu trạng thái trên cạnh. **Các lịch xử lý khác nhau có thể cần số bước khác nhau nhưng vẫn hội tụ về cùng điểm cố định nhỏ nhất** khi miền và hàm chuyển thỏa các điều kiện của phép tính và không dùng heuristic làm thay đổi kết quả.

Với đồ thị lớn, việc sắp lịch theo các thành phần liên thông mạnh (*strongly connected components, SCC*) có thể giảm số lần cập nhật không cần thiết trong vòng lặp. Tuy nhiên, đây là tối ưu triển khai; để hiểu bài, chỉ cần nắm “có thay đổi mới lan truyền tiếp”.

## 8. Đổi miền biểu diễn: cùng CFG, kết quả và chi phí khác nhau

Trong ví dụ `countToTwo`, ta dùng **tập giá trị chính xác** để minh họa. Nếu phân tích một biến `int` với rất nhiều giá trị hoặc một vòng lặp không có cận cố định, việc giữ từng số riêng lẻ có thể quá tốn bộ nhớ.

Một miền thường dùng là **khoảng số** (*interval domain*).

### 8.1. Join trên miền khoảng

Ta biểu diễn tập `{0,1}` bằng khoảng `[0,1]`, còn `{0,1,2}` bằng `[0,2]`. Trong ví dụ này, các tập liên tiếp nên khoảng không tạo giá trị dư.

| Lượt | Tập giá trị tại `H` | Khoảng tương ứng |
| --- | --- | --- |
| 0 | `∅` | `⊥` |
| 1 | `{0}` | `[0,0]` |
| 2 | `{0,1}` | `[0,1]` |
| 3 | `{0,1,2}` | `[0,2]` |
| 4 | `{0,1,2}` | `[0,2]` (ổn định) |

Với một khoảng `[a,b]`, các phép chuyển đơn giản:

```text
Guard x < 2  : giao [a,b] với (-∞,1]
Guard x >= 2 : giao [a,b] với [2,+∞)
x++          : [a,b] → [a+1,b+1], nếu không xảy ra overflow
Join         : hull([a,b], [c,d]) = [min(a,c), max(b,d)]
```

Điều kiện về **overflow** rất quan trọng: các công thức khoảng số học trên số nguyên toán học không tự động đúng cho `int` Java 32 bit. Công cụ muốn sound phải mô hình hóa overflow, giới hạn miền đầu vào hoặc trả kết quả bao phủ đủ mọi giá trị runtime.

Trong `countToTwo`, guard bảo đảm `x++` chỉ chạy khi `x ∈ {0,1}`, nên không có overflow và các công thức trên là hợp lệ.

### 8.2. Một join làm mất thông tin

Xét ví dụ khác:

```java
static int divideByOneOrMinusOne(boolean choice) {
    int d;
    if (choice) {
        d = 1;
    } else {
        d = -1;
    }
    return 10 / d;
}
```

Tập thực ngay trước phép chia là `{-1,1}` nên **không có đường chia cho 0**.

Nhưng join trong miền khoảng:

```text
[-1,-1] ⊔ [1,1] = [-1,1]
```

Khoảng `[-1,1]` chứa giá trị `0` dư. Một công cụ chỉ giữ khoảng có thể báo `POSSIBLE_DIVISION_BY_ZERO` dù mã không có đường lỗi đó. Đây là **false positive do xấp xỉ**, không phải kết luận rằng Java thực sự dùng `d = 0`.

Bài học: **điểm cố định của miền trừu tượng có thể ổn định nhưng vẫn chứa thông tin dư**. “Đã hội tụ” không có nghĩa “đã mô tả chính xác mọi hành vi”.

## 9. Vì sao không phải lúc nào lặp từ đáy cũng kết thúc nhanh?

Đối với các tập hữu hạn có số phần tử nhỏ, chuỗi tăng của thông tin chỉ có thể thay đổi hữu hạn lần. Nhưng phân tích khoảng số nguyên toán học có thể sinh một chuỗi không có cận trên hữu hạn.

Mô phỏng một vòng lặp có thể tăng nhiều lần:

```java
static int advance(int limit) {
    int x = 0;
    while (x < limit) {
        x++;
    }
    return x;
}
```

Nếu `limit` không biết trước, công cụ có thể cần biểu diễn khoảng giá trị lớn hoặc rất nhiều trạng thái. Nếu coi `x` là số nguyên toán học và chưa có đủ ràng buộc cận, phép cập nhật ngây thơ có thể sinh chuỗi:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

Với Java `int`, miền giá trị thực là hữu hạn nhưng rất lớn; ngoài ra, phép `x++` có thể overflow nếu không được chứng minh là không xảy ra. Vì vậy, không nên lấy trực giác về số nguyên toán học rồi bỏ qua ngữ nghĩa Java khi kiểm chứng tính sound của một analyzer.

### 9.1. Widening: chấp nhận mất chi tiết để hội tụ

**Widening** là phép mở rộng có kiểm soát giúp chuỗi thông tin đạt trạng thái ổn định sau hữu hạn bước trong những miền có chuỗi tăng dài hoặc vô hạn.

Ví dụ khái niệm trên miền khoảng số nguyên toán học:

```text
Trạng thái cũ : [0,0]
Trạng thái mới: [0,1]
Widening      : [0,+∞]
```

Khoảng `[0,+∞]` bao phủ mọi giá trị `x` không âm nhưng kém chính xác hơn `[0,1]`. Nó có thể khiến công cụ khó chứng minh biên trên, ví dụ “chỉ số luôn nhỏ hơn độ dài mảng”.

**Widening không phải phép cập nhật thông thường trong bảng `countToTwo`.** Ở bài toán nhỏ đó, ba giá trị `0,1,2` đã đủ để hội tụ chính xác. Widening cần thiết hơn khi phép phân tích trên miền lớn không thể chờ tăng từng bước.

### 9.2. Narrowing: cố gắng thu hẹp lại sau widening

Sau khi widening đã cho kết quả bao phủ đủ, một số thuật toán thực hiện thêm vòng **narrowing** để khai thác điều kiện và giảm phần dư.

Chẳng hạn nếu biết `x ≥ 0` và nhánh điều kiện `x < 2`, giá trị đi vào thân vòng lặp có thể thu hẹp về `[0,1]`, dù trạng thái trước lọc là `[0,+∞]`. Sau phép tăng an toàn, kết quả trên cạnh quay lại thuộc `[1,2]`.

Với phân tích có widening, điều quan trọng là kiểm tra **trạng thái cuối cùng sau các phép cập nhật/gia tốc**, thay vì kết luận rằng mọi widening đều tạo cùng mức false positive. Kết quả phụ thuộc ngưỡng widening, thứ tự duyệt, điều kiện lọc, kỹ thuật narrowing và miền trừu tượng.

## 10. Tính đơn điệu, tính bảo thủ và điều kiện hội tụ

Ba khái niệm này liên quan nhưng khác nhau:

| Khái niệm | Câu hỏi | Ví dụ trong bài |
| --- | --- | --- |
| **Đơn điệu (monotonicity)** | Khi đầu vào biểu diễn nhiều trạng thái hơn, kết quả có biểu diễn ít hơn một cách sai quy tắc thứ tự không? | `S ⊆ T` thì `F(S) ⊆ F(T)` cho phép chuyển của `countToTwo` |
| **Tính bảo thủ (sound over-approximation)** | Mọi trạng thái thực có nằm trong tập do phân tích biểu diễn không? | Tập ở `H` phải chứa mọi giá trị có thể tới đầu vòng |
| **Hội tụ (convergence)** | Sau hữu hạn cập nhật, thuật toán có dừng tại trạng thái ổn định không? | `H₃ = H₄ = {0,1,2}` |

Một phép chuyển đơn điệu trên miền hữu hạn và cập nhật từ đáy bằng join có thể hội tụ sau hữu hạn bước. Nhưng **đơn điệu riêng nó không bảo đảm vòng lặp tính toán kết thúc trên mọi miền vô hạn**. Widening được thiết kế để xử lý vấn đề này trong nhiều framework.

Trong một thiết kế phân tích tĩnh, phải xét đồng thời:

- **Miền:** nó có biểu diễn được thuộc tính cần chứng minh không?
- **Hàm chuyển:** có bao phủ đúng ngữ nghĩa câu lệnh Java, cả phép toán và ngoại lệ không?
- **Phép join:** có giữ mọi trạng thái từ các nhánh tiền nhiệm không?
- **Chiến lược lặp:** có đạt được một trạng thái ổn định trong giới hạn tài nguyên không?
- **Giả định:** reflection, thư viện, luồng đồng thời và môi trường bên ngoài được mô hình hóa tới đâu?

Một trạng thái ổn định nhưng **thiếu đường đi thực** không phải bằng chứng an toàn. Một trạng thái sound nhưng quá rộng có thể sinh nhiều cảnh báo giả.

## 11. Liên hệ tới những kiểu phân tích Java thường gặp

Người dùng công cụ static analysis không cần tự tính mọi fixpoint, nhưng hiểu bảng cập nhật giúp đọc cảnh báo chính xác hơn.

### 11.1. Phân tích nullability qua vòng lặp

```java
static int lastLength(String[] values) {
    String last = null;
    for (String value : values) {
        last = value;
    }
    return last.length();
}
```

`last` bắt đầu là `null`. Nếu mảng rỗng, thân vòng lặp **không chạy**; `last.length()` ném `NullPointerException`. Ngay cả khi mảng không rỗng, phần tử cuối có thể `null`.

Một phân tích nullability có thể dùng miền:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `Null` | Chắc chắn `null` |
| `NonNull` | Chắc chắn khác `null` |
| `MaybeNull` | Có thể `null` hoặc khác `null` |
| `⊥` | Không có trạng thái tới được |

Tại điểm hợp nhất trước điều kiện vòng, trạng thái đến từ khởi tạo `Null` và trạng thái từ thân `MaybeNull` có thể join thành `MaybeNull`. Sau khi hội tụ, cảnh báo `POSSIBLE_NULL_DEREFERENCE` có cơ sở: **tồn tại đầu vào thực** như mảng rỗng.

Nếu hợp đồng muốn trả 0 khi không có phần tử/`null`, một cách viết rõ ràng là:

```java
static int lastLength(String[] values) {
    if (values == null) {
        return 0;
    }
    String last = null;
    for (String value : values) {
        last = value;
    }
    return last == null ? 0 : last.length();
}
```

Giá trị `0` là **quyết định nghiệp vụ của ví dụ**, không phải sửa chữa duy nhất. Điểm quan trọng là điều kiện cuối bảo vệ dereference trên tất cả đường thoát.

### 11.2. Đã khởi tạo và chắc chắn khác `null` là hai thuộc tính khác nhau

```java
static String selectedName(boolean enabled) {
    String result = null;
    if (enabled) {
        result = "ready";
    }
    return result;
}
```

Biến `result` đã **definitely assigned** ngay từ đầu vì đã nhận `null`. Nhưng tại `return`, kết quả có thể là `null` hoặc `"ready"`.

Một phân tích definite assignment (dạng **must**) và một phân tích nullability (thường dùng mô hình các khả năng **may**) có phép hợp nhất khác nhau. Không được đồng nhất “đã có một giá trị” với “giá trị an toàn để dereference”.

### 11.3. Taint analysis qua vòng lặp

Giả sử ứng dụng thu thập chuỗi từ một nguồn bên ngoài và nối nhiều lần:

```java
static String joinInputs(java.util.List<String> userInputs) {
    String result = "";
    for (String part : userInputs) {
        result = result + part;
    }
    return result;
}
```

Nếu `part` có thể là dữ liệu không đáng tin, thuộc tính `Tainted` có thể được truyền qua phép nối chuỗi. Vòng lặp đòi hỏi lan truyền thuộc tính qua cạnh quay lại cho đến khi trạng thái tại đầu vòng ổn định.

Một miền taint đơn giản có thể là tập các khả năng `{Trusted, Tainted}`; join là phép hợp và biến `result` thành `Tainted` khi cộng vào dữ liệu `Tainted` theo chính sách taint đã định nghĩa. Nhưng kết quả thực tế còn phụ thuộc cách công cụ xử lý `null`, các hàm làm sạch dữ liệu và điểm sink. **Có taint không tự động đồng nghĩa với đã khai thác được lỗ hổng**.

### 11.4. Phân tích đường đi trong Java bytecode

Một analyzer trên bytecode có thể dựng CFG từ lệnh JVM, nhảy điều kiện, table switch và exception table. Cạnh ngoại lệ từ một lời gọi có thể làm trạng thái tại handler thay đổi, sau đó lan truyền tiếp qua CFG. Thuật toán điểm cố định vẫn áp dụng về nguyên lý, nhưng hàm chuyển phải phản ánh ngữ nghĩa bytecode, stack/locals, gọi phương thức và các cạnh ngoại lệ được mô hình hóa.

Vì thế, cùng một bài toán “lan truyền thông tin đến khi ổn định” có thể xuất hiện trong phân tích mã nguồn lẫn bytecode, dù biểu diễn và loại rule khác nhau.

## 12. Cách kiểm tra một cảnh báo dựa trên điểm cố định

Giả sử công cụ báo:

```text
Rule: POSSIBLE_DIVISION_BY_ZERO
Location: Calculator.java:42
State at division: denominator in [-1, 1]
Path: branches join before division
```

Đây là ví dụ định dạng minh họa. Để đánh giá:

1. **Xác định nút CFG và đường vào:** Có bao nhiêu nhánh và cạnh quay lại tới phép chia?
2. **Xem miền được dùng:** Công cụ lưu từng giá trị, khoảng, dấu số, điều kiện nhánh hay quan hệ giữa các biến?
3. **Kiểm tra phép join:** Giá trị `0` xuất hiện do code thực gán hay chỉ do khoảng `[-1,1]` chứa nó?
4. **Xem vòng lặp đã ổn định chưa:** Cảnh báo lấy trạng thái cuối hay một trạng thái trung gian đang được tính?
5. **Tìm đầu vào cụ thể:** Có thể tạo một đường đi hợp lệ với mẫu số bằng 0 không?
6. **Sửa đúng nguyên nhân nếu có lỗi:** Thêm guard, ràng buộc tiền điều kiện hoặc sửa phép tính.
7. **Nếu là false positive:** Ghi rõ bất biến/đường đi loại trừ lỗi; cân nhắc cải thiện cách viết hoặc mô hình phân tích trước khi suppress.
8. **Chạy lại IDE/build/CI:** Xác minh cảnh báo và kiểm thử bảo vệ đường đi rủi ro.

**Không nên suy rằng công cụ đã “chạy thử vòng lặp” vì nó báo xấp xỉ trạng thái sau vài lượt.** Bộ phân tích chỉ đang tính các ràng buộc trừu tượng hoặc tập trạng thái, có thể độc lập với số lần chạy runtime.

## 13. Bài tập thực hành tính bằng tay

### Bài 1 — Hoàn thành hai lượt tiếp theo

Cho phương trình:

\[
H_{k+1} = \{0\} \cup \{v+1 \mid v \in H_k,\ v < 3\}
\]

với `H₀ = ∅`. Hãy tính `H₁` đến `H₅`, nêu khi nào ổn định. Đây là vòng lặp tương ứng với `int x=0; while (x<3) x++;`.

### Bài 2 — Đọc lại bảng chính

Với `countToTwo`, tại sao `H₂={0,1}` chứ chưa phải `{0,1,2}`? Khi nào `2` xuất hiện trên cạnh `false` để đi tới `return x`? Trong thuật toán worklist không đồng bộ, câu trả lời về *số bước xử lý hàng đợi* có bắt buộc giống số lượt trong bảng không?

### Bài 3 — Phân biệt đáy và giá trị 0

Giải thích sự khác nhau giữa `⊥ = ∅` và `{0}` trong miền tập giá trị. Nếu join `{0}` với `∅`, kết quả là gì? Nếu join `{0}` với `{1}`, kết quả là gì?

### Bài 4 — Lọc điều kiện trước khi cập nhật

Tại header, ta có `H={0,1,2}` cho vòng lặp `while(x<2) x++;`. Nếu không lọc nhánh `x<2` mà gửi toàn bộ `H` vào `x++`, ta sẽ tạo thêm giá trị nào không thực sự xảy ra? Vì sao điều này có thể làm cảnh báo kém chính xác?

### Bài 5 — Join miền khoảng

Hai nhánh lần lượt cho `d=-2` và `d=2`, sau đó code thực hiện `100/d`. Viết tập giá trị thực, khoảng nhỏ nhất bao phủ và giải thích có nên kết luận chia cho 0 thực sự xảy ra chỉ từ khoảng hay không.

### Bài 6 — Điểm cố định và widening

Giả sử phân tích khoảng gặp chuỗi `[0,0]`, `[0,1]`, `[0,2]`, ... rất dài. Tại sao một thuật toán có thể dùng widening? Sau widening thành `[0,+∞]`, công cụ có thể mất thông tin nào? Nêu một cách cải thiện độ chính xác.

### Bài 7 — Phân tích nullability qua vòng lặp

Với `lastLength` ở mục 11.1, đưa ra một đầu vào gây `NullPointerException`. Nếu chỉ biết phần tử của mảng là `NonNull` nhưng mảng có thể rỗng, cảnh báo tại `last.length()` còn có cơ sở không?

### Gợi ý đáp án

- **Bài 1:** `H₁={0}`, `H₂={0,1}`, `H₃={0,1,2}`, `H₄={0,1,2,3}`, `H₅={0,1,2,3}`. Ổn định tại `H₄=H₅`; cạnh thoát chỉ nhận `{3}`.
- **Bài 2:** `H₂` được tính từ `H₁={0}` nên chỉ thêm `1`. Giá trị `2` đi vào `H₃` và theo cạnh `false` ở lượt 3. Worklist có thể có số bước khác do lịch xử lý nhưng vẫn tìm cùng điểm cố định trong mô hình này.
- **Bài 3:** `∅` nghĩa là không có trạng thái tới được, còn `{0}` nghĩa là có trạng thái với `x=0`. `{0} ⊔ ∅ = {0}`; `{0} ⊔ {1} = {0,1}`.
- **Bài 4:** Nếu tăng cả `2`, xuất hiện `3` giả trên back edge. Sau đó phân tích có thể nghĩ vòng còn nhiều giá trị, khiến mất kết luận chính xác rằng phương thức trả `2`.
- **Bài 5:** Tập thực `{-2,2}`; khoảng `[-2,2]` chứa thêm `0`. Không có đường thực nào gán `0` theo ví dụ, nên cảnh báo chia cho 0 từ khoảng có thể là false positive.
- **Bài 6:** Widening giúp hội tụ nhanh, đổi lại có thể mất cận trên cụ thể. Có thể dùng ngưỡng widening, lọc nhánh, narrowing hoặc miền chính xác hơn.
- **Bài 7:** Mảng rỗng làm `last` giữ `null`. Ngay cả khi mọi phần tử khác `null`, mảng rỗng vẫn có thể gây lỗi, vì thân vòng không chạy lần nào.

## 14. Những điều cần nhớ

- Điểm cố định là trạng thái **cập nhật thêm cũng không đổi**: `F(X*) = X*`. Với phân tích xuôi đơn điệu từ đáy, ta thường tìm điểm cố định nhỏ nhất phù hợp các phương trình luồng dữ liệu.
- Trên CFG có vòng lặp, nút header nhận thông tin từ **Entry** và **back edge**. Vì vậy phải lặp phép join và transfer.
- Ví dụ `countToTwo` cho chuỗi `∅ → {0} → {0,1} → {0,1,2}`; khi bước tiếp không đổi, trạng thái ở header đã ổn định. Nhánh thoát chỉ nhận `{2}`.
- **Đừng nhầm số lượt tính phân tích với số lần lặp runtime.** Một phương pháp worklist có thể cập nhật cùng nút nhiều lần và dừng khi không còn thay đổi.
- Phép join phụ thuộc **miền trừu tượng**: tập giá trị dùng phép hợp; khoảng dùng bao khoảng; nullability và taint có lattice riêng.
- Điểm cố định ổn định **không đồng nghĩa** kết quả chính xác tuyệt đối; xấp xỉ và widening có thể giữ trạng thái dư dẫn đến false positive.
- Tính đúng của phân tích phụ thuộc miền, phép chuyển, xử lý điều kiện, ngoại lệ, overflow và giả định về chương trình Java.
- Hiểu được bảng cập nhật giúp bạn đọc cảnh báo static analysis trong IDE, build và CI như một **kết luận về trạng thái có thể xảy ra**, rồi xác minh bằng đường đi thực tế và hợp đồng mã.

**Thuật ngữ:** control-flow graph (CFG), basic block, header, back edge, forward data-flow analysis, transfer function, join, bottom, lattice, IN/OUT, worklist, fixed point, least fixed point, monotonicity, convergence, interval domain, widening, narrowing, false positive.

**Ghi chú về mức độ khái quát:** Phép tính tay ở bài này dùng một miền tập giá trị nhỏ, không nhằm mô phỏng toàn bộ cách một bộ phân tích Java xử lý heap, đồng thời, reflection hay exception. Những công cụ triển khai có thể dùng cách sắp lịch, miền và mức bảo đảm khác nhau, nhưng nguyên tắc lan truyền thông tin tới điểm cố định vẫn là nền tảng của nhiều phân tích luồng dữ liệu.
