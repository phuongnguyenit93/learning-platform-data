# Thực hiện phép tính theo phần tử trên mảng NumPy và kiểm tra đơn vị đo

## Mục tiêu học tập

Trong chương **Python cho phân tích cơ bản** của module **DATA_ANALYTICS**, mảng NumPy giúp thực hiện các phép biến đổi dữ liệu nhanh, nhất quán và có thể chạy lại. Tuy nhiên, một công thức có cú pháp đúng vẫn có thể cho kết quả sai khi hai mảng **không cùng thứ tự đối tượng**, có **kích thước được tự mở rộng**, hoặc chứa các đại lượng **khác đơn vị đo**.

Sau bài này, người học có thể:

1. Tạo mảng NumPy một chiều; tính cộng, trừ, nhân, chia, so sánh và hàm theo **từng phần tử**.
2. Phân biệt phép toán theo phần tử với **phép nhân ma trận**, **phép tổng hợp** và **broadcasting**.
3. Xác định đơn vị đo của kết quả: VND, km, phút, km/giờ, VND/km, tỷ lệ không thứ nguyên.
4. Kiểm tra ranh giới dữ liệu: độ dài, thứ tự định danh, chia cho 0, giá trị thiếu, kiểu dữ liệu và sai số số thực.
5. Đối chiếu kết quả theo phần tử với KPI tổng hợp, từ đó xây dữ liệu đáng tin cậy cho khám phá, kiểm định giả thuyết, phân khúc và dự báo.

## 1. Bài toán kinh doanh và bộ dữ liệu xuyên suốt

Giả sử nhóm vận hành nền tảng cho thuê cần phân tích ba booking hoàn tất. Với mỗi booking, ta có phí dịch vụ thu được, chi phí phục vụ, khoảng cách giao nhận và thời gian thực hiện. Mục tiêu là tính **lợi nhuận đóng góp**, **biên lợi nhuận**, **tốc độ thực hiện** và **doanh thu trên một km** để tìm những booking cần xem lại.

Đây là **dữ liệu giả lập dành riêng cho bài học**, không phải dữ liệu tài chính hay định nghĩa doanh thu áp dụng cho một doanh nghiệp cụ thể.

| booking_id | distance_km | duration_min | fee_vnd | cost_vnd |
| --- | ---: | ---: | ---: | ---: |
| BK001 | 1,5 | 15 | 30.000 | 20.000 |
| BK002 | 2,0 | 20 | 45.000 | 30.000 |
| BK003 | 0,5 | 10 | 18.000 | 15.000 |

Hợp đồng dữ liệu của ví dụ:

- **Một dòng = một booking**, thứ tự cột đã đồng bộ theo booking_id.
- **distance_km**: khoảng cách tính bằng **kilômét (km)**, không âm.
- **duration_min**: thời gian tính bằng **phút (min)**, lớn hơn 0 trong bộ dữ liệu cơ sở.
- **fee_vnd** và **cost_vnd**: số tiền tính bằng **đồng Việt Nam (VND)**, không âm. Trong bài, fee là giá trị doanh thu giả lập; khi làm thật cần xác nhận phí, hoàn tiền và thời điểm ghi nhận.
- Không có giá trị thiếu trong bộ ba booking cơ sở; các trường hợp thiếu hoặc chia cho 0 sẽ được xét riêng.

Một dòng ở cấp booking không đồng nghĩa với một người dùng: một khách có thể tạo nhiều booking. Khi cần kiểm định hay phân khúc **theo người dùng**, phải xác định lại đơn vị phân tích.

### 1.1. Tạo các mảng NumPy

~~~python
import numpy as np

booking_ids = np.array(["BK001", "BK002", "BK003"])

distance_km = np.array([1.5, 2.0, 0.5], dtype=np.float64)
duration_min = np.array([15.0, 20.0, 10.0], dtype=np.float64)

fee_vnd = np.array([30_000, 45_000, 18_000], dtype=np.int64)
cost_vnd = np.array([20_000, 30_000, 15_000], dtype=np.int64)

print(booking_ids.shape)  # (3,)
print(distance_km.dtype)  # float64
print(fee_vnd.dtype)      # int64
~~~

Các mảng đều có **shape = (3,)**: mỗi mảng một chiều, gồm ba phần tử. Vì cùng thứ tự booking, phần tử chỉ số 0 trong các mảng đều mô tả **BK001**.

**NumPy không biết phần tử 30_000 có đơn vị VND hay 30.000 km.** Tên biến và hợp đồng dữ liệu ở trên là cách người lập trình duy trì ý nghĩa phép đo. NumPy cũng không tự đối chiếu booking_id giữa hai mảng.

### 1.2. Kiểm tra tiền đề trước khi tính

~~~python
arrays = {
    "distance_km": distance_km,
    "duration_min": duration_min,
    "fee_vnd": fee_vnd,
    "cost_vnd": cost_vnd,
}

if len(set(booking_ids.tolist())) != len(booking_ids):
    raise ValueError("booking_id trùng trong bảng dự kiến mỗi booking một dòng")

for name, values in arrays.items():
    if values.shape != booking_ids.shape:
        raise ValueError(
            f"{name}: shape {values.shape}, mong đợi {booking_ids.shape}"
        )

if not np.isfinite(distance_km).all():
    raise ValueError("Khoảng cách có giá trị thiếu hoặc không hữu hạn")
if not np.isfinite(duration_min).all():
    raise ValueError("Thời gian có giá trị thiếu hoặc không hữu hạn")
if np.any(distance_km < 0) or np.any(duration_min <= 0):
    raise ValueError("Khoảng cách âm hoặc thời gian không dương")
if np.any(fee_vnd < 0) or np.any(cost_vnd < 0):
    raise ValueError("Số tiền âm cần được kiểm tra theo hợp đồng dữ liệu")
~~~

Kiểm tra shape chỉ bảo đảm **số phần tử và số chiều**, chưa bảo đảm **các vị trí thuộc cùng booking**. Trong dữ liệu thực, cần căn chỉnh theo khóa **booking_id** từ DataFrame, bảng SQL hoặc cấu trúc có nhãn **trước khi** biến thành mảng NumPy.

## 2. Phép toán theo phần tử là gì?

**Element-wise operations** nghĩa là phần tử ở vị trí \(i\) của kết quả được tính từ phần tử ở vị trí \(i\) của các mảng đầu vào tương ứng.

Với hai mảng cùng shape:

\[
a=[a_1,a_2,a_3],\qquad b=[b_1,b_2,b_3],
\]

thì:

\[
a-b=[a_1-b_1,\ a_2-b_2,\ a_3-b_3].
\]

Trong NumPy, các toán tử thông dụng **+**, **-**, **\***, **/** và **\*\*** hoạt động theo phần tử khi áp dụng trên những mảng có shape tương thích.

### 2.1. Trừ theo từng booking: lợi nhuận đóng góp

Định nghĩa minh họa:

\[
\mathrm{profit\_vnd}_i=\mathrm{fee\_vnd}_i-\mathrm{cost\_vnd}_i.
\]

~~~python
profit_vnd = fee_vnd - cost_vnd

print(profit_vnd)
# [10000 15000  3000]

np.testing.assert_array_equal(
    profit_vnd,
    np.array([10_000, 15_000, 3_000], dtype=np.int64),
)
~~~

| booking_id | fee_vnd | cost_vnd | profit_vnd |
| --- | ---: | ---: | ---: |
| BK001 | 30.000 | 20.000 | **10.000** |
| BK002 | 45.000 | 30.000 | **15.000** |
| BK003 | 18.000 | 15.000 | **3.000** |

**Kiểm tra đơn vị:** VND − VND = **VND**. Phép trừ hợp lý vì hai toán hạng cùng đơn vị tiền. Nếu một mảng là USD còn mảng kia là VND, công thức chạy được nhưng kết quả **không có nghĩa** nếu chưa quy đổi về cùng tiền tệ và tỷ giá phù hợp.

### 2.2. Nhân hoặc cộng một hằng số

~~~python
fee_plus_1000_vnd = fee_vnd + 1_000

# Mô phỏng tăng phí 5% theo từng booking, chưa xét quy tắc làm tròn tiền.
fee_after_5pct = fee_vnd.astype(np.float64) * 1.05

print(fee_plus_1000_vnd)  # [31000 46000 19000]
print(fee_after_5pct)     # [31500. 47250. 18900.]
~~~

Khi cộng **1_000**, hằng số phải hiểu là **1.000 VND** để phép cộng hợp lý. Khi nhân **1,05**, hằng số là **hệ số không thứ nguyên**, nên kết quả vẫn có đơn vị VND.

**Đừng dùng số thực nhị phân làm nguồn sự thật cho bút toán tài chính cần chính xác tuyệt đối.** Ví dụ trên nhằm minh họa phép toán; trong xử lý tiền cần quy tắc làm tròn nghiệp vụ và thường lưu đơn vị tiền nhỏ nhất dạng số nguyên hoặc dùng Decimal/NUMERIC khi thích hợp.

### 2.3. Chia theo phần tử: biên lợi nhuận

Biên lợi nhuận của từng booking:

\[
m_i=\frac{\mathrm{profit\_vnd}_i}{\mathrm{fee\_vnd}_i},
\qquad \mathrm{fee\_vnd}_i>0.
\]

~~~python
margin = profit_vnd / fee_vnd
margin_pct = margin * 100.0

print(np.round(margin_pct, 2))
# [33.33 33.33 16.67]
~~~

| booking_id | Lợi nhuận (VND) | Phí (VND) | Biên lợi nhuận |
| --- | ---: | ---: | ---: |
| BK001 | 10.000 | 30.000 | **33,33%** |
| BK002 | 15.000 | 45.000 | **33,33%** |
| BK003 | 3.000 | 18.000 | **16,67%** |

**Kiểm tra đơn vị:** VND / VND = **1**, tức đại lượng **không thứ nguyên**; nhân 100 để hiển thị **phần trăm**. Kết quả biên lợi nhuận tính theo từng booking không đồng nghĩa với phần trăm tăng giữa hai thời kỳ hoặc phần trăm số booking có lãi.

**Lưu ý:** Trong Python với mảng NumPy, **/** thực hiện chia số thực theo phần tử kể cả khi đầu vào có dtype số nguyên. Tránh sử dụng **//** nếu mục tiêu là một tỷ lệ vì // là phép chia lấy phần nguyên/làm tròn xuống theo phần tử.

## 3. Kiểm tra đơn vị đo trước khi tính tốc độ

Giả sử cần tính tốc độ di chuyển trung bình của mỗi booking trong đơn vị **km/giờ**. Dữ liệu hiện có **km** và **phút**.

Về mặt thứ nguyên:

\[
\frac{\mathrm{km}}{\mathrm{phút}}
\times
\frac{60\ \mathrm{phút}}{1\ \mathrm{giờ}}
=
\frac{\mathrm{km}}{\mathrm{giờ}}.
\]

Công thức:

\[
v_i=\frac{\mathrm{distance\_km}_i}
{\mathrm{duration\_min}_i/60}
=
\frac{60\cdot\mathrm{distance\_km}_i}
{\mathrm{duration\_min}_i}.
\]

~~~python
duration_hour = duration_min / 60.0
speed_kmh = distance_km / duration_hour

print(speed_kmh)
# [6. 6. 3.]

np.testing.assert_allclose(speed_kmh, [6.0, 6.0, 3.0])
~~~

| booking_id | Quãng đường | Thời gian | Tốc độ |
| --- | ---: | ---: | ---: |
| BK001 | 1,5 km | 15 phút | **6 km/giờ** |
| BK002 | 2,0 km | 20 phút | **6 km/giờ** |
| BK003 | 0,5 km | 10 phút | **3 km/giờ** |

**Lỗi rất phổ biến:**

~~~python
wrong_speed = distance_km / duration_min
print(wrong_speed)
# [0.1  0.1  0.05]
~~~

Dãy **[0,1; 0,1; 0,05]** có đơn vị **km/phút**, không phải km/giờ. Nếu ghi nhãn trục biểu đồ là **km/h** cho dãy này, kết quả sẽ sai **60 lần** dù mọi phần tử tính đúng theo cú pháp.

### 3.1. Kiểm tra các phép chuyển đơn vị cơ bản

| Đầu vào | Phép chuyển | Đầu ra |
| --- | --- | --- |
| 1,5 km | \(1,5\times1.000\) | 1.500 m |
| 15 phút | \(15/60\) | 0,25 giờ |
| 6 km/giờ | \(6/3,6\) | khoảng 1,67 m/giây |
| 30.000 VND | \(30.000/1.000\) | 30 nghìn VND |
| 0,25 tỷ lệ | \(0,25\times100\) | 25% |

Chuyển về cùng đơn vị **trước khi** cộng hoặc trừ. Chia hai đại lượng khác đơn vị tạo ra **đơn vị dẫn xuất** cần ghi đúng, ví dụ VND/km hoặc booking/người dùng.

### 3.2. Doanh thu trên mỗi kilômét

Đặt:

\[
q_i=\frac{\mathrm{fee\_vnd}_i}{\mathrm{distance\_km}_i}.
\]

~~~python
fee_per_km = fee_vnd / distance_km

print(fee_per_km)
# [20000. 22500. 36000.]
~~~

| booking_id | fee_vnd | distance_km | fee_per_km |
| --- | ---: | ---: | ---: |
| BK001 | 30.000 | 1,5 | **20.000 VND/km** |
| BK002 | 45.000 | 2,0 | **22.500 VND/km** |
| BK003 | 18.000 | 0,5 | **36.000 VND/km** |

**Kiểm tra đơn vị:** VND / km = VND/km. Đây là **mức phí bình quân theo quãng đường của từng booking**, không nhất thiết là bảng giá theo km hay phí tăng thêm cho mỗi km trong chính sách định giá.

Nếu quãng đường bằng 0, phép chia không xác định. Cần xem đó là lỗi dữ liệu, một chuyến không di chuyển thực sự hay một mô hình giá khác trước khi quyết định cách xử lý.

## 4. Phép toán theo phần tử khác với tổng hợp toàn mảng

Các phép toán ở trên tạo **một kết quả cho mỗi booking**. Ngược lại, **np.sum**, **np.mean**, **np.min**, **np.max** thường tạo số tổng hợp trên toàn mảng hoặc theo một trục khi chỉ định axis.

~~~python
total_fee_vnd = fee_vnd.sum()
total_cost_vnd = cost_vnd.sum()
total_profit_vnd = profit_vnd.sum()

print(total_fee_vnd)     # 93000
print(total_cost_vnd)    # 65000
print(total_profit_vnd)  # 28000
~~~

Ba số có đơn vị VND. Với lợi nhuận:

\[
30.000+45.000+18.000=93.000\ \mathrm{VND},
\]
\[
20.000+30.000+15.000=65.000\ \mathrm{VND},
\]
\[
93.000-65.000=28.000\ \mathrm{VND}.
\]

### 4.1. Trung bình biên lợi nhuận từng booking khác biên lợi nhuận toàn tập

Nếu lấy trung bình không trọng số:

~~~python
unweighted_mean_margin = margin.mean()
print(round(100 * unweighted_mean_margin, 2))
# 27.78
~~~

Nhưng **biên lợi nhuận gộp của toàn tập** là:

~~~python
aggregate_margin = total_profit_vnd / total_fee_vnd
print(round(100 * aggregate_margin, 2))
# 30.11
~~~

Hai phép đo trả lời hai câu hỏi:

- **27,78%**: trung bình **mỗi booking được trọng số bằng nhau** về biên lợi nhuận.
- **30,11%**: lợi nhuận tổng **28.000 VND** chia phí tổng **93.000 VND**, nên booking có fee lớn đóng góp trọng số lớn hơn.

Công thức tổng quát:

\[
\frac{\sum_i \mathrm{profit}_i}{\sum_i \mathrm{fee}_i}
=
\frac{\sum_i \mathrm{fee}_i\,m_i}{\sum_i\mathrm{fee}_i}
\]

khi các mẫu số hợp lệ. Không lấy **np.mean(margin)** rồi gọi là biên lợi nhuận gộp nếu mục tiêu là đánh giá phần lợi nhuận trên tổng phí.

### 4.2. Trung bình tốc độ khác tốc độ gộp

~~~python
mean_of_booking_speeds = speed_kmh.mean()
overall_speed_kmh = distance_km.sum() / (duration_min.sum() / 60.0)

print(mean_of_booking_speeds)  # 5.0 km/h
print(round(overall_speed_kmh, 3))  # 5.333 km/h
~~~

**5 km/giờ** là trung bình của ba tốc độ booking. **5,333 km/giờ** là tổng **4 km** chia tổng **45 phút** của ba booking, có nghĩa khi muốn tỷ lệ khoảng cách/tổng thời gian; ở đây giả định các thời gian có thể cộng cho mục tiêu tính tổng thời gian, không có những khoảng thời gian trùng cần xử lý khác.

Cần nêu rõ “trung bình tốc độ theo booking” hay “tốc độ trên tổng thời gian”, thay vì dùng một tên **average speed** mơ hồ.

## 5. Broadcasting: thuận tiện nhưng dễ tạo sai kết quả âm thầm

**Broadcasting** là quy tắc NumPy cho phép phép toán theo phần tử giữa các mảng có shape khác nhau nhưng **tương thích**. So sánh các chiều từ phải sang trái: hai chiều tương thích nếu **bằng nhau** hoặc **một chiều bằng 1**. NumPy có thể tự mở rộng chiều có độ dài 1.

### 5.1. Trường hợp đúng: một hằng số cho mọi booking

~~~python
extra_cost_vnd = 1_000  # scalar, đơn vị VND
new_cost_vnd = cost_vnd + extra_cost_vnd

print(new_cost_vnd)
# [21000 31000 16000]
~~~

NumPy áp dụng số 1.000 cho mọi phần tử, giữ shape **(3,)**. Người phân tích phải xác nhận 1.000 VND được tính **trên mỗi booking**, không phải 1.000 VND cho **toàn bộ ba booking**.

### 5.2. Trường hợp đúng: nhiều kịch bản cho cùng mảng booking

~~~python
scenario_factors = np.array([1.0, 1.05]).reshape(2, 1)
baseline_fees = fee_vnd.astype(np.float64).reshape(1, 3)

scenario_fees = scenario_factors * baseline_fees

print(scenario_fees.shape)  # (2, 3)
print(scenario_fees)
# [[30000. 45000. 18000.]
#  [31500. 47250. 18900.]]
~~~

Mảng kết quả gồm **hai hàng kịch bản** và **ba cột booking**; đây là broadcasting có chủ đích. Nếu thêm trục một cách vô tình, ý nghĩa sẽ khác.

### 5.3. Bẫy nguy hiểm: biến (3,) thành (3, 1)

~~~python
fee_column = fee_vnd.reshape(3, 1)  # (3, 1)
cost_row = cost_vnd                 # (3,)

wrong_profit = fee_column - cost_row
print(wrong_profit.shape)           # (3, 3)
~~~

NumPy không báo lỗi; nó tạo **ma trận 3 × 3** bằng cách trừ **mỗi phí** cho **mọi chi phí**, thay vì trừ phí và chi phí của cùng booking. Nếu sau đó người phân tích tính tổng ma trận này thì KPI sẽ sai.

Khi mong đợi kết quả **một giá trị trên mỗi booking**, hãy kiểm tra:

~~~python
assert fee_vnd.shape == cost_vnd.shape == booking_ids.shape

correct_profit = fee_vnd - cost_vnd
assert correct_profit.shape == (3,)
~~~

**Shape bằng nhau vẫn chưa đủ** khi thứ tự booking giữa hai nguồn khác nhau. Ví dụ mảng phí được sắp theo booking_id tăng dần, mảng chi phí sắp theo thời gian giảm dần vẫn có shape (3,) nhưng cho sai lệch theo vị trí. Với dữ liệu đến từ nhiều bảng, **JOIN/MERGE theo khóa trước khi to_numpy()**.

### 5.4. Phân biệt nhân theo phần tử với nhân ma trận

~~~python
a = np.array([1, 2, 3])
b = np.array([4, 5, 6])

print(a * b)   # [ 4 10 18]  — nhân theo phần tử
print(a @ b)   # 32         — tích vô hướng của hai vector
print(np.sum(a * b))  # 32   — tổng của tích từng cặp
~~~

Dấu **\*** không phải phép nhân ma trận; dấu **@** dùng cho phép nhân ma trận/tích vô hướng theo quy tắc NumPy. Với KPI theo booking, phép **\*** thường mang nghĩa nhân từng phần tử; với mô hình tuyến tính, dấu **@** có thể dùng để nhân ma trận đặc trưng với vector trọng số.

## 6. Mảng Boolean: chỉ giữ các phần tử đủ điều kiện

NumPy tạo mảng Boolean bằng phép so sánh theo phần tử:

~~~python
high_fee_mask = fee_vnd >= 30_000
print(high_fee_mask)
# [ True  True False]

print(booking_ids[high_fee_mask])
# ['BK001' 'BK002']

print(fee_vnd[high_fee_mask])
# [30000 45000]
~~~

Cần phân biệt hai mục tiêu:

1. **Gán cờ cho từng booking**: giữ mảng Boolean cùng shape để làm đặc trưng phân tích.
2. **Lọc tập booking**: dùng mask để chọn phần tử; khi đó số phần tử của kết quả có thể thay đổi.

### 6.1. Kết hợp điều kiện theo phần tử

~~~python
mask = (fee_vnd >= 30_000) & (duration_min <= 20)

selected_ids = booking_ids[mask]
selected_profit = profit_vnd[mask]

print(selected_ids)     # ['BK001' 'BK002']
print(selected_profit)  # [10000 15000]
~~~

Trong NumPy, dùng **&** cho AND theo phần tử và **|** cho OR theo phần tử; đặt **ngoặc đơn** quanh từng điều kiện. Dùng từ khóa Python **and/or** trực tiếp trên một mảng nhiều phần tử thường gây lỗi **truth value is ambiguous**.

### 6.2. Dùng một mask cho các mảng cùng hàng

Nếu lọc phí theo một mask nhưng lọc chi phí theo mask khác, hai mảng sau lọc có thể cùng độ dài mà **không còn cùng booking**. Không được lấy hai mảng đó trừ trực tiếp.

~~~python
# ĐÚNG: cùng một mask áp dụng cho tất cả cột đã căn theo booking.
filtered_fee = fee_vnd[mask]
filtered_cost = cost_vnd[mask]
filtered_profit = filtered_fee - filtered_cost

np.testing.assert_array_equal(
    filtered_profit,
    profit_vnd[mask],
)
~~~

Nếu cần nối hoặc phân nhóm theo mã khách và nhiều thời điểm, pandas có khả năng quản lý nhãn dòng thuận tiện hơn; NumPy phù hợp sau khi đã xác định trật tự phần tử.

## 7. Chia cho 0, dữ liệu thiếu và giá trị không hữu hạn

Trong thực tế có booking chưa ghi thời gian hoặc thời gian bằng 0. Một phép chia không kiểm tra có thể tạo **nan** (*not a number*) hoặc **inf** (*infinity*), kèm cảnh báo NumPy.

### 7.1. Không tính tốc độ khi thời gian không hợp lệ

Ví dụ độc lập với bộ dữ liệu cơ sở:

~~~python
distance_bad_km = np.array([1.5, 2.0, 0.5], dtype=np.float64)
duration_bad_min = np.array([15.0, 0.0, np.nan], dtype=np.float64)

# Chỉ tính khi khoảng cách hữu hạn, không âm và thời gian hữu hạn, dương.
valid = (
    np.isfinite(distance_bad_km)
    & (distance_bad_km >= 0)
    & np.isfinite(duration_bad_min)
    & (duration_bad_min > 0)
)

speed_bad_kmh = np.full(distance_bad_km.shape, np.nan, dtype=np.float64)

np.divide(
    60.0 * distance_bad_km,
    duration_bad_min,
    out=speed_bad_kmh,
    where=valid,
)

print(speed_bad_kmh)
# [ 6. nan nan]
~~~

**np.divide(..., out=..., where=valid)** chỉ thực hiện phép chia tại các vị trí hợp lệ. Mảng **out** được khởi tạo bằng np.nan để những vị trí không tính được vẫn có giá trị biểu thị **không xác định**.

**Không nhầm np.nan với 0 km/giờ**: nếu duration không ghi nhận, ta không biết tốc độ chứ không thể kết luận tốc độ bằng 0. Ngoài ra, **np.nan** cho biết giá trị không xác định trong phép tính, không tự phân biệt nguyên nhân thiếu dữ liệu và lỗi chia cho 0; trong dữ liệu thực nên giữ thêm **cờ lý do không hợp lệ**.

### 7.2. Vì sao np.where không phải luôn là cách chống chia cho 0?

Ví dụ dễ gây nhầm:

~~~python
# Không khuyến nghị nếu vế chia có thể gây chia cho 0:
# result = np.where(duration_bad_min > 0,
#                   distance_bad_km / duration_bad_min * 60,
#                   np.nan)
~~~

Hàm **np.where** nhận các biểu thức đã được đánh giá trước khi chọn kết quả. Vì vậy biểu thức **distance / duration** trong nhánh “đúng” có thể vẫn tạo cảnh báo hoặc giá trị inf ngay cả ở vị trí mà điều kiện cuối cùng chọn nhánh “sai”. Dùng **np.divide với where và out** khi cần tránh thực hiện chia ở vị trí không hợp lệ.

### 7.3. Lọc NaN và tổng hợp có kiểm soát

~~~python
valid_speeds = speed_bad_kmh[np.isfinite(speed_bad_kmh)]
print(valid_speeds)       # [6.]
print(valid_speeds.mean())  # 6.0
~~~

Chỉ còn **một booking hợp lệ** trong ví dụ lỗi. Không được báo “tốc độ trung bình = 6 km/h của cả ba booking” mà bỏ qua rằng **hai trong ba** thiếu kết quả.

**np.mean** trên mảng có NaN thường trả NaN; **np.nanmean** bỏ qua NaN để tính trên các phần tử còn hợp lệ, nhưng thay đổi mẫu số. Cần ghi số lượng phần tử bị loại và xem việc thiếu dữ liệu có liên quan đến đặc điểm booking hay không.

## 8. Kiểu dữ liệu và độ chính xác số học

### 8.1. Số nguyên có thể tràn khi nhân

NumPy sử dụng kiểu số có giới hạn dung lượng. Nếu lưu khoản tiền rất lớn bằng **int32**, phép nhân có thể **overflow** ngay ở bước tính theo phần tử.

~~~python
large_fee_int32 = np.array([2_000_000_000], dtype=np.int32)

# Ép kiểu TRƯỚC khi nhân để tránh phép nhân int32 bị tràn.
safe_double_fee = large_fee_int32.astype(np.int64) * 2

print(safe_double_fee)
# [4000000000]
~~~

Ép kiểu sau khi một phép nhân đã tràn **không khôi phục được kết quả đúng**. Với tổng tiền lớn, cũng cần chọn dtype cộng dồn phù hợp và kiểm tra phạm vi dữ liệu. **int64** có giới hạn, không phải kiểu số nguyên vô hạn; với lượng tiền/đơn vị lớn hơn khả năng biểu diễn, sử dụng chiến lược lưu trữ và tính toán thích hợp.

### 8.2. Float có sai số biểu diễn

~~~python
x = np.array([0.1, 0.2], dtype=np.float64)

print(x.sum() == 0.3)               # Có thể là False
print(np.isclose(x.sum(), 0.3))      # True với dung sai mặc định
~~~

Một số số thập phân như 0,1 không biểu diễn chính xác trong hệ nhị phân, nên không nên so sánh kết quả float bằng **==** nếu bản chất phép tính cho phép sai số. Dùng **np.isclose** cho số đơn hoặc **np.allclose** cho mảng, đồng thời đặt **rtol/atol** phù hợp với đơn vị, độ lớn và mục tiêu kiểm tra.

Không dùng **np.isclose** để âm thầm chấp nhận lệch một khoản tiền có nghĩa vụ đối soát chính xác. Với tài chính cần độ chính xác tới đơn vị nhỏ nhất, cân nhắc lưu tiền bằng số nguyên đơn vị nhỏ nhất và quy tắc làm tròn rõ ràng, hoặc kiểu Decimal/NUMERIC ở tầng dữ liệu thích hợp.

### 8.3. Đừng để dtype chuỗi lọt vào công thức

Một cột từ CSV có thể chứa “30,000” hoặc “30.000 VND” dưới dạng chuỗi. Khi đó các phép toán NumPy không tự hiểu đơn vị hoặc ký hiệu phân tách theo ngữ cảnh địa phương.

Trước khi chuyển sang array, xác nhận:

- Cột số tiền đã được parse đúng theo **định dạng nguồn** (dấu thập phân, dấu phân cách hàng nghìn).
- Đơn vị tiền đã được thống nhất (VND so với “nghìn VND”).
- Không có mã định danh như **000124** bị chuyển nhầm thành số.
- Dữ liệu NULL, rỗng hoặc lỗi nhập đã được đánh dấu theo chính sách rõ ràng.

## 9. Một hàm phân tích có kiểm tra đơn vị và shape

NumPy **không mang metadata đơn vị đo** trong ndarray thông thường. Có thể giảm sai sót bằng quy ước tên biến, kiểu dữ liệu và một hàm nhận rõ đơn vị đầu vào, kiểm tra shape và tạo kết quả có tên nói rõ đơn vị.

Hàm dưới đây sử dụng **đúng ba booking giả lập** của mục 1, nhưng có thể áp dụng cho bộ mảng khác đã được chuẩn hóa:

~~~python
import numpy as np

def analyze_bookings(
    booking_ids,
    distance_km,
    duration_min,
    fee_vnd,
    cost_vnd,
):
    ids = np.asarray(booking_ids)
    distance = np.asarray(distance_km, dtype=np.float64)
    duration = np.asarray(duration_min, dtype=np.float64)
    fee = np.asarray(fee_vnd, dtype=np.int64)
    cost = np.asarray(cost_vnd, dtype=np.int64)

    if ids.ndim != 1:
        raise ValueError("booking_ids phải là mảng một chiều")
    for name, array in (
        ("distance_km", distance),
        ("duration_min", duration),
        ("fee_vnd", fee),
        ("cost_vnd", cost),
    ):
        if array.shape != ids.shape:
            raise ValueError(f"{name} khác shape của booking_ids")

    if len(set(ids.tolist())) != ids.size:
        raise ValueError("booking_id bị trùng")

    if not np.isfinite(distance).all() or np.any(distance < 0):
        raise ValueError("distance_km phải hữu hạn, không âm")
    if not np.isfinite(duration).all() or np.any(duration <= 0):
        raise ValueError("duration_min phải hữu hạn và lớn hơn 0")
    if np.any(fee <= 0) or np.any(cost < 0):
        raise ValueError("fee_vnd phải dương và cost_vnd không âm")

    profit_vnd = fee - cost
    margin_fraction = profit_vnd / fee
    speed_kmh = 60.0 * distance / duration

    # Không chia cho 0 nếu booking có khoảng cách bằng 0.
    fee_per_km = np.full(ids.shape, np.nan, dtype=np.float64)
    valid_distance = distance > 0
    np.divide(
        fee.astype(np.float64),
        distance,
        out=fee_per_km,
        where=valid_distance,
    )

    return {
        "booking_id": ids,
        "profit_vnd": profit_vnd,
        "margin_fraction": margin_fraction,
        "speed_kmh": speed_kmh,
        "fee_per_km": fee_per_km,
    }


result = analyze_bookings(
    ["BK001", "BK002", "BK003"],
    [1.5, 2.0, 0.5],
    [15.0, 20.0, 10.0],
    [30_000, 45_000, 18_000],
    [20_000, 30_000, 15_000],
)

np.testing.assert_array_equal(
    result["profit_vnd"], [10_000, 15_000, 3_000]
)
np.testing.assert_allclose(
    result["margin_fraction"], [1/3, 1/3, 1/6]
)
np.testing.assert_allclose(
    result["speed_kmh"], [6.0, 6.0, 3.0]
)
np.testing.assert_allclose(
    result["fee_per_km"], [20_000, 22_500, 36_000]
)
~~~

**Giới hạn cần biết:** chuyển sang int64 bằng **np.asarray(..., dtype=np.int64)** có thể chuyển hoặc làm mất phần thập phân trong đầu vào. Hàm mẫu giả định cột VND đã được **nguồn kiểm tra là số nguyên chính xác** trước khi gọi. Khi làm thật cần xác thực dtype và giá trị trước phép ép kiểu, đặc biệt nếu số tiền có phần thập phân, dữ liệu thiếu hoặc giá trị vượt phạm vi int64. Hàm trên cũng chưa kiểm tra việc **thứ tự ID tương ứng giữa các mảng** vì ndarray không tự lưu nhãn; đó là trách nhiệm của bước nhập và căn chỉnh dữ liệu.

Hàm dùng chung như vậy chỉ có ích khi định nghĩa nghiệp vụ đã được thống nhất. Một tên biến có hậu tố đơn vị giúp dễ phát hiện lỗi, nhưng không tự tạo cơ chế kiểm tra đơn vị ở cấp runtime. Với hệ thống nhiều đơn vị phức tạp có thể dùng thư viện quản lý đại lượng có đơn vị sau khi đánh giá nhu cầu, song phải kiểm tra khả năng tích hợp với các phép tính và nguồn dữ liệu.

## 10. Từ mảng theo phần tử đến kế hoạch phân tích kinh doanh

Một quy trình ngắn cho bài toán “booking nào có biên lợi nhuận thấp?”:

1. **Đặt đại lượng đích:** biên lợi nhuận đóng góp trên từng booking = (phí − chi phí) / phí, với phí > 0 và đúng cửa sổ quan sát.
2. **Xác định đơn vị và dữ liệu nguồn:** mỗi booking_id một dòng; phí và chi phí cùng đơn vị VND; thời gian phút và khoảng cách km.
3. **Kiểm tra độ tin cậy:** khóa trùng, cột thiếu, kiểu dữ liệu, các giá trị 0/âm, phạm vi chi phí và phí, đơn vị đo.
4. **Tính vector theo phần tử:** profit_vnd, margin_fraction, speed_kmh, fee_per_km.
5. **Kiểm tra bằng tay:** đối chiếu ít nhất vài booking và các tổng 93.000 VND, 65.000 VND, 28.000 VND.
6. **Phân tích sâu:** xem phân phối biên lợi nhuận, phân khúc theo tuyến hoặc loại booking, kiểm định khác biệt giữa nhóm khi đủ điều kiện hoặc dự báo chi phí trên dữ liệu thời gian phù hợp.
7. **Truyền đạt khuyến nghị có giới hạn:** nêu ngưỡng biên thấp cần điều tra, số lượng booking ảnh hưởng và khả năng sai lệch do thiếu chi phí hoặc khác cơ cấu tuyến.

Không suy ra quan hệ nhân quả từ việc booking đi xa có biên lợi nhuận thấp: quãng đường có thể đi cùng loại sản phẩm, khu vực, mức giá và điều kiện phục vụ. Nếu muốn đánh giá tác động **thay đổi phí**, cần thiết kế phân tích thử nghiệm hoặc phương pháp nhân quả phù hợp.

### Bảng kiểm trước khi dùng kết quả NumPy

| Câu hỏi kiểm tra | Lý do |
| --- | --- |
| Mỗi phần tử của hai mảng có mô tả **cùng booking** không? | NumPy so theo vị trí, không tự nối khóa |
| Shape kết quả có đúng dự kiến không? | Broadcasting có thể tạo mảng 2 chiều ngoài ý muốn |
| Cộng/trừ đã thống nhất **đơn vị** chưa? | VND cộng USD hay km cộng phút là sai nghĩa |
| Chia có tạo **đơn vị dẫn xuất** đúng không? | km/phút khác km/giờ một hệ số 60 |
| Mẫu số có 0/NULL/NaN không? | 0 và thiếu dữ liệu phải xử lý khác nhau |
| Có tràn int hoặc sai số float đáng kể không? | Ảnh hưởng kết quả tài chính và đối soát |
| Bộ lọc Boolean dùng chung cho mọi cột chưa? | Lọc lệch hàng khiến phép tính ghép sai đối tượng |
| KPI gộp có lấy tổng tử chia tổng mẫu không? | Mean của các tỷ lệ nhóm có thể sai mục tiêu |
| Kết quả có được đối chiếu bằng tay và tài liệu hóa không? | Giúp người khác kiểm tra và chạy lại |

## 11. Tự luyện tập và đối chiếu

Mỗi bài dưới đây độc lập trừ khi chỉ rõ sử dụng **ba booking BK001–BK003** ở mục 1.

### Bài 1 — Phép tính theo phần tử

Dùng mảng phí **[30000, 45000, 18000] VND** và chi phí **[20000, 30000, 15000] VND**. Tính lợi nhuận từng booking, tổng lợi nhuận và biên lợi nhuận từng booking bằng NumPy. Nêu đơn vị của mỗi kết quả.

### Bài 2 — Chuyển đổi đơn vị

Với khoảng cách **[1,5; 2,0; 0,5] km** và thời gian **[15; 20; 10] phút**, tính tốc độ từng booking theo **km/giờ**. Một người chỉ dùng công thức distance_km / duration_min rồi ghi nhãn km/giờ. Phép tính đó sai ở đâu?

### Bài 3 — Broadcasting

Cho mảng phí shape **(3, 1)** và chi phí shape **(3,)**. Phép trừ sẽ có shape nào? Vì sao? Nếu mục tiêu là một kết quả cho mỗi booking, phải sửa thế nào?

### Bài 4 — Tỷ lệ gộp

Biên lợi nhuận từng booking là **33,33%; 33,33%; 16,67%**. So sánh **trung bình không trọng số** của các tỷ lệ với **lợi nhuận tổng / phí tổng**. Chỉ số nào phản ánh biên lợi nhuận trên toàn bộ tiền phí?

### Bài 5 — Chia cho 0 và thiếu dữ liệu

Dữ liệu khoảng cách **[1,5; 2,0; 0,5] km**, thời gian **[15; 0; NaN] phút**. Viết phép tính NumPy trả về **[6; NaN; NaN] km/giờ** mà không thực hiện phép chia ở vị trí thời gian không hợp lệ. Vì sao không thay hai kết quả NaN thành 0?

### Bài 6 — Kiểm tra nghiệp vụ

Nhóm phân tích muốn so sánh phí/km theo khu vực. Trong một bảng, distance lưu **mét**; bảng khác lưu **km**. Người phân tích dùng cùng công thức fee / distance và gộp kết quả. Hãy nêu cách sửa trước khi so sánh và ít nhất hai bước kiểm tra chất lượng.

### Gợi ý tự đối chiếu

1. **Bài 1:** Profit **[10000, 15000, 3000] VND**, tổng **28000 VND**; margin **[1/3, 1/3, 1/6]**, tức khoảng **[33,33%; 33,33%; 16,67%]**. Profit có đơn vị VND; margin là tỷ lệ không thứ nguyên.
2. **Bài 2:** **[6; 6; 3] km/giờ**; chia km/phút cho kết quả **[0,1; 0,1; 0,05] km/phút**, phải nhân **60 phút/giờ** để đổi sang km/giờ.
3. **Bài 3:** Shape **(3,3)** vì broadcasting mở rộng hàng/cột. Giữ cả phí và chi phí ở shape **(3,)**, xác minh cùng thứ tự booking_id và kiểm tra shape đầu ra.
4. **Bài 4:** Mean tỷ lệ \((1/3+1/3+1/6)/3=5/18\approx27,78\%\). Biên gộp \(28000/93000\approx30,11\%\). Muốn phản ánh tỷ lệ lợi nhuận trên **toàn bộ phí**, dùng tỷ số tổng.
5. **Bài 5:** Tạo mask **np.isfinite(duration) & (duration > 0)**, khởi tạo mảng out bằng np.nan rồi gọi **np.divide(60 * distance, duration, out=out, where=mask)**. NaN là không tính được/chưa biết, khác với tốc độ thật bằng 0.
6. **Bài 6:** Chuẩn hóa distance về cùng đơn vị, ví dụ **distance_km = distance_m / 1000**, rồi tính VND/km. Kiểm tra metadata nguồn, phân phối quãng đường, số dòng có 0/NULL, các tuyến mẫu và phép đối chiếu ở từng khu vực.

## Kết luận

Phép tính theo phần tử trong NumPy là cách hiệu quả để xử lý nhiều booking cùng một công thức, nhưng **đúng cú pháp chưa đủ để đúng phân tích**. Người làm DATA_ANALYTICS cần đảm bảo **các mảng cùng đối tượng và thứ tự**, kiểm soát **shape và broadcasting**, xác định **đơn vị đo** trước khi cộng, trừ, nhân, chia, đồng thời kiểm tra chia cho 0, dữ liệu thiếu và kiểu số. Chỉ khi các đại lượng theo từng phần tử đáng tin cậy, các KPI tổng hợp, kiểm định, phân khúc và dự báo mới có cơ sở để đưa ra khuyến nghị kinh doanh có căn cứ.
