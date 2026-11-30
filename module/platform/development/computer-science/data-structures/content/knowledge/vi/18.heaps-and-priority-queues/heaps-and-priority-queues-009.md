# Phân biệt heap với BST và với một dãy đã sắp xếp

## 1. Ba cách tổ chức dữ liệu, ba mục tiêu khác nhau

Giả sử một ứng dụng quản lý các số ưu tiên: 4, 9, 7, 15, 12, 10. Có ít nhất ba cách tổ chức tập dữ liệu này:

- **Heap:** giữ phần tử nhỏ nhất hoặc lớn nhất ở vị trí dễ lấy nhất; phù hợp với hàng đợi ưu tiên.
- **Binary Search Tree (BST):** giữ quan hệ thứ tự giữa cây con trái, nút và cây con phải; phù hợp với tìm kiếm theo khóa và duyệt theo thứ tự.
- **Dãy đã sắp xếp (sorted array/list):** lưu tất cả phần tử theo thứ tự toàn cục; phù hợp với tìm nhị phân và quét một khoảng.

Cả ba đều có thể lưu cùng một tập giá trị, nhưng **bất biến mà chúng duy trì khác nhau**. Vì vậy, chi phí tìm, chèn, xóa, lấy min/max và truy vấn khoảng cũng khác nhau.

~~~text
Cùng tập khóa: {4, 7, 9, 10, 12, 15}

MIN-HEAP (mảng level-order):
[4, 9, 7, 15, 12, 10]

BST:
          9
        /   \
       4     12
        \   /  \
         7 10  15

SORTED ARRAY:
[4, 7, 9, 10, 12, 15]
~~~

Trong ví dụ, heap đặt 4 ở gốc và chỉ yêu cầu cha không lớn hơn con. BST sắp thứ tự theo các nhánh trái/phải. Dãy đã sắp xếp đặt toàn bộ phần tử theo thứ tự từ trái sang phải.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Heap và hàng đợi ưu tiên** này giúp chọn đúng giữa heap, BST và dãy đã sắp xếp theo loại truy vấn của ứng dụng.

Sau bài học, bạn có thể:

1. Phát biểu chính xác bất biến heap, BST và sorted array.
2. Giải thích vì sao heap không giữ thứ tự toàn cục như BST hoặc dãy đã sắp xếp.
3. So sánh chi phí peek, insert, extract, search, delete, update và range scan.
4. Phân biệt tìm min/max với tìm một khóa bất kỳ.
5. Chọn cấu trúc cho hàng đợi ưu tiên, từ điển có thứ tự và truy vấn theo khoảng.
6. Viết ví dụ Python với heapq, bisect và BST.
7. Nhận diện các trường hợp cần thêm chỉ mục hoặc kết hợp nhiều cấu trúc.

## 2. Heap: ưu tiên ở gốc, không sắp xếp toàn bộ

**Binary heap** là một cây nhị phân gần đầy đủ (complete binary tree) thỏa mãn **heap-order property**. Nó thường được lưu bằng mảng.

Có hai loại chính:

- **Min-heap:** khóa ở cha nhỏ hơn hoặc bằng khóa ở mỗi con.
- **Max-heap:** khóa ở cha lớn hơn hoặc bằng khóa ở mỗi con.

Với min-heap:

\[
key(parent(v))\le key(v).
\]

Với max-heap:

\[
key(parent(v))\ge key(v).
\]

### 2.1. Min-heap

~~~text
          4
        /   \
       9     7
      / \   /
     15 12 10

Mảng level-order:
[4, 9, 7, 15, 12, 10]
~~~

Kiểm tra:

- 4 ≤ 9 và 4 ≤ 7.
- 9 ≤ 15 và 9 ≤ 12.
- 7 ≤ 10.

Do đó, phần tử nhỏ nhất toàn heap nằm ở gốc: **4**.

### 2.2. Heap không có thứ tự giữa anh em

Ở gốc, 9 và 7 đều là con hợp lệ của 4. Heap không yêu cầu con trái nhỏ hơn con phải; ở đây 9 > 7 vẫn hoàn toàn đúng.

Tương tự, heap không yêu cầu mọi nút bên trái nhỏ hơn mọi nút bên phải như BST. Nó chỉ áp dụng quan hệ giữa **cha và từng con trực tiếp**.

Tính chất cha–con kéo theo rằng trong min-heap, một tổ tiên không lớn hơn hậu duệ của nó trên đường đi. Nhưng hai nhánh khác nhau vẫn có thể đan xen giá trị.

~~~text
          4
        /   \
       9     7
~~~

Ở hình này, cây con trái có 9, cây con phải có 7. Không thể kết luận rằng “mọi khóa trái nhỏ hơn mọi khóa phải”.

### 2.3. Max-heap

~~~text
          15
        /    \
       12     10
      / \    /
     4   9  7

Mảng:
[15, 12, 10, 4, 9, 7]
~~~

Phần tử lớn nhất nằm ở gốc. Max-heap thường dùng khi cần lấy ưu tiên cao nhất; min-heap dùng khi cần lấy giá trị nhỏ nhất tiếp theo.

## 3. BST: thứ tự toàn cục theo các miền cây con

**Binary Search Tree** giữ bất biến:

- Mọi khóa trong cây con trái nhỏ hơn khóa nút.
- Mọi khóa trong cây con phải lớn hơn khóa nút.
- Quy tắc khóa trùng phải được xác định rõ; ví dụ trong bài này dùng khóa duy nhất.

~~~text
             9
           /   \
          4     12
           \   /  \
            7 10  15
~~~

BST không yêu cầu hai cây con có số nút bằng nhau, nhưng quan hệ thứ tự phải đúng cho **toàn bộ cây con**, không chỉ hai con trực tiếp.

### 3.1. Duyệt inorder cho thứ tự tăng

Với BST có khóa duy nhất, duyệt:

1. Cây con trái.
2. Nút hiện tại.
3. Cây con phải.

sẽ trả về các khóa tăng dần:

\[
4,\ 7,\ 9,\ 10,\ 12,\ 15.
\]

Đây là khác biệt quan trọng với heap: **BST có thể xuất toàn bộ khóa theo thứ tự bằng inorder**, còn heap không đảm bảo thứ tự đó.

### 3.2. Chiều cao BST ảnh hưởng hiệu năng

Nếu BST cân bằng, chiều cao h = O(log n), nên tìm/chèn/xóa thường O(log n). Nhưng BST thông thường không tự cân bằng:

~~~text
Chèn 4, 7, 9, 10, 12, 15 theo thứ tự tăng:

4
 \
  7
   \
    9
     \
      10
        \
         12
           \
            15
~~~

Cây trở thành chuỗi có chiều cao n−1. Tìm kiếm và cập nhật trong trường hợp xấu nhất mất O(n). AVL, Red-Black tree và các BST tự cân bằng dùng thêm quy tắc để giới hạn chiều cao.

## 4. Dãy đã sắp xếp: thứ tự nằm ngay trong vị trí

Một **sorted array** lưu phần tử theo thứ tự không giảm hoặc tăng nghiêm ngặt tùy chính sách khóa:

~~~text
Index:  0  1  2   3   4   5
Value: [4, 7, 9, 10, 12, 15]
~~~

Mỗi phần tử ở vị trí i không lớn hơn phần tử ở vị trí i+1. Vì mảng có truy cập ngẫu nhiên O(1), ta có thể dùng **binary search** để tìm vị trí của một khóa trong O(log n).

### 4.1. Đánh đổi khi chèn

Muốn chèn 8 vào giữa 7 và 9:

~~~text
Trước: [4, 7, 9, 10, 12, 15]

Sau:   [4, 7, 8, 9, 10, 12, 15]
                   <- các phần tử phía sau phải dịch
~~~

Tìm vị trí chèn mất O(log n), nhưng dịch các phần tử để tạo ô trống có thể mất O(n). Vì thế, sorted array phù hợp khi đọc/tìm kiếm nhiều và cập nhật ít hoặc theo lô.

### 4.2. Xóa cũng cần dịch

Xóa 9 khỏi:

~~~text
[4, 7, 9, 10, 12, 15]
~~~

cần dồn 10, 12, 15 sang trái để lấp khoảng trống. Tìm vị trí O(log n), nhưng dịch phần tử O(n).

## 5. Ba bất biến không thể đánh đồng

| Cấu trúc | Bất biến chính | Điều được đảm bảo trực tiếp |
| --- | --- | --- |
| **Min-heap** | Cha ≤ từng con; hình dạng complete | Min ở gốc |
| **Max-heap** | Cha ≥ từng con; hình dạng complete | Max ở gốc |
| **BST** | Mọi khóa trái < nút < mọi khóa phải theo toàn cây con | Tìm theo thứ tự và inorder có thứ tự |
| **Sorted array** | Phần tử được lưu theo thứ tự toàn cục | Binary search và quét tuần tự có thứ tự |

Một heap không phải BST chỉ vì nó là cây. Một BST không phải heap chỉ vì gốc tình cờ là khóa nhỏ nhất. Một mảng không phải heap chỉ vì phần tử đầu là min.

### 5.1. Cùng gốc nhưng chưa chắc cùng cấu trúc

~~~text
Min-heap:
          4
        /   \
       9     7
      / \   /
     15 12 10

BST:
          9
        /   \
       4     12
        \   /  \
         7 10  15
~~~

Min-heap chỉ cho biết gốc 4 là nhỏ nhất và quan hệ cha–con đúng. BST cho biết khóa 4 nằm ở miền trái của 9, 7 nằm giữa 4 và 9, v.v. Cấu trúc nào đúng phụ thuộc câu hỏi ứng dụng cần trả lời.

## 6. Bảng so sánh thao tác

Giả định:

- Heap là **binary heap** lưu bằng mảng.
- BST trong cột trung bình là cây cân bằng hoặc kỳ vọng cân bằng; cột xấu nhất cho BST thường không tự cân bằng.
- Sorted array là mảng động đã duy trì thứ tự.
- Các khóa duy nhất, trừ khi ghi chú khác.

| Thao tác | Binary heap | BST cân bằng | Sorted array |
| --- | --- | --- | --- |
| Xem min (min-heap) | **O(1)** | O(log n) nếu không cache min; O(1) nếu giữ con trỏ min | **O(1)** ở đầu |
| Xem max (max-heap) | **O(1)** | O(log n) nếu không cache max; O(1) nếu giữ con trỏ max | **O(1)** ở cuối |
| Lấy và xóa min (min-heap) | **O(log n)** | O(log n) để tìm/xóa min | O(n) để xóa đầu trong mảng liên tiếp |
| Lấy và xóa max (max-heap) | **O(log n)** | O(log n) để tìm/xóa max | **O(1)** nếu bỏ phần tử cuối |
| Chèn | O(log n) | O(log n) | O(n) do dịch |
| Tìm khóa bất kỳ | O(n) | O(log n) | O(log n) |
| Xóa khóa bất kỳ | O(n) để tìm vị trí + O(log n) sửa heap | O(log n) | O(n) |
| Duyệt toàn bộ theo thứ tự | Không trực tiếp; thường O(n log n) nếu lấy dần | O(n) inorder | O(n) |
| Range scan | Không thuận tiện; có thể phải xét O(n) hoặc sắp kết quả | O(log n + k) nếu cân bằng | O(log n + k) |
| Build từ n phần tử | **O(n)** bằng heapify | O(n log n) nếu chèn lần lượt; O(n) nếu xây cân bằng từ dãy đã sắp | O(n log n) để sort tổng quát |

Trong bảng, k là số phần tử được trả về trong khoảng.

### 6.1. Ghi chú về lấy min khỏi sorted array

Với mảng tăng dần lưu liên tiếp, xóa min ở đầu phải dịch n−1 phần tử còn lại sang trái nên O(n). Ngược lại, xóa max ở cuối thường chỉ cần bỏ phần tử cuối, O(1) trong mô hình mảng động. Nếu ứng dụng chỉ cần **đọc min hoặc max** thì cả hai đều O(1).

Một deque hoặc cấu trúc khác có thể tối ưu đầu/cuối nhưng sẽ thay đổi hợp đồng truy cập ngẫu nhiên và binary search; không còn là sorted array liên tiếp chuẩn như đang so sánh.

### 6.2. BST không cân bằng

Nếu BST có chiều cao h:

- Tìm/chèn/xóa: O(h).
- Xấu nhất h=n−1 ⇒ O(n).
- Cân bằng h=O(log n) ⇒ O(log n).

Không nên ghi “BST luôn O(log n)” nếu đề bài không nói cây tự cân bằng hoặc có giả định phân bố đầu vào.

## 7. Tìm min/max khác với tìm khóa bất kỳ

Đây là khác biệt dễ bị nhầm nhất khi so sánh heap với BST.

### 7.1. Min-heap

Min nằm ở gốc nên:

- Xem min: O(1).
- Lấy và xóa min: O(log n), vì sau khi bỏ gốc cần đưa phần tử cuối lên và sift down.
- Tìm một khóa bất kỳ: O(n) trong trường hợp tổng quát, vì heap không sắp xếp các nhánh theo khóa.

### 7.2. BST

Trong BST:

- Min là nút ngoài cùng bên trái.
- Max là nút ngoài cùng bên phải.
- Tìm khóa bất kỳ đi trái/phải theo so sánh.

Với cây cân bằng, các thao tác này O(log n). Với BST suy biến, có thể O(n).

### 7.3. Sorted array

Trong mảng tăng dần:

- Min ở index 0.
- Max ở index n−1.
- Tìm khóa bất kỳ bằng binary search O(log n).
- Quét mọi khóa trong khoảng liên tiếp rất thuận tiện.

**Kết luận:** Heap tối ưu việc lấy phần tử ưu tiên ở một đầu; BST tối ưu thao tác từ điển có thứ tự; sorted array tối ưu truy vấn đọc theo vị trí và khoảng khi ít cập nhật.

## 8. Vì sao heap không tìm nhanh một khóa bất kỳ?

Xét min-heap:

~~~text
             2
           /   \
          8     5
         / \   / \
        12  9  7  6
~~~

Muốn tìm khóa 7:

- Tại gốc 2, biết 7 không nhỏ hơn 2 nhưng không biết nên bỏ hẳn nhánh trái hay phải.
- Nhánh trái có thể chứa 7 hoặc không; nhánh phải cũng vậy.
- Heap-order chỉ cho phép loại bỏ một nhánh khi có thể chứng minh mọi nút trong nhánh đó không thể chứa khóa cần tìm. Với min-heap, nếu nút hiện tại lớn hơn khóa cần tìm thì các hậu duệ của nó cũng lớn hơn; nhưng nếu nút nhỏ hơn khóa cần tìm, không thể kết luận nhánh nào chứa nó.

Trong trường hợp xấu nhất vẫn phải thăm O(n) nút.

Ví dụ:

~~~text
             2
           /   \
          8     5
         / \   / \
        12  9  7  6
~~~

Tìm 7 có thể đi tới nhánh phải, nhưng nếu tìm 9 hoặc 12 ta phải xem nhánh trái; heap không cho phép định tuyến duy nhất như BST.

## 9. Vì sao BST không lấy min/max nhanh như heap?

BST không giữ phần tử nhỏ nhất ở root. Với cây:

~~~text
          9
        /   \
       4     12
        \   /  \
         7 10  15
~~~

Để tìm min, phải đi theo con trái: 9 → 4. Với cây lớn, đường này dài O(h). Nếu cây cân bằng, O(log n); nếu suy biến, O(n).

Có thể cache một con trỏ tới nút min/max để đọc O(1), nhưng khi chèn/xóa nút cực trị phải cập nhật con trỏ đó. Cấu trúc vẫn cần giữ bất biến BST và chi phí cập nhật tương ứng.

## 10. Dãy đã sắp xếp: binary search nhanh nhưng cập nhật đắt

Binary search loại bỏ một nửa khoảng tìm kiếm sau mỗi lần so sánh:

~~~text
[4, 7, 9, 10, 12, 15]
          ^
        mid=9
~~~

Nếu tìm 12:

1. So sánh với 9, đi nửa phải.
2. So sánh với 12, tìm thấy.

Số phép so sánh O(log n). Nhưng nếu chèn 11, phải dịch 12 và 15 để mở chỗ. Tìm vị trí nhanh không đồng nghĩa với chèn nhanh.

### 10.1. Sorted array và range query

Muốn lấy các khóa trong [a,b]:

1. Binary search vị trí đầu tiên ≥ a.
2. Quét tới khi khóa > b.

Chi phí:

\[
O(\log n+k).
\]

Đây là lợi thế lớn nếu dữ liệu hiếm thay đổi và thường xuyên cần xuất một dải liên tiếp.

## 11. So sánh theo từng loại workload

| Nhu cầu chính | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Liên tục lấy công việc có ưu tiên cao nhất/thấp nhất | Heap | Peek O(1), insert/extract O(log n) |
| Tìm, chèn, xóa theo khóa và duyệt theo thứ tự | BST tự cân bằng | Các thao tác O(log n), inorder O(n) |
| Dữ liệu ít đổi, tìm kiếm và range scan nhiều | Sorted array | Binary search O(log n), scan O(log n+k) |
| Cần cả lookup theo ID lẫn lấy min ưu tiên | Hash map + heap | Hash map định vị, heap quản lý ưu tiên |
| Cần top-k phần tử | Heap | Giữ k phần tử hoặc trích xuất k lần |
| Cần median/rank và truy vấn thứ tự | Cây cân bằng có metadata hoặc hai heap | Phụ thuộc thao tác rank/select |

### 11.1. Hàng đợi ưu tiên

Một bộ lập lịch cần xử lý công việc có thời điểm/độ ưu tiên nhỏ nhất trước:

- Thêm công việc: heap insert O(log n).
- Xem công việc kế tiếp: peek O(1).
- Lấy công việc kế tiếp: extract O(log n).

Nếu dùng sorted array, lấy min ở đầu dễ đọc nhưng xóa đầu cần dịch O(n); thêm công việc vào đúng vị trí cũng O(n).

### 11.2. Từ điển có thứ tự

Một ứng dụng quản lý ID cần:

- Tìm ID bất kỳ.
- Chèn/xóa ID.
- Liệt kê ID tăng dần.
- Tìm ID kế tiếp hoặc trước đó.

BST tự cân bằng phù hợp hơn heap vì nó duy trì quan hệ thứ tự giữa toàn bộ khóa. Sorted array cũng phù hợp nếu dữ liệu ít cập nhật.

### 11.3. Bảng điểm ít cập nhật

Nếu dữ liệu được nạp theo lô rồi chủ yếu đọc, sorted array hoặc danh sách đã sắp có thể đơn giản và hiệu quả. Nếu cập nhật liên tục, chi phí dịch phần tử cần được cân nhắc.

## 12. Heap array và công thức chỉ số

Binary heap thường dùng mảng vì hình dạng complete cho phép suy ra con/cha từ index mà không cần lưu pointer.

Với mảng 0-based, nút ở index i có:

\[
left(i)=2i+1,\qquad right(i)=2i+2,
\]

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0).
\]

Ví dụ:

~~~text
Mảng: [4, 9, 7, 15, 12, 10]
Index: 0  1  2   3   4   5

          4(0)
         /    \
       9(1)   7(2)
       / \    /
    15(3)12(4)10(5)
~~~

Heap không cần giữ các khoảng trống trong mảng; đây là lý do bất biến **complete tree** quan trọng với binary heap.

## 13. Các thao tác heap và vì sao O(log n)

Với n phần tử, chiều cao complete binary tree là O(log n).

### 13.1. Insert

1. Thêm phần tử vào cuối mảng.
2. Sift up: so sánh với cha và đổi chỗ khi vi phạm heap-order.
3. Dừng khi đúng vị trí hoặc tới root.

Mỗi bước đi lên một mức, tối đa O(log n).

### 13.2. Extract min

1. Lưu phần tử gốc để trả về.
2. Đưa phần tử cuối mảng lên gốc.
3. Xóa ô cuối.
4. Sift down: đổi với con nhỏ hơn nếu vi phạm min-heap.
5. Dừng khi đúng heap-order.

Đường đi xuống tối đa O(log n).

### 13.3. Heapify

Xây heap từ một mảng chưa sắp xếp bằng phương pháp bottom-up có thể đạt **O(n)**, không phải O(n log n). Các nút gần lá có ít tầng phải sift; chỉ một số ít nút gần gốc cần đi xa.

## 14. BST: thao tác phụ thuộc chiều cao

Trong BST:

- **Search:** so sánh với nút hiện tại, đi trái hoặc phải.
- **Insert:** tìm vị trí null phù hợp, gắn nút mới.
- **Delete:** xử lý lá, một con hoặc hai con.
- **Inorder:** trả tất cả khóa tăng dần.

Nếu cây tự cân bằng, các thao tác search/insert/delete O(log n). Với BST không cân bằng, chúng O(h), có thể O(n).

### 14.1. Xóa nút có hai con

Một cách phổ biến:

1. Tìm successor inorder (nút nhỏ nhất của cây con phải).
2. Thay khóa/payload của nút cần xóa bằng successor hoặc chuyển nút successor lên.
3. Xóa successor ở vị trí cũ; vị trí cũ có tối đa một con.

Đây là thao tác có ý nghĩa thứ tự mà heap không cung cấp trực tiếp.

## 15. Sorted array: thao tác và giới hạn

| Thao tác | Chi phí |
| --- | --- |
| Truy cập phần tử index i | O(1) |
| Tìm bằng binary search | O(log n) |
| Lấy phần tử nhỏ nhất/lớn nhất | O(1) |
| Chèn đúng vị trí | O(n) |
| Xóa phần tử bất kỳ | O(n) |
| Quét toàn bộ | O(n) |
| Quét khoảng có k kết quả | O(log n+k) |

Mảng động có thể cần cấp phát và copy toàn bộ khi hết capacity. Chi phí chèn đã O(n) do dịch phần tử; resize có thể làm một lần chèn cụ thể đắt hơn nữa, dù append cuối mảng động có amortized O(1).

## 16. Python: cùng một tập khóa với heap, sorted array và BST

Ví dụ dùng khóa duy nhất và Python 3.10 trở lên. Ta dùng:

- heapq cho min-heap.
- bisect cho sorted array.
- Một BST đơn giản để minh họa bất biến thứ tự.

~~~python
import heapq
from bisect import bisect_left, insort


values = [9, 4, 15, 7, 12, 10]

# 1) Min-heap: phần tử nhỏ nhất luôn ở index 0.
heap = values.copy()
heapq.heapify(heap)  # O(n)
assert heap[0] == 4

heapq.heappush(heap, 6)  # O(log n)
smallest = heapq.heappop(heap)  # O(log n)
assert smallest == 4

# 2) Sorted array: duy trì thứ tự toàn cục.
ordered = sorted(values)
index = bisect_left(ordered, 10)  # O(log n)
assert ordered[index] == 10

insort(ordered, 6)  # O(n) do dịch phần tử
assert ordered == [4, 6, 7, 9, 10, 12, 15]

# Range query [7, 12].
lo = bisect_left(ordered, 7)
hi = bisect_left(ordered, 13)
assert ordered[lo:hi] == [7, 9, 10, 12]
~~~

### 16.1. BST minh họa

~~~python
class BSTNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def bst_insert(root, key):
    if root is None:
        return BSTNode(key)
    if key < root.key:
        root.left = bst_insert(root.left, key)
    elif key > root.key:
        root.right = bst_insert(root.right, key)
    else:
        raise ValueError("không cho phép khóa trùng")
    return root


def bst_contains(root, key):
    node = root
    while node is not None:
        if key == node.key:
            return True
        node = node.left if key < node.key else node.right
    return False


def bst_inorder(root):
    if root is not None:
        yield from bst_inorder(root.left)
        yield root.key
        yield from bst_inorder(root.right)


root = None
for value in values:
    root = bst_insert(root, value)

assert bst_contains(root, 10)
assert not bst_contains(root, 99)
assert list(bst_inorder(root)) == [4, 7, 9, 10, 12, 15]
~~~

**Lưu ý:** Đây là BST không tự cân bằng. Với thứ tự đầu vào bất lợi, nó có thể suy biến và các thao tác O(n). Không lấy ví dụ nhỏ này làm bảo đảm O(log n).

## 17. Tìm và xóa một phần tử bất kỳ trong heap

Heap tối ưu truy cập gốc, không tối ưu tìm theo giá trị tùy ý.

### 17.1. Tìm kiếm

Nếu không có chỉ mục phụ, thao tác contains(x) phải có thể duyệt cả mảng heap: O(n).

### 17.2. Xóa một phần tử theo index

Nếu đã biết index i:

1. Thay phần tử i bằng phần tử cuối.
2. Bỏ phần tử cuối.
3. Nếu phần tử mới vi phạm với cha, sift up; nếu vi phạm với con, sift down.

Sửa heap-order tốn O(log n). Nhưng nếu chỉ biết **giá trị x**, phải tìm index trước, thường O(n).

### 17.3. Index map

Một ứng dụng cần cập nhật ưu tiên theo task ID có thể duy trì:

- Heap lưu (priority, task_id).
- Hash map task_id → heap_index.

Mỗi lần đổi chỗ trong heap phải cập nhật map. Khi đó tìm task theo ID kỳ vọng O(1), sau đó thay priority và sift up/down O(log n). Đổi lại, cài đặt phức tạp hơn và phải giữ bất biến map/heap đồng bộ.

## 18. Cập nhật khóa/ưu tiên: ba cấu trúc khác nhau

Giả sử giá trị ưu tiên của một phần tử đổi từ 30 xuống 5:

- **Heap:** cần biết vị trí phần tử, cập nhật khóa rồi sift up trong min-heap. Nếu không có index map, tìm phần tử trước có thể O(n).
- **BST:** thay khóa làm mất vị trí theo thứ tự; thường xóa khóa cũ rồi chèn khóa mới, mỗi thao tác O(h).
- **Sorted array:** tìm vị trí cũ, xóa và dịch phần tử, sau đó chèn lại đúng vị trí; tổng O(n).

Không nên sửa trực tiếp giá trị khóa bên trong heap hoặc BST mà bỏ qua việc phục hồi bất biến. Việc thay đổi key có thể làm phần tử nằm sai vị trí.

## 19. Duyệt theo thứ tự và lấy nhiều phần tử nhỏ nhất

### 19.1. BST

Inorder trả toàn bộ n khóa theo thứ tự trong O(n). Nếu cây cân bằng và chỉ cần k khóa nhỏ nhất, có thể duyệt inorder rồi dừng sau k kết quả, với chi phí xấp xỉ O(log n+k) nếu dùng stack để bắt đầu từ min.

### 19.2. Sorted array

Dãy đã có thứ tự; lấy k phần tử nhỏ nhất là đọc k phần tử đầu, O(k), không cần sắp xếp lại.

### 19.3. Heap

Heap không có thứ tự toàn cục. Gọi heappop k lần sẽ trả k phần tử nhỏ nhất theo thứ tự, chi phí O(k log n) với heap còn n phần tử (cận thường dùng). Nếu cần toàn bộ n phần tử tăng dần, có thể pop n lần O(n log n) hoặc dùng thuật toán heapsort.

Không được lấy heap[:k] rồi kết luận đó là k phần tử nhỏ nhất; các vị trí tiếp theo trong mảng heap không nhất thiết được sắp.

## 20. Tình huống chọn cấu trúc

### 20.1. Bộ lập lịch công việc

Yêu cầu: luôn xử lý công việc có deadline hoặc độ ưu tiên gần nhất trước; công việc mới có thể đến bất kỳ lúc nào.

**Chọn heap** vì:

- Thêm O(log n).
- Xem phần tử kế tiếp O(1).
- Lấy phần tử kế tiếp O(log n).

Nếu cần hủy công việc tùy ý theo ID, có thể kết hợp hash map và index map.

### 20.2. Danh mục sản phẩm có truy vấn khoảng giá

Yêu cầu: tìm theo mã sản phẩm, liệt kê giá trong [a,b], lấy sản phẩm kế tiếp theo thứ tự giá.

**Chọn BST tự cân bằng** hoặc sorted array tùy tần suất cập nhật:

- Nhiều insert/delete: BST tự cân bằng.
- Ít thay đổi, đọc nhiều: sorted array.
- Heap không phù hợp làm chỉ mục range theo giá vì không giữ thứ tự toàn cục.

### 20.3. Bộ nhớ đệm cần lấy phần tử nhỏ nhất

Nếu chính sách luôn loại bỏ phần tử có timestamp/priority nhỏ nhất, min-heap phù hợp. Nếu cần đồng thời tìm và xóa theo key, có thể phối hợp hash map để định vị.

### 20.4. Top-k

Muốn tìm k phần tử lớn nhất trong một luồng n phần tử, có thể giữ **min-heap kích thước k**:

- Nạp k phần tử đầu.
- Với mỗi phần tử mới, nếu lớn hơn root thì thay root và sift down.
- Cuối cùng heap giữ k phần tử lớn nhất.

Chi phí O(n log k), bộ nhớ O(k). Sorted array có thể duy trì k phần tử nhưng mỗi lần chèn có thể O(k); BST cân bằng cũng là một lựa chọn nếu cần thêm thao tác theo thứ tự.

## 21. Mini project: chọn cấu trúc cho bảng điều phối

**Bối cảnh:** Một hệ thống có danh sách tác vụ. Mỗi tác vụ có task_id, priority, created_at. Nhóm phát triển cần hỗ trợ ba màn hình:

1. **Next task:** lấy tác vụ ưu tiên cao nhất (priority nhỏ nhất).
2. **Task lookup:** tìm một tác vụ theo task_id.
3. **Priority range:** liệt kê các tác vụ có priority trong [low, high] theo thứ tự tăng.

Không có một cấu trúc đơn lẻ tối ưu cả ba yêu cầu.

### 21.1. Thiết kế A — chỉ dùng heap

- Heap chứa (priority, sequence, task_id) để xử lý ưu tiên; sequence giúp xử lý ổn định khi priority bằng nhau.
- Peek và pop nhanh.
- Tìm task_id bất kỳ hoặc range theo priority không thuận tiện.
- Có thể thêm hash map task_id → vị trí heap để hỗ trợ cập nhật/hủy.

### 21.2. Thiết kế B — chỉ dùng BST cân bằng

- Khóa có thể là (priority, sequence) để tạo thứ tự duy nhất.
- Tìm min ở nút trái nhất.
- Inorder trả task theo priority.
- Range query thuận tiện.
- Lookup theo task_id cần một chỉ mục phụ nếu không muốn tìm theo priority.

### 21.3. Thiết kế C — sorted array

- Binary search tìm priority và range.
- Đọc min ở đầu O(1).
- Chèn/xóa cần dịch O(n), không phù hợp nếu tác vụ đến liên tục với tốc độ cao.

### 21.4. Gợi ý thiết kế kết hợp

Một hệ thống có thể dùng:

- **Heap** cho next task.
- **Hash map** cho lookup theo task_id.
- **BST cân bằng hoặc sorted index** cho priority range.

Nếu có nhiều bản sao chỉ mục, cần quy định một thao tác cập nhật là một transaction logic: thay priority phải cập nhật heap, map và cây chỉ mục nhất quán. Không được để một cấu trúc báo priority mới trong khi cấu trúc khác vẫn giữ priority cũ.

### 21.5. Tiêu chí hoàn thành

Project đạt yêu cầu khi:

- Đặc tả rõ tie-breaking khi priority bằng nhau.
- Giải thích vì sao heap không thay thế được index range.
- So sánh được chi phí khi insert, pop, lookup và range query.
- Nếu dùng nhiều cấu trúc, có quy trình cập nhật đồng bộ.
- Kiểm thử task trùng priority, cập nhật priority, hủy task và heap rỗng.

## 22. Các lỗi suy luận thường gặp

| Nhận định sai | Điều đúng |
| --- | --- |
| Heap luôn được sắp xếp | Heap chỉ giữ thứ tự cha–con |
| Con trái heap nhỏ hơn con phải | Không có yêu cầu này |
| Tìm khóa bất kỳ trong heap là O(log n) | Thường O(n), trừ khi có chỉ mục phụ |
| BST luôn O(log n) | Chỉ khi cây được giữ cân bằng hoặc có giả định phù hợp |
| Sorted array chèn O(log n) vì dùng binary search | Tìm vị trí O(log n), dịch phần tử O(n) |
| Phần tử đầu heap là min và mảng còn lại tăng dần | Chỉ gốc được bảo đảm là min; phần còn lại không có thứ tự toàn cục |
| Lấy k phần tử đầu mảng heap là top-k | Phải dùng heap operations hoặc thuật toán phù hợp |
| Heap và BST đều là cây nên thay thế nhau | Bất biến và truy vấn tối ưu khác nhau |
| Sorted array luôn tốt hơn BST vì binary search nhanh | Cập nhật mảng có chi phí dịch O(n) |
| Có thể sửa trực tiếp priority trong heap | Phải phục hồi heap-order, thường sift up/down |

## 23. Bài tập tự luyện và gợi ý

### Bài 1 — Nhận diện bất biến

Cho mảng [3, 8, 5, 12, 10, 9]. Nó có thể là min-heap không? Có phải sorted array không?

**Gợi ý:** Có thể là min-heap vì mỗi cha không lớn hơn con; không phải sorted array vì 8 > 5.

### Bài 2 — Tìm arbitrary key trong heap

Vì sao heap không thể dùng binary search để tìm khóa 17 như sorted array?

**Gợi ý:** Không có thứ tự toàn cục trái/phải; chỉ biết quan hệ cha–con.

### Bài 3 — Min và max

Trong min-heap, thao tác nào lấy min nhanh? Muốn lấy max có được O(1) không?

**Gợi ý:** Min ở root O(1); max có thể nằm ở bất kỳ lá nào, thường phải xét O(n) lá.

### Bài 4 — BST suy biến

Chèn 1,2,3,4,5 theo thứ tự vào BST thường. Chiều cao theo cạnh là bao nhiêu? Tìm 5 mất bao nhiêu bước?

**Gợi ý:** h=4; tìm 5 đi qua 5 nút, O(n).

### Bài 5 — Sorted array insertion

Chèn 13 vào [2,5,8,10,15,20]. Tìm vị trí cần chèn mất O(log n); dịch bao nhiêu phần tử trong cách lưu mảng liên tiếp?

**Gợi ý:** Chèn trước 15; dịch 15 và 20, tức hai phần tử trong ví dụ. Trường hợp xấu nhất dịch O(n).

### Bài 6 — Range query

Một sorted array có n phần tử và truy vấn trả k phần tử trong [a,b]. Chi phí tiệm cận?

**Gợi ý:** O(log n+k).

### Bài 7 — Inorder

Vì sao inorder của BST cho kết quả tăng dần, còn duyệt heap theo preorder không có bảo đảm đó?

**Gợi ý:** BST duy trì miền khóa trái < nút < phải; heap chỉ duy trì cha–con.

### Bài 8 — Lấy min liên tục

So sánh lấy rồi xóa min trong min-heap và sorted array.

**Gợi ý:** Heap O(log n) mỗi lần; sorted array đọc min O(1) nhưng xóa đầu phải dịch O(n).

### Bài 9 — Build heap

Vì sao heapify bottom-up có thể O(n), trong khi chèn n phần tử riêng lẻ có thể O(n log n)?

**Gợi ý:** Phần lớn nút gần lá có chiều cao sift rất nhỏ; tổng công việc theo các mức là O(n).

### Bài 10 — Tìm max trong min-heap

Nếu min-heap có n phần tử, các ứng viên cho max nằm ở đâu? Chi phí tổng quát?

**Gợi ý:** Max nằm ở một lá; phải xét tối đa O(n) lá.

### Bài 11 — Cập nhật priority

Một task đang ở index i trong min-heap và priority giảm. Cần làm gì sau khi thay giá trị?

**Gợi ý:** Sift up; nếu priority tăng thì thường sift down. Cần cập nhật index map nếu có.

### Bài 12 — Tìm task theo ID

Vì sao heap kết hợp hash map task_id → heap_index hữu ích?

**Gợi ý:** Hash map định vị task kỳ vọng O(1), sau đó sửa heap O(log n).

### Bài 13 — Cấu trúc cho leaderboard

Bảng xếp hạng thay đổi liên tục và cần tìm rank/khoảng điểm. Chỉ dùng heap có đủ không?

**Gợi ý:** Không thuận tiện cho rank/range; cân nhắc cây cân bằng có metadata thứ tự hoặc index đã sắp.

### Bài 14 — Cùng gốc không cùng bất biến

Một cây có root 1 và mọi cha ≤ con. Điều đó có đủ để kết luận nó là BST không?

**Gợi ý:** Không. Cần kiểm tra toàn bộ miền khóa của cây con trái/phải.

### Bài 15 — Dãy đã sắp xếp và append

Nếu thêm một khóa lớn hơn mọi khóa hiện có vào cuối sorted array, chi phí có thể là gì? Nếu thêm khóa vào giữa?

**Gợi ý:** Append cuối có thể amortized O(1) nếu capacity còn; chèn giữa cần dịch O(n).

### Bài 16 — Top-k

Muốn giữ 10 điểm cao nhất trong luồng một triệu điểm, nên dùng heap kích thước bao nhiêu và độ phức tạp gần đúng?

**Gợi ý:** Min-heap kích thước 10; O(n log 10), bộ nhớ O(10).

### Bài 17 — Khóa trùng

Một hàng đợi ưu tiên có nhiều task cùng priority. Làm sao đảm bảo thứ tự ổn định giữa chúng?

**Gợi ý:** Thêm sequence number tăng dần vào tuple (priority, sequence, task_id).

### Bài 18 — BST cân bằng

Nếu đề bài chỉ nói BST mà không nói AVL/Red-Black hoặc cân bằng, có thể khẳng định search O(log n) không?

**Gợi ý:** Không; xấu nhất O(n).

### Bài 19 — Chọn cấu trúc

Ứng dụng cần insert nhiều, luôn pop min và hiếm khi search arbitrary key. Chọn gì?

**Gợi ý:** Min-heap.

### Bài 20 — Thiết kế phối hợp

Ứng dụng cần pop min, lookup theo ID và range query theo priority. Đề xuất các cấu trúc kết hợp và nêu rủi ro cập nhật.

**Gợi ý:** Heap + hash map + BST cân bằng/sorted index; phải cập nhật đồng bộ các chỉ mục khi priority thay đổi hoặc task bị xóa.

## 24. Checklist lựa chọn và tổng kết

Trước khi chọn heap, BST hay sorted array, hãy hỏi:

1. **Truy vấn chính:** lấy min/max, tìm khóa bất kỳ hay lấy một khoảng?
2. **Tần suất cập nhật:** insert/delete liên tục hay dữ liệu gần như tĩnh?
3. **Thứ tự cần thiết:** chỉ cần phần tử ưu tiên kế tiếp hay cần toàn bộ dữ liệu có thứ tự?
4. **Tìm arbitrary key:** có cần tìm một khóa bất kỳ nhanh không?
5. **Range query:** có cần liệt kê các khóa trong [a,b]?
6. **Chiều cao:** BST có tự cân bằng hay có thể suy biến?
7. **Heap type:** min-heap hay max-heap?
8. **Tie-breaking:** các phần tử cùng ưu tiên được xử lý theo quy tắc nào?
9. **Update key:** có cần index map để định vị phần tử trong heap?
10. **Bộ nhớ:** mảng liên tiếp hay node có con trỏ?
11. **Nhiều yêu cầu:** có cần phối hợp heap với hash map hoặc cây chỉ mục?
12. **Bất biến:** mọi thao tác có giữ đúng heap-order, BST-order hoặc sorted order?

### Những điểm cần nhớ

- **Heap:** cha–con có thứ tự; min/max nằm ở root; không sắp xếp toàn bộ khóa.
- **BST:** cây con trái nhỏ hơn nút, cây con phải lớn hơn; inorder cho thứ tự tăng.
- **Sorted array:** mọi phần tử được lưu theo thứ tự; binary search O(log n), nhưng chèn/xóa giữa mảng O(n).
- Heap phù hợp với **priority queue**; BST cân bằng phù hợp với **từ điển có thứ tự**; sorted array phù hợp với **đọc nhiều, cập nhật ít và range scan**.
- Đừng nhầm tìm vị trí với chèn: binary search O(log n) không làm cho việc dịch mảng trở thành O(log n).
- Đừng nhầm lấy min với tìm khóa bất kỳ: heap làm việc đầu tiên rất tốt, việc thứ hai thường O(n).
- Nếu một ứng dụng cần nhiều kiểu truy vấn, có thể dùng nhiều cấu trúc phối hợp và giữ chúng đồng bộ.

**Kết luận:** Heap, BST và dãy đã sắp xếp đều có thể lưu cùng một tập khóa nhưng duy trì những bất biến khác nhau. Heap ưu tiên lấy min/max, BST duy trì thứ tự để tìm và duyệt theo khóa, còn sorted array cho phép tìm nhị phân và quét khoảng với chi phí cập nhật cao. Hãy bắt đầu từ các truy vấn ứng dụng thực sự cần, sau đó chọn cấu trúc có bất biến hỗ trợ trực tiếp những truy vấn ấy; nếu cần nhiều mục tiêu cùng lúc, hãy cân nhắc phối hợp các chỉ mục thay vì kỳ vọng một cấu trúc tối ưu mọi thao tác.
