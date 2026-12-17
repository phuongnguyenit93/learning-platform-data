# Dự báo trực tiếp, đệ quy và nhiều đầu ra cho chân trời dài

> **Chương:** Chuỗi thời gian  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa bài toán dự báo nhiều bước từ cửa sổ lịch sử dài L đến chân trời dự báo H.
2. Phân biệt chiến lược dự báo đệ quy, trực tiếp theo từng chân trời và nhiều đầu ra.
3. Giải thích sai số tích lũy, exposure bias và khác biệt giữa phân phối đầu vào khi train với inference.
4. So sánh độ chệch, phương sai, chi phí huấn luyện và khả năng tận dụng dữ liệu của từng chiến lược.
5. Hiểu các biến thể Direct, MIMO, DirRec và Rectify, đồng thời tránh nhầm lẫn thuật ngữ giữa các tài liệu.
6. Thiết kế loss theo chân trời, dự báo xác suất và khoảng bất định cho dự báo dài hạn.
7. Cài đặt baseline Direct, Recursive và Multi-output bằng Python/PyTorch.
8. Đánh giá mô hình bằng rolling-origin evaluation, metric theo từng horizon và baseline mùa vụ.
9. Tránh leakage thời gian, kiểm soát biến ngoại sinh và diễn giải kết quả trong điều kiện non-stationarity.

## 1. Bài toán dự báo nhiều bước

Trong chuỗi thời gian, mô hình quan sát một đoạn lịch sử rồi dự đoán các giá trị tương lai. Gọi:

- L: số bước lịch sử được đưa vào mô hình (lookback window).
- H: số bước cần dự báo (forecast horizon).
- y_t: giá trị mục tiêu tại thời điểm t.
- X_t: thông tin đầu vào có sẵn đến thời điểm t.

Với chuỗi đơn biến, đầu vào có thể là:

\[
\mathbf{x}_t=[y_{t-L+1},\ldots,y_t]
\]

và mục tiêu dự báo là vector:

\[
\mathbf{y}_{t+1:t+H}
=[y_{t+1},y_{t+2},\ldots,y_{t+H}].
\]

Mô hình cần tạo ra:

\[
\hat{\mathbf y}_{t+1:t+H}
=[\hat y_{t+1},\hat y_{t+2},\ldots,\hat y_{t+H}].
\]

Với chuỗi đa biến, X_t có thể gồm nhiều biến lịch sử, lịch, trạng thái hệ thống và biến ngoại sinh. Khi đó mô hình dự báo một hoặc nhiều target channels trong H bước tới.

### 1.1. Forecast origin và horizon

**Forecast origin** là thời điểm t mà tại đó ta giả định hệ thống đưa ra dự báo. Horizon h là khoảng cách từ origin đến thời điểm cần dự báo:

\[
h=1,2,\ldots,H.
\]

Dự báo một bước có h=1. Dự báo xa hơn có h lớn. Chất lượng thường thay đổi theo horizon: sai số ở các bước xa có thể tăng do bất định tích lũy, biến động mới hoặc thay đổi chế độ của chuỗi.

Một dự báo nhiều bước phải được đánh giá trên toàn vector tương lai, không chỉ giá trị ngay sau origin. Nếu sản phẩm sử dụng dự báo 24 giờ tới, metric trung bình trên tất cả các bước có thể che giấu việc mô hình rất tốt ở giờ đầu nhưng kém ở giờ thứ 20–24.

### 1.2. Ví dụ thực tế

Giả sử hệ thống quản lý điện năng:
- Lịch sử tiêu thụ 7 ngày theo chu kỳ 15 phút.
- Dự báo 24 giờ tiếp theo.
- L=7×24×4=672 điểm.
- H=24×4=96 điểm.

Có ba hướng chính:

1. Dùng một mô hình dự báo bước kế tiếp rồi lặp 96 lần.
2. Dùng các mô hình riêng cho từng horizon, ví dụ mô hình dự báo 15 phút tới, 30 phút tới, ..., 24 giờ tới.
3. Dùng một mô hình nhận lịch sử và xuất trực tiếp vector 96 giá trị.

Các chiến lược khác nhau ở cách chia sẻ tham số, cách sử dụng dự đoán trung gian và cách học phụ thuộc giữa các horizon.

## 2. Ba chiến lược cơ bản

~~~mermaid
flowchart TD
    A["Lịch sử X_t"] --> B["Recursive: mô hình 1 bước"]
    B --> C["Dự báo bước 1"]
    C --> D["Đưa dự báo vào cửa sổ"]
    D --> B
    A --> E["Direct: mô hình riêng theo horizon"]
    E --> F["ŷ(t+1), ..., ŷ(t+H)"]
    A --> G["Multi-output: một mô hình"]
    G --> H["Vector H đầu ra"]
~~~

### 2.1. Recursive (đệ quy)

Huấn luyện mô hình dự báo một bước:

\[
\hat y_{t+1}=f_\theta(X_t).
\]

Khi cần dự báo nhiều bước, dùng dự báo trước đó làm đầu vào cho lần tiếp theo:

\[
\hat y_{t+h}
=f_\theta(\hat y_{t+h-L:t+h-1}).
\]

Ở bước đầu, cửa sổ chứa giá trị thực đã quan sát. Từ bước sau, một phần hoặc toàn bộ cửa sổ được tạo từ dự báo của chính mô hình.

### 2.2. Direct (trực tiếp theo từng horizon)

Huấn luyện một hàm riêng cho mỗi horizon:

\[
\hat y_{t+h}=f_{\theta_h}(X_t),
\qquad h=1,\ldots,H.
\]

Mỗi mô hình nhận cùng lịch sử quan sát và dự báo trực tiếp một bước tương lai đã định. Ví dụ mô hình thứ 24 dự báo giá trị sau 24 giờ mà không cần chạy qua 23 dự báo trung gian.

Một biến thể chia sẻ encoder nhưng có head riêng cho mỗi horizon. Cách này vẫn là direct theo nghĩa không cần dùng dự báo trước làm đầu vào cho horizon kế tiếp, nhưng có chia sẻ tham số giữa các horizon.

### 2.3. Multiple-output (nhiều đầu ra, MIMO)

Một mô hình nhận lịch sử và xuất toàn bộ vector tương lai:

\[
\hat{\mathbf y}_{t+1:t+H}
=F_\theta(X_t).
\]

Mô hình học từ loss trên nhiều bước. Các đầu ra có thể chia sẻ representation, và kiến trúc có thể dùng decoder, convolution hoặc attention để mô hình hóa cấu trúc giữa các horizon.

MIMO không nhất thiết là dự báo xác suất chung. Nếu mô hình chỉ xuất H giá trị điểm và tối ưu MSE, nó tạo vector dự báo điểm; muốn mô hình hóa phân phối chung và tương quan giữa các bước cần một head xác suất phù hợp.

### 2.4. Quy ước thuật ngữ

Tài liệu và bài báo có thể dùng từ direct cho cả dự báo riêng từng horizon lẫn dự báo vector nhiều bước. Trong bài này, để tránh nhập nhằng:

- **Direct riêng horizon:** một mô hình/head cho mỗi h.
- **MIMO/multi-output:** một lần forward xuất H giá trị.
- **Recursive:** lặp mô hình một bước bằng cách đưa dự báo trước vào đầu vào.

Khi đọc paper hoặc so sánh kết quả, cần xem công thức và cách gọi model thay vì chỉ dựa tên chiến lược.

## 3. Recursive forecasting chi tiết

### 3.1. Huấn luyện một bước

Từ chuỗi huấn luyện, tạo các cặp:

\[
(\mathbf x_t,y_{t+1}).
\]

Mô hình học:

\[
\mathcal L_{\mathrm{1step}}
=\frac1N\sum_t
\ell(f_\theta(\mathbf x_t),y_{t+1}).
\]

Trong huấn luyện thông thường, mỗi cửa sổ đầu vào chứa các giá trị thật trong lịch sử. Đây là teacher-forced one-step training.

### 3.2. Rollout nhiều bước

Tại inference:
1. Dự báo bước t+1 từ cửa sổ lịch sử.
2. Bỏ giá trị cũ nhất khỏi cửa sổ.
3. Nối dự báo mới vào cuối cửa sổ.
4. Dùng cửa sổ mới để dự báo bước tiếp theo.
5. Lặp đến H.

~~~mermaid
flowchart LR
    A["y(t-L+1) ... y(t)"] --> B["fθ"]
    B --> C["ŷ(t+1)"]
    A --> D["Shift window"]
    C --> D
    D --> E["y(t-L+2) ... ŷ(t+1)"]
    E --> F["fθ"]
    F --> G["ŷ(t+2)"]
    G --> H["Lặp đến H"]
~~~

### 3.3. Sai số tích lũy

Giả sử dự báo một bước có sai số:

\[
\hat y_{t+1}=y_{t+1}+\epsilon_1.
\]

Dự báo bước kế tiếp phụ thuộc vào đầu vào đã chứa sai số này:

\[
\hat y_{t+2}
=f_\theta(\ldots,y_{t+1}+\epsilon_1).
\]

Sai số ở bước đầu có thể tác động tới dự báo sau, rồi sai số mới lại đi vào cửa sổ. Không phải lúc nào sai số cũng tăng đơn điệu, nhưng rollout dài thường có rủi ro tích lũy và drift cao hơn.

Nếu hệ động lực ổn định, sai số có thể giảm hoặc bị chặn. Nếu hệ nhạy với điều kiện ban đầu, sai số nhỏ có thể khuếch đại. Do đó, không thể suy ra chất lượng H bước chỉ từ one-step validation loss.

### 3.4. Exposure bias

Khi train, mô hình nhận giá trị lịch sử thật. Khi inference nhiều bước, mô hình nhận các giá trị do chính nó dự báo. Hai phân phối đầu vào khác nhau:

- Train: cửa sổ phần lớn đến từ chuỗi thật.
- Rollout: cửa sổ dần chứa dự báo của mô hình.

Sự khác biệt này gọi là exposure bias hoặc train-inference distribution mismatch trong bối cảnh autoregressive rollout.

### 3.5. Ưu điểm và hạn chế

**Ưu điểm:**
- Chỉ cần một mô hình một bước.
- Có thể dùng toàn bộ cửa sổ một bước để huấn luyện.
- Tái sử dụng mô hình cho nhiều horizon khác nhau.
- Phù hợp khi hệ thống cần dự báo từng bước và cập nhật liên tục khi có quan sát mới.
- Dễ mở rộng sang mô hình autoregressive hoặc state-space.

**Hạn chế:**
- Sai số có thể tích lũy.
- Exposure bias giữa train và inference.
- H nhiều làm inference tuần tự, khó song song hóa hoàn toàn.
- Một mô hình tối ưu cho bước đầu có thể không tối ưu cho bước xa.
- Dự báo dài có thể drift khỏi miền dữ liệu huấn luyện.

## 4. Direct forecasting chi tiết

### 4.1. Mô hình riêng cho mỗi horizon

Với mỗi h, tạo target y(t+h) từ cùng lịch sử X_t:

\[
\mathcal D_h=
\{(X_t,y_{t+h})\}.
\]

Huấn luyện:

\[
\mathcal L_h=
\frac1{N_h}\sum_t
\ell(f_{\theta_h}(X_t),y_{t+h}).
\]

Có thể dùng H mô hình riêng hoặc một encoder dùng chung với H prediction heads.

### 4.2. Vì sao direct tránh lỗi rollout?

Mô hình dự báo horizon h luôn nhận lịch sử quan sát tại forecast origin. Nó không phải dùng dự báo của horizon h-1 làm đầu vào. Do đó, lỗi dự báo ở bước trước không trực tiếp truyền sang bước sau thông qua recursive feedback.

Điều này không có nghĩa dự báo xa không khó. Với h lớn, quan hệ giữa lịch sử và target có thể yếu hơn, dữ liệu hữu ích ít hơn, và target chịu bất định lớn hơn.

### 4.3. Ưu điểm và hạn chế

**Ưu điểm:**
- Không tích lũy sai số qua rollout.
- Có thể chuyên biệt hóa theo horizon.
- Dự báo từng horizon có thể chạy song song.
- Dễ tối ưu metric hoặc business cost khác nhau theo horizon.
- Hữu ích khi H cố định và mỗi khoảng xa có đặc điểm riêng.

**Hạn chế:**
- Nhiều mô hình/head có thể tăng số tham số và chi phí huấn luyện.
- Các horizon độc lập có thể tạo vector dự báo thiếu nhất quán.
- Horizon xa có thể có ít target hợp lệ hơn ở cuối chuỗi.
- Không tận dụng đầy đủ cấu trúc chung nếu mỗi horizon học riêng.
- Khi H thay đổi, có thể cần huấn luyện thêm head hoặc thiết kế lại model.

### 4.4. Direct với encoder dùng chung

Có thể mã hóa lịch sử một lần:

\[
z_t=g_\phi(X_t)
\]

rồi dự báo từng horizon:

\[
\hat y_{t+h}=q_{\psi_h}(z_t).
\]

Encoder chia sẻ thông tin giữa các horizon; các head chuyên biệt hóa cho từng h. Đây là compromise giữa H mô hình hoàn toàn độc lập và một decoder multi-output.

## 5. Multi-output forecasting (MIMO)

### 5.1. Dự báo vector trong một lần forward

MIMO học ánh xạ:

\[
F_\theta:\mathbb R^L\rightarrow\mathbb R^H
\]

cho chuỗi đơn biến. Với target đa biến C chiều:

\[
F_\theta:\mathbb R^{L\times C_x}
\rightarrow\mathbb R^{H\times C_y}.
\]

Một loss điểm phổ biến:

\[
\mathcal L_{\mathrm{MIMO}}
=\frac1{NH}\sum_{i=1}^{N}\sum_{h=1}^{H}
w_h\,\ell(\hat y_{i,h},y_{i,h}).
\]

Trong đó w_h là trọng số theo horizon; nếu tất cả bằng 1 thì mọi bước có trọng số ngang nhau theo số phần tử.

### 5.2. Mô hình hóa phụ thuộc giữa các horizon

Các đầu ra có thể phụ thuộc qua:
- Shared hidden representation.
- Decoder sequence có self-attention.
- Temporal convolution trên trục horizon.
- RNN decoder.
- Cross-horizon attention.
- Loss hoặc covariance head cho dự báo xác suất.

Một MLP xuất H scalar vẫn chia sẻ hidden layers, nhưng không nhất thiết mô hình hóa tương quan xác suất giữa các bước. Shared parameters tạo liên kết trong học biểu diễn, không tự động cung cấp joint predictive distribution.

### 5.3. Ưu điểm

- Một lần forward tạo toàn bộ chân trời.
- Tránh feedback sai số dự báo như recursive rollout.
- Chia sẻ thông tin giữa các horizon.
- Dễ huấn luyện với target vector.
- Có thể tận dụng GPU song song hóa.
- Hữu ích khi H cố định và cần output đồng thời.

### 5.4. Hạn chế

- Output dimension tăng theo H.
- Mô hình có thể ưu tiên horizon dễ nếu loss không cân bằng.
- H lớn cần đủ dữ liệu và capacity.
- Vector điểm có thể không phản ánh tương quan bất định.
- H thay đổi có thể cần head hoặc decoder hỗ trợ chiều dài động.
- Một loss trung bình có thể che lỗi ở horizon xa.

### 5.5. Multi-output không phải lúc nào cũng tốt hơn Direct

MIMO chia sẻ representation nên có thể giảm variance khi các horizon có pattern chung. Nhưng nếu horizon gần và xa có cơ chế khác nhau, head độc lập hoặc horizon-conditioned model có thể phù hợp hơn.

Direct độc lập có thể linh hoạt nhưng thiếu chia sẻ dữ liệu. MIMO có chia sẻ nhưng có nguy cơ negative transfer giữa các horizon. Cần đánh giá theo horizon và theo chế độ dữ liệu.

## 6. So sánh Direct, Recursive và MIMO

| Tiêu chí | Recursive | Direct riêng horizon | MIMO |
|---|---|---|---|
| Số mô hình cơ bản | 1 mô hình một bước | H mô hình hoặc H heads | 1 mô hình vector |
| Input khi dự báo h | Lịch sử + dự báo trước | Lịch sử tại origin | Lịch sử tại origin |
| Lỗi truyền qua rollout | Có thể có | Không | Không |
| Chia sẻ tham số | Mạnh giữa các bước | Tùy thiết kế | Mạnh qua encoder/decoder |
| Chi phí inference | H lần gọi tuần tự | Có thể song song H head | Một lần forward |
| Horizon thay đổi | Linh hoạt | Thường cần thêm head/model | Phụ thuộc kiến trúc output |
| Tối ưu horizon-specific | Gián tiếp | Dễ | Qua trọng số/head |
| Phụ thuộc giữa output | Qua autoregressive feedback | Không nếu độc lập | Có thể qua kiến trúc |
| Rủi ro chính | Drift/exposure bias | Variance, thiếu nhất quán | Negative transfer, output coupling chưa đủ |

### 6.1. Chọn theo điều kiện

- H nhỏ, cần cập nhật từng bước và có dữ liệu dày: recursive là baseline tự nhiên.
- H cố định, metric theo từng horizon quan trọng: direct là lựa chọn dễ kiểm soát.
- H cố định, các horizon có pattern chung và cần output đồng thời: MIMO đáng thử.
- H rất dài và uncertainty quan trọng: cân nhắc MIMO xác suất, direct quantile theo horizon hoặc chiến lược lai.
- H thay đổi liên tục: recursive hoặc horizon-conditioned model có output length linh hoạt có thể thuận tiện hơn.

Không chọn chiến lược chỉ dựa vào số tham số. Phải so sánh cùng dữ liệu, forecast origins, horizon và ngân sách triển khai.

## 7. Các chiến lược lai: DirRec và Rectify

### 7.1. Direct-Recursive (DirRec)

DirRec kết hợp ý tưởng direct và recursive. Một mô hình riêng cho horizon h có thể nhận:
- Lịch sử thật tại origin.
- Các dự báo trước đó.
- Đặc trưng horizon.

Dạng khái quát:

\[
\hat y_{t+h}
=f_h(X_t,\hat y_{t+1},\ldots,\hat y_{t+h-1}).
\]

Các mô hình có thể chuyên biệt hóa theo horizon nhưng vẫn sử dụng cấu trúc dự báo trước đó. Vì phụ thuộc vào dự báo trước, DirRec vẫn có rủi ro truyền lỗi, dù có thể học cách điều chỉnh theo horizon.

### 7.2. Rectify

Rectify thường dùng một recursive forecast làm baseline rồi học mô hình hiệu chỉnh sai số theo horizon:

\[
\hat y^{\mathrm{rect}}_{t+h}
=\hat y^{\mathrm{rec}}_{t+h}
+g_h(X_t,\hat{\mathbf y}^{\mathrm{rec}}_{t+1:t+H}).
\]

Mục tiêu là giữ cấu trúc của recursive forecast và học correction từ residual. Cần tạo residual training theo cách không leakage: dự báo nền dùng để train correction phải được tạo out-of-sample hoặc theo rolling-origin phù hợp, không dùng fitted values quá lạc quan.

### 7.3. Khi nào dùng chiến lược lai?

- Recursive baseline có dynamics hợp lý nhưng drift dài hạn.
- Direct độc lập có variance cao.
- Có đủ dữ liệu để học correction.
- Có thể tạo dự báo out-of-fold để tránh correction học trên residual bị đánh giá thấp.

Chiến lược lai tăng độ phức tạp và dễ overfit. Chỉ dùng nếu cải thiện ổn định trên rolling-origin validation và nhiều seed.

## 8. Loss theo horizon

Một mô hình nhiều bước thường tối ưu tổng loss qua H bước. Lựa chọn weighting quyết định mô hình ưu tiên bước gần hay xa.

### 8.1. Uniform loss

\[
\mathcal L=
\frac1H\sum_{h=1}^{H}
\ell(\hat y_{t+h},y_{t+h}).
\]

Mỗi horizon có trọng số ngang nhau. Đây là baseline đơn giản nếu mọi bước quan trọng như nhau.

### 8.2. Horizon-weighted loss

\[
\mathcal L=
\frac{\sum_{h=1}^{H}w_h
\ell(\hat y_{t+h},y_{t+h})}
{\sum_{h=1}^{H}w_h}.
\]

Có thể đặt:
- Trọng số lớn hơn cho horizon gần nếu quyết định ngắn hạn quan trọng.
- Trọng số lớn hơn cho horizon xa nếu cần lập kế hoạch.
- Trọng số theo business cost hoặc mức độ rủi ro.

Không dùng weights chỉ để tối ưu metric test. Xác định mục tiêu từ yêu cầu vận hành và chọn trên validation.

### 8.3. Scale khác nhau giữa target

Với nhiều chuỗi hoặc nhiều biến có scale khác nhau, MSE có thể bị biến có biên độ lớn chi phối. Có thể:
- Chuẩn hóa target theo train statistics.
- Dùng loss scale-aware như MASE hoặc scaled error trong objective phù hợp.
- Tính loss riêng từng series rồi aggregate theo policy.
- Báo metric gốc theo đơn vị để tránh che ý nghĩa.

Normalization phải fit trên training split; không dùng thống kê toàn chuỗi chứa tương lai.

## 9. Point forecast và probabilistic forecast

Dự báo dài hạn có bất định lớn hơn. Một vector point forecast chỉ cho một giá trị tại mỗi horizon, không mô tả đầy đủ phạm vi kết quả có thể xảy ra.

### 9.1. Quantile forecasting

Mô hình dự báo quantile q:

\[
\hat y^{(q)}_{t+h}.
\]

Pinball loss:

\[
\rho_q(u)=
\begin{cases}
qu,&u\ge0\\
(q-1)u,&u<0
\end{cases}
\]

với \(u=y-\hat y^{(q)}\).

Có thể dự báo các quantile 0.1, 0.5, 0.9 để tạo median và prediction interval. Cần kiểm tra quantile crossing, ví dụ q=0.9 lại thấp hơn q=0.5.

### 9.2. Distribution forecasting

Mô hình có thể xuất tham số phân phối tại mỗi horizon, chẳng hạn Gaussian mean và variance. Tuy nhiên, dự báo phân phối riêng lẻ từng horizon không nhất thiết mô tả tương quan giữa các bước.

Nếu quyết định phụ thuộc vào toàn quỹ đạo, cần mô hình hóa joint distribution hoặc tạo nhiều sample trajectories.

### 9.3. Prediction intervals

Khoảng dự báo tại horizon h:

\[
[\hat q_{0.05,h},\hat q_{0.95,h}]
\]

có thể biểu diễn khoảng chứa 90% kết quả theo calibration lý tưởng. Đánh giá:
- Coverage: tỷ lệ target nằm trong khoảng.
- Width: độ rộng trung bình.
- Coverage theo từng horizon và nhóm.
- Calibration theo thời gian/chế độ.

Khoảng rộng không tự động tốt; khoảng quá rộng có coverage cao nhưng ít hữu ích.

### 9.4. Recursive uncertainty

Nếu mô hình recursive có phân phối một bước, có thể sampling nhiều đường rollout. Không nên chỉ đưa mean prediction vào bước kế tiếp rồi coi đó là uncertainty đầy đủ; việc lấy mean và truyền tiếp có thể bỏ qua phân phối đầu vào ở các bước sau.

Monte Carlo rollout hoặc autoregressive probabilistic model có thể phản ánh một phần bất định tích lũy, nhưng cần đủ samples và kiểm tra calibration.

## 10. Dự báo chân trời dài và các thách thức

### 10.1. Uncertainty tăng theo horizon

Khi h tăng, nhiều sự kiện chưa quan sát có thể tác động tới target. Dù mô hình không tích lũy sai số kiểu recursive, direct/MIMO vẫn đối mặt với irreducible uncertainty và thay đổi quan hệ dữ liệu.

### 10.2. Seasonality và nhiều chu kỳ

Chuỗi có thể có:
- Chu kỳ ngày.
- Chu kỳ tuần.
- Mùa vụ năm.
- Chu kỳ vận hành.
- Sự kiện đặc biệt.

Lookback phải đủ để chứa pattern liên quan. Nếu lịch sử ngắn hơn chu kỳ quan trọng, mô hình có thể không nhận ra seasonality. Calendar features như giờ, thứ, ngày lễ có thể hữu ích nếu biết trước tại forecast origin.

### 10.3. Trend và regime change

Xu hướng, chính sách, thiết bị hoặc hành vi có thể thay đổi. Một mô hình học từ regime cũ có thể sai ở horizon xa. Cần đánh giá theo thời gian, theo regime và theo drift; không giả định stationarity chỉ vì chuỗi có cùng tần suất lấy mẫu.

### 10.4. Covariates tương lai

Biến ngoại sinh có thể giúp dự báo nếu giá trị tương lai thực sự biết tại origin:
- Lịch làm việc.
- Ngày lễ.
- Giá đã công bố.
- Lịch bảo trì đã lên kế hoạch.
- Dự báo thời tiết từ nguồn sẵn có tại thời điểm dự báo.

Không đưa giá trị thực tương lai của biến ngoại sinh vào backtest nếu production không có nó. Nếu dùng weather forecast, phải dùng bản forecast phát hành tại origin thay vì actual weather sau đó.

### 10.5. Horizon dài và khả năng ổn định

Mô hình có thể tạo quỹ đạo dao động bất thường hoặc drift. Có thể kiểm tra:
- Biên độ và range của forecast.
- Tính không âm hoặc ràng buộc vật lý.
- Conservation constraints.
- Seasonal consistency.
- Smoothness khi phù hợp.
- Tính nhất quán giữa các forecast origins liên tiếp.

Không ép dự báo quá mượt nếu chuỗi thật có transient hoặc sự kiện đột ngột.

## 11. Baseline và metric đánh giá

### 11.1. Baseline cần có

- **Last value/naive:** mọi horizon dùng giá trị cuối quan sát.
- **Seasonal naive:** dùng giá trị cùng mùa vụ trước đó, ví dụ cùng giờ ngày trước hoặc cùng giờ tuần trước.
- **Drift:** ngoại suy xu hướng từ đầu/cuối lookback.
- **Moving average:** trung bình một cửa sổ lịch sử.
- **Linear regression/AR:** baseline thống kê.
- **One-step recursive:** baseline để so với direct/MIMO.

Nếu mô hình phức tạp không vượt seasonal naive trên các horizon quan trọng, cần xem lại feature, split hoặc tính cần thiết của mô hình.

### 11.2. MAE và RMSE theo horizon

\[
MAE_h=\frac1N\sum_i|y_{i,h}-\hat y_{i,h}|
\]

\[
RMSE_h=
\sqrt{\frac1N\sum_i(y_{i,h}-\hat y_{i,h})^2}.
\]

MAE dễ diễn giải và ít nhạy với outlier hơn RMSE. RMSE phạt lỗi lớn mạnh hơn.

Báo vector metric:

\[
[MAE_1,MAE_2,\ldots,MAE_H].
\]

Không chỉ báo trung bình toàn H nếu ứng dụng có horizon quan trọng cụ thể.

### 11.3. MASE và sMAPE

MASE so sánh MAE của model với sai số naive trên training data:

\[
MASE=
\frac{\operatorname{mean}|y-\hat y|}
{\operatorname{mean}|y_t-y_{t-m}|},
\]

với m là seasonal period phù hợp. Cần xác định rõ denominator được tính trên train và cách aggregate nhiều series.

sMAPE thường được định nghĩa:

\[
sMAPE=
\frac{2}{N}\sum_i
\frac{|y_i-\hat y_i|}
{|y_i|+|\hat y_i|+\epsilon}.
\]

Có nhiều biến thể sMAPE; khi giá trị gần 0, metric nhạy với epsilon và convention. Nêu đúng công thức.

### 11.4. Probabilistic metrics

- Pinball loss cho quantile.
- CRPS cho phân phối dự báo.
- Coverage và interval width.
- Calibration curve theo horizon.
- Energy score hoặc variogram score cho sample trajectories đa biến khi phù hợp.

Metric xác suất cần so với baseline xác suất và kiểm tra calibration, không chỉ sharpness.

## 12. Rolling-origin evaluation

Một split duy nhất có thể không đại diện cho mọi thời kỳ. Rolling-origin evaluation tạo nhiều forecast origins theo thời gian.

~~~mermaid
flowchart LR
    A["Train đến t1"] --> B["Dự báo H bước"]
    B --> C["Đánh giá"]
    C --> D["Train đến t2"]
    D --> E["Dự báo H bước"]
    E --> F["Đánh giá"]
    F --> G["Train đến t3"]
    G --> H["Dự báo H bước"]
~~~

### 12.1. Expanding window

Ở mỗi origin, mở rộng tập train bằng dữ liệu mới:
- Origin 1: train đến t1.
- Origin 2: train đến t2.
- Origin 3: train đến t3.

Phù hợp khi dữ liệu cũ vẫn hữu ích và muốn mô phỏng hệ thống cập nhật dần.

### 12.2. Sliding window

Giữ độ dài training window cố định, trượt theo thời gian. Phù hợp khi dữ liệu cũ có thể không còn đại diện cho regime hiện tại.

### 12.3. Quy tắc không leakage

- Mọi target train phải kết thúc trước validation/test cutoff tương ứng.
- Scaler và imputer fit trên train của fold.
- Feature rolling chỉ dùng dữ liệu có sẵn tại origin.
- Không dùng future covariates thực tế nếu production chỉ có forecast.
- Không để các target window chồng lấn qua ranh giới theo cách làm lộ tương lai.
- Hyperparameter chọn trên validation; test cuối giữ độc lập.

### 12.4. Overlapping forecast origins

Các origin liên tiếp có thể tạo target windows chồng lấn. Điều này không nhất thiết sai; nó phản ánh việc hệ thống phát hành dự báo thường xuyên. Nhưng các errors không độc lập. Khi tính CI, nên bootstrap theo block thời gian, origin groups hoặc đơn vị độc lập phù hợp, thay vì giả định mọi forecast point độc lập.

## 13. Cài đặt dữ liệu cửa sổ trong Python

Ví dụ sau dùng chuỗi đơn biến để làm rõ shape. Trong thực tế, nên tạo split theo thời gian trước rồi tạo windows cho từng split.

~~~python
import torch
from torch.utils.data import Dataset, DataLoader

class WindowDataset(Dataset):
    def __init__(self, series, lookback, horizon):
        self.series = torch.as_tensor(
            series, dtype=torch.float32
        ).reshape(-1)
        self.lookback = lookback
        self.horizon = horizon

        self.length = (
            len(self.series) - lookback - horizon + 1
        )
        if self.length <= 0:
            raise ValueError("Series is too short for these windows")

    def __len__(self):
        return self.length

    def __getitem__(self, index):
        start = index
        split = start + self.lookback
        end = split + self.horizon

        history = self.series[start:split]
        future = self.series[split:end]
        return history, future


# Ví dụ:
# train_dataset = WindowDataset(train_series, lookback=96, horizon=24)
# train_loader = DataLoader(train_dataset, batch_size=64, shuffle=True)
~~~

Không tạo một WindowDataset trên toàn bộ series rồi random split windows nếu mục tiêu là đánh giá tương lai. Các cửa sổ sẽ chồng lấn và có thể chia sẻ target/history qua train/test. Thay vào đó, định nghĩa thời điểm cutoff và tạo train/validation/test windows theo forecast origins hợp lệ.

### 13.1. Tạo one-step training pairs cho Recursive

~~~python
class OneStepDataset(Dataset):
    def __init__(self, series, lookback):
        self.series = torch.as_tensor(
            series, dtype=torch.float32
        ).reshape(-1)
        self.lookback = lookback
        self.length = len(self.series) - lookback

        if self.length <= 0:
            raise ValueError("Series is too short")

    def __len__(self):
        return self.length

    def __getitem__(self, index):
        history = self.series[index:index + self.lookback]
        target = self.series[index + self.lookback]
        return history, target.reshape(1)
~~~

Với recursive training, mỗi sample dự báo một bước. Inference mới thực hiện rollout H lần. Nên đánh giá rollout trên validation, không dùng one-step loss làm đại diện duy nhất cho multi-step quality.

## 14. PyTorch baseline: Recursive

~~~python
import torch
from torch import nn

class OneStepMLP(nn.Module):
    def __init__(self, lookback, hidden=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(lookback, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, history):
        return self.net(history)


class RecursiveForecaster(nn.Module):
    def __init__(self, lookback, hidden=128):
        super().__init__()
        self.lookback = lookback
        self.one_step = OneStepMLP(lookback, hidden)

    def forward(self, history, horizon):
        # history: (batch, lookback)
        context = history
        outputs = []

        for _ in range(horizon):
            next_value = self.one_step(context)
            outputs.append(next_value)
            context = torch.cat(
                [context[:, 1:], next_value],
                dim=1,
            )

        return torch.cat(outputs, dim=1)


# Train one_step bằng OneStepDataset:
# prediction = model.one_step(history)
# loss = nn.functional.mse_loss(prediction, next_value)
#
# Inference:
# forecast = model(history_batch, horizon=24)
~~~

Đoạn code mô tả recursive rollout cho chuỗi đơn biến. Với đa biến, context có shape batch × lookback × channels và model dự báo vector channels tiếp theo. Cần bảo đảm thứ tự feature, normalization và state update đúng.

## 15. PyTorch baseline: Direct riêng horizon

~~~python
class DirectHorizonForecaster(nn.Module):
    def __init__(self, lookback, horizon, hidden=128):
        super().__init__()
        self.horizon = horizon
        self.models = nn.ModuleList([
            nn.Sequential(
                nn.Linear(lookback, hidden),
                nn.ReLU(),
                nn.Linear(hidden, hidden),
                nn.ReLU(),
                nn.Linear(hidden, 1),
            )
            for _ in range(horizon)
        ])

    def forward(self, history):
        # Mỗi head dự báo một horizon cụ thể.
        outputs = [
            model(history)
            for model in self.models
        ]
        return torch.cat(outputs, dim=1)


model = DirectHorizonForecaster(
    lookback=96,
    horizon=24,
)

history = torch.randn(32, 96)
forecast = model(history)

assert forecast.shape == (32, 24)
~~~

Các head ở ví dụ này không chia sẻ tham số. Có thể thay bằng shared encoder + horizon embeddings/heads để giảm số tham số và chia sẻ biểu diễn.

Loss:

~~~python
target = torch.randn(32, 24)
prediction = model(history)

loss = nn.functional.mse_loss(prediction, target)
loss.backward()
~~~

Dù loss được tính cùng lúc, mỗi head vẫn học target horizon riêng. Khi H lớn, H mạng độc lập có thể tốn nhiều tham số; shared encoder là biến thể cần thử.

## 16. PyTorch baseline: Multi-output

~~~python
class MultiOutputForecaster(nn.Module):
    def __init__(self, lookback, horizon, hidden=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(lookback, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, horizon),
        )

    def forward(self, history):
        return self.net(history)


model = MultiOutputForecaster(
    lookback=96,
    horizon=24,
)

history = torch.randn(32, 96)
target = torch.randn(32, 24)

prediction = model(history)
loss = nn.functional.mse_loss(prediction, target)

assert prediction.shape == target.shape
loss.backward()
~~~

Đây là MIMO point forecaster đơn giản. Hidden layers được chia sẻ giữa mọi horizon. Nếu cần phụ thuộc theo thứ tự thời gian rõ hơn, có thể thay head cuối bằng temporal decoder, Conv1D trên horizon axis hoặc Transformer decoder.

### 16.1. Weighted loss theo horizon

~~~python
def weighted_horizon_mse(prediction, target, weights):
    # prediction/target: (batch, horizon)
    # weights: (horizon,)
    per_horizon = (prediction - target).square().mean(dim=0)
    weights = weights.to(
        device=prediction.device,
        dtype=prediction.dtype,
    )
    return (per_horizon * weights).sum() / weights.sum()


weights = torch.linspace(1.0, 0.5, steps=24)
loss = weighted_horizon_mse(prediction, target, weights)
~~~

Weights trong ví dụ giảm dần theo horizon chỉ để minh họa. Chọn weights theo yêu cầu quyết định và validation, không mặc định horizon gần luôn quan trọng hơn.

## 17. Đánh giá metric theo từng horizon

~~~python
def horizon_metrics(prediction, target, eps=1e-8):
    error = prediction - target

    mae = error.abs().mean(dim=0)
    rmse = error.square().mean(dim=0).sqrt()

    denominator = (
        prediction.abs() + target.abs()
    ).clamp_min(eps)
    smape = (
        2.0 * error.abs() / denominator
    ).mean(dim=0)

    return {
        "mae_by_horizon": mae,
        "rmse_by_horizon": rmse,
        "smape_by_horizon": smape,
        "mae_mean": mae.mean(),
        "rmse_mean": rmse.mean(),
    }


metrics = horizon_metrics(prediction.detach(), target)
print(metrics["mae_by_horizon"])
~~~

Với nhiều series có scale khác nhau, tính metric trên scale gốc và báo cách aggregate. Nếu target được chuẩn hóa riêng từng series, inverse transform trước khi tính MAE/RMSE theo đơn vị nghiệp vụ.

### 17.1. Đường cong lỗi theo horizon

Vẽ MAE_h hoặc RMSE_h theo h để quan sát:
- Sai số tăng nhanh ở bước đầu hay tăng dần?
- Có điểm gãy tại một chu kỳ mùa vụ?
- Direct/MIMO có tốt ở horizon xa hơn recursive không?
- Một model có lợi thế ngắn hạn nhưng kém dài hạn?

Nên trình bày cả bảng số liệu và curve; một scalar average không cho thấy hình dạng degradation.

## 18. Quy trình thí nghiệm so sánh

Một protocol có thể gồm:

1. Chọn target, tần suất lấy mẫu, L và H.
2. Tạo temporal train/validation/test split theo forecast origin.
3. Fit scaler và imputer chỉ trên train.
4. Huấn luyện seasonal naive, recursive, direct và MIMO.
5. Tuning cùng ngân sách trên validation.
6. Chạy rolling-origin evaluation.
7. Tính metric theo horizon và toàn bộ H.
8. Báo parameter count, training time, inference latency và memory.
9. Chạy nhiều seed hoặc bootstrap theo thời gian khi cần.
10. Phân tích residual và hiệu năng theo regime/series.

### 18.1. Kiểm soát công bằng

Giữ giống nhau:
- Input history và forecast origins.
- Target variables và covariates được phép.
- Training data cutoff.
- Normalization và missing-value policy.
- Hyperparameter search budget.
- Metric, evaluator và test windows.
- Phần cứng và cách đo latency nếu so triển khai.

Không nhất thiết phải có cùng số tham số giữa các chiến lược, nhưng cần báo rõ và có so sánh ở ngân sách phù hợp.

### 18.2. Đánh giá chi phí

| Chi phí | Recursive | Direct | MIMO |
|---|---|---|---|
| Huấn luyện | Một one-step model | Nhiều model/head | Một vector model |
| Inference H bước | H lần gọi tuần tự | H head/model, có thể song song | Một forward |
| Bộ nhớ tham số | Có thể thấp | Có thể cao | Thường trung bình |
| Output memory | H dự báo được tạo dần | H output | H output |
| Tuning | Tối ưu one-step chưa đủ | Nhiều horizon | Loss/architecture chung |

Latency thực tế phụ thuộc batch, accelerator, kernel và khả năng song song. Không kết luận recursive chậm gấp H lần trong mọi hệ thống vì batching/vectorization có thể thay đổi hiệu năng; nhưng rollout autoregressive có dependency tuần tự.

## 19. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| One-step tốt, H-step kém | Recursive error accumulation | Đo metric theo horizon sau rollout |
| Direct tốt ở horizon gần, kém ở xa | Ít dữ liệu/quan hệ yếu ở target xa | Xem support theo h, tăng shared representation |
| MIMO trung bình tốt nhưng vài horizon rất kém | Uniform loss che lỗi | Báo horizon-wise metric, thử weighted loss |
| Forecast vector dao động không hợp lý | Thiếu constraint/temporal structure | Kiểm tra smoothness và dynamics |
| Test score quá cao | Random split windows hoặc future leakage | Kiểm tra forecast origins và cutoff |
| Dự báo dùng được weather actual | Covariate leakage | Dùng forecast vintage có tại origin |
| Forecast drift dài hạn | Regime shift hoặc recursive feedback | Residual theo thời gian, thử direct/MIMO |
| Các series lớn chi phối loss | Scale mismatch | Normalize theo train, báo metric theo series |
| MIMO không tổng quát khi H thay đổi | Output head cố định | Horizon-conditioned decoder |
| Direct có variance cao | H model riêng, dữ liệu ít | Shared encoder hoặc regularization |
| Interval coverage thấp | Under-dispersed uncertainty | Calibration theo horizon |
| Kết quả không ổn định qua origin | Non-stationarity/seasonal regime | Rolling-origin và slice theo regime |

## 20. Bài tập tự kiểm tra

### Bài 1 — Xác định chiến lược

Một mô hình dự báo 12 bước bằng cách dự báo bước tiếp theo, nối giá trị dự báo vào cuối cửa sổ và lặp lại.

1. Đây là chiến lược nào?
2. Nêu hai lợi thế.
3. Nêu hai rủi ro khi H tăng.

### Bài 2 — Direct riêng horizon

Một bài toán cần H=24. Nhóm huấn luyện 24 mô hình, mỗi mô hình nhận cùng lịch sử 48 giờ và dự báo một horizon.

1. Viết công thức dự báo horizon h.
2. Vì sao mô hình horizon 24 không cần dự báo trung gian 1–23?
3. Nêu một hạn chế của 24 mô hình độc lập.

### Bài 3 — Multi-output loss

Mô hình xuất 6 giá trị tương lai. Sai số tuyệt đối trung bình từng horizon lần lượt là:

\[
[1,1,2,3,5,8].
\]

1. MAE trung bình đều là bao nhiêu?
2. Vì sao scalar average có thể che giấu lỗi ở horizon xa?
3. Đề xuất một cách weighting nếu horizon 5–6 quan trọng hơn.

### Bài 4 — Exposure bias

Mô hình recursive được train trên cửa sổ chứa giá trị thật, nhưng inference dùng dự báo của chính nó.

1. Giải thích distribution mismatch.
2. Nêu một cách đánh giá đúng rủi ro này.
3. Vì sao one-step validation loss chưa đủ?

### Bài 5 — Chọn MIMO hay Direct

Có 4 năm dữ liệu theo giờ, H=48. Các horizon có mùa vụ ngày/tuần chung nhưng horizon xa có pattern khác do lịch vận hành.

Đề xuất hai kiến trúc đáng thử và một protocol để kiểm tra chia sẻ tham số có gây negative transfer không.

### Bài 6 — Rolling-origin và leakage

Một nhóm tạo tất cả sliding windows từ toàn bộ chuỗi rồi random split 80/20.

1. Vì sao test có thể chia sẻ dữ liệu với train?
2. Đề xuất temporal split và rolling-origin.
3. Scaler nên fit trên phần nào?

### Bài 7 — Biến ngoại sinh tương lai

Model dự báo nhu cầu điện dùng nhiệt độ thực tế của ngày dự báo trong backtest, nhưng production chỉ có weather forecast.

1. Đây là vấn đề gì?
2. Cần thay input backtest bằng dữ liệu nào?
3. Vì sao cần lưu forecast vintage/time issued?

### Bài 8 — Đánh giá chân trời dài

Model A có MAE thấp hơn model B ở horizon 1–6, nhưng cao hơn ở horizon 24–48.

Đề xuất cách báo cáo và lựa chọn dựa trên use case. Vì sao không nên chỉ dùng một MAE trung bình?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Recursive forecasting. Lợi thế: chỉ cần một mô hình một bước, dễ cập nhật và hỗ trợ H thay đổi. Rủi ro: sai số truyền qua rollout và exposure bias; inference có dependency tuần tự.

**Bài 2.**

\[
\hat y_{t+h}=f_{\theta_h}(X_t).
\]

Mỗi mô hình nhận lịch sử tại cùng forecast origin và target trực tiếp ở h, không dùng output horizon trước. Hạn chế: nhiều tham số/chi phí, các horizon ít chia sẻ dữ liệu và vector output có thể thiếu nhất quán.

**Bài 3.**

\[
MAE_{\mathrm{mean}}=(1+1+2+3+5+8)/6=20/6\approx3{,}33.
\]

Trung bình che việc horizon 6 có lỗi 8 trong khi horizon 1 chỉ 1. Có thể tăng weights cho h=5,6 theo cost đã định trước và chọn weights trên validation.

**Bài 4.** Train dùng ground-truth history, inference dần dùng predicted history; đầu vào inference có thể nằm ngoài phân phối train. Đánh giá bằng rollout multi-step trên rolling origins, không chỉ one-step. One-step loss không đo propagation và drift sau nhiều lần feedback.

**Bài 5.** Thử MIMO với shared encoder và horizon embeddings/temporal decoder; thử Direct với shared encoder và horizon-specific heads. So với direct heads độc lập, đo MAE theo h, rolling origins, ablation shared layers và hiệu năng theo chế độ lịch vận hành. Nếu shared model kém rõ ở một nhóm horizon, có thể là negative transfer.

**Bài 6.** Sliding windows chồng lấn nên các mẫu train/test có thể chia sẻ lịch sử hoặc target; một số target test có thể nằm trong vùng train. Split theo thời gian/forecast origin, bảo đảm train targets kết thúc trước cutoff; validation/test ở các origin tương lai. Scaler fit chỉ trên train của mỗi fold.

**Bài 7.** Đây là future covariate leakage. Backtest cần dùng weather forecast thực sự có tại forecast origin, không dùng weather actual được quan sát sau đó. Forecast vintage ghi thời điểm phát hành và thời điểm dự báo để tái tạo đúng thông tin khả dụng.

**Bài 8.** Báo MAE_h hoặc nhóm horizon gần/xa, metric theo use case và latency/cost. Nếu quyết định chủ yếu trong 6 bước đầu, A có thể phù hợp; nếu lập kế hoạch 24–48 bước, B có thể phù hợp. Một MAE trung bình che cấu trúc lỗi và trọng số thực tế của từng horizon.

## 21. Checklist trước khi triển khai dự báo nhiều bước

- [ ] Forecast origin, lookback L, horizon H và tần suất dữ liệu được định nghĩa.
- [ ] Đã phân biệt recursive, direct riêng horizon và MIMO.
- [ ] Nếu dùng direct, đã xác định model độc lập hay shared encoder/heads.
- [ ] Nếu dùng MIMO, đã xác định output point hay probabilistic/joint forecast.
- [ ] Recursive model được đánh giá bằng rollout đúng H bước.
- [ ] Direct/MIMO được đánh giá theo từng horizon, không chỉ loss trung bình.
- [ ] Có baseline naive và seasonal naive.
- [ ] Train/validation/test split theo thời gian và forecast origin.
- [ ] Scaler, imputer và feature transforms chỉ fit trên train.
- [ ] Covariates tương lai chỉ dùng thông tin thực sự có tại forecast origin.
- [ ] Không random split các cửa sổ chồng lấn nếu mục tiêu là dự báo tương lai.
- [ ] Đã dùng rolling-origin evaluation hoặc giải thích rõ split cố định.
- [ ] Metric theo horizon và theo series/regime được báo cáo.
- [ ] Đã phân tích error accumulation, drift và exposure bias nếu recursive.
- [ ] Đã kiểm tra negative transfer nếu MIMO chia sẻ representation.
- [ ] Loss weights được chọn theo yêu cầu và validation, không theo test.
- [ ] Probabilistic forecasts được đánh giá bằng calibration, coverage và sharpness.
- [ ] Chi phí training, inference latency, memory và parameter count được công bố.
- [ ] Model checkpoint, feature pipeline và forecast protocol được version hóa.

## Kết luận

Dự báo nhiều bước có thể được xây dựng theo chiến lược đệ quy, trực tiếp theo từng horizon hoặc nhiều đầu ra. Recursive dùng một mô hình một bước và tái sử dụng dự báo trước, tiết kiệm mô hình nhưng có thể gặp error accumulation và exposure bias. Direct huấn luyện riêng cho từng khoảng dự báo, tránh feedback giữa các bước và cho phép chuyên biệt hóa, đổi lại có thể tăng chi phí và phương sai. MIMO xuất toàn bộ vector tương lai trong một lần forward, chia sẻ representation và tránh rollout, nhưng cần thiết kế loss/decoder để không bỏ qua chất lượng ở horizon xa.

Với chân trời dài, không có chiến lược thắng trong mọi chuỗi. Cần xác định horizon theo nhu cầu vận hành, kiểm tra mùa vụ và regime change, dùng covariates thực sự có sẵn tại forecast origin, và đánh giá bằng rolling-origin trên cùng các cửa sổ tương lai. Báo metric theo từng horizon, baseline mùa vụ, uncertainty và chi phí triển khai giúp lựa chọn Direct, Recursive, MIMO hoặc chiến lược lai dựa trên bằng chứng thay vì chỉ một điểm trung bình.
