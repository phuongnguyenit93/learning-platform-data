# PTAS và sự phụ thuộc của số mũ vào độ chính xác

Trong nhiều bài toán tối ưu tổ hợp, tìm nghiệm tối ưu chính xác có thể tốn thời gian quá lớn khi kích thước đầu vào tăng. Một thuật toán xấp xỉ chấp nhận sai lệch có kiểm soát để đổi lấy thời gian chạy thực tế hơn. Tuy nhiên, khi yêu cầu nghiệm chính xác hơn, chi phí của thuật toán có thể tăng rất nhanh.

Một **Polynomial-Time Approximation Scheme (PTAS)** bảo đảm rằng với mỗi mức sai số cố định, thuật toán chạy trong thời gian đa thức theo kích thước đầu vào. Điểm cần đọc kỹ là từ *cố định*: bậc của đa thức có thể phụ thuộc vào tham số sai số. Vì vậy, một PTAS có thể chạy tốt khi cho phép sai lệch lớn nhưng trở nên rất đắt khi người dùng yêu cầu độ chính xác cao hơn.

Bài học này giải thích cách đọc sự phụ thuộc đó, phân biệt PTAS với EPTAS và FPTAS, rồi dùng bài toán ba lô 0/1 để minh họa một lược đồ có thời gian đa thức đồng thời theo kích thước đầu vào và nghịch đảo sai số.

## 1. Bài toán tối ưu và mức sai số

Xét một bài toán tối ưu với đầu vào (I), tập nghiệm khả thi và hàm mục tiêu. Ký hiệu (OPT(I)) là giá trị của nghiệm tối ưu. Thuật toán xấp xỉ phải tạo ra một nghiệm khả thi; sau đó ta so sánh giá trị nghiệm này với (OPT(I)).

Gọi ε là tham số sai số, thường được chọn trong khoảng (0<ε<1). Giá trị ε càng nhỏ thì yêu cầu càng chặt. Cần phân biệt hai dạng bảo đảm thường gặp:

- **Bài toán cực tiểu:** nếu (C(A(I))) là chi phí của nghiệm do thuật toán (A) tạo ra, bảo đảm xấp xỉ dạng nhân là
  \[
  C(A(I))≤ (1+ε)OPT(I).
  \]
- **Bài toán cực đại:** nếu (V(A(I))) là giá trị nghiệm, một cách viết phổ biến là
  \[
  V(A(I))≥ (1-ε)OPT(I).
  \]

Ví dụ, nếu chi phí tối ưu của một bài toán cực tiểu là 100 và ε bằng 0,1, thuật toán được phép trả về nghiệm có chi phí không quá 110. Với bài toán cực đại có giá trị tối ưu 100, cùng mức sai số cho phép thuật toán trả về giá trị ít nhất 90.

Đây là **bảo đảm tương đối**, không phải sai số tuyệt đối. Hai nghiệm có chênh lệch 10 có ý nghĩa rất khác nhau khi (OPT=20) và khi (OPT=10^6). Một bảo đảm cộng dạng (C(A(I))≤ OPT(I)+δ) là khái niệm khác; không thể tự động thay sai số nhân ε bằng ngưỡng sai số cộng δ, hoặc ngược lại, nếu chưa có cận cho quy mô OPT.

Các công thức trên giả định hàm mục tiêu có miền giá trị phù hợp, thường là không âm. Nếu (OPT=0), tỉ lệ nhân có thể không diễn đạt được chất lượng nghiệm; thuật toán hoặc định nghĩa bảo đảm cần xử lý trường hợp này riêng. Khi so sánh hai tài liệu, hãy kiểm tra cả chiều cực tiểu/cực đại và cách định nghĩa tỉ lệ xấp xỉ, vì một số tài liệu viết tỉ số theo thứ tự ngược lại.

## 2. PTAS bảo đảm điều gì?

Một PTAS là một họ thuật toán được điều khiển bởi tham số ε. Với **mỗi** giá trị ε cố định trong miền cho phép, thuật toán trả về nghiệm có bảo đảm xấp xỉ tương ứng và chạy trong thời gian đa thức theo kích thước đầu vào.

Nếu ký hiệu (n) là kích thước đầu vào theo mô hình đang xét, định nghĩa có thể diễn đạt như sau: với mỗi ε cố định, tồn tại một đa thức (p_{ε}) sao cho

\[
T(n,ε)≤ p_{ε}(n).
\]

Viết rõ hơn, ta thường có thể biểu diễn cận thời gian dưới dạng

\[
T(n,ε)≤ a(ε)n^{c(ε)},
\]

trong đó cả hệ số (a(ε)) và số mũ (c(ε)) đều có thể phụ thuộc vào sai số. Với một ε cố định, (a(ε)) và (c(ε)) là hằng số đối với (n), nên thời gian vẫn là đa thức theo (n). Nhưng khi thay đổi ε, các hằng số và bậc đa thức có thể thay đổi đáng kể.

Một dạng phụ thuộc thường gặp trong phân tích PTAS là

\[
T(n,ε)=n^{O(1/ε)}.
\]

Đây là **một dạng cận minh họa**, không phải công thức bắt buộc cho mọi PTAS. Có thuật toán có số mũ phụ thuộc vào (1/ε), có thuật toán đặt phần lớn sự phụ thuộc vào hệ số phía trước, và cũng có các dạng cận khác. Điều định nghĩa PTAS yêu cầu là đa thức theo (n) khi ε được giữ cố định.

Do đó, phát biểu “PTAS chạy trong thời gian đa thức” cần được đọc đầy đủ: đa thức theo kích thước đầu vào **với một mức sai số cố định**. Phát biểu này tự nó không khẳng định thời gian là đa thức đồng thời theo (n) và (1/ε).

### Kích thước đầu vào được đo như thế nào?

Trong phân tích thuật toán, (n) phải được định nghĩa theo biểu diễn đầu vào. Với đồ thị, có thể dùng số đỉnh và số cạnh; với bài toán có số nguyên lớn, độ dài bit của các số cũng quan trọng. Nếu một thuật toán thực hiện phép toán trên số nguyên có hàng nghìn bit, đếm mỗi phép cộng hoặc nhân là một thao tác đơn vị có thể che khuất chi phí thực.

Khi cần phân tích chặt chẽ, hãy ký hiệu riêng:

- (m): số đối tượng, chẳng hạn số món đồ hoặc số đỉnh;
- (L): tổng độ dài bit của biểu diễn đầu vào;
- ε: mức sai số người dùng yêu cầu.

Một cận thời gian theo (m) chỉ đầy đủ khi kích thước số học không làm thay đổi đáng kể chi phí. Với dữ liệu nhị phân, thuật toán có thể cần thời gian đa thức theo (L), ngay cả khi phần mô tả cấu trúc chỉ dùng (m).

## 3. Vì sao số mũ có thể phụ thuộc vào sai số?

Để đạt sai số nhỏ hơn, thuật toán thường phải giữ lại nhiều chi tiết hơn hoặc xét nhiều cấu hình hơn. Một kỹ thuật thường thấy là chứng minh rằng nghiệm tốt có thể được mô tả bằng một cấu trúc nhỏ có kích thước (k), trong đó (k) tăng khi ε giảm. Thuật toán sau đó liệt kê hoặc kết hợp các cấu trúc ứng viên.

Giả sử một thuật toán cần xét các cấu hình có (k=⌈ 1/ε⌉) thành phần. Nếu số cách chọn cấu hình có dạng (n^{O(k)}), ta nhận được cận thời gian kiểu (n^{O(1/ε)}). Với ε cố định, (k) cố định và cận là đa thức theo (n). Khi ε giảm một nửa, (k) có thể tăng gần gấp đôi, khiến số mũ tăng theo.

Một ví dụ trừu tượng giúp thấy rõ tác động. Giả sử một thuật toán có cận minh họa

\[
T(n,ε)=O\left(n^{3+⌈ 1/ε⌉}\right).
\]

Với (n=1000), bỏ qua hằng số và chi phí phụ, ta có:

| Sai số ε | Số mũ (3+⌈ 1/ε⌉) | Quy mô biểu thức khi (n=1000) |
|---:|---:|---:|
| 0,5 | 5 | (10^{15}) |
| 0,25 | 7 | (10^{21}) |
| 0,1 | 13 | (10^{39}) |

Các con số này chỉ minh họa ảnh hưởng của số mũ; chúng không phải số phép toán đo được của một thuật toán cụ thể. Chúng cho thấy tại sao việc giảm sai số từ 0,5 xuống 0,1 có thể làm cận lý thuyết tăng rất mạnh dù kích thước đầu vào giữ nguyên.

Không phải mọi PTAS đều có đường cong chi phí như ví dụ trên. Có thuật toán mà giảm sai số chủ yếu làm tăng hệ số (a(ε)); có thuật toán có số mũ không phụ thuộc ε. Khi đọc một kết quả, cần tìm đúng biểu thức (T(n,ε)) thay vì suy luận chỉ từ tên PTAS.

## 4. PTAS, EPTAS và FPTAS

Ba tên gọi thường xuất hiện cùng nhau. Chúng khác nhau ở cách giới hạn chi phí phụ thuộc vào độ chính xác.

| Lớp lược đồ | Dạng thời gian điển hình | Điều được kiểm soát |
|---|---|---|
| PTAS | (f(1/ε)n^{g(1/ε)}) hoặc một đa thức theo (n) cho mỗi ε cố định | Bậc đa thức theo (n) có thể phụ thuộc vào ε |
| EPTAS | (f(1/ε)n^c) | Số mũ (c) của (n) là hằng số độc lập với ε |
| FPTAS | ((n+1/ε)^{O(1)}), tương đương một đa thức theo (n) và (1/ε) | Cả phụ thuộc vào kích thước đầu vào và nghịch đảo sai số đều là đa thức |

Trong bảng, (f) và (g) là các hàm có thể tăng nhanh theo (1/ε), còn (c) là hằng số không phụ thuộc vào ε. Dạng biểu diễn cụ thể có thể khác giữa các tài liệu, nhưng điểm phân biệt vẫn là vị trí và mức độ phụ thuộc vào tham số sai số.

### PTAS

PTAS cho phép bậc đa thức theo (n) phụ thuộc vào ε. Ví dụ, (n^{O(1/ε)}) là đa thức theo (n) khi ε cố định, nhưng không phải cận đa thức đồng thời theo (n) và (1/ε).

### EPTAS

Efficient PTAS (EPTAS) có cận dạng (f(1/ε)n^{O(1)}). Số mũ của (n) được giữ cố định; toàn bộ sự phụ thuộc phức tạp vào sai số được chuyển vào hàm (f).

Ví dụ, (2^{O(1/ε)}n^3) có dạng EPTAS. Khi giữ ε cố định, thuật toán đa thức theo (n). Tuy nhiên, nếu yêu cầu ε rất nhỏ, hệ số (2^{O(1/ε)}) vẫn có thể cực lớn. Vì vậy, EPTAS không đồng nghĩa với nhanh trong mọi chế độ tham số.

### FPTAS

Fully Polynomial-Time Approximation Scheme (FPTAS) có thời gian đa thức theo cả kích thước đầu vào và (1/ε). Ví dụ, (O(n^3/ε)) là đa thức theo hai đại lượng này.

FPTAS cho phép giảm ε mà không làm số mũ của (n) tăng theo ε. Thời gian vẫn có thể tăng đáng kể vì (1/ε) tăng, nhưng mức tăng được giới hạn bởi một đa thức theo nghịch đảo sai số.

Theo các định nghĩa chuẩn, quan hệ bao hàm là

\[
\text{FPTAS}\subseteq\text{EPTAS}\subseteq\text{PTAS}.
\]

Một FPTAS cũng là EPTAS vì một đa thức theo (1/ε) có thể được xem là hàm (f(1/ε)). Một EPTAS cũng là PTAS vì khi ε cố định, (f(1/ε)) là hằng số và phần còn lại là đa thức theo (n). Chiều ngược lại không đúng nói chung: PTAS không tự động là EPTAS, và EPTAS không tự động là FPTAS.

## 5. Ví dụ đối chiếu các dạng phụ thuộc

Xét ba cận thời gian giả định sau:

\[
\begin{aligned}
T_1(n,ε)&=n^{⌈ 1/ε⌉+2},\\
T_2(n,ε)&=2^{1/ε}n^3,\\
T_3(n,ε)&=n^3/ε.
\end{aligned}
\]

- (T_1) có số mũ của (n) phụ thuộc vào sai số: đây là dạng PTAS điển hình.
- (T_2) giữ số mũ của (n) cố định nhưng có hệ số mũ theo (1/ε): đây là dạng EPTAS.
- (T_3) là đa thức theo (n) và (1/ε): đây là dạng FPTAS.

Nếu ε bằng 0,1 thì (1/ε=10). Khi ε giảm xuống 0,01 thì (1/ε=100). Trong (T_1), số mũ của (n) tăng mạnh; trong (T_2), hệ số theo sai số tăng theo hàm mũ; trong (T_3), thành phần theo sai số tăng tuyến tính. Ba cận có thể đều hợp lệ về mặt định nghĩa tương ứng, nhưng khả năng dùng được trên dữ liệu thực tế rất khác nhau.

Đừng chỉ so sánh số mũ của (n). Nếu (f(1/ε)) trong EPTAS là hàm tăng rất nhanh, nó có thể chi phối thời gian trên mọi kích thước đầu vào có thể xử lý. Ngược lại, một FPTAS có bậc đa thức cao theo (n) cũng có thể chậm hơn một PTAS có cấu trúc tốt ở miền dữ liệu nhỏ. Phân tích lý thuyết cho biết dạng tăng trưởng; đo thực nghiệm giúp xác định miền mà thuật toán hữu ích.

## 6. Ví dụ FPTAS: bài toán ba lô 0/1

Bài toán ba lô 0/1 có (n) món đồ. Món (i) có trọng lượng (w_i) và lợi nhuận (p_i); ba lô có sức chứa (W). Mỗi món được chọn tối đa một lần. Mục tiêu là cực đại tổng lợi nhuận với điều kiện tổng trọng lượng không vượt quá (W).

Quy hoạch động chính xác theo tổng lợi nhuận có thể cần miền trạng thái lớn khi các (p_i) được mã hóa bằng số nhị phân. FPTAS giải quyết vấn đề bằng cách làm tròn lợi nhuận để giảm số trạng thái, trong khi kiểm soát tổng sai lệch.

### Bước 1: loại món không thể chọn và xác định thang đo

Loại các món có (w_i>W), vì chúng không thể xuất hiện trong nghiệm khả thi. Gọi

\[
p_{max}=\max\{p_i\mid w_i≤ W\}
\]

là lợi nhuận lớn nhất của một món riêng lẻ có thể chọn. Giả sử lợi nhuận không âm. Nếu không còn món khả thi hoặc p_max = 0, nghiệm rỗng là tối ưu và thuật toán kết thúc. Với trường hợp còn món, đặt

\[
K=\frac{ε p_{max}}{n}
\]

và lợi nhuận đã co giãn của mỗi món là

\[
p'_i=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

Ở đây (K) là đơn vị làm tròn. Vì (p_i≤ p_{max}), mỗi lợi nhuận đã co giãn bị chặn xấp xỉ bởi (n/ε). Tổng lợi nhuận đã co giãn của mọi món do đó có cận (O(n^2/ε)).

### Bước 2: chạy quy hoạch động trên lợi nhuận đã co giãn

Đặt (DP[j]) là trọng lượng nhỏ nhất cần dùng để đạt tổng lợi nhuận đã co giãn đúng bằng (j). Khởi tạo (DP[0]=0), các trạng thái còn lại là vô cùng. Với mỗi món (i), cập nhật theo chiều giảm của (j):

\[
DP_{\text{mới}}[j+p'_i]=\min\left(DP_{\text{mới}}[j+p'_i],\ DP[j]+w_i\right).
\]

Việc duyệt (j) theo chiều giảm hoặc dùng hai lớp trạng thái bảo đảm mỗi món chỉ được sử dụng một lần. Sau khi xử lý tất cả món, chọn (j) lớn nhất thỏa (DP[j]≤ W), rồi truy vết các món tạo nên trạng thái đó.

### Bước 3: chứng minh sai số

Với mỗi món, phép lấy phần nguyên làm mất ít hơn một đơn vị (K):

\[
0≤ p_i-Kp'_i<K.
\]

Một nghiệm có nhiều nhất (n) món, nên tổng lợi nhuận bị mất do làm tròn nhỏ hơn (nK=ε p_{max}). Mặt khác, nghiệm tối ưu có lợi nhuận ít nhất (p_{max}), vì nó có thể chọn riêng món khả thi có lợi nhuận lớn nhất. Do đó

\[
nK=ε p_{max}≤ε OPT.
\]

Quy hoạch động tìm nghiệm khả thi có tổng lợi nhuận đã co giãn lớn nhất. Vì vậy, lợi nhuận thật của nghiệm trả về ít nhất bằng lợi nhuận tối ưu trừ phần sai lệch làm tròn tối đa:

\[
P(A(I))≥ OPT-ε OPT=(1-ε)OPT.
\]

Thuật toán đạt bảo đảm cực đại dạng (1-ε).

### Bước 4: phân tích thời gian và bộ nhớ

Tổng lợi nhuận đã co giãn tối đa có bậc (O(n^2/ε)). Quy hoạch động xét (n) món trên miền trạng thái đó, nên số phép cập nhật có bậc

\[
O\left(n\cdot\frac{n^2}{ε}\right)=O(n^3/ε).
\]

Đây là đa thức theo (n) và (1/ε), nên lược đồ có dạng FPTAS. Cách lưu toàn bộ lớp để truy vết có thể dùng bộ nhớ (O(n^3/ε)) nếu lưu mọi quyết định theo mọi món và trạng thái; dùng mảng một chiều có thể giảm bộ nhớ trạng thái xuống (O(n^2/ε)), nhưng cần thiết kế riêng cơ chế truy vết nếu vẫn muốn khôi phục tập món.

Phân tích (O(n^3/ε)) đếm các phép cập nhật trên trạng thái. Trong mô hình bit, còn phải tính độ dài biểu diễn của trọng lượng, lợi nhuận, sức chứa và các phép so sánh/cộng số nguyên. Vì vậy, báo cáo đầy đủ có thể viết thời gian là đa thức theo (n), (1/ε) và độ dài bit (L) của đầu vào.

Ví dụ này cho thấy cách làm tròn có kiểm soát tạo ra FPTAS: số trạng thái tăng theo (1/ε), nhưng số mũ của (n) không phụ thuộc vào ε. Đây là đặc điểm khác với một PTAS có cận dạng (n^{O(1/ε)}).

## 7. Đọc đúng tham số độ chính xác

Khi một công trình nêu thời gian (O(n^{1/ε})), cần đọc ε như một tham số của thuật toán. Với ε bằng 0,2, số mũ là 5; với ε bằng 0,05, số mũ là 20. Cả hai trường hợp đều là đa thức theo (n) nếu từng giá trị ε được cố định, nhưng mức tăng theo yêu cầu chính xác là rất lớn.

Một số điểm cần kiểm tra khi đọc cận:

1. **Sai số nằm ở số mũ hay hệ số?** (n^{g(1/ε)}) và (f(1/ε)n^c) có hành vi khác nhau.
2. **Cận có đa thức theo (1/ε) không?** Đây là câu hỏi để xác định FPTAS. Chỉ nói “đa thức theo (n) với ε cố định” mới đủ cho PTAS.
3. **Đầu vào được đo theo gì?** Nếu số nguyên lớn được mã hóa nhị phân, cần tính độ dài bit thay vì chỉ đếm số phần tử.
4. **Đang đếm phép toán nào?** Mô hình RAM đơn vị có thể xem phép toán số học là một bước; phân tích bit cần tính chi phí thao tác trên số có nhiều bit.
5. **Có thành phần bộ nhớ hoặc I/O đáng kể không?** Một cận thời gian tốt không đảm bảo bảng trạng thái vừa bộ nhớ hoặc truy cập dữ liệu có tính cục bộ tốt.

### Độ chính xác được mã hóa bằng bit

FPTAS được định nghĩa là đa thức theo (1/ε), không nhất thiết đa thức theo số bit dùng để viết ε. Ví dụ, nếu ε được biểu diễn nhị phân là (2^{-b}), biểu diễn này chỉ cần số bit có độ dài (O(b)), nhưng

\[
1/ε=2^b.
\]

Một thuật toán có thời gian đa thức theo (1/ε) có thể mất thời gian mũ theo (b). Đây không phải mâu thuẫn với định nghĩa FPTAS: tham số độ chính xác trong định nghĩa được đo bằng giá trị số (1/ε). Khi người dùng truyền ε như một phần của đầu vào có mã hóa, cần nói rõ đang phân tích theo giá trị tham số hay theo độ dài mã hóa của nó.

## 8. Độ chính xác, thời gian, bộ nhớ và thực nghiệm

Chọn ε nhỏ hơn làm bảo đảm chặt hơn, nhưng chi phí tăng ra sao phụ thuộc vào dạng cận. Với PTAS có số mũ phụ thuộc vào (1/ε), việc giảm sai số có thể làm thời gian tăng vượt xa mức tuyến tính. Với FPTAS, cận đa thức theo (1/ε) giúp kiểm soát tốt hơn về mặt tiệm cận, nhưng (1/ε) vẫn có thể là một số rất lớn.

Khi triển khai, cần xem xét ít nhất bốn đại lượng:

- **Thời gian CPU:** số phép toán, thời gian chạy thực tế và độ nhạy với kích thước đầu vào.
- **Bộ nhớ:** số trạng thái, số cấu hình lưu đồng thời, chi phí truy vết và bộ nhớ đỉnh.
- **I/O và tính cục bộ:** bảng trạng thái lớn có thể vượt bộ nhớ chính; truy cập ngẫu nhiên hoặc ghi trung gian nhiều có thể làm thời gian thực tế tăng mạnh.
- **Khả năng song song:** các cấu hình độc lập có thể phân chia cho nhiều bộ xử lý, nhưng tổng công việc không biến mất. Cần phân biệt tổng work với span/đường găng và chi phí đồng bộ.

Một cách đánh giá thực nghiệm là chạy nhiều mức sai số, chẳng hạn 0,5; 0,25; 0,1; 0,05, trên nhiều kích thước và dạng đầu vào. Ghi lại thời gian, bộ nhớ đỉnh, giá trị nghiệm, sai lệch quan sát được và số lần truy cập dữ liệu nếu có thể đo. Cố định phiên bản chương trình, cấu hình máy, seed ngẫu nhiên và quy trình sinh dữ liệu để các lần chạy có thể so sánh.

Kết quả thực nghiệm không thay thế chứng minh xấp xỉ. Một bộ dữ liệu có thể cho nghiệm gần tối ưu hơn bảo đảm lý thuyết, nhưng điều đó không nâng mức bảo đảm worst-case. Ngược lại, cận lý thuyết có thể rất bảo thủ; thuật toán vẫn hữu ích trong thực tế ở một miền đầu vào nhất định. Báo cáo nên tách rõ bảo đảm đã chứng minh và chất lượng quan sát được.

## 9. Quy trình phân tích một lược đồ xấp xỉ

Khi gặp một thuật toán được gọi là PTAS, EPTAS hoặc FPTAS, có thể phân tích theo trình tự sau:

1. **Xác định bài toán và chiều tối ưu.** Ghi rõ hàm mục tiêu, nghiệm khả thi, (OPT), và bảo đảm là (1+ε), (1-ε), hay sai số cộng.
2. **Xác định tham số.** Nêu miền hợp lệ của ε, ai chọn nó và liệu ε có được xem là cố định hay là một đầu vào.
3. **Đọc cận thời gian đầy đủ.** Viết (T(n,ε)), không bỏ qua hệ số hoặc số mũ phụ thuộc vào ε.
4. **Phân loại lược đồ.** Đa thức theo (n) với ε cố định là PTAS; số mũ (n) cố định là EPTAS; đa thức đồng thời theo (n) và (1/ε) là FPTAS.
5. **Kiểm tra mô hình kích thước.** Phân biệt số phần tử với độ dài bit, và kiểm tra chi phí số học.
6. **Phân tích bộ nhớ và dữ liệu.** Đếm số trạng thái, cách truy vết, truy cập bộ nhớ và I/O.
7. **Đánh giá khả năng triển khai.** Thay mức sai số dự kiến vào cận, ước lượng miền kích thước có thể xử lý, rồi đo thực nghiệm.
8. **Viết kết luận có điều kiện.** Nêu rõ bảo đảm đúng với mọi đầu vào nào, thời gian phụ thuộc vào tham số ra sao và hạn chế thực tế nằm ở đâu.

Một báo cáo tốt không chỉ ghi “thuật toán là PTAS”. Báo cáo phải cho người đọc biết khi giảm ε, thành phần nào của thời gian tăng, tăng theo hàm gì, và mức sai số đó có phù hợp với giới hạn tài nguyên hay không.

## 10. Những nhầm lẫn thường gặp

**“PTAS là đa thức nên luôn chạy nhanh.”** Đa thức có thể có số mũ rất lớn. Hơn nữa, hệ số và số mũ có thể phụ thuộc vào ε. Tính đa thức là mô tả tăng trưởng tiệm cận, không phải cam kết thời gian ngắn trên dữ liệu thực.

**“Giảm sai số một nửa chỉ làm thời gian tăng gấp đôi.”** Điều này chỉ có thể đúng với một số dạng cận nhất định. Nếu ε nằm trong số mũ của (n), giảm sai số có thể làm số mũ tăng mạnh.

**“Mọi PTAS đều có thời gian (n^{O(1/ε)}).”** Đây là một dạng thường gặp, không phải định nghĩa. Phải dùng cận cụ thể của thuật toán đang xét.

**“EPTAS và FPTAS giống nhau.”** EPTAS giữ số mũ của (n) cố định nhưng cho phép hàm phụ thuộc vào (1/ε) tăng nhanh. FPTAS yêu cầu cả phần phụ thuộc này là đa thức theo (1/ε).

**“FPTAS đa thức theo số bit biểu diễn ε.”** Định nghĩa chuẩn dùng (1/ε) như một đại lượng số. Nếu ε rất nhỏ và được mã hóa ngắn bằng nhị phân, giá trị (1/ε) vẫn có thể rất lớn.

**“Nghiệm quan sát được gần tối ưu nghĩa là đã có bảo đảm tốt hơn.”** Một số lần chạy tốt không thay thế cận worst-case. Chất lượng thực nghiệm và bảo đảm lý thuyết phải được báo cáo riêng.

**“Chỉ cần phân tích thời gian.”** Bảng trạng thái, cấu hình và dữ liệu trung gian có thể làm bộ nhớ hoặc I/O trở thành nút thắt. Khi triển khai trên dữ liệu lớn, cần đo cả bộ nhớ đỉnh và chi phí truy cập.

## 11. Mẫu diễn đạt kết quả

Khi mô tả một PTAS có thời gian dạng (n^{O(1/ε)}), có thể viết:

> Thuật toán bảo đảm nghiệm có sai số tương đối không quá ε. Với mỗi ε cố định, thời gian chạy là đa thức theo kích thước đầu vào (n). Tuy nhiên, số mũ của (n) phụ thuộc vào (1/ε), nên cận này không khẳng định thời gian đa thức đồng thời theo (n) và (1/ε). Khi yêu cầu sai số nhỏ hơn, chi phí có thể tăng rất nhanh.

Với EPTAS, hãy nêu dạng (f(1/ε)n^c), nhấn mạnh (c) không phụ thuộc vào sai số và đánh giá riêng tốc độ tăng của (f). Với FPTAS, hãy chỉ ra đa thức theo cả (n) và (1/ε), đồng thời ghi rõ các giả định về độ dài bit nếu đầu vào có số nguyên lớn.

## 12. Tự kiểm tra

**Câu 1.** Một thuật toán có bảo đảm cực tiểu (C(A(I))≤(1+ε)OPT(I)). Khi ε giảm từ 0,2 xuống 0,05, điều gì thay đổi?

**Gợi ý trả lời:** Bảo đảm chặt hơn vì phần sai lệch tương đối giảm từ 20% xuống 5%. Chi phí chạy có thể tăng; mức tăng cụ thể phải suy ra từ (T(n,ε)), không thể kết luận chỉ từ công thức bảo đảm.

**Câu 2.** Thuật toán có thời gian (O(n^{4+1/ε})). Đây là FPTAS vì thời gian đa thức theo (n) không?

**Gợi ý trả lời:** Không thể kết luận là FPTAS. Với mỗi ε cố định, thời gian đa thức theo (n), nên dạng cận phù hợp với PTAS. Số mũ phụ thuộc vào (1/ε), vì vậy cận không phải đa thức đồng thời theo (n) và (1/ε).

**Câu 3.** Thuật toán có thời gian (O(3^{1/ε}n^2)). Số mũ của (n) có phụ thuộc vào ε không? Đây có phải FPTAS không?

**Gợi ý trả lời:** Số mũ của (n) là 2, độc lập với ε, nên dạng cận là EPTAS. Thành phần (3^{1/ε}) không phải đa thức theo (1/ε), nên cận này không đáp ứng yêu cầu FPTAS.

**Câu 4.** Một FPTAS có thời gian (O(n^3/ε)). Nếu ε được đặt bằng (10^{-6}), có thể khẳng định chương trình sẽ chạy nhanh không?

**Gợi ý trả lời:** Không. Cận là đa thức theo (1/ε), nhưng (1/ε=10^6) vẫn có thể làm số phép toán lớn. Cần thay tham số thực tế vào cận, xét hằng số, bộ nhớ và đo trên kích thước đầu vào dự kiến.

**Câu 5.** Vì sao thời gian đa thức theo (1/ε) không nhất thiết đa thức theo số bit mã hóa ε?

**Gợi ý trả lời:** Với ε bằng (2^{-b}), số bit mã hóa có bậc (O(b)), trong khi (1/ε=2^b). Một đa thức theo (1/ε) có thể là hàm mũ theo (b).

**Câu 6.** Một thử nghiệm cho thấy nghiệm của PTAS thường tốt hơn mức bảo đảm lý thuyết. Có thể thay bảo đảm trong báo cáo bằng sai số quan sát được không?

**Gợi ý trả lời:** Không. Sai số quan sát mô tả các đầu vào và lần chạy đã thử; bảo đảm lý thuyết mô tả phạm vi được chứng minh. Nên báo cáo hai kết quả riêng.

## 13. Ghi nhớ

- PTAS bảo đảm một nghiệm xấp xỉ với thời gian đa thức theo kích thước đầu vào cho từng ε cố định.
- Bậc đa thức hoặc hệ số có thể phụ thuộc vào (1/ε); dạng (n^{O(1/ε)}) là một ví dụ quan trọng.
- EPTAS giữ số mũ của (n) cố định, nhưng hệ số phụ thuộc vào sai số vẫn có thể tăng rất nhanh.
- FPTAS có thời gian đa thức theo cả kích thước đầu vào và (1/ε).
- Khi phân tích, cần nêu rõ bảo đảm xấp xỉ, mô hình đo kích thước, độ dài bit, bộ nhớ và kết quả thực nghiệm.

Hiểu đúng sự phụ thuộc của số mũ giúp đánh giá một lược đồ xấp xỉ theo mức chính xác mà ứng dụng thật sự cần. Một thuật toán có bảo đảm đẹp vẫn phải được xem xét cùng cận thời gian, bộ nhớ và cách biểu diễn dữ liệu trước khi chọn dùng.
