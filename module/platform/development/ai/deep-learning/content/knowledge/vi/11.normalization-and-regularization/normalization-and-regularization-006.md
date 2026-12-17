# Data augmentation như một dạng điều chuẩn theo miền dữ liệu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Chuẩn hóa và điều chuẩn**. Khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, chỉ giảm training loss chưa đủ: mô hình cần tổng quát hóa sang dữ liệu chưa thấy và những biến thiên hợp lý lúc triển khai. **Data augmentation** có thể đóng vai trò **điều chuẩn (regularization)** bằng cách buộc mô hình học tín hiệu ổn định trước các thay đổi được cho phép. Bài học tập trung vào cơ chế điều chuẩn, điều kiện đúng của phép biến đổi, sự khác biệt giữa các miền dữ liệu, cách kết hợp với dropout/weight decay và cách kiểm chứng bằng thực nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao **training loss thấp** không đồng nghĩa mô hình tổng quát hóa tốt, và data augmentation có thể làm giảm việc học thuộc các dấu hiệu không bền vững.
2. Viết mục tiêu **empirical risk có augmentation** và phân biệt **invariance**, **equivariance**, cùng trường hợp phép biến đổi làm thay đổi nhãn.
3. Hiểu một ví dụ toán học mà nhiễu đầu vào tạo ra hạng phạt tương đương regularization trên trọng số; nêu rõ giới hạn của phép suy luận đó.
4. Phân biệt data augmentation với **weight decay, dropout, label smoothing, MixUp** và consistency regularization.
5. Thiết kế chính sách augmentation phù hợp với ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị mà không làm mất ý nghĩa nhãn.
6. Xây dựng pipeline **train-only augmentation**, chia tập theo mẫu/nhóm/thời gian, không rò rỉ dữ liệu, và so sánh các chính sách trên validation/test.
7. Triển khai một ví dụ PyTorch minh họa augmentation giảm phụ thuộc vào **đặc trưng phụ không ổn định**, đồng thời đọc kết quả trong giới hạn thí nghiệm.

## 2. Điều chuẩn là gì và augmentation tham gia ở đâu?

### 2.1. Từ khớp dữ liệu huấn luyện đến khả năng tổng quát hóa

Giả sử mô hình \(f_\theta\) học từ tập \(D_{\mathrm{train}}=\{(x_i,y_i)\}_{i=1}^N\) bằng cách tối thiểu hóa:

\[
\widehat R(\theta)
=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

Một mạng có đủ năng lực có thể đạt \(\widehat R(\theta)\) rất thấp nhưng hoạt động kém với dữ liệu mới. Mô hình có thể đã học **đặc trưng tình cờ**, ví dụ nền ảnh thường đi cùng nhãn, tiếng ồn của micro riêng cho một nhóm người nói, hoặc nguồn dữ liệu cụ thể thay vì nội dung cần dự đoán.

**Điều chuẩn** là các kỹ thuật hoặc ràng buộc làm thay đổi quá trình học nhằm ưu tiên những nghiệm có khả năng tổng quát hóa tốt hơn theo giả định của bài toán. Điều chuẩn có thể được thực hiện bằng hạng phạt trực tiếp lên tham số, làm nhiễu quá trình học, giới hạn năng lực, thay dữ liệu/nhãn hoặc chọn thời điểm dừng.

Data augmentation không nhất thiết làm giảm training loss. Vì tạo thêm các phiên bản khó hơn của mẫu, nó có thể khiến **training loss cao hơn baseline**, trong khi validation/test tốt hơn. Do đó, khi đánh giá hiệu quả điều chuẩn, cần theo dõi cả **train-eval loss trên dữ liệu gốc**, **validation metric** và khả năng chịu biến thiên tại môi trường triển khai.

### 2.2. Mục tiêu tối ưu khi có augmentation

Với một phép biến đổi ngẫu nhiên \(T\) được lấy theo chính sách \(\mathcal A\), nếu **nhãn giữ nguyên**:

\[
\boxed{
\widehat R_{\mathrm{aug}}(\theta)
=\frac1N\sum_{i=1}^{N}
\mathbb E_{T\sim\mathcal A}
\big[\ell(f_\theta(T(x_i)),y_i)\big].
}
\]

Đối với nhiệm vụ yêu cầu **biến đổi cả nhãn**:

\[
\widehat R_{\mathrm{aug}}(\theta)
=\frac1N\sum_{i=1}^{N}
\mathbb E_{T\sim\mathcal A}
\big[\ell(f_\theta(T_x(x_i)),T_y(y_i))\big].
\]

Trong online augmentation, thông thường không tính kỳ vọng chính xác qua mọi \(T\), mà **lấy một hay vài mẫu phép biến đổi** tại từng lần lấy dữ liệu. Vì vậy một epoch có thể thấy những “view” khác nhau của cùng mẫu gốc.

Augmentation mang lại **giả định học tập**: một số thay đổi của input không nên thay đổi nhãn, hoặc đầu ra phải thay đổi theo quy tắc đã biết. **Giả định sai có thể khiến điều chuẩn gây hại.**

### 2.3. “Thêm dữ liệu” không có nghĩa thêm quan sát độc lập

Nếu lấy một ảnh gốc và tạo 20 phiên bản crop/đổi màu, ta có 20 input khác nhau về tensor, nhưng chúng vẫn có chung **nguồn và nhãn gốc**. Không thể xem 20 phiên bản này như 20 người bệnh, 20 người nói hoặc 20 sự kiện **độc lập về thống kê**.

Hậu quả thực tế:

- **Chia tập phải theo mẫu gốc/nhóm trước augmentation**, nếu không các phiên bản gần trùng có thể lọt cả train và test.
- Khi ước lượng sai số thống kê, phải xét đơn vị độc lập thực sự (bệnh nhân, người nói, phiên, graph, chuỗi tùy nhiệm vụ).
- Tăng số lượng view không đảm bảo thông tin mới; một phép biến đổi có thể chỉ tái tạo cùng một nhiễu hoặc lặp vùng không mang nội dung.

## 3. Cơ chế điều chuẩn: học đặc trưng ổn định, bớt học shortcut

### 3.1. Bất biến và tương biến

Với mô hình phân loại cấp mẫu, ta thường muốn **bất biến (invariance)**:

\[
f_\theta(T(x))\approx f_\theta(x),
\]

khi \(T\) thay đổi **yếu tố gây nhiễu** nhưng không thay đổi lớp thật. Ví dụ tăng giảm độ sáng nhẹ không đổi nhãn “mèo”.

Với nhiệm vụ dự đoán cấu trúc, ta cần **tương biến (equivariance)**:

\[
f_\theta(T_x(x))\approx T_y(f_\theta(x)).
\]

Ví dụ lật ngang ảnh phân đoạn phải đi cùng lật ngang segmentation mask; xoay ảnh phát hiện vật thể cần biến đổi bounding box; đổi thứ tự nút đồ thị cần hoán vị nhãn theo nút.

Bảng dưới đây thể hiện việc phải xem **nhiệm vụ** trước khi chọn phép biến đổi:

| Phép biến đổi | Có thể giữ nhãn trong nhiệm vụ | Có thể làm sai nhãn trong nhiệm vụ |
| --- | --- | --- |
| Lật ngang ảnh | Phân loại một số vật thể không phụ thuộc hướng | Phân loại bên trái/bên phải, chữ viết hoặc ảnh có dấu laterality |
| Thay đổi độ sáng | Nhận diện vật thể dưới ánh sáng khác nhau | Phát hiện mức phát sáng hoặc màu là dấu hiệu của lớp |
| Pitch shifting | Phân loại nguồn âm không phụ thuộc cao độ | Nhận dạng nốt nhạc, phân loại cao độ |
| Paraphrase | Nhận diện ý định với ý nghĩa giữ nguyên | Phát hiện phủ định, thời điểm, số tiền, thực thể |
| Dịch thời gian | Phân loại hành động không phụ thuộc vị trí | Dự báo horizon cố định, phát hiện onset theo timestamp |
| Xóa cạnh đồ thị | Một số tác vụ chịu thiếu liên kết | Nhận diện tính liên thông, chu trình, cấu trúc hóa học |

Một **augmentation hợp lệ** phải bảo toàn nhãn theo quy tắc của chính nhiệm vụ, không chỉ trông có vẻ “gần giống” với mẫu gốc.

### 3.2. Vì sao điều chuẩn có thể chống shortcut?

Giả sử mô hình phân loại ảnh động vật dựa vào **màu nền** thay vì hình dạng con vật. Nếu màu nền và lớp trùng khớp trong train nhưng đổi khi triển khai, shortcut thất bại. Các phép thay đổi nền **chỉ giúp nếu chúng giữ đúng đối tượng và nhãn**; khi đó mô hình không còn đạt loss thấp bằng cách nhớ một màu nền cố định.

Đây là một hướng **ưu tiên giải pháp ổn định** theo các biến thiên được mô phỏng. Không có bảo đảm model bắt buộc tìm được đặc trưng nhân quả thật: nó vẫn có thể học shortcut khác, hoặc augmentation có thể tạo dấu hiệu giả. Vì thế cần kiểm tra **mẫu đã tăng cường**, **những nhóm dữ liệu dễ sai**, và đánh giá trên dịch chuyển phân phối có ý nghĩa.

### 3.3. Đánh đổi bias–variance và chính sách quá mạnh

Một chính sách đủ hợp lý có thể giảm khả năng overfit đặc điểm ngẫu nhiên của train và làm kết quả giữa các seed ít biến động. Nhưng chính sách quá mạnh có thể làm bài toán **khó hơn mức cần thiết** hoặc phá dấu hiệu phân loại, dẫn đến **underfitting**:

- Crop làm mất phần duy nhất chứa vật thể.
- Nhiễu âm thanh che mất âm cảnh báo ngắn.
- Xóa từ phủ định chuyển ý nghĩa của câu.
- Warping chuỗi thời gian làm thay đổi xu hướng dự báo.
- Edge dropout xóa một cạnh quyết định cấu trúc đồ thị.

Không có quy luật chung “augmentation càng mạnh càng tốt”. Độ mạnh hợp lý phụ thuộc **tần suất biến thiên thật**, mức chịu lỗi của nhãn và ngân sách huấn luyện.

## 4. Một ví dụ toán học: nhiễu đầu vào và hạng phạt giống weight decay

Để thấy augmentation có thể tạo hiệu ứng điều chuẩn một cách chính xác, xét mô hình tuyến tính:

\[
f_w(x)=w^\top x+b,
\]

với squared-error loss \((f_w(x)-y)^2\). Thêm nhiễu đầu vào \(\varepsilon\) có:

\[
\mathbb E[\varepsilon]=0,\qquad
\operatorname{Cov}(\varepsilon)=\sigma^2I,
\]

và \(\varepsilon\) độc lập với dữ liệu. Khi đó:

\[
\begin{aligned}
\mathbb E_\varepsilon
\big[(w^\top(x+\varepsilon)+b-y)^2\big]
&=\mathbb E_\varepsilon
\big[(w^\top x+b-y+w^\top\varepsilon)^2\big]\\
&=(w^\top x+b-y)^2+\mathbb E[(w^\top\varepsilon)^2]\\
&=\boxed{(w^\top x+b-y)^2+\sigma^2\|w\|_2^2}.
\end{aligned}
\]

Với **những giả định cụ thể này**, tối ưu kỳ vọng trên nhiễu đầu vào tương đương tối ưu squared error **cộng hạng phạt \(L_2\) trên \(w\)**. Bias \(b\) không bị phạt bởi nhiễu đầu vào trong công thức này.

Nếu \(\operatorname{Cov}(\varepsilon)=\Sigma\) thay vì \(\sigma^2I\), hạng phạt trở thành:

\[
w^\top\Sigma w.
\]

Điều này thể hiện vì sao **cấu trúc của nhiễu** quyết định hướng nào bị khuyến khích kém nhạy: không nhất thiết mọi đặc trưng bị điều chuẩn như nhau.

**Giới hạn quan trọng:** phép tương đương trên là **chính xác cho mô hình affine, squared loss và nhiễu zero-mean với covariance đã nêu**. Với MLP phi tuyến, cross-entropy, biến đổi crop, paraphrase hoặc edge dropout, không có công thức tổng quát cho rằng augmentation “bằng weight decay”. Dưới xấp xỉ nhiễu rất nhỏ và mô hình đủ trơn, có thể xuất hiện các hạng liên quan độ nhạy theo đầu vào (input Jacobian), nhưng các hạng bậc hai/độ cong và cấu trúc loss cũng có vai trò.

### 4.1. Data augmentation và consistency regularization

Có hai cách khuyến khích dự đoán ổn định:

**Augmented supervised risk** dùng nhãn cho mỗi view:

\[
L_{\mathrm{sup-aug}}=
\mathbb E_{(x,y),T}\,[\ell(f_\theta(T(x)),y)].
\]

**Consistency regularization** có thể dùng hạng phạt trực tiếp giữa các dự đoán:

\[
L_{\mathrm{cons}}=
\mathbb E_{x,T}\,
d\big(f_\theta(x),f_\theta(T(x))\big),
\]

trong đó \(d\) là thước đo phù hợp như KL divergence hoặc bình phương chênh lệch logits/embedding (tùy mục tiêu). Với nhiệm vụ tương biến, phải biến đổi đầu ra thích hợp trước khi so sánh.

Hai cách **liên quan nhưng không đồng nhất**. Consistency thường hữu ích trong học bán giám sát/tự giám sát, nhưng nếu \(T\) làm đổi nhãn thật, cả việc giữ y gốc lẫn việc ép hai dự đoán giống nhau đều có thể sai.

## 5. Augmentation khác các kỹ thuật điều chuẩn khác như thế nào?

| Phương pháp | Can thiệp ở đâu? | Tác động hoặc thiên kiến chính | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Data augmentation** | Đầu vào và đôi khi nhãn | Học tính ổn định trước biến thiên được chọn | Phải giữ tính hợp lệ của nhãn và tương quan giữa các đối tượng |
| **Weight decay / \(L_2\)** | Tham số và bước tối ưu | Hạn chế độ lớn hoặc điều chỉnh động lực tham số theo optimizer | Không tự định nghĩa phép bất biến theo dữ liệu |
| **Dropout** | Activation/đường tính khi train | Làm nhiễu mạng con, giảm phụ thuộc vào một số đơn vị | Train/eval mode khác; tỷ lệ lớn có thể gây underfit |
| **Label smoothing** | Phân phối nhãn mục tiêu trong loss | Giảm sự tập trung tuyệt đối vào one-hot | Không tạo biến thể input; ảnh hưởng calibration tùy bối cảnh |
| **Early stopping** | Thời điểm kết thúc huấn luyện | Ngăn tiếp tục fit những chi tiết không tổng quát hóa | Chọn checkpoint bằng validation, không dùng test |
| **MixUp** | Trộn cặp input và target | Khuyến khích nội suy giữa các mẫu | Giả định nhãn hỗn hợp hợp lệ; có thể không phù hợp mọi tác vụ |
| **Consistency loss** | Thêm ràng buộc giữa các dự đoán/view | Giảm độ nhạy dự đoán theo phép biến đổi | Cần lựa chọn view và target consistency đúng ý nghĩa |

**Weight decay và augmentation không thay thế nhau.** Một mô hình có thể hưởng lợi từ cả hai: weight decay tác động lên tham số, augmentation tác động lên **tập các tình huống mô hình phải giải quyết**. Tương tác giữa chúng cần được kiểm chứng: nếu vừa tăng augmentation mạnh, vừa dropout cao và weight decay lớn, có thể làm mô hình underfit.

Với **AdamW**, decoupled weight decay không đồng nhất hoàn toàn với cộng hạng \(\lambda\|w\|^2\) vào loss trong tối ưu adaptive. Khi so sánh, ghi rõ optimizer và cách tính regularization thay vì gọi mọi cách là “L2”.

### 5.1. MixUp có phải augmentation điều chuẩn không?

Với hai mẫu \((x_i,y_i)\), \((x_j,y_j)\):

\[
\tilde x=\lambda x_i+(1-\lambda)x_j,\qquad
\tilde y=\lambda y_i+(1-\lambda)y_j,\quad0\le\lambda\le1.
\]

Nếu \(y_i,y_j\) là phân phối one-hot, target sau trộn là **soft label**. MixUp có thể khuyến khích tính tuyến tính tương đối giữa các mẫu trong không gian input, nhưng **không đảm bảo** \(\tilde x\) là mẫu hợp lệ trong mọi miền. Trộn waveform của hai tiếng nói, trộn một chuỗi dự báo với chuỗi mùa vụ khác hoặc trộn hai đồ thị hóa học thường cần quy tắc rõ ràng.

Không làm tròn \(\tilde y\) về một lớp rồi mặc định giữ đúng loss phân loại thông thường; phải dùng loss phù hợp target mềm.

## 6. Chọn chính sách cho ảnh: bất biến thị giác và nhãn không gian

Các phép augmentation trên ảnh thường gồm:

- **Hình học:** flip, crop, resize, rotate, scale, translate, perspective.
- **Biểu hiện thị giác:** color jitter, thay brightness/contrast, blur, sensor noise, compression artifact.
- **Che vùng:** random erasing hoặc CutOut; với một số nhiệm vụ có thể dùng MixUp/CutMix và target tương ứng.

| Nhiệm vụ ảnh | Điều chuẩn có thể có ích | Phép biến đổi hoặc rủi ro |
| --- | --- | --- |
| Phân loại vật thể tự nhiên | Lật, crop có kiểm soát, thay ánh sáng nhẹ | Crop mất vật thể hoặc màu là tín hiệu nhãn |
| Phân đoạn ngữ nghĩa | Flip/rotate đồng bộ ảnh và mask, thay ánh sáng chỉ trên ảnh | Resize mask bằng bilinear có thể tạo ID lớp không hợp lệ |
| Phát hiện vật thể | Scale/crop với cập nhật tọa độ box | Box bị cắt mất, mất vật thể nhỏ, lỗi label sau transform |
| Ước lượng keypoint | Hình học đồng bộ tọa độ | Lật trái/phải cần hoán đổi tên keypoint đối xứng |
| Ảnh y khoa | Biến thiên có cơ sở từ thiết bị/giao thức chụp | Laterality, hướng giải phẫu, thương tổn nhỏ và tín hiệu màu có ý nghĩa |

**Nguyên tắc điều chuẩn:** chỉ làm mô hình bất biến với yếu tố **thật sự không quyết định nhãn**. Nếu màu đỏ/xanh là đáp án của bài toán, color jitter mạnh không phải điều chuẩn tốt: nó đã xóa chính đặc trưng cần dự đoán.

### 6.1. Đồng bộ augmentation giữa ảnh và mask

Giả sử ảnh segmentation \([C,H,W]\), mask lớp \([H,W]\). Phép lật ngang cần thực hiện trên cả hai:

~~~python
import torch


def flip_pair(image, mask, generator):
    # image [C,H,W], mask [H,W] chứa ID lớp.
    assert image.ndim == 3 and mask.ndim == 2
    assert image.shape[-2:] == mask.shape
    if torch.rand((), generator=generator).item() < 0.5:
        return image.flip(-1), mask.flip(-1)
    return image, mask


image = torch.rand((3, 4, 5))
mask = torch.randint(0, 3, (4, 5), dtype=torch.long)
rng = torch.Generator().manual_seed(21)
out_image, out_mask = flip_pair(image, mask, rng)

assert out_image.shape == image.shape
assert out_mask.shape == mask.shape
assert out_mask.dtype == torch.long
~~~

Với segmentation mask dạng class ID, nếu phải resize, sử dụng nội suy **nearest-neighbor** và kiểm tra lớp hợp lệ. Với detection và optical flow, chỉ lật tensor chưa đủ: tọa độ box hoặc hướng vector flow phải biến đổi tương ứng.

## 7. Âm thanh: không đồng nhất biến thiên thiết bị với nội dung cần nhận dạng

Âm thanh có waveform, phổ và cấu trúc thời gian. Phép điều chuẩn hợp lý phụ thuộc nhiệm vụ: speech command classification, ASR, nhận diện người nói, phân loại nốt nhạc, phân đoạn sự kiện hay ước lượng vị trí nguồn âm.

| Phương pháp | Trục biến thiên | Phù hợp khi | Không nên áp dụng máy móc khi |
| --- | --- | --- | --- |
| Additive noise theo SNR | Chất lượng thu | Mô hình triển khai trong môi trường nhiều tiếng ồn | Nhiễu che sự kiện cần phát hiện |
| Thay gain/âm lượng | Biên độ | Nhãn không phụ thuộc độ lớn tuyệt đối | Nhiệm vụ phát hiện mức âm lượng/cường độ |
| Room reverberation | Phản xạ không gian | Mô phỏng phòng thu thực | Bài toán đo đặc tính phòng hoặc định vị nguồn |
| Time shift | Vị trí trong cửa sổ | Nhận dạng sự kiện không phụ thuộc vị trí | Nhãn onset/offset hoặc timestamp cố định |
| Time stretch | Tốc độ/phát âm | Có cơ sở rằng thay đổi tốc độ giữ nội dung | Nhãn phụ thuộc nhịp độ, thời lượng, timestamp |
| Pitch shift | Cao độ | Nhiệm vụ không phụ thuộc nốt/pitch | Nhận dạng nốt, cao độ giọng, thanh điệu |
| SpecAugment | Mask dải thời gian/tần số | Nhiều bài toán ASR/âm thanh học biểu diễn | Vùng bị mask chính là tín hiệu ngắn duy nhất |

Ví dụ, với speech recognition, thêm nhiễu nền có thể khuyến khích mô hình học nội dung lời nói thay vì âm của căn phòng. Nhưng **time stretching** làm thay đổi thời điểm token so với waveform; nếu target là nhãn theo frame hoặc forced alignment, cần cập nhật trục thời gian. Nếu chỉ có một nhãn câu chữ toàn clip, có thể giữ nguyên transcript khi người nghe vẫn hiểu cùng nội dung.

Nên chọn độ mạnh dựa trên **dải SNR, thiết bị, tần số lấy mẫu và môi trường triển khai**. Không xem phép biến đổi “giữ nhãn” khi nghe không còn đủ tín hiệu để nhận biết.

### 7.1. Vì sao masking spectrogram không tương đương nhiễu waveform?

Nhiễu waveform làm thay đổi tín hiệu ở **miền thời gian** và lan tới nhiều ô tần số sau biến đổi phổ. Mask spectrogram lại đặt một vùng đặc trưng phổ về giá trị đặc biệt, nhằm buộc encoder dùng ngữ cảnh khác. Chúng có thể tạo hai kiểu áp lực điều chuẩn khác nhau; có thể thử cả hai nhưng cần ghi **thứ tự** và mức độ biến đổi.

## 8. Văn bản: thay đổi token có thể làm thay đổi nhãn tức thì

Với ảnh tự nhiên, một chút nhiễu pixel thường không làm ảnh từ “mèo” thành “chó”. Với văn bản, **thêm hoặc bớt đúng một token** đã có thể đảo nghĩa câu.

Ví dụ trong phân loại tình trạng thanh toán:

- “Đơn hàng **đã** được thanh toán.”
- “Đơn hàng **chưa** được thanh toán.”

Nếu áp dụng xóa từ ngẫu nhiên rồi giữ nhãn, mẫu có thể thành câu của lớp đối nghịch. Vì thế augmentation trên văn bản phải hướng tới **tương đương ngữ nghĩa theo nhiệm vụ**, không chỉ thay đổi bề mặt câu.

| Kỹ thuật | Giả định điều chuẩn | Cần bảo vệ |
| --- | --- | --- |
| Paraphrase có kiểm duyệt | Diễn đạt khác nhau nhưng cùng ý nghĩa/nhãn | Phủ định, định lượng, chủ thể, thời gian |
| Back-translation | Đường vòng qua ngôn ngữ khác giữ nội dung | Thuật ngữ chuyên ngành, quan hệ logic |
| Mô phỏng lỗi gõ | Mô hình chịu lỗi nhập liệu thông thường | Tên riêng, mã hàng, con số |
| Thay từ đồng nghĩa theo ngữ cảnh | Không phụ thuộc đúng một biểu thức | Từ có nhiều nghĩa, thành ngữ, sắc thái cảm xúc |
| Token masking/deletion | Học biểu diễn từ ngữ cảnh còn lại | Token quyết định nhãn hoặc span |
| Contrastive views | Hai view có cùng nhãn/ý định là cặp dương | Semantic drift, false positives |

**Phân biệt nhiệm vụ:** trong masked-language-model pretraining, token bị che và **target dự đoán token** được định nghĩa theo cơ chế pretraining. Đó không đồng nghĩa với việc che tùy ý token trong **supervised sentiment classification** và giữ nguyên nhãn cảm xúc.

Với Named Entity Recognition, thêm/xóa token còn làm đổi **độ dài, căn chỉnh span và BIO tags**. Với question answering, paraphrase có thể làm thay vị trí đáp án và phải kiểm tra câu trả lời đúng. Một bộ kiểm tra tự động về semantic similarity chỉ cung cấp **ước lượng**, không phải chứng minh mọi nhãn được bảo toàn.

## 9. Chuỗi thời gian: giữ trật tự nhân quả và quy tắc dự báo

Với chuỗi \(X_{1:T}\), cần phân biệt bài toán **phân loại toàn chuỗi**, **phát hiện bất thường tại thời điểm** và **dự báo tương lai**. Cùng phép dịch/cắt/warping có thể tạo invariance hợp lệ trong phân loại hành động, nhưng gây rò rỉ hoặc sai nhãn trong forecasting.

| Phương pháp | Có thể giúp điều chuẩn | Điều kiện phải kiểm tra |
| --- | --- | --- |
| Jitter nhỏ theo nhiễu cảm biến | Chống phụ thuộc vào nhiễu đo | Nhiễu không che mất bất thường nhỏ |
| Scaling/offset có cơ sở | Chống lệch hiệu chuẩn | Target không phụ thuộc thang đo hoặc phải biến đổi tương ứng |
| Crop/cửa sổ dịch | Vị trí hành động trong clip không quan trọng | Không cắt mất event; cập nhật frame label/horizon |
| Time warping | Tốc độ thực hiện có thể biến đổi | Không phá nhân quả, thời lượng nhãn hoặc seasonality quyết định |
| Frequency perturbation | Chu kỳ có sai số thiết bị | Không đổi tín hiệu phổ gắn với nhãn |
| MixUp theo chuỗi | Tạo nội suy trong miền được định nghĩa | Không trộn hai chế độ hoặc target không thể xảy ra |

### 9.1. Rò rỉ thông tin tương lai

Giả sử từ các quan sát \(x_{t-L+1},\ldots,x_t\), mô hình dự báo \(y_{t+1}\). Nếu augmentation “dịch cửa sổ” khiến \(x_{t+1}\) nằm trong input nhưng vẫn giữ target \(y_{t+1}\), mô hình được thấy thông tin của tương lai.

Một pipeline đúng phải:

1. Chia train/validation/test theo **thời gian** và xử lý cửa sổ chồng lắp tránh rò rỉ.
2. Xác định **prediction origin** và **forecast horizon** trước augmentation.
3. Không lấy thống kê trung bình/độ lệch chuẩn từ giai đoạn validation/test để fit scaler train.
4. Khi biến đổi đầu vào có ảnh hưởng đến target, biến đổi **cả target theo quy tắc vật lý** hoặc không dùng phép biến đổi.
5. Kiểm tra mọi feature có sẵn đúng thời điểm dự báo, kể cả đặc trưng cập nhật trễ.

Ví dụ tăng biên độ đầu vào lên 10% mà giữ nguyên target giá trị tương lai có thể **bất hợp lý** nếu cả chuỗi được đo cùng đơn vị và phép scale ảnh hưởng quy luật cần dự báo. Nếu nhiệm vụ chỉ phân loại “hoạt động đi bộ hay chạy bộ” mà biên độ cảm biến thay đổi do thiết bị, một mức scale nhẹ được kiểm chứng có thể hợp lệ.

## 10. Đồ thị: giữ topology và ngữ nghĩa quan hệ

Đồ thị có nút \(V\), cạnh \(E\), đặc trưng nút/cạnh và nhãn có thể nằm ở cấp nút, cạnh hoặc toàn đồ thị.

| Phép augmentation | Mục tiêu | Nguy cơ hoặc điều kiện |
| --- | --- | --- |
| Hoán vị chỉ số nút | Không phụ thuộc vào thứ tự lưu nút | Phải hoán vị đồng bộ node features, edges và node labels |
| Node-feature masking | Chịu thiếu một số đặc trưng | Không xóa đặc trưng quyết định nhãn |
| Edge dropout | Chịu lỗi/thiếu cạnh | Phá tính liên thông, chu trình, liên kết hóa học |
| Subgraph sampling | Học view cục bộ, tăng quy mô | View phải giữ tín hiệu nhãn phù hợp |
| Perturb trọng số cạnh | Chịu nhiễu đo quan hệ | Không vi phạm giới hạn vật lý hoặc làm đổi cấu trúc có ý nghĩa |
| Contrastive graph views | Hai view của cùng graph là cặp dương | Hai view có thể không giữ cấu trúc quyết định nhãn |

**Ví dụ:** với phân loại đồ thị “có chu trình hay không”, xóa một cạnh quan trọng có thể làm **mất chu trình** và đảo nhãn. Với phân tử, xóa liên kết có thể tạo cấu trúc hóa học không hợp lệ. Do đó, edge dropout không phải phép điều chuẩn giữ nhãn mặc định.

Một dạng biến đổi cấu trúc an toàn hơn với nhiều nhiệm vụ là **chỉ đổi cách đánh số nút**. Với ma trận hoán vị \(P\):

\[
A'=PAP^\top,\quad X'=PX.
\]

Nếu nhãn là graph-level và không phụ thuộc ID nút, ta kỳ vọng \(f(A',X')=f(A,X)\). Với node-level, đầu ra phải được **hoán vị tương ứng**. Đây là tính chất của biểu diễn đồ thị, không phải lời bảo đảm rằng mọi mô hình GNN tự động thỏa nếu việc mã hóa ID/position được thiết kế không phù hợp.

## 11. Mức độ và xác suất: thiết kế policy có thể kiểm chứng

Một policy không chỉ là danh sách tên phép biến đổi. Cần ghi:

| Thuộc tính | Ví dụ | Tại sao quan trọng? |
| --- | --- | --- |
| Xác suất \(p\) | Flip với \(p=0.5\) | Quyết định tần suất nhìn thấy view biến đổi |
| Độ mạnh \(s\) | Gain ảnh từ 0,9 tới 1,1 | Phân biệt nhiễu nhẹ và phá thông tin nhãn |
| Thứ tự | Crop rồi color jitter | Kết quả khác jitter trước rồi crop |
| Phạm vi | Chỉ train, chỉ một số lớp hoặc cảm biến | Chống tác dụng phụ/selection bias |
| Đồng bộ nhãn | Flip ảnh và mask cùng phép | Giữ alignment |
| Random generator | Seed/worker RNG | Cho phép tái hiện thí nghiệm |
| Quy tắc loại mẫu | Crop không đủ foreground bị loại | Có thể làm phân bố lớp train thay đổi |
| Giới hạn nguồn | Chỉ augment sau group split | Tránh rò rỉ bản sao vào evaluation |

Một chính sách quá mạnh có thể làm train loss tăng nhưng validation không cải thiện. Một chính sách yếu có thể không tạo đủ đa dạng hữu ích. Để phân biệt, thử **ablation** với các mức \(p\) và \(s\), không thay đồng thời augmentation, optimizer, batch size và kiến trúc.

### 11.1. Online augmentation so với offline augmentation

**Online**: biến đổi khi dữ liệu được lấy trong từng epoch. Có khả năng sinh view mới qua nhiều lần học và thường không phải lưu toàn bộ bản sao.

**Offline**: sinh trước một tập biến thể rồi lưu trên đĩa. Thuận tiện kiểm tra và dùng lại, nhưng có chi phí lưu trữ và tập biến thể hữu hạn.

Cả hai phải tuân thủ: chia train/validation/test trước từ mẫu/nhóm gốc, không dùng bản augmented của cùng mẫu ở cả train và test, và không “fit” tham số phép biến đổi từ dữ liệu test.

## 12. Pipeline thực hành: tách điều chuẩn khỏi đánh giá

~~~mermaid
flowchart TD
    D["Dữ liệu gốc, nhãn, ID và nhóm"] --> S["Split theo mẫu, nhóm hoặc thời gian"]
    S --> TR["Train"]
    S --> VA["Validation"]
    S --> TE["Test độc lập"]
    TR --> F["Fit thống kê / vocabulary từ train"]
    F --> A["Áp dụng augmentation ngẫu nhiên hợp lệ"]
    A --> P1["Tiền xử lý cố định"]
    VA --> P2["Tiền xử lý cố định từ train, không random augmentation"]
    TE --> P3["Tiền xử lý cố định từ train, không random augmentation"]
    P1 --> M["Huấn luyện model"]
    M --> V["Chọn policy + checkpoint bằng validation"]
    P2 --> V
    V --> C["Chốt lựa chọn"]
    C --> E["Đánh giá test theo giao thức đã chốt"]
    P3 --> E
~~~

**Giữ nhất quán giữa train và validation/test** không có nghĩa áp dụng cùng random augmentation ở cả ba tập. Thông thường:

- Train dùng phép biến đổi ngẫu nhiên, rồi các phép tiền xử lý cần thiết cho model.
- Validation/test chỉ dùng phép biến đổi **xác định** (ví dụ resize, tokenize, chuẩn hóa theo thống kê train).
- Nếu cố tình dùng **test-time augmentation (TTA)**, phải mô tả riêng cách gộp dự đoán và chi phí inference, và không chọn chính sách dựa trên test nhiều lần.

### 12.1. Các kiểm thử không nên bỏ qua

Trước huấn luyện dài, lấy một batch gốc và nhiều view augmented để kiểm tra:

- Shape, dtype, range, finite values.
- Nhãn có còn đúng không; nếu tương biến, label/box/keypoint/timestamp có khớp không.
- Tỷ lệ foreground, token quan trọng, sự kiện âm thanh hoặc cạnh đồ thị sau biến đổi.
- Phân bố theo lớp và nhóm có bị lệch do quy tắc loại mẫu.
- Độ ngẫu nhiên giữa các DataLoader workers và khả năng tái hiện theo seed.
- Có điểm rò rỉ thông tin validation/test nào đi vào augmentation, sampling hoặc preprocessing hay không.

Không nên xem **restart notebook và chạy lại thành công** là đủ chứng minh augmentation đúng về ngữ nghĩa.

## 13. Thí nghiệm PyTorch: điều chuẩn để giảm lệ thuộc vào đặc trưng phụ

Ví dụ này cố tình tạo một **đặc trưng tín hiệu** và một **đặc trưng gây nhiễu có tương quan giả**. Trong train, đặc trưng phụ thường đi cùng nhãn; ở miền triển khai nó đổi quan hệ. Mục đích là xem augmentation làm giảm việc học một shortcut dễ nhưng không bền vững như thế nào.

### 13.1. Thiết lập có kiểm soát

Một mẫu có hai đặc trưng:

\[
x=(x_{\mathrm{signal}},x_{\mathrm{nuisance}}),\qquad y\in\{0,1\}.
\]

- \(x_{\mathrm{signal}}\) có tín hiệu về \(y\), nhiễu vừa phải, tương đối ổn định giữa các split.
- \(x_{\mathrm{nuisance}}\) tương quan mạnh với \(y\) ở train/validation cùng phân phối (**IID**), nhưng **đảo tương quan** trong validation/test shifted. Đây là mô phỏng điều kiện camera, nguồn dữ liệu hoặc cảm biến thay đổi; không đại diện cho mọi ứng dụng.
- Baseline giữ input gốc; augmented run **thay ngẫu nhiên nuisance bằng nhiễu độc lập** với xác suất \(p=0{,}8\) **chỉ trong train**, không thay nhãn vì trong dữ liệu tổng hợp này \(y\) được xác định trước và nuisance được thiết kế không mang ý nghĩa nhãn.
- Kiến trúc, optimizer, weight decay, split, số bước, seed khởi tạo và cách shuffle được giữ chung.
- Chọn **checkpoint theo validation shifted loss** của từng run. **Test shifted** được đánh giá sau khi chốt; không dùng test để tuning.

Đây là một bài toán đã biết cấu trúc dữ liệu, có mục đích minh họa **cơ chế điều chuẩn theo biến thiên miền**. Trong bài toán thật, phải chứng minh nuisance thật sự không quyết định nhãn trước khi xóa hoặc thay nó.

### 13.2. Code PyTorch hoàn chỉnh chạy trên CPU

~~~python
import copy

import torch
import torch.nn.functional as F
from torch import nn


def make_split(n: int, seed: int, nuisance_sign: float):
    g = torch.Generator().manual_seed(seed)
    y = torch.randint(0, 2, (n,), generator=g)
    s = 2.0 * y.float() - 1.0

    # Feature có tín hiệu thật; phân phối không đổi qua split.
    x_signal = 1.1 * s + 0.45 * torch.randn(n, generator=g)

    # Feature phụ có tương quan giả và có thể đảo chiều.
    x_nuisance = (
        nuisance_sign * 2.0 * s
        + 0.5 * torch.randn(n, generator=g)
    )
    x = torch.stack([x_signal, x_nuisance], dim=1)
    return x, y


def make_model(seed: int):
    torch.manual_seed(seed)
    return nn.Sequential(
        nn.Linear(2, 32),
        nn.ReLU(),
        nn.Linear(32, 2),
    )


@torch.no_grad()
def evaluate(model, data):
    model.eval()
    x, y = data
    logits = model(x)
    return {
        "loss": F.cross_entropy(logits, y).item(),
        "accuracy": (logits.argmax(dim=1) == y).float().mean().item(),
    }


train_data = make_split(1024, seed=11, nuisance_sign=+1.0)
val_iid = make_split(256, seed=12, nuisance_sign=+1.0)
val_shift = make_split(256, seed=13, nuisance_sign=-1.0)
test_shift = make_split(256, seed=14, nuisance_sign=-1.0)


def train_once(augment_probability: float, model_seed: int = 42):
    assert 0.0 <= augment_probability <= 1.0
    x_train, y_train = train_data

    model = make_model(model_seed)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=0.01, weight_decay=0.0
    )
    shuffle_rng = torch.Generator().manual_seed(500)
    augment_rng = torch.Generator().manual_seed(600)

    best_val_loss = float("inf")
    best_weights = None
    best_epoch = None

    for epoch in range(1, 31):
        model.train()
        order = torch.randperm(len(y_train), generator=shuffle_rng)

        for ids in order.split(64):
            xb = x_train[ids].clone()
            yb = y_train[ids]

            # Chỉ can thiệp vào nuisance feature của TRAIN.
            mask = (
                torch.rand(xb.shape[0], generator=augment_rng)
                < augment_probability
            )
            independent_noise = torch.randn(
                xb.shape[0], generator=augment_rng
            )
            xb[mask, 1] = independent_noise[mask]

            logits = model(xb)
            loss = F.cross_entropy(logits, yb)

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        # Chọn checkpoint theo validation shifted đã định trước.
        value = evaluate(model, val_shift)["loss"]
        if value < best_val_loss:
            best_val_loss = value
            best_weights = copy.deepcopy(model.state_dict())
            best_epoch = epoch

    assert best_weights is not None
    model.load_state_dict(best_weights)
    return model, best_epoch


# So sánh hai chính sách xác định trước, cùng cấu trúc và seed.
baseline, baseline_epoch = train_once(augment_probability=0.0)
augmented, augmented_epoch = train_once(augment_probability=0.8)

for name, model, best_epoch in [
    ("baseline", baseline, baseline_epoch),
    ("augmented", augmented, augmented_epoch),
]:
    print(
        name, "best_epoch", best_epoch,
        "val_iid", evaluate(model, val_iid),
        "val_shift", evaluate(model, val_shift),
    )

# Chỉ đọc test SAU khi cả hai mô hình và policy đã được chốt.
print("baseline_test", evaluate(baseline, test_shift))
print("augmented_test", evaluate(augmented, test_shift))
~~~

**Các điểm kiểm tra quan trọng:**

1. Hai lần chạy **cùng model_seed=42** và cùng shuffle RNG seed, nên kiểm soát được những khác biệt do khởi tạo và thứ tự mẫu. Dữ liệu train/validation/test được tạo bởi seed riêng, không đổi giữa các nhánh.
2. **augment_probability** chỉ tác động train, với **weight_decay=0** nhằm giảm một yếu tố gây nhiễu khi giải thích ảnh hưởng của augmentation.
3. Model chọn checkpoint bằng **validation shifted**, vì mục tiêu đã xác định là khả năng chịu dịch chuyển của nuisance. Nếu chỉ có validation IID mà không có tín hiệu triển khai, việc chọn policy mạnh dựa trên shifted test sẽ là sai giao thức.
4. **Test shifted** được in cuối, sau khi phương pháp và checkpoint đã cố định. Không được chạy nhiều giá trị \(p\), xem test rồi chọn \(p\) tốt nhất.
5. Không có **một số accuracy mặc định được tuyên bố** trong bài: kết quả phải do người học chạy và ghi lại. Ví dụ chạy trên CPU, không đòi hỏi dataset ngoài. PyTorch và phiên bản môi trường cần được ghi trong báo cáo nếu muốn tái lập.
6. Cần lặp **nhiều model_seed** và có thể dùng nhiều split để kết luận chắc chắn hơn. Một seed và một kiểu đảo nuisance chỉ cho thấy một hiện tượng trong thiết lập mô phỏng.

### 13.3. Phân tích kết quả mong đợi và các ngoại lệ

Trên train, nuisance rất dễ dự đoán nhãn, vì vậy một mô hình **không augmentation** có thể nhanh chóng khai thác nó. Khi shifted validation/test đảo tương quan nuisance, mô hình này có thể thất bại.

Khi **thường xuyên thay nuisance bằng nhiễu độc lập**, mô hình có động cơ dựa nhiều hơn vào **signal feature**. Nếu điều này xảy ra, ta kỳ vọng:

- Baseline có thể cho **validation IID tốt** nhưng **validation shifted kém**.
- Mô hình augmented có thể giữ hiệu quả trên shifted tốt hơn baseline.
- Hiệu quả IID có thể giảm nhẹ hoặc không, do augmentation làm yếu một shortcut vốn có ích trên IID.
- Nếu noise/độ mạnh không hợp lý, hoặc mô hình không học được signal, augmentation vẫn có thể làm kết quả xấu đi.

**Đây là giả thuyết để kiểm chứng, không phải kết quả đã đo.** Không ghi giả thuyết thành kết luận thực nghiệm trước khi chạy code.

## 14. Đánh giá điều chuẩn đúng cách: không chỉ một số accuracy

### 14.1. So sánh đường học và khoảng cách tổng quát hóa

Với mỗi run, nên ghi:

- **Train loss có augmentation**: các batch view biến đổi, thể hiện bài toán huấn luyện đang khó đến đâu.
- **Train-eval loss trên dữ liệu gốc**: đo mô hình trên train ở eval mode với phép xử lý xác định, giúp so cùng định nghĩa giữa các chính sách.
- **Validation IID và validation shifted** nếu hai loại dữ liệu có ý nghĩa với mục tiêu.
- **Metric chính của nhiệm vụ**: accuracy/F1, WER, MAE, Recall@K, NDCG, Dice, mAP..., tùy bài toán.
- **Loss/metric theo nhóm**: ánh sáng, giọng nói, loại thiết bị, mức nhiễu, chiều dài chuỗi, bậc nút.
- **Thời gian mỗi epoch và throughput**: augmentation có thể tăng CPU bottleneck, latency và chi phí dữ liệu.
- **Biến thiên qua seed**: không kết luận từ một run may mắn.

Chú ý: nếu train loss có augmentation khác định nghĩa với validation loss không augmentation, **lấy hiệu hai số trực tiếp** có thể gây hiểu nhầm. Khi phân tích generalization gap, hãy đo cả train và validation theo **cùng loss/eval protocol**.

### 14.2. Bảng số liệu giả định để luyện đọc

Các con số sau **hoàn toàn giả định**, chỉ phục vụ bài tập diễn giải; chúng **không phải kết quả từ code mục 13**.

| Chính sách | Train-eval accuracy ↑ (%) | Validation IID ↑ (%) | Validation shifted ↑ (%) | Chi phí train/epoch ↓ |
| --- | ---: | ---: | ---: | ---: |
| Không augmentation | 99,5 | 98,8 | 62,0 | 24 s |
| Augmentation nhẹ (\(p=0.3\)) | 99,0 | 98,0 | 79,0 | 26 s |
| Augmentation vừa (\(p=0.8\)) | 97,5 | 96,5 | **92,0** | 29 s |
| Augmentation quá mạnh | 80,0 | 79,5 | 78,0 | 29 s |

Giải thích bảng:

1. Nhánh \(p=0.8\) có validation shifted **cao hơn baseline 30 điểm phần trăm** (\(92-62\)), nhưng IID giảm **2,3 điểm phần trăm** (\(98,8-96,5\)). Đây là sự đánh đổi giữa hai miền.
2. Policy quá mạnh làm giảm cả train-eval và validation; có thể đã xóa nhiều thông tin có ích hoặc làm mô hình underfit. **Cần kiểm tra** mẫu augmented và cấu hình thật trước khi khẳng định nguyên nhân.
3. Chi phí tăng từ 24 s lên 29 s/epoch. Nếu ứng dụng giới hạn thời gian huấn luyện, phải xét **hiệu quả theo ngân sách**, không chỉ accuracy cuối.
4. Một bảng một lần chạy không chứng minh hiệu quả có ý nghĩa thống kê. Cần nhiều seed, thống kê bất định và kiểm tra trên các kiểu shift thực tế.
5. Khi lựa chọn policy theo shifted validation, không được dùng kết quả shifted test để chỉnh tiếp \(p\) rồi vẫn gọi đó là test độc lập.

### 14.3. Ablation: phải tách tác động của từng thành phần

Một thiết kế tối thiểu nên có:

| Nhánh | Augmentation | Weight decay | Dropout | Mục tiêu kiểm tra |
| --- | --- | --- | --- | --- |
| A | Không | Cố định | Cố định | Baseline |
| B | Có (mức 1) | Như A | Như A | Hiệu ứng của augmentation |
| C | Có (mức 2) | Như A | Như A | Độ mạnh/tần suất |
| D | Như B | Thay đổi có kiểm soát | Như A | Tương tác augmentation–weight decay |
| E | Như B | Như A | Thay đổi có kiểm soát | Tương tác augmentation–dropout |

Không nên vừa tăng augmentation, vừa thêm dropout, vừa đổi optimizer rồi kết luận mọi cải thiện do augmentation. Nếu muốn tìm cấu hình cuối tối ưu, việc tuning nhiều chiều có thể hợp lý; nhưng **kết luận về nguyên nhân** cần ablation tách biệt.

### 14.4. Nhiều seed và độ bất định

Giả sử metric của \(R\) lần chạy độc lập là \(m_1,\ldots,m_R\). Báo trung bình và độ lệch chuẩn mẫu:

\[
\bar m=\frac1R\sum_{r=1}^{R}m_r,\qquad
s=\sqrt{\frac{1}{R-1}\sum_{r=1}^{R}(m_r-\bar m)^2},\ R\ge2.
\]

**Mean ± SD không phải mặc định là khoảng tin cậy 95%.** Khi so hai chính sách trên cùng split, có thể dùng cùng seed khởi tạo theo cặp để kiểm soát ngẫu nhiên; nhưng để suy rộng sang dữ liệu mới, cần cân nhắc sự phụ thuộc theo nhóm và các split khác. Báo rõ số seed, số split và đơn vị độc lập.

## 15. Các lỗi thường gặp khi xem augmentation là điều chuẩn

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| “Tạo thêm 10 bản sao, vậy có 10 lần dữ liệu độc lập” | Các bản sao cùng nguồn; đánh giá và thống kê sai | Giữ ID gốc/nhóm; split trước augmentation |
| Cứ thấy train loss cao hơn là augmentation kém | Train trên bài toán khó hơn và loss đo khác | So train-eval/validation cùng protocol |
| Tạo ảnh, âm thanh hoặc văn bản **đổi nghĩa** nhưng giữ nhãn | Gây label noise có hệ thống | Kiểm tra invariance theo nhiệm vụ; biến đổi nhãn khi cần |
| Random augment validation/test mà không định nghĩa TTA | Metric trở nên nhiễu, không nhất quán | Eval xác định; TTA có protocol riêng |
| Fit scaler/tokenizer trên toàn dataset | Rò rỉ thống kê và cấu trúc test | Fit trên train, transform các split khác |
| Thêm dropout và weight decay đồng thời với augmentation | Không quy được nguyên nhân cải thiện | Ablation tách từng yếu tố |
| Chọn độ mạnh augmentation theo test | Test mất tính độc lập | Chọn theo validation; test dùng sau khi chốt |
| Augmentation làm mất tổn thương nhỏ/sự kiện hiếm | Model học bỏ qua tín hiệu nhãn quan trọng | Kiểm tra per-class/per-size metric và ví dụ sau biến đổi |
| Xóa cạnh hoặc đảo thời gian tùy ý | Thay đổi nhãn cấu trúc hoặc tương lai | Ràng buộc topology/causal horizon theo nhiệm vụ |
| Không log seed/phiên bản transform | Khó tái lập, khó phân tích lỗi | Lưu policy, p, strength, order, version và RNG |
| Chỉ đo trên phân phối IID | Không biết có bền với shift nào | Chọn nhóm/shift hợp lệ từ yêu cầu triển khai và đánh giá riêng |
| Augmentation quá nặng làm giảm mọi metric | Tăng bias, mô phỏng điều kiện không có thật | Giảm độ mạnh hoặc bỏ phép biến đổi, thử chính sách khác |

## 16. Bài thực hành và tự đối chiếu

### 16.1. Đề bài

1. Với \(f_w(x)=w^\top x+b\), squared loss và nhiễu \(\varepsilon\) độc lập, zero mean, covariance \(\sigma^2I\), viết kỳ vọng loss khi thay \(x\) bằng \(x+\varepsilon\). Hạng nào giống regularization?
2. Một bệnh viện có 1.000 ảnh từ 200 bệnh nhân, tạo 5 ảnh augmented cho mỗi ảnh rồi mới chia ngẫu nhiên 80/20. Vì sao validation có thể lạc quan? Sửa quy trình như thế nào?
3. Ảnh phân đoạn có mask của tổn thương nhỏ. Nhóm dùng flip ngang và color jitter. Phép nào cần áp dụng cho mask? Nếu crop mất toàn bộ tổn thương nhưng giữ nhãn “có tổn thương”, sai ở đâu?
4. Một mô hình nhận dạng nốt nhạc áp dụng random pitch shift nhưng giữ nhãn nốt cũ. Phép biến đổi có tạo regularization hợp lệ không?
5. Với văn bản “Đơn hàng **chưa** được thanh toán”, xóa từ “chưa” rồi giữ nhãn “chưa thanh toán”. Hãy giải thích vì sao chính sách này có thể làm mô hình tệ hơn.
6. Một mô hình dự báo \(y_{t+1}\) dùng cửa sổ tới \(t\). Augmentation dịch đầu vào tới \(t+1\) nhưng không đổi target. Điều gì bị vi phạm?
7. Một mô hình graph-level dự đoán “có chu trình” dùng edge dropout. Vì sao xóa một cạnh có thể làm sai nhãn, trong khi hoán vị đồng bộ ID nút thường không đổi nhãn?
8. Trong bảng giả định mục 14, mức \(p=0.8\) cải thiện shifted accuracy bao nhiêu **điểm phần trăm** và giảm IID accuracy bao nhiêu điểm so với baseline?
9. Một run có training loss augmented = 0,8 và validation loss = 0,5, trong khi baseline có train loss = 0,2 và validation loss = 0,7. Có thể kết luận augmentation overfit hơn vì training loss cao không? Cần thêm phép đo nào?
10. Một nhóm thêm augmentation, dropout=0,5, weight decay mạnh và thay optimizer cùng lúc; validation tăng 1 điểm. Có đủ cơ sở nói augmentation mang lại 1 điểm đó không?
11. Trong ví dụ PyTorch, vì sao **nuisance feature** được thay bằng nhiễu mà nhãn không đổi? Có được tự áp dụng phép này cho màu của mọi ảnh y khoa không?
12. Một chính sách cải thiện accuracy chung nhưng recall của lớp hiếm giảm mạnh. Nhóm nên báo cáo, kiểm tra và xử lý điều gì trước khi triển khai?

### 16.2. Tự đối chiếu

1. \(\mathbb E[(w^\top(x+\varepsilon)+b-y)^2]=(w^\top x+b-y)^2+\sigma^2\|w\|_2^2\). Hạng sau là điều chuẩn \(L_2\) trên trọng số trong **những giả định đã nêu**, không phải kết luận tổng quát cho mọi mạng/loss.
2. Các bản augmented của **cùng ảnh/bệnh nhân** có thể nằm ở cả train và validation, khiến evaluation không độc lập. Chia theo **bệnh nhân** trước, sau đó augment **chỉ train**, giữ validation/test từ nhóm độc lập.
3. Flip phải đồng bộ ảnh–mask; color jitter chỉ tác động ảnh. Nếu crop làm mất tổn thương nhưng vẫn gán nhãn “có tổn thương” cho crop, nhãn trở thành không khớp với nội dung.
4. Không mặc nhiên hợp lệ. Pitch shift đổi cao độ/nốt; phải cập nhật nhãn chính xác hoặc loại bỏ phép biến đổi.
5. Từ “chưa” đảo ý nghĩa trạng thái; giữ nhãn cũ tạo mẫu sai nhãn và khuyến khích mô hình bỏ qua tín hiệu quyết định lớp.
6. Vi phạm **ranh giới thông tin tại thời điểm dự báo**, đưa future input vào mô hình (data leakage).
7. Edge dropout có thể phá chu trình; nhãn “có chu trình” có thể chuyển thành “không”. Hoán vị chỉ đổi cách đánh số nút, giữ cấu trúc và graph-level label nếu cập nhật mọi tensor đồng bộ.
8. Shifted accuracy tăng \(92-62=30\) **điểm phần trăm**; IID accuracy giảm \(98{,}8-96{,}5=2{,}3\) **điểm phần trăm**.
9. **Không.** Augmentation làm train khó hơn và hai loss có thể đo trên đầu vào khác nhau. Cần train-eval loss trên **dữ liệu gốc**, validation theo cùng loss/eval protocol, metric chính và nhiều seed.
10. **Không đủ.** Bốn yếu tố cùng thay đổi; cần các nhánh ablation, giữ các yếu tố còn lại cố định và đo độ biến thiên.
11. Trong **mô phỏng**, nhãn tạo từ biến ẩn và nuisance được khai báo không quyết định nhãn. Với ảnh y khoa thật, màu hoặc intensity có thể mang tín hiệu bệnh lý; phải có kiểm chứng chuyên môn và nhãn trước khi thay.
12. Báo accuracy **và** recall theo lớp, xem confusion matrix, các mẫu augmented của lớp hiếm, mức độ/cường độ và quy tắc sampling. Chỉ triển khai sau khi đánh giá tradeoff theo mức độ quan trọng của lỗi.

## 17. Checklist khi dùng augmentation để điều chuẩn

- [ ] Đã xác định mục tiêu tổng quát hóa: IID, shifted domain, nhiễu cảm biến hay nhóm khó.
- [ ] Phân biệt được bất biến, tương biến và những trường hợp cần đổi nhãn.
- [ ] Các phép biến đổi bảo toàn thông tin quyết định nhãn của từng miền dữ liệu.
- [ ] Đã split theo đơn vị độc lập trước augmentation, có tính đến nhóm, thời gian và near duplicates.
- [ ] Preprocessing được fit **chỉ trên train**; validation/test không dùng random train augmentation.
- [ ] Chính sách lưu đủ xác suất, độ mạnh, thứ tự, seed, thư viện và quy tắc cập nhật nhãn.
- [ ] Có kiểm tra trực quan/âm thanh/ngữ nghĩa/cấu trúc cho các view augmented.
- [ ] Đã đối chiếu train loss augmented với train-eval và validation/test đúng định nghĩa.
- [ ] Có baseline, ablation theo policy strength và kiểm tra tương tác với dropout/weight decay.
- [ ] Có nhiều seed và metric theo nhóm/lớp hiếm; đo thời gian, bộ nhớ, throughput.
- [ ] Không chọn policy theo test hoặc suy rộng từ một bộ dữ liệu tổng hợp sang mọi miền.
- [ ] Kết luận “augmentation có tác dụng điều chuẩn” được gắn với **giả định bảo toàn nhãn và bằng chứng đo được**.

**Kết luận:** Data augmentation không chỉ làm tăng số tensor đầu vào; nó chủ động đưa vào một **giả định về biến thiên nào nên được bỏ qua và biến thiên nào cần phản ánh trong nhãn**. Khi đúng giả định, augmentation có thể làm giảm phụ thuộc vào shortcut, giảm overfitting và tăng độ bền của mạng nơ-ron. Khi sai giả định, nó có thể phá thông tin và tạo label noise. Vì vậy, lựa chọn augmentation phải bắt đầu từ **ngữ nghĩa của từng miền dữ liệu**, sau đó mới tới phép biến đổi, công thức loss và thí nghiệm kiểm chứng tổng quát hóa.
