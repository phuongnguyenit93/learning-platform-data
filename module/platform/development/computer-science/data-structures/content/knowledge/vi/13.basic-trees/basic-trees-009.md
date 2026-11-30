# Biểu diễn cây nhị phân bằng mảng và công thức chỉ số

**Cây nhị phân** (*binary tree*) là cây có gốc mà mỗi nút có tối đa hai vị trí con được phân biệt: **con trái** và **con phải**. Nếu cây có dạng phù hợp, ta có thể lưu các giá trị trong một mảng theo thứ tự từng mức và dùng **công thức chỉ số** để tìm cha, con trái, con phải mà không cần lưu con trỏ ở từng nút. Đây là cách biểu diễn quen thuộc của **binary heap**, nhưng cũng có giới hạn rõ ràng khi cây thưa hoặc không hoàn chỉnh.

Bài học thuộc chương **Cây cơ bản** của mô-đun cấu trúc dữ liệu. Trọng tâm là hiểu mối liên hệ giữa **hình dạng cây, vị trí mảng, bất biến chỉ số, chi phí bộ nhớ và thao tác**. Ta sẽ so sánh chỉ số bắt đầu từ 0 và từ 1, phân tích vì sao biểu diễn mảng rất hiệu quả cho cây hoàn chỉnh, và khi nào nên dùng các mảng liên kết chỉ số hoặc nút có con trỏ.

Sau bài này, bạn có thể:

1. Áp dụng công thức cha/con trái/con phải cho cả quy ước **0-based** và **1-based**.
2. Biểu diễn một cây nhị phân hoàn chỉnh bằng mảng liên tiếp theo thứ tự mức.
3. Nhận ra khi nào bỏ qua các ô trống sẽ làm sai quan hệ trái/phải.
4. Ước lượng bộ nhớ của cây thưa khi dùng chỉ số vị trí ngầm định.
5. Cài đặt truy cập, duyệt và kiểm tra chỉ số an toàn trong Python/C.
6. Chọn giữa mảng vị trí, mảng lưu chỉ số con và biểu diễn nút có liên kết.

## 1. Cây nhị phân: hai vị trí con có ý nghĩa

Một nút của cây nhị phân có thể có:

- Không có con.
- Chỉ có con trái.
- Chỉ có con phải.
- Có cả con trái và con phải.

**Trái và phải là hai vị trí khác nhau.** Vì vậy, cây sau:

~~~text
      A                 A
     /                   \
    B                     B
~~~

gồm hai cấu trúc khác nhau: ở cây bên trái, B là con trái của A; ở cây bên phải, B là con phải. Một biểu diễn chỉ lưu “A có một con B” mà không lưu vị trí sẽ làm mất thông tin này.

Ví dụ một cây nhị phân:

~~~text
              A
            /   \
           B     C
          /     / \
         D     E   F
~~~

Ta có `left(A)=B`, `right(A)=C`, `left(B)=D`, `right(B)=null`, `left(C)=E`, `right(C)=F`. Nút B chỉ có con trái; ô con phải của B là **vắng mặt**, không được tự động kéo D sang vị trí phải.

### Một số thuật ngữ hình dạng

| Thuật ngữ | Định nghĩa |
| --- | --- |
| **Cây nhị phân đầy đủ theo nghĩa strict/full/proper** | Mỗi nút có 0 hoặc đúng 2 con; không có nút chỉ có một con |
| **Cây nhị phân hoàn chỉnh (complete)** | Mọi mức trừ mức cuối đều đầy; mức cuối được điền từ trái sang phải, không để khoảng trống trước một nút còn tồn tại |
| **Cây nhị phân hoàn hảo (perfect)** | Mọi nút trong có đúng 2 con và mọi lá ở cùng một mức; tất cả mức đều đầy |
| **Cây nhị phân suy biến (skewed)** | Các nút chủ yếu nối thành một nhánh, ví dụ mỗi nút chỉ có con phải |

Các thuật ngữ “full”, “complete” và “perfect” đôi khi được dịch khác nhau trong tài liệu. Bài này dùng tên tiếng Anh kèm định nghĩa để tránh nhầm lẫn. **Complete không đồng nghĩa với full**: cây có một nút chỉ có con trái vẫn có thể là complete nếu nó nằm đúng vị trí cuối cùng của mức cuối.

## 2. Ý tưởng lưu theo thứ tự mức

Với cây nhị phân **hoàn chỉnh**, ta đánh số các nút theo thứ tự từng mức (*level-order*): từ trên xuống dưới, trong mỗi mức đi từ trái sang phải.

~~~text
              A                 Mức 0
            /   \
           B     C              Mức 1
          / \   / \
         D   E F   G            Mức 2

Thứ tự mức: A, B, C, D, E, F, G
Chỉ số:     0, 1, 2, 3, 4, 5, 6
~~~

Nếu lưu dãy trên vào mảng:

~~~text
index:   0    1    2    3    4    5    6
       ┌────┬────┬────┬────┬────┬────┬────┐
data:  │ A  │ B  │ C  │ D  │ E  │ F  │ G  │
       └────┴────┴────┴────┴────┴────┴────┘
~~~

Không cần lưu `parent`, `left` hay `right` riêng cho từng nút: **vị trí của nút trong mảng đã mã hóa quan hệ cây**. Từ chỉ số i có thể tính trực tiếp chỉ số cha và hai con.

### Vì sao thứ tự mức tạo ra công thức đơn giản?

Trong cây nhị phân hoàn chỉnh, các nút ở mức d chiếm một đoạn chỉ số liên tiếp. Nếu dùng chỉ số từ 0, mức d bắt đầu tại:

\[
2^d-1
\]

và kết thúc tại:

\[
2^{d+1}-2.
\]

Mỗi nút có hai vị trí con tiềm năng, nên các vị trí của mức kế tiếp được ghép thành hai vị trí cho từng nút theo thứ tự: con trái trước, con phải sau. Vì thế các chỉ số con có biểu thức tuyến tính theo i.

## 3. Công thức chỉ số với mảng bắt đầu từ 0

Đây là quy ước thường gặp trong Python, C, C++ và nhiều ngôn ngữ khác. Gốc nằm ở `index = 0`.

Với một nút ở chỉ số i:

\[
\boxed{\operatorname{left}(i)=2i+1}
\]

\[
\boxed{\operatorname{right}(i)=2i+2}
\]

Nếu i khác 0, chỉ số cha là:

\[
\boxed{\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor}
\]

**Ví dụ:** nút ở index 2 là C:

- Con trái: `2*2+1 = 5` → F.
- Con phải: `2*2+2 = 6` → G.
- Cha: `floor((2-1)/2) = 0` → A.

### Bảng tra cứu cho cây bảy nút

| Chỉ số i | Giá trị | Cha `floor((i-1)/2)` | Con trái `2i+1` | Con phải `2i+2` |
| ---: | --- | ---: | ---: | ---: |
| 0 | A | Không có | 1 (B) | 2 (C) |
| 1 | B | 0 (A) | 3 (D) | 4 (E) |
| 2 | C | 0 (A) | 5 (F) | 6 (G) |
| 3 | D | 1 (B) | 7 (ngoài mảng) | 8 (ngoài mảng) |
| 4 | E | 1 (B) | 9 (ngoài mảng) | 10 (ngoài mảng) |
| 5 | F | 2 (C) | 11 (ngoài mảng) | 12 (ngoài mảng) |
| 6 | G | 2 (C) | 13 (ngoài mảng) | 14 (ngoài mảng) |

Với mảng có n phần tử liên tiếp và biểu diễn cây hoàn chỉnh:

- Nút i có con trái nếu `2i+1 < n`.
- Nút i có con phải nếu `2i+2 < n`.
- Nút i là gốc nếu `i == 0`.
- Nút i khác gốc có cha tại `floor((i-1)/2)`.

**Không truy cập con chỉ vì công thức trả ra một số.** Phải kiểm tra chỉ số có nằm trong vùng chứa nút hay không. Với biểu diễn có ô trống tường minh, còn phải kiểm tra ô ấy có thực sự chứa nút.

## 4. Công thức chỉ số với mảng bắt đầu từ 1

Một số tài liệu thuật toán và cách cài đặt heap dành `array[0]` làm ô không dùng, để gốc ở index 1. Khi đó:

\[
\boxed{\operatorname{left}(i)=2i}
\qquad
\boxed{\operatorname{right}(i)=2i+1}
\]

\[
\boxed{\operatorname{parent}(i)=\left\lfloor\frac{i}{2}\right\rfloor}
\quad (i>1).
\]

Ví dụ:

~~~text
index:       1
            / \
           2   3
          / \ / \
         4  5 6  7

array[0] không dùng
array[1..7] = [A, B, C, D, E, F, G]
~~~

Hai hệ công thức là **tương đương**, chỉ khác quy ước chỉ số:

| Quan hệ | 0-based | 1-based |
| --- | --- | --- |
| Gốc | 0 | 1 |
| Cha của i | `floor((i-1)/2)`, khi i > 0 | `floor(i/2)`, khi i > 1 |
| Con trái | `2i+1` | `2i` |
| Con phải | `2i+2` | `2i+1` |
| Số nút | Mảng `0..n-1` | Mảng `1..n`, ô 0 bỏ trống |

**Không trộn công thức hai quy ước.** Nếu gốc ở index 0 mà tính con trái bằng `2i`, bạn sẽ nhận sai quan hệ ngay ở nút gốc.

### Chuyển đổi chỉ số giữa hai quy ước

Với cùng một nút:

\[
i_{\text{1-based}}=i_{\text{0-based}}+1.
\]

Ví dụ nút B ở index 1 trong 0-based sẽ ở index 2 trong 1-based. Đây là phép đổi vị trí mảng; giá trị và cấu trúc cây không thay đổi.

## 5. Tính mức và vị trí của nút

Với quy ước 0-based, nút ở index i nằm tại độ sâu:

\[
\boxed{\operatorname{depth}(i)=\lfloor\log_2(i+1)\rfloor.}
\]

Vì mức d bắt đầu tại `2^d-1`, ta tìm d sao cho:

\[
2^d\le i+1<2^{d+1}.
\]

Ví dụ:

| i | i+1 | `floor(log2(i+1))` | Mức |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 0 |
| 1 | 2 | 1 | 1 |
| 2 | 3 | 1 | 1 |
| 3 | 4 | 2 | 2 |
| 4 | 5 | 2 | 2 |
| 5 | 6 | 2 | 2 |
| 6 | 7 | 2 | 2 |
| 7 | 8 | 3 | 3 |

Với chỉ số 1-based, độ sâu là `floor(log2(i))`.

### Số nút tối đa theo chiều cao

Một cây nhị phân hoàn hảo có mức từ 0 đến h, tổng số nút:

\[
1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Một cây nhị phân hoàn chỉnh có chiều cao h có từ:

\[
2^h
\]

đến:

\[
2^{h+1}-1
\]

nút. Nhờ vậy, mảng 0-based dài n đủ chứa toàn bộ cây hoàn chỉnh; **không cần ô trống ở giữa**.

Với cây chỉ có n nút, chiều cao của cây hoàn chỉnh là `floor(log2(n))` theo quy ước đếm cạnh. Công thức này **không đúng cho mọi cây nhị phân bất kỳ**: cây lệch có thể cao tới n−1 cạnh.

## 6. Vì sao công thức ngầm định phù hợp nhất với cây hoàn chỉnh?

Công thức `left(i)=2i+1` và `right(i)=2i+2` gán cho mỗi nút hai **vị trí tiềm năng**. Trong một cây hoàn chỉnh, các vị trí tồn tại được điền từ trái sang phải, nên mảng có n phần tử liên tiếp là đủ. Nhưng với cây nhị phân tùy ý, có thể thiếu một con ở giữa trong khi những nút ở phía sau vẫn tồn tại.

Xét cây:

~~~text
              A
            /   \
           B     C
          /     / \
         D     E   F
~~~

Nếu chỉ lưu sáu giá trị thành `[A, B, C, D, E, F]`, công thức 0-based sẽ diễn giải:

- A ở 0: B là con trái, C là con phải — đúng.
- B ở 1: D là con trái, **E bị hiểu thành con phải** — sai, vì B không có con phải.
- C ở 2: F bị hiểu thành con trái — sai, vì con trái thực tế của C là E.

Muốn giữ công thức chỉ số, phải **giữ cả vị trí vắng mặt**:

~~~text
index:   0    1    2    3       4       5    6
       ┌────┬────┬────┬───────┬───────┬────┬────┐
data:  │ A  │ B  │ C  │ D     │ EMPTY │ E  │ F  │
       └────┴────┴────┴───────┴───────┴────┴────┘

left(B)  = index 3 = D
right(B) = index 4 = EMPTY
left(C)  = index 5 = E
right(C) = index 6 = F
~~~

Như vậy, công thức vẫn đúng, nhưng mảng phải lưu **ô trống** để bảo toàn vị trí. Với cây càng thưa, các ô trống có thể chiếm phần lớn bộ nhớ.

### Ví dụ một nhánh lệch

Nếu mỗi nút chỉ có **con trái**, các chỉ số theo công thức 0-based là:

~~~text
       A             index 0
      /
     B               index 1
    /
   C                 index 3
  /
 D                   index 7

Các vị trí: 0, 1, 3, 7, ...
~~~

Ở độ sâu d, nút trên đường toàn con trái có index `2^d-1`. Mảng phải có ít nhất `2^d` ô để chứa nó, trong khi cây chỉ có `d+1` nút. Với đường toàn con phải, chỉ số là `2^{d+1}-2`, còn lớn hơn. Vì vậy, một cây chỉ có n nút có thể cần **Θ(2^n)** ô nếu dùng chỉ số vị trí ngầm định theo hình dạng trong trường hợp lệch cực đoan.

**Kết luận:** biểu diễn vị trí bằng mảng là rất hiệu quả khi cây **complete hoặc gần complete**. Không nên dùng công thức chỉ số ngầm định làm biểu diễn tổng quát cho cây nhị phân thưa có chiều cao lớn.

### Đệm ô trống không phải lúc nào cũng là giá trị None

Nếu kiểu dữ liệu của nút có thể chứa `None`, `null` hoặc một giá trị đặc biệt khác, không thể dùng chính giá trị ấy để biểu diễn “không có nút”. Hãy dùng:

- Một **sentinel riêng** không thể là giá trị hợp lệ.
- Một mảng trạng thái/bitmap `occupied[i]` song song với mảng dữ liệu.
- Một kiểu tùy chọn như `Optional<T>` trong ngôn ngữ hỗ trợ.

Phân biệt **ô chưa có nút** với **nút có giá trị rỗng hợp lệ** là một phần của bất biến dữ liệu.

## 7. Ba cách lưu cây nhị phân bằng mảng

Không phải mọi cách “lưu cây bằng mảng” đều dùng công thức `2i+1` và `2i+2`. Cần phân biệt ba thiết kế:

### 7.1. Mảng vị trí ngầm định

Mảng lưu nút đúng vị trí level-order, công thức cha/con được suy ra trực tiếp từ index:

~~~text
index i:
    parent = (i - 1) // 2
    left   = 2*i + 1
    right  = 2*i + 2
~~~

**Ưu điểm:** ít metadata, cha/con tính O(1), rất gọn với complete tree. **Nhược điểm:** cây thưa có thể tạo rất nhiều ô trống; chèn/xóa tùy ý có thể làm thay đổi vị trí của nhiều nút hoặc để lại khoảng trống.

### 7.2. Mảng lưu chỉ số con tường minh

Ta cấp một ID liên tiếp cho từng nút, nhưng lưu rõ chỉ số của con trái/phải:

~~~text
index | value | left_index | right_index
------+-------+------------+------------
  0   |   A   |     1      |      2
  1   |   B   |     3      |     -1
  2   |   C   |     4      |      5
  3   |   D   |    -1      |     -1
  4   |   E   |    -1      |     -1
  5   |   F   |    -1      |     -1

root_index = 0
left_index/right_index = -1 nghĩa là không có con.
~~~

Ở đây các nút được đóng gói liên tiếp trong mảng, còn quan hệ trái/phải được ghi bằng **chỉ số tường minh**. Vì vậy, cây thưa không cần giữ các vị trí trống theo công thức. Mỗi nút cần thêm hai trường chỉ số con; thao tác lấy con vẫn O(1). Nếu muốn đi ngược lên cha nhanh, có thể thêm `parent_index`.

### 7.3. Mảng chứa bản ghi nút hoặc đối tượng Node

Mỗi phần tử là một bản ghi gồm giá trị và liên kết tới con:

~~~text
Node:
    value
    left
    right

nodes = [Node(...), Node(...), ...]
root = nodes[0]
~~~

Mảng chỉ là nơi lưu các đối tượng; quan hệ cây được biểu diễn bởi tham chiếu `left/right`. Nó không dùng công thức chỉ số ngầm định. Cách này dễ mở rộng sang cây động, nhưng vẫn phải quản lý vòng đời đối tượng và nguy cơ tạo chu trình/nhiều cha.

| Tiêu chí | Mảng vị trí ngầm định | Mảng chỉ số con tường minh | Mảng các đối tượng Node |
| --- | --- | --- | --- |
| Hình dạng phù hợp | Complete/gần complete | Cây bất kỳ | Cây bất kỳ |
| Lấy cha/con | Tính bằng công thức O(1) | Đọc chỉ số O(1) | Đọc tham chiếu O(1) |
| Ô trống do hình dạng | Có thể rất nhiều | Không cần | Không cần |
| Metadata mỗi nút | Ít | Hai chỉ số con, tùy chọn parent | Hai tham chiếu, tùy chọn parent |
| Chèn/xóa tùy ý | Có thể phải tái bố trí | Sửa liên kết và quản lý slot | Sửa liên kết |
| Phù hợp điển hình | Heap nhị phân | Cây thưa cần mảng liên tục/ID | Cây tổng quát trong ứng dụng |

## 8. Truy cập và duyệt cây bằng chỉ số

Với mảng vị trí ngầm định, các thao tác cơ bản có thể viết:

~~~text
parent_index(i):
    nếu i == 0: không có cha
    ngược lại: return (i - 1) // 2

left_index(i, n):
    candidate = 2*i + 1
    nếu candidate < n: return candidate
    ngược lại: không có con trái

right_index(i, n):
    candidate = 2*i + 2
    nếu candidate < n: return candidate
    ngược lại: không có con phải
~~~

Với cây complete được lưu liên tiếp và n là số nút, **level-order chính là thứ tự mảng**: đọc lần lượt `data[0]` tới `data[n-1]`. Không cần queue phụ để duyệt theo mức.

Các kiểu duyệt khác cần sử dụng quan hệ chỉ số:

- **Preorder:** thăm nút, rồi cây con trái, rồi cây con phải.
- **Inorder:** thăm cây con trái, nút, cây con phải.
- **Postorder:** thăm cây con trái, cây con phải, rồi nút.
- **Level-order:** đọc theo thứ tự chỉ số tăng dần với mảng complete.

~~~text
              A
            /   \
           B     C
          / \   / \
         D   E F   G

Preorder:    A, B, D, E, C, F, G
Inorder:     D, B, E, A, F, C, G
Postorder:   D, E, B, F, G, C, A
Level-order: A, B, C, D, E, F, G
~~~

**Inorder có ý nghĩa đặc biệt với cây nhị phân** vì vị trí trái và phải được phân biệt. Với cây tổng quát có số con bất kỳ, không có inorder mặc định nếu chưa định nghĩa thêm.

### Độ sâu từ chỉ số và chiều cao cây

Trong mảng complete, độ sâu của index i có thể tính bằng `floor(log2(i+1))`. Nếu mảng chứa n nút, chiều cao cây là:

\[
h=\lfloor\log_2 n\rfloor
\]

theo quy ước chiều cao đếm số cạnh. Truy vấn độ sâu bằng công thức mất O(1) theo mô hình số nguyên từ máy có phép tìm bit/log hằng hoặc số bit giới hạn. Nếu ngôn ngữ xử lý số nguyên tùy ý và n rất lớn, chi phí thao tác số cũng cần xét.

## 9. Chèn và xóa trong mảng vị trí

Với **complete tree**, hình dạng yêu cầu các vị trí từ 0 tới n−1 được lấp liên tiếp. Vì vậy, nếu ta muốn duy trì complete:

- **Thêm nút:** thêm vào cuối mảng, tức index n; vị trí này là vị trí trống tiếp theo trong thứ tự level-order.
- **Xóa nút cuối:** bỏ phần tử ở index n−1; hình dạng còn lại vẫn complete.
- **Xóa một nút bất kỳ:** nếu chỉ đặt ô đó thành trống, có thể phá tính complete; nếu chuyển nút cuối vào vị trí bị xóa, phải cập nhật mọi liên kết/metadata liên quan theo hợp đồng cấu trúc.

Đây là lý do heap nhị phân thường thêm phần tử ở cuối rồi **sift-up**, và xóa gốc bằng cách chuyển phần tử cuối lên gốc rồi **sift-down**. Các bước điều chỉnh thứ tự khóa là một phần của heap; công thức chỉ số chỉ giải quyết **quan hệ vị trí**.

### Ví dụ thêm vào complete tree

~~~text
Trước:                    Sau khi thêm H:
       A                         A
      / \                       / \
     B   C                     B   C
    / \                       / \
   D   E                     D   E

Mảng [A,B,C,D,E]          Mảng [A,B,C,D,E,H]
H được thêm tại index 5, tức con trái của C.
~~~

### Xóa một nút giữa mảng không phải lúc nào cũng đơn giản

Với cây complete:

~~~text
       A
      / \
     B   C
    / \ /
   D  E F
~~~

Nếu xóa B tại index 1 và chỉ để trống ô 1, các nút D, E, F vẫn còn ở những vị trí phía sau nhưng cây không còn complete. Nếu di chuyển nút cuối F lên index 1, quan hệ trái/phải của các nút con phải được cập nhật theo ý nghĩa của thao tác. Với heap, cách di chuyển này có quy tắc cụ thể và sau đó cần khôi phục thứ tự heap; với cây nhị phân tổng quát, **không thể tự suy ra** việc di chuyển ấy bảo toàn ngữ nghĩa dữ liệu.

## 10. Liên hệ với binary heap

**Binary heap** thường được lưu bằng mảng vì nó luôn duy trì hình dạng **cây nhị phân hoàn chỉnh**. Nhờ không có ô trống giữa các nút, các công thức chỉ số hoạt động trực tiếp:

~~~text
Min-heap ví dụ:

          2
        /   \
       5     4
      / \   /
     9   7 8

array = [2, 5, 4, 9, 7, 8]
~~~

Với 0-based:

- Gốc ở index 0 là phần tử nhỏ nhất trong min-heap.
- Cha/con lấy bằng các công thức `(i-1)//2`, `2i+1`, `2i+2`.
- Chèn mới ở cuối mảng, rồi **sift-up** qua các cha: O(log n) vì chiều cao complete tree là O(log n).
- Xóa gốc: thay bằng phần tử cuối, giảm kích thước, rồi **sift-down**: O(log n).
- Xem gốc: O(1).

**Công thức chỉ số không phải tính chất heap.** Một mảng có thể biểu diễn complete binary tree nhưng chưa chắc là heap. Heap còn phải thỏa **heap-order property**: trong min-heap, khóa cha không lớn hơn khóa con; trong max-heap, khóa cha không nhỏ hơn khóa con.

| Cấu trúc | Hình dạng | Điều kiện thứ tự |
| --- | --- | --- |
| Cây nhị phân hoàn chỉnh lưu bằng mảng | Các mức đầy, mức cuối điền trái sang phải | Không bắt buộc có thứ tự khóa |
| Min-heap | Cây nhị phân hoàn chỉnh | Cha ≤ các con |
| Max-heap | Cây nhị phân hoàn chỉnh | Cha ≥ các con |
| BST | Có thể không complete | Khóa cây trái < nút < khóa cây phải theo quy ước |

Không được suy ra từ việc một cây được lưu bằng mảng rằng nó tự động là **heap** hoặc **BST**.

## 11. Cài đặt Python: truy cập mảng complete và giữ ô trống

Ví dụ sau sử dụng một sentinel riêng để phân biệt **ô không có nút** với **giá trị nút có thể là None**. Lớp hỗ trợ cả mảng complete không có khoảng trống và cây thưa được biểu diễn bằng placeholder theo đúng công thức chỉ số.

~~~python
EMPTY = object()


class ArrayBinaryTree:
    def __init__(self, slots):
        self._slots = list(slots)

    def _has_node(self, index):
        return (
            0 <= index < len(self._slots)
            and self._slots[index] is not EMPTY
        )

    def value_at(self, index):
        if not self._has_node(index):
            raise IndexError("Không có nút tại vị trí này")
        return self._slots[index]

    def parent_index(self, index):
        if not self._has_node(index):
            raise IndexError("Nút không tồn tại")
        if index == 0:
            return None
        return (index - 1) // 2

    def left_index(self, index):
        if not self._has_node(index):
            raise IndexError("Nút không tồn tại")
        child = 2 * index + 1
        return child if self._has_node(child) else None

    def right_index(self, index):
        if not self._has_node(index):
            raise IndexError("Nút không tồn tại")
        child = 2 * index + 2
        return child if self._has_node(child) else None

    def children(self, index):
        result = []
        left = self.left_index(index)
        right = self.right_index(index)
        if left is not None:
            result.append((left, self._slots[left]))
        if right is not None:
            result.append((right, self._slots[right]))
        return result

    def preorder(self):
        if not self._has_node(0):
            return []
        result = []
        stack = [0]
        while stack:
            index = stack.pop()
            result.append(self._slots[index])
            right = 2 * index + 2
            left = 2 * index + 1
            if self._has_node(right):
                stack.append(right)
            if self._has_node(left):
                stack.append(left)
        return result


# Complete tree: mọi ô từ 0 đến 6 đều có nút.
complete = ArrayBinaryTree(["A", "B", "C", "D", "E", "F", "G"])
print(complete.parent_index(5))  # 2
print(complete.children(2))      # [(5, 'F'), (6, 'G')]
print(complete.preorder())       # ['A', 'B', 'D', 'E', 'C', 'F', 'G']

# Cây thưa: B thiếu con phải, C vẫn có hai con.
sparse = ArrayBinaryTree([
    "A", "B", "C", "D", EMPTY, "E", "F"
])
print(sparse.children(1))        # [(3, 'D')]
print(sparse.children(2))        # [(5, 'E'), (6, 'F')]
print(sparse.preorder())         # ['A', 'B', 'D', 'C', 'E', 'F']

# None là một giá trị nút hợp lệ, không phải placeholder.
with_none = ArrayBinaryTree(["root", None])
print(with_none.value_at(1) is None)  # True
~~~

**Giới hạn quan trọng:** ví dụ cho phép cây thưa bằng placeholder, nhưng nó không giải quyết vấn đề lãng phí ô khi cây lệch sâu. `slots` vẫn phải dài tới chỉ số lớn nhất có nút cộng một. Với cây tùy ý có chiều cao lớn, nên chọn **mảng chỉ số con tường minh** hoặc đối tượng Node thay vì cố dùng mảng vị trí.

### Kiểm tra bố trí có hợp lệ không?

Với cách biểu diễn vị trí có sentinel, một điều kiện cơ bản là **mọi nút khác gốc phải có cha tồn tại**. Với 0-based, cha của i>0 là `(i-1)//2`. Nếu ô cha là EMPTY thì ô i không thể là một nút hợp lệ trong cùng cây.

~~~python
def validate_position_array(slots):
    if not slots:
        return True  # Cây rỗng được chấp nhận theo API này.
    if slots[0] is EMPTY:
        return all(value is EMPTY for value in slots)

    for index, value in enumerate(slots):
        if value is EMPTY or index == 0:
            continue
        parent = (index - 1) // 2
        if slots[parent] is EMPTY:
            return False
    return True


assert validate_position_array(["A", "B", "C", "D", EMPTY, "E", "F"])
assert not validate_position_array(["A", EMPTY, "C", "D"])
~~~

Điều kiện trên kiểm tra bố trí có gốc hợp lệ theo công thức vị trí, nhưng **không tự khẳng định cây là complete**. Muốn là complete, các nút phải chiếm đúng một đoạn liên tiếp từ index 0: không có EMPTY nằm trước một nút có mặt. Ví dụ mảng `["A","B","C","D"]` là complete; `["A","B","C","D",EMPTY,"E"]` là cây nhị phân hợp lệ nhưng không complete.

### Duyệt inorder và postorder bằng chỉ số

~~~python
def inorder(slots):
    result = []

    def visit(index):
        if index >= len(slots) or slots[index] is EMPTY:
            return
        visit(2 * index + 1)
        result.append(slots[index])
        visit(2 * index + 2)

    visit(0)
    return result


def postorder(slots):
    result = []

    def visit(index):
        if index >= len(slots) or slots[index] is EMPTY:
            return
        visit(2 * index + 1)
        visit(2 * index + 2)
        result.append(slots[index])

    visit(0)
    return result


print(inorder(["A", "B", "C", "D", "E", "F", "G"]))
# ['D', 'B', 'E', 'A', 'F', 'C', 'G']
print(postorder(["A", "B", "C", "D", "E", "F", "G"]))
# ['D', 'E', 'B', 'F', 'G', 'C', 'A']
~~~

Các hàm đệ quy này giả định cây có độ sâu vừa đủ để không vượt giới hạn lời gọi hàm của Python. Với cây rất sâu hoặc dữ liệu không đáng tin, dùng stack tường minh và xác minh cấu trúc trước khi duyệt. Với cây complete có n nút, độ sâu O(log n); với cây lệch được biểu diễn bằng placeholder, chiều sâu có thể O(n) nhưng **độ dài mảng còn có thể tăng theo hàm mũ**.

## 12. Cài đặt C: tính chỉ số có kiểm tra biên và tràn số

Trong C, công thức `2*i+1` có thể gây **tràn số nguyên không dấu** nếu i rất lớn. Không nên tính chỉ số trước rồi mới kiểm tra nó nhỏ hơn capacity. Hãy biến điều kiện `2*i+1 < count` thành:

\[
i\le\left\lfloor\frac{count-2}{2}\right\rfloor
\quad\text{với }count\ge2.
\]

Tương tự, điều kiện `2*i+2 < count` trở thành:

\[
i\le\left\lfloor\frac{count-3}{2}\right\rfloor
\quad\text{với }count\ge3.
\]

Nhờ kiểm tra trước, phép nhân và cộng sau đó nằm trong giới hạn count.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

/* count là số ô được cấp trong mảng; out nhận chỉ số con. */
static bool left_child_index(size_t parent,
                             size_t count,
                             size_t *out) {
    if (out == NULL || parent >= count || count < 2) {
        return false;
    }
    if (parent > (count - 2) / 2) {
        return false;
    }
    *out = 2 * parent + 1;
    return true;
}

static bool right_child_index(size_t parent,
                              size_t count,
                              size_t *out) {
    if (out == NULL || parent >= count || count < 3) {
        return false;
    }
    if (parent > (count - 3) / 2) {
        return false;
    }
    *out = 2 * parent + 2;
    return true;
}

static bool parent_index(size_t child,
                         size_t count,
                         size_t *out) {
    if (out == NULL || child >= count || child == 0) {
        return false; /* Gốc không có cha. */
    }
    *out = (child - 1) / 2;
    return true;
}

int main(void) {
    const char *tree[] = {"A", "B", "C", "D", "E", "F", "G"};
    const size_t count = sizeof tree / sizeof tree[0];
    size_t index;

    if (left_child_index(2, count, &index)) {
        printf("left(C) = %s at %zu\n", tree[index], index);
    }
    if (right_child_index(2, count, &index)) {
        printf("right(C) = %s at %zu\n", tree[index], index);
    }
    if (parent_index(5, count, &index)) {
        printf("parent(F) = %s at %zu\n", tree[index], index);
    }
    if (!right_child_index(3, count, &index)) {
        puts("D khong co con phai trong mang nay");
    }
    return 0;
}
~~~

Kết quả:

~~~text
left(C) = F at 5
right(C) = G at 6
parent(F) = C at 2
D khong co con phai trong mang nay
~~~

**Phạm vi mã C:** mảng ví dụ là complete và mọi ô từ 0 tới count−1 đều chứa nút. Với cây thưa có placeholder, hàm chỉ số cho biết ô có nằm trong mảng hay không; chương trình còn phải kiểm tra **trạng thái ô** trước khi đọc giá trị. `count` phải là số ô đã cấp hợp lệ, không phải một con số lấy từ dữ liệu ngoài mà chưa kiểm tra.

### Biểu diễn thưa bằng mảng chỉ số con trong C

Một cách đóng gói cây thưa mà không tạo khoảng trống theo công thức là lưu từng nút liên tiếp, cùng hai chỉ số con:

~~~c
#include <stddef.h>
#include <stdio.h>

typedef struct {
    char value;
    ptrdiff_t left;
    ptrdiff_t right;
} TreeNode;

int main(void) {
    /* -1 biểu diễn không có con; các index còn lại là ID trong nodes. */
    TreeNode nodes[] = {
        {'A', 1, 2},
        {'B', 3, -1},
        {'C', 4, 5},
        {'D', -1, -1},
        {'E', -1, -1},
        {'F', -1, -1}
    };
    const size_t count = sizeof nodes / sizeof nodes[0];
    const ptrdiff_t root = 0;

    printf("root = %c\n", nodes[root].value);
    if (nodes[root].left >= 0 &&
        (size_t)nodes[root].left < count) {
        printf("left child = %c\n",
               nodes[nodes[root].left].value);
    }
    if (nodes[root].right >= 0 &&
        (size_t)nodes[root].right < count) {
        printf("right child = %c\n",
               nodes[nodes[root].right].value);
    }
    return 0;
}
~~~

Đoạn mã minh họa **mảng các bản ghi với liên kết chỉ số tường minh**, không dùng công thức `2i+1`. Trong thư viện thực tế, cần kiểm tra mọi chỉ số con khi nạp dữ liệu, bảo đảm không có nút được gán hai cha và không có chu trình. Nếu `ptrdiff_t` được dùng cho sentinel −1, phải bảo đảm ID hợp lệ có thể biểu diễn trong kiểu này.

## 13. Độ phức tạp thời gian và bộ nhớ

Đặt n là số nút thực tế, h là chiều cao tính theo số cạnh, và C là số ô đã cấp cho mảng. Cần phân biệt **n** với **C**: ở cây complete, C thường bằng n; ở cây thưa dùng placeholder, C có thể lớn hơn n rất nhiều.

| Thao tác | Mảng vị trí complete | Mảng vị trí có ô trống | Mảng chỉ số con tường minh |
| --- | --- | --- | --- |
| Lấy cha/con theo ID/index | **O(1)** | **O(1)** cộng kiểm tra occupancy | **O(1)** đọc trường liên kết |
| Duyệt level-order | **O(n)** đọc mảng | **O(C)** nếu quét mọi ô; O(n) nếu dùng queue theo liên kết | **O(n)** với BFS |
| DFS preorder/inorder/postorder | **O(n)** | **O(n)** nếu chỉ đi từ nút tồn tại tới hai chỉ số con; O(C) nếu quét toàn bộ slot | **O(n)** |
| Bộ nhớ vị trí/slot | **O(n)** | **O(C)**, có thể là hàm mũ theo h | **O(n)** nút cộng 2 liên kết/nút |
| Thêm nút giữ complete | Thêm cuối: **O(1) khấu hao** với mảng động | Phải tính vị trí và có thể tăng mảng rất lớn | Cấp slot và sửa liên kết; tùy allocator |
| Xóa nút bất kỳ | Có thể phải di chuyển/định nghĩa lại vị trí | Cần cập nhật placeholder và liên kết | Gỡ liên kết, thu hồi slot; cần quản lý cha |

### Vì sao truy cập O(1) không bảo đảm bộ nhớ tốt?

Với mảng vị trí, tính con phải của một nút luôn chỉ cần phép tính `2i+2`, nhưng nếu cây có chiều sâu h và các nhánh thưa, vị trí lớn nhất có thể tỷ lệ với `2^{h+1}`. **Tốc độ tính địa chỉ O(1)** không loại bỏ chi phí phải cấp phát và khởi tạo hàng triệu ô trống.

Ngược lại, mảng chỉ số con tường minh cần lưu thêm hai trường cho mỗi nút, nhưng chỉ dùng O(n) bản ghi. Nó đổi một ít metadata để tránh các khoảng trống theo vị trí.

### Tính cục bộ bộ nhớ

Mảng vị trí complete lưu các nút theo level-order trong một vùng liên tiếp, nên duyệt theo mức và quét mảng thường có tính cục bộ tốt. Mảng chỉ số con tường minh cũng lưu bản ghi liên tiếp, nhưng việc theo liên kết có thể nhảy tới ID khác. Đối tượng Node có thể phân tán hơn tùy allocator. Không có một kết luận hiệu năng tuyệt đối chỉ từ Big-O; cần đo trên kích thước và workload thực tế.

## 14. Lỗi thường gặp và checklist kiểm tra

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng công thức 1-based cho mảng 0-based | Tính sai cha/con ngay từ gốc | Chốt quy ước trước khi cài đặt |
| Giả định cây nhị phân bất kỳ luôn đóng gói được trong n ô | Mất vị trí trái/phải hoặc ghi đè quan hệ | Chỉ dùng mảng compact với complete tree; nếu thưa phải giữ ô trống hoặc lưu chỉ số con |
| Bỏ qua ô EMPTY ở giữa khi nén mảng | Con trái bị hiểu thành con phải hoặc chuyển sang nút khác | Giữ sentinel/occupancy hoặc đổi sang liên kết tường minh |
| Dùng None làm sentinel khi None là dữ liệu hợp lệ | Không phân biệt được nút có giá trị None và ô trống | Dùng sentinel riêng hoặc bitmap |
| Không kiểm tra index con trước khi đọc | Truy cập ngoài mảng | Kiểm tra biên và occupancy |
| Tính `2*i+2` trước khi kiểm tra trong C | Có thể tràn số nguyên | Kiểm tra bất đẳng thức trước phép nhân/cộng |
| Coi cây lưu bằng mảng là heap | Thiếu điều kiện heap-order | Kiểm tra riêng quan hệ khóa cha/con |
| Xóa nút giữa mảng mà không xác định cách giữ cây | Mất complete hoặc thay đổi ngữ nghĩa trái/phải | Đặc tả rõ di chuyển, cắt hoặc thay thế nút |
| Dùng công thức chỉ số cho cây lệch sâu | Bộ nhớ có thể tăng theo hàm mũ | Dùng mảng liên kết chỉ số hoặc Node |
| Quên phân biệt n với capacity | Ước lượng sai bộ nhớ và thời gian quét | Theo dõi số nút thật và số slot cấp phát riêng |

Checklist trước khi dùng:

1. Cây có thực sự là **complete** không? Nếu không, vị trí mảng có cần giữ placeholder?
2. Mảng dùng **0-based** hay **1-based**?
3. `count` là số nút liên tiếp hay số slot gồm cả chỗ trống?
4. Có cách phân biệt ô trống với giá trị nút hợp lệ như `None` không?
5. Mọi con được kiểm tra cả **biên mảng** và **trạng thái tồn tại** chưa?
6. Nếu thêm/xóa nút, hình dạng complete có được duy trì không?
7. Với C/C++, phép tính index có thể tràn số nguyên không?
8. Nếu cây thưa hoặc chiều sâu lớn, mảng vị trí có đang tiêu tốn quá nhiều slot không?

## 15. Bài tập tự kiểm tra

### Bài 1 — Công thức 0-based

Một nút ở index 6 trong mảng 0-based. Hãy tính index cha, con trái và con phải theo công thức. Nếu mảng có 10 phần tử, những con nào tồn tại?

**Đáp án:** Cha là `(6−1)//2=2`; con trái là `2×6+1=13`; con phải là `2×6+2=14`. Vì cả 13 và 14 đều lớn hơn hoặc bằng 10 nên nút index 6 **không có con nằm trong mảng**.

### Bài 2 — Công thức 1-based

Trong biểu diễn 1-based, nút index 5 có cha và hai con ở đâu?

**Đáp án:** Cha `5//2=2`; con trái `2×5=10`; con phải `2×5+1=11`.

### Bài 3 — Tìm vị trí theo mức

Trong mảng 0-based của cây complete, index 13 nằm ở mức nào?

**Đáp án:** `floor(log2(13+1))=floor(log2(14))=3`. Index 13 nằm ở mức 3.

### Bài 4 — Nhận biết complete

Mảng `[A,B,C,D,E]` biểu diễn theo level-order có là cây complete không? Còn `[A,B,C,D,EMPTY,E]`?

**Đáp án:** Mảng đầu biểu diễn cây complete vì năm vị trí đầu được điền liên tiếp. Mảng thứ hai có ô trống ở index 4 nhưng nút E ở index 5, nên **không complete**; nó vẫn có thể là cây nhị phân hợp lệ nếu cha của E ở index 2 tồn tại.

### Bài 5 — Giữ ô trống

Cho cây A có B,C; B chỉ có con trái D; C có hai con E,F. Hãy viết mảng vị trí 0-based có placeholder.

**Đáp án:** `[A,B,C,D,EMPTY,E,F]`. B ở index 1 nên con trái ở 3 và con phải ở 4 (trống); C ở index 2 nên E,F ở 5,6.

### Bài 6 — Chi phí cây lệch

Một cây có n nút chỉ nối theo con trái. Nút ở độ sâu d có chỉ số nào trong mảng vị trí 0-based? Mảng cần ít nhất bao nhiêu ô?

**Đáp án:** Index `2^d−1`; cần ít nhất `2^d` ô. Với d=n−1, cây có n nút nhưng mảng cần `2^{n−1}` ô.

### Bài 7 — Duyệt cây

Với mảng complete `[A,B,C,D,E,F,G]`, hãy cho kết quả preorder, inorder, postorder và level-order.

**Đáp án:**

- Preorder: **A, B, D, E, C, F, G**.
- Inorder: **D, B, E, A, F, C, G**.
- Postorder: **D, E, B, F, G, C, A**.
- Level-order: **A, B, C, D, E, F, G**.

### Bài 8 — Thêm phần tử

Một complete tree hiện có năm nút `[A,B,C,D,E]`. Phần tử mới X được thêm vào cuối mảng ở index 5. X là con trái hay con phải của nút nào?

**Đáp án:** Cha là `(5−1)//2=2`, tức C. Vì `5=2×2+1` nên X là **con trái của C**.

### Bài 9 — Không nhầm heap-order

Mảng `[2,9,4,5,7]` biểu diễn một complete binary tree. Nó có tự động là min-heap không?

**Đáp án:** Không. Nút gốc 2 không lớn hơn các con 9,4; nút 9 có con 5,7 nhưng `9>5` và `9>7`, vi phạm min-heap. Hình dạng complete và thứ tự heap là hai điều kiện riêng.

### Bài 10 — Chọn biểu diễn

Ứng dụng lưu một cây cú pháp có thể rất lệch, thường chèn/xóa nhánh và cần phân biệt trái/phải. Nên dùng mảng vị trí ngầm định, mảng chỉ số con tường minh hay đối tượng Node?

**Gợi ý đáp án:** **Mảng chỉ số con tường minh** hoặc **đối tượng Node** phù hợp hơn vì cây có thể thưa/lệch và thay đổi thường xuyên. Mảng vị trí ngầm định có nguy cơ lãng phí ô theo hàm mũ và khó duy trì khi xóa/chèn tùy ý.

### Bài 11 — Kiểm tra tràn số

Trong C với `size_t`, vì sao không nên tính `right = 2 * i + 2` rồi mới kiểm tra `right < count`?

**Đáp án:** Phép nhân/cộng có thể **tràn số không dấu** trước khi so sánh, làm chỉ số quay về giá trị nhỏ và có vẻ nằm trong biên. Cần kiểm tra `count >= 3`, `i < count` và `i <= (count-3)/2` trước khi tính.

### Bài 12 — Mảng liên kết chỉ số

Với cây A có con trái B và con phải C; B có con trái D và không có con phải; C có hai con E,F, hãy mô tả `left_index` và `right_index` trong một mảng nút đóng gói liên tiếp theo ID 0..5.

**Đáp án:** Có thể dùng bảng:

| ID | Nút | left_index | right_index |
| ---: | --- | ---: | ---: |
| 0 | A | 1 | 2 |
| 1 | B | 3 | -1 |
| 2 | C | 4 | 5 |
| 3 | D | -1 | -1 |
| 4 | E | -1 | -1 |
| 5 | F | -1 | -1 |

Không cần slot trống ở ID 4 để biểu diễn B thiếu con phải, vì quan hệ được ghi **tường minh**.

---

**Ghi nhớ:** Với cây nhị phân lưu bằng mảng **0-based**, gốc ở 0, cha của i>0 là **(i−1)//2**, con trái là **2i+1**, con phải là **2i+2**. Với **1-based**, cha là **i//2**, con trái **2i**, con phải **2i+1**. Công thức vị trí ngầm định rất hiệu quả cho **cây hoàn chỉnh**, đặc biệt là heap; với cây thưa phải giữ ô trống, có thể tốn bộ nhớ theo hàm mũ chiều cao. Nếu cây tùy ý hoặc thay đổi thường xuyên, hãy cân nhắc **mảng chỉ số con tường minh** hay **đối tượng Node**, đồng thời luôn kiểm tra biên, trạng thái ô và tràn số trước khi truy cập.
