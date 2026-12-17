# Đọc sơ đồ kiến trúc, công thức và kết quả trong bài báo học sâu

> **Phạm vi:** Chương **Tổng quan học sâu** của học phần **AI_DEEP_LEARNING**. Học phần tập trung vào việc **thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Bài này cung cấp phương pháp đọc và kiểm chứng ba phần thường quyết định chất lượng bằng chứng trong một bài báo học sâu: **sơ đồ kiến trúc, biểu thức toán học và kết quả thí nghiệm**.

## 1. Mục tiêu và cách tiếp cận

Sau bài học, người học có thể:

1. Lần theo dòng dữ liệu trên một sơ đồ mạng nơ-ron, xác định đầu vào, đầu ra, các nhánh, lớp lặp, kết nối tắt và kích thước tensor.
2. Diễn giải ký hiệu trong công thức, đối chiếu từng phép toán với thành phần của sơ đồ và kiểm tra tính tương thích về chiều.
3. Phân biệt **hàm mất mát để huấn luyện**, **thước đo để đánh giá** và **mục tiêu nghiên cứu** của tác giả.
4. Đọc bảng so sánh, đường cong học, thí nghiệm loại bỏ thành phần (ablation) và báo cáo về chi phí tính toán; rút ra kết luận đúng với phạm vi bằng chứng.
5. Đặt câu hỏi về phân chia dữ liệu, khả năng tái lập, độ biến thiên kết quả và nguy cơ rò rỉ dữ liệu trước khi tin vào mức cải thiện được báo cáo.

Một bài báo thường nêu mệnh đề như “kiến trúc A học biểu diễn tốt hơn B”. Để đánh giá mệnh đề ấy, cần kết nối ba lớp thông tin:

| Lớp thông tin | Câu hỏi cốt lõi | Bằng chứng cần tìm |
| --- | --- | --- |
| **Kiến trúc** | Dữ liệu đi qua những phép biến đổi nào? | Hình vẽ, mô tả phương pháp, kích thước tensor, thành phần được lặp |
| **Toán học và huấn luyện** | Mạng tính gì, tối ưu cái gì và dùng thông tin nào? | Định nghĩa biến, công thức forward, loss, cơ chế cập nhật, mask |
| **Thực nghiệm** | Hiệu quả tốt hơn ở đâu, bao nhiêu và đổi lấy chi phí gì? | Dataset/split, baseline, metric, độ biến thiên, ablation, latency, phần hạn chế |

**Nguyên tắc:** Sơ đồ cho thấy *cấu trúc dự định*, công thức cho thấy *phép tính được định nghĩa*, kết quả cho thấy *điều quan sát được trong một thiết lập thí nghiệm*. Cả ba cần nhất quán; không phần nào tự mình chứng minh toàn bộ tuyên bố của bài báo.

## 2. Đọc sơ đồ kiến trúc như đọc một chương trình có kiểu dữ liệu

### 2.1. Lần theo luồng từ đầu vào tới đầu ra

Khi gặp hình kiến trúc, hãy đọc theo thứ tự:

1. **Xác định đơn vị dữ liệu**: ảnh RGB, chuỗi token, phổ âm thanh, đoạn chuỗi thời gian hay đồ thị có nút/cạnh. Tìm rõ tác giả dùng một mẫu hay một batch.
2. **Ghi kích thước** tại mỗi mốc: ví dụ ảnh \([B,C,H,W]\), chuỗi \([B,T,d]\), tập nút \([|V|,d]\). Kích thước trong hình có thể là số đặc trưng, độ phân giải, số token hoặc số lớp; không mặc định mọi con số đều là số chiều tensor.
3. **Theo từng mũi tên**: chuyển đổi tuyến tính, convolution, pooling, attention, chuẩn hóa, lấy mẫu, ghép nối hay phép cộng.
4. **Phân biệt thao tác**: dấu \(\oplus\) thường chỉ cộng theo phần tử, trong khi “concat” ghép theo một trục; hai thao tác có điều kiện kích thước khác nhau.
5. **Xác định khối lặp**: “×4” có thể là bốn lớp nối tiếp, không phải bốn nhánh song song và cũng không mặc nhiên dùng chung trọng số.
6. **Đọc chú giải và chú thích hình**: màu, nét đứt, mũi tên chỉ gradient, luồng dữ liệu chỉ dùng khi huấn luyện và nhánh suy luận có thể mang nghĩa riêng trong từng bài báo.
7. **Đối chiếu phần Methods**: hình có thể cố ý lược bỏ kích hoạt, dropout, chuẩn hóa, xử lý padding hoặc bước tiền xử lý.

Ba phép toán hay gây nhầm lẫn:

| Thao tác | Điều kiện điển hình | Hệ quả |
| --- | --- | --- |
| Cộng residual \(x+f(x)\) | Hai tensor phải có hình dạng tương thích hoặc phép chiếu để khớp chiều | Thường giữ nguyên chiều ở đầu ra |
| Ghép \( [x;z] \) theo trục đặc trưng | Các trục còn lại phải khớp | Chiều đặc trưng bằng tổng chiều hai nhánh |
| Nối các khối “×\(L\)” | Đầu ra khối trước phải là đầu vào hợp lệ của khối sau | Độ sâu tăng; tham số có thể riêng hoặc chia sẻ tùy mô tả |

Ví dụ với convolution 2D, nếu kernel vuông kích thước \(K\), stride \(S\), padding \(P\) hai phía, dilation bằng 1, thì:

\[
H_{\text{out}}=\left\lfloor\frac{H+2P-K}{S}\right\rfloor+1,\qquad
W_{\text{out}}=\left\lfloor\frac{W+2P-K}{S}\right\rfloor+1.
\]

Một convolution \(3\times3\), stride 2, padding 1 đưa ảnh cao/rộng 224 về 112; số kênh đầu ra được quyết định bởi số filter, không suy ra từ công thức chiều không gian.

### 2.2. Ví dụ xuyên suốt: Transformer nhỏ cho phân loại ảnh

Giả sử một **bài báo minh họa, hoàn toàn giả định**, xây dựng bộ phân loại ảnh nhị phân. Ảnh được đưa về \(224\times224\) pixel, chia thành patch \(16\times16\), rồi qua bốn khối Transformer. Các giá trị và kết quả trong bài học này chỉ để luyện đọc báo cáo; **không phải số liệu của một công trình đã công bố**.

~~~mermaid
flowchart TD
    A["Ảnh RGB: [B, 3, 224, 224]"] --> P["Chia patch 16 × 16: 196 patch"]
    P --> F["Làm phẳng: [B, 196, 768]"]
    F --> E["Chiếu tuyến tính 768 → 192"]
    E --> T["Thêm token CLS và vị trí: [B, 197, 192]"]
    T --> L["Transformer Encoder × 4"]
    L --> C["Lấy biểu diễn CLS: [B, 192]"]
    C --> H["Đầu phân loại 192 → 1"]
    H --> O["Sigmoid: xác suất lớp dương [B, 1]"]
~~~

Đọc từ trái qua phải và kiểm tra từng thay đổi:

| Công đoạn | Tính toán | Tensor đầu ra |
| --- | --- | --- |
| Ảnh đầu vào | \(B\) là batch size | \([B,3,224,224]\) |
| Patchify | \((224/16)^2=196\) patch, mỗi patch có \(3\times16\times16=768\) giá trị | \([B,196,768]\) |
| Patch embedding | Ánh xạ tuyến tính \(768\rightarrow192\) trên từng patch | \([B,196,192]\) |
| Token và vị trí | Thêm một token học được “CLS”, cộng embedding vị trí phù hợp | \([B,197,192]\) |
| Encoder ×4 | Bốn khối giữ chiều 192 và số token 197 | \([B,197,192]\) |
| Classification head | Chọn token CLS, chiếu \(192\rightarrow1\), sigmoid | \([B,1]\) |

Ở đây \(d_{\text{model}}=192\). Nếu có 3 attention head, mỗi head có \(d_k=d_v=192/3=64\). Mỗi head tạo ma trận attention \([B,197,197]\); ba head không làm đầu ra cuối cùng tăng thành 576 chiều, vì chúng được ghép thành 192 chiều rồi qua phép chiếu đầu ra.

~~~python
# Chỉ kiểm tra số chiều của sơ đồ, không huấn luyện mô hình.
B, C, H, W = 8, 3, 224, 224
patch, d_model, heads = 16, 192, 3
assert H % patch == 0 and W % patch == 0
assert d_model % heads == 0

n_patches = (H // patch) * (W // patch)
n_tokens = n_patches + 1  # một token CLS
patch_width = C * patch * patch
print(n_patches, patch_width, n_tokens)  # 196 768 197
print((B, n_tokens, d_model))             # (8, 197, 192)
print((B, heads, n_tokens, n_tokens))      # (8, 3, 197, 197)
~~~

**Điểm cần kiểm chứng trong bài báo thật:** kiến trúc có thực sự dùng CLS hay dùng global average pooling? Có thêm token phân biệt hay padding token không? Vị trí được cộng, nối hay được mã hóa tương đối? Encoder là pre-norm hay post-norm? Thông tin này ảnh hưởng trực tiếp tới phép tính và khả năng tái lập.

### 2.3. Cùng ký hiệu hình vẽ nhưng ý nghĩa thay đổi theo miền dữ liệu

| Miền | Dạng dữ liệu hay gặp | Cách đọc hình cần chú ý |
| --- | --- | --- |
| **Ảnh** | \([B,C,H,W]\) hoặc chuỗi patch \([B,N,d]\) | Độ phân giải, stride, receptive field, kích thước patch, augment |
| **Âm thanh** | Dạng sóng \([B,T]\), spectrogram \([B,F,T]\) | Sample rate, hop length, cửa sổ thời gian, căn chỉnh thời gian |
| **Văn bản** | Token IDs \([B,T]\), embeddings \([B,T,d]\) | Tokenizer, padding mask, causal mask, độ dài ngữ cảnh |
| **Chuỗi thời gian** | \([B,T,F]\) | Thứ tự thời gian, cửa sổ quan sát/dự đoán, cấm dùng thông tin tương lai |
| **Đồ thị** | Đặc trưng nút \([|V|,d]\), tập cạnh \(E\) | Lân cận của nút, hướng cạnh, số tầng truyền thông điệp, graph pooling |

Ví dụ, mũi tên “message passing” trong mạng nơ-ron đồ thị không giống phép nối tiếp lớp theo chiều thời gian. Một khối đồ thị có thể tính:

\[
h_v^{(\ell+1)}=\sigma\!\left(W_s h_v^{(\ell)}
 +\sum_{u\in\mathcal N(v)}\alpha_{vu}W_n h_u^{(\ell)}\right),
\]

trong đó \(\mathcal N(v)\) là các nút kề \(v\), còn \(\alpha_{vu}\) là hệ số tổng hợp có thể được tính hoặc học. Khi đọc sơ đồ, phải kiểm tra đồ thị có hướng hay vô hướng, cách xử lý self-loop và phép tổng hợp là tổng, trung bình hay attention.

## 3. Đọc công thức: từ ký hiệu đến phép tính

### 3.1. Bốn câu hỏi cho mỗi phương trình

Với mỗi biểu thức, hãy xác định:

- **Biến đại diện cho gì?** Phân biệt đầu vào \(x\), tham số học được \(\theta\), nhãn \(y\), đầu ra dự đoán \(\hat y\), trạng thái ẩn \(h\).
- **Chiều và miền giá trị là gì?** Ví dụ \(X\in\mathbb R^{B\times N\times d}\), \(y\in\{0,1\}\), xác suất \(p\in(0,1)\).
- **Phép toán theo trục nào?** Softmax theo các key, giảm trung bình theo batch, chuẩn hóa theo đặc trưng hay theo token?
- **Công thức áp dụng ở giai đoạn nào?** Forward khi suy luận, loss chỉ khi huấn luyện, hay bước cập nhật tham số?

Không đoán ý nghĩa ký hiệu chỉ bằng thói quen: cùng chữ \(T\) có thể là độ dài chuỗi hoặc ký hiệu chuyển vị \(X^\top\); \(L\) có thể là số tầng hoặc loss. Luôn lấy định nghĩa từ bài báo.

### 3.2. Giải mã scaled dot-product attention

Với một head và \(X\in\mathbb R^{B\times N\times d}\):

\[
Q=XW_Q,\quad K=XW_K,\quad V=XW_V,
\]

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V.
\]

Trong ví dụ ảnh phía trên: \(N=197\), \(d=192\), \(d_k=d_v=64\), nên \(Q,K,V\in\mathbb R^{B\times197\times64}\) cho mỗi head. Tích \(QK^\top\) có chiều \([B,197,197]\); softmax thực hiện theo **trục key** (hàng biểu thị query, mỗi hàng có trọng số cộng thành 1 nếu không bị mask toàn bộ); nhân với \(V\) cho kết quả \([B,197,64]\). Ghép ba head tạo \([B,197,192]\), sau đó chiếu về chiều \(d\).

Hệ số \(1/\sqrt{d_k}\) giúp kiểm soát độ lớn điểm tương đồng khi số chiều tăng. \(M\) là **mask cộng vào điểm attention** trước softmax; giá trị \(0\) cho vị trí được phép và \(-\infty\) theo nghĩa toán học (hoặc số âm đủ lớn trong hiện thực) cho vị trí không được phép. Với phân loại ảnh đầy đủ token và không padding, mô hình có thể không cần causal mask; với mô hình dự đoán token tiếp theo, mask phải chặn key thuộc tương lai.

Chi phí lưu ma trận attention thường tỷ lệ \(O(N^2)\) cho mỗi head. Nếu giảm kích thước patch từ 16 xuống 8 trên cùng ảnh, số patch tăng từ 196 lên 784: số phần tử của ma trận attention tăng **xấp xỉ 16 lần** (bỏ qua token phụ), dù số pixel đầu vào không đổi. Đây là lý do cần đọc kết quả đồng thời với bộ nhớ, thời gian và độ dài chuỗi.

### 3.3. Đọc công thức residual và thứ tự chuẩn hóa

Một khối Transformer kiểu **pre-LayerNorm** có thể được viết:

\[
u=x+\operatorname{MHA}(\operatorname{LN}(x)),\qquad
z=u+\operatorname{MLP}(\operatorname{LN}(u)).
\]

Ở đây \(\operatorname{MHA}\) là multi-head attention; \(\operatorname{MLP}\) là mạng truyền thẳng nhỏ theo token. Mô hình **post-LayerNorm** lại đặt chuẩn hóa sau phép cộng. Hai kiểu này có thể giống nhau trên hình vẽ rút gọn nhưng **không tương đương về phép tính**. Nếu tác giả chỉ ghi “Transformer block”, cần tìm mô tả đủ chi tiết để biết thứ tự.

Sơ đồ và công thức phải khớp chiều: để cộng \(x+\operatorname{MHA}(\cdot)\), hai vế phải có dạng tương thích. Nếu tác giả chuyển chiều giữa các tầng, thường cần phép chiếu residual hoặc thay đổi đường nối.

### 3.4. Phân biệt loss với metric

Trong bài toán nhị phân minh họa, đầu phân loại trả logit \(z_i\), biến đổi qua sigmoid thành \(p_i=\sigma(z_i)\). Một loss phổ biến là **binary cross-entropy**:

\[
\mathcal L_{\mathrm{BCE}}
=-\frac{1}{B}\sum_{i=1}^{B}
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Với nhãn dương \(y=1\), nếu \(p=0.8\) thì loss của mẫu là \(-\ln(0.8)\approx0.223\); nếu nhãn thật là \(0\), vẫn dự đoán \(p=0.8\), loss tăng lên \(-\ln(0.2)\approx1.609\). Khi lập trình thường tính BCE trực tiếp từ **logits** bằng hàm ổn định số, tránh tự lấy log của giá trị sát 0 hoặc 1.

Đối với bài toán nhiều lớp loại trừ nhau, công thức thường gặp là:

\[
\mathcal L_{\mathrm{CE}}
=-\frac{1}{B}\sum_{i=1}^{B}\sum_{c=1}^{C}
y_{ic}\log p_{ic},
\]

với \(p_{ic}\) lấy từ softmax theo lớp và \(y_{ic}\) là nhãn one-hot (hoặc phân phối nhãn). **Không dùng máy móc softmax CE cho bài toán đa nhãn độc lập**, nơi mỗi lớp thường có sigmoid/BCE riêng.

Loss là hàm dùng để tính gradient \(\nabla_\theta\mathcal L\) và cập nhật trọng số; accuracy, F1, AUROC hoặc MAE/RMSE thường là **metric đánh giá**. Bài báo có thể tối ưu một loss nhưng chọn mô hình theo metric khác. Muốn hiểu “phương pháp tối ưu”, cần xem thêm learning rate, lịch giảm, batch size, optimizer (ví dụ AdamW), weight decay, warm-up, early stopping và số bước cập nhật. Nếu loss có thêm \(\lambda R(\theta)\), hãy xác định rõ hạng mục ấy; weight decay tách riêng trong AdamW không được hiểu mặc định là đúng cùng một biểu thức L2 cộng vào loss.

## 4. Đọc kết quả: con số chỉ có nghĩa trong một giao thức đánh giá

### 4.1. Bóc tách thiết lập trước khi so sánh

Trước khi nhìn số in đậm trong bảng, ghi lại:

| Thành phần | Cần xác minh |
| --- | --- |
| Nhiệm vụ và tập dữ liệu | Phân loại, phát hiện, dự báo, sinh văn bản...; nguồn, quy mô, điều kiện lấy mẫu |
| Phân chia | Train/validation/test; phân chia theo đối tượng, thời gian hoặc nhóm phù hợp; có rò rỉ không |
| Tiền xử lý | Resize, chuẩn hóa, tokenizer, augmentation, khử nhiễu, xử lý dữ liệu thiếu |
| Baseline | Phiên bản, tham số, pretraining, điều kiện tuning và ngân sách huấn luyện có đủ công bằng không |
| Metric | Hướng tốt lên (tăng/giảm), cách lấy trung bình, đơn vị, ngưỡng quyết định, cách xử lý lớp hiếm |
| Độ biến thiên | Số seed/fold, mean và SD/CI, độ ổn định trên phân nhóm hoặc bộ dữ liệu ngoài |
| Chi phí | Số tham số, FLOPs/MACs, bộ nhớ, thời gian huấn luyện, độ trễ, phần cứng và batch size đo |

**Rò rỉ dữ liệu** có thể xảy ra khi các ảnh rất giống nhau của cùng bệnh nhân/sản phẩm xuất hiện cả train và test, khi chuẩn hóa được fit bằng toàn bộ dataset, hoặc khi chuỗi thời gian sử dụng đặc trưng được tính từ tương lai. Mức cải thiện lớn cũng không có giá trị nếu giao thức đánh giá thiếu tin cậy.

### 4.2. Ví dụ về bảng kết quả và ablation

Tiếp tục **thí nghiệm giả định**: 12.000 ảnh nhị phân, chia 8.000 train, 2.000 validation và 2.000 test; test giữ độc lập với lựa chọn siêu tham số. Các ảnh được tách theo đối tượng để hạn chế trùng lặp giữa tập. Cùng tập test, cùng cách xử lý ảnh và điều kiện đo tốc độ; lựa chọn mô hình/siêu tham số dựa vào validation. Mỗi cấu hình chạy 5 seed; accuracy và macro-F1 báo **mean ± độ lệch chuẩn (SD)**. Độ trễ minh họa tính bằng mili giây/ảnh ở batch 1 trên cùng GPU, sau warm-up.

| Cấu hình | Accuracy ↑ (%) | Macro-F1 ↑ (%) | Tham số | Độ trễ ↓ (ms/ảnh) |
| --- | ---: | ---: | ---: | ---: |
| CNN baseline | 82,4 ± 0,5 | 81,9 ± 0,6 | 1,50 M | 5,2 |
| Transformer đầy đủ | **85,1 ± 0,4** | **84,7 ± 0,4** | 1,97 M | 8,3 |
| Transformer không embedding vị trí | 83,9 ± 0,5 | 83,4 ± 0,5 | 1,93 M | 8,1 |
| Transformer không augmentation | 84,2 ± 0,4 | 83,9 ± 0,5 | 1,97 M | 8,3 |

Đọc bảng theo ba tầng:

1. **So với baseline:** accuracy tăng \(85,1-82,4=2,7\) **điểm phần trăm**, không phải “tăng 2,7% tương đối”. Nếu cần mức tăng tương đối thì \((85,1-82,4)/82,4\approx3,3\%\), nhưng phải ghi rõ mẫu số.
2. **Đánh đổi:** độ trễ tăng \(8,3-5,2=3,1\) ms/ảnh, tương đương khoảng \(59,6\%\) so với baseline, và số tham số tăng từ 1,50 M lên 1,97 M. Không thể chỉ dựa vào accuracy để kết luận kiến trúc tốt hơn trong mọi ứng dụng.
3. **Ablation:** bỏ embedding vị trí làm accuracy giảm \(1,2\) điểm phần trăm; bỏ augmentation làm giảm \(0,9\) điểm phần trăm. Điều đó hỗ trợ nhận định **hai thành phần hữu ích trong giao thức thử nghiệm này**. Không cộng hai độ giảm để đoán hiệu quả khi bỏ cả hai, vì thành phần có thể tương tác.

Trong ví dụ, Transformer có khoảng 1,97 triệu tham số là hợp lý với bốn khối \(d=192\), MLP mở rộng \(4d\), patch embedding, token/embedding vị trí và một đầu phân loại đơn giản. Tuy nhiên, **đếm tham số trong bài báo thật** vẫn phải dựa vào định nghĩa chi tiết: shared weights, bias, normalization, nhánh phụ và kích thước embedding có thể làm số liệu khác đi.

Một SD nhỏ giữa 5 seed **không tự động là khoảng tin cậy 95%**, càng không tự động chứng minh ý nghĩa thống kê. Để đánh giá độ chắc chắn, nên tìm số lần chạy, cách chọn seed, kiểm định hoặc CI phù hợp, cũng như đánh giá trên tập độc lập ngoài phân phối nếu tuyên bố hướng tới tính tổng quát.

### 4.3. Accuracy, F1 và confusion matrix

Với phân loại nhị phân:

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN},\quad
\mathrm{Precision}=\frac{TP}{TP+FP},\quad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
F_1=\frac{2\,\mathrm{Precision}\,\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}.
\]

Các tỉ số yêu cầu quy ước rõ khi mẫu số bằng 0. **Macro-F1** là trung bình F1 tính riêng cho từng lớp, nên hữu ích khi các lớp mất cân bằng. Trên 2.000 mẫu test, accuracy 85,1% tương ứng khoảng 1.702 dự đoán đúng nếu báo cáo làm tròn đến một chữ số thập phân; nhưng **chưa đủ để suy ra precision, recall hoặc macro-F1**. Cần biết confusion matrix hoặc dự đoán theo từng lớp.

Khi nhiệm vụ thay đổi, cách đọc metric cũng đổi: AUROC/AUPRC cho phát hiện với ngưỡng biến thiên; MAE/RMSE cho hồi quy và dự báo; mAP/IoU cho phát hiện, phân đoạn; WER cho nhận dạng tiếng nói; perplexity cho mô hình ngôn ngữ. Mỗi metric cần đọc **đơn vị, hướng tốt lên, phạm vi tổng hợp và giao thức tính**. Không so điểm số giữa hai bảng nếu dataset hoặc tiền xử lý khác nhau mà tác giả chưa thiết lập phép so sánh hợp lệ.

### 4.4. Đọc biểu đồ huấn luyện và biểu đồ hiệu năng

- **Train loss giảm, validation loss tăng:** dấu hiệu có thể của overfitting; cần xem dữ liệu, regularization và epoch chọn checkpoint.
- **Train và validation đều cao, ít cải thiện:** có thể thiếu khả năng biểu diễn, cấu hình tối ưu chưa phù hợp hoặc tiền xử lý chưa đúng; biểu đồ riêng lẻ chưa phân biệt được nguyên nhân.
- **Validation dao động:** kiểm tra độ lớn validation set, seed, learning rate, phép đo và thanh sai số.
- **Trục tung bị cắt:** mức chênh thị giác có thể lớn hơn mức chênh thật; đọc giá trị trên trục, số lần chạy và dải bất định.
- **Biểu đồ Pareto:** xác định kiến trúc nào cải thiện metric mà không tăng chi phí, và kiến trúc nào chỉ có ưu thế ở một ngân sách cụ thể.
- **Learning curve theo lượng dữ liệu:** kết luận ở tập nhỏ chưa chắc giữ nguyên khi quy mô huấn luyện tăng.

Nếu tác giả nói “học nhanh hơn”, phải xác định nhanh hơn theo **số bước**, **số epoch**, **thời gian GPU**, hay **số mẫu cần gán nhãn**; các đại lượng đó không tương đương.

## 5. Quy trình đọc một bài báo theo ba lượt

### Lượt 1 — Xác định mệnh đề chính (5–10 phút tùy độ dài)

Đọc abstract, mở đầu, hình kiến trúc chính, bảng kết quả trọng tâm và phần kết luận. Tóm tắt vào một câu có cấu trúc: **“Đối với nhiệm vụ/dữ liệu ..., tác giả thay đổi ... so với ..., với bằng chứng ... và đánh đổi ...”**. Gạch dưới nơi có ngôn ngữ bao quát như “mọi”, “tổng quát”, “state of the art”, vì các từ này đòi hỏi chứng cứ rộng hơn một benchmark.

### Lượt 2 — Tái dựng hệ thống (đọc Methods và phụ lục)

Vẽ lại pipeline từ dữ liệu thô đến metric. Gắn chiều cho từng tensor, đối chiếu công thức với các khối, ghi kiến trúc lặp và quy trình training/inference. Tạo bảng các yếu tố cần tái lập: seed, dữ liệu, split, optimizer, learning rate, batch size, số epoch/bước, tokenizer/feature extractor, mô hình khởi tạo, phần cứng. Các điểm chưa xác định cần ghi là **chưa được báo cáo**, tránh tự điền bằng giả định.

### Lượt 3 — Đánh giá bằng chứng (đọc Experiments và phụ lục)

Xem baseline có công bằng, cải thiện bao nhiêu **đơn vị tuyệt đối/tương đối**, độ ổn định ra sao, có ablation kiểm soát và kiểm tra độ nhạy hay không. Tách ba mức kết luận:

- **Quan sát:** “Trên tập X, metric Y tăng Z điểm theo giao thức S.”
- **Diễn giải có hỗ trợ:** “Ablation cho thấy thành phần P góp phần cải thiện trong S.”
- **Giả thuyết rộng hơn:** “P có thể giúp học biểu diễn tốt hơn trên miền khác”; cần thí nghiệm bổ sung mới xác nhận.

Nếu phần Discussion nêu hạn chế về độ dài chuỗi, điều kiện dữ liệu, mức tài nguyên hoặc chuyển miền, đưa chúng vào ghi chú kết luận, thay vì chỉ trích câu quảng bá trong abstract.

## 6. Bài thực hành đọc hiểu có lời giải tự đối chiếu

Dùng sơ đồ, công thức và bảng số liệu **giả định** ở các mục trên. Người học nên làm phần câu hỏi trước khi mở phần tự đối chiếu.

**Câu hỏi**

1. Nếu dùng patch \(8\times8\) trên ảnh \(224\times224\), vẫn thêm đúng một CLS token, sẽ có bao nhiêu token? Ma trận attention của mỗi head có kích thước nào khi batch size bằng 8?
2. Với \(d=192\), 3 head, tại sao đầu ra sau ghép các head vẫn là 192 chiều? Nếu mô tả sai thành 3 head, mỗi head 192 chiều rồi cộng residual trực tiếp với đầu vào, cần kiểm tra phép nào?
3. Đọc con số **85,1 ± 0,4** trong bảng: giá trị thứ hai là gì? Từ bảng có thể khẳng định Transformer tốt hơn mọi CNN không?
4. Hãy viết kết luận đúng mức về embedding vị trí dựa vào hai hàng Transformer đầy đủ và “không embedding vị trí”.
5. Muốn ứng dụng phân loại ảnh trên thiết bị giới hạn độ trễ 6 ms/ảnh theo cùng điều kiện đo, bảng hiện tại cho phép kết luận gì? Cần đo bổ sung gì?
6. Nếu dữ liệu chuyển thành chuỗi thời gian để dự báo giá trị ở bước \(t+1\), phải rà soát phần nào của sơ đồ và phương pháp chia dữ liệu để tránh sử dụng tương lai?

**Tự đối chiếu**

1. Số patch là \((224/8)^2=784\); tổng \(785\) token. Ma trận attention mỗi head có dạng \([8,785,785]\), gần 16 lần số phần tử so với \([8,197,197]\) khi dùng patch 16.
2. Mỗi head có \(d_v=64\); ghép 3 head thành \(3\times64=192\). Nếu mỗi head được khai báo 192 chiều, phép ghép cho 576 chiều và **phải có phép chiếu \(576\rightarrow192\)** trước khi cộng residual (hoặc tác giả đang dùng một quy ước khác cần kiểm chứng).
3. \(0,4\) là **độ lệch chuẩn tính bằng điểm phần trăm** qua 5 seed theo giả định bảng, không phải CI 95%. Không thể suy rộng sang mọi CNN, dataset và thiết bị.
4. Bỏ embedding vị trí làm accuracy giảm \(1,2\) điểm phần trăm trong so sánh có kiểm soát; điều này hỗ trợ vai trò của thông tin vị trí trên dữ liệu và giao thức đã xét, không chứng minh mọi Transformer đều cần đúng kiểu embedding đó.
5. Hai số minh họa cho thấy CNN baseline (5,2 ms) đạt ngưỡng, còn Transformer đầy đủ (8,3 ms) vượt ngưỡng dưới điều kiện đo đã cho. Cần đo thực tế trên **thiết bị đích**, phiên bản runtime và precision thực tế, cùng cả phân phối độ trễ (không chỉ giá trị trung bình) trước khi chọn triển khai.
6. Cần kiểm tra causal mask, việc tạo cửa sổ đầu vào/nhãn, độ trễ sẵn có của từng đặc trưng và chia train/validation/test theo thời gian. Không fit chuẩn hóa trên dữ liệu tương lai hoặc để các cửa sổ giao nhau làm lộ nhãn cần dự đoán.

## 7. Mẫu phiếu ghi chép sau khi đọc bài báo

Có thể dùng biểu mẫu ngắn sau cho một bài báo ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị:

| Mục | Ghi chú cần điền |
| --- | --- |
| Bài báo / năm / phiên bản | Nguồn công bố và phiên bản mô hình được kiểm tra |
| Câu hỏi nghiên cứu | Nhiệm vụ và giả thuyết tác giả muốn chứng minh |
| Dữ liệu / split / leakage | Nguồn, quy mô, cách chia, quan hệ giữa các mẫu |
| Pipeline & shape | Từ đầu vào đến đầu ra; các chiều tensor quan trọng |
| Thành phần mới | Khối mới hoặc thay đổi so với baseline |
| Công thức chính | Ký hiệu, phép tính, trục, mask, loss |
| Huấn luyện | Optimizer, learning rate, batch, steps, seed, pretraining |
| Metric & baseline | Định nghĩa metric, giao thức đo, mức so sánh công bằng |
| Kết quả & độ biến thiên | Mức tăng/giảm và đơn vị, số lần chạy, CI/SD |
| Ablation & đánh đổi | Thành phần đóng góp gì, latency/bộ nhớ/FLOPs |
| Giới hạn & câu hỏi mở | Phạm vi khẳng định, điều chưa tái lập/chưa kiểm chứng |

**Tiêu chuẩn hoàn thành:** người đọc có thể tự giải thích một đường đi trong hình bằng chuỗi tensor hợp lệ, chỉ ra từng đại lượng trong ít nhất một phương trình, tái tính được một mức chênh lệch trong bảng kết quả và viết ra một kết luận **không vượt quá thiết lập mà thí nghiệm đã kiểm tra**. Đó là nền tảng để đánh giá có cơ sở các kiến trúc và cách học biểu diễn trong học sâu.
