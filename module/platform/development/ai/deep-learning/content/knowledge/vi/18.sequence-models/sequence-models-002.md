# Vanilla RNN và lan truyền ngược theo thời gian

Dữ liệu tuần tự có một đặc điểm quan trọng: **ý nghĩa của phần tử hiện tại thường phụ thuộc vào những gì đã xuất hiện trước đó**. Trong câu văn, từ đứng trước ảnh hưởng cách hiểu từ tiếp theo; trong âm thanh, tín hiệu ở thời điểm hiện tại phụ thuộc diễn tiến trước đó; trong chuỗi thời gian, giá trị hôm nay có thể liên quan đến xu hướng của nhiều bước trước.

Vanilla Recurrent Neural Network (Vanilla RNN) xử lý dữ liệu theo từng bước thời gian và duy trì một **trạng thái ẩn** (*hidden state*) để mang thông tin từ quá khứ sang hiện tại. Khi huấn luyện, mô hình cần tính gradient qua nhiều bước thời gian. Cơ chế này gọi là **lan truyền ngược theo thời gian** (*Backpropagation Through Time — BPTT*).

Bài học thuộc chương **Mạng tuần tự** của mô-đun **AI_DEEP_LEARNING**. Nội dung trình bày cách Vanilla RNN cập nhật trạng thái, cách BPTT tính gradient cho các tham số dùng chung ở mọi thời điểm, vì sao gradient có thể biến mất hoặc bùng nổ, và cách triển khai huấn luyện bằng PyTorch cho văn bản, âm thanh, chuỗi thời gian cùng các dữ liệu tuần tự khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích trạng thái ẩn và cơ chế chia sẻ tham số theo thời gian của Vanilla RNN.
2. Viết phương trình forward cho RNN một chiều với activation tanh.
3. Phân biệt bài toán many-to-one, one-to-many và many-to-many.
4. Mô tả cách unroll RNN thành đồ thị tính toán theo thời gian.
5. Suy ra gradient của BPTT đối với trọng số đầu vào, trọng số hồi quy, trọng số đầu ra và bias.
6. Giải thích hiện tượng vanishing gradient và exploding gradient qua tích Jacobian.
7. Phân biệt full BPTT với truncated BPTT và hiểu giới hạn của việc cắt đồ thị.
8. Cài đặt Vanilla RNN bằng nn.RNN, nn.RNNCell và huấn luyện với autograd.
9. Xử lý padding, độ dài chuỗi, hidden state và gradient clipping đúng cách.
10. Đánh giá những trường hợp Vanilla RNN phù hợp hoặc khó đáp ứng.

## 2. Dữ liệu tuần tự và trạng thái ẩn

### 2.1. Biểu diễn một chuỗi

Một chuỗi có độ dài \(T\) gồm các vector đầu vào:

\[
X=(x_1,x_2,\ldots,x_T),
\qquad x_t\in\mathbb R^{D}.
\]

Trong batch gồm \(B\) chuỗi có cùng độ dài, tensor thường có dạng:

\[
X\in\mathbb R^{B\times T\times D}
\]

nếu dùng batch_first=True trong PyTorch. Nếu dùng quy ước time-first, shape thường là \((T,B,D)\).

Ý nghĩa của \(x_t\) phụ thuộc miền dữ liệu:

| Miền dữ liệu | Một bước thời gian có thể là |
|---|---|
| Văn bản | Vector embedding của một token |
| Âm thanh | Feature frame, spectrogram frame hoặc một đoạn tín hiệu |
| Chuỗi thời gian | Vector gồm các biến đo tại một thời điểm |
| Video | Feature của một frame |
| Sự kiện | Vector mô tả một sự kiện theo thứ tự xảy ra |
| Đồ thị động | Feature của node/graph tại một thời điểm hoặc một sự kiện trong chuỗi |

RNN không tự quyết định ý nghĩa của một bước thời gian. Người thiết kế pipeline phải xác định thứ tự, cách biểu diễn, sampling interval, padding và cách tạo nhãn.

### 2.2. Trạng thái ẩn mang thông tin quá khứ

Vanilla RNN nhận đầu vào hiện tại \(x_t\) và trạng thái trước đó \(h_{t-1}\), sau đó tính trạng thái mới:

\[
h_t=f(x_t,h_{t-1}).
\]

Trạng thái \(h_t\) là một vector có kích thước cố định, tóm tắt thông tin mà mạng giữ lại từ phần chuỗi đã đọc. Nó không phải bản sao đầy đủ của mọi phần tử quá khứ; mô hình phải học cách mã hóa thông tin hữu ích vào vector có kích thước hữu hạn này.

Trạng thái ban đầu thường được đặt bằng vector 0:

\[
h_0=\mathbf 0,
\]

hoặc được khởi tạo bằng một vector học được, hay truyền từ đoạn trước trong tác vụ xử lý luồng liên tục.

## 3. Phương trình Vanilla RNN

### 3.1. Công thức cập nhật trạng thái

Một Vanilla RNN cơ bản dùng activation tanh:

\[
\boxed{
h_t=\tanh(W_{xh}x_t+W_{hh}h_{t-1}+b_h)
}
\]

Trong đó:

- \(x_t\in\mathbb R^D\): đầu vào ở bước \(t\).
- \(h_{t-1}\in\mathbb R^H\): trạng thái ẩn trước đó.
- \(W_{xh}\in\mathbb R^{H\times D}\): trọng số đầu vào.
- \(W_{hh}\in\mathbb R^{H\times H}\): trọng số hồi quy.
- \(b_h\in\mathbb R^H\): bias của trạng thái ẩn.
- \(h_t\in\mathbb R^H\): trạng thái ẩn mới.

Ta có thể đặt:

\[
a_t=W_{xh}x_t+W_{hh}h_{t-1}+b_h,
\qquad h_t=\tanh(a_t).
\]

Một lớp RNN có thể tạo đầu ra ở mỗi bước:

\[
o_t=W_{hy}h_t+b_y.
\]

Trong phân loại nhiều lớp:

\[
p_t=\operatorname{softmax}(o_t).
\]

Với hồi quy, \(o_t\) có thể được dùng trực tiếp làm giá trị dự đoán, hoặc đi qua một activation phù hợp với miền target.

### 3.2. Chia sẻ tham số theo thời gian

Một đặc điểm cốt lõi của RNN là **cùng một bộ trọng số được sử dụng ở mọi bước thời gian**:

- \(W_{xh}\) được dùng cho mọi \(x_t\).
- \(W_{hh}\) được dùng để chuyển trạng thái ở mọi bước.
- \(W_{hy}\) được dùng ở mọi bước nếu mô hình xuất đầu ra theo thời gian.

Do đó, số tham số của lớp không tăng theo độ dài chuỗi \(T\). Khi chuỗi dài hơn, mô hình thực hiện thêm các phép tính với cùng bộ tham số.

Đây là điểm khác với cách tạo một mạng feed-forward riêng cho từng vị trí chuỗi. Chia sẻ tham số giúp RNN xử lý chuỗi có độ dài thay đổi, miễn là pipeline và tác vụ cho phép.

### 3.3. Ví dụ kích thước

Giả sử:

- Input size \(D=16\).
- Hidden size \(H=32\).
- Output size \(K=5\).

Khi đó:

| Tham số | Shape |
|---|---|
| \(W_{xh}\) | \(32\times16\) |
| \(W_{hh}\) | \(32\times32\) |
| \(b_h\) | \(32\) |
| \(W_{hy}\) | \(5\times32\) |
| \(b_y\) | \(5\) |

Trong phương trình lý thuyết, hai bias của phép cập nhật trạng thái được gộp thành một vector \(b_h\). PyTorch nn.RNN lưu riêng bias đầu vào và bias hồi quy (bias_ih_l0 và bias_hh_l0), rồi cộng chúng trong phép tính. Vì vậy, khi bias được bật, số phần tử tham số được đếm trực tiếp từ module PyTorch có thêm \(H\) phần tử so với cách đếm một vector bias gộp. Khi báo cáo số tham số của implementation, hãy đếm trực tiếp từ model.parameters().

Nếu mỗi bước đều có output, số tham số không đổi dù chuỗi dài 10 hay 1.000 bước. Tuy nhiên, thời gian forward/backward và bộ nhớ lưu activation sẽ tăng theo \(T\).

## 4. Các kiểu bài toán tuần tự

RNN có thể được dùng theo nhiều cách tùy vị trí cần dự đoán.

### 4.1. Many-to-one

Nhiều bước đầu vào tạo một dự đoán cuối cùng:

\[
(x_1,\ldots,x_T)\longrightarrow \hat y.
\]

Ví dụ: phân loại cảm xúc câu văn, phân loại một đoạn âm thanh, dự đoán trạng thái thiết bị từ lịch sử cảm biến hoặc phân loại một chuỗi sự kiện.

Một cách đơn giản là dùng trạng thái cuối \(h_T\) làm biểu diễn chuỗi:

\[
\hat y=g(h_T).
\]

Nếu chuỗi có độ dài khác nhau, phải lấy trạng thái tại bước cuối hợp lệ, không lấy hidden state sau các vị trí padding.

### 4.2. Many-to-many đồng bộ

Mỗi bước đầu vào có một nhãn tương ứng:

\[
(x_1,\ldots,x_T)
\longrightarrow
(\hat y_1,\ldots,\hat y_T).
\]

Ví dụ: gán nhãn từng token, nhận dạng hoạt động theo frame, phát hiện trạng thái bất thường theo thời điểm hoặc gán nhãn từng đoạn âm thanh.

Đầu ra tại bước \(t\) thường được tính từ \(h_t\):

\[
\hat y_t=g(h_t).
\]

Loss được tính trên các vị trí hợp lệ của chuỗi.

### 4.3. One-to-many và dự đoán tự hồi quy

Trong one-to-many, một vector hoặc trạng thái ban đầu có thể khởi động chuỗi đầu ra. Trong dự đoán tự hồi quy, mô hình dự đoán bước kế tiếp dựa trên trạng thái và đầu vào trước đó:

\[
\hat x_{t+1}=g(h_t).
\]

Khi huấn luyện, có thể dùng **teacher forcing**: đưa giá trị thật ở bước trước vào để dự đoán bước kế tiếp. Khi inference, mô hình thường phải dùng chính dự đoán trước đó làm đầu vào. Sự khác biệt giữa hai chế độ cần được tính đến khi đánh giá khả năng sinh chuỗi.

### 4.4. Chọn loss theo tác vụ

| Tác vụ | Đầu ra | Loss thường dùng |
|---|---|---|
| Phân loại chuỗi | Một vector logits | Cross-entropy |
| Gán nhãn theo bước | Logits tại mỗi bước | Cross-entropy có mask |
| Hồi quy chuỗi | Giá trị tại mỗi bước | MSE hoặc MAE |
| Dự đoán token kế tiếp | Phân phối token | Cross-entropy, có mask padding |
| Dự đoán nhiều biến | Vector giá trị ở mỗi bước | MSE/MAE hoặc loss theo phân phối |

Không nên dùng cùng một cách tính loss cho mọi tác vụ. Cần xác định target được căn chỉnh với input ở bước nào, vị trí padding nào bị loại khỏi loss và loss được lấy tổng hay trung bình.

## 5. Unroll RNN theo thời gian

### 5.1. Từ vòng lặp thành đồ thị tính toán

RNN được gọi là mạng hồi quy vì trạng thái tại bước hiện tại phụ thuộc trạng thái bước trước. Khi tính gradient, ta có thể **unroll** (mở cuộn) mạng thành một chuỗi các phép tính:

~~~text
h0 ──► [RNN cell] ──► h1 ──► [RNN cell] ──► h2 ──► ... ──► hT
          ▲                    ▲                            ▲
          │                    │                            │
          x1                   x2                           xT
          │                    │                            │
          ▼                    ▼                            ▼
         o1                   o2                           oT
~~~

Mỗi ô RNN cell có cùng trọng số \(W_{xh},W_{hh},b_h\). Đồ thị được mở theo thời gian để autograd có thể lần ngược từ loss về các trạng thái trước.

Việc unroll không tạo ra \(T\) bộ tham số khác nhau. Nó tạo ra \(T\) lần sử dụng cùng tham số trong đồ thị tính toán.

### 5.2. Hàm loss trên chuỗi

Nếu có nhãn ở mỗi bước, loss tổng quát có thể viết:

\[
\mathcal L
=
\sum_{t=1}^{T}\ell_t(o_t,y_t).
\]

Nếu chỉ có nhãn ở bước cuối:

\[
\mathcal L=\ell_T(o_T,y).
\]

Với batch và chuỗi có padding, cần chỉ tính loss trên vị trí hợp lệ. Gọi \(m_{b,t}\in\{0,1\}\) là mask hợp lệ:

\[
\mathcal L
=
\frac{
\sum_{b=1}^{B}\sum_{t=1}^{T}
m_{b,t}\ell_{b,t}
}{
\sum_{b=1}^{B}\sum_{t=1}^{T}m_{b,t}
}.
\]

Mẫu số phải lớn hơn 0. Nếu không có vị trí hợp lệ, batch cần được xử lý riêng thay vì chia cho 0.

## 6. Backpropagation Through Time (BPTT)

BPTT là cách áp dụng chain rule qua đồ thị RNN đã unroll. Khi loss ở một bước phụ thuộc các trạng thái trước đó, gradient phải truyền ngược qua các phép cập nhật trạng thái theo thứ tự thời gian ngược.

### 6.1. Gradient ở đầu ra

Với đầu ra logits:

\[
o_t=W_{hy}h_t+b_y,
\]

đặt:

\[
\delta_t^o
=
\frac{\partial\mathcal L}{\partial o_t}.
\]

Nếu dùng softmax cùng cross-entropy cho một vị trí có nhãn one-hot \(y_t\), ta có:

\[
\delta_t^o=p_t-y_t
\]

khi loss của vị trí đó chưa được nhân hệ số reduction/mask. Nếu loss là trung bình, cần nhân thêm hệ số tương ứng.

Gradient theo tham số đầu ra:

\[
\boxed{
\frac{\partial\mathcal L}{\partial W_{hy}}
=
\sum_{t=1}^{T}\delta_t^o h_t^\top
}
\]

\[
\boxed{
\frac{\partial\mathcal L}{\partial b_y}
=
\sum_{t=1}^{T}\delta_t^o
}
\]

Tổng theo thời gian xuất hiện vì cùng một \(W_{hy}\) và \(b_y\) được dùng ở mọi bước.

### 6.2. Gradient đi ngược qua trạng thái ẩn

Đặt:

\[
a_t=W_{xh}x_t+W_{hh}h_{t-1}+b_h,
\qquad h_t=\tanh(a_t).
\]

Gọi:

\[
g_t=\frac{\partial\mathcal L}{\partial a_t}.
\]

Đạo hàm của tanh theo từng phần tử:

\[
\frac{\partial h_t}{\partial a_t}
=
1-h_t^2.
\]

Tại bước \(t\), gradient từ loss ở chính bước đó đi vào qua đầu ra, còn gradient từ các bước tương lai đi ngược qua kết nối hồi quy. Do đó:

\[
\boxed{
g_t=
\left(
W_{hy}^{\top}\delta_t^o+
W_{hh}^{\top}g_{t+1}
\right)
\odot(1-h_t^2)
}
\]

với quy ước \(g_{T+1}=0\) nếu không có bước tương lai sau \(T\).

Nếu loss chỉ được tính ở bước cuối, \(\delta_t^o=0\) tại các bước không có output loss trực tiếp. Gradient vẫn có thể truyền về các bước trước thông qua hạng \(W_{hh}^{\top}g_{t+1}\).

Công thức trên cho thấy BPTT có hai nguồn gradient tại mỗi thời điểm: tín hiệu từ loss của chính thời điểm đó và tín hiệu được truyền ngược từ trạng thái ở các thời điểm sau.

### 6.3. Gradient theo trọng số hồi quy và đầu vào

Từ:

\[
a_t=W_{xh}x_t+W_{hh}h_{t-1}+b_h,
\]

ta có:

\[
\boxed{
\frac{\partial\mathcal L}{\partial W_{xh}}
=
\sum_{t=1}^{T}g_t x_t^\top
}
\]

\[
\boxed{
\frac{\partial\mathcal L}{\partial W_{hh}}
=
\sum_{t=1}^{T}g_t h_{t-1}^\top
}
\]

\[
\boxed{
\frac{\partial\mathcal L}{\partial b_h}
=
\sum_{t=1}^{T}g_t
}
\]

Gradient theo \(W_{hh}\) là tổng đóng góp ở mọi bước vì cùng ma trận hồi quy được tái sử dụng trong cả chuỗi. Tương tự, gradient theo \(W_{xh}\) cộng các đóng góp từ từng vector đầu vào.

Gradient theo trạng thái khởi tạo cũng có thể được tính:

\[
\frac{\partial\mathcal L}{\partial h_0}
=
W_{hh}^{\top}g_1.
\]

Nếu \(h_0\) là tham số học được, gradient này có thể dùng để cập nhật nó. Nếu \(h_0\) được đặt bằng 0 cố định, không cần cập nhật.

### 6.4. BPTT là tổng gradient qua các lần dùng chung tham số

~~~text
               cùng Wxh, Whh, bh
                      │
       ┌──────────────┼──────────────┐
       ▼              ▼              ▼
    Cell t=1        Cell t=2       Cell t=T
       │              │              │
      g1             g2             gT
       └──────────────┴──────────────┘
                      │
              cộng gradient theo t
                      │
                cập nhật một bộ W
~~~

Đây là lý do gradient của RNN được cộng qua thời gian. Nếu vô tình tạo một bộ trọng số riêng cho từng bước, mô hình sẽ không còn là Vanilla RNN chia sẻ tham số theo thời gian như định nghĩa ban đầu.

## 7. Vì sao gradient có thể biến mất hoặc bùng nổ?

### 7.1. Tích Jacobian qua nhiều bước

Khi truyền gradient từ \(h_T\) về \(h_t\), chain rule tạo tích các Jacobian:

\[
\frac{\partial h_T}{\partial h_t}
=
\prod_{k=t+1}^{T}
\frac{\partial h_k}{\partial h_{k-1}}.
\]

Với Vanilla RNN:

\[
\frac{\partial h_k}{\partial h_{k-1}}
=
\operatorname{diag}(1-h_k^2)W_{hh}.
\]

Vì vậy:

\[
\frac{\partial h_T}{\partial h_t}
=
J_TJ_{T-1}\cdots J_{t+1},
\]

trong đó \(J_k=\operatorname{diag}(1-h_k^2)W_{hh}\).

Gradient phải nhân qua nhiều ma trận và đạo hàm activation. Độ lớn của tích này quyết định tín hiệu học từ quá khứ được giữ lại hay khuếch đại.

### 7.2. Vanishing gradient

Nếu norm của các Jacobian thường nhỏ hơn 1 theo những hướng liên quan, tích nhiều Jacobian có thể tiến gần 0:

\[
\left\|J_TJ_{T-1}\cdots J_{t+1}\right\|\rightarrow0.
\]

Khi đó, gradient đến các bước xa trong quá khứ rất nhỏ. Mô hình khó học quan hệ phụ thuộc dài hạn vì tín hiệu từ loss gần như không còn tác động đến những trạng thái cũ.

Tanh có đạo hàm:

\[
\tanh'(a)=1-\tanh^2(a)\in(0,1].
\]

Khi activation bão hòa gần -1 hoặc 1, đạo hàm gần 0, khiến gradient càng dễ suy giảm. Điều này không có nghĩa mọi RNN đều luôn biến mất gradient; nó phụ thuộc trọng số, trạng thái và dữ liệu, nhưng là vấn đề phổ biến ở mạng hồi quy cơ bản khi chuỗi dài.

### 7.3. Exploding gradient

Nếu norm của Jacobian lớn hơn 1 trên nhiều hướng/thời điểm, tích có thể tăng rất nhanh:

\[
\left\|J_TJ_{T-1}\cdots J_{t+1}\right\|\gg1.
\]

Gradient lớn bất thường có thể làm cập nhật tham số quá mạnh, khiến loss dao động hoặc thành NaN/Inf.

Dấu hiệu thường gặp: gradient norm tăng đột ngột, loss nhảy vọt hoặc không hữu hạn, trọng số thay đổi rất lớn giữa hai bước, huấn luyện mất ổn định sau một số batch/sequence cụ thể.

### 7.4. Các cách giảm rủi ro

| Biện pháp | Tác dụng | Giới hạn |
|---|---|---|
| Gradient clipping | Giới hạn norm gradient để giảm cập nhật quá lớn | Không khôi phục gradient đã biến mất |
| Khởi tạo recurrent weight hợp lý | Có thể kiểm soát độ lớn ban đầu của phép biến đổi | Không bảo đảm ổn định trên mọi chuỗi |
| Orthogonal initialization | Bắt đầu với ma trận có tính chất bảo toàn norm tốt hơn ở mức tuyến tính | Activation tanh và trạng thái vẫn ảnh hưởng gradient |
| Learning rate nhỏ hơn | Giảm độ mạnh của bước cập nhật | Không giải quyết nguyên nhân vanishing |
| Chuỗi/chunk ngắn hơn | Giảm số lần nhân Jacobian trong một lần BPTT | Có thể mất phụ thuộc dài hạn |
| LSTM/GRU | Dùng cổng và đường truyền trạng thái để hỗ trợ ghi nhớ dài hơn | Kiến trúc phức tạp hơn, tốn tham số hơn |
| Residual/normalization phù hợp | Có thể hỗ trợ tối ưu trong một số thiết kế | Không phải giải pháp tự động cho mọi RNN |

Gradient clipping theo norm toàn cục thường được viết:

\[
g\leftarrow
g\cdot\min\left(1,\frac{\tau}{\|g\|_2}\right),
\]

trong đó \(\tau\) là ngưỡng clipping. Nếu norm nhỏ hơn \(\tau\), gradient được giữ nguyên; nếu lớn hơn, gradient được co lại để norm bằng \(\tau\).

## 8. Full BPTT và truncated BPTT

### 8.1. Full BPTT

Full BPTT giữ đồ thị tính toán xuyên suốt toàn bộ chuỗi. Loss ở cuối chuỗi có thể truyền gradient qua mọi bước trước đó.

Ưu điểm: tính gradient chính xác cho loss của chuỗi theo đồ thị đã xây dựng và có thể học phụ thuộc giữa các bước cách xa nhau nếu gradient được duy trì.

Hạn chế: bộ nhớ activation tăng theo chiều dài chuỗi; thời gian backward tăng theo số bước; vanishing/exploding gradient vẫn có thể xảy ra.

### 8.2. Truncated BPTT

Truncated BPTT chia chuỗi dài thành các chunk có độ dài \(K\). Trạng thái ẩn được truyền từ chunk trước sang chunk sau, nhưng đồ thị gradient được cắt tại ranh giới chunk bằng thao tác detach.

~~~text
Chuỗi dài:
x1 x2 x3 x4 | x5 x6 x7 x8 | x9 x10 x11 x12
            K=4          K=4

Forward hidden state:
h4 ─────────► h8 ─────────► h12

Backward graph:
chunk 1       chunk 2       chunk 3
   ▲             ▲             ▲
gradient không truyền qua ranh giới detach
~~~

Điều quan trọng là trạng thái số vẫn được mang sang chunk tiếp theo, nhưng lịch sử tính toán tạo ra trạng thái đó không còn nằm trong đồ thị autograd. Vì vậy, gradient không đi ngược qua ranh giới chunk.

Truncated BPTT giảm bộ nhớ và chi phí backward, nhưng tạo một **xấp xỉ gradient**: mô hình không nhận tín hiệu học trực tiếp từ loss ở chunk hiện tại về các bước nằm ngoài cửa sổ \(K\) trước đó.

### 8.3. Chọn độ dài chunk

Chunk quá ngắn tiết kiệm bộ nhớ nhưng giới hạn khoảng thời gian mà gradient có thể truyền. Chunk quá dài tốn bộ nhớ và thời gian, tăng nguy cơ gradient vanishing/exploding và giảm lợi ích của việc cắt đồ thị.

Nên chọn \(K\) theo độ dài phụ thuộc dự kiến, ngân sách bộ nhớ và kết quả thực nghiệm. Không có một chunk size tối ưu cho mọi loại chuỗi.

## 9. Cài đặt Vanilla RNN bằng PyTorch

### 9.1. Dùng nn.RNN

PyTorch cung cấp nn.RNN cho RNN cơ bản. Ví dụ:

~~~python
import torch
import torch.nn as nn

rnn = nn.RNN(
    input_size=16,
    hidden_size=32,
    num_layers=1,
    nonlinearity="tanh",
    batch_first=True,
)

x = torch.randn(8, 20, 16)  # (batch, time, features)
output, h_n = rnn(x)

print("output:", output.shape)  # (8, 20, 32)
print("h_n:", h_n.shape)        # (1, 8, 32)
~~~

Ý nghĩa:

- output: trạng thái ẩn ở mọi bước, shape \((B,T,H)\) khi batch_first=True.
- h_n: trạng thái cuối của mỗi layer và mỗi direction, shape \((L\cdot D,B,H)\).
- Với RNN một layer, một chiều, h_n[-1] là trạng thái cuối của chuỗi.

Nếu dùng nhiều layer hoặc bidirectional RNN, cần hiểu thứ tự các chiều trong h_n trước khi chọn trạng thái đưa vào classifier.

### 9.2. Xây mô hình phân loại chuỗi

Ví dụ sau dùng trạng thái cuối của RNN cho bài toán many-to-one, giả sử mọi chuỗi trong batch có cùng độ dài:

~~~python
import torch
import torch.nn as nn


class SequenceClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.rnn = nn.RNN(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=1,
            nonlinearity="tanh",
            batch_first=True,
        )
        self.classifier = nn.Linear(hidden_size, num_classes)

    def forward(self, x):
        output, h_n = self.rnn(x)
        final_hidden = h_n[-1]
        logits = self.classifier(final_hidden)
        return logits


model = SequenceClassifier(
    input_size=16,
    hidden_size=64,
    num_classes=3,
)

x = torch.randn(8, 30, 16)
logits = model(x)
print(logits.shape)  # (8, 3)
~~~

Với chuỗi có độ dài khác nhau, không nên dùng trạng thái cuối sau padding làm biểu diễn chuỗi. Hãy dùng packed sequence hoặc lấy đúng trạng thái tại bước hợp lệ cuối cùng.

### 9.3. Xử lý chuỗi có độ dài khác nhau bằng packing

pack_padded_sequence cho phép RNN bỏ qua phần padding khi tính trạng thái. Độ dài phải là số bước hợp lệ của từng chuỗi:

~~~python
import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence


class VariableLengthClassifier(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.rnn = nn.RNN(
            input_size,
            hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x, lengths):
        packed = pack_padded_sequence(
            x,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, h_n = self.rnn(packed)
        return self.head(h_n[-1])


x = torch.randn(4, 12, 10)
lengths = torch.tensor([12, 9, 7, 5])
model = VariableLengthClassifier(10, 32, 4)
logits = model(x, lengths)
print(logits.shape)  # (4, 4)
~~~

Ví dụ giả định các phần tử sau độ dài hợp lệ đã được padding. enforce_sorted=False cho phép batch không cần sắp xếp trước theo chiều dài; PyTorch sẽ quản lý việc sắp xếp nội bộ cho packed sequence.

### 9.4. RNN cho dự đoán tại mỗi bước

Với many-to-many, dùng output ở tất cả thời điểm rồi chiếu thành logits:

~~~python
import torch
import torch.nn as nn


class SequenceTagger(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super().__init__()
        self.rnn = nn.RNN(
            input_size,
            hidden_size,
            batch_first=True,
        )
        self.head = nn.Linear(hidden_size, num_classes)

    def forward(self, x):
        states, _ = self.rnn(x)
        return self.head(states)  # (B, T, num_classes)


model = SequenceTagger(20, 48, 6)
x = torch.randn(5, 15, 20)
logits = model(x)
print(logits.shape)  # (5, 15, 6)
~~~

Đối với gán nhãn theo bước, logits ở vị trí \(t\) được so với nhãn tương ứng \(y_t\). Nếu target là token kế tiếp, phải căn chỉnh input/target theo đúng quy tắc dịch chuỗi.

## 10. Huấn luyện và BPTT tự động bằng autograd

### 10.1. Vòng lặp huấn luyện cơ bản

Trong PyTorch, loss.backward() tự động thực hiện BPTT qua đồ thị RNN đã unroll. Người dùng không cần tự viết công thức gradient cho từng thời điểm, nhưng cần giữ đồ thị đến lúc backward.

~~~python
import torch
import torch.nn as nn

model = SequenceClassifier(
    input_size=16,
    hidden_size=64,
    num_classes=3,
)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
criterion = nn.CrossEntropyLoss()

x = torch.randn(8, 30, 16)
target = torch.randint(0, 3, (8,))

model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(x)
loss = criterion(logits, target)

loss.backward()              # BPTT qua toàn bộ 30 bước
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()

print("loss:", loss.item())
~~~

Thứ tự quan trọng:

1. zero_grad() xóa gradient từ batch trước.
2. Forward xây đồ thị theo thời gian.
3. Tính loss.
4. backward() truyền gradient qua chuỗi.
5. Clipping nếu cần.
6. optimizer.step() cập nhật tham số.

Nếu gọi optimizer.step() trước backward(), tham số sẽ chưa nhận gradient của batch hiện tại.

### 10.2. Tự viết vòng lặp bằng nn.RNNCell

nn.RNNCell thực hiện một bước hồi quy. Ta có thể tự lặp theo thời gian để nhìn rõ trạng thái được truyền như thế nào:

~~~python
import torch
import torch.nn as nn


class ManualVanillaRNN(nn.Module):
    def __init__(self, input_size, hidden_size):
        super().__init__()
        self.cell = nn.RNNCell(
            input_size=input_size,
            hidden_size=hidden_size,
            nonlinearity="tanh",
        )

    def forward(self, x, h0=None):
        # x: (B, T, D)
        batch, steps, _ = x.shape

        if h0 is None:
            h = x.new_zeros(batch, self.cell.hidden_size)
        else:
            h = h0

        states = []
        for t in range(steps):
            h = self.cell(x[:, t, :], h)
            states.append(h)

        return torch.stack(states, dim=1), h


model = ManualVanillaRNN(input_size=10, hidden_size=32)
x = torch.randn(4, 12, 10)
states, final_state = model(x)

print(states.shape)       # (4, 12, 32)
print(final_state.shape)  # (4, 32)
~~~

Trong đoạn mã này, autograd lưu các phép tính của từng bước và nối chúng thành một đồ thị. Gọi loss.backward() sau khi tính loss từ states hoặc final_state sẽ thực hiện BPTT.

### 10.3. Khởi tạo trọng số hồi quy

Có thể dùng orthogonal initialization cho ma trận hồi quy để kiểm soát tính chất tuyến tính ban đầu:

~~~python
import torch.nn as nn

rnn = nn.RNN(input_size=16, hidden_size=64, batch_first=True)

for name, parameter in rnn.named_parameters():
    if "weight_hh" in name:
        nn.init.orthogonal_(parameter)
    elif "weight_ih" in name:
        nn.init.xavier_uniform_(parameter)
    elif "bias" in name:
        nn.init.zeros_(parameter)
~~~

Đây là một lựa chọn khởi tạo, không phải bảo đảm rằng gradient sẽ luôn ổn định. Activation, dữ liệu, độ dài chuỗi, learning rate và các thành phần khác vẫn ảnh hưởng quá trình huấn luyện.

## 11. Truncated BPTT trong thực tế

### 11.1. Vì sao cần cắt đồ thị?

Với chuỗi rất dài, giữ toàn bộ activation cho full BPTT có thể vượt ngân sách bộ nhớ. Truncated BPTT chỉ truyền gradient trong một cửa sổ gần đây, trong khi trạng thái ẩn vẫn được giữ để tiếp tục xử lý.

Trong PyTorch, thao tác quan trọng là:

~~~python
hidden = hidden.detach()
~~~

detach() tạo tensor mới dùng chung giá trị nhưng tách khỏi đồ thị autograd trước đó. Nó không xóa giá trị hidden state và không tự đặt hidden state về 0.

### 11.2. Ví dụ TBPTT với RNNCell

Đoạn mã sau minh họa một chuỗi dài được chia thành các chunk. Mỗi chunk có một lần backward và cập nhật tham số; hidden state được detach trước khi chuyển sang chunk kế tiếp.

~~~python
import torch
import torch.nn as nn


class StreamingRNN(nn.Module):
    def __init__(self, input_size, hidden_size, output_size):
        super().__init__()
        self.cell = nn.RNNCell(input_size, hidden_size)
        self.head = nn.Linear(hidden_size, output_size)

    def forward_chunk(self, x, hidden):
        outputs = []
        for t in range(x.shape[1]):
            hidden = self.cell(x[:, t, :], hidden)
            outputs.append(self.head(hidden))
        return torch.stack(outputs, dim=1), hidden


model = StreamingRNN(input_size=8, hidden_size=32, output_size=1)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
criterion = nn.MSELoss()

sequence = torch.randn(4, 100, 8)
targets = torch.randn(4, 100, 1)

chunk_size = 20
hidden = sequence.new_zeros(4, 32)

for start in range(0, sequence.shape[1], chunk_size):
    end = min(start + chunk_size, sequence.shape[1])
    x_chunk = sequence[:, start:end, :]
    y_chunk = targets[:, start:end, :]

    optimizer.zero_grad(set_to_none=True)

    predictions, hidden = model.forward_chunk(x_chunk, hidden)
    loss = criterion(predictions, y_chunk)

    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
    optimizer.step()

    # Giữ giá trị hidden để dùng tiếp, nhưng cắt lịch sử gradient.
    hidden = hidden.detach()

    print("chunk", start, end, "loss", loss.item())
~~~

Đây là ví dụ TBPTT tối giản. Nó cập nhật tham số sau mỗi chunk trong khi truyền hidden state đã tính bằng tham số ở chunk trước. Cách này phổ biến trong huấn luyện streaming, nhưng cần lưu ý hidden state được tạo bởi phiên bản tham số trước lần cập nhật gần nhất.

Một biến thể khác tích lũy loss qua nhiều chunk rồi backward một lần trước khi cập nhật, nhưng khi đó cần giữ đồ thị qua các chunk được tích lũy và chỉ detach tại ranh giới đã chọn.

### 11.3. Những điều cần lưu ý khi dùng TBPTT

- Không reset hidden state ở mọi chunk nếu các chunk thuộc cùng một chuỗi liên tục.
- Reset hidden state khi bắt đầu một chuỗi độc lập hoặc một stream mới.
- Detach tại ranh giới chunk để giới hạn lịch sử gradient.
- Không detach trước khi tính loss của chunk hiện tại.
- Đảm bảo thứ tự dữ liệu không bị xáo trộn giữa các chunk của cùng stream.
- Nếu batch chứa nhiều stream, phải quản lý việc thay stream ở từng vị trí batch.
- Chọn chunk size theo phụ thuộc thời gian và ngân sách bộ nhớ.

## 12. Padding, masking và căn chỉnh nhãn

### 12.1. Padding không phải dữ liệu thật

Khi batch các chuỗi có độ dài khác nhau, thường cần padding để tạo tensor hình chữ nhật. Nếu không mask, loss có thể tính cả các vị trí padding, làm mô hình học từ những bước không tồn tại.

Với many-to-many, có thể dùng mask theo độ dài:

~~~python
import torch
import torch.nn.functional as F

# logits: (B, T, C), targets: (B, T), lengths: (B,)
batch, steps, classes = logits.shape
positions = torch.arange(steps, device=logits.device).unsqueeze(0)
valid_mask = positions < lengths.to(logits.device).unsqueeze(1)

per_step_loss = F.cross_entropy(
    logits.reshape(batch * steps, classes),
    targets.reshape(batch * steps),
    reduction="none",
).reshape(batch, steps)

valid_count = valid_mask.sum()
if valid_count.item() == 0:
    raise ValueError("Batch không có timestep hợp lệ")

loss = (per_step_loss * valid_mask).sum() / valid_count
~~~

Với phân loại token, có thể dùng ignore_index nếu nhãn padding có một giá trị sentinel riêng. Dù dùng cách nào, phải bảo đảm target padding không bị coi là một lớp hợp lệ.

### 12.2. Căn chỉnh chuỗi đầu vào và target

Trong next-step prediction, đầu vào và target thường dịch nhau một bước:

\[
X=(x_1,x_2,\ldots,x_{T-1}),
\]

\[
Y=(x_2,x_3,\ldots,x_T).
\]

Nếu không dịch đúng, mô hình có thể bị yêu cầu dự đoán lại chính token đang nhìn thấy hoặc target bị lệch thời điểm. Với chuỗi thời gian, phải bảo đảm đặc trưng đầu vào tại \(t\) chỉ sử dụng thông tin có sẵn đến \(t\), tránh rò rỉ từ tương lai.

### 12.3. Hidden state qua các batch

Có hai chế độ phổ biến:

- **Chuỗi độc lập:** mỗi sample là một chuỗi riêng; thường khởi tạo hidden state mới cho mỗi batch.
- **Stream liên tục:** các chunk kế tiếp thuộc cùng một luồng; truyền hidden state từ chunk trước sang chunk sau và detach tại ranh giới BPTT.

Không nên truyền hidden state giữa các batch đã shuffle nếu chúng không phải phần tiếp theo của cùng chuỗi. Làm vậy sẽ trộn thông tin từ các sample không liên quan.

## 13. Đánh giá Vanilla RNN trong các miền dữ liệu

| Miền | Cách biểu diễn bước thời gian | Ví dụ tác vụ | Điểm cần kiểm tra |
|---|---|---|---|
| Văn bản | Token embedding | Phân loại câu, gán nhãn token, dự đoán token kế tiếp | Tokenizer, padding, shift target, thứ tự token |
| Âm thanh | Feature frame hoặc đoạn waveform | Phân loại đoạn, dự đoán tín hiệu, nhận dạng theo frame | Sample rate, frame hop, độ dài, căn chỉnh transcript |
| Chuỗi thời gian | Vector biến đo ở mỗi thời điểm | Forecasting, phát hiện bất thường | Timestamp, missing values, split theo thời gian, horizon |
| Video | Feature từng frame | Phân loại hành động, gán nhãn frame | Frame rate, sampling, clip length |
| Đồ thị động | Feature node/graph hoặc sự kiện theo thời gian | Dự đoán trạng thái động, phân loại chuỗi sự kiện | Node identity, thứ tự sự kiện, thay đổi topology |

Vanilla RNN phù hợp với chuỗi ngắn hoặc bài toán cần baseline tuần tự đơn giản. Khi phụ thuộc dài hạn quan trọng, mô hình có thể khó học do vanishing gradient. Khi đó có thể cân nhắc GRU, LSTM, temporal convolution hoặc Transformer tùy yêu cầu latency, dữ liệu và phần cứng.

## 14. Chẩn đoán lỗi khi huấn luyện RNN

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Loss không giảm | Learning rate, nhãn, target shift, input scale hoặc optimizer sai | Kiểm tra batch nhỏ, loss, output và tham số sau step |
| Loss NaN/Inf | Exploding gradient, input không hữu hạn, learning rate quá cao | In input/loss/gradient norm, thử clipping và giảm LR |
| Gradient các bước xa rất nhỏ | Vanishing gradient hoặc activation bão hòa | Theo dõi gradient theo thời điểm, độ dài chuỗi và hidden activation |
| Gradient tăng rất lớn | Exploding gradient | Đo global norm, clipping, kiểm tra khởi tạo và LR |
| Mô hình chỉ học chuỗi ngắn | Khó ghi nhớ phụ thuộc dài | So sánh theo khoảng cách phụ thuộc, thử GRU/LSTM hoặc TBPTT dài hơn |
| Kết quả phụ thuộc thứ tự batch | Hidden state bị truyền nhầm giữa chuỗi độc lập | Reset state đúng nơi, kiểm tra sampler |
| Metric sai với chuỗi ngắn | Lấy hidden state sau padding | Dùng packing hoặc lấy state ở độ dài hợp lệ |
| Loss quá tốt bất thường | Rò rỉ target hoặc căn chỉnh input/target sai | Kiểm tra shift, timestamp và split |
| TBPTT không học phụ thuộc dài | Chunk quá ngắn hoặc detach sai | Tăng chunk size và kiểm tra vị trí detach |
| Bộ nhớ tăng liên tục | Đồ thị được giữ qua các chunk/batch | Detach state, tránh lưu tensor còn graph trong history |

### 14.1. Theo dõi gradient norm

Có thể đo global norm sau backward:

~~~python
total_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
)
print("gradient norm before clipping:", float(total_norm))
~~~

Hàm trên trả về norm tổng trước khi clipping. Nếu norm thường xuyên rất lớn, cần điều tra nguyên nhân; không nên chỉ tăng ngưỡng clipping để che mất vấn đề.

Để quan sát vanishing gradient, có thể kiểm tra norm gradient của trạng thái hoặc activation ở các bước thời gian khác nhau bằng retain_grad() trên tensor trung gian trong một phép thử nhỏ. Không nên bật lưu gradient cho mọi bước trong toàn bộ quá trình production vì nó làm tăng bộ nhớ.

## 15. Những hiểu lầm thường gặp

**“RNN có một bộ trọng số cho mỗi bước thời gian.”** Không. Vanilla RNN chia sẻ cùng bộ trọng số qua mọi bước; BPTT cộng gradient từ các lần sử dụng đó.

**“Hidden state lưu toàn bộ lịch sử.”** Không. Nó là một vector có kích thước hữu hạn, học cách tóm tắt thông tin quá khứ.

**“BPTT là một optimizer.”** Không. BPTT tính gradient qua thời gian; optimizer như SGD hoặc Adam dùng gradient để cập nhật tham số.

**“Loss chỉ ở bước cuối thì các bước trước không có gradient.”** Sai. Gradient truyền từ trạng thái cuối ngược qua các kết nối hồi quy về các bước trước.

**“Gradient clipping giải quyết vanishing gradient.”** Không. Clipping chủ yếu giới hạn gradient quá lớn; nó không làm gradient nhỏ biến thành gradient đủ lớn.

**“Truncated BPTT vẫn có gradient chính xác cho toàn chuỗi.”** Không. Nó cắt lịch sử gradient tại ranh giới chunk nên chỉ xấp xỉ gradient full BPTT.

**“Detach là reset hidden state.”** Không. Detach giữ nguyên giá trị số nhưng tách đồ thị autograd. Reset thường đặt state về 0 hoặc giá trị khởi tạo mới.

**“Có thể shuffle mọi batch và truyền hidden state liên tục.”** Chỉ đúng khi batch được tổ chức thành các stream liên tục tương ứng. Với các chuỗi độc lập, cần reset state.

**“Padding có thể đưa vào loss như token thật.”** Không, trừ khi padding được định nghĩa là một nhãn hợp lệ của tác vụ. Thông thường phải mask hoặc dùng ignore index.

**“RNN luôn tốt hơn cho dữ liệu tuần tự.”** Không. CNN 1D, TCN, attention và Transformer cũng là lựa chọn; cần so sánh theo độ dài chuỗi, dữ liệu, chi phí và yêu cầu triển khai.

## 16. Bài tập thực hành

### Bài 1. Tính số tham số Vanilla RNN

Một Vanilla RNN có input size \(D=12\), hidden size \(H=20\), output size \(K=4\). Mô hình có bias ở hidden layer và output layer.

1. Tính số phần tử của \(W_{xh}\), \(W_{hh}\), \(b_h\), \(W_{hy}\), \(b_y\).
2. Tính tổng số tham số.
3. Nếu tăng chuỗi từ 10 lên 100 bước, số tham số thay đổi không?

### Bài 2. Hiểu gradient qua thời gian

Một RNN chỉ tính loss tại bước cuối \(T\). Giải thích vì sao trọng số \(W_{xh}\) vẫn nhận gradient từ các đầu vào \(x_1,\ldots,x_T\), dù không có loss trực tiếp ở các bước đầu.

### Bài 3. Phân tích truncated BPTT

Một chuỗi dài 200 bước được huấn luyện bằng full BPTT. Người học muốn giảm bộ nhớ bằng cách chia chunk 25 bước.

1. Có bao nhiêu chunk nếu độ dài chia hết?
2. Nếu detach hidden state ở cuối mỗi chunk, gradient có truyền từ loss của chunk thứ 8 về đầu vào chunk thứ 1 không?
3. Hidden state số học có được truyền qua chunk không?

### Bài 4. Vanishing hay exploding?

Trong quá trình huấn luyện, gradient norm lần lượt tăng từ 0.2 lên 0.7, 4.5, 38 rồi loss trở thành NaN. Hiện tượng nào có khả năng xảy ra? Đề xuất ba biện pháp và giải thích biện pháp nào không giải quyết vanishing gradient.

### Bài 5. Padding trong many-to-many

Một batch có ba chuỗi độ dài 8, 5 và 3, được padding về độ dài 8. Hãy mô tả mask hợp lệ và giải thích vì sao chia tổng loss cho tổng số vị trí hợp lệ khác với chia cho toàn bộ \(3\times8\) vị trí.

### Bài 6. Chọn full BPTT hay truncated BPTT

Bạn cần huấn luyện RNN trên luồng cảm biến dài liên tục, bộ nhớ GPU hạn chế và phụ thuộc quan trọng thường nằm trong khoảng 40 bước gần nhất. Đề xuất cách chọn chunk size, quản lý hidden state và đánh giá chất lượng.

### Gợi ý tự đối chiếu

**Bài 1.**

- \(W_{xh}\): \(20\times12=240\).
- \(W_{hh}\): \(20\times20=400\).
- \(b_h\): 20.
- \(W_{hy}\): \(4\times20=80\).
- \(b_y\): 4.

Tổng: \(240+400+20+80+4=744\) tham số. Tăng độ dài chuỗi không làm số tham số thay đổi vì trọng số được chia sẻ theo thời gian.

**Bài 2.**

Loss ở bước cuối phụ thuộc \(h_T\). Trạng thái \(h_T\) phụ thuộc \(h_{T-1}\), và cứ tiếp tục như vậy đến \(h_1\), trong khi mỗi \(h_t\) phụ thuộc \(x_t\). Chain rule truyền gradient từ cuối về tất cả trạng thái trước, nên mỗi lần sử dụng \(W_{xh}\) đều đóng góp vào gradient tổng.

**Bài 3.**

- Có \(200/25=8\) chunk.
- Không. Khi detach ở mỗi ranh giới, gradient từ chunk 8 không đi qua các ranh giới trước để về chunk 1.
- Có. Giá trị hidden state cuối chunk trước vẫn được dùng làm hidden state đầu chunk sau; chỉ lịch sử đồ thị bị cắt.

**Bài 4.**

Đây là dấu hiệu exploding gradient. Có thể giảm learning rate, dùng gradient clipping và kiểm tra khởi tạo recurrent weight/input scale. Clipping hạn chế gradient quá lớn; nó không giải quyết vanishing gradient vì không khuếch đại gradient nhỏ.

**Bài 5.**

Mask theo thứ tự thời gian:

- Chuỗi 1: [1,1,1,1,1,1,1,1]
- Chuỗi 2: [1,1,1,1,1,0,0,0]
- Chuỗi 3: [1,1,1,0,0,0,0,0]

Tổng vị trí hợp lệ là \(8+5+3=16\). Chia cho 16 cho trung bình trên các timestep thật. Chia cho 24 khiến padding được tính như các vị trí có loss, làm thay đổi trọng số tương đối của batch và thường làm loss bị giảm giả tạo.

**Bài 6.**

Thử chunk size lớn hơn hoặc xấp xỉ khoảng phụ thuộc 40 bước, chẳng hạn 40 hoặc 50, rồi đo memory/throughput và validation metric. Truyền hidden state giữa các chunk liên tiếp của cùng stream, detach tại ranh giới chunk, reset khi stream mới. Đánh giá nhiều seed/đoạn thời gian, so sánh với chunk ngắn và dài hơn, kiểm tra khả năng dự báo ở các horizon và theo dõi gradient norm.

## 17. Checklist khi huấn luyện Vanilla RNN

- **Xác định trục thời gian:** input có thứ tự và đơn vị thời gian nhất quán.
- **Kiểm tra shape:** phân biệt batch-first và time-first.
- **Chọn tác vụ:** many-to-one, many-to-many hay autoregressive.
- **Chia sẻ tham số đúng:** dùng cùng RNN cell/weight ở mọi bước.
- **Căn chỉnh target:** kiểm tra nhãn ở cùng bước hay bước kế tiếp.
- **Khởi tạo hidden state:** reset cho chuỗi độc lập, truyền cho stream liên tục.
- **Xử lý độ dài:** dùng packing hoặc mask cho padding.
- **Chọn BPTT:** full BPTT cho chuỗi vừa; truncated BPTT cho stream dài khi chấp nhận gradient xấp xỉ.
- **Theo dõi gradient:** kiểm tra norm, NaN/Inf và clipping.
- **Kiểm tra phụ thuộc dài:** đánh giá riêng theo khoảng cách thời gian.
- **Đánh giá đúng giao thức:** không shuffle sai thứ tự stream, không rò rỉ tương lai.
- **So sánh kiến trúc:** cân nhắc GRU/LSTM, TCN hoặc Transformer khi Vanilla RNN không đáp ứng.

**Ghi nhớ:** Vanilla RNN duy trì trạng thái ẩn bằng cách kết hợp đầu vào hiện tại với trạng thái trước đó và dùng chung tham số qua mọi bước thời gian. BPTT mở cuộn chuỗi tính toán rồi cộng gradient từ tất cả lần sử dụng tham số. Tích Jacobian qua nhiều bước có thể làm gradient biến mất hoặc bùng nổ; gradient clipping giúp kiểm soát trường hợp bùng nổ, còn truncated BPTT đánh đổi độ chính xác gradient dài hạn để giảm bộ nhớ. Khi triển khai, hãy quản lý hidden state, padding, target alignment và ranh giới detach một cách nhất quán.

