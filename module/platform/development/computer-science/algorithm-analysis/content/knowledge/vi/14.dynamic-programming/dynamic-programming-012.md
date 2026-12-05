# Quy hoạch động

## Bài toán ba lô và dấu hiệu độ phức tạp giả đa thức

Bài toán ba lô 0/1 là ví dụ tiêu biểu cho cách quy hoạch động biến một bài toán tổ hợp có rất nhiều phương án thành một bảng trạng thái có thể tính lần lượt. Mỗi món đồ chỉ được chọn hoặc không được chọn; tổng khối lượng không được vượt quá sức chứa của ba lô và mục tiêu là tối đa hóa tổng giá trị.

Một cách giải quy hoạch động phổ biến chạy trong \(O(nW)\), với n là số món đồ và W là sức chứa. Thoạt nhìn, đây có vẻ là thời gian đa thức theo kích thước đầu vào. Nhưng W là một số nguyên được mã hóa bằng số bit chỉ cỡ \(\log W\). Nếu W rất lớn, \(O(nW)\) có thể lớn theo cấp số nhân so với số bit dùng để biểu diễn W. Vì vậy, thuật toán này được gọi là **giả đa thức** (pseudo-polynomial).

Bài học thuộc chương **Quy hoạch động** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Mô hình hóa bài toán ba lô 0/1 bằng biến quyết định và ràng buộc sức chứa.
- Xác định trạng thái, trường hợp cơ sở và công thức chuyển của quy hoạch động.
- Giải thích vì sao mỗi món đồ chỉ được dùng tối đa một lần.
- Cài đặt quy hoạch động hai chiều và tối ưu bộ nhớ xuống một chiều.
- Chứng minh tính đúng đắn của công thức chuyển bằng cách xét hai khả năng chọn hoặc bỏ món đồ cuối.
- Phân tích thời gian \(O(nW)\) và bộ nhớ của từng cách cài đặt.
- Phân biệt thời gian đa thức theo giá trị số với thời gian đa thức theo độ dài mã hóa đầu vào.
- Giải thích vì sao thuật toán ba lô \(O(nW)\) là giả đa thức.
- So sánh quy hoạch động theo sức chứa với quy hoạch động theo tổng giá trị.
- Nhận diện các biến thể như ba lô không giới hạn và ba lô phân số.

## 1. Mô hình bài toán ba lô 0/1

Có n món đồ. Món thứ i có:

- Khối lượng \(w_i\), là số nguyên dương.
- Giá trị \(v_i\), là số nguyên không âm.

Ba lô có sức chứa tối đa W, cũng là số nguyên không âm. Mỗi món đồ có thể được chọn toàn bộ hoặc bỏ qua; không được lấy một phần món đồ.

Ta dùng biến quyết định:

\[
x_i\in\{0,1\}
\]

trong đó \(x_i=1\) nghĩa là chọn món i, còn \(x_i=0\) nghĩa là không chọn.

Bài toán tối ưu là:

\[
\max \sum_{i=1}^{n}v_i x_i
\]

với ràng buộc:

\[
\sum_{i=1}^{n}w_i x_i\le W
\]

và:

\[
x_i\in\{0,1\},\quad 1\le i\le n
\]

Tên “0/1” nhấn mạnh mỗi món chỉ có hai trạng thái: lấy hoặc không lấy. Không thể chọn 0,4 món hay lấy cùng một món nhiều lần.

### 1.1. Ví dụ trực quan

Giả sử có bốn món đồ:

| Món | Khối lượng | Giá trị |
|---|---:|---:|
| A | 2 | 3 |
| B | 3 | 4 |
| C | 4 | 5 |
| D | 5 | 8 |

Sức chứa ba lô là W = 8.

Một vài lựa chọn:

- A + B + C có khối lượng 9, không hợp lệ.
- A + D có khối lượng 7, giá trị 11.
- B + C có khối lượng 7, giá trị 9.
- B + D có khối lượng 8, giá trị 12.
- C + D có khối lượng 9, không hợp lệ.

Phương án B + D đạt giá trị 12 và vừa sức chứa. Thuật toán cần tìm phương án tối ưu trong tất cả tập con của n món.

### 1.2. Vì sao không thử mọi tập con?

Mỗi món có hai lựa chọn độc lập: chọn hoặc bỏ. Do đó có \(2^n\) tập con.

Nếu đánh giá từng tập con bằng cách cộng khối lượng và giá trị, cách vét cạn có thể cần thời gian \(O(n2^n)\). Với n lớn, số phương án tăng rất nhanh.

Quy hoạch động khai thác việc nhiều tập con khác nhau có thể dẫn đến cùng một trạng thái con, chẳng hạn cùng số món đã xét và cùng sức chứa còn lại. Ta lưu kết quả tốt nhất của trạng thái đó và tái sử dụng thay vì giải lại.

### 1.3. Ba lô 0/1 khác ba lô phân số

Trong ba lô phân số, có thể lấy một phần của món đồ. Khi đó, sắp xếp theo tỷ lệ giá trị trên khối lượng \(v_i/w_i\) và lấy theo thứ tự giảm dần cho một thuật toán tham lam tối ưu.

Trong ba lô 0/1, món đồ không thể bị chia nhỏ. Lựa chọn tham lam theo tỷ lệ có thể không tối ưu.

Ví dụ, sức chứa W = 10 và có các món:

| Món | Khối lượng | Giá trị | Giá trị/khối lượng |
|---|---:|---:|---:|
| A | 6 | 12 | 2 |
| B | 5 | 10 | 2 |
| C | 5 | 10 | 2 |

Chọn A trước sẽ còn sức chứa 4 và không thể lấy B hoặc C, tổng giá trị là 12. Chọn B và C đạt khối lượng 10, giá trị 20. Vì vậy, quy tắc chọn món theo tỷ lệ không giải được mọi trường hợp 0/1.

## 2. Xác định trạng thái quy hoạch động

Một trạng thái tốt cần ghi lại đủ thông tin để mô tả bài toán con và cho phép tính kết quả lớn hơn từ những kết quả nhỏ hơn.

Định nghĩa:

\[
DP[i][c]
\]

là giá trị lớn nhất có thể đạt được khi chỉ xét i món đầu tiên và sức chứa ba lô không vượt quá c.

Trong đó:

- \(0\le i\le n\).
- \(0\le c\le W\).
- Mỗi món trong i món đầu tiên vẫn chỉ được chọn tối đa một lần.

Kết quả của bài toán ban đầu là:

\[
DP[n][W]
\]

Trạng thái chứa hai thông tin: số món đã được phép xét và sức chứa còn cho phép. Không cần lưu toàn bộ tập con đã chọn trong mỗi ô; chỉ cần giá trị tối ưu của bài toán con.

### 2.1. Vì sao cần chỉ số i?

Nếu chỉ dùng \(DP[c]\) mà không xác định món nào đã được xét, ta khó phân biệt trạng thái trước và sau khi xử lý một món. Với bài toán 0/1, thông tin này quan trọng vì một món không được dùng lặp lại.

Bảng hai chiều làm rõ thứ tự xử lý:

- Hàng i - 1 chỉ chứa kết quả khi xét i - 1 món đầu.
- Hàng i chứa kết quả sau khi cho phép dùng thêm món i.

Khi chuyển sang hàng i, ta chỉ dựa trên hàng i - 1 để quyết định có lấy món i hay không.

### 2.2. Ý nghĩa “sức chứa không vượt quá c”

\(DP[i][c]\) không yêu cầu phải lấp đầy ba lô đúng c đơn vị. Nó lưu giá trị lớn nhất của mọi phương án có tổng khối lượng nhỏ hơn hoặc bằng c.

Vì có thể không chọn món nào, trạng thái luôn có phương án hợp lệ giá trị 0 khi các giá trị món đồ không âm.

Cách định nghĩa này giúp trường hợp cơ sở đơn giản:

\[
DP[0][c]=0
\]

với mọi c, và:

\[
DP[i][0]=0
\]

với mọi i khi khối lượng mỗi món là số nguyên dương.

### 2.3. Một cách định nghĩa khác: khối lượng chính xác

Đôi khi ta định nghĩa \(E[i][c]\) là giá trị lớn nhất khi chọn các món trong i món đầu với tổng khối lượng **đúng bằng c**.

Khi đó:

- \(E[0][0]=0\).
- \(E[0][c]=-\infty\) với c > 0, vì chưa có món nào mà tạo được khối lượng dương.
- Kết quả cuối cùng là \(\max_{0\le c\le W}E[n][c]\).

Hai cách định nghĩa đều hợp lệ, nhưng điều kiện cơ sở và cách đọc kết quả khác nhau. Không được dùng công thức cơ sở của biến thể “không vượt quá” cho biến thể “đúng bằng” mà không điều chỉnh.

## 3. Xây dựng công thức chuyển

Xét trạng thái \(DP[i][c]\), tức đã xét i món đầu và sức chứa là c.

Ta tập trung vào món thứ i. Trong một phương án tối ưu, chỉ có hai khả năng:

1. Không chọn món i.
2. Chọn món i, nếu khối lượng của nó không vượt quá c.

Đây là phép chia trường hợp đầy đủ vì biến quyết định \(x_i\) chỉ có thể bằng 0 hoặc 1.

### 3.1. Trường hợp không chọn món i

Nếu không chọn món i, phương án chỉ sử dụng i - 1 món đầu và vẫn có sức chứa c.

Giá trị tốt nhất trong trường hợp này là:

\[
DP[i-1][c]
\]

### 3.2. Trường hợp chọn món i

Nếu \(w_i\le c\), ta có thể chọn món i. Khi đã dành \(w_i\) đơn vị sức chứa cho món này, phần còn lại là:

\[
c-w_i
\]

Các món còn lại chỉ được chọn trong i - 1 món đầu. Giá trị tối đa của phần đó là:

\[
DP[i-1][c-w_i]
\]

Cộng giá trị \(v_i\) của món i, ta nhận được:

\[
v_i+DP[i-1][c-w_i]
\]

### 3.3. Công thức đầy đủ

Nếu món i quá nặng, không thể chọn nó:

\[
DP[i][c]=DP[i-1][c],
\quad\text{khi }w_i>c
\]

Nếu món i vừa sức chứa, chọn phương án tốt hơn giữa lấy và bỏ:

\[
DP[i][c]=
\max\left(
DP[i-1][c],
v_i+DP[i-1][c-w_i]
\right)
\]

Do đó:

\[
\boxed{
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c\\
\max(DP[i-1][c],v_i+DP[i-1][c-w_i]),&w_i\le c
\end{cases}
}
\]

với điều kiện cơ sở:

\[
DP[0][c]=0,\quad 0\le c\le W
\]

Đáp án là \(DP[n][W]\).

### 3.4. Tại sao phải dùng hàng i - 1 ở cả hai lựa chọn?

Khi chọn món i, phần bài toán còn lại phải được giải bằng các món trước i. Nếu dùng \(DP[i][c-w_i]\), trạng thái đó có thể đã bao gồm món i. Ta sẽ vô tình cho phép chọn món i thêm lần nữa.

Việc dùng hàng i - 1 ở cả hai nhánh bảo đảm món i chỉ xuất hiện tối đa một lần.

Đây là chi tiết quyết định sự khác nhau giữa ba lô 0/1 và ba lô không giới hạn.

## 4. Cài đặt quy hoạch động hai chiều

Có thể cài đặt trực tiếp theo định nghĩa trạng thái.

    knapsack01(weights, values, n, W):
        tạo bảng DP[0..n][0..W]

        for c = 0 to W:
            DP[0][c] = 0

        for i = 1 to n:
            for c = 0 to W:
                DP[i][c] = DP[i - 1][c]

                if weights[i] <= c:
                    take = values[i] + DP[i - 1][c - weights[i]]
                    DP[i][c] = max(DP[i][c], take)

        return DP[n][W]

Ở đây weights[i] và values[i] được đánh chỉ số từ 1 đến n để khớp với ký hiệu toán học.

### 4.1. Thứ tự tính ô trong bảng

Mỗi ô ở hàng i chỉ phụ thuộc các ô ở hàng i - 1:

- \(DP[i-1][c]\).
- \(DP[i-1][c-w_i]\), nếu \(c\ge w_i\).

Vì vậy, ta phải tính xong hàng i - 1 trước khi tính hàng i. Trong cùng một hàng, thứ tự c tăng hay giảm đều được vì không ô nào phụ thuộc ô khác trong cùng hàng.

Một thứ tự đơn giản là:

1. Khởi tạo hàng 0.
2. Với từng món i từ 1 đến n, tính tất cả sức chứa c từ 0 đến W.
3. Đọc kết quả ở ô \(DP[n][W]\).

### 4.2. Độ phức tạp thời gian

Bảng có:

\[
(n+1)(W+1)
\]

ô.

Mỗi ô chỉ cần một số phép so sánh, cộng và truy cập bảng, được xem là O(1) trong mô hình số học chi phí đơn vị. Do đó:

\[
T(n,W)=O(nW)
\]

Nếu mỗi món và mỗi sức chứa đều được xử lý theo vòng lặp như trên, thời gian thực hiện có bậc Θ(nW) cho cách cài đặt này.

### 4.3. Độ phức tạp bộ nhớ

Bảng chứa \((n+1)(W+1)\) giá trị:

\[
S(n,W)=O(nW)
\]

Bảng hai chiều thuận tiện cho việc truy vết phương án chọn món, nhưng có thể tốn nhiều bộ nhớ nếu W lớn.

## 5. Ví dụ tính bảng từng bước

Xét ba món đồ:

| Món i | Khối lượng \(w_i\) | Giá trị \(v_i\) |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Sức chứa W = 8.

Ta lập bảng \(DP[i][c]\) với c từ 0 đến 8.

### 5.1. Hàng cơ sở

Chưa xét món nào, giá trị tối đa luôn bằng 0:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### 5.2. Sau món thứ nhất (2, 3)

Nếu c < 2, không thể lấy món thứ nhất. Nếu c ≥ 2, ta lấy được giá trị 3.

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 0 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |

Ví dụ tại c = 4:

\[
DP[1][4]=\max(0,3+DP[0][2])=3
\]

### 5.3. Sau món thứ hai (3, 4)

Tại c = 5, ta có thể chọn cả món 1 và món 2, tổng khối lượng 5 và giá trị 7:

\[
DP[2][5]=\max(DP[1][5],4+DP[1][2])
\]

\[
=\max(3,4+3)=7
\]

Bảng sau khi xét hai món:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0 | 0 | 3 | 4 | 4 | 7 | 7 | 7 | 7 |

### 5.4. Sau món thứ ba (4, 5)

Tại c = 7, có thể lấy món thứ ba và dùng sức chứa 3 còn lại cho các món trước:

\[
DP[3][7]=\max(DP[2][7],5+DP[2][3])
\]

\[
=\max(7,5+4)=9
\]

Tại c = 8:

\[
DP[3][8]=\max(DP[2][8],5+DP[2][4])
\]

\[
=\max(7,5+4)=9
\]

Bảng cuối:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 0 | 0 | 3 | 4 | 5 | 7 | 8 | 9 | 9 |

Giá trị tối ưu là:

\[
DP[3][8]=9
\]

Phương án đạt giá trị 9 là chọn món 2 và món 3:

- Khối lượng: 3 + 4 = 7.
- Giá trị: 4 + 5 = 9.

Không cần lấp đầy toàn bộ sức chứa 8; điều kiện chỉ yêu cầu tổng khối lượng không vượt quá W.

## 6. Truy vết để tìm các món được chọn

Bảng DP cho biết giá trị tối ưu, nhưng trong nhiều ứng dụng ta còn cần biết tập món tạo ra giá trị đó.

Với bảng hai chiều, bắt đầu từ trạng thái \((i,c)=(n,W)\) và đi ngược:

- Nếu \(DP[i][c]=DP[i-1][c]\), có thể bỏ món i và chuyển đến \((i-1,c)\).
- Nếu \(DP[i][c]\ne DP[i-1][c]\), món i đã được chọn trong một phương án tối ưu; ghi nhận i, giảm c đi \(w_i\), rồi giảm i.

Nếu hai lựa chọn bằng nhau, có thể chọn nhánh bỏ món i để truy vết một nghiệm tối ưu bất kỳ. Nhiều nghiệm tối ưu có thể cùng tồn tại.

    reconstruct(DP, weights, n, W):
        c = W
        selected = danh sách rỗng

        for i = n down to 1:
            if DP[i][c] == DP[i - 1][c]:
                bỏ qua món i
            else:
                thêm món i vào selected
                c = c - weights[i]

        đảo ngược selected
        return selected

Cách truy vết này dùng bảng đầy đủ. Nếu chỉ lưu một hàng DP, thông tin về các hàng trước đã bị ghi đè; muốn phục hồi nghiệm cần lưu thêm quyết định, lưu các mốc, hoặc dùng một kỹ thuật truy vết chia để trị.

### 6.1. Kiểm tra nghiệm sau khi truy vết

Sau khi có danh sách món được chọn, nên kiểm tra:

\[
\sum_{i\in selected}w_i\le W
\]

và:

\[
\sum_{i\in selected}v_i=DP[n][W]
\]

Đây là cách kiểm tra độc lập rằng danh sách truy vết tương ứng với giá trị tối ưu được lưu trong bảng.

## 7. Tối ưu bộ nhớ xuống một chiều

Công thức chuyển của hàng i chỉ phụ thuộc hàng i - 1. Vì vậy, không cần giữ toàn bộ bảng nếu chỉ muốn giá trị tối ưu.

Ta dùng mảng:

\[
dp[0\ldots W]
\]

Trong đó, trước khi xử lý món i, \(dp[c]\) là giá trị tối ưu khi chỉ xét các món đã xử lý trước đó với sức chứa không vượt quá c.

Khởi tạo:

\[
dp[c]=0,\quad 0\le c\le W
\]

Với từng món i, cập nhật:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i)
\]

cho c từ W giảm dần đến \(w_i\).

### 7.1. Mã giả

    knapsack01_1d(weights, values, n, W):
        dp[0..W] = 0

        for i = 1 to n:
            for c = W down to weights[i]:
                dp[c] = max(
                    dp[c],
                    dp[c - weights[i]] + values[i]
                )

        return dp[W]

Độ phức tạp thời gian vẫn là:

\[
O(nW)
\]

Bộ nhớ giảm từ O(nW) xuống:

\[
O(W)
\]

Đây là tối ưu đáng kể khi số món n và sức chứa W đều lớn, nhưng nó không làm mất vấn đề giả đa thức: thời gian vẫn tỷ lệ với giá trị số W.

### 7.2. Vì sao phải duyệt sức chứa giảm dần?

Khi xử lý món i, ta muốn dùng \(dp[c-w_i]\) của hàng trước, tức kết quả chỉ dùng các món trước i.

Nếu duyệt c giảm dần, ô \(dp[c-w_i]\) có chỉ số nhỏ hơn c và chưa được cập nhật trong lượt xử lý món i. Vì vậy, nó vẫn đại diện cho trạng thái trước khi dùng món i.

Nhờ đó, món i chỉ được thêm tối đa một lần.

### 7.3. Điều gì xảy ra nếu duyệt tăng dần?

Nếu duyệt c tăng dần, \(dp[c-w_i]\) có thể đã được cập nhật bằng chính món i trong lượt hiện tại. Khi đó, phép cập nhật tiếp theo có thể dùng món i thêm lần nữa.

Ví dụ chỉ có một món khối lượng 2, giá trị 3 và sức chứa W = 4:

- Khởi tạo dp bằng 0.
- Duyệt tăng dần: tại c = 2, dp[2] = 3.
- Tại c = 4, dp[4] có thể lấy dp[2] + 3 = 6.

Kết quả 6 tương ứng với lấy món duy nhất hai lần, vi phạm quy tắc 0/1.

Vì vậy:

- Ba lô 0/1: duyệt sức chứa giảm dần.
- Ba lô không giới hạn: thường duyệt sức chứa tăng dần để cho phép dùng lại món.

Thứ tự vòng lặp không phải chi tiết trình bày; nó là một phần của lập luận đúng đắn.

## 8. Chứng minh tính đúng đắn

Ta chứng minh bằng quy nạp theo số món i rằng \(DP[i][c]\) lưu giá trị tối đa của mọi tập con trong i món đầu có tổng khối lượng không vượt quá c.

### 8.1. Cơ sở quy nạp

Khi i = 0, không có món nào để chọn. Tập con duy nhất là tập rỗng, có khối lượng 0 và giá trị 0.

Vì vậy, với mọi c ≥ 0:

\[
DP[0][c]=0
\]

Định nghĩa trạng thái đúng ở hàng cơ sở.

### 8.2. Giả thiết quy nạp

Giả sử hàng i - 1 đúng: với mọi sức chứa c, \(DP[i-1][c]\) là giá trị lớn nhất có thể đạt được khi chỉ xét i - 1 món đầu.

Ta cần chứng minh công thức tính \(DP[i][c]\) cũng đúng.

### 8.3. Bước quy nạp khi món i không vừa

Nếu \(w_i>c\), không có phương án hợp lệ nào được chọn món i vì riêng món đó đã vượt sức chứa.

Mọi phương án hợp lệ của trạng thái \((i,c)\) do đó chỉ dùng i - 1 món đầu. Theo giả thiết quy nạp, giá trị tối đa chính là:

\[
DP[i-1][c]
\]

Công thức chuyển trả về đúng giá trị này.

### 8.4. Bước quy nạp khi món i vừa

Nếu \(w_i\le c\), xét một phương án tối ưu bất kỳ của trạng thái \((i,c)\).

Vì món i chỉ có thể được chọn hoặc không chọn, phương án tối ưu thuộc một trong hai nhóm:

**Nhóm 1: Không chọn món i.**

Giá trị của phương án không thể vượt quá \(DP[i-1][c]\). Theo giả thiết quy nạp, giá trị tốt nhất trong nhóm này đạt được bằng trạng thái đó.

**Nhóm 2: Chọn món i.**

Sau khi chọn i, phần còn lại chỉ được dùng i - 1 món đầu và có sức chứa c - \(w_i\). Theo giả thiết quy nạp, giá trị tốt nhất của phần còn lại là \(DP[i-1][c-w_i]\). Tổng giá trị tốt nhất của nhóm này là:

\[
v_i+DP[i-1][c-w_i]
\]

Hai nhóm bao phủ mọi phương án hợp lệ. Vì vậy, phương án tối ưu toàn cục là nhóm có giá trị lớn hơn:

\[
DP[i][c]=
\max(DP[i-1][c],v_i+DP[i-1][c-w_i])
\]

Công thức chuyển là đúng.

### 8.5. Kết luận quy nạp

Cơ sở đúng và bước quy nạp đúng, nên mọi ô \(DP[i][c]\) đều lưu giá trị tối ưu theo định nghĩa.

Do đó:

\[
DP[n][W]
\]

là giá trị lớn nhất có thể đạt được với tất cả n món và sức chứa W. Thuật toán quy hoạch động hai chiều trả về đáp án đúng.

Cài đặt một chiều duyệt c giảm dần bảo toàn đúng thứ tự phụ thuộc của hàng i - 1, nên cũng tính cùng kết quả.

## 9. Vì sao \(O(nW)\) là giả đa thức?

Đây là trọng tâm phân tích độ phức tạp của bài toán ba lô.

Một thuật toán có thời gian đa thức theo kích thước mã hóa đầu vào nếu thời gian được chặn bởi một đa thức theo số bit cần để biểu diễn toàn bộ đầu vào.

Với số nguyên W được biểu diễn ở hệ nhị phân, số bit cần thiết xấp xỉ:

\[
L_W=\lfloor\log_2 W\rfloor+1
\]

khi W ≥ 1.

Vì thế, W có thể có giá trị rất lớn dù chỉ cần ít bit để ghi nó.

### 9.1. Ví dụ về chênh lệch giữa giá trị và số bit

Giả sử:

\[
W=2^{40}
\]

Giá trị W lớn hơn một nghìn tỷ, nhưng biểu diễn nhị phân của nó chỉ cần 41 bit.

Thuật toán \(O(nW)\) có thể cần số lượt cập nhật tỷ lệ với \(n\cdot2^{40}\). Thời gian này không phải là đa thức theo số bit 41 dùng để biểu diễn W.

Nói tổng quát, nếu W có b bit thì W có thể gần \(2^b\). Do đó:

\[
O(nW)
\]

có thể lên đến:

\[
O(n2^b)
\]

mà đây là hàm mũ theo b, không phải đa thức theo b.

### 9.2. Độ dài mã hóa của toàn bộ đầu vào

Một cách mô tả gần đúng độ dài đầu vào là:

\[
L=
\Theta\left(
\log(W+1)+
\sum_{i=1}^{n}\log(w_i+1)+
\sum_{i=1}^{n}\log(v_i+1)+n
\right)
\]

Các hằng số và cách mã hóa dấu có thể làm biểu thức chi tiết thay đổi, nhưng điểm cốt yếu là số bit biểu diễn một số nguyên tỷ lệ với logarit của giá trị số đó.

Thời gian \(O(nW)\) là đa thức theo n và giá trị số W. Nhưng nếu W được mã hóa nhị phân, nó không nhất thiết là đa thức theo L.

### 9.3. Định nghĩa độ phức tạp giả đa thức

Một thuật toán được gọi là giả đa thức khi thời gian chạy là đa thức theo giá trị số của các tham số nguyên trong đầu vào, nhưng có thể là siêu đa thức theo số bit dùng để biểu diễn các tham số đó.

Với quy hoạch động ba lô:

\[
T(n,W)=O(nW)
\]

là đa thức theo n và W. Nhưng do W có thể lớn theo cấp số nhân của \(\log W\), thuật toán không được xem là đa thức theo độ dài mã hóa nhị phân trong trường hợp tổng quát.

Nếu W được mã hóa bằng hệ một phân (unary), độ dài biểu diễn W là Θ(W). Khi đó O(nW) là đa thức theo phần độ dài đầu vào này. Chính sự khác biệt giữa mã hóa nhị phân và mã hóa một phân làm rõ bản chất giả đa thức.

### 9.4. Không phải cứ có số nguyên là giả đa thức

Một thuật toán có thể dùng các số nguyên rất lớn mà vẫn chạy trong thời gian đa thức theo số bit của chúng. Ví dụ, phép cộng hai số nhị phân có b bit có thể thực hiện trong thời gian O(b).

Dấu hiệu giả đa thức xuất hiện khi số vòng lặp hoặc số trạng thái tỷ lệ với **giá trị số** như W, chứ không chỉ tỷ lệ với số bit \(\log W\).

Vì vậy, khi phân tích, hãy hỏi:

- Vòng lặp chạy đến W hay chỉ đến số bit của W?
- Bảng DP có W + 1 cột hay chỉ có O(log W) trạng thái?
- Một tham số có giá trị lớn nhưng biểu diễn ngắn có làm thời gian tăng tương ứng với giá trị đó không?

## 10. Bài toán ba lô và độ khó tính toán

Bài toán ba lô 0/1 là một bài toán tối ưu tổ hợp nổi tiếng. Phiên bản quyết định hỏi liệu có tập món nào có tổng khối lượng không vượt W và tổng giá trị ít nhất đạt V hay không.

Phiên bản quyết định có thể viết:

\[
\text{Có tồn tại }x_i\in\{0,1\}\text{ sao cho}
\]

\[
\sum_i w_i x_i\le W
\quad\text{và}\quad
\sum_i v_i x_i\ge V?
\]

Phiên bản quyết định của ba lô 0/1 là NP-đầy đủ, còn phiên bản tối ưu là NP-khó. Bài toán thuộc nhóm **NP-khó yếu** (weakly NP-hard): nó có thuật toán quy hoạch động giả đa thức theo các giá trị số nguyên như W.

Điều này không có nghĩa mọi trường hợp đều khó trong thực tế. Nếu W vừa phải, thuật toán \(O(nW)\) có thể rất hữu ích. Nhưng nếu W rất lớn so với số bit đầu vào, bảng DP theo sức chứa có thể không khả thi.

### 10.1. Giả đa thức không đồng nghĩa với thuật toán đa thức

Cần tránh cách diễn đạt “ba lô có thuật toán đa thức \(O(nW)\)” mà không nói rõ đa thức theo đại lượng nào.

Cách phát biểu chính xác hơn:

- Có thuật toán quy hoạch động thời gian O(nW).
- Đây là thời gian giả đa thức khi W được mã hóa nhị phân.
- Thuật toán có thể chạy tốt khi W có giá trị vừa phải.
- Không thể suy ra P = NP từ sự tồn tại của thuật toán này.

### 10.2. Yếu và mạnh trong NP-khó

Một bài toán NP-khó yếu có thể có thuật toán giả đa thức nhờ các tham số số nguyên. Ba lô 0/1 là ví dụ điển hình.

Một bài toán NP-khó mạnh vẫn khó ngay cả khi các số nguyên được giới hạn ở mức đa thức theo kích thước đầu vào; theo các giả định chuẩn, một thuật toán giả đa thức cho bài toán NP-khó mạnh sẽ dẫn đến hệ quả \(P=NP\).

Phân biệt này giúp giải thích vì sao có thể thiết kế DP theo W cho ba lô, nhưng không thể áp dụng cùng ý tưởng một cách máy móc cho mọi bài toán NP-khó.

## 11. Chọn chiều DP khác: tối ưu theo tổng giá trị

Quy hoạch động theo sức chứa dùng W làm chiều trạng thái. Nếu W rất lớn nhưng tổng giá trị các món nhỏ hơn, ta có thể đổi cách biểu diễn.

Đặt:

\[
V_{\mathrm{sum}}=\sum_{i=1}^{n}v_i
\]

Định nghĩa:

\[
E[i][q]
\]

là khối lượng nhỏ nhất cần thiết để đạt đúng tổng giá trị q khi chỉ dùng i món đầu. Nếu không thể đạt q, trạng thái là \(+\infty\).

Điều kiện cơ sở:

\[
E[0][0]=0
\]

và:

\[
E[0][q]=+\infty,\quad q>0
\]

Công thức chuyển:

\[
E[i][q]=
\min\left(
E[i-1][q],
w_i+E[i-1][q-v_i]
\right)
\]

trong đó nhánh thứ hai chỉ hợp lệ khi q ≥ \(v_i\) và trạng thái con có thể đạt được.

Đáp án là giá trị q lớn nhất thỏa:

\[
E[n][q]\le W
\]

### 11.1. Độ phức tạp của DP theo giá trị

Bảng có khoảng \(nV_{\mathrm{sum}}\) trạng thái. Mỗi trạng thái được tính trong thời gian hằng số:

\[
T(n,V_{\mathrm{sum}})=O(nV_{\mathrm{sum}})
\]

Bộ nhớ hai chiều là O(nV_sum); có thể tối ưu xuống O(V_sum) bằng cách duyệt q giảm dần khi xử lý từng món.

Đây cũng là thuật toán giả đa thức, vì tổng giá trị \(V_{\mathrm{sum}}\) có thể rất lớn so với số bit dùng để biểu diễn các giá trị.

### 11.2. Khi nào chọn chiều nào?

| Đặc điểm đầu vào | Hướng DP thường phù hợp |
|---|---|
| W vừa phải, tổng giá trị rất lớn | Theo sức chứa W |
| W rất lớn, tổng giá trị vừa phải | Theo tổng giá trị |
| Cả W và tổng giá trị đều lớn | Cả hai cách có thể không khả thi |
| Cần một phương án xấp xỉ nhanh | Cân nhắc thuật toán xấp xỉ hoặc heuristic có bảo đảm phù hợp |

Không có một chiều DP luôn tốt nhất. Ta nên chọn tham số có giá trị số nhỏ hơn và kiểm tra bộ nhớ, thời gian thực tế trước khi triển khai.

## 12. Ba lô 0/1, ba lô không giới hạn và ba lô có giới hạn số lượng

Công thức và thứ tự cập nhật phụ thuộc vào việc một món được phép dùng bao nhiêu lần.

### 12.1. Ba lô 0/1

Mỗi món dùng tối đa một lần:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i)
\]

Duyệt c từ W giảm về \(w_i\). Trạng thái bên phải chưa được cập nhật bằng món i trong vòng lặp hiện tại.

### 12.2. Ba lô không giới hạn

Mỗi loại món có thể dùng nhiều lần. Khi xử lý món i, ta được phép lấy món i rồi tiếp tục dùng chính món đó cho phần sức chứa còn lại.

Với cách cài đặt một chiều, duyệt c tăng dần:

    for each item i:
        for c = weights[i] to W:
            dp[c] = max(dp[c], dp[c - weights[i]] + values[i])

Do duyệt tăng, trạng thái dp[c-w_i] có thể đã chứa món i. Đây là điều đúng với biến thể không giới hạn.

### 12.3. Ba lô có giới hạn số lượng

Nếu món i có thể lấy tối đa \(b_i\) bản, ta phải đưa số lượng giới hạn vào mô hình.

Một cách đơn giản là biến mỗi nhóm \(b_i\) bản thành các nhóm kích thước 1, 2, 4, ... và một phần dư. Mỗi nhóm được xem như một món 0/1 có khối lượng và giá trị nhân với số bản trong nhóm.

Kỹ thuật phân rã nhị phân giảm số nhóm từ \(b_i\) xuống O(log \(b_i\)), giúp chuyển bài toán có giới hạn thành một bài toán 0/1 lớn hơn nhưng vẫn quản lý được.

### 12.4. Không nhầm biến thể khi viết vòng lặp

| Biến thể | Số lần dùng một loại món | Thứ tự cập nhật sức chứa một chiều |
|---|---:|---|
| 0/1 | Tối đa một | Giảm dần |
| Không giới hạn | Không giới hạn | Tăng dần |
| Có giới hạn | Tối đa \(b_i\) | Tùy kỹ thuật chuyển đổi hoặc DP chuyên biệt |

Một vòng lặp sai chiều có thể cho ra kết quả hợp lý với vài bộ dữ liệu nhỏ nhưng thực chất đang giải một bài toán khác.

## 13. Một số giới hạn và giả định của mô hình

### 13.1. Khối lượng phải rời rạc

DP theo sức chứa tạo một trạng thái cho từng giá trị c từ 0 đến W. Điều này yêu cầu khối lượng được biểu diễn trên một thang đo nguyên phù hợp.

Nếu khối lượng là số thực tùy ý, không thể tạo bảng chính xác với mọi mức sức chứa bằng cách tăng c từng đơn vị. Có thể cần:

- Quy đổi về đơn vị nguyên nhỏ nhất nếu dữ liệu có độ chính xác cố định.
- Làm tròn hoặc lượng tử hóa nếu chấp nhận sai số.
- Dùng một thuật toán khác phù hợp với dữ liệu liên tục.

Nếu quy đổi số thực thành số nguyên bằng cách nhân với một hệ số lớn, W mới có thể tăng rất mạnh và làm DP giả đa thức trở nên tốn kém.

### 13.2. Số nguyên có thể rất lớn

DP theo sức chứa có W + 1 ô. Nếu W có hàng trăm bit, không thể thực tế cấp phát mảng có W + 1 phần tử, dù bản thân W chỉ chiếm ít bit trong đầu vào.

Tương tự, giá trị \(v_i\) và tổng giá trị có thể cần nhiều bit. Trong mô hình RAM đơn giản, ta thường giả định phép cộng và so sánh số nguyên chi phí O(1). Trong phân tích bit chính xác, cần tính thêm chi phí thao tác trên số nguyên lớn.

### 13.3. Món đồ nặng hơn sức chứa

Nếu \(w_i>W\), món i không thể được chọn trong bất kỳ phương án hợp lệ nào. Có thể loại bỏ món đó trước khi chạy DP.

Việc loại bỏ này không thay đổi đáp án và có thể giảm số món cần xử lý. Tuy nhiên, nó không giải quyết vấn đề nếu W vẫn rất lớn.

### 13.4. Giá trị bằng 0

Nếu \(v_i=0\), việc chọn món i không làm tăng giá trị. Với mục tiêu tối đa hóa giá trị và chỉ có ràng buộc sức chứa trên, có thể bỏ qua món có giá trị 0 mà không làm giảm giá trị tối ưu.

Nếu bài toán có thêm yêu cầu phải chọn đúng số món, phải chọn ít nhất một món hoặc có ràng buộc khác, kết luận này không còn tự động đúng.

### 13.5. Khối lượng bằng 0

Mô hình cơ bản giả định \(w_i>0\). Nếu cho phép khối lượng bằng 0, công thức 0/1 vẫn có thể xử lý trong bảng hai chiều, nhưng cần chú ý vòng lặp một chiều và quy tắc truy vết. Mỗi món có trọng lượng 0 vẫn chỉ được chọn một lần; cập nhật từng trạng thái đúng một lần cho món đó có thể thêm giá trị một lần.

Để giữ mô hình và chứng minh đơn giản, bài học này dùng giả định khối lượng nguyên dương.

## 14. Đánh giá khả năng áp dụng trong thực tế

Thuật toán \(O(nW)\) có thể rất nhanh khi W vừa phải và rất chậm khi W lớn. Độ phức tạp giả đa thức không có nghĩa thuật toán luôn kém hiệu quả; nó có nghĩa ta phải đánh giá giá trị số của tham số, không chỉ số bit đầu vào.

Trước khi triển khai, hãy ước lượng:

1. Số món n.
2. Sức chứa W sau khi quy đổi đơn vị.
3. Số trạng thái \((n+1)(W+1)\) nếu dùng bảng hai chiều.
4. Số ô cần cập nhật xấp xỉ nW.
5. Số byte cần cho mỗi giá trị DP và tổng bộ nhớ.
6. Có cần truy vết phương án hay chỉ cần giá trị tối ưu.
7. Có thể chuyển sang DP theo tổng giá trị hay không.
8. Có thể loại bỏ món không thể chọn hoặc tiền xử lý dữ liệu hay không.

Ví dụ, n = 200 và W = 20.000 tạo khoảng 4 triệu trạng thái. Đây có thể là quy mô khả thi trong một chương trình được cài đặt tốt, tùy giới hạn thời gian và bộ nhớ.

Nếu W = \(10^{12}\), bảng theo sức chứa sẽ không thực tế, dù n có thể chỉ bằng vài trăm. Khi đó cần một cách tiếp cận khác, chẳng hạn DP theo tổng giá trị nếu tổng giá trị nhỏ, thuật toán xấp xỉ, hoặc một cấu trúc đặc biệt của dữ liệu.

### 14.1. Tối ưu bộ nhớ không làm giảm số trạng thái thời gian

Chuyển từ bảng hai chiều sang một chiều giảm bộ nhớ từ O(nW) xuống O(W), nhưng vẫn cập nhật gần nW lần.

Điều này cho thấy cần phân tích thời gian và bộ nhớ riêng:

- Tối ưu lưu trữ có thể giải quyết giới hạn RAM.
- Nó không tự động giải quyết số phép tính tăng theo W.
- Nếu W là nguyên nhân khiến thời gian quá lớn, phải thay đổi trạng thái, thuật toán hoặc yêu cầu chính xác.

### 14.2. Đo thực nghiệm cần đi cùng mô hình

Đo thời gian trên một vài bộ dữ liệu giúp biết hằng số thực tế, chi phí cấp phát và ảnh hưởng của bộ nhớ đệm. Nhưng đo không thay thế phân tích độ phức tạp.

Khi benchmark, nên thay đổi độc lập n và W để quan sát:

- Tăng n khi W cố định.
- Tăng W khi n cố định.
- Thay đổi phân bố khối lượng và giá trị.
- So sánh bảng hai chiều với mảng một chiều.
- Đo thời gian và bộ nhớ đỉnh.

Nếu W tăng gấp đôi trong khi n cố định, số cập nhật của DP theo sức chứa thường tăng xấp xỉ gấp đôi. Đây là dấu hiệu thực nghiệm phù hợp với mô hình O(nW).

## 15. Thuật toán xấp xỉ và FPTAS

Khi W hoặc tổng giá trị quá lớn, quy hoạch động chính xác có thể không thực tế. Với bài toán ba lô 0/1, có thể dùng một **FPTAS** (Fully Polynomial-Time Approximation Scheme), tức một họ thuật toán cho nghiệm gần tối ưu với bảo đảm sai số được điều khiển bằng tham số \(\varepsilon\).

Với \(0<\varepsilon<1\), một FPTAS cho ba lô có thể trả về phương án có giá trị ít nhất:

\[
(1-\varepsilon)\,OPT
\]

trong đó OPT là giá trị tối ưu. Thời gian chạy là đa thức theo n và \(1/\varepsilon\), không phụ thuộc tuyến tính vào W theo cách của DP cơ bản.

Ý tưởng thường dùng là co giãn hoặc làm tròn các giá trị món đồ để tổng giá trị sau co giãn nhỏ hơn, rồi chạy một DP theo giá trị đã co giãn. Việc làm tròn làm giảm độ chính xác nhưng cho phép kiểm soát sai số tương đối.

### 15.1. Khi nào dùng xấp xỉ?

- Khi cần nghiệm đủ tốt trong thời gian giới hạn.
- Khi W và tổng giá trị đều quá lớn cho DP chính xác.
- Khi ứng dụng chấp nhận một sai số tương đối có bảo đảm.
- Khi cần cân bằng giữa chất lượng nghiệm và thời gian chạy.

Không nên dùng thuật toán xấp xỉ nếu ứng dụng yêu cầu chứng minh nghiệm tối ưu tuyệt đối hoặc nếu một sai số nhỏ vẫn gây hậu quả không chấp nhận được.

### 15.2. Phân biệt xấp xỉ với heuristic

FPTAS có bảo đảm toán học về chất lượng nghiệm và thời gian theo n, \(1/\varepsilon\). Một heuristic có thể chạy nhanh và thường cho nghiệm tốt trên dữ liệu thực tế, nhưng không nhất thiết có bảo đảm sai số như vậy.

Khi chọn giải pháp, cần nêu rõ ta đang dùng:

- Thuật toán chính xác.
- Thuật toán xấp xỉ có bảo đảm.
- Heuristic thực nghiệm không có bảo đảm tối ưu.

## 16. Các lỗi thường gặp

1. **Nhầm ba lô 0/1 với ba lô phân số.** Món đồ 0/1 không được chia nhỏ.
2. **Dùng tham lam theo tỷ lệ giá trị/khối lượng cho mọi trường hợp.** Quy tắc này không tối ưu tổng quát cho 0/1.
3. **Định nghĩa DP thiếu thông tin số món đã xét.** Có thể dẫn đến việc sử dụng lại món.
4. **Khởi tạo sai.** Với trạng thái sức chứa tối đa, hàng 0 là 0; với trạng thái khối lượng chính xác, các ô không thể đạt phải là \(+\infty\) hoặc \(-\infty\) tùy đại lượng lưu.
5. **Cộng giá trị món mà quên trừ khối lượng khỏi sức chứa.** Trạng thái con phải là c - \(w_i\).
6. **Dùng hàng i thay vì hàng i - 1 trong công thức 0/1.** Điều này có thể cho phép dùng một món nhiều lần.
7. **Duyệt sức chứa tăng dần trong DP một chiều 0/1.** Trạng thái đã cập nhật có thể bị tái sử dụng trong cùng lượt món.
8. **Duyệt giảm dần trong biến thể không giới hạn.** Khi đó thuật toán có thể không cho phép sử dụng một món nhiều lần như yêu cầu.
9. **Cho rằng O(nW) luôn là đa thức theo đầu vào.** W được mã hóa nhị phân chỉ cần O(log W) bit.
10. **Đánh giá bộ nhớ chỉ theo số ô mà bỏ qua kích thước số nguyên.** Giá trị DP có thể cần nhiều bit khi tổng giá trị lớn.
11. **Cho rằng tối ưu bộ nhớ O(W) cũng làm thời gian nhỏ hơn.** Số cập nhật vẫn là O(nW).
12. **Dùng DP theo tổng giá trị mà quên rằng tổng giá trị cũng có thể rất lớn.** Đổi chiều trạng thái không tự loại bỏ tính giả đa thức.
13. **Truy vết từ mảng một chiều mà không lưu thông tin quyết định.** Có thể không khôi phục được tập món đã chọn.
14. **Làm tròn khối lượng thực mà không đánh giá sai số.** Quy đổi có thể làm thay đổi tính khả thi hoặc làm W tăng mạnh.
15. **Kết luận cận chặt từ cận trên.** O(nW) là cận trên của cách cài đặt; để phát biểu Θ cần xác định mô hình và số trạng thái thực sự được xử lý.

## 17. Bài tập tự kiểm tra

### Bài 1: Mô hình hóa ba lô

Có n món, mỗi món có khối lượng \(w_i\) và giá trị \(v_i\). Hãy viết mô hình tối ưu của ba lô 0/1.

**Đáp án:**

Dùng biến \(x_i\in\{0,1\}\). Tối đa hóa:

\[
\sum_{i=1}^{n}v_i x_i
\]

với:

\[
\sum_{i=1}^{n}w_i x_i\le W
\]

Mỗi món chỉ được chọn hoặc bỏ.

### Bài 2: Công thức chuyển

Định nghĩa \(DP[i][c]\) là giá trị lớn nhất khi dùng i món đầu với sức chứa tối đa c. Viết công thức chuyển.

**Đáp án:**

\[
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c\\
\max(DP[i-1][c],v_i+DP[i-1][c-w_i]),&w_i\le c
\end{cases}
\]

Vì phương án tối ưu hoặc không chọn món i, hoặc chọn món i và giải phần còn lại bằng các món trước.

### Bài 3: Điều kiện cơ sở

Với định nghĩa sức chứa tối đa, giá trị \(DP[0][c]\) là bao nhiêu?

**Đáp án:**

\[
DP[0][c]=0
\]

với mọi c ≥ 0, vì không có món nào để chọn và tập rỗng có giá trị 0.

### Bài 4: Chiều duyệt một chiều

Tại sao DP ba lô 0/1 phải duyệt c từ W giảm dần đến \(w_i\)?

**Đáp án:**

Duyệt giảm dần bảo đảm \(dp[c-w_i]\) chưa bị cập nhật bằng món i trong lượt hiện tại. Vì thế, trạng thái con chỉ chứa các món trước i và món i không thể được dùng lần thứ hai.

### Bài 5: Phát hiện lỗi duyệt tăng

Chỉ có một món khối lượng 2, giá trị 3 và sức chứa 4. Nếu duyệt c tăng dần trong DP một chiều, vì sao có thể thu được giá trị 6?

**Đáp án:**

Sau khi cập nhật dp[2] = 3, vòng lặp tại c = 4 có thể dùng dp[2] + 3 để tạo dp[4] = 6. Trạng thái dp[2] đã chứa chính món đang xét, nên món bị dùng hai lần. Đây là lời giải cho biến thể không giới hạn, không phải 0/1.

### Bài 6: Phân tích độ phức tạp

Bảng DP có n + 1 hàng và W + 1 cột. Mỗi ô tính trong O(1). Thời gian và bộ nhớ là bao nhiêu?

**Đáp án:**

Có \((n+1)(W+1)=O(nW)\) ô, nên thời gian O(nW). Bảng hai chiều dùng O(nW) bộ nhớ. Nếu chỉ giữ một hàng và cập nhật giảm dần, bộ nhớ giảm còn O(W).

### Bài 7: Nhận diện giả đa thức

W được mã hóa nhị phân bằng b bit. Vì sao O(nW) có thể không phải thời gian đa thức theo kích thước đầu vào?

**Đáp án:**

Vì W có thể gần \(2^b\). Khi đó O(nW) có thể gần O(n\(2^b\)), là hàm mũ theo b, dù biểu diễn W chỉ cần b bit. Thuật toán đa thức theo giá trị số W nhưng không nhất thiết đa thức theo độ dài mã hóa.

### Bài 8: Đổi chiều trạng thái

Khi W rất lớn nhưng tổng giá trị \(V_{\mathrm{sum}}\) nhỏ, có thể định nghĩa DP như thế nào?

**Đáp án:**

Đặt \(E[i][q]\) là khối lượng nhỏ nhất để đạt đúng giá trị q với i món đầu. Khởi tạo E[0][0] = 0, các giá trị q > 0 là vô cùng. Kết quả là q lớn nhất sao cho E[n][q] ≤ W. Thời gian là O(n\(V_{\mathrm{sum}}\)).

### Bài 9: Phân biệt ba biến thể

Nêu chiều duyệt sức chứa trong DP một chiều cho ba lô 0/1 và ba lô không giới hạn.

**Đáp án:**

- 0/1: duyệt giảm dần để mỗi món chỉ được dùng một lần.
- Không giới hạn: duyệt tăng dần để trạng thái vừa cập nhật có thể được dùng tiếp với cùng loại món.

### Bài 10: Khi nào DP theo sức chứa không phù hợp?

Một bài toán có n = 100 và W = \(10^{12}\). Vì sao DP O(nW) không phải lựa chọn thực tế, và có hướng nào cần xem xét?

**Đáp án:**

Bảng hoặc số lượt cập nhật tỷ lệ với \(10^{14}\), quá lớn trong nhiều môi trường. Cần kiểm tra tổng giá trị có nhỏ không để dùng DP theo giá trị, hoặc xem xét FPTAS, thuật toán xấp xỉ khác hay cấu trúc đặc biệt của dữ liệu.

## 18. Quy trình chọn và kiểm tra lời giải ba lô

Khi gặp một bài toán ba lô, hãy tiến hành theo trình tự:

1. Xác định mỗi món là 0/1, không giới hạn hay có giới hạn số lượng.
2. Kiểm tra khối lượng và sức chứa có phải số nguyên không.
3. Xác định mục tiêu là tối đa giá trị, đạt giá trị mục tiêu hay tìm khối lượng nhỏ nhất.
4. Chọn trạng thái theo sức chứa, theo tổng giá trị hoặc một tham số phù hợp khác.
5. Viết rõ ý nghĩa của từng trạng thái và điều kiện cơ sở.
6. Phân tách lựa chọn lấy và không lấy món hiện tại.
7. Kiểm tra trạng thái con chỉ dùng các món được phép.
8. Chọn chiều duyệt đúng khi nén bảng xuống một chiều.
9. Ước lượng nW hoặc n\(V_{\mathrm{sum}}\) trước khi cấp phát bảng.
10. Phân tích độ dài mã hóa của W và các số nguyên liên quan để nhận diện giả đa thức.
11. Xác định có cần khôi phục tập món được chọn hay chỉ cần giá trị tối ưu.
12. Nếu DP chính xác quá tốn kém, đánh giá thuật toán xấp xỉ và mức sai số chấp nhận được.

### 18.1. Kiểm tra tính đúng đắn của cài đặt

Với một bộ dữ liệu nhỏ, có thể liệt kê tất cả \(2^n\) tập con để đối chiếu kết quả DP. Đây là cách kiểm tra hữu ích cho chương trình, nhưng chỉ phù hợp với n nhỏ.

Một số trường hợp biên nên được thử:

- W = 0.
- Không có món nào.
- Mọi món đều nặng hơn W.
- Chỉ có một món vừa sức chứa.
- Có nhiều phương án cùng đạt giá trị tối ưu.
- Một món có giá trị 0.
- Tổng khối lượng tất cả món nhỏ hơn W.
- Một món có thể làm đầy ba lô chính xác.

Việc kiểm tra này giúp phát hiện lỗi khởi tạo, chỉ số, điều kiện sức chứa và chiều duyệt.

## 19. Kết luận về ba lô và độ phức tạp giả đa thức

Quy hoạch động giải bài toán ba lô 0/1 bằng cách lưu giá trị tối ưu theo số món đã xét và sức chứa còn lại. Công thức chuyển xét hai trường hợp: bỏ món hiện tại hoặc lấy món đó nếu vừa sức chứa. Bảng hai chiều chạy trong O(nW), còn cách nén xuống một chiều dùng O(W) bộ nhớ và phải duyệt sức chứa giảm dần để bảo đảm mỗi món chỉ được dùng một lần.

Điểm quan trọng về độ phức tạp là W là giá trị số, trong khi kích thước mã hóa nhị phân của W chỉ tỷ lệ với log W. Vì thế, O(nW) là thời gian giả đa thức: đa thức theo giá trị số W nhưng có thể tăng theo cấp số nhân so với số bit đầu vào.

Khi W lớn, có thể đổi sang quy hoạch động theo tổng giá trị nếu tham số đó nhỏ hơn, hoặc cân nhắc FPTAS và các phương pháp xấp xỉ. Việc chọn thuật toán cần dựa trên biến thể bài toán, cách mã hóa dữ liệu, giới hạn thời gian và bộ nhớ, cùng yêu cầu về nghiệm chính xác hay gần tối ưu.

