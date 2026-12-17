# Lựa chọn MAE, RMSE, MASE và tránh metric không phù hợp

> **Chương:** Dự báo  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chọn và diễn giải **MAE**, **RMSE**, **MASE** theo bài toán dự báo và chi phí sai số; phân biệt metric không phụ thuộc scale với metric có đơn vị; tính denominator MASE chỉ từ tập huấn luyện, đúng mùa vụ và từng chuỗi; xử lý dữ liệu có zero, intermittent demand, outlier, nhiều chuỗi/nhiều horizon; dùng backtest không rò rỉ thông tin; so mô hình với baseline phù hợp; xây bộ mã Python, R, SQL và bộ kiểm chứng có thể tái chạy.

## 1. Câu hỏi kinh doanh: mô hình nào tốt hơn khi kết quả khác nhau theo metric?

Một đội vận hành cần dự báo **số yêu cầu cần xử lý mỗi tuần** để phân ca. Hai mô hình đã tạo dự báo trong bốn tuần chưa nhìn thấy khi huấn luyện:

- **Mô hình A:** dự báo thấp hơn thực tế **2 yêu cầu mỗi tuần**, khá đều.
- **Mô hình B:** đúng **ba trong bốn tuần** nhưng tuần cuối dự báo thiếu **7 yêu cầu**.

Nếu chấm bằng **sai số tuyệt đối trung bình** (`MAE`), B có vẻ tốt hơn vì phần lớn tuần dự báo rất sát. Nếu chấm bằng **căn sai số bình phương trung bình** (`RMSE`), A lại tốt hơn vì B tạo một sai số rất lớn. Nếu muốn so với mức dao động tự nhiên của chuỗi, `MASE` cho một thước đo **không có đơn vị**, dựa trên benchmark naive **tính ở tập train**.

**Câu hỏi thực sự không chỉ là “metric nào thấp nhất?”** mà là:

> “Trong quyết định này, sai một yêu cầu có chi phí như thế nào? Sai số lớn hiếm gặp có thể khiến thiếu nhân sự, trễ SLA hay không? Đang so các mô hình trên cùng một chuỗi hay trên nhiều chuỗi khác đơn vị và quy mô? Có đủ dữ liệu để tính denominator MASE đúng không?”

Các phép đo chỉ hữu ích khi đi với **bối cảnh quyết định, quy tắc thu thập dữ liệu, forecast horizon, cách backtest và sai số cần tránh**.

### 1.1. Phạm vi bài học

Đây là **bài Knowledge**, không phải kết quả đánh giá một mô hình đang hoạt động tại doanh nghiệp. Số liệu là **giả định để học** và được xây dựng để ba metric phản ánh những ưu tiên khác nhau. Người học sẽ:

1. Khóa **target, đơn vị, thời điểm dự báo, horizon, as-of và mẫu tính điểm**.
2. Tính đúng sai số theo từng kỳ, MAE, RMSE, MASE.
3. So **ranking hai mô hình** và kiểm “một điểm sai rất lớn” ảnh hưởng ra sao.
4. Phân biệt **MASE so với training naive scale** với **MAE của naive trên tập test**.
5. Nhận ra lúc **MAPE/WAPE/sMAPE** hoặc một metric khác không phù hợp.
6. Cấu trúc dashboard khi có nhiều horizon, nhiều nhóm và cost asymmetry.
7. Tự triển khai, kiểm và diễn giải kết quả bằng Python, base R, SQL.

## 2. Metric contract: phải biết chính xác đang đo dự báo gì

### 2.1. Những trường tối thiểu của một bản ghi dự báo

Trong phân tích sản xuất, một hàng `forecast_evaluations` nên nhận diện đầy đủ:

| Trường | Ý nghĩa | Minh họa |
|:--|:--|:--|
| `series_id` | Chuỗi được dự báo; không trộn các đối tượng khác quy mô vô ý. | `support_requests_VN` |
| `target_period_start` | Đầu kỳ cần dự báo. | `2026-09-28` |
| `target_period_end` | Cuối kỳ theo khoảng nửa mở. | `2026-10-05` |
| `forecast_origin` | Mốc thông tin khi **phát hành forecast**. | Trước tuần đích bắt đầu |
| `horizon` | Khoảng cách từ origin đến target, theo đơn vị định nghĩa. | `1 tuần` |
| `model_id` và `model_version` | Model và phiên bản/snapshot tham số. | `A-v1`, `B-v1` |
| `forecast_value` | Giá trị dự báo đã khóa khi phát hành. | `14 yêu cầu` |
| `actual_value` | Kết quả thực tế đã đóng, cùng target definition. | `16 yêu cầu` |
| `actual_finalized_at` | Khi target đủ chín để dùng chấm điểm. | Sau khi kỳ kết thúc |
| `evaluation_as_of` | Snapshot đánh giá, có thể tái tạo. | `2026-11-02 00:00 +07` |
| `metric_version` | Cách tính error, missing, scale, mẫu số, weights. | `FORECAST-EVAL-V1` |

**Grain chấm điểm:** một dòng **(series_id, target_period, origin, horizon, model_version)**. Nếu cùng target có nhiều forecasts được phát hành tại các origin khác nhau, **không tự đếm tất cả là nhiều quan sát độc lập** khi báo một metric tổng mà không phân tầng horizon/origin.

### 2.2. Quy ước sai số và đơn vị

Ta chọn:

\[
e_t = y_t-\widehat y_t
\]

với `y_t` là actual và `\widehat y_t` là forecast.

- `e_t>0`: **dự báo thấp** so với thực tế (*underforecast*).
- `e_t<0`: **dự báo cao** (*overforecast*).
- `|e_t|`: độ lớn sai số **không phân biệt dấu**.
- `e_t^2`: sai số bình phương, phạt lỗi lớn mạnh hơn.

**MAE và RMSE cùng đơn vị với target**, ở đây là **số yêu cầu**. **MASE không có đơn vị** nếu training scale có cùng đơn vị với sai số forecast. Đừng đặt nhãn “MAE=2%” cho target đo bằng lượt nếu chưa thực sự định nghĩa một metric tỷ lệ.

### 2.3. Khóa dữ liệu trước khi chấm

Ví dụ chính giả định:

- Các tuần bắt đầu thứ Hai theo `Asia/Ho_Chi_Minh`.
- **Train:** 8 tuần từ **03/08 đến 21/09/2026**.
- **Test:** 4 tuần từ **28/09 đến 19/10/2026**.
- `y_t` là **số yêu cầu hỗ trợ hợp lệ** đã qua dedup/quality rules, không phải số event logs.
- Các forecast A/B đã **được tạo trước khi actual từng tuần được biết**. Bảng số giả định dùng để chấm điểm, không mô tả cách huấn luyện A/B.
- **Snapshot:** 02/11/2026 00:00 giờ Việt Nam; giả định actual của mọi tuần test đã chốt và không thiếu kỳ.
- **Horizon:** đánh giá **one-step-ahead tuần**, mỗi target có một forecast được phát hành trước tuần đó; có thể cập nhật dữ liệu giữa các origins.
- Metric MASE dùng **training data nguyên thủy** 8 tuần, không dùng actual test để tính scale.

Tất cả số liệu trong bài **tự tạo**, không phải dữ liệu vận hành thật. Khi đánh giá model thực cần có forecast snapshot/issued_at hoặc provenance để loại dự báo nhìn tương lai.

## 3. Ví dụ số liệu chính: tám tuần train và bốn tuần test

### 3.1. Dữ liệu train dùng làm thang đo

| Tuần t | `week_start` | `y_t`: yêu cầu thực tế |
|--:|:--|--:|
| 1 | 03/08/2026 | **10** |
| 2 | 10/08/2026 | **12** |
| 3 | 17/08/2026 | **11** |
| 4 | 24/08/2026 | **13** |
| 5 | 31/08/2026 | **12** |
| 6 | 07/09/2026 | **14** |
| 7 | 14/09/2026 | **13** |
| 8 | 21/09/2026 | **15** |

```text
TRAIN y = [10, 12, 11, 13, 12, 14, 13, 15]

Chênh tuyệt đối liên tiếp:
|12-10| = 2
|11-12| = 1
|13-11| = 2
|12-13| = 1
|14-12| = 2
|13-14| = 1
|15-13| = 2

Tổng chênh = 11; số chênh = 7.
Mean absolute first difference = 11/7 ≈ 1,571429.
```

Đây là **in-sample MAE của dự báo naive một bước** trên chuỗi train, là denominator MASE không mùa vụ (`m=1`). Ta chưa chấm mô hình A hoặc B; chỉ đo mức thay đổi giữa các tuần train để có thang so sánh.

### 3.2. Dữ liệu test và hai mô hình

| Tuần t | `week_start` | `y_t` thực tế | `\hat y_t^A` | `\hat y_t^B` |
|--:|:--|--:|--:|--:|
| **9** | 28/09/2026 | **16** | **14** | **16** |
| **10** | 05/10/2026 | **14** | **12** | **14** |
| **11** | 12/10/2026 | **18** | **16** | **18** |
| **12** | 19/10/2026 | **20** | **18** | **13** |

Cả A và B có **cùng bốn target weeks**, cùng nguyên tắc phát hành dự báo trước target, cùng actual finalized snapshot và cùng train history để xác định scale.

### 3.3. Bảng sai số từng điểm

```text
Định nghĩa e = actual - forecast.

Actual y       = [16, 14, 18, 20]
Forecast A     = [14, 12, 16, 18]
Forecast B     = [16, 14, 18, 13]

Error e_A      = [ 2,  2,  2,  2]
Abs error A    = [ 2,  2,  2,  2]
Squared A      = [ 4,  4,  4,  4]

Error e_B      = [ 0,  0,  0,  7]
Abs error B    = [ 0,  0,  0,  7]
Squared B      = [ 0,  0,  0, 49]
```

Nhìn trực quan:

- A không dự báo đúng tuần nào, nhưng sai **đều 2**.
- B dự báo đúng **3/4 tuần**, nhưng thiếu **7 yêu cầu** trong tuần cuối.
- Cả A và B đều có **mean signed error dương** (dự báo thiếu trung bình), nên cần thêm metric **bias** nếu thiếu người xử lý gây chi phí.

**Không** được đổi tập test giữa A và B hoặc lọc bỏ tuần B sai lớn chỉ vì “outlier” trừ khi có bằng chứng actual/source lỗi hoặc một quy tắc eligibility đã khóa trước đánh giá.

## 4. MAE: khi muốn đo sai lệch tuyệt đối trung bình

### 4.1. Công thức

Với tập test có `n` cặp actual–forecast hợp lệ:

\[
\boxed{\mathrm{MAE} = \frac{1}{n}\sum_{t=1}^{n}|y_t-\hat y_t|}
\]

MAE mô tả **trung bình độ lệch tuyệt đối**; thường dễ giải thích cho vận hành bằng đơn vị gốc.

### 4.2. Tính tay

**Mô hình A:**

\[
\mathrm{MAE}_A=\frac{2+2+2+2}{4}
=\boxed{2\ \mathrm{yêu\ cầu}}.
\]

**Mô hình B:**

\[
\mathrm{MAE}_B=\frac{0+0+0+7}{4}
=\boxed{1,75\ \mathrm{yêu\ cầu}}.
\]

Do `1,75<2`, **B tốt hơn A nếu chỉ xét MAE** trên bốn target trong bộ số này. Chênh MAE:

\[
\mathrm{MAE}_A-\mathrm{MAE}_B
=2-1,75=0,25\ \mathrm{yêu\ cầu}.
\]

Đây là **hiệu giữa hai metric**, không phải “B giúp giảm 0,25 yêu cầu hỗ trợ” — số yêu cầu phát sinh là outcome, không bị thay đổi bởi hàm chấm điểm.

### 4.3. MAE phù hợp khi nào?

- Mỗi **một đơn vị sai số** có mức bất lợi gần tuyến tính và tương đối đối xứng.
- Cần metric dễ hiểu bằng số đơn, sản phẩm, phút, người hoặc VND.
- Muốn giảm ảnh hưởng của lỗi cực lớn so với squared loss, nhưng **MAE vẫn tăng theo độ lớn lỗi**.
- Đánh giá **point forecasts** trên một target cùng đơn vị/scale.

MAE **không phân biệt sai cao và sai thấp**. Nếu thiếu dự báo gây mất doanh thu/SLA nghiêm trọng nhưng dư dự báo chỉ làm tồn kho nhỏ, MAE đơn lẻ không phản ánh hàm chi phí thực.

### 4.4. Liên hệ với trung vị

Với phân phối dự báo của `Y`, điểm tối ưu theo **expected absolute error** là một **conditional median**, dưới những điều kiện thông thường. Do đó mô hình tối ưu MAE có thể khác mô hình tối ưu MSE/RMSE vốn thường nhắm tới **conditional mean**.

Đây là mối liên hệ về **hàm mất mát và đại lượng dự báo**, không phải yêu cầu mọi mô hình phải xuất median. Nếu chi phí kinh doanh không đối xứng, có thể cần **quantile forecast** (mục 12) thay vì median.

## 5. RMSE: khi lỗi lớn gây hậu quả lớn

### 5.1. Công thức

\[
\boxed{\mathrm{RMSE}=
\sqrt{\frac{1}{n}\sum_{t=1}^{n}(y_t-\hat y_t)^2}}
\]

Đầu tiên **bình phương** sai số, lấy mean, sau đó lấy căn để trả về **cùng đơn vị target**. Không báo “RMSE có đơn vị bình phương”; **MSE** mới mang đơn vị bình phương.

### 5.2. Tính tay hai mô hình

**Mô hình A:**

\[
\mathrm{RMSE}_A
=\sqrt{\frac{4+4+4+4}{4}}
=\sqrt4
=\boxed{2\ \mathrm{yêu\ cầu}}.
\]

**Mô hình B:**

\[
\mathrm{RMSE}_B
=\sqrt{\frac{0+0+0+49}{4}}
=\sqrt{12,25}
=\boxed{3,5\ \mathrm{yêu\ cầu}}.
\]

Theo RMSE, **A tốt hơn B**: `2<3,5`. Lỗi thiếu 7 yêu cầu của B tạo `7^2=49`, khiến một điểm chi phối tổng squared error.

### 5.3. Bất đẳng thức kiểm nhanh

Với cùng mẫu và trọng số không âm nhất quán:

\[
\mathrm{RMSE}\geq\mathrm{MAE}.
\]

Ở ví dụ:

```text
A: MAE=2,00; RMSE=2,00  (mọi |error|=2).
B: MAE=1,75; RMSE=3,50  (lỗi không đều).
```

Nếu hệ thống báo RMSE nhỏ hơn MAE trên **cùng cặp, cùng trọng số**, hãy kiểm công thức, sampling hoặc cách tổng hợp. **Không** dùng bất đẳng thức này để so RMSE của nhóm A với MAE của nhóm B trên tập khác.

### 5.4. Khi nào nên ưu tiên RMSE?

- Một sai số lớn gây thiếu nhân sự nghiêm trọng, vỡ SLA, tồn kho khẩn cấp hoặc chi phí xử lý tăng **phi tuyến**.
- Muốn penalize tail errors mạnh hơn MAE.
- Đánh giá mô hình tối ưu squared-error objective, hoặc phân phối lỗi gần đối xứng và chi phí liên quan mạnh đến bình phương.
- Muốn phát hiện một forecast tạo nhiều tuần rất đúng nhưng một tuần rủi ro lớn.

**RMSE nhạy với outlier.** Điều này là **ưu điểm** nếu điểm bất thường là rủi ro kinh doanh thực; là **nhược điểm** nếu điểm đó là lỗi ETL hoặc một sự kiện không thuộc phạm vi dự báo được cam kết. Cần audit nguồn và policy trước khi loại.

### 5.5. RMSE không phải là một kiểm định xác suất

Số RMSE thấp hơn không tự chứng minh mô hình A **có ý nghĩa thống kê hơn** mô hình B. Bốn tuần quá ít để khẳng định ranking ổn định; cần backtest nhiều origin, nhiều chu kỳ, độ bất định của chênh metric và kiểm tương quan errors.

## 6. MASE: thang sai số dựa trên dữ liệu train, không có đơn vị

### 6.1. Vì sao cần metric có thể so các chuỗi khác scale?

Giả sử một trung tâm hỗ trợ nhận **20 yêu cầu/tuần**, một trung tâm khác nhận **20.000 yêu cầu/tuần**. MAE `5` ở hai trung tâm có ý nghĩa tương đối rất khác nhau. MASE sử dụng một **scale dựa trên biến động lịch sử của chính chuỗi**, giúp đánh giá sai số tương đối với baseline.

MASE là **mean absolute scaled error**. Chỉ số không đổi khi toàn bộ target, forecast và thang train cùng nhân một hệ số scale dương, nhưng vẫn phụ thuộc **định nghĩa baseline, seasonality, train window và độ ổn định của chuỗi**.

### 6.2. MASE không mùa vụ — denominator chỉ dùng train

Cho `T` điểm huấn luyện, target `y_1,\ldots,y_T`:

\[
q_{train,1}
=\frac{1}{T-1}\sum_{t=2}^{T}|y_t-y_{t-1}|.
\]

Với tập test `n` điểm:

\[
\boxed{
\mathrm{MASE}
=\frac{\frac{1}{n}\sum_{t=1}^{n}|y_t-\hat y_t|}
{q_{train,1}}
}.
\]

**Yêu cầu:** `T≥2` và `q_{train,1}>0`. Nếu denominator bằng 0, **không xác định MASE** theo định nghĩa này; không tự thêm `10^{-8}` rồi giả đó là cùng metric.

Trong bài chính:

\[
q_{train,1}
=\frac{11}{7}
\approx\boxed{1,571429\ \mathrm{yêu\ cầu}}.
\]

**Mô hình A:**

\[
\mathrm{MASE}_A
=\frac{2}{11/7}
=\frac{14}{11}
\approx\boxed{1,2727}.
\]

**Mô hình B:**

\[
\mathrm{MASE}_B
=\frac{1,75}{11/7}
=\frac{49}{44}
\approx\boxed{1,1136}.
\]

**MASE là tỷ số không đơn vị:** `MASE_A≈1,273` và `MASE_B≈1,114`. Cả hai lớn hơn 1 nghĩa **MAE test của chúng cao hơn sai số tuyệt đối trung bình của naive một bước *trong train***. Đây **không** có nghĩa hai mô hình chắc chắn tệ hơn naive **trên test**.

### 6.3. So sánh với naive trên test là phép kiểm khác

Với dự báo **naive one-step rolling** (dùng actual tuần trước đã có tại mỗi forecast origin):

```text
Train kết thúc tại y8=15.
Test actual       = [16, 14, 18, 20].
Test naive        = [15, 16, 14, 18].
Test naive error  = [ 1, -2,  4,  2].
Test naive |err|  = [ 1,  2,  4,  2].

MAE naive on test = 9/4 = 2,25 yêu cầu.
RMSE naive on test = sqrt(25/4)=2,50 yêu cầu.
MASE naive on test = (9/4)/(11/7)=63/44≈1,4318.
```

Ở **cùng tập test**:

- `MAE_B=1,75 < MAE_A=2 < MAE_naive=2,25`.
- `RMSE_A=2 < RMSE_naive=2,5 < RMSE_B=3,5`.
- `MASE_B≈1,114 < MASE_A≈1,273 < MASE_naive≈1,432`.

Điểm dễ nhầm:

> **MASE=1** là mức bằng **in-sample naive MAE scale**, **không** phải một benchmark test luôn có MASE=1. Muốn tuyên bố “đánh bại naive trong test” phải **chấm naive trên đúng test/forecast origin**, không chỉ so số MASE với 1.

### 6.4. MASE có mùa vụ

Nếu chuỗi có mùa vụ đã được chứng minh với chu kỳ `m` **bước thời gian**, scale của **seasonal naive** trên train là:

\[
q_{train,m}
=\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|.
\]

\[
\mathrm{MASE}_m
=\frac{\mathrm{MAE}_{test}}{q_{train,m}}.
\]

Điều kiện: `T>m` và `q_{train,m}>0`. Đối với dữ liệu **ngày**, `m=7` có thể phù hợp nếu có nhịp thứ trong tuần; đối với **tuần**, chu kỳ năm khoảng 52–53 tuần cần nghiên cứu lịch và **hơn một mùa quan sát**, không thể chỉ suy từ 8 tuần.

**Trong ví dụ chính**, ta **chưa xác nhận** chu kỳ `m=2` là mùa vụ kinh doanh. Tuy vậy, để hiểu công thức:

```text
TRAIN y = [10,12,11,13,12,14,13,15].

m=2: |y3-y1|, |y4-y2|, ..., |y8-y6|
     = [1,1,1,1,1,1].
q_train_2 = 6/6 = 1.

MASE_2(A) = 2/1 = 2.
MASE_2(B) = 1,75/1 = 1,75.
```

**Không chọn `m=2` vì nó làm metric đẹp hoặc xấu theo ý thích.** Seasonal period phải dựa trên chu kỳ hoạt động đã biết và lịch sử đủ dài; khi so các mô hình phải dùng **cùng `m` và cùng training window** cho một chuỗi.

### 6.5. Khi denominator MASE bằng 0 hoặc rất nhỏ

Nếu train là `[5,5,5,5,5]` thì:

\[
q_{train,1}=0.
\]

Dù forecast test có MAE>0, `\mathrm{MASE}=\mathrm{MAE}/0` **không xác định**. Nếu MAE=0 thì `0/0` cũng không xác định. Các tình huống:

- Chuỗi thật **không đổi** trong train.
- Chuỗi **intermittent**, rất nhiều zero, chênh tuyệt đối nhỏ trong cửa sổ ngắn.
- Mùa vụ với `y_t=y_{t-m}` hoàn toàn trên train làm `q_{train,m}=0`.
- Train quá ngắn hoặc thiếu kỳ khiến `T≤m`.

**Xử lý đúng:** báo `MASE=NA` kèm `reason="ZERO_OR_UNAVAILABLE_TRAIN_SCALE"`, và vẫn báo MAE/RMSE bằng đơn vị gốc. Có thể thêm benchmark khác phù hợp, đổi phạm vi/số kỳ train theo **policy có căn cứ**, hoặc thiết kế metric riêng, nhưng **không âm thầm đổi công thức MASE**.

## 7. Bảng so sánh và lựa chọn theo tổn thất kinh doanh

### 7.1. Một bảng, ba ranking và baseline test

| Mô hình | MAE (yêu cầu) ↓ | RMSE (yêu cầu) ↓ | MASE (`m=1`) ↓ | Sai số lớn nhất | Nhận xét |
|:--|--:|--:|--:|--:|:--|
| **A** | **2,00** | **2,00** | **1,2727** | **2** | Sai đều, không có tuần lỗi quá 2. |
| **B** | **1,75** | **3,50** | **1,1136** | **7** | Ba tuần đúng, một tuần thiếu lớn. |
| **Naive test** | **2,25** | **2,50** | **1,4318** | **4** | Benchmark one-step rolling từ actual tuần trước. |

**Theo MAE/MASE:** chọn **B** nếu tiêu chí đã đăng ký là **sai tuyệt đối trung bình** và chi phí một lỗi lớn không vượt mức tỷ lệ đơn vị.  
**Theo RMSE:** chọn **A** nếu ưu tiên **hạn chế rủi ro các sai số lớn** theo squared loss.

Chưa có mô hình nào “tốt nhất trong mọi hoàn cảnh”. Có thể cần:

- **Tỷ lệ vượt ngưỡng:** `P(|e|>4)`: A **0/4**, B **1/4**.
- **Độ lệch có dấu:** cả hai đang underforecast.
- **Chi phí điều phối nhân sự:** thiếu 7 người/đơn vị công việc có thể tạo chi phí cao phi tuyến.
- **Biên độ dự báo/phân phối:** một điểm dự báo không đủ quản trị rủi ro tail.

### 7.2. Khi mục tiêu kinh doanh là bình quân

Một đội xử lý linh hoạt, có khả năng gọi thêm người tức thời và mất mát gần tuyến tính theo sai số tuyệt đối có thể chọn MAE làm **primary metric**, RMSE/maximum error là **guardrails**.

Ví dụ, nếu tạm giả định **1 triệu VND chi phí/đơn vị sai số tuyệt đối**, chi phí bình quân từ bộ test:

```text
A: 2,00 đơn vị × 1 triệu = 2,00 triệu VND/tuần.
B: 1,75 đơn vị × 1 triệu = 1,75 triệu VND/tuần.
```

Đây là **giả định tuyến tính đối xứng**, không phải chi phí đã đo được; và **không** chứng minh tăng doanh thu/giảm chi phí thật nếu triển khai B.

### 7.3. Khi tuần vỡ công suất rất đắt

Nếu hệ thống có ngưỡng tải và **phạt vận hành tăng mạnh** sau khi sai số vượt 4 yêu cầu, thì B có một tuần cần xử lý. Minh họa giả định:

```text
Guardrail: |error| > 4 yêu cầu.

Mô hình A:
  4/4 tuần đều |e|=2 <=4.
  Tail threshold breaches = 0/4.

Mô hình B:
  3 tuần |e|=0, 1 tuần |e|=7 >4.
  Tail threshold breaches = 1/4 = 25%.
```

Tỷ lệ 25% ở **4 tuần giả định** rất kém ổn định; cần thêm nhiều backtest windows và đánh giá impact thực tế. Nhưng nó đủ để minh họa: **metric ranking phải gắn với rủi ro quyết định**, không được lựa chọn duy nhất theo MAE khi lỗi lớn là chi phí không chấp nhận.

### 7.4. Sai dự báo cao và thấp có thể không đối xứng

Trong bài, `e=y-\hat y>0` nghĩa là thiếu dự báo. Nếu thiếu ca gây vỡ SLA còn dư ca chỉ lãng phí ít, loss có thể:

\[
L(e)=c_{\mathrm{under}}\max(e,0)
+c_{\mathrm{over}}\max(-e,0),
\]

với `c_{\mathrm{under}}>c_{\mathrm{over}}`. MAE và RMSE **không thể biểu diễn đầy đủ** mất mát bất đối xứng đó vì chúng đều không giữ dấu. Có thể thêm:

- **Mean signed error (bias)** để thấy dự báo thường thiếu hay thừa.
- **Asymmetric absolute error / weighted business cost** với đơn giá có căn cứ.
- **Quantile loss (pinball)** để chọn phân vị tối ưu với chi phí bất đối xứng.
- **Service-level/risk constraints** ở tail nếu có ngưỡng công suất.

Không tự “tăng trọng số RMSE” mà coi như đã mô phỏng đúng chi phí nhân lực nếu chưa có hàm loss từ nghiệp vụ.

## 8. Các metric tỷ lệ dễ sai: MAPE, WAPE và sMAPE

### 8.1. MAPE: không xác định khi actual bằng 0

\[
\mathrm{MAPE}
=\frac{100}{n}
\sum_{t=1}^n\left|\frac{y_t-\hat y_t}{y_t}\right|.
\]

Khi `y_t=0`, một hạng tử **không xác định** hoặc vô hạn nếu forecast khác 0. Khi `y_t` rất nhỏ nhưng khác 0, percentage error có thể cực lớn và chi phối đánh giá dù sai tuyệt đối nhỏ.

Ví dụ:

```text
Actual   = [0, 1, 100].
Forecast = [1, 2, 105].

Absolute errors = [1,1,5].
MAE = (1+1+5)/3 = 7/3 ≈ 2,333 units.

Percentage error at actual=0: |1-0|/0 → undefined.
Percentage error at actual=1: |2-1|/1 = 100%.
Percentage error at actual=100: |105-100|/100 = 5%.
```

**Không** xóa hàng `y=0` chỉ để tính MAPE mà không cảnh báo: sẽ thay đổi mẫu chấm và bỏ qua dự báo nhầm trong ngày thật sự không có nhu cầu. Không dùng `y=0` thay `y=1` theo epsilon rồi gọi đó là MAPE gốc.

MAPE còn khó với **target âm** (lợi nhuận/lợi suất âm, dòng tiền), vì ý nghĩa chia theo actual có dấu không còn phù hợp trong nhiều bài toán. Với nhu cầu intermittent/low-volume, ưu tiên MAE/RMSE/MASE có kiểm denominator hoặc loss nghiệp vụ.

### 8.2. WAPE: một tỷ lệ tổng, không phải MAPE bình quân

\[
\mathrm{WAPE}
=\frac{\sum_t |y_t-\hat y_t|}
{\sum_t|y_t|}\times100\%.
\]

Một số hệ thống gọi WAPE là **wMAPE**, nhưng cách định nghĩa wMAPE không thống nhất; vì vậy nên **ghi rõ công thức** thay vì chỉ ghi tên.

Với test chính `\sum|y_t|=16+14+18+20=68`:

```text
A: sum absolute errors = 8.
   WAPE = 8/68 = 11,7647%.

B: sum absolute errors = 7.
   WAPE = 7/68 = 10,2941%.
```

Ở **cùng test** có denominator giống nhau, WAPE và MAE sẽ cho cùng ranking. **WAPE không có nghĩa tốt hơn MAE một cách tự động**; nó:

- Không xác định khi `\sum|y_t|=0`.
- Có thể bị **các chuỗi high-volume lấn át** khi gộp nhiều series.
- Không phản ánh chi phí một lỗi lớn nếu yêu cầu tail safety.
- Có thể phụ thuộc mạnh vào mức cầu trong giai đoạn test; với trend làm mức Y tăng, WAPE có thể giảm dù absolute forecast error không giảm.

### 8.3. sMAPE cũng có các bẫy

Một phiên bản thường gặp:

\[
\mathrm{sMAPE}
=\frac{100}{n}\sum_t
\frac{2|y_t-\hat y_t|}{|y_t|+|\hat y_t|}.
\]

Nếu `y_t=\hat y_t=0`, xuất hiện `0/0`, cần **quy tắc riêng có công bố**. Có nhiều định nghĩa sMAPE khác nhau giữa thư viện/bài báo (hệ số 100/200, dùng mẫu số khác), nên so kết quả giữa hệ thống phải xác minh **formula**, không chỉ tên.

sMAPE cũng có thể bất đối xứng theo cấu trúc forecast và actual trong một số tình huống, và khó giải thích cho nhóm kinh doanh hơn lỗi tuyệt đối có đơn vị.

### 8.4. Khi nào tỷ lệ phần trăm hữu ích?

Chỉ khi:

- Actual có dấu/quy mô phù hợp, ít hoặc không có zero (đối với MAPE).
- Denominator được xác định ổn định, cùng mẫu và business question cần relative errors.
- Có kiểm tra tác động của high-volume series, outlier, target gần 0.
- Dữ liệu missing/zero được phân biệt thật sự.
- Dùng cùng định nghĩa giữa các mô hình/kỳ.

Đừng dùng một metric “phổ biến” chỉ vì dashboard mặc định có sẵn.

## 9. Tính MASE đúng khi có nhiều chuỗi và nhiều horizon

### 9.1. Mỗi chuỗi cần denominator train của riêng mình

Cho chuỗi `i` với training history riêng, định nghĩa:

\[
q_i
=\frac{1}{T_i-m_i}
\sum_{t=m_i+1}^{T_i}
|y_{i,t}-y_{i,t-m_i}|.
\]

Sau đó mỗi forecast error được scale:

\[
|e_{i,h,t}|/q_i.
\]

Nếu chuỗi này là **số ticket**, chuỗi khác là **VND doanh thu**, không thể cộng trực tiếp lỗi thô rồi chia một `q` chung. MASE giúp đưa chúng về thang vô hướng nhưng **không bảo đảm** tự động công bằng nếu một chuỗi có denominator rất nhỏ hoặc không xác định.

### 9.2. Macro và micro aggregation là hai mục tiêu khác

Ví dụ **khác bộ số chính**, chỉ để hiểu trọng số:

```text
Series Small:
  2 target weeks, abs errors [0,10].
  MAE_small = (0+10)/2 = 5.

Series Large:
  6 target weeks, abs errors [1,1,1,1,1,1].
  MAE_large = 6/6 = 1.

Macro MAE (mỗi series có trọng số bằng nhau):
  (5+1)/2 = 3.

Micro/global MAE (mỗi forecast row có trọng số như nhau):
  (0+10+1+1+1+1+1+1)/8 = 16/8 = 2.
```

**3 và 2 đều đúng** với mục tiêu riêng; điều sai là không nói rõ cách gộp. Với MASE đa chuỗi cũng phải ghi:

- **Macro MASE:** trung bình `MASE_i` trên các chuỗi có scale hợp lệ, mỗi chuỗi có trọng số như nhau.
- **Micro scaled absolute error:** trung bình toàn bộ `|e_{i,t}|/q_i` trên các forecast rows hợp lệ.
- **Business-weighted:** trọng số theo doanh thu, value at risk, số khách hoặc mức ưu tiên đã chốt từ trước; không mặc định weight theo actual test nếu nó làm thay đổi mục tiêu/khả năng so sánh.

**Một series có q_i=0** không nên bị thay bằng một giá trị MASE khổng lồ hoặc bằng 0 rồi trộn vào macro; báo riêng tỷ lệ series không có scale, metric gốc và giải pháp đánh giá đã duyệt.

### 9.3. Horizon phải được tách

Dự báo:

- **t+1 tuần** có thể dùng data tuần t;
- **t+4 tuần** không thể giả thiết biết actual t+1,t+2,t+3 khi phát hành tại t;
- **t+12 tuần** thường có uncertainty khác hẳn.

Không gộp MAE của t+1 và t+12 không có nhãn rồi bảo “model có MAE=5”. Nên báo:

\[
\mathrm{MAE}_h
=\mathrm{mean}_{t:\text{eligible}}|y_{t+h}-\hat y_{t+h|t}|
\]

cho từng `h`, kèm `n_h`, origin window và data maturity. Nếu phải có một số tổng, công bố **horizon weighting policy** và mục đích ra quyết định.

### 9.4. Point forecast và probabilistic forecast không dùng cùng metric duy nhất

Nếu model xuất **dải dự báo** hoặc **phân vị** thay vì chỉ một điểm, MAE/RMSE/MASE của point estimate không kiểm **calibration/coverage/sharpness** của phân phối.

Đánh giá bổ sung:

- **Prediction interval coverage** cùng độ rộng và target coverage đã chốt.
- **Pinball loss** cho phân vị `\tau`, ứng với asymmetry đã định nghĩa.
- **WIS/CRPS** cho dải/phân phối nếu phù hợp với loại output.
- **Service level/cost simulation** khi cần đảm bảo tồn kho/năng lực.

**Không** tuyên bố khoảng tin cậy tốt chỉ vì forecast point có MAE thấp.

## 10. Chất lượng dữ liệu: metric đúng công thức vẫn có thể chấm sai

### 10.1. Missing actual khác actual bằng 0

Nếu có 4 tuần test nhưng actual tuần 12 chưa hoàn tất:

```text
actual y12 = MISSING / NOT_FINAL.
Không được điền y12 = 0.
Không được giữ prediction B=13 rồi tính error=-13.

Options:
  - Đợi actual hoàn chỉnh theo data maturity policy;
  - Chấm riêng 3 tuần đã finalized, cùng mẫu A và B;
  - Báo số eligible periods n=3 và độ trưởng thành dữ liệu.
```

Chỉ khi target thực sự là **0 yêu cầu** với nguồn đầy đủ thì `y_t=0` mới hợp lệ; MAE/RMSE tính được, MAPE có vấn đề.

### 10.2. Forecast được phát hành khi nào?

Một lỗi đánh giá nghiêm trọng:

- Model “dự báo tuần 9” nhưng được chạy lại ở cuối tuần 9 bằng một feature chứa `actual y9`.
- Analyst lấy dự báo hiện tại từ dashboard thay thế bản forecast đã phát hành tuần trước rồi chấm như forecast lịch sử.
- Scaling/covariate imputation được fit trên cả train và test.

Đây là **look-ahead leakage**. Cần lưu forecast snapshot bất biến với `forecast_origin`, `issued_at` và `feature_available_at≤origin`. Với rolling-origin, mỗi origin chỉ có dữ liệu đã **được biết tại thời điểm đó**, không chỉ có event timestamp trong quá khứ.

### 10.3. Bản ghi trùng và định nghĩa target thay đổi

Nếu một tuần forecast bị join với 2 bản actual revisions mà không có chọn as-of:

```text
1 forecast row × 2 actual versions = 2 error rows.
```

Số điểm tăng giả và metric bị thay đổi. Cần:

1. Unique `(series,target_period,origin,horizon,model_version)` forecast.
2. Actual một bản **finalized version** cho cùng metric target.
3. Đối soát eligibility, cancellations, returns, qualification criteria và timezone.
4. Có quy tắc **restatement/version** cho actual thay đổi sau close.
5. Lưu manifest model/data/metric version và evaluation snapshot.

Đừng so một model dự báo `orders_created` với model khác dự báo `orders_paid` rồi gộp vào cùng bảng MAE chỉ vì cả hai đều “số đơn”.

### 10.4. Những bẫy cần chặn trước khi công bố

| Bẫy | Tác động đến metric | Cách kiểm |
|:--|:--|:--|
| Forecast trên test sau khi nhìn actual | Làm MAE/RMSE giảm giả | `issued_at`, feature availability, immutable forecasts. |
| Missing actual điền 0 | Tạo sai số giả | Quality flag, finalized watermark. |
| Trộn series/quy mô | MAE dominated by high-scale | Macro/micro policy và MASE từng series. |
| MASE scale tính cả test | Leakage/denominator thay đổi theo model period | Chỉ train, lưu `scale_version`. |
| MASE q=0 bị điền epsilon tùy tiện | Metric không còn đúng công thức | `NULL/NA` + reason, metric thay thế. |
| Seasonal m do người chấm tự chọn | Ranking không so sánh được | Seasonal contract cố định. |
| MAPE chia y=0 | Infinity/undefined | Cảnh báo và đổi metric. |
| Outlier bị xóa sau khi thấy error | Tạo thiên lệch có lợi | Pre-register eligibility/audit. |
| Gộp mọi horizon | Che giảm chất lượng ở dài hạn | Per-horizon metrics và weights. |
| Sai đơn vị đầu vào | Lỗi 1.000×/100× | Unit tests, VND vs nghìn VND. |
| Chấm nhiều dự báo cùng target như độc lập | Mẫu số/độ chắc chắn sai | Grain, origin/cohort policy. |
| Kết luận causal từ chênh metric | Sai bản chất đánh giá | Chỉ là **forecast performance**. |

## 11. Python/pandas: tính MAE, RMSE, MASE từ một bộ dữ liệu tự chứa

Mã dưới đây tạo chính xác bộ train/test ở mục 3, kiểm mẫu số MASE chỉ từ train, so các mô hình trên **cùng bốn tuần** và tính naive benchmark trên test. Số lượng đầu vào là **số yêu cầu**, các giá trị là giả định. Đây là mã để học viên tự chạy, **không được thực thi trong quy trình soạn bài**.

### 11.1. Tạo train, test và forecast log

```python
import math
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
TRAIN_WEEKS = pd.date_range(
    "2026-08-03", periods=8, freq="W-MON", tz=TZ
)
TEST_WEEKS = pd.date_range(
    "2026-09-28", periods=4, freq="W-MON", tz=TZ
)

train = pd.DataFrame({
    "week_start": TRAIN_WEEKS,
    "actual": [10, 12, 11, 13, 12, 14, 13, 15],
})
test = pd.DataFrame({
    "week_start": TEST_WEEKS,
    "actual": [16, 14, 18, 20],
    "model_A": [14, 12, 16, 18],
    "model_B": [16, 14, 18, 13],
})

TRAIN_END = train["week_start"].max()
TEST_START = test["week_start"].min()
EVALUATION_AS_OF = pd.Timestamp(
    "2026-11-02T00:00:00+07:00"
)

assert len(train) == 8
assert len(test) == 4
assert train["week_start"].is_unique
assert test["week_start"].is_unique
assert TRAIN_END < TEST_START
assert train["week_start"].diff().dropna().eq(
    pd.Timedelta(days=7)
).all()
assert test["week_start"].diff().dropna().eq(
    pd.Timedelta(days=7)
).all()
assert train["actual"].notna().all()
assert test[["actual", "model_A", "model_B"]].notna().all().all()
assert (test[["actual","model_A","model_B"]] >= 0).all().all()
assert test["week_start"].max() + pd.Timedelta(days=7) <= EVALUATION_AS_OF

# Ở hệ thống thật, issued_at phải lấy từ forecast log bất biến.
# Dưới đây là lịch phát hành giả định trước đầu mỗi target tuần.
test["forecast_origin"] = (
    test["week_start"] - pd.Timedelta(seconds=1)
)
assert (test["forecast_origin"] < test["week_start"]).all()

print("TRAIN:", train.to_string(index=False))
print("TEST:", test.to_string(index=False))
```

**Giới hạn:** phép `forecast_origin = target−1 giây` ở đây chỉ mô tả **giả định dữ liệu đã cho**; trong production không được tạo giả timestamp issued_at để hợp thức hóa forecast nhìn tương lai. Phải lấy thời điểm phát hành thật, khóa target/feature availability và nguồn actual.

### 11.2. Hàm metric có guardrails

```python
def point_errors(y_true, y_pred):
    """Return signed/abs/squared errors; reject bad pairs."""
    y = np.asarray(y_true, dtype=float)
    pred = np.asarray(y_pred, dtype=float)
    if y.shape != pred.shape or y.ndim != 1 or len(y) == 0:
        raise ValueError("same nonempty 1-D test sample required")
    if not np.isfinite(y).all() or not np.isfinite(pred).all():
        raise ValueError("missing or nonfinite test observation")
    e = y - pred
    return e, np.abs(e), np.square(e)


def training_naive_scale(training_y, season_length=1):
    """MASE denominator from TRAIN only; no implicit epsilon."""
    y = np.asarray(training_y, dtype=float)
    m = season_length
    if not isinstance(m, int) or m < 1 or len(y) <= m:
        raise ValueError("Need T>m and positive integer season length")
    if not np.isfinite(y).all():
        raise ValueError("Incomplete train history: audit missingness")
    q = float(np.abs(y[m:] - y[:-m]).mean())
    if not np.isfinite(q) or q <= 0:
        raise ValueError("ZERO_OR_UNAVAILABLE_TRAIN_SCALE")
    return q


def forecast_metrics(training_y, y_true, y_pred, season_length=1):
    signed, absolute, squared = point_errors(y_true, y_pred)
    q = training_naive_scale(training_y, season_length)
    mae = float(absolute.mean())
    rmse = float(np.sqrt(squared.mean()))
    return {
        "n": len(absolute),
        "mae": mae,
        "rmse": rmse,
        "mase": mae / q,
        "train_scale": q,
        "bias_actual_minus_pred": float(signed.mean()),
        "max_abs_error": float(absolute.max()),
        "above_4": int((absolute > 4).sum()),
    }


train_y = train["actual"].to_numpy()
test_y = test["actual"].to_numpy()
scale = training_naive_scale(train_y, season_length=1)
assert math.isclose(scale, 11/7, abs_tol=1e-12)

scores = {
    "A": forecast_metrics(
        train_y, test_y, test["model_A"].to_numpy()
    ),
    "B": forecast_metrics(
        train_y, test_y, test["model_B"].to_numpy()
    ),
}
assert scores["A"]["n"] == scores["B"]["n"] == 4
assert scores["A"]["mae"] == 2
assert scores["A"]["rmse"] == 2
assert math.isclose(scores["A"]["mase"], 14/11)
assert scores["B"]["mae"] == 1.75
assert scores["B"]["rmse"] == 3.5
assert math.isclose(scores["B"]["mase"], 49/44)
assert scores["A"]["above_4"] == 0
assert scores["B"]["above_4"] == 1
assert scores["A"]["rmse"] >= scores["A"]["mae"]
assert scores["B"]["rmse"] >= scores["B"]["mae"]

result = pd.DataFrame.from_dict(scores, orient="index")
result.index.name = "model"
print(result.round(4).to_string())
```

Hàm trên **raise** khi scale train bằng 0. Một hệ thống production có thể trả `MASE=NULL` kèm reason flag thay vì raise toàn pipeline, nhưng **không được lặng lẽ chia bằng epsilon** và vẫn ghi metric là MASE chuẩn.

### 11.3. Naive rolling one-step trên cùng test

```python
# Dự báo naive tuần t = actual tuần t-1 đã biết khi phát hành.
# Trong ví dụ, actual tuần trước được giả định finalized kịp origin.
naive_test = np.concatenate((
    train_y[-1:].astype(float),
    test_y[:-1].astype(float),
))
assert naive_test.tolist() == [15, 16, 14, 18]

scores["NAIVE_TEST"] = forecast_metrics(
    train_y, test_y, naive_test
)
assert scores["NAIVE_TEST"]["mae"] == 2.25
assert scores["NAIVE_TEST"]["rmse"] == 2.5
assert math.isclose(
    scores["NAIVE_TEST"]["mase"], 63/44
)

print(pd.DataFrame.from_dict(
    scores, orient="index"
)[["n","mae","rmse","mase","max_abs_error"]].round(4))

# MAE ranking vs RMSE ranking: khác nhau có chủ đích.
assert scores["B"]["mae"] < scores["A"]["mae"]
assert scores["A"]["rmse"] < scores["B"]["rmse"]
assert scores["A"]["mae"] < scores["NAIVE_TEST"]["mae"]
assert scores["B"]["mae"] < scores["NAIVE_TEST"]["mae"]
assert scores["B"]["mase"] > 1
```

Điểm cuối cùng rất quan trọng: **B có MASE>1**, dù B **thắng naive trên test theo MAE**. `MASE>1` so với **training naive average**, còn `MAE_B < MAE_naive_test` là **so trực tiếp cùng bốn target test**.

### 11.4. Tạo bảng lỗi từng tuần để drill-down

```python
rows = []
for model, column in [("A","model_A"),("B","model_B")]:
    for _, r in test.iterrows():
        e = float(r["actual"] - r[column])
        rows.append({
            "model": model,
            "target_week": r["week_start"],
            "forecast_origin": r["forecast_origin"],
            "actual": float(r["actual"]),
            "prediction": float(r[column]),
            "error": e,
            "abs_error": abs(e),
            "squared_error": e*e,
        })
evaluation_rows = pd.DataFrame(rows).sort_values(
    ["target_week","model"]
).reset_index(drop=True)

assert len(evaluation_rows) == 8
assert not evaluation_rows.duplicated(
    ["model","target_week"]
).any()
assert (
    evaluation_rows["forecast_origin"]
    < evaluation_rows["target_week"]
).all()
assert evaluation_rows.groupby("model")["abs_error"].sum().to_dict() == {
    "A": 8.0, "B": 7.0
}
assert evaluation_rows.groupby("model")["squared_error"].sum().to_dict() == {
    "A": 16.0, "B": 49.0
}
print(evaluation_rows.to_string(index=False))
```

Một bảng lỗi như vậy giúp:

- Điều tra tuần 19/10 (B dự báo thiếu 7).
- Xem lỗi có liên quan holiday, outage, promo hay loại ticket hay không.
- Tính tỷ lệ lỗi vượt ngưỡng theo từng model.
- Xác minh cả hai mô hình được chấm trên **cùng 4 target**.

Đừng xóa tuần 19/10 chỉ vì nó làm RMSE B cao; muốn loại phải có căn cứ nguồn dữ liệu hoặc eligibility policy đã khóa.

### 11.5. Vẽ sai số có dấu và độ lớn

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10,4.5))
x = np.arange(len(test))
width = 0.32
err_a = (test["actual"] - test["model_A"]).to_numpy()
err_b = (test["actual"] - test["model_B"]).to_numpy()
ax.bar(x-width/2, err_a, width, label="Model A")
ax.bar(x+width/2, err_b, width, label="Model B")
ax.axhline(0, linewidth=1)
ax.axhline(4, linewidth=1, linestyle="--",
           label="Ngưỡng |error|=4")
ax.axhline(-4, linewidth=1, linestyle="--")
ax.set_xticks(x, test["week_start"].dt.strftime("%d/%m"))
ax.set_ylabel("Actual − forecast (yêu cầu)")
ax.set_xlabel("Tuần bắt đầu, Asia/Ho_Chi_Minh")
ax.set_title("Sai số có dấu trên cùng bốn tuần test")
ax.legend()
fig.tight_layout()
plt.show()
```

Biểu đồ giữ **dấu sai số** để người xem phân biệt underforecast/overforecast; có thể thêm bảng MAE/RMSE bên dưới. Không dùng riêng màu xanh/đỏ để biểu diễn tốt/xấu khi chart cần đọc được trong chế độ đen trắng; nhãn và dấu là thông tin chính.

## 12. Python: zero actual, seasonal MASE, nhiều chuỗi và metric chọn sai

### 12.1. Trường hợp MAPE bị chia 0

```python
zero_actual = np.array([0.0, 1.0, 100.0])
zero_pred = np.array([1.0, 2.0, 105.0])
e, abs_e, sq_e = point_errors(zero_actual, zero_pred)

assert abs_e.tolist() == [1.0, 1.0, 5.0]
assert math.isclose(abs_e.mean(), 7/3)
assert (zero_actual == 0).any()

def strict_mape(y, pred):
    y = np.asarray(y, dtype=float)
    pred = np.asarray(pred, dtype=float)
    point_errors(y, pred)  # validates input shapes/missingness
    if np.any(y == 0):
        raise ValueError("MAPE_UNDEFINED_FOR_ZERO_ACTUAL")
    return 100.0 * float(
        np.mean(np.abs((y - pred)/y))
    )

try:
    strict_mape(zero_actual, zero_pred)
except ValueError as exc:
    assert str(exc) == "MAPE_UNDEFINED_FOR_ZERO_ACTUAL"
else:
    raise AssertionError("MAPE should reject actual zero")
```

Tùy hệ thống, MAPE có thể xử lý `y=0` bằng epsilon, bỏ điểm, trả infinity hoặc NaN. **Không** so kết quả giữa các thư viện trước khi biết chính sách zero và công thức thực của chúng.

### 12.2. WAPE, MASE mùa vụ và q=0

```python
def strict_wape(y, pred):
    e, absolute, _ = point_errors(y, pred)
    denominator = float(
        np.abs(np.asarray(y, dtype=float)).sum()
    )
    if denominator == 0:
        raise ValueError("WAPE_UNDEFINED_ZERO_TOTAL_ACTUAL")
    return 100.0 * float(absolute.sum()) / denominator

assert math.isclose(
    strict_wape(test_y, test["model_A"]), 100*8/68
)
assert math.isclose(
    strict_wape(test_y, test["model_B"]), 100*7/68
)

# m=2 chỉ để minh họa công thức; KHÔNG có chứng cứ
# rằng chuỗi chính thật sự mang seasonal period 2 tuần.
assert training_naive_scale(train_y, season_length=2) == 1.0
assert forecast_metrics(
    train_y, test_y, test["model_A"], season_length=2
)["mase"] == 2.0
assert forecast_metrics(
    train_y, test_y, test["model_B"], season_length=2
)["mase"] == 1.75

# Constant train: scale=0 và MASE không xác định.
try:
    training_naive_scale([5,5,5,5,5], season_length=1)
except ValueError as exc:
    assert str(exc) == "ZERO_OR_UNAVAILABLE_TRAIN_SCALE"
else:
    raise AssertionError("MASE should reject zero scale")

# Dù q=0, các metric unscaled vẫn tính được:
e, abs_e, sq_e = point_errors([5,5],[5,6])
assert abs_e.mean() == 0.5
assert math.isclose(np.sqrt(sq_e.mean()), math.sqrt(0.5))
```

### 12.3. Macro và micro MAE trên hai chuỗi khác số forecast

```python
series_errors = pd.DataFrame({
    "series_id": (
        ["Small"]*2 + ["Large"]*6
    ),
    "abs_error": [0,10,1,1,1,1,1,1],
})
per_series_mae = series_errors.groupby(
    "series_id"
)["abs_error"].mean()

assert per_series_mae["Small"] == 5
assert per_series_mae["Large"] == 1
macro_mae = float(per_series_mae.mean())
micro_mae = float(series_errors["abs_error"].mean())
assert macro_mae == 3
assert micro_mae == 2
print("Macro MAE:", macro_mae)
print("Micro MAE:", micro_mae)
```

**Không** thay macro bằng micro giữa hai báo cáo mà không cập nhật metric version. Nếu mỗi series có các horizons và weights khác nhau, cần công bố cách tính ở từng lớp trước khi đưa một số headline.

## 13. R cơ bản: tính cùng ví dụ và kiểm NA/zero scale

Mã dưới dùng **base R**, không có package phụ thuộc. Mọi đơn vị đều là số yêu cầu; không tự gán MASE cho chuỗi có denominator bằng 0.

### 13.1. Tính sai số hai mô hình và naive

```r
train_y <- c(10,12,11,13,12,14,13,15)
test_y <- c(16,14,18,20)
forecast_A <- c(14,12,16,18)
forecast_B <- c(16,14,18,13)
forecast_naive <- c(tail(train_y,1),head(test_y,-1))

stopifnot(
  length(train_y)==8,
  length(test_y)==4,
  identical(forecast_naive,c(15,16,14,18)),
  all(is.finite(train_y)),
  all(is.finite(test_y))
)

train_scale <- function(y,m=1L) {
  stopifnot(
    length(m)==1, !is.na(m),
    m==as.integer(m),m>=1,length(y)>m,
    all(is.finite(y))
  )
  q <- mean(abs(
    y[(m+1):length(y)] -
    y[seq_len(length(y)-m)]
  ))
  if (!is.finite(q) || q<=0)
    stop("ZERO_OR_UNAVAILABLE_TRAIN_SCALE")
  q
}

metrics <- function(y,pred,train,m=1L) {
  stopifnot(
    length(y)==length(pred),length(y)>0,
    all(is.finite(y)),all(is.finite(pred))
  )
  e <- y-pred
  q <- train_scale(train,m)
  c(
    n=length(e),
    mae=mean(abs(e)),
    rmse=sqrt(mean(e^2)),
    mase=mean(abs(e))/q,
    train_scale=q,
    mean_error=mean(e),
    max_abs_error=max(abs(e))
  )
}

q1 <- train_scale(train_y,1L)
stopifnot(abs(q1-11/7)<1e-12)

a <- metrics(test_y,forecast_A,train_y)
b <- metrics(test_y,forecast_B,train_y)
n <- metrics(test_y,forecast_naive,train_y)
stopifnot(
  a[["mae"]]==2,a[["rmse"]]==2,
  abs(a[["mase"]]-14/11)<1e-12,
  b[["mae"]]==1.75,b[["rmse"]]==3.5,
  abs(b[["mase"]]-49/44)<1e-12,
  n[["mae"]]==2.25,n[["rmse"]]==2.5,
  abs(n[["mase"]]-63/44)<1e-12,
  b[["mae"]]<a[["mae"]],
  a[["rmse"]]<b[["rmse"]]
)
print(round(rbind(A=a,B=b,NAIVE_TEST=n),4))
```

### 13.2. R: test season length và train constant

```r
stopifnot(
  train_scale(train_y,2L)==1,
  metrics(test_y,forecast_A,train_y,m=2L)[["mase"]]==2,
  metrics(test_y,forecast_B,train_y,m=2L)[["mase"]]==1.75
)

is_zero_scale_error <- tryCatch(
  {
    train_scale(rep(5,5),1L)
    FALSE
  },
  error=function(e) grepl(
    "ZERO_OR_UNAVAILABLE_TRAIN_SCALE",
    conditionMessage(e),fixed=TRUE
  )
)
stopifnot(isTRUE(is_zero_scale_error))

strict_wape <- function(y,pred) {
  stopifnot(
    length(y)==length(pred),
    all(is.finite(y)),all(is.finite(pred))
  )
  total <- sum(abs(y))
  if (total<=0) stop("ZERO_TOTAL_ACTUAL")
  100*sum(abs(y-pred))/total
}
stopifnot(
  abs(strict_wape(test_y,forecast_A)-100*8/68)<1e-12,
  abs(strict_wape(test_y,forecast_B)-100*7/68)<1e-12
)
```

### 13.3. R: bảng tuần và hình minh họa lỗi có dấu

```r
train_week <- seq.Date(
  as.Date("2026-08-03"),by="7 days",length.out=8
)
test_week <- seq.Date(
  as.Date("2026-09-28"),by="7 days",length.out=4
)
stopifnot(
  tail(train_week,1)<test_week[1],
  all(as.numeric(diff(train_week))==7),
  all(as.numeric(diff(test_week))==7)
)

errA <- test_y-forecast_A
errB <- test_y-forecast_B
errors <- rbind(A=errA,B=errB)
colnames(errors) <- format(test_week,"%d/%m")
barplot(
  errors,beside=TRUE,
  main="Sai số dự báo tuần (actual - forecast)",
  ylab="Yêu cầu",xlab="Tuần bắt đầu",
  legend.text=rownames(errors)
)
abline(h=0)
```

Phép vẽ chỉ minh họa tương phản **underforecast** giữa A/B; không thay cho bảng metrics và kiểm đúng thời điểm phát hành forecast. Hãy thêm tiêu đề nguồn/as-of/version nếu dùng chart trong báo cáo thật.

## 14. SQL/PostgreSQL: chấm hai mô hình và naive cùng một test

Đoạn PostgreSQL dưới đây **tự chứa toàn bộ train/test và forecasts** bằng `VALUES`. Nó tính `q` **chỉ từ train**, kiểm bốn target test, tính naive từ chuỗi actual **đã biết vào origin theo giả định**. Query chính là **ví dụ học tập**, chưa tích hợp event maturity, metadata version/issued_at của hệ thống thật.

### 14.1. Query hoàn chỉnh

```sql
-- PostgreSQL. Số liệu giả định: số yêu cầu/tuần.
-- Một forecast/model/target tuần; tất cả actual test đã chốt.
WITH train(week_start,y) AS (
    VALUES
    (DATE '2026-08-03',10::numeric),
    (DATE '2026-08-10',12::numeric),
    (DATE '2026-08-17',11::numeric),
    (DATE '2026-08-24',13::numeric),
    (DATE '2026-08-31',12::numeric),
    (DATE '2026-09-07',14::numeric),
    (DATE '2026-09-14',13::numeric),
    (DATE '2026-09-21',15::numeric)
),
test(week_start,y) AS (
    VALUES
    (DATE '2026-09-28',16::numeric),
    (DATE '2026-10-05',14::numeric),
    (DATE '2026-10-12',18::numeric),
    (DATE '2026-10-19',20::numeric)
),
forecasts(model,week_start,yhat) AS (
    VALUES
    ('A',DATE '2026-09-28',14::numeric),
    ('A',DATE '2026-10-05',12::numeric),
    ('A',DATE '2026-10-12',16::numeric),
    ('A',DATE '2026-10-19',18::numeric),
    ('B',DATE '2026-09-28',16::numeric),
    ('B',DATE '2026-10-05',14::numeric),
    ('B',DATE '2026-10-12',18::numeric),
    ('B',DATE '2026-10-19',13::numeric)
),
train_lags AS (
    SELECT
        week_start,y,
        LAG(y) OVER (
            ORDER BY week_start
        ) AS previous_y
    FROM train
),
naive_scale AS (
    SELECT
        AVG(ABS(y-previous_y)) AS q_train_naive
    FROM train_lags
    WHERE previous_y IS NOT NULL
),
history AS (
    SELECT week_start,y FROM train
    UNION ALL
    SELECT week_start,y FROM test
),
history_lags AS (
    SELECT
        week_start,y,
        LAG(y) OVER (
            ORDER BY week_start
        ) AS previous_actual
    FROM history
),
all_forecasts AS (
    SELECT model,week_start,yhat
    FROM forecasts
    UNION ALL
    SELECT
        'NAIVE_TEST' AS model,
        h.week_start,
        h.previous_actual AS yhat
    FROM history_lags h
    JOIN test t ON t.week_start=h.week_start
),
scored AS (
    SELECT
        f.model,f.week_start,
        t.y AS actual,
        f.yhat,
        (t.y-f.yhat) AS signed_error,
        ABS(t.y-f.yhat) AS abs_error,
        POWER(t.y-f.yhat,2) AS squared_error
    FROM all_forecasts f
    JOIN test t ON t.week_start=f.week_start
    WHERE t.y IS NOT NULL AND f.yhat IS NOT NULL
),
model_scores AS (
    SELECT
        model,
        COUNT(*) AS n,
        AVG(abs_error) AS mae,
        SQRT(AVG(squared_error)) AS rmse,
        AVG(signed_error) AS mean_signed_error,
        MAX(abs_error) AS max_abs_error,
        COUNT(*) FILTER (
            WHERE abs_error>4
        ) AS n_over_4
    FROM scored
    GROUP BY model
)
SELECT
    m.model,m.n,
    ROUND(m.mae,4) AS mae,
    ROUND(m.rmse,4) AS rmse,
    ROUND(
        m.mae/NULLIF(s.q_train_naive,0),4
    ) AS mase,
    ROUND(s.q_train_naive,6) AS train_naive_scale,
    ROUND(m.mean_signed_error,4) AS bias_actual_minus_pred,
    m.max_abs_error,m.n_over_4,
    CASE
        WHEN s.q_train_naive IS NULL
          OR s.q_train_naive=0
        THEN 'ZERO_OR_UNAVAILABLE_TRAIN_SCALE'
        ELSE 'OK'
    END AS mase_scale_status
FROM model_scores m
CROSS JOIN naive_scale s
ORDER BY m.model;
```

### 14.2. Kết quả mong đợi

| Model | n | MAE | RMSE | MASE | q train | Bias (actual−forecast) | Max | Over4 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| **A** | **4** | **2,0000** | **2,0000** | **1,2727** | **1,571429** | **2,0000** | **2** | **0** |
| **B** | **4** | **1,7500** | **3,5000** | **1,1136** | **1,571429** | **1,7500** | **7** | **1** |
| **NAIVE_TEST** | **4** | **2,2500** | **2,5000** | **1,4318** | **1,571429** | **1,2500** | **4** | **0** |

Tất cả có `mase_scale_status='OK'`. **Bias naive** bằng:

\[
(1-2+4+2)/4=1,25.
\]

Giá trị MASE được tính từ **cùng q train** của chuỗi hỗ trợ. Trong hệ thống nhiều `series_id`, phải tính scale và join theo **series_id + training/model protocol** (không chỉ cross join một q toàn cục).

### 14.3. Tại sao `NULLIF` không phải “sửa dữ liệu”?

`m.mae/NULLIF(q,0)` trả **NULL** nếu `q=0`, giúp query không crash. Tuy nhiên **NULL phải đi với trạng thái có lý do**, không được:

- `COALESCE(MASE,0)` rồi hiển thị như hiệu suất hoàn hảo;
- `COALESCE(MASE,9999)` rồi đưa vào ranking mà không có giải thích;
- `NULLIF(q,0.000001)` và tuyên bố đó là MASE chuẩn;
- Loại series khỏi aggregate mà không báo **coverage**.

Nếu q=0, cần kiểm nguồn train có đủ kỳ chưa và target có thật sự constant/intermittent không; báo MAE/RMSE riêng.

### 14.4. SQL kiểm trùng và coverage cho bảng production

Đối với schema thực, chạy QA độc lập trước khi chấm. Dưới đây là **pattern** dùng tên bảng tượng trưng, không phải query chạy với CTE `VALUES` phía trên:

```sql
-- Ví dụ một bảng forecast log thật:
-- forecast_log(series_id,target_week,forecast_origin,
--              horizon,model_version,issued_at,predicted_value)
SELECT
    series_id,target_week,forecast_origin,
    horizon,model_version,COUNT(*) AS n
FROM forecast_log
GROUP BY
    series_id,target_week,forecast_origin,
    horizon,model_version
HAVING COUNT(*)>1;

-- Ví dụ actual snapshot:
-- actual_weekly(series_id,target_week,actual_version,
--               finalized_at,actual_value,quality_status)
-- Chọn đúng actual_version/as_of trước khi join:
SELECT
    series_id,target_week,actual_version,
    COUNT(*) AS n
FROM actual_weekly
GROUP BY series_id,target_week,actual_version
HAVING COUNT(*)>1;

-- Bản QA đánh dấu forecast phát hành sau target bắt đầu.
SELECT *
FROM forecast_log
WHERE issued_at >= target_week;
```

Điều kiện cuối chỉ có ý nghĩa khi `target_week` được chuyển đúng thành timestamp **đầu kỳ ở timezone hợp đồng** và trường issued_at đã chuẩn hóa. Một forecast được phép phát hành **sau đầu kỳ** nếu bài toán là nowcasting hoặc updating intra-period, nhưng khi ấy **horizon/contract khác** và phải chấm ở lớp tương ứng, không trộn với forecast phát hành trước kỳ.

### 14.5. Khi dùng SQL để chấm nhiều horizon

Trước `GROUP BY model`, cần ít nhất:

```text
GROUP BY series_id, model_version, horizon
filter quality_status='FINAL'
filter actual_available_at <= evaluation_as_of
filter feature_availability <= forecast_origin
enforce one forecast per target/origin/horizon
join train_naive_scale on series_id+train_window+seasonality
```

**Không** lấy `COUNT(*)` sau join many-to-many giữa actual revisions và forecast versions rồi tin rằng đó là số target. Các mẫu phải cùng eligibility và snapshot giữa hai mô hình mới có thể so ranking.

## 15. Rolling-origin backtest: quy tắc đánh giá phải độc lập với model

### 15.1. Random split là sai với nhiều câu hỏi forecasting

Dữ liệu thời gian có trật tự. Nếu trộn ngẫu nhiên tuần từ tháng 9 vào train rồi dự báo tuần tháng 8 trong test, model có thể học thông tin **đến sau thời điểm phải ra quyết định**. Cách đánh giá nghiêm ngặt hơn:

```text
Tại mỗi origin t:
  1. Chỉ lấy records/features đã available_at<=origin.
  2. Fit/tune model và preprocessing trong train <=origin.
  3. Phát hành forecast cho tuần t+h; lưu prediction bất biến.
  4. Sau khi actual t+h finalized, tính error.
  5. Tiếp tục origin sau mà không sửa dự báo cũ.
  6. Gộp trên cùng origins, horizons, eligibility.
```

**Training scale của MASE:** phải định nghĩa protocol rõ cho từng origin:

- **Fixed-origin scale:** dùng cùng training window đã khóa cho tất cả forecasts trong một evaluation run, hữu ích khi so nhiều model trên một giai đoạn cố định.
- **Expanding-origin scale:** ở mỗi origin cập nhật train và scale, rồi tính `|e|/q_{\mathrm{origin}}`. Lúc đó nên công bố đó là **mean of origin-scaled errors**, không gọi là MAE test chia một q cố định.

Không tự trộn hai protocol rồi so các mô hình như thể cùng công thức. Trong ví dụ chính, **q train cố định = 11/7** cho cả bốn tuần test.

### 15.2. So forecast values được lưu, không tạo lại từ actual

Trong production, một bảng `forecast_issued` nên chứa:

```text
series_id,target_week,horizon,
forecast_origin,issued_at,
model_id,model_version,
prediction_value,
training_window_start,training_window_end,
feature_manifest_hash,source_watermark,
run_id,metrics_protocol_version
```

Model A và B có thể được huấn luyện/tune khác nhau, nhưng **tất cả dự báo đem chấm** phải là dự báo **thật sự đã phát hành trước khi target được quan sát**. Một forecast được backfill sau này cần gắn `backtest_simulated=true`, mô phỏng đúng feature availability quá khứ, không đổi nhãn thành live-issued.

### 15.3. Chọn metric và model trên validation, đánh giá cuối trên test chưa nhìn thấy

Nếu đội thử 30 model và chọn mô hình có MAE thấp nhất trên **bốn tuần test**, đó là **model selection on test**. Mọi báo cáo tiếp tục dùng chính bốn tuần ấy để tuyên bố model thắng đều bị optimism bias.

Quy trình đúng khi đủ dữ liệu:

1. **Train window:** fit model.
2. **Validation rolling-origin:** chọn model/hyperparameters và metric ưu tiên theo cost.
3. **Final holdout:** chấm một lần sau khi khóa lựa chọn.
4. **Monitoring:** đo hiệu suất vận hành theo snapshot và cohort tiếp theo, tránh tự sửa historical predictions.

Với đúng **8 train + 4 test** trong ví dụ, không thể kỳ vọng kết luận tổng quát; chuỗi được thiết kế chỉ để chứng minh xung đột metric.

### 15.4. Chỉ số độ không chắc chắn của chênh lệch metric

Điểm A so với B trên cùng bốn target là **paired comparison**. Chênh metric có thể dao động lớn theo tuần, nhất là khi có trend/seasonality/autocorrelation:

- Không lấy standard error kiểu i.i.d mà không kiểm phụ thuộc.
- Nếu đủ lịch sử, cân nhắc **block bootstrap** hoặc thủ tục thống kê phù hợp với overlapping horizons và autocorrelation của loss differences.
- Phân tầng theo product/market/event regime, tránh kết luận từ một tuần outage.
- Báo số origin, số target và khoảng tin cậy nếu được ước lượng có căn cứ.

**Không** hứa rằng ranking MAE/RMSE từ bốn quan sát sẽ tồn tại trên các quý tiếp theo.

## 16. Hướng dẫn ra quyết định: chọn đúng loss, đúng mẫu, đúng đối tượng

### 16.1. Cây quyết định nhanh

```mermaid
flowchart TD
    A["Mục tiêu dự báo và quyết định là gì?"] --> B{"Forecast point hay phân phối?"}
    B -->|Phân phối/quantiles| C["Kiểm pinball/CRPS/WIS, coverage, width và cost"]
    B -->|Point forecast| D{"Lỗi lớn có phạt mạnh hơn?"}
    D -->|Có| E["RMSE + tail/threshold guardrails"]
    D -->|Không, gần tuyến tính| F["MAE"]
    D -->|Chi phí high/low khác nhau| G["Asymmetric loss + bias/quantile"]
    E --> H{"So nhiều series khác scale?"}
    F --> H
    G --> H
    H -->|Có| I["MASE per-series train-only + macro/micro policy"]
    H -->|Không| J["Giữ MAE/RMSE theo đơn vị gốc"]
    I --> K{"q_train > 0 và đủ lịch?"}
    K -->|Không| L["MASE=N/A, báo MAE/RMSE + reason"]
    K -->|Có| M["Backtest trên cùng origin/horizon/maturity"]
    J --> M
    M --> N["Đối chiếu naive test và chi phí nghiệp vụ"]
```

**Đây là hướng dẫn**, không phải thuật toán quyết định thay chuyên gia. Ví dụ nhiều chuỗi nhưng cost-of-underforecast bất đối xứng cần **cả scaled comparison và business loss**, chứ không chọn một metric duy nhất làm mọi việc.

### 16.2. Chốt một metric chính và các guardrails

Ví dụ đề xuất trước khi đánh giá (tùy mục tiêu):

| Bài toán | Primary metric ứng viên | Guardrail cần cân nhắc | Tránh |
|:--|:--|:--|:--|
| Khối lượng công việc cùng scale | **MAE** nếu loss tuyến tính | RMSE, max abs, bias. | Gán MAE là % không có công thức. |
| Công suất có phạt vỡ ngưỡng | **RMSE** hoặc cost loss | `P(|e|>c)`, SLA breach, underforecast bias. | Chỉ nhìn MAE. |
| So nhiều series khác scale | **MASE** với q hợp lệ | MAE tại từng series, denominator coverage, macro/micro. | Dùng một q toàn hệ thống. |
| Nhu cầu intermittent nhiều zero | **MAE/RMSE** + volume/cost policy; MASE nếu q>0 | Occurrence/quantity accuracy, bias, intermittent benchmarks. | MAPE chia 0, epsilon lén lút. |
| Forecast quantiles/tồn kho | **Pinball loss** tại quantile đã chọn | Coverage, width, realized cost, calibration. | Chỉ chấm forecast point bằng MAE. |
| Nhiều horizon | **Metric theo horizon** | Per-horizon bias, sample sizes, target maturity. | Gộp t+1 với t+12 không nhãn. |

### 16.3. Pinball loss ngắn gọn cho trường hợp bất đối xứng

Với forecast quantile `q_\tau` của target y:

\[
\rho_\tau(y-q_\tau)
=
\begin{cases}
\tau(y-q_\tau), & y-q_\tau\ge0,\\
(1-\tau)(q_\tau-y), & y-q_\tau<0.
\end{cases}
\]

Với `\tau=0,8`, dự báo thiếu bị phạt theo hệ số `0,8` trên lỗi dương; dự báo thừa bị phạt theo `0,2` trên lỗi âm. **Hệ số chỉ là tỷ lệ loss chuẩn hóa**, không có nghĩa một đơn vị thiếu chắc tốn gấp bốn tiền mặt nếu chưa ánh xạ vào chi phí nghiệp vụ.

Nếu penalty thật khoảng `c_{\mathrm{under}}=4`, `c_{\mathrm{over}}=1` cho một đơn vị, quantile mục tiêu:

\[
\tau
=\frac{c_{\mathrm{under}}}
{c_{\mathrm{under}}+c_{\mathrm{over}}}
=\frac{4}{5}=0,8,
\]

dưới giả định cost tuyến tính và điều kiện lựa chọn đơn vị phù hợp. Việc lựa chọn quantile chỉ có ý nghĩa khi model **xuất phân phối/quantile forecast**; không lấy forecast B của point model rồi tự gán “B là P80”.

### 16.4. Câu chuyện kết quả chính để trình bày cho quản lý

Một bản tóm tắt có thể viết:

> “Trên bốn tuần test giả định, mô hình **B** có MAE thấp hơn A (**1,75 so với 2 yêu cầu**), nhưng **A** có RMSE thấp hơn B (**2 so với 3,5**) vì B dự báo thiếu tới **7 yêu cầu** ở tuần cuối. MASE dùng training naive scale `11/7` cho thấy A≈**1,273**, B≈**1,114**, và chỉ phản ánh sai số so với biến động naive **trong train**. Khi chấm naive one-step trên cùng test, MAE naive là **2,25**, nên cả A và B đều tốt hơn về MAE, nhưng B thua cả A và naive về RMSE. Nếu sai sót lớn gây nguy cơ vỡ SLA, cần ưu tiên kiểm tail cost/RMSE và tăng số tuần backtest trước khi chọn mô hình triển khai; chưa thể kết luận ổn định chỉ từ bốn tuần.”

Kết luận này **không tự chọn A hoặc B trong mọi tình huống** và không giả lập số tiền tác động nếu chưa có cost model.

### 16.5. Báo cáo nên cho thấy điểm yếu chứ không chỉ “winner”

Một template đánh giá:

```text
Target: qualified support requests/week, VN.
Train: 2026-08-03 ... 2026-09-21, n=8.
Holdout test: 2026-09-28 ... 2026-10-19, n=4.
Frequency: weekly Monday, Asia/Ho_Chi_Minh.
Evaluation as-of: 2026-11-02 00:00+07; actual FINAL.
Horizon: one-step ahead; forecast issued before target.
Error convention: actual - forecast.
Scale MASE: in-sample nonseasonal naive, q=11/7.

Model A: MAE2.00, RMSE2.00, MASE1.2727, max|e|2.
Model B: MAE1.75, RMSE3.50, MASE1.1136, max|e|7.
Naive test: MAE2.25, RMSE2.50, MASE1.4318.

Interpretation: MAE/MASE favor B; RMSE/tail favor A.
Limitations: n=4, synthetic series, no causal claim,
             no validated cost model or uncertainty interval.
Next step: longer rolling-origin evaluation + business loss.
```

## 17. Bài tập độc lập: dự báo nhu cầu gián đoạn có nhiều số 0

**Đây là bộ số mới, độc lập với 8 tuần train/4 tuần test ở ví dụ chính.** Một đơn vị nhỏ dự báo **số lượt yêu cầu bổ sung hàng mỗi ngày**, trong đó có nhiều ngày không phát sinh yêu cầu. Cần chọn metric không bị chia cho 0 và phân biệt benchmark mùa vụ.

### 17.1. Metric contract của bài tập

- **Đơn vị:** yêu cầu bổ sung hàng/ngày, không phải doanh thu.
- **Timezone:** `Asia/Ho_Chi_Minh`; mỗi dòng là một ngày lịch, không khuyết ngày.
- **Train:** **01–08/10/2026**, tám ngày đầy đủ.
- **Holdout test:** **09–12/10/2026**, bốn ngày có actual đã chốt.
- **As-of đánh giá:** **15/10/2026 00:00+07** theo giả định nguồn đã hoàn chỉnh.
- **Forecast C/D:** đều phát hành trước mỗi target day (one-step-ahead), dữ liệu giả định không tiết lộ cách model được huấn luyện.
- **Error:** actual minus forecast; MAE/RMSE tính từ chính bốn test targets.
- **MASE không mùa vụ:** naive `m=1`, scale **chỉ train**.
- **MASE mùa vụ minh họa:** `m=2`, **giả sử** có chu kỳ hai ngày được xác nhận bởi lịch vận hành ở một phiên bản quy tắc khác.
- **Missing:** mọi giá trị `0` trong bảng là zero hợp lệ đã xác minh, không phải pipeline outage.

### 17.2. Dữ liệu train

| Ngày | `y_t` thực tế |
|:--|--:|
| 01/10/2026 | **0** |
| 02/10/2026 | **2** |
| 03/10/2026 | **0** |
| 04/10/2026 | **4** |
| 05/10/2026 | **0** |
| 06/10/2026 | **2** |
| 07/10/2026 | **0** |
| 08/10/2026 | **4** |

```text
train = [0,2,0,4,0,2,0,4]
```

### 17.3. Dữ liệu test và hai mô hình

| Ngày | Actual `y_t` | Forecast C | Forecast D |
|:--|--:|--:|--:|
| **09/10/2026** | **0** | **0** | **0** |
| **10/10/2026** | **3** | **2** | **3** |
| **11/10/2026** | **0** | **1** | **0** |
| **12/10/2026** | **6** | **4** | **1** |

### 17.4. Câu hỏi tự giải

1. Viết vector sai số có dấu `e=y-\hat y`, trị tuyệt đối và bình phương cho C và D.
2. Tính `\mathrm{MAE}_C,\mathrm{MAE}_D`, `\mathrm{RMSE}_C,\mathrm{RMSE}_D` và mô hình tốt hơn theo từng metric.
3. Tính denominator MASE không mùa vụ `q_{train,1}` từ chính tám ngày train. Có bao nhiêu chênh tuyệt đối?
4. Tính MASE của C/D. Vì sao MASE của hai mô hình **cùng q** nhưng không bằng MAE về mặt giá trị số?
5. Nếu được phép xem `m=2` là mùa vụ có căn cứ, tính `q_{train,2}` và `MASE_2(C),MASE_2(D)`. Vì sao không thể đổi `m` tùy ý để giải thích model?
6. Tính `WAPE_C,WAPE_D`. MAPE có xác định không trên cả bốn ngày? Vì sao?
7. Với chính sách “cảnh báo nếu `|error|>3` yêu cầu”, mô hình nào có nhiều lần vi phạm ngưỡng hơn?
8. Tính **mean signed error** của C/D; giải thích dấu theo quy ước.
9. Dự báo naive one-step rolling trên test (actual của ngày trước đã biết) gồm những số nào? Tính **MAE naive trên test**, khác gì với denominator MASE?
10. Một SKU khác luôn có training actual `[5,5,5,5,5]` và test actual `[5,5]`, forecast `[5,6]`. Tính MAE, RMSE. MASE không mùa vụ có hợp lệ không? Nêu cách báo cáo.
11. Vì sao metric tỷ lệ phần trăm thường khó dùng cho dữ liệu này? Nếu muốn so nhóm nhiều ngày 0 với nhóm volume cao, nên kèm những metric/caveat nào?
12. Viết một đoạn nhận xét **3–5 câu** cho trưởng nhóm: ranking, benchmark, zero-actual và việc nên kiểm thêm.

**Dừng ở đây để tự giải.** Không mở lời giải bên dưới trước khi có bảng lỗi, hai mẫu số MASE và số lượng target hợp lệ. Những ngày `y=0` là **actual hợp lệ**, không tự xóa.

## 18. Lời giải bài tập: tính từ sai số đến metric

### 18.1. Sai số từng ngày

**1.** Với `e=y-\hat y`:

```text
Actual y     = [0, 3, 0, 6]
Forecast C   = [0, 2, 1, 4]
Forecast D   = [0, 3, 0, 1]

C:
  error      = [0, 1,-1, 2]
  abs(error) = [0, 1, 1, 2]
  error^2    = [0, 1, 1, 4]

D:
  error      = [0, 0, 0, 5]
  abs(error) = [0, 0, 0, 5]
  error^2    = [0, 0, 0,25]
```

Tất cả bốn ngày đều có actual chốt hợp lệ, kể cả ngày `y=0`; **n=4** cho cả C và D.

### 18.2. MAE và RMSE

**2.** Mô hình C:

\[
\mathrm{MAE}_C
=\frac{0+1+1+2}{4}
=\boxed{1\ \mathrm{yêu\ cầu}}.
\]

\[
\mathrm{RMSE}_C
=\sqrt{\frac{0+1+1+4}{4}}
=\sqrt{1,5}
\approx\boxed{1,224745\ \mathrm{yêu\ cầu}}.
\]

Mô hình D:

\[
\mathrm{MAE}_D
=\frac{0+0+0+5}{4}
=\boxed{1,25\ \mathrm{yêu\ cầu}}.
\]

\[
\mathrm{RMSE}_D
=\sqrt{\frac{0+0+0+25}{4}}
=\sqrt{6,25}
=\boxed{2,5\ \mathrm{yêu\ cầu}}.
\]

Với bộ test này **C tốt hơn D theo cả MAE và RMSE**. D chính xác ở ba ngày nhưng dự báo thiếu **5** vào ngày cuối; penalty bình phương làm RMSE D cao hơn rõ.

### 18.3. Scale MASE không mùa vụ

**3.** Từ `train=[0,2,0,4,0,2,0,4]`:

```text
Chênh tuyệt đối 1 ngày:
|2−0| = 2
|0−2| = 2
|4−0| = 4
|0−4| = 4
|2−0| = 2
|0−2| = 2
|4−0| = 4

Tổng = 20, số chênh = 7.
q_train,1 = 20/7 ≈ 2,857143 yêu cầu.
```

**4.** MASE:

\[
\mathrm{MASE}_C
=\frac{1}{20/7}
=\frac{7}{20}
=\boxed{0,3500}.
\]

\[
\mathrm{MASE}_D
=\frac{1,25}{20/7}
=\frac{7}{16}
=\boxed{0,4375}.
\]

**MASE<1** ở cả hai nghĩa test MAE thấp hơn **in-sample naive one-day scale**. Không thể từ đó kết luận C/D chắc đánh bại naive **trên test**, hoặc một model có chất lượng ổn định trên những tháng tiếp theo.

### 18.4. Seasonal MASE với `m=2`

**5.** Trên train:

```text
t3 so t1: |0−0| = 0.
t4 so t2: |4−2| = 2.
t5 so t3: |0−0| = 0.
t6 so t4: |2−4| = 2.
t7 so t5: |0−0| = 0.
t8 so t6: |4−2| = 2.

Tổng abs seasonal differences = 6.
Số pairs T−m = 8−2 = 6.
q_train,2 = 6/6 = 1.

MASE_2(C) = 1/1 = 1,00.
MASE_2(D) = 1,25/1 = 1,25.
```

Theo seasonal-naive train scale giả định, C **bằng** mức `MASE_2=1`, D cao hơn. Sự thay đổi từ `MASE_1(C)=0,35` sang `MASE_2(C)=1` chỉ do **đổi baseline scale**, không phải model C bất ngờ kém đi. **Season length phải dựa trên mùa vụ được thẩm định trước**, không được chọn sau khi đã biết kết quả.

### 18.5. WAPE, MAPE, threshold và bias

**6.** Tổng actual tuyệt đối:

\[
\sum|y_t|=0+3+0+6=\boxed{9}.
\]

WAPE C:

\[
\mathrm{WAPE}_C
=100\frac{4}{9}
\approx\boxed{44,44\%}.
\]

WAPE D:

\[
\mathrm{WAPE}_D
=100\frac{5}{9}
\approx\boxed{55,56\%}.
\]

**MAPE không xác định** trên cả bốn ngày vì hai ngày `y_t=0`; không thể chia zero. Nếu bỏ hai ngày zero, ta thay đổi **mẫu đánh giá** và đánh rơi khả năng chấm forecast sai khi thực tế không phát sinh yêu cầu, nên không làm điều đó mà không ghi rõ metric khác.

**7. Guardrail `|e|>3`:**

```text
C abs errors = [0,1,1,2] → 0/4 vi phạm.
D abs errors = [0,0,0,5] → 1/4 vi phạm.
```

**8. Mean signed error:**

\[
\mathrm{ME}_C
=\frac{0+1-1+2}{4}
=\boxed{+0,5}.
\]

\[
\mathrm{ME}_D
=\frac{0+0+0+5}{4}
=\boxed{+1,25}.
\]

Dương theo `actual−forecast` nghĩa **underforecast trung bình**. Bias gần 0 cũng có thể do lỗi âm/dương triệt tiêu, vì vậy **không** thay MAE/RMSE bằng mean signed error.

### 18.6. Naive test và trường hợp q=0

**9. Naive one-step rolling trên test:**

```text
Train ngày 08/10 có y8=4.
Actual test           = [0,3,0,6].
Naive rolling forecast= [4,0,3,0].
Errors                = [-4,3,-3,6].
Absolute errors       = [4,3,3,6].

Naive test MAE = (4+3+3+6)/4
               = 16/4 = 4 yêu cầu.

Naive test RMSE = sqrt((16+9+9+36)/4)
                = sqrt(17,5)
                ≈ 4,1833 yêu cầu.

Naive test MASE_1 = 4/(20/7)
                  = 7/5 = 1,4.
```

**Không nhầm** `q_{train,1}=20/7≈2,857` với `MAE_naive_test=4`. Một denominator MASE được tính trong **train**, còn performance của baseline trên **test** được chấm bằng actual mới.

**10. Train constant** `[5,5,5,5,5]`:

```text
q_train,1 = (0+0+0+0)/4 = 0.

Test actual    = [5,5].
Test forecast  = [5,6].
Errors         = [0,-1].
Abs errors     = [0,1].
Squared errors = [0,1].

MAE = (0+1)/2 = 0,5.
RMSE = sqrt((0+1)/2) = sqrt(0,5) ≈ 0,7071.
MASE = MAE/0 = UNDEFINED.
```

Trong dashboard, hiển thị `MASE=N/A` với `reason=ZERO_TRAIN_SCALE`, đồng thời báo MAE=0,5, RMSE≈0,7071. Không impute MASE=0 hoặc 1000 rồi xếp hạng chung với các series có scale hợp lệ.

### 18.7. Khuyến nghị ngắn từ bài tập

**11.** Vì test có actual zero, **MAPE không phù hợp**. WAPE tính được ở đây vì tổng actual=9, nhưng khi gộp nhiều SKU nó có thể thiên về series volume cao và không phản ánh tail/cost. Nên kèm **MAE, RMSE, MASE nếu q>0**, bias, số ngày phát sinh vs không phát sinh, benchmark seasonal-naive phù hợp và mẫu số/coverage. Nếu quyết định tồn kho có chi phí thiếu hàng cao, cần service-level/cost loss hoặc quantile forecast và kiểm calibration.

**12. Kết luận mẫu:**

> “Trong bốn ngày test giả định, mô hình **C** có MAE **1,00**, RMSE **1,225** và MASE không mùa vụ **0,35**, đều tốt hơn D (lần lượt **1,25**, **2,50** và **0,4375**). Hai ngày có số yêu cầu bằng 0 khiến **MAPE không xác định**, nên không dùng MAPE để chọn mô hình. Nếu có cơ sở nghiệp vụ cho mùa vụ hai ngày, MASE phải so với `q_{train,2}=1` và C khi đó bằng **1,00**, chứ không đổi chu kỳ tùy tiện. Nên kiểm dữ liệu zero có thật, đánh giá nhiều giai đoạn rolling-origin và tổn thất thiếu hàng trước khi triển khai.”

### 18.8. Python thuần để tự kiểm toàn bộ bài tập

```python
from math import sqrt, isclose
from statistics import mean

# BỘ BÀI TẬP ĐỘC LẬP: 8 NGÀY train + 4 NGÀY test.
tr = [0,2,0,4,0,2,0,4]
actual = [0,3,0,6]
forecast_c = [0,2,1,4]
forecast_d = [0,3,0,1]

def train_q(y,m):
    if m<1 or len(y)<=m:
        raise ValueError("invalid season length")
    q = mean(
        abs(y[i]-y[i-m]) for i in range(m,len(y))
    )
    return q if q>0 else None

def score(y,pred,q):
    assert len(y)==len(pred)>0
    errors = [a-b for a,b in zip(y,pred)]
    abs_err = [abs(e) for e in errors]
    mae = mean(abs_err)
    rmse = sqrt(mean(e*e for e in errors))
    return {
        "mae": mae,
        "rmse": rmse,
        "mase": None if q is None else mae/q,
        "mean_error": mean(errors),
        "n_over3": sum(abs(e)>3 for e in errors),
    }

q1 = train_q(tr,1)
q2 = train_q(tr,2)
assert isclose(q1,20/7)
assert isclose(q2,1.0)

C = score(actual,forecast_c,q1)
D = score(actual,forecast_d,q1)
assert isclose(C["mae"],1.0)
assert isclose(C["rmse"],sqrt(1.5))
assert isclose(C["mase"],7/20)
assert isclose(C["mean_error"],0.5)
assert C["n_over3"]==0

assert isclose(D["mae"],1.25)
assert isclose(D["rmse"],2.5)
assert isclose(D["mase"],7/16)
assert isclose(D["mean_error"],1.25)
assert D["n_over3"]==1

assert isclose(score(actual,forecast_c,q2)["mase"],1)
assert isclose(score(actual,forecast_d,q2)["mase"],1.25)

naive = [tr[-1]]+actual[:-1]
assert naive == [4,0,3,0]
N = score(actual,naive,q1)
assert isclose(N["mae"],4)
assert isclose(N["rmse"],sqrt(17.5))
assert isclose(N["mase"],1.4)

assert actual.count(0)==2
assert isclose(100*4/sum(abs(x) for x in actual),
               100*4/9)
assert isclose(100*5/sum(abs(x) for x in actual),
               100*5/9)

assert train_q([5,5,5,5,5],1) is None
constant_case = score([5,5],[5,6],None)
assert isclose(constant_case["mae"],0.5)
assert isclose(constant_case["rmse"],sqrt(0.5))
assert constant_case["mase"] is None

print("C:",C)
print("D:",D)
print("Naive test:",N)
print("Constant train case:",constant_case)
```

## 19. Nâng cao: metric nào cho loại forecast nào?

### 19.1. Không có một metric thắng mọi tác vụ

| Loại output | Câu hỏi quyết định | Metric hữu ích | Cảnh báo |
|:--|:--|:--|:--|
| **Point count forecast** | Thường sai bao nhiêu ticket? | **MAE** | Bỏ qua tail/risk. |
| **Point forecast có tail nặng** | Có tuần lỗi cực lớn không? | **RMSE**, tail threshold | Nhạy lỗi dữ liệu chưa QA. |
| **So nhiều series khác scale** | Sai so với lịch sử riêng ra sao? | **MASE** mỗi chuỗi | q=0/season mismatch. |
| **Demand nhiều zero** | Forecast sai lúc không phát sinh bao nhiêu? | MAE/RMSE, occurrence metrics, MASE nếu hợp lệ | MAPE không xác định. |
| **Forecast quantile** | Đặt lượng tồn kho với under/over cost? | Pinball loss, realized cost | Không chấm quantile chỉ như mean point. |
| **Prediction interval** | Dải có phủ đủ actual mà không quá rộng? | Coverage + width, WIS | Coverage cao bằng dải vô cùng rộng không hữu ích. |
| **Probabilistic distribution** | Phân phối có calibrated và sắc nét? | CRPS, log score phù hợp | Một metric point không đánh giá phân phối. |
| **Cash/revenue có âm** | Sai bao nhiêu tiền? | MAE/RMSE theo tiền, scaled method hợp lệ | MAPE trên dấu âm khó diễn giải. |
| **Hierarchical forecasts** | Tổng vùng có khớp chi nhánh không? | Per-level metrics + coherence/aggregation checks | Không chỉ chấm tổng để che local bias. |
| **Many-step forecasts** | Lỗi theo horizon ra sao? | MAE_h/RMSE_h/MASE_h | Không mix horizon thiếu nhãn. |

### 19.2. “Không phù hợp” phụ thuộc dữ liệu và hợp đồng

- **MAE** không xấu, nhưng thiếu độ nhạy với lỗi lớn nếu đó là chi phí chính.
- **RMSE** không “chuẩn hơn” mọi lúc; nó có thể để một lỗi ngoại lệ chi phối ranking.
- **MASE** hữu ích để scale, nhưng không dùng nếu thiếu train hoặc denominator không xác định.
- **MAPE** không an toàn với zero/near-zero actual và có thể làm sai mục tiêu khi target có âm.
- **WAPE** có thể hữu ích cho relative aggregate error nhưng không tự giải quyết bias, intermittent demand hay priority weighting.
- **sMAPE** không phải thuốc chữa mọi zero và có nhiều định nghĩa khác nhau.
- **Chỉ tiêu tài chính** cần **business loss** nếu sai số dự báo dẫn đến quyết định tồn kho/nhân sự với chi phí không tuyến tính.

### 19.3. Đánh giá metric phải công bằng giữa các mô hình

Trước khi xếp hạng mô hình:

```text
SAME:
  series/cohort eligibility
  target definition and units
  test periods and actual version
  forecast horizon and origin conditions
  data maturity and missingness policy
  MASE scale (train window, season length) per series
  aggregation weights and metric version

DIFFERENT:
  model architecture/hyperparameters
  training approach, nhưng không nhìn test future
  forecast distribution (nếu metric định nghĩa được)

REPORT:
  sample sizes, baseline on test, effect of tail errors,
  uncertainty and decision costs
```

Nếu một model không có forecast ở tuần khó và hệ thống chỉ tính metric trên ba tuần dễ, nó có thể “thắng” bằng cách **bỏ dự báo**. Nên quy định coverage: model thiếu forecast/không trả được forecast có thể bị chấm riêng **availability**, và so điểm trên **cùng giao các targets** hoặc áp missing forecast penalty có policy rõ. Không che số target bị loại.

## 20. Checklist trước khi công bố MAE, RMSE hoặc MASE

- [ ] Đã xác định **câu hỏi kinh doanh**: bình quân chính xác, tail safety, scale across series, cost asymmetry hay probabilistic forecast.
- [ ] Khóa **target, units, granularity, timezone, horizon và forecast origin**.
- [ ] Có actual finalized với quality flags, data watermark và evaluation as-of.
- [ ] Phân biệt **zero thực sự** với **missing actual/forecast**, không ép missing thành 0.
- [ ] Chọn đúng một forecast đã phát hành cho mỗi `series×target×origin×horizon×model version`.
- [ ] Kiểm dự báo không được sửa lại sau khi thấy outcome; feature `available_at≤origin`.
- [ ] So các mô hình trên **cùng eligible test targets** hoặc báo rõ các targets khác nhau.
- [ ] Chọn quy ước **error=actual−forecast** và giữ dấu nhất quán khi báo bias.
- [ ] MAE dùng mean absolute errors, **không** nhầm với absolute mean error.
- [ ] RMSE dùng `sqrt(mean(e²))`, **không** nhầm với `mean(sqrt(e²))` (đó là MAE).
- [ ] Kiểm **RMSE≥MAE** trên cùng mẫu/trọng số; cả hai có cùng đơn vị với target.
- [ ] Chọn **season_length m** từ logic chu kỳ và đủ train history, không tune m theo điểm test.
- [ ] Tính denominator MASE **chỉ từ train**, không leakage từ actual test.
- [ ] Kiểm `T>m` và `q_train,m>0`; nếu không, báo **MASE=N/A** có reason.
- [ ] Giải thích `MASE<1/>1` theo **training naive scale**, không tự coi đó là thắng/thua naive test.
- [ ] Chấm **naive/seasonal naive trên test** khi muốn so trực tiếp benchmark thực tế.
- [ ] Không dùng **MAPE** cho zero actual mà không có định nghĩa thay thế được duyệt.
- [ ] Khi dùng **WAPE/wMAPE/sMAPE**, ghi đúng **công thức** và chính sách zero.
- [ ] Với nhiều chuỗi, ghi **macro, micro hay business-weighted**; không dùng một q MASE cho tất cả chuỗi.
- [ ] Với nhiều horizon, báo **per-horizon n, MAE/RMSE/MASE và bias**, không gộp thiếu giải thích.
- [ ] Không loại outlier sau khi xem loss trừ khi có bằng chứng dữ liệu lỗi và policy trước đánh giá.
- [ ] Xem **max absolute error, tail threshold, mean signed error** nếu hậu quả business phụ thuộc lỗi lớn hoặc sai lệch có dấu.
- [ ] Nếu chi phí cao/thấp bất đối xứng, cân nhắc **business loss/quantile**, không chỉ MAE.
- [ ] Nếu output là distribution/interval, dùng **proper scoring/calibration/coverage/width** phù hợp.
- [ ] Dùng **rolling-origin backtest**, preprocessing/tuning chỉ trên train/validation và final holdout chưa nhìn thấy.
- [ ] Kiểm sự khác biệt metric có ổn định qua nhiều kỳ, seasonality và structural breaks không.
- [ ] Có mô tả uncertainty/số mẫu; bốn tuần chỉ là demo, không đủ khẳng định ranking dài hạn.
- [ ] Đối soát với baseline, chi phí quyết định, các rủi ro SLA/tồn kho và các giả định thực tế.
- [ ] Lưu code, snapshot, forecast origin log, actual version, train window, MASE scale, metric version và audit log để tái lập.
- [ ] Không diễn giải model có sai số thấp thành **nguyên nhân làm demand thay đổi**; forecast performance không phải causal lift.

**Ghi nhớ:** MAE đo **sai số tuyệt đối trung bình** theo đơn vị target; RMSE đo **căn trung bình sai số bình phương**, phạt lỗi lớn mạnh hơn; MASE đưa MAE về một **thang naive tính từ train** và chỉ có nghĩa khi denominator hợp lệ. Trong ví dụ bốn tuần, **B thắng theo MAE (1,75 so với 2) và MASE (1,1136 so với 1,2727)**, nhưng **A thắng theo RMSE (2 so với 3,5)** vì B có một tuần sai tới 7 yêu cầu. Một đánh giá dự báo tốt phải **chọn metric theo tổn thất kinh doanh, khóa cùng tập test và forecast origin, phân biệt zero với missing, tính baseline trên đúng giai đoạn và tái lập được bằng mã**. DATA_ANALYTICS dùng các nguyên tắc này để chuyển từ “một số điểm forecast accuracy” thành **một lựa chọn mô hình có điều kiện và có thể bảo vệ bằng bằng chứng**, không dùng metric phổ biến một cách máy móc.



