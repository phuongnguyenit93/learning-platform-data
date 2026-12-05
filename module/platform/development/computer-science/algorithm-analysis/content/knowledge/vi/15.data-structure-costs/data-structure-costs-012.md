# Chi phí duyệt mọi phần tử cùng chi phí duy trì bộ duyệt

Một cấu trúc dữ liệu có thể hỗ trợ tra cứu một phần tử rất nhanh nhưng vẫn cần nhiều thời gian để duyệt toàn bộ phần tử. Mảng cho phép truy cập trực tiếp một chỉ số trong \(O(1)\), còn danh sách liên kết phải đi qua các nút theo thứ tự. Cây tìm kiếm cần một quy tắc duyệt như trung thứ tự; bảng băm phải đi qua các bucket và bỏ qua những vị trí trống. Vì vậy, chi phí duyệt không thể suy ra chỉ từ chi phí tra cứu một phần tử.

Khi một chương trình duyệt dữ liệu, nó còn phải duy trì trạng thái để biết phần tử tiếp theo nằm ở đâu. Trạng thái này có thể chỉ là một chỉ số, một con trỏ nút, một ngăn xếp các nút tổ tiên hoặc một hàng đợi. Bộ duyệt (iterator) đóng gói trạng thái đó và cung cấp các thao tác như kiểm tra còn phần tử hay lấy phần tử kế tiếp. Chi phí của một lượt duyệt hoàn chỉnh phụ thuộc cả cấu trúc dữ liệu lẫn cách bộ duyệt duy trì tiến trình.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần đánh giá thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học này tập trung vào chi phí duyệt và trạng thái bộ duyệt. Sau bài học, người học có thể:

- Phân biệt chi phí truy cập một phần tử với chi phí duyệt toàn bộ cấu trúc.
- Phân tích thời gian tổng cộng của iterator và chi phí từng lần gọi next.
- Giải thích trạng thái bộ duyệt trên mảng, danh sách, cây, bảng băm và đồ thị.
- Dùng phân tích khấu hao để chứng minh tổng chi phí duyệt cây là tuyến tính.
- Ước lượng bộ nhớ phụ của DFS, BFS và iterator có trạng thái.
- Phân tích ảnh hưởng của phần tử trống, dung lượng dự phòng, tính cục bộ bộ nhớ và cấp phát.
- Nhận diện cách sửa đổi cấu trúc trong khi duyệt có thể làm iterator mất hiệu lực.

## 1. Duyệt toàn bộ là một phép toán riêng

Gọi \(n\) là số phần tử đang được lưu trong cấu trúc. Một thao tác truy cập phần tử cụ thể có thể có chi phí khác với thao tác thăm lần lượt mọi phần tử:

- Truy cập A[i] trong mảng thường là \(O(1)\).
- Tìm phần tử trong danh sách liên kết chưa sắp xếp có thể là \(O(n)\).
- Tra cứu một khóa trong cây tìm kiếm cân bằng có thể là \(O(\log n)\).
- Tra cứu một khóa trong bảng băm có thể là \(O(1)\) kỳ vọng.

Nhưng nếu yêu cầu xuất, kiểm tra hoặc xử lý mọi phần tử, một thuật toán phải thăm ít nhất \(n\) phần tử. Chỉ riêng việc xử lý mỗi phần tử một lần đã cần \(\Omega(n)\) thời gian trong mô hình mỗi phần tử phải được đọc.

Chi phí tổng quát của một lượt duyệt có thể viết:

\[
T_{\text{traverse}}(n)
=T_{\text{setup}}+
\sum_{i=1}^{n}
\left(
C_{\text{advance},i}
+C_{\text{read},i}
+C_{\text{process},i}
\right)
\]

Trong đó:

- \(T_{\text{setup}}\): chi phí tạo hoặc khởi tạo bộ duyệt.
- \(C_{\text{advance},i}\): chi phí tìm vị trí phần tử tiếp theo.
- \(C_{\text{read},i}\): chi phí lấy dữ liệu phần tử.
- \(C_{\text{process},i}\): chi phí xử lý phần tử của ứng dụng.

Nếu mỗi bước tiến và đọc có chi phí hằng số, còn xử lý mỗi phần tử cũng \(O(1)\), tổng thời gian là \(\Theta(n)\). Nếu thao tác tiến có chi phí khác nhau, cần cộng các chi phí thực tế thay vì mặc định mỗi lần next đều hằng số.

### 1.1. Duyệt toàn bộ và dừng sớm

Không phải vòng duyệt nào cũng thăm hết \(n\) phần tử. Nếu thuật toán dừng ngay khi tìm thấy phần tử cần tìm ở vị trí thứ \(k\), chi phí phụ thuộc số phần tử đã thăm:

\[
T(k)=O(k)
\]

Trong trường hợp xấu nhất, phần tử không tồn tại hoặc nằm cuối thứ tự duyệt, nên \(T(n)=O(n)\). Khi phân tích, hãy phân biệt:

- Duyệt đầy đủ: thăm mọi phần tử.
- Duyệt tiền tố: thăm đến khi đạt điều kiện dừng.
- Duyệt lọc: có thể quét \(n\) phần tử nhưng chỉ trả về \(k\) phần tử phù hợp.

Một iterator lọc có thể trả về ít phần tử nhưng vẫn phải kiểm tra nhiều phần tử bị loại. Số phần tử được trả ra không nhất thiết bằng số phần tử đã kiểm tra.

## 2. Iterator và trạng thái cần duy trì

Iterator là một đối tượng hoặc giao diện giữ vị trí hiện tại trong một chuỗi phần tử. Một giao diện phổ biến có hai thao tác:

- hasNext(): cho biết còn phần tử để lấy hay không.
- next(): trả về phần tử kế tiếp và cập nhật trạng thái bộ duyệt.

Mã giả:

~~~text
iterator = collection.iterator()
while iterator.hasNext():
    item = iterator.next()
    process(item)
~~~

Để hoạt động, iterator cần giữ đủ thông tin nhằm xác định phần tử kế tiếp. Tùy cấu trúc, trạng thái có thể gồm:

- Chỉ số hiện tại trong mảng.
- Con trỏ đến nút hiện tại trong danh sách.
- Ngăn xếp các nút tổ tiên chưa thăm trong cây.
- Chỉ số bucket và vị trí trong bucket của bảng băm.
- Đỉnh ngăn xếp hoặc hàng đợi cùng dấu đã thăm khi duyệt đồ thị.

Ta nên tách ba chi phí:

1. Tạo iterator.
2. Gọi hasNext và next trong quá trình duyệt.
3. Lưu trạng thái iterator và các cấu trúc phụ mà nó sử dụng.

Một iterator có thể được tạo trong \(O(1)\) nhưng mỗi lần next có chi phí không cố định. Ngược lại, một iterator có thể tiền xử lý toàn bộ thứ tự duyệt khi khởi tạo, khiến tạo iterator tốn \(O(n)\) và bộ nhớ \(O(n)\), còn mỗi lần lấy phần tử sau đó chỉ tốn \(O(1)\).

Do đó, khi đọc tài liệu của cấu trúc dữ liệu, cần xác định chi phí tạo bộ duyệt và chi phí của toàn bộ lượt duyệt, thay vì chỉ nhìn chữ ký API.

## 3. Mảng: chỉ số tăng tuần tự

Với mảng có \(n\) phần tử, iterator đơn giản giữ chỉ số \(i\), ban đầu bằng 0:

~~~text
ArrayIterator(A):
    i = 0

    hasNext():
        return i < length(A)

    next():
        if i >= length(A):
            error
        value = A[i]
        i = i + 1
        return value
~~~

Tạo iterator cần một số phép gán hằng số, nên \(O(1)\). Mỗi hasNext và next là \(O(1)\) trong mô hình RAM. Duyệt đủ \(n\) phần tử cần:

\[
T_{\text{array}}(n)=\Theta(n)
\]

Bộ nhớ trạng thái iterator là \(O(1)\), không tính mảng dữ liệu đã có.

### 3.1. Tính cục bộ bộ nhớ

Các phần tử mảng thường nằm liên tiếp trong bộ nhớ. Khi đọc tuần tự, bộ xử lý có thể tận dụng cache CPU và cơ chế nạp trước dữ liệu (prefetch). Vì vậy, hai cấu trúc cùng có thời gian tiệm cận \(\Theta(n)\) vẫn có thể khác đáng kể về thời gian thực tế.

Với mảng, địa chỉ phần tử kế tiếp thường gần địa chỉ phần tử hiện tại. Với cấu trúc liên kết, nút kế tiếp có thể nằm ở vị trí bất kỳ, khiến việc đọc dữ liệu phụ thuộc vào nhiều lần truy cập bộ nhớ không liên tiếp.

Ký pháp \(O(n)\) không thể hiện đầy đủ khác biệt về cache miss, băng thông bộ nhớ hoặc chi phí nạp dòng cache. Khi hiệu năng thực tế quan trọng, cần đo trên dữ liệu có kích thước và cách bố trí phù hợp.

### 3.2. Mảng có dung lượng lớn hơn kích thước logic

Một mảng động có thể có kích thước logic \(n\) nhưng dung lượng cấp phát \(C\geq n\). Nếu iterator duyệt từ 0 đến \(n-1\), thời gian là \(\Theta(n)\), không phải \(\Theta(C)\).

Tuy nhiên, nếu cấu trúc biểu diễn các ô chưa dùng bằng dấu trống và iterator phải quét toàn bộ \(C\) ô để tìm phần tử hợp lệ, chi phí có thể là \(\Theta(C)\). Cần xác định iterator đi theo kích thước logic hay đi qua toàn bộ vùng cấp phát.

## 4. Danh sách liên kết: giữ con trỏ nút kế tiếp

Với danh sách liên kết đơn, mỗi nút chứa dữ liệu và con trỏ đến nút tiếp theo. Iterator chỉ cần giữ con trỏ current:

~~~text
ListIterator(head):
    current = head

    hasNext():
        return current != null

    next():
        if current == null:
            error
        value = current.value
        current = current.next
        return value
~~~

Tạo iterator là \(O(1)\). Mỗi bước lấy phần tử là \(O(1)\), vì chỉ đọc dữ liệu nút hiện tại và theo con trỏ sang nút tiếp theo. Duyệt toàn bộ \(n\) nút:

\[
T_{\text{list}}(n)=\Theta(n)
\]

Bộ nhớ iterator là \(O(1)\), không tính các nút của danh sách.

### 4.1. Truy cập theo chỉ số khác với duyệt

Một danh sách liên kết có thể duyệt tuần tự trong \(O(n)\), nhưng truy cập phần tử ở chỉ số \(i\) thường cần đi qua \(i\) nút, tức \(O(i)\). Nếu chương trình lặp qua chỉ số và mỗi lần gọi get(i) lại bắt đầu từ đầu danh sách:

~~~text
for i = 0 to n - 1:
    process(list.get(i))
~~~

Tổng số bước có thể là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Trong khi dùng iterator hoặc con trỏ tiến tuần tự, mỗi nút chỉ được đi qua một lần:

\[
T(n)=\Theta(n)
\]

Đây là ví dụ cho thấy cách sử dụng API có thể làm thay đổi độ phức tạp dù dữ liệu và yêu cầu đầu ra không đổi.

### 4.2. Danh sách liên kết kép

Danh sách kép có con trỏ next và prev. Iterator tiến có thể giữ con trỏ nút hiện tại; iterator lùi có thể đi qua prev. Mỗi bước vẫn \(O(1)\), và duyệt đủ \(n\) nút là \(\Theta(n)\).

Nếu danh sách có sentinel hoặc nút đầu/cuối giả, iterator cần quy ước điểm kết thúc phù hợp. Chi phí vẫn hằng số nếu kiểm tra điểm kết thúc và di chuyển con trỏ là hằng số.

## 5. Cây tìm kiếm: duyệt trung thứ tự

Với cây tìm kiếm nhị phân, duyệt trung thứ tự (inorder) thăm cây con trái, nút hiện tại rồi cây con phải. Nếu cây là cây tìm kiếm, thứ tự này trả về khóa theo thứ tự tăng dần.

Một cách cài đặt đệ quy:

~~~text
Inorder(node):
    if node == null:
        return
    Inorder(node.left)
    visit(node.key)
    Inorder(node.right)
~~~

Mỗi nút được thăm đúng một lần, nên tổng thời gian là \(\Theta(n)\). Tuy nhiên, ngăn xếp lời gọi có độ sâu tỷ lệ với chiều cao \(h\):

\[
M_{\text{stack}}=O(h)
\]

Với cây cân bằng, \(h=O(\log n)\). Với cây suy biến thành một đường, \(h=O(n)\).

### 5.1. Iterator inorder dùng ngăn xếp

Một iterator inorder không đệ quy có thể giữ ngăn xếp các nút tổ tiên chưa thăm:

~~~text
pushLeftPath(node):
    while node != null:
        stack.push(node)
        node = node.left

TreeIterator(root):
    stack = empty stack
    pushLeftPath(root)

hasNext():
    return stack is not empty

next():
    if stack is empty:
        error
    node = stack.pop()
    value = node.key
    pushLeftPath(node.right)
    return value
~~~

Iterator khởi tạo bằng cách đẩy đường trái nhất từ gốc, có chi phí \(O(h)\) trong trường hợp cây có chiều cao \(h\). Ngăn xếp dùng tối đa \(O(h)\) nút.

Một lần next có thể phải đẩy nhiều nút khi đi vào cây con phải, hoặc chỉ cần lấy một nút khỏi ngăn xếp. Vì vậy, cận xấu nhất của một lần gọi có thể là \(O(h)\). Tuy nhiên, tổng số lần đẩy và lấy khỏi ngăn xếp trong toàn bộ lượt duyệt là tuyến tính:

- Mỗi nút được đẩy vào ngăn xếp đúng một lần.
- Mỗi nút được lấy khỏi ngăn xếp đúng một lần.
- Mỗi cạnh trái hoặc phải được xét một số lần hằng số.

Do đó, tổng chi phí của \(n\) lần next là \(O(n)\), và vì phải trả về \(n\) phần tử nên là \(\Theta(n)\). Chi phí trung bình khấu hao của mỗi lần lấy phần tử là \(O(1)\), dù một bước riêng lẻ có thể tốn \(O(h)\).

### 5.2. Iterator dùng con trỏ cha

Nếu mỗi nút có con trỏ đến cha, iterator có thể tìm nút kế tiếp theo thứ tự inorder mà không cần ngăn xếp riêng:

1. Nếu nút hiện tại có cây con phải, đi sang con phải rồi đi hết đường trái.
2. Nếu không có cây con phải, đi lên cha cho đến khi vừa đi từ cây con trái lên.
3. Nếu không tìm được tổ tiên như vậy, đã duyệt hết cây.

Một lần chuyển sang nút kế tiếp vẫn có thể đi qua \(O(h)\) cạnh. Nhưng trong toàn bộ lượt duyệt, số lần đi lên và đi xuống các cạnh bị chặn bởi một hằng số nhân với số cạnh của cây. Vì vậy tổng thời gian là \(O(n)\), và chi phí khấu hao mỗi bước là \(O(1)\).

Con trỏ cha làm tăng bộ nhớ lưu trong mỗi nút, nhưng có thể giảm bộ nhớ phụ của iterator từ \(O(h)\) xuống \(O(1)\). Đây là sự đánh đổi giữa chi phí lưu trữ cấu trúc và trạng thái duyệt.

## 6. Bảng băm: duyệt cả bucket lẫn phần tử

Trong bảng băm dạng mảng bucket với chaining, mỗi bucket chứa một danh sách các mục. Iterator phải:

1. Giữ chỉ số bucket hiện tại.
2. Giữ vị trí hiện tại trong danh sách của bucket đó.
3. Bỏ qua các bucket rỗng.
4. Chuyển sang bucket kế tiếp sau khi duyệt hết danh sách hiện tại.

Nếu bảng có \(m\) bucket và \(n\) khóa, chi phí duyệt thường là:

\[
T_{\text{hash-iterate}}(n,m)=\Theta(m+n)
\]

Phần \(m\) là chi phí quét các bucket; phần \(n\) là chi phí thăm các mục. Nếu hệ số tải được giữ ở mức hằng số và bảng có dung lượng \(m=\Theta(n)\), tổng thời gian là \(\Theta(n)\).

Nếu bảng còn dung lượng rất lớn so với số khóa, chẳng hạn \(m\gg n\), iterator vẫn có thể phải quét nhiều bucket trống. Khi đó thời gian không còn là \(O(n)\) theo riêng số khóa.

### 6.1. Ví dụ bảng thưa

Giả sử bảng có \(m=1\,000\,000\) bucket nhưng chỉ lưu \(n=100\) khóa. Nếu iterator quét mọi bucket để tìm các mục, nó có thể kiểm tra một triệu vị trí dù chỉ trả về 100 khóa:

\[
T=\Theta(1\,000\,000+100)
\]

Nếu cấu trúc phụ lưu danh sách các bucket không rỗng, iterator có thể đi trực tiếp qua các bucket đang dùng, nhưng cấu trúc phụ đó cần được duy trì khi chèn, xóa và tái băm. Chi phí cập nhật bổ sung phải được tính vào phân tích tổng thể.

### 6.2. Open addressing và tombstone

Với open addressing, các mục nằm trực tiếp trong mảng bảng. Iterator thường quét các ô từ đầu đến cuối, bỏ qua ô trống và tombstone. Nếu có \(m\) ô:

\[
T_{\text{iterate}}=\Theta(m)
\]

Ngay cả khi chỉ có \(n\) khóa, chi phí vẫn có thể phụ thuộc dung lượng bảng. Tombstone không chứa khóa hợp lệ nhưng có thể ảnh hưởng tới tìm kiếm và trạng thái nội bộ; iterator phải bỏ qua chúng theo quy ước của cấu trúc.

Sau nhiều lần xóa, số ô tombstone có thể lớn. Một số triển khai tái băm hoặc làm sạch bảng để khôi phục hiệu năng. Chi phí duyệt vì thế phụ thuộc không chỉ số phần tử hiện tại mà còn trạng thái lịch sử của bảng.

## 7. Đồ thị: duyệt đỉnh và cạnh

Với đồ thị có \(V\) đỉnh và \(E\) cạnh, BFS hoặc DFS thường duyệt mỗi đỉnh tối đa một lần và xét mỗi cạnh một số lần hằng số (đồ thị vô hướng có thể xét mỗi cạnh từ hai danh sách kề).

Nếu biểu diễn bằng danh sách kề, tổng thời gian duyệt toàn bộ đồ thị là:

\[
T_{\text{adjacency-list}}=O(V+E)
\]

Bộ nhớ phụ gồm mảng hoặc tập visited \(O(V)\), cùng ngăn xếp DFS hoặc hàng đợi BFS có thể lên đến \(O(V)\).

Nếu BFS hoặc DFS chỉ bắt đầu từ một đỉnh nguồn, thuật toán chỉ thăm thành phần có thể đi tới từ nguồn; cận chính xác theo phần được thăm là \(O(V_r+E_r)\), với \(V_r,E_r\) là số đỉnh và cạnh trong phần đó. Muốn duyệt toàn bộ đồ thị có thể không liên thông, cần lặp qua mọi đỉnh và khởi động một lượt duyệt mới tại mỗi đỉnh chưa được thăm.

Mã giả BFS:

~~~text
BFS(G, source):
    visited = set containing source
    queue = [source]

    while queue is not empty:
        u = queue.pop_front()
        for v in G.neighbors(u):
            if v not in visited:
                visited.add(v)
                queue.push_back(v)
~~~

Với danh sách kề, vòng lặp qua G.neighbors(u) duyệt từng cạnh đi ra từ u. Cộng bậc của mọi đỉnh cho tổng \(2E\) đối với đồ thị vô hướng, hoặc \(E\) đối với đồ thị có hướng nếu tính cạnh theo danh sách đi ra.

### 7.1. Ma trận kề

Nếu đồ thị dùng ma trận kề kích thước \(V\times V\), để tìm mọi láng giềng của một đỉnh, thuật toán phải quét cả hàng gồm \(V\) ô. Duyệt mọi đỉnh do đó tốn \(O(V^2)\), kể cả khi đồ thị thưa.

So sánh:

| Biểu diễn | Duyệt láng giềng một đỉnh | Duyệt toàn đồ thị |
|---|---|---|
| Danh sách kề | \(O(\deg(u))\) | \(O(V+E)\) |
| Ma trận kề | \(O(V)\) | \(O(V^2)\) |

Danh sách kề phù hợp với đồ thị thưa; ma trận kề có thể thuận tiện cho đồ thị dày hoặc khi cần kiểm tra nhanh sự tồn tại của cạnh giữa hai đỉnh.

## 8. Phân tích khấu hao cho thao tác next

Một lần next không nhất thiết có cận xấu nhất \(O(1)\). Iterator cây inorder có thể phải đẩy một đường đi dài vào ngăn xếp; iterator bảng băm có thể bỏ qua nhiều bucket trống; iterator lọc có thể kiểm tra nhiều phần tử không phù hợp trước khi tìm được phần tử tiếp theo.

Tuy nhiên, nếu toàn bộ lượt duyệt có tổng công việc \(O(n)\), chi phí khấu hao trên mỗi phần tử trả về có thể là \(O(1)\).

### 8.1. Ví dụ cây inorder

Trong iterator dùng ngăn xếp:

- Mỗi nút được đẩy một lần.
- Mỗi nút được lấy khỏi ngăn xếp một lần.
- Mỗi nút được trả về đúng một lần.

Tổng số thao tác ngăn xếp là \(O(n)\). Do đó:

\[
\sum_{i=1}^{n}C_{\text{next},i}=O(n)
\]

Suy ra chi phí khấu hao:

\[
\hat C_{\text{next}}=O(1)
\]

Điều này không nói mọi lần next đều tốn hằng số. Một bước có thể tốn \(O(h)\), nhưng những bước đó không xảy ra với chi phí cao ở mọi phần tử.

### 8.2. Ví dụ iterator lọc

~~~text
FilteredNext():
    while source.hasNext():
        x = source.next()
        if predicate(x):
            return x
    return END
~~~

Nếu có \(n\) phần tử nguồn và \(k\) phần tử thỏa điều kiện, tổng số lần gọi predicate là \(n\), còn số lần trả về phần tử là \(k\). Nếu mỗi lần kiểm tra hằng số:

\[
T_{\text{filter}}(n)=\Theta(n)
\]

Chi phí trung bình trên mỗi phần tử được trả về có thể là \(O(n/k)\), không phải luôn \(O(1)\). Nếu \(k=0\), iterator vẫn phải quét toàn bộ nguồn để kết luận không còn kết quả.

## 9. Chi phí tạo iterator và tiền xử lý

Một số iterator khởi tạo trong \(O(1)\): lưu con trỏ đầu danh sách hoặc chỉ số 0 của mảng. Một số iterator cần tiền xử lý:

- Iterator inorder đẩy đường trái nhất vào ngăn xếp, tốn \(O(h)\).
- Iterator duyệt theo thứ tự đã sắp xếp có thể cần tạo một bản sao hoặc danh sách chỉ số, tốn \(O(n)\).
- Iterator trên dữ liệu ngoài bộ nhớ có thể mở một bộ đệm và đọc trước một khối.

Nếu iterator được dùng một lần, tổng chi phí phải bao gồm cả khởi tạo và duyệt:

\[
T_{\text{total}}=T_{\text{create}}+T_{\text{traverse}}
\]

Nếu cùng một thứ tự duyệt được sử dụng nhiều lần và dữ liệu không đổi, chi phí tiền xử lý có thể được phân bổ cho nhiều lượt. Nhưng nếu mỗi lần duyệt lại xây dựng bản sao mới, không thể bỏ qua chi phí đó.

## 10. Bộ nhớ của iterator

Iterator thường dùng bộ nhớ phụ nhỏ hơn cấu trúc dữ liệu, nhưng mức sử dụng phụ thuộc cách duyệt.

| Cấu trúc hoặc cách duyệt | Trạng thái iterator | Bộ nhớ phụ điển hình |
|---|---|---|
| Mảng | Chỉ số hiện tại | \(O(1)\) |
| Danh sách liên kết | Con trỏ nút hiện tại | \(O(1)\) |
| Cây inorder bằng ngăn xếp | Các nút tổ tiên chưa xử lý | \(O(h)\) |
| Cây có con trỏ cha | Nút hiện tại và một số trạng thái | \(O(1)\) |
| Bảng băm | Bucket hiện tại và vị trí trong bucket | \(O(1)\) |
| BFS | Hàng đợi các đỉnh chờ xử lý | \(O(w)\), tối đa \(O(V)\) |
| DFS | Ngăn xếp đường đi hoặc các đỉnh chờ | \(O(h)\) với cây, tối đa \(O(V)\) với đồ thị |

Không tính dữ liệu gốc của cấu trúc trong các cận bộ nhớ phụ trên. Nếu iterator tạo một bản sao độc lập để duyệt an toàn, bộ nhớ có thể tăng lên \(O(n)\).

## 11. Duyệt an toàn khi cấu trúc bị sửa đổi

Iterator thường dựa vào giả định cấu trúc không thay đổi theo cách làm mất hiệu lực trạng thái duyệt. Nếu một phần tử bị xóa, nút bị tháo khỏi danh sách hoặc mảng được tái cấp phát, iterator có thể trỏ đến vị trí không còn hợp lệ hoặc bỏ qua phần tử.

Các chính sách thường gặp:

### 11.1. Fail-fast

Một số iterator lưu bộ đếm phiên bản cấu trúc tại thời điểm tạo. Mỗi lần gọi next hoặc hasNext, iterator so sánh phiên bản hiện tại với phiên bản đã ghi. Nếu có sửa đổi cấu trúc không được phép, iterator báo lỗi.

Kiểm tra phiên bản thường là \(O(1)\) mỗi lần gọi. Qua \(n\) phần tử, chi phí kiểm tra thêm là \(O(n)\). Fail-fast thường là cơ chế phát hiện lỗi trong quá trình phát triển, không phải bảo đảm đồng bộ hóa luồng và cũng không nhất thiết phát hiện mọi sửa đổi trong mọi tình huống.

### 11.2. Iterator cho phép xóa phần tử hiện tại

Một API có thể cho phép gọi iterator.remove() để xóa phần tử vừa trả về. Iterator tự cập nhật trạng thái nội bộ nhằm tránh bỏ qua phần tử kế tiếp hoặc sử dụng con trỏ đã mất hiệu lực.

Chi phí xóa phụ thuộc cấu trúc:

- Danh sách liên kết có thể xóa trong \(O(1)\) nếu iterator giữ nút và đủ liên kết cần thiết.
- Mảng động có thể phải dịch chuyển các phần tử phía sau, tốn \(O(n)\) cho một lần xóa.
- Cây cân bằng có thể xóa trong \(O(\log n)\).

Nếu iterator xóa mọi phần tử trong một mảng bằng cách dịch chuyển sau mỗi lần xóa, tổng thời gian có thể là \(O(n^2)\). Nếu cấu trúc hỗ trợ xóa nút hiện tại trong thời gian phù hợp, tổng có thể thấp hơn.

### 11.3. Snapshot iterator

Snapshot iterator duyệt một bản sao trạng thái tại thời điểm tạo. Sửa đổi cấu trúc gốc không làm thay đổi tập phần tử mà snapshot nhìn thấy.

Đổi lại, tạo snapshot thường cần \(O(n)\) thời gian và \(O(n)\) bộ nhớ. Nếu phần tử là đối tượng tham chiếu, snapshot có thể chỉ sao chép các tham chiếu chứ không sao chép sâu toàn bộ đối tượng; cần phân biệt snapshot cấu trúc với snapshot dữ liệu.

### 11.4. Weakly consistent iterator

Một số cấu trúc đồng thời cho phép iterator tiếp tục khi dữ liệu thay đổi. Iterator có thể nhìn thấy một phần cập nhật mới và bỏ qua cập nhật khác theo quy tắc của cấu trúc. Cách này giảm nhu cầu khóa toàn bộ cấu trúc, nhưng ngữ nghĩa duyệt không còn là ảnh chụp chính xác tại một thời điểm.

Khi phân tích, phải nêu chính sách sửa đổi được hỗ trợ. Không thể giả định mọi iterator đều cho phép thêm hoặc xóa tùy ý trong khi duyệt.

## 12. Duyệt nhiều lần và tái sử dụng iterator

Một iterator thường là đối tượng có trạng thái tiến về phía trước. Sau khi đã đi đến cuối, gọi next tiếp có thể báo lỗi hoặc trả dấu kết thúc; nó không tự quay lại đầu cấu trúc.

Muốn duyệt lần thứ hai, thường cần tạo iterator mới:

~~~text
for item in collection:
    process_first(item)

for item in collection:
    process_second(item)
~~~

Nếu mỗi lượt là \(\Theta(n)\) và tạo iterator \(O(1)\), hai lượt vẫn là \(\Theta(n)\) với hệ số lớn hơn. Nếu tạo iterator cần tiền xử lý \(O(n)\), hai lượt có thể tốn \(2O(n)\) cho tiền xử lý cộng hai lượt duyệt. Với số lượt \(r\), tổng chi phí cần được tính theo \(r\).

Một iterator có thể được dùng để tiếp tục từ vị trí giữa cấu trúc, nhưng không nên dùng đồng thời một iterator có trạng thái thay đổi trong nhiều vòng lặp nếu không có quy tắc chia sẻ rõ ràng. Hai iterator độc lập thường cần hai bộ trạng thái riêng, nhưng cùng tham chiếu dữ liệu gốc.

## 13. Duyệt tuần tự và duyệt song song

Một lượt duyệt tuần tự có thể dùng một iterator và xử lý từng phần tử. Duyệt song song chia dữ liệu thành các đoạn hoặc tập con để nhiều tác vụ xử lý cùng lúc.

Nếu dữ liệu là mảng, có thể chia miền chỉ số thành \(p\) đoạn gần bằng nhau. Mỗi tác vụ xử lý khoảng \(n/p\) phần tử. Trong mô hình lý tưởng, thời gian xử lý có thể giảm gần \(p\) lần, nhưng cần tính:

- Chi phí chia đoạn và tạo tác vụ.
- Chi phí đồng bộ và kết hợp kết quả.
- Bộ nhớ trạng thái của mỗi iterator hoặc tác vụ.
- Tranh chấp cache và băng thông bộ nhớ.
- Khả năng cân bằng tải nếu chi phí xử lý từng phần tử khác nhau.

Nếu mỗi tác vụ có iterator riêng và mỗi iterator giữ \(O(1)\) trạng thái, tổng trạng thái iterator là \(O(p)\). Nếu mỗi tác vụ tạo một bản sao hoặc hàng đợi riêng, bộ nhớ có thể lớn hơn.

Với cây hoặc đồ thị, phân chia công việc khó hơn vì các nhánh hoặc vùng dữ liệu có thể không đồng đều và có thể chia sẻ đỉnh. Cần tránh xử lý trùng lặp và đồng bộ cập nhật visited.

## 14. Chi phí I/O khi duyệt dữ liệu lớn

Khi dữ liệu nằm trên đĩa hoặc hệ thống lưu trữ ngoài, chi phí duyệt không chỉ là số phép toán CPU. Đọc tuần tự thường hiệu quả hơn truy cập ngẫu nhiên vì hệ thống có thể đọc theo khối.

Giả sử mỗi khối chứa \(B\) phần tử và có \(n\) phần tử. Một lượt quét tuần tự cần khoảng:

\[
\Theta\left(\left\lceil\frac nB\right\rceil\right)
\]

lần đọc khối, ngoài chi phí xử lý trong bộ nhớ. Nếu iterator nhảy ngẫu nhiên giữa các vị trí, số lần I/O có thể lớn hơn đáng kể.

Một iterator trên tệp có thể giữ:

- Bộ đệm khối hiện tại.
- Vị trí phần tử trong bộ đệm.
- Vị trí đọc tiếp theo trong tệp.
- Trạng thái giải mã bản ghi nếu phần tử có độ dài biến đổi.

Khi bộ đệm hết dữ liệu, iterator đọc khối tiếp theo. Một lần next gây đọc khối có thể đắt, nhưng phần lớn lần next chỉ lấy dữ liệu từ bộ đệm. Tổng số lần đọc khối qua một lượt tuần tự là tuyến tính theo số khối, còn chi phí trung bình trên phần tử phụ thuộc kích thước khối.

Đây là một ví dụ khác của chi phí khấu hao: một bước có thể kích hoạt I/O lớn, nhưng nhiều bước kế tiếp được phục vụ từ cùng một khối đã nạp.

## 15. Bảng tổng hợp chi phí duyệt

Giả sử mỗi phần tử có chi phí xử lý \(O(1)\), không có dừng sớm và dữ liệu không bị sửa đổi trong lúc duyệt:

| Cấu trúc | Tổng thời gian duyệt | Bộ nhớ iterator/phụ | Ghi chú |
|---|---|---|---|
| Mảng \(n\) phần tử | \(\Theta(n)\) | \(O(1)\) | Truy cập tuần tự, tính cục bộ tốt |
| Danh sách liên kết | \(\Theta(n)\) | \(O(1)\) | Mỗi bước theo một con trỏ |
| Cây nhị phân | \(\Theta(n)\) | \(O(h)\) với stack | Mỗi nút được thăm một lần |
| Bảng băm chaining | \(\Theta(m+n)\) | \(O(1)\) | Có thể phải quét bucket rỗng |
| Bảng băm open addressing | \(\Theta(m)\) | \(O(1)\) | Quét các ô, bỏ qua ô trống/tombstone |
| Đồ thị danh sách kề | \(O(V+E)\) | \(O(V)\) | Cần visited và hàng đợi/ngăn xếp |
| Đồ thị ma trận kề | \(O(V^2)\) | \(O(V)\) phụ | Quét cả hàng cho mỗi đỉnh |

Các cận là cho mô hình duyệt đầy đủ. Nếu cấu trúc có iterator tiền xử lý, snapshot, bộ lọc hoặc đọc dữ liệu ngoài bộ nhớ, cần cộng các chi phí tương ứng.

## 16. Ví dụ so sánh: tìm tổng của mọi phần tử

Giả sử cần tính tổng của \(n\) số:

~~~text
sum = 0
for item in collection:
    sum = sum + item
~~~

Với mảng hoặc danh sách liên kết, iterator tiến từng phần tử một lần. Nếu mỗi lần next và phép cộng là \(O(1)\), tổng thời gian là \(\Theta(n)\), bộ nhớ phụ \(O(1)\).

Nếu collection là cây tìm kiếm, iterator inorder có thể có một lần next tốn \(O(h)\), nhưng tổng chi phí duyệt vẫn \(O(n)\) nhờ mỗi nút được đẩy và lấy khỏi stack một lần. Bộ nhớ phụ là \(O(h)\).

Nếu collection là bảng băm có \(m\) bucket, iterator chaining có thể tốn \(\Theta(m+n)\). Nếu \(m=\Theta(n)\), tổng là \(\Theta(n)\); nếu bảng thưa với \(m\gg n\), quét bucket có thể chi phối.

Kết quả toán học là tổng của cùng tập số, nhưng thời gian và bộ nhớ phụ thuộc cách lưu trữ và bộ duyệt.

## 17. Ví dụ: duyệt cây theo thứ tự và chi phí từng bước

Xét cây cân bằng có \(n=15\) nút, chiều cao \(h=4\) nếu tính số mức. Iterator inorder ban đầu đẩy đường trái từ gốc xuống lá trái nhất, nên khởi tạo cần \(O(h)\) thao tác.

Trong quá trình duyệt:

- Một số lần next chỉ lấy một nút khỏi stack.
- Một số lần next lấy một nút rồi đẩy cả đường trái của cây con phải.
- Tổng số nút được đẩy không vượt quá 15.
- Tổng số nút được lấy khỏi stack đúng bằng 15.

Vì vậy, dù một lần next có thể đẩy nhiều nút, toàn bộ 15 lần next chỉ thực hiện \(O(15)\) thao tác stack. Tổng thời gian vẫn \(O(n)\), và chi phí khấu hao là \(O(1)\) cho mỗi phần tử.

Nếu cây suy biến thành đường dài 15 nút, chiều cao là 15. Khởi tạo có thể đẩy 15 nút, và iterator cần \(O(15)\) bộ nhớ phụ. Tổng duyệt vẫn tuyến tính. Khác biệt nằm ở đỉnh stack và cận của một bước riêng lẻ, không phải tổng số nút được thăm.

## 18. Quy trình phân tích một lượt duyệt

Khi phân tích một cấu trúc dữ liệu, hãy trả lời lần lượt:

1. Có bao nhiêu phần tử hợp lệ cần thăm?
2. Iterator bắt đầu từ đâu và cần bao nhiêu thời gian để khởi tạo?
3. Trạng thái iterator gồm những gì và chiếm bao nhiêu bộ nhớ?
4. Mỗi lần tiến phải thực hiện bao nhiêu bước, và có thể bỏ qua phần tử trống hoặc không phù hợp không?
5. Mỗi phần tử có được thăm đúng một lần hay có thể bị thăm lặp?
6. Tổng số lần kiểm tra, đẩy, lấy hoặc di chuyển con trỏ là bao nhiêu?
7. Có thể dùng phân tích khấu hao để chặn tổng chi phí không?
8. Cấu trúc có dung lượng dự phòng, bucket trống, tombstone hoặc nút không thể truy cập không?
9. Dữ liệu có bị sửa đổi trong khi iterator hoạt động không?
10. Có tính chi phí xử lý phần tử, cấp phát, I/O hoặc đồng bộ song song không?

Sau đó lập công thức:

\[
T_{\text{total}}=
T_{\text{create}}+
T_{\text{advance}}+
T_{\text{read}}+
T_{\text{process}}
\]

và phân tích bộ nhớ riêng:

\[
M_{\text{extra}}=
M_{\text{iterator}}+
M_{\text{stack/queue}}+
M_{\text{visited}}+
M_{\text{snapshot}}
\]

Chỉ cộng những thành phần thực sự được dùng. Nếu một thành phần không tồn tại trong cách triển khai, không đưa nó vào cận.

## 19. Những lỗi thường gặp

- **Suy ra chi phí duyệt từ chi phí tra cứu một phần tử.** Tra cứu \(O(1)\) không có nghĩa quét mọi bucket hoặc mọi ô cũng chỉ \(O(n)\) theo số khóa.
- **Bỏ qua dung lượng bảng băm.** Iterator có thể quét \(m\) bucket dù chỉ có \(n\) mục.
- **Cho rằng mỗi next luôn \(O(1)\).** Một bước có thể bỏ qua nhiều ô trống hoặc đi qua một đường cây dài.
- **Nhầm cận từng bước với cận tổng.** Tổng duyệt có thể \(O(n)\) dù một bước có cận xấu nhất \(O(h)\).
- **Không tính chi phí khởi tạo iterator.** Tiền xử lý đường cây hoặc tạo snapshot có thể tốn đáng kể.
- **Dùng truy cập theo chỉ số trên danh sách liên kết.** Lặp get(i) có thể biến lượt duyệt tuyến tính thành bậc hai.
- **Bỏ qua bộ nhớ trạng thái.** Iterator cây có thể cần \(O(h)\), BFS cần hàng đợi theo độ rộng.
- **Coi số phần tử được trả ra bằng số phần tử được kiểm tra.** Iterator lọc có thể quét nhiều mục bị loại.
- **Sửa cấu trúc tùy ý trong lúc duyệt.** Thay đổi có thể làm iterator mất hiệu lực hoặc khiến kết quả không nhất quán.
- **Không phân biệt snapshot với iterator trực tiếp.** Snapshot có chi phí sao chép và ngữ nghĩa dữ liệu khác.
- **Bỏ qua I/O và tính cục bộ bộ nhớ.** Cùng \(O(n)\) nhưng thời gian thực tế có thể khác đáng kể.

## 20. Bài tập tự luyện

**Bài 1.** Một danh sách liên kết đơn có \(n\) nút. Iterator giữ con trỏ nút hiện tại và mỗi lần next chuyển sang current.next. Hãy xác định thời gian duyệt toàn bộ và bộ nhớ phụ.

**Gợi ý đáp án:** Mỗi nút được thăm đúng một lần, mỗi bước là \(O(1)\), nên tổng thời gian \(\Theta(n)\). Iterator chỉ giữ một con trỏ, nên bộ nhớ phụ \(O(1)\).

**Bài 2.** Một bảng băm chaining có \(m\) bucket và \(n\) khóa. Iterator quét mọi bucket và mọi mục trong danh sách bucket. Hãy cho cận thời gian theo cả \(m\) và \(n\).

**Gợi ý đáp án:** Mỗi bucket được kiểm tra một lần và mỗi khóa được thăm một lần, nên thời gian là \(\Theta(m+n)\). Chỉ khi \(m=O(n)\) mới có thể rút gọn thành \(O(n)\).

**Bài 3.** Iterator inorder dùng stack trên cây có \(n\) nút và chiều cao \(h\). Một lần next có thể tốn \(O(h)\). Vì sao tổng \(n\) lần next vẫn là \(O(n)\)?

**Gợi ý đáp án:** Mỗi nút chỉ được đẩy vào stack một lần và lấy ra một lần. Tổng số thao tác stack là \(O(n)\), dù một lần gọi riêng lẻ có thể thực hiện nhiều thao tác. Chi phí khấu hao mỗi lần trả về phần tử là \(O(1)\).

**Bài 4.** Một iterator lọc quét \(n\) phần tử nguồn nhưng chỉ có \(k\) phần tử thỏa điều kiện. Nếu phép kiểm tra là \(O(1)\), hãy phân biệt thời gian theo \(n\) với chi phí trung bình trên mỗi phần tử được trả về.

**Gợi ý đáp án:** Tổng thời gian quét là \(\Theta(n)\). Nếu \(k>0\), chi phí trung bình trên mỗi phần tử trả về là \(\Theta(n/k)\) theo tổng phép kiểm tra phân bổ; nếu \(k=0\), không có phần tử trả về nhưng vẫn phải quét \(n\) phần tử.

## Kết luận

Chi phí duyệt toàn bộ cấu trúc dữ liệu phụ thuộc số phần tử phải thăm, cách xác định phần tử tiếp theo và trạng thái mà iterator phải duy trì. Mảng và danh sách liên kết có thể duyệt trong \(\Theta(n)\) với trạng thái \(O(1)\); cây thường cần stack \(O(h)\) nhưng tổng duyệt vẫn tuyến tính; bảng băm có thể phải quét cả dung lượng \(m\); đồ thị danh sách kề cần \(O(V+E)\). Một lần next có thể đắt hơn hằng số nhưng tổng chi phí vẫn tuyến tính nhờ mỗi nút hoặc cạnh chỉ được xử lý số lần hữu hạn, bị chặn. Phân tích đầy đủ cần tính cả khởi tạo, bộ nhớ iterator, sửa đổi cấu trúc, tính cục bộ và I/O.
