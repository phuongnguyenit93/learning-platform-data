# So sánh AVL với đỏ–đen theo tra cứu, cập nhật và thông tin phụ

AVL và red-black tree (cây đỏ–đen) đều là **cây tìm kiếm nhị phân tự cân bằng**. Cả hai duy trì thứ tự BST và bảo đảm chiều cao O(log n), nên tìm kiếm, chèn và xóa đều có độ phức tạp O(log n) trong trường hợp xấu nhất. Khác biệt nằm ở **mức độ cân bằng, loại metadata phải duy trì và cách khôi phục bất biến sau cập nhật**.

AVL giữ cây chặt hơn: tại mỗi nút, chiều cao hai cây con chênh không quá 1. Red-black tree dùng màu đỏ/đen và bất biến black-height để cho phép hình dạng linh hoạt hơn. Vì vậy AVL thường có chiều cao nhỏ hơn và phù hợp khi tra cứu chiếm ưu thế; red-black tree thường được chọn khi cần cân bằng tốt giữa tra cứu và cập nhật. Đây là xu hướng thiết kế, không phải lời hứa rằng một loại luôn nhanh hơn trong mọi workload.

Bài thuộc chương **Cây tìm kiếm cân bằng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này so sánh AVL và cây đỏ–đen theo tra cứu, cập nhật, metadata, phép quay và khả năng bổ sung thông tin phụ như kích thước cây con để hỗ trợ rank/select.

## 1. Điểm chung: cả hai đều là BST có bảo đảm chiều cao

Trước hết, AVL và red-black tree đều phải thỏa **bất biến thứ tự BST**:

- Mọi khóa trong toàn bộ cây con trái của nút k nhỏ hơn k.
- Mọi khóa trong toàn bộ cây con phải của nút k lớn hơn k.
- Mỗi cây con cũng phải là BST theo cùng comparator và chính sách khóa trùng.

Nhờ đó, duyệt inorder cho ra khóa theo thứ tự tăng dần. Tìm một khóa có thể loại bỏ một cây con sau mỗi phép so sánh.

Khác với BST thường, hai cấu trúc này bổ sung bất biến cân bằng để ngăn cây biến thành một đường dài.

~~~text
BST thường có thể lệch:          Cây cân bằng có chiều cao thấp:

10                                  20
  \                                /  \
   20                             10   30
     \                                  \
      30                                 40
        \
         40
~~~

Hình bên phải chỉ minh họa chiều cao thấp hơn; một cây cân bằng cụ thể còn phải thỏa chính xác bất biến AVL hoặc red-black.

Với n nút:

- BST thường có thể cao n-1, nên thao tác tìm kiếm/chèn/xóa có thể O(n).
- AVL và red-black tree bảo đảm chiều cao O(log n), nên các thao tác theo một đường từ gốc xuống có O(log n).

## 2. AVL: cân bằng chiều cao tại từng nút

AVL là BST có điều kiện cân bằng cục bộ rất chặt. Đặt:

\[
height(v)=1+\max(height(v.left),height(v.right)),
\]

với quy ước cây rỗng có height = -1 và lá có height = 0.

Balance factor của nút v:

\[
BF(v)=height(v.left)-height(v.right).
\]

Bất biến AVL yêu cầu:

\[
|BF(v)|\le 1
\]

tại **mọi nút**.

Ví dụ cân bằng:

~~~text
              40
             /  \
           20    60
          / \    / \
        10  30  50  70
~~~

Mỗi nút đều có chênh lệch chiều cao hai cây con không quá 1.

Ví dụ vi phạm:

~~~text
        40
       /
      20
     /
    10
   /
  5
~~~

Tại 40, cây con trái cao hơn cây con phải quá 1; bất biến AVL bị phá vỡ. Thuật toán sẽ thực hiện một hoặc nhiều phép quay để khôi phục.

### 2.1. Metadata AVL cần lưu

Mỗi nút AVL thường lưu:

- key và value.
- left, right; có thể thêm parent.
- **height** hoặc **balance factor**.

Có thể lưu height rồi tính BF khi cần, hoặc lưu BF trực tiếp và cập nhật theo quy tắc của thuật toán. Lưu cả height lẫn BF có thể dư thừa nếu không có lý do rõ ràng; mỗi trường thêm vào đều phải được duy trì chính xác.

Sau khi thay đổi một cây con, chiều cao nút cha có thể thay đổi. Vì vậy AVL thường cập nhật metadata khi đi ngược từ vị trí chèn/xóa lên gốc.

## 3. Red-black tree: cân bằng bằng màu và black-height

Red-black tree cũng là BST, nhưng thay điều kiện chênh lệch chiều cao tại từng nút bằng các quy tắc màu.

Một định nghĩa phổ biến gồm:

1. Mỗi nút là **đỏ** hoặc **đen**.
2. Gốc là đen.
3. Các lá NIL/null sentinel được xem là đen.
4. Nút đỏ không có con đỏ (không có hai nút đỏ liên tiếp trên một đường).
5. Với mỗi nút, mọi đường từ nút đó tới các lá NIL hậu duệ có **cùng số nút đen** (*black-height*).

~~~text
                 40(B)
                /     \
             20(R)    60(R)
             /  \      /  \
          10(B) 30(B) 50(B) 70(B)
~~~

(B) là đen, (R) là đỏ. Hình minh họa một red-black tree hợp lệ theo các quy tắc trên nếu các con null ở dưới các nút lá đều được tính là NIL đen.

**Black-height** là số nút đen trên đường từ một nút tới một lá NIL, theo một quy ước đếm nhất quán. Nhiều cách cài đặt không lưu trực tiếp black-height; nó được suy ra từ màu và cấu trúc.

### 3.1. Vì sao quy tắc màu giới hạn chiều cao?

Trên một đường từ gốc tới NIL:

- Không có hai nút đỏ liên tiếp, nên số nút đỏ không thể vượt số nút đen.
- Mọi đường từ gốc tới NIL có cùng black-height.
- Do đó đường dài nhất không thể dài hơn gấp đôi đường ngắn nhất theo số nút đen.

Từ lập luận kết hợp với số nút trong cây, chiều cao red-black bị chặn bởi:

\[
h\le 2\log_2(n+1).
\]

Red-black tree vì thế không cần cân bằng chặt tại từng nút như AVL nhưng vẫn giữ chiều cao logarit.

### 3.2. Metadata red-black cần lưu

Mỗi nút thường lưu:

- key và value.
- left, right và thường có parent.
- **màu** đỏ/đen, thường có thể biểu diễn bằng một bit về mặt logic.
- Có thể thêm subtree_size, tổng, min/max hoặc metadata nghiệp vụ khác.

Một số implementation dùng sentinel NIL chung thay cho con trỏ null; một số dùng null và xem null là đen. Cách biểu diễn khác nhau nhưng phải giữ cùng ngữ nghĩa bất biến.

## 4. So sánh chiều cao và số phép so sánh khi tra cứu

AVL cân bằng chặt hơn red-black tree. Với n nút và height tính theo số cạnh, giới hạn chiều cao thường được nêu:

- AVL: xấp xỉ \(h\le 1.4405\log_2(n+2)-0.3277\).
- Red-black: cận \(h\le 2\log_2(n+1)\).

Các hằng số là cận lý thuyết, không phải số phép so sánh chính xác cho mọi lần tìm. Chúng cho thấy AVL có thể thấp hơn trong trường hợp xấu nhất.

| Tiêu chí | AVL | Red-black tree |
| --- | --- | --- |
| Quy tắc cân bằng | \(|BF(v)|\le 1\) tại mọi nút | Màu và black-height |
| Chiều cao worst-case | Cận chặt hơn, khoảng 1.44 log₂ n | Cận khoảng 2 log₂ n |
| Số phép so sánh khi tìm | O(log n), thường ít hơn khi cây gần cận | O(log n), có thể đi sâu hơn |
| Inorder | Khóa tăng dần | Khóa tăng dần |
| Bảo đảm cân bằng | Chặt ở từng nút | Linh hoạt hơn, không yêu cầu chênh chiều cao ≤ 1 |

### 4.1. Khi workload chủ yếu là tra cứu

Nếu hệ thống:

- Có rất nhiều find/get.
- Ít insert/delete.
- Cần số bước tìm kiếm worst-case nhỏ.
- Chấp nhận chi phí cập nhật và metadata AVL.

thì AVL là lựa chọn đáng cân nhắc. Chiều cao thấp hơn thường giảm số nút phải đi qua khi tìm.

Tuy vậy, tốc độ thực tế còn phụ thuộc cache locality, bố trí node, comparator, cấp phát bộ nhớ và implementation. Cận chiều cao không đủ để kết luận AVL luôn nhanh hơn red-black trong benchmark.

### 4.2. Khi workload có nhiều cập nhật

Nếu insert/delete diễn ra thường xuyên, red-black tree thường là lựa chọn cân bằng tốt vì quy tắc ít chặt hơn và thuật toán cập nhật có thể dùng đổi màu cùng một số lượng phép quay nhỏ. Nhưng AVL cũng vẫn có O(log n) cập nhật; không nên gọi red-black là O(1) hay kết luận nó luôn nhanh hơn.

## 5. So sánh chèn: AVL quay và red-black đổi màu

Cả hai bắt đầu bằng cách chèn nút mới như BST thông thường: đi theo comparator tới vị trí rỗng. Sau đó chúng sửa bất biến cân bằng.

### 5.1. AVL insertion

Sau khi chèn, chiều cao các nút trên đường từ vị trí mới lên gốc có thể thay đổi. Khi gặp nút đầu tiên có |BF| = 2, thuật toán xác định một trong bốn trường hợp:

| Trường hợp | Dạng lệch | Sửa |
| --- | --- | --- |
| LL | Trái rồi trái | Quay phải |
| RR | Phải rồi phải | Quay trái |
| LR | Trái rồi phải | Quay trái tại con trái, rồi quay phải |
| RL | Phải rồi trái | Quay phải tại con phải, rồi quay trái |

Với **chèn AVL**, một lần tái cân bằng tại nút mất cân bằng đầu tiên là đủ để chiều cao vùng cây được khôi phục về mức trước khi chèn. Vì vậy thuật toán chèn AVL chuẩn cần tối đa **hai phép quay đơn** (một quay đơn hoặc một quay kép), ngoài chi phí đi và cập nhật đường tổ tiên.

### 5.2. Red-black insertion

Sau khi chèn nút đỏ ở vị trí lá, thuật toán có thể gặp:

- Cha đen: không có vi phạm đỏ-đỏ, kết thúc.
- Cha đỏ, chú đỏ: đổi màu cha/chú thành đen, ông thành đỏ rồi tiếp tục xét ông.
- Cha đỏ, chú đen hoặc NIL: dùng quay trái/phải và đổi màu theo hình dạng tam giác/đường thẳng.

Trong thuật toán red-black chuẩn thường dùng, insert cần **tối đa hai phép quay**, nhưng có thể cần đổi màu qua nhiều mức, tối đa O(log n) bước sửa.

### 5.3. Bảng so sánh chèn

| Nội dung | AVL | Red-black |
| --- | --- | --- |
| Tìm vị trí | O(log n) | O(log n) |
| Metadata chính | Height hoặc BF | Color |
| Phục hồi | Cập nhật height/BF, quay LL/RR/LR/RL | Recolor và quay |
| Số quay chuẩn khi chèn | Tối đa 2 phép quay đơn tại điểm mất cân bằng đầu tiên | Tối đa 2 phép quay trong thuật toán chuẩn |
| Lan truyền sửa | Cập nhật height dọc đường; sau điểm quay có thể dừng khi chiều cao đã phục hồi | Đổi màu có thể lan lên O(log n) mức |

Số phép quay là đặc điểm của thuật toán chuẩn, không phải quy tắc độc lập với mọi biến thể triển khai.

## 6. So sánh xóa: nơi khác biệt cập nhật thể hiện rõ hơn

Xóa trong cả hai cây bắt đầu như BST: xử lý nút lá, một con hoặc hai con (thường dùng successor/predecessor). Sau khi nối lại cây, bất biến cân bằng có thể bị phá vỡ.

### 6.1. AVL deletion

Sau xóa, chiều cao cây con có thể giảm. Điều này có thể khiến nhiều tổ tiên liên tiếp mất cân bằng. Thuật toán phải:

1. Cập nhật height hoặc BF tại nút cha.
2. Nếu |BF| > 1, xác định hướng nặng hơn và BF của con.
3. Chọn quay đơn hoặc kép.
4. Tiếp tục đi lên vì chiều cao vùng vừa sửa vẫn có thể giảm.

Khác với insertion, **xóa AVL có thể cần tái cân bằng tại nhiều mức**. Số phép quay có thể O(log n) trong trường hợp xấu nhất, dù mỗi phép quay cục bộ là O(1).

### 6.2. Red-black deletion

Xóa một nút đen có thể làm mất cân bằng số nút đen trên các đường tới NIL. Thuật toán red-black xử lý trạng thái thường gọi là **double black** (một cách mô tả tình trạng thiếu black-height), xét màu của sibling và các con của sibling để đổi màu hoặc quay.

Trong thuật toán red-black tree chuẩn kiểu CLRS, xóa cần tối đa **ba phép quay**; quá trình sửa màu có thể lan lên O(log n) mức. Các implementation có thể tổ chức mã và sentinel khác nhau, nhưng vẫn phải bảo đảm các bất biến red-black.

### 6.3. Bảng so sánh xóa

| Nội dung | AVL | Red-black tree |
| --- | --- | --- |
| Tìm nút và nối lại BST | O(log n) | O(log n) |
| Sửa metadata | Cập nhật height/BF trên đường lên | Xử lý màu và black-height |
| Phạm vi sửa | Có thể đi qua nhiều tổ tiên | Có thể lan truyền đổi màu lên nhiều tổ tiên |
| Số phép quay | Có thể O(log n) trong trường hợp xấu | Tối đa 3 trong thuật toán chuẩn kiểu CLRS |
| Độ phức tạp tổng | O(log n) | O(log n) |

**Cả hai đều xóa O(log n)** trong trường hợp xấu nhất. Số phép quay không phải toàn bộ chi phí: tìm nút, nối lại liên kết, cập nhật metadata và sửa màu cũng cần thời gian.

## 7. Metadata cấu trúc: height, balance factor và color

Metadata cấu trúc là thông tin mỗi nút cần để xác định hoặc duy trì cân bằng.

| Metadata | AVL | Red-black tree |
| --- | --- | --- |
| Height | Thường lưu trực tiếp hoặc suy ra | Không bắt buộc |
| Balance factor | Thường lưu trực tiếp hoặc tính từ height | Không dùng để định nghĩa cân bằng |
| Color | Không cần | Bắt buộc về mặt logic |
| Black-height | Không dùng | Được suy ra từ màu/đường tới NIL, có thể không lưu |
| Parent pointer | Tùy implementation | Tùy implementation, thường hữu ích |
| Subtree size | Metadata bổ sung tùy nhu cầu | Metadata bổ sung tùy nhu cầu |

### 7.1. Chi phí cập nhật metadata

Với AVL, mỗi khi thay đổi một cây con, chiều cao nút cha có thể đổi. Khi quay, cần cập nhật nút cũ trước, rồi gốc mới vì chiều cao gốc mới phụ thuộc cây con vừa thay đổi.

Ví dụ quay trái:

~~~text
        x                     y
       / \                   / \
      A   y       -->       x   C
         / \               / \
        B   C             A   B
~~~

Cập nhật:
1. Tính lại height(x) sau khi B đã chuyển thành cây con phải của x.
2. Tính lại height(y) sau khi x đã là cây con trái của y.

Với red-black tree, một phép quay thường đi cùng đổi màu theo case. Không cần tính height chính xác của từng nút để duy trì bất biến màu, nhưng cần bảo đảm black-height.

### 7.2. Metadata không miễn phí

Mỗi trường bổ sung có chi phí:

- Thêm byte hoặc word vào mỗi node.
- Tăng số lần đọc/ghi trong insert/delete/rotation.
- Tăng độ phức tạp của validator.
- Tạo thêm nguy cơ stale metadata nếu quên cập nhật ở một nhánh code.

Metadata cần thiết để bảo đảm cân bằng hoặc phục vụ truy vấn; không nên thêm trường chỉ vì có thể.

## 8. Thông tin phụ (augmentation): subtree_size, sum, min/max

AVL và red-black tree đều có thể lưu metadata nghiệp vụ bổ sung tại mỗi nút. Cách này gọi là **augmented balanced search tree**.

Một ví dụ là subtree_size:

\[
size(v)=1+size(v.left)+size(v.right),
\]

với size(null)=0.

Metadata này cho phép:
- **rank(k):** số khóa nhỏ hơn k.
- **select(i):** lấy khóa có thứ hạng i.
- **count(low, high):** đếm số khóa trong khoảng bằng hiệu hai rank thích hợp.

Cả AVL và red-black tree đều có thể duy trì subtree_size. Khả năng này **không phải đặc quyền của một loại cây**; điều quan trọng là biết cập nhật metadata sau chèn, xóa và quay.

### 8.1. Cập nhật subtree_size sau quay trái

Trước:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Sau quay trái:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

Sau khi nối lại:
- size(x) = 1 + size(A) + size(B).
- size(y) = 1 + size(x) + size(C).

Nên cập nhật size(x) trước rồi size(y), cùng lý do phụ thuộc cây con như height.

### 8.2. Công thức tổng quát cho metadata có thể kết hợp

Nhiều metadata có dạng:

\[
M(v)=F(value(v),M(v.left),M(v.right)).
\]

Ví dụ:
- subtree_size: cộng kích thước trái/phải và 1.
- subtree_sum: cộng giá trị nút và tổng hai cây con.
- subtree_min/max: lấy min/max của nút và hai cây con.
- interval_max: lưu endpoint lớn nhất trong cây con để cắt tỉa truy vấn giao khoảng.

Nếu F có thể tính từ dữ liệu nút và metadata của hai con trong O(1), ta có thể cập nhật cục bộ sau khi thay đổi liên kết. Cần cập nhật theo thứ tự từ con tới cha.

### 8.3. So sánh khả năng augmentation

| Metadata phụ | AVL | Red-black tree | Công dụng |
| --- | --- | --- | --- |
| subtree_size | Có | Có | rank/select, đếm khoảng |
| subtree_sum | Có | Có | Tổng theo khóa trong cây con |
| subtree_min/max | Có | Có | Truy vấn cực trị trong cây con |
| interval_max | Có | Có | Cắt tỉa truy vấn giao khoảng |
| Parent pointer | Có thể có | Có thể có | Đi ngược lên tổ tiên, sửa liên kết |

Bản thân augmentation không làm mất O(log n) của thao tác cơ bản nếu cập nhật mỗi metadata mất O(1) tại mỗi nút trên đường sửa và số nút/rotation cần xử lý vẫn bị chặn O(log n). Tuy nhiên, metadata phức tạp hoặc tính lại toàn bộ cây con có thể làm tăng chi phí.

## 9. So sánh bộ nhớ và bố trí node

Về mặt tiệm cận, cả AVL và red-black tree đều dùng O(n) bộ nhớ cho n nút. Khác biệt chủ yếu là **hằng số và metadata**.

- AVL cần height hoặc BF. Height thường là số nguyên; BF chỉ cần một miền giá trị nhỏ về mặt logic.
- Red-black cần một bit màu về mặt logic; implementation có thể đóng gói bit vào trường khác hoặc dùng enum/byte.
- Cả hai có thể cần parent pointer, allocator overhead, key/value và liên kết trái/phải.
- Nếu augmentation thêm subtree_size hoặc sum, chi phí đó thường lớn hơn khác biệt một trường height/color.

Không nên khẳng định red-black luôn tiết kiệm bộ nhớ hơn AVL chỉ vì màu có thể biểu diễn bằng một bit. Padding, alignment, cách cấp phát và cấu trúc node của ngôn ngữ có thể làm chênh lệch thực tế khác đi.

## 10. So sánh theo workload

| Workload | Lựa chọn đáng cân nhắc | Lý do |
| --- | --- | --- |
| Tra cứu nhiều, cập nhật ít | AVL | Chiều cao thường chặt hơn, giảm số bước tìm worst-case |
| Chèn/xóa thường xuyên, cần ordered map | Red-black tree | Cân bằng linh hoạt, update fix-up thường dùng ít phép quay |
| Cần rank/select | AVL hoặc red-black có subtree_size | Cả hai có thể augment |
| Cần range query theo khóa | AVL hoặc red-black | Cùng có inorder và chiều cao O(log n) |
| Dữ liệu nhỏ, ít cập nhật | Sorted array/list có thể phù hợp | Dễ cài, cache locality tốt; cập nhật giữa O(n) |
| Chỉ cần exact lookup | Hash map có thể phù hợp hơn | Lookup kỳ vọng O(1), không cần thứ tự |
| Chỉ cần phần tử ưu tiên nhất | Heap | peek O(1), push/pop O(log n) |

### 10.1. Read-heavy không tự động có nghĩa AVL

AVL có cận chiều cao chặt hơn, nhưng benchmark thực tế còn chịu ảnh hưởng:
- Cache miss khi đi qua các node cấp phát rời rạc.
- Chi phí comparator hoặc key có kích thước lớn.
- Số lượng branch misprediction.
- Cách implementation lưu parent, height hoặc color.
- Tỷ lệ cache hit và phân bố truy vấn.

Nếu tra cứu chiếm 99% workload, AVL là ứng viên hợp lý để đo thử. Nhưng nếu implementation red-black có bố trí node tốt hơn, nó vẫn có thể cạnh tranh hoặc nhanh hơn trong thực tế.

### 10.2. Update-heavy không tự động có nghĩa red-black

Red-black thường cần ít phép quay hơn ở một số thao tác chuẩn, nhưng việc đổi màu, tìm successor, cấp phát và cập nhật metadata vẫn tốn chi phí. AVL có thể phù hợp nếu cây cần chiều cao chặt hoặc workload có đặc tính khác. Cần đo trên workload đại diện thay vì chọn theo một khẩu hiệu.

## 11. Ví dụ validator AVL và red-black bằng Python

Hai validator dưới đây minh họa cách kiểm tra bất biến cấu trúc. Chúng giả định:
- Khóa duy nhất và so sánh bằng toán tử nhỏ hơn.
- Node có key, left, right.
- AVL node có thể có trường height, nhưng validator tự tính lại để phát hiện metadata sai.
- Red-black node có trường color bằng "R" hoặc "B"; con rỗng None được xem là NIL đen.
- Không có parent pointer trong ví dụ.

~~~python
def validate_avl(root):
    def visit(node, lower, upper):
        if node is None:
            return (True, -1)

        if lower is not None and not (lower < node.key):
            return (False, -1)
        if upper is not None and not (node.key < upper):
            return (False, -1)

        left_ok, left_h = visit(node.left, lower, node.key)
        if not left_ok:
            return (False, -1)

        right_ok, right_h = visit(node.right, node.key, upper)
        if not right_ok:
            return (False, -1)

        height = 1 + max(left_h, right_h)
        if abs(left_h - right_h) > 1:
            return (False, height)

        # Nếu node có metadata height, phải khớp giá trị tính lại.
        if hasattr(node, "height") and node.height != height:
            return (False, height)

        return (True, height)

    ok, _ = visit(root, None, None)
    return ok
~~~

Validator red-black:

~~~python
def validate_red_black(root):
    if root is None:
        return True

    if root.color != "B":
        return False

    def visit(node, lower, upper):
        if node is None:
            # NIL được tính là đen.
            return (True, 1)

        if lower is not None and not (lower < node.key):
            return (False, 0)
        if upper is not None and not (node.key < upper):
            return (False, 0)

        if node.color not in ("R", "B"):
            return (False, 0)

        if node.color == "R":
            if node.left is not None and node.left.color == "R":
                return (False, 0)
            if node.right is not None and node.right.color == "R":
                return (False, 0)

        left_ok, left_black_height = visit(
            node.left, lower, node.key
        )
        if not left_ok:
            return (False, 0)

        right_ok, right_black_height = visit(
            node.right, node.key, upper
        )
        if not right_ok:
            return (False, 0)

        if left_black_height != right_black_height:
            return (False, 0)

        black_height = left_black_height + (1 if node.color == "B" else 0)
        return (True, black_height)

    ok, _ = visit(root, None, None)
    return ok
~~~

Các validator trên tốn O(n) thời gian vì phải thăm mọi nút. Stack đệ quy O(h), có thể O(log n) nếu cây hợp lệ cân bằng. Với cây sai có thể rất sâu, validator đệ quy cũng có thể vượt giới hạn call stack; hệ thống cần xử lý input không tin cậy có thể dùng bản lặp.

**Validator không thay thế thuật toán cân bằng.** Nó phát hiện cấu trúc vi phạm sau thao tác, còn insert/delete phải thực hiện đúng rotation/recolor để duy trì bất biến.

### 11.1. Vì sao validator phải kiểm tra cả BST order lẫn cân bằng?

Một cây có thể:
- Đúng thứ tự BST nhưng vi phạm AVL balance.
- Đúng thứ tự BST nhưng vi phạm red-black colors/black-height.
- Có màu và black-height hợp lệ ở một phần cây nhưng khóa đặt sai cận tổ tiên.

Vì vậy:
- AVL validator phải kiểm tra thứ tự toàn cục và |BF| <= 1 tại mọi nút.
- Red-black validator phải kiểm tra thứ tự toàn cục, màu hợp lệ, gốc đen, không có đỏ-đỏ và black-height bằng nhau.

## 12. Thông tin phụ và tính nhất quán sau quay

Khi thêm subtree_size, subtree_sum hoặc interval_max, mọi thao tác thay đổi liên kết phải cập nhật metadata.

Một phép quay trái tại x với gốc mới y:
1. Chuyển B từ y.left sang x.right.
2. Đưa x thành y.left.
3. Cập nhật metadata của x.
4. Cập nhật metadata của y.
5. Cập nhật liên kết với parent cũ hoặc root toàn cây.

Nếu quên bước 3/4, thứ tự BST vẫn có thể đúng nhưng rank/select hoặc range pruning có thể trả sai.

### 12.1. Thứ tự cập nhật khi quay

~~~text
rotate_left(x):
    y = x.right
    beta = y.left

    y.left = x
    x.right = beta

    update_metadata(x)  # nút cũ ở dưới
    update_metadata(y)  # gốc mới ở trên

    return y
~~~

Quay phải làm tương tự theo hướng đối xứng. Nếu có nhiều metadata, hàm update cần tính chúng theo dependency: metadata của node phụ thuộc con phải được cập nhật sau khi con đã đúng.

### 12.2. Metadata có thể thay đổi theo loại cây

- AVL: height/BF thay đổi sau mỗi cập nhật hình dạng.
- Red-black: màu có thể đổi trong fix-up; black-height là thuộc tính cần được bảo toàn.
- Subtree_size: thay đổi khi số nút trong cây con thay đổi; phép quay không đổi tổng số nút vùng nhưng làm phân bố kích thước trái/phải của từng nút thay đổi.
- Subtree_sum/min/max: giá trị vùng có thể không đổi khi quay nếu toàn bộ tập nút giữ nguyên, nhưng metadata tại từng node vẫn phải tính lại theo cây con mới.

## 13. Những nhầm lẫn thường gặp

1. **Cho rằng AVL và red-black có độ phức tạp khác bậc.** Cả hai đều O(log n) cho find/insert/delete trong worst-case.
2. **Cho rằng AVL luôn nhanh hơn.** AVL có chiều cao chặt hơn, nhưng tốc độ thực tế phụ thuộc implementation và workload.
3. **Cho rằng red-black không cần cân bằng.** Nó có bất biến màu/black-height để giới hạn chiều cao.
4. **Nhầm black-height với height AVL.** Một đại lượng đếm nút đen trên đường tới NIL; đại lượng kia đo chiều cao cây con.
5. **Cho rằng mọi lần chèn AVL cần O(log n) phép quay.** Đường cập nhật metadata là O(log n), nhưng insertion chuẩn cần tối đa hai phép quay đơn ở điểm mất cân bằng đầu tiên.
6. **Cho rằng xóa AVL chỉ cần một phép quay.** Chiều cao có thể giảm qua nhiều tổ tiên; cần tái cân bằng nhiều mức.
7. **Cho rằng red-black chỉ đổi màu, không quay.** Một số trường hợp insert/delete cần quay để khôi phục bất biến.
8. **Coi số phép quay là toàn bộ chi phí update.** Tìm vị trí, nối node, cập nhật metadata và recoloring cũng tốn thời gian.
9. **Nghĩ subtree_size là thuộc tính mặc định của AVL hoặc red-black.** Đây là augmentation phải tự duy trì.
10. **Quên cập nhật metadata sau rotation.** BST order có thể đúng nhưng rank/select hoặc validator cấu trúc sai.
11. **Chỉ kiểm tra quan hệ khóa với cha trực tiếp.** Cả AVL và red-black vẫn phải giữ BST order toàn cục.
12. **Cho rằng màu đỏ/đen thay thế comparator.** Red-black vẫn là BST, nên mọi thao tác phải dùng cùng thứ tự khóa.
13. **Khẳng định red-black luôn dùng ít bộ nhớ hơn.** Layout, padding và parent pointer có thể thay đổi kết quả thực tế.
14. **Dùng cây cân bằng cho exact lookup mà không so sánh hash map.** Nếu không cần thứ tự, hash map có thể đơn giản và nhanh hơn theo kỳ vọng.

## 14. Chọn AVL hay red-black tree?

Một quy trình lựa chọn thực tế:

1. **Xác định truy vấn:** có cần min/max, predecessor, successor, range, rank/select hay chỉ exact lookup?
2. **Đo tỷ lệ đọc/ghi:** số lần find so với insert/delete.
3. **Xác định yêu cầu worst-case:** độ trễ tìm kiếm có cần cây thấp chặt hơn không?
4. **Chọn metadata:** cần height/BF, color, subtree_size hay augmentation khác?
5. **Đánh giá implementation có sẵn:** thư viện đã được kiểm thử, hỗ trợ iterator, comparator, duplicate semantics và concurrency đến đâu?
6. **Benchmark workload đại diện:** dùng phân bố khóa, tỷ lệ cập nhật và kích thước dữ liệu thực tế.

| Ưu tiên | Cân nhắc |
| --- | --- |
| Tra cứu nhiều, muốn chiều cao chặt | AVL |
| Cập nhật thường xuyên, cần ordered map tổng quát | Red-black tree |
| Rank/select trên tập khóa động | AVL hoặc red-black có subtree_size |
| Chỉ exact lookup, không cần thứ tự | Hash map |
| Chỉ lấy min/max liên tục | Heap |
| Dữ liệu ít thay đổi, range scan nhiều | Sorted array hoặc ordered index |

Nếu ngôn ngữ hoặc nền tảng đã cung cấp ordered map đáng tin cậy, thường nên dùng implementation chuẩn trước khi tự viết cây cân bằng. Tự triển khai AVL/red-black có nhiều trường hợp biên, đặc biệt khi xóa và cập nhật metadata.

## 15. Kiểm thử và benchmark

Kiểm thử tính đúng đắn nên bao gồm:

- Chèn khóa tăng dần, giảm dần và ngẫu nhiên.
- Xóa nút lá, nút một con, nút hai con, gốc.
- Chèn khóa trùng theo đúng chính sách.
- Sau mỗi thao tác, kiểm tra inorder tăng nghiêm ngặt.
- AVL: kiểm tra height metadata và |BF| <= 1 tại mọi nút.
- Red-black: kiểm tra gốc đen, không đỏ-đỏ và black-height bằng nhau.
- Nếu có subtree_size: kiểm tra size(v) = 1 + size(left) + size(right) tại mọi nút.
- Nếu có parent pointer: kiểm tra liên kết cha/con hai chiều.
- Nếu có iterator/range: so sánh với kết quả đã sắp từ mô hình tham chiếu.

Benchmark nên đo riêng:
- Find thành công và thất bại.
- Insert khóa mới và cập nhật khóa đã có.
- Delete khóa lá, một con, hai con.
- Range query với ít/nhiều kết quả.
- Bộ nhớ mỗi node và tổng bộ nhớ.
- Độ trễ trung bình và percentile cao (p95/p99), không chỉ throughput trung bình.

Không nên chỉ benchmark dãy khóa ngẫu nhiên. Hãy thử dãy tăng/giảm, workload đọc nặng, ghi nặng, khóa trùng hoặc comparator tốn chi phí. Cả AVL và red-black đều cần dữ liệu đại diện để lựa chọn hợp lý.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Nêu bất biến AVL và hai bất biến chính của red-black tree. Vì sao cả hai vẫn là BST?

*Gợi ý:* AVL yêu cầu chênh chiều cao hai cây con mỗi nút không quá 1. Red-black dùng màu và black-height. Cả hai đều giữ thứ tự khóa trái/nút/phải.

**Bài 2.** Vì sao AVL thường có chiều cao worst-case thấp hơn red-black tree?

*Gợi ý:* AVL ràng buộc |BF| <= 1 tại mọi nút; red-black cho phép cây con lệch hơn nhưng giới hạn chiều cao bằng quy tắc màu/black-height.

**Bài 3.** Chèn một khóa làm AVL mất cân bằng dạng LR. Cần thực hiện những phép quay nào?

*Gợi ý:* Quay trái tại con trái, sau đó quay phải tại nút mất cân bằng.

**Bài 4.** Với red-black insertion chuẩn, khi cha và chú đều đỏ, thường xử lý ra sao? Có nhất thiết phải quay ngay không?

*Gợi ý:* Đổi màu cha/chú thành đen và ông thành đỏ, rồi tiếp tục kiểm tra ở ông. Trường hợp này không cần quay ngay.

**Bài 5.** Vì sao xóa AVL có thể cần cân bằng lại nhiều tổ tiên trong khi chèn AVL chuẩn chỉ cần quay tại điểm mất cân bằng đầu tiên?

*Gợi ý:* Xóa có thể làm chiều cao cây con giảm tiếp sau mỗi lần sửa, lan ảnh hưởng lên đường tới gốc; chèn sau lần sửa đầu tiên có thể khôi phục chiều cao vùng về trước khi chèn.

**Bài 6.** Red-black deletion chuẩn kiểu CLRS có thể cần tối đa bao nhiêu phép quay? Vì sao không nên đồng nhất số quay với tổng chi phí?

*Gợi ý:* Tối đa ba phép quay; còn có tìm nút, nối liên kết và đổi màu có thể lan O(log n).

**Bài 7.** Cả AVL và red-black đều cần rank/select O(log n). Metadata nào cần bổ sung?

*Gợi ý:* subtree_size tại mỗi nút, cập nhật sau insert/delete/rotation.

**Bài 8.** Sau quay trái, vì sao phải cập nhật subtree_size của nút cũ x trước gốc mới y?

*Gợi ý:* size(y) phụ thuộc size(x) sau khi x đã nhận cây con giữa B.

**Bài 9.** Một red-black tree có BST order đúng nhưng có hai nút đỏ liên tiếp. Cấu trúc có hợp lệ không?

*Gợi ý:* Không. Nó vi phạm quy tắc không có cạnh đỏ–đỏ, dù thứ tự khóa vẫn đúng.

**Bài 10.** Một workload có 95% find, 3% insert, 2% delete. Có thể kết luận chắc chắn AVL nhanh hơn red-black không? Cần đo thêm gì?

*Gợi ý:* AVL là ứng viên hợp lý vì cây chặt hơn, nhưng chưa thể kết luận. Cần benchmark implementation, comparator, phân bố khóa, cache và độ trễ thực tế.

## 17. Ghi nhớ trọng tâm

- **AVL và red-black tree đều là BST tự cân bằng**, giữ thứ tự inorder và bảo đảm find/insert/delete O(log n) worst-case.
- **AVL cân bằng chặt hơn:** |BF| <= 1 tại mọi nút; chiều cao worst-case nhỏ hơn, thường phù hợp workload tra cứu nặng.
- **Red-black cân bằng linh hoạt hơn:** dùng màu, không có hai nút đỏ liên tiếp và black-height đồng nhất; chiều cao vẫn O(log n), thường là lựa chọn tổng quát cho workload cập nhật.
- AVL lưu height hoặc balance factor; red-black lưu màu. Parent pointer tùy implementation.
- Chèn AVL chuẩn cần tối đa hai phép quay đơn; xóa AVL có thể tái cân bằng nhiều mức. Red-black chuẩn có tối đa hai phép quay khi chèn và tối đa ba khi xóa theo thuật toán kiểu CLRS, còn recoloring có thể O(log n).
- Một phép quay cục bộ O(1), nhưng thao tác cập nhật tổng thể vẫn O(log n).
- **subtree_size, subtree_sum, interval_max** là augmentation có thể dùng ở cả hai loại cây; phải cập nhật sau chèn, xóa và quay.
- Không có loại cây luôn nhanh hơn: lựa chọn phụ thuộc tỷ lệ đọc/ghi, yêu cầu độ trễ, metadata, implementation và benchmark.
- Nếu không cần thứ tự khóa, hash map có thể phù hợp hơn; nếu chỉ cần cực trị ưu tiên, heap có thể phù hợp hơn.

Cách so sánh đúng không phải hỏi “AVL hay đỏ–đen tốt hơn tuyệt đối?”, mà là **“workload cần tra cứu hay cập nhật nhiều hơn, cần metadata gì, và chi phí duy trì các bất biến đó ra sao?”** AVL đổi cập nhật phức tạp hơn để giữ chiều cao chặt; red-black cho phép hình dạng linh hoạt hơn để cân bằng thao tác. Cả hai đều có thể mở rộng bằng metadata phụ nếu ta duy trì nó đúng sau mọi thay đổi cấu trúc.
