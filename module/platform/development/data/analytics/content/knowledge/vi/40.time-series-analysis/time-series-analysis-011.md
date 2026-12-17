# Chuẩn bị dữ liệu để dự báo mà không sử dụng thông tin tương lai

> **Nguyên tắc cốt lõi:** Một đặc trưng dự báo hợp lệ không chỉ là biến có vẻ “thuộc quá khứ”. Tại **đúng thời điểm mô hình phát dự báo**, giá trị đó phải **đã được quan sát, công bố và có thể truy xuất theo hệ thống vận hành thực tế**. Việc lấy số liệu đã được sửa lại về sau, dùng trung bình trượt có chứa kỳ cần dự báo hoặc chuẩn hóa trên toàn bộ tập dữ liệu trước khi chia thời gian đều có thể làm kết quả backtest quá tốt mà không triển khai được.

Bài thuộc chương **Phân tích chuỗi thời gian** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi rút ra khuyến nghị có căn cứ. Bài tập trung vào **thiết kế bộ dữ liệu dự báo đúng thông tin có thể biết tại thời điểm dự báo** (*point-in-time correctness*), nền tảng trước khi đánh giá bất kỳ mô hình nào.

**Mục tiêu học tập**

1. Xác định rõ **forecast origin**, **forecast horizon**, target period, đơn vị thời gian, thời điểm target sẵn sàng và thời điểm đặc trưng thực sự được công bố.
2. Phân biệt **event time**, **processing/ingestion time**, **published/available time**, **effective time** và **snapshot as-of**.
3. Chuẩn bị các đặc trưng `lag`, `trailing rolling`, ngày lễ/lịch tương lai biết trước, kế hoạch khuyến mãi đã chốt, lịch sử marketing spend có độ trễ công bố; nhận diện biến không thể dùng.
4. Tái tạo bộ ví dụ **20 tuần giả định** với dữ liệu lịch sử, dự báo **một tuần tới từ thứ Hai 09:00**, chia train/validation/test đúng thứ tự thời gian.
5. Tính baseline `lag1` và `trailing-3 mean`, phân biệt **one-step rolling forecast** với dự báo bốn tuần phát cùng một lần.
6. Tránh rò rỉ trong **imputation, scaling, encoding, target encoding, feature selection, hyperparameter tuning, ensemble và backtesting**.
7. Thực hành bằng **Python/pandas**, **R** và **SQL**, có kiểm tra chính xác thời điểm `available_at ≤ origin`.
8. Thiết kế hợp đồng dữ liệu, kiểm thử, monitoring sau triển khai và diễn giải giới hạn của backtest.

**Mọi tuần, số booking, ngân sách quảng cáo, trạng thái phát hành và kết quả trong bài là dữ liệu tổng hợp giả định**, không phải dữ liệu giao dịch hay kế hoạch thật của bất kỳ tổ chức nào. `orders` là số booking đã xác nhận, đơn vị **booking/tuần**; `ad_spend_k` là chi phí quảng cáo, đơn vị **nghìn VND/tuần**.

## 1. Câu hỏi kinh doanh phải trở thành một “hợp đồng dự báo”

Ví dụ đội phân tích của một ứng dụng cho thuê muốn biết:

> “Vào **09:00 sáng thứ Hai**, dự báo sẽ có **bao nhiêu booking được xác nhận từ thứ Hai đến hết Chủ nhật tuần đó**, để bố trí nhân sự hỗ trợ và kế hoạch marketing?”

Không được bắt đầu bằng việc chọn ARIMA, Prophet, XGBoost hay LSTM. Trước hết phải chốt **thời điểm ra quyết định** và **dữ liệu có thể tồn tại ở thời điểm đó**.

| Thành phần | Định nghĩa trong bộ ví dụ |
|---|---|
| **Dự báo gì?** | `y_w` = tổng booking được xác nhận trong tuần `w` (thứ Hai 00:00 tới thứ Hai tiếp theo 00:00) |
| **Đơn vị dự báo** | Một tuần kinh doanh, một tổng booking; không trộn các hàng sự kiện thô |
| **Forecast origin** | `o_w` = **thứ Hai 09:00**, giờ `Asia/Ho_Chi_Minh`, của tuần cần dự báo |
| **Horizon** | Từ origin đến cuối tuần `w`; dự báo tổng cho **tuần hiện tại chưa kết thúc** |
| **Những gì biết** | Target của **tuần trước** đã final trước 08:00 cùng thứ Hai; kế hoạch promo của tuần hiện tại đã chốt thứ Sáu trước đó |
| **Những gì chưa biết** | Booking cuối tuần hiện tại; chi tiêu quảng cáo **thực tế của tuần trước** nếu chưa được công bố |
| **Lịch công bố target** | Target tuần `w` được **chốt 08:00 thứ Hai của tuần `w+1`** |
| **Lịch công bố actual ad spend** | Chi phí tuần `w` chốt **11:00 thứ Tư của tuần `w+1`** |
| **Timezone** | `Asia/Ho_Chi_Minh`; mọi timestamp dùng offset và được chuyển về giờ kinh doanh |
| **Metric dự báo** | MAE (booking/tuần), WAPE trên holdout, kèm bias và phân tích theo từng origin |
| **Ảnh chụp để đánh giá** | Sau khi nhãn cuối cùng của các tuần test đã được chốt; không ngầm đưa dữ liệu tương lai vào **features tại từng origin** |

### 1.1. Phân biệt ba kiểu bài toán thời gian

- **Nowcasting**: dự báo giá trị **tuần đang diễn ra** khi đã có một phần sự kiện trong tuần. Ví dụ chính phát lúc thứ Hai 09:00, tức đầu tuần nhưng đã qua 9 giờ; **chúng ta cố ý không dùng booking cùng tuần** để giữ feature set nhất quán.
- **One-step-ahead weekly forecast**: tại `o_w`, dùng thông tin đã có để dự báo tổng của tuần `w`. Đây là hợp đồng **chính**.
- **Multi-step forecast issued once**: phát một lần vào 09:00 thứ Hai rồi dự báo **bốn tuần liên tiếp**. Khi đó **không** thể dùng số booking thực tế của các tuần giữa đã xảy ra sau ngày phát để tính lag cho tuần thứ tư.

Một mô hình có thể hợp lệ cho **rolling one-step evaluation** nhưng không hợp lệ cho **bốn bước cùng một forecast origin**. Đây là sự khác biệt quan trọng khi đánh giá sản phẩm dự báo.

### 1.2. Định nghĩa có thể viết thành bất biến

Với mẫu cần dự báo tuần `w`, đặt:

\[
o_w = \text{Monday}_w\text{ at 09:00}, \qquad
y_w = \#\{\text{bookings confirmed in week }w\}.
\]

Tại thời điểm `o_w`:

\[
\boxed{\forall j\in\mathrm{features}(w):
\mathrm{available\_at}(x_{w,j}) \le o_w.}
\]

Nếu điều kiện này sai, biến đó **không được đưa vào mẫu huấn luyện/backtest của origin `w`**, dù khi nhìn lại warehouse năm sau nó đã tồn tại.

## 2. Năm loại thời gian không được dùng thay nhau

Một sự kiện hoặc bảng nguồn có thể có nhiều “đồng hồ”:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_at` | Khi nghiệp vụ thực sự xảy ra | Booking xác nhận thứ Bảy |
| `effective_at` | Khi trạng thái/chính sách/giá có hiệu lực | Promo áp dụng từ thứ Hai |
| `ingested_at` | Khi warehouse nhận/ghi dữ liệu | Booking được đồng bộ hôm sau |
| `published_at` / `available_at` | Khi giá trị đã qua kiểm tra và **có thể được pipeline dự báo dùng** | Tổng booking tuần trước chốt thứ Hai 08:00 |
| `forecast_origin_at` | Khi phải phát dự báo/ra quyết định | Thứ Hai 09:00 |
| `target_matured_at` | Khi nhãn cho tuần cần dự báo đủ hoàn chỉnh để chấm điểm | Thứ Hai 08:00 tuần kế |

Sự kiện có `event_at < origin` **chưa đủ** để được dùng: nó có thể được warehouse xử lý hoặc xác thực **sau origin**. Ngược lại, một **lịch tương lai** đã được công bố trước origin có thể là feature hợp lệ dù `effective_at > origin`.

### 2.1. Ví dụ marketing spend bị rò rỉ dù tên biến có “last week”

Tại forecast origin **thứ Hai 26/10/2026 09:00**:

| Nguồn | Kỳ dữ liệu | Thời điểm biết thực tế | Dùng được? |
|---|---|---|---|
| Booking `y_{19/10}=131` | Tuần 19–25/10 | **26/10 08:00** | **Có** |
| Booking `y_{26/10}` | Tuần 26/10–01/11 | **02/11 08:00** | **Không** — chính là target |
| Actual ad spend tuần 19/10 | Tuần trước | **28/10 11:00** | **Không** dù là “lag 1 tuần” |
| Actual ad spend tuần 12/10 | Hai tuần trước | **21/10 11:00** | **Có** — lag 2 |
| Promo plan cho tuần 26/10 | Tuần hiện tại | **23/10 17:00** | **Có** — kế hoạch được khóa trước origin |
| Promo thực tế đã triển khai cuối tuần 26/10 | Tuần hiện tại | Sau origin | **Không** |
| Lịch thứ trong tuần và số ngày cuối tuần | Biết từ trước | Trước origin | **Có** |
| Thời tiết thực tế tuần 26/10 | Tuần hiện tại | Sau khi thời tiết diễn ra | **Không** |

Việc “dịch `actual_ad_spend` đi một tuần” nghe có vẻ an toàn, nhưng **chưa đủ**: theo lịch phát hành trên, một tuần trước vẫn **chưa biết tại thứ Hai 09:00**. Cần **hai tuần trễ** hoặc dùng **dự toán/kế hoạch đã được công bố**.

### 2.2. Bitemporal data và lịch sử bị sửa

Một bản ghi có thể được sửa:

| Tuần | Giá trị nghiệp vụ ban đầu | Được công bố khi nào | Giá trị sửa sau này | Thời điểm sửa |
|---|---:|---|---:|---|
| 12/10 | 123 | 19/10 08:00 | 125 | 30/10 14:00 |

**Đây là ví dụ độc lập về revision**, không thay dữ liệu chính của mục 4. Nếu forecast phát **26/10**, đầu vào hợp lệ là **123**, không phải giá trị hiện tại **125** mà warehouse đã backfill 30/10. Để tái hiện cần lưu **giá trị như đã biết ở mỗi origin** hoặc bảng có `valid_from/valid_to` và `system_recorded_at/system_retracted_at`.

## 3. Hợp đồng dữ liệu, khóa và snapshot

Một bảng dữ liệu dự báo đủ tin cậy nên có:

| Trường | Grain hoặc quy tắc |
|---|---|
| `series_id` | Sản phẩm/thành phố/phân khúc; trong bộ chính chỉ có một chuỗi tổng |
| `week_start_local` | Thứ Hai 00:00, timezone `Asia/Ho_Chi_Minh` |
| `week_end_local` | Thứ Hai tiếp theo 00:00, end exclusive |
| `orders_final` | Tổng booking đã xác nhận của tuần, **nhãn**, không phải feature của tuần đó |
| `orders_known_at` | Lúc tuần được đóng sổ và giá trị `orders_final` dùng được |
| `promo_planned` | Kế hoạch khuyến mãi cho tuần, biết trước origin |
| `promo_known_at` | Timestamp phiên bản kế hoạch thực sự chốt |
| `actual_ad_spend_k` | Số tiền thực tế của tuần, **không tự là feature kịp thời** |
| `spend_known_at` | Lúc chi tiêu tuần được xác nhận đủ |
| `forecast_origin_at` | Thứ Hai 09:00 của tuần cần dự báo |
| `source_snapshot_at` | Ảnh chụp dữ liệu hoặc snapshot version đã dùng |
| `calendar_version`, `metric_version` | Cách nhóm tuần, timezone, quy tắc xác nhận booking |

**Đơn vị của mỗi row:** một `series_id×week_start`, sau khi kiểm tra đủ tuần, không trùng. Hàng sự kiện thô có thể có nhiều bản ghi/booking, hoàn tác hoặc cập nhật status; **không tự `COUNT(*)` mọi event** rồi gọi là số booking đã xác nhận.

### 3.1. Mất tuần và 0 booking khác nhau

- Tuần **đầy đủ nhưng không có booking**: `orders_final=0` là dữ kiện thật.
- Tuần **pipeline không ingest**: `orders_final=NA` hoặc `data_complete=False`; **không được tự thay thành 0**.
- Tuần **chưa kết thúc**: target chưa matured; không trộn tổng 3 ngày vào chuỗi tuần đầy đủ.
- Tuần **đổi định nghĩa booking confirmed**: cần version và có thể phải tái lập chuỗi theo một định nghĩa nhất quán.

Độ đều của lịch là điều kiện cần trước khi tạo lag. Nếu thiếu một tuần mà không tạo calendar spine, `shift(1)` có thể nhảy qua **hai tuần**, không còn “tuần liền trước”.

## 4. Bộ ví dụ tự chứa: 20 tuần booking giả định

Mỗi row đại diện cho **tuần thứ Hai–Chủ nhật**; `y` chỉ được công bố **08:00 thứ Hai kế tiếp**. Cột `promo_plan` là 0/1 và được khóa **17:00 thứ Sáu trước tuần cần dự báo**. `actual_spend_k` chốt **11:00 thứ Tư sau tuần**.

| `week_start` 2026 | `orders_final y` | `promo_plan` | `actual_spend_k` |
|---|---:|---:|---:|
| **06/07** | **80** | 0 | 25 |
| **13/07** | **92** | 0 | 31 |
| **20/07** | **88** | 1 | 26 |
| **27/07** | **100** | 0 | 28 |
| **03/08** | **96** | 0 | 30 |
| **10/08** | **104** | 1 | 33 |
| **17/08** | **98** | 0 | 29 |
| **24/08** | **110** | 0 | 35 |
| **31/08** | **106** | 1 | 34 |
| **07/09** | **118** | 0 | 40 |
| **14/09** | **113** | 1 | 37 |
| **21/09** | **120** | 0 | 42 |
| **28/09** | **116** | 0 | 41 |
| **05/10** | **127** | 1 | 44 |
| **12/10** | **123** | 0 | 43 |
| **19/10** | **131** | 1 | 45 |
| **26/10** | **128** | 1 | 46 |
| **02/11** | **136** | 0 | 47 |
| **09/11** | **133** | 0 | 46 |
| **16/11** | **142** | 1 | 49 |

**Không suy nhân quả:** `promo_plan=1` và mức booking cùng tăng/giảm trong bộ giả định **không chứng minh** promo làm tăng đơn. Các yếu tố xu hướng, mùa vụ, nhu cầu, phân khúc và chính sách có thể gây nhiễu.

### 4.1. Tại sao vẫn ghi target tương lai trong bảng bài tập?

Bảng được trình bày **sau khi tất cả nhãn đã matured** để người học tính **lỗi dự báo** và đối chiếu. Trong thực tế, ở origin của từng tuần, **chỉ cột y từ những tuần đủ tuổi trước đó mới được dùng để tạo đặc trưng**. Nhãn `y_w` của cùng hàng là đáp án **chỉ mở khi chấm điểm hoặc huấn luyện vào ngày hợp lệ**.

Ảnh chụp phục vụ **đánh giá toàn bộ bộ ví dụ** có thể đặt sau **23/11/2026 08:00+07**, khi nhãn tuần cuối cùng 16/11 đã hoàn chỉnh. Nhưng **feature values của từng origin vẫn phải tái dựng như đã biết tại origin quá khứ**, không dùng bản chỉnh sửa có ngày phát hành sau đó.

## 5. Vẽ timeline trước khi dựng feature

```mermaid
flowchart LR
    A["Thứ Sáu tuần trước 17:00: promo plan locked"] --> B["Thứ Hai tuần w 08:00: nhãn w-1 final"]
    B --> C["Thứ Hai tuần w 09:00: phát forecast y_w"]
    C --> D["Tuần w diễn ra: booking, ad spend thực tế"]
    D --> E["Thứ Hai tuần w+1 08:00: y_w final"]
    E --> F["Thứ Tư tuần w+1 11:00: actual spend w final"]
    F --> G["Backtest scoring / đối soát sau khi có nhãn"]
```

**Nhánh marketing plan** được biết trước origin, **nhánh actual spend** được biết muộn hơn. Không đảo chiều timeline vì bảng warehouse có đủ dữ liệu vào cuối năm.

### 5.1. Dùng phép kiểm `available_at ≤ origin` trên từng record

Với feature `x_{w,j}`:

\[
\mathrm{usable}(w,j)=
\mathbf1\!\big[
\mathrm{known\_at}(x_{w,j})\le o_w
\big].
\]

Nếu phiên bản giá trị được sửa, cần thêm điều kiện:

\[
\mathrm{snapshot\ version\ used}(w,j)
=\text{latest record **known by** }o_w,
\]

không phải “latest record hiện đang trong database”. Khi thực hiện as-of join, phải theo dõi **timestamp công bố** chứ không chỉ thời gian hiệu lực nghiệp vụ.

## 6. Target leakage và feature leakage — phân loại đúng

**Target leakage** xảy ra khi feature chứa trực tiếp hoặc gián tiếp **nhãn đang dự báo**, chẳng hạn `orders_final` của chính tuần `w`, total revenue của tuần `w` hoặc trạng thái hoàn tất chỉ được biết cuối tuần.

**Temporal feature leakage** xảy ra khi dùng giá trị chưa biết tại origin, kể cả giá trị ở kỳ trước nhưng **công bố trễ** (như actual ad spend lag1).

**Train/validation/test contamination** xảy ra khi một phép học như chuẩn hóa, điền khuyết, target encoding, chọn biến, chọn tham số hoặc decomposition được fit bằng validation/test trước khi mô hình được đánh giá.

**Revision leakage** xảy ra khi dùng bản ghi đã được chỉnh sửa **sau origin** thay cho snapshot lịch sử mà người ra quyết định có thể thấy.

**Look-ahead through labels** xảy ra khi một observation lịch sử có target **chưa chốt tại thời điểm fit** nhưng đã được đưa vào training set của fold.

### 6.1. Những phép biến đổi nguy hiểm nhưng rất quen

| Cách làm sai | Vì sao rò rỉ | Thay thế |
|---|---|---|
| `rolling(3)` trên `y` của **cùng hàng**, không `shift` | Chứa `y_w` của kỳ muốn dự báo | `y.shift(1).rolling(3)` |
| `rolling(3, center=True)` | Lấy cả dữ liệu **sau w** | Trailing window kết thúc **trước origin** |
| `shift(-1)` trên `y` để tạo feature của tuần `w` | Lấy nhãn **tuần sau** | Chỉ dùng past lags có provenance |
| `bfill()` để điền thiếu đầu chuỗi | Lấy giá trị kỳ tương lai đổ vào quá khứ | Mark missing / fit imputer trên train |
| Interpolation dùng cả hai phía qua cutoff | Mượn hậu kỳ | Chỉ causal forward rule sau khi xác nhận nguồn |
| Groupby mean toàn dataset cho từng cửa hàng | Dùng future targets trong group mean | Trailing/expanding features với `shift(1)`, fit theo fold |
| StandardScaler.fit toàn bộ trước split | Học trung bình/phương sai của test | Fit trong pipeline bằng **train only** |
| Decomposition trên toàn bộ chuỗi rồi đưa trend vào train | Trend dùng quan sát phía sau | Fit/trích trend chỉ từ past training window |
| Tuning trên test nhiều lần | Holdout trở thành validation | Chọn trên validation rolling-origin rồi test một lần |
| Dùng promo “đã thực sự chạy” trong tuần | Chỉ biết sau khi phát forecast | Dùng promo **plan đã chốt** trước origin |
| Dùng actual weather tuần tới | Quan sát thời tiết tương lai | Dùng **weather forecast issued before origin** nếu có archive |

**Quy tắc ngắn:** `shift(1)` **cần thiết** cho nhiều đặc trưng dựa trên target, nhưng **không đủ** cho nguồn có **độ trễ công bố lớn hơn một kỳ**.

## 7. Bài toán tự kiểm tra: tại origin 03/08, biết những gì?

Tại **thứ Hai 03/08/2026 09:00**, các nhãn đã final:
- Tuần 06/07: **80**.
- Tuần 13/07: **92**.
- Tuần 20/07: **88**.
- Tuần 27/07: **100**, được công bố **03/08 08:00**.

Dự báo mục tiêu: `y_{03/08}=96` là **nhãn chưa biết** tại origin.

Các feature lịch sử hợp lệ:

\[
\begin{aligned}
\mathrm{lag1}_{03/08}&=y_{27/07}=\boxed{100},\\
\mathrm{lag2}_{03/08}&=y_{20/07}=\boxed{88},\\
\mathrm{lag3}_{03/08}&=y_{13/07}=\boxed{92},\\
\mathrm{rolling3}_{03/08}
&=\frac{100+88+92}{3}
=\boxed{93{,}33\text{ booking}}.
\end{aligned}
\]

**Promo plan 03/08** bằng 0 và đã khóa **31/07 17:00**, nên được dùng. **Actual ad spend tuần 27/07** chưa được công bố tới **05/08 11:00**, nên `spend_lag1` là leak. **Actual spend tuần 20/07 =26** đã công bố **29/07 11:00**, nên `spend_lag2=26` hợp lệ.

### 7.1. Kiểm tra điều kiện công bố dưới dạng bảng

| Candidate feature tại 03/08 09:00 | Giá trị | `known_at` | Dùng? |
|---|---:|---|---|
| `lag1 orders` | **100** | 03/08 08:00 | **Có** |
| `rolling3 orders` | **93,33** | Mốc muộn nhất trong ba nhãn: 03/08 08:00 | **Có** |
| `promo_plan` | **0** | 31/07 17:00 | **Có** |
| `spend_lag2` | **26** | 29/07 11:00 | **Có** |
| `spend_lag1` | **28** | 05/08 11:00 | **Không** |
| `orders_final current week` | **96** | 10/08 08:00 | **Không** |

Không đổi `spend_lag1` thành 0 hay bfill từ dữ liệu sau chỉ để điền kín matrix. Nếu thật sự muốn dùng spend gần thời điểm dự báo, cần một nguồn **estimate/nowcast của chi phí quảng cáo đã có tại origin**, có cột prediction version và sai số riêng.

## 8. Quản lý giả định: “biết trước” cần chứng cứ

Những biến thường có thể biết trước một origin:
- Số ngày của tuần, tháng/quý, thứ/ngày lễ **được công bố trước**;
- Kế hoạch marketing **đã phê duyệt và đóng phiên bản**;
- Giá/khuyến mãi **đã công bố** trong hợp đồng hoặc lịch triển khai;
- Booking/đặt trước của **tương lai** nếu đã được tạo và visible trước origin, và hợp đồng mục tiêu cho phép dùng;
- Dự báo thời tiết **có bản lưu forecast issue time** trước origin.

Nhưng **không mặc định** lịch tương lai luôn chắc chắn: lịch chuyến bay, chương trình khuyến mãi và giá có thể sửa sau origin. Phải lấy **planned version as-of**, không lấy lịch đã thực thi từ end-of-week report.

Nếu dùng dữ liệu ngày lễ công khai, vẫn cần xác nhận phiên bản lịch vào thời điểm forecast lịch sử: một **ngày nghỉ đột xuất được công bố sau origin** không thể được dự báo ngược như biết trước.

**Cảnh báo quyền riêng tư:** Không cần mang danh tính khách hàng vào mẫu tuần nếu mục tiêu là tổng booking; dùng aggregate và tuân thủ phân quyền/truy xuất nguồn.

## 9. Tạo supervised samples đúng thời điểm

Mỗi observation ứng với **một lần phát dự báo tuần w lúc thứ Hai 09:00**. Giá trị `y_w` ở hàng đó là **target để chấm về sau**, không phải đặc trưng đầu vào của tuần đó.

\[
\mathrm{lag1}_w=y_{w-1},\quad
\mathrm{lag2}_w=y_{w-2},\quad
\mathrm{lag3}_w=y_{w-3},\quad
\mathrm{MA3}_w=\frac{y_{w-1}+y_{w-2}+y_{w-3}}3.
\]

Các đặc trưng còn có `promo_plan_w` đã khóa trước tuần và `spend_lag2_w=actual\_ad\_spend_{w-2}` đã công bố. Không dùng `spend_lag1` vì spend tuần trước chỉ được chốt vào **thứ Tư sau tuần**, tức **sau origin thứ Hai**.

### 9.1. Ba hàng đầu không đủ lịch sử

Tuần **27/07** là hàng đầu có đủ `lag1=88` (20/07), `lag2=92` (13/07), `lag3=80` (06/07), `MA3=(88+92+80)/3=86,67`. `spend_lag2` thuộc **13/07**, đã công bố **22/07 11:00**, nên được dùng.

Ba tuần 06/07, 13/07 và 20/07 phải để **khuyết lag3** hoặc làm khởi động theo policy rõ ràng; **không `bfill` từ tương lai**. Sau khi bỏ ba hàng chưa đủ lag trong bộ này còn **17 supervised samples**.

### 9.2. Forecast origin khác thì shift khác

Nếu phát dự báo **thứ Sáu 17:00 trước tuần**, nhãn của tuần đang diễn ra **chưa final** cho tới thứ Hai sau đó, do vậy `lag1` không còn tự được biết. Mỗi bài toán cần ghi `forecast_origin_at` và `label_release_rule`; không tái sử dụng feature engineering chỉ vì cùng target weekly.

## 10. Chia train/validation/test không đảo thứ tự

Từ **17 hàng đủ lag**:

| Phần | Các tuần target (ngày thứ Hai 2026) | Số hàng | Mục đích |
|---|---|---:|---|
| **Train** | **27/07–28/09** | **10** | Fit model/transformer khi validation bắt đầu |
| **Validation** | **05/10, 12/10, 19/10** | **3** | Chọn baseline và tuning |
| **Holdout test** | **26/10, 02/11, 09/11, 16/11** | **4** | Đánh giá cuối, không chọn lại sau khi xem |

### 10.1. Train label phải matured trước origin đánh giá

Target của tuần **28/09** final vào **05/10 08:00**, trước origin validation đầu **05/10 09:00**. Vì vậy có thể fit mô hình dùng cả tuần 28/09.

Target tuần **19/10** final **26/10 08:00**, trước origin test đầu **26/10 09:00**. Sau khi chọn model/parameter trên validation, ta có thể **refit trên train+validation** để phát các dự báo test one-step.

Không được fit dùng `y_{26/10}` tại 26/10 09:00, vì nhãn này chỉ final **02/11 08:00**. Càng không dùng nhãn test 02/11–16/11 để chọn tham số mô hình.

### 10.2. Gap/embargo khi nhãn trễ hoặc khoảng target chồng nhau

Nếu target tuần 28/09 **chỉ chốt vào 05/10 12:00**, nó không được tham gia training trước validation 05/10 09:00. Khi label có release lag 2 tuần hoặc target là tổng 4 tuần, cần **purge** các hàng chưa mature/chồng target window và có thể áp **embargo** hợp lý. Không đặt gap tùy ý 1 hay 2 tuần mà bỏ qua **thời điểm nhãn thực sự khả dụng**.

**Số hàng nhỏ của ví dụ chỉ để học phương pháp**, không đại diện đủ năm/mùa vụ để đưa ra khẳng định mô hình tốt trong vận hành dài hạn.

## 11. Baseline 1: dự báo bằng giá trị tuần trước

\[
\widehat y_w^{\mathrm{lag1}}=y_{w-1}.
\]

| Tuần validation | Actual `y_w` | Lag1 forecast | `|error|` |
|---|---:|---:|---:|
| **05/10** | **127** | **116** | **11** |
| **12/10** | **123** | **127** | **4** |
| **19/10** | **131** | **123** | **8** |
| **Tổng** | — | — | **23** |

\[
\mathrm{MAE}_{val,\mathrm{lag1}}
=\frac{11+4+8}{3}=\frac{23}{3}
\approx\boxed{7{,}67\ \text{booking/tuần}}.
\]

Một mô hình phức tạp ít nhất cần vượt được mốc dự báo có sẵn, hợp lệ theo thời gian này; không chỉ có R² cao trên tập shuffle.

## 12. Baseline 2: trung bình trượt ba tuần trước

\[
\widehat y_w^{\mathrm{MA3}}
=\frac{y_{w-1}+y_{w-2}+y_{w-3}}3.
\]

| Tuần validation | Ba nhãn trước, cũ→mới | MA3 forecast | Actual | `|error|` |
|---|---|---:|---:|---:|
| **05/10** | 113,120,116 | **116,33** | **127** | **10,67** |
| **12/10** | 120,116,127 | **121,00** | **123** | **2,00** |
| **19/10** | 116,127,123 | **122,00** | **131** | **9,00** |

\[
\mathrm{MAE}_{val,\mathrm{MA3}}
=\frac{\frac{32}{3}+2+9}{3}
=\frac{65}{9}\approx\boxed{7{,}22}.
\]

MA3 có MAE validation **7,22** thay vì lag1 **7,67** trên **ba tuần giả định**. Ta có thể chọn MA3 để minh họa cách chọn baseline qua validation; không kết luận ưu thế bền vững với mẫu quá nhỏ.

## 13. Chấm holdout test một lần

Holdout gồm **26/10, 02/11, 09/11, 16/11**. Chỉ chấm sau khi `y_{16/11}` được công bố **23/11 08:00**.

| Tuần test | Actual | Lag1 | `|e|` lag1 | MA3 | `|e|` MA3 |
|---|---:|---:|---:|---:|---:|
| **26/10** | **128** | 131 | **3** | **127,00** | **1,00** |
| **02/11** | **136** | 128 | **8** | **127,33** | **8,67** |
| **09/11** | **133** | 136 | **3** | **131,67** | **1,33** |
| **16/11** | **142** | 133 | **9** | **132,33** | **9,67** |
| **Tổng `|e|`** | — | — | **23** | — | **20,67** |

\[
\mathrm{MAE}_{test,\mathrm{lag1}}
=23/4=\boxed{5{,}75\ \text{booking/tuần}},
\]

\[
\mathrm{MAE}_{test,\mathrm{MA3}}
=\frac{\frac{62}{3}}4
=\frac{31}{6}
\approx\boxed{5{,}17\ \text{booking/tuần}}.
\]

Tổng actual test `128+136+133+142=\boxed{539}`. WAPE từ bốn tuần:

\[
\mathrm{WAPE}
=\frac{\sum|y-\widehat y|}{\sum|y|}
=\frac{62/3}{539}
=\frac{62}{1617}
\approx\boxed{3{,}83\%}.
\]

Trong ví dụ target không âm và tổng >0. Khi chuỗi có nhiều zero/khác scale hoặc khoảng test quá ít, WAPE có thể khó diễn giải; không trung bình WAPE của từng phân nhóm rồi gọi là global WAPE.

### 13.1. MAE không phản ánh hướng sai số

Bốn forecast MA3 đều **thấp hơn actual**, nên mean signed error `\mathrm{mean}(y-\hat y)=+5,17` booking/tuần. Điều này đáng chú ý nếu xếp ca theo dự báo: **underforecast** có thể tốn kém hơn overforecast. Nên báo cùng **signed bias**, sai số theo kênh/khu vực, percentile và độ bất định.

Kết quả 5,17 so với 5,75 trên **chỉ bốn tuần** không đủ chứng minh MA3 ổn định tốt hơn về lâu dài. Đánh giá production cần nhiều rolling-origin folds, kiểm soát mùa vụ, drift và chi phí quyết định.

## 14. Rolling one-step không phải dự báo bốn tuần phát một lần

Tại origin **09/11 09:00**, dự báo tuần 09/11 được phép dùng `y_{02/11}=136` vì số liệu đã công bố **09/11 08:00**.

Nhưng nếu phát một lần **26/10 09:00** để dự báo bốn tuần:

\[
(\widehat y_{26/10},\widehat y_{02/11},
\widehat y_{09/11},\widehat y_{16/11}),
\]

thì **không được dùng** `y_{26/10}=128` để dự báo 02/11 hoặc `y_{02/11}=136` để dự báo 09/11, vì chúng chưa biết tại **origin chung 26/10**.

Ba hướng triển khai multi-step:
1. **Recursive**: đưa **forecast** của bước trước vào các lag bước tiếp theo, propagate uncertainty;
2. **Direct per horizon**: fit model riêng cho `h=1,2,3,4`, có target window và training label maturity phù hợp;
3. **Multi-output**: dự báo vector bốn tuần từ một snapshot input tại origin.

**Không báo MAE rolling one-step là chất lượng forecast 4 tuần issued once**. Nếu quyết định cần lên kế hoạch nhân sự cho bốn tuần từ ngày 26/10, phải backtest đúng horizon đó.

## 15. Rolling-origin evaluation, transformers và cutoff

```mermaid
flowchart TD
    A["Chốt origin, horizon, label release rule"] --> B["Dựng feature snapshot known-at-origin"]
    B --> C{"Từng feature available_at <= origin?"}
    C -->|Không| D["STOP: sửa lag, as-of join, publication rule"]
    C -->|Có| E["Chỉ giữ train labels matured trước fold"]
    E --> F["Fit imputer/scaler/encoder trên train"]
    F --> G["Transform validation; predict one-step origins"]
    G --> H["Chọn mô hình/parameter từ validation"]
    H --> I["Freeze design; refit train+val trước test origin"]
    I --> J["Chấm holdout một lần, không tune lại"]
    J --> K["Báo MAE, WAPE, bias, coverage, slices"]
```

### 15.1. Expanding và sliding windows

- **Expanding**: ở origin validation 05/10 fit bằng labels chốt tới 28/09; origin 12/10 có thể thêm tuần 05/10; origin 19/10 có thể thêm tuần 12/10.
- **Sliding**: chỉ giữ N tuần gần nhất có nhãn matured để đáp ứng nonstationarity. Chọn N bằng train/validation, **không thử nhiều N trên test rồi chọn kết quả đẹp**.
- **Scaler/Imputer/Encoder**: phải fit trong training window của từng fold và transform validation/test; không fit toàn data trước khi split.
- **Feature selection/target encoding**: cũng phải nằm **bên trong fold**. Encoder tính mean target của danh mục từ cả test là leakage.
- **Model retrain**: cần lưu `model_version`, `training_data_cutoff`, feature-data snapshot cho từng forecast.

## 16. Tiêu chí nghiệm thu trước khi nhìn kết quả test

Một kế hoạch dự báo đáng tin cậy cần ghi:
- Target, unit, timezone, forecast origin và **forecast horizon**;
- Lịch phát hành target và từng nguồn covariates; `available_at≤origin`;
- Data completeness, calendar spine và policy cho tuần chưa final;
- Baselines (lag1, trailing mean), phương thức rolling validation, holdout test;
- MAE, WAPE, signed bias và các phân khúc theo mục đích kinh doanh;
- Quy trình fit transformations chỉ trên train;
- Cơ chế cập nhật model, nhận diện revision, drift, lỗi trễ dữ liệu và fallback;
- Tác động vận hành của underforecast/overforecast khi dùng dự báo xếp ca.

**Dự báo chính xác không tự chứng minh chiến dịch marketing gây ra booking.** Muốn xác định nhân quả cần thí nghiệm, quasi-experiment hoặc phương pháp kiểm soát gây nhiễu phù hợp.

## 17. Python: dựng 20 tuần và lịch “khi nào được biết”

Đoạn mã sử dụng **Python 3/pandas/NumPy**, không cần file ngoài. Người học có thể chạy theo thứ tự các mục; trong bước viết tài liệu **không thực thi code hoặc Content QA học thuật**.

```python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
weeks = pd.date_range(
    start="2026-07-06", periods=20, freq="7D", tz=TZ
)
orders = [
    80, 92, 88, 100, 96, 104, 98, 110, 106, 118,
    113, 120, 116, 127, 123, 131, 128, 136, 133, 142
]
promo = [
    0, 0, 1, 0, 0, 1, 0, 0, 1, 0,
    1, 0, 0, 1, 0, 1, 1, 0, 0, 1
]
spend = [
    25, 31, 26, 28, 30, 33, 29, 35, 34, 40,
    37, 42, 41, 44, 43, 45, 46, 47, 46, 49
]

df = pd.DataFrame({
    "week_start": weeks,
    "orders_final": orders,
    "promo_plan": promo,
    "actual_ad_spend_k": spend,
})

# Origin: Monday 09:00 (week_start là Monday 00:00).
df["origin_at"] = (
    df["week_start"] + pd.Timedelta(hours=9)
)
# Nhãn của tuần w final Monday kế tiếp 08:00.
df["orders_known_at"] = (
    df["week_start"] +
    pd.Timedelta(days=7, hours=8)
)
# Kế hoạch promo tuần w khóa Friday trước đó 17:00.
df["promo_known_at"] = (
    df["week_start"] -
    pd.Timedelta(days=3) +
    pd.Timedelta(hours=17)
)
# Actual spend tuần w được xác nhận Wednesday tuần kế 11:00.
df["spend_known_at"] = (
    df["week_start"] +
    pd.Timedelta(days=9, hours=11)
)

assert len(df) == 20
assert df["week_start"].is_unique
assert df["week_start"].is_monotonic_increasing
assert df["orders_final"].ge(0).all()
assert df["promo_plan"].isin([0, 1]).all()
assert (df["promo_known_at"] <= df["origin_at"]).all()
# Ngay tại origin, nhãn cùng tuần CHƯA thể được biết.
assert (df["orders_known_at"] > df["origin_at"]).all()
# Actual spend cùng tuần cũng chưa thể biết.
assert (df["spend_known_at"] > df["origin_at"]).all()
```

**Giải thích:** `orders_final` xuất hiện ở dataframe để tạo **supervised labels và chấm điểm sau này**. Ở production forecast trước khi tuần diễn ra, **không phải bạn có một hàng với `orders_final` tương lai**. Khi dựng feature, cần đảm bảo mọi phép tham chiếu chỉ lấy nhãn đã final trước origin.

## 18. Python: tạo lag và trailing rolling **có kiểm tra thời điểm công bố**

```python
# Lag features dùng booking đã final của tuần trước.
for k in [1, 2, 3]:
    df[f"orders_lag{k}"] = df["orders_final"].shift(k)
    df[f"orders_lag{k}_known_at"] = (
        df["orders_known_at"].shift(k)
    )

# QUAN TRỌNG: shift(1) TRƯỚC rolling(3).
df["orders_ma3"] = (
    df["orders_final"].shift(1).rolling(
        window=3, min_periods=3
    ).mean()
)

# Spend có độ trễ công bố, phải dùng lag2 tại Monday 09:00.
df["spend_lag2"] = df["actual_ad_spend_k"].shift(2)
df["spend_lag2_known_at"] = df["spend_known_at"].shift(2)

# Candidate bị rò rỉ: actual spend tuần trước chỉ final Wed sau origin.
df["spend_lag1_UNSAFE"] = df["actual_ad_spend_k"].shift(1)
df["spend_lag1_known_at"] = df["spend_known_at"].shift(1)

required = [
    "orders_lag1", "orders_lag2", "orders_lag3",
    "orders_ma3", "spend_lag2", "promo_plan"
]
samples = df.dropna(subset=required).copy()

assert len(samples) == 17
assert samples.iloc[0]["week_start"] == pd.Timestamp(
    "2026-07-27", tz=TZ
)
assert samples.loc[
    samples["week_start"] == pd.Timestamp("2026-08-03", tz=TZ),
    "orders_ma3"
].iloc[0] == (100 + 88 + 92) / 3

# Không chỉ shift về quá khứ: phải kiểm known_at của TỪNG lag.
for k in [1, 2, 3]:
    assert (
        samples[f"orders_lag{k}_known_at"] <= samples["origin_at"]
    ).all()

# MA3 dùng 3 nhãn quá khứ => phải biết cả ba.
ma3_latest_known_at = pd.concat(
    [
        samples["orders_lag1_known_at"],
        samples["orders_lag2_known_at"],
        samples["orders_lag3_known_at"]
    ], axis=1
).max(axis=1)
assert (ma3_latest_known_at <= samples["origin_at"]).all()

assert (
    samples["spend_lag2_known_at"] <= samples["origin_at"]
).all()
assert (
    samples["promo_known_at"] <= samples["origin_at"]
).all()

# Chứng minh spend lag1 không được sử dụng với lịch này:
assert (
    samples["spend_lag1_known_at"] > samples["origin_at"]
).all()
assert "spend_lag1_UNSAFE" not in required
assert "orders_final" not in required

print(samples[[
    "week_start", "origin_at", "orders_final",
    "orders_lag1", "orders_lag2", "orders_lag3",
    "orders_ma3", "promo_plan", "spend_lag2"
]].head())
```

### 18.1. Vì sao kiểm tra này mạnh hơn `shift(1)` đơn thuần?

`shift(1)` ngầm giả định nhãn tuần trước **đã có sẵn** vào thời điểm ra dự báo. Điều đó đúng với `orders_final` của bộ học vì công bố **08:00** trước origin **09:00**; không đúng với `actual_ad_spend_k` vì công bố **thứ Tư sau origin**.

Trong hệ thống thật, `known_at` phải được lấy từ **bảng version/release/ingestion thực**. Một schedule được “giả định” mà pipeline thực tế thường trễ vẫn có thể gây leakage. Cần **data availability SLA**, watermark và fallback cho dữ liệu chưa hoàn chỉnh.

### 18.2. Điền thiếu phải phân biệt nguyên nhân

Không lấp `NaN` lịch sử một cách mù quáng:
- `NaN` của `lag3` ba tuần đầu: **thiếu lịch sử thực**, có thể loại các samples đó.
- `NaN` vì ETL mất tuần: **dữ liệu không đầy đủ**, có thể hoãn forecast/đi fallback và cảnh báo.
- `NaN` của actual spend ở origin: **chưa được công bố**, không thể bfill bằng số được công bố sau origin.
- `0` là giá trị thật nếu tuần không có đơn hoặc chi phí thật sự bằng 0 sau khi xác nhận đủ nguồn.

## 19. Python: phân chia thời gian và tự kiểm tra label maturity

```python
train_end = pd.Timestamp("2026-09-28", tz=TZ)
val_end = pd.Timestamp("2026-10-19", tz=TZ)

train = samples.loc[
    samples["week_start"] <= train_end
].copy()
val = samples.loc[
    (samples["week_start"] > train_end)
    & (samples["week_start"] <= val_end)
].copy()
test = samples.loc[
    samples["week_start"] > val_end
].copy()

assert (len(train), len(val), len(test)) == (10, 3, 4)
assert train["week_start"].max() < val["week_start"].min()
assert val["week_start"].max() < test["week_start"].min()

# Tuần train cuối 28/09 chỉ final 05/10 08:00,
# vẫn TRƯỚC origin validation đầu 05/10 09:00.
assert (
    train["orders_known_at"] <= val["origin_at"].min()
).all()

# Sau chọn model bằng validation, có thể refit trước test origin
# vì tuần validation cuối 19/10 final 26/10 08:00.
train_val = pd.concat([train, val]).sort_values("week_start")
assert (
    train_val["orders_known_at"] <= test["origin_at"].min()
).all()

# Nhãn các tuần test CHƯA available ở origin của chính chúng.
assert (
    test["orders_known_at"] > test["origin_at"]
).all()

print("train:", train["week_start"].dt.strftime("%d/%m").tolist())
print("validation:", val["week_start"].dt.strftime("%d/%m").tolist())
print("test:", test["week_start"].dt.strftime("%d/%m").tolist())
```

**Đặc biệt:** Kết quả chấm holdout sau **23/11** được phép đọc **actual của các tuần test** để tính MAE/WAPE. Nhưng prediction cho test origin 26/10 phải đã được **phát/tái hiện chỉ với dữ liệu known-at 26/10**. Hai việc khác nhau: **tạo dự báo** vs **chấm nhãn khi nó đã mature**.

## 20. Python: baseline, MAE, WAPE và signed bias

```python
def metrics(frame, prediction_column):
    y = frame["orders_final"].to_numpy(dtype=float)
    yhat = frame[prediction_column].to_numpy(dtype=float)
    residual = y - yhat
    total_y = np.abs(y).sum()
    return {
        "n_weeks": len(frame),
        "mae": np.abs(residual).mean(),
        "wape": (
            np.abs(residual).sum() / total_y
            if total_y > 0 else np.nan
        ),
        "signed_bias_y_minus_pred": residual.mean(),
    }

val = val.assign(
    pred_lag1=val["orders_lag1"],
    pred_ma3=val["orders_ma3"],
)
test = test.assign(
    pred_lag1=test["orders_lag1"],
    pred_ma3=test["orders_ma3"],
)

val_lag1 = metrics(val, "pred_lag1")
val_ma3 = metrics(val, "pred_ma3")

assert np.isclose(val_lag1["mae"], 23 / 3)
assert np.isclose(val_ma3["mae"], 65 / 9)
assert val_ma3["mae"] < val_lag1["mae"]
print("Validation lag1:", val_lag1)
print("Validation trailing3:", val_ma3)

# Chốt lựa chọn baseline trên validation, KHÔNG nhìn test để chọn.
chosen_baseline = "pred_ma3"
assert chosen_baseline == "pred_ma3"

test_lag1 = metrics(test, "pred_lag1")
test_ma3 = metrics(test, chosen_baseline)

assert np.isclose(test_lag1["mae"], 5.75)
assert np.isclose(test_ma3["mae"], 31 / 6)
assert np.isclose(test_ma3["wape"], 62 / 1617)
assert np.isclose(
    test_ma3["signed_bias_y_minus_pred"], 31 / 6
)
assert test["orders_final"].sum() == 539
assert test["pred_ma3"].round(2).tolist() == [
    127.00, 127.33, 131.67, 132.33
]

print("Holdout lag1:", test_lag1)
print("Holdout chosen baseline:", test_ma3)
```

**Điểm kiểm tra độc lập:** Kết quả dự kiến trên val MA3 **7,22**, trên test MA3 **5,17 booking/tuần**, WAPE **3,83%**, signed bias **+5,17**. Các con số này là **mô tả bốn tuần giả định**, không phải lời hứa chất lượng dự báo thực.

### 20.1. Một lưu ý về độ chính xác khi `assert` số thập phân

Không kiểm tra `mean_error == 5.166666666` bằng dấu `==` với số dấu phẩy động; dùng `np.isclose` hoặc kiểm tra trên phân số. Với `orders_final` là số đếm nguyên, trung bình ba tuần có thể là số thập phân; **không làm tròn prediction trước khi tính MAE**, chỉ làm tròn để hiển thị.

## 21. Python: minh họa cách chia đúng với pipeline mô hình

Nếu muốn dùng mô hình tuyến tính có regularization, **mọi bước học từ dữ liệu** phải fit bằng **train** rồi chấm **validation**. Sau khi chọn tham số trên validation, mới refit **train+validation** trước test.

```python
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error

feature_cols = [
    "orders_lag1", "orders_lag2", "orders_lag3",
    "orders_ma3", "promo_plan", "spend_lag2"
]
# Danh sách features đã được QA known_at trong mục 18.
assert "orders_final" not in feature_cols
assert "spend_lag1_UNSAFE" not in feature_cols

candidate_alphas = [1.0, 10.0, 100.0]
validation_scores = {}
for alpha in candidate_alphas:
    pipeline = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        Ridge(alpha=alpha)
    )
    # Fit imputer, scaler và Ridge CHỈ trên train.
    pipeline.fit(train[feature_cols], train["orders_final"])
    preds = pipeline.predict(val[feature_cols])
    validation_scores[alpha] = mean_absolute_error(
        val["orders_final"], preds
    )

best_alpha = min(validation_scores, key=validation_scores.get)
print("Chosen alpha from validation:", best_alpha)

# Chỉ sau khi khóa design mới refit tất cả matured train+val.
final_model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    Ridge(alpha=best_alpha)
)
final_model.fit(
    train_val[feature_cols], train_val["orders_final"]
)

# Mỗi hàng test mô phỏng một dự báo phát tại origin tuần đó.
# Lags của những tuần test trước chỉ được dùng khi đến origin sau
# và nhãn đã final (08:00 thứ Hai). Đây là ROLLING ONE-STEP.
test_predictions = final_model.predict(test[feature_cols])
test_mae_ridge = mean_absolute_error(
    test["orders_final"], test_predictions
)
print("Ridge holdout MAE, once:", test_mae_ridge)
```

**Không đưa ra kết quả Ridge cụ thể khi chưa chạy code**. Với **10 train rows và 3 validation rows**, 6 features đã là tương đối nhiều; mục đích là minh họa **pipeline không leakage**, không phải khuyến nghị dùng Ridge vì kết quả chắc chắn tốt hơn MA3.

### 21.1. Vẫn có thể leak dù pipeline fit đúng!

- `feature_cols` có một cột “campaign success” chỉ biết sau tuần → pipeline không cứu được.
- Nhãn train đã được backfill từ tương lai dù origin trước đó chưa có → leakage trong bảng.
- Promo plan đã bị thay bằng **actual deployed plan** sau tuần → revision leakage.
- Test được xem đi xem lại để sửa features/alpha → model selection leakage.
- Cùng tuần/khách xuất hiện trong nhiều rows thuộc các folds không độc lập (khi multi-series) → cần group/time-aware evaluation.

**Định nghĩa rõ dòng dữ liệu trước khi tối ưu thuật toán.**

## 22. R: tạo features với nguồn dữ liệu có thời điểm phát hành

Bản **base R** sau hoàn toàn độc lập với Python và không cần file ngoài. Dùng `Date` cho tuần và `POSIXct` với timezone Việt Nam cho thời điểm biết dữ liệu.

```r
tz <- "Asia/Ho_Chi_Minh"
weeks <- as.Date("2026-07-06") + 7 * (0:19)
orders <- c(
  80,92,88,100,96,104,98,110,106,118,
  113,120,116,127,123,131,128,136,133,142
)
promo <- c(
  0,0,1,0,0,1,0,0,1,0,
  1,0,0,1,0,1,1,0,0,1
)
spend <- c(
  25,31,26,28,30,33,29,35,34,40,
  37,42,41,44,43,45,46,47,46,49
)

# Timestamp có timezone, không dựa vào locale hệ thống.
origins <- as.POSIXct(paste(weeks, "09:00:00"), tz=tz)
label_known <- as.POSIXct(
  paste(weeks+7, "08:00:00"), tz=tz
)
promo_known <- as.POSIXct(
  paste(weeks-3, "17:00:00"), tz=tz
)
spend_known <- as.POSIXct(
  paste(weeks+9, "11:00:00"), tz=tz
)

lag_num <- function(x,k) {
  stopifnot(k>=1L, k<length(x))
  c(rep(NA_real_, k), head(as.numeric(x), -k))
}
df <- data.frame(
  week=weeks, y=orders, promo_plan=promo,
  actual_spend_k=spend, origin_at=origins,
  label_known_at=label_known,
  promo_known_at=promo_known, spend_known_at=spend_known
)
df$lag1 <- lag_num(df$y, 1L)
df$lag2 <- lag_num(df$y, 2L)
df$lag3 <- lag_num(df$y, 3L)
df$ma3 <- (df$lag1+df$lag2+df$lag3)/3
df$spend_lag2 <- lag_num(df$actual_spend_k, 2L)

samples <- df[complete.cases(
  df[,c("lag1","lag2","lag3","ma3","spend_lag2")]
),,drop=FALSE]
stopifnot(
  nrow(df)==20L,
  nrow(samples)==17L,
  samples$week[1] == as.Date("2026-07-27"),
  all(df$label_known_at > df$origin_at),
  all(df$promo_known_at <= df$origin_at)
)

# Point-in-time QA: kiểm known_at của từng lag theo index tuần.
for (i in 4:20) {
  stopifnot(
    label_known[i-1] <= origins[i],
    label_known[i-2] <= origins[i],
    label_known[i-3] <= origins[i],
    spend_known[i-2] <= origins[i],
    spend_known[i-1] > origins[i],
    promo_known[i] <= origins[i]
  )
}
aug03 <- df[df$week == as.Date("2026-08-03"),]
stopifnot(
  aug03$lag1==100, aug03$lag2==88, aug03$lag3==92,
  isTRUE(all.equal(aug03$ma3, 280/3)),
  aug03$spend_lag2==26
)

train <- samples[samples$week<=as.Date("2026-09-28"),,drop=FALSE]
val <- samples[
  samples$week>=as.Date("2026-10-05") &
  samples$week<=as.Date("2026-10-19"),,drop=FALSE
]
test <- samples[samples$week>=as.Date("2026-10-26"),,drop=FALSE]
stopifnot(
  nrow(train)==10L, nrow(val)==3L, nrow(test)==4L,
  max(train$week)<min(val$week),
  max(val$week)<min(test$week),
  all(train$label_known_at <= min(val$origin_at)),
  all(rbind(train,val)$label_known_at <= min(test$origin_at))
)
```

Dùng lịch phát hành **thực tế** thay cho giả định khi triển khai. Nếu trong warehouse có dữ liệu đã backfill, `label_known_at` phải tương ứng phiên bản **đã được biết ở origin**, không được sửa ngược.

### 22.1. R: đối chiếu baseline

```r
score <- function(y,pred) {
  stopifnot(length(y)==length(pred), all(is.finite(pred)))
  e <- y-pred
  c(
    MAE=mean(abs(e)),
    WAPE=if(sum(abs(y))>0) sum(abs(e))/sum(abs(y))
         else NA_real_,
    mean_error=mean(e)
  )
}
val_lag1 <- score(val$y,val$lag1)
val_ma3 <- score(val$y,val$ma3)

stopifnot(
  isTRUE(all.equal(unname(val_lag1["MAE"]),23/3)),
  isTRUE(all.equal(unname(val_ma3["MAE"]),65/9))
)
# Chốt lựa chọn theo validation; không nhìn test để chọn.
choice <- "ma3"
test_lag1 <- score(test$y,test$lag1)
test_ma3 <- score(test$y,test[[choice]])

stopifnot(
  isTRUE(all.equal(unname(test_lag1["MAE"]),23/4)),
  isTRUE(all.equal(unname(test_ma3["MAE"]),31/6)),
  isTRUE(all.equal(unname(test_ma3["WAPE"]),62/1617)),
  sum(test$y)==539
)
print(rbind(
  validation_lag1=val_lag1, validation_ma3=val_ma3,
  test_lag1=test_lag1, test_ma3=test_ma3
))
```

**Không tự chuẩn hóa bằng `scale(df$feature)` trên cả chuỗi trước khi chia train/validation/test.** Với `lm`, `glm` hoặc các workflow modeling khác, toàn bộ preprocessing và chọn features phải diễn ra **bên trong từng training fold**. Với nhiều chuỗi, tạo lag **riêng theo series ID**, không shift nối giữa địa bàn.

## 23. Bốn lớp kiểm toán dữ liệu dự báo

| Lớp | Câu hỏi kiểm tra | Lỗi thường gặp |
|---|---|---|
| **Business validity** | Target/grain/tuần có đúng định nghĩa, đủ nguồn? | Đếm nhiều lần cùng booking; tuần thiếu coi là zero |
| **Availability** | Value có thể được biết tại `origin`? | Dùng ad spend lag1 chưa final |
| **Versioning** | Có đúng phiên bản **được biết ở origin**? | Dùng giá trị sửa sau origin trong backtest |
| **Modeling** | Train/transformer/tuning có học từ validation/test? | Scaling toàn data, target encoding qua các folds |

### 23.1. Dữ liệu sơ bộ có thể được dùng nếu có lịch sử phát hành

**Ví dụ độc lập:** Actual spend tuần trước chưa final tới thứ Tư, nhưng nhà cung cấp có một **ước lượng chi tiêu** phát **thứ Hai 07:00**. Có thể dùng `estimated_spend_last_week_asof_07` nếu:

- Có bản **archive** cho từng origin quá khứ;
- Bản đó thực sự accessible trong production;
- Backtest không thay ước lượng bằng `actual_spend_final` được xác nhận thứ Tư;
- Sai số và độ trễ của estimate được giám sát riêng.

Nếu không có archive, cần dùng `spend_lag2`, forecast/fallback hoặc bỏ feature; **không lấy hiện trạng warehouse rồi giả là đã biết sớm**.

### 23.2. Một bảng tương lai có thể được dùng nếu thực sự đã biết

Lịch thứ trong tuần, ngày nghỉ đã công bố, kế hoạch khuyến mãi khóa trước origin và **weather forecast có issue timestamp cũ** có thể hợp lệ dù nói về tương lai. Nhưng **actual weather**, booking của tuần chưa kết thúc, promo thực chạy và doanh thu thực hiện tuần đó **không hợp lệ** nếu chưa biết.

Với các kế hoạch có sửa đổi, lấy **planned version latest as-of origin**, không lấy **actual implemented plan** sau tuần. Nếu một ngày nghỉ đột xuất chỉ được công bố sau origin, không được quay lại backtest như đã biết trước.

## 24. Nhiều chuỗi, nhóm phân khúc và sự rò rỉ gián tiếp

- Khóa quan sát thường là `series_id×week_start`; kiểm unique và calendar completeness cho từng chuỗi.
- Tính rolling/lag **theo từng series_id**; không lấy tuần trước của nhóm khác do sort toàn bảng.
- Split **theo thời gian trên toàn bộ nhóm**, tránh cùng tuần của một nhóm nằm train nhưng nhóm khác nằm validation/test nếu mô hình có shared features dùng nhãn của nhóm kia.
- Tổng booking của tất cả địa bàn trong **chính tuần target** không được dùng làm feature cho một địa bàn; tổng của tuần trước chỉ an toàn nếu tất cả thành phần đã được công bố tại origin.
- Mapping nhóm/segment thay đổi cũng phải là **version as-of**, không gán nhóm hiện tại cho toàn bộ lịch sử một cách ngầm định.
- Với cold-start chưa đủ lag, dùng baseline/pooled model đã fit từ quá khứ và báo coverage; không bfill từ tương lai.
- Các feature như “retention sau 30 ngày”, “lifetime value” hay “conversion cuối funnel” có thể phải đợi cohort matured; dùng số chưa biết tại origin là **target leakage qua feature phụ**.

**Nhận định:** Một pipeline có vẻ hoàn toàn “dựa vào quá khứ” vẫn có thể leak qua việc nguồn dữ liệu được **công bố muộn**, sửa lịch sử hoặc tính aggregation từ những thành phần tương lai.

## 25. SQL: point-in-time join theo cả **business time và system time**

Trong production, dữ liệu cuối cùng ở warehouse có thể đã được **sửa sau khi dự báo được phát**. As-of join phải tìm đúng **phiên bản được công bố/ingest trước origin**, không chỉ lọc `week_start<forecast_week`.

**Giả định các logical tables/views** (không phải tên bảng thực của một công ty):

- `calendar_week_spine(series_id,week_start)`: một row trên chuỗi và tuần; `week_start` là kiểu `date` thứ Hai local.
- `weekly_orders_versions(series_id,week_start,orders_count,published_at,ingested_at,revision_id)`: giữ các phiên bản số booking tuần đã công bố; cùng business week có thể nhiều revisions.
- `planned_promo_versions(series_id,week_start,plan_flag,approved_at,ingested_at,plan_version)`: kế hoạch promo đã được approved; một tuần có thể nhiều phiên bản.
- `actual_spend_versions(series_id,week_start,amount_k,published_at,ingested_at,revision_id)`: actual marketing spend có lịch công bố muộn.
- Mọi `published_at/ingested_at/approved_at` là `timestamptz` thực, không bị backfill mà xóa dấu thời gian ban đầu.

### 25.1. Sinh forecast origins với timezone chính xác

PostgreSQL-style SQL:

```sql
-- Mỗi tuần tạo origin Monday 09:00 theo Asia/Ho_Chi_Minh.
WITH origins AS (
    SELECT
        series_id,
        week_start AS forecast_week,
        (
            (week_start::timestamp + INTERVAL '9 hours')
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS origin_at
    FROM calendar_week_spine
    WHERE week_start BETWEEN DATE '2026-07-06' AND DATE '2026-11-16'
)
SELECT series_id, forecast_week, origin_at
FROM origins
ORDER BY series_id, forecast_week;
```

**Cảnh báo kiểu dữ liệu:** `week_start` là ngày địa phương, `origin_at` là thời điểm tuyệt đối có timezone. So sánh với `published_at` phải thực hiện giữa các `timestamptz`, không cộng chuỗi giờ không có timezone rồi giả là UTC.

### 25.2. Lấy ba booking lags theo phiên bản được biết tại origin

Không chỉ join tuần trước; cần chọn **revision mới nhất đã công bố và ingest trước origin** cho mỗi tuần quá khứ.

```sql
-- SQL minh họa; tạo một row/series/forecast_week có 3 lags.
WITH origins AS (
    SELECT
        series_id,
        week_start AS forecast_week,
        (
            (week_start::timestamp + INTERVAL '9 hours')
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS origin_at
    FROM calendar_week_spine
    WHERE week_start BETWEEN DATE '2026-07-06' AND DATE '2026-11-16'
),
visible_history AS (
    SELECT
        o.series_id, o.forecast_week, o.origin_at,
        h.week_start AS observed_week,
        o.forecast_week - h.week_start AS lag_days,
        h.orders_count,
        ROW_NUMBER() OVER (
            PARTITION BY o.series_id, o.forecast_week, h.week_start
            ORDER BY h.published_at DESC, h.ingested_at DESC,
                     h.revision_id DESC
        ) AS version_rank
    FROM origins AS o
    JOIN weekly_orders_versions AS h
      ON h.series_id = o.series_id
     AND h.week_start IN (
          o.forecast_week - 7,
          o.forecast_week - 14,
          o.forecast_week - 21
     )
     AND h.published_at <= o.origin_at
     AND h.ingested_at <= o.origin_at
),
snapshot_lags AS (
    SELECT
        series_id, forecast_week,
        MAX(CASE WHEN lag_days = 7
                 THEN orders_count END) AS lag1,
        MAX(CASE WHEN lag_days = 14
                 THEN orders_count END) AS lag2,
        MAX(CASE WHEN lag_days = 21
                 THEN orders_count END) AS lag3
    FROM visible_history
    WHERE version_rank = 1
    GROUP BY series_id, forecast_week
)
SELECT
    o.series_id, o.forecast_week, o.origin_at,
    l.lag1, l.lag2, l.lag3,
    CASE
        WHEN l.lag1 IS NOT NULL
         AND l.lag2 IS NOT NULL
         AND l.lag3 IS NOT NULL
        THEN (l.lag1 + l.lag2 + l.lag3) / 3.0
        ELSE NULL
    END AS trailing3_mean
FROM origins AS o
LEFT JOIN snapshot_lags AS l
  ON l.series_id = o.series_id
 AND l.forecast_week = o.forecast_week
ORDER BY o.series_id, o.forecast_week;
```

**Điều kiện cần cho đoạn này:** `weekly_orders_versions` lưu các phiên bản immutable đúng `published_at/ingested_at`; nếu một revision xảy ra **sau origin**, query sẽ bỏ nó. Nếu nguồn chỉ lưu current value, **không thể tái hiện as-of chính xác** dù có dùng `LAG()`.

**Không dùng `MAX(orders_count)` để chọn phiên bản!** `MAX` ở pivot trên đây chỉ áp dụng **sau khi `version_rank=1` đã giữ đúng một row cho từng tuần lịch sử**. `MAX` trên các revisions khác nhau sẽ ưu tiên giá trị lớn nhất, không phải revision được biết đúng thời điểm.

### 25.3. Kế hoạch tương lai và actual spend với lag công bố

Từ bảng `origins`, dùng `LEFT JOIN LATERAL` để tìm version mới nhất trước origin:

```sql
-- Giả sử đã có view origins(series_id,forecast_week,origin_at).
SELECT
    o.series_id, o.forecast_week, o.origin_at,
    plan.plan_flag AS promo_plan_asof,
    cost.amount_k AS actual_spend_two_weeks_ago_k
FROM origins AS o
LEFT JOIN LATERAL (
    SELECT p.plan_flag
    FROM planned_promo_versions AS p
    WHERE p.series_id = o.series_id
      AND p.week_start = o.forecast_week
      AND p.approved_at <= o.origin_at
      AND p.ingested_at <= o.origin_at
    ORDER BY p.approved_at DESC, p.ingested_at DESC,
             p.plan_version DESC
    LIMIT 1
) AS plan ON TRUE
LEFT JOIN LATERAL (
    SELECT s.amount_k
    FROM actual_spend_versions AS s
    WHERE s.series_id = o.series_id
      AND s.week_start = o.forecast_week - 14
      AND s.published_at <= o.origin_at
      AND s.ingested_at <= o.origin_at
    ORDER BY s.published_at DESC, s.ingested_at DESC,
             s.revision_id DESC
    LIMIT 1
) AS cost ON TRUE;
```

**Không tự `COALESCE(plan_flag,0)`** khi không tìm được kế hoạch: “không có lịch sử công bố” khác “kế hoạch xác nhận không chạy”. Dùng flag missing có nguồn và fallback policy rõ.

### 25.4. Nhãn chỉ được join khi huấn luyện/chấm điểm vào thời điểm hợp lệ

Khi fit model cho origin `o`, chỉ dùng những samples có `target_known_at≤fit_as_of`. Tương tự feature, nhãn target có thể có nhiều revisions: chọn **phiên bản đã được công bố ở fit cutoff**.

```sql
-- Pseudocode: features_pit đã được tạo mà KHÔNG mang target y_w.
-- :fit_as_of là timestamptz của fold, ví dụ 2026-10-05 09:00+07.
SELECT
    f.series_id, f.forecast_week, f.origin_at,
    f.lag1, f.lag2, f.lag3, f.trailing3_mean,
    label.orders_count AS target_y
FROM features_pit AS f
JOIN LATERAL (
    SELECT h.orders_count
    FROM weekly_orders_versions AS h
    WHERE h.series_id = f.series_id
      AND h.week_start = f.forecast_week
      AND h.published_at <= :fit_as_of
      AND h.ingested_at <= :fit_as_of
    ORDER BY h.published_at DESC, h.ingested_at DESC,
             h.revision_id DESC
    LIMIT 1
) AS label ON TRUE
WHERE f.origin_at < :fit_as_of;
```

**Phân biệt:** `f.origin_at<:fit_as_of` chỉ nói sample được phát trước giờ fit; **chưa đủ**. Chính điều kiện `h.published_at≤:fit_as_of` và `h.ingested_at≤:fit_as_of` mới xác nhận target đã mature và có trong training data.

## 26. SQL/data QA trước khi model fit

```sql
-- Mỗi origin là duy nhất theo series+week.
SELECT series_id, week_start, COUNT(*) AS n
FROM calendar_week_spine
GROUP BY series_id, week_start
HAVING COUNT(*) > 1;

-- Nhãn bất hợp lệ.
SELECT series_id, week_start, orders_count
FROM weekly_orders_versions
WHERE orders_count < 0 OR orders_count IS NULL;

-- Timestamp công bố thiếu (không thể xác minh PIT).
SELECT series_id, week_start, revision_id
FROM weekly_orders_versions
WHERE published_at IS NULL OR ingested_at IS NULL;

-- Kế hoạch thiếu thời điểm duyệt.
SELECT series_id, week_start, plan_version
FROM planned_promo_versions
WHERE approved_at IS NULL OR ingested_at IS NULL;
```

Kiểm tra thêm bằng logic dữ liệu:
1. `forecast_week` có thực là thứ Hai tại business timezone và đủ **các tuần liên tiếp**?
2. `week_end=next_week_start` theo khoảng nửa mở, không double count booking ở midnight?
3. Target/covariate là snapshot đúng `series_id`, không merge fanout?
4. `published_at,ingested_at≤origin` cho **mọi feature row/version**?
5. `target_known_at≤fit_as_of` trong **tất cả** training folds?
6. Chỉ dùng `promo_plan` đã được approved trước origin, không actual rollout sau đó?
7. Nếu nguồn có revisions, có tái lập được **giá trị biết khi đó**?
8. Missing vì không có activity **khác** missing vì warehouse chưa nhận?
9. Fit transformations, target encoding, feature selection và tuning chỉ trên train/val đúng quy trình?
10. Test holdout không bị dùng đi dùng lại trong cải tiến model?
11. Dữ liệu có phân tầng theo city/seller/channel nhưng **split thời gian** vẫn thống nhất?
12. Multi-step horizon có lấy target thật ở giữa không (bị cấm)?
13. Source code/model version và exact forecast issue logs có đủ để replay không?

**Không “sửa” quality gate bằng cách xóa vài ngày khó rồi tuyên bố mô hình chính xác hơn.** Cần phân biệt **data availability error**, **forecasting error** và **true business change**.

## 27. Checklist nghiệm thu trước khi sử dụng forecast trong vận hành

### 27.1. Hợp đồng thời gian

1. **Mục tiêu:** Định nghĩa `y_w` là tổng booking confirmed trong `[Monday00,nextMonday00)`?
2. **Origin:** Dự báo phát đúng thứ Hai **09:00 Asia/Ho_Chi_Minh**, không phải sau khi nhãn tuần hiện tại final?
3. **Horizon:** Đây là rolling **one-step**, không phải four-week issued once?
4. **Quy tắc chốt nhãn:** `orders_known_at` là thứ Hai sau tuần **08:00** và đã xác nhận pipeline thực tế?
5. **Quy tắc marketing spend:** actual spend final **thứ Tư 11:00 sau tuần**; vì thế lag1 cấm, lag2 mới được dùng?
6. **Promo plan:** Dùng bản đã approved **thứ Sáu 17:00 trước tuần**, không actual deployed after-the-fact?
7. **Source time:** Có đủ event time, published time, ingested time, version ID và snapshot as-of?
8. **Calendar:** Mỗi tuần đúng một row, không mất tuần, không double count qua ranh giới?
9. **Timezones:** UTC instants và local business calendar chuyển đúng? Các feature sources cùng timezone contract?

### 27.2. Features và training

10. **PIT invariant:** Với từng feature tại từng origin, `available_at≤origin_at` đã được kiểm chứng?
11. **Lag:** `shift(1).rolling(3)`, không `rolling(3)` current target, `center=True` hoặc `shift(-1)`?
12. **First rows:** Ba tuần đầu thiếu lag3 được xử lý minh bạch, không bfill từ tuần sau?
13. **Missing:** ETL missing khác số booking 0 và khác nhãn chưa mature?
14. **Revisions:** Có thể replay phiên bản values đã biết ở historical origin?
15. **Train maturity:** Target tuần 28/09 chỉ vào train từ **05/10 08:00**, không sớm hơn?
16. **Validation:** Các tuần 05/10,12/10,19/10; chọn model/parameter ở đây, không dùng test?
17. **Holdout:** Các tuần 26/10,02/11,09/11,16/11; không tune sau khi xem?
18. **Preprocessing:** Imputation/scaling/encoding/feature selection được fit chỉ trên train fold?
19. **Cross-series:** Nếu nhiều series, lag theo group và time blocks dùng chung cutoff?
20. **Gap:** Nếu label/horizon trễ hơn, purge/embargo đủ theo release dates, không dùng một gap tùy tiện?

### 27.3. Evaluation và quyết định

21. **Reproducibility:** Lưu prediction forecast issue, feature snapshot, source watermark, model ID và label version?
22. **Baselines:** Lag1 và MA3 hợp lệ đã được chấm cùng target, folds và metric?
23. **Metrics:** MAE, WAPE, signed bias, error by slice; không chỉ R² hoặc độ chính xác trên train?
24. **Sample size:** Bốn tuần test quá ít; báo đây là demo, không kết luận dài hạn?
25. **Robustness:** Có kiểm tra traffic spikes, ngày nghỉ, campaign plan changes, stockouts, sparse series?
26. **Drift:** Sau triển khai có monitor feature freshness, target release lag và out-of-range values?
27. **Fallback:** Khi nguồn chưa kịp phát hành, có baseline chỉ dựa trên nhãn lag đã final?
28. **Forecast use:** Có nêu rõ việc bố trí nhân sự cần safety margin và kiểm soát underforecast?
29. **Versioning:** Nếu policy confirmed booking hoặc lịch phát hành đổi, metric/data/model version có cập nhật?
30. **Causal claims:** Không coi một model dự báo tốt là bằng chứng promo gây tăng booking?

### 27.4. Mẫu phát biểu kết quả có thể kiểm toán

> “Bộ dữ liệu tổng hợp gồm **20 tuần** từ 06/07 tới 16/11/2026, mỗi lần dự báo **thứ Hai 09:00+07** cho tổng booking confirmed của tuần đó. Các nhãn chỉ final vào **thứ Hai sau tuần 08:00**; actual ad spend chỉ final **thứ Tư**, nên tập đặc trưng có `orders_lag1/2/3`, `rolling3 từ các tuần trước`, `promo_plan` đã khóa và `spend_lag2`, **không có spend_lag1**. Sau loại ba tuần warm-up có **10 train, 3 validation, 4 test**. MA3 có **validation MAE 7,22** và **test MAE 5,17 booking/tuần**, **test WAPE 3,83%** với signed bias dương khoảng **5,17 booking/tuần**. Đây là **backtest rolling one-step ngắn**, không phản ánh hiệu quả của forecast bốn tuần phát cùng một lần hoặc đảm bảo hiệu quả nhân quả của chiến dịch. Cần nhiều tuần, kiểm tra drift và performance theo nhu cầu vận hành trước khi triển khai.”

## 28. Bài tập thực hành

Trừ câu ghi rõ **“kịch bản độc lập”**, các bài dựa trên bộ **20 tuần** và quy tắc **origin thứ Hai 09:00**, nhãn chốt **thứ Hai tuần sau 08:00**, actual spend chốt **thứ Tư tuần sau 11:00**, promo plan khóa **thứ Sáu trước tuần 17:00**. Các số tuần là **booking/tuần**, chi phí quảng cáo là **nghìn VND/tuần**.

**Bài 1 — Hợp đồng dự báo.** Định nghĩa `forecast_origin`, target period, forecast horizon và target availability của tuần 03/08.

**Bài 2 — Event time khác available time.** Một booking xác nhận tối Chủ nhật, nhưng số tổng tuần chốt thứ Hai 08:00. Tại thứ Hai 07:00 và 09:00 có dùng nhãn cuối tuần trước được không?

**Bài 3 — Lag tuần 03/08.** Tính `lag1,lag2,lag3` từ dữ liệu booking.

**Bài 4 — Rolling3 03/08.** Tính trung bình ba tuần trước và chỉ ra vì sao không đưa actual tuần 03/08 vào tử số.

**Bài 5 — Spend.** Tại origin 03/08, actual spend của 27/07 và 20/07 lần lượt là bao nhiêu? Dùng được giá trị nào? Giải thích bằng timestamp công bố.

**Bài 6 — Promo.** Vì sao có thể dùng `promo_plan` của chính tuần cần dự báo dù không thể dùng tổng booking của tuần đó?

**Bài 7 — Mở đầu chuỗi.** Vì sao phải bỏ ba hàng đầu khi tạo lag3/rolling3? Khi nào có thể thay bằng policy cold-start?

**Bài 8 — Validation lag1.** Tính lag1 predictions của các tuần 05/10,12/10,19/10 và MAE validation.

**Bài 9 — Validation MA3.** Tính MA3 của ba tuần validation, MAE và chọn baseline theo tiêu chí MAE đã công bố.

**Bài 10 — Test lag1.** Tính MAE trên bốn tuần test.

**Bài 11 — Test MA3.** Liệt kê bốn dự báo MA3 và MAE holdout, không làm tròn trước khi tính lỗi.

**Bài 12 — WAPE.** Tính tổng actual test và WAPE của MA3. Khi tổng actual =0, cần xử lý thế nào?

**Bài 13 — Bias.** Tính signed mean error `mean(y-\hat y)` của MA3 trên test. Vì sao vận hành nên quan tâm chiều sai số?

**Bài 14 — Label maturity.** Vì sao tuần train 28/09 được dùng khi dự báo validation 05/10 09:00? Nếu label chốt 05/10 12:00 thì sao?

**Bài 15 — Refit trước holdout.** Tại origin test đầu 26/10 09:00, những validation targets đã mature chưa? Có được dùng chúng để refit không? Có được dùng test targets không?

**Bài 16 — Rolling one-step và issued-once.** Tại 26/10 09:00, có thể dùng `y_{26/10}` để tạo lag dự báo 02/11 trong bản forecast bốn tuần cùng origin không? Vì sao?

**Bài 17 — Điền thiếu.** Phân biệt **booking thật bằng 0**, **warehouse thiếu tuần** và **label tuần còn chưa final**; trường hợp nào được điền 0?

**Bài 18 — Leakage code.** Giải thích vì sao `df["y"].rolling(3).mean()` và `df["y"].shift(-1)` không phù hợp khi làm feature cho `y_w`.

**Bài 19 — Scaling.** Vì sao không `StandardScaler.fit` trên cả train+val+test trước khi chia?

**Bài 20 — Lịch công bố thay đổi (kịch bản độc lập).** Nếu actual spend được chốt **thứ Hai 07:00 tuần sau** và có lưu version lịch sử, có thể dùng spend_lag1 tại origin thứ Hai 09:00 không?

**Bài 21 — Revision (kịch bản độc lập).** Nhãn tuần 12/10 được công bố **123** vào 19/10 08:00, rồi sửa **125** ngày 30/10 14:00. Tại origin 26/10 09:00, phiên bản nào hợp lệ?

**Bài 22 — Calendar spine.** Hai rows cách nhau 14 ngày nhưng `shift(1)` được coi là “tuần trước”. Nêu lỗi và cách khắc phục.

**Bài 23 — Nhiều địa bàn.** Với hai thành phố có dữ liệu tuần giống nhau, vì sao phải tạo lags theo `series_id` và split theo một cutoff chung?

**Bài 24 — Điểm cuối của target.** Phân biệt `week_start`, `week_end`, `origin_at` và `label_known_at`. Nếu một booking xảy ra đúng thứ Hai 00:00 của tuần kế, nó thuộc tuần nào?

**Bài 25 — Gap (kịch bản độc lập).** Target một tuần chỉ được final **hai thứ Hai sau khi tuần kết thúc**. Tại origin validation 05/10, có được dùng nhãn tuần 28/09 để fit không? Cần điều chỉnh ra sao?

**Bài 26 — As-of join.** Tại sao chỉ lọc `event_at<origin` không đủ để dựng feature, và vì sao bản ghi có `ingested_at>origin` phải bị loại?

**Bài 27 — Weather forecast archive.** Dùng được forecast thời tiết cho tuần tới nếu forecast được phát hôm trước nhưng dữ liệu thực tế thời tiết được tổng kết sau tuần không? Cần metadata nào?

**Bài 28 — Mẫu báo cáo.** Viết 5–7 câu diễn giải kết quả MAE/WAPE, split, giới hạn 4 tuần test, bias và khác biệt giữa one-step và four-step cùng origin.

## 29. Đáp án và gợi ý tự đối chiếu

1. Tuần 03/08 target là **03/08 00:00–10/08 00:00**, origin **03/08 09:00+07**, nhãn `y_{03/08}` chỉ chốt **10/08 08:00**. Horizon là tổng cả tuần đang diễn ra tại thời điểm phát dự báo, không phải số từ giờ 09:00 trở đi.
2. Tại **07:00** nhãn tuần trước chưa final, không dùng bản final; tại **09:00** nhãn chốt **08:00** đã biết theo contract, có thể dùng.
3. `lag1=100` (27/07), `lag2=88` (20/07), `lag3=92` (13/07).
4. `MA3=(100+88+92)/3=280/3≈93,33`. Không dùng actual `96` của tuần 03/08 vì chỉ biết sau origin.
5. Spend tuần 27/07 **28**, chốt **05/08 11:00** → chưa dùng được; spend tuần 20/07 **26**, chốt **29/07 11:00** → dùng được tại 03/08 09:00.
6. Promo plan tuần 03/08 đã khóa **31/07 17:00**, có thể dùng tại origin. Booking tuần 03/08 chưa final tới **10/08 08:00**, nên cấm dùng như feature.
7. Các tuần 06/07, 13/07, 20/07 chưa đủ ba nhãn quá khứ. Với model khác có thể dùng policy cold-start/pooled model/missing indicator, nhưng không điền từ kỳ sau.
8. Lag1 forecasts validation: **116,127,123**; actual **127,123,131**; errors **11,4,8**; `MAE=23/3≈7,67`.
9. MA3 validation: **116,33;121,00;122,00**, errors **10,67;2,00;9,00**; `MAE=65/9≈7,22`. Với tiêu chí MAE validation, chọn **MA3** để minh họa.
10. Lag1 test: predictions **131,128,136,133**, actual **128,136,133,142**, errors **3,8,3,9**; `MAE=23/4=5,75`.
11. MA3 test: **127,00;127,33;131,67;132,33**, errors đúng là **1;26/3;4/3;29/3**. Tổng `62/3`, `MAE=(62/3)/4=31/6≈5,17`.
12. Actual test `128+136+133+142=539`. `WAPE=(62/3)/539=62/1617≈3,83\%`. Nếu mẫu số 0 thì báo **N/A/undefined** hoặc metric khác theo policy, không tự trả 0%.
13. Mean signed error MA3 `+31/6≈+5,17` booking/tuần, tức **underforecast** cả bốn tuần. Nếu lên lịch nhân sự theo dự báo, thiếu dự báo có thể khiến quá tải.
14. Nhãn tuần 28/09 final **05/10 08:00**, trước origin 05/10 09:00. Nếu chỉ final **12:00**, phải loại nhãn này khỏi training của fold đầu hoặc dời giờ fit/forecast theo policy.
15. Validation target cuối 19/10 đã final **26/10 08:00**, nên có thể refit train+val trước test **09:00**. Test targets đều chưa biết tại origin riêng, không dùng để fit/chọn tham số.
16. **Không.** Tại 26/10 09:00, `y_{26/10}=128` chưa final trước **02/11 08:00**. Multi-step issued once phải dùng recursive predicted values hoặc model direct/multi-output từ snapshot 26/10, không dùng actual sau origin.
17. Booking **0** là có đủ dữ liệu xác nhận không phát sinh; warehouse missing là **không biết**, nhãn chưa final là **chưa đủ tuổi**. Chỉ trường hợp thứ nhất được điền 0 với nguồn xác nhận.
18. `rolling(3)` cùng hàng chứa `y_w`; `shift(-1)` nhìn một tuần **sau**. Thay bằng `y.shift(1).rolling(3)` khi nhãn lag1 đã published trước origin.
19. Scaler fit toàn chuỗi học mean/variance từ tương lai (validation/test), khiến estimate quá lạc quan. Dùng pipeline fit trên **train fold**, transform val/test.
20. **Có điều kiện.** Nếu spend lag1 thực sự finalized và accessible trước origin (**07:00<09:00**), phiên bản lịch sử được lưu, dùng được. Phải kiểm cả ingestion và revision, không chỉ SLA trên giấy.
21. Tại origin **26/10 09:00**, dùng **123** vì revision **125** chỉ công bố **30/10 14:00**. Khi chấm/luyện mô hình về sau có thể dùng bản label khác theo policy, nhưng feature snapshot của forecast 26/10 không được thay.
22. `shift(1)` theo row khi thiếu tuần không còn là lag một tuần lịch. Tạo **calendar spine đủ mọi thứ Hai**, đánh missing có trạng thái và không bfill từ tương lai.
23. Lag phải theo từng thành phố; nếu shift cả bảng sẽ lấy nhầm giá trị thành phố khác. Split theo cùng mốc thời gian để shared model không học target từ tương lai của một thành phố qua thành phố kia.
24. `week_start` là Monday00, `week_end` nextMonday00 exclusive, `origin_at` Monday09 tuần đó, `label_known_at` nextMonday08. Booking đúng **nextMonday00** thuộc **tuần sau**, không thuộc tuần trước.
25. Nếu final trễ **hai thứ Hai sau khi tuần kết thúc**, nhãn 28/09 chưa được biết vào **05/10 09:00**. Chỉ train bằng các target đã có `published_at≤origin`, thêm gap/purge tương ứng; không dùng một hàng chỉ vì tuần bắt đầu trước.
26. `event_at<origin` chỉ cho thấy nghiệp vụ thuộc quá khứ, không chứng minh giá trị đã được **ingested/published**. Nếu `ingested_at>origin`, feature đó không thể có trong pipeline khi dự báo được phát, nên phải loại hoặc lấy version cũ đủ điều kiện.
27. Dùng được **weather forecast** nếu có `issued_at/available_at≤origin` và archive phiên bản; **observed actual weather** của tuần tương lai không được dùng. Metadata cần forecast issue, valid time, horizon, version, location, ingestion.
28. Báo cáo đạt ghi **20 tuần**, ba tuần warm-up, **train10/val3/test4**, MA3 validation **7,22 MAE**, test **5,17 MAE**, **3,83% WAPE**, bias **+5,17**, tất cả features known-at-origin. Nhắc rằng đây là **rolling one-step** và chỉ bốn tuần holdout, không chứng minh hiệu năng bốn-week issued-once hoặc nguyên nhân tăng booking.

## 30. Ghi nhớ

- **Không sử dụng thông tin tương lai** nghĩa là mọi feature phải **đã có thể truy xuất tại chính forecast origin**, không chỉ có `event_at` ở một ngày quá khứ. `known_at≤origin_at` là một **bất biến** quan trọng.
- Định nghĩa rõ **origin, horizon, target week và thời điểm nhãn mature** trước khi tạo lag. Cùng công thức shift có thể an toàn lúc thứ Hai 09:00 nhưng **không** an toàn lúc thứ Sáu trước đó.
- Trong ví dụ, nhãn tuần trước chốt **thứ Hai 08:00**, nên `orders_lag1` dùng được tại 09:00. Actual ad spend tuần trước chốt **thứ Tư**, nên `spend_lag1` không hợp lệ; phải dùng `spend_lag2` hoặc một estimate có archive.
- **Trailing MA3** phải lấy `y.shift(1).rolling(3)`, không `rolling(3)` cùng target hay rolling centered. Không dùng backfill từ tương lai để lấp missing đầu chuỗi.
- 20 tuần giả định tạo **17 supervised samples** sau warm-up, chia **10 train, 3 validation, 4 holdout**. MA3 có validation MAE **7,22**, test MAE **5,17 booking/tuần**, WAPE **3,83%**, bias **+5,17**; không suy quá mức từ mẫu nhỏ.
- **Train labels chỉ được dùng khi đã công bố trước fit cutoff**. Imputer, scaler, encoder, feature selection, model selection và tuning phải nằm **trong train/validation đúng thứ tự**; không thử test nhiều lần.
- **Rolling one-step** được cập nhật feature bằng các nhãn tuần trước vừa final. **Multi-week issued once** không được lấy actual của các tuần tương lai làm lag; phải thiết kế riêng đúng horizon.
- Khi dữ liệu có **revisions, late ingestion, calendar gaps, nhiều series hoặc kế hoạch thay đổi**, phải dùng **point-in-time versioned joins**, completeness QA, source watermark, prediction logs và restatement policies.
- Dự báo đáng tin cậy là một **quy trình dữ liệu có kiểm toán**, không chỉ một thuật toán dự đoán: kiểm tra điều gì thực sự biết tại origin, báo uncertainty/bias và liên hệ quyết định kinh doanh phù hợp.






