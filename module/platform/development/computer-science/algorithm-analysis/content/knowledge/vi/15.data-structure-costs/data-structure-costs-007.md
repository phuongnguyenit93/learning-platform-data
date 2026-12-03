# Cây cân bằng và số lần cập nhật thông tin phụ

Cây tìm kiếm nhị phân lưu dữ liệu theo thứ tự để hỗ trợ tìm kiếm, chèn và xóa. Nếu cây bị lệch, chiều cao có thể tăng đến `Θ(n)`, khiến các thao tác vốn nhanh trở nên tuyến tính. Cây cân bằng giữ chiều cao ở mức `O(log n)` bằng cách cập nhật thông tin cân bằng và thực hiện các phép quay khi cần.

Ngoài thông tin cân bằng, một nút còn có thể lưu **thông tin phụ** (augmentation) như số nút trong cây con, tổng khóa, giá trị lớn nhất hoặc độ dài đoạn. Các trường này giúp hỗ trợ truy vấn thứ hạng, thống kê và truy vấn khoảng. Nhưng mỗi lần chèn, xóa hoặc quay cây, thuật toán phải cập nhật chúng để bảo toàn tính đúng đắn.

Chi phí cập nhật thường được xác định bởi hai yếu tố: số nút bị ảnh hưởng trên đường từ vị trí thay đổi lên gốc, và số thao tác cần để tính lại metadata tại mỗi nút. Với cây có chiều cao `O(log n)` và mỗi lần tính lại tốn `O(1)`, cập nhật một trường phụ thường tốn `O(log n)`. Phép quay chỉ thay đổi một số liên kết cục bộ, nên metadata của các nút quay có thể được tính lại trong `O(1)` mỗi phép quay.

## 1. Vì sao cây tìm kiếm cần cân bằng?

Trong cây tìm kiếm nhị phân (BST), mọi khóa ở cây con trái nhỏ hơn khóa tại nút, còn mọi khóa ở cây con phải lớn hơn khóa tại nút. Tìm kiếm, chèn và xóa đi theo một đường từ gốc xuống một nút hoặc vị trí lá.

Nếu cây cân bằng, chiều cao `h` là `O(log n)`, nên các thao tác đi theo một đường có chi phí `O(log n)`. Nếu chèn các khóa theo thứ tự tăng dần vào BST không cân bằng, cây có thể trở thành một danh sách liên kết với chiều cao `Θ(n)`.

Các cây tự cân bằng như AVL và Red-Black duy trì điều kiện cấu trúc để chiều cao luôn `O(log n)`. Chúng làm điều này bằng cách cập nhật metadata cân bằng và thực hiện các phép quay cục bộ sau khi chèn hoặc xóa.

## 2. Hai nhóm thông tin phụ trong nút

Thông tin phụ trong cây cân bằng có thể chia thành hai nhóm.

### Metadata dùng để duy trì cân bằng

Metadata cân bằng giúp quyết định cây có cần quay hay không. Ví dụ:

- **AVL:** lưu chiều cao hoặc hệ số cân bằng của nút.
- **Red-Black:** lưu màu đỏ/đen và áp dụng các quy tắc màu cùng cấu trúc đường đi.

Các giá trị này phục vụ trực tiếp cho điều kiện cân bằng. Chúng có thể thay đổi khi một cây con tăng hoặc giảm chiều cao, hoặc khi thuật toán sửa màu và quay cây.

### Metadata mở rộng phục vụ truy vấn

Một cây có thể lưu thêm thông tin được tính từ nút và hai cây con. Một dạng tổng quát là:

\[
M(v)=F\bigl(key(v),M(left(v)),M(right(v))\bigr).
\]

Ví dụ:

- Kích thước cây con: `size(v)=1+size(left)+size(right)`.
- Tổng khóa trong cây con: `sum(v)=key(v)+sum(left)+sum(right)`.
- Giá trị lớn nhất: `max(v)=max(key(v),max(left),max(right))`.
- Điểm kết thúc lớn nhất trong cây con của cây khoảng: `maxEnd(v)=max(end(v),maxEnd(left),maxEnd(right))`.

Nếu `F` có thể tính trong `O(1)` từ metadata của nút và hai con, một lần cập nhật tại một nút tốn `O(1)`. Nếu trường phụ phải quét toàn bộ cây con hoặc ghép một cấu trúc lớn, chi phí có thể cao hơn và cần được phân tích riêng.

## 3. Cập nhật metadata dọc đường đi

Giả sử chèn một khóa mới vào BST. Thuật toán đi từ gốc đến vị trí lá thích hợp. Sau khi tạo nút mới, các nút tổ tiên có thể cần cập nhật metadata vì cây con của chúng đã thay đổi.

Với cây cân bằng, chiều cao đường đi là `h=O(log n)`. Nếu mỗi nút cần tính lại `q` trường metadata, mỗi trường mất `O(1)`, tổng công việc là:

\[
O(qh)=O(q\log n).
\]

Nếu `q` là hằng số, chi phí là `O(log n)`. Cận này áp dụng cho cả thông tin cân bằng lẫn các trường mở rộng được cập nhật trên đường đi.

Một thủ tục tổng quát có thể viết:

```text
recompute(v):
    v.size = 1 + size(v.left) + size(v.right)
    v.sum  = v.key + sum(v.left) + sum(v.right)
    v.max  = max(v.key, max(v.left), max(v.right))
    v.height = 1 + max(height(v.left), height(v.right))
```

Các giá trị của cây con rỗng được quy ước trước, chẳng hạn `size(null)=0`, `sum(null)=0`, `height(null)=0` và `max(null)=-∞` nếu miền giá trị cho phép quy ước này.

Sau một thao tác, thuật toán có thể đi ngược từ nút thay đổi lên gốc và gọi `recompute` tại từng nút. Khi metadata của một nút không đổi, một số triển khai có thể dừng lan truyền đối với trường đó. Tuy nhiên, việc dừng phải dựa trên tính chất cụ thể của metadata; không thể mặc định mọi trường đều ngừng thay đổi cùng lúc.

## 4. Chi phí theo đường đi và chi phí do phép quay

Chèn hoặc xóa thường có hai phần công việc:

1. **Đi theo đường tìm kiếm:** tìm vị trí thay đổi và cập nhật metadata tại các tổ tiên.
2. **Khôi phục cân bằng:** đổi liên kết con bằng một hoặc nhiều phép quay, đồng thời cập nhật metadata của các nút bị ảnh hưởng.

Nếu đường đi có `O(log n)` nút và số trường cần cập nhật là hằng số, phần cập nhật dọc đường đi tốn `O(log n)`. Một phép quay chỉ thay đổi liên kết của một số nút cố định, nên có thể tính lại metadata tại các nút đó trong `O(1)` nếu công thức metadata có chi phí hằng số.

Với `r` phép quay, riêng việc tính lại metadata do quay tốn `O(r)`. Tổng chi phí vẫn thường là `O(log n)` khi `r=O(log n)` hoặc nhỏ hơn. Nhưng cần phân biệt số phép quay với số nút phải cập nhật trên đường đi: một thao tác có thể chỉ cần ít phép quay mà vẫn phải cập nhật metadata ở `Θ(log n)` tổ tiên.

## 5. Cập nhật sau một phép quay phải theo đúng thứ tự

Xét phép quay phải quanh nút `y`, trong đó `x=y.left` trở thành gốc của cây con sau quay. Cây con `β=x.right` được chuyển thành con trái của `y`:

```text
        y                 x
       / \               / \
      x   C     ->      A   y
     / \                   / \
    A   β                 β   C
```

Sau phép quay, metadata của `y` phụ thuộc vào `β` và `C`; metadata của `x` lại phụ thuộc vào `A` và `y`. Vì vậy, phải cập nhật nút `y` trước, rồi mới cập nhật `x`:

```text
rotateRight(y):
    x = y.left
    beta = x.right

    x.right = y
    y.left = beta

    recompute(y)   // nút cũ trở thành con
    recompute(x)   // gốc mới dùng metadata vừa cập nhật của y
    return x
```

Nếu tính `x` trước `y`, giá trị `x.size`, `x.sum` hoặc `x.height` có thể dùng metadata cũ của `y` và trở nên sai. Phép quay trái có thứ tự đối xứng: cập nhật nút cũ trở thành con trước, sau đó cập nhật gốc mới.

Với một phép quay, số nút có cấu trúc con trực tiếp thay đổi là hằng số. Vì vậy, nếu `recompute` có chi phí `O(1)`, việc sửa metadata cục bộ cũng có chi phí `O(1)`.

## 6. Ví dụ: lưu kích thước cây con để tìm phần tử thứ k

Giả sử mỗi nút lưu:

\[
size(v)=1+size(v.left)+size(v.right).
\]

Ta có thể tìm phần tử đứng ở vị trí `k` trong thứ tự tăng dần mà không cần duyệt toàn bộ cây:

```text
select(v, k):
    leftSize = size(v.left)

    if k == leftSize + 1:
        return v
    if k <= leftSize:
        return select(v.left, k)
    return select(v.right, k - leftSize - 1)
```

Mỗi bước loại bỏ một cây con và đi xuống một nhánh. Vì chiều cao là `O(log n)`, truy vấn `select` tốn `O(log n)`.

Khi chèn một nút mới, kích thước cây con tăng một ở mọi tổ tiên trên đường từ vị trí chèn đến gốc. Có `O(log n)` tổ tiên, nên số lần cập nhật `size` là `O(log n)`. Khi xóa, các kích thước tương ứng giảm một và có cùng cận.

Metadata `size` vì thế đổi một chi phí cập nhật `O(log n)` lấy khả năng trả lời truy vấn thứ hạng trong `O(log n)`, thay vì phải duyệt `Θ(n)` nút.

## 7. Ví dụ: lưu tổng khóa trong mỗi cây con

Một nút có thể lưu tổng các khóa trong cây con:

\[
sum(v)=key(v)+sum(v.left)+sum(v.right).
\]

Sau khi chèn khóa `x`, tổng của mỗi tổ tiên trên đường đi tăng thêm `x`. Ta có thể cập nhật bằng cách tính lại từ hai con hoặc cộng trực tiếp nếu biết chính xác phần thay đổi. Cả hai cách đều cần `O(1)` cho mỗi nút, nên cập nhật dọc đường đi tốn `O(log n)`.

Thông tin tổng hỗ trợ truy vấn tổng tiền tố hoặc tổng khóa trong một đoạn. Khi đi theo cây, thuật toán có thể cộng toàn bộ tổng của những cây con nằm trọn trong miền truy vấn, thay vì duyệt từng khóa.

Nếu khóa là số nguyên độ dài tùy ý, phép cộng không còn mặc nhiên `O(1)` theo mô hình bit. Khi đó, chi phí `recompute` phụ thuộc số bit của các tổng được lưu; phân tích `O(log n)` lần cập nhật vẫn đúng về số nút, nhưng thời gian bit cần nhân với chi phí số học tương ứng.

## 8. Cây khoảng và metadata maxEnd

Một cây khoảng (interval tree) có thể lưu trong mỗi nút:

\[
maxEnd(v)=\max\{end(u):u\text{ thuộc cây con gốc }v\}.
\]

Ta tính lại bằng:

\[
maxEnd(v)=\max\bigl(end(v),maxEnd(v.left),maxEnd(v.right)\bigr).
\]

Khi thêm hoặc xóa một khoảng, giá trị `maxEnd` có thể thay đổi ở các tổ tiên. Mỗi lần tính lại chỉ cần so sánh ba giá trị, nên cập nhật trên đường đi có chi phí `O(log n)` trong cây cân bằng.

Metadata này hỗ trợ loại bỏ nhanh các cây con không thể chứa khoảng giao với truy vấn. Ví dụ, nếu `maxEnd` của một cây con nhỏ hơn điểm bắt đầu truy vấn, mọi khoảng trong cây con đều kết thúc trước truy vấn và có thể bỏ qua.

Đây là ví dụ của augmentation: cấu trúc cân bằng đảm bảo đường đi ngắn, còn metadata bổ sung giúp truy vấn khai thác thông tin tổng hợp của từng cây con.

## 9. AVL: cập nhật chiều cao và hệ số cân bằng

Cây AVL yêu cầu chênh lệch chiều cao giữa hai cây con của mỗi nút không vượt quá `1`. Một nút thường lưu chiều cao:

\[
height(v)=1+\max(height(v.left),height(v.right)).
\]

Hệ số cân bằng có thể định nghĩa:

\[
bf(v)=height(v.left)-height(v.right).
\]

Sau khi chèn hoặc xóa, thuật toán đi ngược đường tìm kiếm để cập nhật chiều cao và kiểm tra `bf`. Nếu một nút mất cân bằng, thực hiện quay đơn hoặc quay kép để khôi phục điều kiện AVL.

### Chèn vào AVL

Trong thuật toán AVL chuẩn, sau một lần chèn, điểm mất cân bằng đầu tiên trên đường đi từ nút mới lên gốc được sửa bằng một phép quay đơn hoặc kép. Một phép quay kép gồm hai phép quay đơn, nên số phép quay nguyên thủy tối đa cho một lần chèn là hai.

Sau khi cân bằng lại điểm đó, chiều cao của cây con được sửa trở về chiều cao trước khi chèn. Vì vậy, việc lan truyền cập nhật **chiều cao do cân bằng** có thể dừng ở phía trên điểm này. Tuy nhiên, các trường augmentation như `size` hoặc `sum` vẫn có thể thay đổi ở mọi tổ tiên đến gốc; không được dừng cập nhật chúng chỉ vì chiều cao đã ổn định.

### Xóa khỏi AVL

Sau khi xóa, chiều cao cây con có thể tiếp tục giảm qua nhiều tổ tiên. Nhiều nút trên đường đi có thể lần lượt mất cân bằng và cần quay. Do đó, xóa AVL có thể cần `O(log n)` phép quay trong trường hợp xấu nhất, nhưng vẫn chỉ xử lý `O(log n)` nút trên đường đi.

Với số trường metadata cố định và mỗi lần tính lại `O(1)`, cả chèn và xóa AVL đều có thời gian `O(log n)`. Số phép quay của chèn và xóa khác nhau, nhưng cận tổng vẫn bị chi phối bởi chiều cao cây.

## 10. Red-Black Tree: cập nhật màu và metadata mở rộng

Cây Red-Black gán màu đỏ hoặc đen cho mỗi nút và duy trì các quy tắc để chiều cao là `O(log n)`. Sau chèn hoặc xóa, thuật toán sửa vi phạm bằng đổi màu và quay cây.

Trong các thuật toán Red-Black chuẩn thường dùng:

- Chèn cần tối đa hai phép quay.
- Xóa cần tối đa ba phép quay.
- Quá trình đổi màu có thể lan truyền qua `O(log n)` mức.

Các con số phép quay này là giới hạn của thuật toán Red-Black chuẩn; biến thể hoặc cách cài đặt khác có thể trình bày quy trình sửa khác nhau.

Nếu cây lưu thêm `size`, `sum` hoặc `maxEnd`, các trường này phải được cập nhật khi đường đi hoặc cấu trúc cây thay đổi. Số phép quay bị chặn bởi hằng số giúp phần cập nhật cục bộ do quay là `O(1)`, nhưng cập nhật augmentation dọc đường tìm kiếm vẫn có thể cần `O(log n)` lần.

Đổi màu không làm thay đổi `size`, `sum` hoặc `maxEnd` nếu các trường này chỉ phụ thuộc khóa và cây con. Nếu metadata được định nghĩa có phụ thuộc màu, mỗi lần đổi màu cũng có thể yêu cầu tính lại trường đó.

## 11. Số lần cập nhật không đồng nghĩa với số trường thay đổi

Khi đếm chi phí, cần phân biệt:

- **Số nút được thăm:** số nút thuật toán đi qua trên đường tìm kiếm hoặc sửa cân bằng.
- **Số lần gọi recompute:** số lần tính lại metadata tại một nút.
- **Số trường được tính:** một lần `recompute` có thể tính lại nhiều trường.
- **Số giá trị thực sự thay đổi:** có trường được tính lại nhưng kết quả vẫn bằng giá trị cũ.
- **Số phép quay:** số lần thay đổi cấu trúc cục bộ.

Ví dụ, một thao tác chèn có thể đi qua `h` tổ tiên, gọi `recompute` tại mỗi nút và tính ba trường `size`, `sum`, `height`. Số lần gọi là `O(h)`, số phép tính trường là `O(3h)`, nhưng cả hai đều là `O(log n)` khi `h=O(log n)`.

Nếu chỉ đếm số phép quay mà bỏ qua các lần cập nhật metadata trên đường đi, ta có thể đánh giá thấp chi phí cập nhật thực tế.

## 12. Metadata có thể dừng lan truyền khi nào?

Một số trường có tính chất cho phép dừng cập nhật sớm:

- Với chiều cao AVL sau chèn, khi chiều cao cây con không còn thay đổi, các tổ tiên phía trên không cần cập nhật chiều cao vì lý do đó.
- Với `size`, chèn hoặc xóa làm thay đổi kích thước của mọi cây con chứa vị trí thay đổi, nên thay đổi thường lan đến gốc.
- Với `sum`, thay đổi một khóa thường ảnh hưởng tổng của mọi tổ tiên, trừ khi thay đổi ròng bằng `0`.
- Với `max`, nếu giá trị cực đại của cây con không đổi sau cập nhật, các tổ tiên có thể không cần thay đổi trường `max`.

Việc dừng sớm đòi hỏi thuật toán có thể xác định chắc chắn rằng giá trị tổng hợp không thay đổi. Nếu không, cách an toàn là cập nhật đến gốc. Khi phân tích độ phức tạp xấu nhất, thường dùng `O(log n)` lần cập nhật cho một đường đi trong cây cân bằng.

## 13. Khi metadata không thể tính trong O(1)

Kết luận `O(log n)` lần cập nhật chỉ dẫn đến thời gian `O(log n)` khi mỗi lần tính lại metadata có chi phí `O(1)`. Nếu trường phụ chứa cấu trúc lớn, chi phí có thể cao hơn.

Ví dụ:

- Lưu một danh sách đã sắp xếp đầy đủ cho từng cây con có thể cần ghép hoặc sao chép `Θ(size(v))` phần tử tại nút `v`.
- Lưu một chuỗi biểu diễn kết quả của cả cây con có thể khiến phép nối tạo bản sao tuyến tính theo độ dài chuỗi.
- Lưu một số nguyên lớn có thể làm phép cộng tốn thời gian tỷ lệ với số bit.
- Lưu một tập hợp lớn ở mỗi nút có thể khiến hợp nhất hai tập tốn thời gian phụ thuộc kích thước tập.

Khi đó, tổng thời gian cập nhật là:

\[
T_{update}=\sum_{v\in P}C_{recompute}(v)+C_{rotations},
\]

trong đó `P` là tập nút trên đường đi và `C_recompute(v)` là chi phí tính lại metadata tại nút `v`. Không thể rút gọn thành `O(log n)` nếu các chi phí này không bị chặn bởi hằng số.

Một thiết kế tốt thường tìm cách lưu một giá trị tổng hợp gọn, có thể tính từ hai con trong thời gian hằng số, hoặc dùng cấu trúc dữ liệu phụ có phép hợp nhất hiệu quả.

## 14. Tổng chi phí của thao tác cập nhật

Với cây cân bằng có chiều cao `h=O(log n)`, giả sử:

- Đường tìm kiếm thăm `O(h)` nút.
- Có `q` trường metadata, với `q` là hằng số.
- Mỗi trường tính lại trong `O(1)`.
- Mỗi phép quay cần cập nhật một số nút hằng số.
- Số phép quay là `O(h)` trong trường hợp tổng quát.

Khi đó:

\[
T_{update}(n)=O(hq+h)=O(\log n).
\]

Nếu dùng Red-Black chuẩn, số phép quay bị chặn bởi hằng số, nhưng đường đi và đổi màu vẫn có thể dài `O(log n)`. Nếu dùng AVL, chèn có số phép quay hằng số còn xóa có thể có `O(log n)` phép quay. Trong cả hai trường hợp, với augmentation chi phí hằng số, tổng thời gian cập nhật vẫn là `O(log n)`.

Chi phí bộ nhớ cho `q` trường có kích thước cố định ở mỗi nút là `O(qn)=O(n)`. Nếu metadata có kích thước biến đổi, phải cộng tổng kích thước biểu diễn của tất cả các nút.

## 15. Ví dụ tổng hợp: cây cân bằng lưu size và sum

Giả sử mỗi nút lưu `key`, `left`, `right`, `height`, `size` và `sum`.

```text
recompute(v):
    v.height = 1 + max(height(v.left), height(v.right))
    v.size = 1 + size(v.left) + size(v.right)
    v.sum = v.key + sum(v.left) + sum(v.right)

insert(v, key):
    if v is null:
        return new node(key)

    if key < v.key:
        v.left = insert(v.left, key)
    else:
        v.right = insert(v.right, key)

    recompute(v)
    return rebalanceAVL(v)  // rotation also recomputes affected nodes
```

Trong cây AVL, đường tìm kiếm có `O(log n)` nút. Mỗi nút trên đường đi được tính lại một số trường cố định; mỗi phép quay tính lại metadata của một số nút cố định. Vì vậy, thao tác chèn có thời gian `O(log n)`.

Sau khi chèn, `size` hỗ trợ `select(k)` và `rank(key)`; `sum` hỗ trợ truy vấn tổng tiền tố hoặc tổng theo đoạn. Việc lưu thêm hai trường làm tăng bộ nhớ mỗi nút một lượng hằng số nhưng giữ nguyên bậc tiệm cận của thao tác cập nhật.

## 16. Quy trình phân tích số lần cập nhật metadata

Khi đánh giá một cây cân bằng có thông tin phụ, hãy làm theo các bước:

1. Xác định loại cây và bảo đảm chiều cao `h=O(log n)` theo bất biến cân bằng.
2. Liệt kê metadata cân bằng như height, balance factor hoặc color.
3. Liệt kê metadata mở rộng như size, sum, max hoặc maxEnd.
4. Viết công thức tính lại mỗi trường từ nút và các cây con.
5. Xác định chi phí tính lại tại một nút: `O(1)` hay phụ thuộc kích thước dữ liệu.
6. Đếm số nút trên đường tìm kiếm và số nút có thể bị ảnh hưởng khi quay.
7. Đếm riêng số phép quay, đổi màu và số lần gọi recompute.
8. Cập nhật nút con trước rồi mới cập nhật nút cha sau phép quay.
9. Xem trường nào có thể dừng lan truyền sớm và chứng minh điều kiện dừng.
10. Cộng chi phí trên đường đi và chi phí cục bộ để có tổng thời gian.

```mermaid
flowchart TD
    A[Chèn hoặc xóa khóa] --> B[Tìm vị trí theo đường cao O(log n)]
    B --> C[Cập nhật metadata trên đường đi]
    C --> D[Kiểm tra bất biến cân bằng]
    D --> E{Cần quay?}
    E -->|Không| H[Hoàn tất cập nhật]
    E -->|Có| F[Thực hiện quay cục bộ]
    F --> G[Cập nhật nút con trước, nút gốc mới sau]
    G --> H
    H --> I[Kiểm tra metadata và phân tích số lần cập nhật]
```

## 17. Những lỗi thường gặp

- **Chỉ đếm phép quay:** cập nhật metadata trên toàn bộ đường đi có thể chiếm `O(log n)` dù số phép quay là hằng số.
- **Coi mọi metadata là miễn phí:** mỗi lần tính lại có thể cần phép toán không hằng số hoặc duyệt dữ liệu lớn.
- **Cập nhật sai thứ tự sau quay:** nút cha mới có thể dùng giá trị cũ của nút con vừa thay đổi.
- **Dừng cập nhật mọi trường cùng lúc:** chiều cao có thể ổn định nhưng `size` hoặc `sum` vẫn thay đổi đến gốc.
- **Nhầm số lần tính lại với số giá trị thay đổi:** một trường có thể được tính lại nhưng giữ nguyên giá trị; ngược lại, phải chứng minh trước khi bỏ qua cập nhật.
- **Quên metadata của cây con sau phép quay kép:** mỗi phép quay đơn phải duy trì bất biến metadata trước khi phép quay tiếp theo sử dụng nó.
- **Khẳng định mọi cây cân bằng có cùng số phép quay:** AVL và Red-Black có quy trình sửa và giới hạn quay khác nhau.
- **Bỏ qua chi phí biểu diễn:** tổng hoặc chuỗi có kích thước biến đổi khiến `recompute` không còn `O(1)` theo mô hình bit hoặc byte.
- **Không tính bộ nhớ metadata:** mỗi nút lưu thêm trường phụ làm tăng tổng bộ nhớ, dù thường không đổi bậc khi số trường cố định.

## 18. Danh sách kiểm tra

Trước khi kết luận chi phí cập nhật của cây cân bằng, hãy tự hỏi:

- Chiều cao cây có được bảo đảm `O(log n)` không?
- Đường tìm kiếm hoặc đường sửa cân bằng đi qua bao nhiêu nút?
- Mỗi nút lưu những trường cân bằng và trường mở rộng nào?
- Có công thức tính lại metadata từ nút và hai con không?
- Một lần tính lại tốn `O(1)` hay phụ thuộc kích thước cây con?
- Số phép quay được đếm riêng với số lần cập nhật trên đường đi chưa?
- Sau quay, đã tính lại nút con trước nút gốc mới chưa?
- Trường nào có thể dừng lan truyền sớm và điều kiện dừng đã được chứng minh chưa?
- Có phân biệt quy trình cập nhật của AVL với Red-Black không?
- Bộ nhớ của metadata trên tất cả `n` nút đã được tính chưa?

Cây cân bằng giới hạn số nút cần đi qua khi chèn, xóa hoặc tìm kiếm ở mức `O(log n)`. Nếu mỗi trường phụ có thể tính lại trong `O(1)`, cập nhật metadata dọc đường đi cũng tốn `O(log n)`, còn mỗi phép quay chỉ cần sửa một số nút cố định. Phân tích chính xác phải đếm riêng đường đi, phép quay, số trường và chi phí tính lại; đó là cơ sở để đánh giá đúng lợi ích và chi phí của việc mở rộng cây tìm kiếm.
