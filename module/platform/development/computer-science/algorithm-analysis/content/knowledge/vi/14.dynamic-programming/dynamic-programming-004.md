# Đếm cạnh của đồ thị phụ thuộc khi số chuyển không đều

Trong quy hoạch động, một trạng thái thường được tính từ một số trạng thái trước đó. Số trạng thái phụ thuộc không nhất thiết giống nhau ở mọi nơi: có trạng thái chỉ cần một kết quả trước, có trạng thái cần kết hợp hàng chục kết quả, và có trạng thái không có trạng thái tiền nhiệm nào. Nếu chỉ lấy số trạng thái nhân với số chuyển tối đa của một trạng thái, ta có thể thu được một cận quá lỏng. Nếu giả định mỗi trạng thái luôn có cùng số chuyển, ta có thể bỏ sót trường hợp xấu.

Một cách phân tích chính xác là biểu diễn các phụ thuộc giữa trạng thái bằng một đồ thị có hướng không chu trình. Mỗi đỉnh đại diện cho một trạng thái quy hoạch động; mỗi cạnh biểu diễn một quan hệ phụ thuộc hoặc một phép chuyển hợp lệ. Khi số cạnh đi vào từng đỉnh không đều, tổng số lần xử lý chuyển được tính bằng tổng bậc vào của tất cả đỉnh:

\[
E=\sum_{v\in\mathcal V}\deg^-(v).
\]

Nếu mỗi đỉnh và mỗi cạnh được xử lý trong thời gian hằng số, thời gian đánh giá toàn bộ quy hoạch động là \(\Theta(V+E)\). Kết quả này giúp mô tả đúng cả đồ thị thưa lẫn đồ thị dày, đồng thời làm rõ vì sao số ứng viên được kiểm tra khi sinh cạnh có thể khiến thời gian thực tế lớn hơn số cạnh hợp lệ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô hình hóa trạng thái và quan hệ phụ thuộc của quy hoạch động thành một đồ thị có hướng.
- Giải thích vì sao đồ thị phụ thuộc thường phải là DAG để tính trạng thái theo thứ tự topo.
- Phân biệt số đỉnh, số cạnh, bậc vào, bậc ra và số chuyển được xét tại mỗi trạng thái.
- Tính tổng số cạnh bằng tổng bậc vào hoặc tổng bậc ra.
- Suy ra thời gian \(\Theta(V+E)\) khi mỗi trạng thái và mỗi cạnh được xử lý trong thời gian hằng số.
- Phân tích trường hợp số chuyển không đều bằng tổng \(\sum_v k(v)\), thay vì giả định một số chuyển cố định.
- Phân biệt cạnh hợp lệ với ứng viên chuyển đã kiểm tra khi xây dựng đồ thị.
- So sánh biểu diễn danh sách kề và ma trận kề.
- Phân tích bộ nhớ lưu trạng thái, danh sách cạnh và dữ liệu phụ trợ.
- Áp dụng cách đếm cạnh vào đếm đường đi trên DAG và dãy con tăng dài nhất.
- Nhận biết ảnh hưởng của cạnh trùng, phép gộp trạng thái và chi phí xử lý trên mỗi cạnh.

## 2. Trạng thái quy hoạch động và đồ thị phụ thuộc

Quy hoạch động chia một bài toán thành các trạng thái nhỏ hơn. Mỗi trạng thái lưu kết quả của một bài toán con; trạng thái hiện tại được tính từ kết quả của một số trạng thái phụ thuộc.

Ta biểu diễn các quan hệ này bằng đồ thị có hướng:

\[
G=(\mathcal V,\mathcal E).
\]

Trong đó:

- \(\mathcal V\) là tập các trạng thái cần tính.
- \(\mathcal E\) là tập các cạnh phụ thuộc.
- \(V=|\mathcal V|\) là số trạng thái.
- \(E=|\mathcal E|\) là số quan hệ phụ thuộc được biểu diễn.

Để thống nhất hướng cạnh trong bài học, ta dùng quy ước:

\[
u\to v
\]

nghĩa là trạng thái \(v\) cần kết quả của trạng thái \(u\). Vì vậy \(u\) phải được tính trước \(v\).

Một cạnh có thể biểu diễn một phép chuyển hợp lệ từ trạng thái tiền nhiệm \(u\) đến trạng thái hiện tại \(v\). Nếu nhiều lựa chọn khác nhau cùng dùng một trạng thái tiền nhiệm, cần xác định chúng là một quan hệ phụ thuộc hay nhiều chuyển riêng biệt; vấn đề này sẽ được phân tích ở phần 8.

### 2.1. Ví dụ nhỏ

Giả sử có năm trạng thái \(s,a,b,c,d\) và các phụ thuộc:

\[
s\to a,\quad s\to b,\quad
a\to c,\quad b\to c,
\]

\[
a\to d,\quad b\to d,\quad c\to d.
\]

Đồ thị có:

\[
V=5,\qquad E=7.
\]

Bậc vào của các đỉnh lần lượt là:

| Trạng thái | Các trạng thái tiền nhiệm | Bậc vào |
|---|---|---:|
| \(s\) | Không có | 0 |
| \(a\) | \(s\) | 1 |
| \(b\) | \(s\) | 1 |
| \(c\) | \(a,b\) | 2 |
| \(d\) | \(a,b,c\) | 3 |
| **Tổng** | | **7** |

Ta thấy số phụ thuộc của mỗi trạng thái không đều. Tổng bậc vào vẫn bằng tổng số cạnh:

\[
0+1+1+2+3=7=E.
\]

### 2.2. Vì sao đồ thị phải không chu trình?

Nếu trạng thái \(v\) phụ thuộc vào \(u\), ta cần tính \(u\) trước \(v\). Nếu có một chu trình:

\[
v_1\to v_2\to\cdots\to v_k\to v_1,
\]

thì mỗi trạng thái lại cần một trạng thái chưa được tính trong chính chu trình đó. Không tồn tại thứ tự topo để tính lần lượt các trạng thái theo quy tắc thông thường.

Vì vậy, quy hoạch động trên DAG phù hợp với các bài toán có quan hệ phụ thuộc tiến triển theo một thứ tự giảm hoặc tăng rõ ràng. Chẳng hạn, nếu mỗi chuyển làm giảm tổng chỉ số, số phần tử còn lại hoặc một đại lượng đo không âm, chu trình phụ thuộc sẽ không thể xuất hiện.

Nếu đồ thị có chu trình, cần một mô hình khác như thành phần liên thông mạnh, quy hoạch động trên đồ thị co, hoặc thuật toán lặp tìm điểm bất động; không thể áp dụng trực tiếp cách tính topo của DAG.

## 3. Đếm chuyển khi số phụ thuộc không đều

Với mỗi trạng thái \(v\), gọi:

\[
k(v)=\deg^-(v)
\]

là số trạng thái tiền nhiệm mà công thức của \(v\) cần xem xét.

Nếu một trạng thái không có tiền nhiệm, \(k(v)=0\). Nếu nó phụ thuộc vào ba trạng thái, \(k(v)=3\). Tổng số cạnh là:

\[
E=\sum_{v\in\mathcal V}k(v).
\]

Đây là công thức quan trọng nhất khi số chuyển không đều.

### 3.1. Từ số chuyển từng trạng thái đến tổng số cạnh

Giả sử có \(V\) trạng thái. Thay vì giả định mọi trạng thái có cùng \(k\) chuyển, ta ghi riêng:

\[
k(v_1),k(v_2),\ldots,k(v_V).
\]

Tổng số lần xử lý cạnh là:

\[
E=k(v_1)+k(v_2)+\cdots+k(v_V).
\]

Nếu mỗi trạng thái cần \(O(1)\) thời gian để khởi tạo và mỗi cạnh cần \(O(1)\) thời gian để xét, tổng thời gian là:

\[
T(V,E)=O(V+E).
\]

Số hạng \(V\) tính chi phí khởi tạo và xử lý từng trạng thái. Số hạng \(E\) tính chi phí duyệt và xử lý từng quan hệ phụ thuộc. Nếu thuật toán thực sự phải xử lý mọi trạng thái và mọi cạnh, với chi phí mỗi lần bị chặn dưới bởi một hằng số dương, cận chặt là \(\Theta(V+E)\).

### 3.2. Ví dụ số chuyển thay đổi theo trạng thái

Giả sử có sáu trạng thái với số tiền nhiệm lần lượt là:

\[
k(v_1)=0,\quad k(v_2)=1,\quad k(v_3)=1,
\]

\[
k(v_4)=2,\quad k(v_5)=4,\quad k(v_6)=7.
\]

Khi đó:

\[
E=0+1+1+2+4+7=15.
\]

Nếu mỗi trạng thái có một lần khởi tạo hằng số và mỗi cạnh được xử lý một lần, tổng số đơn vị công việc tỷ lệ với:

\[
V+E=6+15=21.
\]

Không cần một số chuyển cố định cho từng trạng thái để tính được tổng.

### 3.3. Dùng bậc trung bình và bậc lớn nhất

Bậc vào trung bình là:

\[
\overline{k}=\frac EV.
\]

Do đó:

\[
E=V\overline{k}.
\]

Nếu biết mỗi trạng thái có không quá \(K\) tiền nhiệm:

\[
k(v)\le K,
\]

thì:

\[
E\le VK.
\]

Suy ra:

\[
T(V,E)=O(V+VK)=O(V(1+K)).
\]

Nhưng nếu chỉ biết bậc lớn nhất \(K\), cận \(O(V+VK)\) có thể lỏng. Bậc trung bình hoặc tổng bậc thực tế thường mô tả chính xác hơn. Ví dụ, một trạng thái có \(V-1\) tiền nhiệm nhưng tất cả trạng thái còn lại chỉ có tối đa một tiền nhiệm thì tổng cạnh vẫn chỉ là \(O(V)\), không phải \(O(V^2)\).

## 4. Định lý đếm cạnh

**Mệnh đề.** Với đồ thị có hướng hữu hạn \(G=(\mathcal V,\mathcal E)\), tổng bậc vào của tất cả đỉnh bằng số cạnh:

\[
\boxed{\sum_{v\in\mathcal V}\deg^-(v)=E}.
\]

Tương tự:

\[
\boxed{\sum_{v\in\mathcal V}\deg^+(v)=E}.
\]

**Giải thích.** Mỗi cạnh có đúng một đầu cuối và một đầu đầu. Khi cộng bậc vào của tất cả đỉnh, mỗi cạnh được đếm đúng một lần tại đầu cuối của nó. Khi cộng bậc ra, mỗi cạnh cũng được đếm đúng một lần tại đầu đầu.

Mệnh đề không yêu cầu bậc các đỉnh bằng nhau. Nó vẫn đúng khi có đỉnh bậc 0, đỉnh bậc lớn, hoặc phân bố bậc rất lệch.

### 4.1. Hệ quả cho quy hoạch động

Nếu trạng thái \(v\) cần kết hợp kết quả từ tất cả trạng thái tiền nhiệm, số lần kết hợp trên toàn bộ các trạng thái là:

\[
\sum_{v\in\mathcal V}k(v)=E.
\]

Nếu mỗi lần kết hợp tốn \(O(1)\), phần công việc duyệt chuyển là \(O(E)\). Cộng thêm chi phí xử lý các trạng thái:

\[
T(V,E)=O(V+E).
\]

Nếu mỗi trạng thái bắt buộc được khởi tạo và mỗi cạnh hợp lệ đều phải được xét, cận dưới tương ứng là \(\Omega(V+E)\). Khi đó:

\[
\boxed{T(V,E)=\Theta(V+E)}.
\]

Cận dưới này áp dụng cho cách tính tổng quát cần đọc mọi trạng thái và mọi cạnh liên quan. Nếu bài toán có cấu trúc đặc biệt cho phép bỏ qua nhiều phụ thuộc hoặc rút gọn công thức, cần phân tích thuật toán rút gọn riêng.

## 5. Tính quy hoạch động theo thứ tự topo

Một DAG có thứ tự topo sao cho với mọi cạnh \(u\to v\), đỉnh \(u\) xuất hiện trước \(v\). Tính trạng thái theo thứ tự này bảo đảm mọi giá trị tiền nhiệm đã sẵn sàng khi cần tính trạng thái hiện tại.

Có thể dùng thuật toán Kahn để tìm thứ tự topo:

1. Tính bậc vào của mỗi đỉnh.
2. Đưa tất cả đỉnh có bậc vào bằng 0 vào hàng đợi.
3. Lấy một đỉnh ra và thêm nó vào thứ tự topo.
4. Với mỗi cạnh đi ra từ đỉnh đó, giảm bậc vào của đỉnh đích.
5. Khi bậc vào của một đỉnh về 0, đưa đỉnh đó vào hàng đợi.
6. Nếu đã lấy đủ \(V\) đỉnh, thứ tự topo hợp lệ; nếu không, đồ thị có chu trình.

### 5.1. Mã giả tính DP trên DAG

Giả sử mỗi cạnh \(u\to v\) có trọng số \(w(u,v)\), và ta cần tìm đường đi dài nhất từ các nguồn đến từng đỉnh:

~~~text
for each vertex v:
    dp[v] = NEGATIVE_INFINITY

for each source s:
    dp[s] = 0

order = topological_sort(G)

for each vertex u in order:
    for each edge (u, v, weight) in outgoing[u]:
        if dp[u] is reachable:
            dp[v] = max(dp[v], dp[u] + weight)
~~~

Mỗi đỉnh được khởi tạo một lần. Mỗi cạnh trong danh sách kề được duyệt một lần. Vì vậy:

\[
T(V,E)=O(V+E).
\]

Thuật toán topo cũng có thời gian \(O(V+E)\), nên nếu phải tính thứ tự topo trong cùng quy trình, tổng thời gian vẫn là \(O(V+E)\).

### 5.2. Một công thức tổng quát

Với mỗi trạng thái \(v\), công thức có thể viết:

\[
dp[v]=F_v\left(
\{dp[u]\mid (u,v)\in\mathcal E\}
\right).
\]

Nếu \(F_v\) có thể được tính bằng cách duyệt từng tiền nhiệm một lần, tổng thời gian là:

\[
T=
\sum_{v\in\mathcal V}O(1+k(v))
=
O(V+E).
\]

Nếu phép gộp là tổng, min, max hoặc một phép kết hợp hằng số trên số nguyên máy, giả định thời gian mỗi cạnh \(O(1)\) là phù hợp. Với dữ liệu số lớn tùy ý, cần tính thêm chi phí số học theo số bit.

## 6. Ví dụ đầy đủ: đếm số đường đi trên DAG

Xét DAG có năm đỉnh:

\[
\mathcal V=\{s,a,b,c,d\}
\]

và bảy cạnh:

\[
\mathcal E=\{
(s,a),(s,b),(a,c),(b,c),
(a,d),(b,d),(c,d)
\}.
\]

Ta cần đếm số đường đi từ nguồn \(s\) đến mỗi đỉnh.

Đặt:

\[
dp[s]=1
\]

và với mọi đỉnh khác:

\[
dp[v]=\sum_{u:(u,v)\in\mathcal E}dp[u].
\]

Theo thứ tự topo \(s,a,b,c,d\):

- \(dp[s]=1\).
- \(dp[a]=dp[s]=1\).
- \(dp[b]=dp[s]=1\).
- \(dp[c]=dp[a]+dp[b]=2\).
- \(dp[d]=dp[a]+dp[b]+dp[c]=4\).

Bảng tổng hợp:

| Đỉnh | Bậc vào | Công thức | Giá trị |
|---|---:|---|---:|
| \(s\) | 0 | Nguồn | 1 |
| \(a\) | 1 | \(dp[s]\) | 1 |
| \(b\) | 1 | \(dp[s]\) | 1 |
| \(c\) | 2 | \(dp[a]+dp[b]\) | 2 |
| \(d\) | 3 | \(dp[a]+dp[b]+dp[c]\) | 4 |

Tổng số cạnh:

\[
E=1+1+2+3=7.
\]

Ta xử lý năm trạng thái và bảy cạnh, nên thời gian:

\[
\Theta(V+E)=\Theta(5+7).
\]

Khi kích thước đồ thị tăng, công thức tổng quát là \(\Theta(V+E)\), với giả định mỗi phép cộng là hằng số.

### 6.1. Số đường đi có thể rất lớn

Một DAG có thể có số đường đi từ nguồn đến đích tăng theo hàm mũ theo số đỉnh. Tuy nhiên, thuật toán trên không liệt kê từng đường đi. Nó chỉ lưu số lượng đường đi đến mỗi trạng thái và cộng các giá trị tiền nhiệm.

Do đó số phép chuyển vẫn là \(E\), dù giá trị \(dp[v]\) có thể rất lớn. Nếu số đường đi vượt giới hạn số nguyên máy, chi phí phép cộng không còn là \(O(1)\) theo mô hình bit; cần tính thêm độ dài biểu diễn nhị phân của các số.

## 7. Ví dụ: dãy con tăng dài nhất và số cạnh thay đổi

Cho dãy:

\[
A=[3,1,2,5,4].
\]

Xây dựng một trạng thái cho mỗi vị trí \(i\). Có cạnh:

\[
j\to i
\]

khi:

\[
j<i\quad\text{và}\quad A[j]<A[i].
\]

Cạnh này biểu diễn rằng phần tử ở vị trí \(i\) có thể nối tiếp một dãy con tăng kết thúc tại \(j\).

Đặt \(dp[i]\) là độ dài dãy con tăng dài nhất kết thúc tại vị trí \(i\). Khi đó:

\[
dp[i]=1+
\max\left(
\{dp[j]\mid j<i,\ A[j]<A[i]\}\cup\{0\}
\right).
\]

Số tiền nhiệm của từng trạng thái là:

| Vị trí \(i\) | Giá trị \(A[i]\) | Tiền nhiệm hợp lệ | \(k(i)\) |
|---:|---:|---|---:|
| 1 | 3 | Không có | 0 |
| 2 | 1 | Không có | 0 |
| 3 | 2 | 2 | 1 |
| 4 | 5 | 1, 2, 3 | 3 |
| 5 | 4 | 1, 2, 3 | 3 |

Vì vậy:

\[
E=0+0+1+3+3=7.
\]

Các giá trị DP là:

\[
dp=[1,1,2,3,3].
\]

Độ dài dãy con tăng dài nhất là:

\[
\max_i dp[i]=3.
\]

### 7.1. Cận tổng quát

Với dãy có \(n\) phần tử, số trạng thái là:

\[
V=n.
\]

Mỗi cặp chỉ số \(j<i\) có thể tạo tối đa một cạnh, nên:

\[
E\le\frac{n(n-1)}2=O(n^2).
\]

Nếu các phần tử tăng nghiêm ngặt, mọi cặp \(j<i\) đều tạo cạnh và:

\[
E=\frac{n(n-1)}2=\Theta(n^2).
\]

Nếu dãy giảm nghiêm ngặt, không có cạnh nào và \(E=0\).

Nếu ta đã có danh sách các tiền nhiệm hợp lệ, việc tính DP theo danh sách đó tốn:

\[
O(n+E).
\]

Tuy nhiên, cách cài đặt phổ biến dùng hai vòng lặp để kiểm tra mọi cặp \(j<i\). Cách này xét:

\[
C=\frac{n(n-1)}2
\]

ứng viên, bất kể có bao nhiêu cạnh hợp lệ. Vì vậy thời gian của cách cài đặt đó là \(\Theta(n^2)\), ngay cả khi đồ thị phụ thuộc thực tế rất thưa.

Đây là khác biệt quan trọng giữa số cạnh hợp lệ \(E\) và số ứng viên chuyển đã kiểm tra \(C\).

## 8. Cạnh hợp lệ và ứng viên chuyển

Trong thuật toán thực tế, các cạnh thường không được cung cấp sẵn. Chương trình phải sinh hoặc kiểm tra các khả năng để xác định chuyển nào hợp lệ.

Gọi:

- \(E\): số cạnh hợp lệ được giữ lại trong đồ thị.
- \(C\): tổng số ứng viên chuyển đã kiểm tra.
- \(c_{\mathrm{check}}\): chi phí kiểm tra một ứng viên.
- \(c_{\mathrm{edge}}\): chi phí xử lý một cạnh hợp lệ.

Nếu thuật toán kiểm tra \(C\) ứng viên và sau đó xử lý \(E\) cạnh, thời gian có dạng:

\[
T=O(V+C c_{\mathrm{check}}+E c_{\mathrm{edge}}).
\]

Khi hai chi phí là hằng số:

\[
T=O(V+C+E).
\]

Vì \(E\le C\) nếu mỗi cạnh được tạo từ ít nhất một ứng viên và mỗi ứng viên tạo tối đa một cạnh, ta thường viết gọn:

\[
T=O(V+C).
\]

### 8.1. Ví dụ quét mọi cặp

Trong bài toán dãy con tăng dài nhất, cách cài đặt:

~~~text
for i = 1 to n:
    dp[i] = 1
    for j = 1 to i - 1:
        if A[j] < A[i]:
            dp[i] = max(dp[i], dp[j] + 1)
~~~

xét mọi cặp \(j<i\). Dù một cặp không tạo cạnh vì điều kiện giá trị sai, chương trình vẫn phải đọc và so sánh nó.

Vì vậy:

\[
C=\sum_{i=1}^{n}(i-1)=\frac{n(n-1)}2.
\]

Thời gian là:

\[
\Theta(n^2).
\]

Không được kết luận thuật toán này chạy \(O(n+E)\) chỉ vì đồ thị phụ thuộc có \(E\) cạnh. Cách sinh cạnh đã tiêu tốn \(O(C)\).

### 8.2. Khi nào đạt được \(O(V+E)\)?

Cận \(O(V+E)\) đạt được khi:

- Đồ thị được cung cấp dưới dạng danh sách cạnh hoặc danh sách kề; hoặc
- Các chuyển hợp lệ có thể được liệt kê trực tiếp mà không quét một tập ứng viên lớn hơn nhiều; và
- Mỗi trạng thái, mỗi cạnh chỉ được xử lý số lần hằng số.

Nếu không có cách liệt kê trực tiếp, cần phân tích chi phí tìm các tiền nhiệm hợp lệ. Có thể phải dùng cấu trúc dữ liệu, sắp xếp, cây tìm kiếm hoặc một thuật toán tối ưu khác. Khi đó cận thời gian có thể là \(O(n\log n)\), \(O(n\sqrt n)\) hoặc một dạng khác tùy bài toán.

## 9. Đồ thị thưa và đồ thị dày

Một đồ thị thưa có số cạnh gần tuyến tính theo số đỉnh. Một đồ thị dày có số cạnh gần bình phương theo số đỉnh.

| Loại đồ thị đơn có hướng không chu trình | Số cạnh | Thời gian DP theo cạnh |
|---|---:|---:|
| Thưa, mỗi đỉnh có bậc vào trung bình \(O(1)\) | \(O(V)\) | \(O(V)\) |
| Bậc trung bình \(O(\log V)\) | \(O(V\log V)\) | \(O(V\log V)\) |
| Dày, nhiều cặp đỉnh có quan hệ | \(\Theta(V^2)\) | \(\Theta(V^2)\) |

Với DAG đơn không có cạnh song song, số cạnh tối đa là:

\[
E\le\frac{V(V-1)}2.
\]

Cận này đạt được khi các đỉnh được sắp theo thứ tự và có cạnh từ mọi đỉnh đứng trước đến mọi đỉnh đứng sau.

Do đó, thuật toán \(O(V+E)\) có thể tuyến tính trên đồ thị thưa nhưng vẫn là bậc hai trên DAG dày. Đây không phải mâu thuẫn: thời gian phụ thuộc vào kích thước biểu diễn quan hệ phụ thuộc.

### 9.1. Không dùng bậc lớn nhất thay cho tổng bậc

Giả sử có \(V\) đỉnh, một đỉnh có bậc vào \(V-1\), còn các đỉnh khác có bậc vào tối đa 1. Khi đó:

\[
E\le(V-1)+(V-1)=O(V).
\]

Bậc lớn nhất là \(\Theta(V)\), nhưng tổng cạnh chỉ là \(O(V)\). Cận \(O(V\cdot\Delta)\), với \(\Delta\) là bậc lớn nhất, cho \(O(V^2)\), quá lỏng trong ví dụ này.

Cách đếm chính xác hơn là cộng từng bậc:

\[
E=\sum_{v\in\mathcal V}k(v).
\]

## 10. Biểu diễn đồ thị và chi phí bộ nhớ

Cách lưu đồ thị ảnh hưởng đến bộ nhớ và thời gian duyệt.

### 10.1. Danh sách kề

Với mỗi đỉnh, lưu danh sách các đỉnh kề. Tổng số phần tử trong các danh sách bằng \(E\), nên:

\[
S_{\mathrm{adj}}=O(V+E).
\]

Ưu điểm:

- Duyệt các cạnh đi ra hoặc đi vào trong thời gian tỷ lệ với bậc nếu có danh sách kề theo hướng tương ứng. Muốn duyệt tiền nhiệm hiệu quả, cần lưu danh sách cạnh đi vào hoặc tạo thêm danh sách đảo cạnh.
- Phù hợp với đồ thị thưa.
- Tổng thời gian duyệt toàn bộ cạnh là \(O(E)\).

### 10.2. Ma trận kề

Dùng ma trận \(V\times V\), trong đó ô biểu diễn có cạnh hay không. Bộ nhớ là:

\[
S_{\mathrm{matrix}}=\Theta(V^2).
\]

Nếu duyệt toàn bộ một hàng để tìm cạnh đi ra, mỗi đỉnh có thể cần \(O(V)\) thời gian, tổng cộng \(O(V^2)\), kể cả khi đồ thị chỉ có rất ít cạnh.

Ma trận kề phù hợp khi đồ thị dày hoặc cần kiểm tra nhanh sự tồn tại của cạnh giữa hai đỉnh tùy ý. Với đồ thị thưa, danh sách kề thường tiết kiệm hơn.

### 10.3. Chỉ lưu giá trị DP và sinh cạnh khi cần

Không nhất thiết phải lưu toàn bộ đồ thị. Ta có thể sinh các tiền nhiệm của trạng thái \(v\) khi tính trạng thái đó.

Khi ấy bộ nhớ có thể chỉ cần:

\[
O(V)
\]

cho bảng DP và cấu trúc phụ trợ, nhưng thời gian sinh các cạnh vẫn phải được tính. Nếu việc sinh tiền nhiệm quét \(C\) ứng viên, thời gian là \(O(V+C)\), không tự động là \(O(V+E)\).

## 11. Cạnh trùng và cách định nghĩa chuyển

Một đồ thị phụ thuộc có thể được hiểu theo hai cách.

**Đồ thị đơn:** chỉ lưu một cạnh \(u\to v\) nếu \(v\) cần giá trị của \(u\), bất kể có bao nhiêu lựa chọn dẫn tới cùng cặp trạng thái.

**Đa đồ thị chuyển:** mỗi lựa chọn hoặc hành động riêng được lưu thành một cạnh, kể cả khi hai chuyển có cùng đỉnh đầu và đỉnh cuối.

Ví dụ, từ trạng thái \(u\) đến \(v\) có thể có hai thao tác khác nhau với chi phí lần lượt là 3 và 5. Nếu công thức DP phải xét cả hai lựa chọn, có thể cần lưu hai chuyển song song.

Khi đó \(E\) phải được hiểu là số chuyển được xử lý, không chỉ là số cặp trạng thái khác nhau.

Nếu hai lựa chọn tương đương và có thể gộp mà không làm thay đổi kết quả, ta có thể rút gọn chúng thành một quan hệ phụ thuộc. Nhưng thao tác gộp cũng có chi phí và cần được tính trong phân tích.

### 11.1. Tránh đếm trùng không chủ ý

Khi một trạng thái được sinh từ nhiều nhánh, cần xác định:

- Có phải cùng một trạng thái DP hay không?
- Các chuyển có trọng số hoặc hành động khác nhau không?
- Có thể gộp các chuyển thành một phép tổng hợp không?
- Bảng ghi nhớ có ngăn tính lại cùng trạng thái không?

Nếu không phân biệt rõ, ta có thể đếm số lời gọi thay vì số trạng thái, hoặc bỏ sót những chuyển thực sự phải xử lý.

## 12. Chi phí mỗi cạnh không nhất thiết bằng nhau

Công thức \(\Theta(V+E)\) giả định mỗi cạnh được xử lý trong thời gian hằng số. Trong một số bài toán, mỗi chuyển cần một phép toán phức tạp hơn.

Gọi \(c(v)\) là chi phí xử lý riêng trạng thái \(v\), và \(c(u,v)\) là chi phí xử lý cạnh \(u\to v\). Tổng chi phí có dạng:

\[
T=
\Theta\left(
\sum_{v\in\mathcal V}c(v)
+
\sum_{(u,v)\in\mathcal E}c(u,v)
\right).
\]

Nếu mọi \(c(v)=O(1)\) và mọi \(c(u,v)=O(1)\), ta thu được \(O(V+E)\).

Nếu mỗi cạnh cần so sánh hai chuỗi có độ dài \(L\), chi phí cạnh có thể là \(O(L)\), dẫn đến:

\[
O(V+EL).
\]

Nếu mỗi trạng thái cần sắp xếp danh sách \(k(v)\) tiền nhiệm, chi phí có thể là:

\[
\sum_{v\in\mathcal V}O(k(v)\log k(v)),
\]

thay vì chỉ \(O(E)\).

Vì vậy, đếm cạnh là bước quan trọng nhưng chưa phải toàn bộ phân tích. Cần nhân số lần xử lý với chi phí của một lần xử lý.

## 13. Đệ quy có ghi nhớ và đồ thị trạng thái

Một công thức đệ quy có thể gọi cùng một trạng thái nhiều lần. Nếu không ghi nhớ, số lời gọi có thể lớn hơn rất nhiều số trạng thái phân biệt.

Gọi:

- \(V_r\): số trạng thái phân biệt thực sự được thăm.
- \(E_r\): số chuyển được xét trong các trạng thái đó.

Với memoization, mỗi trạng thái chỉ được tính một lần. Nếu mỗi chuyển được xử lý một lần trong mỗi trạng thái đã ghi nhớ, thời gian là:

\[
O(V_r+E_r)
\]

cộng chi phí sinh chuyển.

Không có ghi nhớ, một trạng thái có thể bị tính lại qua nhiều đường đi trong cây lời gọi. Khi đó, số lời gọi \(R\) có thể lớn hơn nhiều \(V_r\), và phân tích theo số cạnh của đồ thị trạng thái không đủ để mô tả thời gian thực tế.

### 13.1. Phân biệt ba kích thước

| Đại lượng | Ý nghĩa |
|---|---|
| \(R\) | Tổng số lần gọi hàm trong cây đệ quy |
| \(V_r\) | Số trạng thái phân biệt được thăm |
| \(E_r\) | Số chuyển giữa các trạng thái được xử lý |

Memoization thường biến việc tính trên cây lời gọi thành việc xử lý đồ thị trạng thái một lần. Tuy nhiên, nếu việc liệt kê các chuyển vẫn quét nhiều ứng viên không hợp lệ, chi phí ứng viên vẫn phải được tính riêng.

## 14. Cận dưới và cách diễn giải kết quả

Nếu đồ thị được cung cấp tường minh dưới dạng danh sách cạnh, một thuật toán cần đọc toàn bộ danh sách phải mất ít nhất:

\[
\Omega(V+E)
\]

trong mô hình mỗi đỉnh hoặc cạnh chiếm một đơn vị đầu vào.

Thuật toán topo và tính DP duyệt mỗi đỉnh, mỗi cạnh số lần hằng số, nên đạt:

\[
O(V+E).
\]

Kết hợp hai phía, trong trường hợp phải xử lý toàn bộ đồ thị:

\[
\boxed{T(V,E)=\Theta(V+E)}.
\]

Nhưng nếu đồ thị không được cung cấp tường minh, hoặc thuật toán có thể suy ra kết quả mà không đọc mọi cạnh, cận dưới \(\Omega(E)\) không nhất thiết áp dụng. Cần xác định đầu vào và yêu cầu đầu ra trước khi khẳng định cận chặt.

### 14.1. Báo cáo theo số trạng thái và số cạnh

Thay vì viết ngay \(O(n^2)\), hãy giữ kết quả:

\[
O(V+E).
\]

Sau đó dùng cấu trúc bài toán để chặn \(V\) và \(E\) theo kích thước đầu vào \(n\).

Ví dụ:

- Nếu \(V=n\) và \(E=O(n)\), thời gian \(O(n)\).
- Nếu \(V=n\) và \(E=O(n\log n)\), thời gian \(O(n\log n)\).
- Nếu \(V=n\) và \(E=\Theta(n^2)\), thời gian \(\Theta(n^2)\).

Biểu diễn \(O(V+E)\) giữ nguyên thông tin về độ thưa của đồ thị và thường có ích hơn một cận chỉ theo \(n\).

## 15. Quy trình phân tích một bài toán DP có số chuyển không đều

Có thể áp dụng quy trình sau:

1. **Xác định trạng thái.** Mỗi đỉnh đại diện cho một bài toán con hoặc một cấu hình cần lưu kết quả.
2. **Xác định hướng phụ thuộc.** Dùng cạnh \(u\to v\) khi \(v\) cần giá trị của \(u\).
3. **Chứng minh không chu trình.** Tìm một thứ tự hoặc đại lượng giảm để bảo đảm có thứ tự topo.
4. **Đếm trạng thái.** Tính \(V\), chỉ tính trạng thái thực sự cần hoặc được thăm theo mô hình đã nêu.
5. **Đếm tiền nhiệm từng trạng thái.** Gọi số đó là \(k(v)\).
6. **Cộng số cạnh.** Dùng \(E=\sum_v k(v)\).
7. **Tách sinh cạnh khỏi xử lý cạnh.** Đếm số ứng viên \(C\) nếu thuật toán phải kiểm tra các chuyển có thể có.
8. **Xác định chi phí mỗi trạng thái và cạnh.** Không mặc định mọi thao tác kết hợp đều hằng số.
9. **Xác định biểu diễn.** Danh sách kề, ma trận kề hay sinh cạnh trực tiếp sẽ ảnh hưởng đến thời gian và bộ nhớ.
10. **Kiểm tra ghi nhớ.** Phân biệt số trạng thái phân biệt với số lần gọi đệ quy.
11. **Tính tổng thời gian.** Dùng \(O(V+E)\) khi mỗi đỉnh và cạnh được xử lý hằng số, hoặc tổng chi phí chi tiết nếu không.
12. **Rút gọn theo kích thước đầu vào.** Chỉ thay \(V,E\) bằng hàm của \(n\) sau khi chứng minh được cận.

## 16. Những lỗi thường gặp

- **Giả định mọi trạng thái có cùng số chuyển.** Số tiền nhiệm có thể thay đổi từ 0 đến hàng nghìn.
- **Nhân số trạng thái với bậc lớn nhất rồi coi đó là kết quả chặt.** Tổng bậc thực tế có thể nhỏ hơn nhiều.
- **Quên công thức tổng bậc.** Tổng bậc vào và tổng bậc ra đều bằng \(E\).
- **Nhầm số cạnh với số đường đi.** Một DAG có thể có rất nhiều đường đi nhưng chỉ có ít cạnh.
- **Đếm cạnh hợp lệ mà bỏ qua ứng viên đã kiểm tra.** Việc tìm cạnh có thể tốn nhiều hơn việc duyệt cạnh.
- **Dùng ma trận kề nhưng báo cáo \(O(V+E)\).** Duyệt ma trận thường tốn \(O(V^2)\).
- **Không chứng minh đồ thị là DAG.** Thứ tự topo chỉ tồn tại khi không có chu trình.
- **Đếm trạng thái trùng nhiều lần.** Cần xác định memoization có bảo đảm mỗi trạng thái được tính một lần không.
- **Bỏ qua cạnh song song.** Nhiều lựa chọn từ cùng trạng thái đầu đến cùng trạng thái cuối có thể cần được xử lý riêng.
- **Giả định mỗi cạnh tốn \(O(1)\).** So sánh chuỗi, số nguyên lớn hoặc phép gộp phức tạp có thể làm chi phí tăng.
- **Đồng nhất bộ nhớ DP với bộ nhớ đồ thị.** Bảng giá trị có thể \(O(V)\), còn danh sách cạnh cần \(O(V+E)\).
- **Khẳng định cận dưới \(\Omega(E)\) mà không xét cách biểu diễn đầu vào.** Nếu cạnh không được cung cấp tường minh, cần phân tích lại.

## 17. Bài tập tự kiểm tra

### Bài 1: Tính số cạnh từ bậc vào

Một DAG có sáu đỉnh với bậc vào lần lượt là:

\[
0,1,2,2,4,5.
\]

Tính số cạnh.

**Lời giải.**

\[
E=0+1+2+2+4+5=14.
\]

### Bài 2: Cận thời gian

Một thuật toán DP xử lý \(V\) trạng thái. Mỗi trạng thái được khởi tạo trong \(O(1)\), và mỗi cạnh phụ thuộc được xử lý đúng một lần trong \(O(1)\). Hãy viết thời gian.

**Lời giải.** Tổng công việc khởi tạo là \(O(V)\), tổng công việc xử lý cạnh là \(O(E)\). Do đó:

\[
T(V,E)=O(V+E).
\]

Nếu mọi trạng thái và cạnh đều phải được đọc, cận là \(\Theta(V+E)\).

### Bài 3: Bậc lớn nhất và tổng bậc

Có \(V\) đỉnh. Một đỉnh có bậc vào \(V-1\), các đỉnh còn lại có bậc vào tối đa 1. Cận \(O(V\Delta)\), với \(\Delta\) là bậc lớn nhất, có thể lỏng không?

**Lời giải.** Có. \(\Delta=V-1\) nên cận này là \(O(V^2)\). Nhưng tổng bậc vào không vượt quá \((V-1)+(V-1)=2V-2\), nên \(E=O(V)\). Cận theo tổng cạnh là \(O(V+E)=O(V)\), chặt hơn.

### Bài 4: Cạnh và ứng viên

Một thuật toán kiểm tra mọi cặp chỉ số \(j<i\) để quyết định có tạo cạnh \(j\to i\) hay không. Có thể kết luận thời gian \(O(V+E)\) nếu số cạnh hợp lệ rất nhỏ không?

**Lời giải.** Không. Thuật toán vẫn kiểm tra \(V(V-1)/2\) cặp. Số ứng viên \(C=\Theta(V^2)\), nên thời gian kiểm tra là \(\Theta(V^2)\), dù \(E\) có thể bằng 0.

### Bài 5: Đồ thị dày

Một DAG đơn có \(V\) đỉnh và \(\Theta(V^2)\) cạnh. Thuật toán duyệt mỗi đỉnh và cạnh đúng một lần có thời gian nào?

**Lời giải.**

\[
T(V,E)=\Theta(V+E)=\Theta(V^2).
\]

Đồ thị dày khiến số cạnh chi phối.

### Bài 6: Đếm đường đi

Trong DAG ở phần 6, có bao nhiêu đường đi từ \(s\) đến \(d\)?

**Lời giải.** Ta có \(dp[a]=1\), \(dp[b]=1\), \(dp[c]=2\). Do đó:

\[
dp[d]=dp[a]+dp[b]+dp[c]=1+1+2=4.
\]

Thuật toán chỉ xử lý bảy cạnh để tính giá trị 4; nó không cần liệt kê từng đường đi.

### Bài 7: Chi phí mỗi cạnh không hằng số

Một DP có \(V\) trạng thái, \(E\) cạnh. Mỗi cạnh cần so sánh hai chuỗi độ dài tối đa \(L\). Hãy cho cận thời gian nếu mỗi so sánh tốn \(O(L)\).

**Lời giải.** Chi phí trạng thái là \(O(V)\). Chi phí xử lý cạnh là \(O(EL)\). Tổng:

\[
T=O(V+EL).
\]

Không thể bỏ thừa số \(L\) nếu phép so sánh không phải hằng số.

## 18. Kết luận

Khi số chuyển của các trạng thái quy hoạch động không đều, tổng số công việc phải được tính bằng tổng số phụ thuộc thực tế. Biểu diễn các trạng thái thành đỉnh của DAG và các chuyển thành cạnh cho ta công thức:

\[
E=\sum_{v\in\mathcal V}\deg^-(v)
=\sum_{v\in\mathcal V}\deg^+(v).
\]

Nếu mỗi trạng thái và mỗi cạnh được xử lý trong thời gian hằng số, đồng thời các cạnh đã được cung cấp hoặc liệt kê trực tiếp, thời gian tính DP theo thứ tự topo là \(\Theta(V+E)\). Cận này mô tả được cả đồ thị thưa lẫn đồ thị dày mà không cần giả định số chuyển bằng nhau.

Khi phân tích một cài đặt thực tế, hãy tách số cạnh hợp lệ \(E\) khỏi số ứng viên \(C\) đã kiểm tra để sinh cạnh. Một đồ thị có ít cạnh vẫn có thể cần thời gian bậc hai nếu chương trình quét mọi cặp trạng thái. Cũng cần tính riêng chi phí trên mỗi cạnh, bộ nhớ biểu diễn đồ thị, việc ghi nhớ trạng thái và điều kiện DAG. Đếm đúng trạng thái, cạnh và ứng viên giúp kết luận độ phức tạp sát với công việc thuật toán thực sự thực hiện.
