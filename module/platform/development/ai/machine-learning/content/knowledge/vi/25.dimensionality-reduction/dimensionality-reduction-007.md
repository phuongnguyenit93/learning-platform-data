# t-SNE và giới hạn khi diễn giải khoảng cách trên biểu đồ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục tiêu của t-distributed Stochastic Neighbor Embedding (t-SNE) và phân biệt nó với PCA.
2. Mô tả cách t-SNE chuyển khoảng cách trong không gian nhiều chiều thành xác suất lân cận.
3. Giải thích perplexity, Gaussian bandwidth, Student-t distribution và KL divergence.
4. Nhận biết tác động của perplexity, learning rate, early exaggeration, initialization, metric và random seed.
5. Diễn giải đúng những gì có thể và không thể suy ra từ khoảng cách, kích thước, hình dạng và vị trí cụm trên biểu đồ t-SNE.
6. Chuẩn bị dữ liệu, chạy t-SNE bằng scikit-learn và so sánh nhiều cấu hình.
7. Đánh giá mức bảo toàn lân cận bằng trustworthiness và kiểm tra độ ổn định qua lần chạy.
8. Chọn t-SNE, PCA hoặc phương pháp khác theo mục tiêu phân tích và yêu cầu triển khai.

Bài thuộc chương **Giảm chiều** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. t-SNE là phương pháp giảm chiều phi tuyến thường dùng để trực quan hóa cấu trúc lân cận của dữ liệu nhiều chiều. Biểu đồ của nó có thể giúp phát hiện nhóm điểm, vùng chuyển tiếp hoặc quan sát khác biệt giữa các lớp, nhưng không phải bản đồ bảo toàn mọi khoảng cách của không gian gốc.

## 1. Vì sao cần t-SNE?

Giả sử một nền tảng học trực tuyến biểu diễn mỗi khóa học bằng embedding 128 chiều. Mỗi chiều là một thành phần của biểu diễn học được từ nội dung, tiêu đề và hành vi tương tác. Ta muốn quan sát:

- Các khóa học có chủ đề gần nhau có nằm gần nhau không?
- Các nhóm khóa học khác nhau có tạo thành vùng lân cận riêng không?
- Có khóa học nào nằm tách biệt khỏi phần lớn catalog không?
- Các nhãn chủ đề có chồng lấn hay không?

Con người khó trực tiếp quan sát 128 chiều. Ta muốn ánh xạ mỗi vector \(x_i\in\mathbb{R}^{128}\) thành một điểm \(y_i\in\mathbb{R}^{2}\), sau đó vẽ trên mặt phẳng.

t-SNE tìm cách giữ lại xác suất lân cận: những điểm được xem là hàng xóm trong không gian gốc nên có xu hướng nằm gần nhau trong không gian 2D hoặc 3D.

**Điểm cần nhớ:** t-SNE tối ưu một mục tiêu về phân phối lân cận, không tối ưu việc giữ nguyên mọi khoảng cách Euclidean ban đầu. Do đó, biểu đồ phù hợp để khảo sát cấu trúc cục bộ hơn là đo khoảng cách toàn cục giữa các cụm.

## 2. Quy trình tổng quát của t-SNE

Đầu vào là các vector nhiều chiều:

\[
X=\{x_1,x_2,\ldots,x_n\},\qquad x_i\in\mathbb{R}^{d}.
\]

Đầu ra là các tọa độ thấp chiều:

\[
Y=\{y_1,y_2,\ldots,y_n\},\qquad y_i\in\mathbb{R}^{2}
\]

hoặc \(\mathbb{R}^{3}\) nếu cần biểu diễn ba chiều.

Quy trình khái quát:

1. Đo khoảng cách giữa các mẫu trong không gian gốc.
2. Chuyển khoảng cách thành xác suất có điều kiện để một điểm chọn điểm khác làm hàng xóm.
3. Kết hợp các xác suất có điều kiện thành phân phối lân cận đối xứng \(P\).
4. Khởi tạo tọa độ thấp chiều.
5. Tính phân phối lân cận \(Q\) trong không gian thấp chiều bằng phân phối Student-t.
6. Tối ưu tọa độ để \(Q\) gần \(P\) theo KL divergence.

Kết quả phụ thuộc dữ liệu, tiền xử lý, metric, perplexity, cách khởi tạo và các tham số tối ưu.

## 3. Xác suất lân cận trong không gian gốc

Với một điểm \(x_i\), t-SNE dùng phân phối Gaussian để gán xác suất cho các điểm khác. Xác suất có điều kiện:

\[
p_{j\mid i}
=\frac{
\exp\left(-\frac{\|x_i-x_j\|^2}{2\sigma_i^2}\right)
}{
\sum_{k\ne i}
\exp\left(-\frac{\|x_i-x_k\|^2}{2\sigma_i^2}\right)
},
\qquad p_{i\mid i}=0.
\]

Trong đó:

- \(\|x_i-x_j\|\) là khoảng cách theo metric được chọn.
- \(\sigma_i\) là bandwidth riêng của điểm \(i\).
- Điểm càng gần thường có xác suất được chọn làm hàng xóm càng lớn.

Khác biệt quan trọng là mỗi điểm có thể có bandwidth riêng. Ở vùng dữ liệu dày, \(\sigma_i\) có thể nhỏ; ở vùng thưa, \(\sigma_i\) có thể lớn hơn để đạt mức entropy mục tiêu.

### 3.1. Chọn bandwidth bằng perplexity

Entropy của phân phối lân cận tại điểm \(i\):

\[
H(P_i)=-\sum_j p_{j\mid i}\log_2 p_{j\mid i}.
\]

Perplexity được định nghĩa:

\[
\operatorname{Perp}(P_i)=2^{H(P_i)}.
\]

Perplexity có thể hiểu trực giác là số lượng hàng xóm hiệu dụng mà phân phối đang tập trung vào. Thuật toán tìm \(\sigma_i\) sao cho perplexity của phân phối tại mỗi điểm gần giá trị mục tiêu.

Perplexity không phải số cụm. Giá trị perplexity bằng 30 không yêu cầu biểu đồ phải có 30 cụm và cũng không có nghĩa mỗi điểm chỉ có đúng 30 hàng xóm với xác suất bằng nhau.

### 3.2. Perplexity thấp và cao

- Perplexity thấp tập trung vào quan hệ rất cục bộ. Biểu đồ có thể chia thành nhiều nhóm nhỏ hơn hoặc làm cấu trúc chi tiết nổi bật.
- Perplexity cao xét vùng lân cận rộng hơn. Các nhóm nhỏ có thể kết nối hoặc cấu trúc lớn hơn trở nên rõ hơn.
- Nếu perplexity quá lớn so với số mẫu, thuật toán không thể dùng cấu hình đó; trong scikit-learn, perplexity phải nhỏ hơn số mẫu.

Không có một perplexity tốt cho mọi dữ liệu. Hãy thử một vài giá trị phù hợp với quy mô mẫu và xem cấu trúc nào ổn định, có ý nghĩa.

## 4. Đối xứng hóa xác suất lân cận

Các xác suất có điều kiện \(p_{j\mid i}\) có thể không đối xứng. t-SNE kết hợp chúng thành phân phối đối xứng:

\[
p_{ij}=\frac{p_{j\mid i}+p_{i\mid j}}{2n}.
\]

Với \(i\ne j\), \(p_{ij}=p_{ji}\), còn \(p_{ii}=0\). Tổng xác suất trên các cặp điểm bằng 1 theo cách chuẩn hóa này.

Việc đối xứng hóa giúp mô hình xem quan hệ lân cận giữa hai điểm như một quan hệ chung thay vì hai hướng có trọng số riêng.

Một cặp điểm có thể rất gần theo góc nhìn của một điểm trong vùng thưa, nhưng không nổi bật theo góc nhìn của điểm kia trong vùng dày. Bước kết hợp xác suất tạo một trọng số chung cho cặp.

## 5. Phân phối lân cận trong không gian thấp chiều

Trong không gian thấp chiều, t-SNE dùng phân phối Student-t với một bậc tự do (Cauchy distribution) để tính độ tương tự:

\[
q_{ij}=
\frac{(1+\|y_i-y_j\|^2)^{-1}}
{\sum_{k\ne l}(1+\|y_k-y_l\|^2)^{-1}},
\qquad q_{ii}=0.
\]

Đuôi nặng của Student-t cho phép các điểm trong biểu đồ nằm xa nhau hơn mà không làm mất toàn bộ khả năng tối ưu. Đây là một cách giảm vấn đề crowding: trong không gian thấp chiều khó giữ đồng thời nhiều quan hệ khoảng cách của không gian nhiều chiều.

Điều đó không có nghĩa khoảng cách xa trên biểu đồ phản ánh chính xác mức độ khác biệt trong không gian gốc. Student-t được chọn để tạo phân phối lân cận có thể tối ưu, không phải để tái tạo metric gốc theo tỷ lệ.

## 6. Hàm mục tiêu: KL divergence

t-SNE tìm tọa độ \(Y\) sao cho phân phối lân cận thấp chiều \(Q\) gần phân phối lân cận gốc \(P\):

\[
C(Y)=KL(P\|Q)
=\sum_{i\ne j}p_{ij}
\log\frac{p_{ij}}{q_{ij}}.
\]

Hàm mục tiêu phạt mạnh khi một cặp có xác suất lân cận lớn trong không gian gốc nhưng lại có xác suất rất nhỏ trong biểu đồ. Vì vậy t-SNE ưu tiên giữ các hàng xóm quan trọng gần nhau.

### 6.1. Vì sao KL divergence không đối xứng?

KL divergence nói chung không đối xứng:

\[
KL(P\|Q)\ne KL(Q\|P).
\]

Trong t-SNE, dùng \(KL(P\|Q)\) khiến việc làm mất một cặp hàng xóm quan trọng bị phạt đáng kể. Ngược lại, việc đặt hai điểm xa trong biểu đồ dù chúng không phải hàng xóm quan trọng ở không gian gốc thường ít bị phạt hơn.

Đây là một lý do trực tiếp khiến t-SNE phù hợp với việc quan sát cấu trúc lân cận cục bộ, nhưng không bảo đảm giữ khoảng cách toàn cục.

### 6.2. Tối ưu tọa độ

Các tọa độ \(y_i\) được cập nhật bằng gradient-based optimization. Kết quả có thể rơi vào nghiệm cục bộ khác nhau tùy:

- Khởi tạo tọa độ.
- Random seed.
- Learning rate.
- Early exaggeration.
- Số vòng lặp.
- Cấu trúc dữ liệu và perplexity.

Vì vậy, một lần chạy duy nhất không đủ để kết luận cấu trúc là ổn định.

## 7. Early exaggeration và learning rate

### 7.1. Early exaggeration

Trong giai đoạn đầu, t-SNE nhân các xác suất \(P\) với một hệ số lớn hơn 1. Điều này làm các quan hệ lân cận nổi bật hơn trong giai đoạn hình thành cấu trúc ban đầu, giúp các nhóm lân cận tách ra và giảm crowding.

Early exaggeration là một thủ thuật tối ưu hóa. Không diễn giải hệ số này như mật độ thật, kích thước cụm hoặc khoảng cách nghiệp vụ.

### 7.2. Learning rate

Learning rate điều khiển kích thước bước cập nhật tọa độ:

- Quá thấp: tối ưu có thể tiến chậm, embedding bị nén hoặc chưa hình thành cấu trúc rõ trong số vòng lặp cho phép.
- Quá cao: bước cập nhật có thể quá mạnh, làm embedding phân tán bất thường hoặc khó hội tụ.

Trong scikit-learn, learning rate tự động chọn giá trị dựa trên số mẫu và early exaggeration. Khi thay đổi thư viện hoặc so sánh kết quả với triển khai khác, cần đọc tài liệu của phiên bản đang dùng vì quy ước learning rate có thể khác.

### 7.3. Số vòng lặp

Số vòng lặp quá ít có thể khiến thuật toán dừng trước khi embedding ổn định. Nhưng tăng số vòng lặp không bảo đảm kết quả có ý nghĩa hơn nếu metric, đặc trưng hoặc perplexity không phù hợp.

Hãy theo dõi KL divergence cuối, cảnh báo hội tụ và độ ổn định qua seed. Không chọn cấu hình chỉ vì hình vẽ trông tách biệt hơn.

## 8. Điều gì có thể diễn giải từ biểu đồ t-SNE?

<text color="secondary">Minh họa khái niệm về các vùng lân cận trên embedding. Vị trí và khoảng cách không đại diện cho một thang đo toàn cục của dữ liệu gốc.</text>

<svg viewBox="0 0 640 270" width="100%" xmlns="http://www.w3.org/2000/svg">
  <rect x="1" y="1" width="638" height="268" rx="12" fill="none" stroke="currentColor" opacity=".18"/>
  <g fill="#3B82F6" opacity=".88">
    <circle cx="120" cy="76" r="5"/><circle cx="140" cy="61" r="5"/><circle cx="160" cy="83" r="5"/><circle cx="178" cy="65" r="5"/><circle cx="135" cy="100" r="5"/><circle cx="164" cy="112" r="5"/><circle cx="190" cy="101" r="5"/>
  </g>
  <g fill="#16A34A" opacity=".88">
    <circle cx="395" cy="69" r="5"/><circle cx="420" cy="54" r="5"/><circle cx="447" cy="74" r="5"/><circle cx="472" cy="58" r="5"/><circle cx="405" cy="102" r="5"/><circle cx="435" cy="113" r="5"/><circle cx="466" cy="100" r="5"/>
  </g>
  <g fill="#D97706" opacity=".88">
    <circle cx="277" cy="188" r="5"/><circle cx="296" cy="208" r="5"/><circle cx="318" cy="185" r="5"/><circle cx="341" cy="207" r="5"/><circle cx="360" cy="183" r="5"/>
  </g>
  <g fill="none" stroke="currentColor" opacity=".45" stroke-dasharray="4 4">
    <ellipse cx="155" cy="85" rx="58" ry="48"/>
    <ellipse cx="435" cy="84" rx="58" ry="48"/>
    <ellipse cx="319" cy="196" rx="58" ry="38"/>
  </g>
  <g font-size="12" fill="currentColor">
    <text x="112" y="151">Nhóm A</text><text x="402" y="151">Nhóm B</text><text x="286" y="245">Nhóm C</text>
    <text x="220" y="34" opacity=".65">Các cụm được vẽ tách nhau để minh họa</text>
    <text x="16" y="257" opacity=".65">Không dùng khoảng trống trên hình để suy ra khoảng cách gốc</text>
  </g>
</svg>

### 8.1. Những điều có thể khảo sát

- **Lân cận cục bộ:** các điểm nằm sát nhau thường được xem là hàng xóm trong biểu diễn gốc theo metric và perplexity đã chọn.
- **Nhóm điểm có cấu trúc:** các vùng dày đặc có thể gợi ý những nhóm cần điều tra thêm.
- **Điểm nằm lẫn giữa các vùng:** có thể là trường hợp chuyển tiếp hoặc có quan hệ với nhiều nhóm.
- **Khác biệt theo nhãn đã biết:** tô màu theo nhãn có thể cho thấy lớp có tạo vùng lân cận riêng hay chồng lấn.
- **Outlier trực quan:** điểm nằm tách khỏi các vùng chính có thể là đối tượng cần kiểm tra, nhưng không tự động là lỗi.

Biểu đồ là một công cụ khám phá. Muốn kết luận hai đối tượng thực sự giống nhau, hãy quay lại đặc trưng gốc, metric gốc hoặc kiểm tra ví dụ cụ thể.

## 9. Những điều không nên kết luận từ khoảng cách t-SNE

Đây là phần quan trọng nhất khi sử dụng biểu đồ.

### 9.1. Khoảng cách giữa hai cụm không phải khoảng cách gốc

Hai cụm nằm cách nhau rất xa trên biểu đồ không nhất thiết khác nhau nhiều hơn hai cụm nằm gần nhau. t-SNE ưu tiên giữ các xác suất lân cận quan trọng; nó không bảo toàn tỷ lệ khoảng cách giữa các vùng tách biệt.

Không nên kết luận:

- Nhóm A cách nhóm B gấp đôi nhóm C.
- Nhóm ở xa nhau nhất là hai nhóm khác biệt nhất.
- Khoảng trống lớn giữa hai vùng phản ánh một ranh giới tự nhiên có độ lớn xác định.

Muốn so sánh khoảng cách giữa các nhóm, hãy tính trên đặc trưng gốc bằng metric có ý nghĩa hoặc dùng một phương pháp bảo toàn cấu trúc toàn cục phù hợp với câu hỏi.

### 9.2. Kích thước cụm trên hình không phải quy mô nhóm

Một cụm chiếm diện tích lớn trên biểu đồ không nhất thiết chứa nhiều mẫu hơn hoặc có phương sai gốc lớn hơn. Diện tích bị ảnh hưởng bởi quá trình tối ưu và cách phân bổ tọa độ.

Muốn so sánh quy mô, đếm số mẫu thuộc từng nhóm trong dữ liệu gốc hoặc dùng nhãn cụm được xác định bằng phương pháp phù hợp.

### 9.3. Mật độ trên hình không phải mật độ gốc

Vùng điểm dày trên biểu đồ không chứng minh mật độ xác suất trong không gian gốc cao hơn theo cùng tỷ lệ. t-SNE có thể làm các nhóm trông thành những “đảo” tách biệt và làm biến dạng mật độ.

Không dùng diện tích hoặc độ đậm của một vùng t-SNE để ước lượng số mẫu, xác suất hoặc mức độ phổ biến nếu chưa đếm trực tiếp trong dữ liệu gốc.

### 9.4. Hình dạng cụm không phải hình dạng gốc

Một nhóm tròn, kéo dài, cong hoặc phân nhánh trong embedding có thể là kết quả của cách bố trí tọa độ thấp chiều. Không suy ra hình học tương ứng trong không gian gốc chỉ từ hình dạng 2D.

### 9.5. Hướng và trục không mang ý nghĩa cố định

Trục X/Y không có ý nghĩa như “mức độ khó” hay “mức độ hoạt động” trừ khi đã có phép ánh xạ được định nghĩa riêng. Xoay, lật hoặc tịnh tiến biểu đồ không làm thay đổi cấu trúc lân cận.

Không so sánh tọa độ tuyệt đối giữa hai lần chạy như thể chúng cùng một hệ trục. Nếu cần so sánh embedding qua thời gian, phải có phương pháp căn chỉnh và đánh giá tương ứng.

### 9.6. Không dùng khoảng cách giữa các điểm ở hai vùng tách biệt như điểm số tương tự

Nếu hai điểm ở cùng một cụm nhỏ, chúng có thể là hàng xóm cục bộ. Nhưng nếu hai điểm nằm ở hai cụm khác nhau, khoảng cách trên hình không cung cấp một thước đo đáng tin để xếp hạng mức độ tương tự của chúng.

Đối với tác vụ truy hồi, phân loại hoặc phát hiện tương tự, hãy dùng vector gốc và metric đã được xác nhận, không dùng khoảng cách Euclidean đo trên ảnh t-SNE trừ khi đã thiết kế và đánh giá một mô hình riêng cho mục tiêu đó.

## 10. Vì sao các “đảo” t-SNE có thể gây hiểu nhầm?

Biểu đồ t-SNE thường có vẻ tạo ra các cụm tách rời, kể cả khi cấu trúc gốc có chuyển tiếp liên tục. Có một số lý do:

- Hàm mục tiêu tập trung vào việc giữ các cặp hàng xóm có xác suất lớn.
- Những cặp không phải hàng xóm có trọng số nhỏ hơn trong mục tiêu.
- Student-t ở không gian thấp chiều cho phép các nhóm tách ra.
- Early exaggeration thúc đẩy sự hình thành các vùng lân cận rõ ở giai đoạn đầu.
- Tối ưu phi lồi có thể tạo bố cục khác nhau từ các khởi tạo khác nhau.

Một “đảo” tách biệt có thể phản ánh một cấu trúc cục bộ đáng quan tâm, nhưng khoảng cách đến đảo khác không thể hiện chính xác mức khác biệt toàn cục. Hãy kiểm tra các hàng xóm trong không gian gốc và xem liệu có đường chuyển tiếp hoặc điểm gần nhau giữa các nhóm hay không.

## 11. Các tham số quan trọng trong scikit-learn

| Tham số | Vai trò | Cách khảo sát |
|---|---|---|
| n_components | Số chiều đầu ra, thường là 2 hoặc 3 để vẽ | Chọn theo cách trình bày |
| perplexity | Quy mô lân cận hiệu dụng | Thử vài giá trị nhỏ, vừa, lớn phù hợp số mẫu |
| early_exaggeration | Hệ số khuếch đại xác suất lân cận ở giai đoạn đầu | Giữ mặc định trước, chỉ tune khi có bằng chứng |
| learning_rate | Kích thước bước tối ưu | Dùng auto làm baseline, kiểm tra hội tụ |
| max_iter | Số vòng lặp tối ưu tối đa trong phiên bản mới | Đủ lớn để theo dõi hội tụ |
| init | Khởi tạo tọa độ thấp chiều | So sánh pca và random |
| metric | Khoảng cách ở không gian đầu vào | Chọn theo biểu diễn dữ liệu |
| method | Exact hoặc Barnes-Hut | Exact cho dữ liệu nhỏ; Barnes-Hut thường nhanh hơn |
| angle | Độ chính xác/xấp xỉ của Barnes-Hut | Chỉ điều chỉnh khi benchmark cần thiết |
| random_state | Tái lập khởi tạo ngẫu nhiên | Cố định để so sánh, sau đó thử nhiều seed |

Trong scikit-learn từ phiên bản 1.5, tham số số vòng lặp là max_iter; các phiên bản cũ dùng tên n_iter. Hãy kiểm tra phiên bản môi trường nếu gặp lỗi tham số.

### 11.1. Perplexity

Giá trị phổ biến để bắt đầu thường nằm trong khoảng 5 đến 50, nhưng khoảng này không phải quy tắc. Với dữ liệu ít mẫu, cần chọn perplexity nhỏ hơn số mẫu và tránh đặt quá sát giới hạn. Với dữ liệu rất lớn, có thể thử thêm giá trị lớn hơn nếu cấu trúc cần khảo sát ở quy mô rộng.

### 11.2. Initialization

- init=pca khởi tạo bằng phép chiếu PCA, thường cho điểm bắt đầu có cấu trúc hơn.
- init=random khởi tạo ngẫu nhiên và có thể tạo bố cục khác.

Nếu thứ hạng hoặc hình dạng cụm thay đổi mạnh giữa hai cách khởi tạo, cần thận trọng khi diễn giải.

### 11.3. Exact và Barnes-Hut

Exact t-SNE tính tương tác đầy đủ và thường tốn chi phí hơn khi số mẫu tăng. Barnes-Hut dùng xấp xỉ để giảm thời gian trong các trường hợp hỗ trợ, thường phù hợp với embedding 2D/3D. Đây là lựa chọn về tính toán, không phải bảo đảm Barnes-Hut tạo cấu trúc đúng hơn.

## 12. Tiền xử lý trước khi chạy t-SNE

Chất lượng biểu đồ phụ thuộc mạnh vào cách biểu diễn đầu vào.

### 12.1. Chọn đặc trưng

Chỉ đưa vào những chiều có ý nghĩa cho câu hỏi phân tích. ID, timestamp thô hoặc mã cấp phát không nên được đưa vào như biến liên tục chỉ vì chúng có thể chuyển thành số.

Nếu dùng embedding đã học, xác định embedding được huấn luyện cho mục tiêu nào và metric nào phù hợp. Cosine thường được thử với embedding văn bản; Euclidean có thể phù hợp trong một số không gian embedding đã chuẩn hóa.

### 12.2. Scale biến số

Với các đặc trưng số có thang đo khác nhau, chuẩn hóa có thể ngăn một cột lớn về đơn vị chi phối khoảng cách:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}.
\]

StandardScaler là điểm bắt đầu thường dùng. Nếu outlier nhiều, thử RobustScaler hoặc xử lý outlier có căn cứ. Không scaling một cách máy móc nếu đầu vào đã là embedding được thiết kế với metric cụ thể.

### 12.3. Giảm chiều trước bằng PCA

Với dữ liệu số có hàng trăm hoặc hàng nghìn chiều, có thể dùng PCA giảm xuống một số chiều trung gian (chẳng hạn 30–50) trước khi chạy t-SNE:

- Giảm nhiễu và chi phí tính khoảng cách.
- Giảm thời gian tối ưu.
- Giữ phần lớn phương sai tuyến tính trong biểu diễn trung gian.

30–50 là gợi ý thực hành, không phải con số bắt buộc. Chọn số chiều dựa trên kích thước dữ liệu, cấu trúc và kiểm tra độ ổn định. PCA có thể loại bỏ tín hiệu phương sai thấp nhưng quan trọng cho lân cận; cần so sánh với chạy trực tiếp nếu quy mô cho phép.

Với ma trận sparse như bag-of-words, cân nhắc TruncatedSVD thay cho PCA dense để tránh phải chuyển toàn bộ ma trận sang dạng đặc.

### 12.4. Missing và categorical

t-SNE cần một metric xác định giữa các mẫu. Hãy impute hoặc dùng cách biểu diễn hỗn hợp có metric được định nghĩa rõ. Không dùng ordinal encoding cho danh mục không có thứ tự rồi tính Euclidean.

## 13. Thực hành scikit-learn: t-SNE cho dữ liệu số

Ví dụ dưới đây giả định X là DataFrame số, mỗi dòng là một đối tượng và các cột đã được chọn theo mục tiêu phân tích. Dữ liệu cần có hơn 30 mẫu để dùng perplexity 30; nếu ít hơn, giảm perplexity.

~~~python
import matplotlib.pyplot as plt
import pandas as pd

from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.preprocessing import StandardScaler

# X: DataFrame đặc trưng số; y: nhãn tham chiếu tùy chọn để tô màu.
# Nếu không có nhãn, đặt y = None.
X_scaled = StandardScaler().fit_transform(X)

n_components_pca = min(
    50,
    X_scaled.shape[1],
    X_scaled.shape[0] - 1,
)
X_for_tsne = PCA(
    n_components=n_components_pca,
    random_state=42,
).fit_transform(X_scaled)

embedding = TSNE(
    n_components=2,
    perplexity=30,
    early_exaggeration=12.0,
    learning_rate="auto",
    max_iter=1000,
    init="pca",
    metric="euclidean",
    method="barnes_hut",
    random_state=42,
).fit_transform(X_for_tsne)

color_values = None if y is None else pd.factorize(y)[0]
plot_data = pd.DataFrame({
    "tsne_1": embedding[:, 0],
    "tsne_2": embedding[:, 1],
})

plt.figure(figsize=(8, 6))
plt.scatter(
    plot_data["tsne_1"],
    plot_data["tsne_2"],
    c=color_values,
    cmap="tab10",
    s=12,
    alpha=0.75,
)
plt.title("t-SNE embedding")
plt.xlabel("t-SNE 1")
plt.ylabel("t-SNE 2")
plt.show()
~~~

Trong ví dụ, PCA được fit trên toàn bộ dữ liệu vì mục tiêu là trực quan hóa tập dữ liệu đang khảo sát. Nếu xây dựng quy trình đánh giá dự đoán hoặc dùng dữ liệu test độc lập, mọi phép tiền xử lý cần được fit trên phần train theo đúng thiết kế đánh giá.

Nếu phiên bản scikit-learn cũ hơn 1.5 báo max_iter không hợp lệ, thay bằng tham số n_iter tương ứng của phiên bản đó.

### 13.1. Khi không có nhãn

Nếu y không tồn tại, vẽ tất cả điểm cùng một màu hoặc tô theo một thuộc tính mô tả đã biết. Không tạo nhãn giả chỉ để làm biểu đồ có màu.

### 13.2. Khi có nhãn

Tô màu theo nhãn tham chiếu giúp quan sát các lớp có tạo vùng lân cận riêng hay không. Tuy nhiên:

- Nhãn chỉ dùng để tô màu, không được đưa vào đầu vào t-SNE.
- Vùng màu chồng lấn không đồng nghĩa mô hình phân loại chắc chắn thất bại.
- Vùng màu tách biệt không chứng minh có ranh giới tuyến tính hoặc mô hình sẽ tổng quát hóa tốt.
- Cần đánh giá bằng mô hình dự đoán và split độc lập.

## 14. So sánh nhiều perplexity và seed

Không nên chọn embedding chỉ vì một hình có các cụm tách biệt rõ nhất. Hãy xem cấu trúc có tồn tại qua các thiết lập hợp lý hay không.

~~~python
import matplotlib.pyplot as plt

from sklearn.manifold import TSNE

perplexities = [5, 15, 30, 50]

fig, axes = plt.subplots(2, 2, figsize=(12, 10))

for ax, perplexity in zip(axes.ravel(), perplexities):
    model = TSNE(
        n_components=2,
        perplexity=perplexity,
        init="pca",
        learning_rate="auto",
        max_iter=1000,
        random_state=42,
    )
    points = model.fit_transform(X_for_tsne)

    ax.scatter(
        points[:, 0],
        points[:, 1],
        c=color_values,
        cmap="tab10",
        s=8,
        alpha=0.7,
    )
    ax.set_title(f"perplexity={perplexity}")
    ax.set_xticks([])
    ax.set_yticks([])

plt.tight_layout()
plt.show()
~~~

Đoạn mã giả định số mẫu lớn hơn tất cả các giá trị perplexity được thử. Nếu không, giảm dải perplexity.

Khi so sánh:

- Xem các nhóm lân cận có còn xuất hiện ở nhiều cấu hình không.
- Kiểm tra điểm nào liên tục nằm ở vùng chuyển tiếp.
- So sánh quan hệ hàng xóm trong embedding bằng trustworthiness.
- Chạy nhiều random seed để phát hiện cấu trúc phụ thuộc khởi tạo.

Không so sánh tọa độ tuyệt đối giữa các biểu đồ. Mỗi embedding có thể xoay, lật hoặc tịnh tiến mà không thay đổi cấu trúc lân cận.

## 15. Đánh giá bảo toàn lân cận

Vì t-SNE nhắm tới cấu trúc lân cận, có thể dùng **trustworthiness** để đo xem những hàng xóm xuất hiện trong không gian thấp chiều có thực sự gần trong không gian gốc hay không.

Trực giác:

- Trustworthiness cao: ít điểm xa trong không gian gốc bị đưa vào neighborhood gần trong embedding.
- Trustworthiness thấp: embedding tạo ra nhiều hàng xóm giả.

Giá trị thường nằm trong khoảng 0 đến 1; càng gần 1 càng tốt theo định nghĩa và số hàng xóm k được chọn.

~~~python
from sklearn.manifold import trustworthiness

score = trustworthiness(
    X_scaled,
    embedding,
    n_neighbors=10,
    metric="euclidean",
)

print("Trustworthiness@10:", score)
~~~

Trustworthiness không chứng minh biểu đồ bảo toàn khoảng cách toàn cục. Nó tập trung vào chất lượng neighborhood ở quy mô k đã chọn. Nên báo k, metric và không gian gốc dùng để tính.

Trong ví dụ này, trustworthiness được đo so với dữ liệu đã chuẩn hóa trước PCA. Nếu muốn đánh giá riêng mức bảo toàn lân cận của bước t-SNE sau PCA, có thể truyền X_for_tsne thay cho X_scaled; cần ghi rõ không gian tham chiếu.

Có thể xem thêm continuity để đánh giá các hàng xóm gốc bị bỏ lỡ trong embedding. Trustworthiness và continuity đo hai loại lỗi khác nhau: tạo hàng xóm giả và bỏ sót hàng xóm thật.

## 16. t-SNE có dùng để phân cụm không?

t-SNE chủ yếu là phương pháp trực quan hóa. Không nên mặc định chạy K-means hoặc DBSCAN trên tọa độ t-SNE rồi xem kết quả là phân cụm trong không gian gốc.

Lý do:

- Khoảng cách toàn cục bị biến dạng.
- Mật độ và diện tích vùng bị thay đổi.
- Cấu trúc embedding phụ thuộc perplexity và seed.
- Những “đảo” riêng biệt trên hình có thể không tương ứng với các cụm có thể tách được theo metric gốc.

Nếu mục tiêu là phân cụm:

- Chạy thuật toán phân cụm trên đặc trưng gốc hoặc embedding đã được xác nhận.
- Dùng PCA hoặc phương pháp biểu diễn phù hợp nếu cần giảm chiều trước clustering.
- Nếu buộc phải phân cụm trên embedding t-SNE, xem đó là một nhánh khám phá riêng và đánh giá độ ổn định qua nhiều cấu hình, seed và metric độc lập.

Không dùng diện tích hoặc khoảng cách giữa các đảo t-SNE để quyết định số cụm.

## 17. t-SNE và PCA: khác nhau ở đâu?

| Tiêu chí | PCA | t-SNE |
|---|---|---|
| Loại phương pháp | Tuyến tính | Phi tuyến, dựa trên xác suất lân cận |
| Mục tiêu | Giữ phương sai theo các trục trực giao | Giữ cấu trúc lân cận theo phân phối |
| Khoảng cách toàn cục | Có thể phân tích qua phép chiếu tuyến tính, nhưng vẫn mất thông tin khi giảm chiều | Không bảo toàn đáng tin khoảng cách toàn cục |
| Tính tái lập | Xác định với cùng dữ liệu/cấu hình, ngoại trừ quy ước dấu/trục | Nhạy với seed và tối ưu |
| Áp dụng dữ liệu mới | Có transform | scikit-learn TSNE không có transform chuẩn |
| Tốc độ | Thường nhanh hơn | Thường tốn thời gian hơn |
| Mục đích | Giảm chiều, nén, tiền xử lý và phân tích phương sai | Trực quan hóa neighborhood |

PCA và t-SNE có thể được dùng nối tiếp: PCA giảm chiều trung gian rồi t-SNE tạo biểu đồ 2D. Tuy nhiên, PCA không phải bước bắt buộc trong mọi trường hợp.

## 18. Giới hạn với dữ liệu mới và theo dõi thời gian

sklearn.manifold.TSNE không cung cấp API transform chuẩn cho điểm mới. Mỗi lần fit tạo một embedding dựa trên toàn bộ tập đầu vào và tối ưu tọa độ của tất cả điểm.

Điều này gây khó khăn nếu sản phẩm cần:

- Đưa một khóa học mới vào biểu đồ đang hiển thị.
- So sánh tọa độ của tháng này với tháng trước.
- Duy trì một bản đồ tọa độ cố định cho dashboard.
- Cập nhật embedding liên tục mà không bố trí lại các điểm cũ.

Các hướng xử lý:

- Chạy lại embedding theo batch/snapshot và ghi rõ phiên bản.
- Dùng phương pháp có hỗ trợ transform/out-of-sample khi cần ánh xạ điểm mới.
- Dùng PCA nếu cần phép chiếu ổn định và transform nhanh.
- Chọn UMAP hoặc mô hình embedding có cơ chế transform nếu phù hợp, nhưng vẫn đánh giá tính ổn định và giới hạn diễn giải.

Không ghép tọa độ của hai lần fit t-SNE khác nhau bằng cách so sánh trực tiếp. Nếu cần phân tích thay đổi theo thời gian, hãy căn chỉnh embedding bằng phương pháp được định nghĩa rõ và kiểm tra chất lượng; tốt hơn nữa, dùng không gian biểu diễn cố định nếu mục tiêu là đo drift.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Diễn giải khoảng cách giữa các cụm như khoảng cách gốc | Kết luận sai mức độ khác biệt | Quay lại metric trong không gian gốc |
| Xem diện tích cụm là số lượng mẫu | Ước lượng sai quy mô | Đếm mẫu theo nhãn hoặc nhóm gốc |
| Xem mật độ trên hình là mật độ dữ liệu gốc | Diễn giải sai xác suất/phổ biến | Kiểm tra mật độ trong không gian gốc |
| Chọn perplexity để tạo hình mong muốn | Overfit cách trực quan | Thử nhiều giá trị có căn cứ |
| Chạy một seed duy nhất | Không phát hiện nghiệm khác | Cố định seed khi so sánh và thử nhiều seed |
| Đưa nhãn vào đầu vào t-SNE | Leakage trong biểu đồ khám phá | Chỉ dùng nhãn để tô màu sau fit |
| Không scale dữ liệu số | Chiều lớn đơn vị chi phối khoảng cách | Chọn scaler/metric hợp lý |
| Ordinal encode danh mục tùy ý | Tạo khoảng cách giả | Dùng biểu diễn hoặc metric phù hợp |
| Dùng t-SNE làm bước clustering mặc định | Cụm phụ thuộc embedding và tham số | Cluster trong không gian gốc hoặc đánh giá riêng |
| So sánh tọa độ giữa các lần fit | Nhầm xoay/lật với thay đổi dữ liệu | So neighborhood hoặc căn chỉnh có kiểm định |
| Giả định t-SNE có transform | Không ánh xạ được điểm mới bằng API chuẩn | Refit snapshot hoặc dùng phương pháp hỗ trợ transform |
| Chỉ nhìn hình, không đo neighborhood | Bỏ qua hàng xóm giả | Báo trustworthiness/continuity và kiểm tra ví dụ |

## 20. Bài tập thực hành

### Bài tập 1 — Diễn giải khoảng cách

Một biểu đồ t-SNE cho thấy cụm khóa học A và B cách nhau rất xa, trong khi B và C nằm gần nhau. Một thành viên nhóm dự án kết luận A khác B nhiều hơn gấp ba lần so với B khác C.

1. Kết luận này có hợp lệ không?
2. t-SNE đang cố gắng bảo toàn điều gì?
3. Cần dùng dữ liệu hoặc phép đo nào để so sánh độ khác biệt giữa A, B và C?

### Bài tập 2 — Chọn perplexity

Bạn có 1.200 embedding khóa học. Các lần chạy perplexity 5, 20 và 40 tạo bố cục khác nhau:

- Perplexity 5: nhiều đảo nhỏ.
- Perplexity 20: một số nhóm chủ đề lân cận rõ.
- Perplexity 40: các vùng lớn kết nối nhiều hơn.

1. Vì sao các biểu đồ khác nhau?
2. Perplexity có phải số cụm không?
3. Thiết kế cách chọn cấu hình có căn cứ.

### Bài tập 3 — Đánh giá biểu đồ

Một embedding có trustworthiness@10 = 0,96. Nhóm phân tích muốn dùng khoảng cách giữa tâm hai cụm để xếp hạng mức độ khác biệt chủ đề.

1. Trustworthiness cao cho biết điều gì?
2. Nó không chứng minh điều gì?
3. Đề xuất cách đo độ khác biệt giữa các nhóm trên dữ liệu gốc.

### Bài tập 4 — t-SNE và clustering

Sau khi chạy t-SNE, biểu đồ tạo thành bốn đảo tách biệt. DBSCAN trên tọa độ 2D cũng trả về bốn cụm.

1. Vì sao chưa thể kết luận dữ liệu gốc có bốn cụm?
2. Nêu cách đánh giá clustering trên không gian gốc.
3. Cần kiểm tra độ ổn định nào?

### Bài tập 5 — Điểm mới và so sánh thời gian

Dashboard đang lưu tọa độ t-SNE của 10.000 khóa học. Tháng sau có thêm 500 khóa học và nhóm muốn đặt chúng lên biểu đồ cũ mà không di chuyển các điểm hiện tại.

1. Vì sao TSNE trong scikit-learn không trực tiếp giải quyết yêu cầu này?
2. Nêu hai hướng kỹ thuật có thể xem xét.
3. Nếu chạy lại toàn bộ embedding, cần lưu những thông tin phiên bản nào?

## 21. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Không hợp lệ. t-SNE tối ưu xác suất lân cận cục bộ và không bảo toàn tỷ lệ khoảng cách toàn cục. Khoảng cách A-B trên hình không thể được so với B-C như một thước đo định lượng. Cần quay lại embedding gốc, dùng cosine/Euclidean hoặc metric phù hợp, rồi so sánh phân phối khoảng cách giữa các cặp khóa học hoặc centroid trong không gian gốc.

### Đáp án Bài tập 2

Perplexity điều chỉnh quy mô neighborhood hiệu dụng. Giá trị thấp nhấn mạnh lân cận rất cục bộ nên có thể tạo nhiều đảo nhỏ; giá trị cao xét vùng rộng hơn và có thể nối các nhóm. Perplexity không phải số cụm. Nên thử nhiều giá trị, so sánh neighborhood/trustworthiness, kiểm tra seed, xem ví dụ đại diện và đối chiếu với mục tiêu phân tích.

### Đáp án Bài tập 3

Trustworthiness@10 cao cho thấy các điểm được đặt gần nhau trong embedding thường là hàng xóm tương đối gần trong không gian đầu vào ở quy mô k=10. Nó không chứng minh khoảng cách giữa hai cụm, diện tích cụm, mật độ hoặc tỷ lệ khác biệt toàn cục được bảo toàn. Hãy tính metric trên embedding gốc hoặc dùng kiểm định thống kê/đặc trưng theo nhóm trong dữ liệu gốc.

### Đáp án Bài tập 4

t-SNE có thể làm các vùng lân cận trông thành những đảo tách biệt và biến dạng khoảng cách/mật độ. DBSCAN trên tọa độ 2D phân cụm hình học do t-SNE tạo ra, không trực tiếp xác nhận cấu trúc gốc. Hãy chạy clustering trên dữ liệu gốc hoặc embedding đầu vào đã được xác nhận, đánh giá bằng metric phù hợp, kiểm tra kích thước/noise và độ ổn định qua split, seed và tham số. Nếu dùng kết quả t-SNE, chỉ xem là nhánh khám phá riêng.

### Đáp án Bài tập 5

scikit-learn TSNE không có transform chuẩn; fit_transform tối ưu toàn bộ tọa độ cùng lúc. Có thể chạy lại toàn bộ snapshot và lưu phiên bản, hoặc chọn phương pháp hỗ trợ out-of-sample như PCA/UMAP nếu đáp ứng mục tiêu. Nếu refit toàn bộ, lưu phiên bản dữ liệu, thứ tự mẫu/ID, preprocessing, metric, perplexity, learning rate, early exaggeration, initialization, random seed, phiên bản thư viện và tọa độ embedding.

## 22. Checklist trước khi diễn giải biểu đồ t-SNE

- [ ] Đã xác định câu hỏi phân tích và chọn đặc trưng phù hợp.
- [ ] Đã xử lý scale, missing, outlier và kiểu dữ liệu.
- [ ] Đã chọn metric có ý nghĩa với biểu diễn đầu vào.
- [ ] Đã kiểm tra số mẫu và điều kiện perplexity nhỏ hơn số mẫu.
- [ ] Đã thử nhiều perplexity và random seed hợp lý.
- [ ] Đã ghi lại initialization, learning rate, early exaggeration và số vòng lặp.
- [ ] Đã xem biểu đồ như công cụ khảo sát lân cận cục bộ.
- [ ] Không diễn giải khoảng cách giữa cụm, diện tích, mật độ hoặc hình dạng như đại lượng gốc.
- [ ] Không dùng tọa độ t-SNE để truy hồi hoặc phân cụm nếu chưa đánh giá riêng.
- [ ] Đã đo trustworthiness/continuity ở quy mô neighborhood phù hợp.
- [ ] Đã quay lại dữ liệu gốc để kiểm tra ví dụ và kết luận nghiệp vụ.
- [ ] Đã lưu cấu hình, phiên bản dữ liệu và seed để tái lập.
- [ ] Đã xác định cách xử lý điểm mới nếu biểu đồ cần được cập nhật.

**t-SNE giúp quan sát những quan hệ lân cận trong dữ liệu nhiều chiều bằng một biểu đồ thấp chiều.** Nó tối ưu phân phối xác suất lân cận chứ không bảo toàn mọi khoảng cách. Vì vậy, các điểm gần nhau có thể là hàng xóm đáng xem xét, nhưng khoảng cách giữa các cụm, kích thước vùng, mật độ và hình dạng trên hình không phải thước đo đáng tin của cấu trúc toàn cục. Hãy thử nhiều cấu hình, đánh giá neighborhood và quay lại không gian gốc trước khi đưa ra kết luận hoặc quyết định sản phẩm.
