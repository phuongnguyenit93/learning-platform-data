# Phân rã không mất mát và bảo toàn phụ thuộc

Khi một bảng chứa đồng thời thông tin đơn hàng, khách hàng và sản phẩm, cùng một tên khách có thể bị lặp trên nhiều dòng. Để giảm dư thừa và tránh bất nhất, nhà thiết kế thường **phân rã** (*decomposition*) một quan hệ lớn thành nhiều quan hệ nhỏ. Nhưng tách bảng chưa đủ: nếu tách không đúng, câu lệnh `JOIN` có thể tạo ra những bản ghi chưa từng có; hoặc hệ thống không còn kiểm tra được một quy tắc nghiệp vụ quan trọng chỉ bằng ràng buộc trên từng bảng.

Hai tính chất cần đánh giá là **phân rã không mất mát** (*lossless-join decomposition*) và **bảo toàn phụ thuộc** (*dependency preservation*). Đây là hai tiêu chí **khác nhau**: một phép phân rã có thể thỏa tiêu chí này nhưng không thỏa tiêu chí kia.

Bài thuộc chương **Chuẩn hóa dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Kiến thức này nối liền mô hình quan hệ, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL và giao dịch; đồng thời giúp đánh giá chi phí khi ứng dụng phải `JOIN` nhiều bảng, tạo chỉ mục hoặc kiểm tra dữ liệu trong quá trình vận hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phụ thuộc hàm**, **phép chiếu**, **phép nối** và mục đích của phân rã quan hệ.
2. Phân biệt **không mất mát về phép nối** với **bảo toàn phụ thuộc hàm**.
3. Nhận biết các **bộ giả** (*spurious tuples*) do phân rã mất mát tạo ra khi nối lại.
4. Áp dụng tiêu chuẩn không mất mát cho **phân rã thành hai quan hệ** dựa trên phần giao thuộc tính và bao đóng phụ thuộc.
5. Kiểm tra liệu các phụ thuộc hàm gốc có thể suy ra từ **các phụ thuộc được chiếu lên những bảng con**.
6. Giải thích vì sao thuật toán tổng hợp **3NF** có thể đạt cả hai tính chất, còn phân rã theo **BCNF** có thể đánh đổi bảo toàn phụ thuộc.
7. Thiết kế và kiểm tra một lược đồ PostgreSQL với bảng, khóa chính, khóa ngoại và truy vấn khôi phục dữ liệu.

## 2. Kiến thức nền: quan hệ và phụ thuộc hàm

### 2.1. Lược đồ, bản ghi và khóa

Một **lược đồ quan hệ** `R(A, B, C)` liệt kê các thuộc tính của quan hệ. Một **thể hiện quan hệ** (*relation instance*) là tập những bộ giá trị thực có tại một thời điểm.

Ví dụ:

| OrderID | CustomerID | CustomerName | ProductID | ProductName | Quantity |
|---|---|---|---|---|---:|
| O1 | C1 | Nguyễn An | P1 | Chuột | 2 |
| O1 | C1 | Nguyễn An | P2 | Bàn phím | 1 |
| O2 | C2 | Trần Bình | P1 | Chuột | 3 |

Giả sử nghiệp vụ quy định **mỗi sản phẩm xuất hiện tối đa một dòng trong một đơn**, khi đó cặp `(OrderID, ProductID)` xác định một dòng hàng. Lặp `CustomerName` và `ProductName` là dấu hiệu đáng xem xét khi chuẩn hóa.

### 2.2. Phụ thuộc hàm (Functional dependency — FD)

Phụ thuộc hàm **`X → Y`** có nghĩa là: với **mọi cặp hàng hợp lệ** có cùng giá trị trên tập thuộc tính `X`, chúng phải có cùng giá trị trên tập thuộc tính `Y`.

Với các quy tắc nghiệp vụ giả định:

```text
OrderID                 → CustomerID
CustomerID              → CustomerName
ProductID               → ProductName
(OrderID, ProductID)    → Quantity
```

Ví dụ, `CustomerID → CustomerName` diễn tả rằng trong tập dữ liệu đang xét, một mã khách tương ứng với một tên được hệ thống lưu. Đây là **giả thiết nghiệp vụ** của bài, không phải chân lý vĩnh viễn: nếu hệ thống cần lịch sử đổi tên, phải biểu diễn yếu tố thời gian và quy tắc tương ứng.

**Quan trọng:** Một FD không được “chứng minh” chỉ bằng việc mọi hàng trong một mẫu nhỏ tình cờ khác nhau. FD phải xuất phát từ quy tắc hợp lệ của toàn bộ dữ liệu và được xác nhận theo nghiệp vụ.

### 2.3. Bao đóng phụ thuộc và bao đóng thuộc tính

Ký hiệu `F` là tập phụ thuộc hàm đã biết; `F⁺` là tập tất cả FD suy ra được về mặt logic từ `F`. Muốn kiểm tra `X → Y` có thuộc `F⁺` hay không, có thể tính **bao đóng thuộc tính** `X⁺`: bắt đầu từ `X` và liên tục bổ sung vế phải của các FD có vế trái đã nằm trong bao đóng, cho đến khi không thể thêm.

Ví dụ với `F = {A → B, B → C}`:

```text
A⁺ = {A}
     → {A, B}   vì A → B
     → {A, B, C} vì B → C
```

Vậy `A → C` thuộc `F⁺`. Một tập `X` là **siêu khóa** của `R` nếu `X⁺` bao gồm toàn bộ thuộc tính của `R`; một **khóa ứng viên** là siêu khóa tối thiểu.

### 2.4. Phép chiếu và phép nối tự nhiên

- **Phép chiếu** `π_AB(R)` lấy các cột `A, B` của `R` và, theo ngữ nghĩa tập hợp của đại số quan hệ, loại bỏ các bộ trùng.
- **Phép nối tự nhiên** `R₁ ⋈ R₂` ghép những hàng có giá trị bằng nhau trên các cột **cùng tên**; trong SQL thường viết `JOIN ... ON ...` với điều kiện nối rõ ràng.

Khái niệm **không mất mát** được phát biểu theo ngữ nghĩa quan hệ/tập hợp. SQL mặc định có thể giữ các hàng trùng (*bag semantics*), nên khi mô phỏng phép chiếu toán học thường dùng `SELECT DISTINCT` và khi so sánh tập dùng `EXCEPT` hoặc xử lý `DISTINCT` phù hợp.

## 3. Vì sao phải phân rã và hai tiêu chí cần giữ?

Giữ mọi thuộc tính trong một bảng lớn có thể dẫn đến:

- **Bất thường khi cập nhật:** đổi tên khách cần sửa nhiều dòng; sót một dòng sẽ gây mâu thuẫn.
- **Bất thường khi thêm:** chưa có đơn hàng nhưng muốn lưu một khách/sản phẩm mới có thể bị phụ thuộc vào cấu trúc dòng đơn.
- **Bất thường khi xóa:** xóa dòng đơn hàng cuối cùng có thể làm mất luôn thông tin sản phẩm/khách đang lưu chung.

Phân rã giúp đưa các sự thật có quy tắc xác định khác nhau về những bảng thích hợp. Tuy nhiên cần kiểm tra riêng:

| Tiêu chí | Câu hỏi cần trả lời | Rủi ro nếu thất bại |
|---|---|---|
| **Không mất mát** (*lossless join*) | Nếu chiếu quan hệ hợp lệ sang các bảng con rồi nối lại, có **khôi phục đúng tập bộ ban đầu** không? | `JOIN` sinh bộ giả, tạo kết luận nghiệp vụ không có thật |
| **Bảo toàn phụ thuộc** (*dependency preservation*) | Các phụ thuộc hàm gốc có thể được kiểm tra/suy ra từ **ràng buộc trên từng bảng con**, không cần nối bảng không? | Một dữ liệu có thể hợp lệ trong từng bảng nhưng vi phạm quy tắc liên bảng sau khi ghép |

**Hai tiêu chí không tương đương.** “Nối lại được” không bảo đảm các FD được kiểm tra cục bộ. Ngược lại, “giữ được FD” không bảo đảm dữ liệu nối lại không sinh bản ghi giả.

## 4. Định nghĩa chính xác của phân rã không mất mát

Giả sử lược đồ `R(U)` có tập thuộc tính `U`, với tập FD `F`. Phân rã thành các lược đồ `R₁(U₁), …, Rₙ(Uₙ)`, trong đó `U₁ ∪ … ∪ Uₙ = U`.

Phân rã **không mất mát theo F** nếu **với mọi thể hiện hợp lệ `r` của R thỏa F**, ta có:

```text
r = π_U₁(r) ⋈ π_U₂(r) ⋈ ... ⋈ π_Uₙ(r)
```

Trong đó `⋈` là nối tự nhiên trên các thuộc tính chung. Việc `JOIN` ra đúng trên **một mẫu dữ liệu** chưa đủ chứng minh: tính chất phải đúng cho **mọi** thể hiện hợp lệ theo tập phụ thuộc đã xét.

### 4.1. “Không mất mát” không có nghĩa các bảng con phải giữ nguyên mọi hàng

Một phép chiếu sẽ bỏ các cột không thuộc bảng con; đó là chủ đích của phân rã. “Không mất mát” nói về khả năng **phục hồi chính xác các liên kết ban đầu bằng nối**, không phải “mỗi bảng con chứa toàn bộ cột” hay “không có `NULL`”.

Phân rã mất mát thường sinh **bộ giả** (*spurious tuples*), đôi khi được gọi là *join anomalies*: những tổ hợp giá trị được phép nối với nhau nhưng chưa từng là một bộ hợp lệ của quan hệ gốc.

### 4.2. Khi nào có thể phát sinh bộ giả?

Xét `R(A, B, C)` với phụ thuộc duy nhất `A → B` và hai bộ hợp lệ:

| A | B | C |
|---|---|---|
| a1 | b1 | c1 |
| a2 | b1 | c2 |

Quan hệ thỏa `A → B` vì mỗi giá trị A xác định một B. B có thể lặp ở nhiều A; không có quy tắc `B → A` hay `B → C`.

Giả sử phân rã thành:

**R₁(A, B)**

| A | B |
|---|---|
| a1 | b1 |
| a2 | b1 |

**R₂(B, C)**

| B | C |
|---|---|
| b1 | c1 |
| b1 | c2 |

Khi nối lại theo B:

| A | B | C | Phân loại |
|---|---|---|---|
| a1 | b1 | c1 | Bộ gốc |
| a1 | b1 | **c2** | **Bộ giả** |
| a2 | b1 | **c1** | **Bộ giả** |
| a2 | b1 | c2 | Bộ gốc |

Từ **2 bộ ban đầu** xuất hiện **4 bộ sau JOIN**. B không xác định duy nhất A hoặc C, nên hai bảng con không còn biết cặp `(A,C)` nào vốn đi cùng nhau.

```mermaid
flowchart TB
    R["R(A,B,C): 2 bộ gốc"] --> P1["Chiếu R1(A,B)"]
    R --> P2["Chiếu R2(B,C)"]
    P1 --> J["JOIN trên B = b1"]
    P2 --> J
    J --> O["4 bộ: 2 đúng + 2 bộ giả"]
```

Đây là **phân rã mất mát**. Dù từng bảng con có thể hoàn toàn đúng khi xét riêng, khả năng tái dựng quan hệ gốc đã bị phá vỡ.

### 4.3. SQL PostgreSQL quan sát bộ giả

Đoạn truy vấn sau dùng CTE để mô phỏng phép chiếu và nối, không cần tạo bảng:

```sql
WITH source(a, b, c) AS (
    VALUES
        ('a1', 'b1', 'c1'),
        ('a2', 'b1', 'c2')
),
ab AS (
    SELECT DISTINCT a, b FROM source
),
bc AS (
    SELECT DISTINCT b, c FROM source
),
reconstructed AS (
    SELECT ab.a, ab.b, bc.c
    FROM ab
    JOIN bc ON bc.b = ab.b
)
SELECT a, b, c FROM reconstructed
EXCEPT
SELECT a, b, c FROM source;
```

**Kết quả dự kiến** là hai bộ giả `(a1, b1, c2)` và `(a2, b1, c1)`; thứ tự hiển thị không được bảo đảm khi thiếu `ORDER BY`.

**Lưu ý:** Ta đang kiểm tra phép chiếu từ **chính R gốc**. Đây khác với việc trực tiếp chèn dữ liệu độc lập vào hai bảng con rồi không kiểm tra quy tắc toàn cục.

## 5. Tiêu chuẩn không mất mát cho phân rã hai bảng

Xét một phép phân rã **nhị phân** `R → R₁, R₂`, với `R₁ ∪ R₂ = R`. Đặt `K = R₁ ∩ R₂`, tức tập thuộc tính chung của hai bảng.

Theo tập phụ thuộc hàm `F`, phân rã này **không mất mát** khi và chỉ khi **ít nhất một** trong hai điều kiện sau đúng:

```text
(R₁ ∩ R₂) → R₁  thuộc F⁺
          hoặc
(R₁ ∩ R₂) → R₂  thuộc F⁺
```

Nói cách khác, **phần giao K phải là siêu khóa của ít nhất một trong hai quan hệ con**, xét những FD suy ra từ `F`.

### 5.1. Kiểm tra bằng bao đóng thuộc tính

Với `R(A,B,C)`, `F = {A → B, B → C}` và phân rã:

```text
R₁(A, B)
R₂(B, C)
Giao: K = {B}
```

Ta tính `B⁺ = {B,C}` vì `B → C`. Như vậy `B → R₂(B,C)`, nên phân rã **không mất mát**.

Giải thích bằng nghiệp vụ: mỗi B chỉ tương ứng với **một giá trị C**, nên khi ghép một hàng AB với BC theo B, không thể chọn nhầm một C khác cho cùng B.

**Phản ví dụ trước đó** chỉ có `F = {A → B}`. Với cùng cách tách AB và BC, giao vẫn là B nhưng `B⁺ = {B}`; B không xác định đủ AB hoặc BC. Phân rã vì thế **không được bảo đảm không mất mát**, và dữ liệu ở phần 4 chứng minh nó có thể sinh bộ giả.

### 5.2. Các bước thực hành nhanh

1. Ghi đầy đủ tập thuộc tính của `R₁, R₂` và bảo đảm hợp của chúng bằng lược đồ gốc.
2. Tính phần giao `K = R₁ ∩ R₂`.
3. Từ tập FD gốc `F`, tính `K⁺`.
4. Nếu `K⁺` chứa **tất cả thuộc tính của R₁ hoặc của R₂**, kết luận **không mất mát**.
5. Nếu không chứa đủ bảng nào, phép phân rã nhị phân **không thỏa tiêu chuẩn lossless theo F**.

Tiêu chuẩn trên dành cho **hai quan hệ con**. Không được tùy tiện áp dụng nó riêng rẽ cho từng cặp của một phân rã nhiều bảng rồi kết luận toàn bộ đã không mất mát. Với nhiều bảng, có thể chứng minh qua **chuỗi phân rã nhị phân không mất mát** hoặc dùng các phương pháp tổng quát như **chase**.

### 5.3. Phần giao rỗng thì sao?

Nếu hai bảng con không có thuộc tính chung, nối tự nhiên trở thành **tích Descartes**. Thông thường điều đó không thể bảo toàn tương quan của các hàng gốc. Không nên xây dựng một thiết kế “lossless” chỉ bằng hy vọng số lượng hàng vô tình phù hợp trên dữ liệu hiện tại; cần dùng tiêu chuẩn phụ thuộc đã nêu hoặc biểu diễn ngữ nghĩa quan hệ phù hợp.

## 6. Bảo toàn phụ thuộc hàm là gì?

Cho tập FD gốc `F` trên lược đồ R. Khi phân rã thành `R₁, …, Rₙ`, mỗi bảng con chỉ trực tiếp chứa **một số thuộc tính**. Gọi `π_Rᵢ(F)` là tập **tất cả các FD trong `F⁺` mà cả vế trái lẫn vế phải chỉ dùng thuộc tính của Rᵢ** — tức phép **chiếu phụ thuộc hàm** lên bảng đó.

Đặt:

```text
G = π_R₁(F) ∪ π_R₂(F) ∪ ... ∪ π_Rₙ(F)
```

Phân rã **bảo toàn phụ thuộc hàm** nếu các phụ thuộc gốc đều suy ra từ các phụ thuộc cục bộ:

```text
F ⊆ G⁺
```

Vì mọi FD trong G vốn suy ra từ F, có thể hiểu điều kiện tương đương là **`F⁺ = G⁺`** trên tập thuộc tính chung của lược đồ gốc.

**Ý nghĩa thực tế:** hệ thống có thể kiểm tra những FD cần thiết thông qua quy tắc trên từng bảng con, thay vì phải `JOIN` nhiều bảng để phát hiện một vi phạm. Tuy nhiên, giữ được FD về mặt toán học **không đồng nghĩa DBMS tự động tạo constraint**; nhà thiết kế vẫn phải khai báo `PRIMARY KEY`/`UNIQUE` hoặc cơ chế khác tương ứng.

### 6.1. Ví dụ bảo toàn phụ thuộc

Với `R(A,B,C)` và `F = {A → B, B → C}`, phân rã:

```text
R₁(A,B): giữ A → B
R₂(B,C): giữ B → C
```

Mỗi FD ban đầu được kiểm tra trên một bảng con. Do đó **bảo toàn phụ thuộc**. Hơn nữa, như đã kiểm tra ở phần 5, giao B xác định R₂, nên đây cũng là một phép phân rã **không mất mát**.

### 6.2. Không nhất thiết phải giữ nguyên từng FD trên một bảng duy nhất

Ví dụ, nếu `A → B` và `B → C` được giữ cục bộ, thì `A → C` vẫn suy ra bằng tính bắc cầu. Việc không có một bảng chứa đồng thời A và C **không tự động** chứng tỏ thiếu bảo toàn. Cần kiểm tra **bao đóng G⁺**, thay vì chỉ nhìn một cách cơ học xem từng FD viết nguyên dạng có xuất hiện trong một bảng con hay không.

Ngược lại, nếu không thể suy ra một FD gốc từ các FD cục bộ, phép phân rã **không bảo toàn** FD đó dù các bảng có thể nối không mất mát.

## 7. Không mất mát nhưng không bảo toàn phụ thuộc

Đây là tình huống rất quan trọng vì nó chứng minh **hai tính chất độc lập**.

Cho `R(A,B,C)`, `F = {A → B, B → C}` và phân rã:

```text
R₁(A,B)
R₂(A,C)
```

### 7.1. Vì sao phép nối không mất mát?

Phần giao là `{A}`. Vì `A → B`, ta có `A → R₁(A,B)`. Theo tiêu chuẩn phân rã nhị phân, đây là phép phân rã **không mất mát** đối với mọi quan hệ gốc thỏa F.

### 7.2. Vì sao phụ thuộc `B → C` không được bảo toàn?

Các FD không tầm thường có ích trên hai bảng là:

- Trên `R₁(A,B)`: `A → B`.
- Trên `R₂(A,C)`: `A → C`, được suy ra từ `A → B → C`.

Từ tập cục bộ `G = {A → B, A → C}`, ta không suy được `B → C`: tính bao đóng `B⁺` dưới G chỉ có `{B}`. Không có bảng nào chứa đồng thời B và C để kiểm tra trực tiếp quy tắc ấy.

Để thấy hậu quả, giả sử ứng dụng được phép ghi độc lập các bảng con như sau:

**R₁(A,B)**

| A | B |
|---|---|
| a1 | b1 |
| a2 | b1 |

**R₂(A,C)**

| A | C |
|---|---|
| a1 | c1 |
| a2 | c2 |

Mỗi bảng đều thỏa FD cục bộ: một A chỉ có một B và một C. Nhưng khi nối trên A, ta được:

| A | B | C |
|---|---|---|
| a1 | b1 | c1 |
| a2 | b1 | c2 |

Hai hàng cùng B = b1 lại có C khác nhau, **vi phạm `B → C`**.

Không có mâu thuẫn với định lý lossless: tính chất lossless nói về **chiếu và nối từ một quan hệ gốc đã thỏa F**. Dữ liệu hai bảng vừa dựng là **trạng thái được nhập độc lập**, chưa được bảo đảm có nguồn gốc từ một thể hiện R hợp lệ với toàn bộ F.

Nếu vẫn chọn phân rã AB và AC, hệ thống cần một cơ chế **kiểm tra liên bảng bổ sung** để duy trì `B → C`. Kiểm tra này có thể tốn chi phí truy vấn và cần xử lý giao dịch đồng thời phù hợp. Chỉ tạo hai FK hoặc hai khóa cục bộ không tự nhiên làm cho phụ thuộc B → C được thực thi.

## 8. Bảo toàn phụ thuộc nhưng vẫn có thể mất mát

Xét lại `R(A,B,C)` với **chỉ** `F = {A → B}` và phân rã `R₁(A,B), R₂(B,C)`.

- **Bảo toàn FD:** `A → B` nằm hoàn toàn trong R₁, nên phụ thuộc gốc được giữ.
- **Không bảo đảm lossless:** giao giữa hai bảng là B, nhưng không có `B → A` hay `B → C`. Phản ví dụ ở phần 4 cho thấy JOIN sẽ sinh hai bộ giả.

Tức là **bảo toàn phụ thuộc chưa đủ để bảo đảm phân rã đúng về khả năng phục hồi dữ liệu**.

| Tính chất | Ví dụ | Kết quả |
|---|---|---|
| **Cả hai đều đạt** | F = {A→B, B→C}; tách AB và BC | Giao B xác định BC; hai FD nằm trong hai bảng con |
| **Lossless nhưng không bảo toàn** | F = {A→B, B→C}; tách AB và AC | Giao A xác định AB; không giữ được B→C từ các FD cục bộ |
| **Bảo toàn nhưng lossy** | F = {A→B}; tách AB và BC | Giữ A→B; giao B không xác định được bên nào |

Khi đánh giá một phương án thiết kế, phải **kiểm tra từng cột tiêu chí**, không kết luận một tính chất từ tính chất kia.

## 9. Mối liên hệ với 3NF và BCNF

### 9.1. Tóm tắt vai trò của các dạng chuẩn

| Dạng chuẩn | Ý tưởng chính theo phụ thuộc hàm | Điều cần lưu ý |
|---|---|---|
| **2NF** | Không có thuộc tính không khóa phụ thuộc bộ phận vào một khóa ứng viên | Liên quan đặc biệt khi khóa ứng viên có nhiều thuộc tính |
| **3NF** | Với mỗi FD không tầm thường X→A, X là siêu khóa **hoặc** A là thuộc tính khóa (*prime attribute*) | Có thể bảo toàn một số FD mà BCNF sẽ làm mất khi phân rã |
| **BCNF** | Với mỗi FD không tầm thường X→Y, X phải là siêu khóa | Mạnh hơn 3NF theo FD nhưng phân rã BCNF có thể **không bảo toàn mọi FD** |

Định nghĩa 3NF ở đây xét vế phải đơn thuộc tính; một thuộc tính **prime** là thuộc một **khóa ứng viên nào đó**. Việc đạt BCNF không tự nói rằng các ràng buộc đa trị hoặc nối phức tạp đều được giải quyết; đó là các chủ đề chuyên sâu hơn.

### 9.2. Vì sao thuật toán tổng hợp 3NF được ưa dùng?

Một quy trình tổng hợp 3NF dựa trên FD thường:

1. Tìm một **phủ tối thiểu** (*minimal/canonical cover*) của F: đưa vế phải về một thuộc tính, bỏ thuộc tính thừa ở vế trái và loại bỏ FD dư thừa.
2. Tạo bảng cho mỗi FD trong phủ tối thiểu, hoặc gộp các FD có cùng vế trái thành một bảng, để **giữ các quy tắc xác định**.
3. Loại bỏ bảng có tập thuộc tính là tập con của một bảng khác nếu không làm mất các điều kiện cần thiết của phép tổng hợp.
4. Nếu chưa có bảng nào chứa **một khóa ứng viên của R**, thêm một bảng chứa khóa đó.

Với cách thực hiện đúng, kết quả đạt **3NF**, **bảo toàn phụ thuộc hàm** và **không mất mát**. Bước bổ sung bảng chứa khóa ứng viên đóng vai trò quan trọng để bảo đảm tính chất lossless trong thuật toán tổng hợp tiêu chuẩn.

Không nên diễn giải thuật toán thành “tách mỗi cột ra một bảng”. Mỗi bảng được tạo phải có căn cứ từ **FD và khóa**, đồng thời xác định cách các bảng liên kết với nhau.

### 9.3. Phân rã BCNF: không mất mát nhưng có thể mất FD

Xét `R(A,B,C)` với:

```text
F = { (A,B) → C, C → B }
```

Hai khóa ứng viên là **`(A,B)`** và **`(A,C)`**. Phụ thuộc `C → B` vi phạm BCNF vì C không phải siêu khóa của R.

Phân rã theo `C → B`:

```text
R₁(C,B)
R₂(A,C)
```

- **Lossless:** phần giao là C; `C → (C,B)`, nên phép nối không mất mát.
- **BCNF:** R₁ có `C → B` với C là khóa của R₁; R₂ không có FD không tầm thường nào từ F chiếu lên mà vi phạm BCNF.
- **Không bảo toàn toàn bộ FD:** `(A,B) → C` không thể suy ra từ FD cục bộ `C → B` (và các FD tầm thường) trong hai bảng con. Muốn kiểm tra quy tắc này có thể phải kết hợp dữ liệu giữa R₁ và R₂.

Ví dụ hai bảng con có thể chứa:

```text
R₁(C,B): (c1,b1), (c2,b1)       -- C → B vẫn đúng
R₂(A,C): (a1,c1), (a1,c2)
```

Nối lại sẽ thu được `(a1,b1,c1)` và `(a1,b1,c2)`. Chúng có cùng (A,B) nhưng C khác nhau, vi phạm `(A,B) → C`.

Trong ví dụ này, quan hệ gốc **đạt 3NF** vì cả A, B, C đều là thuộc tính prime của các khóa ứng viên AB và AC. Giữ lược đồ ở 3NF có thể hợp lý hơn phân rã BCNF nếu yêu cầu **bảo toàn phụ thuộc** quan trọng và chi phí kiểm tra liên bảng lớn.

**Quy tắc định hướng:** Phân rã BCNF theo từng FD vi phạm thường tạo chuỗi bước **lossless**, nhưng **không có bảo đảm tổng quát bảo toàn FD**. Tổng hợp 3NF có thể đạt **cả lossless lẫn dependency preservation** đối với tập FD đã xác định.

## 10. Bài toán nhiều bảng: kiểm tra lossless ra sao?

Tiêu chuẩn phần giao siêu khóa ở phần 5 áp dụng trực tiếp cho **phân rã thành hai bảng**. Với nhiều bảng, một cách chứng minh thực tế là phân rã **từng bước** và kiểm tra lossless ở **mỗi bước nhị phân**.

Ví dụ `R(A,B,C,D)` với `F = {A → B, B → C}`, có thể:

1. Tách R thành `R₁(A,B)` và `R'(A,C,D)` vì giao A xác định R₁. Bước này lossless.
2. Nhưng không được tự suy rằng tách tiếp `R'(A,C,D)` thành bất kỳ hai bảng nào cũng lossless. Cần tính **FD được chiếu lên R'** và kiểm tra điều kiện tương ứng.

Với phân rã tổng quát, **thuật toán chase** dùng một bảng ký hiệu để kiểm tra liệu các phụ thuộc có buộc một hàng tượng trưng trở thành hàng đầy đủ tương ứng với quan hệ gốc hay không. Quy trình này thường được dạy ở phần lý thuyết cơ sở dữ liệu nâng cao:

1. Lập một hàng ký hiệu cho mỗi lược đồ con; đánh dấu thuộc tính có mặt/không có mặt bằng các ký hiệu theo quy tắc tableau.
2. Áp dụng liên tục các FD để đồng nhất các ký hiệu của những hàng có cùng vế trái.
3. Nếu đạt một hàng mang toàn bộ các ký hiệu chuẩn của quan hệ gốc, phép phân rã là lossless theo các FD đang xét.

Trong bài học nền tảng, nên ưu tiên **chứng minh qua các bước nhị phân** khi cấu trúc đủ đơn giản. Đừng biến chase thành thủ thuật hình thức mà không hiểu mục tiêu là **phục hồi đúng các bộ gốc**.

## 11. Ví dụ nghiệp vụ hoàn chỉnh: chuẩn hóa dòng đơn hàng

Quay lại quan hệ:

```text
OrderLine(
    OrderID, ProductID, Quantity,
    CustomerID, CustomerName,
    ProductName
)
```

Giả sử bốn phụ thuộc hàm đã được nghiệp vụ xác nhận:

```text
OrderID              → CustomerID
CustomerID           → CustomerName
ProductID            → ProductName
(OrderID, ProductID) → Quantity
```

Khóa ứng viên cho từng dòng là `(OrderID, ProductID)` theo giả thiết mỗi sản phẩm xuất hiện tối đa một lần trong một đơn hàng.

### 11.1. Kết quả phân rã

| Quan hệ con | Thuộc tính | Phụ thuộc hàm quan trọng có thể kiểm tra cục bộ |
|---|---|---|
| **Customers** | `CustomerID, CustomerName` | `CustomerID → CustomerName` |
| **Products** | `ProductID, ProductName` | `ProductID → ProductName` |
| **Orders** | `OrderID, CustomerID` | `OrderID → CustomerID` |
| **OrderItems** | `OrderID, ProductID, Quantity` | `(OrderID, ProductID) → Quantity` |

Các bảng `Customers` và `Products` có thể lưu thông tin thực thể độc lập; `Orders` ghi khách đặt đơn; `OrderItems` ghi sản phẩm và số lượng trong từng đơn. Ở đây mỗi quy tắc xác định cơ bản đều được đặt trong một bảng phù hợp.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "được đặt"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
    }
```

### 11.2. Chứng minh lossless theo chuỗi phân rã nhị phân

Đặt `R` là lược đồ OrderLine với sáu thuộc tính nêu trên.

**Bước 1 — tách tên khách:** tách `Customers(CustomerID, CustomerName)` khỏi phần còn lại giữ `CustomerID`. Giao hai phần là `CustomerID`; phụ thuộc `CustomerID → CustomerName` khiến giao xác định toàn bộ Customers. **Lossless.**

**Bước 2 — tách tên sản phẩm:** từ phần còn lại, tách `Products(ProductID, ProductName)`. Giao là `ProductID`, có `ProductID → ProductName`. **Lossless.**

**Bước 3 — tách thông tin khách của đơn:** phần còn lại khi này là `(OrderID, ProductID, Quantity, CustomerID)`. Tách `Orders(OrderID, CustomerID)` và `OrderItems(OrderID, ProductID, Quantity)`; giao là `OrderID` và có `OrderID → CustomerID`. **Lossless.**

Vì **mỗi bước đều lossless**, toàn bộ phân rã bốn bảng cũng lossless đối với những thể hiện của R thỏa các FD đã giả định.

**Bảo toàn phụ thuộc:** mỗi FD được liệt kê nằm trong đúng một trong bốn bảng, nơi có thể dùng khóa/constraint tương ứng để bảo vệ tính nhất quán. Như vậy phân rã **bảo toàn các phụ thuộc hàm đã nêu**.

Lưu ý: khi triển khai hệ thống thực tế, Customers có thể chứa khách chưa đặt đơn, Products có thể chứa sản phẩm chưa được mua, Orders có thể chưa có dòng hàng. Phép JOIN để dựng **góc nhìn OrderLine** chỉ trả về các dòng đơn thực có; nó không phải cách liệt kê tất cả khách hoặc tất cả sản phẩm độc lập. Phát biểu lossless ở trên xét phép chiếu/khôi phục của quan hệ OrderLine gốc theo các FD.

### 11.3. DDL PostgreSQL minh họa

Ví dụ chạy trong một database học tập có quyền tạo schema. Không chạy trên hệ thống sản xuất. Các bảng dùng tên riêng để tránh nhầm với dữ liệu thật:

```sql
CREATE SCHEMA training_normalization;

CREATE TABLE training_normalization.customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE training_normalization.products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

CREATE TABLE training_normalization.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES training_normalization.customers(customer_id)
);

CREATE TABLE training_normalization.order_items (
    order_id BIGINT NOT NULL
        REFERENCES training_normalization.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES training_normalization.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
```

Ở đây:

- `PRIMARY KEY (customer_id)` thực thi việc mỗi mã khách có nhiều nhất một hàng chứa tên khách; tương tự cho sản phẩm và đơn hàng.
- Khóa ghép `PRIMARY KEY (order_id, product_id)` thực thi giả thiết một sản phẩm xuất hiện tối đa một dòng trong một đơn, nên số lượng được xác định theo cặp mã.
- Các `FOREIGN KEY` bảo vệ **sự tồn tại của đích tham chiếu**. Chúng không tự tạo ra FD nghiệp vụ phức tạp nếu không có khóa/constraint tương ứng.
- Thêm `CHECK (quantity > 0)` thể hiện một quy tắc miền giá trị, **khác** với hai tiêu chí lossless và dependency preservation.

### 11.4. Thêm và nối dữ liệu

```sql
INSERT INTO training_normalization.customers
    (customer_id, customer_name)
VALUES (1, 'Nguyễn An'), (2, 'Trần Bình');

INSERT INTO training_normalization.products
    (product_id, product_name)
VALUES (11, 'Chuột'), (12, 'Bàn phím');

INSERT INTO training_normalization.orders
    (order_id, customer_id)
VALUES (101, 1), (102, 2);

INSERT INTO training_normalization.order_items
    (order_id, product_id, quantity)
VALUES
    (101, 11, 2),
    (101, 12, 1),
    (102, 11, 3);
```

Truy vấn phục hồi góc nhìn gồm các thuộc tính của dòng đơn hàng ban đầu:

```sql
SELECT
    o.order_id,
    oi.product_id,
    oi.quantity,
    c.customer_id,
    c.customer_name,
    p.product_name
FROM training_normalization.order_items AS oi
JOIN training_normalization.orders AS o
  ON o.order_id = oi.order_id
JOIN training_normalization.customers AS c
  ON c.customer_id = o.customer_id
JOIN training_normalization.products AS p
  ON p.product_id = oi.product_id
ORDER BY o.order_id, oi.product_id;
```

Kết quả tương ứng với ba dòng minh họa ban đầu, ở dạng sử dụng mã số thực:

| order_id | product_id | quantity | customer_id | customer_name | product_name |
|---:|---:|---:|---:|---|---|
| 101 | 11 | 2 | 1 | Nguyễn An | Chuột |
| 101 | 12 | 1 | 1 | Nguyễn An | Bàn phím |
| 102 | 11 | 3 | 2 | Trần Bình | Chuột |

Vì các liên kết được xác định qua PK/FK và các FD đã nêu, mỗi dòng đơn lấy đúng thông tin khách/sản phẩm của mình; không nhân bản ngẫu nhiên số lượng sang một sản phẩm hay đơn hàng khác.

### 11.5. Độc lập dữ liệu và chi phí vận hành

Phân rã hợp lý thường giảm dữ liệu lặp nhưng có thể tăng số phép `JOIN` để phục vụ giao diện. DBMS có thể dùng chỉ mục trên PK/FK, thống kê và bộ tối ưu để xử lý. Không nên lấy số lượng bảng ít nhất làm tiêu chí tối ưu duy nhất.

Khi một thao tác nghiệp vụ ghi nhiều bảng (ví dụ tạo khách, đơn và dòng đơn), cần dùng **transaction** phù hợp để quản lý commit/rollback. Các constraint cũng phải được khai báo và kiểm tra, vì mô hình toán học đúng nhưng phần mềm không thực thi quy tắc thì dữ liệu thực vẫn có thể bị lỗi.

## 12. Cách kiểm tra một phương án phân rã trong dự án

Một quy trình có thể áp dụng trên mô hình đang thiết kế:

1. **Liệt kê lược đồ gốc** và ý nghĩa từng thuộc tính; xác định đơn vị của một hàng.
2. **Thu thập FD từ nghiệp vụ**, không chỉ từ một mẫu dữ liệu hiện tại. Ghi rõ phạm vi thời gian, tenant và các ngoại lệ.
3. **Tìm khóa ứng viên** bằng bao đóng thuộc tính; phân biệt siêu khóa với khóa tối thiểu.
4. **Đề xuất tập bảng con** và bảo đảm hợp thuộc tính bao phủ lược đồ gốc.
5. **Kiểm tra lossless**: với hai bảng dùng tiêu chuẩn phần giao; với nhiều bảng chứng minh chuỗi nhị phân hoặc dùng chase. Tìm phản ví dụ có thể sinh bộ giả nếu chưa chứng minh được.
6. **Kiểm tra dependency preservation**: tìm FD chiếu lên từng bảng, hợp các FD cục bộ, kiểm tra FD gốc có thuộc bao đóng của hợp này hay không.
7. **Chọn dạng chuẩn và đánh đổi**: ưu tiên 3NF để bảo toàn FD khi cần; cân nhắc BCNF nếu các bất thường còn lại đáng kể và việc thực thi FD liên bảng chấp nhận được.
8. **Triển khai PK, UNIQUE, FK, CHECK và NULLability** theo nghiệp vụ; xác định FD nào không thể thực thi cục bộ bằng constraint có sẵn.
9. **Kiểm thử tình huống biên**: dữ liệu lặp, giá trị trùng ở thuộc tính giao, thêm/xóa/cập nhật liên tiếp, tạo bản ghi thiếu quan hệ.
10. **Đánh giá tải truy vấn thực** bằng `EXPLAIN`, chỉ mục, giao dịch, khóa và chi phí migration; không đánh đổi tính đúng dữ liệu chỉ để tránh `JOIN`.

### 12.1. So sánh toán học và thao tác SQL

| Trong lý thuyết | Trong PostgreSQL/SQL | Lưu ý |
|---|---|---|
| `π_X(R)` | `SELECT DISTINCT <cột X> FROM ...` | SQL thường có ngữ nghĩa nhiều bộ trùng, cần xét `DISTINCT` |
| `R₁ ⋈ R₂` | `JOIN ... ON ...` | Ghi điều kiện nối đúng khóa; không suy từ tên cột một cách tùy tiện |
| `R' − R` | `SELECT ... EXCEPT SELECT ...` | So sánh cùng tập cột, kiểu dữ liệu tương thích |
| `X → Y` | Thường gắn với `PRIMARY KEY`/`UNIQUE` hoặc kiểm tra nghiệp vụ | Không phải FD nào cũng biểu diễn trực tiếp bằng một constraint đơn giản |
| Lossless theo F | Chứng minh bằng FD, khóa, chase hoặc phản ví dụ | Thử trên một tập mẫu không chứng minh tính chất tổng quát |
| Bảo toàn FD | Chứng minh qua bao đóng của các FD cục bộ | Constraint thực tế phải được khai báo và xử lý đồng thời phù hợp |

### 12.2. Những lưu ý về NULL

Lý thuyết FD và phép chiếu/nối cổ điển thường giả định các thuộc tính có **giá trị xác định**, không có ngữ nghĩa `NULL` kiểu SQL. Trong SQL, `NULL`, `UNIQUE`, `CHECK` và `JOIN` có các quy tắc riêng: ví dụ, hai `NULL` không so sánh bằng `TRUE` trong điều kiện nối thông thường.

Do đó, khi chuyển từ chứng minh lý thuyết sang DDL, cần xác định **khóa bắt buộc**, `NOT NULL`, ý nghĩa của giá trị chưa biết và hành vi của DBMS. Không nên ngầm dùng một chứng minh trên quan hệ không có NULL để kết luận một thiết kế SQL nhiều giá trị NULL chắc chắn hoạt động giống hệt trong mọi tình huống.

## 13. Những nhầm lẫn thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Tách bảng càng nhỏ càng chuẩn hóa.” | Phải dựa vào FD, khóa và các bất thường; tách tùy tiện có thể mất mát. |
| “JOIN ra đúng dữ liệu mẫu là đã lossless.” | Lossless phải đúng **với mọi quan hệ gốc hợp lệ theo F**. |
| “Lossless nghĩa là JOIN không có bản ghi trùng.” | Thuật ngữ nói về **khôi phục đúng các bộ gốc**, không phải chỉ số lượng bản ghi. |
| “Bảo toàn FD nghĩa là bảng nào cũng phải chứa toàn bộ FD gốc.” | Chỉ cần các FD gốc **suy ra được từ hợp các FD chiếu lên bảng con**. |
| “Giữ được FD thì chắc chắn JOIN không sinh bộ giả.” | Hai tính chất độc lập; ví dụ F={A→B}, tách AB và BC vẫn có thể lossy. |
| “Lossless là đủ, không cần kiểm tra FD nữa.” | Có thể nối đúng các quan hệ hợp lệ, nhưng dữ liệu ghi độc lập vào bảng con không được kiểm tra FD toàn cục. |
| “BCNF luôn tốt hơn 3NF về mọi mặt.” | BCNF mạnh hơn về yêu cầu siêu khóa, nhưng phân rã có thể **không bảo toàn FD**. |
| “FK tự bảo đảm mọi FD giữa các bảng.” | FK bảo vệ sự tồn tại của tham chiếu; FD nói về các giá trị được xác định duy nhất. |
| “Một phép tách nhiều bảng chỉ cần mọi cặp bất kỳ đều có phần giao là khóa.” | Phải chứng minh toàn bộ phân rã theo chuỗi hợp lệ hoặc phương pháp tổng quát. |
| “Chỉ cần thêm index là khắc phục phân rã sai.” | Index cải thiện truy cập; không tạo lại thông tin đã mất hoặc sửa logic FD. |

## 14. Bài tập vận dụng

### Bài 1 — Kiểm tra tính không mất mát

Cho `R(A,B,C,D)` với `F = {A → B, B → C, C → D}`. Xét hai phương án:

- **Phương án I:** `R₁(A,B)` và `R₂(A,C,D)`.
- **Phương án II:** `R₁(A,B)` và `R₂(B,C,D)`.

Hãy tính phần giao và bao đóng để kết luận mỗi phương án có **lossless** hay không. Chưa cần kết luận bảo toàn FD trước khi tính các phụ thuộc được chiếu.

### Bài 2 — Hai tính chất không đồng nhất

Cho `R(A,B,C)`, `F = {A → B, B → C}`. Xét:

- **D1:** `R₁(A,B)`, `R₂(B,C)`.
- **D2:** `R₁(A,B)`, `R₂(A,C)`.

Với từng phương án, xác định **lossless** và **bảo toàn FD**. Nếu thiếu bảo toàn, nêu FD không thể kiểm tra cục bộ.

### Bài 3 — Thiết kế cho quản lý khóa học

Giả sử quan hệ lớn:

```text
Registration(StudentID, StudentName, CourseID, CourseTitle, TeacherID)
```

Quy tắc nghiệp vụ giả định:

```text
StudentID                 → StudentName
CourseID                  → CourseTitle, TeacherID
(StudentID, CourseID)     → toàn bộ thuộc tính trong Registration
```

Thiết kế một phân rã gồm bảng học viên, khóa học và đăng ký. Nêu **PK/FK**, lập luận vì sao lossless và bảo toàn các FD đã cho. Nếu một khóa học có nhiều giáo viên tùy lớp/mỗi học kỳ, FD nào cần xem xét lại?

<details>
<summary>Gợi ý đối chiếu lời giải</summary>

**Bài 1.**

- I: phần giao là A. Có `A⁺ = {A,B,C,D}`, nên A xác định cả R₁ và R₂; phân rã **lossless**.
- II: phần giao là B. `B⁺ = {B,C,D}`, đủ xác định R₂(B,C,D); phân rã **lossless**.

Không kết luận bảo toàn FD chỉ từ việc hai phương án lossless; nếu cần, phải xét FD cục bộ. Ví dụ I mất khả năng bảo toàn trực tiếp `B → C` từ hai bảng AB và ACD (các FD cục bộ không suy ra B→C), còn II giữ `A → B` trong AB, `B → C` và `C → D` trong BCD.

**Bài 2.**

- D1 có giao B, `B → BC` nên **lossless**; `A → B` và `B → C` đều ở bảng riêng, nên **bảo toàn FD**.
- D2 có giao A, `A → AB` nên **lossless**; nhưng các FD cục bộ gồm `A → B` và `A → C` không suy ra `B → C`, nên **không bảo toàn FD**.

**Bài 3.** Một phương án:

```text
Students(StudentID PK, StudentName)
Courses(CourseID PK, CourseTitle, TeacherID)
Registrations(StudentID FK, CourseID FK, PK(StudentID,CourseID))
```

Mọi dòng đăng ký có StudentID trỏ tới một hàng Students và CourseID trỏ tới một hàng Courses. Phân rã có thể chứng minh lossless theo chuỗi tách các thuộc tính của StudentID và CourseID; các FD từ StudentID và CourseID nằm trong bảng tương ứng, nên bảo toàn những FD đã giả định. Bảng `Registrations` giữ cặp định danh một lượt đăng ký theo mô hình một học viên đăng ký mỗi khóa tối đa một lần.

Nếu một khóa học có nhiều giáo viên tùy lớp hoặc học kỳ, `CourseID → TeacherID` có thể **không còn đúng**. Cần thêm thực thể lần mở lớp/học kỳ hoặc định danh phân công giáo viên thích hợp; không được dùng phụ thuộc sai để phân rã.

</details>

## 15. Tổng kết

- **Phân rã không mất mát** yêu cầu phép nối các phép chiếu **phục hồi chính xác** quan hệ gốc đối với mọi dữ liệu hợp lệ theo FD, không sinh bộ giả.
- Với phân rã **hai bảng**, phần giao phải xác định toàn bộ thuộc tính của **ít nhất một bảng con** theo `F⁺`; có thể dùng bao đóng thuộc tính để kiểm tra.
- **Bảo toàn phụ thuộc hàm** nghĩa là các FD gốc suy ra từ **hợp các FD được chiếu lên từng bảng con**; đây là cơ sở để kiểm tra dữ liệu bằng ràng buộc cục bộ.
- Hai tính chất **độc lập**: có thể lossless nhưng không bảo toàn FD, hoặc giữ FD mà phép nối vẫn lossy.
- **Tổng hợp 3NF** theo thuật toán chuẩn có thể đạt cả hai; **phân rã BCNF** vẫn lossless nhưng đôi khi cần đánh đổi bảo toàn phụ thuộc.
- Khi triển khai PostgreSQL, cần hiện thực các bất biến bằng PK, UNIQUE, FK, CHECK và giao dịch phù hợp; chỉ mục giúp tối ưu truy cập nhưng không thay thế chứng minh tính đúng.

Nguyên tắc thiết kế: **đừng chỉ hỏi “tách bảng có giảm lặp không?”; hãy luôn hỏi thêm “JOIN có khôi phục đúng dữ liệu không?” và “các quy tắc xác định còn được kiểm tra ở đâu?”**. Hai câu hỏi ấy giúp chuẩn hóa mà không đánh mất ý nghĩa dữ liệu.
