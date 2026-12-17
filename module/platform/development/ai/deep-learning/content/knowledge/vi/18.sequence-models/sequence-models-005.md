# So sánh GRU với LSTM về tham số, tốc độ và chất lượng

> **Chương:** Mạng tuần tự  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cơ chế cổng và trạng thái của Gated Recurrent Unit (GRU) và Long Short-Term Memory (LSTM).
2. Tính số tham số của GRU/LSTM theo input size, hidden size, số tầng, số hướng và bias.
3. Giải thích vì sao GRU thường có ít phép tính cổng hơn nhưng không phải lúc nào cũng chạy nhanh hơn trên phần cứng thực tế.
4. Phân biệt bộ nhớ trạng thái ẩn của GRU với cặp trạng thái ẩn/trạng thái ô của LSTM.
5. Thiết kế phép so sánh công bằng về số tham số, ngân sách huấn luyện, tốc độ, bộ nhớ và chất lượng.
6. Chọn metric phù hợp cho phân loại chuỗi, gán nhãn từng bước, dự báo, nhận dạng tiếng nói và mô hình ngôn ngữ.
7. Cài đặt, đếm tham số và benchmark GRU/LSTM bằng PyTorch.
8. Diễn giải kết quả qua nhiều seed và nhóm dữ liệu, tránh kết luận rằng một kiến trúc luôn tốt hơn kiến trúc còn lại.

## 1. Bài toán so sánh GRU và LSTM

GRU và LSTM là hai kiến trúc mạng nơ-ron hồi quy có cổng (gated recurrent neural networks). Cả hai xử lý chuỗi theo thứ tự thời gian và duy trì trạng thái để mang thông tin từ bước trước sang bước sau.

Với chuỗi đầu vào:

\[
X=(x_1,x_2,\ldots,x_T),\qquad x_t\in\mathbb R^I,
\]

mạng tuần tự cập nhật trạng thái tại từng bước:

\[
h_t=f_\theta(x_t,h_{t-1}).
\]

Trong đó:

- \(T\): độ dài chuỗi.
- \(I\): số đặc trưng đầu vào ở mỗi bước.
- \(H\): hidden size, số chiều trạng thái ẩn.
- \(h_t\): trạng thái ẩn tại bước \(t\).
- \(\theta\): tập tham số học được.

Điểm chung của GRU và LSTM là dùng các cổng sigmoid để điều tiết lượng thông tin được giữ, ghi mới hoặc đưa ra. Điểm khác biệt chính là cách biểu diễn trạng thái và số cổng:

- **GRU:** có trạng thái ẩn \(h_t\), thường dùng hai cổng reset và update.
- **LSTM:** có trạng thái ẩn \(h_t\) và trạng thái ô \(c_t\), thường dùng bốn cổng input, forget, output và candidate.

Vì LSTM thường có bốn nhóm phép biến đổi cổng còn GRU có ba nhóm, LSTM thường có nhiều tham số hơn khi giữ nguyên input size và hidden size. Tuy nhiên, số tham số chỉ là một phần của so sánh. Chất lượng phụ thuộc dữ liệu, độ dài phụ thuộc cần học, hidden size, tối ưu hóa, regularization và điều kiện đánh giá. Tốc độ còn phụ thuộc kernel thực thi, phần cứng, batch size và cách đóng gói chuỗi.

### 1.1. Khi nào nên đặt câu hỏi so sánh?

Ví dụ thực tế:

- Phân loại trạng thái máy từ chuỗi cảm biến.
- Dự báo nhu cầu hoặc tải điện theo thời gian.
- Gán nhãn từng frame âm thanh hoặc token văn bản.
- Nhận dạng tiếng nói và chuỗi ký tự.
- Phân loại chuỗi hành vi hoặc log sự kiện.

Câu hỏi nghiên cứu cần cụ thể:

- Ở cùng hidden size, GRU có tiết kiệm tham số và bộ nhớ hơn bao nhiêu?
- Ở cùng ngân sách tham số, mô hình nào đạt chất lượng tốt hơn?
- Với độ dài chuỗi triển khai thực tế, kiến trúc nào có latency thấp hơn?
- LSTM có cải thiện đáng kể khi tín hiệu phụ thuộc dài hạn?
- GRU có đạt chất lượng tương đương với thời gian huấn luyện thấp hơn không?

Không có câu trả lời phổ quát nếu chưa xác định nhiệm vụ và điều kiện triển khai.

## 2. Cơ chế cổng của LSTM

LSTM duy trì hai trạng thái:

- **Cell state** \(c_t\): đường truyền bộ nhớ có thể giữ thông tin qua nhiều bước.
- **Hidden state** \(h_t\): biểu diễn được đưa ra cho tầng tiếp theo hoặc head dự đoán.

Với input \(x_t\) và hidden state trước đó \(h_{t-1}\), LSTM tính các cổng:

\[
i_t=\sigma(W_i x_t+U_i h_{t-1}+b_i),
\]

\[
f_t=\sigma(W_f x_t+U_f h_{t-1}+b_f),
\]

\[
o_t=\sigma(W_o x_t+U_o h_{t-1}+b_o),
\]

\[
g_t=\tanh(W_g x_t+U_g h_{t-1}+b_g).
\]

Trong đó:

- \(i_t\): input gate, điều tiết thông tin mới được ghi vào cell.
- \(f_t\): forget gate, điều tiết phần bộ nhớ cũ được giữ lại.
- \(o_t\): output gate, điều tiết phần cell được biểu diễn thành hidden state.
- \(g_t\): candidate cell content, nội dung ứng viên để cập nhật bộ nhớ.
- \(\sigma\): sigmoid, đưa giá trị về khoảng \((0,1)\).
- \(\tanh\): đưa giá trị về khoảng \((-1,1)\).

Cập nhật trạng thái:

\[
c_t=f_t\odot c_{t-1}+i_t\odot g_t,
\]

\[
h_t=o_t\odot\tanh(c_t).
\]

Ký hiệu \(\odot\) là nhân từng phần tử.

### 2.1. Trực giác về cell state

Nếu \(f_t\) gần 1 và \(i_t\) gần 0 ở một chiều, LSTM giữ gần như nguyên thông tin cũ ở chiều đó. Nếu \(i_t\) lớn, candidate \(g_t\) được ghi vào cell nhiều hơn. Output gate điều chỉnh lượng thông tin cell được đưa ra hidden state.

Đường cập nhật cộng:

\[
c_t=f_t\odot c_{t-1}+i_t\odot g_t
\]

giúp thông tin có một đường truyền qua nhiều bước, có thể hỗ trợ gradient đi qua thời gian tốt hơn so với một phép biến đổi phi tuyến lặp lại đơn giản. Cơ chế này là một lý do LSTM được thiết kế để học phụ thuộc dài hạn.

Tuy nhiên, LSTM không bảo đảm nhớ được mọi thông tin dài hạn. Nếu dữ liệu thiếu tín hiệu, chuỗi quá dài, tối ưu không phù hợp hoặc mô hình quá nhỏ, lợi ích của cell state có thể không xuất hiện.

### 2.2. Sơ đồ cập nhật LSTM

~~~mermaid
flowchart TD
    A["x_t và h_(t-1)"] --> B["Tính input / forget / output gates"]
    A --> C["Tính candidate g_t"]
    D["c_(t-1)"] --> E["f_t ⊙ c_(t-1)"]
    B --> E
    C --> F["i_t ⊙ g_t"]
    E --> G["c_t = phần cũ + phần mới"]
    F --> G
    G --> H["o_t ⊙ tanh(c_t)"]
    B --> H
    H --> I["h_t"]
    G --> J["Cell state truyền sang bước kế"]
~~~

## 3. Cơ chế cổng của GRU

GRU đơn giản hóa trạng thái của LSTM. GRU tiêu chuẩn duy trì một trạng thái ẩn \(h_t\), không có cell state riêng. Hai cổng thường dùng là:

- **Reset gate** \(r_t\): điều chỉnh lượng thông tin từ trạng thái cũ được dùng khi tạo candidate.
- **Update gate** \(z_t\): cân bằng giữa trạng thái cũ và trạng thái ứng viên mới.

Một dạng phương trình thường gặp:

\[
r_t=\sigma(W_r x_t+U_r h_{t-1}+b_r),
\]

\[
z_t=\sigma(W_z x_t+U_z h_{t-1}+b_z),
\]

\[
n_t=\tanh(W_nx_t+U_n(r_t\odot h_{t-1})+b_n),
\]

\[
h_t=(1-z_t)\odot n_t+z_t\odot h_{t-1}.
\]

Trong đó \(n_t\) là candidate hidden state. Khi \(z_t\) gần 1, trạng thái cũ được giữ nhiều hơn; khi \(z_t\) gần 0, candidate mới đóng góp nhiều hơn.

### 3.1. Trực giác về reset và update

Reset gate cho phép mô hình giảm ảnh hưởng của lịch sử trước đó khi tạo trạng thái ứng viên. Update gate kiểm soát mức thay đổi của trạng thái hiện tại.

GRU kết hợp cơ chế ghi/giữ thông tin trong một trạng thái duy nhất. Cách thiết kế này thường gọn hơn LSTM và có thể học hiệu quả trên nhiều tác vụ.

### 3.2. Lưu ý về biến thể phương trình GRU

Phương trình GRU có một số biến thể trong tài liệu và framework. Ví dụ, cách đặt reset gate trước hay sau phép biến đổi tuyến tính của hidden state có thể khác nhau. PyTorch mô tả candidate theo dạng:

\[
n_t=\tanh(W_{in}x_t+b_{in}
+r_t\odot(W_{hn}h_{t-1}+b_{hn})).
\]

Đây là chi tiết triển khai có thể làm kết quả khác với một công thức GRU khác. Khi tái lập nghiên cứu, hãy ghi framework, phiên bản và loại cell, không chỉ ghi tên “GRU”.

### 3.3. Sơ đồ cập nhật GRU

~~~mermaid
flowchart TD
    A["x_t và h_(t-1)"] --> B["Reset gate r_t"]
    A --> C["Update gate z_t"]
    A --> D["Candidate n_t"]
    B --> D
    D --> E["(1-z_t) ⊙ n_t"]
    C --> F["z_t ⊙ h_(t-1)"]
    E --> G["Cộng hai nhánh"]
    F --> G
    G --> H["h_t truyền sang bước kế"]
~~~

## 4. Khác biệt về trạng thái và luồng thông tin

| Đặc điểm | GRU | LSTM |
|---|---|---|
| Trạng thái | Hidden state \(h_t\) | Hidden state \(h_t\) và cell state \(c_t\) |
| Cổng tiêu chuẩn | Reset, update | Input, forget, output |
| Nhóm phép biến đổi cổng | 3 | 4 |
| Đường bộ nhớ riêng | Không có cell state tách biệt | Có cell state |
| Số tham số ở cùng \(I,H\) | Thường thấp hơn | Thường cao hơn |
| Trạng thái khởi tạo | \(h_0\) | \(h_0,c_0\) |
| API PyTorch | Trả output và \(h_n\) | Trả output và \((h_n,c_n)\) |

GRU không đơn giản là “LSTM bỏ một cổng”; hai kiến trúc có cách kết hợp thông tin khác nhau. Vì vậy, không thể suy ra mọi tính chất của GRU chỉ bằng cách đếm cổng.

### 4.1. Khi cần giữ thông tin dài hạn

Cell state của LSTM tạo một đường cập nhật có kiểm soát riêng. Điều này có thể hữu ích khi tác vụ cần duy trì tín hiệu qua nhiều bước hoặc có các mẫu phụ thuộc xa.

GRU vẫn có khả năng giữ thông tin dài hạn thông qua update gate. Trong nhiều dữ liệu thực tế, cơ chế đơn giản hơn đủ để học quan hệ cần thiết. Kết quả phụ thuộc chất lượng dữ liệu, độ dài chuỗi, số lượng mẫu, cách chuẩn hóa và capacity.

### 4.2. Streaming và dự đoán nhân quả

Cả GRU và LSTM một chiều đều có thể xử lý online: nhận \(x_t\), cập nhật trạng thái và dự đoán mà không cần thấy bước tương lai. LSTM phải truyền cả \(h_t\) và \(c_t\); GRU chỉ truyền \(h_t\).

Mô hình hai chiều (bidirectional) đọc chuỗi theo cả chiều xuôi và ngược, thường hữu ích cho phân loại/gán nhãn offline khi toàn chuỗi đã có. Nó không phù hợp cho dự báo nhân quả hoặc streaming thời gian thực nếu chiều ngược sử dụng các bước tương lai chưa quan sát.

## 5. Công thức số tham số

Đếm tham số giúp ước lượng capacity, dung lượng checkpoint và một phần chi phí tính toán. Với PyTorch `nn.GRU` và `nn.LSTM` mặc định:

- `bias=True`.
- Không dùng LSTM projection (`proj_size=0\)).
- Không dùng custom normalization bên trong cell.
- Mỗi layer/direction có ma trận input-to-hidden và hidden-to-hidden.
- Có hai vector bias: một cho phép biến đổi input và một cho phép biến đổi hidden state.

Đặt:

- \(I\): input size của layer.
- \(H\): hidden size.
- \(g\): số nhóm cổng, GRU có \(g=3\), LSTM có \(g=4\).

Số tham số cho một layer, một hướng:

\[
P=gHI+gH^2+2gH.
\]

Hay:

\[
\boxed{P=g(HI+H^2+2H).}
\]

Ba thành phần lần lượt là:

1. Input-to-hidden weights: \(gHI\).
2. Hidden-to-hidden weights: \(gH^2\).
3. Hai vector bias: \(2gH\).

### 5.1. Công thức GRU

\[
\boxed{
P_{\mathrm{GRU}}=3HI+3H^2+6H.
}
\]

### 5.2. Công thức LSTM

\[
\boxed{
P_{\mathrm{LSTM}}=4HI+4H^2+8H.
}
\]

### 5.3. Tỷ lệ tham số

Với cùng \(I,H\), cùng số layer/directions và cấu hình bias:

\[
\frac{P_{\mathrm{LSTM}}}{P_{\mathrm{GRU}}}
=\frac{4(HI+H^2+2H)}
{3(HI+H^2+2H)}
=\frac43.
\]

Do đó, LSTM có số tham số recurrent lớn hơn khoảng 33,3% so với GRU trong điều kiện so sánh này. Ngược lại, GRU có ít hơn 25% tham số so với LSTM nếu lấy LSTM làm mốc.

Tỷ lệ này áp dụng cho phần recurrent được so sánh với cùng hidden size. Toàn bộ mô hình còn có embedding, projection, classifier head, normalization hoặc các tầng khác; tỷ lệ tổng tham số của hai mô hình có thể khác.

## 6. Tính tham số với nhiều layer và bidirectional

Với mạng nhiều tầng, input size của tầng đầu là \(I\). Nếu mạng bidirectional, output của một tầng là nối hidden state hai hướng nên input size của tầng tiếp theo thường là \(2H\).

Đặt \(D\) là số hướng:

\[
D=
\begin{cases}
1,&\text{unidirectional}\\
2,&\text{bidirectional}.
\end{cases}
\]

Với \(L\) tầng, không projection và cùng hidden size \(H\), input size từng tầng:

\[
I_0=I,\qquad I_l=DH\quad(l\geq1).
\]

Tổng tham số recurrent:

\[
\boxed{
P_{\mathrm{total}}
=D\sum_{l=0}^{L-1}
g(HI_l+H^2+2H).
}
\]

Nếu không dùng bias, bỏ thành phần \(2gH\). Nếu dùng LSTM projection, công thức phải tính thêm projection matrix và hidden-to-hidden input dimension thay đổi; không áp dụng trực tiếp công thức trên.

### 6.1. Ví dụ một tầng

Cho:

- Input size \(I=32\).
- Hidden size \(H=128\).
- Một layer.
- Unidirectional.
- Bias bật.

GRU:

\[
P_{\mathrm{GRU}}
=3(128\times32+128^2+2\times128)
=62.208.
\]

LSTM:

\[
P_{\mathrm{LSTM}}
=4(128\times32+128^2+2\times128)
=82.944.
\]

Chênh lệch:

\[
82.944-62.208=20.736.
\]

LSTM có thêm 20.736 tham số recurrent, tương đương 33,3% so với GRU ở cấu hình này.

### 6.2. Ví dụ bidirectional hai tầng

Cho \(I=32\), \(H=128\), \(L=2\), \(D=2\). Tầng đầu nhận 32 features; tầng thứ hai nhận \(2H=256\) features từ hai hướng của tầng trước.

GRU:

\[
P=2\cdot3(128\cdot32+128^2+256)
+2\cdot3(128\cdot256+128^2+256).
\]

LSTM có cùng biểu thức nhưng thay hệ số 3 bằng 4. Vì cả hai đều có cùng \(I_l,H,L,D\), tỷ lệ recurrent vẫn là \(4/3\).

### 6.3. Kiểm tra bằng PyTorch

Không cần tự tin vào công thức bằng mắt; có thể đếm trực tiếp:

~~~python
import torch
from torch import nn

input_size = 32
hidden_size = 128

gru = nn.GRU(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
    bias=True,
)

lstm = nn.LSTM(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
    bias=True,
)

def count_parameters(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)

print("GRU:", count_parameters(gru))    # 62,208
print("LSTM:", count_parameters(lstm))  # 82,944
~~~

Đếm trên module recurrent chưa bao gồm embedding, projection hoặc head bên ngoài. Khi báo cáo toàn mô hình, cần đếm toàn bộ model object.

## 7. So sánh tốc độ tính toán

### 7.1. Số cổng gợi ý chi phí nhưng không quyết định latency

Ở cùng input size và hidden size:

- GRU tính ba nhóm gate/candidate.
- LSTM tính bốn nhóm gate/candidate và cập nhật thêm cell state.
- LSTM thường thực hiện nhiều phép nhân ma trận hơn và có nhiều tham số hơn.
- Cả hai đều có phụ thuộc tuần tự theo timestep: trạng thái bước \(t\) cần kết quả bước \(t-1\).

Vì vậy, GRU thường có lợi thế về số phép tính recurrent và bộ nhớ tham số. Nhưng số phép toán không chuyển thành tốc độ wall-clock theo tỷ lệ cố định.

### 7.2. Vì sao LSTM đôi khi vẫn nhanh hơn?

Framework có thể dùng các kernel fused khác nhau cho GRU và LSTM. Hiệu năng còn phụ thuộc:

- GPU/CPU, kiến trúc thiết bị và phiên bản driver.
- PyTorch, cuDNN và backend kernel.
- Batch size, sequence length và hidden size.
- Layout tensor, dtype và memory format.
- Chuỗi có độ dài khác nhau, padding và packing.
- Bidirectional, số layer và dropout.
- Kích thước head và các phép xử lý ngoài recurrent cell.

Một LSTM có thể được backend tối ưu tốt hơn GRU trên một cấu hình cụ thể. Do đó, chỉ kết luận về tốc độ sau benchmark trên phần cứng và shape gần với triển khai thực tế.

### 7.3. Những đại lượng cần đo

| Đại lượng | Ý nghĩa |
|---|---|
| Training step time | Thời gian forward + backward + optimizer step |
| Training throughput | Số sequence hoặc token xử lý mỗi giây |
| Inference latency | Thời gian dự đoán cho một batch/sequence |
| Streaming latency | Thời gian cập nhật trạng thái cho từng bước mới |
| Peak memory | Bộ nhớ GPU/RAM cao nhất trong train/inference |
| Checkpoint size | Dung lượng trọng số lưu trữ |
| Energy/cost | Năng lượng hoặc chi phí hạ tầng nếu có công cụ đo |

Đo training và inference riêng. Mô hình nhanh trong inference có thể không nhanh tương ứng trong backward; benchmark trên chuỗi rất ngắn cũng không đại diện cho chuỗi dài.

### 7.4. Độ dài chuỗi ảnh hưởng ra sao?

Cả hai kiến trúc cần lặp qua \(T\) bước. Khi \(T\) tăng:

- Số lần cập nhật recurrent tăng.
- Thời gian tuần tự tăng.
- Activation cần lưu cho backward tăng nếu không dùng checkpointing/truncated BPTT.
- Padding có thể gây lãng phí nếu batch chứa chuỗi dài ngắn khác nhau.

GRU có ít phép biến đổi cổng hơn mỗi timestep, nhưng cả GRU và LSTM vẫn có nút thắt tuần tự. Nếu yêu cầu song song hóa trên chuỗi dài là trọng tâm, cần cân nhắc TCN, convolution nhân quả hoặc Transformer như các họ kiến trúc khác.

## 8. So sánh bộ nhớ

Có ít nhất ba nguồn bộ nhớ:

1. **Tham số:** LSTM thường lớn hơn GRU ở cùng \(I,H\).
2. **Optimizer state:** Adam/AdamW thường giữ thêm các moment cho từng tham số, nên chênh lệch tham số kéo theo chênh lệch optimizer memory.
3. **Activation:** khi training, framework lưu các tensor trung gian qua từng timestep để backward; LSTM có thêm trạng thái cell và các cổng.

GRU thường có lợi thế bộ nhớ, đặc biệt khi sequence length, hidden size và batch lớn. Tuy nhiên, memory thực tế còn phụ thuộc kernel lưu activation, checkpointing, precision và cách đóng gói chuỗi.

### 8.1. Bidirectional làm tăng chi phí

Bidirectional dùng hai mạng recurrent chạy theo hai chiều. Số tham số recurrent gần gấp đôi so với unidirectional cùng cấu hình; output feature width cũng tăng từ \(H\) lên \(2H\). Head phía sau thường cần điều chỉnh input dimension.

### 8.2. Mixed precision và checkpointing

Mixed precision có thể giảm bộ nhớ và tăng tốc trên phần cứng hỗ trợ, nhưng cần kiểm tra độ ổn định số học. Activation checkpointing giảm bộ nhớ bằng cách tính lại một số activation trong backward, đổi lại tăng compute.

Không so một GRU chạy mixed precision với một LSTM chạy float32 rồi kết luận khác biệt đến từ kiến trúc.

## 9. So sánh chất lượng: không có kiến trúc thắng tuyệt đối

LSTM có cell state riêng, có thể có lợi khi dữ liệu chứa phụ thuộc dài hạn hoặc cần cơ chế ghi/giữ thông tin tách biệt. GRU có cấu trúc gọn hơn, có thể đạt chất lượng tương đương với ít tham số hơn hoặc hội tụ nhanh hơn trong một số tác vụ.

Các xu hướng này không phải quy luật bảo đảm:

- GRU có thể tốt hơn khi dữ liệu vừa phải, chuỗi không quá dài hoặc cần mô hình gọn.
- LSTM có thể tốt hơn khi tác vụ cần lưu thông tin qua nhiều bước và dữ liệu đủ để học thêm cổng.
- Hai mô hình có thể cho kết quả gần nhau nếu bài toán không cần bộ nhớ dài hạn phức tạp.
- Mô hình lớn hơn không tự động tốt hơn nếu dữ liệu ít hoặc nhãn nhiễu.

### 9.1. Những yếu tố ảnh hưởng chất lượng

- Độ dài chuỗi và khoảng cách phụ thuộc giữa tín hiệu với target.
- Số lượng chuỗi độc lập và độ đa dạng nguồn dữ liệu.
- Hidden size, số layer, bidirectional.
- Cách chuẩn hóa và xử lý missing values.
- Loss, optimizer, learning rate, clipping gradient.
- Padding, masking, sampling và class imbalance.
- Regularization, dropout và early stopping.
- Seed, checkpoint selection và domain shift.

Nếu một LSTM được tuning kỹ hơn GRU, kết quả tốt hơn không chứng minh riêng cell LSTM là nguyên nhân. Ngân sách tuning phải được công bố.

### 9.2. Chất lượng theo loại tác vụ

| Tác vụ | Metric có thể dùng | Câu hỏi quan trọng |
|---|---|---|
| Phân loại chuỗi | Accuracy, macro-F1, AUROC/PR-AUC | Lớp hiếm và nhóm nguồn có được nhận diện không? |
| Gán nhãn từng bước | Token/frame F1, precision/recall | Mô hình có giữ đúng ranh giới thời gian không? |
| Dự báo | MAE, RMSE, MASE theo horizon | Sai số tăng thế nào ở horizon xa? |
| Mô hình ngôn ngữ | Cross-entropy, perplexity | Dự đoán token kế tiếp có tốt hơn trên test không? |
| Nhận dạng tiếng nói | WER, CER | Lỗi theo recording, speaker và điều kiện nhiễu ra sao? |
| Phát hiện sự kiện | Event F1, onset/offset error | Có bỏ sót hoặc phát hiện trễ sự kiện không? |

Không dùng accuracy cho mọi tác vụ. Chọn metric theo mục tiêu và ghi rõ cách aggregate theo sequence, token, frame, recording hoặc thực thể.

## 10. Thiết kế so sánh công bằng

Một so sánh đáng tin cần tách câu hỏi “cell nào tốt hơn ở cùng kích thước ẩn?” khỏi câu hỏi “mô hình nào tốt hơn trong cùng ngân sách tham số/tính toán?”.

### 10.1. Thí nghiệm A: cùng hidden size

Giữ \(I,H,L,D\), bias, dropout và head tương ứng giống nhau. Đây là phép so sánh dễ diễn giải về thay đổi cell khi cùng hidden dimension.

Hệ quả: LSTM có khoảng 4/3 tham số recurrent của GRU. Nếu LSTM tốt hơn, kết quả có thể phản ánh cả cơ chế cell lẫn capacity lớn hơn.

### 10.2. Thí nghiệm B: gần cùng số tham số

Điều chỉnh hidden size để tổng tham số gần nhau. Vì thành phần \(H^2\) thường chiếm phần lớn khi hidden size lớn, xấp xỉ:

\[
3H_{\mathrm{GRU}}^2
\approx4H_{\mathrm{LSTM}}^2.
\]

Suy ra:

\[
H_{\mathrm{GRU}}
\approx\sqrt{\frac43}\,H_{\mathrm{LSTM}}.
\]

Đây chỉ là xấp xỉ khi các hạng tử theo \(H^2\) chiếm ưu thế; cần tính chính xác từ công thức có input size, bias, số layer và direction. Khi hidden size thay đổi, output width và capacity cũng thay đổi, nên đây là một câu hỏi so sánh khác.

### 10.3. Thí nghiệm C: cùng ngân sách thời gian

Cho mỗi kiến trúc cùng wall-clock hoặc compute budget và tối ưu trong giới hạn đó. Phép thử này trả lời mô hình nào mang lại chất lượng tốt hơn trong chi phí thực tế.

Cần công bố:
- Thời gian tuning.
- Số cấu hình đã thử.
- Số seed.
- Phần cứng và precision.
- Thời gian train/inference.
- Quy tắc chọn checkpoint.

### 10.4. Giữ dữ liệu và split nhất quán

Với chuỗi thời gian, split ngẫu nhiên theo cửa sổ có thể làm rò rỉ các timestep gần nhau giữa train và test. Cần chia theo thời gian, series, thiết bị hoặc thực thể tùy mục tiêu.

Ví dụ:
- Dự báo tương lai trên cùng cảm biến: train trước, validation/test sau.
- Dự báo trên cảm biến mới: group holdout theo sensor.
- Nhận dạng tiếng nói trên speaker mới: split theo speaker.
- Phân loại văn bản từ tài liệu mới: split theo document hoặc nguồn.

Fit normalization statistics trên train; áp dụng nguyên trạng cho validation/test.

### 10.5. Ngân sách tuning công bằng

Có hai giao thức hợp lệ:

- **Recipe cố định:** dùng cùng optimizer, LR, scheduler và số step để đo tác động của cell dưới một quy trình chung.
- **Tối ưu từng mô hình:** tuning riêng GRU/LSTM nhưng dùng ngân sách tìm kiếm, số seed và tiêu chí chọn tương đương.

Không nên tuning LSTM 100 cấu hình còn GRU chỉ một cấu hình mặc định rồi gọi kết quả là so sánh công bằng.

## 11. Cài đặt GRU và LSTM trong PyTorch

PyTorch cung cấp `nn.GRU` và `nn.LSTM`. Với `batch_first=True`, input có shape:

\[
X\in\mathbb R^{B\times T\times I}.
\]

Trong đó \(B\) là batch size, \(T\) là sequence length và \(I\) là input size.

### 11.1. Tạo hai recurrent layer tương ứng

~~~python
import torch
from torch import nn

batch_size = 16
sequence_length = 120
input_size = 32
hidden_size = 64

x = torch.randn(batch_size, sequence_length, input_size)

gru = nn.GRU(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
    bidirectional=False,
)

lstm = nn.LSTM(
    input_size=input_size,
    hidden_size=hidden_size,
    num_layers=1,
    batch_first=True,
    bidirectional=False,
)

gru_output, gru_h_n = gru(x)
lstm_output, (lstm_h_n, lstm_c_n) = lstm(x)

assert gru_output.shape == (batch_size, sequence_length, hidden_size)
assert gru_h_n.shape == (1, batch_size, hidden_size)

assert lstm_output.shape == (batch_size, sequence_length, hidden_size)
assert lstm_h_n.shape == (1, batch_size, hidden_size)
assert lstm_c_n.shape == (1, batch_size, hidden_size)
~~~

Output chứa hidden representation tại mọi timestep. Với GRU, state cuối là \(h_n\). Với LSTM, PyTorch trả cặp \((h_n,c_n)\).

### 11.2. Shape khi bidirectional và nhiều tầng

Với \(L\) layers và \(D\) directions:

- Hidden state có shape \((L\cdot D,B,H)\).
- Output có shape \((B,T,D\cdot H)\) khi `batch_first=True`.
- LSTM có cả \(h_n\) và \(c_n\) với shape \((L\cdot D,B,H)\).

Nếu dùng bidirectional, mỗi timestep có biểu diễn nối từ hai hướng. Với dự đoán online, không dùng hướng ngược nếu nó cần dữ liệu tương lai.

### 11.3. Sequence classifier dùng state cuối

~~~python
class RecurrentClassifier(nn.Module):
    def __init__(
        self,
        cell_type,
        input_size,
        hidden_size,
        num_classes,
        num_layers=1,
        bidirectional=False,
        dropout=0.0,
    ):
        super().__init__()

        recurrent = {
            "gru": nn.GRU,
            "lstm": nn.LSTM,
        }
        if cell_type not in recurrent:
            raise ValueError("cell_type must be 'gru' or 'lstm'")

        self.cell_type = cell_type
        self.bidirectional = bidirectional
        directions = 2 if bidirectional else 1

        self.rnn = recurrent[cell_type](
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=bidirectional,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.classifier = nn.Linear(
            hidden_size * directions,
            num_classes,
        )

    def forward(self, x):
        _, state = self.rnn(x)

        # LSTM trả (h_n, c_n); GRU trả h_n.
        h_n = state[0] if self.cell_type == "lstm" else state

        if self.bidirectional:
            # Hai hướng của layer cuối.
            representation = torch.cat(
                [h_n[-2], h_n[-1]], dim=1
            )
        else:
            representation = h_n[-1]

        return self.classifier(representation)

gru_model = RecurrentClassifier(
    "gru", input_size=32, hidden_size=64, num_classes=3
)
lstm_model = RecurrentClassifier(
    "lstm", input_size=32, hidden_size=64, num_classes=3
)

logits_gru = gru_model(x)
logits_lstm = lstm_model(x)
assert logits_gru.shape == (batch_size, 3)
assert logits_lstm.shape == (batch_size, 3)
~~~

Ví dụ trên giả định các chuỗi có cùng độ dài thực hoặc không có padding cần bỏ qua. Nếu batch chứa chuỗi padding, lấy state cuối theo timestep padding có thể làm sai biểu diễn. Hãy dùng packed sequences hoặc gather theo lengths.

### 11.4. Xử lý chuỗi có độ dài khác nhau

PyTorch hỗ trợ `pack_padded_sequence` để recurrent layer không xử lý các bước padding như dữ liệu thật:

~~~python
from torch.nn.utils.rnn import pack_padded_sequence

# x: (batch, max_length, input_size)
# lengths: số timestep hợp lệ của từng chuỗi
lengths = torch.tensor([120, 95, 80, 62, 41, 30])

packed = pack_padded_sequence(
    x[:len(lengths)],
    lengths.cpu(),
    batch_first=True,
    enforce_sorted=False,
)

packed_output, state = gru(packed)
~~~

Đối với LSTM, dùng cùng cách đóng gói; state trả về vẫn là \((h_n,c_n)\). Cần bảo đảm lengths tương ứng đúng từng mẫu và không lớn hơn chiều dài tensor. Với token/frame-level prediction, có thể dùng `pad_packed_sequence` để đưa output trở lại dạng padded và mask các vị trí không hợp lệ khi tính loss/metric.

### 11.5. Dropout trong nn.GRU/nn.LSTM

Tham số `dropout` của các module recurrent PyTorch áp dụng dropout giữa các recurrent layers, không áp dụng sau layer cuối. Với `num_layers=1`, dropout nội bộ này không tạo tác dụng như dropout giữa nhiều tầng. Nếu cần dropout ở đầu vào hoặc head, thêm module riêng và mô tả rõ vị trí.

## 12. Đếm tham số và so sánh capacity

Có thể đếm tham số toàn model:

~~~python
def count_trainable_parameters(model):
    return sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )

print("GRU classifier:", count_trainable_parameters(gru_model))
print("LSTM classifier:", count_trainable_parameters(lstm_model))
~~~

Nếu chỉ muốn đếm recurrent core, truyền `gru_model.rnn` hoặc `lstm_model.rnn`. Không so số tham số của recurrent core với toàn classifier.

### 12.1. Kiểm tra layer và direction

Các tên tham số trong PyTorch có thể gồm:
- `weight_ih_l0`: input-to-hidden weights của layer 0.
- `weight_hh_l0`: hidden-to-hidden weights.
- `bias_ih_l0`, `bias_hh_l0`: hai vector bias.
- Hậu tố `_reverse`: hướng ngược trong bidirectional model.
- Chỉ số layer tiếp theo: tham số của tầng sâu hơn.

Có thể in tên và shape để đối chiếu với công thức:

~~~python
for name, parameter in gru.named_parameters():
    print(name, tuple(parameter.shape), parameter.numel())
~~~

### 12.2. Các yếu tố làm công thức thay đổi

Công thức cơ bản ở mục 5 không bao gồm:
- LSTM projection (`proj_size > 0`).
- LayerNorm/custom normalization bên trong cell.
- Embedding hoặc input projection.
- Attention pooling hoặc classifier head.
- Weight tying hoặc parameter sharing.
- Biến thể GRU/LSTM tự cài đặt có số cổng khác.

Khi báo cáo, nêu rõ đếm tham số của phần nào và có tính tham số frozen/pretrained hay không.

## 13. Benchmark tốc độ đúng cách

Một phép benchmark tốt cần cùng input shape, batch size, dtype, thiết bị và số bước warm-up. Với GPU, thao tác là bất đồng bộ; cần đồng bộ trước khi dừng đồng hồ.

### 13.1. Benchmark inference

~~~python
import time
import torch

@torch.inference_mode()
def benchmark_inference(
    model,
    inputs,
    warmup=20,
    iterations=100,
):
    model.eval()

    for _ in range(warmup):
        model(inputs)

    if inputs.is_cuda:
        torch.cuda.synchronize(inputs.device)

    start = time.perf_counter()
    for _ in range(iterations):
        model(inputs)

    if inputs.is_cuda:
        torch.cuda.synchronize(inputs.device)

    elapsed = time.perf_counter() - start
    batch_size, sequence_length = inputs.shape[:2]

    return {
        "milliseconds_per_batch": elapsed * 1000 / iterations,
        "sequences_per_second": (
            iterations * batch_size / elapsed
        ),
        "timesteps_per_second": (
            iterations * batch_size * sequence_length / elapsed
        ),
    }
~~~

Sử dụng cùng tensor hoặc cùng batch samples cho GRU và LSTM:

~~~python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x_benchmark = torch.randn(64, 200, 32, device=device)

gru_bench_model = gru_model.to(device)
lstm_bench_model = lstm_model.to(device)

gru_speed = benchmark_inference(gru_bench_model, x_benchmark)
lstm_speed = benchmark_inference(lstm_bench_model, x_benchmark)

print("GRU:", gru_speed)
print("LSTM:", lstm_speed)
~~~

Đây là benchmark cho inference trên chuỗi có cùng độ dài. Nếu deployment có chuỗi ngắn/dài khác nhau, benchmark thêm các độ dài đại diện. Với streaming, đo latency từng bước cập nhật trạng thái thay vì chỉ đo toàn chuỗi.

### 13.2. Benchmark training

Training cần đo forward, loss, backward và optimizer step. Dùng cùng loss, batch, số warm-up và optimizer family/cấu hình tương ứng. Đồng bộ GPU trước và sau vùng đo. Không dùng `inference_mode()` trong training benchmark.

Một vòng lặp đo đơn giản:

~~~python
def train_step(model, optimizer, inputs, targets, criterion):
    model.train()
    optimizer.zero_grad(set_to_none=True)
    logits = model(inputs)
    loss = criterion(logits, targets)
    loss.backward()
    optimizer.step()
    return loss.detach()
~~~

Đo nhiều bước sau warm-up rồi báo:
- ms/step.
- sequences/second hoặc tokens/second.
- peak allocated memory.
- loss sau cùng và số step đã chạy.

Đừng chỉ benchmark forward nếu câu hỏi là thời gian huấn luyện.

### 13.3. Đo bộ nhớ GPU

~~~python
if torch.cuda.is_available():
    torch.cuda.reset_peak_memory_stats(device)

    # Chạy một batch training đại diện ở đây.

    torch.cuda.synchronize(device)
    peak_bytes = torch.cuda.max_memory_allocated(device)
    print("peak allocated MiB:", peak_bytes / (1024 ** 2))
~~~

Đo trên cùng quy trình và batch. Reset peak stats trước mỗi mô hình; tránh để model khác hoặc tensor tham chiếu còn sống làm sai kết quả. Memory allocator có thể giữ reserved memory khác với allocated memory, nên ghi rõ đại lượng báo cáo.

### 13.4. Các sai lầm benchmark thường gặp

- Đo lần chạy đầu tiên có chi phí khởi tạo kernel.
- Không synchronize GPU trước khi dừng đồng hồ.
- So GRU batch 32 với LSTM batch 64.
- So sequence length khác nhau hoặc mức padding khác nhau.
- Dùng dtype/precision khác nhau.
- Chỉ đo một lần và báo số tốt nhất.
- Đo CPU model nhưng input vẫn trên GPU hoặc ngược lại.
- Không đưa preprocessing, embedding hoặc head vào benchmark dù chúng nằm trong đường suy luận thực tế.

Nên chạy nhiều lần, báo median và percentile (ví dụ p95 latency), ghi phần cứng/phần mềm và dùng batch/sequence shape gần với production.

## 14. Quy trình huấn luyện và đánh giá chất lượng

Một protocol so sánh có thể theo các bước:

1. Chốt mục tiêu, đơn vị dự đoán và metric chính.
2. Chia dữ liệu theo thời gian hoặc thực thể độc lập.
3. Tạo input feature và normalization chỉ từ train.
4. Chọn hidden size/layer/direction theo hai protocol: cùng hidden size và gần cùng parameter budget.
5. Dành ngân sách tuning tương đương cho GRU/LSTM.
6. Chạy nhiều seed theo kế hoạch.
7. Chọn checkpoint bằng validation.
8. Khóa mô hình và đánh giá test một lần theo protocol.
9. Benchmark tốc độ và bộ nhớ trên thiết bị triển khai.
10. Phân tích metric theo độ dài chuỗi, nguồn dữ liệu và nhóm khó.

### 14.1. Kiểm soát leakage với cửa sổ chuỗi

Nếu tạo cửa sổ trượt từ một chuỗi cảm biến, hai cửa sổ liền kề có thể chia sẻ phần lớn timestep. Random split theo cửa sổ sẽ làm dữ liệu train và test gần như trùng nhau.

Ví dụ:
- Cửa sổ train: thời điểm 1–100.
- Cửa sổ test: thời điểm 2–101.

Hai mẫu có 99/100 timestep chung. Kết quả test khi đó có thể lạc quan.

Với dự báo tương lai, split theo thời gian và bảo đảm feature tại thời điểm dự đoán không dùng dữ liệu tương lai. Với dự đoán trên thiết bị mới, split theo sensor/device ID.

### 14.2. Đánh giá theo độ dài chuỗi

Metric tổng thể có thể che giấu việc LSTM/GRU chỉ hoạt động tốt với chuỗi ngắn. Chia test thành các nhóm độ dài đã định trước:

| Nhóm | Ví dụ | Câu hỏi |
|---|---|---|
| Ngắn | dưới 50 bước | Mô hình có overhead không cần thiết? |
| Trung bình | 50–200 bước | Chất lượng/tốc độ ở mức thường gặp? |
| Dài | trên 200 bước | Có suy giảm do phụ thuộc dài hoặc bộ nhớ? |

Các ngưỡng phải dựa vào phân phối dữ liệu thật. Báo số sequence và số thực thể độc lập từng nhóm.

### 14.3. Gradient clipping

RNN có thể gặp exploding gradients khi lan truyền ngược qua nhiều timestep. Có thể dùng gradient clipping:

~~~python
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Cùng một quy tắc clipping nên được áp dụng cho hai mô hình trong thí nghiệm so sánh, trừ khi nghiên cứu rõ ràng đang kiểm tra tác động của clipping. Ghi norm trước/sau clipping nếu cần phân tích.

## 15. Diễn giải kết quả và chọn kiến trúc

Bảng sau là **ví dụ giả định** để minh họa cách đọc trade-off, không phải benchmark phổ quát:

| Mô hình | Params recurrent | Macro-F1 | Train time/epoch | Inference latency |
|---|---:|---:|---:|---:|
| GRU, H=128 | 62.208 | 0,842 | 1,8 s | 4,2 ms |
| LSTM, H=128 | 82.944 | 0,851 | 2,2 s | 4,8 ms |
| GRU, H=148 | gần 82K | 0,850 | 2,0 s | 4,5 ms |

Từ bảng giả định:

- LSTM H=128 tốt hơn GRU H=128 khoảng 0,009 macro-F1, nhưng dùng nhiều tham số và thời gian hơn.
- GRU H=148 gần parameter budget của LSTM và có điểm gần tương đương; cần xem nhiều seed và CI để biết chênh lệch có ổn định không.
- Latency chỉ có ý nghĩa nếu được đo trên cùng thiết bị, batch, dtype và sequence length.
- Nếu ứng dụng yêu cầu latency dưới 5 ms, cả ba có thể đáp ứng trong phép đo giả định; cần đánh giá p95 và tải đồng thời trước triển khai.

### 15.1. Khi GRU là lựa chọn hợp lý

GRU đáng thử khi:
- Muốn mô hình nhỏ và dễ triển khai.
- Bộ nhớ hoặc latency bị giới hạn.
- Dữ liệu không cho thấy lợi ích rõ của cell state riêng.
- Cần baseline recurrent gọn để so với CNN/TCN/Transformer.
- Chất lượng GRU tương đương LSTM trong khoảng bất định cho phép.

### 15.2. Khi LSTM đáng thử

LSTM đáng thử khi:
- Tác vụ có phụ thuộc dài hạn hoặc cần cơ chế giữ thông tin riêng.
- Thí nghiệm validation cho thấy LSTM cải thiện metric quan trọng.
- Ngân sách tham số, memory và latency cho phép.
- Streaming cần duy trì cả hidden state và cell state để phục vụ logic mô hình.
- Có đủ dữ liệu để tận dụng số tham số bổ sung.

### 15.3. Khi cả hai đều không phù hợp

Nếu chuỗi rất dài và cần song song hóa, có thể thử TCN hoặc Transformer. Nếu tín hiệu có cấu trúc đa chiều, CNN/Conv1d hoặc mô hình lai có thể phù hợp. Lựa chọn phải dựa trên độ trễ, chất lượng, tính nhân quả, bộ nhớ và cách dữ liệu được cập nhật trong thực tế.

## 16. Những lỗi so sánh thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Kết luận GRU luôn nhanh hơn | Kernel/backend có thể khác | Benchmark trên thiết bị thực |
| So cùng hidden size rồi bỏ qua params | LSTM có nhiều tham số hơn | Báo cả same-hidden và matched-budget |
| Tuning một mô hình nhiều hơn | Ngân sách tìm kiếm không công bằng | Cùng protocol hoặc cùng tuning budget |
| Random split cửa sổ chuỗi | Leakage giữa các cửa sổ chồng lấn | Split theo thời gian/series/group |
| Dùng bidirectional cho online forecasting | Hướng ngược nhìn dữ liệu tương lai | Dùng unidirectional causal model |
| Lấy output cuối trên padded sequence | State có thể phụ thuộc padding | Packed sequence hoặc gather theo lengths |
| Quên LSTM trả tuple | Dùng nhầm state làm tensor | Lấy \(h_n\) từ tuple \((h_n,c_n)\) |
| Bỏ qua dropout semantics | Dropout nội bộ chỉ giữa layers | Thêm dropout head/input có chủ đích |
| Chỉ báo mean metric | Che giấu seed variability | Báo từng seed, SD/CI |
| Chỉ benchmark forward | Không phản ánh training cost | Đo forward/backward/optimizer riêng |
| Chọn mô hình bằng test | Test thành validation | Chọn trên validation, test khóa |

## 17. Bài tập tự kiểm tra

### Bài 1 — Tính số tham số một tầng

Cho \(I=40\), \(H=100\), một layer, unidirectional, bias bật.

1. Tính số tham số GRU.
2. Tính số tham số LSTM.
3. Chênh lệch bao nhiêu tham số?
4. Tỷ lệ LSTM/GRU là bao nhiêu?

### Bài 2 — Bidirectional hai tầng

Một mạng có input size 24, hidden size 64, hai layer, bidirectional, bias bật.

1. Input size của layer 0 là bao nhiêu?
2. Input size của layer 1 là bao nhiêu?
3. Số hướng \(D\) bằng bao nhiêu?
4. Viết tổng biểu thức tham số GRU và LSTM theo công thức trong bài.

### Bài 3 — Cùng hidden size và cùng parameter budget

Với hidden size lớn, xấp xỉ recurrent parameters bởi \(3H^2\) cho GRU và \(4H^2\) cho LSTM.

Nếu LSTM có \(H=192\), hãy ước lượng hidden size GRU có parameter budget gần tương đương. Vì sao cần tính lại bằng công thức đầy đủ trước khi chốt cấu hình?

### Bài 4 — Đọc state PyTorch

Một `nn.LSTM` có 3 layers, bidirectional, batch size 8 và hidden size 64.

1. Shape của \(h_n\) và \(c_n\) là gì?
2. Shape output với `batch_first=True\) là gì nếu sequence length là 120?
3. Representation nối hai hướng ở layer cuối lấy những slice nào?

### Bài 5 — Benchmark không đồng nhất

Nhóm đo GRU trên GPU với batch 64, sequence length 200, float16; LSTM trên CPU với batch 16, sequence length 100, float32. GRU nhanh hơn 10 lần.

Có thể kết luận GRU nhanh hơn không? Hãy nêu ít nhất bốn điều kiện cần chuẩn hóa để so sánh.

### Bài 6 — Chọn metric theo tác vụ

Chọn metric chính và ít nhất một metric bổ trợ cho:
1. Phân loại trạng thái máy mất cân bằng.
2. Dự báo tải điện 24 giờ.
3. Nhận dạng tiếng nói.
4. Gán nhãn từng token trong văn bản.

Giải thích vì sao accuracy không phù hợp cho mọi trường hợp.

### Bài 7 — Leakage chuỗi thời gian

Một chuỗi cảm biến được chuyển thành cửa sổ dài 100, stride 1. Nhóm random split 80/20 theo cửa sổ. Vì sao kết quả test có thể lạc quan? Đề xuất cách split theo mục tiêu dự báo tương lai.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.**

Với \(I=40,H=100\):

\[
P_{\mathrm{GRU}}=3(100\cdot40+100^2+2\cdot100)
=3(4.000+10.000+200)=42.600.
\]

\[
P_{\mathrm{LSTM}}=4(4.000+10.000+200)=56.800.
\]

Chênh lệch là 14.200; tỷ lệ \(56.800/42.600=4/3\).

**Bài 2.** \(D=2\). Layer 0 nhận \(I_0=24\); layer 1 nhận \(I_1=DH=128\). Tổng GRU:

\[
P_{\mathrm{GRU}}=
2\cdot3(64\cdot24+64^2+2\cdot64)
+2\cdot3(64\cdot128+64^2+2\cdot64).
\]

LSTM có cùng biểu thức nhưng hệ số 3 thay bằng 4. Output shape là \((8,120,128)\); hidden/cell shape là \((4,8,64)\).

**Bài 3.**

\[
H_{\mathrm{GRU}}\approx\sqrt{4/3}\cdot192\approx221{,}7.
\]

Có thể thử \(H\) gần 222. Công thức đầy đủ còn có \(HI\), bias, số layer và direction; head cũng thay đổi theo hidden size nên phải đếm toàn model.

**Bài 4.** \(L\cdot D=3\cdot2=6\). Cả \(h_n,c_n\) có shape \((6,8,64)\). Output shape \((8,120,128)\). Hai hướng của layer cuối là \(h_n[-2]\) và \(h_n[-1]\); nối theo chiều feature thành \((8,128)\).

**Bài 5.** Không. Thiết bị, batch, sequence length và dtype khác nhau nên phép so sánh không kiểm soát. Cần dùng cùng thiết bị, cùng batch/sequence shape, cùng dtype/precision, cùng warm-up và số lần lặp, cùng trạng thái eval/train, cùng cách đồng bộ GPU; benchmark thêm training nếu mục tiêu là tốc độ huấn luyện.

**Bài 6.**
1. Phân loại máy mất cân bằng: macro-F1 hoặc PR-AUC; bổ sung recall lớp sự cố và confusion matrix.
2. Dự báo tải điện: MAE/RMSE theo horizon; bổ sung MASE hoặc lỗi theo thời điểm cao điểm.
3. Nhận dạng tiếng nói: WER; bổ sung CER và phân tích theo speaker/recording.
4. Gán nhãn token: macro-F1 hoặc entity-level F1; bổ sung precision/recall theo loại nhãn. Accuracy có thể bị lớp phổ biến áp đảo hoặc không phản ánh ranh giới/entity.

**Bài 7.** Các cửa sổ stride 1 chia sẻ 99/100 timestep giữa hai cửa sổ liền kề. Train có thể chứa gần như toàn bộ nội dung của cửa sổ test, làm metric lạc quan. Với forecasting, chia theo thời gian: train ở giai đoạn trước, validation ở giai đoạn sau và test ở giai đoạn mới nhất; bảo đảm target horizon không chồng lấn trái quy tắc. Nếu mục tiêu là cảm biến mới, group holdout theo sensor.

## 18. Checklist trước khi chọn GRU hoặc LSTM

- [ ] Đã xác định nhiệm vụ, đơn vị dự đoán và metric chính.
- [ ] Đã kiểm tra độ dài chuỗi, số feature và cấu trúc phụ thuộc thời gian.
- [ ] Split theo thời gian hoặc thực thể độc lập phù hợp, không leakage cửa sổ.
- [ ] Đã xác định unidirectional hay bidirectional theo yêu cầu causal/online.
- [ ] Đã ghi input size, hidden size, số layers, directions và bias.
- [ ] Đã tính/đếm tham số của recurrent core và toàn model.
- [ ] Có cả so sánh cùng hidden size và cân nhắc matched-parameter budget.
- [ ] GRU/LSTM dùng cùng dữ liệu, preprocessing, metric và ngân sách tuning.
- [ ] Đã chạy nhiều seed hoặc nêu rõ giới hạn chỉ có một seed.
- [ ] Đã đo training throughput, inference latency và peak memory riêng.
- [ ] Benchmark dùng cùng thiết bị, dtype, batch và sequence length; có warm-up/synchronize.
- [ ] Chuỗi padding được xử lý bằng lengths/masks/packed sequence đúng cách.
- [ ] LSTM state tuple và GRU hidden state được xử lý đúng trong code.
- [ ] Metric được báo cáo theo lớp, độ dài chuỗi và nguồn dữ liệu quan trọng.
- [ ] Checkpoint được chọn bằng validation; test giữ độc lập.
- [ ] Quyết định cuối xét cả chất lượng, độ ổn định, chi phí và điều kiện triển khai.

## Kết luận

GRU và LSTM đều là mạng tuần tự có cổng, nhưng tổ chức trạng thái khác nhau. GRU dùng một hidden state và ba nhóm cổng, còn LSTM duy trì cả hidden state lẫn cell state với bốn nhóm cổng. Trong cấu hình PyTorch tiêu chuẩn cùng input size và hidden size, LSTM có số tham số recurrent bằng \(4/3\) GRU; GRU vì thế thường gọn hơn về tham số và có tiềm năng tiết kiệm bộ nhớ/tính toán.

Tuy vậy, số cổng không quyết định hoàn toàn tốc độ thực tế, và nhiều tham số hơn không bảo đảm chất lượng tốt hơn. Cần so sánh ở cùng hidden size, gần cùng parameter budget và/hoặc cùng ngân sách thời gian; đo latency, throughput và memory trên phần cứng thực; đánh giá metric phù hợp qua nhiều seed và split đúng theo thời gian/thực thể. Lựa chọn GRU hay LSTM cuối cùng phải dựa trên chất lượng, độ ổn định, chi phí và yêu cầu streaming của tác vụ cụ thể.
