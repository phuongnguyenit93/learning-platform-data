# Bất biến số khóa, số con và độ sâu của các lá

Một cây tìm kiếm nhị phân chỉ có tối đa hai con ở mỗi nút. Khi dữ liệu lớn, một nút của cây nhiều nhánh có thể chứa nhiều khóa và dẫn tới nhiều cây con. Cách tổ chức này giảm số tầng phải đi qua khi tìm kiếm, đặc biệt khi một nút tương ứng với một trang dữ liệu trên đĩa hoặc một block trong bộ nhớ.

Trong **B-tree**, số khóa trong mỗi nút, số con và độ sâu của các lá phải tuân theo những bất biến chặt chẽ. Các bất biến này giúp cây vừa duy trì thứ tự tìm kiếm, vừa không bị lệch thành một nhánh dài. Chúng cũng giải thích vì sao chèn và xóa phải dùng thao tác tách nút, mượn khóa từ anh em hoặc gộp nút.

Bài thuộc chương **Cây nhiều nhánh** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này tập trung vào ba nhóm điều kiện của B-tree: **số khóa tối thiểu/tối đa trong một nút, quan hệ giữa số khóa và số con, và việc mọi lá nằm ở cùng độ sâu**.

## 1. Cây nhiều nhánh và B-tree

Một **cây tìm kiếm nhiều nhánh** (*multiway search tree*) cho phép một nút chứa nhiều khóa được sắp theo thứ tự. Các khóa chia miền giá trị thành nhiều khoảng; mỗi khoảng tương ứng với một cây con.

Ví dụ một nút có ba khóa:

~~~text
             [20 | 40 | 70]
             /     |     |    \
          C0      C1    C2     C3
~~~

Với khóa phân biệt và thứ tự tăng dần:

- Mọi khóa trong C0 nhỏ hơn 20.
- Mọi khóa trong C1 nằm giữa 20 và 40.
- Mọi khóa trong C2 nằm giữa 40 và 70.
- Mọi khóa trong C3 lớn hơn 70.

Một nút có k khóa và là nút trong (có con) phải có **đúng k+1 cây con**. Mỗi cây con tương ứng với một khoảng giữa các khóa phân cách.

**B-tree** là một loại cây tìm kiếm nhiều nhánh được cân bằng bằng các giới hạn về số khóa/số con và điều kiện tất cả lá ở cùng độ sâu. Không phải cây nhiều nhánh nào cũng tự động là B-tree: một multiway search tree thông thường có thể lệch hoặc có lá ở nhiều độ sâu.

### 1.1. Vì sao cần nhiều nhánh?

Trong BST, mỗi nút có tối đa hai nhánh. Trong B-tree, một nút có thể chứa hàng chục hoặc hàng trăm khóa tùy kích thước trang dữ liệu. Khi tìm kiếm, ta đọc một nút rồi chọn một trong nhiều khoảng để đi tiếp.

Nếu mỗi nút có fanout trung bình lớn, số tầng cần truy cập giảm đáng kể. Đây là lý do B-tree và các biến thể được dùng trong:

- Chỉ mục cơ sở dữ liệu.
- Hệ thống tệp.
- Lưu trữ ngoài bộ nhớ (external-memory indexing).
- Ordered map hoặc ordered set có dữ liệu lớn.

### 1.2. Phân biệt B-tree với B+ tree

B-tree và B+ tree đều là cây nhiều nhánh cân bằng, nhưng nơi lưu bản ghi khác nhau:

- Trong B-tree, khóa và payload/bản ghi có thể nằm ở nút trong hoặc lá, tùy biến thể.
- Trong B+ tree, nút trong thường giữ khóa phân cách; bản ghi hoặc con trỏ bản ghi nằm ở lá. Các lá thường được liên kết với nhau để quét tuần tự hiệu quả.

Các bất biến occupancy và độ sâu lá có dạng tương tự nhưng chi tiết phụ thuộc biến thể. **Bài này dùng định nghĩa B-tree chuẩn theo minimum degree t**, không trộn các quy ước occupancy của B+ tree.

## 2. Chọn một quy ước rõ ràng: minimum degree t

Tài liệu về B-tree có thể dùng thuật ngữ “order m” theo những quy ước khác nhau: có tài liệu dùng m là số con tối đa, tài liệu khác dùng m là số khóa tối đa. Để tránh nhầm, bài này dùng **minimum degree t** theo quy ước phổ biến trong thuật toán.

Điều kiện:

\[
t\ge 2.
\]

Với B-tree minimum degree t:

| Thuộc tính | Giới hạn |
| --- | --- |
| Số khóa tối đa trong một nút | 2t - 1 |
| Số con tối đa của nút trong | 2t |
| Số khóa tối thiểu của nút không phải gốc | t - 1 |
| Số con tối thiểu của nút trong không phải gốc | t |
| Số khóa tối thiểu của gốc khi cây không rỗng | 1 |
| Số con tối thiểu của gốc nếu là nút trong | 2 |

Mỗi nút luôn có không quá 2t-1 khóa. Nếu nút có k khóa và có con thì có đúng k+1 con.

**Ngoại lệ của gốc rất quan trọng:** gốc không bị ràng buộc tối thiểu t-1 khóa như các nút khác. Nếu không có ngoại lệ này, cây không thể bắt đầu bằng một gốc chỉ có một khóa.

### 2.1. Ví dụ với t = 2

Đây là B-tree bậc tối thiểu 2, còn thường được gọi là cây 2-3-4:

- Mỗi nút có tối đa 3 khóa.
- Mỗi nút trong có tối đa 4 con.
- Nút không phải gốc có ít nhất 1 khóa.
- Nút trong không phải gốc có ít nhất 2 con.
- Gốc không rỗng có ít nhất 1 khóa.
- Mọi lá cùng độ sâu.

Ví dụ:

~~~text
                 [20 | 40]
                /    |     \
           [5 | 10] [25|30] [50|60|70]
~~~

Gốc có 2 khóa nên có đúng 3 con. Các nút lá có từ 1 đến 3 khóa. Tất cả lá nằm ở độ sâu 1.

### 2.2. Ví dụ với t = 3

Với t = 3:

- Tối đa 5 khóa mỗi nút.
- Tối đa 6 con mỗi nút trong.
- Nút không phải gốc có ít nhất 2 khóa.
- Nút trong không phải gốc có ít nhất 3 con.

Một nút lá chứa một khóa trong cây t=3 là **không hợp lệ** nếu nó không phải gốc, dù nó vẫn nằm đúng khoảng khóa.

## 3. Bất biến thứ nhất: số khóa tối thiểu và tối đa

Với một B-tree không rỗng, gọi k là số khóa trong một nút.

- Mọi nút có k <= 2t-1.
- Mọi nút không phải gốc có k >= t-1.
- Gốc có ít nhất một khóa.
- Khóa trong cùng một nút được sắp tăng nghiêm ngặt theo comparator nếu chính sách không cho trùng.

Viết gọn:

\[
1\le keys(root)\le 2t-1
\]

và với nút khác gốc:

\[
t-1\le keys(v)\le 2t-1.
\]

Giới hạn trên bảo đảm một nút không phình vô hạn. Giới hạn dưới bảo đảm cây không bị thưa quá mức sau các lần xóa.

### 3.1. Tại sao nút không phải gốc phải có ít nhất t-1 khóa?

Nếu nút có quá ít khóa, có thể gộp nó với một nút anh em và một khóa phân cách ở cha. Bất biến min occupancy đảm bảo phép mượn/gộp có thể được thực hiện theo quy tắc của B-tree.

Ví dụ t=2, nút không phải gốc có thể có 1, 2 hoặc 3 khóa. Nút có 0 khóa là underflow và cần được sửa sau xóa.

### 3.2. Tại sao tối đa là 2t-1 khóa?

Nếu một nút đã có 2t-1 khóa, chèn thêm một khóa trực tiếp sẽ tạo 2t khóa, vượt giới hạn. Trước khi đi xuống nút đầy trong thuật toán chèn top-down, ta **split** nút:

- Khóa giữa được đưa lên cha.
- t-1 khóa bên trái ở lại nút trái.
- t-1 khóa bên phải chuyển sang nút phải.

Như vậy hai nút mới đều có số khóa hợp lệ.

## 4. Bất biến thứ hai: số khóa và số con liên hệ chính xác

Đây là quy tắc hình dạng cục bộ:

- Nút lá: có 0 con.
- Nút trong có k khóa: có đúng k+1 con.

\[
children(v)=keys(v)+1
\]

với mọi nút trong.

Ví dụ:

~~~text
Nút có 1 khóa:       [40]
                    /    \
                   C0    C1
Số con = 2

Nút có 2 khóa:     [20 | 60]
                  /    |    \
                 C0    C1   C2
Số con = 3

Nút có 3 khóa:   [10 | 30 | 50]
                /    |    |    \
               C0    C1   C2    C3
Số con = 4
~~~

Mỗi khóa phân cách tạo thêm một ranh giới, nên k khóa chia miền khóa thành k+1 khoảng. Một khoảng ở trước khóa đầu, các khoảng ở giữa hai khóa liên tiếp và khoảng sau khóa cuối.

### 4.1. Phân chia khoảng khóa

Với nút:

~~~text
                [20 | 40 | 70]
                /    |    |    \
              C0    C1   C2    C3
~~~

Các cây con phải thỏa:

\[
C_0<20<C_1<40<C_2<70<C_3.
\]

Ký hiệu trên là cách viết tắt cho điều kiện trên **mọi khóa** trong từng cây con. Cụ thể:

- C0 chỉ chứa khóa nhỏ hơn 20.
- C1 chỉ chứa khóa lớn hơn 20 và nhỏ hơn 40.
- C2 chỉ chứa khóa lớn hơn 40 và nhỏ hơn 70.
- C3 chỉ chứa khóa lớn hơn 70.

Đây là bất biến thứ tự toàn cục tương tự BST, nhưng một nút có nhiều khóa và nhiều khoảng hơn.

### 4.2. Không được thiếu hoặc thừa con

Với nút có 3 khóa:

- 4 con là hợp lệ về số lượng.
- 3 con là thiếu một khoảng.
- 5 con là thừa một khoảng.

Nếu một node lưu children dạng list, số lượng phải bằng len(keys)+1 khi node là internal. Nút lá dùng list rỗng.

## 5. Bất biến thứ ba: mọi lá có cùng độ sâu

Trong B-tree, **tất cả các nút lá nằm ở cùng một độ sâu tính từ gốc**.

Ví dụ hợp lệ:

~~~text
                   [30]
                 /      \
             [10|20]   [40|50]
~~~

Hai nút lá đều ở độ sâu 1.

Ví dụ nhiều tầng hợp lệ:

~~~text
                    [40]
                   /    \
               [20]      [60]
              /   \      /   \
           [10]  [30]  [50]  [70]
~~~

Tất cả lá nằm ở độ sâu 2.

Ví dụ không hợp lệ:

~~~text
                      [40]
                    /      \
                 [20]      [60]
                /   \      /   \
             [10]  [30] [50]   [70]
                              /  \
                           [65]  [80]
~~~

Các nút trong đều có một khóa và đúng hai con; occupancy và khoảng khóa cũng hợp lệ với t=2. Tuy nhiên, lá 10, 30 và 50 ở độ sâu 2, còn lá 65 và 80 ở độ sâu 3. Đây là phản ví dụ cô lập cho bất biến mọi lá cùng độ sâu.

Điều kiện cùng độ sâu giúp cây không có một nhánh ngắn bất thường và nhánh khác dài hơn. Khi tìm kiếm, mọi khóa không có trong cây đều đi tới một lá ở cùng mức, nên độ dài đường tìm kiếm được giới hạn.

### 5.1. Độ sâu và chiều cao

Trong bài, độ sâu là số cạnh từ gốc đến nút:

- Gốc ở độ sâu 0.
- Con trực tiếp của gốc ở độ sâu 1.
- Cháu của gốc ở độ sâu 2.

Với B-tree không rỗng, mọi lá có cùng depth h; ta gọi h là chiều cao theo số cạnh. Nếu quy ước chiều cao theo số mức thì giá trị là h+1. Cần nói rõ quy ước khi so sánh công thức.

### 5.2. Gốc là lá

Nếu cây chỉ có một nút gốc và nút đó không có con, gốc đồng thời là lá. Khi đó tất cả lá chỉ có một nút và cùng độ sâu 0.

Cây rỗng thường được biểu diễn riêng bằng root = None, không phải một node rỗng có 0 khóa. Nếu implementation chọn cách khác, phải công bố rõ quy ước và điều chỉnh validator.

## 6. Ba nhóm bất biến phải đúng đồng thời

Một cây chỉ hợp lệ khi **cả ba nhóm** điều kiện cùng đúng:

| Nhóm bất biến | Điều kiện | Phát hiện lỗi gì? |
| --- | --- | --- |
| Occupancy | Số khóa trong giới hạn min/max; root có ngoại lệ | Nút quá đầy hoặc quá thưa |
| Arity/order | Nút trong k khóa có k+1 con; các con nằm đúng khoảng khóa | Thiếu/thừa cây con hoặc sai vị trí khóa |
| Balance | Mọi lá cùng độ sâu | Cây bị lệch, đường tìm kiếm không đồng đều |

Ngoài ra, khóa trong từng nút phải được sắp theo cùng comparator và chính sách khóa trùng.

**Chỉ kiểm tra một nhóm không đủ.** Một nút có đúng 2 khóa và 3 con nhưng một khóa con nằm sai khoảng vẫn vi phạm B-tree. Một cây có đúng số khóa và số con nhưng một lá ở sâu hơn cũng không hợp lệ.

## 7. Tại sao các bất biến tạo ra chiều cao logarit?

Gọi h là chiều cao theo số cạnh và n là tổng số khóa.

Mỗi nút trong không phải gốc có ít nhất t con. Gốc nếu không phải lá có ít nhất 2 con. Để có cây thấp nhất với chiều cao h, ta dùng số con tối thiểu ở mỗi tầng:

- Gốc: ít nhất 1 khóa.
- Tầng 1: ít nhất 2 nút.
- Tầng 2: ít nhất 2t nút.
- Tầng 3: ít nhất 2t² nút.
- ...
- Tầng h: ít nhất 2t^(h-1) lá.

Mỗi nút ngoài gốc có ít nhất t-1 khóa. Tổng số khóa tối thiểu:

\[
n\ge 1+2(t-1)(1+t+t^2+\cdots+t^{h-1}).
\]

Dùng tổng cấp số nhân:

\[
1+2(t-1)\frac{t^h-1}{t-1}=2t^h-1.
\]

Vì vậy:

\[
n\ge 2t^h-1
\]

và suy ra:

\[
h\le \log_t\left(\frac{n+1}{2}\right).
\]

B-tree có chiều cao O(log_t n). Khi t lớn, fanout lớn hơn và số tầng thường ít hơn.

### 7.1. Vì sao đây là lợi thế khi dữ liệu nằm trên đĩa?

Một lần đọc nút có thể tương ứng một lần đọc page/block. Nếu một nút chứa nhiều khóa và con trỏ, mỗi lần đọc loại bỏ nhiều khoảng khóa. Số lần truy cập page phụ thuộc chiều cao, nên B-tree giảm số lần I/O so với cấu trúc nhị phân có fanout thấp.

Đổi lại, trong mỗi node cần tìm vị trí khóa hoặc khoảng con, có thể dùng tìm kiếm nhị phân trong mảng khóa với O(log t) phép so sánh CPU. Phân tích cần tách:

- **Số lần I/O:** O(log_t n) node/page.
- **CPU trong node:** phụ thuộc cách tìm trong tối đa 2t-1 khóa.
- **Bộ nhớ:** phụ thuộc số khóa và con trỏ được lưu trong mỗi node.

Không nên đồng nhất số phép so sánh CPU với số lần đọc page.

## 8. Ví dụ B-tree hợp lệ với t = 2

Xét:

~~~text
                    [20 | 40]
                  /     |     \
             [5 | 10] [25|30] [50|60|70]
~~~

Kiểm tra:

**Occupancy**

- Gốc có 2 khóa, nằm trong [1, 3].
- Lá trái có 2 khóa, nằm trong [1, 3].
- Lá giữa có 2 khóa, nằm trong [1, 3].
- Lá phải có 3 khóa, nằm trong [1, 3].

**Số con**

- Gốc có 2 khóa và đúng 3 con.
- Các lá có 0 con.

**Thứ tự**

- Lá trái: 5, 10 đều nhỏ hơn 20.
- Lá giữa: 25, 30 nằm giữa 20 và 40.
- Lá phải: 50, 60, 70 đều lớn hơn 40.

**Độ sâu lá**

- Cả ba lá ở độ sâu 1.

Vậy cây thỏa các bất biến B-tree minimum degree 2.

## 9. Ví dụ không hợp lệ và cách tìm lỗi

### 9.1. Nút không đủ số khóa

Với t = 3, một nút không phải gốc chứa 1 khóa là sai vì min keys = t-1 = 2.

~~~text
                 [40]
                /    \
             [10]    [50 | 60]
~~~

Nếu các nút con là lá, cây vẫn sai occupancy ở [10], dù thứ tự và độ sâu có thể đúng.

### 9.2. Nút quá nhiều khóa

Với t = 2, tối đa 3 khóa mỗi nút. Nút:

~~~text
[10 | 20 | 30 | 40]
~~~

có 4 khóa nên vi phạm max keys = 3.

### 9.3. Số con không bằng số khóa cộng một

Nút có 2 khóa phải có 3 con nếu là nút trong. Nếu chỉ có 2 con, một khoảng khóa không được biểu diễn; nếu có 4 con, có một nhánh không có khoảng tương ứng.

### 9.4. Khóa con nằm sai khoảng

~~~text
                    [40 | 70]
                   /    |    \
              [10|20] [50|80] [90|100]
~~~

Cây con giữa nằm giữa 40 và 70 nhưng chứa 80, nên vi phạm thứ tự dù số khóa/số con và độ sâu có thể đúng.

### 9.5. Các lá khác độ sâu

Nếu một nhánh có thêm một tầng mà nhánh khác kết thúc sớm hơn, B-tree vi phạm điều kiện mọi lá cùng độ sâu. Việc các node vẫn đúng số khóa không thể bù cho lỗi cân bằng này.

## 10. Split: khôi phục giới hạn tối đa khi chèn

Khi chèn vào B-tree, nút có thể đầy. Với minimum degree t, một nút đầy có 2t-1 khóa. Ta không để nó nhận thêm khóa thành 2t; thay vào đó **split**.

Giả sử t = 2, nút đầy:

~~~text
[10 | 20 | 30]
~~~

Split quanh khóa giữa 20:

~~~text
       khóa 20 được đẩy lên cha

          [10]       [30]
~~~

Nếu nút là nút trong, các con cũng được chia tương ứng:

~~~text
                 [10 | 20 | 30]
                /    |    |    \
               A     B    C     D

Sau split:

             [20] được đưa lên cha
              / \
          [10]   [30]
          / \     / \
         A   B   C   D
~~~

Hai nút mới mỗi nút có t-1 khóa; nút cha tăng thêm một khóa và một con. Nếu chính gốc đầy, tạo gốc mới trước khi split, khiến chiều cao tăng một.

### 10.1. Vì sao split giữ cùng độ sâu lá?

Split một nút không làm các lá bên dưới nó đi xuống thêm một mức tương đối với toàn cây, trừ trường hợp split gốc:

- Nếu split nút không phải gốc, hai nút thay thế ở cùng độ sâu với nút cũ; các cây con được phân phối lại nhưng lá vẫn ở cùng độ sâu.
- Nếu split gốc, một gốc mới được tạo và hai nút con mới nằm dưới gốc một mức; tất cả lá cũ cùng tăng độ sâu thêm 1.

Do đó các lá vẫn đồng mức.

### 10.2. Chèn top-down

Một thuật toán phổ biến là trước khi đi xuống một con, kiểm tra con đó có đầy không. Nếu đầy, split nó trước. Khi đến lá, nút hiện tại không đầy và có thể chèn khóa vào đúng vị trí.

Cách này giúp tránh phải xử lý một nút con đã vượt max occupancy sau khi chèn.

## 11. Borrow và merge: khôi phục giới hạn tối thiểu khi xóa

Xóa có thể làm nút không phải gốc giảm xuống dưới t-1 khóa. Đây là **underflow**.

Có hai cách sửa thường gặp:

### 11.1. Borrow / redistribution

Nếu một nút anh em kề bên có nhiều hơn t-1 khóa, có thể mượn một khóa qua cha:

- Khóa phân cách từ cha đi xuống nút thiếu.
- Một khóa phù hợp từ anh em đi lên thay vị trí khóa phân cách.
- Nếu là nút trong, một con tương ứng cũng chuyển từ anh em sang nút thiếu.

Ví dụ minh họa mượn từ anh em phải:

~~~text
Trước:
          [20]
         /    \
       [5]   [30 | 40]

Sau:
          [30]
         /    \
     [5 | 20] [40]
~~~

Nút trái nhận 20 từ cha; 30 từ anh em phải lên cha. Thứ tự khóa và occupancy được bảo toàn.

### 11.2. Merge

Nếu cả hai anh em đều ở mức tối thiểu, không thể mượn. Ta gộp:

- Nút hiện tại.
- Một khóa phân cách từ cha.
- Nút anh em.

Với t=2, hai nút tối thiểu mỗi nút có 1 khóa; cộng khóa cha thành 3 khóa, đúng max 2t-1 = 3.

~~~text
Trước:
          [20]
         /    \
       [10]   [30]

Sau:
             [10 | 20 | 30]
~~~

Cha mất một khóa và một con. Nếu cha là gốc và trở thành rỗng, gốc có thể bị loại bỏ và nút gộp trở thành gốc mới; chiều cao giảm một.

### 11.3. Vì sao borrow/merge giữ điều kiện lá cùng độ sâu?

Borrow chỉ chuyển khóa và con giữa các nút cùng tầng. Merge gộp hai nút anh em ở cùng tầng và giữ các cây con của chúng ở cùng độ sâu. Nếu gốc bị rút gọn, tất cả lá giảm độ sâu đồng loạt một mức. Vì vậy điều kiện đồng mức của lá được bảo toàn.

## 12. Kiểm tra B-tree bằng Python

Ta có thể xác minh ba nhóm bất biến bằng một validator duyệt đệ quy. Mô hình node trong ví dụ:

~~~python
class BNode:
    def __init__(self, keys=None, children=None):
        self.keys = [] if keys is None else keys
        self.children = [] if children is None else children
~~~

Validator dưới đây dùng quy ước:

- t >= 2.
- Khóa duy nhất, tăng nghiêm ngặt.
- Cây rỗng biểu diễn bằng root = None.
- Nút trong có đúng len(keys)+1 con.
- Mọi lá có cùng độ sâu.
- Cận lower/upper được truyền từ tổ tiên để xác minh thứ tự toàn cục.

~~~python
_UNBOUNDED = object()


def validate_btree(root, t):
    if type(t) is not int or t < 2:
        raise ValueError("minimum degree t phải >= 2")

    if root is None:
        return True

    leaf_depth = None

    def visit(node, is_root, depth, lower, upper):
        nonlocal leaf_depth

        if node is None:
            return False

        keys = node.keys
        children = node.children
        key_count = len(keys)

        # 1. Giới hạn số khóa.
        if key_count > 2 * t - 1:
            return False

        if is_root:
            # Cây không rỗng: root có ít nhất một khóa.
            if key_count < 1:
                return False
        elif key_count < t - 1:
            return False

        # 2. Khóa trong node phải tăng nghiêm ngặt.
        for i in range(1, key_count):
            if not (keys[i - 1] < keys[i]):
                return False

        # 3. Mọi khóa phải nằm trong cận từ tổ tiên.
        for key in keys:
            if lower is not _UNBOUNDED and not (lower < key):
                return False
            if upper is not _UNBOUNDED and not (key < upper):
                return False

        # 4. Lá có 0 con; tất cả lá phải cùng depth.
        if len(children) == 0:
            if leaf_depth is None:
                leaf_depth = depth
            elif leaf_depth != depth:
                return False
            return True

        # 5. Nút trong k khóa phải có đúng k+1 con.
        if len(children) != key_count + 1:
            return False

        # Root trong có ít nhất 2 con; non-root có ít nhất t con.
        if is_root:
            if len(children) < 2:
                return False
        elif len(children) < t:
            return False

        # 6. Kiểm tra từng cây con trong khoảng tương ứng.
        for i, child in enumerate(children):
            child_lower = lower if i == 0 else keys[i - 1]
            child_upper = upper if i == key_count else keys[i]

            if not visit(
                child,
                False,
                depth + 1,
                child_lower,
                child_upper,
            ):
                return False

        return True

    return visit(root, True, 0, _UNBOUNDED, _UNBOUNDED)
~~~

### 12.1. Ví dụ cây hợp lệ

~~~python
root = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[25, 30]),
        BNode(keys=[50, 60, 70]),
    ],
)

assert validate_btree(root, t=2)
~~~

### 12.2. Ví dụ sai số con

~~~python
bad_arity = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[50, 60]),
    ],
)

assert not validate_btree(bad_arity, t=2)
~~~

Nút gốc có 2 khóa nhưng chỉ có 2 con, trong khi cần đúng 3 con.

### 12.3. Ví dụ sai khoảng khóa

~~~python
bad_range = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[25, 50]),
        BNode(keys=[60, 70]),
    ],
)

assert not validate_btree(bad_range, t=2)
~~~

Khóa 50 nằm trong cây con giữa (20, 40), nên sai dù occupancy và số con đúng.

### 12.4. Ví dụ sai độ sâu lá

~~~python
bad_depth = BNode(
    keys=[20],
    children=[
        BNode(
            keys=[10],
            children=[
                BNode(keys=[5]),
                BNode(keys=[15]),
            ],
        ),
        BNode(keys=[30]),
    ],
)

assert not validate_btree(bad_depth, t=2)
~~~

Các lá 5 và 15 sâu hơn lá 30 một mức.

### 12.5. Độ phức tạp validator

Gọi N là số nút và n là tổng số khóa:

- Mỗi nút được thăm một lần.
- Mỗi khóa được kiểm tra trong node và với cận tổ tiên.
- Tổng thời gian O(N+n), thường viết O(n) vì số nút không vượt số khóa cộng số tầng.
- Stack đệ quy O(h), với B-tree hợp lệ h = O(log_t n).

Validator này giả định key có comparator ổn định và không có khóa trùng. Nếu dùng comparator tùy chỉnh hoặc cho phép trùng, cần thay điều kiện cận và thứ tự tương ứng. Validator cũng không kiểm tra parent pointer vì mô hình node không lưu trường đó.

## 13. Phân tích độ phức tạp tìm kiếm, chèn và xóa

Với minimum degree t, mỗi nút có tối đa 2t con. Chiều cao:

\[
h=O(\log_t n).
\]

Các thao tác cơ bản:

| Thao tác | Số tầng / I/O | Ghi chú |
| --- | --- | --- |
| Tìm kiếm | O(log_t n) | Đọc tối đa một nút mỗi tầng |
| Chèn | O(log_t n) node traversal | Có thể split trên đường đi |
| Xóa | O(log_t n) node traversal | Có thể borrow/merge trên đường đi |
| Duyệt toàn cây | O(n) | Mỗi khóa/nút được thăm |
| Tìm min/max | O(log_t n) | Đi theo con trái/phải ngoài cùng |

Nếu dùng tìm kiếm nhị phân trong mảng khóa của mỗi node, số so sánh trong node là O(log t). Với O(log_t n) tầng, số so sánh khóa xấp xỉ O(log_t n · log t) = O(log n), còn số lần truy cập node/page là O(log_t n).

Trong cơ sở dữ liệu, t thường được chọn theo kích thước page và kích thước khóa/con trỏ để một node vừa một page hoặc block. Mục tiêu chính là giảm số page I/O.

## 14. B-tree, 2-3 tree và 2-3-4 tree

Các cây này là những trường hợp hoặc cách diễn giải liên quan của B-tree:

- **2-3 tree:** nút trong có 2 hoặc 3 con, tương ứng 1 hoặc 2 khóa; các lá cùng độ sâu.
- **2-3-4 tree:** nút trong có 2, 3 hoặc 4 con, tương ứng 1, 2 hoặc 3 khóa; tương ứng B-tree minimum degree t=2.
- **B-tree tổng quát:** t có thể lớn hơn 2, fanout lớn để phù hợp page/block.

Với 2-3 tree, nút không phải gốc có ít nhất 1 khóa và nhiều nhất 2 khóa. Với 2-3-4 tree, nút không phải gốc có 1..3 khóa. Các quy tắc gốc và độ sâu lá vẫn phải được áp dụng theo định nghĩa cụ thể.

Đừng nhầm **B-tree order m** với minimum degree t. Nếu tài liệu dùng m là số con tối đa, một quy ước phổ biến cho nút không phải gốc là ít nhất ceil(m/2) con và tối đa m con; số khóa tương ứng là số con trừ một. Nhưng hãy đọc định nghĩa của giáo trình/API trước khi dùng công thức.

## 15. Những lỗi thường gặp

1. **Quên ngoại lệ của gốc.** Gốc không phải tuân min t-1 khóa như node khác.
2. **Nhầm số khóa với số con.** Nút trong k khóa phải có k+1 con.
3. **Cho nút lá có con.** Lá có 0 con; node trong mới có k+1 con.
4. **Chỉ kiểm tra occupancy.** Khóa con vẫn có thể nằm sai khoảng.
5. **Chỉ kiểm tra số con.** Các lá vẫn có thể ở nhiều độ sâu.
6. **Cho rằng mọi multiway search tree đều cân bằng.** Điều kiện cùng độ sâu lá thuộc B-tree hoặc cấu trúc cân bằng cụ thể.
7. **Dùng sai quy ước order.** Có tài liệu dùng order là max children, tài liệu khác dùng max keys; minimum degree t tránh nhập nhằng.
8. **Không tách root exception trong validator.** Cây hợp lệ có thể có root ít khóa hơn các node khác.
9. **Split mà quên đẩy median lên cha.** Mất ranh giới phân chia giữa hai node mới.
10. **Split nút trong mà quên chia con.** Nút mới không còn k+1 con.
11. **Borrow chỉ chuyển khóa mà quên chuyển con tương ứng.** Cây con có thể sai khoảng hoặc mất kết nối.
12. **Merge nhưng không xóa separator ở cha.** Parent có số khóa/số con không còn hợp lệ.
13. **Xóa root rỗng mà không hạ root xuống child duy nhất.** Có thể giữ một tầng thừa hoặc biểu diễn sai cây rỗng.
14. **Nhầm B-tree với B+ tree.** Vị trí lưu record và cấu trúc lá có thể khác.
15. **Đếm chiều cao theo số nút ở chỗ khác theo số cạnh.** Công thức chênh một mức nếu đổi quy ước.

## 16. Ứng dụng và cách đọc một node thực tế

Trong một chỉ mục cơ sở dữ liệu, một node B-tree có thể chứa:

- Một mảng khóa phân cách.
- Một mảng con trỏ tới page con nếu là node trong.
- Con trỏ tới record hoặc record identifier nếu là node lá hoặc biến thể cho phép.
- Header gồm số khóa đang dùng, cờ leaf/internal, thông tin page.

Ví dụ node có 3 khóa sẽ có 4 khoảng con. Khi tìm khóa 55 trong node [20, 40, 70], ta so sánh để chọn khoảng (40,70), rồi đọc child tương ứng. Nếu khóa không nằm ở node hiện tại, tiếp tục xuống con. Mỗi tầng làm giảm miền tìm kiếm.

Một node vật lý có thể có chỗ trống do chưa đầy. Số khóa đang dùng mới là occupancy logic; capacity của page là giới hạn vật lý. Validator kiểm tra số khóa đang dùng so với t, không kiểm tra byte layout nếu chưa biết schema page.

### 16.1. Tại sao lá đồng độ sâu quan trọng cho truy vấn?

Nếu tất cả lá cùng độ sâu, tìm kiếm thành công hoặc thất bại đều đi qua số tầng tương đương. Điều này giúp latency truy cập page ổn định hơn và dễ ước lượng hơn.

Nếu lá ở độ sâu khác nhau, một số truy vấn có thể kết thúc sớm còn số khác đi sâu hơn. Cấu trúc có thể vẫn là multiway search tree, nhưng không còn bảo đảm cân bằng của B-tree chuẩn.

## 17. Bài tập tự luyện và gợi ý

**Bài 1.** Với B-tree minimum degree t=2, số khóa tối thiểu và tối đa trong một node không phải gốc là bao nhiêu?

*Gợi ý:* Tối thiểu t-1=1; tối đa 2t-1=3.

**Bài 2.** Một node trong có 4 khóa. Nó phải có bao nhiêu con?

*Gợi ý:* k+1 = 5 con.

**Bài 3.** Với t=3, một node không phải gốc có 2 khóa và 3 con. Có hợp lệ về occupancy/arity không?

*Gợi ý:* Có thể hợp lệ: min keys=2, min children=3; cần kiểm tra thêm max, thứ tự và leaf depth.

**Bài 4.** Gốc là lá và chỉ có một khóa. Với t=4, có hợp lệ không?

*Gợi ý:* Có. Root leaf được phép có 1..7 khóa; mọi lá (chỉ có root) cùng độ sâu 0.

**Bài 5.** Một node có 3 khóa nhưng 3 con. Vi phạm bất biến nào?

*Gợi ý:* Nút trong phải có 4 con. Nếu là lá thì phải có 0 con, không phải 3.

**Bài 6.** Một B-tree có tất cả node occupancy đúng nhưng có một lá sâu hơn các lá khác. Kết luận gì?

*Gợi ý:* Không phải B-tree hợp lệ vì vi phạm equal leaf depth.

**Bài 7.** Vì sao B-tree minimum degree t có chiều cao O(log_t n)?

*Gợi ý:* Gốc có ít nhất 2 con nếu là internal; các node trong khác gốc có ít nhất t con; từ đó số node tối thiểu tăng theo cấp số nhân theo độ sâu.

**Bài 8.** Khi split một node đầy 2t-1 khóa, có bao nhiêu khóa ở mỗi node mới và khóa nào được đẩy lên cha?

*Gợi ý:* Khóa median được đẩy lên; hai node mới mỗi bên có t-1 khóa.

**Bài 9.** Khi xóa, nếu node thiếu khóa và sibling chỉ có t-1 khóa, tại sao không thể borrow?

*Gợi ý:* Sibling đang ở mức occupancy tối thiểu; lấy thêm một khóa sẽ làm nó underflow. Cần merge với separator từ parent.

**Bài 10.** Một cây nhiều nhánh có node k khóa, k+1 con nhưng các lá ở độ sâu khác nhau. Nó có phải B-tree không?

*Gợi ý:* Không. Nó có thể là multiway search tree nhưng thiếu bất biến cân bằng của B-tree.

## 18. Ghi nhớ trọng tâm

- B-tree là cây tìm kiếm nhiều nhánh cân bằng; bài dùng quy ước **minimum degree t >= 2**.
- Mỗi node có tối đa **2t-1 khóa**; node không phải gốc có tối thiểu **t-1 khóa**.
- Node trong có k khóa thì có đúng **k+1 con**; lá có 0 con.
- Gốc có ngoại lệ occupancy: cây không rỗng có root ít nhất 1 khóa; root internal có ít nhất 2 con.
- Các khóa trong node tăng nghiêm ngặt; mỗi cây con nằm trong khoảng giữa hai khóa phân cách tương ứng.
- **Mọi lá có cùng độ sâu**, đây là bất biến cân bằng quan trọng để chiều cao O(log_t n).
- Split sửa overflow khi chèn; borrow/merge sửa underflow khi xóa; các thao tác phải giữ đồng thời occupancy, arity/order và equal leaf depth.
- B-tree khác một multiway search tree bất kỳ; B+ tree có quy tắc lưu record và tổ chức lá riêng.
- Khi phân tích hiệu năng, tách số lần truy cập page O(log_t n) khỏi chi phí so sánh trong node.
- Validator cần kiểm tra tất cả nhóm bất biến, không chỉ số khóa hoặc số con.

Khi đọc hoặc thiết kế một B-tree, hãy kiểm tra theo ba câu hỏi: **mỗi nút có đủ và không quá nhiều khóa không; số con có đúng bằng số khóa cộng một không; tất cả lá có cùng độ sâu không?** Sau đó xác minh thêm thứ tự khóa và khoảng của từng cây con. Ba nhóm bất biến này là nền tảng để hiểu vì sao B-tree có thể duy trì tìm kiếm hiệu quả ngay cả khi dữ liệu rất lớn.
