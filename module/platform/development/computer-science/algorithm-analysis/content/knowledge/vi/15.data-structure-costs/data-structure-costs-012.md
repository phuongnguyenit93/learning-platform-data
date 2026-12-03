# Chi phí duyệt mọi phần tử cùng chi phí duy trì bộ duyệt

Nhiều thuật toán không cần tìm một phần tử cụ thể mà phải **duyệt qua mọi phần tử** của một cấu trúc dữ liệu: tính tổng mảng, kiểm tra tất cả nút của cây, đếm các khóa trong bảng băm hoặc thăm mọi đỉnh của đồ thị. Thời gian của thao tác này phụ thuộc vào số phần tử, cách cấu trúc dữ liệu tổ chức chúng và chi phí để bộ duyệt chuyển từ phần tử hiện tại sang phần tử tiếp theo.

Một vòng lặp nhìn đơn giản như `for item in collection` có thể che đi nhiều công việc: khởi tạo bộ duyệt, kiểm tra còn phần tử hay không, tìm vị trí kế tiếp, cập nhật con trỏ hoặc ngăn xếp, kiểm tra tính hợp lệ và xử lý phần tử. Vì vậy, khi phân tích độ phức tạp, cần tính cả **chi phí duy trì bộ duyệt** bên cạnh công việc xử lý dữ liệu.

Nếu có \(n\) phần tử, mỗi lần chuyển sang phần tử tiếp theo tốn \(O(1)\) (hoặc \(O(1)\) khấu hao), và xử lý mỗi phần tử cũng tốn \(O(1)\), một lượt duyệt đầy đủ thường có thời gian \(\Theta(n)\). Nhưng kết luận này không đúng cho mọi cấu trúc dữ liệu hoặc mọi cách viết vòng lặp. Duyệt danh sách liên kết bằng truy cập chỉ số lặp lại có thể tốn \(\Theta(n^2)\); duyệt bảng băm có thể phải quét cả vùng bucket; duyệt cây có thể cần ngăn xếp phụ; duyệt đồ thị phải tính cả cạnh và tập đánh dấu đã thăm.

## 1. Một lượt duyệt gồm những chi phí nào?

Một bộ duyệt (*iterator*) là đối tượng hoặc cơ chế giữ trạng thái để chương trình lấy lần lượt các phần tử của một cấu trúc dữ liệu. Trạng thái có thể là chỉ số mảng, con trỏ nút, vị trí bucket, ngăn xếp các nút cây hoặc hàng đợi các đỉnh cần thăm.

Một lượt duyệt thường có các thành phần:

1. **Khởi tạo:** tạo bộ duyệt và đặt vị trí ban đầu.
2. **Kiểm tra:** xác định còn phần tử để lấy hay không.
3. **Tiến bước:** chuyển trạng thái đến phần tử kế tiếp.
4. **Truy cập:** lấy giá trị hoặc tham chiếu phần tử hiện tại.
5. **Xử lý:** thực hiện phép tính mà thuật toán yêu cầu trên phần tử.
6. **Kết thúc:** giải phóng hoặc bỏ trạng thái phụ nếu cần.

Gọi:

- \(n\): số phần tử được duyệt.
- \(C_{\text{init}}\): chi phí khởi tạo.
- \(A_i\): chi phí kiểm tra và tiến đến phần tử thứ \(i\).
- \(P_i\): chi phí xử lý phần tử thứ \(i\).
- \(C_{\text{end}}\): chi phí kết thúc.

Tổng thời gian có thể mô hình hóa bằng:

\[
T(n)=C_{\text{init}}+
\sum_{i=1}^{n}(A_i+P_i)+C_{\text{end}}
\]

Nếu chi phí mỗi bước duyệt và xử lý đều bị chặn bởi hằng số:

\[
A_i=O(1),\qquad P_i=O(1)
\]

thì:

\[
T(n)=O(1)+n\cdot O(1)+O(1)=O(n)
\]

Nếu mỗi phần tử thực sự được thăm và xử lý một lần với chi phí hằng số, ta có cận chặt:

\[
\boxed{T(n)=\Theta(n)}
\]

Nếu `process(item)` có chi phí phụ thuộc dữ liệu, chẳng hạn sắp xếp một danh sách con hoặc tìm kiếm trong một cấu trúc khác, phải cộng chi phí đó vào \(P_i\). Không thể kết luận toàn bộ vòng lặp là tuyến tính chỉ vì nó có đúng \(n\) lần lấy phần tử.

## 2. Duyệt mảng và mảng động

Với mảng lưu phần tử liên tiếp trong bộ nhớ, phần tử ở chỉ số \(i\) có thể được truy cập trực tiếp bằng phép tính địa chỉ. Nếu mỗi phần tử có kích thước cố định, truy cập theo chỉ số thường là \(O(1)\).

### Duyệt tuần tự

~~~python
total = 0
for value in values:
    total += value
~~~

Bộ duyệt giữ một chỉ số hoặc con trỏ đến vị trí hiện tại. Mỗi lần lặp tăng chỉ số lên một và đọc phần tử tiếp theo.

- Khởi tạo: \(O(1)\).
- Số lần lấy phần tử: \(n\).
- Chi phí mỗi lần lấy và cộng: \(O(1)\).
- Tổng thời gian: \(\Theta(n)\).
- Bộ nhớ phụ của bộ duyệt: \(O(1)\).

Duyệt tuần tự còn có tính cục bộ bộ nhớ tốt: các phần tử liền kề thường nằm gần nhau trong cache line. Vì vậy, ngoài bậc tiệm cận, nó thường có hằng số thời gian nhỏ.

### Duyệt bằng chỉ số

~~~python
total = 0
for i in range(len(values)):
    total += values[i]
~~~

Với mảng hoặc mảng động có truy cập chỉ số \(O(1)\), cách này cũng có thời gian \(\Theta(n)\) và bộ nhớ phụ \(O(1)\).

### Bộ duyệt có kiểm tra hợp lệ

Một iterator có thể lưu:

- Tham chiếu đến mảng.
- Chỉ số hiện tại.
- Giới hạn kết thúc.
- Phiên bản cấu trúc tại thời điểm tạo iterator.

Mỗi thao tác `next()` có thể kiểm tra giới hạn và phiên bản trước khi trả về phần tử. Các kiểm tra này thường có chi phí \(O(1)\), nên toàn bộ lượt duyệt vẫn là \(\Theta(n)\). Tuy nhiên, chúng làm tăng hằng số thời gian so với truy cập mảng trực tiếp.

### Mảng động và sức chứa

Mảng động có kích thước logic \(n\) và sức chứa đã cấp phát \(C\), với \(C\geq n\). Nếu iterator chỉ đi qua các phần tử đang tồn tại, thời gian thường là \(\Theta(n)\), không phải \(\Theta(C)\).

Một số cấu trúc dựa trên mảng có thể quét cả vùng lưu trữ hoặc các ô trống; khi đó chi phí có thể phụ thuộc sức chứa. Cần đọc hợp đồng của API để biết iterator bỏ qua vùng chưa sử dụng bằng cách nào.

## 3. Duyệt danh sách liên kết

Danh sách liên kết lưu phần tử trong các nút. Mỗi nút chứa dữ liệu và một hoặc nhiều liên kết đến nút khác. Trong danh sách liên kết đơn, nút hiện tại có con trỏ `next` đến nút kế tiếp.

### Duyệt bằng con trỏ

~~~python
node = head
while node is not None:
    process(node.value)
    node = node.next
~~~

Mỗi bước chỉ đọc dữ liệu nút hiện tại và theo một liên kết đến nút kế tiếp.

- Khởi tạo tại `head`: \(O(1)\).
- Mỗi bước tiến: \(O(1)\).
- Có \(n\) nút: \(n\) bước.
- Tổng thời gian: \(\Theta(n)\).
- Bộ nhớ phụ: \(O(1)\).

Iterator của danh sách liên kết thường chỉ cần giữ con trỏ đến nút hiện tại. So với mảng, truy cập phần tử không liên tiếp trong bộ nhớ có thể gây cache miss nhiều hơn, dù số thao tác tiệm cận vẫn là tuyến tính.

### Truy cập theo chỉ số lặp lại

Với danh sách liên kết đơn, muốn lấy phần tử ở chỉ số \(i\), phải đi từ đầu danh sách qua khoảng \(i\) liên kết. Một cách viết sau có thể tốn thời gian bậc hai:

~~~python
for i in range(length):
    process(linked_list.get(i))
~~~

Chi phí lần lượt là:

\[
1+2+3+\cdots+n
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Vì vậy, dù vòng lặp ngoài chạy \(n\) lần, mỗi lần gọi `get(i)` lại đi từ đầu danh sách. Duy trì một con trỏ tiến tuần tự tránh việc đi lại từ đầu.

### Hai cách duyệt không tương đương

| Cách duyệt danh sách liên kết | Chi phí một lượt |
|---|---:|
| Giữ con trỏ và chuyển `next` | \(\Theta(n)\) |
| Gọi `get(i)` từ đầu cho mọi chỉ số | \(\Theta(n^2)\) |
| Nếu có con trỏ đến nút hiện tại và tăng dần | \(\Theta(n)\) |

Bài học là chi phí truy cập một phần tử phụ thuộc trạng thái bộ duyệt. Nếu cấu trúc không hỗ trợ truy cập ngẫu nhiên, không nên giả định phép lấy phần tử thứ \(i\) là \(O(1)\).

## 4. Duyệt cây và chi phí duy trì ngăn xếp

Cây có cấu trúc phân cấp. Một phép duyệt có thể đi theo thứ tự tiền thứ tự (*preorder*), trung thứ tự (*inorder*), hậu thứ tự (*postorder*) hoặc theo từng mức (*level order*).

Nếu cần thăm mọi nút đúng một lần, xử lý mỗi nút trong \(O(1)\) và đi qua mỗi liên kết cha-con một số lần hằng số, tổng thời gian là \(\Theta(n)\), với \(n\) là số nút. Cây có \(n-1\) cạnh nên tổng số liên kết được xét cũng là tuyến tính, kể cả khi một nút có nhiều con.

Tuy nhiên, iterator của cây có thể cần lưu trạng thái phụ để biết nút nào sẽ được thăm tiếp theo.

### Duyệt trung thứ tự bằng ngăn xếp

Với cây tìm kiếm nhị phân, duyệt inorder thăm các khóa theo thứ tự tăng dần. Một iterator lặp có thể lưu đường đi đến nút trái nhất chưa xử lý:

~~~python
def inorder(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        yield current.value
        current = current.right
~~~

Mỗi nút được đẩy vào ngăn xếp một lần và lấy ra một lần. Do đó:

- Tổng số thao tác push/pop: \(O(n)\).
- Tổng thời gian duyệt: \(\Theta(n)\).
- Bộ nhớ phụ: \(O(h)\), với \(h\) là chiều cao cây.

Trong cây cân bằng, \(h=O(\log n)\). Trong cây lệch, \(h=O(n)\). Vì vậy, bộ nhớ iterator có thể phụ thuộc hình dạng cây, dù thời gian duyệt toàn bộ vẫn tuyến tính.

### Chi phí một lần gọi `next()`

Một bước `next()` có thể phải đi xuống một nhánh trái dài hoặc lấy nhiều nút khỏi ngăn xếp. Vì thế, một lần gọi riêng lẻ có thể tốn \(O(h)\). Nhưng qua toàn bộ lượt duyệt, mỗi cạnh và mỗi nút chỉ được xử lý một số lần hằng số.

Do đó, chi phí `next()` có thể là \(O(1)\) khấu hao trên cả lượt duyệt, dù không phải \(O(1)\) worst-case cho từng lần gọi riêng.

Đây là một ứng dụng của phân tích khấu hao: tổng chi phí của \(n\) lần `next()` là \(O(n)\), nên chi phí trung bình khấu hao mỗi lần là \(O(1)\).

### Duyệt theo mức

Duyệt BFS dùng hàng đợi:

~~~python
from collections import deque

queue = deque([root])

while queue:
    node = queue.popleft()
    process(node.value)

    for child in node.children:
        queue.append(child)
~~~

Mỗi nút được đưa vào và lấy ra khỏi hàng đợi một lần. Nếu tổng số cạnh cây là \(n-1\), tổng thời gian là \(\Theta(n)\). Bộ nhớ hàng đợi phụ thuộc số nút lớn nhất cùng nằm ở một mức, gọi là bề rộng \(w\), nên là \(O(w)\).

## 5. Duyệt bảng băm: số phần tử và số bucket

Bảng băm lưu các phần tử trong một mảng bucket hoặc cấu trúc tương tự. Gọi:

- \(n\): số phần tử thực sự đang lưu.
- \(C\): số bucket hoặc ô lưu trữ mà iterator phải kiểm tra.

Nếu iterator quét tuần tự tất cả bucket và bỏ qua bucket rỗng, thời gian có dạng:

\[
T(n,C)=\Theta(C+n)
\]

Phần \(C\) là chi phí kiểm tra các bucket; phần \(n\) là chi phí lấy các phần tử đang tồn tại.

Nếu hệ thống duy trì hệ số tải (*load factor*) trong một khoảng hằng số, thường có \(C=\Theta(n)\) khi bảng không rỗng và được điều chỉnh dung lượng hợp lý. Khi đó:

\[
T(n,C)=\Theta(n)
\]

Nhưng sau nhiều lần xóa hoặc khi bảng giữ sức chứa lớn hơn nhiều số phần tử hiện tại, \(C\) có thể lớn hơn \(n\). Lượt duyệt khi đó phụ thuộc cả dung lượng bảng.

### Ví dụ

Giả sử bảng có \(C=1.000.000\) bucket nhưng chỉ còn \(n=1.000\) phần tử. Nếu iterator phải kiểm tra mọi bucket, nó có thể thực hiện khoảng một triệu lần kiểm tra dù chỉ trả về một nghìn phần tử.

Không nên mô tả chi phí iterator của mọi bảng băm là \(O(n)\) mà không nêu cách triển khai. Một số bảng dùng danh sách liên kết các bucket đang hoạt động hoặc cấu trúc phụ để bỏ qua vùng trống; các triển khai khác quét cả mảng bucket.

### Hashing có được tính vào mỗi bước duyệt không?

Khi iterator đã biết vị trí bucket và phần tử hiện tại, lấy phần tử tiếp theo thường không cần tính lại hash của khóa. Nếu thuật toán trong thân vòng lặp thực hiện `map.get(key)` cho mỗi phần tử, đó là một thao tác bổ sung với chi phí kỳ vọng \(O(1)\) dưới giả định phân bố hash phù hợp, nhưng worst-case có thể lớn hơn.

Cần phân biệt chi phí iterator đi qua bảng với chi phí tra cứu mới mà thân thuật toán thực hiện.

## 6. Duyệt heap và thứ tự phần tử

Heap nhị phân thường được lưu trong mảng. Cấu trúc heap chỉ bảo đảm quan hệ cha-con: với max-heap, khóa ở cha không nhỏ hơn khóa ở con. Nó không bảo đảm toàn bộ mảng được sắp xếp.

Nếu chỉ cần thăm mọi phần tử theo thứ tự lưu trữ, có thể quét mảng biểu diễn heap:

- Thời gian: \(\Theta(n)\).
- Bộ nhớ phụ: \(O(1)\) nếu chỉ đọc trực tiếp.
- Thứ tự thăm: không nhất thiết tăng hoặc giảm.

Nếu yêu cầu lấy phần tử theo thứ tự ưu tiên bằng cách liên tục gọi `extract-max` hoặc `extract-min`, mỗi lần loại bỏ phần tử có thể tốn \(O(\log n)\). Lấy đủ \(n\) phần tử có chi phí:

\[
n\cdot O(\log n)=O(n\log n)
\]

Đây không còn là một lượt quét đơn giản; nó thực hiện thao tác cập nhật heap sau mỗi phần tử. Nếu muốn giữ heap gốc, có thể sao chép heap trước rồi trích xuất, nhưng chi phí sao chép và bộ nhớ bổ sung cũng phải được tính.

## 7. Duyệt đồ thị: phải tính cả đỉnh và cạnh

Đồ thị có \(V\) đỉnh và \(E\) cạnh. Một thuật toán duyệt thường dùng tập `visited` để không thăm lặp đỉnh và một cấu trúc lưu các đỉnh chờ xử lý.

### Danh sách kề

Với biểu diễn danh sách kề, mỗi đỉnh lưu danh sách các đỉnh láng giềng. BFS hoặc DFS thăm mỗi đỉnh một lần và xét mỗi cạnh một số lần hằng số (với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách kề của cả hai đầu mút).

Tổng thời gian:

\[
\boxed{T(V,E)=O(V+E)}
\]

Bộ nhớ phụ thường gồm:

- Mảng hoặc tập `visited`: \(O(V)\).
- Ngăn xếp DFS hoặc hàng đợi BFS: tối đa \(O(V)\).
- Iterator danh sách kề: thường \(O(1)\) cho mỗi danh sách đang được duyệt, hoặc \(O(V)\) nếu lưu đồng thời vị trí cho mọi đỉnh.

Với đồ thị liên thông và duyệt toàn bộ, thời gian thường đạt \(\Theta(V+E)\).

### Ma trận kề

Với ma trận kề \(V\times V\), để tìm các láng giềng của một đỉnh, thuật toán phải quét cả hàng gồm \(V\) ô, kể cả khi đỉnh có rất ít cạnh.

Duyệt toàn bộ đồ thị bằng cách quét từng hàng có thời gian:

\[
\Theta(V^2)
\]

Đây là khác biệt giữa hai biểu diễn:

| Biểu diễn đồ thị | Bộ nhớ biểu diễn | Duyệt toàn bộ |
|---|---:|---:|
| Danh sách kề | \(O(V+E)\) | \(O(V+E)\) |
| Ma trận kề | \(O(V^2)\) | \(O(V^2)\) |

Iterator của danh sách kề chỉ tiến qua các cạnh thực sự có trong danh sách. Iterator của ma trận kề thường phải kiểm tra từng ô để xác định có cạnh hay không.

## 8. Chi phí duy trì trạng thái bộ duyệt

Một iterator không chỉ lưu vị trí hiện tại. Tùy cấu trúc dữ liệu và hợp đồng API, nó có thể duy trì nhiều thông tin:

- Tham chiếu đến cấu trúc dữ liệu gốc.
- Chỉ số hoặc con trỏ đến phần tử hiện tại.
- Vị trí kết thúc hoặc điều kiện dừng.
- Ngăn xếp hoặc hàng đợi các nút cần thăm.
- Chỉ số bucket và vị trí trong bucket.
- Tập các nút/đỉnh đã thăm để tránh chu trình.
- Phiên bản cấu trúc để phát hiện thay đổi.
- Bộ đệm lookahead nếu cần kiểm tra trước phần tử kế tiếp.

Nếu số trường trạng thái là hằng số, bộ nhớ iterator thường là \(O(1)\). Nếu trạng thái phải giữ một tập hoặc ngăn xếp phụ, bộ nhớ phụ phụ thuộc kích thước cấu trúc và hình dạng dữ liệu.

### Chi phí khởi tạo

Khởi tạo iterator có thể là \(O(1)\) nếu chỉ đặt con trỏ hoặc chỉ số. Với iterator inorder của cây, khởi tạo có thể đi xuống nhánh trái nhất và đẩy \(O(h)\) nút vào ngăn xếp, nên chi phí ban đầu là \(O(h)\).

### Chi phí tiến bước

Một lần tiến có thể chỉ tăng chỉ số, nhưng cũng có thể phải:

- Bỏ qua nhiều bucket rỗng.
- Đi xuống một nhánh con.
- Lấy nhiều phần tử khỏi ngăn xếp.
- Tìm nút kế tiếp theo thứ tự duyệt.
- Kiểm tra phiên bản cấu trúc.

Do đó, cần phân tích worst-case cho một bước riêng và tổng chi phí của cả lượt duyệt. Nếu tổng công việc là \(O(n)\) qua \(n\) bước, chi phí khấu hao mỗi bước là \(O(1)\).

### Chi phí kết thúc

Trong đa số iterator thông thường, kết thúc chỉ bỏ tham chiếu hoặc giải phóng một cấu trúc nhỏ, thường là \(O(1)\). Nếu iterator sở hữu một vùng đệm lớn hoặc phải dọn trạng thái phụ, chi phí giải phóng có thể phụ thuộc kích thước vùng đó.

## 9. Chi phí khấu hao của `next()`

Một thao tác `next()` có thể có chi phí không đều giữa các lần gọi. Ví dụ, iterator inorder có lúc chỉ pop một nút, có lúc phải đi sâu qua một nhánh trái và push nhiều nút.

Phân tích khấu hao xem tổng chi phí của một chuỗi thao tác hợp lệ, thay vì chỉ lấy worst-case của một lần gọi.

Giả sử qua toàn bộ lượt duyệt:

- Mỗi nút được push tối đa một lần.
- Mỗi nút được pop tối đa một lần.
- Mỗi cạnh được đi qua một số lần bị chặn bởi hằng số.

Tổng số thao tác stack và pointer là \(O(n)\). Vì có \(n\) lần trả về phần tử, chi phí khấu hao trung bình mỗi lần `next()` là \(O(1)\).

Điều này không có nghĩa mọi lần gọi `next()` đều mất thời gian hằng số. Một lần có thể tốn \(O(h)\), nhưng những lần tốn nhiều thường được bù bởi nhiều lần khác chỉ làm ít thao tác.

Cách báo cáo rõ ràng là:

- Worst-case của một lần `next()`: có thể \(O(h)\).
- Tổng chi phí của \(n\) lần `next()`: \(O(n)\).
- Chi phí khấu hao mỗi lần: \(O(1)\).

## 10. Duyệt có lọc, biến đổi và dừng sớm

Một lượt duyệt có thể không xử lý mọi phần tử theo cùng một cách.

### Lọc phần tử

~~~python
for value in values:
    if predicate(value):
        process(value)
~~~

Iterator vẫn phải thăm \(n\) phần tử, nên nếu `predicate` có chi phí \(O(1)\), tổng thời gian là \(\Theta(n)\), ngay cả khi chỉ có rất ít phần tử thỏa điều kiện.

Nếu `predicate` có chi phí \(Q_i\), tổng thời gian là:

\[
T(n)=\Theta(n)+\sum_{i=1}^{n}Q_i
\]

### Biến đổi từng phần tử

~~~python
result = [transform(value) for value in values]
~~~

Nếu `transform` có chi phí hằng số, thời gian là \(\Theta(n)\). Bộ nhớ kết quả là \(\Theta(n)\). Nếu chỉ dùng generator để xử lý từng phần tử khi cần, có thể giảm bộ nhớ trung gian xuống \(O(1)\) hoặc bằng trạng thái iterator.

### Dừng sớm

~~~python
for value in values:
    if value == target:
        break
~~~

Nếu tìm thấy mục tiêu ở vị trí \(k\), thuật toán chỉ thăm \(k+1\) phần tử. Khi đó:

- Best-case: \(\Theta(1)\), nếu phần tử đầu tiên thỏa.
- Worst-case: \(\Theta(n)\), nếu phần tử ở cuối hoặc không tồn tại.
- Average-case: phụ thuộc phân bố vị trí của phần tử.

Không nên gọi đây là một lượt duyệt đầy đủ nếu thuật toán có thể dừng trước khi đến phần tử cuối.

## 11. Duyệt lồng nhau và tái sử dụng bộ duyệt

Khi một vòng lặp lồng bên trong vòng khác, chi phí phụ thuộc việc bộ duyệt trong được khởi tạo lại bao nhiêu lần và mỗi lần đi qua bao nhiêu phần tử.

### Hai vòng trên mảng

~~~python
for a in first:
    for b in second:
        process(a, b)
~~~

Với \(n\) phần tử trong `first` và \(m\) phần tử trong `second`, vòng trong chạy lại từ đầu \(n\) lần:

\[
T(n,m)=\Theta(nm)
\]

Iterator của `second` được khởi tạo lại cho mỗi giá trị `a`. Nếu khởi tạo \(O(1)\), chi phí khởi tạo là \(O(n)\), được hấp thụ trong \(O(nm)\) khi \(m\geq1\). Nếu tạo iterator có chi phí lớn hơn, phải tính riêng.

### Tái sử dụng một iterator đã cạn

Một lỗi thường gặp là tạo iterator một lần rồi dùng lại trong vòng lặp ngoài:

~~~python
inner = iter(second)

for a in first:
    for b in inner:
        process(a, b)
~~~

Iterator `inner` thường chỉ duyệt hết `second` trong lần đầu. Những lượt sau không còn phần tử. Đây là vấn đề ngữ nghĩa và tính đúng đắn, không chỉ là vấn đề hiệu năng.

Muốn lặp lại toàn bộ `second`, phải tạo iterator mới hoặc dùng một cấu trúc có thể quay lại đầu. Với iterator một chiều hoặc luồng dữ liệu, không phải lúc nào cũng có thể khởi động lại.

### Duyệt danh sách liên kết lồng nhau

Nếu `first` và `second` là danh sách liên kết và mỗi lượt trong tạo iterator mới bắt đầu từ đầu danh sách `second`, chi phí vẫn là \(\Theta(nm)\) khi mỗi lượt đi qua đủ \(m\) nút. Nếu thay iterator bằng `get(j)` từ đầu cho từng chỉ số, chi phí có thể tăng lên \(\Theta(nm^2)\) đối với danh sách liên kết đơn.

## 12. Thay đổi cấu trúc trong lúc duyệt

Iterator thường giả định cấu trúc dữ liệu không bị thay đổi theo cách làm mất hiệu lực vị trí hiện tại.

Các hành vi phụ thuộc ngôn ngữ và thư viện:

- **Fail-fast:** iterator lưu phiên bản cấu trúc; nếu có thay đổi cấu trúc không được phép, thao tác tiếp theo có thể báo lỗi. Kiểm tra phiên bản thường \(O(1)\) mỗi bước.
- **Snapshot iterator:** iterator duyệt một bản chụp tại thời điểm tạo. Việc tạo snapshot có thể tốn \(O(n)\) thời gian và \(O(n)\) bộ nhớ.
- **Weakly consistent iterator:** cho phép một số thay đổi đồng thời và xác định rõ mức độ quan sát cập nhật.
- **Iterator hỗ trợ xóa:** cung cấp thao tác xóa phần tử hiện tại với chi phí phụ thuộc cấu trúc dữ liệu.

Không nên giả định mọi iterator đều an toàn khi cấu trúc bị sửa. Một iterator fail-fast cũng không phải cơ chế đồng bộ hóa luồng; nó chỉ phát hiện một số thay đổi theo hợp đồng triển khai.

Nếu mỗi lần xóa trong mảng phải dịch chuyển phần tử phía sau, thao tác xóa có thể tốn \(O(n)\). Xóa nút trong danh sách liên kết có thể \(O(1)\) khi đã có tham chiếu nút và thông tin tiền nhiệm phù hợp. Chi phí cập nhật cấu trúc cần được cộng vào chi phí duyệt.

## 13. So sánh chi phí duyệt giữa các cấu trúc dữ liệu

Bảng dưới đây giả định duyệt toàn bộ phần tử một lần, xử lý mỗi phần tử trong \(O(1)\), và dùng cách duyệt phù hợp với cấu trúc:

| Cấu trúc | Chi phí duyệt thường gặp | Bộ nhớ phụ của iterator | Ghi chú |
|---|---:|---:|---|
| Mảng / mảng động | \(\Theta(n)\) | \(O(1)\) | Truy cập tuần tự, locality tốt |
| Danh sách liên kết đơn | \(\Theta(n)\) | \(O(1)\) | Tiến bằng con trỏ `next` |
| Danh sách liên kết dùng `get(i)` từ đầu | \(\Theta(n^2)\) | \(O(1)\) | Đi lại từ đầu ở mỗi chỉ số |
| Cây nhị phân | \(\Theta(n)\) | \(O(h)\) | Iterator inorder dùng stack |
| Bảng băm quét bucket | \(\Theta(C+n)\) | Thường \(O(1)\) | Phụ thuộc số bucket và cách triển khai |
| Heap quét mảng nội bộ | \(\Theta(n)\) | \(O(1)\) | Thứ tự không được sắp xếp |
| Heap trích xuất theo ưu tiên | \(O(n\log n)\) | Phụ thuộc bản sao/cấu trúc | Mỗi lần lấy có cập nhật heap |
| Đồ thị danh sách kề | \(O(V+E)\) | \(O(V)\) cho visited/stack/queue | Thăm đỉnh và xét cạnh |
| Đồ thị ma trận kề | \(\Theta(V^2)\) | \(O(V)\) ngoài ma trận | Quét mọi ô của từng hàng |

Các mức trên mô tả cách triển khai phổ biến. API cụ thể có thể có chi phí khác do cách lưu trữ, iterator, bộ đệm, kiểm tra thay đổi và quy ước trả về phần tử.

## 14. Ví dụ tổng hợp: tính tổng trên nhiều cấu trúc

Giả sử cần tính tổng tất cả giá trị trong một tập phần tử.

### Mảng

~~~python
total = 0
for x in array:
    total += x
~~~

Có \(n\) phần tử, mỗi bước \(O(1)\), tổng thời gian \(\Theta(n)\), bộ nhớ phụ \(O(1)\).

### Danh sách liên kết

~~~python
total = 0
node = head

while node is not None:
    total += node.value
    node = node.next
~~~

Có \(n\) nút, mỗi lần đi theo liên kết \(O(1)\), tổng thời gian \(\Theta(n)\), bộ nhớ phụ \(O(1)\).

### Cây nhị phân

~~~python
def sum_tree(root):
    if root is None:
        return 0
    return root.value + sum_tree(root.left) + sum_tree(root.right)
~~~

Mỗi nút được xử lý một lần, tổng thời gian \(\Theta(n)\). Ngăn xếp đệ quy dùng \(O(h)\) bộ nhớ, với \(h\) là chiều cao cây.

### Đồ thị

~~~python
def traverse_all_components(graph):
    visited = set()

    for start in graph.vertices:
        if start in visited:
            continue

        stack = [start]
        visited.add(start)

        while stack:
            u = stack.pop()
            process(u)

            for v in graph.neighbors(u):
                if v not in visited:
                    visited.add(v)
                    stack.append(v)
~~~

Với danh sách kề, mỗi đỉnh được đưa vào stack tối đa một lần và mỗi cạnh được xét một số lần hằng số. Tổng thời gian là \(O(V+E)\), bộ nhớ phụ là \(O(V)\). Phân tích này giả sử thao tác kiểm tra/cập nhật `visited` có chi phí kỳ vọng \(O(1)\) (hoặc dùng mảng đánh dấu với chỉ số đỉnh).

Cùng một yêu cầu “xử lý mọi phần tử” nhưng cấu trúc dữ liệu quyết định trạng thái bộ duyệt, bộ nhớ phụ và số thao tác cần thực hiện.

## 15. Cách đo và tối ưu chi phí bộ duyệt

Khi hiệu năng duyệt là vấn đề thực tế, cần đo cả số lần gọi và chi phí bên trong iterator.

Một số câu hỏi cần đặt ra:

1. Có bao nhiêu phần tử thực sự được trả về?
2. Có bao nhiêu vị trí rỗng hoặc bucket phải kiểm tra?
3. Iterator có phải tạo ngăn xếp, hàng đợi hoặc bản sao không?
4. `next()` có worst-case lớn nhưng amortized constant không?
5. Thân vòng lặp có tra cứu lại phần tử hoặc tính lại chỉ số không?
6. Có thao tác xóa, chèn hoặc thay đổi cấu trúc trong lúc duyệt không?
7. Cấu trúc có bố trí dữ liệu liên tiếp hay truy cập con trỏ rải rác?
8. Có thể dừng sớm hoặc xử lý theo luồng để tránh lưu toàn bộ kết quả không?

Một số cách tối ưu:

- Dùng iterator tuần tự thay vì truy cập chỉ số lặp lại trên danh sách liên kết.
- Tránh khởi tạo lại iterator nếu có thể duy trì trạng thái hợp lệ.
- Nếu cần nhiều lượt duyệt, cân nhắc chuyển dữ liệu sang cấu trúc hỗ trợ truy cập phù hợp, nhưng tính cả chi phí chuyển đổi.
- Với cây, dùng iterator có ngăn xếp để tránh tìm lại đường đi từ gốc cho mỗi phần tử.
- Với bảng băm quá thưa, cân nhắc tái cấu trúc hoặc thu nhỏ dung lượng nếu lượt duyệt quét nhiều bucket rỗng.
- Với dữ liệu lớn, dùng iterator/generator để xử lý từng phần tử và tránh tạo danh sách trung gian.
- Giữ phép xử lý mỗi phần tử đơn giản; nếu cần thao tác đắt, phân tích riêng nó.

Tối ưu cần xét tổng workload. Chuyển từ danh sách liên kết sang mảng có thể tăng chi phí cập nhật nhưng cải thiện tốc độ duyệt nhờ locality. Chuyển từ iterator sang bản sao có thể làm mỗi lượt nhanh hơn nhưng tốn thời gian và bộ nhớ khởi tạo.

## 16. Quy trình phân tích một lượt duyệt

Có thể dùng trình tự sau:

1. Xác định số phần tử \(n\), số cạnh \(E\), số bucket \(C\) hoặc kích thước cấu trúc liên quan.
2. Xác định cách cấu trúc dữ liệu lưu phần tử và cách iterator tìm phần tử kế tiếp.
3. Tính chi phí khởi tạo iterator.
4. Tính số lần kiểm tra, tiến bước và trả về phần tử.
5. Xác định worst-case của một lần `next()` và tổng chi phí của cả lượt duyệt.
6. Cộng chi phí xử lý từng phần tử.
7. Tính bộ nhớ iterator, ngăn xếp, hàng đợi, tập `visited` và vùng đệm.
8. Nếu có vòng lặp lồng nhau, tính số lần tạo lại và số lần duyệt lại.
9. Xét việc sửa đổi cấu trúc trong lúc duyệt.
10. Nêu rõ lượt duyệt đầy đủ hay dừng sớm, và đầu ra có được lưu lại hay không.

Một mô hình tổng quát là:

\[
T(n)=C_{\text{init}}+
\sum_{i=1}^{n}
\left(C_{\text{check},i}+C_{\text{advance},i}+C_{\text{visit},i}\right)
+C_{\text{end}}
\]

Với cây hoặc đồ thị, thay \(n\) bằng các đại lượng phù hợp như số nút, số đỉnh và số cạnh. Nếu chi phí khấu hao mỗi bước là hằng số và xử lý phần tử là hằng số, tổng thời gian tuyến tính theo số phần tử được thăm.

## 17. Những lỗi thường gặp

**Cho rằng mọi lượt duyệt \(n\) phần tử đều là \(O(n)\).** Nếu mỗi lần truy cập lại bắt đầu từ đầu cấu trúc, tổng có thể là \(O(n^2)\).

**Bỏ qua chi phí duy trì iterator.** Khởi tạo stack, quét bucket rỗng, kiểm tra phiên bản hoặc tìm phần tử kế tiếp đều có thể tốn thời gian.

**Chỉ xét worst-case của một lần `next()`.** Một lần có thể tốn \(O(h)\), nhưng tổng lượt duyệt vẫn \(O(n)\) nhờ phân tích khấu hao.

**Nhầm duyệt heap với lấy phần tử theo thứ tự.** Quét mảng heap là \(O(n)\); trích xuất liên tục có thể là \(O(n\log n)\).

**Chỉ đếm đỉnh mà quên cạnh trong đồ thị.** Với danh sách kề, thời gian BFS/DFS là \(O(V+E)\).

**Không tính bucket rỗng trong bảng băm.** Iterator quét toàn bộ vùng bucket có thể tốn \(O(C+n)\).

**Khởi tạo lại iterator quá nhiều lần.** Trong vòng lặp lồng nhau, mỗi lượt ngoài có thể duyệt lại toàn bộ cấu trúc trong.

**Giả định iterator có thể quay lại đầu.** Iterator một chiều hoặc luồng dữ liệu có thể chỉ dùng được một lần.

**Sửa cấu trúc khi đang duyệt mà không kiểm tra hợp đồng.** Việc chèn/xóa có thể làm iterator mất hiệu lực hoặc thay đổi phần tử sẽ được thăm.

**Không tính bộ nhớ phụ.** Stack của cây, queue của BFS, tập visited và snapshot đều chiếm bộ nhớ.

**Bỏ qua locality và chi phí phần cứng.** Hai cấu trúc cùng \(\Theta(n)\) có thể có thời gian thực tế khác đáng kể do cache miss và truy cập con trỏ.

## 18. Tự kiểm tra

**Câu 1.** Một lượt duyệt mảng có \(n\) phần tử, mỗi lần lấy và xử lý phần tử tốn \(O(1)\). Tổng thời gian là bao nhiêu?

**Gợi ý:** Khởi tạo \(O(1)\), có \(n\) bước \(O(1)\), nên tổng là \(\Theta(n)\).

**Câu 2.** Vì sao duyệt danh sách liên kết bằng con trỏ `next` tốn \(\Theta(n)\), còn gọi `get(i)` từ đầu cho mọi chỉ số có thể tốn \(\Theta(n^2)\)?

**Gợi ý:** Con trỏ tiến tuần tự chỉ đi qua mỗi liên kết một lần; `get(i)` lặp lại việc đi từ đầu qua \(i\) nút.

**Câu 3.** Iterator inorder của cây có thể dùng \(O(h)\) bộ nhớ. \(h\) biểu diễn điều gì?

**Gợi ý:** \(h\) là chiều cao cây, tức độ dài đường đi dài nhất từ gốc đến lá.

**Câu 4.** Vì sao một lần `next()` của iterator cây có thể tốn \(O(h)\), nhưng tổng lượt duyệt vẫn là \(O(n)\)?

**Gợi ý:** Mỗi nút chỉ được push và pop một số lần hằng số; tổng thao tác stack trên toàn lượt duyệt là \(O(n)\).

**Câu 5.** Vì sao duyệt bảng băm có thể phụ thuộc cả \(C\) và \(n\)?

**Gợi ý:** Iterator có thể phải kiểm tra \(C\) bucket, kể cả ô rỗng, và trả về \(n\) phần tử đang lưu.

**Câu 6.** Duyệt heap một lần khác gì lấy lần lượt \(n\) phần tử theo thứ tự ưu tiên?

**Gợi ý:** Quét mảng heap là \(O(n)\) nhưng không có thứ tự toàn cục; mỗi lần extract có thể tốn \(O(\log n)\), tổng \(O(n\log n)\).

**Câu 7.** Vì sao BFS trên đồ thị danh sách kề có thời gian \(O(V+E)\)?

**Gợi ý:** Mỗi đỉnh được đưa vào hàng đợi tối đa một lần và mỗi cạnh được xét một số lần hằng số.

**Câu 8.** Khi nào một iterator không thể được dùng lại cho lượt duyệt tiếp theo?

**Gợi ý:** Khi iterator một chiều đã cạn hoặc luồng dữ liệu không hỗ trợ quay lại đầu; cần tạo iterator mới từ cấu trúc có thể duyệt lại hoặc lưu dữ liệu.

