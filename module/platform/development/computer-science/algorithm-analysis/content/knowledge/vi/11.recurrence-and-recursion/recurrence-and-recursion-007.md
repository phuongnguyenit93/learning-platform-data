# Truy hồi phụ thuộc nhiều tham số

Không phải thuật toán đệ quy nào cũng nhận một tham số kích thước duy nhất. Nhiều bài toán có hai hoặc nhiều đại lượng thay đổi độc lập: hai chuỗi có độ dài \(m\) và \(n\), một ma trận có \(m\) hàng và \(n\) cột, hoặc một bài toán con được mô tả bởi số phần tử còn lại và số tài nguyên còn lại. Khi đó, thời gian chạy thường được mô tả bằng **truy hồi nhiều tham số**, chẳng hạn \(T(m,n)\), thay vì chỉ \(T(n)\).

Phân tích các truy hồi này đòi hỏi xác định rõ miền giá trị của từng tham số, điều kiện biên trên nhiều chiều và cách mỗi lời gọi con thay đổi các tham số. Đặc biệt, nếu nhiều nhánh đệ quy đi đến cùng một trạng thái, cây lời gọi có thể chứa rất nhiều phép tính lặp lại. Memoization hoặc quy hoạch động có thể biến những trạng thái trùng lặp đó thành một lần tính cho mỗi trạng thái.

## 1. Hàm chi phí có nhiều tham số

Gọi \(T(m,n)\) là chi phí của thuật toán khi xử lý một bài toán có hai tham số kích thước \(m\) và \(n\). Hai tham số có thể đại diện cho:

- Độ dài của hai chuỗi đầu vào.
- Số hàng và số cột của một bảng.
- Số phần tử của hai tập dữ liệu.
- Hai giới hạn độc lập của một bài toán tối ưu.

Không nên tự động gộp \(m\) và \(n\) thành một biến \(N\) khi chưa xác định kích thước đầu vào tổng thể. Ví dụ, với hai chuỗi, một cách đo tự nhiên là \(N=m+n\); với ma trận, số ô là \(N=mn\). Hai cách đo dẫn đến cách viết lại cận khác nhau.

Một truy hồi nhiều tham số thường có ba thành phần:

1. **Miền xác định:** các giá trị hợp lệ của từng tham số, ví dụ \(m,n\ge0\).
2. **Quan hệ truy hồi:** chi phí tại trạng thái hiện tại được biểu diễn qua chi phí ở các trạng thái nhỏ hơn.
3. **Điều kiện biên:** chi phí tại các trạng thái mà thuật toán dừng đệ quy, thường là các cạnh hoặc mặt biên của miền tham số.

Với hai tham số, điều kiện biên có thể là cả một hàng và một cột, chứ không chỉ một giá trị cơ sở như \(T(0)\).

## 2. Xác định điều kiện biên trên nhiều chiều

Xét một truy hồi được xác định trên miền \(m,n\ge0\). Nếu mỗi bước đệ quy giảm \(m\), giảm \(n\), hoặc giảm cả hai, các trạng thái biên có thể nằm trên hai trục:

\[
T(0,n)=g(n),\qquad T(m,0)=h(m)
\]

Các hàm \(g\) và \(h\) mô tả chi phí khi một trong hai tham số đã đạt 0. Cần xác định cả hai biên nếu các nhánh đệ quy có thể chạm vào một trong hai trục.

Ví dụ, với hai chuỗi, khi một chuỗi rỗng thì thuật toán có thể trả về ngay, hoặc chỉ cần xử lý các ký tự còn lại của chuỗi kia. Khi đó chi phí biên có thể là hằng số hoặc tuyến tính theo độ dài chuỗi còn lại, tùy bài toán.

Khi viết truy hồi, hãy kiểm tra từng lời gọi con có nằm trong miền xác định không. Nếu công thức gọi \(T(m-1,n)\), trường hợp \(m=0\) phải được xử lý trước để không tạo trạng thái có tham số âm.

## 3. Ví dụ: truy hồi hai nhánh giảm hai tham số

Xét hàm đếm số đường đi trên lưới từ một ô có tọa độ \((m,n)\) về một cạnh của lưới. Mỗi bước có thể giảm một trong hai tọa độ:

    def count_paths(m, n):
        if m == 0 or n == 0:
            return 1
        return count_paths(m - 1, n) + count_paths(m, n - 1)

Mỗi lời gọi không ở biên tạo hai lời gọi con. Nếu mỗi lời gọi tốn một lượng công việc hằng số ngoài các lời gọi con, số phép toán \(T(m,n)\) thỏa:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1,\quad m,n>0
\]

với điều kiện biên:

\[
T(0,n)=1,\qquad T(m,0)=1
\]

Truy hồi này phụ thuộc đồng thời vào \(m\) và \(n\). Mỗi nhánh giảm một tham số đi 1, nhưng hai nhánh có thể cùng đi đến một trạng thái. Ví dụ, từ \((m,n)\), một đường có thể đi qua \((m-1,n-1)\) bằng cách giảm \(m\) trước rồi giảm \(n\), hoặc giảm \(n\) trước rồi giảm \(m\).

### Giải truy hồi bằng hệ số nhị thức

Đặt:

\[
U(m,n)=T(m,n)+1
\]

Khi \(m,n>0\):

\[
\begin{aligned}
U(m,n)
&=T(m,n)+1\\
&=T(m-1,n)+T(m,n-1)+2\\
&=U(m-1,n)+U(m,n-1)
\end{aligned}
\]

Điều kiện biên trở thành:

\[
U(0,n)=2,\qquad U(m,0)=2
\]

Đây chính là dạng quy tắc Pascal cho hệ số nhị thức. Từ:

\[
\binom{m+n}{m}
=\binom{m+n-1}{m-1}+\binom{m+n-1}{m}
\]

và các giá trị biên bằng 1 của hệ số nhị thức, suy ra:

\[
U(m,n)=2\binom{m+n}{m}
\]

Do đó:

\[
\boxed{T(m,n)=2\binom{m+n}{m}-1}
\]

Kết quả này cho thấy số lời gọi của cách đệ quy trực tiếp có thể tăng rất nhanh. Khi \(m=n=k\), hệ số nhị thức ở giữa hàng \(2k\) có xấp xỉ:

\[
\binom{2k}{k}\sim\frac{4^k}{\sqrt{\pi k}}
\]

Vì vậy:

\[
T(k,k)\in\Theta\left(\frac{4^k}{\sqrt{k}}\right)
\]

Nếu đo kích thước tổng thể bằng \(N=m+n=2k\), đây là mức tăng trưởng hàm mũ theo \(N\), có thêm hệ số giảm theo \(\sqrt N\).

Ví dụ này minh họa rằng mỗi lời gọi chỉ tạo hai nhánh và mỗi tham số chỉ giảm một đơn vị, nhưng số lời gọi tổng cộng vẫn có thể rất lớn vì nhiều đường đi dẫn đến cùng một cặp trạng thái.

## 4. Cây lời gọi và đồ thị trạng thái

Với đệ quy thuần, có thể biểu diễn mỗi lời gọi là một nút trong **cây lời gọi**. Hai nút khác nhau trong cây có thể mang cùng cặp tham số \((m,n)\). Nếu thuật toán tính lại cùng trạng thái ở mỗi nút, công việc trùng lặp sẽ được thực hiện nhiều lần.

Khi các trạng thái giống nhau được lưu lại và tái sử dụng, cấu trúc tính toán trở thành một **đồ thị trạng thái**:

- Mỗi trạng thái \((i,j)\) chỉ cần được tính một lần.
- Các cạnh biểu diễn quan hệ phụ thuộc giữa các trạng thái.
- Nếu mỗi trạng thái chỉ phụ thuộc vào một số hằng trạng thái lân cận, số cạnh cũng cùng bậc với số trạng thái.

Trong ví dụ trên, mọi trạng thái đều nằm trong hình chữ nhật:

\[
0\le i\le m,\qquad 0\le j\le n
\]

Số cặp trạng thái là:

\[
(m+1)(n+1)
\]

Khi \(m,n\ge1\), số trạng thái này thuộc \(\Theta(mn)\).

Nếu dùng memoization, mỗi cặp \((i,j)\) được tính tối đa một lần. Mỗi lần tính chỉ thực hiện số phép toán hằng số và tra cứu các trạng thái con. Vì vậy, trong mô hình phép toán có chi phí hằng số:

\[
T_{\mathrm{memo}}(m,n)\in O((m+1)(n+1))
\]

Với bảng lưu tất cả trạng thái, bộ nhớ là \(O((m+1)(n+1))\). Khi \(m,n\ge1\), các cận này có thể viết gọn thành \(O(mn)\). So với đệ quy thuần có số lời gọi tăng theo hệ số nhị thức, memoization giảm mạnh công việc bằng cách loại bỏ phép tính lặp. Nếu memoization được cài bằng đệ quy từ trên xuống, đường gọi sâu nhất vẫn có thể dài \(O(m+n)\), vì mỗi bước chỉ giảm một trong hai tham số. Khi đó cần tính thêm \(O(m+n)\) bộ nhớ ngăn xếp; bảng memo chiếm \(O((m+1)(n+1))\) bộ nhớ.

## 5. Quy hoạch động dạng bảng

Thay vì đợi đệ quy yêu cầu các trạng thái, có thể tính chúng theo thứ tự từ biên vào trong. Với truy hồi:

\[
P(i,j)=P(i-1,j)+P(i,j-1)
\]

và \(P(0,j)=P(i,0)=1\), ta điền bảng từ hàng 0, cột 0 rồi tính các ô còn lại:

    def count_paths_dp(m, n):
        dp = [[1] * (n + 1) for _ in range(m + 1)]

        for i in range(1, m + 1):
            for j in range(1, n + 1):
                dp[i][j] = dp[i - 1][j] + dp[i][j - 1]

        return dp[m][n]

Có \((m+1)(n+1)\) ô và mỗi ô bên trong được tính bằng số phép toán hằng số. Do đó:

\[
T_{\mathrm{DP}}(m,n)\in\Theta((m+1)(n+1))
\]

Bảng đầy đủ dùng \(\Theta((m+1)(n+1))\) bộ nhớ, tương đương \(\Theta(mn)\) khi \(m,n\ge1\). Tuy nhiên, để tính hàng \(i\), ta chỉ cần hàng \(i-1\) và các giá trị đã tính ở hàng hiện tại. Có thể lưu hai hàng luân phiên, hoặc cập nhật trực tiếp một mảng một chiều:

    def count_paths_rolling(m, n):
        dp = [1] * (n + 1)
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                dp[j] = dp[j] + dp[j - 1]
        return dp[n]

Phiên bản này vẫn thực hiện \(\Theta(mn)\) phép cộng khi \(m,n\ge1\) (tổng quát là \(\Theta((m+1)(n+1))\)) nhưng chỉ dùng \(\Theta(n+1)\) ô nhớ phụ. Nếu đổi vai trò hai tham số để chiều lưu trữ ngắn hơn, có thể giảm bộ nhớ xuống \(\Theta(\min(m,n)+1)\).

Lưu ý: các cận trên giả sử phép cộng và lưu một giá trị có chi phí hằng số. Giá trị hệ số nhị thức có thể có nhiều bit khi \(m,n\) lớn; nếu phân tích chính xác chi phí số học trên số nguyên lớn, cần tính thêm độ dài bit của các giá trị trung gian.

## 6. Chọn tham số kích thước tổng thể

Một truy hồi \(T(m,n)\) thường được giữ nguyên ở dạng hai tham số để phản ánh hai chiều độc lập. Khi cần so sánh với một hàm theo một biến, phải nêu rõ cách quy đổi.

Nếu kích thước tổng thể là \(N=m+n\), ta có:

\[
mn\le\frac{(m+n)^2}{4}=\frac{N^2}{4}
\]

Vì vậy, cận \(O(mn)\) suy ra cận \(O(N^2)\). Nếu hai tham số cùng cỡ, tức \(m=\Theta(n)\), thì \(mn=\Theta(N^2)\). Nếu một tham số nhỏ hơn nhiều tham số kia, cận \(O(mn)\) có thể chặt hơn đáng kể so với \(O(N^2)\).

Nếu kích thước được đo bằng số ô \(N=mn\), thì \(\Theta(mn)=\Theta(N)\). Cùng một thuật toán có thể được mô tả là tuyến tính theo số ô nhưng bị chặn bởi bậc hai theo tổng độ dài hai chiều. Không có mâu thuẫn; hai phát biểu dùng hai định nghĩa kích thước khác nhau.

Với bài toán có nhiều hơn hai tham số, ví dụ \(T(n_1,n_2,n_3)\), nguyên tắc vẫn tương tự: giữ từng chiều khi chúng có ý nghĩa độc lập, sau đó mới chọn một thước đo tổng thể phù hợp với cách mã hóa đầu vào.

## 7. Các kỹ thuật giải truy hồi nhiều tham số

Không có một công thức duy nhất áp dụng cho mọi truy hồi nhiều biến. Một số kỹ thuật hữu ích:

### Quy nạp theo tổng các tham số

Nếu mỗi lời gọi con làm giảm ít nhất một tham số và không làm tăng tham số nào, đại lượng:

\[
q(m,n)=m+n
\]

giảm nghiêm ngặt ở mỗi bước. Có thể dùng quy nạp theo \(m+n\) để chứng minh một cận cho \(T(m,n)\). Với \(k\) tham số, thường thử \(q=\sum_i n_i\).

### Quy nạp theo tham số lớn nhất

Nếu mỗi bước làm giảm tham số lớn nhất hoặc chia nó theo một tỉ lệ cố định, đại lượng:

\[
q(m,n)=\max(m,n)
\]

có thể phù hợp hơn. Cần kiểm tra rằng mọi lời gọi con đều làm giảm đại lượng này đủ nhanh để đạt điều kiện biên.

### Nhóm trạng thái theo một đại lượng

Đôi khi có thể đặt \(N=m+n\), \(N=mn\), hoặc một hàm khác để gom các trạng thái thành từng lớp. Việc nhóm chỉ hữu ích nếu ta chứng minh được các trạng thái trong cùng lớp có cận chi phí tương thích và quan hệ truy hồi vẫn được bảo toàn.

### Đếm trạng thái và cạnh phụ thuộc

Với memoization hoặc quy hoạch động, có thể không cần giải dạng đóng của truy hồi. Thay vào đó:

1. Đếm số trạng thái có thể xuất hiện.
2. Xác định chi phí tính một trạng thái.
3. Đếm số phụ thuộc hoặc chuyển tiếp được xét cho mỗi trạng thái.
4. Nhân số trạng thái với chi phí xử lý mỗi trạng thái, đồng thời tính bộ nhớ lưu trạng thái.

Cách này thường rõ ràng và chặt chẽ với các bài toán có nhiều chiều trạng thái.

## 8. Những lỗi thường gặp

- **Chỉ ghi một điều kiện biên:** truy hồi hai tham số có thể cần điều kiện trên cả hai trục hoặc nhiều mặt biên.
- **Gộp các tham số quá sớm:** \(m+n\), \(mn\) và \(\max(m,n)\) mô tả những thước đo khác nhau.
- **Bỏ qua trạng thái trùng lặp:** cây lời gọi đệ quy thuần có thể tính cùng một cặp tham số nhiều lần.
- **Cho rằng memoization tự động làm mọi truy hồi thành đa thức:** cần đếm số trạng thái và chi phí xử lý mỗi trạng thái; không gian trạng thái vẫn có thể rất lớn.
- **Đếm số trạng thái nhưng quên chi phí chuyển tiếp:** một trạng thái có thể duyệt qua nhiều lựa chọn, làm chi phí mỗi trạng thái không còn là hằng số.
- **Giả định phép toán số học luôn có chi phí hằng số:** kết quả truy hồi có thể là số nguyên lớn, khiến chi phí cộng hoặc nhân phụ thuộc độ dài bit.
- **Không xác định miền tham số:** cần nói rõ tham số là số nguyên không âm, số phần tử, độ dài chuỗi hay một đại lượng khác.

## 9. Quy trình phân tích một truy hồi nhiều tham số

Khi gặp một thuật toán đệ quy có nhiều tham số, hãy thực hiện theo trình tự:

1. Ghi ý nghĩa và miền giá trị của từng tham số.
2. Xác định kích thước đầu vào tổng thể, nếu bài toán yêu cầu một biến kích thước duy nhất.
3. Viết đầy đủ truy hồi cho mọi nhánh và các điều kiện biên trên toàn miền.
4. Kiểm tra các tham số của mỗi lời gọi con có giảm và tiến tới biên hay không.
5. Vẽ một vài mức của cây lời gọi để phát hiện các trạng thái lặp lại.
6. Nếu có trạng thái trùng, xem xét memoization hoặc quy hoạch động và đếm số trạng thái duy nhất.
7. Chọn cách chứng minh phù hợp: quy nạp theo tổng tham số, theo tham số lớn nhất, nhóm trạng thái, hoặc đếm trạng thái và chuyển tiếp.
8. Phân tích riêng thời gian và bộ nhớ; nếu giá trị trung gian lớn, nêu rõ mô hình chi phí số học.

Truy hồi nhiều tham số giúp mô tả đúng cấu trúc của bài toán con. Khi giữ rõ từng chiều, điều kiện biên và quan hệ giữa các trạng thái, ta có thể thấy được khi nào đệ quy tạo ra công việc lặp lại và vì sao memoization hoặc quy hoạch động có thể giảm chi phí đáng kể.
