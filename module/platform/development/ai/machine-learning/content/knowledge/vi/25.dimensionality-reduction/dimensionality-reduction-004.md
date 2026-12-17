# Non-negative matrix factorization và diễn giải thành phần

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Một kỹ thuật giảm chiều phù hợp với dữ liệu không âm là **Non-negative Matrix Factorization (NMF)**. NMF phân rã ma trận dữ liệu thành hai ma trận nhỏ hơn, không âm, để biểu diễn mỗi quan sát bằng mức độ kết hợp của một số thành phần tiềm ẩn.

NMF thường được dùng để khám phá chủ đề trong văn bản, mẫu hoạt động trong dữ liệu giao dịch, cấu trúc trong ảnh và các yếu tố tiềm ẩn trong ma trận tương tác. Tuy nhiên, thành phần do NMF học ra không tự mang tên hay ý nghĩa. Người phân tích phải diễn giải chúng dựa trên các đặc trưng có trọng số cao, các quan sát kích hoạt mạnh và kiến thức miền.

Sau bài học, bạn có thể:

1. Mô tả phép phân rã X ≈ W H và ý nghĩa của từng ma trận.
2. Giải thích vì sao dữ liệu đầu vào phải không âm.
3. Phân biệt hàm mất mát Frobenius và divergence phù hợp với dữ liệu.
4. Đọc thành phần qua các đặc trưng có trọng số cao và mức kích hoạt của từng quan sát.
5. Nhận biết nhập nhằng về scale, thứ tự và tính không duy nhất của nghiệm NMF.
6. Chọn số thành phần, kiểm tra độ ổn định và dùng NMF trong pipeline scikit-learn.

## 1. NMF giải quyết bài toán gì?

### 1.1. Từ ma trận nhiều chiều đến các thành phần tiềm ẩn

Giả sử dữ liệu được biểu diễn bởi ma trận:

\[
X\in\mathbb{R}_{\ge0}^{n\times p},
\]

trong đó n là số quan sát, p là số đặc trưng và mọi phần tử của X đều không âm. NMF tìm hai ma trận:

\[
W\in\mathbb{R}_{\ge0}^{n\times k},
\qquad
H\in\mathbb{R}_{\ge0}^{k\times p},
\]

sao cho:

\[
X\approx WH.
\]

Ở đây k là số thành phần, thường nhỏ hơn p. Mỗi hàng của W mô tả mức kích hoạt của k thành phần trong một quan sát. Mỗi hàng của H mô tả mẫu đặc trưng của một thành phần trên p đặc trưng gốc.

Có thể hình dung:

- X: dữ liệu quan sát ban đầu.
- W: mỗi quan sát được kết hợp từ các thành phần với cường độ nào.
- H: mỗi thành phần được tạo nên bởi những đặc trưng nào và mức độ ra sao.

NMF tìm một biểu diễn gọn hơn, đồng thời giữ cấu trúc cộng không âm. Khác với một số phương pháp chiếu tuyến tính có hệ số âm, NMF biểu diễn dữ liệu bằng cách cộng các mẫu thành phần.

### 1.2. Ví dụ ma trận tài liệu–từ

Giả sử X là ma trận TF-IDF:

- Mỗi hàng là một tài liệu.
- Mỗi cột là một từ hoặc n-gram.
- X[i,j] là trọng số của từ j trong tài liệu i.

NMF phân rã:

\[
\underbrace{X}_{\text{tài liệu}\times\text{từ}}
\approx
\underbrace{W}_{\text{tài liệu}\times\text{chủ đề}}
\underbrace{H}_{\text{chủ đề}\times\text{từ}}.
\]

Một thành phần có trọng số cao ở các từ “lãi suất”, “ngân hàng”, “khoản vay” có thể được diễn giải là chủ đề tài chính. Một thành phần khác nổi bật ở “bàn thắng”, “huấn luyện viên”, “giải đấu” có thể liên quan đến thể thao.

Tên “chủ đề tài chính” hay “chủ đề thể thao” do người phân tích đặt sau khi xem các từ nổi bật và tài liệu kích hoạt mạnh. NMF chỉ trả về các vector số, không tự hiểu ngữ nghĩa.

### 1.3. Ví dụ dữ liệu ảnh hoặc tương tác

Với ảnh xám, mỗi hàng có thể là một ảnh được trải phẳng, mỗi cột là một pixel; cường độ pixel không âm. Các thành phần có thể biểu diễn những nét hoặc vùng thường xuất hiện cùng nhau.

Với ma trận người dùng–sản phẩm, phần tử không âm có thể là số lần tương tác hoặc mức tiêu thụ. NMF có thể tìm các yếu tố tiềm ẩn như nhóm sản phẩm thường được dùng cùng nhau. Việc diễn giải cần dựa vào các sản phẩm có trọng số cao trong thành phần và người dùng có mức kích hoạt lớn.

## 2. Ràng buộc không âm có ý nghĩa gì?

### 2.1. Biểu diễn cộng

NMF áp đặt:

\[
X_{ij}\ge0,\qquad W_{ia}\ge0,\qquad H_{aj}\ge0.
\]

Một quan sát được tái tạo bằng tổng có trọng số của các thành phần:

\[
\widehat X_{ij}=\sum_{a=1}^{k}W_{ia}H_{aj}.
\]

Vì các hệ số không âm, một thành phần đóng góp theo hướng cộng vào dữ liệu tái tạo; thành phần này không triệt tiêu thành phần khác bằng hệ số âm. Điều đó có thể giúp diễn giải trong các miền mà đặc trưng biểu diễn lượng, tần suất, cường độ hoặc số lần xuất hiện.

### 2.2. Dữ liệu nào phù hợp?

Ví dụ đầu vào không âm:

- Số lần xuất hiện từ, số lượt truy cập, số giao dịch.
- Count matrix hoặc TF-IDF.
- Cường độ pixel ảnh đã được đưa về miền không âm.
- Ma trận tương tác, lượt nghe, số lần mua.
- Các đại lượng vật lý có miền giá trị không âm.

Không phải mọi ma trận số đều phù hợp. Dữ liệu đã trừ trung bình, chuẩn hóa z-score hoặc có giá trị âm không thỏa điều kiện đầu vào NMF thông thường.

Nếu dùng StandardScaler với phép trừ trung bình, dữ liệu có thể chứa số âm và không còn hợp lệ cho NMF. Không nên chỉ cộng một hằng số tùy tiện để “sửa” dấu âm, vì phép dịch chuyển có thể thay đổi cấu trúc và ý nghĩa của dữ liệu. Hãy chọn phép biến đổi dựa trên ý nghĩa đo lường và mục tiêu phân tích.

### 2.3. Giá trị thiếu và số 0

Giá trị 0 trong NMF là một giá trị quan sát bằng 0 theo biểu diễn đầu vào. Nó không tự động có nghĩa là “không biết”. Nếu ma trận tương tác có ô chưa quan sát, không nên mặc định mọi ô thiếu đều là số 0 thực tế; cần xác định cách biểu diễn missingness và dùng phương pháp phù hợp.

NMF tiêu chuẩn của scikit-learn không xem NaN là một giá trị hợp lệ. Cần xử lý thiếu dữ liệu trước, theo quy tắc phù hợp. Với dữ liệu sparse, số 0 thường được lưu ngầm và có thể được hiểu là giá trị bằng 0 trong ma trận, vì vậy cần phân biệt zero thực với missing.

## 3. Hàm mục tiêu của NMF

### 3.1. Sai số tái tạo

NMF tìm W và H để WH gần X nhất theo một hàm mất mát. Lựa chọn phổ biến là bình phương chuẩn Frobenius:

\[
\min_{W,H\ge0}\quad
\frac{1}{2}\lVert X-WH\rVert_F^2.
\]

Chuẩn Frobenius bình phương là tổng bình phương sai lệch của mọi phần tử:

\[
\lVert X-WH\rVert_F^2
=\sum_{i=1}^{n}\sum_{j=1}^{p}
(X_{ij}-(WH)_{ij})^2.
\]

Hàm mục tiêu này phạt mạnh sai số lớn. Nếu dữ liệu liên tục, nhiễu gần Gaussian và các sai số có ý nghĩa tương đương, Frobenius thường là điểm bắt đầu hợp lý.

### 3.2. Regularization

Có thể thêm regularization để kiểm soát độ lớn hoặc độ thưa của W và H:

\[
\min_{W,H\ge0}
\frac{1}{2}\lVert X-WH\rVert_F^2
+\lambda_W\Omega(W)+\lambda_H\Omega(H).
\]

Regularization giúp tránh nghiệm có hệ số quá lớn hoặc khuyến khích biểu diễn thưa hơn. Trong scikit-learn, `alpha_W`, `alpha_H` và `l1_ratio` điều khiển mức phạt L1/L2 trên hai ma trận nhân tử. Cách scale penalty có liên quan đến số mẫu, số đặc trưng; hãy kiểm tra tài liệu của phiên bản API đang dùng vì tên và mặc định tham số có thể thay đổi.

L1 có thể khuyến khích nhiều hệ số bằng 0, làm thành phần dễ đọc hơn trong một số bài toán. Tuy nhiên, tăng sparsity quá mức có thể làm mất thông tin hoặc khiến các thành phần không ổn định. Không chọn regularization chỉ dựa trên mong muốn nhìn thấy nhiều số 0.

### 3.3. Generalized Kullback–Leibler divergence

Với dữ liệu đếm hoặc ma trận không âm có ý nghĩa gần với tần suất, generalized KL divergence có thể phù hợp hơn:

\[
D_{\mathrm{KL}}(X\|\widehat X)
=\sum_{i,j}\left[
X_{ij}\log\frac{X_{ij}}{\widehat X_{ij}}
-X_{ij}+\widehat X_{ij}
\right].
\]

Các số hạng có X[i,j] = 0 được hiểu theo giới hạn, nên đóng góp phần log bằng 0 và còn lại là Xhat[i,j]. Divergence này bất đối xứng và không phải khoảng cách Euclidean; nó phạt sai lệch theo cấu trúc tương đối của giá trị không âm.

Trong scikit-learn, có thể chọn `beta_loss="kullback-leibler"` cùng `solver="mu"`. Cần bảo đảm đầu vào không âm và kiểm tra điều kiện của phiên bản thư viện.

### 3.4. Beta-divergence và lựa chọn solver

NMF trong scikit-learn hỗ trợ các lựa chọn loss theo beta-divergence, gồm:

- `frobenius`: tương ứng bình phương chuẩn Frobenius.
- `kullback-leibler`: generalized KL divergence.
- `itakura-saito`: phù hợp với một số bài toán tín hiệu/tỷ lệ năng lượng, nhưng đòi hỏi đầu vào dương nghiêm ngặt theo điều kiện triển khai.

Solver `cd` (coordinate descent) được dùng cho Frobenius loss. Solver `mu` (multiplicative updates) hỗ trợ các beta loss khác, bao gồm KL và Itakura–Saito. Không phải mọi cặp solver/loss đều hợp lệ; hãy kiểm tra tài liệu API đang cài.

## 4. Tối ưu hóa và tính không duy nhất

### 4.1. Bài toán không lồi theo cả W và H

Nếu cố định H, việc tối ưu W có thể được giải như một bài toán con có cấu trúc phù hợp; nếu cố định W, ta tối ưu H. Nhưng khi tối ưu đồng thời W và H, mục tiêu nói chung không lồi theo cả hai ma trận cùng lúc.

Các thuật toán thường cập nhật luân phiên hoặc dùng coordinate descent/multiplicative updates. Vì bài toán không lồi, nghiệm tìm được có thể phụ thuộc khởi tạo. Hai lần chạy với random seed hoặc initialization khác nhau có thể tạo các thành phần khác nhau, dù sai số tái tạo gần nhau.

### 4.2. Nhập nhằng hoán vị

Nếu đổi thứ tự các thành phần trong W và đổi thứ tự tương ứng các hàng của H, tích WH không thay đổi. Vì vậy, “thành phần số 1” không có danh tính cố định giữa các lần chạy.

Ví dụ, component 0 trong lần chạy A có thể tương ứng với component 3 trong lần chạy B. Khi so sánh nghiệm, cần ghép các thành phần theo độ tương đồng, không so sánh chỉ số hàng một cách máy móc.

### 4.3. Nhập nhằng scale

Với ma trận đường chéo D có phần tử đường chéo dương:

\[
WH=(WD)(D^{-1}H).
\]

Do đó, có thể nhân một cột của W với hằng số c và chia hàng tương ứng của H cho c mà không đổi phép tái tạo. Scale tuyệt đối của W hoặc H không có ý nghĩa độc lập nếu chưa quy ước chuẩn hóa.

Khi cần so sánh hoặc diễn giải:

1. Chuẩn hóa từng hàng H, ví dụ tổng L1 bằng 1.
2. Nhân cột tương ứng của W với norm đã chia khỏi H.
3. Dùng H đã chuẩn hóa để đọc trọng số đặc trưng; dùng W đã bù scale để đọc mức kích hoạt.

Phép biến đổi này giữ nguyên WH nếu thực hiện đúng.

### 4.4. Thành phần có thể không độc lập

NMF không áp đặt các thành phần trực giao. Hai thành phần có thể chia sẻ nhiều đặc trưng hoặc mô tả các mẫu gần nhau. Điều này có thể phản ánh cấu trúc thật, nhưng cũng làm việc đặt tên và tách biệt chủ đề khó hơn.

Không nên mặc định mỗi thành phần là một “chủ đề” hoàn toàn riêng biệt. Hãy xem các đặc trưng đứng đầu, các quan sát có W lớn và mức chồng lấn giữa các thành phần.

## 5. Diễn giải hai ma trận W và H

### 5.1. Đọc H: thành phần gồm những đặc trưng nào?

Mỗi hàng H[a,:] là vector trọng số của thành phần a trên p đặc trưng. Để diễn giải, sắp xếp các đặc trưng theo trọng số giảm dần và xem top-k.

Với dữ liệu văn bản:

- H[a,j] lớn nghĩa là từ hoặc n-gram j đóng góp mạnh vào mẫu đặc trưng của thành phần a.
- Danh sách top từ giúp gợi ý nhãn cho thành phần.
- Cần xem thêm tài liệu có mức kích hoạt thành phần cao để xác nhận ngữ cảnh.

Với ảnh, top pixel không phải lúc nào cũng trực quan; có thể reshape vector thành ảnh hoặc hiển thị bản đồ thành phần. Với dữ liệu giao dịch, top feature giúp xác định loại hành vi mà thành phần biểu diễn.

### 5.2. Đọc W: quan sát nào kích hoạt thành phần?

Mỗi hàng W[i,:] cho biết quan sát i được biểu diễn bằng mức đóng góp của các thành phần. W[i,a] lớn cho thấy thành phần a tham gia mạnh vào tái tạo quan sát i theo nghiệm NMF đã học.

Trong topic modeling:

- H cho biết chủ đề gắn với từ nào.
- W cho biết tài liệu nào chứa các chủ đề đó với mức độ nào.

Một tài liệu có thể có nhiều thành phần cùng kích hoạt. Không bắt buộc mỗi tài liệu chỉ thuộc một chủ đề duy nhất.

### 5.3. Trọng số không phải xác suất

Các phần tử W và H không tự động là xác suất, tỷ lệ phần trăm hoặc phân phối chuẩn hóa. Tổng một hàng W không nhất thiết bằng 1; tổng một hàng H cũng không nhất thiết bằng 1.

Nếu muốn diễn giải như tỷ trọng, cần chuẩn hóa rõ ràng và nêu quy ước. Ví dụ chuẩn hóa hàng W thành tổng bằng 1 cho biết tỷ lệ tương đối giữa các thành phần trong biểu diễn của một tài liệu, nhưng việc này bỏ qua độ lớn tổng kích hoạt của tài liệu. Có thể cần giữ riêng tổng kích hoạt như một thông tin bổ sung.

### 5.4. Đặt tên thành phần có kiểm chứng

Một quy trình thực tế:

1. Lấy top 10–20 đặc trưng có trọng số lớn nhất trong mỗi hàng H.
2. Xem các quan sát có W lớn nhất ở thành phần đó.
3. Kiểm tra các thành phần tương tự hoặc chồng lấn.
4. Đặt nhãn ngắn mô tả nội dung chung, không khẳng định quá mức.
5. Kiểm tra nhãn với người hiểu miền hoặc tập ví dụ độc lập.

Ví dụ top từ “lãi suất, khoản vay, ngân hàng, trả góp” có thể gợi ý “tài chính cá nhân”. Nhưng nếu các tài liệu kích hoạt cao chủ yếu nói về lãi suất vay mua nhà, tên cụ thể hơn có thể phù hợp. Nhãn do người phân tích đặt là diễn giải, không phải ground truth do NMF cung cấp.

## 6. Chọn số thành phần k

### 6.1. Trade-off giữa tái tạo và diễn giải

Nếu k quá nhỏ, nhiều mẫu khác nhau bị ép vào cùng một thành phần; sai số tái tạo lớn và thành phần có thể pha trộn nhiều chủ đề.

Nếu k quá lớn:

- Các thành phần có thể bị chia nhỏ thành nhiều biến thể gần nhau.
- Một số thành phần chỉ mô tả nhiễu hoặc tài liệu hiếm.
- Việc đặt tên và sử dụng trở nên khó khăn.
- Nghiệm có thể kém ổn định giữa các lần khởi tạo.

Khi tăng k, sai số tái tạo trên train thường không tăng (và thường giảm), nên chỉ chọn k bằng cách tối thiểu hóa reconstruction error là không đủ.

### 6.2. Các tiêu chí lựa chọn

Có thể kết hợp:

- Reconstruction error trên validation hoặc tập giữ lại.
- Tính ổn định của thành phần qua nhiều seed.
- Mức dễ diễn giải của top feature và ví dụ quan sát.
- Mức độ chồng lấn giữa các thành phần.
- Chất lượng downstream task nếu thành phần được dùng làm đặc trưng.
- Kiến thức miền và khả năng sử dụng của người dùng cuối.

Nên thử một dải k, chẳng hạn 5, 10, 15, 20, thay vì mặc định một con số. Đánh giá nhiều lần khởi tạo cho mỗi k để biết nghiệm có phụ thuộc seed quá nhiều không.

### 6.3. Độ ổn định giữa các lần chạy

Vì nghiệm NMF có nhập nhằng thứ tự và scale, trước khi so sánh hai lần chạy:

1. Chuẩn hóa các hàng H về cùng quy ước.
2. Tính độ tương đồng giữa các thành phần của hai nghiệm.
3. Ghép cặp thành phần tương ứng, ví dụ bằng cosine similarity hoặc Jaccard trên top feature.
4. Đánh giá xem các thành phần ghép được có giữ top feature và ý nghĩa gần nhau không.

Nếu một thành phần trong lần chạy A tương tự nhiều thành phần ở lần chạy B, có thể mô hình chưa tách cấu trúc ổn định. Khi đó, cần thử k khác, regularization khác hoặc kiểm tra dữ liệu.

## 7. Chuẩn bị dữ liệu trước khi dùng NMF

### 7.1. Giữ dữ liệu không âm

NMF tiêu chuẩn yêu cầu X không âm. Với văn bản, CountVectorizer hoặc TfidfVectorizer tạo giá trị không âm. Với ảnh, chia cường độ pixel cho hằng số thích hợp để đưa về miền không âm như [0,1].

Không dùng phép chuẩn hóa trừ trung bình nếu kết quả có thể âm. Nếu dữ liệu gốc có cả âm và dương, hãy cân nhắc một phương pháp giảm chiều khác phù hợp, hoặc xây dựng biểu diễn không âm có ý nghĩa thay vì dịch chuyển tùy tiện.

### 7.2. Chọn count hay TF-IDF

Count matrix giữ số lần xuất hiện thô; tài liệu dài có thể có tổng count lớn hơn. TF-IDF giảm ảnh hưởng của từ xuất hiện phổ biến và nhấn mạnh từ phân biệt tài liệu hơn.

NMF trên count có thể phù hợp khi số lần xuất hiện mang ý nghĩa cường độ. NMF trên TF-IDF thường hữu ích khi muốn khám phá chủ đề văn bản. Hãy thử nghiệm trên dữ liệu thật và xem top feature, không có lựa chọn đúng cho mọi tập.

### 7.3. Scale và chuẩn hóa

NMF nhạy với scale của đặc trưng vì hàm mục tiêu cộng sai số trên các phần tử. Một đặc trưng có độ lớn rất lớn có thể chi phối reconstruction error. Có thể cân nhắc:

- Chuẩn hóa tài liệu theo L1/L2 trong TF-IDF.
- Scale feature không âm theo một quy tắc có ý nghĩa.
- Kiểm tra phân phối và tổng độ lớn theo hàng/cột.

Không chuẩn hóa theo cách làm mất ý nghĩa cường độ nếu cường độ chính là tín hiệu cần giữ.

### 7.4. Sparse input

Ma trận văn bản thường rất thưa. scikit-learn NMF có thể nhận ma trận sparse trong nhiều cấu hình. Giữ CSR để tiết kiệm bộ nhớ; không chuyển sang dense nếu ma trận lớn. Tuy nhiên, W và H được học có thể dày; cần tính đến bộ nhớ của hai ma trận nhân tử.

## 8. Thực hành NMF với văn bản bằng scikit-learn

### 8.1. Tạo ma trận TF-IDF và fit NMF

Ví dụ sau dùng danh sách văn bản đã có trong biến `documents`. Mỗi phần tử là một tài liệu; pipeline biến chúng thành TF-IDF không âm rồi phân rã thành k thành phần.

```python
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF

documents = [
    "ngân hàng cho vay với lãi suất ưu đãi",
    "khoản vay mua nhà cần trả góp hàng tháng",
    "đội bóng ghi bàn trong trận chung kết",
    "huấn luyện viên chuẩn bị chiến thuật thi đấu",
    "lãi suất tiết kiệm thay đổi theo kỳ hạn",
    "giải đấu bóng đá có nhiều đội tham gia",
    "khách hàng mở tài khoản ngân hàng trực tuyến",
    "cầu thủ ghi bàn quyết định chiến thắng",
]

vectorizer = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=1,
    norm="l2",
)
X_tfidf = vectorizer.fit_transform(documents)

nmf = NMF(
    n_components=3,
    init="nndsvda",
    solver="cd",
    beta_loss="frobenius",
    max_iter=500,
    random_state=42,
)

W = nmf.fit_transform(X_tfidf)
H = nmf.components_

print("X shape:", X_tfidf.shape)
print("W shape:", W.shape)
print("H shape:", H.shape)
print("Reconstruction error:", nmf.reconstruction_err_)
```

Với ví dụ nhỏ, một số từ có thể chỉ xuất hiện một lần nên top feature phụ thuộc dữ liệu rất mạnh. Trong ứng dụng thực tế, cần nhiều tài liệu hơn và cân nhắc min_df/max_df, ngôn ngữ, chuẩn hóa văn bản và loại bỏ token không hữu ích.

### 8.2. Xem top feature của từng thành phần

```python
feature_names = vectorizer.get_feature_names_out()

def show_components(H, feature_names, top_n=10):
    for component_id, component in enumerate(H):
        top_indices = np.argsort(component)[-top_n:][::-1]
        top_terms = [
            (feature_names[index], float(component[index]))
            for index in top_indices
        ]
        print(f"Component {component_id}:")
        print(top_terms)

show_components(H, feature_names, top_n=8)
```

Top feature là gợi ý để đặt tên thành phần. Hãy đọc cả cụm từ và ví dụ tài liệu, vì một từ đơn lẻ có thể đa nghĩa. Nếu thành phần có top feature lẫn lộn giữa nhiều lĩnh vực, có thể k quá nhỏ, biểu diễn chưa phù hợp hoặc dữ liệu có chủ đề giao nhau thật.

### 8.3. Tìm tài liệu kích hoạt mạnh

```python
def show_top_documents(W, documents, component_id, top_n=3):
    order = np.argsort(W[:, component_id])[::-1][:top_n]
    for index in order:
        print(
            "activation =", round(float(W[index, component_id]), 4),
            "| document =", documents[index],
        )

for component_id in range(W.shape[1]):
    print("Component", component_id)
    show_top_documents(W, documents, component_id)
```

Đọc top tài liệu giúp kiểm tra xem nhãn thành phần có hợp lý hay không. Nếu top từ gợi ý chủ đề tài chính nhưng các tài liệu kích hoạt mạnh lại nói về thể thao, cần xem lại cách đọc H, W hoặc dữ liệu.

### 8.4. Chuẩn hóa thành phần để so sánh

Do có nhập nhằng scale, có thể chuẩn hóa mỗi hàng H về tổng bằng 1 và bù scale vào cột tương ứng của W:

```python
component_scales = H.sum(axis=1)
safe_scales = np.maximum(component_scales, 1e-12)

H_normalized = H / safe_scales[:, None]
W_rescaled = W * safe_scales[None, :]

# Phép tái tạo vẫn được giữ nguyên.
X_reconstructed_before = W @ H
X_reconstructed_after = W_rescaled @ H_normalized

print(np.allclose(
    X_reconstructed_before,
    X_reconstructed_after,
    rtol=1e-6,
    atol=1e-8,
))
```

Sau chuẩn hóa, hàng H có thể đọc như trọng số tương đối giữa các đặc trưng trong thành phần. Cột W đã được bù scale nên vẫn giữ tích tái tạo; không diễn giải H_normalized như xác suất nếu chưa nêu rõ quy ước và giả định.

### 8.5. Biểu diễn tài liệu mới

Sau khi fit vectorizer và NMF trên train, tài liệu mới phải được transform bằng cùng vectorizer rồi đưa vào NMF để lấy W mới:

```python
new_documents = [
    "ngân hàng điều chỉnh lãi suất cho khoản vay",
    "đội tuyển chuẩn bị cho trận đấu bóng đá",
]

X_new = vectorizer.transform(new_documents)
W_new = nmf.transform(X_new)

print("New document component activations:")
print(W_new)
```

Không fit lại vectorizer trên tập mới vì vocabulary và IDF phải nhất quán với mô hình đã học. Hàm transform giữ H cố định và tìm hệ số W phù hợp cho dữ liệu mới.

## 9. Chọn k và kiểm tra chất lượng phân rã

### 9.1. Reconstruction error

scikit-learn cung cấp `reconstruction_err_` để theo dõi sai số tái tạo. Có thể fit nhiều giá trị k:

```python
from sklearn.decomposition import NMF

k_candidates = [2, 3, 4, 5, 6, 8, 10]
k_values = [
    k for k in k_candidates
    if k <= min(X_tfidf.shape)
]
reconstruction_errors = []

for k in k_values:
    model = NMF(
        n_components=k,
        init="nndsvda",
        solver="cd",
        max_iter=500,
        random_state=42,
    )
    model.fit(X_tfidf)
    reconstruction_errors.append(model.reconstruction_err_)

for k, error in zip(k_values, reconstruction_errors):
    print(k, round(float(error), 4))
```

Sai số train thường giảm khi k tăng. Điểm “khuỷu tay” có thể gợi ý mức k mà lợi ích giảm sai số bắt đầu nhỏ đi, nhưng đây chỉ là heuristic. Cần kiểm tra thêm diễn giải, độ ổn định và hiệu quả downstream.

### 9.2. Nhiều lần khởi tạo

Do bài toán không lồi, chạy một random seed không đủ để kết luận nghiệm ổn định. Với mỗi k, thử nhiều seed hoặc initialization, so sánh:

- Reconstruction error.
- Top feature của các thành phần sau khi ghép cặp.
- Mức chồng lấn giữa các thành phần.
- Chất lượng phân nhóm/tác vụ downstream nếu có.

Một nghiệm có reconstruction error thấp hơn một chút nhưng thành phần thay đổi mạnh giữa các lần chạy chưa chắc dễ diễn giải hơn.

### 9.3. Đánh giá trên dữ liệu giữ lại

Nếu mục tiêu là tái tạo hoặc dùng thành phần cho dự đoán, hãy chia dữ liệu trước. Fit vectorizer và NMF trên train; transform validation/test bằng các bước đã fit; đánh giá reconstruction error hoặc metric downstream trên dữ liệu giữ lại.

Không fit NMF trên toàn bộ dữ liệu rồi báo sai số trên chính dữ liệu đó như bằng chứng tổng quát hóa. Với mục tiêu khám phá không giám sát, holdout vẫn hữu ích để xem thành phần có tái xuất hiện ở dữ liệu mới hay không.

## 10. Những giới hạn khi diễn giải thành phần

### 10.1. Thành phần không phải lúc nào cũng là chủ đề rõ ràng

Một thành phần có thể kết hợp các đặc trưng từ nhiều chủ đề nếu dữ liệu thật sự chồng lấn hoặc k chưa phù hợp. Không ép đặt tên cụ thể nếu bằng chứng chỉ cho phép mô tả rộng.

### 10.2. Nghiệm phụ thuộc dữ liệu và tiền xử lý

Thay đổi tokenizer, n-gram, min_df, cách scale hoặc loss có thể làm thành phần đổi. Tên chủ đề không phải thuộc tính cố định của bộ dữ liệu; nó phụ thuộc cách biểu diễn.

### 10.3. Không diễn giải trọng số tuyệt đối mà bỏ qua scale

W và H có nhập nhằng scale. Trước khi so sánh độ mạnh thành phần, cần chuẩn hóa theo quy ước nhất quán và giữ lại hệ số scale đã bù.

### 10.4. Không phải mọi dữ liệu không âm đều có cấu trúc cộng hữu ích

Ràng buộc không âm giúp diễn giải trong một số miền, nhưng không đảm bảo các thành phần tìm được tương ứng với nguyên nhân thật hoặc nhóm tự nhiên. Cần kiểm tra bằng dữ liệu, kiến thức miền và đánh giá ngoài mẫu.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Đưa dữ liệu có số âm vào NMF | Vi phạm ràng buộc đầu vào | Chọn biểu diễn không âm có ý nghĩa hoặc phương pháp khác |
| Dùng StandardScaler có centering | Có thể tạo giá trị âm | Dùng biến đổi phù hợp sparse/non-negative |
| Coi số 0 là missing | Diễn giải sai dữ liệu | Phân biệt zero thực và ô chưa quan sát |
| Gọi W/H là xác suất | Diễn giải sai scale | Nêu rõ quy tắc chuẩn hóa nếu cần tỷ trọng |
| Đặt tên thành phần chỉ từ một từ top | Dễ gán nhãn sai | Xem nhiều top feature và các quan sát kích hoạt mạnh |
| So sánh component cùng index giữa hai lần chạy | Bỏ qua hoán vị thành phần | Ghép cặp theo độ tương đồng |
| Chọn k chỉ theo reconstruction error train | Dễ chọn k quá lớn | Xem holdout, stability và interpretability |
| Chạy một seed duy nhất | Không biết nghiệm có ổn định không | Thử nhiều khởi tạo |
| Chuyển sparse matrix thành dense tùy tiện | Tốn bộ nhớ | Giữ CSR nếu estimator hỗ trợ |
| Dùng NMF để kết luận nguyên nhân | Nhầm thành phần mô tả với quan hệ nhân quả | Xem NMF là công cụ khám phá/biểu diễn |

## 12. Bài tập tự luyện

**Bài 1 — Kích thước ma trận.** X có 1.000 tài liệu và 5.000 từ. Chọn k=20. W và H có kích thước bao nhiêu? Ý nghĩa từng chiều là gì?

**Bài 2 — Diễn giải thành phần.** Một hàng H có trọng số cao ở “lãi suất”, “khoản vay”, “ngân hàng”, “trả góp”. Hãy đề xuất một nhãn thành phần và nêu thêm dữ liệu nào cần xem trước khi chốt nhãn.

**Bài 3 — Đọc W.** Một tài liệu có W = [0,1; 2,4; 0,3]. Thành phần nào kích hoạt mạnh nhất? Vì sao không thể kết luận đây là xác suất 2,4/2,8?

**Bài 4 — Scale ambiguity.** Nếu nhân cột thứ hai của W với 5, cần biến đổi hàng nào của H để tích WH không đổi? Giải thích.

**Bài 5 — Non-negativity.** Vì sao ma trận sau StandardScaler có thể không phù hợp với NMF? Nêu một cách xử lý phù hợp cho TF-IDF.

**Bài 6 — Loss.** Khi nào Frobenius loss là baseline hợp lý? Khi nào generalized KL có thể đáng thử?

**Bài 7 — Chọn k.** Reconstruction error giảm liên tục khi k tăng. Vì sao không nên chọn k lớn nhất có thể?

**Bài 8 — Độ ổn định.** Hai lần fit cho các thành phần cùng nội dung nhưng thứ tự khác nhau. Cần làm gì trước khi so sánh H?

**Bài 9 — Tài liệu mới.** Vì sao phải dùng vectorizer đã fit để transform tài liệu mới thay vì fit một vectorizer mới?

**Bài 10 — Diễn giải thận trọng.** NMF tìm được thành phần gồm các giao dịch mua cà phê và bánh mì. Có thể kết luận đây là nguyên nhân khiến khách hàng mua hai sản phẩm cùng lúc không? Vì sao?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. W có kích thước 1.000 × 20, mô tả 20 mức kích hoạt cho mỗi tài liệu. H có kích thước 20 × 5.000, mô tả trọng số của 5.000 từ trong mỗi thành phần.
2. Có thể đặt “tài chính/vay vốn”. Cần xem thêm nhiều từ top khác, tài liệu có W lớn, và ngữ cảnh tài liệu để xác nhận.
3. Thành phần thứ hai có activation 2,4 lớn nhất. W không tự chuẩn hóa thành tổng 1 và scale có thể chuyển giữa W/H, nên 2,4 không phải xác suất.
4. Chia hàng thứ hai của H cho 5. Khi W[:,2] được nhân 5 và H[2,:] chia 5, tích đóng góp của thành phần đó không đổi.
5. StandardScaler trừ trung bình nên tạo số âm. Với TF-IDF, dùng TfidfVectorizer tạo trọng số không âm; tránh centering.
6. Frobenius phù hợp làm baseline với dữ liệu liên tục không âm và sai số bình phương có ý nghĩa. KL đáng thử với count/frequency không âm khi sai lệch tương đối phù hợp hơn.
7. k lớn có thể overfit/nhiễu, tạo thành phần trùng lặp hoặc khó diễn giải; cần xét holdout, stability và mục tiêu sử dụng.
8. Chuẩn hóa scale, sau đó ghép cặp thành phần theo cosine similarity/top feature hoặc một thuật toán assignment; không so chỉ số component trực tiếp.
9. Vectorizer mới có vocabulary/IDF khác, khiến cột không còn cùng ý nghĩa và thứ tự với H đã học. Dùng transform bằng vectorizer cũ.
10. Không. NMF chỉ tìm cấu trúc đồng xuất hiện trong biểu diễn; không chứng minh quan hệ nhân quả. Cần thiết kế nghiên cứu và phương pháp nhân quả để kết luận nguyên nhân.

</details>

## 13. Tổng kết

NMF phân rã ma trận không âm X thành W và H sao cho X xấp xỉ WH. W biểu diễn mức kích hoạt của thành phần trong từng quan sát; H mô tả đặc trưng nào tạo nên mỗi thành phần. Cấu trúc cộng không âm có thể giúp diễn giải count, TF-IDF, ảnh và dữ liệu tương tác, nhưng không tự bảo đảm mỗi thành phần là một chủ đề hoặc nguyên nhân có thật.

Chất lượng NMF phụ thuộc hàm mất mát, regularization, số thành phần k, khởi tạo và tiền xử lý. Nghiệm có thể thay đổi giữa các lần chạy và có nhập nhằng hoán vị/scale; vì vậy cần chuẩn hóa nhất quán, ghép cặp thành phần khi so sánh và kiểm tra nhiều seed.

Để diễn giải có trách nhiệm, hãy đọc cả top feature của H lẫn các quan sát kích hoạt mạnh trong W, chọn k bằng nhiều tiêu chí, đánh giá trên dữ liệu giữ lại và xác nhận nhãn thành phần với kiến thức miền. NMF là công cụ giảm chiều và khám phá cấu trúc tiềm ẩn; kết quả cần được kiểm chứng trước khi dùng để đưa ra quyết định.
