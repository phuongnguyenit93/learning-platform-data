# Kích thước trọng số và giới hạn của giả định phép cộng hằng số

Khi phân tích thuật toán trên đồ thị có trọng số, ta thường xem phép cộng và so sánh hai trọng số là thao tác \(O(1)\). Giả định này hợp lý trong mô hình máy tính mà mỗi giá trị nằm gọn trong một từ máy có kích thước cố định. Nhưng nếu trọng số là số nguyên rất lớn, số thập phân chính xác hoặc phân số có độ dài tùy ý, chi phí cộng và so sánh phụ thuộc vào số bit cần xử lý. Khi đó, chỉ đếm số phép toán số học có thể đánh giá thấp thời gian thực của thuật toán.

Một vấn đề khác là tổng trọng số của đường đi có thể lớn hơn nhiều so với trọng số của từng cạnh. Việc mỗi trọng số cạnh vừa trong kiểu số 64 bit không bảo đảm khoảng cách đường đi cũng vừa kiểu đó. Phân tích đúng cần xét kích thước biểu diễn của đầu vào, độ dài giá trị trung gian, mô hình tính toán và nguy cơ tràn số.

Bài học thuộc chương **Đồ thị và biểu diễn** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Phân biệt mô hình unit-cost, word-RAM và mô hình bit.
- Ước lượng số bit cần để lưu trọng số cạnh và tổng trọng số đường đi.
- Phân tích chi phí cộng, so sánh và lưu giá trị khoảng cách.
- Điều chỉnh độ phức tạp của Dijkstra, Bellman-Ford và Floyd-Warshall theo độ dài số.
- Nhận diện tràn số, sentinel vô cực và các lỗi kiểu dữ liệu.
- Phân biệt số nguyên chính xác, số dấu phẩy động và phân số chính xác.
- Chọn mô hình phân tích phù hợp với miền trọng số và yêu cầu của ứng dụng.

## 1. Đồ thị có trọng số và bài toán đường đi

Đồ thị có trọng số được biểu diễn:

\[
G=(V,E,w)
\]

Trong đó \(w(e)\) là trọng số gắn với cạnh \(e\). Với một đường đi:

\[
P=(v_0,v_1,\ldots,v_k)
\]

tổng trọng số là:

\[
w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1})
\]

Bài toán đường đi ngắn nhất tìm đường đi có tổng trọng số nhỏ nhất trong số các đường đi hợp lệ. Thuật toán phải liên tục thực hiện các phép:

- Đọc trọng số cạnh.
- Cộng trọng số cạnh với khoảng cách hiện tại.
- So sánh tổng mới với khoảng cách tốt nhất đã biết.
- Lưu hoặc cập nhật khoảng cách và khóa trong hàng đợi ưu tiên.

Trong phân tích đơn vị thao tác, mỗi phép cộng hoặc so sánh số được xem là \(O(1)\). Nhưng giả định này chỉ đúng khi kích thước các số được giới hạn phù hợp với mô hình máy. Nếu số có \(L\) bit, một phép cộng chính xác trong mô hình bit thường cần thời gian tỷ lệ với \(L\).

## 2. Ba mô hình tính toán cần phân biệt

### 2.1. Mô hình unit-cost

Mô hình unit-cost tính mỗi phép toán số học cơ bản là một đơn vị thời gian, bất kể giá trị toán học lớn đến đâu. Theo mô hình này:

\[
a+b=O(1),\qquad a<b=O(1)
\]

Đây là mô hình tiện lợi để phân tích cấu trúc thuật toán: số lần cộng, so sánh, đọc cạnh và cập nhật hàng đợi.

Hạn chế là một số có thể cần rất nhiều bit để biểu diễn. Cộng hai số có một triệu bit không có chi phí vật lý tương đương cộng hai số nguyên 32 bit, dù mô hình unit-cost đếm cả hai là một thao tác.

### 2.2. Mô hình word-RAM

Mô hình word-RAM giả định máy thao tác trên các từ có \(w\) bit. Các phép toán cơ bản trên một hoặc một số hằng định từ máy, chẳng hạn cộng, so sánh, dịch bit và truy cập mảng, được xem là \(O(1)\).

Nếu mọi trọng số và khoảng cách đều vừa trong một từ máy, phép cộng và so sánh có thể được xem là \(O(1)\). Nếu một giá trị dài \(L>w\) bit, nó cần nhiều từ:

\[
\left\lceil\frac{L}{w}\right\rceil
\]

Khi đó phép cộng nhiều từ thường tốn:

\[
O\left(\left\lceil\frac{L}{w}\right\rceil\right)
\]

theo cách cộng từng từ với bit nhớ truyền giữa các từ.

Word-RAM phù hợp với nhiều phân tích thuật toán thực tế khi miền giá trị được giới hạn rõ ràng. Cần nêu kích thước từ và chứng minh giá trị trung gian không vượt giới hạn.

### 2.3. Mô hình bit

Mô hình bit đo số thao tác trên bit hoặc chi phí xử lý một số theo độ dài biểu diễn của nó. Nếu số nguyên không âm \(x\) có độ dài:

\[
\ell(x)=\lfloor\log_2 x\rfloor+1
\]

với \(x>0\), thì cộng hai số \(L\)-bit theo thuật toán thông thường cần \(O(L)\) thời gian. So sánh hai số cũng có cận xấu nhất \(O(L)\), vì có thể phải kiểm tra độ dài và nhiều bit từ trái sang phải.

Mô hình bit phù hợp khi trọng số có độ lớn không bị chặn bởi một từ máy, khi dùng số nguyên lớn tùy ý, hoặc khi phân tích thuật toán chính xác trên dữ liệu số học.

## 3. Kích thước biểu diễn của trọng số cạnh

Giả sử trọng số là số nguyên không âm và:

\[
0\leq w(e)\leq W_{\max}
\]

Số bit cần để biểu diễn một trọng số là:

\[
B=\left\lceil\log_2(W_{\max}+1)\right\rceil
\]

Trường hợp \(W_{\max}=0\) cần ít nhất một bit hoặc một quy ước biểu diễn riêng.

Nếu trọng số có thể âm, cần thêm thông tin dấu hoặc dùng biểu diễn số nguyên có dấu. Bậc độ dài bit vẫn là \(O(\log(W_{\max}+1))\) khi \(W_{\max}\) biểu thị độ lớn tuyệt đối.

Nếu trọng số được nhập dưới dạng chuỗi thập phân có \(D\) chữ số, độ dài nhị phân của nó xấp xỉ:

\[
B=\Theta(D)
\]

vì \(\log_2(10^D)=D\log_2 10\). Chuyển đổi chuỗi sang số nguyên chính xác cần đọc toàn bộ chuỗi và có chi phí ít nhất tuyến tính theo số chữ số đầu vào.

### 3.1. Kích thước toàn bộ dữ liệu đồ thị

Giả sử mỗi đỉnh được đánh số từ 0 đến \(V-1\), nên một nhãn đỉnh cần \(O(\log V)\) bit. Mỗi cạnh có hai đầu mút và một trọng số \(B\)-bit. Bỏ qua dấu phân cách và phần tiêu đề, kích thước biểu diễn danh sách cạnh có bậc:

\[
L_{\text{input}}=
O\bigl(V\log V+E(2\log V+B)\bigr)
\]

Nếu chỉ xét riêng các trọng số, tổng số bit cần đọc là \(O(EB)\) khi mọi trọng số có độ dài tối đa \(B\). Một thuật toán phải đọc đầu vào có cận dưới thời gian theo kích thước dữ liệu được mã hóa:

\[
\Omega(L_{\text{input}})
\]

trong mô hình bit nếu phải đọc toàn bộ đầu vào.

Điều này giải thích vì sao chỉ viết \(O(V+E)\) có thể chưa mô tả đầy đủ thời gian khi trọng số có biểu diễn rất dài.

## 4. Tổng trọng số đường đi dài hơn trọng số cạnh

Giả sử đồ thị có trọng số không âm và mỗi cạnh có trọng số không vượt \(W_{\max}\). Nếu tồn tại đường đi ngắn nhất, luôn có thể chọn một đường đi không lặp đỉnh: nếu đường đi lặp một đỉnh, đoạn chu trình có trọng số không âm và có thể bỏ đoạn đó mà không làm tăng tổng trọng số.

Một đường đi đơn có tối đa \(V-1\) cạnh. Vì vậy:

\[
0\leq dist(v)\leq(V-1)W_{\max}
\]

cho mọi khoảng cách hữu hạn từ nguồn trong đồ thị có trọng số không âm.

Nếu mỗi trọng số cần \(B\) bit, khoảng cách có thể cần đến:

\[
L=O(B+\log V)
\]

bit. Phần \(\log V\) xuất hiện vì tổng có thể là tích của \(W_{\max}\) với số cạnh tỷ lệ \(V\).

### 4.1. Ví dụ tràn số 64 bit

Giả sử đồ thị có khoảng một triệu đỉnh và mỗi cạnh có trọng số không vượt \(10^{18}\). Mỗi trọng số riêng lẻ có thể được lưu trong số nguyên có dấu 64 bit, với giá trị lớn nhất xấp xỉ \(9.22\times10^{18}\).

Nhưng một đường đi đơn có thể gồm gần một triệu cạnh. Tổng trọng số có thể đạt cỡ:

\[
10^6\times10^{18}=10^{24}
\]

Giá trị này vượt xa giới hạn số nguyên có dấu 64 bit. Vì vậy, việc lưu trọng số cạnh trong 64 bit không chứng minh rằng lưu khoảng cách trong 64 bit là an toàn.

### 4.2. Trọng số âm

Nếu có cạnh âm nhưng không có chu trình âm có thể đạt được, một đường đi ngắn nhất hữu hạn vẫn có thể chọn là đường đi đơn: mọi chu trình có tổng trọng số không âm và có thể bỏ đi. Nếu:

\[
|w(e)|\leq W_{\max}
\]

thì độ lớn tổng trọng số của một đường đi đơn bị chặn bởi:

\[
|w(P)|\leq(V-1)W_{\max}
\]

Do đó, độ dài bit của khoảng cách hữu hạn vẫn là \(O(B+\log V)\). Nếu có chu trình âm đạt được từ nguồn và có thể đi tới đích, khoảng cách ngắn nhất không hữu hạn dưới; không có một số bit hữu hạn nào biểu diễn giá trị đó.

## 5. Chi phí cộng và so sánh số nguyên lớn

Giả sử hai số nguyên không âm có nhiều nhất \(L\) bit.

### 5.1. Phép cộng

Thuật toán cộng nhị phân thông thường xử lý từng bit từ phải sang trái, duy trì bit nhớ:

\[
T_{\text{add}}(L)=O(L)
\]

Đây là cận đủ dùng cho phân tích cơ bản. Nếu số nằm gọn trong một từ máy \(w\)-bit, phép cộng phần cứng thường là \(O(1)\). Nếu số chiếm \(q\) từ, chi phí cộng là \(O(q)\), tức \(O(\lceil L/w\rceil)\).

### 5.2. Phép so sánh

So sánh hai số nguyên có dấu thường kiểm tra dấu, độ dài hoặc các từ có ý nghĩa cao trước, rồi xác định quan hệ. Trong trường hợp xấu nhất, cần xét một số lượng bit tỷ lệ với \(L\):

\[
T_{\text{compare}}(L)=O(L)
\]

So sánh có thể dừng sớm nếu hai số khác nhau ở bit có ý nghĩa cao, nhưng phân tích xấu nhất không thể giả định điều đó.

### 5.3. Cập nhật khoảng cách

Một phép nới lỏng cạnh trong thuật toán đường đi ngắn nhất thường thực hiện:

\[
candidate=dist[u]+w(u,v)
\]

rồi kiểm tra:

\[
candidate<dist[v]
\]

Nếu khoảng cách và trọng số có tối đa \(L\) bit, phép nới lỏng cần \(O(L)\) thời gian cho cộng và so sánh trong mô hình bit, chưa tính truy cập hàng đợi ưu tiên.

## 6. Dijkstra dưới giả định phép toán hằng số

Dijkstra áp dụng cho đồ thị có trọng số không âm. Với danh sách kề và hàng đợi ưu tiên heap nhị phân, một cận phổ biến là:

\[
T_{\text{Dijkstra}}=
O((V+E)\log V)
\]

trong mô hình mỗi phép cộng, so sánh khóa và cập nhật khóa có chi phí \(O(1)\). Cận cụ thể phụ thuộc cách cài đặt heap và thao tác giảm khóa; với lazy deletion, số mục đưa vào heap có thể tỷ lệ với \(E\), và biểu thức thường được viết theo \(\log E\), tương đương \(O(\log V)\) với đồ thị đơn.

Nếu các khoảng cách có tối đa \(L\) bit, phép cộng và so sánh số có thể tốn \(O(L)\). Một phép nới lỏng cạnh có một phép cộng và một phép so sánh; thao tác heap có thể thực hiện \(O(\log V)\) lần so sánh khóa. Do đó, một mô hình bit đơn giản cho cận:

\[
T_{\text{Dijkstra,bit}}
=O\bigl((V+E)\log V\cdot L\bigr)
\]

với giả định các phép truy cập đồ thị, thao tác chỉ số và các cập nhật khác có chi phí hằng số. Nếu cần tính chi phí đọc và phân tích trọng số đầu vào, cộng thêm \(O(EB)\) hoặc kích thước bit thực tế của toàn bộ đầu vào.

Nếu trọng số và khoảng cách đều vừa trong một từ máy, \(L\leq w\), mô hình word-RAM đưa ta trở lại cận thao tác:

\[
O((V+E)\log V)
\]

### 6.1. Thành phần nào bị ảnh hưởng?

- Quét danh sách kề vẫn xét \(O(E)\) mục cạnh.
- Mỗi lần cộng trọng số với khoảng cách có chi phí phụ thuộc \(L\).
- So sánh khoảng cách trong heap có thể cần \(O(L)\).
- Mỗi đỉnh lưu khoảng cách cần \(O(L)\) bit.
- Mỗi mục heap có thể giữ một khóa khoảng cách dài \(L\) bit.

Vì vậy, kích thước trọng số ảnh hưởng cả thời gian số học lẫn bộ nhớ lưu khóa, không chỉ một dòng cộng trong phép nới lỏng.

## 7. Bellman-Ford và chi phí số học

Bellman-Ford lặp qua các cạnh tối đa \(V-1\) vòng để nới lỏng khoảng cách, sau đó có thể chạy thêm một lượt để phát hiện chu trình âm đạt được.

Với danh sách cạnh, số phép nới lỏng tối đa là \(O(VE)\). Trong mô hình unit-cost:

\[
T_{\text{Bellman-Ford}}=O(VE)
\]

Trong mô hình bit, nếu các giá trị khoảng cách có tối đa \(L\) bit và mỗi phép nới lỏng cần cộng cùng so sánh:

\[
T_{\text{Bellman-Ford,bit}}=O(VE L)
\]

Đây là cận bảo thủ cho các phép số học và so sánh. Nếu thuật toán dừng sớm vì một vòng không có cập nhật, thời gian trên một đầu vào cụ thể có thể thấp hơn; cận xấu nhất vẫn cần xét đủ số vòng.

Bellman-Ford cho phép cạnh âm, nhưng nếu có chu trình âm đạt được từ nguồn, thuật toán phải phát hiện rằng không tồn tại khoảng cách hữu hạn cho các đỉnh chịu ảnh hưởng. Không nên để phép cộng tiếp tục tràn số hoặc dùng một giá trị sentinel hữu hạn mà không có quy tắc riêng cho trạng thái vô cực.

## 8. Floyd-Warshall và ma trận khoảng cách

Floyd-Warshall tính đường đi ngắn nhất giữa mọi cặp đỉnh bằng cập nhật:

\[
d[i][j]\leftarrow
\min\bigl(d[i][j],d[i][k]+d[k][j]\bigr)
\]

Ba vòng lặp qua các đỉnh tạo ra:

\[
T_{\text{Floyd-Warshall}}=O(V^3)
\]

trong mô hình phép cộng và so sánh hằng số.

Nếu khoảng cách có tối đa \(L\) bit, cận bit cho phần số học là:

\[
T_{\text{Floyd-Warshall,bit}}=O(V^3L)
\]

Ma trận khoảng cách có \(V^2\) phần tử. Nếu mỗi phần tử cần \(L\) bit, bộ nhớ lưu khoảng cách là:

\[
M_{\text{distance}}=O(V^2L)\text{ bit}
\]

ngoài chi phí cấu trúc chỉ số và phần dữ liệu khác.

Khi có trọng số âm, Floyd-Warshall có thể xử lý nếu không có chu trình âm gây ra khoảng cách không bị chặn dưới. Các ô biểu diễn không có đường đi phải được xử lý riêng; không được cộng sentinel vô cực với trọng số như thể đó là số nguyên thông thường.

## 9. Bộ nhớ của trọng số và khoảng cách

Giả sử mỗi trọng số cạnh cần tối đa \(B\) bit, mỗi khoảng cách hữu hạn cần tối đa \(L=O(B+\log V)\) bit.

Với danh sách kề, bộ nhớ trọng số và đầu mút có bậc:

\[
M_{\text{graph}}=
O\bigl(E(2\log V+B)+V\log V\bigr)\text{ bit}
\]

Biểu thức này mô tả dữ liệu được mã hóa; cách triển khai thực tế còn có overhead của con trỏ, đối tượng, căn chỉnh bộ nhớ và dung lượng dự phòng.

Một mảng khoảng cách cho \(V\) đỉnh cần:

\[
M_{\text{dist}}=O(VL)\text{ bit}
\]

Một heap có thể chứa \(O(V)\) mục trong cài đặt giảm khóa, hoặc nhiều mục hơn với lazy deletion; mỗi khóa khoảng cách có thể cần \(L\) bit. Vì vậy, khi phân tích bộ nhớ của thuật toán đường đi ngắn nhất, phải tính độ dài khóa chứ không chỉ số lượng mục.

## 10. Tràn số và giá trị vô cực

Tràn số xảy ra khi kết quả toán học nằm ngoài miền biểu diễn của kiểu số. Với số nguyên có dấu \(q\) bit theo biểu diễn bù hai, miền thường là:

\[
-2^{q-1}\leq x\leq2^{q-1}-1
\]

Nếu cộng hai giá trị vượt giới hạn, ngôn ngữ hoặc môi trường có thể báo lỗi, cho kết quả bao vòng, hoặc thể hiện hành vi không được bảo đảm tùy kiểu và ngôn ngữ.

### 10.1. Ví dụ sai khi cộng INF với trọng số

Nhiều cài đặt dùng một hằng số lớn INF để biểu diễn chưa có đường đi. Nếu thực hiện:

~~~text
candidate = dist[u] + weight(u, v)
~~~

ngay cả khi dist[u] là INF, phép cộng có thể vượt miền số. Cách an toàn là kiểm tra trạng thái hữu hạn trước:

~~~text
if dist[u] is finite:
    candidate = checked_add(dist[u], weight(u, v))
    if candidate < dist[v]:
        dist[v] = candidate
~~~

Hàm checked_add cần phát hiện kết quả vượt miền biểu diễn. Nếu dùng số nguyên lớn tùy ý, phép cộng có thể mở rộng số bit thay vì tràn, nhưng chi phí thời gian và bộ nhớ tăng theo độ dài số.

### 10.2. Chọn INF

Nếu dùng một sentinel số nguyên hữu hạn, phải bảo đảm:

- INF lớn hơn mọi khoảng cách hữu hạn có thể xuất hiện.
- INF không được cộng với trọng số theo cách gây tràn.
- So sánh và cập nhật phân biệt đúng trạng thái không có đường đi.
- Giá trị sentinel không thể bị nhầm với một khoảng cách hợp lệ.

Một lựa chọn tốt hơn trong nhiều thiết kế là biểu diễn riêng trạng thái UNREACHABLE thay vì dựa hoàn toàn vào một số hữu hạn. Khi đó, phép cộng chỉ thực hiện trên khoảng cách hữu hạn.

## 11. Trọng số thập phân và số dấu phẩy động

Trọng số thực tế có thể được nhập như 1,25 hoặc 0,075. Có hai cách biểu diễn phổ biến.

### 11.1. Số thập phân có số chữ số cố định

Nếu mọi trọng số có tối đa hai chữ số sau dấu thập phân, có thể nhân với 100 và lưu thành số nguyên:

- 1,25 được lưu thành 125.
- 0,075 không thể biểu diễn chính xác với thang 100; cần thang 1000 nếu có ba chữ số thập phân.

Khi dùng thang \(10^p\), cần xác định \(p\) đủ lớn để biểu diễn chính xác đơn vị nhỏ nhất. Phép cộng số nguyên giữ tính chính xác, nhưng giới hạn giá trị phải tính trên đơn vị đã nhân.

### 11.2. Số dấu phẩy động nhị phân

Số dấu phẩy động có độ rộng cố định, chẳng hạn 32 hoặc 64 bit, thường được cộng và so sánh trong thời gian \(O(1)\) trên phần cứng thông dụng. Tuy nhiên, không phải mọi số thập phân đều có biểu diễn nhị phân chính xác. Sai số làm tròn có thể tích lũy qua nhiều phép cộng.

Trong thuật toán đường đi ngắn nhất, sai số có thể ảnh hưởng đến phép so sánh hai đường đi có tổng gần bằng nhau. Một thuật toán có thể chọn đường khác nếu chênh lệch nhỏ hơn sai số biểu diễn.

Do đó, mô hình số dấu phẩy động có chi phí thao tác hằng số nhưng ngữ nghĩa số học là xấp xỉ. Phân tích độ phức tạp không tự chứng minh kết quả số học chính xác.

## 12. Phân số chính xác và số học tùy ý

Nếu trọng số là phân số \(p/q\), có thể lưu tử số và mẫu số dưới dạng số nguyên. Khi cộng:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd}
\]

Độ dài tử số và mẫu số có thể tăng sau nhiều phép cộng nếu không rút gọn phân số. Việc tính gcd để rút gọn cũng có chi phí phụ thuộc độ dài số.

Nếu mọi trọng số có mẫu số chung \(Q\), có thể nhân tất cả trọng số với \(Q\) để chuyển về số nguyên, miễn là phép nhân không làm kích thước biểu diễn vượt giới hạn. Nếu mẫu số không có cấu trúc chung thuận tiện, số học phân số chính xác có thể đắt hơn đáng kể so với phép cộng số nguyên cố định.

Với số nguyên lớn tùy ý, độ dài số trung gian phải được theo dõi. Một phép cộng hai số \(L\)-bit thường là \(O(L)\), còn phép nhân hoặc gcd có các cận riêng phức tạp hơn. Bài học này tập trung vào cộng và so sánh, nhưng cùng nguyên tắc kích thước đầu vào áp dụng cho các phép toán số học khác.

## 13. Phân tích chi phí theo số bit trong một phép nới lỏng

Giả sử:

- Đồ thị có \(V\) đỉnh, \(E\) cạnh.
- Mỗi trọng số có tối đa \(B\) bit.
- Mỗi khoảng cách hữu hạn có tối đa \(L=O(B+\log V)\) bit.
- Phép cộng và so sánh hai số \(L\)-bit có chi phí \(O(L)\).

Một phép nới lỏng:

\[
candidate=dist[u]+w(u,v)
\]

và kiểm tra candidate có nhỏ hơn dist[v] không, tốn \(O(L)\) thời gian số học.

Nếu thuật toán thực hiện \(R\) phép nới lỏng và \(C\) phép so sánh khóa trong heap, tổng chi phí số học có thể chặn bởi:

\[
O((R+C)L)
\]

Đây là cách tách rõ phần điều khiển cấu trúc dữ liệu khỏi phần xử lý số. Sau đó thay \(R,C\) bằng số thao tác của thuật toán cụ thể:

- Dijkstra với heap nhị phân: \(R=O(E)\), \(C=O((V+E)\log V)\).
- Bellman-Ford: \(R=O(VE)\), không cần heap ưu tiên.
- Floyd-Warshall: \(R=O(V^3)\) phép cộng và so sánh.

Các công thức bit này giả sử trọng số và khoảng cách có độ dài tối đa \(L\) trong suốt quá trình. Nếu biểu diễn cho phép số trung gian dài hơn, phải dùng cận lớn nhất thực tế.

## 14. Cận độ dài khoảng cách và trường hợp không có giới hạn trọng số

Nếu trọng số được giới hạn bởi \(W_{\max}\), ta có thể suy ra \(L=O(B+\log V)\). Nếu đề bài không giới hạn độ lớn trọng số, không thể xem \(B\) là hằng số.

Ví dụ, đầu vào có thể chứa một trọng số với hàng triệu bit. Khi đó:

- Đọc trọng số cần thời gian tuyến tính theo số bit.
- Lưu trọng số cần bộ nhớ tuyến tính theo số bit.
- Cộng và so sánh cần thời gian phụ thuộc độ dài.
- Các khóa trong heap có thể mang theo các giá trị rất lớn.

Không có thuật toán nào đọc chính xác một trọng số tùy ý dài \(B\) bit trong thời gian \(o(B)\) nếu đầu vào được cung cấp dưới dạng chuỗi bit và phải đọc hết giá trị đó. Vì vậy, độ phức tạp theo bit phản ánh một giới hạn thông tin cơ bản của bài toán.

## 15. Tối ưu biểu diễn trọng số

Một số lựa chọn có thể giảm chi phí thực tế hoặc làm rõ bảo đảm:

- Dùng kiểu số nguyên đủ rộng sau khi chứng minh cận trên của tổng đường đi.
- Dùng số nguyên lớn tùy ý nếu giá trị không thể bị chặn trong một từ máy.
- Chuyển số thập phân có độ chính xác cố định sang số nguyên theo đơn vị nhỏ nhất.
- Chuẩn hóa hoặc rút gọn phân số khi điều đó làm giảm độ dài số trung gian.
- Tách trạng thái không có đường đi khỏi giá trị số INF.
- Kiểm tra tràn trước phép cộng hoặc dùng phép cộng có kiểm tra.
- Lưu trọng số theo kiểu gọn nếu miền giá trị cho phép, nhưng không ép khoảng cách vào kiểu nhỏ hơn cận toán học.

Tối ưu biểu diễn phải giữ đúng ngữ nghĩa. Chẳng hạn, làm tròn trọng số để đưa vào số nguyên có thể thay đổi thứ tự hai đường đi gần bằng nhau; đó là thay đổi bài toán, không chỉ là tối ưu hiệu năng.

## 16. Mô hình hóa cận số học cho một thuật toán đường đi

Trước khi chọn kiểu số hoặc viết phân tích, hãy xác định:

1. Trọng số là số nguyên, số thập phân, số thực hay phân số?
2. Trọng số có âm không?
3. Độ lớn tối đa của một trọng số là bao nhiêu?
4. Đường đi hữu hạn có thể chứa tối đa bao nhiêu cạnh?
5. Có chu trình âm hay trạng thái không có khoảng cách hữu hạn không?
6. Tổng trọng số lớn nhất hoặc độ lớn tuyệt đối lớn nhất là bao nhiêu?
7. Giá trị trung gian cần bao nhiêu bit?
8. Mô hình tính toán coi phép cộng/so sánh là \(O(1)\) trong điều kiện nào?
9. Có kiểm tra tràn và xử lý INF an toàn không?
10. Số lần cộng và so sánh của thuật toán là bao nhiêu?

Ví dụ, với Dijkstra trên trọng số nguyên không âm:

\[
L=O\left(\log\left(VW_{\max}+1\right)\right)
\]

Sau đó, nếu dùng heap nhị phân:

\[
T_{\text{bit}}=
O\left((V+E)\log V\cdot
\log(VW_{\max}+1)\right)
\]

trong mô hình bit cơ bản, cộng chi phí đọc và mã hóa đầu vào nếu chưa được tính. Nếu \(W_{\max}\) và \(V\) đủ nhỏ để mọi khoảng cách nằm trong một từ máy, ta có thể dùng cận unit-cost tương ứng.

## 17. Ví dụ hoàn chỉnh: chọn kiểu khoảng cách

Giả sử đồ thị có \(V=200\,000\) đỉnh, trọng số không âm và mỗi cạnh có trọng số nguyên không vượt \(10^{12}\).

Một đường đi ngắn nhất có thể chọn đơn, nên có tối đa \(V-1\) cạnh. Tổng trọng số tối đa bị chặn bởi:

\[
(200\,000-1)\times10^{12}
<2\times10^{17}
\]

Giá trị này nhỏ hơn giới hạn trên của số nguyên có dấu 64 bit, xấp xỉ \(9.22\times10^{18}\). Trong mô hình dữ liệu và giả định đã nêu, 64 bit đủ cho khoảng cách hữu hạn.

Nhưng nếu \(V=20\,000\,000\) với cùng giới hạn trọng số:

\[
(20\,000\,000-1)\times10^{12}
\approx2\times10^{19}
\]

Giá trị này vượt giới hạn số nguyên có dấu 64 bit. Kiểu lưu trọng số cạnh vẫn có thể đủ, nhưng kiểu lưu khoảng cách phải rộng hơn hoặc dùng số nguyên lớn.

Ví dụ cho thấy cận kiểu số phải được tính từ số cạnh tối đa của đường đi, không chỉ từ giới hạn của một cạnh.

## 18. Đo thực nghiệm và kiểm tra số học

Khi đánh giá hiệu năng của thuật toán đồ thị có trọng số, nên đo riêng:

- Thời gian đọc và phân tích trọng số đầu vào.
- Thời gian chuyển đổi chuỗi sang kiểu số.
- Số phép cộng và so sánh được thực hiện.
- Độ dài bit trung bình và lớn nhất của khoảng cách.
- Thời gian thao tác heap hoặc cấu trúc ưu tiên.
- Bộ nhớ của trọng số cạnh, khoảng cách và khóa trong heap.
- Số lần phép cộng bị kiểm tra tràn hoặc số lần mở rộng số nguyên lớn.

Nên thử nhiều nhóm dữ liệu:

- Trọng số nhỏ vừa một từ máy.
- Trọng số gần giới hạn kiểu số.
- Đường đi có nhiều cạnh khiến tổng lớn hơn từng trọng số.
- Trọng số thập phân gần nhau khiến phép so sánh nhạy với sai số.
- Dữ liệu có cạnh âm nếu thuật toán được thiết kế để hỗ trợ.

Đo thực nghiệm giúp xác định chi phí hằng số và ảnh hưởng thư viện số học, nhưng không thay thế chứng minh cận bit hoặc chứng minh kiểu số không tràn.

## 19. Những lỗi thường gặp

- **Xem mọi phép cộng là \(O(1)\).** Điều này cần giả định giá trị vừa trong từ máy; số nguyên lớn có chi phí theo số bit.
- **Chỉ xét độ dài trọng số cạnh.** Tổng đường đi có thể cần thêm \(O(\log V)\) bit.
- **Cho rằng trọng số vừa 64 bit thì khoảng cách cũng vừa 64 bit.** Cần nhân cận trọng số với số cạnh tối đa của đường đi.
- **Dùng INF rồi cộng như số thường.** Có thể gây tràn hoặc biến trạng thái không đạt được thành giá trị hữu hạn sai.
- **Không phân biệt thời gian số học và số thao tác cấu trúc.** Heap có thể thực hiện nhiều phép so sánh khóa, mỗi phép so sánh số lớn có chi phí riêng.
- **Bỏ qua chi phí đọc chuỗi số.** Trọng số dài cần thời gian đọc và phân tích tỷ lệ với kích thước mã hóa.
- **Coi số dấu phẩy động là số thực chính xác.** Phép toán hằng số không loại bỏ sai số làm tròn.
- **Dùng phân số chính xác mà không xét độ dài tử và mẫu.** Kích thước số trung gian có thể tăng qua nhiều phép cộng.
- **Áp dụng Dijkstra cho cạnh âm.** Cận thời gian không sửa được giả định thuật toán sai; phải chọn thuật toán đúng với điều kiện trọng số.
- **Bỏ qua chu trình âm.** Khi khoảng cách không bị chặn dưới, không tồn tại một giá trị hữu hạn để lưu.
- **Dùng cận unit-cost cho mọi đầu vào tùy ý.** Cần nêu miền giá trị hoặc mô hình bit tương ứng.

## 20. Bài tập tự luyện

**Bài 1.** Trọng số cạnh là số nguyên không âm không vượt \(10^9\). Đồ thị có \(V=10^6\) đỉnh. Hãy ước lượng số bit cần cho một khoảng cách ngắn nhất hữu hạn trong trường hợp xấu nhất.

**Gợi ý đáp án:** Đường đi đơn có tối đa \(V-1\) cạnh. Tổng không vượt xấp xỉ \(10^6\times10^9=10^{15}\). Giá trị này cần khoảng 50 bit vì \(2^{49}<10^{15}<2^{50}\). Cận tổng quát là \(O(B+\log V)\).

**Bài 2.** Vì sao cận Dijkstra \(O((V+E)\log V)\) chưa phải lúc nào cũng là cận thời gian theo mô hình bit?

**Gợi ý đáp án:** Cận này đếm phép cộng, so sánh khóa và thao tác heap như các thao tác hằng số. Nếu khoảng cách có \(L\) bit, cộng và so sánh có thể tốn \(O(L)\), còn mỗi thao tác heap có thể thực hiện \(O(\log V)\) phép so sánh khóa. Cần nhân thêm yếu tố độ dài số thích hợp.

**Bài 3.** Một cạnh có trọng số 64 bit nhưng đường đi gồm 100.000 cạnh. Điều gì cần kiểm tra trước khi dùng số nguyên có dấu 64 bit cho khoảng cách?

**Gợi ý đáp án:** Cần tính cận trên tổng trọng số của đường đi đơn, chẳng hạn \((V-1)W_{\max}\), rồi so sánh với giới hạn kiểu số. Giới hạn của một cạnh không đủ để chứng minh tổng không tràn.

**Bài 4.** Nêu một khác biệt giữa dùng số dấu phẩy động và dùng số nguyên theo đơn vị nhỏ nhất cho trọng số tiền tệ có hai chữ số thập phân.

**Gợi ý đáp án:** Số dấu phẩy động có phép cộng hằng số trên phần cứng nhưng có thể phát sinh sai số biểu diễn và làm tròn. Nhân số tiền với 100 để lưu thành số nguyên có thể biểu diễn chính xác các giá trị có tối đa hai chữ số thập phân, nhưng phải kiểm tra giới hạn tổng và kiểu số nguyên.

## Kết luận

Giả định phép cộng và so sánh trọng số \(O(1)\) chỉ phù hợp khi giá trị nằm trong một hoặc một số hằng định từ máy. Với số nguyên lớn hoặc biểu diễn chính xác tùy ý, chi phí số học phụ thuộc số bit. Đường đi có thể cộng dồn đến \((V-1)W_{\max}\), nên khoảng cách cần nhiều bit hơn trọng số cạnh. Vì vậy, phân tích Dijkstra, Bellman-Ford và Floyd-Warshall cần kết hợp số lần thao tác với độ dài số trung gian; phân tích bộ nhớ cũng phải tính số bit của trọng số, khoảng cách và khóa ưu tiên. Chọn kiểu số an toàn, xử lý riêng vô cực và kiểm tra tràn là một phần của tính đúng đắn, không chỉ là chi tiết triển khai.
