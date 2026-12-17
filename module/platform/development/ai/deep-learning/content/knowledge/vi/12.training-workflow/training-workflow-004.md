# Kiểm tra mô hình có thể overfit tập dữ liệu rất nhỏ trước khi mở rộng

Trước khi dành hàng giờ huấn luyện trên hàng trăm nghìn ảnh, hàng triệu token hoặc đồ thị lớn, hãy thực hiện một kiểm tra đơn giản: **mô hình có thể ghi nhớ một tập con rất nhỏ của dữ liệu huấn luyện hay không?** Ta cố ý lặp đi lặp lại trên cùng vài mẫu, tạm tắt những yếu tố ngẫu nhiên không cần thiết và quan sát loss cùng metric trên chính tập con đó.

Nếu mô hình đủ năng lực nhưng không thể làm loss giảm rõ rệt hoặc không thể dự đoán đúng các mẫu đã nhìn thấy nhiều lần, có thể pipeline dữ liệu, nhãn, loss, gradient hoặc vòng lặp tối ưu đang có lỗi. Phát hiện sớm những lỗi này giúp tránh mở rộng một quy trình chưa hoạt động.

Bài học thuộc chương **Quy trình huấn luyện** của mô-đun **AI_DEEP_LEARNING**. Quy trình sanity check này áp dụng cho mạng nơ-ron xử lý **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, trước khi mở rộng dữ liệu, kiến trúc hoặc ngân sách tính toán.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của phép thử overfit một tập con nhỏ và phân biệt nó với đánh giá khả năng khái quát.
2. Chọn một tập con huấn luyện có nhãn hợp lệ, đại diện đủ các lớp cần kiểm tra và cố định các mẫu giữa các bước.
3. Thiết lập phép thử với tiền xử lý xác định, không augmentation ngẫu nhiên, loss và optimizer phù hợp.
4. Kiểm tra forward, gradient, tham số có được cập nhật và metric trên chính tập con.
5. Chẩn đoán lỗi khi loss không giảm, accuracy không tăng hoặc kết quả giữa chế độ train/eval khác nhau.
6. Điều chỉnh quy trình cho BatchNorm, Dropout, dữ liệu chuỗi, ảnh, âm thanh và đồ thị.
7. Chỉ mở rộng sang toàn bộ dữ liệu sau khi phép thử nhỏ đạt tiêu chí đã định.

## 2. Vì sao cần overfit một tập con nhỏ?

Một mô hình học có giám sát thường được kỳ vọng tìm được tham số để giảm sai số trên dữ liệu huấn luyện. Với một tập con rất nhỏ, nếu:

- Mô hình có đủ năng lực biểu diễn.
- Nhãn nhất quán và dữ liệu được đọc đúng.
- Hàm loss khớp với dạng đầu ra và nhãn.
- Gradient truyền tới các tham số cần học.
- Optimizer thực sự cập nhật các tham số.
- Không có regularization hoặc augmentation mạnh cản trở việc ghi nhớ.

thì mô hình thường có thể **fit rất sát** tập con đó sau đủ số bước.

Đây là phép thử chức năng của toàn bộ đường đi:

~~~text
Dữ liệu
  → tiền xử lý
  → mô hình
  → loss
  → gradient
  → optimizer
  → dự đoán
~~~

Nếu một mắt xích sai, huấn luyện trên tập lớn có thể chỉ làm tiêu tốn thêm tài nguyên mà không giúp xác định nguyên nhân.

### 2.1. Điều gì được kiểm tra?

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đọc dữ liệu | Mô hình nhận đúng tensor, shape, dtype và giá trị chưa? |
| Nhãn | Nhãn có đúng chỉ số, đúng mapping và nhất quán với mẫu chưa? |
| Tiền xử lý | Ảnh, âm thanh, văn bản hoặc chuỗi có bị biến đổi ngoài ý muốn không? |
| Forward | Đầu ra có shape và miền giá trị phù hợp với loss không? |
| Loss | Loss có hữu hạn và thay đổi khi dự đoán thay đổi không? |
| Backward | Gradient có tồn tại, hữu hạn và đi tới tham số cần học không? |
| Optimizer | Tham số có thực sự thay đổi sau bước cập nhật không? |
| Đánh giá | Mô hình có dự đoán đúng các mẫu cố định khi chuyển sang chế độ eval không? |

**Phép thử này không chứng minh mô hình tổng quát tốt.** Nó chỉ kiểm tra xem mô hình có thể học thuộc một số ví dụ huấn luyện đã chọn trong điều kiện kiểm soát hay không.

### 2.2. Overfit ở đây là một tín hiệu mong muốn

Trong huấn luyện bình thường, overfitting là hiện tượng mô hình khớp quá mức dữ liệu train và dự đoán kém trên dữ liệu mới. Nhưng trong sanity check, ta **cố ý yêu cầu mô hình overfit một tập con rất nhỏ** để kiểm tra đường học.

Cần phân biệt hai tình huống:

- **Sanity check đạt:** train loss trên tập con giảm gần về 0 hoặc mức rất thấp; mô hình dự đoán đúng gần như tất cả mẫu đã lặp lại.
- **Khả năng khái quát:** mô hình có hoạt động tốt trên validation/test chưa dùng để cập nhật tham số hay không.

Sanity check đạt là điều kiện tốt để tiếp tục kiểm tra pipeline, nhưng **không phải bằng chứng** rằng mô hình sẽ đạt metric cao trên toàn bộ dữ liệu.

## 3. Chọn tập con nhỏ như thế nào?

### 3.1. Chọn đủ mẫu để kiểm tra mục tiêu

Với phân loại nhiều lớp, tập con nên có ít nhất một vài ví dụ của **mỗi lớp mà ta muốn kiểm tra**. Nếu có 10 lớp, chọn 2–5 mẫu mỗi lớp sẽ tạo tập con 20–50 mẫu. Với phân loại nhị phân, có thể bắt đầu bằng 8–32 mẫu gồm cả hai nhãn.

Không có kích thước cố định cho mọi mô hình:

- Tập con quá nhỏ có thể không chứa đủ biến thiên hoặc các lớp cần kiểm tra.
- Tập con quá lớn làm phép thử tốn thời gian và bộ nhớ.
- Mô hình nhỏ hoặc bài toán khó có thể cần nhiều mẫu hơn.
- Với segmentation, cần chọn ảnh có cả vùng foreground và background nếu mục tiêu kiểm tra loss phân đoạn.
- Với đồ thị, cần chọn các nút/cạnh và vùng lân cận đủ để đường message passing hoạt động.

Mục tiêu là **đủ nhỏ để lặp lại nhanh, đủ đa dạng để phát hiện lỗi dữ liệu và nhãn**.

### 3.2. Lấy mẫu từ tập train

Chỉ lấy tập con từ **training set**. Không dùng test để chọn mẫu, tối ưu loss hoặc cập nhật tham số. Nếu muốn đánh giá khả năng tổng quát, validation/test giữ nguyên vai trò độc lập.

Một số nguyên tắc:

1. Chọn chỉ số mẫu một lần và lưu lại.
2. Dùng lấy mẫu phân tầng (*stratified sampling*) nếu có nhiều lớp.
3. Kiểm tra số lượng từng lớp sau khi chọn.
4. Kiểm tra ảnh/tín hiệu/văn bản và nhãn bằng một số ví dụ thực tế.
5. Tránh chọn các mẫu trùng lặp có nhãn mâu thuẫn.
6. Cố định thứ tự mẫu và nội dung batch qua các lần chạy.

Ví dụ với dataset trả về tensor ảnh cùng nhãn:

~~~python
import torch

# train_dataset là dataset huấn luyện có sẵn.
# indices là danh sách chỉ số đã chọn một lần, có đại diện các lớp.
indices = [3, 11, 28, 41, 57, 63, 72, 89]

examples = [train_dataset[i] for i in indices]
x_small = torch.stack([item[0] for item in examples])
y_small = torch.tensor([int(item[1]) for item in examples])

print("x:", tuple(x_small.shape), x_small.dtype)
print("y:", tuple(y_small.shape), y_small.dtype)
print("labels:", torch.unique(y_small, return_counts=True))
~~~

Đoạn mã chỉ là mẫu cho dataset trả về tensor ảnh cùng nhãn số nguyên. Nếu dataset trả về văn bản, độ dài chuỗi khác nhau hoặc đồ thị, cần dùng tokenizer/collate hoặc cấu trúc batch tương ứng. **Không ép mọi loại dữ liệu thành torch.stack nếu shape không đồng nhất.**

### 3.3. Cố định đúng nội dung đầu vào

Để kiểm tra mô hình có thể ghi nhớ dữ liệu, cùng một mẫu phải được đưa vào với **nội dung nhất quán** qua các lần lặp.

Trong phép thử ban đầu:

- Tắt random crop, random flip, mixup, cutmix, SpecAugment, random masking hoặc các augmentation ngẫu nhiên khác.
- Giữ các bước tiền xử lý xác định như resize, chuẩn hóa, tokenize hoặc resample.
- Không thay đổi nhãn, thứ tự lớp hoặc mapping token giữa các lần lặp.
- Không dùng sampler thay mẫu ngẫu nhiên mỗi lần nếu mục tiêu là lặp lại đúng một tập con cố định.

Nếu augmentation ngẫu nhiên được giữ lại, mô hình có thể nhận một biến thể mới ở mỗi bước. Điều này hữu ích trong huấn luyện thật nhưng làm phép thử ghi nhớ khó diễn giải hơn.

**Sau khi sanity check đạt**, có thể bật lại từng augmentation để kiểm tra riêng ảnh hưởng của chúng.

## 4. Thiết lập điều kiện kiểm tra

### 4.1. Tắt những yếu tố gây nhiễu không cần thiết

Một cấu hình chẩn đoán thường bắt đầu bằng:

| Yếu tố | Cấu hình cho sanity check | Lý do |
|---|---|---|
| Tập dữ liệu | Một tập con cố định từ train | Lặp lại đúng các ví dụ |
| Augmentation ngẫu nhiên | Tắt | Tránh thay đổi đầu vào giữa các bước |
| Dropout / DropPath | Tạm tắt hoặc đặt xác suất bằng 0 | Loại bỏ nhiễu ngẫu nhiên khi kiểm tra khả năng ghi nhớ |
| Weight decay | 0 | Tránh lực regularization cản việc fit sát |
| Label smoothing | Tắt | Nhãn mục tiêu rõ ràng, dễ diễn giải |
| Mixup/CutMix | Tắt | Không trộn nhãn và mẫu trong phép thử cơ bản |
| Scheduler | Không cần ở bước đầu | Giảm số biến phải chẩn đoán |
| Precision | Bắt đầu với FP32 | Dễ phát hiện vấn đề số học |
| Gradient clipping | Tắt lúc đầu, trừ khi cần để tránh lỗi rõ ràng | Tránh vô tình che dấu gradient |
| Checkpoint | Không cần phức tạp | Chỉ cần theo dõi loss/metric |

Đây là **điều kiện chẩn đoán**, không phải khuyến nghị cấu hình huấn luyện cuối. Sau khi đường học hoạt động, hãy khôi phục các thành phần cần thiết và kiểm tra lại.

### 4.2. Chế độ train và eval

PyTorch có hai khái niệm riêng:

- **model.train()** đặt các lớp như Dropout và BatchNorm ở chế độ huấn luyện.
- **model.eval()** chuyển các lớp ấy sang chế độ đánh giá.

**model.eval() không tắt gradient.** Gradient chỉ bị tắt khi dùng **torch.no_grad()** hoặc **torch.inference_mode()**.

Trong sanity check, cần vừa kiểm tra cập nhật tham số vừa quan sát dự đoán ở chế độ eval. Với BatchNorm, thống kê running mean/variance được cập nhật ở train mode và sử dụng ở eval mode. Nếu batch quá nhỏ hoặc dữ liệu ít, hai chế độ có thể tạo đầu ra khác nhau.

Một cách thực hành:

1. Dùng **model.train()** trong bước forward/backward.
2. Giữ tập con cố định và batch đủ lớn để BatchNorm có thống kê hợp lệ.
3. Định kỳ chuyển sang **model.eval()** để tính metric trên chính tập con, không tạo gradient.
4. Quay lại **model.train()** trước bước huấn luyện kế tiếp.

### 4.3. BatchNorm và tập con rất nhỏ

Với BatchNorm, batch quá nhỏ có thể khiến thống kê không ổn định. Một số trường hợp BatchNorm1d trên tensor shape (1, C) trong train mode sẽ báo lỗi vì chỉ có một giá trị cho mỗi kênh.

Có thể xử lý theo thứ tự:

- Dùng toàn bộ tập con trong một batch cố định nếu bộ nhớ cho phép và số mẫu lớn hơn 1.
- Chọn tập con có đủ mẫu để thống kê batch có ý nghĩa.
- Kiểm tra riêng sự khác biệt giữa train/eval.
- Nếu kiến trúc cho phép, dùng normalization ít phụ thuộc batch như LayerNorm hoặc GroupNorm, nhưng phải ghi nhận đây là **thay đổi kiến trúc** và không so trực tiếp như thể mô hình vẫn nguyên trạng.

Không tùy tiện đóng băng BatchNorm hoặc thay normalization mà không hiểu mục tiêu kiểm tra. Nếu muốn xác minh đúng kiến trúc triển khai, cần kiểm tra cả hành vi của lớp normalization đó.

## 5. Tiêu chí một phép thử thành công

### 5.1. Phân loại

Với \(N\) mẫu và \(C\) lớp, mô hình xuất logits:

\[
Z=f_\theta(X)\in\mathbb R^{N\times C}.
\]

Cross-entropy trên nhãn \(y_i\) là:

\[
\mathcal L_{\mathrm{CE}}
=
-\frac1N\sum_{i=1}^{N}
\log
\frac{e^{z_{i,y_i}}}{\sum_{c=1}^{C}e^{z_{i,c}}}.
\]

Trong sanity check, dấu hiệu tích cực thường là:

- Loss giảm rõ rệt và tiến gần mức rất thấp.
- Accuracy trên tập con tiến gần 100%.
- Dự đoán đúng ở chế độ eval trên cùng những mẫu đó.
- Loss/gradient không xuất hiện NaN hoặc Inf.

Không có một ngưỡng loss tuyệt đối áp dụng cho mọi số lớp, label smoothing hoặc định nghĩa reduction. Với cross-entropy chuẩn, logits đủ tự tin vào đúng lớp có thể làm loss tiến gần 0; **accuracy 100% nhưng loss vẫn cao** cho thấy mô hình đúng lớp nhưng chưa tự tin, hoặc có thể đang có vấn đề về calibration/nhãn.

### 5.2. Hồi quy

Với dự đoán \(\hat y_i\) và nhãn \(y_i\), có thể dùng MSE:

\[
\mathcal L_{\mathrm{MSE}}
=\frac1N\sum_{i=1}^{N}(\hat y_i-y_i)^2.
\]

Dấu hiệu tích cực là train loss giảm xuống mức nhỏ so với thang đo target và sai số trên các mẫu cố định tiến gần dung sai đã định. Nếu target được chuẩn hóa, cần nhớ metric trong đơn vị chuẩn hóa khác với MAE/RMSE ở đơn vị nghiệp vụ.

### 5.3. Đa nhãn và phân đoạn

Với multi-label, dùng logits theo từng nhãn và BCE-with-logits; đánh giá từng nhãn hoặc từng mẫu. Với segmentation, kiểm tra pixel hợp lệ, mask, số lớp, ignore index và metric Dice/IoU trên tập con.

**Không dùng accuracy tổng đơn giản** cho bài toán mất cân bằng nghiêm trọng nếu đa số pixel/nút thuộc một lớp nền; mô hình dự đoán toàn nền vẫn có thể đạt accuracy cao. Phải xem metric tương ứng mục tiêu.

### 5.4. Ngưỡng đạt cần được định trước

Một tiêu chí thực hành có thể là:

- Classification: đạt 100% accuracy trên tập con, loss nhỏ hơn ngưỡng nội bộ.
- Regression: MSE/MAE trên tập con thấp hơn dung sai đã chọn.
- Segmentation: Dice/IoU cao trên những mẫu có vùng cần phân đoạn.
- Sequence prediction: loss token hoặc loss theo thời điểm giảm mạnh trên cùng chuỗi.
- Graph prediction: metric trên cùng các nút/cạnh được chọn đạt mức gần hoàn hảo nếu bài toán và mô hình đủ năng lực.

Các ngưỡng chỉ là **mốc chẩn đoán**, không phải chuẩn đánh giá phổ quát. Nếu không đạt, không nên tự động kết luận mô hình không có năng lực; cần kiểm tra các điều kiện bên dưới.

## 6. Quy trình overfit tập con nhỏ từng bước

### Bước 1 — Xác nhận dữ liệu và nhãn

- In shape, dtype, min/max và một vài mẫu.
- Kiểm tra mapping nhãn và phạm vi chỉ số lớp.
- Kiểm tra mẫu có bị rỗng, NaN, Inf hoặc sai chuẩn hóa không.
- Hiển thị ảnh hoặc nghe một đoạn âm thanh, giải mã một câu văn bản, in một chuỗi thời gian hoặc xem các nút/cạnh mẫu nếu phù hợp.
- Xác minh target khớp với input.

### Bước 2 — Lấy và khóa tập con

Chọn 8–32 mẫu cho một bài toán đơn giản, hoặc số lượng lớn hơn nếu cần đủ mẫu/lớp. Ghi lại ID, nhãn và seed lấy mẫu. Không lấy lại tập con ở mỗi epoch.

### Bước 3 — Chạy forward một lần

Trước khi huấn luyện, kiểm tra:

- Output có shape đúng không?
- Loss có phải scalar hữu hạn không?
- Loss có thay đổi nếu thay nhãn hoặc dự đoán thử không?
- Với CrossEntropy, đầu vào có phải **logits chưa softmax** và target là chỉ số lớp kiểu long không?
- Với BCE, target có đúng shape/dtype và nằm trong miền hợp lệ không?

### Bước 4 — Kiểm tra backward

Tính loss, gọi backward và kiểm tra:

- Có tham số nào cần học bị requires_grad=False ngoài ý muốn không?
- Gradient có None, NaN hoặc Inf không?
- Một số tầng có gradient bằng 0 do activation/mask hay do mất kết nối?
- Chuẩn gradient có hữu hạn và hợp lý không?

Không phải mọi tham số đều bắt buộc có gradient khác 0 ở mọi bước; nhưng **toàn bộ mô hình không có đường gradient tới tham số cần học** là dấu hiệu cần điều tra.

### Bước 5 — Kiểm tra optimizer cập nhật tham số

Chụp một bản tham số trước optimizer.step(), sau đó so sánh:

\[
\Delta\theta=\theta_{\mathrm{after}}-\theta_{\mathrm{before}}.
\]

Nếu tất cả tham số cần học không đổi, hãy kiểm tra:

- Có gọi optimizer.step() không?
- Tham số có nằm trong parameter groups của optimizer không?
- Có gọi optimizer.zero_grad() sai thời điểm hoặc xóa gradient trước khi step không?
- Learning rate có bằng 0 hoặc quá nhỏ không?
- Gradient có bị detach, bị ngắt hoặc bị clip về gần 0 không?

### Bước 6 — Lặp lại đúng tập con

Lặp vài trăm bước tùy mô hình và quan sát loss/metric. Với một mô hình nhỏ và tập con đơn giản, việc ghi nhớ thường diễn ra nhanh hơn huấn luyện toàn bộ tập dữ liệu. Nhưng số bước cần thiết phụ thuộc kiến trúc, learning rate, độ khó và điều kiện khởi tạo.

### Bước 7 — Đánh giá ở chế độ eval

Sau mỗi khoảng bước, chuyển model.eval() và đánh giá trên chính tập con cố định. Nếu train-mode metric tốt nhưng eval-mode metric kém, kiểm tra BatchNorm running statistics, Dropout, preprocessing và trạng thái mô hình.

### Bước 8 — Mở rộng có kiểm soát

Chỉ sau khi sanity check đạt:

1. Thử tăng tập con từ 16 lên 64, rồi 256 mẫu.
2. Thêm lại DataLoader và kiểm tra thứ tự/độ phủ mẫu.
3. Bật từng augmentation một.
4. Bật weight decay, scheduler, mixed precision và regularization theo cấu hình dự kiến.
5. Mở rộng toàn bộ train set, theo dõi validation độc lập.
6. Chỉ dùng test sau khi đã khóa quy trình lựa chọn mô hình.

## 7. Ví dụ PyTorch: cố ý ghi nhớ một tập con phân loại

Ví dụ dưới đây dùng x_small và y_small đã được lấy từ training set, tiền xử lý xác định và giữ cố định. Mô hình nhận tensor đầu vào và trả về logits shape (N, C). Ta dùng Adam với weight decay bằng 0, tắt Dropout trong thời gian kiểm tra và lặp trên **toàn bộ tập con trong một batch**.

Nếu dùng ảnh, x_small thường có shape (N, C, H, W). Với dữ liệu vector, shape thường là (N, D). Với chuỗi hoặc đồ thị, cần điều chỉnh cách tạo batch nhưng nguyên tắc giữ dữ liệu cố định không đổi.

### 7.1. Hàm kiểm tra tổng quát cho phân loại nhiều lớp

~~~python
import torch
import torch.nn as nn
import torch.nn.functional as F


def overfit_fixed_subset(
    model,
    x_small,
    y_small,
    steps=500,
    learning_rate=1e-3,
    log_every=25,
):
    """
    Cố ý fit một tập con cố định cho bài toán single-label classification.

    Điều kiện:
      - model(x) trả logits shape (N, num_classes)
      - y_small là class index shape (N,), dtype long
      - x_small đã dùng preprocessing xác định, không random augmentation
    """
    if x_small.shape[0] != y_small.shape[0]:
        raise ValueError("Số mẫu của input và label không khớp")
    if x_small.shape[0] < 2:
        raise ValueError("Hãy chọn ít nhất 2 mẫu cho phép thử cơ bản")
    if y_small.ndim != 1:
        raise ValueError("CrossEntropy cần target class index shape (N,)")

    device = x_small.device
    model = model.to(device)
    y_small = y_small.to(device=device, dtype=torch.long)

    trainable_params = [
        p for p in model.parameters() if p.requires_grad
    ]
    if not trainable_params:
        raise ValueError("Mô hình không có tham số đang được học")

    # Tắt Dropout để cùng một input tạo tín hiệu xác định.
    dropout_types = (
        nn.Dropout,
        nn.Dropout1d,
        nn.Dropout2d,
        nn.Dropout3d,
        nn.AlphaDropout,
        nn.FeatureAlphaDropout,
    )
    dropout_state = [
        (layer, layer.p)
        for layer in model.modules()
        if isinstance(layer, dropout_types)
    ]
    for layer, _ in dropout_state:
        layer.p = 0.0

    optimizer = torch.optim.Adam(
        trainable_params,
        lr=learning_rate,
        weight_decay=0.0,
    )

    history = []
    try:
        for step in range(1, steps + 1):
            model.train()
            optimizer.zero_grad(set_to_none=True)

            logits = model(x_small)
            if logits.ndim != 2 or logits.shape[0] != y_small.shape[0]:
                raise ValueError(
                    "Model phải trả logits shape (N, num_classes)"
                )

            loss = F.cross_entropy(logits, y_small)
            if not torch.isfinite(loss).item():
                raise FloatingPointError("Loss không hữu hạn")

            loss.backward()

            grad_sq = torch.zeros((), device=device)
            grad_count = 0
            missing_grad = []
            for name, parameter in model.named_parameters():
                if not parameter.requires_grad:
                    continue
                if parameter.grad is None:
                    missing_grad.append(name)
                else:
                    grad_sq += parameter.grad.detach().square().sum()
                    grad_count += parameter.grad.numel()

            grad_norm = grad_sq.sqrt()
            if not torch.isfinite(grad_norm).item():
                raise FloatingPointError("Gradient không hữu hạn")

            optimizer.step()

            if step == 1 or step % log_every == 0 or step == steps:
                # Đánh giá cùng tập con trong chế độ eval.
                model.eval()
                with torch.no_grad():
                    eval_logits = model(x_small)
                    eval_loss = F.cross_entropy(
                        eval_logits, y_small
                    ).item()
                    accuracy = (
                        eval_logits.argmax(dim=1) == y_small
                    ).float().mean().item()

                row = {
                    "step": step,
                    "eval_loss": eval_loss,
                    "train_subset_accuracy": accuracy,
                    "grad_norm_before_step": grad_norm.item(),
                    "parameters_with_grad": grad_count,
                    "parameters_missing_grad": missing_grad,
                }
                history.append(row)
                print(row)

    finally:
        # Khôi phục xác suất Dropout ban đầu sau phép thử.
        for layer, original_p in dropout_state:
            layer.p = original_p

    model.eval()
    with torch.no_grad():
        final_logits = model(x_small)
        final_loss = F.cross_entropy(final_logits, y_small).item()
        final_accuracy = (
            final_logits.argmax(dim=1) == y_small
        ).float().mean().item()

    return {
        "final_loss": final_loss,
        "final_accuracy": final_accuracy,
        "history": history,
    }


# Cách gọi:
# model = YourClassifier()
# report = overfit_fixed_subset(model, x_small, y_small)
# print(report["final_loss"], report["final_accuracy"])
~~~

### 7.2. Cách đọc kết quả

Một run có dấu hiệu đạt khi:

- eval_loss giảm theo các mốc bước, có thể dao động nhẹ nhưng xu hướng rõ.
- train_subset_accuracy tiến gần 1.0.
- grad_norm_before_step hữu hạn; không phải toàn bộ gradient bị mất.
- Những tham số cần học nhận gradient.
- Dự đoán trong model.eval() cũng khớp với nhãn tập con.

Trong code, parameters_with_grad là **số phần tử tham số** có gradient, không phải số tensor tham số. Một số tham số có thể không tham gia đường tính của loss; hãy kiểm tra danh sách parameters_missing_grad để xem có đúng với kiến trúc dự kiến hay không.

**Lưu ý về BatchNorm:** ví dụ dùng cả tập con làm một batch. Hãy chọn đủ mẫu để BatchNorm có thể tính thống kê; nếu batch chỉ có một mẫu, một số lớp BatchNorm có thể báo lỗi. Với mô hình có BatchNorm, cần quan sát chênh lệch giữa train và eval vì running statistics được cập nhật trong quá trình lặp.

**Lưu ý về Dropout:** hàm tạm đặt xác suất Dropout về 0 để kiểm tra khả năng ghi nhớ. Các lớp stochastic khác như DropPath hoặc augmentation nằm ngoài model cần được kiểm soát riêng. Sau phép thử, xác suất Dropout được khôi phục.

**Giới hạn:** hàm trên dành cho phân loại single-label với logits và target chỉ số lớp. Không dùng nguyên xi cho regression, multi-label, segmentation có ignore mask hoặc mô hình trả nhiều đầu ra; hãy thay loss và metric đúng với bài toán.

## 8. Ví dụ kiểm tra một bước: gradient và tham số có thực sự thay đổi?

Trước khi chạy hàng trăm bước, có thể kiểm tra một bước đơn giản. Ví dụ dưới đây giả định mô hình trả logits và dữ liệu đã đúng shape:

~~~python
import torch
import torch.nn.functional as F

model.train()
optimizer.zero_grad(set_to_none=True)

# Chụp bản sao một tham số cần học trước khi cập nhật.
name, parameter = next(
    (n, p) for n, p in model.named_parameters() if p.requires_grad
)
before = parameter.detach().clone()

logits = model(x_small)
loss = F.cross_entropy(logits, y_small)
loss.backward()

if parameter.grad is None:
    raise RuntimeError(f"{name} không nhận gradient")
if not torch.isfinite(parameter.grad).all():
    raise RuntimeError(f"{name} có gradient NaN/Inf")

grad_norm = parameter.grad.detach().norm().item()
optimizer.step()

after = parameter.detach()
delta = (after - before).norm().item()

print({
    "loss": loss.item(),
    "parameter": name,
    "gradient_norm": grad_norm,
    "parameter_change": delta,
})
~~~

Nếu parameter_change bằng 0, chưa đủ để kết luận optimizer hỏng: gradient có thể bằng 0, learning rate rất nhỏ, tham số không nằm trong optimizer hoặc thay đổi quá nhỏ so với độ chính xác số. Hãy kiểm tra thêm:

- Tham số có thuộc optimizer.param_groups không?
- Learning rate hiện tại có lớn hơn 0 không?
- Gradient có khác 0 không?
- Tham số có bị đóng băng hoặc cập nhật ở nơi khác không?
- Có đang so sánh đúng tensor trước/sau không?

Nếu tất cả tham số đều không đổi qua nhiều bước, cần điều tra vòng lặp huấn luyện trước khi mở rộng dữ liệu.

## 9. Chẩn đoán khi mô hình không overfit được

Không đạt 100% accuracy không đồng nghĩa chắc chắn kiến trúc quá yếu. Trước tiên phải loại trừ lỗi nhãn, loss, preprocessing, gradient, optimizer và trạng thái layer.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Loss không đổi từ đầu | Optimizer không step, tham số bị freeze, LR bằng 0 | In LR, requires_grad, kiểm tra optimizer.step() và độ thay đổi tham số |
| Loss NaN/Inf | Input/target không hữu hạn, overflow, log/division sai | Kiểm tra min/max, isfinite, loss và gradient từng bước |
| Loss giảm nhưng accuracy không tăng | Mapping nhãn sai, target sai dtype/shape, logits/metric sai | In nhãn, dự đoán, confusion matrix và mapping lớp |
| Accuracy cao nhưng loss vẫn lớn | Dự đoán đúng nhưng chưa tự tin; label smoothing hoặc loss reduction khác | Xem xác suất/logit của từng mẫu và cấu hình loss |
| Một số lớp không bao giờ được dự đoán | Tập con thiếu lớp, mất cân bằng, nhãn lệch hoặc output dimension sai | Đếm mẫu từng lớp và kiểm tra số logits |
| Gradient None | Đồ thị bị ngắt bởi detach(), item(), NumPy hoặc tham số không tham gia loss | Theo dõi đường forward, grad_fn, tham số và các nhánh |
| Gradient bằng 0 ở nhiều tầng | ReLU chết, mask sai, nhánh không hoạt động hoặc loss không phụ thuộc | In activation, tỷ lệ neuron hoạt động, gradient theo tầng |
| Train metric tốt, eval metric kém | BatchNorm running stats, Dropout hoặc preprocessing khác | So train/eval và xác minh transform |
| Mỗi lần lặp input lại khác | Random augmentation, sampler hoặc dữ liệu streaming thay đổi | Tắt ngẫu nhiên, ghi sample ID và tensor checksum |
| Loss dao động mạnh | Learning rate quá cao, BatchNorm không ổn định, stochastic layer | Giảm LR, cố định batch, kiểm tra trạng thái layer |
| Chỉ một head học được | Loss/optimizer chỉ nối với một head, mask hoặc weight bằng 0 | Tính gradient riêng cho từng loss và tham số shared/head |
| Chạy CPU được nhưng GPU sai | Khác precision, kernel, thiết bị hoặc code chuyển tensor | So tensor input, dtype/device, kiểm tra FP32 trước |

### 9.1. Kiểm tra nhãn và đầu ra

Với CrossEntropy:

- logits có shape (N, C).
- target có shape (N,) và dtype torch.long.
- Mỗi nhãn thuộc [0, C-1].
- Truyền **logits thô**, không softmax trước CrossEntropyLoss.

Một lỗi phổ biến là nhãn gốc bắt đầu từ 1 trong khi mô hình yêu cầu chỉ số từ 0. Một lỗi khác là thứ tự lớp trong mapping không khớp giữa dữ liệu và phần hiển thị kết quả.

Với BCE-with-logits cho multi-label:

- logits và target thường cùng shape (N, C).
- Target là giá trị thực trong [0,1], thường là 0/1.
- Không sigmoid trước BCEWithLogitsLoss.

Với regression:

- Kiểm tra đơn vị, normalization và shape target.
- Tránh broadcasting ngoài ý muốn, ví dụ dự đoán shape (N,1) còn target (N,) có thể tạo loss shape (N,N) thay vì (N,1).
- Kiểm tra giá trị target có NaN/Inf hay không.

### 9.2. Kiểm tra gradient và optimizer

Các bước chẩn đoán:

1. In requires_grad và grad_fn của các tensor quan trọng.
2. Kiểm tra gradient ngay sau loss.backward(), trước khi xóa hoặc cập nhật.
3. Đo norm gradient theo từng tầng.
4. Kiểm tra các tham số trong optimizer có trùng với mô hình hiện tại không.
5. Xác nhận không tạo optimizer trước khi thay/rebuild model rồi vô tình cập nhật tham số cũ.
6. Kiểm tra zero_grad() không được gọi sau backward nhưng trước optimizer step.
7. Kiểm tra không có torch.no_grad() bao quanh forward dùng để train.

Gradient bằng 0 ở một neuron ReLU có thể là hành vi hợp lệ nếu pre-activation âm; điều đáng ngờ là toàn bộ đường học không nhận tín hiệu trong khi loss phụ thuộc tham số.

## 10. Tại sao không nên dùng augmentation và regularization ngay từ đầu?

### 10.1. Augmentation làm thay đổi mục tiêu kiểm tra

Random crop, flip, noise hoặc masking làm mỗi lần forward có đầu vào khác nhau. Nếu mục tiêu là xác nhận mô hình ghi nhớ **đúng cùng một tensor**, các biến đổi ấy khiến phép thử không còn cô lập được khả năng fit dữ liệu.

Sau khi đạt sanity check, bật lại augmentation từng bước:

1. Chỉ resize/normalize xác định.
2. Thêm một augmentation nhẹ.
3. Kiểm tra loss và metric trên cùng giao thức.
4. Thêm augmentation kế tiếp.
5. Nếu không còn học được, xác định phép biến đổi gây vấn đề.

Không phải augmentation nào cũng sai; chúng chỉ nên được thêm sau khi đường học cơ bản đã được xác minh.

### 10.2. Weight decay và dropout có thể cản việc ghi nhớ

Weight decay kéo trọng số về mức nhỏ hơn; dropout làm mất ngẫu nhiên một phần activation. Đây là những công cụ regularization hữu ích trong huấn luyện thật, nhưng không cần thiết cho phép thử cơ bản.

Nếu giữ weight decay lớn, dropout cao và augmentation mạnh, mô hình có thể không đạt loss rất thấp dù pipeline không lỗi. Vì vậy, bắt đầu với weight decay 0 và tắt dropout giúp chẩn đoán rõ hơn.

### 10.3. Không bỏ qua vai trò của BatchNorm

BatchNorm cập nhật running statistics trong train mode. Khi lặp cùng một batch nhỏ, thống kê có thể dần tiến gần thống kê của batch đó, nhưng nếu batch quá nhỏ hoặc phân phối rất lệch, kết quả eval vẫn có thể khác.

Hãy ghi nhận cả:

- Loss/metric trong train mode nếu cần.
- Loss/metric trong eval mode trên cùng tập con.
- Running mean/variance nếu nghi ngờ.
- Kích thước batch và số lần cập nhật thống kê.

Không được chỉ nhìn train-mode accuracy rồi kết luận model đã hoạt động tốt ở chế độ inference.

## 11. Mở rộng quy trình theo từng loại dữ liệu

| Miền | Tập con sanity check | Điều kiện cố định cần chú ý | Metric nên quan sát |
|---|---|---|---|
| **Ảnh** | Vài ảnh mỗi lớp, hoặc một số ảnh segmentation có foreground | Resize/normalize cố định, tắt crop/flip/mixup ngẫu nhiên | CE, accuracy, Dice/IoU |
| **Âm thanh** | Một số đoạn có transcript/nhãn người nói | Sample rate, crop thời gian, padding, masking, spectrogram cố định | CTC/CE, CER/WER hoặc accuracy |
| **Văn bản** | Vài câu cho mỗi lớp hoặc chuỗi token có target | Tokenizer, vocab, special token, mask và thứ tự token cố định | CE token, accuracy token hoặc F1 |
| **Chuỗi thời gian** | Một vài cửa sổ có target rõ ràng | Chuẩn hóa fit trên train, cửa sổ và horizon cố định | MSE, MAE, metric theo horizon |
| **Đồ thị** | Một subgraph nhỏ có nhãn nút/cạnh đã kiểm tra | Node ID, edge index, neighbor sampling và mask cố định | Node/link loss và metric trên cùng nút/cạnh |

### 11.1. Ảnh và segmentation

Với phân loại ảnh, chọn các ảnh dễ nhìn, nhãn rõ, có đủ lớp. Với segmentation, cần bảo đảm tập con có pixel foreground và background; nếu tất cả mask là nền, mô hình có thể đạt loss/accuracy dễ gây hiểu nhầm.

Tắt random crop/flip/color jitter. Nếu ảnh được chuẩn hóa theo mean/std, dùng cùng thống kê đã fit từ train. Kiểm tra ảnh và mask được resize cùng phép hình học để không làm lệch nhãn pixel.

### 11.2. Âm thanh và chuỗi

Giữ sample rate và độ dài đoạn cố định. Nếu mô hình CTC, kiểm tra chiều dài đầu ra sau subsampling có đủ để căn chỉnh target hay không. Nếu dùng random crop hoặc SpecAugment, tắt trong phép thử cơ bản.

Với chuỗi thời gian, không trộn cửa sổ giữa các giai đoạn hoặc thay đổi target horizon. Chuẩn hóa dùng thống kê train, và mỗi cửa sổ phải có quan hệ đúng giữa quá khứ đầu vào và tương lai mục tiêu.

### 11.3. Văn bản

Giữ nguyên tokenizer, vocabulary, special token và mask. Với causal language modeling, kiểm tra dịch nhãn đúng một vị trí (shift) và mask padding. Nếu target bị dịch sai, mô hình có thể không thể ghi nhớ chuỗi theo cách mong muốn.

Với phân loại văn bản, kiểm tra mapping nhãn và việc dùng logits tại token/pooling cuối. Tắt random masking nếu đang kiểm tra khả năng ghi nhớ nhãn phân loại cơ bản.

### 11.4. Đồ thị

Chọn một subgraph cố định, giữ nguyên node ID, edge index, feature và label. Nếu mỗi bước lấy hàng xóm ngẫu nhiên, mô hình không còn nhìn cùng một cấu trúc. Tắt neighbor sampling ngẫu nhiên hoặc cố định seed và tập hàng xóm cho sanity check.

Nếu mô hình dùng message passing, kiểm tra node có bậc 0, cạnh trùng, hướng cạnh và self-loop. Một sai lệch nhỏ trong indexing có thể khiến thông tin không truyền tới node mục tiêu.

## 12. Sau khi sanity check đạt: mở rộng có kiểm soát

Không nên chuyển thẳng từ 16 mẫu sang toàn bộ dữ liệu và đồng thời bật mọi thành phần của pipeline. Hãy tăng độ phức tạp theo từng bước:

| Giai đoạn | Thay đổi | Câu hỏi cần trả lời |
|---|---|---|
| A | 8–32 mẫu, transform xác định | Mô hình có ghi nhớ được tập con? |
| B | 64–256 mẫu | Hiệu quả có giữ khi tăng độ đa dạng dữ liệu? |
| C | DataLoader thật, nhiều worker | Có thiếu/trùng mẫu hoặc sai collate không? |
| D | Bật augmentation từng loại | Phép biến đổi có làm nhãn/input mất nhất quán? |
| E | Bật regularization và scheduler | Cấu hình huấn luyện thật có hội tụ ổn định? |
| F | Toàn bộ train set | Throughput, loss và metric có hợp lý ở quy mô thực? |
| G | Validation và test | Mô hình có khái quát tốt và đáp ứng mục tiêu? |

Ở mỗi giai đoạn, chỉ thay một nhóm yếu tố đủ nhỏ để có thể xác định nguyên nhân nếu kết quả xấu đi. Ghi lại cấu hình, seed, phiên bản dữ liệu, metric và checkpoint theo từng lần chạy.

### 12.1. Nếu overfit được nhưng validation kém

Đây không phải lỗi của sanity check. Có thể mô hình đang **overfit đúng nghĩa** trên toàn bộ train set hoặc dữ liệu train không đại diện validation. Hãy xem:

- Sự khác biệt phân phối train/validation.
- Rò rỉ hoặc trùng lặp dữ liệu.
- Mất cân bằng lớp.
- Augmentation và regularization.
- Capacity mô hình và lượng dữ liệu.
- Metric có phù hợp mục tiêu nghiệp vụ không.

Sanity check trả lời “mô hình có thể học các mẫu đã thấy không?”, còn validation trả lời “mô hình có học được quy luật áp dụng cho mẫu chưa thấy không?”.

## 13. Các lỗi thường gặp khi diễn giải phép thử

**“Không overfit được thì kiến trúc quá yếu.”** Chưa đủ cơ sở. Trước tiên phải loại trừ lỗi nhãn, loss, preprocessing, gradient, optimizer và trạng thái layer.

**“Overfit được nghĩa là mô hình tốt.”** Không. Mô hình ghi nhớ 16 mẫu không chứng minh nó khái quát tốt cho hàng triệu mẫu mới.

**“Chọn vài mẫu bất kỳ là đủ.”** Có thể vô tình chọn toàn một lớp hoặc các mẫu quá dễ. Cần kiểm tra số lượng lớp và tính đa dạng.

**“Giữ random augmentation để giống training thật.”** Mục tiêu ban đầu là kiểm tra ghi nhớ đúng dữ liệu cố định. Hãy thêm augmentation sau khi đường cơ bản hoạt động.

**“Chỉ xem loss là đủ.”** Loss giảm nhưng metric không cải thiện có thể là lỗi mapping nhãn, threshold hoặc cách tính metric.

**“Accuracy 100% trong train mode là đủ.”** Dropout/BatchNorm có thể khiến kết quả eval khác. Phải đánh giá ở chế độ eval.

**“Tắt mọi regularization rồi dùng cấu hình đó cho production.”** Tắt regularization chỉ phục vụ sanity check; huấn luyện cuối cần quay lại cấu hình có kiểm soát.

**“Tập con càng nhỏ càng tốt.”** Tập con quá nhỏ có thể thiếu lớp, cấu trúc chuỗi, vùng segmentation hoặc hàng xóm đồ thị cần thiết.

**“Mọi tham số phải có gradient khác 0 ở mỗi bước.”** Không đúng. Một số nhánh hoặc tham số có thể không tham gia loss của batch hiện tại; cần phân biệt gradient bằng 0 với gradient None.

**“Dùng test để chọn tập con dễ overfit.”** Không. Tập con phải lấy từ train; test giữ độc lập để đánh giá cuối.

## 14. Bài tập thực hành

### Bài 1. Thiết kế tập con phân loại

Bạn có bộ dữ liệu 10 lớp, mỗi lớp có 5.000 ảnh. Hãy thiết kế tập con sanity check với số mẫu vừa đủ để kiểm tra mọi lớp. Nêu cách chọn mẫu, cố định augmentation và tiêu chí đạt.

### Bài 2. Phân biệt sanity check với generalization

Một MLP đạt 100% accuracy trên 20 mẫu train sau 80 bước, nhưng chỉ đạt 62% accuracy trên validation. Kết quả này nói gì về pipeline? Cần kiểm tra điều gì tiếp theo?

### Bài 3. Loss giảm nhưng accuracy không tăng

Một classifier có cross-entropy giảm từ 1.8 xuống 0.2, nhưng accuracy vẫn gần 10% trên bài toán 10 lớp. Hãy liệt kê những lỗi cần kiểm tra theo thứ tự ưu tiên.

### Bài 4. Gradient có nhưng tham số không đổi

Sau loss.backward(), gradient của một tầng hữu hạn và khác 0, nhưng tham số không thay đổi sau optimizer.step(). Hãy nêu ít nhất bốn nguyên nhân có thể và cách xác minh.

### Bài 5. BatchNorm với tập con nhỏ

Một mô hình có BatchNorm1d nhận batch shape (1, 64) và báo lỗi trong train mode. Giải thích nguyên nhân và nêu hai cách điều chỉnh phù hợp với mục tiêu sanity check.

### Bài 6. Đồ thị có sampling ngẫu nhiên

Một GNN được huấn luyện trên 16 node mục tiêu nhưng mỗi lần forward lại lấy hàng xóm ngẫu nhiên. Vì sao việc ghi nhớ có thể khó kiểm tra? Làm thế nào cố định cấu trúc đầu vào?

### Gợi ý tự đối chiếu

1. Chọn khoảng 2–5 ảnh mỗi lớp, tổng 20–50 ảnh; lưu ID, label và seed. Dùng transform xác định, tắt random augmentation. Mục tiêu là loss thấp và accuracy tiến gần 100% trên chính tập con.
2. Pipeline có thể hoạt động ở mức cơ bản vì mô hình ghi nhớ được train subset. Validation kém gợi ý overfitting, khác biệt phân phối, leakage/split hoặc preprocessing không nhất quán; kiểm tra split, metric và đại diện dữ liệu trước khi điều chỉnh regularization.
3. Kiểm tra mapping nhãn và thứ tự lớp; target dtype/shape/range; logits có đúng chiều; loss có dùng đúng target; dự đoán/argmax và cách tính accuracy; mẫu có bị lệch một lớp hoặc label bị đảo không.
4. Tham số không nằm trong optimizer; learning rate bằng 0; đang xem tensor khác hoặc optimizer cũ; weight bị cập nhật rồi ghi đè; precision làm bước quá nhỏ; parameter group đặt sai. In param groups/LR và đo delta trước-sau bằng bản sao.
5. BatchNorm cần nhiều hơn một giá trị cho mỗi kênh trong cấu hình đó để ước lượng thống kê train. Có thể dùng tập con/batch lớn hơn 1 hoặc, nếu kiến trúc phù hợp, dùng normalization ít phụ thuộc batch; cần ghi nhận thay đổi.
6. Hàng xóm và thông tin message passing thay đổi mỗi lần, nên mô hình không nhìn cùng một đầu vào. Cố định subgraph, edge index, neighbor list và seed/sampler cho phép thử.

## 15. Checklist trước khi mở rộng toàn bộ dữ liệu

- **Tập con lấy từ train:** không dùng test cho huấn luyện hay lựa chọn.
- **Mẫu được cố định:** cùng sample ID, cùng nội dung tensor và cùng nhãn qua các lần lặp.
- **Đủ lớp/cấu trúc:** tập con có đại diện các lớp, vùng foreground, chuỗi hoặc cấu trúc đồ thị cần kiểm tra.
- **Tiền xử lý xác định:** tắt augmentation ngẫu nhiên trong phép thử ban đầu.
- **Loss đúng:** logits/target, dtype, shape, mask và reduction phù hợp.
- **Gradient hoạt động:** có gradient hữu hạn trên các tham số cần học.
- **Optimizer hoạt động:** tham số thực sự thay đổi sau cập nhật.
- **Train/eval được kiểm tra:** metric trên cùng tập con nhất quán với trạng thái layer.
- **Đạt tiêu chí:** train loss giảm rõ và metric trên tập con tiến gần mục tiêu đã đặt.
- **Mở rộng từng bước:** thêm dữ liệu, worker, augmentation, regularization và precision theo từng giai đoạn.

**Ghi nhớ:** trước khi hỏi một mô hình lớn có thể học tốt trên toàn bộ dữ liệu hay không, hãy xác minh nó có thể học thuộc một nhóm mẫu nhỏ, cố định và được kiểm tra đúng cách. Một phép thử overfit nhỏ không chứng minh khả năng khái quát, nhưng là cách nhanh để phát hiện lỗi trong dữ liệu, loss, gradient và vòng lặp huấn luyện trước khi mở rộng quy mô.

