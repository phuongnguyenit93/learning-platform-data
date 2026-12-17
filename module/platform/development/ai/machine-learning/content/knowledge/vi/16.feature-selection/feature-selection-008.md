# Đánh giá độ ổn định của tập đặc trưng qua nhiều mẫu dữ liệu

Một mô hình dự báo có thể đạt điểm tốt trong một lần chia train/test, nhưng mỗi lần lấy mẫu lại, thuật toán chọn ra một tập đặc trưng khác. Lần đầu mô hình chọn số giờ tự học và số bài luyện tập; lần sau lại chọn số lần đăng nhập và thời gian xem video. Nếu những biến này đại diện cho các khía cạnh hành vi gần nhau, sự thay đổi có thể phản ánh tính thay thế giữa các đặc trưng. Nếu tập được chọn thay đổi hoàn toàn, kết quả có thể nhạy với mẫu và khó giải thích hoặc vận hành.

**Độ ổn định của lựa chọn đặc trưng (feature selection stability)** đo mức độ nhất quán của tập đặc trưng được chọn khi dữ liệu hoặc quy trình lựa chọn được thay đổi theo một cách có kiểm soát. Nó trả lời câu hỏi: *nếu thu thập một mẫu dữ liệu tương tự khác, những đặc trưng nào có khả năng tiếp tục được chọn?*

Độ ổn định là một khía cạnh của chất lượng mô hình, bên cạnh khả năng dự báo, chi phí, khả năng diễn giải và tính hợp lệ nghiệp vụ. Một tập đặc trưng ổn định **không tự động là tập tốt nhất**, còn một tập thay đổi giữa các lần lấy mẫu không nhất thiết khiến dự báo kém nếu các biến thay thế nhau mang thông tin tương đương.

Bài học thuộc chương **Chọn đặc trưng** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trong bài này, ta xem độ ổn định là một tiêu chí cần đo và diễn giải cùng hiệu năng ngoài mẫu, không phải một con số thay thế mọi đánh giá khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích độ ổn định của lựa chọn đặc trưng và phân biệt nó với hiệu năng dự báo, độ ổn định hệ số và tính quan trọng của biến.
2. Thiết kế nhiều mẫu con hoặc lần chia lại dữ liệu để đo sự thay đổi của tập đặc trưng.
3. Tính tần suất lựa chọn, Jaccard similarity và các thước đo có hiệu chỉnh theo số lượng đặc trưng được chọn.
4. Phân tích ảnh hưởng của cỡ mẫu, tương quan giữa biến, nhiễu, phương pháp chọn và siêu tham số.
5. Xử lý tình huống nhiều đặc trưng thay thế nhau bằng cách xem xét nhóm đặc trưng, thay vì chỉ đòi hỏi từng cột phải ổn định riêng lẻ.
6. Kết hợp đánh giá ổn định với cross-validation, nested evaluation và kiểm soát data leakage.
7. Dùng Python/scikit-learn để ước lượng tần suất lựa chọn và báo cáo kết quả có thể tái lập.
8. Diễn giải giới hạn của stability selection và tránh coi ngưỡng tần suất là bằng chứng nhân quả hay bảo đảm hiệu năng.

## 2. Độ ổn định của lựa chọn đặc trưng là gì?

Giả sử tập ứng viên ban đầu có \(p\) đặc trưng:

\[
\mathcal F=\{f_1,f_2,\ldots,f_p\}.
\]

Một quy trình chọn đặc trưng \(A\) nhận dữ liệu huấn luyện \(D\) và trả về tập con:

\[
S=A(D)\subseteq\mathcal F.
\]

Nếu thay đổi mẫu huấn luyện thành \(D^{(1)},D^{(2)},\ldots,D^{(B)}\), ta thu được:

\[
S_b=A(D^{(b)}),\qquad b=1,\ldots,B.
\]

Độ ổn định mô tả mức độ giống nhau hoặc nhất quán của các tập \(S_b\). Muốn đo có ý nghĩa, cần định nghĩa rõ **cách tạo các mẫu \(D^{(b)}\)** và **phần nào của quy trình được chạy lại**.

### 2.1. Hai ví dụ đối lập

**Trường hợp A — Tập chọn ổn định**

Trong 100 lần lấy mẫu con, 95 lần chọn số giờ tự học, 91 lần chọn số bài luyện tập, 8 lần chọn số lần mở trang. Hai biến đầu có tần suất cao, biến thứ ba hiếm khi được chọn.

**Trường hợp B — Tập chọn không ổn định**

Trong 100 lần, lần nào cũng chọn đúng 5 biến nhưng các biến thay đổi gần như hoàn toàn giữa các lần. Mỗi mô hình có thể đạt điểm tương tự, nhưng việc giải thích “những biến quan trọng nhất” trở nên thiếu chắc chắn.

Hai trường hợp có thể có hiệu năng dự báo tương tự trong một lần thử. Chỉ đo RMSE hoặc accuracy không cho biết sự khác biệt về độ ổn định của tập đặc trưng.

### 2.2. Độ ổn định không phải một khái niệm duy nhất

| Khái niệm | Câu hỏi | Cách đo thường gặp |
| --- | --- | --- |
| **Selection stability** | Tập biến được chọn có lặp lại giữa các mẫu không? | Selection frequency, Jaccard, Kuncheva, Nogueira. |
| **Coefficient stability** | Dấu và độ lớn hệ số có ổn định không? | Phân phối hệ số, dấu, độ lệch và khoảng biến thiên qua mẫu. |
| **Predictive stability** | Dự báo có thay đổi mạnh khi dữ liệu thay đổi không? | Độ biến thiên dự báo, metric qua các lần chia. |
| **Performance stability** | Điểm đánh giá có dao động lớn không? | Trung bình, độ lệch chuẩn và khoảng tin cậy của metric. |
| **Semantic/domain stability** | Nhóm khái niệm được đại diện có nhất quán không? | Tần suất chọn theo nhóm hoặc họ đặc trưng. |

Một mô hình có thể có selection stability thấp nhưng predictive stability cao nếu nhiều biến tương quan có thể thay thế nhau. Ngược lại, tập biến ổn định chưa chắc tạo dự báo ổn định khi phân phối dữ liệu thay đổi.

## 3. Vì sao tập đặc trưng thay đổi giữa các mẫu?

Sự thay đổi có thể phản ánh nhiễu lấy mẫu, cấu trúc dữ liệu hoặc chính thuật toán chọn đặc trưng.

### 3.1. Cỡ mẫu nhỏ

Khi số quan sát ít, một vài dòng có thể ảnh hưởng mạnh đến tương quan, thống kê kiểm định hoặc hệ số mô hình. Một biến vượt ngưỡng ở mẫu này có thể rơi xuống dưới ngưỡng ở mẫu khác.

Nếu số đặc trưng \(p\) lớn hơn nhiều số mẫu \(n\), tình trạng này càng đáng chú ý. Trong bối cảnh \(p\gg n\), nhiều tập con có thể giải thích dữ liệu huấn luyện gần như tương đương; thuật toán chọn một tập cụ thể có thể phụ thuộc mạnh vào nhiễu.

### 3.2. Các đặc trưng tương quan hoặc thay thế nhau

Giả sử hai biến:

- Số phút xem video.
- Số phút hoạt động trên trang bài học.

cùng phản ánh thời gian học. Khi lấy mẫu lại, biến thứ nhất có thể nhỉnh hơn biến thứ hai trong một mẫu, rồi ngược lại ở mẫu khác. Thuật toán chọn một biến và bỏ biến kia dù thông tin tổng thể gần như không đổi.

Đây là lý do **tần suất của từng cột** có thể thấp dù **nhóm biến đại diện cho cùng một khái niệm** luôn được chọn. Nên kiểm tra ma trận tương quan, định nghĩa nghiệp vụ và tần suất theo nhóm.

### 3.3. Tín hiệu yếu và nhiễu cao

Nếu mối liên hệ giữa một biến với mục tiêu nhỏ so với nhiễu, thay đổi nhỏ của mẫu có thể làm thứ hạng biến đổi. Tập chọn có thể không ổn định ngay cả khi dữ liệu được lấy từ cùng một cơ chế.

Không nên tự động kết luận biến có tần suất thấp là vô ích. Có thể biến chỉ hữu ích trong một phân nhóm, tương tác hoặc chế độ hoạt động nhất định.

### 3.4. Phương pháp và siêu tham số lựa chọn

Các phương pháp khác nhau có hành vi khác nhau:

- Filter dựa trên thống kê từng biến có thể bỏ qua tương tác.
- Wrapper phụ thuộc mô hình, metric và cách tìm tập con.
- L1 có thể chọn một trong nhiều biến tương quan.
- Tree-based importance có thể phân bổ tầm quan trọng khác nhau giữa các biến thay thế nhau.
- Ngưỡng số đặc trưng hoặc alpha khác nhau có thể làm độ ổn định thay đổi.

Nếu chỉ giữ nguyên tập đã chọn rồi lấy mẫu lại, ta đo độ ổn định **có điều kiện trên tập đó**, không đo được toàn bộ độ bất định của quy trình lựa chọn.

### 3.5. Thay đổi phân phối theo thời gian hoặc nhóm

Một biến có thể hữu ích ở giai đoạn cũ nhưng không còn hữu ích sau khi quy trình, sản phẩm hoặc hành vi thay đổi. Khi đó, tập chọn khác nhau giữa các giai đoạn có thể là tín hiệu drift thật, không chỉ là nhiễu lấy mẫu.

Với dữ liệu có cấu trúc theo thời gian, khách hàng, học viên hoặc thiết bị, việc lấy mẫu ngẫu nhiên có thể che khuất khác biệt giữa các giai đoạn và nhóm. Cách tạo mẫu con phải phản ánh mục tiêu tổng quát hóa.

## 4. Thiết kế thí nghiệm đo độ ổn định

Độ ổn định chỉ có ý nghĩa khi các lần lựa chọn được tạo theo một thiết kế hợp lý. Trước khi chạy, hãy chốt:

1. Tập đặc trưng ứng viên và cách mã hóa.
2. Thuật toán lựa chọn và siêu tham số.
3. Đơn vị lấy mẫu: dòng, người dùng, nhóm, thời gian hay block.
4. Tỷ lệ hoặc kích thước mỗi mẫu con.
5. Số lần lặp \(B\), seed và cách xử lý trường hợp không chọn biến nào.
6. Chỉ số ổn định và ngưỡng diễn giải.
7. Quy trình đánh giá hiệu năng tách biệt với phép đo ổn định.

### 4.1. Subsampling không hoàn lại

Một cách thường dùng là lấy mẫu con không hoàn lại, chẳng hạn mỗi lần lấy 50% hoặc 80% số quan sát. Với mỗi mẫu con:

1. Lấy ngẫu nhiên một tập dòng hoặc nhóm.
2. Fit toàn bộ bước tiền xử lý cần học từ dữ liệu.
3. Chạy lại thuật toán chọn đặc trưng.
4. Lưu tập được chọn và các tham số liên quan.

Subsampling giúp tránh việc một số dòng xuất hiện lặp nhiều lần trong cùng mẫu con. Trong stability selection cổ điển, lấy các nửa mẫu không giao nhau hoặc quy trình subsampling theo quy định là một phần của phương pháp.

### 4.2. Bootstrap

Bootstrap lấy mẫu có hoàn lại, thường tạo mẫu cùng kích thước với dữ liệu gốc. Một số quan sát xuất hiện nhiều lần, một số không xuất hiện.

Bootstrap hữu ích để khảo sát độ nhạy với mẫu, nhưng phải ghi rõ:

- Lấy mẫu theo dòng hay theo nhóm.
- Có giữ cấu trúc thời gian hay không.
- Xử lý bản ghi lặp do lấy mẫu có hoàn lại thế nào.
- Có dùng trọng số tần suất hay fit trực tiếp các dòng bootstrap.

Nếu nhiều dòng thuộc cùng một học viên, bootstrap từng dòng có thể phá vỡ cấu trúc phụ thuộc. Khi cần tổng quát hóa sang học viên mới, nên lấy mẫu theo learner_id hoặc group phù hợp.

### 4.3. Repeated cross-validation

Repeated K-fold tạo nhiều lần chia train/validation. Có thể lưu tập biến được chọn trong từng fold để đánh giá mức nhất quán.

Tuy nhiên, các fold không độc lập hoàn toàn vì chúng có thể dùng chung phần lớn dữ liệu. Không nên diễn giải 50 fold như 50 mẫu độc lập từ quần thể. Cần mô tả cấu trúc lặp và xem đây là phép đo độ nhạy theo các lần chia.

### 4.4. Dữ liệu thời gian và dữ liệu nhóm

Không nên shuffle tùy tiện khi mục tiêu là dự báo tương lai. Có thể dùng:

- Các cửa sổ thời gian liên tiếp để xem tập chọn thay đổi theo giai đoạn.
- Rolling-origin splits, mỗi lần dùng quá khứ để chọn và kiểm tra ở giai đoạn sau.
- Group subsampling để đánh giá độ ổn định khi thay đổi tập người dùng/đơn vị.
- Block bootstrap cho chuỗi có phụ thuộc thời gian, với độ dài block phù hợp.

Mẫu hình thay đổi giữa các giai đoạn có thể cho thấy drift; không nên gộp mọi lần lấy mẫu thành một tần suất duy nhất nếu điều đó che khuất sự thay đổi theo thời gian.

## 5. Tần suất lựa chọn của từng đặc trưng

Sau \(B\) lần chạy, định nghĩa biến chỉ báo:

\[
Z_{bj}=
\begin{cases}
1,&\text{nếu }f_j\in S_b,\\
0,&\text{nếu }f_j\notin S_b.
\end{cases}
\]

**Tần suất lựa chọn (selection frequency)** của đặc trưng \(f_j\) là:

\[
\boxed{\hat\pi_j=\frac{1}{B}\sum_{b=1}^{B}Z_{bj}}.
\]

Giá trị nằm trong \([0,1]\):

- Gần 1: đặc trưng được chọn trong hầu hết lần lặp.
- Gần 0: hiếm khi được chọn.
- Ở giữa: việc chọn biến nhạy với mẫu hoặc cấu hình.

### 5.1. Ví dụ tính tần suất

Giả sử có 5 lần lựa chọn trên tập ứng viên \(\{A,B,C,D,E\}\):

| Lần | Tập được chọn |
| ---: | --- |
| 1 | A, B, D |
| 2 | A, B, C |
| 3 | A, C, D |
| 4 | A, B, D |
| 5 | A, B, E |

Tần suất:

| Đặc trưng | Số lần được chọn | Tần suất |
| --- | ---: | ---: |
| A | 5 | 1,00 |
| B | 4 | 0,80 |
| C | 2 | 0,40 |
| D | 3 | 0,60 |
| E | 1 | 0,20 |

A là biến ổn định nhất trong thí nghiệm này. B và D có tần suất tương đối cao; C và E thay đổi nhiều hơn. Tuy nhiên, **tần suất không phải p-value, xác suất biến có tác động nhân quả hay xác suất giả thuyết khoa học đúng**. Nó mô tả hành vi của quy trình chọn dưới thiết kế lấy mẫu đã dùng.

### 5.2. Chọn ngưỡng tần suất

Có thể đặt ngưỡng \(\tau\), ví dụ 0,8, để tạo tập ổn định:

\[
S_{\tau}=\{f_j:\hat\pi_j\ge\tau\}.
\]

Ngưỡng 0,8 chỉ là ví dụ. Ngưỡng cần được chọn theo:

- Mục tiêu: tập nhỏ dễ triển khai hay tập rộng giữ tín hiệu dự báo?
- Chi phí của bỏ sót và đưa nhầm đặc trưng.
- Số lần lặp và mức độ biến động của tần suất.
- Cấu trúc tương quan và khả năng thay thế giữa biến.
- Hiệu năng ngoài mẫu của tập sau khi áp ngưỡng.

Nên báo cả **đường cong tần suất** hoặc bảng nhiều ngưỡng, thay vì chỉ công bố một ngưỡng được chọn sau khi xem kết quả. Nếu có 20 lần lặp, tần suất 0,8 chỉ tương ứng 16 lần; nếu có 500 lần, 0,8 tương ứng 400 lần. Độ phân giải và bất định của tần suất phụ thuộc \(B\).

### 5.3. Tần suất cao không đồng nghĩa hệ số lớn

Một biến có thể được chọn thường xuyên nhưng hệ số rất nhỏ; biến khác có hệ số lớn khi được chọn nhưng chỉ xuất hiện trong một số mẫu. Hai thống kê trả lời câu hỏi khác nhau:

- Tần suất: quy trình có chọn biến không?
- Hệ số: trong mô hình đã fit, mức liên hệ có điều kiện theo các biến khác được ước lượng ra sao?

Nếu quan tâm dấu và độ lớn, cần lưu hệ số ở mỗi lần lặp, kể cả lần không được chọn (theo quy ước ghi nhận rõ ràng). Không nên gán hệ số 0 cho biến vắng mặt rồi tính trung bình mà không nói rõ, vì đó là thống kê kết hợp cả xác suất được chọn và hệ số có điều kiện.

## 6. Đo độ giống nhau giữa các tập đặc trưng

Tần suất từng biến cho biết mức ổn định riêng lẻ; các chỉ số so sánh tập cho biết mức giống nhau giữa hai hoặc nhiều lần lựa chọn.

### 6.1. Jaccard similarity

Với hai tập \(S_a,S_b\):

\[
J(S_a,S_b)=
\frac{|S_a\cap S_b|}{|S_a\cup S_b|}.
\]

- \(J=1\): hai tập giống hệt nhau.
- \(J=0\): không có phần tử chung (nếu hợp không rỗng).
- Giá trị ở giữa: mức giao nhau tương đối so với hợp.

Trong ví dụ ở mục 5:

- \(S_1=\{A,B,D\}\)
- \(S_2=\{A,B,C\}\)

Giao là \(\{A,B\}\), hợp là \(\{A,B,C,D\}\), nên:

\[
J(S_1,S_2)=\frac24=0{,}5.
\]

Có thể tính Jaccard cho mọi cặp lần lặp rồi báo trung bình, trung vị và phân bố. Nếu có tập rỗng, cần quy định rõ cách xử lý trường hợp hợp rỗng; không nên để phần mềm tự trả một giá trị mà không giải thích.

**Giới hạn:** Jaccard không hiệu chỉnh mức giao nhau kỳ vọng do chọn ngẫu nhiên. Nếu mỗi tập chọn rất nhiều biến, hai tập có thể giao nhau khá lớn chỉ vì tập lớn.

### 6.2. Kuncheva index cho tập có cùng kích thước

Khi mỗi lần chọn đúng \(k\) đặc trưng từ cùng \(p\) ứng viên, chỉ số Kuncheva hiệu chỉnh giao nhau kỳ vọng do ngẫu nhiên:

\[
\boxed{
K(S_a,S_b)=
\frac{|S_a\cap S_b|-\frac{k^2}{p}}
{k-\frac{k^2}{p}}
}.
\]

Với điều kiện \(0<k<p\):

- \(K=1\) khi hai tập trùng nhau.
- \(K\) gần 0 thể hiện mức giao nhau gần kỳ vọng của chọn ngẫu nhiên với kích thước cố định.
- \(K\) có thể âm khi mức giao thấp hơn kỳ vọng ngẫu nhiên.

Ví dụ \(p=10,k=4\), hai tập có 2 biến chung:

\[
K=\frac{2-4^2/10}{4-4^2/10}
=\frac{0{,}4}{2{,}4}
\approx0{,}167.
\]

Không dùng công thức này một cách máy móc khi kích thước tập thay đổi giữa các lần. Cần chọn thước đo phù hợp với thiết kế và báo rõ \(p,k\).

### 6.3. Nogueira stability

Một thước đo tổng quát hơn xem biến được chọn như biến nhị phân qua \(B\) lần lặp. Gọi \(\bar Z_j\) là tần suất chọn biến \(j\), \(s_j^2\) là phương sai mẫu của \(Z_{1j},\ldots,Z_{Bj}\), và \(\bar k\) là số đặc trưng trung bình được chọn mỗi lần:

\[
\bar k=\frac1B\sum_{b=1}^{B}|S_b|.
\]

Một dạng ước lượng Nogueira thường dùng là:

\[
\boxed{
\hat\Phi=
1-
\frac{\frac1p\sum_{j=1}^{p}s_j^2}
{\left(\frac{\bar k}{p}\right)
\left(1-\frac{\bar k}{p}\right)}
}.
\]

Chỉ số này so sánh biến thiên lựa chọn quan sát được với mức biến thiên tham chiếu của việc chọn đặc trưng có cùng tỷ lệ trung bình. Nó hỗ trợ so sánh thiết kế có số đặc trưng được chọn thay đổi, nhưng cần báo cách tính, số lần lặp và quy ước cho trường hợp \(\bar k=0\) hoặc \(\bar k=p\), khi mẫu số bằng 0.

Giá trị có thể thấp hoặc âm khi độ biến thiên lựa chọn lớn so với mức tham chiếu; không nên cắt về 0 mà không nêu quy ước. Khi cần báo cáo chính thức, phải dùng triển khai đã được kiểm chứng và giữ cùng định nghĩa giữa các mô hình.

### 6.4. Chọn thước đo nào?

| Tình huống | Thước đo gợi ý | Điều cần báo kèm |
| --- | --- | --- |
| Muốn biết từng biến xuất hiện bao nhiêu lần | Selection frequency | \(B\), cách lấy mẫu và thuật toán. |
| So hai tập có kích thước khác nhau | Jaccard | Kích thước từng tập, phân bố cặp. |
| So các tập luôn có đúng \(k\) biến | Kuncheva | \(p,k\), điều kiện \(0<k<p\). |
| Kích thước tập chọn thay đổi giữa các lần | Nogueira hoặc thước đo đã hiệu chỉnh tương ứng | Công thức, xử lý biên và thiết kế lấy mẫu. |
| Các biến tương quan theo nhóm | Tần suất theo nhóm và chỉ số ở cấp nhóm | Quy tắc xác định nhóm trước khi phân tích. |

Không có một chỉ số duy nhất mô tả mọi khía cạnh của độ ổn định. Báo tần suất theo biến cùng một thước đo tập thường giúp người đọc hiểu kết quả hơn một con số tổng hợp.

## 7. Stability selection

**Stability selection** là một khuôn khổ lựa chọn đặc trưng kết hợp subsampling với một thuật toán chọn cơ sở, sau đó giữ những đặc trưng được chọn đủ thường xuyên.

Một quy trình điển hình:

1. Tạo nhiều mẫu con, thường là các nửa mẫu từ dữ liệu.
2. Chạy thuật toán cơ sở, ví dụ Lasso, trên từng mẫu con.
3. Tính tần suất lựa chọn cho mỗi đặc trưng.
4. Chọn các đặc trưng có tần suất vượt ngưỡng \(\pi_{\mathrm{thr}}\), thường lớn hơn 0,5 trong thiết kế cổ điển.

Khuôn khổ này có thể giúp kiểm soát số biến nhiễu được chọn trong một số điều kiện lý thuyết. Một cận xác suất sai số lựa chọn dương tính giả (PFER) thường được trích dẫn dưới các giả định cụ thể:

\[
\mathbb E[V]\le
\frac{q^2}{(2\pi_{\mathrm{thr}}-1)p},
\qquad \pi_{\mathrm{thr}}>0{,}5,
\]

trong đó \(V\) là số biến nhiễu được chọn, \(p\) là số ứng viên và \(q\) là số đặc trưng trung bình mà phương pháp cơ sở chọn trên mỗi mẫu con.

**Đây không phải bảo đảm vô điều kiện.** Cận dựa trên các giả định về cơ chế lựa chọn và tính trao đổi của các biến nhiễu; khi dữ liệu có cấu trúc phụ thuộc, nhóm tương quan mạnh, nhiều bước tiền xử lý hoặc thiết kế subsampling khác, phải kiểm tra xem giả định có phù hợp không. Không dùng công thức để tuyên bố đã kiểm soát false positives nếu không chứng minh được điều kiện áp dụng.

### 7.1. Phân biệt stability selection với chọn tần suất tùy ý

Lặp lại một bộ chọn đặc trưng 100 lần rồi đặt ngưỡng 0,8 là một **phân tích độ ổn định bằng tần suất**. Nó không tự động trở thành stability selection theo nghĩa phương pháp có cận lý thuyết.

Muốn gọi đúng stability selection, cần mô tả:

- Cách subsampling.
- Thuật toán chọn cơ sở.
- Quy tắc chọn số biến hoặc tham số điều khiển \(q\).
- Ngưỡng \(\pi_{\mathrm{thr}}\).
- Các giả định và cận sai số được viện dẫn.

### 7.2. Lựa chọn cơ sở ảnh hưởng kết quả

Stability selection không sửa được một bộ chọn cơ sở sai mục tiêu. Nếu thuật toán cơ sở chỉ xét hiệu ứng đơn biến, nó có thể bỏ sót hai biến chỉ hữu ích khi tương tác. Nếu Lasso chọn ngẫu nhiên giữa hai biến gần trùng nhau, tần suất riêng của từng biến có thể giảm dù nhóm vẫn hữu ích.

Do đó, nên kiểm tra hiệu năng, loại biến đầu vào, tương quan và độ ổn định ở cấp nhóm trước khi diễn giải kết quả.

## 8. Đặc trưng tương quan: ổn định ở cấp nhóm

Khi các biến tương quan cao, lựa chọn từng cột có thể không ổn định nhưng tập thông tin đại diện vẫn ổn định.

### 8.1. Ví dụ hai biến thay thế nhau

Giả sử:

- \(f_1\): số phút xem video.
- \(f_2\): số phút mở trang nội dung.

Hai biến có tương quan cao và cùng phản ánh mức độ học tập. Trong 10 lần subsampling:

| Kết quả | Số lần |
| --- | ---: |
| Chọn \(f_1\) nhưng không chọn \(f_2\) | 5 |
| Chọn \(f_2\) nhưng không chọn \(f_1\) | 4 |
| Chọn cả hai | 1 |

Tần suất từng biến lần lượt là 0,6 và 0,5; không biến nào vượt ngưỡng 0,8. Nhưng nhóm \(\{f_1,f_2\}\) có ít nhất một biến được chọn trong cả 10 lần. Nếu mục tiêu là đại diện cho khái niệm “thời gian học”, **tần suất ở cấp nhóm** có thể hữu ích hơn tần suất riêng lẻ.

### 8.2. Định nghĩa nhóm trước khi xem kết quả

Có thể tạo nhóm theo:

- Kiến thức nghiệp vụ (ví dụ các chỉ số cùng đo mức tương tác).
- Nguồn dữ liệu hoặc quy trình tạo ra biến.
- Nhóm one-hot của cùng một biến phân loại.
- Cụm tương quan được xác định trên train.
- Họ đặc trưng như số lượng, tần suất, độ trễ và lịch sử.

Nếu nhóm được tạo từ ma trận tương quan, cần xác định ngưỡng và thuật toán gom cụm trước hoặc bên trong quy trình train phù hợp. Không nên xem toàn bộ dữ liệu test để tạo nhóm rồi báo kết quả như đánh giá độc lập.

### 8.3. Tần suất nhóm

Với nhóm \(G_r\), có thể định nghĩa:

\[
\hat\pi_{G_r}
=\frac1B\sum_{b=1}^{B}
\mathbf 1(S_b\cap G_r\ne\varnothing).
\]

Đại lượng này đo tỷ lệ lần lặp mà **ít nhất một biến trong nhóm** được chọn. Có thể bổ sung:

- Số biến trung bình trong nhóm được chọn mỗi lần.
- Tần suất từng biến trong nhóm.
- Tần suất chọn toàn bộ nhóm.
- Hiệu năng khi chỉ dùng đại diện nhóm hoặc tổng hợp nhóm.

Không nên coi “ít nhất một biến được chọn” là bằng chứng mọi biến trong nhóm đều hữu ích. Đây là chỉ số cấp nhóm.

### 8.4. Nhóm có thể không ổn định theo chính cách phân cụm

Nếu các nhóm tương quan được xác định lại ở mỗi mẫu, thành viên nhóm có thể thay đổi. Khi đó, phải tách hai vấn đề:

1. Cấu trúc nhóm có ổn định giữa các mẫu không?
2. Lựa chọn nhóm/đặc trưng trong mỗi nhóm có ổn định không?

Có thể cố định nhóm dựa trên kiến thức miền hoặc ước lượng nhóm trong train rồi đánh giá trên dữ liệu phù hợp. Cách làm phải khớp mục tiêu sử dụng.

## 9. Độ ổn định và hiệu năng dự báo

Không nên tối ưu độ ổn định một cách tách rời khỏi hiệu năng. Có bốn tình huống thường gặp:

| Độ ổn định | Hiệu năng ngoài mẫu | Cách diễn giải |
| --- | --- | --- |
| Cao | Cao | Ứng viên thuận lợi: tập biến nhất quán và dự báo tốt trong thiết kế đánh giá. |
| Cao | Thấp | Tập biến nhất quán nhưng có thể thiếu tín hiệu, sai mục tiêu hoặc dữ liệu/đặc trưng yếu. |
| Thấp | Cao | Các biến thay thế nhau hoặc mô hình dự báo tốt dù tập chọn không nhất quán; xem xét ổn định ở cấp nhóm và dự báo. |
| Thấp | Thấp | Quy trình nhạy với mẫu và chưa dự báo tốt; cần xem lại dữ liệu, phương pháp và mục tiêu. |

### 9.1. Vì sao không chọn mô hình chỉ theo stability?

Một thuật toán có thể luôn chọn cùng một biến do thiên lệch cấu trúc, nhưng biến đó không giúp dự báo trên dữ liệu mới. Ngược lại, hai biến tương quan có thể thay phiên nhau được chọn, khiến tần suất từng cột thấp trong khi dự báo ổn định.

Độ ổn định nên là **một tiêu chí trong lựa chọn mô hình**. Có thể cân nhắc một tập có hiệu năng gần tối ưu nhưng ít biến hơn và ổn định hơn nếu chi phí vận hành, giải thích hoặc thu thập dữ liệu quan trọng.

### 9.2. Pareto giữa hiệu năng, số biến và ổn định

Một cách báo cáo là lập bảng:

| Ứng viên | Số biến trung bình | Stability | CV AUC | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Filter top-k | 20 | Chờ đo | Chờ đo | Baseline đơn giản. |
| L1 | 8 | Chờ đo | Chờ đo | Tập thưa, có thể thay thế biến tương quan. |
| Stability threshold | 6 | Chờ đo | Chờ đo | Chọn theo tần suất. |

Các ô “Chờ đo” phải được điền từ thí nghiệm thực. Một ứng viên bị trội nếu có hiệu năng không tốt hơn, số biến không ít hơn và độ ổn định không cao hơn ứng viên khác (theo các tiêu chí cần tối ưu). Các ứng viên không bị trội tạo thành **Pareto frontier**; quyết định cuối phụ thuộc chi phí và mục tiêu nghiệp vụ.

### 9.3. So sánh độ ổn định với độ quan trọng

Feature importance của một mô hình thường mô tả mức đóng góp theo định nghĩa của phương pháp, chẳng hạn hệ số, impurity reduction, permutation importance hoặc SHAP. Selection frequency mô tả xác suất thực nghiệm một bộ chọn đưa biến vào tập qua các lần lặp.

Hai biến có thể:

- Được chọn thường xuyên nhưng importance thấp.
- Ít được chọn nhưng importance cao trong các mẫu mà chúng xuất hiện.
- Thay thế nhau nên importance bị phân bổ không ổn định.

Vì vậy, không dùng selection frequency như một dạng feature importance duy nhất. Nên báo riêng từng khái niệm và nêu cách tính.

## 10. Quy trình Python: đo selection frequency bằng subsampling

Ví dụ dưới đây minh họa bài toán phân loại nhị phân với các đặc trưng số. Ta dùng Logistic Regression L1 làm bộ chọn cơ sở và lấy 80% quan sát train không hoàn lại ở mỗi lần lặp.

**Giả định của ví dụ:**

- X_train là DataFrame chỉ gồm biến số, có tên cột ổn định.
- y_train là nhãn nhị phân.
- Tập test đã được tách trước và không được dùng trong bước tính tần suất.
- Siêu tham số của bộ chọn và ngưỡng tần suất đã được định trước cho minh họa.

~~~python
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


rng = np.random.default_rng(2026)
n_subsamples = 200
sample_fraction = 0.8
feature_names = X_train.columns.to_numpy()

selection_matrix = np.zeros(
    (n_subsamples, len(feature_names)),
    dtype=np.uint8,
)

for b in range(n_subsamples):
    sample_size = int(np.ceil(sample_fraction * len(X_train)))
    row_indices = rng.choice(
        len(X_train),
        size=sample_size,
        replace=False,
    )

    X_sub = X_train.iloc[row_indices]
    y_sub = y_train.iloc[row_indices]

    selector_model = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("model", LogisticRegression(
            penalty="l1",
            solver="liblinear",
            C=0.1,
            max_iter=5000,
            random_state=42,
        )),
    ])

    selector_model.fit(X_sub, y_sub)
    coefficients = selector_model.named_steps["model"].coef_.ravel()
    selected_indices = np.flatnonzero(np.abs(coefficients) > 1e-8)
    selection_matrix[b, selected_indices] = 1

selection_frequency = selection_matrix.mean(axis=0)
frequency_table = (
    pd.DataFrame({
        "feature": feature_names,
        "selection_frequency": selection_frequency,
        "selected_count": selection_matrix.sum(axis=0),
    })
    .sort_values("selection_frequency", ascending=False)
    .reset_index(drop=True)
)

threshold = 0.8
stable_features = frequency_table.loc[
    frequency_table["selection_frequency"] >= threshold,
    "feature",
].tolist()

print(frequency_table)
print("Stable features:", stable_features)
~~~

### 10.1. Đọc kết quả

- selection_matrix[b, j] = 1 nếu lần lặp b chọn đặc trưng j.
- Trung bình theo hàng lặp tạo selection frequency.
- selected_count là số lần biến được chọn trong tổng 200 lần.
- Ngưỡng 0,8 là quyết định minh họa; không phải ngưỡng phổ quát.

Trong ví dụ Logistic Regression nhị phân, hệ số có một hàng. Nếu dùng phân loại đa lớp, coef_ có nhiều hàng; cần định nghĩa trước quy tắc một biến được coi là chọn khi có ít nhất một hệ số lớp vượt ngưỡng, hoặc dùng norm qua các lớp.

Mẫu con được lấy không hoàn lại từ train. Nếu dữ liệu có nhiều dòng theo cùng một người, cần thay bằng lấy mẫu theo nhóm. Nếu là chuỗi thời gian, cần dùng các cửa sổ hoặc block phù hợp thay vì shuffle ngẫu nhiên.

### 10.2. Đánh giá mô hình trên tập test riêng

Sau khi chốt quy tắc lựa chọn và ngưỡng chỉ dựa trên train, có thể fit mô hình cuối cùng trên các biến ổn định rồi đánh giá test:

~~~python
from sklearn.metrics import roc_auc_score, accuracy_score

if not stable_features:
    raise ValueError(
        "Không có đặc trưng vượt ngưỡng; cần xem lại ngưỡng hoặc bộ chọn."
    )

final_model = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("model", LogisticRegression(
        penalty="l2",
        C=1.0,
        max_iter=5000,
        random_state=42,
    )),
])

final_model.fit(X_train[stable_features], y_train)
test_probability = final_model.predict_proba(
    X_test[stable_features]
)[:, 1]
test_prediction = (test_probability >= 0.5).astype(int)

print("Test AUC:", roc_auc_score(y_test, test_probability))
print("Test accuracy:", accuracy_score(y_test, test_prediction))
~~~

Đây là một quy trình minh họa đơn giản. Nếu ngưỡng, C hoặc phương pháp lựa chọn được tuning theo dữ liệu, cần lồng toàn bộ bước đó vào inner CV và giữ outer test độc lập. Không chọn threshold sau khi xem test rồi báo điểm test như kết quả xác nhận.

### 10.3. Giới hạn của đoạn mã

- Chỉ áp dụng trực tiếp cho biến số; biến phân loại cần encoding nằm trong pipeline.
- Ví dụ giả định nhãn nhị phân và không xử lý phân tầng nhóm/thời gian.
- C cố định ở 0,1; thay đổi C có thể làm tập được chọn thay đổi.
- L1 có thể chọn một biến trong nhóm tương quan; nên bổ sung phân tích cấp nhóm.
- 200 lần lặp là lựa chọn minh họa, không bảo đảm sai số tần suất đủ nhỏ.
- Mã chưa được thực thi trong bài học; cần kiểm tra phiên bản scikit-learn và cấu trúc dữ liệu trước khi dùng.

### 10.4. Tính Jaccard, Kuncheva và Nogueira từ ma trận lựa chọn

Ma trận nhị phân đã tạo ở ví dụ trên cũng có thể dùng để tính các thước đo tập:

~~~python
from itertools import combinations
import numpy as np


def jaccard_similarity(mask_a, mask_b):
    union_size = np.logical_or(mask_a, mask_b).sum()
    if union_size == 0:
        return np.nan  # Quy ước rõ cho trường hợp cả hai tập rỗng.
    intersection_size = np.logical_and(mask_a, mask_b).sum()
    return intersection_size / union_size


def kuncheva_index(mask_a, mask_b, n_candidates):
    k_a = int(mask_a.sum())
    k_b = int(mask_b.sum())
    if k_a != k_b:
        raise ValueError("Kuncheva cần hai tập có cùng kích thước")
    k = k_a
    if k == 0 or k == n_candidates:
        return np.nan
    overlap = np.logical_and(mask_a, mask_b).sum()
    return (overlap - k**2 / n_candidates) / (
        k - k**2 / n_candidates
    )


def nogueira_stability(selection):
    # selection: ma trận B x p chỉ gồm 0/1, B >= 2.
    n_runs, n_candidates = selection.shape
    if n_runs < 2:
        raise ValueError("Cần ít nhất hai lần lựa chọn")
    mean_k = selection.sum(axis=1).mean()
    denominator = (mean_k / n_candidates) * (
        1 - mean_k / n_candidates
    )
    if denominator == 0:
        return np.nan
    feature_variances = selection.var(axis=0, ddof=1)
    return 1 - feature_variances.mean() / denominator


jaccard_values = [
    jaccard_similarity(selection_matrix[a], selection_matrix[b])
    for a, b in combinations(range(len(selection_matrix)), 2)
]

print("Mean pairwise Jaccard:", np.nanmean(jaccard_values))
print("Nogueira stability:", nogueira_stability(selection_matrix))
~~~

Kuncheva chỉ tính được cho các cặp có cùng số đặc trưng; nếu bộ chọn thay đổi số lượng biến, không ép các tập về cùng kích thước chỉ để dùng chỉ số này. Jaccard trung bình cần nêu cách bỏ qua hoặc xử lý cặp rỗng. Nogueira cần ít nhất hai lần lặp và không xác định ở hai trường hợp biên chọn trung bình 0 hoặc toàn bộ \(p\) biến.

## 11. Lồng lựa chọn đặc trưng vào đánh giá mô hình

Một lỗi thường gặp là chọn đặc trưng trên toàn bộ dữ liệu, sau đó mới chia train/test để đánh giá mô hình. Khi đó, thông tin từ test đã ảnh hưởng đến tập biến, dù nhãn test có thể chưa được đưa vào mô hình cuối.

### 11.1. Quy trình sai và đúng

**Quy trình sai:**

1. Dùng toàn bộ dữ liệu để xếp hạng/chọn biến.
2. Chia train/test.
3. Fit mô hình trên các biến đã chọn.
4. Báo điểm test như đánh giá độc lập.

Bước 1 đã sử dụng thông tin từ các quan sát sau này được gọi là test. Điểm test có thể lạc quan.

**Quy trình đúng:**

1. Tách outer test trước.
2. Chỉ trên outer train, tạo các mẫu con và tính tần suất chọn.
3. Chọn tập biến theo ngưỡng hoặc quy tắc đã định.
4. Fit mô hình cuối trên outer train với tập biến đã chốt.
5. Đánh giá outer test đúng một lần.

Nếu cần tuning phương pháp chọn, ngưỡng, số biến hoặc siêu tham số mô hình, các bước đó phải nằm trong **inner cross-validation** của outer train.

### 11.2. Nested cross-validation

Nested CV có hai vòng:

- **Inner loop:** lựa chọn đặc trưng, ngưỡng tần suất và siêu tham số.
- **Outer loop:** đánh giá quy trình lựa chọn đã hoàn tất trên fold chưa dùng để quyết định inner loop.

Mỗi outer fold có thể tạo ra một tập đặc trưng khác. Điều đó không phải lỗi: chính sự khác biệt giữa outer folds là một phần thông tin về độ ổn định.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Toàn bộ dữ liệu"] --> B["Chia outer train / outer test"]
    B --> C["Inner CV trên outer train"]
    C --> D["Mỗi inner fold: fit tiền xử lý và chọn đặc trưng"]
    D --> E["Tính tần suất / chọn ngưỡng / tuning"]
    E --> F["Chốt quy trình trên outer train"]
    F --> G["Fit lại trên outer train"]
    G --> H["Đánh giá outer test"]
    H --> I["Lưu metric và tập được chọn"]
    I --> J["Tổng hợp hiệu năng và stability qua outer folds"]
~~~

Nếu outer CV được dùng để báo cáo hiệu năng, không nên tiếp tục điều chỉnh phương pháp dựa trên kết quả outer rồi vẫn gọi cùng kết quả là đánh giá độc lập. Sau khi thay đổi quy trình theo outer results, cần một đánh giá mới hoặc nêu rõ kết quả chỉ mang tính phát triển.

### 11.3. Fit tiền xử lý ở đâu?

Mọi bước học thống kê từ dữ liệu đều cần được fit bên trong fold:

- Imputation.
- Scaling hoặc normalization.
- Encoding có học từ dữ liệu (ví dụ target encoding).
- Lọc theo phương sai hoặc tương quan.
- Tính feature importance để chọn biến.
- Chọn ngưỡng tần suất nếu ngưỡng được tuning.

Một phép biến đổi xác định hoàn toàn theo quy tắc cố định có thể không cần fit, nhưng vẫn cần kiểm tra nó không dùng thông tin tương lai hoặc nhãn. Đặt pipeline trong CV giúp giảm nguy cơ quên bước tiền xử lý.

### 11.4. Mục tiêu tổng quát hóa quyết định cách chia

| Mục tiêu sử dụng | Cách đánh giá nên cân nhắc |
| --- | --- |
| Dự báo cho quan sát mới trong cùng giai đoạn và cùng quần thể | Stratified/random split nếu độc lập phù hợp. |
| Dự báo cho thực thể chưa từng thấy | Group split theo entity. |
| Dự báo ở giai đoạn tương lai | Time split hoặc rolling-origin. |
| Dự báo cho thực thể mới trong tương lai | Kết hợp group và time theo tình huống triển khai. |
| Dữ liệu nhiều dòng theo cụm | Resampling ở cấp cụm hoặc mô hình hóa phụ thuộc. |

Độ ổn định từ random subsampling không tự nói lên độ ổn định trong tương lai nếu dữ liệu có drift. Có thể báo riêng độ ổn định trong cùng giai đoạn và độ thay đổi giữa các giai đoạn.

## 12. Số lần lặp, độ bất định và khả năng tái lập

Số lần lặp \(B\) ảnh hưởng độ phân giải của tần suất: mỗi lần thêm một lựa chọn làm tần suất thay đổi \(1/B\).

### 12.1. Chọn số lần lặp

Không có số \(B\) tối ưu chung. Một quy trình thực hành:

1. Chạy thử số lần nhỏ để kiểm tra pipeline, thời gian và lỗi.
2. Tăng dần \(B\) và theo dõi thứ hạng/tần suất có ổn định thêm không.
3. Kiểm tra các biến quanh ngưỡng: tần suất có dao động đáng kể khi thêm lần lặp không?
4. Dùng cùng \(B\), sample fraction và seed policy khi so các phương pháp.
5. Lưu toàn bộ ma trận lựa chọn để có thể tính lại metric mà không cần fit lại.

Nếu các lần lặp có phụ thuộc do dùng các mẫu chồng lấn, không xem chúng là các phép thử Bernoulli độc lập để tính khoảng tin cậy nhị thức đơn giản. Có thể đánh giá độ nhạy bằng nhiều seed, nhiều thiết kế resampling hoặc bootstrap ở cấp phù hợp; cần nêu rõ nguồn bất định.

### 12.2. Tần suất gần ngưỡng

Giả sử ngưỡng là 0,8:

- Biến có tần suất 0,95 thường được chọn trong hầu hết lần lặp.
- Biến có tần suất 0,81 chỉ vừa vượt ngưỡng.
- Biến có tần suất 0,79 chỉ vừa nằm dưới ngưỡng.

Không nên diễn giải 0,81 và 0,79 như hai trạng thái bản chất khác nhau. Hãy báo giá trị liên tục, số lần được chọn và phân tích độ nhạy khi thay ngưỡng.

### 12.3. Kiểm tra độ ổn định theo seed và cấu hình

Một kết quả chỉ ổn định với một seed có thể chưa đủ. Nên lưu:

- Seed của phép chia dữ liệu và resampling.
- Tỷ lệ mẫu con, số lần lặp và phương pháp lấy mẫu.
- Phiên bản thư viện, thuật toán và siêu tham số.
- Danh sách đặc trưng đầu vào và thứ tự cột.
- Quy tắc mã hóa, imputation, scaling và chọn biến.
- Ngưỡng tần suất và cách xử lý tập rỗng.

Khi thay đổi thuật toán hoặc siêu tham số, đó là một thí nghiệm khác; không gộp chung tần suất nếu không có lý do.

### 12.4. Cỡ mẫu và tần suất chọn

Tần suất chọn có thể tăng khi mẫu con lớn hơn vì bộ chọn ước lượng ổn định hơn; cũng có thể giảm nếu thêm dữ liệu làm lộ ra biến thay thế hoặc nhiễu. Vì vậy, khi so sánh các nghiên cứu hoặc thời kỳ, phải ghi sample fraction và cỡ mẫu tuyệt đối.

Có thể lập đường cong ổn định theo cỡ mẫu: lặp lại quy trình với nhiều mức \(m/n\), rồi vẽ selection frequency hoặc thước đo tổng hợp theo kích thước mẫu. Điều này giúp biết dữ liệu hiện có đã đủ để tập chọn ổn định hay chưa.

## 13. Báo cáo kết quả độ ổn định

Một báo cáo có thể tái lập nên bao gồm:

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Tập ứng viên | Số biến \(p\), nguồn, định nghĩa và cách xử lý biến phân loại. |
| Đơn vị lấy mẫu | Dòng, thực thể, nhóm hay block thời gian. |
| Resampling | Bootstrap/subsampling/CV, tỷ lệ mẫu, số lần \(B\), seed. |
| Bộ chọn | Filter/wrapper/embedded, thuật toán và siêu tham số. |
| Tiền xử lý | Imputation, encoding, scaling và vị trí fit trong fold. |
| Tần suất | Bảng hoặc biểu đồ selection frequency theo biến và theo nhóm. |
| Stability metric | Tên, công thức, giả định, cách xử lý tập rỗng và kích thước tập. |
| Hiệu năng | Metric CV/outer test, độ bất định và split phù hợp. |
| Giới hạn | Tương quan, drift, cỡ mẫu, biến thay thế và khả năng ngoại suy. |

### 13.1. Mẫu bảng tần suất

| Đặc trưng | Nhóm | Số lần chọn | Tần suất | Hệ số trung vị khi được chọn | Diễn giải |
| --- | --- | ---: | ---: | ---: | --- |
| study_hours | Mức độ học | Chờ đo | Chờ đo | Chờ đo | Cần xác minh với dữ liệu thực. |
| practice_count | Mức độ học | Chờ đo | Chờ đo | Chờ đo | Có thể tương quan với study_hours. |
| login_count | Hoạt động | Chờ đo | Chờ đo | Chờ đo | Xem thêm hành động có ý nghĩa. |

Không đưa số giả định vào báo cáo thực nghiệm. Nếu có nhiều biến tương quan, có thể thêm cột tần suất nhóm hoặc mã nhóm.

### 13.2. Biểu đồ nên dùng

- Bar chart tần suất lựa chọn theo biến, sắp xếp giảm dần.
- Heatmap ma trận lựa chọn \(B\times p\), hữu ích để nhìn nhóm biến thay phiên nhau.
- Box/violin plot hệ số qua mẫu, nếu câu hỏi có liên quan đến độ lớn và dấu.
- Đường stability metric theo cỡ mẫu hoặc sample fraction.
- Biểu đồ performance–stability để thấy đánh đổi giữa hiệu năng và tính nhất quán.

Với hàng trăm hoặc hàng nghìn đặc trưng, có thể chỉ hiển thị top biến nhưng phải lưu toàn bộ bảng và nói rõ tiêu chí xếp hạng.

## 14. Độ ổn định theo từng họ phương pháp chọn đặc trưng

Không phải mọi bộ chọn đều có cùng cơ chế. Độ ổn định cần được diễn giải trong bối cảnh phương pháp đã dùng.

### 14.1. Filter methods

Filter xếp hạng hoặc lọc biến bằng thống kê trước khi fit mô hình cuối, ví dụ:

- Tương quan với mục tiêu.
- ANOVA F-test cho một số bài toán phân loại.
- Chi-square cho dữ liệu không âm phù hợp điều kiện kiểm định.
- Mutual information.
- Variance threshold.

Trong mỗi mẫu con, tính lại score và lấy top-k hoặc giữ biến vượt ngưỡng. Sau đó tính tần suất biến lọt vào tập.

**Ưu điểm:** nhanh, dễ giải thích và có thể phù hợp với số chiều lớn. **Hạn chế:** filter đơn biến có thể bỏ sót biến chỉ hữu ích qua tương tác; thứ hạng nhạy với mẫu và cách mã hóa. Khi so độ ổn định, phải giữ cùng k hoặc ghi lại kích thước tập nếu k thay đổi.

### 14.2. Wrapper methods

Wrapper đánh giá tập đặc trưng thông qua hiệu năng của một mô hình, ví dụ:

- Recursive Feature Elimination (RFE).
- Sequential Forward/Backward Selection.
- Tìm kiếm tập con theo heuristic.

Mỗi lần lấy mẫu lại, wrapper có thể chọn tập khác do cả mẫu và quá trình tối ưu thay đổi. Wrapper thường tốn tính toán vì phải fit mô hình nhiều lần.

Nếu wrapper dùng validation score để chọn tập, phép chia validation phải nằm bên trong mỗi mẫu con hoặc fold. Không dùng cùng tập test cuối để chọn tập rồi đánh giá lại.

### 14.3. Embedded methods

Embedded chọn đặc trưng trong quá trình fit mô hình:

- Lasso/Elastic Net có thể đưa hệ số về 0.
- Cây quyết định và ensemble có thể dùng importance để xếp hạng.
- Một số mô hình tuyến tính hoặc boosting có cơ chế lựa chọn tích hợp.

Khi lặp lại trên nhiều mẫu, lưu tập được chọn theo đúng tiêu chí đã định. Với mô hình cây, importance có thể bị chia sẻ giữa biến tương quan; với L1, một biến trong nhóm tương quan có thể thay thế biến khác.

### 14.4. Không so tần suất giữa phương pháp khác nhau mà quên định nghĩa

Một filter top-10 luôn chọn đúng 10 biến; một Lasso có thể chọn từ 2 đến 30 biến. Tần suất và Jaccard của hai phương pháp không thể so trực tiếp mà không xem xét khác biệt về kích thước tập và cơ chế chọn.

Nên báo riêng từng phương pháp, hoặc chuẩn hóa thiết kế để có cùng ngân sách số biến nếu điều đó phù hợp mục tiêu. Kuncheva chỉ phù hợp khi các tập có cùng kích thước.

### 14.5. Phân biệt ổn định của thuật toán và ổn định của toàn quy trình

Nếu chỉ thay đổi mẫu nhưng giữ nguyên mọi siêu tham số, ta đo độ ổn định có điều kiện trên cấu hình đó. Nếu muốn đo toàn bộ quy trình phát triển, phải lặp lại cả bước tuning, lựa chọn biến, tiền xử lý và quyết định ngưỡng bên trong từng mẫu/fold.

Hai câu hỏi đều có giá trị:

- **Ổn định có điều kiện:** thuật toán đã chốt có nhạy với mẫu không?
- **Ổn định toàn quy trình:** nếu thực hiện lại cả quy trình xây dựng mô hình, kết quả có tương tự không?

Không gộp hai loại kết quả thành một con số duy nhất.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn biến trên toàn bộ dữ liệu trước khi chia test | Test đã ảnh hưởng lựa chọn, điểm đánh giá lạc quan. | Chia outer test trước; chọn biến chỉ trên train. |
| Chỉ lặp lại mô hình nhưng không lặp lại bước chọn | Không đo được selection stability. | Chạy lại toàn bộ bộ chọn trên từng mẫu con. |
| Xem các fold chồng lấn là mẫu độc lập | Đánh giá quá chắc chắn độ bất định. | Mô tả thiết kế resampling và không giả định độc lập nếu không có căn cứ. |
| Dùng random row sampling cho dữ liệu nhóm/thời gian | Phá vỡ cấu trúc phụ thuộc và che drift. | Lấy mẫu theo entity, block hoặc cửa sổ thời gian. |
| So Jaccard giữa các tập có kích thước rất khác mà không nêu k | Chỉ số chịu ảnh hưởng mạnh của kích thước tập. | Báo kích thước từng tập; cân nhắc Kuncheva/Nogueira. |
| Dùng Kuncheva khi k thay đổi | Công thức không đáp ứng điều kiện thiết kế. | Dùng thước đo cho kích thước biến thiên. |
| Chỉ xem tần suất từng cột khi biến tương quan | Bỏ sót nhóm thông tin ổn định nhưng các biến thay thế nhau. | Phân tích theo nhóm tương quan/khái niệm. |
| Gọi mọi phép lặp với ngưỡng tần suất là stability selection | Gán nhầm bảo đảm lý thuyết cho một phân tích thực nghiệm. | Mô tả đúng thiết kế và giả định của stability selection. |
| Chọn ngưỡng sau khi nhìn test | Tuning trên test, mất tính độc lập. | Chọn ngưỡng trên train/inner CV. |
| Tần suất cao được diễn giải thành tác động nhân quả | Kết luận vượt quá bằng chứng. | Chỉ diễn giải là hành vi của quy trình chọn. |
| Tần suất thấp bị coi là biến vô dụng | Có thể bỏ biến thay thế, tương tác hoặc đặc trưng hữu ích theo nhóm. | Kiểm tra nhóm, tương tác và hiệu năng. |
| Chỉ báo một con số stability | Không biết biến nào ổn định hoặc nhóm nào thay thế nhau. | Báo bảng tần suất, kích thước tập và metric tập. |
| Không cố định tập ứng viên và thứ tự cột | Ma trận lựa chọn giữa lần lặp có thể lệch cột. | Dùng schema và danh sách feature_names cố định. |
| Gộp các thời kỳ khác nhau | Che drift và thay đổi thực về cơ chế dữ liệu. | Báo stability theo thời kỳ và thiết kế time split. |

## 16. Checklist trước khi công bố độ ổn định

**Định nghĩa bài toán**

- [ ] Tập ứng viên và ý nghĩa từng đặc trưng được xác định.
- [ ] Đã nêu mục tiêu tổng quát hóa: mẫu mới, thực thể mới, nhóm mới hay thời gian mới.
- [ ] Đã phân biệt selection stability, coefficient stability và predictive stability.

**Thiết kế resampling**

- [ ] Đơn vị lấy mẫu phù hợp cấu trúc dữ liệu.
- [ ] Sample fraction, số lần lặp, seed và cách tạo mẫu được ghi rõ.
- [ ] Nếu dùng bootstrap/subsampling/CV, các giả định và phần dữ liệu chồng lấn được mô tả.
- [ ] Bộ chọn và siêu tham số được cố định hoặc tuning trong đúng vòng CV.

**Đo lường**

- [ ] Đã tính selection frequency cho từng biến.
- [ ] Có thước đo tập phù hợp với kích thước tập (Jaccard, Kuncheva, Nogueira...).
- [ ] Đã xử lý rõ tập rỗng, chọn tất cả biến và kích thước tập thay đổi.
- [ ] Đã kiểm tra biến tương quan và tần suất theo nhóm.

**Đánh giá mô hình**

- [ ] Feature selection nằm trong train/fold; không dùng test để chọn biến hoặc ngưỡng.
- [ ] Hiệu năng được đánh giá ngoài mẫu theo mục tiêu triển khai.
- [ ] Có báo số biến, hiệu năng, độ ổn định và độ bất định.
- [ ] Đã xem sự thay đổi theo thời gian/nhóm nếu dữ liệu có cấu trúc.

**Diễn giải**

- [ ] Không diễn giải tần suất như p-value, xác suất nhân quả hoặc importance.
- [ ] Nêu rõ giới hạn do tương quan, cỡ mẫu và thuật toán.
- [ ] Ghi phiên bản dữ liệu, thư viện, seed và cấu hình để tái lập.

## 17. Bài tập thực hành

### Bài A — Tính selection frequency

Một bộ chọn chạy 10 lần. Đặc trưng A xuất hiện 9 lần, B xuất hiện 6 lần và C xuất hiện 2 lần.

1. Tính tần suất của mỗi biến.
2. Với ngưỡng 0,7, biến nào được giữ?
3. Có thể kết luận C không liên quan tới mục tiêu không? Giải thích.

### Bài B — Jaccard

Cho hai tập:

\[
S_1=\{A,B,C,D\},\qquad S_2=\{A,C,E\}.
\]

Tính giao, hợp và Jaccard similarity.

### Bài C — Kuncheva

Có \(p=20\) đặc trưng ứng viên. Hai lần chọn đều giữ \(k=5\) biến và có 2 biến chung. Tính Kuncheva index. Nêu vì sao không dùng công thức này nếu một tập có 5 biến còn tập kia có 7 biến.

### Bài D — Biến tương quan

Hai biến \(f_1,f_2\) tương quan rất cao và cùng đại diện cho mức độ sử dụng. Trong 20 lần lấy mẫu, có 10 lần chỉ chọn \(f_1\), 8 lần chỉ chọn \(f_2\), 2 lần chọn cả hai.

1. Tính tần suất riêng của từng biến.
2. Tính tần suất nhóm có ít nhất một biến được chọn.
3. Nên diễn giải kết quả thế nào?

### Bài E — Rò rỉ dữ liệu

Một nhóm dùng toàn bộ dữ liệu để tính mutual information và giữ top 20 biến. Sau đó họ chia train/test, fit mô hình và báo AUC test.

1. Quy trình có leakage không?
2. Viết lại thứ tự các bước.
3. Nếu top-k là siêu tham số cần lựa chọn, nên đặt việc chọn k ở đâu?

### Bài F — Chọn cách resampling

Một tập dữ liệu gồm 1.000 học viên, mỗi học viên có 20 dòng tuần liên tiếp. Mục tiêu là dự báo cho học viên mới ở các tuần tương lai.

1. Vì sao lấy mẫu ngẫu nhiên từng dòng có thể không phù hợp?
2. Đề xuất cách chia outer train/test.
3. Đề xuất cách lấy mẫu con để đo stability trong outer train.

### Bài G — Diễn giải bốn tình huống

Cho các kết quả:

| Trường hợp | Stability | AUC test |
| --- | ---: | ---: |
| A | 0,95 | 0,70 |
| B | 0,55 | 0,90 |
| C | 0,90 | 0,91 |
| D | 0,30 | 0,62 |

Hãy diễn giải từng trường hợp và đề xuất trường hợp nào nên điều tra tiếp nếu mục tiêu là mô hình dự báo ổn định, dễ giải thích.

### Bài H — Phân biệt stability selection

Một nhóm chạy Lasso 100 lần trên 100 mẫu bootstrap, sau đó giữ biến có tần suất trên 0,8. Họ tuyên bố đã có cận PFER của stability selection. Nhận định này có đủ cơ sở không? Cần báo thêm những gì?

## 18. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. A = \(9/10=0{,}9\); B = \(6/10=0{,}6\); C = \(2/10=0{,}2\).
2. Chỉ A vượt ngưỡng 0,7.
3. Không. Tần suất thấp chỉ cho thấy bộ chọn ít chọn C trong thiết kế đã dùng; C có thể yếu, tương quan với biến khác, hữu ích trong một nhóm hoặc cần tương tác.

**Bài B.** Giao \(S_1\cap S_2=\{A,C\}\), kích thước 2. Hợp \(S_1\cup S_2=\{A,B,C,D,E\}\), kích thước 5. Jaccard \(=2/5=0{,}4\).

**Bài C.**

\[
K=\frac{2-5^2/20}{5-5^2/20}
=\frac{0{,}75}{3{,}75}=0{,}2.
\]

Công thức Kuncheva giả định hai tập có cùng kích thước k; nếu k khác nhau, kỳ vọng giao nhau do ngẫu nhiên và mẫu số chuẩn hóa trong công thức không còn tương ứng với thiết kế đó.

**Bài D.**

1. \(f_1=(10+2)/20=0{,}6\); \(f_2=(8+2)/20=0{,}5\).
2. Nhóm có ít nhất một biến được chọn trong cả 20 lần, nên tần suất nhóm là 1,0.
3. Từng cột thay thế nhau nhưng khái niệm được đại diện ổn định. Nên báo tần suất nhóm và kiểm tra hiệu năng khi dùng một đại diện hoặc cách tổng hợp phù hợp.

**Bài E.**

1. Có leakage vì mutual information được tính trên cả test trước khi chia.
2. Chia outer train/test trước; chỉ trên train tính mutual information và chọn biến; fit mô hình trên train; đánh giá test sau cùng.
3. Đặt lựa chọn k trong inner cross-validation của outer train. Nếu cần đánh giá toàn bộ quy trình lựa chọn, dùng nested CV hoặc test độc lập.

**Bài F.**

1. Dòng cùng học viên phụ thuộc; random row split có thể để tuần của cùng người ở cả train và test, đồng thời trộn tương lai vào quá khứ.
2. Chia theo thời gian để test nằm ở giai đoạn tương lai và theo nhóm học viên để đánh giá học viên mới. Cần thiết kế split thể hiện đồng thời hai yêu cầu.
3. Trong outer train, lấy mẫu theo learner_id hoặc nhóm học viên; nếu muốn mô phỏng thay đổi thời gian, có thể lặp theo các cửa sổ thời gian hợp lệ. Không bootstrap từng dòng độc lập.

**Bài G.**

- A: ổn định cao nhưng AUC vừa phải; có thể dễ diễn giải, cần xem còn thiếu tín hiệu hay không.
- B: AUC cao nhưng tập biến thay đổi; có thể do các biến tương quan thay thế nhau. Kiểm tra nhóm và dự báo theo lần lặp.
- C: cả ổn định và AUC cao; là ứng viên thuận lợi, vẫn cần kiểm tra drift và nhóm.
- D: cả hai thấp; cần xem lại dữ liệu, mục tiêu, bộ chọn và thiết kế.

Nếu ưu tiên dự báo ổn định và dễ giải thích, C là ứng viên đầu tiên để xác minh thêm. A cũng đáng xem nếu chi phí giải thích thấp và hiệu năng đáp ứng yêu cầu. Không thể quyết định chỉ từ hai con số nếu chưa biết độ bất định và chi phí nghiệp vụ.

**Bài H.** Chưa đủ cơ sở. Lặp Lasso với bootstrap và ngưỡng 0,8 là một phân tích tần suất lựa chọn. Để viện dẫn cận PFER của stability selection, phải kiểm tra đúng thiết kế subsampling, tham số \(q\), ngưỡng, tập ứng viên \(p\), thuật toán cơ sở và các giả định lý thuyết (bao gồm điều kiện về biến nhiễu). Cần mô tả chính xác quy trình, không gán cận lý thuyết khi điều kiện chưa được xác nhận.

## 19. Ghi nhớ

- **Độ ổn định lựa chọn** cho biết tập đặc trưng thay đổi ra sao khi mẫu hoặc quy trình được lặp lại; nó khác hiệu năng dự báo, hệ số và feature importance.
- **Selection frequency** là tỷ lệ lần lặp một biến được chọn; cần nêu \(B\), cách resampling, bộ chọn và siêu tham số.
- **Jaccard** đo giao trên hợp; **Kuncheva** hiệu chỉnh giao nhau ngẫu nhiên khi các tập có cùng kích thước; **Nogueira** hỗ trợ kích thước tập biến thiên với quy ước rõ ràng.
- **Stability selection** là một khuôn khổ có thiết kế và giả định cụ thể; không phải mọi phép lặp kèm ngưỡng tần suất đều có bảo đảm PFER.
- Biến tương quan có thể thay thế nhau. Nên kiểm tra **độ ổn định ở cấp nhóm** và không chỉ nhìn từng cột.
- Độ ổn định cần được xem cùng **hiệu năng ngoài mẫu, số biến, độ bất định và mục tiêu triển khai**.
- Chọn đặc trưng, tiền xử lý và tuning phải nằm trong train/fold; giữ test độc lập để tránh leakage.
- Với dữ liệu theo thời gian hoặc nhóm, resampling phải bảo toàn cấu trúc phụ thuộc và phản ánh cách mô hình sẽ được dùng.
- Trong module **AI_MACHINE_LEARNING**, đánh giá độ ổn định giúp biết đặc trưng nào bền vững trước thay đổi mẫu, giới hạn nào do dữ liệu hoặc thuật toán và mức độ tin cậy của diễn giải; nó hỗ trợ quyết định chọn mô hình có khả năng khái quát hóa tốt hơn.
