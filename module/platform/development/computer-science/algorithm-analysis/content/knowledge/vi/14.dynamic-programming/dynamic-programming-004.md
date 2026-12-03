# Đếm cạnh của đồ thị phụ thuộc khi số chuyển không đều

Trong quy hoạch động (Dynamic Programming — DP), mỗi trạng thái được tính từ một hoặc nhiều trạng thái nhỏ hơn. Có trạng thái chỉ có một cách chuyển, có trạng thái có vài cách, và cũng có trạng thái phải xét rất nhiều lựa chọn. Vì vậy, khi phân tích thời gian chạy, không thể mặc định mỗi trạng thái luôn có cùng một số chuyển.

Đồ thị phụ thuộc biểu diễn quan hệ giữa các trạng thái. Mỗi đỉnh là một trạng thái DP; cạnh có hướng nối trạng thái được dùng đến trạng thái phụ thuộc vào nó. Nếu số chuyển tại trạng thái \(v\) là \(k(v)\), tổng số cạnh được đếm bằng cách cộng số chuyển trên tất cả trạng thái:

\[
E=\sum_{v\in V}k(v).
\]

Khi mỗi trạng thái được xử lý một lần và mỗi cạnh được duyệt với chi phí hằng số, thời gian thường có dạng:

\[
T=\Theta(V+E).
\]

Bài học này giải thích cách đếm cạnh khi bậc của các đỉnh không đều, cách phân biệt số trạng thái với số chuyển, và cách áp dụng vào DP trên đồ thị có hướng không chu trình (DAG) cũng như quy hoạch động trên đoạn.

## 1. Trạng thái, chuyển trạng thái và đồ thị phụ thuộc

Một bài toán DP thường được mô tả bằng ba thành phần:

- **Trạng thái:** biểu diễn một bài toán con, chẳng hạn \(dp[i]\), \(dp[i][j]\) hoặc \(dp[v]\).
- **Chuyển trạng thái:** công thức tính một trạng thái từ các trạng thái khác.
- **Điều kiện cơ sở:** giá trị của những trạng thái không cần phụ thuộc vào trạng thái nhỏ hơn.

Ví dụ, đường đi ngắn nhất trên DAG có thể dùng công thức:

\[
dp[v]=\min_{u\in Pred(v)}
\bigl(dp[u]+w(u,v)\bigr),
\]

trong đó \(Pred(v)\) là tập các đỉnh có cạnh đi vào \(v\), và \(w(u,v)\) là trọng số cạnh.

Ta xây dựng đồ thị phụ thuộc theo quy ước:

- Mỗi trạng thái DP là một đỉnh.
- Có cạnh \(u\to v\) nếu khi tính \(dp[v]\), thuật toán cần giá trị \(dp[u]\).
- Đỉnh \(u\) là trạng thái tiên quyết; đỉnh \(v\) là trạng thái phụ thuộc.

Với quy ước này, các trạng thái phải được tính theo thứ tự topo: trạng thái tiên quyết được tính trước trạng thái phụ thuộc. Nếu công thức DP chỉ phụ thuộc vào các trạng thái nhỏ hơn theo một thứ tự hợp lệ, đồ thị phụ thuộc là DAG.

Một trạng thái có thể phụ thuộc vào nhiều trạng thái khác; đồng thời một trạng thái có thể được dùng lại bởi nhiều trạng thái tiếp theo. Đồ thị biểu diễn việc dùng chung này, nhờ đó mỗi trạng thái chỉ cần tính một lần thay vì tính lại theo mọi đường đi như cây lời gọi đệ quy chưa có ghi nhớ.

## 2. Đếm cạnh khi số chuyển tại mỗi trạng thái khác nhau

Gọi \(V\) là tập trạng thái được tính và \(E\) là tập cạnh phụ thuộc. Với mỗi trạng thái \(v\), đặt:

\[
k(v)=|Pred(v)|.
\]

Đây là số trạng thái tiên quyết mà công thức của \(v\) cần xét. Theo quy ước cạnh \(u\to v\), \(k(v)\) chính là bậc vào của \(v\), ký hiệu \(\deg^-(v)\).

Mỗi cạnh đi vào đúng một đỉnh, nên khi cộng bậc vào của tất cả đỉnh, mỗi cạnh được đếm đúng một lần:

\[
\boxed{
E=\sum_{v\in V}\deg^-(v)
=\sum_{v\in V}k(v)
}
\]

Ta cũng có thể cộng bậc ra:

\[
E=\sum_{u\in V}\deg^+(u).
\]

Hai cách đếm cho cùng một kết quả. Chọn bậc vào hay bậc ra tùy cách công thức và cấu trúc dữ liệu được mô tả thuận tiện hơn.

Điểm quan trọng là \(k(v)\) có thể thay đổi theo \(v\). Ví dụ, một số trạng thái chỉ có một trạng thái tiên quyết, trong khi trạng thái khác có hàng chục hoặc hàng nghìn trạng thái tiên quyết. Khi đó, không thể lấy một con số cố định rồi nhân với \(V\) nếu chưa chứng minh mọi trạng thái đều có số chuyển bị chặn bởi hằng số.

### Ví dụ nhỏ

Xét sáu trạng thái \(v_0,\ldots,v_5\) với các tập tiên quyết:

| Trạng thái \(v\) | \(Pred(v)\) | \(k(v)\) |
|---|---|---:|
| \(v_0\) | \(\varnothing\) | 0 |
| \(v_1\) | \(\{v_0\}\) | 1 |
| \(v_2\) | \(\{v_0\}\) | 1 |
| \(v_3\) | \(\{v_0,v_1,v_2\}\) | 3 |
| \(v_4\) | \(\{v_1,v_3\}\) | 2 |
| \(v_5\) | \(\{v_2,v_3,v_4\}\) | 3 |

Tổng số cạnh là:

\[
E=0+1+1+3+2+3=10.
\]

Đồ thị có \(V=6\) đỉnh và \(E=10\) cạnh. Các trạng thái có số chuyển không đều, nhưng phép đếm vẫn đơn giản: cộng số cạnh đi vào từng đỉnh.

Nếu mỗi trạng thái được khởi tạo hoặc hoàn tất trong thời gian hằng số và mỗi cạnh được xử lý một lần, số thao tác tỷ lệ với:

\[
V+E=6+10=16.
\]

Con số 16 chỉ minh họa cách đếm cho đồ thị nhỏ; khi phân tích tiệm cận, ta giữ biểu thức \(V+E\).

## 3. Vì sao thời gian thường là Θ(V + E)?

Giả sử thuật toán tính DP theo thứ tự topo và dùng danh sách kề để lưu các phụ thuộc. Một quy trình điển hình:

1. Khởi tạo trạng thái và tính bậc vào.
2. Đưa các trạng thái không có phụ thuộc chưa xử lý vào hàng đợi.
3. Lấy một trạng thái ra và duyệt các cạnh đi từ trạng thái đó đến những trạng thái phụ thuộc.
4. Cập nhật giá trị DP hoặc số phụ thuộc còn lại của đỉnh đích.
5. Khi một đỉnh đã có đủ trạng thái tiên quyết, đưa nó vào hàng đợi.

Mỗi đỉnh được đưa vào và lấy ra số lần hằng số, nên phần xử lý đỉnh tốn \(O(V)\). Mỗi cạnh được duyệt một lần khi xử lý đỉnh nguồn, nên phần xử lý cạnh tốn \(O(E)\). Tổng thời gian:

\[
O(V+E).
\]

Nếu thuật toán thật sự khởi tạo và xử lý tất cả \(V\) trạng thái, đồng thời duyệt tất cả \(E\) cạnh với chi phí hằng số, cận chặt là:

\[
\boxed{T(V,E)=\Theta(V+E)}.
\]

Với công thức DP:

\[
dp[v]=\min_{u\in Pred(v)}
\bigl(dp[u]+w(u,v)\bigr),
\]

ta có thể khởi tạo \(dp[v]\) rồi duyệt từng cạnh \(u\to v\), tính ứng viên \(dp[u]+w(u,v)\) và cập nhật giá trị nhỏ nhất. Mỗi cạnh đóng góp một ứng viên, nên tổng số lần cập nhật là \(E\).

Kết luận \(\Theta(V+E)\) giả định mỗi lần xử lý một trạng thái hoặc một cạnh chỉ tốn \(O(1)\). Nếu phép kết hợp có chi phí khác, phải cộng chi phí đó riêng. Chẳng hạn, nếu mỗi cạnh yêu cầu một phép toán trên chuỗi dài \(L\), phần xử lý cạnh có thể tốn \(O(EL)\).

## 4. Bậc không đều không làm thay đổi công thức tổng

Không cần các đỉnh có cùng bậc để dùng tổng bậc. Ví dụ, giả sử đồ thị có \(V\) trạng thái và:

- Một nhóm trạng thái có một chuyển.
- Một nhóm có khoảng \(V\) chuyển mỗi trạng thái.
- Một nhóm khác có số chuyển tăng theo chỉ số trạng thái.

Ta chỉ cần cộng đúng số chuyển của từng trạng thái:

\[
E=k(v_1)+k(v_2)+\cdots+k(v_V).
\]

Nếu biết một cận trên \(k(v)\le K\) cho mọi trạng thái, ta suy ra:

\[
E\le VK.
\]

Một số hệ quả thường dùng:

- Nếu \(K=O(1)\), thì \(E=O(V)\), do đó \(T=O(V)\).
- Nếu \(K=O(V)\), thì \(E=O(V^2)\), do đó \(T=O(V^2)\).
- Nếu phần lớn trạng thái có ít chuyển nhưng một vài trạng thái có rất nhiều chuyển, cần tính tổng thực tế hoặc một cận tổng tốt hơn. Bậc trung bình cho biết chính xác tổng \(E=V\overline{k}\), nhưng không mô tả trạng thái nào có bậc lớn hoặc phân bố bậc giữa các trạng thái.

Bậc trung bình của đồ thị có hướng là:

\[
\overline{k}=\frac EV.
\]

Vì vậy:

\[
E=V\overline{k}.
\]

Công thức này hữu ích khi số chuyển không đều nhưng ta biết tổng hoặc bậc trung bình. Nó không có nghĩa mọi trạng thái đều có đúng \(\overline{k}\) chuyển.

## 5. Ví dụ: DP trên DAG với số cạnh không đều

Xét bài toán tìm đường đi có tổng trọng số nhỏ nhất từ nguồn \(s\) đến các đỉnh còn lại trong một DAG. Công thức:

\[
dp[s]=0,
\]

và với mỗi đỉnh \(v\ne s\):

\[
dp[v]=\min_{u\to v}
\bigl(dp[u]+w(u,v)\bigr).
\]

Nếu không có đường đi từ \(s\) đến \(v\), ta quy ước \(dp[v]=+\infty\); trong cài đặt, trạng thái không có cạnh tiên quyết và không phải nguồn được giữ ở giá trị này.

Giả sử DAG có các cạnh:

\[
s\to a,\quad s\to b,\quad
a\to c,\quad b\to c,\quad
a\to d,\quad c\to d,\quad
b\to e,\quad c\to e,\quad d\to e.
\]

Số trạng thái là \(V=6\), gồm \(s,a,b,c,d,e\). Bậc vào của các đỉnh:

| Đỉnh | Các đỉnh tiên quyết | Bậc vào |
|---|---|---:|
| \(s\) | Không có | 0 |
| \(a\) | \(s\) | 1 |
| \(b\) | \(s\) | 1 |
| \(c\) | \(a,b\) | 2 |
| \(d\) | \(a,c\) | 2 |
| \(e\) | \(b,c,d\) | 3 |

Tổng số cạnh:

\[
E=0+1+1+2+2+3=9.
\]

Ta có thể tính DP theo thứ tự topo \(s,a,b,c,d,e\). Khi xử lý mỗi đỉnh, duyệt danh sách cạnh đi ra và cập nhật các trạng thái đích. Mỗi cạnh được xét đúng một lần.

Thời gian:

\[
T=\Theta(V+E)=\Theta(6+9)
\]

cho đồ thị cụ thể này, hay \(O(V+E)\) với đồ thị có kích thước bất kỳ. Nếu chỉ viết \(O(V)\), ta sẽ bỏ sót chi phí duyệt cạnh khi một trạng thái có rất nhiều trạng thái phụ thuộc hoặc rất nhiều trạng thái tiên quyết.

## 6. Ví dụ quan trọng: số chuyển thay đổi theo độ dài đoạn trong interval DP

Quy hoạch động trên đoạn thường có số chuyển khác nhau tùy độ dài đoạn. Xét dạng bài toán mà trạng thái \(dp[i][j]\) biểu diễn chi phí tối ưu cho đoạn từ \(i\) đến \(j\). Ta thử mọi vị trí chia \(k\):

\[
dp[i][j]
=
\min_{i\le k<j}
\left(
dp[i][k]+dp[k+1][j]+cost(i,k,j)
\right).
\]

Với đoạn có độ dài:

\[
\ell=j-i+1,
\]

số vị trí chia hợp lệ là:

\[
k(i,j)=\ell-1.
\]

Như vậy, trạng thái đoạn ngắn có ít chuyển, còn trạng thái đoạn dài có nhiều chuyển. Số chuyển không đồng đều theo trạng thái.

Giả sử dãy có \(n\) phần tử và mọi đoạn liên tiếp không rỗng đều là một trạng thái. Với độ dài \(\ell\):

- Có \(n-\ell+1\) đoạn.
- Mỗi đoạn có \(\ell-1\) vị trí chia.

Tổng số ứng viên chuyển là:

\[
C(n)=\sum_{\ell=2}^{n}
(n-\ell+1)(\ell-1).
\]

Đặt \(r=\ell-1\), ta được:

\[
\begin{aligned}
C(n)
&=\sum_{r=1}^{n-1}(n-r)r\\
&=n\sum_{r=1}^{n-1}r
-\sum_{r=1}^{n-1}r^2\\
&=\frac{n(n-1)(n+1)}6\\
&=\Theta(n^3).
\end{aligned}
\]

Số trạng thái đoạn là:

\[
V=\frac{n(n+1)}2=\Theta(n^2).
\]

Vì mỗi ứng viên chia cần tính một giá trị kết hợp từ hai trạng thái con, thời gian của cách cài đặt duyệt tất cả vị trí chia là:

\[
T(n)=\Theta(V+C(n))=\Theta(n^3).
\]

Nếu biểu diễn đồ thị bằng các cạnh phụ thuộc thông thường, mỗi ứng viên chia đọc hai trạng thái con và tạo hai quan hệ phụ thuộc vào trạng thái đích. Số lần đọc/cạnh phụ thuộc theo dạng này là \(2C(n)=\Theta(n^3)\); bậc thời gian vẫn là \(\Theta(n^3)\).

Ví dụ này cho thấy chỉ đếm số trạng thái \(V=\Theta(n^2)\) sẽ đánh giá thiếu thời gian. Phần chi phí chi phối nằm ở số ứng viên chuyển thay đổi theo độ dài đoạn.

## 7. Phân biệt số chuyển hợp lệ với số ứng viên được kiểm tra

Khi cài đặt DP, vòng lặp có thể duyệt một tập ứng viên rồi kiểm tra xem ứng viên có hợp lệ hay không. Cần phân biệt:

- **Chuyển hợp lệ:** một quan hệ thực sự được dùng trong công thức DP.
- **Ứng viên được kiểm tra:** một lựa chọn mà chương trình đã duyệt, kể cả lựa chọn bị loại vì không hợp lệ.

Ví dụ, với mỗi trạng thái \(v\), chương trình thử mọi \(u\) từ 1 đến \(n\), rồi chỉ xử lý khi điều kiện \(u<v\) đúng. Đồ thị phụ thuộc có thể chỉ có \(E\) cạnh, nhưng chương trình vẫn kiểm tra \(O(nV)\) cặp nếu không giới hạn vòng lặp.

Khi đó, thời gian phải tính số ứng viên đã kiểm tra:

\[
T=O(V+C),
\]

trong đó \(C\) là tổng số ứng viên vòng lặp thực sự duyệt. Nếu mỗi ứng viên tương ứng đúng một cạnh và không có ứng viên thừa, \(C=E\), ta thu được \(O(V+E)\).

Muốn đạt cận theo số cạnh thưa, nên duyệt trực tiếp danh sách chuyển hợp lệ thay vì quét toàn bộ miền ứng viên rồi loại phần lớn chúng. Tuy nhiên, việc xây dựng danh sách đó cũng có chi phí và phải được tính vào phân tích.

## 8. Một chuyển có thể phụ thuộc vào nhiều trạng thái

Trong nhiều bài toán, một ứng viên chuyển kết hợp hai hoặc nhiều trạng thái con. Ví dụ interval DP ở phần trước có ứng viên:

\[
dp[i][k]+dp[k+1][j]+cost(i,k,j).
\]

Một ứng viên chia là một **chuyển** nhưng đọc hai trạng thái tiên quyết. Nếu đồ thị phụ thuộc chỉ dùng cạnh thường, ta biểu diễn bằng hai cạnh đi vào trạng thái đích. Nếu muốn xem cả lựa chọn chia như một đơn vị, có thể dùng siêu cạnh (hyperedge) nối tập trạng thái tiên quyết với trạng thái đích.

Vì vậy, cần nêu rõ đang đếm đại lượng nào:

- Số ứng viên chuyển \(C\).
- Số quan hệ phụ thuộc (số cạnh hoặc số lần đọc trạng thái) \(E\).
- Số thao tác kết hợp được thực hiện.

Trong ví dụ mỗi chuyển đọc hai trạng thái con, \(E=2C\) nếu đếm từng quan hệ phụ thuộc. Vì hệ số 2 là hằng số, \(E\) và \(C\) có cùng bậc tiệm cận. Nhưng với chuyển có số lượng đầu vào thay đổi, cần cộng số quan hệ phụ thuộc của từng chuyển thay vì mặc định một chuyển tương đương một cạnh.

Nếu cùng một cặp trạng thái được đọc nhiều lần trong các ứng viên khác nhau, có thể có nhiều cạnh song song hoặc nhiều lần sử dụng cùng quan hệ. Đối với phân tích thời gian, phải đếm số lần thao tác thực sự được thực hiện; một đồ thị đơn đã gộp cạnh trùng có thể không phản ánh đủ chi phí nếu chương trình vẫn xử lý các lựa chọn riêng biệt.

## 9. Số trạng thái có thể được tính một lần, nhưng cạnh vẫn được duyệt nhiều lần

Một lợi ích quan trọng của DP là lưu kết quả của trạng thái đã tính để các trạng thái khác dùng lại. Điều này tránh việc giải lặp cùng một bài toán con theo nhiều đường đi.

Tuy nhiên, lưu kết quả trạng thái không loại bỏ chi phí xét các chuyển khác nhau. Một trạng thái có thể được tính đúng một lần nhưng công thức của nó vẫn phải xét hàng nghìn ứng viên.

Ví dụ, nếu có \(V\) trạng thái và mỗi trạng thái \(v\) có \(k(v)\) ứng viên, tổng số lần xét chuyển là:

\[
E=\sum_{v\in V}k(v).
\]

DP tính mỗi trạng thái một lần nhưng vẫn phải thực hiện các thao tác tương ứng với toàn bộ \(E\) chuyển. Vì vậy, độ phức tạp có thể lớn hơn tuyến tính theo số trạng thái.

Cũng cần phân biệt số trạng thái được tạo với số trạng thái thực sự đạt tới. Nếu thuật toán chỉ tính các trạng thái có thể truy cập từ trạng thái đầu, ta có thể đặt \(V\) là số trạng thái đạt tới và \(E\) là số chuyển được duyệt trong phần đồ thị đó. Nếu cài đặt khởi tạo hoặc quét toàn bộ bảng DP, các trạng thái không đạt tới vẫn có thể tạo ra chi phí và phải được tính.

## 10. Không gian lưu đồ thị và bảng DP

Nếu lưu đồ thị phụ thuộc bằng danh sách kề, bộ nhớ để lưu đỉnh và cạnh là:

\[
S_{\mathrm{graph}}=O(V+E).
\]

Bảng giá trị DP cần thêm \(O(V)\) ô nếu mỗi trạng thái lưu một giá trị có kích thước cố định. Tổng bộ nhớ khi lưu cả đồ thị và bảng DP vẫn là:

\[
S=O(V+E).
\]

Nếu không lưu toàn bộ đồ thị mà sinh các chuyển ngay khi xử lý trạng thái, có thể giảm bộ nhớ đồ thị. Khi đó, bộ nhớ phụ phụ thuộc vào cách lưu bảng DP, hàng đợi topo, dữ liệu tạm và các chuyển cần giữ lại.

Ví dụ, với DAG có \(V\) đỉnh và \(E\) cạnh:

- Danh sách kề: \(O(V+E)\) bộ nhớ.
- Mảng bậc vào: \(O(V)\).
- Hàng đợi xử lý topo: tối đa \(O(V)\).
- Mảng \(dp\): \(O(V)\).

Tổng vẫn là \(O(V+E)\). Nếu đồ thị dày, \(E\) có thể lớn hơn nhiều so với \(V\); nếu đồ thị thưa, \(E=O(V)\) và tổng bộ nhớ là \(O(V)\).

## 11. Cách phân tích khi số chuyển không đều

Khi gặp một bài toán DP có số chuyển thay đổi theo trạng thái, hãy làm theo trình tự:

1. **Liệt kê không gian trạng thái.** Xác định chính xác mỗi đỉnh đại diện cho trạng thái nào và tổng số trạng thái \(V\).
2. **Viết công thức chuyển.** Với mỗi trạng thái \(v\), xác định tập tiên quyết hoặc các lựa chọn mà công thức phải xét.
3. **Định nghĩa \(k(v)\).** Đếm số chuyển hợp lệ hoặc số lần xét chuyển theo đúng cách cài đặt.
4. **Cộng tổng chuyển:** tính \(E=\sum_v k(v)\), hoặc tổng số ứng viên \(C\) nếu vòng lặp còn kiểm tra lựa chọn không hợp lệ.
5. **Tính công việc trên mỗi chuyển.** Nếu mỗi chuyển có chi phí hằng số, dùng \(O(V+E)\); nếu không, cộng chi phí thực tế.
6. **Kiểm tra thứ tự phụ thuộc.** Xác nhận đồ thị là DAG và có thứ tự topo hợp lệ, hoặc giải thích cơ chế xử lý chu trình nếu bài toán cho phép.
7. **Phân tích bộ nhớ.** Tách bảng DP, danh sách cạnh, hàng đợi và dữ liệu phụ.
8. **Kiểm tra các trạng thái không đạt tới.** Xác định cài đặt có bỏ qua chúng hay vẫn khởi tạo/quét toàn bộ.
9. **Kết luận theo \(V\) và \(E\).** Không thay \(E\) bằng \(V\) nếu chưa chứng minh số chuyển trung bình hoặc tối đa là hằng số.

Một cách trình bày ngắn gọn nhưng rõ ràng là:

\[
T=O\left(
V+\sum_{v\in V}k(v)
\right)
=O(V+E),
\]

với giả định mỗi trạng thái và mỗi chuyển được xử lý trong thời gian hằng số.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Có \(V\) trạng thái thì thời gian DP luôn là \(O(V)\). | Còn phải tính số chuyển; thời gian thường là \(O(V+E)\). |
| Mỗi trạng thái có cùng số chuyển. | Bậc vào hoặc số lựa chọn có thể thay đổi theo trạng thái; phải cộng \(k(v)\). |
| \(E=V\overline{k}\) có nghĩa mọi trạng thái có \(\overline{k}\) chuyển. | Đây chỉ là công thức bậc trung bình, không mô tả từng trạng thái. |
| Chỉ đếm cạnh hợp lệ là đủ. | Nếu vòng lặp kiểm tra thêm ứng viên không hợp lệ, chi phí kiểm tra đó cũng phải tính. |
| Một chuyển luôn tương đương một cạnh. | Một chuyển có thể đọc nhiều trạng thái tiên quyết; cần nêu quy ước đếm cạnh, lần đọc hoặc siêu cạnh. |
| DP lưu kết quả rồi nên không còn phải tính các chuyển lặp. | Mỗi trạng thái có thể tính một lần nhưng vẫn phải xét tất cả lựa chọn chuyển của nó. |
| Đồ thị thưa hay dày không ảnh hưởng đến thời gian. | \(E\) thay đổi theo mật độ cạnh và có thể chi phối tổng thời gian. |
| Bộ nhớ DP chỉ là \(O(V)\) trong mọi cài đặt. | Nếu lưu danh sách kề hoặc toàn bộ quan hệ phụ thuộc, còn cần \(O(E)\) bộ nhớ. |

Khi số chuyển không đều, hãy đếm theo từng trạng thái rồi cộng lại. Số trạng thái \(V\) cho biết có bao nhiêu giá trị DP cần tính; số cạnh hoặc số lần xét chuyển \(E\) cho biết tổng công việc phụ thuộc giữa chúng. Với xử lý hằng số trên mỗi trạng thái và mỗi chuyển, thời gian là \(\Theta(V+E)\). Các ví dụ như interval DP cho thấy một bảng chỉ có \(\Theta(n^2)\) trạng thái vẫn có thể cần \(\Theta(n^3)\) thao tác chuyển, vì số lựa chọn tại mỗi trạng thái tăng theo độ dài đoạn.
