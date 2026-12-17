# Dùng mô hình cây hoặc boosting khi có đặc trưng phù hợp

## Mục tiêu học tập

Một nhóm vận hành cần dự báo số yêu cầu đặt thuê hợp lệ trong **bốn tuần tới** để bố trí nhân sự, cân nhắc công suất và dự kiến nhu cầu. Họ có lịch khuyến mại đã được lên kế hoạch, tín hiệu mùa vụ và lịch sử booking. Một đồng nghiệp đề xuất **decision tree**; người khác đề xuất **gradient boosting** vì mô hình có thể học quan hệ phi tuyến. Câu hỏi đúng không phải “thuật toán nào mạnh nhất?” mà là:

> **Tại thời điểm ra dự báo, ta thực sự biết những đặc trưng nào?** Khi so sánh công bằng theo thời gian, mô hình cây hoặc boosting có tạo giá trị vượt một baseline đơn giản và đủ đáng tin để đưa vào quyết định hay không?

Bài học nằm trong chương **Dự báo** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trọng tâm là **khi nào nên dùng mô hình cây hoặc boosting vì có đặc trưng phù hợp**, cùng cách đánh giá, triển khai và hiểu giới hạn của chúng.

Sau bài này, người học có thể:

1. Xác định đúng **target, grain, forecast origin, horizon, cadence, đơn vị và thông tin đã biết tại thời điểm dự báo**.
2. Phân biệt các đặc trưng **biết chắc từ tương lai** (lịch, khuyến mại đã được xác nhận) với đặc trưng **chỉ biết sau khi tương lai xảy ra** (booking thực tế, giá thanh toán thực, nhân sự xử lý thực).
3. Hiểu cơ chế **decision tree** và **gradient boosting** cho hồi quy; giải thích tại sao chúng có thể học ngưỡng, tương tác, hiệu ứng không tuyến tính nhưng **không tự suy tương lai**.
4. Xây đặc trưng từ lịch sử không rò rỉ: **lag**, **rolling statistics**, mùa vụ, ngày lễ, trạng thái promotion, price/supply/capacity đã biết và các biến có độ trễ ghi nhận.
5. Phân biệt chiến lược **recursive**, **direct multi-horizon**, **multi-output** và cách chọn theo tình huống.
6. Tính thủ công baseline trên ví dụ **24 tuần giả định**, gồm **seasonal naive MAE validation 11 booking/tuần** và **MAE test 7 booking/tuần**, đồng thời minh họa tác dụng của kế hoạch khuyến mại đã biết.
7. Dùng Python/scikit-learn cho **decision tree**, **histogram gradient boosting**, dự báo trực tiếp 1–4 tuần, **rolling-origin backtest**, huấn luyện lại và so với baseline.
8. Áp dụng **MAE, RMSE, WAPE, MASE, bias, metric theo horizon**, cùng guardrail và cách báo bất định, không đánh giá chỉ bằng một con số.
9. Nhận biết rủi ro **look-ahead leakage, target leakage, lỗi feature availability, concept drift, regime change, outlier, cold-start, target định nghĩa thay đổi và chuỗi ngắn**.
10. Đưa ra quyết định có căn cứ: chọn mô hình cây/boosting, baseline đơn giản, hay cần thêm dữ liệu và quy trình trước khi triển khai.

**Tất cả số liệu, tên chiến dịch, ngưỡng nhân sự và các chuỗi trong bài là ví dụ giả định để học**, không phải dữ liệu hay cam kết vận hành của một doanh nghiệp thực. Không có ngữ cảnh thực hành bổ sung được giao; các bộ dữ liệu bên dưới là **hai ca minh họa độc lập về quy mô**, không cộng dồn hay giả định kết quả của ca này là kết quả ca kia.

## 1. Đặt câu hỏi dự báo trước khi chọn thuật toán

### 1.1. Forecast origin không phải tuần đích

Giả sử đến **cuối tuần W20**, đội vận hành có toàn bộ booking hợp lệ đã chốt tới W20 và muốn dự báo **W21–W24**. Ta gọi:

- `o=20`: **forecast origin/cutoff** — thời điểm được phép biết dữ liệu.
- `h∈\{1,2,3,4\}`: **horizon** — số tuần đi trước.
- `t=o+h`: **target week**.
- `y_t`: số booking hợp lệ thực tế tuần `t`, chỉ biết sau khi tuần được chốt theo chính sách dữ liệu.
- `\hat y_{t|o}`: dự báo cho tuần `t` được tạo tại cutoff `o`.

\[
\boxed{\hat y_{o+h\mid o}=f_h(\mathcal I_o)},
\]

trong đó `\mathcal I_o` là **tất cả thông tin thực sự có sẵn tại thời điểm `o`**, không phải mọi cột đang tồn tại trong database vào ngày analyst chạy notebook.

**Một hàng dự báo không tương đương một hàng quan sát.** Trong một bộ supervised training, cần lưu cả `origin_week`, `target_week` và `horizon` để kiểm tra thời điểm từng feature có sẵn.

### 1.2. Data contract tối thiểu

| Thành phần | Quy ước minh họa | Vì sao quan trọng |
|---|---|---|
| **Business question** | Bao nhiêu booking hợp lệ sẽ phát sinh mỗi tuần? | Không nhầm booking với raw event/log |
| **Grain** | Một số đếm cho mỗi tuần nghiệp vụ | Nhất quán với công suất đội vận hành |
| **Target** | `COUNT(DISTINCT canonical_booking_id)` hợp lệ | Không nhân số đếm do nhiều events |
| **Time basis** | Tuần theo `Asia/Ho_Chi_Minh`, start Monday | Tránh lệch kỳ/đếm tuần chưa hoàn tất |
| **Forecast origin** | Cuối W20, sau khi dữ liệu W20 được xác nhận | Chốt thời điểm có thể biết lag |
| **Horizon** | W21, W22, W23, W24 | Đo sai số riêng từng bước |
| **Ex ante plan** | Promotion calendar được duyệt trước origin | Có thể dùng `promo_{o+h}` |
| **Unknown future** | Booking thực tế, cost cuối kỳ, realized traffic | Không được dùng làm input |
| **Cadence** | Dự báo lại mỗi tuần hoặc mỗi bốn tuần | Quyết định chiến lược cập nhật |
| **Loss/decision** | Sai số booking, rủi ro thiếu công suất | Chọn metric theo hậu quả kinh doanh |

**Không lấy forecast origin là ngày chạy lại truy vấn trong tương lai**: khi tái tạo dự báo ở W16, phải dùng đúng dữ liệu và plan **đã tồn tại tại W16**, không dùng plan campaign được thay đổi ở W20.

### 1.3. Nhãn đúng và dữ liệu đã trưởng thành

Một booking có thể được tạo ở W20 nhưng chỉ được xác nhận hợp lệ ở W21 hoặc bị hủy sau đó. Cần chốt:

1. Booking được phân vào tuần theo `created_at`, `confirmed_at` hay `paid_at`?
2. Dùng status valid ở lúc sự kiện xảy ra hay status sau một cửa sổ hoàn tiền?
3. Báo cáo tuần W20 đã đủ **maturity**, hay còn event/ledger đến trễ?
4. Nếu data backfill thay số W19/W20 sau này, có giữ snapshot để tái dựng forecast lịch sử không?

**Một mô hình không thể bù đắp việc label thay định nghĩa giữa train và test**. Trước khi xây lag, cần kiểm tra event-grain và timestamp/cutoff như những bài về tracking và time series.

### 1.4. Mục tiêu dự báo không đồng nghĩa nguyên nhân nhân quả

Nếu các tuần có promotion thường có booking cao, mô hình cây có thể dùng `promo_flag` để dự báo tốt. Tuy nhiên, mối tương quan ấy **không chứng minh promotion gây ra toàn bộ phần tăng**: chiến dịch có thể được đặt vào tuần dự đoán sẵn demand cao, hoặc promotion đi cùng ngân sách/nguồn cung khác.

Mục tiêu bài này là **forecasting conditional on known plan**, không trực tiếp ước lượng **causal uplift**. Nếu muốn quyết định “bỏ khuyến mại sẽ giảm bao nhiêu booking?”, cần một thiết kế thực nghiệm/causal phù hợp, không chỉ so dự báo `promo=1` và `promo=0` của mô hình quan sát.

## 2. Khi nào decision tree có ích?

### 2.1. Hồi quy cây phân chia không gian đặc trưng thành các vùng

Decision tree regressor chia các quan sát thành các vùng nhờ những điều kiện dạng:

```text
Nếu planned_promo = 1:
    Nếu lag_4 >= ngưỡng:
        dự báo mức nhu cầu cao
    Ngược lại:
        dự báo mức nhu cầu trung bình-cao
Ngược lại:
    Nếu phase_of_cycle thuộc nhóm cao:
        dự báo mức nhu cầu trung bình
    Ngược lại:
        dự báo mức nhu cầu thấp
```

Đây **chỉ là minh họa cấu trúc cây**; ngưỡng và mức dự báo được học từ dữ liệu, không phải quy tắc nội bộ hoặc mô hình đã được huấn luyện.

Với cây hồi quy bình phương sai số, các split thường được chọn để giảm tổng:

\[
\operatorname{SSE}=
\sum_{i\in\text{leaf}}(y_i-\bar y_{\text{leaf}})^2.
\]

Giá trị dự báo ở lá là **mean của các nhãn training trong lá** theo thiết lập squared-error thông thường.

### 2.2. Cây phù hợp với quan hệ ngưỡng và tương tác

Ví dụ:

- Khi số listing có thể cho thuê vượt một mức nhất định, booking tăng nhanh rồi **bão hòa**.
- Promotion chỉ làm khác biệt lớn nếu đang vào mùa cao điểm.
- Số yêu cầu hỗ trợ tăng mạnh khi occupancy vượt ngưỡng.
- Các phân khúc/kênh có mối quan hệ khác nhau với lịch và giá.

Cây **không đòi quan hệ tuyến tính** giữa feature và target; một số dạng tương tác có thể học tự nhiên. Trong nhiều thư viện, cây không đòi chuẩn hóa Z-score như hồi quy regularized.

Nhưng cây có nhược điểm:

- Dễ **overfit**, nhất là dữ liệu ngắn, nhiễu và nhiều feature.
- Dự báo **bậc thang, không mượt**; một thay đổi nhỏ qua ngưỡng split làm prediction nhảy.
- Cây đơn lẻ thường có **variance cao** khi training data thay đổi.
- Không tự extrapolate trend vượt vùng target training bằng cách tiếp tục đường xu hướng.
- Cây chỉ phát huy khi có **đặc trưng mang tín hiệu**; index tuần một mình không tạo năng lực dự báo tương lai.

### 2.3. Vì sao không dự báo time series chỉ bằng cột ngày?

Nếu đưa một cột `timestamp` vào cây với label `y_t` và cho model học trên dữ liệu cũ:

- Nó có thể chia các ngày quá khứ thành các lá.
- Các ngày tương lai vượt max ngày training thường đi cùng một nhánh cuối.
- Cây **không tiếp tục tuyến tính** xu hướng tăng nếu không có cơ chế ngoại sinh đặc biệt.

Thay vì chỉ thêm `week_index`, cần **lag target**, mùa vụ, lịch campaign và các biến dự báo được biết trước. Để xử lý trend dài hạn, có thể dùng **trend baseline + tree residual**, đặc trưng ước lượng trend chỉ từ quá khứ, hoặc chọn mô hình có cấu trúc xu hướng.

### 2.4. Khống chế độ phức tạp

Tham số thường xét:

- `max_depth`: số tầng phân chia.
- `min_samples_leaf`: số quan sát tối thiểu một lá.
- `min_samples_split`: số quan sát để thử tách.
- `max_leaf_nodes`: số lá tối đa.
- `ccp_alpha` hoặc các dạng pruning.

**Không chọn độ sâu/cỡ lá bằng cách nhìn test set cuối.** Chọn từ rolling-origin validation; test cuối chỉ đánh giá sau khi lựa chọn đã khóa.

## 3. Khi nào gradient boosting có ích?

### 3.1. Boosting xây một chuỗi cây nhỏ sửa sai dần

Gradient boosting cho hồi quy có dạng:

\[
\boxed{
\hat f_M(x)=f_0(x)+\eta\sum_{m=1}^{M}g_m(x),
}
\]

trong đó `g_m` là cây yếu học để giảm loss qua các vòng và `\eta` là learning rate. Với squared-error loss, cách giải thích trực quan là mỗi cây tiếp theo tập trung vào **residual/lỗi còn lại** của các cây trước. Với loss khác, mô tả chuẩn là **hướng gradient âm** của hàm loss.

Một ví dụ khái niệm:

1. Model đầu dự báo booking quanh mức bình quân.
2. Cây tiếp phát hiện các tuần có planned promotion thường bị dự báo thiếu.
3. Cây tiếp điều chỉnh nhóm mùa cao điểm.
4. Một cây khác điều chỉnh tương tác giữa số listing đã biết và promo.

**Không xem mỗi cây sau như một thay đổi business causal**; đó là thành phần tối ưu hóa dự báo.

### 3.2. Ưu điểm và hạn chế so với một cây

| Khía cạnh | Decision tree đơn | Gradient boosting |
|---|---|---|
| Khả năng học phi tuyến | Có | Có, thường linh hoạt hơn |
| Tương tác features | Qua các nhánh split | Nhiều cây kết hợp, thường biểu diễn phong phú hơn |
| Diễn giải | Có thể xem một cây nhỏ | Khó diễn giải tổng thể hơn |
| Dữ liệu ít | Dễ overfit | Cũng dễ overfit, nhiều hyperparameters |
| Chi phí tuning/training | Thường nhẹ | Thường cao hơn |
| Ngoại suy trend | Không tự làm | Không tự làm với boosting chỉ gồm cây |
| Missing values | Tùy implementation | Tùy implementation |
| Uncertainty | Không tự có khoảng dự báo đáng tin | Có thể xây quantile models, vẫn phải calibration |

**Mô hình boosting không mặc nhiên thắng**. Nếu chuỗi ổn định, có chu kỳ rõ và ít feature biết trước, **seasonal naive hoặc mô hình thống kê đơn giản** thường là đối thủ mạnh và dễ vận hành hơn.

### 3.3. Khi chưa nên dùng boosting

Không nên bắt đầu bằng boosting nếu:

- Chỉ có vài chục tuần nhưng hàng trăm feature.
- Lịch sử chứa nhiều tuần incomplete hoặc target thay định nghĩa.
- Các biến tưởng như biết trước thực ra là **realized future observations**.
- Lệch thời gian giữa dữ liệu nguồn và thời điểm forecast không được lưu.
- Không có baseline, không có backtest theo thời gian hoặc chưa biết loss kinh doanh.
- Nhu cầu phụ thuộc một **trend dài hạn cần ngoại suy** mà mô hình chỉ có tree splits.
- Dữ liệu sparse/cold-start đến mức model học phần lớn ngẫu nhiên.

Nên bắt đầu bằng **làm đúng dữ liệu, feature availability và baseline**, sau đó kiểm tra lợi ích thực sự của mô hình phức tạp.

## 4. Đặc trưng thích hợp phải có sẵn tại forecast origin

### 4.1. Chia features thành bốn nhóm

| Nhóm | Ví dụ | Dùng cho dự báo W21–W24 tại W20? |
|---|---|---|
| **Lịch biết chắc** | Tuần trong năm, thứ, ngày lễ công bố, khoảng tới kỳ nghỉ | **Có**, nếu calendar version đã biết |
| **Kế hoạch đã chốt** | Promotion flag theo tuần, giá *planned*, listing mở bán *committed*, ngân sách phê duyệt | **Có điều kiện**: lưu snapshot tại W20 |
| **Quan sát quá khứ** | `y_W20`, `y_W19`, `rolling_mean(W17..W20)`, `y_W17` | **Có**, nếu dữ liệu đã mature ở W20 |
| **Biến thực tế tương lai** | `actual_traffic_W22`, `realized_price_W23`, `y_W21` chưa xảy ra, số nhân sự thực làm W24 | **Không**, trừ khi là dự báo/plan được tạo tại W20 |

**Một cột có tên “promotion” không đương nhiên future-known**: `planned_promo_W22` có thể biết tại W20; `actual_promo_spend_W22` thường chỉ chốt sau W22.

### 4.2. Lag

Với lịch sử tới `o`, lag hợp lệ:

\[
\operatorname{lag}_k(o)=y_{o-k+1}
\]

nếu `k=1` là tuần cuối `o` (quy ước theo **origin**). Nhưng với bảng supervised *theo target week* thường viết:

\[
\operatorname{lag}_k(t)=y_{t-k}.
\]

**Hai quy ước index khác nhau**. Hãy ghi rõ sử dụng cách nào; một lỗi off-by-one có thể khiến mô hình lấy `y_t` làm feature và đạt điểm kiểm tra phi thực tế.

Trong ví dụ **direct horizon 1–4** tại origin `o`, `y_{o+h-4}` luôn thuộc lịch sử, vì:

\[
o+h-4\le o\quad\text{với }h\le4.
\]

Do đó `y_{t-4}` là một **seasonal lag 4 tuần hợp lệ** cho tất cả bốn target W21–W24 tại W20.

### 4.3. Rolling statistics

Đối với forecast origin `o`:

\[
\operatorname{roll4mean}(o)
=\frac{y_{o-3}+y_{o-2}+y_{o-1}+y_o}{4}.
\]

Nếu W20 vừa kết thúc nhưng dữ liệu booking hợp lệ có độ trễ hai tuần, `y_{W20}` **chưa có ở cutoff**. Phải chuyển sang **latest matured week**, bù độ trễ label, hoặc sử dụng nowcast có uncertainty. Không tự giả định mọi số lịch sử gần đây đã final.

**Nguyên tắc trong pandas:** tại training row có target tuần `t`, rolling statistics dùng dữ liệu **trước t** hoặc **tới origin**, không bao gồm `y_t`. Có thể dùng `shift(1)` trước `rolling` cho một-step; với multi-step nên xây theo origin rõ ràng.

### 4.4. Đặc trưng mùa vụ và kế hoạch

Các ví dụ:

- `week_of_year`; cần lưu ý ISO week có năm 53 tuần.
- `sin(2π×week/52), cos(2π×week/52)` để biểu diễn mùa vụ năm mềm hơn các ngưỡng rời.
- `weeks_until_holiday` khi calendar công bố.
- `planned_promo_flag_t`, `planned_discount_depth_t` **nếu đã duyệt tại cutoff**.
- `planned_supply_t` nếu số listing sẵn có tương lai đã cam kết, không dùng supply thực phát sinh tương lai.

Trong dữ liệu toy 24 tuần dưới đây, **chu kỳ 4 tuần là một lịch vận hành nhân tạo**, **không** có nghĩa tháng lịch nào luôn bốn tuần hoặc mọi ngành có seasonality 4 tuần.

### 4.5. Feature availability là một hợp đồng dữ liệu

Một bảng curated có thể ghi:

```text
feature_name
entity_id
feature_event_at
feature_available_at
value
source_version
plan_version
ingestion_watermark_at
```

Khi dựng row ở origin `o`, chỉ lấy feature có `feature_available_at <= cutoff_time(o)`. Dùng `event_at` đơn thuần chưa đủ nếu event tới warehouse **sau khi** forecast đã được chốt.

Đối với promotion plan, cần lưu **snapshot lịch đã duyệt tại origin**. Nếu campaign W22 được đổi ở W21, không được đem lịch W21 đi đánh giá lại dự báo W22 được tạo ở W20 như thể model đã biết trước.

## 5. Bộ dữ liệu giả định 24 tuần: baseline trước khi boosting

### 5.1. Hai thời điểm ra quyết định

Để người học **tính được trên giấy**, ta dùng **24 tuần liên tiếp** với một **chu kỳ vận hành giả định dài bốn tuần**. Có một số tuần được lên kế hoạch khuyến mại, mỗi tuần promotion làm chỉ tiêu mô phỏng tăng **20 booking** theo **quy tắc dựng dữ liệu**, không phải ước lượng causal của thế giới thực.

- **W01–W16:** dữ liệu history cho phát triển mô hình và xác định baseline ban đầu.
- **Cutoff cuối W16:** dự báo **W17–W20** làm **validation**; chỉ được biết dữ liệu tới W16 và lịch promotion đã phê duyệt tại W16.
- **Sau validation, cutoff cuối W20:** lịch sử W01–W20 được phép dùng để huấn luyện lại theo phương pháp đã khóa; dự báo **W21–W24** là **final holdout test**.
- Trong toy, promotion calendar của W20 được giả định đã biết tại W16; promotion calendar của W22/W24 **đã được duyệt và có sẵn tại W20**.

**Tuyệt đối không dùng kết quả W21–W24 để chọn feature, mô hình hay hệ số promotion**. Số liệu W21–W24 chỉ được mở để **chấm điểm một lần** sau khi quy trình lựa chọn đã hoàn tất.

### 5.2. Bảng dữ liệu có thể tự kiểm toán

Đơn vị `y_t` là **booking hợp lệ mỗi tuần**. `P_t=1` nghĩa đã có planned promotion trong tuần đó.

| Tuần | `P_t` | Booking thực `y_t` | Vai trò |
|---|---:|---:|---|
| **W01** | 0 | **100** | Development history |
| **W02** | 0 | **110** | Development history |
| **W03** | 0 | **105** | Development history |
| **W04** | 0 | **115** | Development history |
| **W05** | 0 | **102** | Development history |
| **W06** | 0 | **112** | Development history |
| **W07** | 0 | **107** | Development history |
| **W08** | 0 | **117** | Development history |
| **W09** | 0 | **104** | Development history |
| **W10** | **1** | **134** | Development history |
| **W11** | 0 | **109** | Development history |
| **W12** | 0 | **119** | Development history |
| **W13** | 0 | **106** | Development history |
| **W14** | 0 | **116** | Development history |
| **W15** | **1** | **131** | Development history |
| **W16** | 0 | **121** | End of training cutoff |
| **W17** | 0 | **108** | Validation h1 from W16 |
| **W18** | 0 | **118** | Validation h2 from W16 |
| **W19** | 0 | **113** | Validation h3 from W16 |
| **W20** | **1** | **143** | Validation h4 from W16 |
| **W21** | 0 | **110** | Final test h1 from W20 |
| **W22** | **1** | **140** | Final test h2 from W20 |
| **W23** | 0 | **115** | Final test h3 from W20 |
| **W24** | **1** | **145** | Final test h4 from W20 |

**Chú ý:** W01–W24 là thứ tự tuần tương đối của bộ toy. Đây không phải bộ dữ liệu thực của nền tảng cho thuê và không đi kèm số lượng user, revenue hay giá thuê. Cũng không được ghép những Wxx này vào một series 160 tuần ở phần thực hành máy học phía sau; hai bộ là **hai ví dụ độc lập**.

### 5.3. Quy tắc sinh dữ liệu được công bố để kiểm số học

Trong ca **hoàn toàn xác định** này, ta tạo:

\[
\boxed{
y_t
=100+
2\left\lfloor\frac{t-1}{4}\right\rfloor
+s_{(t-1)\bmod4}
+20P_t,
}
\]

trong đó:

\[
(s_0,s_1,s_2,s_3)=(0,10,5,15).
\]

Vì vậy:

- Mỗi block bốn tuần tiếp theo có baseline cao hơn **2 booking**, khi giữ nguyên vị trí trong chu kỳ.
- Week-of-cycle có hiệu ứng **0, 10, 5, 15**.
- Tuần có promotion được cộng **20** theo **cơ chế mô phỏng**.

**Đây là công thức dựng dữ liệu, không phải một kết quả ước lượng causal từ lịch sử hay một mô hình sản xuất đã được fit.** Trong thực tế không biết trước cấu trúc thật, và ảnh hưởng promotion có thể không cố định/không cộng tính.

Ví dụ:

\[
y_{\mathrm{W15}}
=100+2(3)+5+20
=\boxed{131}.
\]

\[
y_{\mathrm{W22}}
=100+2(5)+10+20
=\boxed{140}.
\]

### 5.4. Seasonal naive bốn tuần

Với chu kỳ `m=4`, một baseline mạnh:

\[
\boxed{\hat y_{t|o}^{\mathrm{SNaive}}=y_{t-4}}
\quad\text{nếu }1\le t-o\le4.
\]

Tại cutoff cuối W16, các mốc W13–W16 đã quan sát, nên dự báo W17–W20 bằng cách **lặp bốn tuần gần nhất**:

| Target validation | Actual | Baseline `y_{t-4}` | Sai số `actual−pred` | Sai số tuyệt đối |
|---|---:|---:|---:|---:|
| **W17** | 108 | 106 | **+2** | 2 |
| **W18** | 118 | 116 | **+2** | 2 |
| **W19** | 113 | 131 | **−18** | 18 |
| **W20** | 143 | 121 | **+22** | 22 |
| **Tổng** | **482** | **474** | **+8** | **44** |

MAE validation:

\[
\boxed{
MAE_{\mathrm{val,seasonal}}
=\frac{2+2+18+22}{4}
=11\text{ bookings/tuần}.
}
\]

WAPE validation:

\[
\boxed{
WAPE_{\mathrm{val}}
=\frac{44}{482}\times100\%
\approx9{,}13\%.
}
\]

Ở W19, naive lấy **131** của W15 có promotion trong khi W19 **không** có. Ở W20, naive lấy **121** của W16 không promotion, còn W20 **có**. **Sai số tập trung ở những tuần lịch khuyến mại khác vị trí so với bốn tuần trước.**

### 5.5. Baseline test bốn tuần được niêm phong

Chỉ **sau khi đã khóa phương pháp từ validation**, tại cutoff W20 được sử dụng W17–W20 làm history:

| Target test | Actual | Seasonal naive dự báo tại W20 | `actual−pred` | `abs error` |
|---|---:|---:|---:|---:|
| **W21** | 110 | 108 (W17) | **+2** | 2 |
| **W22** | 140 | 118 (W18) | **+22** | 22 |
| **W23** | 115 | 113 (W19) | **+2** | 2 |
| **W24** | 145 | 143 (W20) | **+2** | 2 |
| **Tổng** | **510** | **482** | **+28** | **28** |

\[
\boxed{MAE_{\mathrm{test,seasonal}}=28/4=7}.
\]

\[
\boxed{
WAPE_{\mathrm{test,seasonal}}
=28/510\times100\%
\approx5{,}49\%.
}
\]

RMSE test:

\[
\boxed{
RMSE=\sqrt{\frac{2^2+22^2+2^2+2^2}{4}}
=\sqrt{124}
\approx11{,}14.
}
\]

**Một tuần W22 khiến RMSE lớn hơn MAE**. Mục tiêu staffing có thể quan tâm đặc biệt lỗi underforecast trong tuần promotion, thay vì chỉ tối thiểu hóa MAE trung bình.

### 5.6. Một baseline biết khuyến mại, không dùng cây

Từ các tuần W01–W16, người học có thể nhận ra **chu kỳ tăng 2 booking mỗi bốn tuần** ở các vị trí tương ứng và các tuần promotion W10/W15 cao hơn mức dự kiến **20 booking** trong **cơ chế toy**.

Một quy tắc baseline có điều kiện, **được chọn từ development history chứ không từ test**, là:

\[
\boxed{
\hat y_{t|o}^{\mathrm{PromoBaseline}}
=y_{t-4}+2+20(P_t-P_{t-4}),
\qquad 1\le t-o\le4.
}
\]

Hệ số **+2** và **+20** ở đây là các quy tắc **có thể suy ra từ các điểm W01–W16 dưới giả định cơ chế ổn định**. Dùng công thức này cho W17–W20:

\[
\hat y_{\mathrm{W17}}
=106+2+20(0-0)=108,
\]

\[
\hat y_{\mathrm{W18}}
=116+2+20(0-0)=118,
\]

\[
\hat y_{\mathrm{W19}}
=131+2+20(0-1)=113,
\]

\[
\hat y_{\mathrm{W20}}
=121+2+20(1-0)=143.
\]

Các kết quả **trùng đúng actual validation**, nên MAE validation của baseline này là **0** trong bộ toy được dựng xác định. **Điều đó không chứng minh baseline luôn dự báo hoàn hảo ngoài đời**: ta đã cố tình tạo dữ liệu đúng theo cấu trúc ấy, không thêm nhiễu hoặc thay đổi chế độ.

Tại cutoff W20, áp dụng cho W21–W24:

\[
\hat y_{\mathrm{W21}}=108+2+20(0-0)=110,
\]

\[
\hat y_{\mathrm{W22}}=118+2+20(1-0)=140,
\]

\[
\hat y_{\mathrm{W23}}=113+2+20(0-0)=115,
\]

\[
\hat y_{\mathrm{W24}}=143+2+20(1-1)=145.
\]

Trong toy, **PromoBaseline test MAE = 0**. **Không kết luận mô hình cây hoặc boosting sẽ đạt 0** hoặc nhất định kém hơn. Bài học là **một feature tương lai đã biết và một baseline có domain knowledge có thể rất mạnh**, nên mô hình phức tạp phải chứng minh lợi ích bổ sung trên nhiều origins độc lập và dữ liệu có nhiễu thực tế.

### 5.7. Tình huống thiếu nhân sự: dự báo sai ở đỉnh nhu cầu

Giả sử công suất cố định của đội xử lý là **130 booking/tuần** (giả định độc lập với số liệu thật). Trong W21–W24:

- W21 actual **110**, dưới công suất.
- W22 actual **140**, vượt công suất **10**.
- W23 actual **115**, dưới công suất.
- W24 actual **145**, vượt công suất **15**.

Tổng thiếu công suất nếu không điều chỉnh:

\[
\boxed{\max(0,140-130)+\max(0,145-130)=25}.
\]

Seasonal naive dự báo W22 **118** nên **không cảnh báo** tuần W22 vượt 130; chỉ cảnh báo W24 với dự báo 143. Baseline biết khuyến mại phát hiện cả **hai tuần đỉnh** trong ca deterministic.

**Điểm cần quyết định:** đôi khi **missed high-demand week** tốn chi phí hơn dự báo dư vài booking. Khi đó cần thêm đánh giá **capacity breach recall, underforecast cost, quantile forecast** và mức độ tin cậy của planned promotions, không chỉ MAE.

### 5.8. Các giới hạn của ví dụ 24 tuần

- Chỉ có **16 tuần development**: quá ít để đánh giá một boosting model linh hoạt đáng tin.
- Cyclic period **4 tuần** do người viết dựng, không phải một mùa vụ đã được kiểm định.
- Hiệu ứng promo **+20** tuyệt đối là một quy tắc sinh dữ liệu, không được suy causal từ correlation.
- Dữ liệu **không có noise** và label hoàn thiện đúng thời điểm: không phản ánh đầy đủ production.
- Điểm test W21–W24 chỉ có **bốn quan sát**, nên chênh MAE dễ biến động.
- Dự báo từ cutoff W20 không được dùng booking W21 khi forecast W22–W24.

**Bài toán học máy ở phần tiếp theo dùng một bộ dữ liệu giả định dài hơn**, đủ để minh họa rolling-origin cross-validation và lựa chọn cây/boosting, nhưng **không mang các điểm MAE của toy 24 tuần sang**.

## 6. Chọn chiến lược nhiều bước dự báo

### 6.1. Recursive one-step

Huấn luyện một hàm:

\[
\hat y_{t|t-1}=f(y_{t-1},y_{t-4},x_t).
\]

Tại W20:

- Dự báo W21 dùng `y_{\mathrm{W20}}` thật.
- Dự báo W22 có thể phải dùng **`\hat y_{\mathrm{W21}|W20}`** làm lag 1.
- Cứ thế tới W24; sai số các bước đầu **có thể lan truyền**.

**Không dùng `y_{\mathrm{W21}}` thực tế làm lag 1 cho dự báo W22 được tạo tại W20.** Nếu làm thế, đó là **teacher forcing khi backtest** hoặc future-target leakage, không phải dự báo bốn tuần thực tế.

### 6.2. Direct horizon-specific

Huấn luyện mô hình riêng cho từng `h`:

\[
\hat y_{o+h|o}=f_h(\text{features known at }o).
\]

Ưu điểm là **không lan truyền dự báo qua lag tự sinh**; nhược điểm là mỗi horizon có ít dữ liệu hơn, bốn models cần quản lý.

### 6.3. Direct pooled multi-horizon

Gộp dữ liệu training của các horizon, thêm cột `horizon`:

\[
\hat y_{o+h|o}
=f(
\text{seasonal\_lag}_{t-4},
\text{origin\_history},
\text{future\_calendar}_{t},
\text{planned\_promo}_{t},
h
).
\]

**Đây là chiến lược được dùng ở Python thực hành**. Với `h≤4` và mùa vụ `m=4`, lag target `y_{o+h-4}` **đã biết tại origin**. Nếu horizon lớn hơn 4 mà vẫn dùng đúng cột đó, từ `h=5` trở đi lag có thể nằm trong tương lai → phải thay feature, tạo forecast recursive hoặc dùng seasonal lag đủ dài.

### 6.4. Multi-output trực tiếp

Một mô hình có thể xuất vector:

\[
(\hat y_{o+1|o},\hat y_{o+2|o},
\hat y_{o+3|o},\hat y_{o+4|o}).
\]

Ưu điểm có thể học cấu trúc chung giữa horizons. Nhưng không phải mọi tree/boosting implementation native hỗ trợ multi-output; wrapper có thể thực chất là nhiều mô hình độc lập. Cần kiểm tra API và đánh giá riêng mỗi horizon.

### 6.5. Chọn theo dữ liệu và hoạt động kinh doanh

| Trường hợp | Chiến lược đáng thử | Rủi ro |
|---|---|---|
| Chỉ 1 tuần ahead, được refresh hằng tuần | One-step + seasonal baseline | Lag gần nhất có thể chưa mature |
| Dự báo đồng thời 4 tuần, promo plan đã biết | Direct pooled hoặc horizon-specific | Lịch plan thay sau cutoff |
| H4 vượt seasonal lag khả dụng | Direct với lags đủ xa hoặc recursive | Future lag leakage |
| Dữ liệu có trend dài hạn và nhiều đợt break | Trend/decomposition + tree residual; mô hình thống kê | Tree không tự extrapolate |
| Ít dữ liệu / ít features | Seasonal naive/ETS/linear/định mức chuyên gia | Boosting overfit |
| Decision phụ thuộc đuôi cao | Quantile model/capacity risk | Cần calibration và business costs |

## 7. Python: một bộ 160 tuần giả định để thực hành cây và boosting

### 7.1. Vì sao dùng một ví dụ dài hơn?

Bảng 24 tuần thích hợp để kiểm tra **toán thủ công**, nhưng quá nhỏ nếu muốn so decision tree và boosting một cách có căn cứ. Trong thực hành code, ta tạo **160 tuần riêng biệt**, với:

- Chu kỳ **4 tuần** (chỉ là nhịp vận hành giả định).
- Trend tăng nhẹ.
- Planned promotions theo lịch xác định trước.
- Nhiễu ngẫu nhiên có seed cố định.

Kết quả backtest và mô hình tốt nhất **sẽ được tính bởi code**, không ghi sẵn “boosting thắng” hay dự báo test được bao nhiêu khi chưa thực thi. **Worker không chạy mã Python/R ở giai đoạn soạn Markdown**; các đoạn code là hướng dẫn để người học tái tạo và xác minh.

### 7.2. Sinh chuỗi không phụ thuộc file ngoài

```python
import numpy as np
import pandas as pd

SEED = 2026
rng = np.random.default_rng(SEED)

n_weeks = 160
idx = np.arange(n_weeks, dtype=int)
week_dates = pd.date_range(
    start="2023-01-02",
    periods=n_weeks,
    freq="W-MON",
    tz="Asia/Ho_Chi_Minh",
)

seasonal_effect = np.array(
    [0.0, 10.0, 5.0, 15.0]
)[idx % 4]

# Toàn bộ lịch campaign của bộ toy được định nghĩa
# từ trước khi quan sát outcomes. Trong sản xuất phải
# dùng campaign-plan snapshots theo từng forecast origin.
promo = (
    (idx % 13 == 4) |
    (idx % 17 == 8)
).astype(int)

noise = rng.normal(
    loc=0.0, scale=4.0, size=n_weeks
)

y = np.maximum(
    0,
    np.rint(
        100 + 0.25*idx
        + seasonal_effect
        + 22*promo
        + noise
    )
).astype(int)

series = pd.DataFrame({
    "week_index_0based": idx,
    "week_start": week_dates,
    "bookings": y,
    "planned_promo": promo,
})

assert len(series) == 160
assert series["week_start"].is_unique
assert series["bookings"].ge(0).all()
assert set(series["planned_promo"].unique()) <= {0,1}
assert np.array_equal(series["bookings"].to_numpy(), y)

print(series.head(12))
```

**Dữ liệu ở đây giả định booking tuần gần như hoàn chỉnh và không có label latency**. Production cần kiểm tra event time, canonical booking grain, maturity và backfill. Chỉ vì ta đã tạo sẵn vector `y` chứa cả tương lai để **chấm điểm thực hành** không có nghĩa model được phép đọc `y` tương lai làm feature.

### 7.3. Tách thông tin có thể biết tại origin

Với origin chỉ số `o` (trong Python là **0-based**), forecast target `t=o+h`. Đặc trưng cho horizon `h≤4`:

- `y[t-4]`: lag mùa vụ bốn tuần, hợp lệ vì `t-4≤o`.
- `y[o]`: tuần quan sát mới nhất ở origin.
- Mean bốn và tám tuần **kết thúc ở origin**, không ở target.
- `planned_promo[t]`: lịch tương lai đã được giả định **biết tại origin**.
- `planned_promo[t-4]`: trạng thái promotion tuần lịch sử.
- `phase=t mod 4` và `horizon=h`.
- `origin_drift4`: chênh mean bốn tuần cuối với bốn tuần trước chúng, chỉ từ history.

**Không dùng `y[t-1]` làm lag cho direct h=2,3,4** vì khi h>1, `t-1` có thể lớn hơn origin, tức giá trị booking chưa xảy ra.

### 7.4. Hàm tạo một hàng feature không future-leakage

```python
HORIZON = 4
FEATURES = [
    "horizon",
    "phase_target",
    "promo_target",
    "promo_lag4",
    "seasonal_lag4",
    "origin_last",
    "origin_roll4",
    "origin_roll8",
    "origin_drift4",
    "target_index",
]

def make_features(y, promo, origin, h):
    if not 1 <= h <= HORIZON:
        raise ValueError("h outside supported horizon")
    if origin < 7:
        raise ValueError("need 8 historical weeks")

    target = origin + h
    if target >= len(y):
        raise ValueError("target outside synthetic series")
    if target - 4 > origin:
        raise AssertionError("future target leakage")

    last4 = np.asarray(
        y[origin-3:origin+1], dtype=float
    )
    previous4 = np.asarray(
        y[origin-7:origin-3], dtype=float
    )

    assert len(last4) == 4
    assert len(previous4) == 4

    return {
        "horizon": float(h),
        "phase_target": float(target % 4),
        "promo_target": float(promo[target]),
        "promo_lag4": float(promo[target-4]),
        "seasonal_lag4": float(y[target-4]),
        "origin_last": float(y[origin]),
        "origin_roll4": float(last4.mean()),
        "origin_roll8": float(
            np.r_[previous4,last4].mean()
        ),
        "origin_drift4": float(
            last4.mean()-previous4.mean()
        ),
        "target_index": float(target),
    }

def make_training_table(y, promo, cutoff):
    records = []
    for origin in range(7, cutoff):
        for h in range(1,HORIZON+1):
            target = origin + h
            if target > cutoff:
                continue  # Nhãn chưa tồn tại tại cutoff.
            row = make_features(y,promo,origin,h)
            records.append({
                **row,
                "origin_index":origin,
                "target_index_audit":target,
                "label":float(y[target]),
            })

    training = pd.DataFrame(records)
    if training.empty:
        raise ValueError("not enough training observations")

    assert (
        training["target_index_audit"] <= cutoff
    ).all()
    assert (
        training["origin_index"]
        < training["target_index_audit"]
    ).all()
    assert not training[FEATURES].isna().any().any()
    return training

def make_future_table(y,promo,cutoff):
    records = [
        {
            **make_features(y,promo,cutoff,h),
            "target_index_audit":cutoff+h,
        }
        for h in range(1,HORIZON+1)
    ]
    result=pd.DataFrame(records)
    assert result["target_index_audit"].min()>cutoff
    assert result["target_index_audit"].max()<=cutoff+4
    return result

debug_train=make_training_table(y,promo,cutoff=80)
debug_future=make_future_table(y,promo,cutoff=80)

assert len(debug_future)==4
assert debug_future["horizon"].tolist()==[
    1.0,2.0,3.0,4.0
]
assert debug_train["target_index_audit"].max()==80
print(debug_train.head())
print(debug_future)
```

**Vì `target_index` là feature**, mô hình có thể fit một số dấu hiệu trend trong vùng training, nhưng **cây và boosting không ngoại suy tuyến tính tự động** khi target index vượt vùng đã thấy. Để dự báo tăng trưởng dài hạn, phải thử baseline drift/structural trend riêng và kiểm tra extrapolation trên nhiều folds.

**Vì promotions là lịch được xây deterministic từ đầu toy**, `promo[target]` là thông tin giả định known-as-of-origin. Trong dữ liệu thật, chỉ được dùng giá trị từ **plan snapshot ở origin**, không lấy `actual_promo` từ dữ liệu sau campaign.

### 7.5. Kiểm tra leakage bằng ví dụ ở cutoff cụ thể

Cho `origin=80` (chỉ số từ 0), dự báo các target `81,82,83,84`:

- H1 `target−4=77≤80`.
- H2 `target−4=78≤80`.
- H3 `target−4=79≤80`.
- H4 `target−4=80≤80`.

Tất cả `y[target-4]` đã có. Tuy nhiên:

- `y[81]` **chưa biết tại cutoff 80**.
- Nếu làm recursive H2 và điền lag1 bằng `y[81]` thực thay vì `\hat y[81|80]`, backtest đã bị leakage.
- Nếu promotion week 84 chỉ được duyệt ở week 82, `promo[84]` **không hợp lệ** cho dự báo tạo tại 80, dù trong DataFrame cuối có cờ ấy.

**Một feature được phép dùng hay không phụ thuộc vào origin timestamp, không chỉ phụ thuộc vào vị trí cột trong bảng.**

## 8. Xây các baseline mạnh từ training history

### 8.1. Seasonal naive

\[
\hat y^{(1)}_{o+h|o}=y_{o+h-4}.
\]

Đối với 160 tuần toy:

```python
def forecast_seasonal_naive(y,origin):
    target=np.arange(
        origin+1,origin+HORIZON+1
    )
    assert (target-4 <= origin).all()
    return np.asarray(
        y[target-4],dtype=float
    )

assert len(forecast_seasonal_naive(y,80))==4
```

### 8.2. Baseline điều chỉnh drift và promotion bằng dữ liệu quá khứ

Mô hình tuyến tính nhỏ trên những chênh lệch bốn tuần:

\[
y_t-y_{t-4}
=a+b(P_t-P_{t-4})+\varepsilon_t.
\]

Tại cutoff `o`, chỉ fit trên những nhãn `t≤o`. Dự báo tương lai:

\[
\boxed{
\hat y_{o+h|o}
=y_{o+h-4}
+\hat a_o
+\hat b_o(P_{o+h}-P_{o+h-4}).
}
\]

Nó không cần cây để tận dụng lịch promotion đã biết. **Hệ số `\hat b_o` là liên hệ dự báo**, không mặc nhiên là ước lượng causal uplift.

```python
def fit_promo_drift_baseline(y,promo,cutoff):
    # Chỉ dùng t từ tuần index 4 tới cutoff,
    # toàn bộ labels và lag đã quan sát.
    t=np.arange(4,cutoff+1)
    response=(
        np.asarray(y[t],dtype=float)
        -np.asarray(y[t-4],dtype=float)
    )
    delta_promo=(
        np.asarray(promo[t],dtype=float)
        -np.asarray(promo[t-4],dtype=float)
    )
    design=np.column_stack([
        np.ones(len(t)),
        delta_promo,
    ])
    coef=np.linalg.lstsq(
        design,response,rcond=None
    )[0]
    return coef

def forecast_promo_drift(y,promo,origin):
    t=np.arange(
        origin+1,origin+HORIZON+1
    )
    a,b=fit_promo_drift_baseline(
        y,promo,cutoff=origin
    )
    predicted=(
        np.asarray(y[t-4],dtype=float)
        +a
        +b*(
            np.asarray(promo[t],dtype=float)
            -np.asarray(promo[t-4],dtype=float)
        )
    )
    return np.clip(predicted,0,None)

assert len(forecast_promo_drift(y,promo,80))==4
```

**Điểm tốt của baseline:** minh bạch, ít tham số, xử lý trend chậm và kế hoạch promo. **Giới hạn:** giả định lift cộng tính, ổn định giữa mùa; không học được interactions phức tạp như promo × price × supply mà boosting có thể khai thác.

### 8.3. Không mặc định chỉ một baseline

Tùy bài toán còn nên kiểm tra:

- **Last observed:** `\hat y=y_o`, hợp lý với series không mùa vụ.
- **Seasonal naive:** `\hat y=y_{t-m}`.
- **Seasonal naive + drift** theo cửa sổ lịch sử.
- **Exponential smoothing/ETS** hoặc seasonal linear regression.
- **Baseline theo segment** nếu hợp lý và đủ dữ liệu.

Trong thực hành tiếp theo ta so **hai baseline** với decision tree và boosting, không tạo hàng chục ứng viên rồi lặp lại trên test set.

## 9. Huấn luyện cây, boosting và rolling-origin validation

### 9.1. Một mô hình chỉ được học từ những nhãn đã xảy ra

Với cutoff `o=80`, training table chỉ có nhãn `target_index≤80`. Dự báo validation có các target `81..84`. Sau khi chấm điểm, ở fold tiếp theo có thể dùng thêm lịch sử đã có **tính tới cutoff mới**, nhưng không được dùng dữ liệu vượt cutoff của chính fold đó.

Các validation origins trong ví dụ:

\[
\boxed{o\in\{80,96,112,128,144\}}.
\]

Mỗi fold dự báo **bốn tuần tiếp theo**. Các target validation là:

- Origin 80 → tuần index 81–84.
- Origin 96 → 97–100.
- Origin 112 → 113–116.
- Origin 128 → 129–132.
- Origin 144 → 145–148.

**Bốn tuần cuối index 156–159 được giữ hoàn toàn làm final test**, không dùng để chọn mô hình hay hyperparameters. Tất cả index trong Python là **0-based**; chỉ số 159 tương ứng tuần thứ 160.

### 9.2. Tạo decision tree và histogram gradient boosting

Chúng ta dùng scikit-learn; tham số cố tình **khá bảo thủ** để hạn chế overfitting trên dữ liệu synthetic vừa phải. Đây là **ứng viên ban đầu**, không phải hyperparameters tối ưu đã được chứng minh.

```python
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import HistGradientBoostingRegressor

def make_model(name):
    if name == "tree":
        return DecisionTreeRegressor(
            max_depth=4,
            min_samples_leaf=10,
            random_state=SEED,
        )
    if name == "boost":
        return HistGradientBoostingRegressor(
            loss="squared_error",
            max_iter=120,
            learning_rate=0.05,
            max_leaf_nodes=7,
            min_samples_leaf=12,
            l2_regularization=1.0,
            early_stopping=False,
            random_state=SEED,
        )
    raise ValueError("unknown model")

def forecast_ml(y,promo,origin,name):
    training=make_training_table(
        y,promo,cutoff=origin
    )
    future=make_future_table(
        y,promo,cutoff=origin
    )
    model=make_model(name)
    model.fit(
        training[FEATURES],
        training["label"],
    )
    predictions=np.asarray(
        model.predict(future[FEATURES]),
        dtype=float,
    )
    return np.clip(predictions,0,None),model

test_tree,test_tree_model=forecast_ml(
    y,promo,origin=80,name="tree"
)
test_boost,test_boost_model=forecast_ml(
    y,promo,origin=80,name="boost"
)

assert test_tree.shape==(4,)
assert test_boost.shape==(4,)
assert np.isfinite(test_tree).all()
assert np.isfinite(test_boost).all()
assert (test_tree>=0).all()
assert (test_boost>=0).all()

print("Tree origin 80:",test_tree)
print("Boost origin 80:",test_boost)
```

**Không đưa `y` của test vào `model.fit`.** Hàm `forecast_ml` tạo training từ target ≤ origin; bảng future chỉ sử dụng lags ≤ origin và planned calendar. `model.fit` không bao gồm feature `label`.

**Không làm tròn predictions về số nguyên trước khi đánh giá** nếu metric thiết kế cho kỳ vọng số count: mô hình có thể dự báo `133,6` booking như một expected volume. Khi lập lịch nhân sự, có thể làm tròn theo **quy tắc capacity** được chốt riêng.

### 9.3. Cách tính metric trên từng fold

Với `y_i≥0` và dự báo `\hat y_i≥0`:

\[
MAE=\frac1n\sum_i|y_i-\hat y_i|,
\]

\[
RMSE=\sqrt{\frac1n\sum_i(y_i-\hat y_i)^2},
\]

\[
WAPE=\frac{\sum_i|y_i-\hat y_i|}{\sum_i|y_i|},
\quad\sum_i|y_i|>0.
\]

Định nghĩa signed bias trong code:

\[
\boxed{
\operatorname{Bias}_{pred-actual}
=\frac1n\sum_i(\hat y_i-y_i).
}
\]

- Bias **âm**: có xu hướng **dự báo thiếu**.
- Bias **dương**: có xu hướng **dự báo thừa**.
- Bias ≈0 không có nghĩa không có sai số; lỗi dương và âm có thể bù nhau.

Khối lượng underforecast:

\[
\operatorname{UnderforecastVolume}
=\sum_i\max(0,y_i-\hat y_i).
\]

**WAPE không phải accuracy percent**. Nó là tỷ số lỗi tuyệt đối trên tổng quy mô target; WAPE có thể vượt 100% và **không xác định khi tổng actual bằng 0**. Không báo `100-WAPE` như “độ chính xác” một cách máy móc.

```python
def score_forecast(actual,predicted):
    a=np.asarray(actual,dtype=float)
    p=np.asarray(predicted,dtype=float)
    if a.shape!=p.shape or a.ndim!=1:
        raise ValueError("shape mismatch")
    if len(a)==0:
        raise ValueError("empty forecast")
    if not np.isfinite(a).all():
        raise ValueError("invalid actual")
    if not np.isfinite(p).all():
        raise ValueError("invalid forecast")

    error=p-a
    absolute=np.abs(error)
    denominator=float(np.abs(a).sum())
    return {
        "mae":float(absolute.mean()),
        "rmse":float(np.sqrt(
            np.mean(error**2)
        )),
        "wape_pct":(
            100*float(absolute.sum())/denominator
            if denominator>0 else np.nan
        ),
        "bias_pred_minus_actual":float(error.mean()),
        "underforecast_volume":float(
            np.maximum(a-p,0).sum()
        ),
    }

assert np.isclose(
    score_forecast(
        [110,140,115,145],
        [108,118,113,143],
    )["mae"],7,
)
assert np.isclose(
    score_forecast(
        [110,140,115,145],
        [108,118,113,143],
    )["wape_pct"],100*28/510,
)
print("Metric tests PASS")
```

### 9.4. Rolling-origin validation trên bốn ứng viên

Ta so sánh:

1. `seasonal_naive`.
2. `promo_drift` — baseline tuyến tính dùng lịch promotion đã biết.
3. `tree`.
4. `boost`.

Các hyperparameters trong mục 9.2 được **đặt trước vòng CV**. Có thể thử một grid nhỏ có kiểm soát, nhưng mọi thay đổi phải dựa trên **validation folds**, không phải test.

```python
MODEL_NAMES = [
    "seasonal_naive",
    "promo_drift",
    "tree",
    "boost",
]
CV_ORIGINS = [80,96,112,128,144]
FINAL_ORIGIN = 155

def predict_candidates(y,promo,origin):
    forecasts={
        "seasonal_naive":
            forecast_seasonal_naive(y,origin),
        "promo_drift":
            forecast_promo_drift(y,promo,origin),
    }
    tree_pred,_=forecast_ml(
        y,promo,origin,"tree"
    )
    boost_pred,_=forecast_ml(
        y,promo,origin,"boost"
    )
    forecasts["tree"]=tree_pred
    forecasts["boost"]=boost_pred
    return forecasts

fold_rows=[]
detail_rows=[]

for origin in CV_ORIGINS:
    truth=np.asarray(
        y[origin+1:origin+HORIZON+1],
        dtype=float,
    )
    preds=predict_candidates(
        y,promo,origin
    )
    assert len(truth)==HORIZON
    for name in MODEL_NAMES:
        prediction=preds[name]
        scores=score_forecast(
            truth,prediction
        )
        fold_rows.append({
            "origin_index":origin,
            "model":name,
            **scores,
        })
        for h in range(1,HORIZON+1):
            detail_rows.append({
                "origin_index":origin,
                "target_index":origin+h,
                "horizon":h,
                "model":name,
                "actual":truth[h-1],
                "predicted":prediction[h-1],
                "abs_error":abs(
                    truth[h-1]-prediction[h-1]
                ),
            })

fold_results=pd.DataFrame(fold_rows)
detail_results=pd.DataFrame(detail_rows)

assert len(fold_results)==(
    len(CV_ORIGINS)*len(MODEL_NAMES)
)
assert len(detail_results)==(
    len(CV_ORIGINS)*len(MODEL_NAMES)*HORIZON
)
assert detail_results["target_index"].max()==148
assert detail_results["target_index"].min()==81

print(fold_results.round(3))
```

**Nhiều training rows có thể chứa cùng target week nhưng ở các origin/horizon khác nhau**. Đây là **các câu hỏi dự báo khác nhau**, không phải duplicate event; tuy nhiên các observations/errors có thể **phụ thuộc lẫn nhau**, nên không lấy 20 horizon scores làm 20 phép thử i.i.d. khi tính CI.

### 9.5. Chọn ứng viên trước khi nhìn final test

```python
leaderboard=(
    fold_results.groupby(
        "model",as_index=False
    )
    .agg(
        mean_fold_mae=("mae","mean"),
        mean_fold_rmse=("rmse","mean"),
        mean_fold_wape_pct=("wape_pct","mean"),
        mean_fold_bias=(
            "bias_pred_minus_actual","mean"
        ),
        mean_underforecast_volume=(
            "underforecast_volume","mean"
        ),
    )
    .sort_values(
        ["mean_fold_mae","model"],
        kind="mergesort",
    )
    .reset_index(drop=True)
)

selected_model=leaderboard.loc[0,"model"]
assert selected_model in MODEL_NAMES
assert leaderboard["model"].nunique()==4

print("Rolling-origin model leaderboard:")
print(leaderboard.round(3))
print("Selected only by CV:",selected_model)
```

Quy tắc ở đây chọn **mean MAE qua folds**. Với forecasting workload mà **underforecast gây hại hơn overforecast**, doanh nghiệp có thể chọn hàm loss bất đối xứng hoặc một rule gồm **primary metric + guardrail** đã được duyệt trước. Không tự chọn theo MAE sau khi đã nhìn thấy test rồi giải thích lại lý do.

### 9.6. Xem hiệu năng riêng từng horizon

```python
by_horizon=(
    detail_results
    .groupby(
        ["model","horizon"],as_index=False
    )
    .agg(
        mean_abs_error=("abs_error","mean"),
        n_forecasts=("abs_error","size"),
    )
    .sort_values(["model","horizon"])
)

assert by_horizon["n_forecasts"].eq(
    len(CV_ORIGINS)
).all()
print(by_horizon)
```

**Một model có MAE chung tốt nhưng H4 rất tệ** có thể không phù hợp nếu staffing phải quyết định trước bốn tuần. Báo theo **horizon** và theo **tình huống promo/không promo**, không chỉ một điểm trung bình.

### 9.7. Chấm final holdout một lần sau khi lựa chọn

Khi được phép dùng lịch sử tới `FINAL_ORIGIN=155`, ta huấn luyện lại mô hình đã chọn và dự báo các target index `156–159`:

```python
def forecast_by_name(name,y,promo,origin):
    if name=="seasonal_naive":
        return forecast_seasonal_naive(y,origin)
    if name=="promo_drift":
        return forecast_promo_drift(
            y,promo,origin
        )
    if name in ("tree","boost"):
        forecast,_=forecast_ml(
            y,promo,origin,name
        )
        return forecast
    raise ValueError("unsupported model")

final_pred=forecast_by_name(
    selected_model,y,promo,FINAL_ORIGIN
)

# Chỉ dùng actual 156..159 để chấm điểm sau
# khi selected_model đã được khóa ở CV.
final_truth=np.asarray(
    y[FINAL_ORIGIN+1:FINAL_ORIGIN+HORIZON+1],
    dtype=float,
)

final_score=score_forecast(
    final_truth,final_pred
)
final_table=pd.DataFrame({
    "horizon":np.arange(1,HORIZON+1),
    "target_index":np.arange(156,160),
    "actual":final_truth,
    "forecast":final_pred,
    "abs_error":np.abs(
        final_truth-final_pred
    ),
    "planned_promo":promo[156:160],
})

assert len(final_table)==4
assert final_table["target_index"].max()==159
assert np.isfinite(final_pred).all()
assert final_table["forecast"].ge(0).all()

print("Chosen before test:",selected_model)
print("Final holdout forecasts:")
print(final_table)
print("Final holdout metrics:")
print(final_score)
```

**Không viết trước một giá trị MAE hay tuyên bố “boosting tốt nhất” cho đoạn code này**: cần chạy thực tế với phiên bản scikit-learn tương ứng mới biết thứ hạng. Mục tiêu là cho người học một quy trình **tự kiểm chứng**, không đưa ra kết quả đã được bịa.

### 9.8. Cẩn trọng khi “mở” test và tuning tiếp

Nếu sau khi thấy test MAE, analyst lại:

- Tăng `max_depth`.
- Thêm tương tác promotion.
- Đổi cách xử lý outlier.
- Chọn lại baseline.

thì **test đã trở thành validation**. Muốn ước lượng generalization không thiên lệch sau một vòng lựa chọn mới, cần **test period khác** hoặc áp dụng thiết kế nested evaluation thích hợp.

### 9.9. Khi nào chấp nhận cây/boosting cho triển khai?

Một decision gate có thể gồm:

- Cải thiện **MAE hoặc loss kinh doanh** so với baseline qua **nhiều origins**, không chỉ một fold.
- Sai số theo horizon, promo/weekend, high-demand và segments trong mức chấp nhận.
- Không có leakage và mọi future-known feature có plan snapshot thực.
- Mô hình chạy đúng hạn, inference không cần actual future values.
- Có guardrail về bias, missing features, drift và fallback baseline.
- Chi phí vận hành/tuning thấp hơn giá trị dự báo tăng thêm.
- Có kế hoạch monitor và retrain/release phiên bản mô hình.

**Không có ngưỡng 5% hay 10% cải thiện nào áp dụng chung cho mọi tổ chức.** Ngưỡng quyết định phải gắn với chi phí thiếu nhân lực, công suất và độ bất định của nhu cầu.

## 10. SQL PostgreSQL: xây features theo forecast cutoff

### 10.1. Nguy cơ khi JOIN dữ liệu trước/sau không xét effective time

SQL feature engineering thường bị rò rỉ theo những cách khó thấy:

- JOIN **giá hiện tại** vào mọi tuần quá khứ mà không có price effective intervals.
- JOIN **actual promotion spend** của W22 vào forecast tạo tại W20.
- Dùng `ROW_NUMBER` sau JOIN events không dedup, khiến một booking trở thành nhiều hàng.
- Dùng một bảng daily snapshot **đã được backfill ở hiện tại** để mô phỏng thông tin tuần trước mà không có `available_at`.
- Tạo rolling window có bao gồm **chính nhãn target**.

**Một truy vấn SQL cho kết quả hợp lệ về cú pháp chưa chắc hợp lệ về thông tin dự báo tại origin.**

### 10.2. Tạo TEMP TABLE đúng bộ 24 tuần

Các ví dụ SQL sau **chỉ dùng dữ liệu toy**, không truy vấn bảng production. Chạy trong một PostgreSQL session. Bảng chứa cả test actual **chỉ để kiểm tra sau cùng**; khi dựng feature cho W21–W24 tuyệt đối không chọn cột `bookings` của các tuần đó.

```sql
CREATE TEMP TABLE toy_forecast_weeks (
    week_n INTEGER PRIMARY KEY,
    planned_promo INTEGER NOT NULL
        CHECK (planned_promo IN (0,1)),
    bookings INTEGER NOT NULL
        CHECK (bookings >= 0)
);

INSERT INTO toy_forecast_weeks
    (week_n,planned_promo,bookings)
VALUES
    ( 1,0,100),( 2,0,110),( 3,0,105),( 4,0,115),
    ( 5,0,102),( 6,0,112),( 7,0,107),( 8,0,117),
    ( 9,0,104),(10,1,134),(11,0,109),(12,0,119),
    (13,0,106),(14,0,116),(15,1,131),(16,0,121),
    (17,0,108),(18,0,118),(19,0,113),(20,1,143),
    (21,0,110),(22,1,140),(23,0,115),(24,1,145);

SELECT
    COUNT(*) AS n_weeks,
    COUNT(*) FILTER (WHERE planned_promo=1)
        AS n_promo_weeks
FROM toy_forecast_weeks;
-- Kỳ vọng: 24 tuần, 5 tuần promo.
```

**Promo weeks** là **W10, W15, W20, W22, W24**. Khi dự báo từ W16, flag W20 được giả định đã duyệt; khi dự báo từ W20, flags W22/W24 đã có ở một plan snapshot. **Không dùng trạng thái “đã khuyến mại thực tế” của hậu kỳ như dữ liệu biết trước trong production**.

### 10.3. Dựng features cho W21–W24 mà không đọc future actuals

Từ cutoff cuối **W20**, tất cả `y_{t-4}` của target 21–24 đều nằm trong W17–W20.

```sql
WITH origin AS (
    SELECT 20::integer AS cutoff_week
),
future_targets AS (
    SELECT
        o.cutoff_week,
        generate_series(
            o.cutoff_week+1,
            o.cutoff_week+4
        ) AS target_week
    FROM origin o
),
origin_history AS (
    SELECT
        AVG(bookings::numeric) AS last4_mean,
        MAX(bookings) FILTER (
          WHERE week_n=20
        ) AS origin_last
    FROM toy_forecast_weeks
    WHERE week_n BETWEEN 17 AND 20
)
SELECT
    f.target_week,
    f.target_week-f.cutoff_week AS horizon,
    previous.bookings AS seasonal_lag4,
    planned.planned_promo AS promo_target,
    previous.planned_promo AS promo_lag4,
    h.origin_last,
    h.last4_mean
FROM future_targets f
JOIN toy_forecast_weeks previous
  ON previous.week_n=f.target_week-4
 AND previous.week_n<=f.cutoff_week
JOIN toy_forecast_weeks planned
  ON planned.week_n=f.target_week
CROSS JOIN origin_history h
ORDER BY f.target_week;
```

Kỳ vọng:

| Target | Horizon | Lag4 | Promo target | Promo lag4 | Origin last | Mean W17–W20 |
|---|---:|---:|---:|---:|---:|---:|
| **W21** | 1 | **108** | 0 | 0 | **143** | **120,5** |
| **W22** | 2 | **118** | **1** | 0 | 143 | 120,5 |
| **W23** | 3 | **113** | 0 | 0 | 143 | 120,5 |
| **W24** | 4 | **143** | **1** | **1** | 143 | 120,5 |

**Ràng buộc trong JOIN:** `previous.week_n≤cutoff`. Tuy nhiên, vì bảng toy vẫn chứa actual future ở các hàng `planned`, điều kiện **chỉ an toàn nếu truy vấn không đọc `planned.bookings`**. Trong production nên tách hẳn bảng **plan snapshot** (future-known) khỏi bảng actual (historical), có `plan_available_at≤forecast_created_at`.

### 10.4. SQL baseline seasonal và promotion-aware

Trên cùng CTE `future_targets` của mục 10.3, công thức baseline:

```sql
-- Đoạn độc lập có cùng nguyên tắc dữ liệu:
WITH future_targets AS (
    SELECT generate_series(21,24) AS target_week
)
SELECT
    f.target_week,
    past.bookings AS seasonal_naive,
    (
      past.bookings + 2
      + 20 * (
        planned.planned_promo
        - past.planned_promo
      )
    ) AS promo_baseline
FROM future_targets f
JOIN toy_forecast_weeks past
  ON past.week_n=f.target_week-4
 AND past.week_n<=20
JOIN toy_forecast_weeks planned
  ON planned.week_n=f.target_week
ORDER BY f.target_week;
```

Kỳ vọng:

| Week | Seasonal naive | Promo baseline |
|---|---:|---:|
| W21 | 108 | **110** |
| W22 | 118 | **140** |
| W23 | 113 | **115** |
| W24 | 143 | **145** |

Trong SQL này, `+2` và `+20` là các hệ số **rút ra từ quy tắc mô phỏng 24 tuần**, không phải mô hình đã được estimate tự động. Với dữ liệu production, chỉ được áp sau khi fit/validate bằng history tới cutoff, hoặc nhận từ policy domain được phê duyệt.

### 10.5. Một khuôn khổ production cần bảng as-of

Ví dụ logic (**không có bảng thực được xác nhận**) cho feature của một forecast:

```sql
-- Khung illustrative, không chạy nếu chưa có
-- schema/policy thực. Không dùng actual future.
SELECT
    f.forecast_origin_at,
    f.target_week_start,
    f.horizon,
    h.matured_booking_count AS seasonal_lag4,
    p.planned_promo_flag
FROM forecast_requests f
LEFT JOIN booking_weekly_snapshots h
  ON h.tenant_id=f.tenant_id
 AND h.week_start=
     f.target_week_start-INTERVAL '28 days'
 AND h.snapshot_available_at <= f.forecast_origin_at
LEFT JOIN LATERAL (
    SELECT plan.planned_promo_flag
    FROM promotion_plan_history plan
    WHERE plan.tenant_id=f.tenant_id
      AND plan.target_week_start=f.target_week_start
      AND plan.plan_available_at<=f.forecast_origin_at
    ORDER BY plan.plan_available_at DESC
    LIMIT 1
) p ON TRUE;
```

**Phải thêm business-key uniqueness và trạng thái plan valid trong schema thật**: lấy phiên bản `plan_available_at` mới nhất trước cutoff chưa đủ nếu một plan đã bị hủy/có hiệu lực không đúng. `booking_weekly_snapshots` phải có snapshot lịch sử bất biến và maturity flags; `LATERAL` không được nhân số dòng.

### 10.6. Tự kiểm toán point-in-time correctness

Trước khi công bố forecast features:

- Đếm đúng **một dòng cho mỗi `tenant,origin,target,horizon`**.
- Tất cả target dates **> origin**; tất cả actual lag dates **≤ origin**.
- `feature_available_at≤forecast_created_at` cho mọi feature thực sử dụng.
- `promo_plan_version` đúng với bản kế hoạch có tại origin.
- Không có target label hoặc target-week realized data trong `X`.
- Không nhân rows vì nhiều plan history versions hoặc events.
- Có cờ nếu data historical booking chưa mature: **không âm thầm điền 0**.
- Có tệp audit/metadata của feature generation version và calendar/timezone.

**Một mô hình đo sai điểm cắt dữ liệu sẽ đưa ra CV tốt giả tạo, dù code scikit-learn không có lỗi.**

## 11. R: minh họa cây hồi quy và boosting tùy chọn

### 11.1. Độc lập với Python: dựng lại bộ toy 24 tuần trong R

Đoạn R dùng **bộ 24 tuần ở mục 5**, không phải chuỗi 160 tuần của Python. Nó cho thấy cây có thể được fit nhưng **không nên giả định kết quả thắng baseline deterministic** khi chỉ có vài chục points.

```r
booking_24 <- c(
  100,110,105,115,102,112,107,117,
  104,134,109,119,106,116,131,121,
  108,118,113,143,110,140,115,145
)
promo_24 <- as.integer(
  seq_len(24) %in% c(10,15,20,22,24)
)

stopifnot(
  length(booking_24)==24L,
  length(promo_24)==24L,
  sum(promo_24)==5L,
  all(booking_24>=0)
)

seasonal_naive_val <- booking_24[13:16]
actual_val <- booking_24[17:20]
seasonal_naive_test <- booking_24[17:20]
actual_test <- booking_24[21:24]

stopifnot(
  sum(abs(actual_val-seasonal_naive_val))==44,
  mean(abs(actual_val-seasonal_naive_val))==11,
  sum(abs(actual_test-seasonal_naive_test))==28,
  mean(abs(actual_test-seasonal_naive_test))==7
)

print(data.frame(
  week=21:24,
  actual=actual_test,
  seasonal_naive=seasonal_naive_test
))
```

### 11.2. Hàm tạo features cho một origin/horizon trong R

Trong R dùng **week index 1-based**. Mỗi target `t=o+h`, với `h≤4` thì `t−4≤o`.

```r
make_r_features <- function(y,promo,origin,h) {
  stopifnot(
    origin>=8L,
    h>=1L,h<=4L,
    origin+h<=length(y)
  )
  target <- origin+h
  stopifnot(target-4<=origin)
  list(
    horizon=as.numeric(h),
    phase_target=as.numeric((target-1)%%4),
    promo_target=as.numeric(promo[target]),
    promo_lag4=as.numeric(promo[target-4]),
    seasonal_lag4=as.numeric(y[target-4]),
    origin_last=as.numeric(y[origin]),
    origin_roll4=mean(y[(origin-3):origin])
  )
}

make_r_training <- function(y,promo,cutoff) {
  rows <- list()
  j <- 0L
  for (origin in 8:(cutoff-1)) {
    for (h in 1:4) {
      target <- origin+h
      if (target>cutoff) next
      j <- j+1L
      rows[[j]] <- c(
        make_r_features(y,promo,origin,h),
        list(
          origin_week=origin,
          target_week=target,
          label=as.numeric(y[target])
        )
      )
    }
  }
  if (length(rows)==0L) {
    stop("No training rows")
  }
  result <- do.call(
    rbind,lapply(rows,as.data.frame)
  )
  stopifnot(
    all(result$target_week<=cutoff),
    all(result$origin_week<result$target_week)
  )
  result
}

make_r_future <- function(y,promo,cutoff) {
  result <- do.call(
    rbind,
    lapply(1:4,function(h) {
      as.data.frame(
        make_r_features(y,promo,cutoff,h)
      )
    })
  )
  rownames(result) <- NULL
  result
}

train_r <- make_r_training(
  booking_24,promo_24,cutoff=16
)
future_r <- make_r_future(
  booking_24,promo_24,cutoff=16
)

stopifnot(
  nrow(future_r)==4L,
  max(train_r$target_week)==16L
)
print(head(train_r))
print(future_r)
```

**R source đầy đủ 24 tuần chỉ được đọc tại phần label của training khi `target≤16`.** Features validation W17–W20 không đọc `booking_24[17:20]`. Trong production cần feature store/as-of snapshot tương ứng với từng cutoff.

### 11.3. Cây `rpart` trong R

Đây là ví dụ dùng package `rpart` (không bắt buộc có sẵn ở mọi môi trường). Người học cần cài package trong môi trường thực hành nếu muốn chạy; **bài không tự cài hoặc chạy R**.

```r
if (!requireNamespace("rpart",quietly=TRUE)) {
  stop("Can cai package rpart trong moi truong R thuc hanh")
}

feature_cols <- c(
  "horizon",
  "phase_target",
  "promo_target",
  "promo_lag4",
  "seasonal_lag4",
  "origin_last",
  "origin_roll4"
)

tree_r <- rpart::rpart(
  label ~ horizon + phase_target + promo_target +
    promo_lag4 + seasonal_lag4 + origin_last +
    origin_roll4,
  data=train_r,
  method="anova",
  control=rpart::rpart.control(
    minsplit=8,
    minbucket=3,
    maxdepth=3,
    cp=0.005
  )
)

pred_tree_r <- pmax(
  0,as.numeric(stats::predict(
    tree_r,newdata=future_r[,feature_cols]
  ))
)

stopifnot(
  length(pred_tree_r)==4L,
  all(is.finite(pred_tree_r))
)
print(data.frame(
  target_week=17:20,
  actual=actual_val,
  forecast_tree=pred_tree_r,
  abs_error=abs(actual_val-pred_tree_r)
))
```

**Không cần dự báo cây đúng bằng 108,118,113,143** chỉ vì ta biết công thức sinh toy; cây phải học từ ít điểm và có thể không suy được hệ số drift/promo đúng. Đó chính là phép thử đối với độ phức tạp không cần thiết.

### 11.4. Boosting trong R là tùy chọn

Nếu môi trường học có package `gbm`, có thể minh họa boosting với cấu hình nhỏ; đoạn này chỉ chạy **nếu package đã hiện diện**, không tự cài:

```r
if (requireNamespace("gbm",quietly=TRUE)) {
  boost_data <- train_r[
    c(feature_cols,"label")
  ]

  gbm_fit <- gbm::gbm(
    label ~ .,
    data=boost_data,
    distribution="gaussian",
    n.trees=150,
    interaction.depth=2,
    shrinkage=0.05,
    n.minobsinnode=3,
    bag.fraction=1.0,
    train.fraction=1.0,
    verbose=FALSE
  )

  pred_boost_r <- pmax(
    0,
    as.numeric(stats::predict(
      gbm_fit,
      newdata=future_r[,feature_cols],
      n.trees=150
    ))
  )

  print(data.frame(
    target_week=17:20,
    actual=actual_val,
    forecast_boost=pred_boost_r
  ))
} else {
  cat("gbm chua co: bo qua vi du boosting R\n")
}
```

**Không chọn boosting dựa trên việc nó fit training tốt hơn.** Cần backtest theo origin, so với baseline và báo đủ số observations. Với **16 tuần training toy**, kết luận ưu tiên là **cần thêm dữ liệu để đánh giá đáng tin**, không nhất định triển khai R boosting.

### 11.5. Kiểm tra formula baseline trong R

```r
promo_baseline <- function(y,promo,target_weeks) {
  stopifnot(all(target_weeks>4))
  y[target_weeks-4] + 2 + 20 * (
    promo[target_weeks] -
    promo[target_weeks-4]
  )
}

pred_val <- promo_baseline(
  booking_24,promo_24,17:20
)
pred_test <- promo_baseline(
  booking_24,promo_24,21:24
)

stopifnot(
  isTRUE(all.equal(
    unname(pred_val),unname(actual_val)
  )),
  isTRUE(all.equal(
    unname(pred_test),unname(actual_test)
  ))
)

print(data.frame(
  week=21:24,
  actual=actual_test,
  promo_baseline=pred_test
))
```

**Hệ số 2 và 20 được giả định rút ra từ lịch sử theo quy tắc sinh data**. Trong một bài toán thật, phải fit lại theo từng cutoff và đưa **độ bất định** của các hệ số và promotion plan vào đánh giá.

## 12. Dự báo xác suất, quantile và chi phí thiếu công suất

### 12.1. Một con số trung bình không đủ cho quyết định nhân sự

Dự báo `\hat y_{W22}=140` booking có thể là **expected volume**, nhưng người vận hành cần biết:

- Rủi ro thực tế lên **150 hoặc 160** booking là bao nhiêu?
- Nếu staffing có capacity **130**, cần thêm bao nhiêu nhân sự?
- Thiếu 1 booking xử lý tốn nhiều hơn hay ít hơn dự phòng thừa 1 booking?
- Có thay đổi nếu kế hoạch promotion bị hủy hoặc mở rộng không?

Nếu các câu hỏi này quan trọng, **MAE tốt chưa đủ để quyết định**. Nên có **scenario forecasts** hoặc một **predictive distribution** được kiểm tra calibration.

### 12.2. Quantile forecast khác point forecast

Với phân phối của `Y_{o+h}` có điều kiện theo thông tin `\mathcal I_o`, phân vị `q` được ký hiệu:

\[
\boxed{
\hat y^{(q)}_{o+h|o}
\approx Q_q(Y_{o+h}\mid\mathcal I_o).
}
\]

Ví dụ:

- `q=0{,}5`: median forecast.
- `q=0{,}8`: mốc 80th percentile, có thể phù hợp khi **thiếu công suất đắt hơn thừa**.
- `q=0{,}9`: mốc 90th percentile; chỉ có ý nghĩa nếu mô hình và calibration đáng tin.

**Không diễn giải “P90 dự báo =160” là có đúng 90% xác suất demand không vượt 160 nếu chưa kiểm tra coverage**. Một mô hình quantile có thể bị lệch khi trend/promo khác training.

### 12.3. Pinball loss

Với sai số `u=y-\hat q`, pinball loss ở mức `q`:

\[
\boxed{
\rho_q(u)=
\begin{cases}
q\,u,&u\ge0,\\
(q-1)u,&u<0.
\end{cases}
}
\]

Ví dụ `q=0,8`:

- Actual **150**, forecast **130**, underforecast 20 → loss `0,8×20=16`.
- Actual **110**, forecast **130**, overforecast 20 → loss `(0,8-1)×(-20)=4`.

**Cùng 20 booking sai số nhưng underforecast đắt hơn trong loss q=0,8**. Đây là một lựa chọn loss, không tự là chi phí VND của công ty.

### 12.4. Chọn quantile theo tỉ lệ chi phí

Trong bài toán *newsvendor* đơn giản, nếu:

- `c_u` = chi phí biên cho một booking **không đủ công suất**;
- `c_o` = chi phí biên cho một booking **dự phòng dư**;

thì quantile kinh tế được gợi ý:

\[
\boxed{
q^*=\frac{c_u}{c_u+c_o}.
}
\]

Ví dụ **hoàn toàn giả định** `c_u=4` và `c_o=1` đơn vị chi phí:

\[
q^*=\frac4{4+1}=\boxed{0{,}8}.
\]

**Công thức đòi giả định dạng chi phí tuyến tính/bất đối xứng, nhu cầu ngẫu nhiên và quyết định công suất theo một kỳ**, không mặc nhiên đúng khi có giới hạn nhân sự, booking chuyển kỳ, penalty SLA phi tuyến hoặc giá trị khách khác nhau.

### 12.5. Python: thử quantile boosting

`GradientBoostingRegressor` trong scikit-learn có lựa chọn `loss="quantile"` và `alpha`. Ta minh họa **P80** trên bộ 160 tuần, fit tới cutoff cuối `155`.

```python
from sklearn.ensemble import GradientBoostingRegressor

train_final=make_training_table(
    y,promo,cutoff=FINAL_ORIGIN
)
future_final=make_future_table(
    y,promo,cutoff=FINAL_ORIGIN
)

q80_model=GradientBoostingRegressor(
    loss="quantile",
    alpha=0.80,
    n_estimators=150,
    learning_rate=0.05,
    max_depth=3,
    min_samples_leaf=10,
    random_state=SEED,
)
q80_model.fit(
    train_final[FEATURES],
    train_final["label"],
)

forecast_q80=np.clip(
    q80_model.predict(future_final[FEATURES]),
    0,None,
)
assert forecast_q80.shape==(4,)
assert np.isfinite(forecast_q80).all()

print(pd.DataFrame({
    "horizon":[1,2,3,4],
    "point_selected_cv":final_pred,
    "q80_uncalibrated":forecast_q80,
}))
```

**Đây là quantile model được huấn luyện minh họa, chưa có calibration**. Không dùng bốn test weeks cuối để chọn `alpha`, `n_estimators` hoặc chỉnh P80 cho đến khi coverage vừa ý. Cần rolling-origin quantile backtest, kiểm tra **empirical coverage**, pinball loss và bias theo horizon/segment.

### 12.6. Khoảng dự báo không phải CI của mean

- **Confidence interval của mean/parameter** biểu đạt bất định về một tham số ước lượng dưới mô hình.
- **Prediction interval** dự báo phạm vi mà **outcome tương lai** có thể rơi vào; bao gồm biến thiên ngẫu nhiên của outcome.
- **Quantile forecast** ước lượng một ranh giới phân phối có điều kiện.

Nối `P10` và `P90` để hiển thị một khoảng dự báo **chỉ hợp lệ khi quantiles đã được hiệu chỉnh và không crossing**; coverage mục tiêu danh nghĩa 80% không bảo đảm coverage thực tế 80%.

Nếu có repeated-origin residuals đủ nhiều, có thể cân nhắc **conformal prediction cho time series** với split/block/time-aware calibration và thừa nhận giả định trao đổi/ổn định hoặc bảo đảm không còn nguyên vẹn khi regime shift. Không dùng random row split khi có autocorrelation hoặc drift.

### 12.7. Công suất và quantile không tự biến thành quyết định

Ngay cả khi dự báo P80 W22 là một số cao, quyết định staffing còn phụ thuộc:

- Một nhân viên xử lý được bao nhiêu booking/tuần và sự khác nhau theo case mix.
- Booking tạo ở tuần nào nhưng được xử lý/được xác nhận tuần nào.
- Công suất sẵn có theo shift/holiday/region, không chỉ tổng tuần.
- Cost of under/over staffing và khả năng thuê ngoài/đổi ca.
- Tiêu chuẩn dịch vụ, backlog đang mở và rủi ro SLA.

**Forecasting volume là một đầu vào cho optimization**, không phải tự động đưa ra con số tuyển dụng hay lịch trực chính thức.

### 12.8. MASE và metric khi scale khác nhau

Để so forecast trên nhiều chuỗi có scale khác nhau, có thể dùng **MASE** với mẫu số là sai số seasonal naive **tính hoàn toàn từ training history**:

\[
\boxed{
MASE=
\frac{
\frac1H\sum_{h=1}^{H}
|y_{o+h}-\hat y_{o+h|o}|
}{
\frac{1}{o+1-m}
\sum_{t=m}^{o}|y_t-y_{t-m}|
}
}
\]

trong công thức này `t,o` đang là **chỉ số 0-based**, có `o+1` quan sát lịch sử và `m=4`. Nếu mẫu số bằng 0 (chuỗi lịch sử lặp y hệt mỗi bốn tuần), MASE **không xác định**; phải xử lý riêng và không thay nó bằng 0.

```python
def mase_against_train_seasonal(
    y,origin,actual,predicted,season=4
):
    history=np.asarray(
        y[:origin+1],dtype=float
    )
    if len(history)<=season:
        return np.nan
    scale=float(np.abs(
        history[season:]-history[:-season]
    ).mean())
    if scale<=0:
        return np.nan
    return score_forecast(
        actual,predicted
    )["mae"]/scale

origin=80
actual_cv=y[origin+1:origin+HORIZON+1]
pred_cv=forecast_seasonal_naive(y,origin)
mase_cv=mase_against_train_seasonal(
    y,origin,actual_cv,pred_cv,season=4
)
assert np.isfinite(mase_cv)
print("Illustrative seasonal MASE:",mase_cv)
```

**Đừng nhầm MASE với MAPE**, và đừng dùng scale tính cả test outcomes để “chuẩn hóa” lỗi. Với mỗi rolling origin, denominator chỉ dùng **training lịch sử tới origin**.

## 13. Những kiểu rò rỉ và hỏng dữ liệu khiến boosting “quá giỏi”

### 13.1. Target leakage

Ví dụ:

```python
# SAI: feature chính là target.
df["future_bookings"] = df["bookings"].shift(-1)
```

Nếu dùng `future_bookings` để dự báo booking tuần tiếp theo, mô hình đã đọc **nhãn tương lai**. Một validation random-split có thể trông tuyệt vời, nhưng sản phẩm không có feature ấy tại cutoff.

**Sửa:** lấy lag từ lịch sử đến origin, không lấy shift âm của target làm input.

### 13.2. Rolling leakage

Ví dụ:

```python
# SAI nếu hàng đang dự báo y[t] mà
# rolling mean bao gồm y[t].
df["rolling4_bad"] = df["bookings"].rolling(4).mean()

# Với one-step row target t, một cách đúng:
df["rolling4_history"] = (
    df["bookings"]
    .shift(1)
    .rolling(4)
    .mean()
)
```

Với direct H1–H4, công thức tốt nhất là tính rolling theo **origin** như `make_features` ở mục 7.4. `shift(1)` đơn giản chỉ đủ khi sample row được định nghĩa theo **target t với horizon 1** và label có sẵn đúng cutoff.

### 13.3. Calendar plan được cập nhật sau origin

Giả sử:

- Tại cuối W16, lịch promotion W20 **chưa chắc chắn**.
- Tới W18, kế hoạch W20 mới được phê duyệt.
- Dataset xây hôm nay có `promotion_W20=1`.

Nếu backtest tại W16 dùng `promotion_W20=1` mà không có **plan snapshot tại W16**, đó là **look-ahead leakage**, dù feature không phải actual booking.

**Sửa:** dùng `plan_available_at≤forecast_origin_at`, version và trạng thái kế hoạch. Nếu không có lịch sử plan snapshots, phải đánh dấu giả định và thử kịch bản “không biết lịch” thay vì giả vờ model biết.

### 13.4. Realized future exogenous features

Những cột đặc biệt nguy hiểm:

- `actual_ad_spend_target_week`.
- `actual_active_listings_target_week`.
- `realized_conversion_rate_target_week`.
- `actual_price_paid_target_week`.
- `support_tickets_closed_target_week`.

Chúng có thể **tương quan mạnh với target** nhưng chỉ được tính sau khi tuần đã kết thúc. Khi cần sử dụng, phải thay bằng **dự báo hoặc planned version được tạo trước origin**, sau đó đánh giá sai số của chính kế hoạch/forecast covariate.

### 13.5. Random train/test split trên cùng time series

Random split có thể đưa các tuần sau vào training và các tuần trước vào test. Với lag features, hai sample còn chia sẻ history và target một cách phức tạp. Một mô hình mạnh có thể “biết” chế độ mới trước khi dự báo chế độ cũ.

**Sửa:** dùng expanding/rolling windows:

```text
Origin 80:  train labels <=80,  validate 81..84
Origin 96:  train labels <=96,  validate 97..100
Origin 112: train labels <=112, validate 113..116
Origin 128: train labels <=128, validate 129..132
Origin 144: train labels <=144, validate 145..148
Final origin 155: train labels <=155, test 156..159
```

**Nếu nhãn có độ trễ hoàn thiện hai tuần, phải đẩy training cutoff thực tế lùi thêm**, không dùng target ngay ở tuần origin cho tới khi mature. Gap/embargo phải tính từ **label availability**, không chỉ từ calendar boundaries.

### 13.6. Leakage qua aggregation và nhiều series

Với nhiều địa phương hoặc gói thuê:

- Lấy tổng booking toàn hệ thống của target week làm feature cho một thành phố → có thể đã chứa **future outcome**.
- Tính normalization/target encoding trên toàn train+test → đưa thông tin test vào training.
- Dùng features “số listing được booking thành công ở tuần t” để dự báo booking t → target proxy.
- Có nhiều hàng mỗi booking do join logs, làm sample weight thay đổi không chủ đích.

**Sửa:** mọi aggregate phải có lịch tạo dữ liệu tại origin, target encoding chỉ fit trên training tương ứng và có lịch sử out-of-fold/temporal; kiểm tra grain và data contracts.

### 13.7. Structural break và sai target version

Nếu `booking_confirmed` raw events sau một release bị log trùng, mô hình có thể dự báo rất tốt **số event bị log trùng** nhưng rất tệ đối với **booking hợp lệ**. Trước khi fit tree/boosting cần:

- Khóa canonical valid-booking metric.
- Xác minh duplicates/coverage/event time.
- So train/test có cùng định nghĩa.
- Lưu metric version và as-of snapshot.
- Nếu regime thực sự thay, kiểm tra performance từng regime, cân nhắc rolling refit hoặc mô hình có covariates đủ tin cậy.

**Không dùng một mô hình phức tạp để “học sửa” lỗi tracking chưa được giải thích** rồi báo nó dự báo business tốt.

### 13.8. Missing, zero, outlier và biến đổi target

- **0 booking thật** là một kết quả hợp lệ; **missing count** do ingest outage không được tự điền 0.
- Outlier có thể là đợt promotion thật; chỉ loại khi có lỗi được xác minh.
- Một số boosting implementations xử lý missing feature trực tiếp; decision tree hoặc thư viện cụ thể có thể không. **Kiểm tra version/package thực tế** thay vì mặc định.
- Với target count lớn và lệch phải, cân nhắc `log1p(y)` hoặc loss Poisson **khi thích hợp**, nhưng phải đảo biến đổi đúng và kiểm soát bias. Không lấy log của count âm hoặc áp loss không phù hợp.
- Nếu forecast bị âm, có thể clip 0 hoặc dùng mô hình count-native; clipping cần ghi vào policy evaluation.

### 13.9. Leakage test ở cấp mã

Trong pipeline thật nên có những bất biến:

\[
\boxed{
\max(\text{actual feature timestamp})
\le\text{forecast origin timestamp}
}.
\]

\[
\boxed{
\max(\text{label target timestamp in training})
\le\text{training cutoff}
}.
\]

Đối với known-future plan:

\[
\boxed{
plan\_available\_at
\le forecast\_origin\_at.
}
\]

Không chỉ kiểm tra `target_week>origin_week`; cần kiểm tra **available_at**, input watermark, plan version và source event lag để chắc rằng mô hình có thể chạy đúng như backtest.

## 14. Diễn giải mô hình, giám sát và quyết định triển khai

### 14.1. Cây và boosting giúp dự báo nhưng không thay thế kế hoạch phân tích

Một quy trình thực tế trong **DATA_ANALYTICS** cần đi theo thứ tự:

1. Chốt target, grain, cutoff, horizons, metric và cost of mistakes.
2. Xây calendar, planned features và historical features **point-in-time correct**.
3. Chạy seasonal/simple baselines để có chuẩn.
4. Tạo rolling-origin CV và giữ final test niêm phong.
5. Huấn luyện cây và boosting với hyperparameters được giới hạn.
6. So mean MAE/WAPE, bias, horizon-specific errors, rủi ro peak-demand.
7. Kiểm tra feature validity, drift, missingness, segment performance và stability.
8. Chỉ triển khai nếu lợi ích vượt baseline đủ ổn định và đáp ứng vận hành; luôn có fallback.

**Mô hình tốt trên training không được phép vượt các bước 1–4.**

### 14.2. Dùng feature importance đúng cách

Decision tree hoặc boosting có thể chỉ ra rằng:

- `seasonal_lag4` được dùng nhiều.
- `promo_target` phân tách một số nhóm.
- `origin_roll4` giúp thích nghi mức nhu cầu.

Nhưng:

- Impurity-based importance có thể bị thiên lệch bởi cardinality, feature correlations và cách tree splits.
- Permutation importance trên **random rows** phá cấu trúc thời gian và tương quan, có thể gây diễn giải sai.
- Feature importance **không phải causal effect**: planned promotion được xếp lịch vào tuần kỳ vọng nhu cầu cao thì importance lớn chưa chứng minh chương trình tạo tăng trưởng.

Một cách đánh giá hữu ích hơn cho bài dự báo:

**Ablation theo rolling-origin folds**: fit hai pipelines cùng cutoff, một có `promo_target` và một không; so **out-of-time MAE và capacity-peak recall**. Nếu bỏ promo làm sai số peak tăng, đó là bằng chứng **promotion plan cung cấp predictive information** dưới thiết kế đánh giá; **chưa** là hiệu quả causal của promotion.

### 14.3. Tương tác mà boosting có thể học

Giả sử hiệu ứng promotion phụ thuộc vào supply:

\[
E[Y\mid P,S]\text{ có thể khác }
\alpha+\beta_PP+\beta_SS.
\]

Ví dụ:

- Khi `planned_supply` ít, promotion không thể tăng booking nhiều do hết phòng.
- Khi `planned_supply` cao và đang mùa cao điểm, promotion có thể đi cùng uplift lớn.
- Khi giá vượt ngưỡng, conversion có thể giảm không tuyến tính.

Cây/boosting là lựa chọn đáng thử nếu có **những features hợp lệ** về supply, giá và calendar, cùng đủ dữ liệu đại diện các tổ hợp này. Không nên tăng `max_depth` chỉ để fit vài điểm cực đoan của một promo hiếm.

### 14.4. Không extrapolate giá/nhu cầu ngoài vùng training

Một cây với leaf prediction là mean historical có thể không dự báo tốt nếu:

- Giá tăng cao hơn mọi giá từng quan sát.
- Số listing mở bán tăng gấp đôi mức training.
- Nhu cầu có trend tăng tuyến tính dài hạn.
- Có một sản phẩm mới hoặc policy không nằm trong training distribution.

Boosting thuần cây cũng không tự biến thành hồi quy tuyến tính ngoại suy. Những chiến lược bổ sung:

- Dự báo **trend/seasonal component** bằng mô hình cấu trúc rồi fit cây trên residual.
- Dùng lags, ratios và features **mức độ tương đối** để giảm phụ thuộc tuyệt đối vào scale.
- Có scenario testing khi features rời vùng lịch sử.
- Nếu ngày mai đổi chính sách lớn, cân nhắc **human override** có audit và monitor riêng.

### 14.5. Cold-start và phân khúc thưa

Nếu dự báo theo thành phố/loại nhà:

- Một phân khúc có 5 tuần booking không đủ học một cây riêng.
- Học một mô hình global với `segment` feature có thể chia sẻ tín hiệu, nhưng phải xử lý unseen categories.
- Có thể dùng **hierarchical/pooled baseline**, forecast cấp tổng rồi phân bổ có ràng buộc.
- Nếu tổng số dự báo theo phân khúc cần khớp forecast toàn công ty, cần **forecast reconciliation**, không mặc định `sum(segment forecasts) = global forecast`.
- Khi segment có nhiều tuần 0, WAPE có thể không xác định hoặc bị chi phối quá mạnh; dùng MAE, MASE hoặc metric phù hợp.

**Không đánh đồng số liệu sparse do mất tracking với zero-demand thật.**

### 14.6. Logging một dòng dự báo cần những cột nào?

Một bảng forecast audit nên có:

| Cột | Mục đích |
|---|---|
| `tenant_id,segment_id` | Entity/scope |
| `forecast_origin_at` | Thời điểm quyết định |
| `target_week_start` | Tuần đích, timezone |
| `horizon` | H1–H4 |
| `model_name,model_version` | Phương pháp và artifact version |
| `training_cutoff_at` | Mốc cuối của nhãn mature |
| `target_metric_version` | Định nghĩa booking hợp lệ |
| `feature_pipeline_version` | Mã tạo đặc trưng |
| `plan_snapshot_at,plan_version` | Kế hoạch promotion tương lai đúng tại origin |
| `input_watermark_at` | Độ tươi của dữ liệu quá khứ |
| `forecast_point` | Giá trị dự báo trung tâm |
| `forecast_quantile_80` | Giá trị P80 nếu đã được calibration |
| `baseline_forecast` | Fallback/reference |
| `data_quality_flags` | Missing, drift, non-mature |
| `actual_when_available` | Chỉ cập nhật sau khi target trưởng thành |

**Không overwrite forecast origin cũ khi chạy lại mô hình**. Để audit được hiệu quả, giữ từng dự báo đã phát hành ở từng origin và đối chiếu với actual ở thời điểm trưởng thành.

### 14.7. Monitoring sau triển khai

Theo tuần và theo horizon:

- **MAE/RMSE/WAPE** khi actual đã hoàn thiện.
- **Signed bias**, đặc biệt underforecast liên tục trong mùa cao điểm.
- **High-demand recall**: tỷ lệ tuần thực tế vượt capacity được model cảnh báo trước.
- **Quantile coverage** và pinball loss nếu dùng quantile forecast.
- **Feature freshness/missingness** và tỷ lệ phải dùng fallback.
- **Promotion plan revision rate**: bao nhiêu lịch bị đổi sau forecast?
- **Drift** của distribution target, lag, seasonality, price, supply.
- **Metric definition/release changes**, tình trạng duplicate/coverage ở booking events.
- **Model latency và failure rate** khi phục vụ kế hoạch nhân sự.

Không thể chấm lỗi forecast W21 chính xác ngay đầu W21: phải đợi **tuần kết thúc và label mature**. Nếu đang có nowcast chưa final, phải gắn cờ provisional.

### 14.8. Fallback và điều kiện tạm dừng dự báo nâng cao

Đặt sẵn quy tắc:

- Nếu planned promo calendar **thiếu hoặc không được phê duyệt** → fallback không-promo hoặc chạy **hai scenario**, không tự điền 0 như “không có khuyến mại”.
- Nếu `lag_4` thiếu do ingestion outage → dùng baseline từ tuần mature gần nhất hoặc **không publish point forecast** nếu chất lượng không đủ.
- Nếu `target_metric_version` thay → dừng so sánh với model cũ tới khi backfill/bridge.
- Nếu population/seasonality thay mạnh → monitor và xem xét retrain, không tự online-train từ data chưa mature.
- Nếu model và baseline chênh nhau quá ngưỡng → review với owner trước khi staffing decision.

**Fallback phải được backtest và ghi rõ nguồn**, không phải một số analyst tự sửa tay rồi không lưu.

### 14.9. Quyết định theo giá trị chứ không theo model name

Ví dụ một **quy tắc quyết định đề xuất**:

> “Chỉ dùng boosting thay baseline khi lợi ích theo chi phí thiếu/thừa công suất được chứng minh ổn định qua ít nhất một tập rolling origins đủ đại diện, các high-demand weeks không xấu đi, feature availability được xác minh và model có monitoring/fallback rõ. Nếu boosting không đáp ứng, ưu tiên baseline hoặc decision tree đơn giản.”

Đây là **một cách tư duy**, không phải yêu cầu của một doanh nghiệp nào. Số origins, ngưỡng cost gain và giai đoạn shadow-mode cần được chọn từ thực tế.

### 14.10. Sơ đồ quy trình từ dữ liệu đến quyết định

```mermaid
flowchart TD
    A["Business target, cutoff, H1-H4, loss"] --> B["Canonical booking labels và maturity"]
    B --> C["Feature snapshots: historical + future-known plans"]
    C --> D{"Data contract và available_at PASS?"}
    D -->|Không| E["Flag hoặc fallback, không publish model như thật"]
    D -->|Có| F["Seasonal / promo-aware baselines"]
    F --> G["Tree, boosting candidates"]
    G --> H["Rolling-origin backtest; tune trên validation"]
    H --> I["Compare MAE, bias, horizon và peak risk"]
    I --> J{"Có giá trị hơn baseline ổn định?"}
    J -->|Không| K["Dùng baseline / thêm dữ liệu"]
    J -->|Có| L["Refit cutoff cuối; chấm holdout 1 lần"]
    L --> M["Shadow deployment, feature audit, monitoring"]
    K --> M
    M --> N["Staffing / capacity decision với uncertainty"]
```

**Quyết định dựa trên forecast có thể cần được người vận hành phê duyệt**, đặc biệt khi có rủi ro thiếu nhân lực, phục vụ khách hàng hoặc tác động tài chính.

## 15. Các lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chọn boosting vì “model hiện đại hơn” | Overfit/chi phí không cần thiết | So baseline, decision tree và boost trên rolling origins |
| Dự báo bốn tuần nhưng training/evaluation chỉ one-step | Sai kết quả do lag future | Direct/recursive đúng origin và horizons |
| Dùng `y_{t-1}` thật cho H2 tại cutoff W20 | Future-target leakage | Chỉ dùng lag biết tại W20 hoặc dự báo recursive |
| Dùng `y_{t-4}` cho H5 mà không xét origin | H5 lag=`y_{o+1}` chưa biết | Tăng lag length hoặc dự báo nội sinh hợp lệ |
| Rolling mean bao gồm `y_t` | Model nhìn nhãn | `shift(1)` hoặc rolling tới origin |
| Promotion flag lấy từ actual campaign log hậu kỳ | Backtest có future knowledge | Dùng planned promo version tại forecast origin |
| Dùng actual traffic/supply của tuần đích | Future exogenous leakage | Forecast/committed snapshot trước origin |
| Lấy giá hiện tại cho toàn lịch sử | Historical features không đúng thời điểm | Effective price intervals và point-in-time joins |
| Dùng full-data scaler/encoder trước split | Test distribution lọt vào training | Fit transforms trong từng training fold |
| Dùng random train-test split | Leak chế độ/time correlation | Expanding/rolling-origin split |
| Chọn hyperparameters theo final test | Test không còn khách quan | Tune validation, giữ test cuối độc lập |
| Thấy training R² cao rồi triển khai | Không phản ánh tương lai | Out-of-time metrics và capacity guardrails |
| Cây đơn quá sâu | Overfit noise/promo hiếm | Depth, min leaf, pruning từ validation |
| Boosting nhiều trees và learning rate tùy tiện | Overfit hoặc underfit | Grid có giới hạn, early stopping đúng temporal split |
| Cây dự báo trend tiếp tục vượt training max | Không extrapolate tự động | Trend model/residual, drift baseline, scenarios |
| Dùng week index như feature duy nhất | Mô hình nhớ giai đoạn quá khứ | Bổ sung lags, seasonality, known-future covariates |
| Tính MAPE khi actual=0 | Không xác định hoặc rất lớn | MAE/WAPE/MASE với guardrails |
| Báo `100-WAPE` là % accuracy chắc chắn | Diễn giải sai lỗi | Báo WAPE đúng định nghĩa và denominator |
| Không báo per-horizon errors | H4 kém bị che bởi H1 tốt | H1–H4 scorecard |
| Chỉ tối ưu MAE, bỏ qua peak weeks | Thiếu nhân lực khi promotion | Underforecast loss/quantiles/high-demand recall |
| Dùng quantile model rồi coi coverage danh nghĩa là chắc chắn | Prediction interval có thể miscalibrated | Rolling-origin coverage, conformal/time-aware calibration |
| Coi promo feature importance là causal lift | Correlation/confounding | Phân biệt prediction với causal experiment |
| Một tuần promo ít quan sát mà fit interaction sâu | Overfit segmentation | Regularize, bổ sung dữ liệu |
| Xóa outlier campaign hợp lệ | Làm đẹp training không đúng thực tế | QA nguyên nhân, giữ valid cases |
| Điền missing booking do ingest failure thành 0 | Forecast sụt giả | Phân biệt missing và zero thật |
| Trộn raw event count với canonical booking count | Target definition drift | Version metrics và dedup canonical |
| Cùng target xuất hiện ở nhiều training rows mà coi là nhiều case i.i.d. | CIs quá tự tin | Nhận diện supervised origin-horizon dependence |
| Chỉ báo một fold đẹp | Không phản ánh stability | Nhiều nonoverlap origins, kiểm segment |
| Refit trên toàn bộ 160 tuần trước khi chấm 156–159 | Test leakage | Train tới cutoff=155, test 156–159 |
| Đánh giá forecast trên label chưa mature | Sai số đổi khi backfill | Chốt maturity và snapshot version |
| Dùng planned promotion đã sửa ở W23 để đánh giá W20 | Look-ahead bias | Replay plan snapshot tại W20 |
| Chia staffing từ point forecast mà không xét tail | Rủi ro thiếu capacity | Quantile/cost scenario, human review |
| Giữ model cũ khi region mới chưa có data | Cold-start bias | Global/pooled baseline, fallback |
| Sum forecast segments không khớp tổng | Kế hoạch phân bổ không nhất quán | Hierarchical reconciliation |
| Giải thích SHAP/feature importance như tác động nhân quả | Khuyến nghị marketing sai | Có thiết kế causal riêng khi cần |
| Triển khai không lưu forecast origin/model version | Không thể audit | Immutable forecast log và monitoring |

## 16. Bài tập tự luyện

**Bài 1–12, 14, 16–17** dùng bộ **24 tuần** ở mục 5 trừ khi nói rõ. **Bài 13, 15, 18–20** là các câu hỏi thiết kế/kiểm định, có thể dùng bộ **160 tuần Python** để thực hành nhưng không trộn số lượng booking giữa hai bộ toy. Phần đáp án ở cuối bài tách riêng trong khối mở rộng.

### Bài 1 — Chốt bài toán forecasting

Tại cuối W20, dự báo W21–W24. Viết rõ `origin`, các `horizon`, `target`, đơn vị `y` và loại dữ liệu nào chưa được phép đọc. Vì sao thứ tự tuần cần lưu cùng timestamp thực tế?

### Bài 2 — Phân loại feature availability

Tại cutoff W20, phân loại những cột sau thành **có thể dùng**, **không thể dùng** hoặc **chỉ dùng nếu có snapshot được duyệt**: `y_W20`, `y_W21`, `planned_promo_W22`, `actual_ad_spend_W22`, `calendar_week_W24`, `actual_active_listings_W23`.

### Bài 3 — Tính seasonal lag 4

Từ cuối W20, hãy tính `y_{t-4}` cho target W21, W22, W23, W24. Giải thích tại sao cả bốn lag đều hợp lệ mà `y_{t-1}` ở H2/H3/H4 có thể không.

### Bài 4 — Baseline validation

Tại cuối W16, seasonal naive dự báo W17–W20. Điền bốn forecast, bốn absolute errors, tổng absolute error, **MAE** và **WAPE**.

### Bài 5 — Baseline final holdout

Tại cuối W20, seasonal naive dự báo W21–W24. Tính **MAE, WAPE, RMSE** và tổng actual. Nêu tuần nào chịu lỗi tuyệt đối lớn nhất.

### Bài 6 — Độ lệch dự báo

Trên final holdout của seasonal naive, tính `mean(predicted−actual)` và `sum(max(0,actual−predicted))`. Dấu âm của bias có ý nghĩa gì?

### Bài 7 — Kiểm tra training/validation/test boundary

Đề xuất tập development, validation và final test cho bộ 24 tuần. Nếu sau khi thấy test W22 dự báo sai, ta thêm feature mới rồi chọn mô hình trên cùng W21–W24 thì test còn độc lập không?

### Bài 8 — Baseline điều chỉnh promotion trên validation

Với công thức `\hat y_t=y_{t-4}+2+20(P_t-P_{t-4})` được rút ra từ quy tắc sinh dữ liệu W01–W16, tính dự báo W17–W20 và MAE. Giải thích vì sao MAE=0 không chứng minh quy tắc luôn đúng ngoài đời.

### Bài 9 — Promo baseline trên final test

Tính forecast W21–W24 theo cùng công thức và planned promo. So MAE với seasonal naive; điều kiện nào phải thỏa để dùng planned promo cho forecast tạo tại W20?

### Bài 10 — Năng lực vận hành

Giả sử capacity cố định **130 booking/tuần** ở W21–W24. Dựa trên actual, tuần nào vượt capacity, vượt bao nhiêu booking, tổng vượt bao nhiêu? Seasonal naive có cảnh báo cả hai đỉnh không?

### Bài 11 — Direct H4 và nguy cơ H5

Tại origin W20, vì sao lag mùa vụ `y_{t-4}` hợp lệ cho H4 target W24, nhưng **không còn hợp lệ** cho H5 target W25 nếu chưa biết W21? Nêu một hướng xử lý.

### Bài 12 — Rolling statistics tại origin W20

Tính `origin_last=y_W20`, `rolling_mean4(W17..W20)`, `rolling_mean8(W13..W20)` và chênh mean bốn tuần gần nhất với bốn tuần trước. Tại sao không tính rolling từ W21–W24 khi dự báo từ W20?

### Bài 13 — Rolling-origin CV

Trong Python 160 tuần, validation origins là `[80,96,112,128,144]`, final origin `155`. Liệt kê target indices của từng fold, test indices và quy tắc giới hạn training labels. Vì sao không dùng random train/test split?

### Bài 14 — Chọn cây hay boosting

Giả sử một boosting model có training MAE thấp hơn seasonal naive, nhưng **CV MAE cao hơn** trên nhiều origins. Nên chọn gì để triển khai? Trong trường hợp nào boosting có thể vẫn đáng thử thêm?

### Bài 15 — Hiểu point-in-time join

Một planned promotion cho W22 được phê duyệt tại **W21**, sau cutoff W20. Nó có được dùng để backtest forecast W22 được phát hành cuối W20 không? Nếu không có plan history snapshots, có thể làm gì cho báo cáo?

### Bài 16 — WAPE và dữ liệu bằng 0

Viết công thức WAPE. Nếu bốn tuần test có actual `[0,0,0,0]`, metric này được tính thế nào? Nêu metric phù hợp hơn và một giới hạn của metric đó.

### Bài 17 — Quantile và chi phí lệch

Trong tình huống thiếu công suất đắt gấp bốn lần dư công suất (`c_u=4,c_o=1`), tính `q^*`. Với `q=0,8`, pinball loss của underforecast 20 booking và overforecast 20 booking bằng bao nhiêu?

### Bài 18 — Feature importance có phải nhân quả?

Model boosting xếp `planned_promo` cao trong feature importance và dự báo peak weeks tốt hơn. Có thể suy khuyến mại **gây** tăng booking không? Đề xuất một phép kiểm tra giá trị dự báo và một thiết kế causal riêng.

### Bài 19 — Design review và deployment

Liệt kê tối thiểu **tám kiểm tra** cần PASS trước khi đưa dự báo cây/boosting vào lập lịch nhân sự: dữ liệu, leakage, baseline, evaluation, uncertainty, capacity risk, monitoring, fallback.

### Bài 20 — Viết executive memo 8–10 câu

Từ ví dụ 24 tuần, viết báo cáo cho quản lý vận hành có: cutoff/horizon, baseline validation/test, tuần W22, vai trò planned promo, giới hạn cây/boosting với ít dữ liệu, khuyến nghị bước kiểm thử tiếp theo, và ranh giới giữa forecasting với causal inference. Không tự bịa con số MAE của mô hình boosting chưa chạy.

## 17. Đáp án và giải thích

<details>
<summary>Mở đáp án sau khi tự giải và đối chiếu</summary>

**Bài 1.** `origin=W20`, các horizons `h=1,2,3,4`, target lần lượt **W21,W22,W23,W24**; đơn vị là **booking hợp lệ mỗi tuần**, không phải raw event rows hoặc VND. Tại W20 không được đọc `y_{W21..W24}` thực tế, realized traffic, actual spend hoặc giá chốt sau kỳ. Phải lưu timestamp/timezone và policy tuần để tránh việc cùng nhãn “W20” ở hai hệ thống đại diện hai khoảng thời gian khác nhau.

**Bài 2.** `y_W20`: **có thể dùng** nếu W20 đã mature tại cutoff (điều kiện của toy). `y_W21`: **không thể dùng** làm input cho forecast W21–W24 ở W20. `planned_promo_W22`: **chỉ dùng nếu lịch này đã được duyệt/đã có snapshot tại W20** (toy quy định có). `actual_ad_spend_W22`: **không thể dùng**, trừ khi được thay bằng approved planned spend có tại W20. `calendar_week_W24`: **có thể dùng**, vì tương lai của lịch là xác định. `actual_active_listings_W23`: **không thể dùng**; dùng committed supply plan/version nếu thực sự có sẵn.

**Bài 3.** Seasonal lag `y_{t-4}` cho W21 là **yW17=108**, W22 **yW18=118**, W23 **yW19=113**, W24 **yW20=143**. Vì `h≤4` nên `t−4≤20`, tất cả đã quan sát tại cutoff. Nhưng `y_{t-1}` ở W22 là yW21, ở W23 là yW22 và W24 là yW23 — **chưa xảy ra tại W20**, chỉ có thể dùng giá trị forecast recursive thay thế.

**Bài 4.** Validation actual W17–W20 là **[108,118,113,143]**; seasonal naive dùng W13–W16 là **[106,116,131,121]**. Sai số tuyệt đối là **[2,2,18,22]**, tổng **44**, MAE **11 booking/tuần**. Tổng actual `108+118+113+143=482`; WAPE `44/482×100≈\boxed{9,13\%}`. Sự khác nhau do W15 có promo nhưng W19 không, còn W20 có promo trong khi W16 không.

**Bài 5.** Final test actual W21–W24 **[110,140,115,145]**; seasonal naive từ W17–W20 **[108,118,113,143]**. Sai số tuyệt đối **[2,22,2,2]**; tổng 28; MAE `28/4=\boxed{7}`; total actual **510**; WAPE `28/510×100≈\boxed{5,49\%}`. RMSE `\sqrt{(4+484+4+4)/4}=\sqrt{124}≈\boxed{11,14}`. W22 có sai số lớn nhất **22 booking**.

**Bài 6.** Bias theo quy ước `pred−actual` là `(482−510)/4=\boxed{-7}` booking/tuần. Tổng underforecast `\sum \max(0,y-\hat y)=2+22+2+2=\boxed{28}` booking trong bốn tuần toy. Bias âm nghĩa dự báo thường thấp hơn actual; không kết luận mô hình luôn bias −7 từ bốn điểm test.

**Bài 7.** Dùng **W01–W16** development history, tại cuối W16 forecast **W17–W20** làm validation; sau khi chọn phương pháp, refit từ lịch sử **W01–W20** và dự báo **W21–W24** làm final test. Nếu sau test W22 ta đổi feature/hyperparameter trên chính test thì **test mất vai trò kiểm định độc lập**. Cần một holdout mới hoặc quy trình nested evaluation có kế hoạch để đo lại generalization.

**Bài 8.** Với `y_{t-4}+2+20(P_t-P_{t-4})`: W17 `106+2=108`; W18 `116+2=118`; W19 `131+2-20=113`; W20 `121+2+20=143`. Trùng actual **[108,118,113,143]**, nên validation MAE **0**. Đây là vì chuỗi toy **được tạo chính xác theo công thức có hiệu ứng promo +20, drift +2, không noise**; trong dữ liệu thật uplift và trend không bất biến, lịch có thể thay và labels có sai số.

**Bài 9.** W21 `108+2=110`; W22 `118+2+20=140`; W23 `113+2=115`; W24 `143+2+20(1−1)=145`. Test predictions **[110,140,115,145]**, MAE **0** trong toy; seasonal naive MAE **7**. Để forecast W22 tại cuối W20, **planned promotion W22 phải được biết và đủ tin cậy ngay tại W20**, có `plan_available_at`/plan_version; không dùng lịch được phê duyệt sau W20.

**Bài 10.** Capacity **130**. Actual W22 **140** vượt **10**, W24 **145** vượt **15**, tổng **25 booking** vượt công suất (đơn vị workload giả định). W21 **110** và W23 **115** không vượt. Seasonal naive W22 **118**, không cảnh báo peak W22, còn W24 forecast **143** nên cảnh báo peak W24. Baseline biết promo bắt cả hai trong toy, nhưng staffing thật còn cần service time, nhân sự theo ca và quantile uncertainty.

**Bài 11.** H4 tại W20 dự báo W24 dùng `y_{W24−4}=yW20=143` — đã có. H5 tại W20 dự báo W25 mà dùng `y_{W25−4}=yW21` thì **chưa có ở W20**. Có thể dùng lag mùa vụ đủ xa, ví dụ `y_{W25−8}=yW17` đã biết, thiết kế direct H5 với feature khác, hoặc recursive forecast và giữ uncertainty.

**Bài 12.** `origin_last=yW20=\boxed{143}`. Rolling mean W17–W20: `(108+118+113+143)/4=482/4=\boxed{120,5}`. W13–W16 có tổng `106+116+131+121=474`, mean **118,5**; rolling mean W13–W20 là `(474+482)/8=956/8=\boxed{119,5}`. Chênh mean last4 vs previous4 `120,5−118,5=\boxed{+2}`. W21–W24 chưa quan sát ở W20; dùng chúng trong rolling là target leakage.

**Bài 13.** CV origins **80→[81,82,83,84]**, **96→[97,98,99,100]**, **112→[113,114,115,116]**, **128→[129,130,131,132]**, **144→[145,146,147,148]**. Final origin **155→[156,157,158,159]**. Trong fold `o`, training labels thỏa `target≤o`; historical actual features cũng không vượt `o`; planned features có `available_at≤origin`. Random split có thể đặt tuần tương lai vào training, làm lộ regime và những target/lag có cấu trúc phụ thuộc thời gian.

**Bài 14.** Nếu boosting có **training MAE thấp** nhưng **CV MAE xấu hơn** seasonal naive qua nhiều folds, nên ưu tiên **baseline** cho deployment cho tới khi có bằng chứng khác (cùng metric/time split/cost). Có thể tiếp tục thử boosting nếu có thêm features future-known hợp lệ, dữ liệu dài hơn, interactions thật, regularization và rolling validation tốt; không điều chỉnh theo final test.

**Bài 15.** Planned promotion W22 **được duyệt ở W21**, nên tại cutoff W20 **chưa thể dùng như một feature đã biết chắc**. Nếu không có plan history snapshots, phải nói rõ thiếu bằng chứng point-in-time, chạy scenario giả định promo/no-promo hoặc đánh giá feature set không dựa trên future promotion; không ghi model được “biết trước” điều đã được quyết định sau.

**Bài 16.** `WAPE=\sum|y-\hat y|/\sum|y|`. Với actual `[0,0,0,0]`, denominator=0 nên **WAPE không xác định**, kể cả predictions cũng đều 0. Có thể báo **MAE** (booking/tuần) và số lỗi, nhưng MAE khó so giữa series có scale khác nhau; MASE chỉ dùng nếu mẫu số seasonal-naive error từ training lớn hơn 0 và được công bố. Không thay denominator 0 bằng epsilon bí mật rồi gọi là WAPE.

**Bài 17.** Critical fractile `q^*=c_u/(c_u+c_o)=4/(4+1)=\boxed{0,8}`. Với pinball `q=0,8`, underforecast 20 làm `u=+20`, loss `0,8×20=\boxed{16}`. Overforecast 20 làm `u=-20`, loss `(0,8−1)(-20)=\boxed{4}`. Hai loss không phải chi phí VND thật; công thức kinh tế chỉ áp trong điều kiện assumptions của mô hình chi phí phù hợp.

**Bài 18.** Không. Feature importance cao và sai số dự báo nhỏ hơn chỉ nói `planned_promo` có **predictive information** trong dữ liệu đánh giá, không chứng minh causal uplift. Kiểm tra forecasting: **ablation** loại promo, tái fit trên **cùng rolling-origin folds**, so MAE và peak recall. Kiểm causal: randomize campaign exposure/rollout theo đơn vị phù hợp với spillover, hoặc quasi-experiment có giả định rõ, đo incremental bookings bằng canonical target.

**Bài 19.** Ví dụ tám nhóm kiểm tra: (1) target canonical và label maturity, (2) grain và event duplicates, (3) historical `available_at`/promo plan snapshot, (4) không future lag/rolling leakage, (5) rolling-origin backtest nhiều cutoffs, (6) baseline naive và promo-aware mạnh, (7) metrics theo horizon/peak và asymmetric cost, (8) quantile calibration/bias, (9) data drift/feature missing và target version, (10) forecast audit table, (11) fallback khi plan/lag thiếu, (12) deployment latency, monitoring/rollback. Chỉ **PASS** nếu mục đích kinh doanh và độ ổn định đã được kiểm tra, không vì training score tốt.

**Bài 20.** Ví dụ: “Chúng tôi dùng số **booking hợp lệ mỗi tuần** để dự báo **bốn tuần tới** tại một forecast cutoff cố định, chỉ sử dụng lịch sử đã mature và promotion plan có từ thời điểm đó. Trong bộ dữ liệu **24 tuần giả định**, W01–W16 là development history, W17–W20 validation và W21–W24 final holdout. Seasonal naive bốn tuần cho **MAE validation 11** và **MAE final test 7 booking/tuần**. Trên final test, sai số lớn nhất nằm ở **W22**, khi actual **140** nhưng baseline dự báo **118**, thiếu **22 booking**. Một baseline có điều kiện theo lịch khuyến mại đã biết và drift mô phỏng khớp dữ liệu toy, nhấn mạnh giá trị của **future-known features** thay vì tăng độ phức tạp mô hình theo phản xạ. Mức MAE=0 chỉ xảy ra vì bộ toy được tạo theo một quy tắc xác định, không phải bằng chứng mô hình hoàn hảo ngoài thực tế. Decision tree và gradient boosting đáng thử với lịch sử dài hơn, rolling-origin validation, metrics theo horizon và cảnh báo thiếu capacity. Chưa có kết quả chạy mô hình để khẳng định boosting hay cây thắng baseline, và dữ liệu ngắn có rủi ro overfit. Trước triển khai cần kiểm tra plan snapshots, leakage, forecast bias, uncertainty và cơ chế fallback. Mối liên hệ giữa khuyến mại và booking giúp dự báo chưa đủ để khẳng định **tác động nhân quả của khuyến mại** lên nhu cầu.”

</details>

## Checklist chốt một dự báo bằng cây hoặc boosting

- [ ] Câu hỏi kinh doanh nêu rõ **target**, đơn vị, grain, forecast origin, horizon, cadence và quyết định sử dụng.
- [ ] Target booking được chuẩn hóa theo canonical ID, status và event-time/metric version.
- [ ] Mỗi weekly observation có timezone, calendar convention và maturity flags.
- [ ] Có lịch sử snapshot của actual và biết chính xác data nào đã sẵn có ở từng origin.
- [ ] Cờ promo tương lai đến từ **approved plan snapshot**, không phải realized spend/traffic.
- [ ] Đã phân biệt feature **future-known**, **historical observed**, **unknown future** và **unavailable**.
- [ ] `feature_available_at≤forecast_origin_at` cho actual/history và plan features.
- [ ] Không đọc target `y_t` hoặc realized future covariates vào features.
- [ ] Với direct horizon H1–H4, seasonal lag4 được dùng chỉ khi `target−4≤origin`.
- [ ] H5 trở đi không tái sử dụng lag4 nếu nó trỏ tới một tuần tương lai chưa biết.
- [ ] Rolling mean/variance chỉ kết thúc ở **origin** và không dùng label tương lai.
- [ ] Có baseline seasonal naive, drift/seasonal hoặc promo-aware phù hợp dữ liệu.
- [ ] Đã tái tạo W17–W20 naive errors **[2,2,18,22]**, MAE **11**, WAPE **9,13%**.
- [ ] Đã tái tạo W21–W24 naive predictions **[108,118,113,143]** và actual **[110,140,115,145]**.
- [ ] Đã kiểm MAE final toy **7**, WAPE **5,49%**, RMSE **≈11,14**, bias `pred−actual` **−7**.
- [ ] Đã kiểm promotion-aware baseline của toy cho validation/test chỉ sau khi xác định **+2 và +20** từ development history.
- [ ] Không dùng MAE=0 của toy deterministic làm lời hứa về production.
- [ ] Nếu dùng staffing cap **130**, đã phân biệt W22/W24 và risk of missed peak.
- [ ] Có ít nhất vài rolling-origin folds đủ tách biệt, không random shuffle hoặc train trên test future.
- [ ] Training labels trong fold `o` luôn `target_index≤o`.
- [ ] Final holdout 160-week example chỉ là **indices 156–159**, không dùng để tune.
- [ ] Tree/boosting complexity, max depth/min leaves/learning rate được chọn trên validation.
- [ ] Model comparison có **MAE, RMSE, WAPE**, signed bias, metrics per horizon và peak-demand guardrails.
- [ ] WAPE denominator>0; MASE scale dựa trên **training** và denominator hợp lệ.
- [ ] Không đánh đồng quantile point estimate với prediction interval đã calibration.
- [ ] Nếu underforecast đắt, đã định nghĩa cost trade-off và thử quantile/risk scenarios hợp lý.
- [ ] Đã kiểm data drift, target-definition break, plan revisions và missing/zero distinction.
- [ ] Không suy causal lift từ feature importance hoặc dự báo conditional on promotion.
- [ ] Có fallback baseline khi feature missing, origin label chưa mature hoặc model health fail.
- [ ] Log đủ origin, target week, horizon, forecast, actual-later, model/feature/plan version.
- [ ] Có người sở hữu quyết định staffing, báo interval/scenarios và giới hạn, không auto-action mù quáng.
- [ ] Đã gắn nhãn tất cả số liệu là **synthetic**; chưa thực hiện Content QA chuyên môn ở STEP 6.

## Ghi nhớ

**Decision tree và gradient boosting đáng dùng khi dữ liệu có những đặc trưng phi tuyến, tương tác và đặc biệt là các tín hiệu lịch sử hoặc kế hoạch tương lai đã thực sự biết tại forecast origin.** Chúng không tự tạo ra thông tin tương lai, không tự ngoại suy trend dài hạn và không chứng minh tác động nhân quả của một chương trình khuyến mại. Trong ví dụ **24 tuần giả định**, seasonal naive bốn tuần có **MAE validation = 11 booking/tuần**, **MAE final test = 7 booking/tuần** và bỏ lỡ đỉnh W22 (**actual 140, dự báo 118**); một baseline sử dụng **planned promotion** và quy tắc drift/seasonal của dữ liệu toy có thể khớp toàn bộ các tuần đó, cho thấy phải đặt **baseline mạnh** trước khi thử mô hình phức tạp. Bộ **160 tuần giả định có nhiễu** minh họa cách huấn luyện cây/boosting với **direct H1–H4**, rolling-origin validation, lựa chọn từ folds và final holdout độc lập — **không tuyên bố kết quả thắng thua khi code chưa chạy**. Khi đánh giá, hãy kiểm tra **MAE/WAPE/MASE, bias, sai số theo horizon, rủi ro thiếu công suất và quantile calibration**, cùng feature availability, target version và input maturity. Trong **DATA_ANALYTICS**, giá trị của một mô hình dự báo không nằm ở tên thuật toán mà ở **dữ liệu có thể biết đúng lúc, kiểm định theo thời gian và quyết định vận hành được kiểm soát rủi ro**.








