# Điểm cố định là gì trong hệ phương trình luồng dữ liệu

## Mục tiêu học tập

Khi chương trình có vòng lặp, kết quả phân tích ở đầu vòng lặp phụ thuộc vào giá trị **được đưa trở lại từ cuối vòng lặp**. Không thể phân tích chính xác bằng cách chỉ đi qua từng dòng mã một lần: một lần tính có thể tạo ra thông tin mới, và thông tin đó lại làm thay đổi kết quả của những khối đã phân tích trước đó. **Điểm cố định** (*fixed point*) là trạng thái mà việc giải lại các phương trình luồng dữ liệu không còn làm thay đổi kết quả.

Sau bài học, bạn có thể:

- Giải thích vì sao các phương trình `IN[B]` và `OUT[B]` phụ thuộc lẫn nhau khi đồ thị luồng điều khiển (CFG) có chu trình.
- Phát biểu khái niệm **điểm cố định**, **điểm cố định nhỏ nhất** (*least fixed point*) và ý nghĩa của thứ tự trên miền trừu tượng.
- Tính bằng tay các lượt lặp của bài toán **reaching definitions** trên một vòng lặp Java.
- Phân biệt phân tích tiến và phân tích ngược, hiểu nguyên lý của thuật toán **worklist** và điều kiện hội tụ.
- Giải thích khi nào cần **widening**, tại sao hội tụ không đồng nghĩa phân tích tuyệt đối chính xác, và cách liên hệ kết quả với cảnh báo bảo mật/chất lượng mã.

Bài thuộc chương **Điểm cố định** của học phần phân tích tĩnh mã nguồn và bytecode Java. Mục tiêu của các ví dụ là làm rõ cơ chế lặp và hội tụ của *phân tích luồng dữ liệu*, không yêu cầu viết một trình biên dịch hoàn chỉnh.

## 1. Vì sao phân tích một lượt chưa đủ?

Xét mã Java:

```java
static int countUp(int limit) {
    int count = 0;                 // d0: định nghĩa đầu tiên
    while (count < limit) {
        count = count + 1;         // u1: đọc count cũ; d1: định nghĩa mới
    }
    return count;                  // u2: đọc count
}
```

Giả sử ta muốn biết **phép gán nào có thể tạo ra giá trị được đọc** tại `return count`.

- Nếu `limit <= 0`, vòng lặp không chạy, và `return count` đọc giá trị từ **d0**.
- Nếu `limit > 0`, vòng lặp có thể chạy, và lần đọc cuối cùng lấy giá trị từ **d1** trong một lượt lặp.
- Tại điều kiện `count < limit`, giá trị `count` có thể đến từ d0 khi mới vào hoặc d1 khi quay lại từ thân vòng lặp.

Một lần quét từ đầu phương thức có thể phát hiện d0, sau đó gặp d1, nhưng phải **quay lại điều kiện vòng lặp** để cập nhật thông tin mà d1 mang tới. Một vòng lặp lồng nhiều vòng lặp có thể làm thông tin lan truyền qua nhiều chu trình trước khi ổn định.

Lưu ý: d1 là **một vị trí định nghĩa tĩnh**, dù lệnh đó có thể được thực thi nhiều lần. Phân tích reaching definitions theo tập vị trí lệnh không tạo một nhãn d1 mới cho từng lần chạy.

### 1.1. CFG của ví dụ

Để dễ đọc, tách mã thành bốn khối cơ bản:

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: count = 0 (d0)"]
    B1 --> B2{"B2: count < limit?"}
    B2 -->|Đúng| B3["B3: count = count + 1 (u1, d1)"]
    B3 -->|Cạnh quay lại| B2
    B2 -->|Sai| B4["B4: return count (u2)"]
    B4 --> X([Exit])
```

Tại **B2**, thông tin đi tới từ cả **B1** và **B3**. Nhưng thông tin ở B3 lại phụ thuộc vào thông tin từ B2. Đây là **phụ thuộc vòng**: kết quả của một khối là đầu vào cho chính nó thông qua các cạnh của CFG.

Không thể giải hệ phụ thuộc này chỉ bằng cách tính một lượt theo thứ tự dòng mã; cần một cơ chế **lặp cho tới ổn định**.

## 2. Các phương trình luồng dữ liệu là một hệ phụ thuộc

Đặt:

- `IN[B]`: thông tin phân tích **ngay trước** khối B.
- `OUT[B]`: thông tin phân tích **ngay sau** khối B.
- `Pred(B)`: tập **khối tiền nhiệm** có cạnh CFG đi vào B.
- `Succ(B)`: tập **khối kế nhiệm** có cạnh CFG đi ra từ B.
- `F_B`: **hàm chuyển** (*transfer function*) mô tả tác dụng của các lệnh trong B.
- `⊔`: phép **join**, hợp nhất thông tin đến từ nhiều đường.

Trong một bài toán **phân tích tiến** (*forward analysis*) theo kiểu “có thể xảy ra” (*may analysis*), dạng tổng quát là:

```text
IN[B]  = join(OUT[P] với mọi P thuộc Pred(B))
OUT[B] = F_B(IN[B])
```

Các phương trình nói rằng thông tin ở đầu mỗi khối được quyết định bởi các khối đi trước; thông tin ở cuối khối được quyết định bởi việc thực hiện các lệnh bên trong khối trên mô tả đầu vào đó.

### 2.1. Một phép gán có thể sinh và loại bỏ định nghĩa

Trong bài toán **reaching definitions**, mỗi phần tử thông tin là **tập nhãn vị trí định nghĩa**, chẳng hạn `{d0, d1}`. Với khối B:

- `GEN[B]`: các định nghĩa của B có thể tới **cuối B** mà không bị định nghĩa khác trong B ghi đè.
- `KILL[B]`: các định nghĩa cũ của những biến B gán lại và vì vậy không thể tiếp tục tới cuối B.
- `OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])`.
- `IN[B] = ⋃ OUT[P]` với mọi tiền nhiệm P.

```text
IN[B]  = ⋃ OUT[P]                     (P ∈ Pred(B))
OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])
```

Đây là **may analysis**, nên dùng **phép hợp `∪`**: một định nghĩa được xem là có thể tới vị trí B nếu tồn tại ít nhất một đường đi được mô hình hóa đưa nó tới đó mà không bị ghi đè.

Đối với phương thức `countUp`:

| Khối | `GEN` (cho biến `count`) | `KILL` (cho biến `count`) | Ý nghĩa |
| --- | --- | --- | --- |
| B1 | `{d0}` | `{d1}` | Gán `count = 0` làm d0 trở thành định nghĩa hiện hành |
| B2 | `∅` | `∅` | Chỉ đọc `count` để kiểm tra điều kiện |
| B3 | `{d1}` | `{d0}` | Đọc giá trị cũ rồi gán giá trị mới d1 |
| B4 | `∅` | `∅` | Chỉ đọc `count` để trả về |

Các tập `GEN/KILL` ở bảng này chỉ xét **hai định nghĩa d0 và d1** của biến `count`. Với nhiều biến, tập toàn cục còn có các vị trí định nghĩa của tham số và các biến khác.

### 2.2. Phương trình cụ thể của CFG

Với B1 là điểm đi vào từ `Entry` và ranh giới phân tích trống cho định nghĩa cục bộ `count`:

```text
OUT[B1] = {d0}

IN[B2]  = OUT[B1] ∪ OUT[B3]
OUT[B2] = IN[B2]                // B2 không gán count

IN[B3]  = OUT[B2]
OUT[B3] = {d1}                 // d1 ghi đè d0

IN[B4]  = OUT[B2]
OUT[B4] = IN[B4]                // B4 chỉ đọc và return
```

Thay thế các công thức vào nhau:

```text
IN[B2] = {d0} ∪ {d1} = {d0, d1}
```

Đây là **nghiệm cuối cùng** trong ví dụ đơn giản. Nhưng với CFG lớn hoặc hàm chuyển phức tạp, không thể luôn thay thế đại số bằng tay. Bộ phân tích giải hệ phương trình bằng thuật toán lặp tổng quát.

## 3. Điểm cố định: kết quả không đổi sau khi tính lại

Cho một phép biến đổi trạng thái phân tích `F`, một **điểm cố định** là giá trị `X` thỏa:

```text
F(X) = X
```

Với hệ phương trình luồng dữ liệu trên nhiều khối, `X` không nhất thiết là một số hay một tập đơn lẻ; đó có thể là **vector gồm tất cả tập IN/OUT** của mọi khối:

```text
X = (IN[B1], OUT[B1], IN[B2], OUT[B2], ...)
```

Hàm `F` nhận vector kết quả hiện tại, tính lại các phương trình bằng cách truyền và hợp nhất thông tin, rồi tạo vector mới. Khi mọi phương trình đều đã được thỏa mà không có thay đổi, ta đạt điểm cố định.

### 3.1. Điểm cố định của phân tích không phải trạng thái đứng yên khi chạy chương trình

Đây là hai ý khác nhau:

- **Chương trình khi chạy** có thể tiếp tục lặp, tăng biến, thay đổi heap hoặc xử lý các request mãi.
- **Thuật toán phân tích tĩnh** đạt điểm cố định khi **mô tả trừu tượng các khả năng** đã ổn định sau các lượt truyền qua CFG.

Ví dụ, `countUp` có thể lặp hàng triệu lần; reaching definitions vẫn chỉ cần hai nhãn d0 và d1 để mô tả những vị trí gán có thể tới, nên thuật toán có thể hội tụ rất nhanh.

### 3.2. Vì sao cần nói “điểm cố định nhỏ nhất”?

Trong hệ phương trình trên miền có thứ tự, **có thể có nhiều điểm cố định**. Ta thường muốn **điểm cố định nhỏ nhất** (*least fixed point*, viết tắt **LFP**) theo thứ tự thông tin của miền đã chọn.

Trong reaching definitions:

- Miền là tập con của tập định nghĩa hữu hạn `D`, ký hiệu `P(D)`.
- Thứ tự là **quan hệ bao hàm tập**: `A ⊆ B`.
- `⊥ = ∅` là phần tử nhỏ nhất: ban đầu chưa biết định nghĩa nào có thể tới.
- Join là **hợp tập** `A ∪ B`.

Vì mọi phép chuyển của reaching definitions được thiết kế **đơn điệu** (*monotone*), bắt đầu từ `⊥` và lặp truyền thông tin theo đúng quy tắc sẽ tiến dần về nghiệm nhỏ nhất, nếu các điều kiện hội tụ của miền và lịch xử lý được đáp ứng.

Vì sao “nhỏ nhất” hữu ích? Ví dụ, gắn `{d0, d1}` cho **mọi khối** là một mô tả quá rộng, có thể thỏa một số ràng buộc bao hàm nhưng tạo ra nhiều đường def-use không thực tế. LFP cố gắng giữ **chỉ những định nghĩa thực sự có thể được suy ra** bằng các phương trình trên mô hình CFG và giá trị biên đã cho.

**Chú ý:** “nhỏ nhất” ở đây là theo **thứ tự của miền trừu tượng**, không nhất thiết đồng nghĩa với “mô tả chính xác tuyệt đối các lần chạy”. Một điểm cố định vẫn có thể bao gồm đường không khả thi nếu các phép chuyển/join đã xấp xỉ quá rộng.

## 4. Tính tay các lượt lặp tới điểm cố định

Ta dùng lại bốn khối B1–B4. Để minh họa, khởi tạo thông tin về d0, d1 tại các khối là `∅`, sau đó cập nhật lần lượt B1 → B2 → B3 → B4. Khi quay lại B2, cập nhật do B3 sẽ lan tới B4.

### 4.1. Lượt đầu: mới lan truyền được d0 tới điều kiện

- **B1:** gán `count = 0` → `OUT[B1] = {d0}`.
- **B2:** nhận từ B1 là `{d0}`; B3 chưa có kết quả nên `IN[B2] = {d0}`.
- **B3:** nhận `{d0}`, đọc `count`, rồi gán d1 → `OUT[B3] = {d1}`.
- **B4:** nhận thông tin hiện có từ B2 là `{d0}` → `IN[B4] = {d0}`.

Ngay sau lượt đầu, B3 đã có `{d1}`, nhưng **B2 chưa được tính lại** với dữ liệu do B3 gửi về. Chưa thể dừng.

### 4.2. Lượt tiếp theo: d1 quay lại đầu vòng lặp

- B2 nhận `OUT[B1] ∪ OUT[B3] = {d0} ∪ {d1} = {d0, d1}`.
- B2 truyền nguyên tập đó sang nhánh vòng lặp và nhánh thoát.
- B3 vẫn gán d1 nên `OUT[B3]` vẫn là `{d1}`.
- B4 nhận `{d0, d1}` từ B2; thông tin tại lệnh `return` được cập nhật.

### 4.3. Lượt sau: không còn thông tin mới

Tính lại B2:

```text
IN[B2] = OUT[B1] ∪ OUT[B3]
       = {d0} ∪ {d1}
       = {d0, d1}
```

Tập này **không khác lượt trước**. Không có khối nào đổi `IN/OUT` khi giải lại, nên hệ đạt điểm cố định.

| Khối và đại lượng | Sau lượt 1 | Sau lượt 2 | Sau lượt 3 |
| --- | --- | --- | --- |
| `OUT[B1]` | `{d0}` | `{d0}` | `{d0}` |
| `IN[B2]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |
| `OUT[B2]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |
| `OUT[B3]` | `{d1}` | `{d1}` | `{d1}` |
| `IN[B4]` | `{d0}` | `{d0, d1}` | `{d0, d1}` |

Số lượt ở đây phụ thuộc **thứ tự duyệt** đã chọn để minh họa. Một thuật toán ưu tiên khác có thể đạt cùng nghiệm sau số lượt khác; phần cốt lõi là **không còn thay đổi**, không phải con số lượt cụ thể.

### 4.4. Đọc ý nghĩa của nghiệm

```text
IN[B4] = {d0, d1}
```

Điều này có nghĩa tại `return count`, định nghĩa cấp giá trị có thể là d0 **hoặc** d1, tùy đường chạy. Nó **không** có nghĩa cả hai phép gán cùng là giá trị được trả về trong một lần gọi.

Cần phân biệt:

- **Khả năng tới điểm đọc (may-reach):** một định nghĩa tồn tại trên ít nhất một đường theo mô hình.
- **Luôn xảy ra (must):** một sự kiện đúng trên mọi đường liên quan, thường cần phép meet và điều kiện biên khác.
- **Giá trị số nguyên thực tế:** muốn biết `count` bằng bao nhiêu, phải thêm phân tích về khoảng/số hằng/quan hệ với `limit`; reaching definitions chỉ biết **vị trí gán**, không biết giá trị chính xác.

## 5. Lưới thông tin (lattice) giúp giải thích phép lặp

Một cách tổng quát, phân tích dữ liệu hoạt động trên một **miền có thứ tự thông tin**. Với tập định nghĩa `D = {d0, d1}`, các phần tử là:

```text
∅, {d0}, {d1}, {d0, d1}
```

Có thể hình dung thành một **lưới (lattice)**:

```mermaid
flowchart TD
    T["{d0, d1}"]
    A["{d0}"]
    B["{d1}"]
    O["∅"]
    O --> A
    O --> B
    A --> T
    B --> T
```

Các cạnh trong sơ đồ này biểu diễn **quan hệ thứ tự bao hàm** (không phải cạnh CFG). `{d0}` và `{d1}` không so sánh được bằng bao hàm, nhưng cả hai đều nằm dưới `{d0, d1}`.

### 5.1. Các thành phần quan trọng

| Thành phần | Ý nghĩa trong reaching definitions | Vai trò khi giải lặp |
| --- | --- | --- |
| **Miền `L`** | `P(D)`: các tập định nghĩa | Không gian kết quả có thể nhận |
| **Thứ tự `⊑`** | `A ⊆ B` | Thông tin mới thường làm tập có thể tới rộng hơn |
| **Bottom `⊥`** | `∅` | Trạng thái khởi tạo cho những khối chưa có thông tin reaching |
| **Join `⊔`** | `A ∪ B` | Gộp định nghĩa từ nhiều predecessor |
| **Transfer `F_B`** | `GEN[B] ∪ (X − KILL[B])` | Mô tả tác động của phép gán trong B |
| **Monotonicity** | `A ⊆ B ⇒ F_B(A) ⊆ F_B(B)` | Khi đầu vào lớn hơn, đầu ra không bị thu hẹp bất thường |
| **Fixed point** | Mọi `IN/OUT` thỏa lại phương trình | Điểm có thể dừng thuật toán |

Tính **đơn điệu** không đồng nghĩa “mọi giá trị tăng lên mãi”. Nó nói rằng **hàm chuyển bảo toàn thứ tự thông tin**; khi cung cấp đầu vào rộng hơn, đầu ra phải không trái với thứ tự này.

### 5.2. Vì sao phân tích hữu hạn thường hội tụ?

Nếu `D` có `n` nhãn định nghĩa, `P(D)` có `2^n` phần tử nhưng **chiều cao chuỗi tăng nghiêm ngặt** chỉ tối đa `n + 1` phần tử: không thể thêm mãi các nhãn mới vào một tập hữu hạn.

Với các hàm chuyển đơn điệu, phép hợp và cách cập nhật chỉ làm tập lớn dần theo thứ tự `⊆`, mỗi biến kết quả chỉ có thể thay đổi một số lần hữu hạn. Vì vậy, thuật toán lặp được tổ chức đúng sẽ dừng.

Điều này **không nói** toàn bộ chương trình chạy sẽ dừng, cũng không có nghĩa thuật toán phân tích rẻ: số khối, số định nghĩa, kích thước tập và số cạnh vẫn có thể lớn.

## 6. Thuật toán worklist thay thế việc quét toàn bộ đồ thị

Một trình phân tích thực tế không nhất thiết quét **mọi khối** ở mọi lượt. Thuật toán **worklist** ghi nhớ những khối cần tính lại khi một tiền nhiệm làm thay đổi thông tin.

Giả mã đơn giản cho phân tích tiến reaching definitions:

```text
for each block B:
    IN[B]  = ∅
    OUT[B] = ∅

worklist = tất cả khối reachable được xét (ưu tiên Entry)

while worklist không rỗng:
    B = lấy một khối từ worklist

    incoming = union(OUT[P] cho mỗi predecessor P của B)
    if B là Entry:
        incoming = merge(incoming, boundaryInformation)

    newOut = GEN[B] union (incoming - KILL[B])

    if incoming != IN[B] or newOut != OUT[B]:
        IN[B] = incoming
        OUT[B] = newOut
        if newOut đã thay đổi:
            đưa các successor của B vào worklist
```

Đây là **mã giả có chủ đích**, không phải một triển khai tối ưu đầy đủ. Trong thực tế, phần khởi tạo, thông tin tại điểm vào phương thức, xử lý khối không reachable, cấu trúc hàng đợi và cách phát hiện thay đổi phải phù hợp với hướng phân tích và quy ước của từng framework.

**Điểm quan trọng:** một khối được tính lại **khi đầu vào của nó có khả năng thay đổi**. Khi không còn khối nào cần xử lý, kết quả đã ổn định theo quy tắc cập nhật.

### 6.1. Lịch xử lý có tác động gì?

- **Forward analysis:** xử lý từ entry theo thứ tự gần chiều CFG, ví dụ reverse postorder, thường giúp thông tin lan nhanh tới các khối đi sau.
- **Backward analysis:** thường ưu tiên theo chiều ngược để thông tin về lần đọc ở cuối phương thức lan ngược tới các khối trước.
- **Vòng lặp:** dù chọn lịch nào, cạnh quay lại vẫn có thể đưa khối đã xử lý trở vào worklist.

Nếu các phương trình là đơn điệu trên miền hữu hạn, giá trị biên được giữ đúng và mọi cập nhật cần thiết đều được xử lý công bằng, lịch khác nhau có thể hội tụ tới **cùng LFP**, nhưng số lượt và chi phí có thể khác.

### 6.2. Không phải cứ “worklist rỗng” là phân tích đã đúng

Kết quả còn phụ thuộc vào:

- CFG có đủ cạnh điều khiển cần xét, bao gồm ngoại lệ hay không.
- Hàm chuyển có mô hình chính xác tác dụng của lệnh/bytecode, alias, API không.
- Phép gộp và khởi tạo có đúng cho câu hỏi *may* hay *must* không.
- Thuật toán có mất một thay đổi hoặc bỏ sót một successor khi đưa khối vào worklist không.

Một lỗi lập trình trong bộ phân tích có thể khiến worklist rỗng **quá sớm**. Vì thế cần hiểu và kiểm chứng các bất biến của thuật toán, không coi tiêu chí dừng là đủ cho độ tin cậy của phân tích.

## 7. Phân tích ngược cũng cần điểm cố định

Không phải bài toán nào cũng truyền thông tin từ entry tới exit. Ví dụ **live variable analysis** hỏi:

> Tại một điểm, giá trị hiện tại của biến có còn được đọc trong một đường tiếp tục trước khi bị gán lại không?

Đây là phân tích **ngược** (*backward analysis*). Với:

- `USE[B]`: các biến được đọc trong B **trước khi** được định nghĩa ở B.
- `DEF[B]`: các biến được định nghĩa ở B.
- `IN[B]`, `OUT[B]`: tập biến live ở đầu/cuối B.

Phương trình cơ bản:

```text
OUT[B] = ⋃ IN[S]                       (S ∈ Succ(B))
IN[B]  = USE[B] ∪ (OUT[B] − DEF[B])
```

Phân tích truyền thông tin từ **successor về predecessor**, nên trong CFG có vòng lặp cũng phát sinh các phụ thuộc vòng và cần lặp tới điểm cố định.

### 7.1. Ví dụ: phép gán bị ghi đè trước khi dùng

```java
static int compute(boolean enabled) {
    int result = 1;       // d0
    if (enabled) {
        result = 2;       // d1
    } else {
        result = 3;       // d2
    }
    return result;        // u0
}
```

Cả hai nhánh đều ghi đè `result` trước `return`. Không đường đi bình thường nào dùng giá trị từ d0; đây là một ví dụ **dead store** cho biến cục bộ. Phân tích liveness đi **ngược** từ `return`, thấy giá trị từ d1/d2 được đọc, nhưng giá trị cũ do d0 tạo không live trước khi đi vào các nhánh ghi đè.

Nếu bỏ nhánh `else`, giá trị d0 **vẫn cần** trên đường `enabled == false`; kết luận dead store lúc đó sẽ sai. Đây là lý do người đọc cảnh báo phải xem tất cả đường đi, không chỉ một lệnh ghi đè trong mã nguồn.

### 7.2. Hai bài toán dùng cùng ký hiệu nhưng khác ý nghĩa

| Bài toán | Phần tử của `IN/OUT` | Hướng truyền | Phép gộp thường gặp |
| --- | --- | --- | --- |
| Reaching definitions | Tập **nhãn vị trí định nghĩa** có thể tới | Tiến | Hợp tập từ tiền nhiệm |
| Live variables | Tập **tên biến** có thể cần đọc về sau | Ngược | Hợp tập từ kế nhiệm |
| Definite assignment | Thông tin biến **chắc chắn đã gán trên mọi đường** | Tiến | Giao/thao tác meet theo miền và boundary của bài toán |
| Available expressions | Biểu thức có giá trị đã tính và chưa bị vô hiệu hóa trên mọi đường | Tiến | Thường dùng phép giao tại điểm hội tụ |

Không thể áp dụng nguyên xi cách khởi tạo `∅` và phép hợp từ may-analysis cho mọi must-analysis. Với bài toán *must*, điểm biên, giá trị khởi tạo cho các khối khác và phép meet cần được thiết kế đúng để kết luận “trên mọi đường” có ý nghĩa.

## 8. Tại sao có thể cần hơn một điểm cố định?

Xét hệ một biến trên tập `D = {d0, d1}`:

```text
F(X) = X ∪ {d0}
```

Cả `{d0}` lẫn `{d0, d1}` đều là điểm cố định:

```text
F({d0})     = {d0}
F({d0, d1}) = {d0, d1}
```

Nhưng chỉ `{d0}` là **điểm cố định nhỏ nhất theo quan hệ bao hàm**. Nếu bắt đầu từ `∅` và lặp:

```text
X0 = ∅
X1 = F(X0) = {d0}
X2 = F(X1) = {d0}
```

Ta thu được LFP mà không thêm d1 một cách tùy tiện.

### 8.1. Quan hệ với định lý điểm cố định

Một nền tảng toán học của abstract interpretation là **định lý Knaster–Tarski**: hàm đơn điệu trên một lưới đầy đủ có điểm cố định nhỏ nhất (và lớn nhất). Trong các bài toán luồng dữ liệu hữu hạn, thuật toán lặp từ bottom với phép chuyển đơn điệu có thể đạt LFP.

Tuy nhiên, **sự tồn tại** của điểm cố định và **khả năng tính xong sau hữu hạn bước** là hai yêu cầu khác nhau. Với một miền vô hạn chiều cao và các chuỗi giá trị liên tục tăng, việc lặp từng bước từ bottom có thể không dừng trong hữu hạn lượt. Đây là lý do cần tới kỹ thuật **widening** trong nhiều bài toán diễn giải trừu tượng.

### 8.2. Điểm cố định nhỏ nhất của mô hình có chắc bằng hành vi thật?

Không nhất thiết. Ví dụ CFG có thể giữ một cạnh không khả thi vì chưa biết quan hệ giữa hai biến. Reaching definitions sẽ truyền thông tin qua cạnh đó nếu nó tồn tại trong mô hình. LFP khi ấy là **nghiệm chính xác nhất theo chính các phương trình và miền đã chọn**, nhưng vẫn có thể là **xấp xỉ** của tập hành vi cụ thể.

Cần phân biệt ba cấp:

1. Hành vi thực tế của Java theo đặc tả ngôn ngữ và môi trường chạy.
2. Hành vi mà CFG và các hàm chuyển của công cụ mô hình hóa.
3. Điểm cố định của hệ phương trình trên miền trừu tượng đã chọn.

Một cảnh báo có thể lệch hành vi thật vì cấp 2 hoặc 3 mất thông tin, dù thuật toán giải fixed point vận hành hoàn toàn đúng.

## 9. Khi miền trừu tượng có vô hạn chuỗi tăng: widening

Miền các **tập định nghĩa** ở trên hữu hạn, nên việc truyền và hợp tập đạt điểm cố định sau hữu hạn thay đổi. Nhưng nhiều phép phân tích về **giá trị số** sử dụng miền **khoảng số nguyên toán học** có thể tạo chuỗi tăng không chặn.

Xét mã Java:

```java
static long grow(long limit) {
    long i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Để chỉ bàn về phép phân tích khoảng không tràn, hãy xét miền đầu vào **`0 <= limit <= 1_000_000`**, hoặc dùng mô hình toán học có ràng buộc phù hợp. Ở điểm đầu vòng lặp, miền khoảng cho `i` có thể phát triển:

```text
[0, 0] → [0, 1] → [0, 2] → [0, 3] → ...
```

Nếu chỉ nâng cận trên thêm 1 qua mỗi lượt, số vòng cập nhật trước khi đạt giới hạn lớn có thể quá nhiều. Trong miền số nguyên toán học **không chặn**, chuỗi như vậy có thể tiếp tục mãi.

### 9.1. Widening làm gì?

**Widening** (*mở rộng cưỡng bức*) dùng một phép cập nhật bảo thủ để nhảy nhanh tới mô tả rộng hơn:

```text
[0, 0] → [0, 1] → (widen) → [0, +∞]
```

Đây là minh họa trên miền khoảng số nguyên toán học; `+∞` là ký hiệu trừu tượng, **không phải giá trị `long` thực**. Một analyzer Java phải tôn trọng tràn số `long` và các ràng buộc của phép toán thực khi xây dựng transfer function.

Widening giúp thuật toán **hội tụ trong thời gian hữu hạn** với thiết kế phù hợp, nhưng có thể làm mất thông tin “`i <= limit`” hoặc giới hạn trên khác, dẫn tới cảnh báo thận trọng hơn.

### 9.2. Narrowing khôi phục một phần thông tin

Sau widening, một pha **narrowing** (*thu hẹp*) có thể dùng lại điều kiện vòng lặp để tinh chỉnh mô tả. Ví dụ guard `i < limit` có thể cung cấp cận trên trên **nhánh vào thân vòng lặp**, nếu có mô hình quan hệ phù hợp.

Narrowing không bảo đảm lấy lại mọi độ chính xác từng bị mất. Đó là kỹ thuật cải thiện xấp xỉ sau khi đã có một nghiệm ổn định đủ bảo thủ.

### 9.3. Fixed point và post-fixpoint

Trong phân tích trừu tượng, đặc biệt khi dùng widening, bộ phân tích thường tìm một **post-fixpoint** thỏa:

```text
F#(A) ⊑ A
```

Nghĩa là áp dụng thêm một lượt phép chuyển trừu tượng không làm tập trạng thái vượt ra ngoài mô tả A. Một post-fixpoint bao phủ thích hợp có thể đủ để làm **bất biến an toàn** cho phân tích sound, dù chưa phải LFP chính xác nhất trong miền.

Đừng nhầm “đã dừng nhờ widening” với “đã tìm được nghiệm tối ưu nhất”. Bảo đảm quan trọng là tính bao phủ và thuộc tính cần kiểm tra, theo giả thiết của mô hình.

## 10. Từ fixed point đến cảnh báo nullness và bảo mật

Ý nghĩa thực tế không chỉ giới hạn ở việc tìm phép gán có thể tới. Cùng cấu trúc tính lặp còn được dùng trong các bài toán về chất lượng và bảo mật Java.

### 10.1. Nullness qua vòng lặp

```java
static String firstNonBlank(String[] values) {
    String selected = null;
    for (String value : values) {
        if (value != null && !value.isBlank()) {
            selected = value;
            break;
        }
    }
    return selected;
}
```

Tại `return selected`, `selected` có thể `null` nếu không có phần tử phù hợp, hoặc là một `String` khác `null` nếu đã tìm được. Phân tích nullness cần gộp các đường từ vòng lặp và đường thoát sớm; các trạng thái thông qua cạnh quay lại phải được cập nhật tới điểm cố định.

Nếu người gọi viết:

```java
int length = firstNonBlank(values).length();
```

có nguy cơ `NullPointerException` với những mảng không chứa chuỗi hợp lệ (và cần xét riêng trường hợp `values == null`). Một cảnh báo “possibly null” có thể là **lỗi thật**, không chỉ là sai số do phân tích.

### 10.2. Taint analysis qua nhiều đường

```java
String query = request.getParameter("query");
String sql = "SELECT id FROM items WHERE name = '" + query + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

Phân tích taint dùng miền về trạng thái tin cậy và chuyển nó qua phép gán/nối chuỗi. Trong luồng điều khiển phức tạp, dữ liệu từ nhiều nhánh hoặc vòng lặp được hợp nhất đến khi ổn định.

Nếu taint từ nguồn HTTP có thể tới điểm thực thi SQL bằng nối chuỗi, đây là đường đi cần kiểm tra nguy cơ SQL injection. Cách xử lý phổ biến là dùng `PreparedStatement` với placeholder và gán tham số riêng:

```java
String sql = "SELECT id FROM items WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, query);
    try (ResultSet rows = ps.executeQuery()) {
        // Xử lý kết quả.
    }
}
```

Fixed point giúp **lan truyền thông tin trong mô hình**, nhưng chất lượng cảnh báo còn phụ thuộc định nghĩa nguồn, sink, sanitizer, alias, thư viện và khả năng phân tích liên hàm.

### 10.3. Fixed point không tự chứng minh chương trình không có lỗi

Một bộ phân tích đạt fixed point đúng theo thuật toán vẫn có thể:

- **False positive:** mô hình bao ngoài chứa đường không khả thi.
- **False negative:** công cụ không triển khai rule tương ứng, giới hạn độ sâu, bỏ sót mã động/reflection hoặc không mô hình hóa API.
- **Lỗi giả thiết:** môi trường chạy khác giả định, annotation sai, mô hình số học/ngoại lệ thiếu chính xác.

Vì vậy, “không còn thay đổi dữ liệu phân tích” là điều kiện để **dừng việc tính**, không phải chứng chỉ rằng tất cả hành vi hệ thống đều đúng.

## 11. Cách đọc kết quả phân tích trong IDE, build và CI Java

Khi dùng PMD, SpotBugs, SonarJava hoặc checker chuyên biệt, người lập trình thường không thấy các vòng lặp tính `IN/OUT` ở bên trong. Tuy vậy, hiểu điểm cố định giúp đánh giá thông báo như sau:

| Thông báo giả định | Điều cần kiểm tra | Vai trò của fixed point |
| --- | --- | --- |
| “Value may be null after loop” | Có đường thoát vòng lặp khi biến chưa được gán giá trị non-null không? | Gộp thông tin từ mọi đường lặp và thoát trong mô hình |
| “Definition may reach use” | Có phép gán nào trên một nhánh/chu trình cấp giá trị cho lần đọc không? | Lan tập định nghĩa qua cạnh quay lại cho tới ổn định |
| “Possible division by zero” | Trên đường tới phép chia, khoảng giá trị có chứa 0 không? | Tính cận trừu tượng qua các nhánh và vòng lặp |
| “Potential SQL injection” | Source chưa tin cậy có đường tới sink không? | Truyền trạng thái taint qua nhiều khối/cạnh |
| “Analysis reached resource limit” | Công cụ đã dừng đúng phép tính chưa, hay thiếu thông tin vì giới hạn? | Không nên coi kết quả giới hạn tài nguyên là chứng minh vắng mặt lỗi |

Khi điều tra cảnh báo, hãy đọc **đường đi cụ thể, giả thiết và thông tin về rule**. Việc một công cụ nói “possibly” có thể phản ánh tính bao ngoài, hoặc đơn giản vì nó không đủ thông tin để thu hẹp kết quả.

Trong dự án Maven, có thể chạy vòng đời xây dựng:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các plugin/goal đã khai báo hoặc ràng buộc. **Nó không tự động bật tất cả analyzer**; các công cụ phân tích bytecode như SpotBugs còn cần file `.class` đã được biên dịch. Với Gradle và IDE, phải cấu hình tương ứng để kết quả nhất quán.

Thực hành phù hợp là: **biên dịch → phân tích tĩnh → kiểm thử với đầu vào biên → review yêu cầu và cảnh báo → chạy CI**. Nếu một rule gây nhiều cảnh báo giả, cần xem lại cấu hình, annotation/hợp đồng hoặc phạm vi suppress có giải thích, thay vì tắt toàn bộ phân tích.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tính LFP trên một tập hữu hạn

Cho `D = {a, b, c}` và hàm:

```text
F(X) = X ∪ {a, c}
X0 = ∅
```

**Yêu cầu:** tính `X1`, `X2`, kết luận điểm cố định nhỏ nhất.

**Đáp án:** `X1 = {a, c}`; `X2 = {a, c}`. Điểm cố định nhỏ nhất là `{a, c}`; tập `{a, b, c}` cũng là một điểm cố định nhưng rộng hơn.

### Bài 2 — Xác định reaching definitions sau vòng lặp

```java
static int countUp(int limit) {
    int count = 0;             // d0
    while (count < limit) {
        count = count + 1;     // d1
    }
    return count;              // u
}
```

**Yêu cầu:** định nghĩa nào có thể tới u và tại sao phải lặp qua cạnh quay lại?

**Đáp án:** d0 nếu vòng lặp không chạy, d1 nếu vòng lặp chạy ít nhất một lần và thoát. d1 chỉ được biết sau khi phân tích thân vòng lặp; cần truyền nó ngược về điều kiện để hợp nhất với d0 rồi cập nhật điểm đọc ở khối thoát.

### Bài 3 — Kiểm tra tiêu chí dừng

Giả sử bộ phân tích tính một lượt và nhận:

```text
IN[B2] = {d0}
OUT[B3] = {d1}
```

Trong khi B3 có cạnh quay về B2.

**Câu hỏi:** đã dừng được chưa?

**Đáp án:** chưa. Phương trình của B2 yêu cầu `IN[B2] = OUT[B1] ∪ OUT[B3]`; nếu `OUT[B1] = {d0}`, thì phải có `IN[B2] = {d0, d1}`. Kết quả hiện tại chưa thỏa hệ phương trình.

### Bài 4 — Phân biệt may và must

Sau một `if/else`, biến `result` được gán ở một nhánh nhưng không được gán ở nhánh còn lại. Một phân tích may thu được tập có chứa định nghĩa ở nhánh có gán.

**Câu hỏi:** có thể kết luận `result` chắc chắn đã được gán trên mọi đường không?

**Đáp án:** không. “Có ít nhất một đường có định nghĩa” khác với “mọi đường đều đã định nghĩa”. Phải dùng phân tích definite assignment theo phép gộp và điều kiện biên thích hợp. Java còn có quy tắc compile-time riêng về tính gán trước của biến cục bộ.

### Bài 5 — Widening và độ chính xác

Một phân tích khoảng của `i` trong vòng lặp liên tục mở rộng cận trên:

```text
[0, 0], [0, 1], [0, 2], ...
```

**Câu hỏi:** widening giúp điều gì? Vì sao sau đó có thể thấy cảnh báo “chỉ số có thể vượt giới hạn” dù mã đã có guard?

**Đáp án:** widening đẩy nhanh hoặc bảo đảm hội tụ bằng cách mở rộng khoảng, có thể trở thành `[0, +∞]` trong miền toán học. Khi mất thông tin về giới hạn, analyzer có thể không chứng minh được điều kiện an toàn. Cần xem guard, miền phân tích và kỹ thuật narrowing/quan hệ để phân loại cảnh báo.

### Bài 6 — Tránh nhầm fixed point với hành vi chạy

Một dịch vụ Java có vòng lặp lắng nghe request vô hạn. Analyzer tính reaching definitions và đạt fixed point sau vài lượt.

**Câu hỏi:** điều đó chứng minh dịch vụ tự dừng không? Tại sao?

**Đáp án:** không. Điểm cố định là sự ổn định của **thông tin phân tích** trên CFG, không phải kết thúc của vòng lặp khi ứng dụng chạy.

### Bài 7 — Đường dữ liệu và an toàn

Bộ phân tích taint đã đạt fixed point và không tìm ra đường từ input HTTP tới SQL sink; tuy nhiên ứng dụng dùng reflection gọi thư viện xây truy vấn mà công cụ không mô hình hóa.

**Câu hỏi:** có thể kết luận an toàn với SQL injection không?

**Đáp án:** chưa. Fixed point chỉ nói rằng các phương trình **trên mô hình đã xây** đã ổn định. Thiếu source/sink/quan hệ qua reflection có thể tạo false negative. Cần kiểm tra API, dùng truy vấn tham số hóa và bổ sung kiểm thử tích hợp thích hợp.

## 13. Ghi nhớ

- Trong phân tích luồng dữ liệu, **các phương trình `IN/OUT` thường phụ thuộc lẫn nhau**, đặc biệt khi CFG có vòng lặp.
- **Điểm cố định** là trạng thái mà tính lại hệ phương trình không tạo thay đổi: `F(X) = X`. Đây là trạng thái của thuật toán phân tích, không phải của chương trình đang chạy.
- **Điểm cố định nhỏ nhất (LFP)** là nghiệm nhỏ nhất theo thứ tự miền trừu tượng. Với reaching definitions, miền là tập nhãn định nghĩa, thứ tự là bao hàm, join là hợp.
- **Thuật toán lặp/worklist** truyền thông tin và đưa lại khối có đầu vào thay đổi vào hàng đợi cho tới khi ổn định. Trên lưới hữu hạn với hàm đơn điệu và lịch hợp lệ, quá trình sẽ dừng.
- **Phân tích tiến** như reaching definitions thường nhận dữ liệu từ predecessor; **phân tích ngược** như liveness nhận dữ liệu từ successor. May và must cần các phép gộp/boundary phù hợp.
- Với miền có chuỗi tăng không chặn, **widening** giúp hội tụ; **narrowing** có thể khôi phục một phần thông tin. Kết quả sau widening có thể là post-fixpoint rộng hơn LFP.
- **Hội tụ không đồng nghĩa chính xác tuyệt đối.** Chất lượng cảnh báo phụ thuộc CFG, giả thiết, mô hình thư viện, độ chính xác miền trừu tượng và quy tắc kiểm tra.

Khi đọc hoặc thiết kế một phép phân tích tĩnh Java, hãy hỏi theo trình tự: **Dữ liệu đang được biểu diễn bằng miền nào? Mỗi khối chuyển đổi thông tin ra sao? Các cạnh CFG làm những khối nào phụ thuộc lẫn nhau? Phép lặp đã đạt trạng thái ổn định nào? Kết luận cuối cùng có bảo đảm gì trong phạm vi mô hình?** Năm câu hỏi này nối lý thuyết điểm cố định với việc xử lý cảnh báo, tránh false positive không cần thiết và đưa phân tích vào IDE, build, CI một cách có căn cứ.
