# Phân biệt chuẩn hóa dữ liệu đầu vào với normalization trong mạng

Một cột nhiệt độ có giá trị quanh 30, một cột lưu lượng quanh 10.000 và một cột tỷ lệ nằm trong khoảng 0–1 có thang số học rất khác nhau. Chuẩn hóa chúng trước khi huấn luyện giúp mô hình tiếp nhận các đặc trưng trên thang phù hợp. Tuy nhiên, khi mạng đã bắt đầu tính toán, các **activation của những lớp ẩn** cũng có thể thay đổi phân bố theo dữ liệu và tham số. Các cơ chế như **Batch Normalization (BatchNorm)** và **Layer Normalization (LayerNorm)** xử lý bài toán này ở **bên trong mạng**.

Hai việc đều có chữ “normalization” nhưng **khác nhau về đối tượng biến đổi, thống kê được sử dụng, vị trí trong pipeline và hành vi lúc suy luận**. Nhầm chúng có thể dẫn tới rò rỉ dữ liệu, huấn luyện kém ổn định hoặc kết quả train/test không nhất quán.

Bài học thuộc chương **Chuẩn hóa và điều chuẩn** của module **AI_DEEP_LEARNING**, tập trung vào thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, cũng như so sánh các kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Nội dung này giúp người học xây pipeline dữ liệu đúng và hiểu cách các lớp normalization phối hợp với phần còn lại của mạng sâu.

**Sau bài này, người học có thể:**

1. Phân biệt **input preprocessing** với **normalization layer** trong mạng, và với **regularization** chống quá khớp.
2. Tính **standardization (z-score)**, min–max scaling và hiểu những trường hợp nên cân nhắc robust scaling.
3. Giải thích **BatchNorm, LayerNorm, InstanceNorm, GroupNorm và RMSNorm** theo trục tính thống kê và hành vi train/eval.
4. Tránh rò rỉ thống kê từ validation/test hoặc tương lai khi xây tập dữ liệu và khi suy luận.
5. Thiết kế thí nghiệm PyTorch so sánh có/không chuẩn hóa đầu vào và có/không normalization layer trên cùng dữ liệu.

## 1. Hai tầng xử lý khác nhau trong cùng một hệ thống

Xét một mạng truyền thẳng dự đoán thời lượng xử lý từ dữ liệu vận hành:

~~~mermaid
flowchart LR
    R["Dữ liệu gốc\n(kWh, °C, phút, tỷ lệ)"] --> P["Tiền xử lý đầu vào\nfit thống kê trên train"]
    P --> X["Tensor X"]
    X --> L1["Linear / Conv / Attention"]
    L1 --> N["Normalization layer\ntrong mạng"]
    N --> A["Hàm kích hoạt"]
    A --> H["Các lớp tiếp theo"]
    H --> O["Đầu ra"]
    O --> Y["Loss và đánh giá"]
~~~

**Chuẩn hóa dữ liệu đầu vào** hoạt động trên các giá trị do nguồn dữ liệu cung cấp (hoặc embedding đầu vào đã được xác định) **trước khi** đi qua các lớp học biểu diễn. Các tham số thống kê thường được **fit trên train rồi tái sử dụng** cho validation/test và phục vụ mô hình.

**Normalization trong mạng** được đặt **giữa các phép biến đổi học được**. Nó chuẩn hóa những activation trung gian theo một tập trục nhất định. Với BatchNorm, có thống kê của mini-batch trong lúc train và thống kê chạy tích lũy được dùng khi eval theo cấu hình phổ biến. Với LayerNorm, thống kê thường được tính từ từng ví dụ/token đang đi qua lớp, **cả khi train lẫn eval**.

| Câu hỏi | Chuẩn hóa dữ liệu đầu vào | Normalization layer trong mạng |
|---|---|---|
| **Đối tượng** | Đặc trưng thô hoặc đặc trưng đã trích xuất trước mô hình | Activation \(h\) tại một vị trí của mạng |
| **Vị trí** | Data pipeline, trước phần học biểu diễn | Bên trong kiến trúc, giữa các lớp |
| **Thống kê** | Thường fit một lần trên **train** | BatchNorm: batch/running stats; LayerNorm: trên chiều đặc trưng của từng ví dụ |
| **Tham số học được** | Thông thường không, ví dụ mean/std được cố định | Thường có \(\gamma\), \(\beta\) (tùy lớp/cấu hình) |
| **Train và eval** | Cùng phép biến đổi dùng thống kê train | Tùy loại; BatchNorm có khác biệt train/eval |
| **Rủi ro** | Leakage do fit cả test, lấy dữ liệu tương lai, sai đơn vị | Batch nhỏ, running stats lệch, đặt sai chiều, train/eval sai |
| **Có thay thế được việc kia không?** | Không hoàn toàn | Không hoàn toàn |

Ví dụ, nếu ảnh được biến đổi từ RGB 0–255 về khoảng 0–1 rồi chuẩn hóa từng kênh theo mean/std đã chọn từ train, đó là **preprocessing đầu vào**. Nếu mô hình CNN tiếp tục dùng `BatchNorm2d` sau một convolution, đó là **normalization nội bộ**. Một hệ thống có thể dùng cả hai, một trong hai hoặc không dùng, tùy dữ liệu và kiến trúc.

## 2. Chuẩn hóa dữ liệu đầu vào: công thức và ý nghĩa

### 2.1. Z-score / standardization

Với đặc trưng số thứ \(j\), tính **trung bình** \(\mu_j\) và **độ lệch chuẩn** \(s_j\) **chỉ trên tập train**:

\[
\mu_j=\frac{1}{N_{\mathrm{train}}}\sum_{i\in\mathrm{train}}x_{ij},
\qquad
s_j=\sqrt{\frac{1}{N_{\mathrm{train}}}
\sum_{i\in\mathrm{train}}(x_{ij}-\mu_j)^2}.
\]

Sau đó biến đổi mỗi giá trị bằng:

\[
\tilde x_{ij}=\frac{x_{ij}-\mu_j}{s_j},
\quad\text{nếu } s_j>0.
\]

Để tránh chia cho 0, một triển khai thông dụng dùng \(s_j^\star=\max(s_j,\varepsilon)\) với \(\varepsilon>0\) đủ nhỏ, rồi chia cho \(s_j^\star\). Cột có phương sai bằng 0 không chứa thông tin phân biệt mẫu trong tập train và có thể cần được xử lý hoặc loại bỏ có chủ đích.

Ví dụ, một cột nhiệt độ trong train có trung bình **30°C** và độ lệch chuẩn **5°C**. Nhiệt độ 40°C sau standardization bằng:

\[
\tilde x=\frac{40-30}{5}=2.
\]

Nếu ở giai đoạn phục vụ xuất hiện giá trị 50°C, phải tiếp tục dùng **30 và 5 từ train**, tạo ra \((50-30)/5=4\). **Không tính lại mean/std từ riêng hàng mới**; cũng không tự ép giá trị chuẩn hóa về một khoảng cố định vì z-score **không bị chặn**.

Lợi ích: giúp gradient và phép tối ưu ít bị lệch chỉ vì đơn vị đo của đặc trưng (mét, km, °C, số chu kỳ…). Nhưng standardization **không bảo đảm** dữ liệu phân bố chuẩn, loại bỏ ngoại lệ hay giúp mọi mạng hội tụ tốt.

### 2.2. Min–max scaling

Với miền min/max ước lượng **từ train**:

\[
\tilde x=\frac{x-x_{\min}^{\mathrm{train}}}
{x_{\max}^{\mathrm{train}}-x_{\min}^{\mathrm{train}}}.
\]

Các giá trị **bên trong khoảng min–max train** được ánh xạ về [0,1]. Giá trị mới nhỏ hơn min hoặc lớn hơn max train **có thể nằm ngoài [0,1]**; đó không phải lỗi công thức.

Chẳng hạn train có lưu lượng từ 100 tới 500 đơn vị, giá trị 300 trở thành \((300-100)/(500-100)=0.5\). Ở môi trường thực có lưu lượng 600, giá trị biến đổi là **1.25**. Nếu muốn clip vào [0,1], cần hiểu rằng **clipping làm mất thông tin về độ vượt ngưỡng** và phải là một quyết định thiết kế được kiểm chứng.

Min–max nhạy với ngoại lệ làm biến đổi miền giá trị. Với cột hằng số, mẫu số bằng 0, cần quy tắc xử lý tương tự z-score.

### 2.3. Robust scaling, log transform và xử lý phân bố lệch

Khi một cột có nhiều ngoại lệ, có thể sử dụng:

\[
\tilde x=\frac{x-\mathrm{median}_{\mathrm{train}}}
{\mathrm{IQR}_{\mathrm{train}}},
\quad
\mathrm{IQR}=Q_{0.75}-Q_{0.25},
\]

với quy tắc xử lý IQR bằng 0 hoặc rất nhỏ. Đây là **robust scaling**, ít nhạy với vài giá trị cực đoan hơn mean/std.

Với một số đại lượng dương có phân bố lệch phải (ví dụ số lần truy cập), phép biến đổi \(\log(1+x)\) khi \(x\ge0\) có thể nén khoảng biến thiên. Nếu giá trị có thể âm hoặc có ngưỡng vật lý khác, cần chọn phép biến đổi khác thay vì áp `log1p` vô điều kiện.

**Lựa chọn phép biến đổi là quyết định về dữ liệu:** không dùng min–max chỉ vì muốn kết quả trông như xác suất, và không áp z-score vào mã định danh hoặc nhãn phân loại nguyên mà không xem xét ý nghĩa của chúng.

### 2.4. Dữ liệu không phải mọi cột đều là số liên tục

- **Biến phân loại:** thường dùng one-hot hoặc embedding; phép biến đổi cần được học/tạo từ **train**, có chính sách cho giá trị chưa gặp.
- **Mã định danh:** không chuẩn hóa mã khách hàng thành một số “liên tục” rồi kỳ vọng mô hình hiểu khoảng cách giữa hai ID.
- **Biến nhị phân:** không bắt buộc standardize; cân nhắc phân bố và mô hình.
- **Nhãn hồi quy:** có thể **chuẩn hóa riêng nhãn** để tối ưu thuận lợi, nhưng phải dùng thống kê nhãn từ train và **hoàn nguyên** trước khi tính sai số trong đơn vị vật lý.
- **Dữ liệu thiếu:** phải quyết định cách điền, masking hoặc mô hình hóa thiếu; một phép chuẩn hóa tự nó không biến NaN thành dữ liệu có ý nghĩa.

## 3. Khi nào phép tiền xử lý trở thành rò rỉ dữ liệu?

Giả sử tập train ở các tháng đầu năm, còn validation/test ở tháng sau. Nếu tính \(\mu\), \(s\), min/max hoặc quantile từ **toàn bộ năm** trước khi chia tập, mô hình được sử dụng thống kê của **dữ liệu tương lai** để biến đổi các mẫu quá khứ. Đây là một kiểu **data leakage**, ngay cả khi nhãn test chưa xuất hiện trực tiếp trong đầu vào.

Quy trình đúng cho một phép đánh giá độc lập:

1. Xác định **đơn vị quan sát** và thiết kế train/validation/test theo thời gian hoặc nhóm thực thể phù hợp.
2. **Fit** mọi phép biến đổi cần ước lượng từ dữ liệu (scaler, imputer, encoder, phép chọn đặc trưng…) **trên train**.
3. Dùng chính các tham số đã fit để **transform** train, validation và test.
4. Nếu dùng cross-validation, **fit scaler lại trong từng fold** chỉ trên phần train của fold.
5. Lưu cùng **phiên bản scaler và model** khi triển khai; giá trị đầu vào mới phải được biến đổi theo đúng chính sách đã dùng khi huấn luyện.

~~~mermaid
flowchart TD
    S["Dữ liệu nguồn và mốc dự đoán"] --> SPLIT["Chia tập đúng thời gian / nhóm"]
    SPLIT --> TR["Train"]
    SPLIT --> VA["Validation"]
    SPLIT --> TE["Test"]
    TR --> FIT["Fit scaler + bộ tiền xử lý"]
    FIT --> T1["Transform train"]
    FIT --> T2["Transform validation"]
    FIT --> T3["Transform test"]
    T1 --> LEARN["Huấn luyện mô hình"]
    T2 --> SELECT["Chọn mô hình / siêu tham số"]
    LEARN --> SELECT
    SELECT --> FINAL["Chốt pipeline"]
    T3 --> FINAL
~~~

**Lưu ý về hình vẽ:** test chỉ dùng để **đánh giá sau khi đã chốt**, không được sử dụng để quyết định scaler, cấu hình hay checkpoint. Trong cross-validation hoặc rolling validation, mỗi lượt phải dựng lại toàn bộ phép fit đúng theo dữ liệu được phép nhìn trong lượt đó.

### 3.1. Point-in-time correctness với chuỗi thời gian

Một máy được chấm điểm lúc 06:00 dựa trên 24 giờ cảm biến gần nhất. Nếu hệ thống chuẩn hóa **từng cửa sổ 24 giờ dựa trên chính 24 giờ đã quan sát** thì không nhất thiết là leakage, miễn toàn bộ cửa sổ thật sự có sẵn lúc 06:00. Nhưng nếu tính mean/std trên **cả ca tương lai** hoặc toàn bộ vòng đời máy để chuẩn hóa thời điểm 06:00, ta đã đưa dữ liệu tương lai vào đặc trưng.

Với bản ghi sự kiện, nên phân biệt:

- **Thời điểm xảy ra** (`event_time`).
- **Thời điểm dữ liệu thực sự sẵn có** (`available_at`).

Một sự kiện có `event_time` trước mốc dự đoán nhưng `available_at` sau mốc đó **không được sử dụng** cho pipeline dự đoán tại mốc cũ. Điều này áp dụng cho cả biến gốc lẫn các thống kê tổng hợp.

### 3.2. Chuẩn hóa theo từng đối tượng có thể xóa tín hiệu

Giả sử mục tiêu là phát hiện một người có nhiệt độ cao hơn mức bình thường của người ấy. Việc trừ trung bình lịch sử **đã biết tại mốc dự đoán** có thể hữu ích. Nhưng nếu mục tiêu là phát hiện **mức tuyệt đối quá cao**, chuẩn hóa riêng từng người/thiết bị có thể xóa mất chính mức nền chứa tín hiệu.

Tương tự, chuẩn hóa mỗi file âm thanh về cùng âm lượng có thể loại bỏ thông tin cường độ cần cho bài toán phát hiện bất thường. Không có một quy tắc “càng chuẩn hóa nhiều càng tốt”; phép biến đổi phải giữ lại thông tin cần thiết cho **nhãn và quyết định nghiệp vụ**.

## 4. Batch Normalization chuẩn hóa activation như thế nào?

Xét activation \(z\in\mathbb R^{B\times D}\) của một lớp ẩn trong MLP, với \(B\) là batch size và \(D\) là số đặc trưng. Trong **BatchNorm1d khi train**, đối với đặc trưng \(j\), dùng các mẫu của batch để tính:

\[
\mu_{B,j}=\frac1B\sum_{i=1}^{B}z_{ij},
\quad
v_{B,j}=\frac1B\sum_{i=1}^{B}(z_{ij}-\mu_{B,j})^2,
\]

\[
\hat z_{ij}=\frac{z_{ij}-\mu_{B,j}}{\sqrt{v_{B,j}+\varepsilon}},
\qquad
y_{ij}=\gamma_j\hat z_{ij}+\beta_j.
\]

Trong đó:

- \(\gamma_j\) và \(\beta_j\) là **tham số affine học được** khi bật `affine=True`.
- \(\varepsilon\) là hằng số ổn định số đặt **bên trong căn** theo công thức BatchNorm phổ biến.
- Các thống kê của batch thay đổi khi **thành phần batch** thay đổi.

Với tensor ảnh theo định dạng NCHW có shape `[B,C,H,W]`, `BatchNorm2d(C)` tính mean/variance **theo từng channel** trên tập trục **batch và không gian** `[B,H,W]`. Nó không tính một mean duy nhất cho toàn bộ channel và cũng không chuẩn hóa từng pixel một cách độc lập.

### 4.1. Khi train: thống kê batch; khi eval: thống kê running

Ở cấu hình thông dụng `track_running_stats=True`, BatchNorm:

1. Trong **train**, dùng thống kê từ mini-batch đang đi qua để chuẩn hóa và cập nhật **running mean / running variance**.
2. Trong **eval**, dùng running statistics đã tích lũy, thay vì tính lại từ batch suy luận.

PyTorch cập nhật running mean theo công thức về mặt ý tưởng:

\[
\mu_{\mathrm{run,new}}
=(1-m)\mu_{\mathrm{run,old}}+m\,\mu_B,
\]

trong đó `momentum=m` của BatchNorm (mặc định thường là 0.1) là **trọng số dành cho thống kê batch mới**, **khác ý nghĩa momentum của SGD**. Một số chi tiết cài đặt như cách tính phương sai để chạy thống kê có thể khác giữa ước lượng forward và running variance; vì vậy không nên kỳ vọng hai kết quả train/eval trùng nhau tuyệt đối ngay sau một batch.

**Quan trọng:** nếu `track_running_stats=False`, BatchNorm không dùng running buffers và có thể tiếp tục dựa trên thống kê batch cả trong eval. Đây là một cấu hình đặc biệt; các diễn giải trong bài về hành vi eval ổn định theo batch áp dụng cho **cấu hình mặc định có theo dõi running statistics**.

### 4.2. Tại sao batch quá nhỏ có thể gây vấn đề?

Khi chỉ có rất ít phần tử trên mỗi channel để ước lượng mean/variance trong train, thống kê biến động mạnh hoặc không đủ phần tử để tính phương sai theo yêu cầu của kernel. Với `BatchNorm1d` trên `[1,D]`, PyTorch thường báo lỗi trong training mode vì mỗi channel chỉ có **một giá trị**.

Trong CNN với `[B,C,H,W]`, số phần tử dùng để tính thống kê theo channel là **\(B\times H\times W\)**, nên `B=1` không tự gây lỗi nếu còn đủ phần tử không gian; tuy vậy thống kê có thể khác đáng kể với batch lớn.

**Gradient accumulation không tự làm tăng batch dùng để tính mean/variance của BatchNorm.** Nếu mô hình đi qua nhiều micro-batch rồi mới gọi `optimizer.step()`, BatchNorm vẫn tính thống kê trên **từng micro-batch forward**, trừ khi dùng một phương án chuẩn hóa hoặc đồng bộ khác.

### 4.3. BatchNorm vừa biến đổi activation, vừa có thể tác động regularization

Do thống kê mini-batch thay đổi theo ví dụ được gom chung, BatchNorm có thể tạo một dạng **nhiễu phụ thuộc batch** khi train. Ảnh hưởng này đôi khi có tác dụng điều chuẩn (regularization-like effect), nhưng **BatchNorm không đồng nghĩa với Dropout, weight decay hay data augmentation**. Mục tiêu chính của lớp là biến đổi/điều chỉnh activation để hỗ trợ tối ưu; tác động lên khả năng tổng quát phải được đo riêng.

## 5. LayerNorm: chuẩn hóa trên chiều đặc trưng của từng ví dụ

**Layer Normalization** thường tính mean và variance **trên các chiều cuối đã chỉ định**, riêng cho từng ví dụ hoặc từng token. Với activation \(z_i\in\mathbb R^D\) của mẫu \(i\):

\[
\mu_i=\frac1D\sum_{j=1}^{D}z_{ij},
\quad
v_i=\frac1D\sum_{j=1}^{D}(z_{ij}-\mu_i)^2,
\]

\[
\hat z_{ij}=\frac{z_{ij}-\mu_i}{\sqrt{v_i+\varepsilon}},
\qquad
y_{ij}=\gamma_j\hat z_{ij}+\beta_j.
\]

Đây là **công thức khi chuẩn hóa đúng một chiều đặc trưng \(D\)**. Trong PyTorch, `nn.LayerNorm(normalized_shape=...)` cho phép chuẩn hóa **một hoặc nhiều chiều cuối**; khi chọn các chiều khác nhau, tập phần tử dùng tính mean/variance cũng thay đổi.

Ví dụ:

- Tensor `[B,D]` với `LayerNorm(D)`: thống kê của từng mẫu trên **D đặc trưng**.
- Tensor `[B,T,D]` với `LayerNorm(D)`: thống kê của **từng token** tại vị trí \((b,t)\) trên D đặc trưng, không lấy trung bình qua batch hay qua các token T.
- Tensor `[B,C,H,W]` với `LayerNorm([C,H,W])`: thống kê của **mỗi ảnh** trên cả channel và không gian; không tương đương `BatchNorm2d(C)` hoặc `LayerNorm(C)` áp thẳng vào tensor NCHW.

**LayerNorm không cần running mean/variance trên toàn tập.** Trong cấu hình chuẩn, thống kê được tính từ chính activation của ví dụ hiện tại **cả khi train lẫn eval**; vì thế ít nhạy với batch size hơn BatchNorm và thường thuận tiện cho Transformer, mô hình chuỗi hoặc trường hợp có batch nhỏ.

Tuy vậy, LayerNorm **không thay thế việc fit scaler đầu vào trên train**: với tensor đầu vào có các cột mang ý nghĩa khác nhau, lấy mean/variance chung trên toàn bộ đặc trưng của từng mẫu có thể làm mất quan hệ tuyệt đối giữa các cột mà mô hình cần.

## 6. GroupNorm, InstanceNorm và RMSNorm bổ sung những lựa chọn nào?

### 6.1. GroupNorm

Trong CNN dạng `[B,C,H,W]`, `GroupNorm(G,C)` chia \(C\) channel thành **G nhóm**, đòi hỏi \(C\) chia hết cho \(G\). Với **mỗi mẫu**, GroupNorm tính thống kê trên **các channel thuộc cùng một nhóm và các vị trí không gian**; không dùng chiều batch khi tính mean/variance. Vì vậy, nó là lựa chọn đáng cân nhắc khi batch CNN rất nhỏ hoặc biến thiên nhiều.

Không có định lý cho rằng GroupNorm luôn hơn BatchNorm: nếu batch đủ lớn và running stats ổn định, BatchNorm vẫn có thể rất hiệu quả. Các trường hợp \(G=1\) hoặc \(G=C\) có liên hệ với chuẩn hóa trên toàn nhóm channel hoặc từng channel, nhưng cần xem đúng trục và affine parameter trước khi khẳng định hai module tương đương.

### 6.2. InstanceNorm

`InstanceNorm2d(C)` trên tensor `[B,C,H,W]` thường chuẩn hóa **từng channel của từng ảnh** trên các vị trí không gian `[H,W]`. Cách này có thể hữu ích trong một số bài toán biến đổi phong cách ảnh, nơi thống kê tương phản/cường độ theo từng mẫu cần được điều chỉnh.

Khác BatchNorm, nó **không lấy thống kê qua nhiều ảnh trong batch**. Trong PyTorch, `InstanceNorm2d` có các tùy chọn `affine` và `track_running_stats`; giá trị mặc định và hành vi train/eval của những tùy chọn đó phải được kiểm tra theo phiên bản đang dùng.

### 6.3. RMSNorm

**Root Mean Square Normalization** không trừ mean mà chỉ chia theo root-mean-square của các phần tử trong vùng chuẩn hóa:

\[
\mathrm{RMS}(z)=\sqrt{\frac1D\sum_{j=1}^{D}z_j^2+\varepsilon},
\qquad
\mathrm{RMSNorm}(z)_j=\gamma_j\frac{z_j}{\mathrm{RMS}(z)}.
\]

Vì **không trừ mean**, RMSNorm khác LayerNorm về mặt toán học. Nó thường dùng hệ số \(\gamma\) học được, và cách dùng bias phụ thuộc cấu hình/triển khai. Một số kiến trúc Transformer dùng RMSNorm để tiết kiệm phần tính trung bình và phù hợp với thiết kế tổng thể, nhưng lợi ích thực tế cần đo trong cấu hình và phần cứng tương ứng.

### 6.4. Bảng chọn trục chuẩn hóa

| Lớp | Ví dụ tensor đầu vào | Tập phần tử dùng tính thống kê | Phụ thuộc các mẫu khác trong mini-batch khi train? | Có running stats mặc định để dùng trong eval? |
|---|---|---|---|---|
| `BatchNorm1d(D)` | `[B,D]` | Theo **B** cho từng đặc trưng D | **Có** | **Có** |
| `BatchNorm2d(C)` | `[B,C,H,W]` | Theo **B,H,W** cho từng channel C | **Có** | **Có** |
| `LayerNorm(D)` | `[B,T,D]` | Theo **D** của mỗi token | Không | Không |
| `LayerNorm([C,H,W])` | `[B,C,H,W]` | Theo **C,H,W** của mỗi ảnh | Không | Không |
| `GroupNorm(G,C)` | `[B,C,H,W]` | Channel trong nhóm và **H,W** của từng ảnh | Không | Không |
| `InstanceNorm2d(C)` | `[B,C,H,W]` | Theo **H,W** của từng channel, từng ảnh | Không | **Thường không**, nếu giữ `track_running_stats=False` |
| `RMSNorm(D)` | `[B,T,D]` | RMS trên **D** của mỗi token, không trừ mean | Không | Không |

**Tóm tắt sự khác biệt bản chất:** input scaling sử dụng thống kê đã fit trên **train** theo **đơn vị đặc trưng của dữ liệu nguồn**; các normalization layer có **tập trục và cơ chế thống kê** do kiến trúc quyết định. Chữ “norm” không chỉ định duy nhất phép biến đổi.

## 7. Một ví dụ hai hàng cho thấy BatchNorm và LayerNorm thực sự khác nhau

Giả sử một batch có đúng hai ví dụ, mỗi ví dụ có hai đặc trưng:

\[
Z=\begin{bmatrix}
1&100\\
3&200
\end{bmatrix}.
\]

Để minh họa, tạm bỏ \(\varepsilon\), hệ số affine \(\gamma,\beta\) và giả định dùng phương sai với mẫu số là **số phần tử**.

**Nếu chuẩn hóa theo từng cột qua batch** (trực giác của BatchNorm1d):

- Cột thứ nhất có mean 2, độ lệch chuẩn 1.
- Cột thứ hai có mean 150, độ lệch chuẩn 50.

Kết quả:

\[
\hat Z_{\mathrm{batch}}=
\begin{bmatrix}
-1&-1\\
1&1
\end{bmatrix}.
\]

**Nếu chuẩn hóa theo từng hàng qua chiều đặc trưng** (trực giác của LayerNorm):

- Hàng `[1,100]` có mean 50.5, độ lệch chuẩn 49.5.
- Hàng `[3,200]` có mean 101.5, độ lệch chuẩn 98.5.

Kết quả:

\[
\hat Z_{\mathrm{layer}}=
\begin{bmatrix}
-1&1\\
-1&1
\end{bmatrix}.
\]

Hai phép biến đổi đều tạo ra giá trị chuẩn hóa nhưng **giữ lại/loại bỏ các loại thông tin khác nhau**. Trên dữ liệu nguồn, hai cột còn có thể mang đơn vị hoàn toàn khác nhau; việc dùng LayerNorm trên đúng hai cột đầu vào không mặc nhiên là một phép thay thế hợp lý cho chuẩn hóa từng cột của train.

Đồng thời, ở BatchNorm khi **eval**, kết quả không nhất thiết bằng phép tính BatchNorm trên hai hàng trên: nó dùng **running statistics** đã học từ các batch huấn luyện (nếu bật `track_running_stats=True`).

## 8. Đặt normalization layer ở đâu và kết hợp với regularization ra sao?

### 8.1. Vị trí thường gặp trong MLP và CNN

Một khối thường gặp:

~~~text
Input đã tiền xử lý
        |
Linear / Convolution
        |
BatchNorm / LayerNorm / GroupNorm
        |
ReLU / GELU / SiLU
        |
Khối tiếp theo
~~~

Ví dụ PyTorch:

~~~python
from torch import nn

mlp_block_bn = nn.Sequential(
    nn.Linear(12, 64),
    nn.BatchNorm1d(64),
    nn.ReLU(),
)

cnn_block = nn.Sequential(
    nn.Conv2d(in_channels=3, out_channels=32, kernel_size=3, padding=1),
    nn.BatchNorm2d(32),
    nn.ReLU(),
)
~~~

Đó là **một cấu trúc thông dụng**, không phải luật bắt buộc. Có mạng đặt norm sau activation; có kiến trúc residual/Transformer dùng **Pre-LN** hoặc **Post-LN** với vị trí normalization ở trước hoặc sau nhánh con/kết nối tắt. Việc đổi vị trí normalization có thể thay đổi đường gradient và phân bố activation, nên phải được xem như **thay đổi kiến trúc**, không chỉ thay một siêu tham số.

### 8.2. Normalization khác regularization

**Regularization (điều chuẩn)** là các kỹ thuật nhằm kiểm soát độ phức tạp hoặc hành vi học, hạn chế việc mô hình khớp quá mức dữ liệu huấn luyện. Một số kỹ thuật thường gặp:

- **Weight decay / L2:** giới hạn hoặc tác động lên độ lớn tham số theo quy tắc optimizer.
- **Dropout:** làm rơi ngẫu nhiên một phần activation trong chế độ train, với hành vi khác ở eval.
- **Data augmentation:** mở rộng biến thiên của đầu vào train theo những biến đổi phù hợp nhãn.
- **Early stopping:** chọn checkpoint theo metric validation đã xác định.

Trong khi đó, **input standardization** là phép tiền xử lý theo thang đo và **BatchNorm/LayerNorm** là các phép biến đổi trong mạng, thường nhằm hỗ trợ quá trình tối ưu. BatchNorm có thể tạo hiệu ứng phụ giống regularization do nhiễu thống kê mini-batch, nhưng **không nên đồng nhất với Dropout hoặc weight decay**.

Thực nghiệm cần tách câu hỏi: “normalization có giúp optimizer hoạt động ổn định hơn?” khỏi “mô hình có generalize tốt hơn không?”. Loss train giảm nhanh hơn **không tự đảm bảo** validation/test tốt hơn.

### 8.3. Norm có làm input scaling trở nên thừa?

Không nhất thiết. Một lớp BatchNorm đầu tiên có thể chuẩn hóa activation sau `Linear`, nhưng:

1. **Phép tuyến tính đầu tiên vẫn nhìn thấy dữ liệu gốc** trước BatchNorm; thang/ngoại lệ lớn có thể ảnh hưởng giá trị trung gian, gradient và ổn định số.
2. LayerNorm trên một vector đặc trưng có thể **xóa độ lớn/trung bình giữa các đặc trưng của cùng mẫu**, vốn là tín hiệu quan trọng.
3. Dữ liệu đầu vào có NaN, sai đơn vị, giá trị danh mục hoặc biến thiếu vẫn cần pipeline xử lý thích hợp.
4. Một số kiến trúc tiền huấn luyện yêu cầu **chuẩn hóa đầu vào đúng quy ước** để phân bố khi suy luận khớp phân bố lúc huấn luyện.

Ngược lại, input scaling một lần không giữ activation của các lớp sâu ổn định trước biến đổi trọng số. Hai cơ chế có thể **bổ sung cho nhau**, và mức lợi ích thực tế phải được đo.

## 9. Chọn normalization theo mô hình và loại dữ liệu

| Miền/kiến trúc | Tiền xử lý đầu vào thường cân nhắc | Normalization bên trong mạng | Điểm cần đặc biệt chú ý |
|---|---|---|---|
| **MLP dữ liệu bảng** | Z-score/robust từng cột, mã hóa categorical, xử lý thiếu | BatchNorm1d hoặc LayerNorm nếu có lợi | Batch nhỏ, thống kê giữa các cột và dữ liệu phân bố lệch |
| **CNN cho ảnh** | Đưa RGB về thang phù hợp; mean/std theo channel đúng model | BatchNorm2d; GroupNorm khi batch nhỏ; các lựa chọn theo kiến trúc | Cấu hình pretrained, khác biệt train/eval, augmentation |
| **Âm thanh** | Waveform scaling, chuẩn hóa log-mel hoặc thống kê train | BatchNorm/LayerNorm/GroupNorm theo encoder | Độ lớn tín hiệu có thể chính là thông tin cần dự đoán; frame padding |
| **Văn bản / Transformer** | Tokenization, embedding theo model; không z-score ID token | LayerNorm hoặc RMSNorm thường gặp | Normalization trên chiều hidden, không thay attention mask |
| **Chuỗi thời gian** | Scaling theo train hoặc rolling stats chỉ dùng lịch sử hợp lệ | LayerNorm, BatchNorm1d hoặc norm của kiến trúc | Điểm cắt thời gian, phân bố thay đổi, chiều `[B,T,D]` |
| **Mạng đồ thị (GNN)** | Chuẩn hóa thuộc tính nút/cạnh chỉ từ dữ liệu cho phép | GraphNorm/LayerNorm/BatchNorm theo thiết kế GNN | Cấp nút/đồ thị, sampling láng giềng, rò rỉ xuyên cạnh thời gian |
| **Mô hình đa phương thức** | Tiền xử lý riêng cho ảnh, âm thanh, văn bản, numeric | Norm theo từng encoder và lớp fusion | Không áp một scaler số lên mọi loại tín hiệu |

### 9.1. Ảnh và mô hình tiền huấn luyện

Một CNN tiền huấn luyện có thể yêu cầu đầu vào nằm trong miền cụ thể, chẳng hạn RGB chuyển sang float rồi chuẩn hóa theo **mean/std quy định của checkpoint**. Nếu dùng checkpoint có thống kê tiền huấn luyện đã biết, việc sử dụng **đúng thống kê cố định theo hướng dẫn của mô hình** thường là hợp lý; không nhất thiết phải tự fit lại từ tập train mới.

Nhưng không được **tính lại thống kê từ test** vì muốn mô hình “hợp ảnh kiểm thử hơn” rồi báo kết quả như đánh giá độc lập. Khi thay thống kê đầu vào so với lúc pretrain, cần kiểm định tác động và ghi rõ pipeline.

### 9.2. Văn bản: token ID không phải biến số liên tục

Token ID 123 và 124 không có nghĩa là hai từ “cách nhau một đơn vị” theo một đại lượng đo. Không z-score token ID như một cột đo nhiệt độ. Các Transformer thường ánh xạ token thành embedding có số chiều \(D\), rồi áp LayerNorm/RMSNorm ở các vị trí được định nghĩa trong kiến trúc.

Với tensor `[B,T,D]`, `LayerNorm(D)` chuẩn hóa **D chiều của từng token**. Việc này **không tự ngăn attention nhìn vào padding**; attention mask và các quy tắc xử lý chiều dài vẫn phải đúng. Đối với batch có padding hoặc chiều dài chuỗi thay đổi, cần kiểm soát cả cách tính loss và thống kê theo trục thời gian nếu dùng một loại norm phụ thuộc batch.

### 9.3. Chuỗi thời gian: “chuẩn hóa riêng cửa sổ” không phải lúc nào cũng hợp

Nếu dự đoán được thực hiện vào cuối một cửa sổ quan sát, chuẩn hóa theo thống kê **cửa sổ đã hoàn tất** có thể là một phép biến đổi causal hợp lệ. Tuy nhiên, nó có thể làm mất **mức nền tuyệt đối** (ví dụ nhiệt độ quá cao) và làm thay đổi ý nghĩa giữa các mốc. Nếu mô hình muốn học quy luật trên mức tuyệt đối, có thể dùng scaler fit trên train hoặc đưa thêm đặc trưng mức nền đã biết.

Phép biến đổi đúng về thời gian vẫn có thể không đúng về **ngữ nghĩa nhãn**. Cần chứng minh thống kê được phép biết và những thông tin bị loại bỏ không cần thiết cho dự đoán.

### 9.4. Đồ thị: cần rõ đơn vị và chế độ suy luận

Trong GNN, một node có thể có vector thuộc tính, còn một đồ thị có nhiều node. Nếu tính mean/std trên **toàn bộ nút của đồ thị bao gồm dữ liệu đánh giá**, đây có thể là một dạng dùng thông tin không phù hợp trong **đánh giá inductive** (mô hình phải tổng quát đến đồ thị chưa gặp). Trong **thiết lập transductive**, một phần cấu trúc và thuộc tính không nhãn có thể được phép nhìn theo đặc tả.

Do đó, không khẳng định mọi phép chuẩn hóa xuyên nút đều là leakage; phải xác định **những thông tin được phép truy cập khi triển khai** và ranh giới train/validation/test của bài toán nút, cạnh hoặc đồ thị.

## 10. Ví dụ PyTorch: phép thử chéo input scaling × normalization layer

Thí nghiệm tạo dữ liệu **tổng hợp** với sáu cột đầu vào có thang số học khác nhau. Ta kiểm tra **sáu cấu hình**:

- Không input scaling và không normalization layer.
- Có input scaling và không normalization layer.
- Không input scaling + BatchNorm.
- Có input scaling + BatchNorm.
- Không input scaling + LayerNorm.
- Có input scaling + LayerNorm.

Các ví dụ chỉ minh họa quy trình; không có kết quả số được giả định trước. Vì sao cần phép thử chéo? Nếu chỉ so **“không scaler, không BatchNorm”** với **“có scaler, có BatchNorm”**, ta đã đổi **hai yếu tố đồng thời**, không biết cải thiện đến từ đâu.

### 10.1. Tạo dữ liệu và fit scaler từ train

Mỗi mẫu có sáu biến số, nhãn liên tục được sinh từ một hàm phi tuyến. Các biến có trung bình và thang khác nhau để mô phỏng các cột mang đơn vị không đồng nhất.

~~~python
import copy
import torch
from torch import nn

generator = torch.Generator().manual_seed(2026)
n, d = 1800, 6

# z là các yếu tố tiềm ẩn; X là đầu vào có thang không đồng nhất.
z = torch.randn(n, d, generator=generator)
true_scales = torch.tensor([1.2, 18.0, 0.2, 30.0, 5.0, 50.0])
true_centers = torch.tensor([8.0, 25.0, 1.3, 700.0, -10.0, 100.0])
X = z * true_scales + true_centers

noise = 0.15 * torch.randn(n, generator=generator)
Y = (
    0.7 * torch.sin(z[:, 0])
    + 0.4 * z[:, 1] * z[:, 2]
    + 0.25 * z[:, 3].square()
    - 0.35 * z[:, 4]
    + 0.2 * z[:, 5]
    + noise
).unsqueeze(1)  # [1800, 1]

# Mẫu được tạo độc lập; tách trước khi fit bất kỳ thống kê nào.
X_train, X_val, X_test = X[:1200], X[1200:1500], X[1500:]
Y_train, Y_val, Y_test = Y[:1200], Y[1200:1500], Y[1500:]

train_mu = X_train.mean(dim=0, keepdim=True)
train_std = X_train.std(dim=0, correction=0, keepdim=True).clamp_min(1e-6)

def scale_x(inputs):
    return (inputs - train_mu) / train_std

X_train_s = scale_x(X_train)
X_val_s = scale_x(X_val)
X_test_s = scale_x(X_test)

assert X_train_s.shape == (1200, 6)
assert Y_val.shape == (300, 1)
~~~

Ở đây `true_scales` và `true_centers` chỉ dùng để **sinh dữ liệu tổng hợp**, không được truyền làm tham số scaler cho mô hình. Trong dữ liệu thực, không có các biến “đúng” này; `train_mu` và `train_std` là thống kê ước lượng từ train và dùng để chuẩn hóa cả ba tập.

Đây là bài toán các mẫu được sinh độc lập nên việc chia theo chỉ số chỉ có mục đích mô phỏng. Với dữ liệu thời gian hoặc nhiều mẫu cùng một thực thể, phải đổi cách chia thành **time split/group split** trước khi fit scaler.

### 10.2. Tạo ba kiến trúc có cùng kích thước phần học

~~~python
def make_model(norm_kind: str):
    layers = [nn.Linear(6, 64)]
    if norm_kind == "batch":
        layers.append(nn.BatchNorm1d(64))
    elif norm_kind == "layer":
        layers.append(nn.LayerNorm(64))
    elif norm_kind != "none":
        raise ValueError("norm_kind phải là none, batch hoặc layer")

    layers.extend([nn.ReLU(), nn.Linear(64, 32)])
    if norm_kind == "batch":
        layers.append(nn.BatchNorm1d(32))
    elif norm_kind == "layer":
        layers.append(nn.LayerNorm(32))

    layers.extend([nn.ReLU(), nn.Linear(32, 1)])
    return nn.Sequential(*layers)

configs = [
    (False, "none"),
    (True, "none"),
    (False, "batch"),
    (True, "batch"),
    (False, "layer"),
    (True, "layer"),
]
~~~

Số lớp Linear và số neuron ẩn như nhau, nhưng cấu hình BatchNorm/LayerNorm có **thêm các tham số affine \(\gamma,\beta\)** và các phép tính chuẩn hóa. Đây là một so sánh **theo cấu hình kiến trúc**, chưa cô lập hoàn toàn tác động của phép chuẩn hóa khỏi số tham số hay chi phí tính toán.

### 10.3. Huấn luyện và chọn checkpoint bằng validation

~~~python
def fit_variant(use_scaler: bool, norm_kind: str, seed: int = 37):
    # Cùng seed khởi tạo tham số và xáo trộn theo mỗi cấu hình.
    torch.manual_seed(seed)
    model = make_model(norm_kind)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3, weight_decay=1e-4
    )
    loss_fn = nn.MSELoss()
    batch_rng = torch.Generator().manual_seed(500 + seed)

    xtr = X_train_s if use_scaler else X_train
    xva = X_val_s if use_scaler else X_val

    best_val_mae = float("inf")
    best_state = None
    best_epoch = None
    history = []

    for epoch in range(80):
        model.train()
        for ids in torch.randperm(
            len(xtr), generator=batch_rng
        ).split(64):
            prediction = model(xtr[ids])  # [B, 1]
            loss = loss_fn(prediction, Y_train[ids])
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        # Bắt buộc chuyển eval để BatchNorm dùng running stats.
        model.eval()
        with torch.no_grad():
            val_pred = model(xva)
            val_mae = (val_pred - Y_val).abs().mean().item()
        history.append(val_mae)

        if val_mae < best_val_mae:
            best_val_mae = val_mae
            best_state = copy.deepcopy(model.state_dict())
            best_epoch = epoch + 1

    assert best_state is not None
    model.load_state_dict(best_state)  # Gồm tham số và BN buffers.
    model.eval()
    return {
        "model": model,
        "scaled": use_scaler,
        "norm": norm_kind,
        "val_mae": best_val_mae,
        "best_epoch": best_epoch,
        "history": history,
    }

results = []
for use_scaler, norm_kind in configs:
    item = fit_variant(use_scaler, norm_kind)
    results.append(item)
    print(
        "scaler:", use_scaler,
        "norm:", norm_kind,
        "best validation MAE:", round(item["val_mae"], 4),
        "epoch:", item["best_epoch"],
    )
~~~

Vòng lặp này dùng **một seed**, cùng optimizer, batch size và số epoch cho các cấu hình. Mini-batch cuối có 48 ví dụ vì 1.200 không chia hết cho 64, nên BatchNorm1d vẫn có nhiều hơn một phần tử cho mỗi channel khi train.

Do dữ liệu được sinh ngẫu nhiên và các thang đo khá khác nhau, **không khẳng định trước** cấu hình nào tốt nhất. Trong một nghiên cứu nghiêm túc, nên chạy nhiều seed và có thể cấp ngân sách tune learning rate tương đương; BatchNorm/LayerNorm có thể cần LR phù hợp khác MLP không norm.

### 10.4. Chọn bằng validation, báo test của cấu hình đã chốt

~~~python
best = min(results, key=lambda item: item["val_mae"])
model = best["model"]

# Dùng lại đúng scaler đã fit trên TRAIN nếu cấu hình chọn có scaler.
test_inputs = X_test_s if best["scaled"] else X_test

model.eval()
with torch.no_grad():
    predictions = model(test_inputs)
    test_mae = (predictions - Y_test).abs().mean().item()
    test_rmse = (
        (predictions - Y_test).square().mean().sqrt().item()
    )

print(
    "Chọn theo validation:",
    {"scaled": best["scaled"], "norm": best["norm"]},
)
print("Test MAE:", round(test_mae, 4))
print("Test RMSE:", round(test_rmse, 4))
~~~

Trong thí nghiệm này, nhãn chưa bị chuẩn hóa nên MAE/RMSE tính trực tiếp theo thang nhãn tổng hợp. Nếu bài toán thật dùng **nhãn chuẩn hóa**, phải hoàn nguyên dự đoán trước khi báo MAE/RMSE theo đơn vị nghiệp vụ.

**Lưu ý:** không đánh giá tất cả biến thể trên test rồi lấy biến thể có test tốt nhất. Điều đó khiến test tham gia lựa chọn. Ở đây ta chọn **duy nhất bằng validation** và sau đó mới báo test.

## 11. Kiểm tra sự khác nhau giữa BatchNorm train và eval

Một trong những lỗi triển khai thường gặp là cho rằng `torch.no_grad()` tự chuyển BatchNorm sang dùng running statistics. Thực tế:

- **`model.train()`** đặt các module như BatchNorm/Dropout vào chế độ huấn luyện. BatchNorm có thể cập nhật running statistics **ngay cả khi forward nằm trong `torch.no_grad()`**.
- **`model.eval()`** đặt chúng vào chế độ đánh giá; BatchNorm với `track_running_stats=True` dùng running buffers và thường không cập nhật chúng.
- **`torch.no_grad()`** tắt ghi nhận đồ thị autograd trong phạm vi mã; nó **không tự đổi** chế độ `train()`/`eval()` của module.
- **`model.eval()` không tự tắt autograd**. Muốn suy luận tiết kiệm bộ nhớ, thường kết hợp `model.eval()` với `torch.no_grad()` hoặc `torch.inference_mode()` khi phù hợp.

### Ví dụ: cùng một phần tử trong hai batch suy luận

~~~python
import torch
from torch import nn

torch.manual_seed(11)
bn = nn.BatchNorm1d(3)

# Tạo running statistics giả định từ dữ liệu train.
bn.train()
with torch.no_grad():
    for _ in range(12):
        training_batch = torch.randn(16, 3) * 2 + 4
        bn(training_batch)

running_before = bn.running_mean.detach().clone()

# Ở eval mặc định, cùng một ví dụ được chuẩn hóa bằng
# cùng running statistics, dù đặt cạnh ví dụ khác.
bn.eval()
sample = torch.tensor([[2.0, 4.0, 6.0]])
other_samples = torch.randn(7, 3) * 10

with torch.no_grad():
    alone = bn(sample)
    together = bn(torch.cat([sample, other_samples], dim=0))[:1]

print("Eval, chạy một mẫu:", alone)
print("Eval, cùng mẫu ở batch lớn:", together)
print("Hai kết quả gần bằng nhau:",
      torch.allclose(alone, together, atol=1e-5, rtol=1e-5))
print("Running mean giữ nguyên:",
      torch.equal(running_before, bn.running_mean))
~~~

Đây là hành vi kỳ vọng của **BatchNorm có running statistics ở eval**, trong giới hạn sai số số học thông thường. Nếu quên `eval()` và đưa `sample` một mình vào `BatchNorm1d` ở train mode, bạn có thể nhận lỗi vì không đủ giá trị trên mỗi channel để ước lượng thống kê batch. Nếu thay `sample` bằng một batch đủ lớn, kết quả train có thể **phụ thuộc các phần tử đi cùng batch**.

Trong thí nghiệm này, `torch.no_grad()` bao quanh vòng train giả lập **không ngăn running statistics thay đổi**. Nó chỉ ngăn việc lưu đồ thị gradient, minh họa vì sao hai khái niệm không được đánh đồng.

### 11.1. Fine-tuning và “đóng băng BatchNorm”

Khi fine-tune một encoder tiền huấn luyện trên dataset nhỏ, đôi khi người ta muốn **giữ nguyên running statistics của BatchNorm**. Không nên hiểu “freeze” là chỉ đặt `requires_grad=False` cho các tham số \(\gamma,\beta\):

- **Không cập nhật \(\gamma,\beta\)** là một quyết định về gradient/optimizer.
- **Không cập nhật running mean/variance** là một quyết định về **training mode** của module.

Hai quyết định có thể tách biệt. Ví dụ, muốn đóng băng running statistics nhưng vẫn học một số tham số khác, cần điều khiển `.eval()` cho **các BatchNorm cụ thể** vào thời điểm thích hợp; chú ý rằng gọi `model.train()` sau đó có thể đặt lại các BatchNorm về training mode.

Nếu dùng `model.eval()` cho **toàn bộ model** trong lúc fine-tuning để “đóng băng BN”, Dropout và các module phụ thuộc mode khác cũng bị đổi hành vi. Đây có thể là lựa chọn có chủ ý nhưng cần được ghi rõ và kiểm chứng, không mặc định đúng cho mọi kiến trúc.

### 11.2. Triển khai phải lưu cả scaler và trạng thái norm

Với dữ liệu đầu vào có scaler, hệ thống triển khai cần lưu **đúng tham số biến đổi đầu vào** (mean/std, min/max, chính sách impute, thứ tự cột, phiên bản đơn vị…) cùng model. Riêng state của BatchNorm (running mean, running variance và bộ đếm batch, nếu có) thường được lưu trong **`model.state_dict()`**.

Nếu chỉ lưu trọng số Linear mà bỏ running buffers, BatchNorm trong eval có thể dùng thống kê chưa phù hợp. Nếu chỉ lưu model mà không lưu scaler, đầu vào phục vụ có thể được biến đổi theo cách khác với lúc train. Cả hai đều gây **train–serving skew**.

## 12. Cách đánh giá thực nghiệm để phân biệt nguyên nhân

Một bảng so sánh có ích cần tách **mức tiền xử lý**, **loại normalization trong mạng** và **thước đo kết quả**:

| Cấu hình | Scaler đầu vào | Norm trong MLP | Validation MAE | Test MAE sau chọn | Thời gian / bước |
|---|---|---|---|---|---|
| A | Không | Không | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |
| B | Z-score train | Không | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |
| C | Không | BatchNorm1d | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |
| D | Z-score train | BatchNorm1d | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |
| E | Không | LayerNorm | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |
| F | Z-score train | LayerNorm | Đo thực tế | Chỉ mô hình được chọn | Đo thực tế |

**Không điền số kết quả trước khi chạy.** Các cấu hình có thể khác số tham số affine, hiệu suất kernel và độ nhạy learning rate. Khi nghiên cứu sâu hơn, nên kiểm soát hoặc báo:

1. **Cùng split** và cùng định nghĩa nhãn, không để scaler nhìn thấy validation/test.
2. **Cùng kiến trúc phần học**, batch size, optimizer, số bước và seed trong thử nghiệm cô lập; bổ sung ngân sách tune phù hợp cho từng cấu hình nếu so chất lượng tốt nhất.
3. **Đo metric có ý nghĩa**: MAE/RMSE với hồi quy, F1/AP cho phân loại mất cân bằng, IoU cho segmentation, cùng metric theo nhóm và thời gian.
4. **Ghi chế độ train/eval** và batch size thực tế; khi so BatchNorm cần xem cả thống kê batch, running statistics và hành vi suy luận với batch nhỏ.
5. **Đo hiệu quả**: thời gian đến một mức loss/metric, bộ nhớ đỉnh, throughput. Kết quả về tốc độ cần đo cùng phần cứng, dtype và backend.
6. **Chạy nhiều seed**, báo trung bình và độ biến thiên nếu chênh lệch nhỏ, đặc biệt với tập dữ liệu hạn chế.

### 12.1. Vì sao không chỉ nhìn train loss?

Giả sử mô hình D dùng scaler + BatchNorm đạt train MSE thấp hơn A, nhưng validation MAE cao hơn. Không thể tuyên bố D tốt hơn chỉ dựa vào train loss. Có thể D khớp dữ liệu train nhiều hơn, learning rate/decay chưa phù hợp, running stats lệch hay validation thuộc phân bố khác. Cần xem metric trên tập ngoài train và kiểm tra chất lượng dữ liệu.

Ngược lại, mô hình B chỉ dùng input scaling mà đạt hiệu quả tốt không có nghĩa BatchNorm/LayerNorm “không có ích nói chung”. Kết luận chỉ có phạm vi **dataset, mạng, ngân sách tối ưu và thiết lập đánh giá** của thí nghiệm ấy.

### 12.2. Kiểm tra drift trong quá trình phục vụ

Giả sử scaler train có mean nhiệt độ 30°C, nhưng qua mùa hè dữ liệu phục vụ thường quanh 45°C. Điều này tạo ra giá trị z-score dương lớn hơn so với train. Không được tự ý **cập nhật mean/std trên từng batch test** rồi so kết quả với benchmark cũ như không có thay đổi gì.

Quy trình vận hành phù hợp thường gồm **theo dõi phân bố đầu vào**, kiểm tra tỷ lệ giá trị ngoài miền train, số giá trị thiếu và hiệu năng theo thời gian. Nếu cần cập nhật scaler hoặc running stats, phải xem đó là **một phiên bản pipeline/model mới** hoặc một cơ chế thích nghi được khai báo rõ, được đánh giá trên dữ liệu/điều kiện hợp lệ, chứ không âm thầm chỉnh theo tập kiểm thử.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra/hướng xử lý |
|---|---|---|
| Validation tốt bất thường | Scaler fit trên toàn bộ tập; chọn transform theo test | Kiểm tra chia dữ liệu trước, `fit` chỉ trên train/fold |
| Online kém hơn offline | Sai thứ tự cột, đơn vị, scaler chưa lưu, BatchNorm đang train mode | So cùng một mẫu đi qua hai pipeline; kiểm tra `eval()` |
| BatchNorm báo lỗi ở batch size 1 | Mỗi channel thiếu số phần tử để tính thống kê trong train | Dùng batch train đủ lớn, GroupNorm/LayerNorm hoặc thiết kế lại |
| Train ổn, eval kém rõ rệt | Running stats không đại diện, rất ít batch, augmentation lệch | Kiểm tra `running_mean/var`, chế độ module, dữ liệu train/eval |
| Cùng mẫu cho dự đoán khác nhau theo batch | BatchNorm đang train hoặc cấu hình không theo dõi running stats | Kiểm tra `model.training` và `track_running_stats` |
| LayerNorm áp nhầm chiều cho ảnh | Tensor NCHW nhưng `LayerNorm(C)` mong C là chiều cuối | Xem `normalized_shape`, định dạng channels-last hoặc dùng norm phù hợp |
| Dữ liệu đầu vào có NaN và loss thành NaN | Scaler không tự xử lý missing values | Impute/mask theo chính sách fit trên train |
| Sai số quá lớn ở dữ liệu phục vụ | Giá trị ngoài miền train, distribution shift, clipping sai | Theo dõi drift, dữ liệu ngoại lệ, thử nghiệm cập nhật |
| Dùng scaler riêng trên từng mẫu khiến mất dấu hiệu | Chuẩn hóa per-sample đã xóa mức tuyệt đối | Xem mục tiêu nghiệp vụ, thử scaler train hoặc thêm đặc trưng nền |
| Model vẫn quá khớp dù có BatchNorm | Norm không thay thế regularization và dữ liệu chất lượng | Thử regularization có kiểm soát, augmentation, early stopping |
| Gradient accumulation không cải thiện BN | BN vẫn nhìn từng micro-batch forward | Kiểm tra micro-batch thực, cân nhắc GroupNorm/LayerNorm/SyncBN |
| Tính `mean/std` trên tensor chứa padding | Token/frame đệm bị xem như dữ liệu thật | Dùng mask khi tính thống kê nếu cần, kiểm tra reduction và chiều |

### Checklist debug theo thứ tự

1. **Xem shape và đơn vị của từng đặc trưng** trước và sau preprocessing.
2. **Kiểm tra scaler** được fit ở đâu, dữ liệu nào được phép nhìn và có lưu cùng phiên bản model không.
3. **Kiểm tra shape tensor** trước norm; ghi rõ những trục mà mean/variance sẽ được lấy.
4. **Xác nhận training mode** của BatchNorm/Dropout lúc train, validation và suy luận.
5. **Theo dõi thống kê**: phân bố dữ liệu đầu vào, activation trước/sau norm, running buffers, gradient.
6. **So train và validation trên cùng metric**, cùng cách xử lý nhãn, không chọn cấu hình dựa vào test.
7. Nếu còn nghi vấn, chạy phép **so sánh có/không từng thành phần** (ablation) và nhiều seed.

## 14. Bài tập thực hành

### Bài A — Chuẩn hóa theo thống kê train

Một đặc trưng nhiệt độ trong train có 5 giá trị: **20, 25, 30, 35, 40°C**. Validation có một giá trị **45°C**.

1. Tính mean và **độ lệch chuẩn với mẫu số \(N\)** trên train.
2. Tính z-score của giá trị 45°C theo thống kê train.
3. Tính min–max scaling của 45°C theo min và max train.
4. Giải thích vì sao không được tính lại min/max từ train cộng validation rồi công bố đánh giá như thể độc lập.

### Bài B — BatchNorm và LayerNorm không tương đương

Một tensor hai mẫu, hai đặc trưng có giá trị:

~~~text
[[1, 100],
 [3, 200]]
~~~

Hãy tính mean và độ lệch chuẩn theo **cột qua batch** và theo **hàng qua đặc trưng**. Bỏ epsilon và affine, nêu hai ma trận chuẩn hóa. Chỉ ra phép tính nào mô tả BatchNorm1d khi train và phép nào mô tả LayerNorm(2).

### Bài C — Chọn chiều và loại norm cho ảnh

Một CNN có tensor activation `[4,16,8,8]` theo định dạng NCHW.

1. Với `BatchNorm2d(16)`, mỗi channel có bao nhiêu phần tử dùng ước lượng thống kê khi train?
2. Với `GroupNorm(4,16)`, mỗi nhóm của **một ảnh** có bao nhiêu phần tử?
3. Nếu batch size giảm xuống 1, vì sao GroupNorm thường ít phụ thuộc kích thước batch hơn BatchNorm?
4. `LayerNorm(16)` có áp trực tiếp đúng chiều channel của tensor NCHW này không?

### Bài D — Train/eval và BN trong triển khai

Một nhóm sử dụng `BatchNorm1d(64)` sau một lớp Linear. Khi test, họ viết:

~~~python
with torch.no_grad():
    pred = model(test_inputs)
~~~

Nhưng họ quên gọi `model.eval()`. Khi dự đoán từng mẫu một, chương trình báo lỗi hoặc cho kết quả phụ thuộc batch.

1. Vì sao `no_grad()` chưa giải quyết vấn đề?
2. Nếu BatchNorm có `track_running_stats=True`, lệnh nào thường cần gọi trước khi test?
3. Có thể bỏ scaler đầu vào chỉ vì mạng đã có BatchNorm không?

### Bài E — Chuỗi thời gian và tính đúng thời điểm

Một nhà máy muốn dự đoán sự cố máy vào **06:00 ngày 10/03**, dựa trên cảm biến đến 06:00. Nhóm phát triển chuẩn hóa mỗi máy bằng mean/std tính từ **toàn bộ dữ liệu tháng 03**, trong đó có dữ liệu ngày 11–31/03.

1. Vì sao đây là một thiết kế có thể gây rò rỉ?
2. Đề xuất hai cách tạo đặc trưng chuẩn hóa chỉ sử dụng thông tin có sẵn trước 06:00 ngày 10/03.
3. Nếu mức nhiệt độ tuyệt đối là tín hiệu hỏng máy, rủi ro khi chuẩn hóa mỗi cửa sổ về mean 0 là gì?

### Bài F — Thiết kế thí nghiệm ablation

Một báo cáo so mô hình A **không scaler, không normalization layer** và mô hình B **có z-score và BatchNorm**, rồi kết luận “BatchNorm giúp giảm validation loss 20%”.

1. Vì sao kết luận về riêng BatchNorm chưa được chứng minh?
2. Hãy đề xuất các cấu hình tối thiểu để tách hiệu ứng scaler và BatchNorm.
3. Nêu ít nhất ba yếu tố cần giữ cố định hoặc công bố khi đánh giá.

## 15. Tự đối chiếu kết quả bài tập

**Bài A:** mean train bằng 30°C. Phương sai với mẫu số \(N=5\) là:

\[
v=\frac{(20-30)^2+(25-30)^2+(30-30)^2
+(35-30)^2+(40-30)^2}{5}
=\frac{250}{5}=50.
\]

Độ lệch chuẩn \(s=\sqrt{50}\approx7.071\), z-score của 45°C là \(15/\sqrt{50}\approx2.121\). Min–max train là [20,40], nên \((45-20)/(40-20)=1.25\), **vượt 1 là hợp lệ** cho giá trị ngoài miền train. Thêm validation vào lúc fit là đưa thông tin đánh giá vào thống kê tiền xử lý, làm benchmark mất tính độc lập.

**Bài B:** theo cột, mean `[2,150]`, độ lệch chuẩn `[1,50]`; kết quả là `[[-1,-1],[1,1]]` (trực giác BatchNorm train). Theo hàng, mean `[50.5,101.5]`, độ lệch chuẩn `[49.5,98.5]`; kết quả là `[[-1,1],[-1,1]]` (trực giác LayerNorm). BatchNorm eval với running stats có thể cho kết quả khác.

**Bài C:** BatchNorm2d mỗi channel có \(4\times8\times8=256\) phần tử thống kê. GroupNorm với 4 nhóm trên 16 channel có 4 channel/nhóm; mỗi nhóm **trong một ảnh** gồm \(4\times8\times8=256\) phần tử. GroupNorm không tính mean/variance bằng cách trộn nhiều ảnh; BatchNorm có dùng chiều batch. `LayerNorm(16)` mong **chiều cuối là 16**, nhưng chiều cuối của NCHW là 8, vì vậy **không áp trực tiếp được** vào tensor này để chuẩn hóa channel; cần thiết kế normalized_shape hoặc đổi layout cho phù hợp.

**Bài D:** `no_grad()` tắt autograd nhưng không đổi training mode; BatchNorm có thể tiếp tục tính thống kê batch và cập nhật running buffers. Với cấu hình thông dụng, gọi `model.eval()` rồi kết hợp `torch.no_grad()` hoặc `torch.inference_mode()` khi suy luận. BatchNorm **không tự thay thế scaler đầu vào**; phải đánh giá cùng yêu cầu thang đo và pipeline dữ liệu.

**Bài E:** tại 06:00 ngày 10/03, thống kê từ ngày 11–31/03 chưa có nên phép biến đổi dùng thông tin tương lai. Có thể (1) fit scaler trên giai đoạn train trước thời điểm đánh giá và giữ cố định, hoặc (2) tính rolling mean/std từ **cửa sổ lịch sử đã thực sự sẵn có trước 06:00**. Cả hai phải kiểm tra `available_at`. Chuẩn hóa từng cửa sổ có thể làm mất mức nhiệt độ tuyệt đối; nếu đó là tín hiệu dự báo, nên lưu thêm mức nền/đại lượng gốc đã biết hoặc dùng scaler train thích hợp.

**Bài F:** A và B khác **hai thành phần**, nên không biết thành phần nào tạo lợi ích. Phép thử tối thiểu gồm `(không scaler, không BN)`, `(có scaler, không BN)`, `(không scaler, có BN)`, `(có scaler, có BN)`. Cần giữ hoặc báo split, khởi tạo/seed, kiến trúc phần học, batch size, LR, ngân sách huấn luyện, metric và chế độ train/eval; test chỉ dùng sau khi chốt bằng validation.

## 16. Ghi nhớ

- **Input scaling** là tiền xử lý dữ liệu nguồn, thường **fit từ train** và áp dụng cùng phép biến đổi cho validation/test/suy luận. Các lựa chọn gồm z-score, min–max, robust và biến đổi theo ngữ nghĩa dữ liệu.
- **BatchNorm** chuẩn hóa activation theo **batch và các chiều phù hợp**, dùng thống kê batch trong train và thường dùng running statistics trong eval. Batch nhỏ và sai `train()`/`eval()` là rủi ro thực tế.
- **LayerNorm** chuẩn hóa **các chiều cuối được chỉ định của từng mẫu/token**, thường không phụ thuộc phần tử khác trong batch hay running stats. GroupNorm, InstanceNorm và RMSNorm có trục/cách tính riêng.
- **Normalization không đồng nghĩa regularization**. Nó có thể ảnh hưởng tối ưu và đôi khi tạo hiệu ứng điều chuẩn, nhưng không thay thế tự động weight decay, Dropout, augmentation hoặc đánh giá tổng quát.
- **Một lớp norm nội bộ không tự loại bỏ nhu cầu tiền xử lý đầu vào.** Một scaler tốt cũng không bảo đảm activation của mọi lớp sâu được chuẩn hóa.
- **Tránh leakage và train–serving skew:** đặt ranh giới train trước khi fit thống kê, lưu scaler và các trạng thái norm cần thiết, dùng đúng chế độ suy luận.
- **Lựa chọn dựa trên thực nghiệm:** so các cấu hình có/không scaler và có/không norm, kiểm soát dữ liệu, ngân sách, batch, learning rate, đánh giá bằng metric có ý nghĩa trên validation/test.

Hiểu rõ **chuẩn hóa cái gì, theo trục nào, tính thống kê từ dữ liệu nào và dùng thống kê ấy ở thời điểm nào** là nền tảng để xây mạng nơ-ron vừa tối ưu ổn định, vừa đánh giá đáng tin cậy trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
