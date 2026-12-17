# Phân biệt bài toán phân loại, hồi quy, dự báo, xếp hạng và sinh dữ liệu

Trong học sâu (*deep learning*), kiến trúc mạng nơ-ron không tự quyết định bài toán. Cùng một Transformer có thể phân loại văn bản, ước lượng một đại lượng liên tục, dự báo chuỗi thời gian, xếp hạng tài liệu hoặc sinh câu trả lời. **Bài toán được xác định trước hết bởi câu hỏi cần giải quyết, dạng đầu ra, cách xây dựng dữ liệu đích và tiêu chí đánh giá.** Từ đó mới lựa chọn kiến trúc, hàm mất mát và phương pháp tối ưu phù hợp.

Sau bài này, người học có thể:

- Nhận diện năm nhóm bài toán qua mục tiêu và đầu ra mong muốn.
- Phân biệt những trường hợp giao nhau, đặc biệt là hồi quy với dự báo, phân loại với xếp hạng, và dự đoán với sinh dữ liệu.
- Ghép mỗi bài toán với cách gán nhãn, mô hình, hàm mất mát, thước đo và phương án chia dữ liệu hợp lý.
- Thiết kế một thí nghiệm cơ bản để kiểm tra xem mạng nơ-ron có thật sự giải quyết đúng mục tiêu hay không.

## 1. Bản đồ nhanh của năm bài toán

| Bài toán | Câu hỏi tiêu biểu | Đầu ra của mô hình | Điều quan trọng nhất |
|---|---|---|---|
| **Phân loại** (*classification*) | Mẫu này thuộc lớp nào? | Nhãn hoặc xác suất của một/nhiều lớp | Dự đoán đúng lớp, xử lý nhầm lẫn giữa các lớp |
| **Hồi quy** (*regression*) | Giá trị của đại lượng này bằng bao nhiêu? | Một hoặc nhiều giá trị liên tục | Độ lệch giữa giá trị dự đoán và giá trị thực |
| **Dự báo** (*forecasting*) | Điều gì sẽ xảy ra ở các thời điểm tiếp theo? | Giá trị, lớp hoặc phân phối cho một **chân trời tương lai** | Trật tự thời gian, độ dài dự báo, độ ổn định qua các giai đoạn |
| **Xếp hạng** (*ranking*) | Trong các ứng viên, nên ưu tiên cái nào? | Điểm liên quan và **thứ tự** các ứng viên | Chất lượng thứ tự trong từng nhóm truy vấn/ngữ cảnh |
| **Sinh dữ liệu** (*generation*) | Có thể tạo một mẫu mới phù hợp với điều kiện này không? | Văn bản, ảnh, âm thanh, chuỗi hoặc cấu trúc mới | Tính phù hợp, chất lượng, đa dạng và độ tin cậy của mẫu được tạo |

Ví dụ với một nền tảng học tập: phân loại bình luận thành nhóm vấn đề; hồi quy điểm kỹ năng trên thang liên tục; dự báo số lượt truy cập tuần tới; xếp hạng bài học cho từng truy vấn; sinh phần giải thích cá nhân hóa dựa trên câu hỏi. Năm mục tiêu có thể dùng chung một phần dữ liệu và chung *encoder*, nhưng cần thiết kế đầu ra và đánh giá khác nhau.

## 2. Nhận diện từng bài toán

### 2.1. Phân loại: dự đoán nhãn rời rạc

Cho đầu vào $x$, mô hình ước lượng điểm hoặc xác suất cho các lớp. Với phân loại đa lớp loại trừ nhau, đầu ra thường là $p_\theta(y=c\mid x)$, trong đó $c$ thuộc tập $C$ lớp; có thể chọn lớp có xác suất lớn nhất làm nhãn dự đoán.

Ba cấu hình thường gặp:

- **Nhị phân:** email là thư rác hay thư thường; một đầu ra logit, thường tối ưu bằng *binary cross-entropy* (BCE).
- **Đa lớp:** ảnh thuộc một trong các nhóm “mèo”, “chó”, “chim”; $C$ logit và *cross-entropy*, áp dụng `softmax` khi cần chuyển thành xác suất.
- **Đa nhãn:** một đoạn âm thanh đồng thời có “tiếng xe”, “tiếng người” và “tiếng mưa”; $C$ logit độc lập, dùng `sigmoid` và BCE cho từng nhãn. Không dùng `softmax` để ép chỉ một nhãn đúng.

Mạng CNN, Vision Transformer có thể trích xuất đặc trưng ảnh; encoder âm thanh học từ dạng sóng hoặc phổ; encoder ngôn ngữ học từ token; GNN có thể phân loại nút hay toàn đồ thị. Phần cuối mạng (*classification head*) biến biểu diễn đã học thành điểm số các lớp.

**Đánh giá:** accuracy dễ hiểu nhưng có thể đánh lừa khi lớp hiếm. Khi dữ liệu mất cân bằng, cần xem ma trận nhầm lẫn, precision, recall, F1 theo lớp hoặc macro-F1; PR-AUC hữu ích khi cần phát hiện lớp dương hiếm. Ngưỡng quyết định nên chọn trên tập validation theo chi phí bỏ sót và báo động sai, không chỉnh theo test.

### 2.2. Hồi quy: ước lượng giá trị liên tục

Hồi quy dự đoán $\hat{y}=f_\theta(x)$ với $y\in\mathbb{R}^d$. Giá trị có đơn vị và khoảng sai số có ý nghĩa trực tiếp. Ví dụ: ước lượng khoảng cách đến vật thể từ ảnh (mét), độ ồn từ tín hiệu âm thanh (dB), hoặc thời lượng hoàn thành một nhiệm vụ từ đặc trưng phiên học (phút).

Phần cuối mạng có thể xuất một hoặc nhiều số thực. Không tự động áp dụng `softmax`; chỉ dùng ràng buộc miền giá trị nếu đại lượng thật sự bị chặn, ví dụ một tỷ lệ trong $[0,1]$. Một số lựa chọn hàm mất mát:

- **MSE** $=\frac{1}{n}\sum_i(\hat y_i-y_i)^2$: phạt mạnh sai số lớn, nhưng nhạy với ngoại lệ.
- **MAE** $=\frac{1}{n}\sum_i|\hat y_i-y_i|$: dễ diễn giải theo đơn vị gốc và bền vững hơn trước ngoại lệ.
- **Huber/Smooth L1:** chuyển tiếp giữa xử lý sai số nhỏ theo bình phương và sai số lớn theo tuyến tính.

**Đánh giá:** MAE, RMSE (căn MSE), và đôi khi $R^2$; luôn kiểm tra sai số theo từng vùng giá trị, nhất là vùng quan trọng với người dùng. Nếu chuẩn hóa hoặc biến đổi log của nhãn để huấn luyện, phải chuyển dự đoán về đơn vị gốc trước khi báo cáo các metric vận hành.

Hồi quy không nhất thiết có yếu tố thời gian. Dự đoán chiều cao một vật từ ảnh chụp là hồi quy ngay cả khi dữ liệu có ngày chụp; thời gian chỉ là một thuộc tính, chưa phải chân trời dự báo.

### 2.3. Dự báo: dự đoán một tương lai chưa quan sát

Ở thời điểm $t$, hệ thống có lịch sử quan sát $y_{1:t}$, các biến ngoại sinh đã biết và có thể cả ngữ cảnh khác. Mục tiêu là dự báo các bước $t+1,\ldots,t+H$, trong đó **$H$ là chân trời dự báo**:

$$\hat{\boldsymbol y}_{t+1:t+H}=f_\theta(y_{1:t},\,x_{\leq t},\,z_{t+1:t+H}^{\mathrm{known}}).$$

Ví dụ: từ số lượt truy cập 12 tuần vừa qua, dự báo số lượt truy cập của từng ngày trong 7 ngày tới. Biến “ngày trong tuần”, lịch nghỉ lễ đã công bố có thể biết trước; lượng truy cập thực tế của ngày mai thì không được phép làm đầu vào lúc suy luận.

Mô hình có thể là hồi quy từng bước thời gian, dự báo một lớp sự kiện trong tương lai, hoặc dự báo phân phối/xác suất, nên **dự báo được phân biệt bởi cách đặt vấn đề theo thời gian**, không chỉ bởi việc đầu ra là số liên tục. Các hướng kiến trúc gồm LSTM/GRU, CNN theo thời gian (TCN), Transformer cho chuỗi và các mô hình chuyên biệt cho tín hiệu đa biến. Mô hình dự báo đa bước có thể dự đoán trực tiếp cả $H$ bước hoặc sinh tự hồi quy từng bước.

**Đánh giá:** MAE/RMSE theo từng khoảng $h=1,\ldots,H$, hoặc các metric có chuẩn hóa như MASE khi phù hợp; nếu dự báo khoảng tin cậy/phân vị, dùng pinball loss và kiểm tra độ bao phủ khoảng. Cần đối chiếu với baseline đơn giản như “giữ giá trị cuối” hoặc “lặp lại cùng ngày trong tuần”. Chia train/validation/test theo **thời điểm** và đánh giá cuốn chiếu (*rolling-origin backtesting*) để mô phỏng vận hành. Xáo trộn ngẫu nhiên các dòng có thể khiến tương lai rò rỉ về quá khứ.

### 2.4. Xếp hạng: học ưu tiên giữa những ứng viên

Với truy vấn hoặc ngữ cảnh $q$ và tập ứng viên $D_q=\{d_1,\ldots,d_m\}$, mô hình ước lượng điểm liên quan $s_\theta(q,d_i)$. Đích là hoán vị đưa ứng viên hữu ích lên đầu danh sách. Ví dụ: xếp hạng tài liệu tìm kiếm cho câu hỏi “self-attention là gì?”, hoặc xếp hạng bài học nên gợi ý tiếp theo cho một người học.

Điểm số có thể là một số thực, nhưng **không nhất thiết là một phép đo liên tục có đơn vị hay xác suất được hiệu chuẩn**. Nếu bài A có điểm 2,3 và bài B có điểm 1,1, hệ thống chỉ cần biết A nên đứng trước B trong ngữ cảnh đang xét. Điều quan trọng là so sánh **trong cùng một nhóm ứng viên**, không phải đoán chính xác điểm số tuyệt đối.

Cách học phổ biến:

- **Pointwise:** dự đoán mức liên quan hoặc nhấp chuột của từng ứng viên, thường dùng loss hồi quy/phân loại làm đại diện.
- **Pairwise:** học rằng ứng viên dương $d^+$ cần đứng trên ứng viên âm $d^-$, chẳng hạn tối ưu $-\log\sigma(s(q,d^+)-s(q,d^-))$.
- **Listwise:** tối ưu trực tiếp hoặc xấp xỉ tiêu chí trên cả danh sách ứng viên.

**Đánh giá:** NDCG@K chú ý vị trí và mức độ liên quan; MRR phù hợp khi quan tâm vị trí của kết quả đúng đầu tiên; MAP@K hoặc Recall@K tùy mục tiêu. Cần đánh giá theo từng query rồi tổng hợp, kiểm tra bias do thứ tự hiển thị và cách chọn mẫu âm. Khi huấn luyện từ click, “không click” chưa chắc có nghĩa là “không liên quan”, vì người dùng có thể chưa nhìn thấy ứng viên.

Encoder đôi (*bi-encoder*) thường phù hợp truy hồi số lượng lớn, còn cross-encoder thường cho đánh giá sâu từng cặp truy vấn–ứng viên nhưng tốn chi phí hơn. Trong hệ thống thực tế, mô hình truy hồi tạo danh sách ứng viên rồi mô hình xếp hạng sắp lại danh sách; hai công đoạn có thể được tối ưu và đo lường riêng.

### 2.5. Sinh dữ liệu: tạo mẫu mới có cấu trúc

Sinh dữ liệu học phân phối hoặc quy tắc tạo mẫu, chẳng hạn $\tilde{x}\sim p_\theta(x\mid c)$ với điều kiện $c$ có thể là lời nhắc, hình ảnh tham chiếu, âm thanh hoặc thuộc tính cần bảo toàn. Mẫu sinh ra có thể là câu trả lời, ảnh mới, tiếng nói, đoạn nhạc, chuỗi thời gian tổng hợp hoặc cấu trúc đồ thị.

Các họ mô hình thường gặp:

- **Tự hồi quy (autoregressive):** sinh token/khung/đơn vị tuần tự dựa trên phần đã có; mô hình ngôn ngữ thường học bằng mục tiêu dự đoán token kế tiếp.
- **Diffusion/score-based:** học quá trình khử nhiễu qua nhiều bước, phổ biến trong sinh ảnh và một số hệ thống âm thanh/video.
- **VAE và các mô hình latent:** học biểu diễn ẩn để tái tạo và lấy mẫu; có thể dùng cùng các thành phần sinh khác.
- **GAN:** học cạnh tranh giữa bộ sinh và bộ phân biệt, được dùng trong nhiều bài toán sinh/tái tạo ảnh.

**Đánh giá:** không thể đòi hỏi mỗi đầu vào có đúng một mẫu đầu ra duy nhất. Với văn bản có thể xem độ phù hợp yêu cầu, tính đúng sự thật, tính nhất quán, đánh giá của người đọc và chỉ số như perplexity (cho khả năng dự đoán token); với ảnh có thể dùng FID/KID trên tập mẫu đủ lớn, cùng kiểm tra trực quan. BLEU/ROUGE chỉ đo mức trùng khớp tham chiếu và có giới hạn đối với lời giải đúng nhưng diễn đạt khác. Với mọi phương thức cần chú ý đa dạng, tính mới, dữ liệu riêng tư, sao chép mẫu huấn luyện và hành vi sinh nội dung sai lệch.

**Điểm phân biệt:** mạng dự đoán token tiếp theo có một bước học mang dáng dấp phân loại trên từ vựng, nhưng mục tiêu hệ thống là **tạo toàn bộ chuỗi**; chất lượng không thể kết luận chỉ từ accuracy của từng token.

## 3. Những ranh giới dễ nhầm

| Tình huống | Nên gọi là gì? | Vì sao? |
|---|---|---|
| Ước lượng lượng điện năng tiêu thụ của thiết bị từ thông số kỹ thuật | Hồi quy | Đích là một giá trị liên tục, không đặt câu hỏi tại thời điểm tương lai. |
| Từ lịch sử 30 ngày, dự đoán điện năng từng giờ của ngày mai | Dự báo (đầu ra hồi quy) | Có mốc quan sát, trục thời gian và chân trời 24 giờ. |
| Dự đoán xác suất một máy sẽ hỏng trong 7 ngày tới | Phân loại sự kiện tương lai; cũng là dự báo rủi ro | Đích là biến cố nhị phân, có thêm yêu cầu chống rò rỉ dữ liệu theo thời gian. |
| Ước lượng xác suất click của mỗi kết quả tìm kiếm | Phân loại/ước lượng xác suất ở cấp ứng viên | Đích nhãn là click; khi dùng điểm để sắp thứ tự cả danh sách thì có thêm mục tiêu xếp hạng. |
| Chọn tài liệu liên quan nhất trong 20 tài liệu | Xếp hạng | Chất lượng nằm ở thứ tự 20 ứng viên, đặc biệt các vị trí đầu. |
| Viết một đoạn giải thích mới dựa trên tài liệu | Sinh dữ liệu có điều kiện | Đầu ra là chuỗi văn bản được tạo, có thể có nhiều cách diễn đạt đúng. |
| Chọn một trong năm câu trả lời đã soạn sẵn | Phân loại hoặc xếp hạng lựa chọn | Mô hình chọn ứng viên có sẵn, không tạo văn bản mới. |

Không phải mọi hệ thống chỉ thuộc một loại. Ví dụ, một trợ lý học tập có thể **truy hồi → xếp hạng** tài liệu tham khảo, sau đó **sinh** câu trả lời; một hệ thống dự báo có thể đồng thời xuất **giá trị liên tục** và **xác suất vượt ngưỡng**. Khi thiết kế, nên tách các đầu ra và tiêu chí đo lường thay vì gộp tất cả vào một “độ chính xác” chung.

## 4. Từ câu hỏi đến kiến trúc, loss và metric

Kiến trúc trích xuất biểu diễn phụ thuộc vào *phương thức dữ liệu*, còn tầng đầu ra và loss phụ thuộc mạnh vào *nhiệm vụ*. Dưới đây là các cấu hình khởi đầu để thiết kế thí nghiệm, không phải lựa chọn tối ưu cho mọi tập dữ liệu.

| Nhiệm vụ | Nhãn/đầu ra tiêu biểu | Mô hình và tầng đầu ra | Loss thường dùng | Metric chính và baseline nên thử |
|---|---|---|---|---|
| Phân loại ảnh lỗi sản phẩm | Một lớp trong $C$ lớp, `[B, C]` logit | CNN/ViT encoder + linear head | Cross-entropy | Macro-F1, recall theo loại lỗi; baseline CNN nhỏ |
| Hồi quy khoảng cách từ ảnh | `[B, 1]` số mét | CNN/ViT encoder + linear head | MAE, MSE hoặc Huber | MAE theo mét, RMSE; baseline dự đoán trung vị |
| Dự báo nhu cầu từ chuỗi thời gian | `[B, H, D]`: $H$ bước, $D$ biến | LSTM/TCN/Transformer thời gian + forecast head | MAE/MSE hoặc pinball | MAE theo horizon, MASE khi phù hợp; baseline mùa vụ |
| Xếp hạng tài liệu theo truy vấn | Điểm cho mỗi cặp `(query, item)` | Bi-encoder/cross-encoder + scoring head | Pairwise logistic, listwise hoặc pointwise | NDCG@K, MRR; baseline BM25 |
| Sinh văn bản có điều kiện | Chuỗi token biến độ dài | Decoder tự hồi quy/encoder–decoder | Token cross-entropy theo teacher forcing | Độ đúng nội dung, tuân thủ yêu cầu, đánh giá người dùng; baseline mẫu cố định/truy hồi |

Trong bảng, `B` là số mẫu trong một batch; `C` số lớp; `D` số biến; `H` số bước cần dự báo. Hai chiều không gian có thể khác nhau dù cùng dùng MSE: `[B, 1]` là một giá trị hồi quy; `[B, H, D]` biểu diễn nhiều bước tương lai và đòi hỏi kiểm định theo thời gian.

Một số nguyên tắc khi tối ưu:

1. **Xác định đầu ra trước khi chọn loss.** `CrossEntropyLoss` của PyTorch nhận *logit* đa lớp và nhãn chỉ số lớp; `BCEWithLogitsLoss` nhận logit nhị phân/đa nhãn; không áp dụng `softmax` hoặc `sigmoid` lần nữa trước hai loss này.
2. **Giữ đúng phạm vi của phép so sánh.** Pairwise ranking phải so sánh ứng viên dương và âm trong **cùng một query/ngữ cảnh**; trộn hai query không liên quan làm mất ý nghĩa thứ tự.
3. **Tôn trọng trật tự thời gian.** Với dự báo, chỉ dùng đặc trưng thật sự có sẵn tại lúc phát dự báo và đặt mốc chia dữ liệu theo thời gian.
4. **Đối chiếu với baseline đơn giản.** Một mạng lớn có loss huấn luyện thấp không chứng minh lợi ích nếu thua logistic regression, dự đoán trung vị, baseline mùa vụ hoặc BM25 trên test phù hợp.
5. **Đo chất lượng ứng dụng.** Cân nhắc latency, bộ nhớ, chi phí suy luận, độ ổn định theo nhóm dữ liệu và sai số tại các trường hợp quan trọng; metric tổng hợp tốt chưa chắc đáp ứng sản phẩm.

### Ví dụ PyTorch: cùng là tensor, nhưng khác mục tiêu học

Đoạn mã sau minh họa **cách tính loss** từ các dự đoán giả lập; đây chưa phải mô hình được huấn luyện. Trong ứng dụng thực tế, các tensor dự đoán phải là đầu ra có gradient của mạng nơ-ron.

```python
import torch
import torch.nn.functional as F

# 1. Phân loại đa lớp: B=3 mẫu, C=3 lớp.
class_logits = torch.tensor([[2.1, 0.2, -0.4],
                             [-0.3, 1.8, 0.7],
                             [0.2, 0.4, 1.5]])
class_targets = torch.tensor([0, 1, 2])  # chỉ số lớp, không phải one-hot
loss_class = F.cross_entropy(class_logits, class_targets)

# 2. Hồi quy: dự đoán thời lượng (phút) cho 3 mẫu độc lập.
minutes_pred = torch.tensor([32.0, 45.0, 27.0])
minutes_true = torch.tensor([30.0, 42.0, 29.0])
loss_reg = F.smooth_l1_loss(minutes_pred, minutes_true)

# 3. Dự báo: B=2 chuỗi, H=3 bước tương lai, D=1 biến.
future_pred = torch.tensor([[[10.0], [11.0], [12.0]],
                            [[20.0], [21.0], [22.0]]])
future_true = torch.tensor([[[10.0], [12.0], [13.0]],
                            [[19.0], [20.0], [24.0]]])
loss_forecast = F.l1_loss(future_pred, future_true)

# 4. Xếp hạng: mỗi cặp điểm cùng thuộc một truy vấn.
score_positive = torch.tensor([2.0, 0.8, 1.3])
score_negative = torch.tensor([0.4, 1.1, 0.2])
loss_rank = -F.logsigmoid(score_positive - score_negative).mean()

# 5. Sinh văn bản tự hồi quy: token 1..T-1 là nhãn của
#    dự đoán từ tiền tố token 0..T-2 (teacher forcing).
tokens = torch.tensor([[1, 3, 4, 2, 0],
                       [1, 5, 6, 7, 2]])  # B=2, T=5
vocab_size = 8
next_token_logits = torch.randn(2, 4, vocab_size)  # model(tokens[:, :-1])
loss_generate = F.cross_entropy(
    next_token_logits.reshape(-1, vocab_size),
    tokens[:, 1:].reshape(-1),
)

print({
    'classification': loss_class.item(),
    'regression': loss_reg.item(),
    'forecasting': loss_forecast.item(),
    'ranking': loss_rank.item(),
    'generation': loss_generate.item(),
})
```

Trong ví dụ sinh token, số `0` chỉ là một ID token minh họa; nếu dùng padding trong dữ liệu thực, cần đánh dấu vị trí đệm và bỏ qua chúng khi tính loss (ví dụ `ignore_index=pad_id`). Khi sinh thực tế, mô hình nhận tiền tố hiện có, chọn/lấy mẫu token mới rồi lặp lại, thường với điều kiện dừng như EOS hoặc giới hạn số token.

## 5. Minh họa toàn bộ quy trình bằng một hệ thống học trực tuyến

Giả sử một nền tảng có văn bản câu hỏi, lịch sử học theo ngày, nội dung bài học và phản hồi từ người học. Cùng nguồn dữ liệu có thể hỗ trợ năm sản phẩm khác nhau:

| Mục tiêu sản phẩm | Xây dựng cặp đầu vào–đích | Kiểm định đúng mục tiêu |
|---|---|---|
| Phát hiện loại khó khăn của câu hỏi | Văn bản câu hỏi $\to$ một hoặc nhiều nhãn “kiến thức nền”, “cú pháp”, “đọc hiểu” | F1 từng loại; lưu ý các câu hỏi có nhiều vấn đề đồng thời |
| Ước lượng thời lượng làm bài | Đặc trưng bài và mức độ khó $\to$ số phút hoàn thành | MAE theo phút; kiểm tra sai số với bài quá dài/quá ngắn |
| Lập kế hoạch tải máy chủ tuần tới | Lịch sử lượt sử dụng đến hôm nay $\to$ lượt sử dụng từng ngày tuần sau | Backtest theo tuần, so baseline cùng thứ trong tuần |
| Gợi ý bài học phù hợp | Ngữ cảnh người học + tập bài ứng viên $\to$ thứ tự bài học | NDCG@5 và kiểm tra hiệu quả theo nhóm người học |
| Giải thích khái niệm theo câu hỏi | Câu hỏi + đoạn kiến thức có nguồn $\to$ đoạn giải thích mới | Kiểm tra độ đúng so với nguồn, mức dễ hiểu và tỷ lệ câu trả lời không được hỗ trợ |

**Quy trình thí nghiệm gợi ý:**

1. Viết rõ câu hỏi, đơn vị dự đoán, thời điểm được phép quan sát và hành động hệ thống sẽ thực hiện từ đầu ra.
2. Định nghĩa nhãn/đích và kiểm tra dữ liệu: thiếu nhãn, lớp hiếm, đơn vị đo khác nhau, cùng người học xuất hiện ở nhiều tập, nhãn click bị lệch do vị trí hiển thị.
3. Chia train/validation/test theo cách phản ánh triển khai. Với dữ liệu cùng người học hoặc cùng văn bản được sao chép, cân nhắc chia theo nhóm; với mọi đặc trưng phụ thuộc tương lai, phải dùng mốc thời gian thích hợp.
4. Huấn luyện baseline trước, sau đó thử kiến trúc học sâu cùng quy trình đánh giá. Giữ nguyên định nghĩa dữ liệu test để so sánh công bằng; điều chỉnh siêu tham số chỉ trên validation.
5. Ghi metric theo nhóm quan trọng, khoảng biến thiên qua các lần chạy, thời gian huấn luyện và chi phí suy luận. Quan sát ví dụ thất bại để xác định hạn chế ở dữ liệu, biểu diễn, loss hay mục tiêu.

Điểm chung của cả năm bài toán là mạng học **biểu diễn** từ dữ liệu; điều khác nhau là cách biến biểu diễn thành dự đoán, cách tính lỗi và cách xác nhận lợi ích. Ví dụ, cùng một encoder ngôn ngữ có thể phục vụ phân loại câu hỏi và tạo embedding cho truy hồi; nhưng mô hình sinh lời giải cần thành phần giải mã và tiêu chí đánh giá bổ sung.

## 6. Các lỗi thiết kế thường gặp

| Dấu hiệu | Vấn đề có thể xảy ra | Cách khắc phục |
|---|---|---|
| Accuracy = 98% nhưng gần như bỏ sót mọi trường hợp hiếm | Lệch lớp, chọn metric không phù hợp | Xem confusion matrix, recall/PR-AUC của lớp hiếm, điều chỉnh ngưỡng trên validation |
| MAE khá thấp nhưng dự đoán sai nặng ở các giá trị lớn | Metric trung bình che khuất lỗi theo vùng | Báo sai số theo phân vị/nhóm giá trị, cân nhắc Huber hoặc loss có trọng số khi có cơ sở nghiệp vụ |
| Dự báo rất tốt trên test xáo trộn nhưng kém khi chạy thật | Rò rỉ tương lai hoặc lệch phân phối theo thời gian | Chia thời gian và rolling backtest; kiểm tra tính sẵn có của từng đặc trưng tại thời điểm dự báo |
| Loss phân loại click giảm nhưng thứ tự kết quả tìm kiếm kém | Objective cấp ứng viên không khớp mục tiêu danh sách | Đánh giá NDCG@K/MRR theo query, thử pairwise/listwise và kiểm tra exposure bias |
| Perplexity tốt nhưng câu trả lời sai hoặc lặp lại | Chỉ số token không phản ánh đầy đủ chất lượng sinh | Đánh giá theo prompt thật, kiểm chứng dữ kiện, đo tuân thủ và độ đa dạng, có kiểm tra con người |

Trong thực nghiệm học sâu, **đúng loss chưa đủ**: mô hình có thể tối ưu tốt một đại lượng đại diện nhưng không cải thiện kết quả mà người dùng cần. Chọn task và metric phải bắt đầu từ bài toán vận hành.

## 7. Tự kiểm tra

Hãy phân loại các yêu cầu dưới đây và chỉ ra ít nhất một metric thích hợp trước khi xem gợi ý:

1. Phát hiện đồng thời tiếng chó sủa và tiếng xe trong một đoạn ghi âm.
2. Từ các đặc trưng của một bức ảnh, ước lượng độ sâu của từng pixel theo mét.
3. Dựa trên nhiệt độ 30 ngày đã qua, tính nhiệt độ cho 48 giờ tiếp theo.
4. Với mỗi câu truy vấn, đưa ba tài liệu liên quan nhất lên đầu danh sách kết quả.
5. Tạo một đoạn giải thích mới về gradient descent từ yêu cầu của người học.
6. Ước lượng khả năng một tài khoản sẽ ngừng sử dụng dịch vụ trong 14 ngày tới.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Phân loại đa nhãn**; có thể dùng F1 theo nhãn hoặc mAP/PR-AUC khi nhãn mất cân bằng.
2. **Hồi quy có cấu trúc không gian (dense regression)**; có thể dùng MAE/RMSE theo độ sâu, kiểm tra riêng các khoảng cách xa.
3. **Dự báo chuỗi thời gian 48 bước**, thường có đầu ra hồi quy; báo MAE theo chân trời dự báo và so với baseline mùa vụ.
4. **Xếp hạng**; NDCG@3 hoặc MRR tùy việc có nhiều tài liệu liên quan hay chỉ quan tâm kết quả đúng đầu tiên.
5. **Sinh văn bản có điều kiện**; đánh giá độ đúng, tính liên quan và mức dễ hiểu bằng tiêu chí nội dung kết hợp đánh giá người dùng.
6. **Phân loại nhị phân của sự kiện tương lai (dự báo rủi ro)**; có thể dùng PR-AUC, recall/F1 hoặc kiểm tra hiệu chuẩn xác suất; chia dữ liệu theo thời gian nếu dùng lịch sử hoạt động.

</details>

**Ghi nhớ:** Muốn biết đang giải bài toán nào, hãy hỏi lần lượt: mô hình **chọn nhãn**, **ước lượng số**, **dự đoán qua một mốc tương lai**, **sắp thứ tự ứng viên** hay **tạo mẫu mới**? Các đặc tính có thể kết hợp; nhiệm vụ chính được quyết định bởi đầu ra mà hệ thống sử dụng và tiêu chí đánh giá cuối cùng.
