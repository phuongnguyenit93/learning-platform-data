# Chi phí bằng số trạng thái nhân chi phí chuyển trong đúng điều kiện

Quy hoạch động giải một bài toán bằng cách chia nó thành các trạng thái con, tính mỗi trạng thái một lần rồi tái sử dụng kết quả. Khi phân tích thời gian, ta thường gặp công thức:

\[
\text{Thời gian} \approx
\text{số trạng thái}\times
\text{chi phí xử lý mỗi trạng thái}
\]

Công thức này rất hữu ích, nhưng chỉ đúng khi xác định chính xác trạng thái nào được tính, mỗi trạng thái được xử lý bao nhiêu lần và một lần chuyển trạng thái tốn bao nhiêu công việc. Nếu mỗi trạng thái có số lựa chọn khác nhau, hoặc mỗi lựa chọn cần một phép tính không hằng số, chỉ nhân số trạng thái với một con số chung có thể cho kết quả sai.

Bài học này xây dựng cách đếm chi phí quy hoạch động từ tập trạng thái và các chuyển tiếp. Ta sẽ phân biệt số trạng thái có thể có với số trạng thái thực sự được xử lý, đếm chuyển tiếp theo từng trạng thái và tính riêng thời gian, bộ nhớ.

## 1. Trạng thái, chuyển trạng thái và thứ tự tính

Một lời giải quy hoạch động cần xác định ba thành phần:

- **Trạng thái:** mô tả đầy đủ phần bài toán mà kết quả phụ thuộc vào. Có thể là một chỉ số, một cặp chỉ số, một tập con hoặc một tổ hợp nhiều tham số.
- **Chuyển trạng thái:** công thức tính giá trị của một trạng thái từ các trạng thái nhỏ hơn hoặc đã biết.
- **Trường hợp cơ sở:** những trạng thái có thể trả lời trực tiếp mà không cần giải tiếp trạng thái con.

Ví dụ, với dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1
\]

\[
F(n)=F(n-1)+F(n-2),\quad n\geq2
\]

Trạng thái là chỉ số \(i\), giá trị của trạng thái là \(F(i)\), và trạng thái \(i\) có tối đa hai chuyển tiếp đến \(i-1\) và \(i-2\).

Nếu dùng đệ quy có ghi nhớ, mỗi trạng thái \(i\) được tính lần đầu rồi lưu lại. Các lần gặp lại chỉ tra cứu kết quả. Để tính \(F(n)\), có \(n+1\) trạng thái từ 0 đến \(n\), mỗi trạng thái có tối đa hai chuyển tiếp. Nếu phép cộng và tra cứu có chi phí hằng số, thời gian là \(O(n)\).

### 1.1. Đồ thị phụ thuộc của quy hoạch động

Có thể biểu diễn bài toán quy hoạch động bằng một đồ thị có hướng:

- Mỗi đỉnh là một trạng thái.
- Cạnh từ trạng thái \(s\) đến trạng thái \(t\) thể hiện việc tính \(s\) cần kết quả của \(t\).
- Các trạng thái cơ sở không cần cạnh đi ra đến trạng thái nhỏ hơn.
- Thứ tự tính phải bảo đảm các trạng thái phụ thuộc đã có kết quả trước khi được dùng.

Trong nhiều bài toán, đồ thị phụ thuộc là một DAG (đồ thị có hướng không chu trình). Khi đó, ta có thể tính theo thứ tự tô-pô, hoặc theo một thứ tự chỉ số phù hợp như tăng dần \(i\), tăng dần \(j\).

Đệ quy có ghi nhớ thường duyệt các trạng thái có thể đi tới từ trạng thái ban đầu. Cách lập bảng từ dưới lên có thể duyệt toàn bộ miền chỉ số đã thiết kế, kể cả một số trạng thái không cần thiết cho truy vấn cụ thể.

## 2. Đếm số trạng thái

Gọi \(S\) là số trạng thái thực sự được xử lý trong một lần chạy. Đây là đại lượng đầu tiên cần xác định.

### 2.1. Số trạng thái theo các chiều

Nếu trạng thái có một chỉ số \(i\) từ 0 đến \(n\), số trạng thái tối đa là \(n+1=O(n)\).

Nếu trạng thái có hai chỉ số \(i,j\), với:

\[
0\leq i\leq n,\qquad 0\leq j\leq m
\]

thì bảng có:

\[
(n+1)(m+1)=O(nm)
\]

trạng thái.

Với trạng thái nhiều chiều, số ô của bảng thường là tích kích thước các chiều. Ví dụ, trạng thái \((i,j,k)\) có miền kích thước lần lượt \(n+1,m+1,p+1\), thì bảng đầy đủ có \(O(nmp)\) ô.

Không nên chỉ đếm một chiều của trạng thái. Nếu bỏ sót một tham số trong khóa trạng thái, hai bài toán con khác nhau có thể bị gộp nhầm, làm sai kết quả và cả phép đếm độ phức tạp.

### 2.2. Trạng thái có thể có và trạng thái được xử lý

Cần phân biệt:

- **Không gian trạng thái tiềm năng:** mọi trạng thái thuộc miền chỉ số hoặc miền giá trị đã định nghĩa.
- **Trạng thái đạt tới:** các trạng thái có thể được truy cập từ trạng thái ban đầu thông qua các chuyển tiếp hợp lệ.
- **Trạng thái được xử lý:** trạng thái mà chương trình thực sự tính hoặc duyệt.

Với memoization, số trạng thái được xử lý thường bằng số trạng thái đạt tới, nếu mỗi trạng thái chỉ được tính khi cần. Với bảng bottom-up, chương trình có thể xử lý toàn bộ bảng, kể cả trạng thái không đạt tới từ trạng thái đích.

Ví dụ, nếu một bài toán có bảng kích thước \(n\times m\) nhưng truy vấn chỉ cần một vùng tam giác của bảng, memoization có thể chỉ tính vùng đạt tới. Ngược lại, một vòng lặp lồng nhau đi qua mọi cặp \((i,j)\) sẽ xử lý đủ \(O(nm)\) ô.

Vì vậy, khi báo cáo số trạng thái, hãy nói rõ đó là số ô của bảng hay số trạng thái thực tế được tính.

## 3. Đếm số chuyển tiếp tại mỗi trạng thái

Gọi \(d(s)\) là số chuyển tiếp hoặc lựa chọn được xét khi xử lý trạng thái \(s\). Tổng số chuyển tiếp được duyệt là:

\[
E=\sum_{s\in\mathcal S_{\mathrm{processed}}}d(s)
\]

Nếu mọi trạng thái có không quá \(D\) chuyển tiếp:

\[
d(s)\leq D
\]

thì:

\[
E\leq SD
\]

Nếu mỗi chuyển tiếp được xử lý trong \(O(1)\), tổng thời gian cho phần chuyển trạng thái là \(O(SD)\).

Khi \(D\) là hằng số, công thức rút gọn thành:

\[
O(S)
\]

Đây là cơ sở của quy tắc quen thuộc “số trạng thái nhân số chuyển tiếp tối đa”. Tuy nhiên, nếu \(D\) phụ thuộc vào kích thước đầu vào, phải giữ \(D\) trong biểu thức. Nếu số chuyển tiếp thay đổi đáng kể giữa các trạng thái, có thể tính trực tiếp tổng \(E\) để có cận chặt hơn.

### 3.1. Chi phí của một chuyển tiếp không phải lúc nào cũng hằng số

Một chuyển tiếp có thể cần:

- Tra cứu một giá trị đã lưu.
- Cộng hoặc so sánh một số cố định giá trị.
- Quét một danh sách ứng viên.
- Sao chép một chuỗi hoặc một tập hợp.
- Tính một hàm phụ có chi phí riêng.

Gọi \(c(s,t)\) là chi phí xử lý chuyển tiếp từ trạng thái \(s\) đến trạng thái phụ thuộc \(t\). Khi đó, phần chi phí chuyển trạng thái có dạng:

\[
T_{\mathrm{trans}}
=
\sum_{s\in\mathcal S_{\mathrm{processed}}}
\sum_{t\in\mathrm{Next}(s)}c(s,t)
\]

Nếu mỗi chuyển tiếp có chi phí không quá \(C\), ta có:

\[
T_{\mathrm{trans}}=O(EC)
\]

Khi \(E\leq SD\), suy ra \(O(SDC)\). Công thức \(O(SD)\) chỉ dùng được khi \(C=O(1)\), hoặc khi chi phí chuyển đã được tính gộp vào \(D\).

## 4. Công thức tổng quát cho thời gian quy hoạch động

Ngoài chuyển tiếp, chương trình còn phải tạo khóa trạng thái, kiểm tra đã tính hay chưa, khởi tạo giá trị và có thể dựng lại lời giải.

Một mô hình tổng quát là:

\[
T=
T_{\mathrm{state}}
+T_{\mathrm{lookup}}
+T_{\mathrm{trans}}
+T_{\mathrm{reconstruct}}
\]

Trong đó:

- \(T_{\mathrm{state}}\): chi phí tạo hoặc liệt kê trạng thái.
- \(T_{\mathrm{lookup}}\): chi phí tra cứu bảng hoặc map.
- \(T_{\mathrm{trans}}\): chi phí xét các chuyển tiếp.
- \(T_{\mathrm{reconstruct}}\): chi phí dựng lại lời giải nếu cần.

Nếu mỗi trạng thái được xử lý một lần, chi phí khởi tạo và tra cứu là \(O(1)\), mỗi trạng thái xét tối đa \(D\) chuyển tiếp với chi phí \(O(1)\), và không có bước dựng lời giải lớn hơn, thì:

\[
T=O(SD)
\]

Nếu \(D=O(1)\), thời gian là \(O(S)\).

Với mảng hoặc bảng truy cập trực tiếp, tra cứu theo chỉ số thường có chi phí \(O(1)\). Với bảng băm, tra cứu thường được phân tích với chi phí kỳ vọng \(O(1)\), nhưng cần ghi rõ giả định về hàm băm và va chạm. Nếu tra cứu bằng cây cân bằng, chi phí có thể là \(O(\log S)\), làm tổng thời gian tăng tương ứng.

## 5. Ví dụ: quy hoạch động cho dãy con chung dài nhất (LCS)

Cho hai chuỗi \(A\) và \(B\) có độ dài lần lượt là \(m\) và \(n\). Bài toán LCS tìm độ dài dãy con chung dài nhất của hai chuỗi.

Định nghĩa:

\[
dp[i][j]=\text{độ dài LCS của }A[0..i-1]\text{ và }B[0..j-1]
\]

Trường hợp cơ sở:

\[
dp[0][j]=0,\qquad dp[i][0]=0
\]

Với \(i,j>0\):

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&A[i-1]=B[j-1]\\
\max(dp[i-1][j],dp[i][j-1]),&A[i-1]\ne B[j-1]
\end{cases}
\]

### 5.1. Đếm trạng thái

Có các chỉ số:

\[
0\leq i\leq m,\qquad0\leq j\leq n
\]

Do đó số ô của bảng là:

\[
S=(m+1)(n+1)=O(mn)
\]

### 5.2. Đếm chuyển tiếp

Mỗi trạng thái nội bộ chỉ cần xét một trong hai dạng:

- Nếu hai ký tự bằng nhau: lấy trạng thái chéo và cộng 1.
- Nếu khác nhau: so sánh hai trạng thái phía trên và bên trái.

Số lựa chọn và phép tính tại mỗi ô là hằng số, nên \(D=O(1)\) và chi phí mỗi chuyển tiếp cũng là \(O(1)\).

Vì vậy:

\[
T=O(SD)=O(mn)
\]

Nếu cần tính toàn bộ bảng, có \(\Theta(mn)\) ô được xử lý, nên thời gian là \(\Theta(mn)\).

### 5.3. Không gian

Bảng lưu \((m+1)(n+1)\) giá trị, nên không gian là:

\[
S_{\mathrm{memory}}=O(mn)
\]

Nếu chỉ cần độ dài LCS, mỗi hàng chỉ phụ thuộc hàng trước và một số giá trị trong hàng hiện tại. Có thể dùng hai hàng để giảm bộ nhớ xuống \(O(\min(m,n))\) sau khi đặt chuỗi ngắn hơn làm chiều cột. Nếu cần dựng lại chính dãy con, phải lưu thêm thông tin hoặc dùng kỹ thuật khôi phục phù hợp.

## 6. Ví dụ: bài toán ba lô 0/1

Có \(n\) vật, vật thứ \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa \(W\). Mỗi vật được chọn tối đa một lần.

Định nghĩa:

\[
dp[i][c]=\text{giá trị lớn nhất dùng các vật đầu tiên và sức chứa }c
\]

với \(0\leq i\leq n\), \(0\leq c\leq W\).

Trường hợp cơ sở:

\[
dp[0][c]=0
\]

Với vật \(i\), nếu \(w_i>c\), không thể lấy vật đó:

\[
dp[i][c]=dp[i-1][c]
\]

Nếu \(w_i\leq c\), có hai lựa chọn:

\[
dp[i][c]=
\max\left(
dp[i-1][c],
v_i+dp[i-1][c-w_i]
\right)
\]

### 6.1. Đếm trạng thái và chuyển tiếp

Có:

\[
S=(n+1)(W+1)=O(nW)
\]

trạng thái. Mỗi trạng thái có tối đa hai lựa chọn, do đó \(D=2=O(1)\). Mỗi lựa chọn cần phép tra cứu và phép so sánh hằng số trong mô hình bảng truy cập trực tiếp.

Suy ra:

\[
T=O(nW)
\]

Với cách điền bảng đầy đủ, thời gian là \(\Theta(nW)\). Không gian bảng là \(O(nW)\).

### 6.2. Giảm bộ nhớ xuống một chiều

Nếu chỉ cần giá trị tối ưu, có thể dùng mảng \(dp[c]\) và cập nhật sức chứa theo thứ tự giảm dần:

    for each item i:
        for c from W down to w[i]:
            dp[c] = max(dp[c], value[i] + dp[c - w[i]])

Thứ tự giảm dần bảo đảm \(dp[c-w_i]\) vẫn đại diện cho kết quả trước khi xét vật \(i\). Nếu duyệt tăng dần, một vật có thể bị dùng nhiều lần trong cùng lượt, biến bài toán thành dạng ba lô không giới hạn.

Cách tối ưu này vẫn xử lý \(O(nW)\) chuyển tiếp, nhưng bộ nhớ giảm xuống \(O(W)\). Đây là ví dụ cho thấy tối ưu không gian có thể thay đổi cách lưu trạng thái mà không thay đổi số phép chuyển trạng thái về bậc tiệm cận.

## 7. Khi số chuyển tiếp phụ thuộc vào trạng thái

Không phải mọi bài toán đều có số lựa chọn hằng số tại mỗi trạng thái.

Xét bài toán cắt thanh: thanh dài \(i\) có thể được cắt thành đoạn đầu dài \(j\), với \(1\leq j\leq i\). Một dạng truy hồi là:

\[
dp[i]=\max_{1\leq j\leq i}
\left(price[j]+dp[i-j]\right)
\]

Có \(S=n+1=O(n)\) trạng thái, nhưng trạng thái \(i\) xét \(d(i)=i\) lựa chọn.

Tổng số lựa chọn:

\[
E=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Mỗi lựa chọn có chi phí hằng số, nên thời gian là:

\[
T=\Theta(n^2)
\]

Nếu chỉ lấy số trạng thái \(O(n)\) nhân với “một chuyển tiếp” mà quên trạng thái \(i\) xét \(i\) lựa chọn, ta sẽ kết luận sai \(O(n)\). Cách đúng là dùng \(E=\sum_s d(s)\), hoặc dùng cận tối đa \(D=n\) để có cận trên \(O(SD)=O(n^2)\).

## 8. Top-down và bottom-up ảnh hưởng đến số trạng thái được xử lý

Hai cách cài đặt quy hoạch động có thể dùng cùng công thức chuyển nhưng xử lý số lượng trạng thái khác nhau.

### 8.1. Top-down với memoization

Top-down bắt đầu từ trạng thái cần trả lời, gọi đệ quy đến các trạng thái phụ thuộc và lưu kết quả khi tính xong.

Ưu điểm:

- Chỉ tính trạng thái đạt tới từ trạng thái ban đầu.
- Tự nhiên khi công thức đệ quy đã rõ.
- Có thể tiết kiệm thời gian nếu chỉ một phần nhỏ miền trạng thái cần thiết.

Chi phí phụ:

- Gọi hàm và quản lý stack.
- Tra cứu bảng ghi nhớ.
- Có thể tốn stack tỷ lệ với độ sâu đệ quy.

Nếu có \(S_r\) trạng thái đạt tới và mỗi trạng thái được memoize đúng một lần, ta phân tích theo \(S_r\), không nhất thiết theo toàn bộ số ô của bảng tiềm năng.

### 8.2. Bottom-up với bảng

Bottom-up xác định thứ tự tính rồi điền bảng từ trạng thái cơ sở lên trạng thái lớn hơn.

Ưu điểm:

- Không cần stack đệ quy.
- Thứ tự tính và bộ nhớ thường dễ dự đoán.
- Dễ tối ưu bảng, ví dụ chỉ giữ các hàng hoặc lớp trạng thái cần thiết.

Nếu vòng lặp đi qua toàn bộ miền trạng thái, thời gian phụ thuộc số ô được duyệt, kể cả những ô không cần cho một truy vấn cụ thể. Có thể thêm điều kiện để bỏ qua trạng thái không hợp lệ, nhưng vẫn cần tính chi phí kiểm tra các ô đó.

### 8.3. Bảng so sánh

| Khía cạnh | Top-down có ghi nhớ | Bottom-up |
|---|---|---|
| Trạng thái được tính | Thường chỉ trạng thái đạt tới | Thường là toàn bộ miền được duyệt |
| Thứ tự | Theo lời gọi phụ thuộc | Theo thứ tự vòng lặp |
| Stack | Có thể cần \(O(H)\), với \(H\) là độ sâu | Thường không cần stack đệ quy |
| Tra cứu | Thường qua map hoặc bảng | Thường qua mảng/bảng trực tiếp |
| Hợp khi | Miền trạng thái lớn nhưng ít trạng thái được dùng | Phần lớn trạng thái đều cần tính |

Cần so sánh số trạng thái thực tế và chi phí quản lý của từng cách, thay vì cho rằng một cách luôn nhanh hơn.

## 9. Khi nào công thức S nhân D không đủ?

Công thức \(O(SD)\) cần được mở rộng trong một số tình huống.

### 9.1. Chuyển tiếp có chi phí không hằng số

Nếu mỗi chuyển tiếp cần tìm kiếm trong một danh sách dài \(L\), tổng chi phí có thể là \(O(SDL)\), tùy \(L\) có thay đổi theo trạng thái hay không.

Nếu mỗi chuyển tiếp sao chép một chuỗi dài \(n\), chi phí sao chép có thể là \(O(n)\), dù số chuyển tiếp chỉ là một hằng số.

### 9.2. Tạo trạng thái và khóa tốn thời gian

Nếu trạng thái là một chuỗi dài \(k\) ký tự và mỗi lần tạo khóa cần sao chép hoặc băm toàn bộ chuỗi, chi phí có thể là \(O(k)\) mỗi trạng thái. Khi đó, không thể coi tra cứu là hằng số mà không nêu mô hình.

### 9.3. Sắp xếp hoặc duyệt tập chuyển tiếp

Một số thuật toán phải sắp xếp các lựa chọn trước khi cập nhật trạng thái. Nếu một trạng thái có \(D\) lựa chọn và cần sắp xếp chúng, chi phí có thể là \(O(D\log D)\) tại trạng thái đó.

### 9.4. Dựng lại lời giải

Tính giá trị tối ưu có thể tốn \(O(SD)\), nhưng dựng lại đường đi hoặc tập lựa chọn có chi phí riêng. Nếu kết quả cần xuất ra \(L\) phần tử, chỉ riêng việc ghi đầu ra cần \(\Omega(L)\) thời gian.

Do đó, nên báo cáo riêng thời gian tính giá trị và thời gian khôi phục lời giải khi hai đại lượng khác nhau đáng kể.

## 10. Không gian bộ nhớ của quy hoạch động

Nếu mỗi trạng thái lưu một giá trị có kích thước cố định, bảng lưu \(S\) trạng thái cần \(O(S)\) bộ nhớ. Nếu giá trị hoặc cấu trúc lưu có kích thước biến đổi, cần nhân thêm kích thước trung bình hoặc tổng độ dài dữ liệu.

Ngoài bảng, bộ nhớ có thể gồm:

- Stack đệ quy trong top-down.
- Bảng băm hoặc metadata cho memoization.
- Danh sách chuyển tiếp hoặc cấu trúc phụ trợ.
- Mảng lưu quyết định để dựng lại lời giải.
- Bộ đệm và dữ liệu tạm trong mỗi chuyển tiếp.

Nếu có thể tính một lớp trạng thái chỉ từ lớp liền trước, có thể dùng rolling array để giảm bộ nhớ. Tuy nhiên, phải giữ lại đủ dữ liệu để không phá vỡ phụ thuộc và vẫn có thể khôi phục lời giải nếu yêu cầu.

Với trạng thái nhiều chiều, tối ưu bộ nhớ thường dựa trên việc xác định chiều nào chỉ phụ thuộc vào một hoặc vài lát trước đó. Không được xóa hoặc ghi đè giá trị trước khi tất cả trạng thái cần nó đã được tính.

## 11. Quy trình phân tích độ phức tạp của quy hoạch động

Có thể dùng checklist sau:

1. **Định nghĩa trạng thái.** Ghi đầy đủ các tham số trong trạng thái và ý nghĩa của giá trị lưu.
2. **Xác định miền trạng thái.** Tính số trạng thái tiềm năng từ các miền chỉ số.
3. **Xác định trạng thái được xử lý.** Với memoization, đếm trạng thái đạt tới; với bottom-up, đếm ô thực sự được duyệt.
4. **Liệt kê chuyển tiếp.** Với mỗi trạng thái, xác định số lựa chọn \(d(s)\).
5. **Tính tổng chuyển tiếp.** Dùng \(E=\sum_s d(s)\), hoặc cận \(E\leq SD\) khi mỗi trạng thái có tối đa \(D\) lựa chọn.
6. **Đếm chi phí một chuyển tiếp.** Tính tra cứu, phép so sánh, sao chép, băm hoặc thao tác trên cấu trúc dữ liệu.
7. **Cộng chi phí phụ.** Bao gồm khởi tạo, tạo khóa, stack và dựng lại kết quả.
8. **Phân tích bộ nhớ riêng.** Đếm giá trị trạng thái, metadata, stack và dữ liệu tạm.
9. **Kiểm tra tối ưu hóa.** Nếu dùng rolling array hoặc nén trạng thái, xác minh thứ tự cập nhật vẫn đúng.
10. **Nêu giả định mô hình.** Ghi rõ phép toán số học, tra cứu và thao tác dữ liệu được xem là \(O(1)\) trong điều kiện nào.

## 12. Bài tập tự luyện

1. Một bài toán có trạng thái \(dp[i]\), với \(0\leq i\leq n\). Mỗi trạng thái xét tối đa 3 chuyển tiếp, mỗi chuyển tiếp có chi phí hằng số. Hãy xác định thời gian và bộ nhớ.
2. Một bảng \(dp[i][j]\) có \(0\leq i\leq m\), \(0\leq j\leq n\). Mỗi ô xét tối đa 4 chuyển tiếp. Hãy tính cận thời gian khi điền toàn bộ bảng.
3. Với bài toán cắt thanh, trạng thái \(i\) xét các lựa chọn \(1,\ldots,i\). Hãy tính tổng số chuyển tiếp và độ phức tạp thời gian.
4. Một thuật toán memoization có một triệu trạng thái tiềm năng nhưng chỉ đạt tới 2.000 trạng thái. Hãy giải thích vì sao top-down có thể xử lý ít trạng thái hơn bottom-up.
5. Trong bài toán ba lô 0/1, vì sao vòng lặp sức chứa phải chạy giảm dần khi dùng mảng một chiều?
6. Một chuyển tiếp cần sao chép chuỗi dài \(L\). Nếu có \(S\) trạng thái và tối đa \(D\) chuyển tiếp mỗi trạng thái, hãy đưa \(L\) vào cận thời gian.
7. Hãy nêu một tình huống mà số trạng thái là \(O(n)\) nhưng tổng số chuyển tiếp là \(O(n^2)\).
8. Vì sao số trạng thái nhân số chuyển tiếp chỉ là mô hình thời gian đầy đủ khi đã xác định chi phí tra cứu và thao tác trên mỗi chuyển tiếp?

Độ phức tạp của quy hoạch động được quyết định bởi số trạng thái thực sự được xử lý và tổng công việc cần làm để chuyển giữa chúng. Công thức \(O(SD)\) là một cận thuận tiện khi mỗi trạng thái được xử lý một lần, có tối đa \(D\) lựa chọn và mỗi lựa chọn tốn thời gian hằng số. Khi số lựa chọn hoặc chi phí chuyển thay đổi theo trạng thái, hãy cộng trực tiếp chi phí của từng chuyển tiếp. Cách đếm này giúp đánh giá đúng cả thời gian lẫn bộ nhớ, đồng thời cho thấy khi nào memoization, bảng bottom-up hoặc nén bộ nhớ có lợi.
