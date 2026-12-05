# Ký hiệu tiệm cận với nhiều tham số

Trong nhiều bài toán, kích thước đầu vào không thể mô tả bằng một số duy nhất. Một đồ thị có số đỉnh \(V\) và số cạnh \(E\); một phép nhân ma trận có các chiều \(r\), \(s\), \(t\); một thuật toán xử lý văn bản có độ dài văn bản \(n\), độ dài mẫu \(m\); một danh sách chuỗi có số phần tử \(n\) và tổng độ dài nội dung \(S\). Nếu gộp tất cả thành một biến mà không nói rõ quan hệ giữa chúng, ta có thể che khuất nguồn chi phí chính hoặc đưa ra một kết luận chỉ đúng trong một số trường hợp.

Ký hiệu tiệm cận với nhiều tham số giúp biểu diễn thời gian và bộ nhớ theo từng chiều của đầu vào. Nó cũng buộc người phân tích nêu rõ các tham số độc lập hay có quan hệ ràng buộc, tham số nào được xem là cố định và cận được yêu cầu phải đúng đồng đều trên miền đầu vào nào.

Bài học thuộc chương **Ký hiệu tiệm cận** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Nhận diện các tham số độc lập mô tả quy mô đầu vào.
- Phát biểu cận \(O\), \(\Omega\), \(\Theta\) cho hàm có nhiều biến.
- Giải thích vai trò của miền đầu vào, quan hệ ràng buộc và chế độ tăng của các tham số.
- Rút gọn biểu thức tiệm cận khi có căn cứ về quan hệ giữa các tham số.
- Phân tích thuật toán trên đồ thị, ma trận, văn bản và cấu trúc dữ liệu có nhiều kích thước.
- Phân biệt tham số cố định với tham số tăng theo đầu vào và tránh kết luận sai về tính đa thức.

## 1. Vì sao cần nhiều tham số?

Ký hiệu \(T(n)\) rất tiện khi đầu vào có một thước đo tự nhiên, chẳng hạn số phần tử của mảng. Nhưng nhiều cấu trúc dữ liệu có hơn một chiều:

| Bài toán | Tham số | Công việc có thể phụ thuộc vào |
|---|---|---|
| Duyệt đồ thị | \(V\): số đỉnh, \(E\): số cạnh | Cả số đỉnh và số cạnh |
| Nhân ma trận \(r\times s\) với \(s\times t\) | \(r,s,t\) | Số phép nhân và cộng theo ba chiều |
| Tìm mẫu trong văn bản | \(n\): độ dài văn bản, \(m\): độ dài mẫu | Cả văn bản và mẫu |
| Xử lý mảng chuỗi | \(n\): số chuỗi, \(S\): tổng độ dài | Số phần tử và số ký tự |
| Thuật toán trên bảng | \(r\): số hàng, \(c\): số cột | Số ô \(rc\), đôi khi từng chiều riêng |

Ví dụ, hai đồ thị có cùng \(V=1.000\) đỉnh nhưng một đồ thị có 1.200 cạnh và đồ thị kia có gần nửa triệu cạnh sẽ tạo ra khối lượng công việc khác nhau cho thuật toán duyệt danh sách kề. Chỉ viết \(T(V)\) có thể khiến ta bỏ qua ảnh hưởng của mật độ cạnh.

Khi một thuật toán có hai vòng lặp lồng nhau, vòng ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần, số lần thực hiện thân vòng lặp là \(nm\). Biểu thức \(T(n,m)=\Theta(nm)\) giữ được thông tin về cả hai tham số. Chỉ có thể rút gọn thành \(\Theta(n^2)\) nếu có căn cứ cho rằng \(m=\Theta(n)\).

## 2. Hàm chi phí nhiều biến và miền đầu vào

Một hàm nhiều biến có dạng:

\[
T:\mathcal{D}\rightarrow\mathbb{R}_{\geq0},
\qquad
T(x_1,x_2,\ldots,x_d)
\]

Trong đó \(\mathcal{D}\) là miền các bộ tham số hợp lệ. Miền này rất quan trọng vì các tham số thường có ràng buộc. Với đồ thị đơn vô hướng:

\[
V\geq1,\qquad
0\leq E\leq\frac{V(V-1)}{2}
\]

Vì vậy \(V\) và \(E\) không phải hai số tự nhiên hoàn toàn tùy ý. Với phép nhân ma trận, ba chiều \(r,s,t\) phải là số nguyên dương và kích thước ma trận đầu vào lần lượt là \(rs\) và \(st\).

Khi phát biểu cận tiệm cận, cần nêu cách các tham số tăng. Có hai tình huống thường gặp:

1. **Các tham số cùng tăng:** chẳng hạn \(n\rightarrow\infty\) và \(m\rightarrow\infty\). Cận phải đúng khi từng tham số vượt ngưỡng tương ứng.
2. **Một tham số tăng, các tham số còn lại nằm trong miền cho phép:** chẳng hạn \(V\rightarrow\infty\), còn \(E\) có thể nhận mọi giá trị hợp lệ từ 0 đến \(V(V-1)/2\). Khi đó, cận được xét đồng đều trên các giá trị \(E\) hợp lệ.

Một cách tổng quát là chỉ rõ miền hoặc chế độ \(R\) đang xét. Với hai hàm không âm \(f\) và \(g\), ta viết:

\[
f=O_R(g)
\]

nếu tồn tại hằng số \(c>0\) và ngưỡng đủ lớn sao cho trên mọi bộ tham số thuộc chế độ \(R\) sau ngưỡng đó:

\[
f(\mathbf{x})\leq c\,g(\mathbf{x})
\]

Tương tự, \(f=\Omega_R(g)\) nếu tồn tại \(c>0\) sao cho \(f(\mathbf{x})\geq c\,g(\mathbf{x})\), và \(f=\Theta_R(g)\) nếu đồng thời có cận trên và cận dưới như vậy. Hằng số \(c\) không được phụ thuộc vào các tham số đang tăng; nó có thể phụ thuộc vào mô hình tính toán và những hằng số cố định đã nêu trong chế độ \(R\).

Nếu tất cả tham số cùng tăng độc lập theo nghĩa từng tọa độ, có thể viết rõ:

\[
f(n,m)=O(g(n,m))
\]

nếu tồn tại \(c,n_0,m_0>0\) sao cho với mọi cặp hợp lệ \(n\geq n_0\), \(m\geq m_0\):

\[
0\leq f(n,m)\leq c\,g(n,m)
\]

Định nghĩa tương tự áp dụng cho \(\Omega\) và \(\Theta\). Tuy nhiên, nếu \(m\) không nhất thiết tăng, không nên ngầm dùng định nghĩa “cả \(n\) và \(m\) đều tiến đến vô hạn”. Hãy phát biểu cận đồng đều theo \(n\) và mọi \(m\) hợp lệ, hoặc giới hạn miền theo quan hệ đã biết.

## 3. Ý nghĩa của O, Ω và Θ trong nhiều tham số

Ba ký hiệu tiệm cận vẫn giữ ý nghĩa quen thuộc:

- \(O(g)\): cận trên tiệm cận, hàm chi phí không tăng nhanh hơn \(g\) quá một hệ số hằng số trong chế độ đã nêu.
- \(\Omega(g)\): cận dưới tiệm cận, hàm chi phí ít nhất cùng bậc với \(g\).
- \(\Theta(g)\): cận chặt, có cả cận trên và cận dưới cùng bậc.

Điểm cần chú ý là hàm \(g\) cũng có thể chứa nhiều tham số. Ví dụ:

\[
T(n,m)=\Theta(nm+n+m)
\]

Nếu \(n,m\geq1\), tích \(nm\) không nhỏ hơn \(n\) hoặc \(m\), nên:

\[
T(n,m)=\Theta(nm)
\]

Nhưng nếu một tham số có thể bằng 0, phép rút gọn trên không còn đúng tại các trường hợp biên. Chẳng hạn vòng lặp ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần có thể thực hiện 0 lần nếu \(m=0\), trong khi chi phí khởi tạo hoặc kiểm tra vẫn có thể tỷ lệ với \(n\). Khi đó biểu thức đầy đủ như \(\Theta(n+nm)\) phản ánh rõ hơn chi phí điều khiển.

### 3.1. Cận trên và cận dưới không tự động giống nhau

Nếu đã chứng minh \(T(n,m)=O(nm)\), ta chỉ biết đây là cận trên. Muốn viết \(\Theta(nm)\), cần chứng minh thuật toán thực sự thực hiện ít nhất một số thao tác tỷ lệ với \(nm\) trên chế độ đầu vào đang xét.

Ví dụ, một thuật toán có hai vòng lặp nhưng vòng trong có thể dừng sớm. Cận trên có thể là \(O(nm)\), nhưng nếu vòng trong chỉ chạy một lần cho mọi đầu vào thì thời gian thực tế có thể là \(\Theta(n)\). Số vòng lặp tối đa không đủ để chứng minh cận dưới.

## 4. Giữ riêng tham số hay gộp thành một kích thước?

Có thể định nghĩa một thước đo tổng hợp, chẳng hạn \(N=n+m\), rồi biểu diễn thời gian theo \(N\). Cách này phù hợp khi mục tiêu là phân tích theo tổng kích thước đầu vào. Tuy nhiên, nó có thể làm mất thông tin về cấu trúc của bài toán.

Với \(n,m\geq1\):

\[
\max(n,m)\leq n+m\leq2\max(n,m)
\]

Do đó:

\[
\Theta(n+m)=\Theta(\max(n,m))
\]

Hai cách viết này tương đương về bậc tăng. Nhưng \(nm\) không thể được thay bằng một biểu thức chỉ theo \(n+m\) nếu không xác định quan hệ giữa \(n\) và \(m\). Với cùng tổng \(n+m\), tích \(nm\) có thể rất khác nhau:

- \(n=1,m=N-1\) cho \(nm=N-1\).
- \(n\) và \(m\) gần \(N/2\) cho \(nm\) gần \(N^2/4\).

Vì vậy, thuật toán có thời gian \(\Theta(nm)\) có thể chỉ tuyến tính theo \(N=n+m\) trong trường hợp một chiều cố định, nhưng có thể bậc hai theo \(N\) khi hai chiều cùng cỡ.

Một cách báo cáo tốt là giữ biểu thức nhiều tham số trước, sau đó đưa ra các trường hợp rút gọn khi biết quan hệ giữa chúng.

## 5. Ví dụ 1: duyệt đồ thị theo số đỉnh và số cạnh

Xét đồ thị được biểu diễn bằng danh sách kề. Một thuật toán duyệt toàn bộ đồ thị cần:

- Khởi tạo hoặc kiểm tra trạng thái của \(V\) đỉnh.
- Duyệt các danh sách kề, trong đó tổng số mục kề tỷ lệ với \(E\) đối với đồ thị có hướng và tỷ lệ với \(2E\) đối với đồ thị vô hướng.

Vì vậy, thời gian duyệt toàn bộ đồ thị là:

\[
T(V,E)=\Theta(V+E)
\]

Đối với BFS hoặc DFS bắt đầu từ một đỉnh nguồn, thuật toán chỉ thăm các đỉnh có thể đi tới từ nguồn. Nếu ký hiệu \(V_r,E_r\) là số đỉnh và số cạnh trong phần được thăm, chi phí sát hơn là \(O(V_r+E_r)\). Cận \(\Theta(V+E)\) phù hợp với việc duyệt toàn bộ đồ thị hoặc trường hợp phải xét toàn bộ cấu trúc.

### 5.1. Đồ thị thưa

Đồ thị thưa có số cạnh tỷ lệ với số đỉnh, chẳng hạn:

\[
E=O(V)
\]

Khi đó:

\[
V+E=O(V)
\]

Vì luôn phải xử lý \(V\) đỉnh trong một lượt duyệt toàn bộ, ta có \(T(V,E)=\Theta(V)\) trong chế độ đồ thị thưa.

### 5.2. Đồ thị dày

Với đồ thị đơn vô hướng, số cạnh tối đa là \(V(V-1)/2\). Đồ thị dày có:

\[
E=\Theta(V^2)
\]

Do đó:

\[
T(V,E)=\Theta(V+E)=\Theta(V^2)
\]

Hai trường hợp cho thấy biểu thức \(V+E\) hữu ích hơn một kết luận duy nhất \(O(V^2)\): nó giữ được chi phí tuyến tính trên đồ thị thưa và chi phí bậc hai trên đồ thị dày.

### 5.3. Ảnh hưởng của cách biểu diễn

Nếu dùng ma trận kề, để duyệt các láng giềng của một đỉnh, thuật toán có thể phải quét cả hàng gồm \(V\) ô. Duyệt toàn bộ các đỉnh theo cách này thường tốn \(\Theta(V^2)\), bất kể đồ thị thưa hay dày. Cùng một bài toán, mô hình dữ liệu khác nhau dẫn đến biểu thức chi phí khác nhau.

## 6. Ví dụ 2: nhân hai ma trận chữ nhật

Cho ma trận \(A\) có kích thước \(r\times s\) và ma trận \(B\) có kích thước \(s\times t\). Tích \(C=AB\) có kích thước \(r\times t\). Mỗi phần tử:

\[
C_{ij}=\sum_{k=1}^{s}A_{ik}B_{kj}
\]

Để tính một phần tử, thuật toán chuẩn dùng \(s\) phép nhân và \(s-1\) phép cộng. Có \(rt\) phần tử đầu ra. Vì vậy, số phép nhân là \(rst\), số phép cộng là \(rt(s-1)\), và thời gian số học theo mô hình RAM đơn giản là:

\[
T(r,s,t)=\Theta(rst)
\]

với \(r,s,t\geq1\). Nếu chỉ viết \(T(n)=\Theta(n^3)\), ta đã ngầm giả định ba chiều đều bằng \(n\). Với ma trận chữ nhật, giả định đó có thể sai.

Dung lượng đầu vào gồm \(rs+st\) phần tử, còn kết quả có \(rt\) phần tử. Nếu cần lưu toàn bộ ba ma trận, bộ nhớ có bậc:

\[
M(r,s,t)=\Theta(rs+st+rt)
\]

Nếu tính tại chỗ hoặc ghi kết quả theo khối, nhu cầu bộ nhớ phụ có thể khác; cần nói rõ quy ước tính bộ nhớ.

## 7. Ví dụ 3: hai độ dài trong xử lý văn bản

Giả sử văn bản có \(n\) ký tự và mẫu tìm kiếm có \(m\) ký tự. Thuật toán tìm mẫu ngây thơ thử mẫu tại từng vị trí có thể:

~~~text
NaiveSearch(text, pattern):
    n = length(text)
    m = length(pattern)
    for start = 0 to n - m:
        j = 0
        while j < m and text[start + j] == pattern[j]:
            j = j + 1
        if j == m:
            report(start)
~~~

Giả sử \(1\leq m\leq n\). Có \(n-m+1\) vị trí bắt đầu. Tại mỗi vị trí, vòng trong kiểm tra tối đa \(m\) ký tự. Vì vậy, cận trên là:

\[
T(n,m)=O((n-m+1)m)
\]

và cũng có thể viết \(O(nm)\). Trong trường hợp xấu nhất, chẳng hạn văn bản và mẫu có các tiền tố dài giống nhau nhưng không khớp ở ký tự cuối, thuật toán có thể kiểm tra gần \(m\) ký tự tại mỗi vị trí, nên cận xấu nhất là:

\[
T(n,m)=\Theta((n-m+1)m)
\]

Nếu \(m>n\), không có vị trí nào để thử và thuật toán có thể kết thúc sau chi phí kiểm tra độ dài, thay vì áp dụng công thức trên.

Các chế độ khác nhau cho kết quả khác nhau:

- Nếu \(m\) là hằng số, thời gian xấu nhất là \(\Theta(n)\).
- Nếu \(m=\Theta(n)\), thời gian xấu nhất là \(\Theta(n^2)\).
- Nếu \(m=O(\log n)\), cận trên là \(O(n\log n)\).

Một biểu thức hai tham số thể hiện chính xác ảnh hưởng của độ dài mẫu; việc rút gọn chỉ nên thực hiện sau khi nêu quan hệ giữa \(m\) và \(n\).

## 8. Quan hệ giữa các tham số và phép rút gọn

Các quan hệ thường gặp có thể giúp đơn giản biểu thức:

| Quan hệ đã biết | Biểu thức ban đầu | Có thể rút gọn |
|---|---|---|
| \(m=\Theta(n)\) | \(\Theta(nm)\) | \(\Theta(n^2)\) |
| \(m=O(n)\), \(n\geq1\) | \(O(n^2+nm)\) | \(O(n^2)\) |
| \(m\leq n^2\), \(n\geq1\) | \(O(n^2+m)\) | \(O(n^2)\) |
| \(m=O(1)\) | \(O(nm+n)\) | \(O(n)\) |
| \(m=O(\log n)\) | \(O(nm+n)\) | \(O(n\log n)\) |
| \(n,m\geq1\) | \(\Theta(n+m)\) | \(\Theta(\max(n,m))\) |

Lưu ý rằng quan hệ \(m=O(n)\) chỉ cho một cận trên. Muốn thay \(\Theta(nm)\) bằng \(\Theta(n^2)\), cần \(m=\Theta(n)\), tức cả cận trên và cận dưới tuyến tính.

### 8.1. Ví dụ rút gọn có điều kiện

Giả sử:

\[
T(n,m)=n^2+nm+m^2
\]

Nếu \(m=\Theta(n)\), cả ba số hạng đều có bậc \(n^2\), do đó:

\[
T(n,m)=\Theta(n^2)
\]

Nếu \(m=O(1)\), số hạng \(n^2\) chi phối và \(T(n,m)=\Theta(n^2)\).

Nếu \(m=\Theta(n^2)\), số hạng \(m^2\) chi phối và:

\[
T(n,m)=\Theta(n^4)
\]

Nếu không biết quan hệ giữa \(n\) và \(m\), nên giữ biểu thức \(n^2+nm+m^2\). Không thể chọn một số hạng chi phối trên mọi bộ tham số chỉ bằng cách nhìn hình thức.

## 9. Cộng, nhân và so sánh các cận nhiều tham số

Với các hàm không âm trên cùng miền tham số, những quy tắc cơ bản vẫn áp dụng:

**Cộng chi phí tuần tự.** Nếu một chương trình thực hiện hai giai đoạn có chi phí \(O(f)\) và \(O(g)\), tổng chi phí là:

\[
O(f)+O(g)=O(f+g)
\]

Không phải lúc nào cũng được bỏ một số hạng. Chỉ bỏ được khi chứng minh số hạng đó không lớn hơn bậc của số hạng còn lại trong miền đang xét.

**Vòng lặp lồng nhau.** Nếu vòng ngoài chạy \(f(n,m)\) lần và mỗi lượt thực hiện \(g(n,m)\) công việc, tổng chi phí thường là tích:

\[
O(f)\cdot O(g)=O(fg)
\]

Điều này cần giả định cận cho vòng trong đúng ở mọi lượt; nếu số lượt hoặc độ dài vòng trong phụ thuộc trạng thái, phải lập tổng thay vì nhân hai cận tùy tiện.

**So sánh theo miền.** Để chứng minh \(f(n,m)=O(g(n,m))\), hãy tìm một hằng số không phụ thuộc \(n,m\) sao cho bất đẳng thức đúng trên toàn miền đã nêu. Một quan hệ đúng khi \(m\leq n\) có thể sai khi \(m\) không bị giới hạn.

Ví dụ, \(n+m=O(n)\) chỉ đúng nếu \(m=O(n)\). Nếu \(m\) có thể lớn tùy ý so với \(n\), không thể bỏ \(m\). Tương tự, \(n^2+m=O(n^2)\) cần giả định \(m=O(n^2)\).

## 10. Tham số cố định và tham số đầu vào

Trong một bài toán, một tham số có thể được giữ cố định khi kích thước đầu vào tăng. Ví dụ, một thuật toán xử lý \(n\) bản ghi, mỗi bản ghi có tối đa \(k\) trường, trong đó \(k\) là một hằng số do định dạng quy định. Khi ấy, \(O(nk)\) có thể rút gọn thành \(O(n)\).

Nhưng nếu \(k\) là dữ liệu do người dùng cung cấp và có thể tăng cùng \(n\), thì \(k\) không phải hằng số. Khi đó \(O(nk)\) không thể tự động gọi là tuyến tính theo \(n\).

Một điểm quan trọng khi nói về thời gian đa thức là số mũ phải cố định, không phụ thuộc kích thước đầu vào. Nếu \(k\) cố định, \(O(n^k)\) là đa thức theo \(n\). Nếu \(k\) cũng là tham số đầu vào, biểu thức \(n^k\) nói chung không phải thời gian đa thức theo tổng kích thước đầu vào \(N=n+k\).

Vì vậy, khi một đề bài nói “cho \(k\) cố định”, hãy ghi nhận giả định đó trong phân tích. Khi \(k\) thay đổi, phải giữ \(k\) trong hàm chi phí hoặc dùng một khuôn khổ phân tích tham số phù hợp.

## 11. Kích thước đầu vào và biểu diễn dữ liệu

Hai tham số logic có thể chưa đủ nếu kích thước biểu diễn của phần tử cũng thay đổi. Ví dụ, đồ thị có \(V\) đỉnh và \(E\) cạnh, nhưng nhãn mỗi đỉnh có thể là số nguyên lớn hoặc chuỗi dài. Nếu thuật toán chỉ duyệt cấu trúc liên kết, \(V,E\) có thể đủ; nếu nó so sánh hoặc sao chép nhãn, cần thêm tổng độ dài nhãn \(S\).

Một hàm chi phí có thể có dạng:

\[
T(V,E,S)=O(V+E+S)
\]

Trong đó \(V+E\) mô tả thao tác cấu trúc và \(S\) mô tả công việc đọc nội dung nhãn. Nếu nhãn có độ dài cố định, \(S=O(V)\) và có thể rút gọn thành \(O(V+E)\). Nếu nhãn dài biến đổi, không được bỏ \(S\) khi thuật toán thật sự đọc toàn bộ nhãn.

Tương tự, với ma trận chứa số nguyên lớn, số phép nhân theo kích thước ma trận không mô tả toàn bộ chi phí bit nếu độ dài toán hạng cũng tăng. Khi đó cần giữ thêm tham số \(b\) cho số bit của phần tử hoặc nêu một cận theo \(b\).

## 12. Cách đọc một biểu thức nhiều tham số

Khi gặp \(T(n,m)=O(nm+n+m)\), hãy diễn giải từng thành phần:

- \(nm\) có thể đến từ một cặp vòng lặp hoặc việc so sánh mọi cặp phần tử.
- \(n\) có thể đến từ khởi tạo hoặc quét danh sách thứ nhất.
- \(m\) có thể đến từ đọc hoặc quét danh sách thứ hai.
- Quan hệ giữa \(n\) và \(m\) quyết định có thể rút gọn biểu thức hay không.

Biểu thức này không có nghĩa thời gian luôn là tích \(nm\). Nếu \(n,m\geq1\), tích đã chi phối hai số hạng còn lại và có thể viết \(O(nm)\). Nhưng nếu một chiều có thể bằng 0, các chi phí khởi tạo vẫn có thể tồn tại; cần giữ các số hạng thích hợp hoặc tách trường hợp biên.

Khi một cận được báo cáo, cần biết nó là:

- Cận trên cho mọi đầu vào hợp lệ.
- Cận dưới trong trường hợp xấu nhất hoặc một lớp đầu vào cụ thể.
- Cận chặt trong một chế độ tăng đã xác định.
- Cận kỳ vọng theo một phân phối đầu vào hoặc lựa chọn ngẫu nhiên đã nêu.

Ký hiệu \(O\), \(\Omega\), \(\Theta\) tự nó không nói đó là trường hợp tốt nhất, xấu nhất hay trung bình. Các thuộc tính đó phải được mô tả riêng.

## 13. Những lỗi thường gặp

- **Gộp tham số quá sớm.** Thay \(n,m\) bằng một biến tổng hợp có thể che mất trường hợp một chiều lớn hơn nhiều chiều kia.
- **Giả định các tham số cùng cỡ mà không có căn cứ.** Chỉ được thay \(m\) bằng \(n\) khi đề bài hoặc miền đầu vào cho biết quan hệ tương ứng.
- **Bỏ một số hạng khi chưa chứng minh nó bị chi phối.** \(n+m=O(n)\) không đúng nếu \(m\) có thể lớn hơn \(n\) không giới hạn.
- **Nhầm cận trên với cận chặt.** Có \(O(nm)\) không đủ để kết luận \(\Theta(nm)\).
- **Không nêu miền đầu vào.** Đồ thị, ma trận và chuỗi đều có ràng buộc kích thước riêng; các cận cần đúng trên miền hợp lệ.
- **Dùng hằng số phụ thuộc tham số đang tăng.** Hệ số trong định nghĩa tiệm cận phải độc lập với các tham số biến thiên.
- **Coi tham số đầu vào là hằng số.** Một \(k\) do người dùng chọn không tự trở thành hằng số chỉ vì công thức viết gọn.
- **Bỏ qua biểu diễn dữ liệu.** Đếm số đỉnh hoặc số phần tử chưa phản ánh chi phí đọc nhãn dài, số nguyên lớn hoặc chuỗi.
- **Không phân biệt chế độ tăng.** Cận đồng đều theo mọi \(m\) hợp lệ có thể khác cận khi \(m=\Theta(n)\).

## 14. Quy trình phân tích hàm nhiều tham số

Trước khi kết luận độ phức tạp, hãy làm theo trình tự:

1. Liệt kê mọi tham số có thể thay đổi và giải thích ý nghĩa của từng tham số.
2. Xác định miền hợp lệ và các ràng buộc giữa tham số.
3. Chọn mô hình chi phí: phép toán RAM, bit, bộ nhớ, I/O hoặc một tài nguyên cụ thể.
4. Đếm công việc theo từng tham số, giữ nguyên biểu thức nhiều biến.
5. Xác định chế độ tăng: tất cả cùng tăng, một tham số tăng đồng đều theo tham số khác, hay một số tham số được cố định.
6. Chứng minh cận trên và cận dưới riêng nếu muốn kết luận \(\Theta\).
7. Chỉ rút gọn biểu thức khi quan hệ tham số bảo đảm số hạng bị bỏ không chi phối.
8. Báo cáo cả biểu thức tổng quát và các trường hợp quan trọng như đầu vào thưa, dày, dài hoặc có kích thước cân bằng.

## 15. Bài tập tự luyện

**Bài 1.** Một thuật toán thực hiện \(n\) vòng lặp bên ngoài và \(m\) vòng lặp bên trong ở mỗi lượt. Hãy viết thời gian theo hai tham số. Nếu \(m=\Theta(n)\), biểu thức rút gọn là gì?

**Gợi ý đáp án:** Có \(nm\) lượt thực hiện thân vòng lặp, nên thời gian là \(\Theta(nm)\) nếu mỗi lượt tốn thời gian hằng số và \(n,m\geq1\). Khi \(m=\Theta(n)\), thời gian trở thành \(\Theta(n^2)\).

**Bài 2.** Một thuật toán duyệt toàn bộ đồ thị bằng danh sách kề có thời gian \(\Theta(V+E)\). Hãy rút gọn trong trường hợp đồ thị thưa \(E=O(V)\) và đồ thị dày \(E=\Theta(V^2)\).

**Gợi ý đáp án:** Với đồ thị thưa, \(V+E=O(V)\), đồng thời chi phí xét \(V\) đỉnh tạo cận dưới tuyến tính nên thời gian là \(\Theta(V)\). Với đồ thị dày, \(E=\Theta(V^2)\) chi phối \(V\), nên thời gian là \(\Theta(V^2)\).

**Bài 3.** Một chương trình có thời gian \(T(n,m)=n^2+nm+m^2\). Hãy xác định bậc khi \(m=\Theta(n)\), khi \(m=O(1)\), và khi \(m=\Theta(n^2)\).

**Gợi ý đáp án:**

- Nếu \(m=\Theta(n)\), cả ba số hạng có bậc \(n^2\), nên \(T=\Theta(n^2)\).
- Nếu \(m=O(1)\), số hạng \(n^2\) chi phối, nên \(T=\Theta(n^2)\).
- Nếu \(m=\Theta(n^2)\), số hạng \(m^2\) có bậc \(n^4\), nên \(T=\Theta(n^4)\).

**Bài 4.** Một thuật toán xử lý \(n\) bản ghi, mỗi bản ghi có tối đa \(k\) trường. Khi nào \(O(nk)\) có thể viết thành \(O(n)\)? Vì sao không được làm như vậy khi \(k\) là dữ liệu đầu vào không bị giới hạn?

**Gợi ý đáp án:** Nếu \(k\) là hằng số độc lập với \(n\), ta có \(nk=\Theta(n)\) theo \(n\). Nếu \(k\) có thể tăng cùng đầu vào, hệ số \(k\) không còn là hằng số; thời gian phải giữ dạng \(O(nk)\) hoặc rút gọn dựa trên một quan hệ cụ thể giữa \(k\) và \(n\).

## Kết luận

Ký hiệu tiệm cận với nhiều tham số mô tả đúng hơn những bài toán có nhiều chiều kích thước như đồ thị, ma trận, văn bản và mảng phần tử biến đổi. Một kết luận tiệm cận phải gắn với miền đầu vào, quan hệ giữa các tham số và chế độ tăng đang xét. Hãy giữ các tham số riêng trong quá trình đếm, chứng minh cận trên và cận dưới trên cùng miền, rồi mới rút gọn bằng các quan hệ đã biết. Cách làm này giúp biểu thức độ phức tạp phản ánh đúng nguồn chi phí và tránh đánh giá sai khi quy mô các chiều thay đổi độc lập.
