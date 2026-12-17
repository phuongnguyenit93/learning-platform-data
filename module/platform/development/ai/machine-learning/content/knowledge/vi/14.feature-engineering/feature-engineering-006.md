# Thiết kế lag, rolling window và thống kê quá khứ không dùng dữ liệu tương lai

## Mục tiêu học tập

Trong chương **Xây dựng đặc trưng** của module **AI_MACHINE_LEARNING**, nhiều bài toán dự báo phụ thuộc vào lịch sử: doanh số những ngày trước, số lỗi gần đây, tần suất giao dịch, mức tải thiết bị hoặc thời gian kể từ sự kiện gần nhất. Các đặc trưng **lag**, **rolling window** và thống kê quá khứ giúp mô hình biểu diễn những tín hiệu đó.

Khó khăn quan trọng là bảo đảm mỗi đặc trưng chỉ sử dụng thông tin **đã có tại thời điểm dự đoán**. Một phép tính trung bình trượt có thể đúng cú pháp nhưng vẫn rò rỉ tương lai nếu cửa sổ chứa quan sát hiện tại chưa sẵn có, các hàng chưa được sắp đúng thứ tự hoặc dữ liệu được tổng hợp bằng cả giai đoạn.

Sau bài học, bạn có thể:

1. Xác định **prediction time**, thời điểm sự kiện và thời điểm dữ liệu thực sự sẵn có; viết điều kiện point-in-time cho từng đặc trưng.
2. Tạo lag theo số quan sát hoặc theo khoảng thời gian, hiểu rõ hai cách này không tương đương.
3. Tạo rolling mean, sum, min, max, standard deviation, count và expanding statistics chỉ từ lịch sử.
4. Tính đặc trưng riêng theo từng thực thể/chuỗi, tránh trộn lịch sử giữa khách hàng, thiết bị hoặc sản phẩm.
5. Xử lý timestamp trùng, dữ liệu không đều, khoảng trống, giá trị thiếu và sự kiện đến muộn.
6. Phân biệt **rolling-origin evaluation** với dự báo nhiều bước tại một forecast origin; chọn cách tạo lịch sử phù hợp với kịch bản triển khai.
7. Kiểm tra leakage, chia dữ liệu theo thời gian và kiểm thử đặc trưng bằng ví dụ đối chiếu có thể tính tay.

**Nguyên tắc xuyên suốt:** Với một dự đoán tại thời điểm $t$, đặc trưng chỉ được dùng những dữ liệu mà hệ thống thực sự biết tại thời điểm $t$. «Sự kiện xảy ra trước» chưa đủ; sự kiện còn phải **được ghi nhận và sẵn có** trước thời điểm ra quyết định.

## 1. Đặc trưng thời gian và bài toán point-in-time

### 1.1. Ví dụ dự báo nhu cầu

Giả sử một cửa hàng ghi nhận số sản phẩm bán được theo ngày. Tại đầu ngày $t$, hệ thống cần dự báo nhu cầu ngày đó. Ta có thể dùng nhu cầu ngày liền trước, trung bình nhu cầu trong 7 ngày đã kết thúc, tổng số đơn trong 28 ngày trước, độ biến động gần đây và số ngày kể từ lần bán gần nhất.

Nếu mục tiêu là dự báo nhu cầu **trong ngày $t$ trước khi ngày đó kết thúc**, số bán thực tế của ngày $t$ chưa biết và không được đưa vào đặc trưng.

| Ngày | Nhu cầu thực tế | Có sẵn khi dự báo đầu ngày? |
| --- | ---: | --- |
| 01/05 | 10 | Có |
| 02/05 | 12 | Có |
| 03/05 | 8 | Có |
| 04/05 | 15 | Có |
| 05/05 | 11 | Không, nếu dự báo được tạo đầu ngày 05/05 |

Khi dự báo đầu ngày 05/05, lag 1 ngày bằng 15 và trung bình 3 ngày đã hoàn tất gần nhất là $(12+8+15)/3 \approx 11{,}67$. Không được đưa số 11 của ngày 05/05 vào trung bình lịch sử.

Nếu dùng `rolling(3).mean()` trực tiếp trên cột nhu cầu rồi gắn kết quả cho cùng hàng, cửa sổ thường chứa cả giá trị hiện tại. Khi đó phải **dịch lịch sử trước** hoặc dùng ranh giới thời gian loại trừ thời điểm hiện tại.

### 1.2. Bốn thời điểm cần phân biệt

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| $t_{event}$ | Thời điểm sự kiện thực sự xảy ra | Đơn hàng được đặt lúc 09:00. |
| $t_{available}$ | Thời điểm dữ liệu về sự kiện có thể được hệ thống sử dụng | Sự kiện đồng bộ vào kho dữ liệu lúc 09:07. |
| $t_{prediction}$ | Thời điểm hệ thống tạo dự đoán | Mô hình chấm điểm lúc 09:05. |
| $t_{label}$ | Thời điểm kết quả/nhãn được xác định | Đơn hàng được giao thành công ngày hôm sau. |

Một sự kiện có $t_{event}=09{:}00$ nhưng $t_{available}=09{:}07$ **không thể** dùng cho dự đoán tại 09:05. Nếu chỉ lọc theo timestamp sự kiện, pipeline có thể vô tình sử dụng dữ liệu đến muộn.

Điều kiện point-in-time cơ bản là:

\[
t_{available}(x)\le t_{prediction}.
\]

Nếu các sự kiện có cùng timestamp và thứ tự xử lý quan trọng, cần thêm sequence/offset hoặc quy tắc thứ tự rõ ràng. Không nên tự coi hai sự kiện cùng giây là sự kiện nào cũng đã có trước sự kiện còn lại.

### 1.3. Định nghĩa một đặc trưng đúng thời điểm

Với chuỗi quan sát $y_t$, đặc trưng tại $t$ có thể được viết:

\[
x_t=f(\{y_s:s<t,\;y_s\text{ đã sẵn có tại }t\}).
\]

Nếu dùng cả biến ngoại sinh $z_s$, cũng phải áp dụng điều kiện sẵn có tương tự. Ví dụ thời tiết dự báo cho ngày mai có thể được dùng nếu **bản dự báo đó đã được phát hành** tại thời điểm ra quyết định; thời tiết thực tế ngày mai thì không.

Nên ghi cho từng feature nguồn và đơn vị quan sát, timestamp sự kiện, timestamp sẵn có, cutoff/điểm dự đoán, cửa sổ thời gian và quy tắc xử lý giá trị thiếu hoặc sự kiện đến muộn.

## 2. Lag: lấy giá trị ở những thời điểm trước

### 2.1. Lag theo số quan sát

Lag bậc $k$ lấy giá trị ở **quan sát thứ $k$ trước đó** trong cùng chuỗi:

\[
\operatorname{lag}_k(y)_t=y_{t-k}.
\]

Lag 1 là quan sát ngay trước; lag 7 là hàng thứ 7 trước trong chuỗi đã sắp thứ tự; lag 28 là quan sát thứ 28 trước.

**Lag theo hàng không đồng nghĩa lag theo ngày.** Nếu chuỗi chỉ có các ngày có giao dịch, lag 7 là bản ghi thứ 7 trước, không chắc là đúng 7 ngày lịch trước. Nếu dữ liệu có khoảng trống hoặc tần suất không đều, phải chọn rõ ý nghĩa.

### 2.2. Lag theo khoảng thời gian

Lag theo thời gian tìm giá trị tại một mốc trước đó:

\[
x_t^{(7d)}=y(t-7\text{ ngày}).
\]

Nếu không có quan sát đúng tại $t-7d$, cần quy tắc: ghép chính xác timestamp và để thiếu nếu không có; lấy quan sát gần nhất trước hoặc tại mốc với giới hạn độ cũ; tổng hợp theo ngày/tuần trước rồi lấy giá trị kỳ trước; hoặc nội suy nếu có cơ sở nghiệp vụ và chỉ dùng các điểm đã sẵn có tại thời điểm dự đoán.

Không dùng một quan sát ở **sau mốc cần lấy** chỉ vì nó gần hơn, trừ khi định nghĩa feature cho phép và vẫn nằm trước cutoff dự đoán.

### 2.3. Ví dụ lag

| Ngày | Giá trị | Lag 1 | Lag 2 |
| --- | ---: | ---: | ---: |
| 01/05 | 10 | Thiếu | Thiếu |
| 02/05 | 12 | 10 | Thiếu |
| 03/05 | 8 | 12 | 10 |
| 04/05 | 15 | 8 | 12 |
| 05/05 | 11 | 15 | 8 |

Lag 1 của ngày 05/05 bằng 15, không phải 11. Các giá trị thiếu ở đầu chuỗi là **thiếu lịch sử**, không phải lỗi parser.

## 3. Rolling window: thống kê trên một cửa sổ quá khứ

### 3.1. Định nghĩa cửa sổ theo số quan sát

Với cửa sổ $W$ quan sát trước thời điểm $t$, trung bình trượt là:

\[
\operatorname{mean}_{W}(t)
=\frac{1}{W}\sum_{i=1}^{W}y_{t-i}.
\]

Tương tự:

\[
\operatorname{sum}_{W}(t)=\sum_{i=1}^{W}y_{t-i},
\]

\[
\operatorname{min}_{W}(t)=\min_{1\le i\le W}y_{t-i},
\qquad
\operatorname{max}_{W}(t)=\max_{1\le i\le W}y_{t-i}.
\]

Độ lệch chuẩn trên cửa sổ có thể mô tả biến động. Khi dùng thống kê mẫu, cần xác định quy ước mẫu số $W-1$ hay tổng thể $W$ và số quan sát tối thiểu.

### 3.2. Ví dụ rolling mean 3 quan sát trước

Với dãy $10,12,8,15,11$, khi dự báo giá trị ở hàng cuối:

\[
\operatorname{mean}_{3}(05/05)
=\frac{12+8+15}{3}
=\frac{35}{3}
\approx11{,}67.
\]

Nếu tính trung bình của 3 hàng kết thúc tại 05/05, kết quả sẽ là:

\[
\frac{8+15+11}{3}\approx11{,}33.
\]

Đó là một thống kê khác: nó đã sử dụng giá trị hiện tại 11. Nếu dự đoán 11 trước khi nó được quan sát, đây là leakage.

### 3.3. Cửa sổ theo thời gian

Với độ dài $\Delta$, có thể định nghĩa cửa sổ quá khứ:

\[
\mathcal W_t=[t-\Delta,t).
\]

Dấu ngoặc vuông bên trái có nghĩa lấy cả mốc $t-\Delta$; dấu ngoặc tròn bên phải loại thời điểm $t$. Khi đó:

\[
\operatorname{mean}_{\Delta}(t)
=\operatorname{mean}\{y_s:t-\Delta\le s<t\}.
\]

Ví dụ rolling 7 ngày là các sự kiện trong khoảng **[thời điểm dự đoán trừ 7 ngày, thời điểm dự đoán)**, với quy tắc biên được công bố. Một hệ thống khác có thể dùng $(t-7d,t]$ nếu dự đoán sau khi đã quan sát sự kiện hiện tại; nhưng không được dùng lẫn hai quy ước mà không đổi cách diễn giải.

### 3.4. Cửa sổ theo số hàng và cửa sổ theo thời gian khác nhau

| Tình huống | Rolling 7 hàng | Rolling 7 ngày |
| --- | --- | --- |
| Dữ liệu mỗi ngày đúng một hàng | Gần tương đương nếu không thiếu ngày | Khoảng thời gian lịch cố định |
| Dữ liệu chỉ ghi ngày có sự kiện | 7 sự kiện gần nhất | Tất cả sự kiện trong 7 ngày |
| Dữ liệu đến không đều | Có thể trải qua vài phút hoặc nhiều tháng | Luôn giới hạn theo thời gian |
| Có ngày không có bản ghi | Không tính ngày không có hàng | Khoảng cửa sổ vẫn bao gồm thời gian đó, nhưng số quan sát ít hơn |

Khi mục tiêu nghiệp vụ là «7 ngày vừa qua», hãy dùng cửa sổ thời gian hoặc tái lập chuỗi tần suất ngày có chủ đích. Không thay bằng 7 hàng chỉ vì code ngắn hơn.

## 4. Chọn thống kê lịch sử phù hợp

| Đặc trưng | Tín hiệu có thể biểu diễn | Cần lưu ý |
| --- | --- | --- |
| Rolling mean | Mức trung bình gần đây | Có thể làm mượt đột biến. |
| Rolling sum | Tổng khối lượng trong cửa sổ | Phụ thuộc độ dài cửa sổ và số cơ hội quan sát. |
| Rolling min/max | Biên thấp/cao gần đây | Nhạy với ngoại lệ và lỗi đo. |
| Rolling std | Độ biến động | Cần đủ quan sát; thống kê mẫu có thể thiếu khi chỉ có 1 điểm. |
| Rolling count | Số quan sát/sự kiện | Phân biệt không có sự kiện với thiếu dữ liệu. |
| Rolling median | Mức điển hình ít nhạy ngoại lệ hơn mean | Có thể che giấu thay đổi hiếm nhưng quan trọng. |
| Rolling quantile | Phân vị như p90 | Cần đủ mẫu; phải thống nhất cách nội suy. |
| Expanding mean | Trung bình toàn bộ lịch sử trước đó | Cửa sổ tăng dần, có thể phản ứng chậm với drift. |
| EWM | Trung bình có trọng số giảm dần theo tuổi dữ liệu | Cần chọn span/halflife và hiểu ý nghĩa. |
| Time since last event | Độ mới của hoạt động | Phải định nghĩa event hợp lệ và cutoff. |

### 4.1. Rolling count và phân biệt số 0 với thiếu

Giả sử không có đơn hàng trong 7 ngày:

- Nếu nguồn ghi nhận đầy đủ mọi ngày và số bán bằng 0, rolling sum có thể là 0.
- Nếu hệ thống không gửi dữ liệu trong 7 ngày, rolling sum có thể không xác định.
- Nếu nguồn chỉ tạo hàng khi có đơn, không thấy hàng có thể có nghĩa là không có sự kiện, nhưng chỉ khi hợp đồng dữ liệu bảo đảm điều đó.

Do vậy, một feature hữu ích có thể là **cặp** `rolling_sum` và `rolling_count` hoặc `data_coverage`. Không tự điền 0 cho mọi cửa sổ không có bản ghi.

### 4.2. Expanding statistics

Expanding mean sử dụng toàn bộ lịch sử đã có trước thời điểm dự đoán:

\[
\operatorname{expmean}(t)
=\frac{1}{n_t}\sum_{s<t}y_s,
\]

với $n_t$ là số quan sát hợp lệ trong quá khứ. Trong pandas, cần dịch chuỗi trước khi tính expanding nếu mỗi hàng là dự đoán trước khi biết giá trị của chính hàng đó.

### 4.3. Exponentially weighted moving average

EWM giảm trọng số theo tuổi của quan sát. Một dạng cập nhật:

\[
m_t=\alpha y_{t-1}+(1-\alpha)m_{t-1},
\qquad 0<\alpha\le1.
\]

Vì cập nhật dùng $y_{t-1}$, giá trị EWM tại $t$ chỉ dùng lịch sử. Chọn $\alpha$ lớn phản ứng nhanh hơn với dữ liệu mới nhưng nhạy nhiễu hơn. Khi triển khai cần cố định `span`, `halflife`, `adjust` và quy tắc khởi tạo để có thể tái lập.

## 5. Tính đặc trưng riêng theo từng chuỗi hoặc thực thể

### 5.1. Vì sao phải group trước khi tạo lag?

Giả sử có doanh số của cửa hàng A và B. Nếu chỉ sort theo thời gian rồi gọi `shift(1)`, lag của hàng đầu tiên thuộc cửa hàng B có thể lấy doanh số cuối cùng của cửa hàng A. Đây là **nhiễm chéo giữa thực thể**.

Mọi lag và rolling cần được tính trong nhóm đúng, ví dụ theo `store_id` cho doanh số cửa hàng, `device_id` cho cảm biến, `customer_id` cho hành vi khách hàng và `product_id` cho nhu cầu sản phẩm.

Nếu một thực thể có nhiều loại chỉ số, cần group theo cả `entity_id` và `metric_type` hoặc tạo chuỗi riêng.

### 5.2. Sắp thứ tự trước khi dịch

`shift(1)` dịch theo thứ tự hàng hiện tại, không tự biết hàng nào xảy ra trước. Vì vậy cần:

1. Xác định khóa thực thể.
2. Sắp theo timestamp sự kiện.
3. Nếu timestamp trùng, sắp theo sequence/ID sự kiện có ý nghĩa.
4. Sau đó mới `groupby(...).shift(...)` hoặc rolling.

Không dùng ID ngẫu nhiên làm thứ tự nếu nó không phản ánh thứ tự nghiệp vụ. Nếu hai sự kiện cùng thời điểm và không có thứ tự đáng tin, không được giả vờ rằng có thể biết sự kiện nào đến trước.

### 5.3. Ví dụ hai chuỗi độc lập

| Thực thể | Ngày | Giá trị | Lag 1 đúng |
| --- | --- | ---: | ---: |
| A | 01/05 | 10 | Thiếu |
| A | 02/05 | 12 | 10 |
| B | 01/05 | 100 | Thiếu |
| B | 02/05 | 110 | 100 |

Nếu quên group, lag của A/B có thể lấy nhầm từ thực thể khác tùy thứ tự sắp xếp. Grouping là một phần của **định nghĩa feature**, không phải tối ưu code tùy chọn.

## 6. Dữ liệu không đều, timestamp trùng và sự kiện đến muộn

### 6.1. Dữ liệu không đều

Một chuỗi cảm biến có thể ghi mỗi vài giây, nhưng đôi khi mất kết nối. Một khách hàng có thể giao dịch nhiều lần trong một ngày rồi không xuất hiện vài tháng. Trong các trường hợp này:

- Lag theo hàng diễn tả «sự kiện gần nhất», không phải «khoảng thời gian cố định».
- Rolling theo thời gian diễn tả hoạt động trong một khoảng lịch, nhưng số quan sát trong cửa sổ thay đổi.
- Nếu cần đặc trưng ở tần suất đều, có thể resample theo phút/ngày/tuần, nhưng phải định nghĩa ô không có dữ liệu là 0, NA hay trạng thái không hoạt động.
- Không forward-fill vô hạn; cần giới hạn độ cũ và ý nghĩa của việc giữ giá trị cuối.

### 6.2. Timestamp trùng

Nếu nhiều sự kiện cùng timestamp:

- Một rolling time window với khoảng $[t-\Delta,t)$ thường loại **tất cả** sự kiện tại đúng $t$.
- Nếu nghiệp vụ muốn sự kiện trước trong cùng timestamp được dùng cho sự kiện sau, cần một sequence order đáng tin hoặc một timestamp độ phân giải cao hơn.
- Nếu không có thứ tự, cách an toàn là coi chúng đồng thời đối với cutoff đó và không cho chúng nhìn thấy lẫn nhau.

Không thêm một thứ tự tùy ý chỉ để code chạy.

### 6.3. Sự kiện đến muộn

Ví dụ đơn hàng xảy ra lúc 10:00 nhưng đồng bộ lúc 10:20. Dự đoán lúc 10:10 không được dùng đơn hàng này, dù `event_time` nằm trước prediction time.

Có thể cần lưu hai trục thời gian: **event time** (khi sự kiện xảy ra) và **availability/ingestion time** (khi dữ liệu đến hệ thống có thể dự đoán).

Khi tái dựng feature lịch sử, lọc cả hai điều kiện: sự kiện thuộc cửa sổ nghiệp vụ và bản ghi đã sẵn có trước cutoff. Nếu nguồn không lưu thời điểm đến, cần ghi rõ giới hạn: không thể chứng minh point-in-time correctness hoàn toàn từ event timestamp đơn lẻ.

### 6.4. Forward-fill và interpolation

- `ffill` chỉ giữ giá trị đã biết trước đó; cần giới hạn `limit` hoặc tolerance để tránh giữ giá trị quá cũ.
- `bfill` lấy giá trị tương lai gần nhất; thường gây leakage khi tạo feature tại thời điểm quá khứ.
- Nội suy tuyến tính giữa hai điểm thường dùng cả điểm phía sau; không phù hợp với feature online tại điểm trước điểm sau đó.
- Nội suy một chiều chỉ dùng quá khứ có thể phù hợp trong một số bài toán, nhưng phải định nghĩa và kiểm thử.

Không thể chọn cách điền chỉ dựa trên việc làm cho chuỗi «đẹp» hơn; cần hiểu cơ chế thiếu và ý nghĩa nghiệp vụ.

## 7. Cài đặt lag và rolling với pandas

### 7.1. Chuẩn bị dữ liệu ví dụ

Giả sử mỗi hàng là một quan sát của một thực thể tại một thời điểm; `value` là số đo đã được xác nhận và `timestamp` là thời điểm mà giá trị được xem là sẵn có. Nếu dữ liệu đến muộn, phải thay bằng `available_at` hoặc tái dựng point-in-time trước khi áp dụng ví dụ.

```python
import pandas as pd

df = pd.DataFrame({
    "entity_id": ["A", "A", "A", "A", "A", "B", "B"],
    "timestamp": pd.to_datetime([
        "2025-05-01", "2025-05-02", "2025-05-03",
        "2025-05-04", "2025-05-05",
        "2025-05-01", "2025-05-02",
    ], utc=True),
    "value": [10, 12, 8, 15, 11, 100, 110],
})

df["_row_order"] = range(len(df))
df = df.sort_values(
    ["entity_id", "timestamp", "_row_order"],
    kind="mergesort",
).copy()
```

### 7.2. Lag và rolling theo số quan sát

```python
grouped = df.groupby("entity_id", sort=False)["value"]

# Gia tri cua quan sat truoc trong cung entity.
df["lag_1_event"] = grouped.shift(1)
df["lag_2_events"] = grouped.shift(2)

# Dung shift truoc rolling de loai gia tri cua hang hien tai.
df["mean_prev_3_events"] = grouped.transform(
    lambda s: s.shift(1).rolling(
        window=3,
        min_periods=2,
    ).mean()
)

df["std_prev_3_events"] = grouped.transform(
    lambda s: s.shift(1).rolling(
        window=3,
        min_periods=2,
    ).std()
)

df["count_prev_3_events"] = grouped.transform(
    lambda s: s.shift(1).rolling(
        window=3,
        min_periods=1,
    ).count()
)
```

Ở hàng ngày 05/05 của thực thể A:

- `lag_1_event = 15`.
- `mean_prev_3_events = (12 + 8 + 15)/3 ≈ 11,67`.
- `count_prev_3_events = 3`.

Hàng đầu tiên mỗi thực thể không có lịch sử, nên lag là NA. `min_periods=2` yêu cầu ít nhất hai giá trị hợp lệ để tạo mean/std; thay đổi tham số này sẽ thay đổi cách xử lý đầu chuỗi.

`grouped` được tạo sau khi sắp xếp. Nếu thêm, xóa hoặc sắp xếp lại hàng sau khi tạo đặc trưng, cần bảo đảm kết quả vẫn ghép đúng với bản ghi gốc.

### 7.3. Rolling theo thời gian

Với cửa sổ 7 ngày và quy tắc lấy khoảng $[t-7d,t)$, có thể dùng rolling offset trên `DatetimeIndex`:

```python
parts = []

for entity_id, group in df.groupby("entity_id", sort=False):
    group = group.sort_values(
        ["timestamp", "_row_order"],
        kind="mergesort",
    ).copy()

    values_by_time = group.set_index("timestamp")["value"]

    # closed="left": lay moc ben trai, loai timestamp hien tai.
    rolling_7d = values_by_time.rolling(
        "7D",
        closed="left",
        min_periods=1,
    )

    group["count_prev_7d"] = rolling_7d.count().to_numpy()

    group["mean_prev_7d"] = values_by_time.rolling(
        "7D",
        closed="left",
        min_periods=2,
    ).mean().to_numpy()

    parts.append(group)

features = (
    pd.concat(parts)
      .sort_values("_row_order")
      .drop(columns="_row_order")
)
```

Mã này giả định `timestamp` đã là datetime có timezone nhất quán, `value` đã được kiểm tra kiểu và mỗi hàng đại diện một quan sát hợp lệ. Với timestamp trùng, `closed="left"` loại tất cả sự kiện cùng thời điểm cutoff; đây là lựa chọn an toàn nếu không có thứ tự sự kiện đáng tin. Nếu nghiệp vụ cần thứ tự bên trong cùng timestamp, phải dùng sequence-aware logic thay vì dựa vào rolling offset đơn thuần.

`count_prev_7d = 0` cho biết không có giá trị hợp lệ trong cửa sổ theo cột đang tính; `mean_prev_7d` có thể NA khi chưa đủ số quan sát theo `min_periods`. Trong ứng dụng, nên thêm chỉ báo coverage hoặc phân biệt cửa sổ thực sự không có sự kiện với nguồn dữ liệu bị mất.

### 7.4. Expanding mean chỉ dùng quá khứ

```python
df["expanding_mean_past"] = grouped.transform(
    lambda s: s.shift(1).expanding(min_periods=1).mean()
)
```

Đây là trung bình của toàn bộ lịch sử trước hàng hiện tại trong từng thực thể. Nếu chuỗi có drift, expanding mean có thể phản ứng chậm vì các quan sát cũ vẫn được giữ trong mẫu.

### 7.5. Tạo target không có nghĩa được dùng target tương lai làm feature

Trong bài toán minh họa, ta có thể tạo nhãn một bước tiếp theo:

```python
df["target_next_event"] = (
    df.groupby("entity_id", sort=False)["value"].shift(-1)
)
```

`shift(-1)` có thể phù hợp để **tạo target** từ giá trị quan sát ở tương lai, miễn là nhãn được định nghĩa đúng. Nó không được đưa vào feature. Feature `lag_1_event` dùng `shift(1)` vì chỉ lấy quá khứ; target dùng `shift(-1)` vì cần kết quả tương lai để chấm mô hình sau này. Hai mục đích phải được tách biệt.

## 8. Chọn cửa sổ và tần suất phù hợp

### 8.1. Không chọn window chỉ vì con số quen thuộc

Một số cửa sổ thường gặp: 3 hoặc 7 quan sát gần nhất cho biến động ngắn hạn; 7 ngày cho chu kỳ tuần; 28 hoặc 30 ngày cho mức hoạt động gần tháng; 90 ngày cho xu hướng quý; 365 ngày cho chu kỳ năm nếu có đủ lịch sử.

Đây chỉ là điểm bắt đầu. Cửa sổ phù hợp phụ thuộc tần suất quan sát và chu kỳ nghiệp vụ, độ trễ dữ liệu và thời điểm dự báo, tốc độ thay đổi của quá trình, số quan sát có sẵn, chi phí tạo feature và kết quả validation theo thời gian.

Có thể thử nhiều cửa sổ như 7/14/28 ngày trên **validation** và so với baseline. Không chọn window theo kết quả test cuối nhiều lần rồi báo test như đánh giá độc lập.

### 8.2. Cửa sổ ngắn và dài mang tín hiệu khác nhau

- Cửa sổ ngắn phản ứng nhanh, nhưng nhạy với nhiễu và biến động ngẫu nhiên.
- Cửa sổ dài ổn định hơn, nhưng có thể trễ khi quá trình thay đổi.
- Kết hợp nhiều cửa sổ có thể giúp mô hình so sánh mức gần đây với nền dài hạn.

Ví dụ:

\[
\operatorname{recent\_mean}_7(t)
\quad\text{và}\quad
\operatorname{baseline\_mean}_{28}(t)
\]

có thể dùng để tạo thêm:

\[
\operatorname{trend\_gap}(t)
=\operatorname{recent\_mean}_7(t)
-\operatorname{baseline\_mean}_{28}(t).
\]

Cần kiểm tra cả hai cửa sổ dùng cùng quy ước cutoff và không chứa các khoảng tương lai. Nếu baseline 28 ngày bao gồm luôn 7 ngày gần nhất, hai feature có phần dữ liệu chồng lấp; điều đó không sai, nhưng cần hiểu ý nghĩa và tương quan.

### 8.3. Seasonality và lịch

Lag 7 hàng chỉ biểu diễn tuần trước nếu chuỗi có đúng một quan sát mỗi ngày, không thiếu ngày và được sắp đúng. Với ngày nghỉ, múi giờ và lịch vận hành, có thể cần tạo chuỗi ngày chuẩn với quy tắc cho ngày không hoạt động, dùng lag cùng thứ trong tuần theo lịch, tạo đặc trưng ngày trong tuần/tháng và ngày nghỉ theo lịch phiên bản cụ thể.

Không tự điền ngày nghỉ bằng doanh số 0 nếu cửa hàng đóng cửa và dữ liệu không được ghi; cần phân biệt **không có nhu cầu** với **không có cơ hội phát sinh quan sát**.

## 9. Rò rỉ dữ liệu thời gian thường gặp

### 9.1. Rolling chứa giá trị hiện tại hoặc tương lai

Sai:

```python
# Sai neu du bao truoc khi biet value cua hang hien tai.
df["rolling_mean_bad"] = (
    df.groupby("entity_id")["value"]
      .transform(lambda s: s.rolling(7).mean())
)

# Sai ro rang hon: cua so can giua co the dung quan sat tuong lai.
df["centered_mean_bad"] = (
    df.groupby("entity_id")["value"]
      .transform(lambda s: s.rolling(7, center=True).mean())
)
```

Sửa cho dự báo trước khi biết giá trị hiện tại:

```python
df["rolling_mean_past"] = (
    df.groupby("entity_id")["value"]
      .transform(lambda s: s.shift(1).rolling(7).mean())
)
```

Một số bài toán dự báo **sau khi quan sát hiện tại** có thể dùng giá trị hiện tại. Nhưng phải ghi đúng prediction time; không dùng một feature definition cho hai cutoff khác nhau.

### 9.2. Điền thiếu bằng tương lai

- `bfill` lấy giá trị phía sau trong chuỗi.
- Interpolation hai chiều có thể dùng điểm kế tiếp.
- Rolling centered có thể lấy quan sát sau cutoff.
- Dùng giá trị cuối cùng của một kỳ khi kỳ đó chưa kết thúc tại prediction time.

Các bước này có thể hữu ích cho phân tích mô tả sau khi đã có toàn bộ dữ liệu, nhưng thường không phù hợp để tái dựng feature lịch sử cho dự báo online.

### 9.3. Thống kê tổng hợp toàn bộ dữ liệu

Những phép tính sau có thể rò rỉ nếu áp dụng trước khi chia tập hoặc dùng cả tương lai: trung bình toàn bộ chuỗi cho từng khách hàng; min/max cả năm để chuẩn hóa một dự báo ở đầu năm; số lần mua trong toàn bộ giai đoạn khi dự báo tại giữa giai đoạn; target encoding tính bằng nhãn của cả validation/test; chọn ngưỡng outlier từ toàn bộ giai đoạn rồi áp dụng ngược về quá khứ.

Thống kê phải được tính **as-of** từng cutoff hoặc fit trên train theo đúng giao thức đánh giá. Không phải mọi phép groupby đều gây leakage; vấn đề là phạm vi dữ liệu được dùng có vượt quá thông tin có sẵn hay không.

### 9.4. Dùng timestamp sự kiện nhưng quên timestamp sẵn có

Đây là lỗi dễ bỏ qua nhất với dữ liệu streaming hoặc nhiều hệ thống đồng bộ. Một bản ghi cũ có thể được nhập trễ; khi tái dựng lịch sử chỉ theo `event_time`, pipeline sẽ nghĩ nó đã tồn tại tại thời điểm dự đoán. Cần log `available_at`/ingestion time hoặc nêu rõ giới hạn nếu nguồn không có.

## 10. Chia tập và đánh giá đúng kịch bản dự báo

### 10.1. Chia theo thời gian

Với mục tiêu dự báo tương lai, thường cần chia theo mốc thời gian:

- Train: giai đoạn cũ.
- Validation: giai đoạn kế tiếp để chọn đặc trưng/tham số.
- Test: giai đoạn mới nhất, giữ riêng cho đánh giá cuối.

| Tập | Thời gian dự báo | Vai trò |
| --- | --- | --- |
| Train | Tháng 1–6 | Học tham số mô hình và các biến đổi cần fit. |
| Validation | Tháng 7 | Chọn window, mô hình và siêu tham số. |
| Test | Tháng 8 | Đánh giá cuối, không dùng để điều chỉnh. |

Nếu dự báo tại từng ngày, lag/rolling cho hàng đầu tiên của validation có thể dùng lịch sử từ train **nếu lịch sử đó đã có sẵn tại ngày dự báo**. Đây không phải leakage; đó chính là bối cảnh vận hành. Tuy nhiên, không được dùng các giá trị tương lai nằm trong validation/test để tạo đặc trưng cho một cutoff trước chúng.

### 10.2. Rolling-origin evaluation

Trong **rolling-origin** hoặc walk-forward evaluation:

1. Chọn một thời điểm dự báo.
2. Dùng lịch sử đã biết đến cutoff để tạo feature và dự đoán.
3. Khi thời gian tiến lên và quan sát mới thực sự xuất hiện, cập nhật lịch sử.
4. Tạo dự đoán tiếp theo.

Ở đây, giá trị thực tế của ngày hôm trước có thể trở thành feature cho dự đoán hôm nay, nếu nó đã được ghi nhận. Đây là mô phỏng vận hành **one-step-ahead** hoặc dự báo lặp lại.

### 10.3. Fixed-origin multi-step forecast

Nếu tại thời điểm $t$ cần dự báo đồng thời $t+1,\ldots,t+H$, thì các giá trị thực tế $y_{t+1},\ldots,y_{t+H-1}$ chưa biết tại lúc phát dự báo. Không được tạo lag/rolling cho ngày $t+2$ bằng giá trị thực tế $y_{t+1}$.

Có thể dùng mô hình direct riêng cho từng horizon, dự báo đệ quy và dùng dự báo trước đó làm đầu vào, dự báo cả vector horizon hoặc dùng future covariates chỉ khi chúng đã biết tại forecast origin, ví dụ lịch khuyến mãi đã được công bố.

Đánh giá fixed-origin và rolling-origin trả lời **hai câu hỏi vận hành khác nhau**. Ghi rõ loại nào đang được mô phỏng.

### 10.4. Label horizon và purge/embargo

Nếu nhãn của một mẫu tại $t$ cần quan sát kết quả trong khoảng $[t,t+H]$, một mẫu train gần ranh giới validation có thể chưa biết nhãn hoàn chỉnh trước khi validation bắt đầu. Có thể cần **purge** các mẫu train có cửa sổ nhãn chồng sang giai đoạn validation, hoặc đặt **gap/embargo** phù hợp.

Ví dụ validation bắt đầu tại $T$. Nếu muốn mọi nhãn train đã hoàn tất trước $T$, chỉ giữ các origin train thỏa:

\[
t+H<T.
\]

Điều kiện cụ thể tùy cách định nghĩa nhãn, thời điểm công bố kết quả và mục tiêu đánh giá. Không chỉ chia theo cột ngày rồi mặc định không có leakage.

### 10.5. Panel data và nhóm thực thể

Với nhiều khách hàng/cửa hàng/thiết bị, cần chọn split theo mục tiêu:

- Muốn dự báo tương lai cho **các thực thể đã biết**: giữ thực thể ở nhiều giai đoạn nhưng chia theo thời gian.
- Muốn khái quát sang **thực thể mới**: giữ riêng một số entity trong test.
- Muốn kiểm tra cả tương lai và entity mới: kết hợp chia theo thời gian và group holdout.

Không để các bản ghi cùng sự kiện/đơn hàng/khách hàng bị trộn tùy tiện giữa train/test nếu điều đó làm kết quả lạc quan hơn tình huống sử dụng thật.

## 11. Kiểm thử feature để phát hiện leakage

### 11.1. Kiểm thử bằng ví dụ nhỏ tính tay

Với chuỗi A: $10,12,8,15,11$ theo thứ tự ngày:

- Hàng 1: lag1 thiếu.
- Hàng 2: lag1 = 10.
- Hàng 3: lag1 = 12.
- Hàng 4: lag1 = 8.
- Hàng 5: lag1 = 15, mean của 3 quan sát trước ≈ 11,67.

Nếu code trả lag1 của hàng 5 là 11, hoặc mean 3 quan sát trước là 11,33, hãy kiểm tra xem giá trị hiện tại có lọt vào cửa sổ hay không.

### 11.2. Kiểm thử tính bất biến khi thay đổi tương lai

Một kiểm thử hữu ích:

1. Chọn cutoff $t$ và tính feature cho dữ liệu đến $t$.
2. Thêm các hàng có timestamp **sau $t$** với giá trị bất kỳ.
3. Tính lại feature cho các hàng đến $t$.
4. Kết quả feature ở những hàng trước/sát cutoff phải **không thay đổi**.

Nếu việc thêm tương lai làm thay đổi feature quá khứ, có thể pipeline đang dùng thống kê toàn cục, centered rolling, bfill, nội suy hai chiều hoặc một bước khác nhìn trước.

### 11.3. Kiểm thử point-in-time với late-arriving data

Tạo một sự kiện có `event_time < prediction_time` nhưng `available_at > prediction_time`. Xác minh sự kiện **không** xuất hiện trong feature tại cutoff đó. Đây là kiểm thử quan trọng khi dữ liệu được đồng bộ bất đồng bộ.

### 11.4. Kiểm tra biên cửa sổ

Với cửa sổ 7 ngày $[t-7d,t)$, kiểm tra sự kiện đúng tại $t-7d$ có được tính không; sự kiện đúng tại $t$ có bị loại không; sự kiện trước $t-7d$ có bị loại không; timestamp trùng $t$ có cùng bị loại không; dữ liệu thiếu trong cửa sổ ảnh hưởng count, mean, sum ra sao.

Tên feature nên mô tả đúng biên, ví dụ `mean_value_prev_7d_excl_t`, hoặc tài liệu schema ghi rõ quy ước. Tránh tên `rolling_7` không nói rõ là 7 hàng hay 7 ngày.

## 12. Ví dụ thực tế: theo dõi lỗi thiết bị

Giả sử mỗi thiết bị gửi bản ghi lỗi khi phát hiện sự cố. Tại mỗi lần chấm điểm, hệ thống muốn ước lượng nguy cơ thiết bị cần bảo trì.

| Feature | Định nghĩa point-in-time | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| `errors_lag_1` | Số lỗi ở bản ghi trước đã sẵn có | Lần gần nhất có bao nhiêu lỗi? |
| `errors_count_24h` | Số sự kiện lỗi trong 24 giờ trước cutoff | Lỗi xuất hiện thường xuyên không? |
| `errors_sum_7d` | Tổng lỗi trong 7 ngày trước | Mức tích lũy gần đây? |
| `vibration_mean_1h` | Trung bình rung động trong giờ trước | Rung động nền có tăng không? |
| `vibration_std_1h` | Độ dao động trong giờ trước | Tín hiệu có bất ổn không? |
| `hours_since_last_error` | Khoảng thời gian từ sự kiện lỗi gần nhất đã sẵn có | Thiết bị đã ổn định bao lâu? |
| `measurements_count_1h` | Số phép đo hợp lệ trong giờ trước | Cửa sổ có đủ dữ liệu không? |

Các điều kiện quan trọng:

- Dữ liệu phải được group theo `device_id`.
- Lỗi xảy ra trước cutoff nhưng đến kho dữ liệu sau cutoff không được tính.
- Thiết bị ngừng gửi dữ liệu không đồng nghĩa không có lỗi; cần feature về độ phủ dữ liệu hoặc trạng thái kết nối.
- Nếu nhãn là «hỏng trong 24 giờ tới», feature không được dùng sự kiện hỏng hoặc tín hiệu chỉ được ghi sau khi hỏng.
- Khi thiết bị mới chưa có lịch sử, lag/rolling thiếu là tình huống cần xử lý có chủ đích; không tự gán trung bình toàn hệ thống mà không có cờ cold-start.

## 13. Những lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không sort trước `shift` | Lag lấy sai hàng trước | Sort theo entity, timestamp và sequence hợp lệ. |
| Không group theo entity | Lịch sử thực thể này lọt sang thực thể khác | Group đúng khóa chuỗi trước lag/rolling. |
| Dùng rolling không shift khi dự báo trước giá trị hiện tại | Feature chứa target hiện tại | Shift trước rolling hoặc dùng biên thời gian loại trừ cutoff. |
| Dùng `center=True` | Cửa sổ có thể chứa tương lai | Dùng cửa sổ trailing và kiểm tra biên. |
| Dùng `bfill` | Điền giá trị từ tương lai | Giữ thiếu, ffill có giới hạn hoặc xử lý theo nghiệp vụ. |
| Nhầm 7 hàng với 7 ngày | Cửa sổ sai ý nghĩa | Chọn row window hoặc time offset có chủ đích. |
| Bỏ qua `available_at` | Sự kiện đến muộn lọt vào lịch sử giả lập | Tái dựng point-in-time theo thời điểm sẵn có. |
| Dùng mean toàn bộ entity | Thống kê tương lai rò vào quá khứ | Tính expanding/rolling as-of hoặc fit trên train. |
| Random split cho dự báo tương lai | Đánh giá không phản ánh thời gian triển khai | Dùng chronological split/walk-forward phù hợp. |
| Dùng actual validation trong fixed-origin horizon | Giả lập quá lạc quan | Dùng dự báo đệ quy hoặc thiết kế direct multi-horizon. |
| Không purge nhãn chồng lấn | Nhãn train dùng kết quả ở giai đoạn test | Áp dụng gap/purge theo horizon. |
| Điền mọi cửa sổ rỗng bằng 0 | Nhầm không có sự kiện với thiếu nguồn | Thêm count/coverage và quy tắc missing rõ. |
| Dùng test để chọn window | Lạc quan do điều chỉnh theo test | Chọn trên validation; giữ test cuối. |

## 14. Checklist thiết kế lag và rolling an toàn

- [ ] Xác định chính xác **prediction time** và thời điểm giá trị mục tiêu được biết.
- [ ] Có `event_time` và, nếu cần, `available_at`/ingestion time.
- [ ] Xác định đúng khóa thực thể và thứ tự sự kiện; xử lý timestamp trùng có quy tắc.
- [ ] Ghi rõ lag theo **số quan sát** hay **khoảng thời gian**.
- [ ] Ghi rõ rolling window là trailing, độ dài, đơn vị và biên đóng/mở.
- [ ] Dùng `shift(1)` trước rolling theo hàng khi dự báo trước giá trị hiện tại.
- [ ] Rolling theo thời gian loại cutoff hiện tại nếu giá trị tại cutoff chưa sẵn có.
- [ ] Thống kê riêng theo entity, không trộn lịch sử giữa chuỗi.
- [ ] Phân biệt 0, NA, không có sự kiện và không có dữ liệu.
- [ ] Chỉ dùng các bản ghi đã sẵn có tại thời điểm dự đoán.
- [ ] Xử lý late arrival, timezone, cadence không đều và cold-start.
- [ ] Chọn rolling-origin hay fixed-origin đúng với cách hệ thống sẽ dự báo.
- [ ] Chia train/validation/test theo thời gian; purge/embargo nếu label horizon chồng lấn.
- [ ] Kiểm thử bằng ví dụ tính tay, thêm dữ liệu tương lai và kiểm tra feature quá khứ không đổi.
- [ ] Ghi tên, công thức, cutoff, nguồn và phiên bản cho mỗi feature.

## Ghi nhớ

**Lag** lấy giá trị ở những quan sát hoặc mốc thời gian trước. **Rolling window** tóm tắt lịch sử trong một cửa sổ; **expanding** dùng toàn bộ quá khứ và **EWM** giảm trọng số các quan sát cũ. Các phép tính chỉ có ý nghĩa khi đã xác định rõ đơn vị quan sát, thực thể, tần suất và ranh giới cửa sổ.

Để tránh leakage, phải sắp thứ tự và group đúng, loại giá trị chưa sẵn có tại cutoff, dùng cửa sổ trailing, xử lý sự kiện đến muộn và đánh giá theo đúng kịch bản dự báo. Một feature chỉ hợp lệ khi nó có thể được tái tạo **tại đúng thời điểm mô hình cần đưa ra quyết định**. Khi đó, lag và rolling mới giúp mô hình học tín hiệu quá khứ và đánh giá khả năng khái quát hóa một cách đáng tin cậy.

