# Đánh đổi thời gian và chất lượng theo tham số ε

Với nhiều bài toán tối ưu, tìm nghiệm chính xác có thể đòi hỏi thời gian quá lớn khi đầu vào tăng. Trong trường hợp đó, ta có thể chấp nhận một nghiệm gần tối ưu nếu đổi lại thời gian chạy giảm đáng kể. Tham số \(\varepsilon\) biểu diễn mức sai lệch cho phép: \(\varepsilon\) nhỏ yêu cầu nghiệm gần tối ưu hơn, còn \(\varepsilon\) lớn cho phép thuật toán trả lời nhanh hơn với chất lượng thấp hơn.

Một thuật toán xấp xỉ có bảo đảm không chỉ nói rằng nghiệm “khá tốt”. Nó phải đưa ra quan hệ định lượng giữa giá trị nghiệm tìm được và giá trị tối ưu. Các lược đồ xấp xỉ (approximation schemes) cho phép người dùng chọn \(\varepsilon\), sau đó cung cấp một bảo đảm chất lượng tương ứng. PTAS bảo đảm thời gian đa thức theo kích thước đầu vào với mỗi \(\varepsilon\) cố định; FPTAS còn yêu cầu thời gian đa thức theo cả \(1/\varepsilon\).

Sau bài học, người học có thể:

- Phân biệt nghiệm chính xác, nghiệm xấp xỉ và heuristic không có bảo đảm.
- Định nghĩa sai số cộng và sai số tương đối cho bài toán tối ưu.
- Viết bảo đảm xấp xỉ theo \(\varepsilon\) cho bài toán tối thiểu hóa và tối đa hóa.
- Giải thích mối quan hệ giữa thời gian chạy và chất lượng nghiệm.
- Phân biệt PTAS với FPTAS qua cách thời gian phụ thuộc vào \(n\) và \(1/\varepsilon\).
- Phân tích ví dụ FPTAS cho bài toán ba lô 0/1 bằng phép co giãn lợi nhuận.
- Chọn giá trị \(\varepsilon\) phù hợp với ngân sách thời gian và yêu cầu chất lượng.

## 1. Vì sao cần nghiệm xấp xỉ?

Một bài toán tối ưu có tập nghiệm khả thi và hàm mục tiêu. Thuật toán chính xác phải tìm nghiệm đạt giá trị tối ưu. Nhưng với một số bài toán, thời gian cần thiết để tìm nghiệm chính xác tăng quá nhanh theo kích thước đầu vào.

Trong các tình huống thực tế:

- Lập lịch có thể cần một phương án tốt trong vài giây, dù phương án tối ưu cần nhiều giờ.
- Tối ưu tuyến đường có thể chấp nhận hành trình dài hơn tối ưu một tỷ lệ nhỏ để phản hồi nhanh.
- Phân bổ tài nguyên có thể cần kết quả gần tối ưu trước một deadline.
- Nén hoặc xấp xỉ số liệu có thể đổi một lượng sai số nhỏ lấy ít bộ nhớ và thời gian hơn.

Nghiệm xấp xỉ có ích khi chất lượng có thể định lượng và mức sai lệch được kiểm soát. Nếu thuật toán chỉ trả về một nghiệm “có vẻ tốt” mà không có cận hoặc đánh giá thực nghiệm đáng tin cậy, đó là heuristic; không nên gán cho nó một bảo đảm xấp xỉ chưa được chứng minh.

## 2. Giá trị tối ưu và chất lượng nghiệm

Gọi \(F(x)\) là tập nghiệm khả thi cho đầu vào \(x\), và \(c(x,y)\) là giá trị mục tiêu của nghiệm \(y\).

Với bài toán tối thiểu hóa:

\[
\mathrm{OPT}(x)=\min_{y\in F(x)}c(x,y).
\]

Với bài toán tối đa hóa:

\[
\mathrm{OPT}(x)=\max_{y\in F(x)}c(x,y).
\]

Thuật toán xấp xỉ trả về một nghiệm khả thi \(\hat y\). Chất lượng được đánh giá qua giá trị \(c(x,\hat y)\) so với OPT. Điều kiện khả thi rất quan trọng: một giá trị mục tiêu tốt nhưng nghiệm vi phạm ràng buộc không phải là nghiệm xấp xỉ hợp lệ.

Trong bài toán tối thiểu hóa, giá trị nghiệm khả thi luôn không nhỏ hơn OPT. Trong bài toán tối đa hóa, giá trị nghiệm khả thi luôn không lớn hơn OPT. Những quan hệ này giúp viết bảo đảm theo đúng chiều bất đẳng thức.

## 3. Sai số cộng và sai số tương đối

Gọi \(\hat z\) là giá trị mục tiêu của nghiệm thuật toán và \(z^*\) là giá trị tối ưu.

### Sai số cộng

Sai số tuyệt đối (additive error) là:

\[
|\hat z-z^*|.
\]

Một bảo đảm sai số cộng có dạng:

\[
|\hat z-z^*|\le\varepsilon.
\]

Nó phù hợp khi đơn vị đo có ý nghĩa cố định, chẳng hạn sai số tối đa 0,01 đơn vị hoặc 1 giây. Tuy nhiên, cùng sai số cộng có thể rất nhỏ với giá trị tối ưu lớn và rất lớn với giá trị tối ưu gần 0.

### Sai số tương đối

Sai số tương đối chuẩn hóa theo độ lớn của giá trị tham chiếu:

\[
\frac{|\hat z-z^*|}{|z^*|}
\]

khi \(z^*\ne0\). Bảo đảm tương đối thường có dạng:

\[
|\hat z-z^*|\le\varepsilon |z^*|.
\]

Sai số tương đối cho phép so sánh chất lượng giữa các đầu vào có thang giá trị khác nhau. Nếu OPT bằng 0 hoặc rất gần 0, phải dùng một định nghĩa khác, chẳng hạn sai số cộng hoặc một mẫu số có chặn dưới.

## 4. Bảo đảm xấp xỉ cho bài toán tối thiểu hóa

Với bài toán tối thiểu hóa có OPT dương, thuật toán là \((1+\varepsilon)\)-approximation nếu:

\[
c(x,\hat y)\le(1+\varepsilon)\mathrm{OPT}(x).
\]

Nghiệm thuật toán không tốn quá \(1+\varepsilon\) lần chi phí tối ưu. Ví dụ, nếu \(\varepsilon=0{,}1\), chi phí nghiệm không vượt 110% OPT.

Vì nghiệm khả thi không thể tốt hơn OPT, ta cũng có:

\[
\mathrm{OPT}(x)\le c(x,\hat y)
\le(1+\varepsilon)\mathrm{OPT}(x).
\]

Khi \(\varepsilon\) giảm về 0, bảo đảm tiến gần giá trị tối ưu. Nhưng thuật toán có thể cần nhiều thời gian hoặc bộ nhớ hơn để đạt mức bảo đảm đó.

## 5. Bảo đảm xấp xỉ cho bài toán tối đa hóa

Với bài toán tối đa hóa có OPT dương, một quy ước phổ biến là yêu cầu:

\[
c(x,\hat y)\ge(1-\varepsilon)\mathrm{OPT}(x),
\qquad 0<\varepsilon<1.
\]

Nếu \(\varepsilon=0{,}1\), thuật toán phải đạt ít nhất 90% giá trị tối ưu.

Vì nghiệm khả thi không thể vượt OPT:

\[
(1-\varepsilon)\mathrm{OPT}(x)
\le c(x,\hat y)\le\mathrm{OPT}(x).
\]

Một số tài liệu định nghĩa tỷ số xấp xỉ cho bài toán tối đa hóa bằng \(\mathrm{OPT}/c(x,\hat y)\). Khi dùng quy ước đó, bảo đảm tương ứng có thể viết:

\[
\frac{\mathrm{OPT}(x)}{c(x,\hat y)}
\le\frac1{1-\varepsilon}.
\]

Phải kiểm tra quy ước đang dùng để tránh nhầm \(1-\varepsilon\) với \(1+\varepsilon\).

## 6. Thời gian và chất lượng tạo thành một đường đánh đổi

Khi tham số \(\varepsilon\) thay đổi, thuật toán có thể cần lượng công việc khác nhau:

- \(\varepsilon\) lớn: cho phép sai lệch lớn hơn, có thể dùng ít trạng thái, ít vòng lặp hoặc độ phân giải thô hơn.
- \(\varepsilon\) nhỏ: cần giữ nhiều thông tin hơn, tính toán chi tiết hơn hoặc chạy nhiều bước hơn.
- \(\varepsilon\) tiến về 0: một số lược đồ trở nên rất tốn kém, hoặc không còn là thuật toán đa thức theo kích thước đầu vào.

Ta có thể mô tả chất lượng và thời gian bằng hai hàm:

\[
Q(\varepsilon)\quad\text{và}\quad T(n,\varepsilon).
\]

Với bảo đảm tối thiểu hóa, \(Q\) có thể là hệ số \(1+\varepsilon\); với tối đa hóa, có thể là \(1-\varepsilon\). Hàm \(T\) cho biết cần bao nhiêu thời gian để đạt bảo đảm đó.

Không có một quy luật chung rằng giảm \(\varepsilon\) bao nhiêu thì thời gian tăng đúng bấy nhiêu. Quan hệ cụ thể phụ thuộc thuật toán và bài toán. Có thuật toán tăng đa thức theo \(1/\varepsilon\), có thuật toán tăng theo hàm mũ của \(1/\varepsilon\), và có thuật toán không hỗ trợ mọi mức \(\varepsilon\).

## 7. PTAS: lược đồ xấp xỉ thời gian đa thức

Một lược đồ xấp xỉ thời gian đa thức (Polynomial-Time Approximation Scheme, PTAS) là một họ thuật toán được tham số hóa bởi \(\varepsilon>0\). Với mỗi \(\varepsilon\) cố định, thuật toán chạy trong thời gian đa thức theo kích thước đầu vào \(n\) và đạt bảo đảm xấp xỉ yêu cầu.

Với bài toán tối thiểu hóa, bảo đảm có thể là:

\[
c(x,\hat y)\le(1+\varepsilon)\mathrm{OPT}(x).
\]

Thời gian của một PTAS có thể có dạng:

\[
T(n,\varepsilon)=n^{f(1/\varepsilon)}
\]

với một hàm \(f\). Khi giữ \(\varepsilon\) cố định, số mũ là hằng số nên thời gian đa thức theo \(n\). Nhưng nếu \(\varepsilon\) là đầu vào và giảm dần theo \(n\), số mũ có thể tăng, khiến thời gian không còn đa thức theo cả \(n\) và \(1/\varepsilon\).

PTAS bảo đảm chất lượng tùy ý gần tối ưu khi chọn \(\varepsilon\) đủ nhỏ, nhưng chi phí để đạt chất lượng cao có thể rất lớn.

## 8. FPTAS: lược đồ xấp xỉ hoàn toàn đa thức

Một lược đồ xấp xỉ hoàn toàn đa thức (Fully Polynomial-Time Approximation Scheme, FPTAS) có yêu cầu mạnh hơn: thời gian chạy là đa thức theo cả kích thước đầu vào \(n\) và \(1/\varepsilon\).

Một dạng tổng quát:

\[
T(n,\varepsilon)=\mathrm{poly}(n,1/\varepsilon).
\]

Ví dụ:

\[
T(n,\varepsilon)=O\left(\frac{n^3}{\varepsilon}\right)
\]

là đa thức theo \(n\) và \(1/\varepsilon\). Nếu thời gian là \(n^{1/\varepsilon}\), đó có thể là PTAS nhưng không phải FPTAS vì số mũ của \(n\) phụ thuộc \(1/\varepsilon\).

| Đặc điểm | PTAS | FPTAS |
|---|---|---|
| Với \(\varepsilon\) cố định | Đa thức theo \(n\) | Đa thức theo \(n\) |
| Phụ thuộc \(1/\varepsilon\) | Có thể rất nhanh tăng, kể cả trong số mũ của \(n\) | Đa thức theo \(1/\varepsilon\) |
| Mức bảo đảm | Có thể chọn \(\varepsilon\) tùy ý dương | Có thể chọn \(\varepsilon\) tùy ý dương |
| Độ mạnh | Yếu hơn | Mạnh hơn |

Mọi FPTAS đều là PTAS theo định nghĩa thông dụng, nhưng không phải mọi PTAS đều là FPTAS.

## 9. Ví dụ: FPTAS cho bài toán ba lô 0/1

Cho \(n\) vật phẩm. Vật phẩm \(i\) có trọng lượng \(w_i\) và lợi nhuận \(p_i\). Ba lô có sức chứa \(W\). Mỗi vật phẩm được chọn tối đa một lần.

Mục tiêu:

\[
\max\sum_{i=1}^{n}p_i x_i
\]

với:

\[
\sum_{i=1}^{n}w_i x_i\le W,\qquad
x_i\in\{0,1\}.
\]

Quy hoạch động theo tổng lợi nhuận có thể tốn thời gian phụ thuộc vào tổng giá trị lợi nhuận, vốn có thể rất lớn khi lợi nhuận được mã hóa nhị phân. FPTAS giảm độ lớn các lợi nhuận bằng cách co giãn và làm tròn.

Giả sử đã loại các vật phẩm không thể vừa trong ba lô. Đặt:

\[
P_{\max}=\max_i p_i,
\qquad
K=\frac{\varepsilon P_{\max}}{n}.
\]

Tạo lợi nhuận đã co giãn:

\[
p_i'=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

Mỗi lợi nhuận mới nhỏ hơn hoặc bằng \(n/\varepsilon\), nên tổng lợi nhuận co giãn bị chặn bởi \(O(n^2/\varepsilon)\). Ta có thể dùng quy hoạch động theo tổng lợi nhuận co giãn để tìm tập vật phẩm có tổng trọng lượng nhỏ nhất cho từng mức lợi nhuận.

### Vì sao chất lượng được bảo đảm?

Mỗi vật phẩm bị làm tròn xuống ít hơn 1 đơn vị lợi nhuận co giãn, tương ứng sai số thực nhỏ hơn \(K\). Một nghiệm có tối đa \(n\) vật phẩm nên tổng sai số do làm tròn nhỏ hơn:

\[
nK=\varepsilon P_{\max}.
\]

Vì vật phẩm có lợi nhuận lớn nhất còn khả thi riêng lẻ không vượt quá OPT, ta có \(P_{\max}\le\mathrm{OPT}\). Do đó sai số tổng không vượt:

\[
\varepsilon P_{\max}\le\varepsilon\mathrm{OPT}.
\]

Thuật toán trả về nghiệm có lợi nhuận ít nhất:

\[
(1-\varepsilon)\mathrm{OPT}.
\]

Vì tổng lợi nhuận co giãn có bậc \(O(n^2/\varepsilon)\), quy hoạch động có thể được triển khai với thời gian đa thức theo \(n\) và \(1/\varepsilon\), chẳng hạn cận phổ biến \(O(n^3/\varepsilon)\) cho cách xây dựng cơ bản. Đây là ý tưởng FPTAS: co giãn giá trị mục tiêu để đổi độ chính xác lấy miền trạng thái nhỏ hơn.

## 10. Vì sao phải loại vật phẩm không thể chọn?

Trong chứng minh FPTAS ba lô, bất đẳng thức \(P_{\max}\le\mathrm{OPT}\) chỉ đúng nếu vật phẩm đạt \(P_{\max}\) có thể được chọn riêng lẻ. Nếu trọng lượng của nó vượt sức chứa, nó không phải ứng viên khả thi và có thể có lợi nhuận lớn hơn OPT.

Vì vậy, trước khi xác định \(P_{\max}\), loại mọi vật phẩm có \(w_i>W\). Sau bước này, từng vật phẩm còn lại đều là nghiệm khả thi riêng lẻ, nên lợi nhuận của mỗi vật phẩm không vượt giá trị tối ưu.

Đây là ví dụ về cách một chi tiết tiền xử lý nhỏ có thể là điều kiện thiết yếu của chứng minh xấp xỉ. Không thể chỉ viết công thức co giãn rồi bỏ qua giả định làm cho cận sai số đúng.

## 11. Chọn ε theo ngân sách chất lượng

Giả sử bài toán tối đa hóa yêu cầu nghiệm đạt ít nhất 95% OPT. Theo bảo đảm:

\[
c(x,\hat y)\ge(1-\varepsilon)\mathrm{OPT}(x),
\]

ta cần:

\[
1-\varepsilon\ge0{,}95
\quad\Longrightarrow\quad
\varepsilon\le0{,}05.
\]

Nếu thuật toán có thời gian \(O(n^3/\varepsilon)\), chọn \(\varepsilon=0{,}05\) cho thời gian tỷ lệ với \(20n^3\), bỏ qua hằng số. Nếu giảm \(\varepsilon\) xuống 0,01, phần phụ thuộc tham số tăng gấp 5 lần.

Với bài toán tối thiểu hóa có bảo đảm \(c(\hat y)\le(1+\varepsilon)\mathrm{OPT}\), nếu yêu cầu chi phí không vượt 110% OPT, chọn \(\varepsilon\le0{,}1\).

Trong triển khai, nên chọn \(\varepsilon\) từ yêu cầu chất lượng trước, sau đó ước lượng thời gian. Nếu thời gian vượt ngân sách, có thể tăng \(\varepsilon\) và chấp nhận mức xấp xỉ thấp hơn, miễn vẫn đáp ứng tiêu chuẩn nghiệp vụ.

## 12. ε là tham số đầu vào, không phải hằng số miễn phí

Khi phát biểu thời gian của PTAS, ta thường nói với mỗi \(\varepsilon\) cố định, thuật toán chạy đa thức theo \(n\). Điều này khác với việc xem \(\varepsilon\) là một phần của đầu vào và yêu cầu thời gian đa thức theo độ dài biểu diễn của nó.

Với FPTAS, thời gian đa thức theo \(1/\varepsilon\). Nếu \(\varepsilon=2^{-m}\), thì \(1/\varepsilon=2^m\), có thể lớn theo hàm mũ của số bit \(m\) dùng để mã hóa \(\varepsilon\). Vì vậy, phát biểu FPTAS thường nói đa thức theo giá trị \(1/\varepsilon\), không nhất thiết đa thức theo số bit mã hóa \(\varepsilon\).

Khi chọn \(\varepsilon\) rất nhỏ, thời gian và bộ nhớ vẫn có thể lớn dù thuật toán là FPTAS. “Đa thức theo \(1/\varepsilon\)” không có nghĩa mọi mức chính xác đều rẻ.

## 13. Tham số ε khác với xác suất sai

Trong thuật toán ngẫu nhiên, \(\varepsilon\) đôi khi biểu diễn xác suất lỗi hoặc độ lệch của một ước lượng. Trong lược đồ xấp xỉ tối ưu, \(\varepsilon\) thường biểu diễn tỷ lệ sai lệch của giá trị mục tiêu.

Hai cách dùng không được đánh đồng:

- **Sai số xấp xỉ:** nghiệm đạt ít nhất \((1-\varepsilon)\mathrm{OPT}\) hoặc có chi phí không vượt \((1+\varepsilon)\mathrm{OPT}\).
- **Xác suất lỗi:** thuật toán trả về kết quả sai với xác suất không quá \(\varepsilon\).
- **Sai số số học:** một giá trị tính gần đúng khác giá trị toán học thật không quá một ngưỡng.

Một thuật toán có thể vừa ngẫu nhiên vừa xấp xỉ. Khi đó cần nêu hai bảo đảm riêng, ví dụ:

\[
\Pr\left[
c(x,\hat y)\ge(1-\varepsilon)\mathrm{OPT}(x)
\right]\ge1-\delta.
\]

Ở đây \(\varepsilon\) là sai số chất lượng, còn \(\delta\) là xác suất không đạt bảo đảm đó.

## 14. Bảo đảm xấp xỉ và heuristic

Một thuật toán có bảo đảm xấp xỉ phải chứng minh quan hệ giữa giá trị nghiệm và OPT cho mọi đầu vào trong miền giả định.

Heuristic có thể rất nhanh và cho kết quả tốt trên dữ liệu thực tế, nhưng không có cận xấp xỉ tổng quát đã chứng minh. Hai cách tiếp cận có vai trò khác nhau:

| Cách tiếp cận | Bảo đảm lý thuyết | Cách đánh giá |
|---|---|---|
| Thuật toán chính xác | Trả OPT | Thời gian và bộ nhớ để giải chính xác |
| Thuật toán xấp xỉ | Có cận theo \(\varepsilon\) hoặc tỷ số cố định | Chất lượng được chứng minh và chi phí |
| Heuristic | Không nhất thiết có cận xấu nhất | Thực nghiệm, benchmark và độ ổn định |
| Anytime algorithm | Có thể cải thiện nghiệm khi chạy lâu hơn | Chất lượng theo thời điểm dừng; cần kiểm tra có bảo đảm đơn điệu hay không |

Một heuristic có thể vượt một thuật toán xấp xỉ trên tập dữ liệu cụ thể. Nhưng nếu cần cam kết chất lượng cho mọi đầu vào, cận lý thuyết vẫn quan trọng.

## 15. Đánh đổi bộ nhớ và độ phân giải

Nhiều lược đồ xấp xỉ giảm thời gian bằng cách giảm số trạng thái hoặc độ phân giải:

- Làm tròn trọng lượng hoặc lợi nhuận để giảm số mức quy hoạch động.
- Chia miền nghiệm thành các khoảng thay vì xét từng giá trị.
- Giới hạn số phần tử đại diện trong mỗi nhóm.
- Cắt bỏ trạng thái bị trội hoặc gần tương đương.

Giảm số trạng thái thường giảm bộ nhớ và thời gian, nhưng có thể làm mất một phần chất lượng. Chứng minh xấp xỉ cần chỉ ra lượng sai số tối đa do mỗi bước làm tròn hoặc loại bỏ, rồi cộng các sai số đó để bảo đảm tổng không vượt ngưỡng \(\varepsilon\).

Nếu mỗi trong \(n\) bước gây sai số cộng tối đa \(\eta\), sai số tổng có thể lên đến \(n\eta\). Muốn tổng không vượt \(\varepsilon\mathrm{OPT}\), cần chọn \(\eta\) đủ nhỏ theo \(n\) và quy mô OPT. Không thể chọn độ phân giải chỉ dựa trên một bước rồi bỏ qua tích lũy sai số.

## 16. Đo thực nghiệm đường đánh đổi

Để đánh giá một lược đồ xấp xỉ, không nên chỉ chạy một giá trị \(\varepsilon\). Hãy đo nhiều mức, chẳng hạn 0,2; 0,1; 0,05; 0,02; 0,01.

Với mỗi mức, ghi:

- Thời gian chạy.
- Bộ nhớ đỉnh.
- Giá trị nghiệm tìm được.
- Giá trị tối ưu nếu có thể tính trên tập nhỏ, hoặc cận tham chiếu đáng tin cậy.
- Sai số tương đối thực nghiệm.
- Số trạng thái, vòng lặp hoặc phép toán được xử lý.

Đồ thị thời gian theo \(\varepsilon\) và chất lượng theo \(\varepsilon\) giúp nhìn thấy đường đánh đổi. Nên dùng nhiều loại đầu vào: dễ, khó, dữ liệu thưa, dữ liệu dày và trường hợp gây nhiều trạng thái gần nhau.

Số liệu thực nghiệm không thay thế chứng minh. Một thuật toán luôn đạt 99% OPT trên các mẫu thử chưa chứng minh nó có bảo đảm 1% trên mọi đầu vào.

## 17. Quy trình thiết kế hoặc sử dụng lược đồ xấp xỉ

Khi cần chọn mức chất lượng và thời gian, hãy thực hiện:

1. **Xác định bài toán tối ưu.** Nêu tập nghiệm khả thi, hàm mục tiêu và miền giá trị.
2. **Chọn loại sai số.** Sai số cộng, sai số tương đối, hệ số \(1+\varepsilon\) hay \(1-\varepsilon\)?
3. **Xác định yêu cầu nghiệp vụ.** Chất lượng tối thiểu hoặc chi phí tối đa chấp nhận được là bao nhiêu?
4. **Chọn \(\varepsilon\).** Chuyển yêu cầu chất lượng thành giới hạn tham số.
5. **Kiểm tra loại lược đồ.** PTAS hay FPTAS? Thời gian phụ thuộc vào \(n\), \(1/\varepsilon\) hay số mũ của \(n\)?
6. **Tính tài nguyên.** Ước lượng thời gian và bộ nhớ với giá trị \(\varepsilon\) đã chọn.
7. **Kiểm tra giả định.** OPT có dương không? Nghiệm trả về có luôn khả thi không? Có bước tiền xử lý bắt buộc không?
8. **Cộng sai số.** Nếu có nhiều bước làm tròn hoặc xấp xỉ, chứng minh tổng sai số không vượt ngân sách.
9. **Đo thực nghiệm.** So sánh nhiều mức \(\varepsilon\) trên nhiều loại đầu vào.
10. **Báo cáo bảo đảm.** Tách cận lý thuyết, thời gian quan sát và giới hạn của mô hình.

## 18. Những lỗi thường gặp

**Nói nghiệm gần tối ưu mà không định lượng.** Cần nêu bất đẳng thức giữa giá trị nghiệm và OPT, chẳng hạn \(1+\varepsilon\) cho tối thiểu hóa hoặc \(1-\varepsilon\) cho tối đa hóa.

**Dùng sai chiều bất đẳng thức.** Bài toán tối thiểu hóa muốn chi phí không quá \((1+\varepsilon)\mathrm{OPT}\); bài toán tối đa hóa muốn giá trị ít nhất \((1-\varepsilon)\mathrm{OPT}\).

**Gọi mọi PTAS là FPTAS.** PTAS chỉ yêu cầu đa thức theo \(n\) khi \(\varepsilon\) cố định. FPTAS còn phải đa thức theo \(1/\varepsilon\).

**Bỏ qua phụ thuộc vào \(\varepsilon\).** Một thời gian \(n^{1/\varepsilon}\) không phải đa thức theo cả \(n\) và \(1/\varepsilon\), dù với mỗi \(\varepsilon\) cố định nó là đa thức theo \(n\).

**Cho rằng \(\varepsilon\) càng nhỏ luôn khả thi.** Thời gian và bộ nhớ có thể tăng vượt ngân sách. Cần tính tài nguyên trước khi chọn độ chính xác.

**Nhầm sai số chất lượng với xác suất lỗi.** \(\varepsilon\) trong approximation scheme thường là tỷ lệ lệch khỏi OPT; xác suất thất bại cần một tham số riêng như \(\delta\).

**Bỏ qua sai số tích lũy.** Nhiều bước làm tròn có thể cộng dồn. Cần chứng minh tổng sai số, không chỉ sai số của một bước.

**Dùng kết quả thực nghiệm như chứng minh.** Benchmark tốt không bảo đảm chất lượng trên mọi đầu vào; cận xấp xỉ cần lập luận lý thuyết.

## 19. Bài tập tự kiểm tra

### Bài 1. Chuyển yêu cầu chất lượng thành ε

Một thuật toán tối đa hóa bảo đảm giá trị ít nhất \((1-\varepsilon)\mathrm{OPT}\). Nếu ứng dụng yêu cầu đạt tối thiểu 92% OPT, hãy tìm giới hạn trên của \(\varepsilon\).

**Gợi ý:** Giải bất đẳng thức \(1-\varepsilon\ge0{,}92\).

### Bài 2. Phân biệt PTAS và FPTAS

Hai thuật toán có thời gian lần lượt:

\[
T_1(n,\varepsilon)=n^{2+1/\varepsilon},
\qquad
T_2(n,\varepsilon)=\frac{n^4}{\varepsilon^2}.
\]

Thuật toán nào có thể là PTAS? Thuật toán nào thỏa dạng FPTAS? Giải thích theo phụ thuộc vào \(n\) và \(1/\varepsilon\).

**Gợi ý:** Xem số mũ của \(n\) có phụ thuộc \(\varepsilon\) hay không.

### Bài 3. Sai số cộng dồn

Một thuật toán làm tròn lợi nhuận của tối đa \(n\) vật phẩm, mỗi vật phẩm gây sai số nhỏ hơn \(K\). Hãy chặn sai số tổng và chọn \(K\) để sai số không vượt \(\varepsilon\mathrm{OPT}\).

**Gợi ý:** Cộng tối đa \(n\) sai số và giải \(nK\le\varepsilon\mathrm{OPT}\).

### Bài 4. FPTAS ba lô

Trong phép co giãn lợi nhuận, đặt \(K=\varepsilon P_{\max}/n\). Vì sao phải loại các vật phẩm không vừa ba lô trước khi dùng bất đẳng thức \(P_{\max}\le\mathrm{OPT}\)?

**Gợi ý:** Vật phẩm không khả thi có thể có lợi nhuận lớn hơn mọi nghiệm khả thi.

### Bài 5. Chọn ε theo thời gian

Một FPTAS có thời gian \(O(n^3/\varepsilon)\). Nếu giảm \(\varepsilon\) từ 0,1 xuống 0,02 trong khi giữ \(n\) cố định, thành phần phụ thuộc \(1/\varepsilon\) thay đổi bao nhiêu lần? Chất lượng tối đa hóa thay đổi theo hướng nào?

**Gợi ý:** Tính tỷ số \(0{,}1/0{,}02\); \(\varepsilon\) nhỏ hơn cho cận chất lượng gần OPT hơn.

## 20. Kết luận

Tham số \(\varepsilon\) cho phép điều chỉnh mức sai lệch chấp nhận được của nghiệm tối ưu. Với bài toán tối thiểu hóa, một bảo đảm phổ biến là chi phí không vượt \((1+\varepsilon)\mathrm{OPT}\); với tối đa hóa, giá trị nghiệm ít nhất là \((1-\varepsilon)\mathrm{OPT}\). Giảm \(\varepsilon\) cải thiện bảo đảm chất lượng nhưng thường làm tăng thời gian hoặc bộ nhớ.

PTAS chạy đa thức theo kích thước đầu vào với mỗi \(\varepsilon\) cố định; FPTAS còn chạy đa thức theo \(1/\varepsilon\). Khi sử dụng một lược đồ xấp xỉ, hãy chuyển yêu cầu chất lượng thành \(\varepsilon\), tính chi phí theo cả \(n\) và \(1/\varepsilon\), chứng minh sai số tích lũy và phân biệt bảo đảm lý thuyết với kết quả thực nghiệm.
