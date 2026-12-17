# Diễn giải DAU/MAU khi sản phẩm có nhịp sử dụng khác nhau

## Mục tiêu học tập

Trong chương **Kích hoạt và tương tác** của module **DATA_ANALYTICS**, một chỉ số thường được đặt trên dashboard là tỷ lệ **DAU/MAU**, còn gọi không chính thức là *stickiness*. Tuy nhiên, số này rất dễ bị đọc thành “sản phẩm nào có DAU/MAU cao hơn thì chắc chắn tốt hơn”.

Điều đó **không đúng trong mọi bối cảnh**. Một công cụ vận hành cần dùng gần như mỗi ngày, một công cụ lập báo cáo hàng tuần và một công cụ quyết toán chỉ dùng mỗi tháng có **nhịp phát sinh nhu cầu khác nhau**. Hai sản phẩm cùng phục vụ rất tốt công việc của người dùng nhưng có thể có DAU/MAU cách nhau hàng chục điểm phần trăm.

Sau bài học, bạn sẽ:

1. Định nghĩa **DAU, WAU, MAU và DAU/MAU** bằng đúng đơn vị định danh, cửa sổ thời gian và sự kiện hoạt động có ý nghĩa.
2. Phân biệt **DAU trung bình trong tháng / MAU tháng** với **DAU ngày t / MAU 30 ngày lùi tại t**.
3. Chứng minh quan hệ giữa **DAU/MAU theo tháng** và **số ngày hoạt động trung bình trên mỗi MAU**.
4. Diễn giải DAU/MAU khi có nhịp sử dụng **thường xuyên, gần hàng tuần và hàng tháng**, không tự kết luận nhóm ít ngày hoạt động là nhóm kém giá trị.
5. Hiểu cách **cơ cấu người dùng, ngày trong tuần, cohort, định nghĩa active event, identity resolution** và thời gian quan sát làm thay đổi chỉ số.
6. Chọn chỉ số bổ sung phù hợp: **WAU/MAU, mức hoàn thành công việc đúng chu kỳ, activation, retention theo chu kỳ nhu cầu, tần suất phiên và độ sâu giá trị**.
7. Tạo và đối soát một bộ dữ liệu giả lập với **Python/pandas, base R và SQL**; thiết kế biểu đồ và lời khuyến nghị trung thực.
8. Nhận diện bẫy khi đem DAU/MAU làm **KPI A/B test** hoặc so sánh giữa các sản phẩm có mô hình sử dụng khác nhau.

> **Mọi người dùng, hoạt động và chỉ số trong bài là dữ liệu giả lập để học phương pháp.** Bộ dữ liệu được tạo có chủ ý để dễ đối soát số học; không phản ánh sử dụng thực tế của Rental App hay bất kỳ sản phẩm nào. Từ DAU/MAU một mình không thể suy ra người dùng hài lòng, đã đạt mục tiêu, hay một thay đổi sản phẩm gây ra tác động.

## 1. Câu hỏi kinh doanh: “DAU/MAU thấp có phải vấn đề?”

Một nền tảng cho thuê giả lập cung cấp ba nhóm công việc cho người dùng:

- **Vận hành thường xuyên:** theo dõi lịch giao/nhận hàng, xử lý việc phát sinh, cập nhật tiến độ.
- **Rà soát gần hàng tuần:** xem báo cáo hoạt động và điều chỉnh kế hoạch định kỳ.
- **Công việc hàng tháng:** quyết toán, xuất chứng từ, chốt kỳ báo cáo.

Người quản lý nhìn dashboard:

> “Nhóm vận hành có DAU/MAU 60% nhưng nhóm quyết toán chỉ 3,33%. Vậy nhóm quyết toán kém hấp dẫn hơn gần 18 lần?”

**Chưa đủ cơ sở.** Nếu mỗi người dùng quyết toán chỉ có **một nhiệm vụ giá trị mỗi tháng** và thực hiện hoàn tất nhiệm vụ đúng hạn, tỷ lệ 3,33% có thể phản ánh đúng **nhịp nhu cầu**. Ngược lại, nếu người dùng phải đăng nhập 18 ngày chỉ để hoàn thành một công việc vốn nên mất một lần, 60% không hẳn là một tín hiệu tích cực.

Câu hỏi cần tách thành hai phần:

1. **Hành vi sử dụng:** người dùng thực sự có mặt bao nhiêu ngày, thuộc cohort nào?
2. **Giá trị sản phẩm:** có hoàn thành công việc đúng lúc, đáng tin, với mức nỗ lực hợp lý và quay lại khi nhu cầu phát sinh không?

DAU/MAU chủ yếu phản ánh phần thứ nhất. Phần thứ hai cần metric phù hợp với **công việc cần làm (*job-to-be-done*)**.

## 2. Định nghĩa DAU, WAU, MAU — không để tên chỉ số quyết định mẫu số

### 2.1. “Active” phải được định nghĩa trước

Trong bài, **active user-day** được định nghĩa là một **user_id đã xác thực có ít nhất một sự kiện value_action** hợp lệ trong một ngày UTC.

Ví dụ về *value_action* theo phân hệ có thể là:

- Vận hành: xác nhận một bước giao/nhận hợp lệ.
- Rà soát tuần: mở và thực hiện một thao tác có ý nghĩa trên báo cáo.
- Quyết toán: hoàn thành thao tác chốt chứng từ.

**Không mặc định** mọi sự kiện `app_open`, `screen_view`, heartbeat hoặc thông báo tự động đều là hoạt động có giá trị. Với sản phẩm thực, cần một **tracking plan** nêu rõ điều kiện active, quyền thu thập và cách đối soát nguồn nghiệp vụ.

Nếu một user gửi 10 value_action trong cùng một ngày, người đó vẫn chỉ đóng góp **1** vào DAU của ngày ấy.

### 2.2. DAU — Daily Active Users

Với ngày lịch \(d\), tập người dùng hoạt động:

\[
A_d=\{u:\text{user }u\text{ có }\ge1\text{ value_action hợp lệ trong ngày }d\}.
\]

Khi đó:

\[
\boxed{DAU_d=|A_d|.}
\]

**Đơn vị DAU:** số **user_id duy nhất/ngày**, không phải số phiên, số event hoặc số thiết bị.

### 2.3. WAU — Weekly Active Users

Với cửa sổ **7 ngày lùi gồm ngày d**:

\[
\boxed{
WAU_{7,d}=\left|\bigcup_{i=0}^{6}A_{d-i}\right|.
}
\]

Một user hoạt động ba ngày trong cùng cửa sổ vẫn chỉ đếm **1** vào WAU của cửa sổ đó.

Nếu nói **“WAU tuần lịch”** (ví dụ Monday–Sunday) thì phải ghi rõ khác với **rolling WAU 7 ngày**.

### 2.4. MAU — Monthly Active Users

Có **hai định nghĩa phổ biến nhưng không đồng nhất**:

**MAU tháng lịch**, ví dụ tháng 11/2026:

\[
\boxed{
MAU_{Nov}=\left|\bigcup_{d=01/11}^{30/11}A_d\right|.
}
\]

**Rolling MAU 30 ngày tại ngày d:**

\[
\boxed{
MAU_{30,d}=\left|\bigcup_{i=0}^{29}A_{d-i}\right|.
}
\]

Tháng lịch có thể có **28, 29, 30 hoặc 31 ngày**. Cửa sổ rolling30 luôn có 30 ngày. Không đặt hai con số cùng tên rồi so sánh mà không ghi loại cửa sổ.

### 2.5. Tỷ lệ DAU/MAU định nghĩa thế nào?

Có hai cách tính cần phân biệt:

| Tên nên ghi trên báo cáo | Công thức | Câu hỏi trả lời |
| --- | --- | --- |
| **DAU/rolling30 MAU của ngày d** | \(DAU_d/MAU_{30,d}\) | Bao nhiêu % người hoạt động trong 30 ngày vừa qua hoạt động **hôm nay**? |
| **DAU trung bình tháng / MAU tháng** | \(\overline{DAU}_{month}/MAU_{month}\) | Bình quân mỗi ngày trong tháng, bao nhiêu % người đã hoạt động **ít nhất một lần trong tháng** có mặt? |

Với tháng có \(D\) ngày:

\[
\overline{DAU}_{month}=\frac{1}{D}\sum_{d\in month}DAU_d.
\]

**Không mặc định** “DAU/MAU tháng” nghĩa là lấy **DAU của ngày cuối tháng** chia MAU tháng. Đó chỉ là **một tỷ số snapshot**, không phải mức hoạt động bình quân tháng.

### 2.6. Điều kiện để các tỷ lệ có ý nghĩa

- Tử số và mẫu số phải dùng **cùng định nghĩa value_action**.
- Cùng **identity unit**: user_id ở cả hai; không DAU theo thiết bị nhưng MAU theo tài khoản.
- Cùng vùng dữ liệu và quyền xử lý, đủ nguồn event.
- Cùng timezone/quy tắc calendar.
- Cửa sổ MAU rolling30 phải **bao gồm ngày tính DAU**.
- Mẫu số không bằng 0; nếu MAU=0 thì tỷ lệ **không xác định**, không tự điền 0%.

Nếu dùng cùng sự kiện và cùng identity, ta có \(A_d\subseteq \bigcup_{i=0}^{29}A_{d-i}\), nên:

\[
0\le\frac{DAU_d}{MAU_{30,d}}\le1
\]

khi mẫu số dương. Một dashboard hiển thị **DAU/MAU = 115%** là tín hiệu cần kiểm tra **định nghĩa, join, identity hoặc cửa sổ**, không tự coi đó là mức engagement vượt trội.

## 3. Ý nghĩa toán học: DAU/MAU tháng là số ngày hoạt động trung bình đã chuẩn hóa

Đây là công thức quan trọng nhất để hiểu **nhịp sử dụng**.

Giả sử một tháng có \(D\) ngày và MAU được tính từ **cùng các event đã dùng để tính DAU**. Với mỗi người \(u\) thuộc tập MAU, đặt:

\[
K_u=\text{số ngày phân biệt mà }u\text{ hoạt động trong tháng}.
\]

Khi đó:

\[
1\le K_u\le D.
\]

Một ngày hoạt động của một người được tính **một lần** vào \(DAU_d\). Vì vậy:

\[
\sum_{d\in month} DAU_d
=\sum_{u\in MAU}K_u.
\]

Chia cả hai vế cho \(D\) và \(MAU\):

\[
\frac{\overline{DAU}}{MAU}
=
\frac{\sum_{u\in MAU}K_u}{D\cdot MAU}.
\]

Đặt \(\overline K=\frac{1}{MAU}\sum_u K_u\), ta có:

\[
\boxed{\frac{\overline{DAU}}{MAU}=\frac{\overline K}{D}.}
\]

**Diễn giải:** DAU/MAU tháng bằng **số ngày hoạt động trung bình trên mỗi người đã hoạt động trong tháng**, chia cho **số ngày của tháng**.

Ví dụ:

- Nếu người thuộc MAU dùng **18 ngày/tháng 30 ngày**, tỷ lệ = **18/30=60%**.
- Nếu dùng **5 ngày/tháng**, tỷ lệ = **5/30≈16,67%**.
- Nếu dùng **1 ngày/tháng**, tỷ lệ = **1/30≈3,33%**.

Công thức này là **đẳng thức đếm** khi cửa sổ, active event và identity thống nhất; không yêu cầu giả định mọi user có xác suất hoạt động độc lập.

### 3.1. Không nhầm tỷ lệ với xác suất duy trì khách hàng

Tỷ lệ 60% **không trực tiếp nói “60% người dùng sẽ quay lại ngày mai”**. Nó cho biết số **ngày active trên tổng ngày có thể active** trong tháng của tập MAU.

Ngày active liên tục hay theo đợt, có quay lại đúng chu kỳ, tỷ lệ hoàn thành việc, số user bỏ sản phẩm hoàn toàn: tất cả có thể khác dù DAU/MAU giống nhau.

### 3.2. Người chưa từng active trong tháng không nằm trong MAU

Nếu đã có **1.000 tài khoản đăng ký** nhưng chỉ **360 user_id có value_action**, MAU là 360 (theo định nghĩa ở trên), không phải 1.000. DAU/MAU có thể cao ngay cả khi activation hoặc adoption trên toàn tập đăng ký thấp.

Muốn đánh giá hiệu quả kích hoạt cần thêm:

\[
Activation_{7d}
=
\frac{
\#\text{người mới đạt mốc giá trị trong 7 ngày}
}{
\#\text{người mới đủ điều kiện và có đủ 7 ngày quan sát}
}.
\]

**Không suy ra activation rate từ DAU và MAU** nếu không có dữ liệu ngày bắt đầu, điều kiện eligibility và mốc giá trị.

## 4. Thiết kế bộ dữ liệu giả lập: ba nhịp nhu cầu, mỗi nhóm 120 người

Để hiểu tác động của cadence, ta tạo **360 principal người dùng đã xác thực**, chia thành **ba nhóm loại trừ nhau** theo công việc chính. Mỗi người thuộc đúng một nhóm trong suốt thời gian mô phỏng.

| Nhóm công việc | Ký hiệu ID | Số người | Số ngày value_action trong mỗi 30 ngày | Ý nghĩa minh họa |
| --- | --- | ---: | ---: | --- |
| **Thường xuyên** | F001–F120 | **120** | **18** | Cần thao tác trên nhiều ngày |
| **Gần hàng tuần** | W001–W120 | **120** | **5** | Có nhu cầu lặp theo nhịp gần tuần |
| **Hàng tháng** | M001–M120 | **120** | **1** | Một công việc giá trị theo chu kỳ tháng |
| **Tổng** | — | **360** | **2.880 user-days / 30 ngày** | Không phải 2.880 user duy nhất |

Các điều kiện mô phỏng được **chốt trước**:

- Sự kiện duy nhất được coi là active là **value_action**.
- Mỗi user có **tối đa một value_action mỗi ngày** trong dữ liệu giả lập.
- Cửa sổ chính: **01/11/2026–30/11/2026** theo ngày UTC, **30 ngày tròn**.
- Thêm dữ liệu **02/10/2026–31/10/2026** để tính **rolling 7/30 ngày ngay từ 01/11** mà không thiếu lịch sử.
- Nhóm F có **18 ngày hoạt động/30 ngày**; nhóm W có **5 ngày**, khoảng cách gần sáu ngày; nhóm M có **1 ngày**.
- Các ngày được phân bố đều theo offset user để mỗi ngày có cùng DAU theo nhóm. Đây là **sự đơn giản hóa có chủ ý**, không phải mô hình ngẫu nhiên của người dùng thật.
- Mỗi user xuất hiện ở **cùng nhóm trong cả 60 ngày**; các cohort không trùng ID giữa nhóm.
- Không có bot, thiếu log, thay đổi chính sách đồng ý hay sự kiện đến muộn trong thế giới giả lập.

Từ những điều kiện này, **không được** suy rằng mọi người dùng thực tế có hành vi định kỳ hoàn hảo như vậy.

### 4.1. Tại sao cần dữ liệu tháng trước?

Tại ngày **01/11**, rolling30 MAU cần xét:

\[
03/10,\ 04/10,\ldots,\ 01/11.
\]

Nếu chỉ có event từ **01/11 trở đi**, bộ đếm rolling30 ngày đầu tháng sẽ **không có 29 ngày lịch sử**, khiến MAU thấp giả và DAU/MAU cao giả.

Trong ví dụ, tạo đủ 60 ngày là cách đảm bảo các rolling windows trong tháng 11 có **toàn bộ lịch sử liên quan**.

## 5. Python: sinh 60 ngày event có thể tái lập

Khối sau **độc lập**, dùng pandas và NumPy. Nó sinh event log ở mức **một user × một ngày có value_action** và giữ `event_ts` UTC.

~~~python
import numpy as np
import pandas as pd

# Mỗi nhóm có 120 principal, không trùng user_id.
segments = [
    ("Thuong_xuyen", "F", 120, 18, 7),
    ("Gan_hang_tuan", "W", 120, 5, 6),
    ("Hang_thang", "M", 120, 1, 0),
]

origin = pd.Timestamp("2026-10-02", tz="UTC")
rows = []

for segment, prefix, n_users, n_days, step in segments:
    for i in range(n_users):
        user_id = f"{prefix}{i+1:03d}"

        # Offset 0..29, mỗi offset có 4 user ở mỗi nhóm.
        offset = i % 30

        for month_block in [0, 1]:
            for j in range(n_days):
                # Tất cả ngày phân biệt trong chu kỳ 30.
                day_in_block = (offset + step*j) % 30
                day_index = 30*month_block + day_in_block

                rows.append({
                    "user_id": user_id,
                    "segment": segment,
                    "event_name": "value_action",
                    "event_ts": (
                        origin + pd.Timedelta(days=day_index)
                    ),
                })

events = pd.DataFrame(rows).sort_values(
    ["event_ts", "segment", "user_id"]
).reset_index(drop=True)

events["event_date_utc"] = events["event_ts"].dt.date

# Chỉ là event giả lập, mỗi user có nhiều ngày hoạt động.
assert len(events) == 5760
assert events["user_id"].nunique() == 360
assert events["event_name"].eq("value_action").all()
assert not events.duplicated(
    ["user_id", "event_date_utc"]
).any()

start_nov = pd.Timestamp("2026-11-01", tz="UTC")
end_dec = pd.Timestamp("2026-12-01", tz="UTC")

nov = events.loc[
    (events["event_ts"] >= start_nov)
    & (events["event_ts"] < end_dec)
].copy()

assert len(nov) == 2880
assert nov["user_id"].nunique() == 360
assert nov["event_date_utc"].nunique() == 30

print(events.head(8))
print("November user-days:", len(nov))
~~~

### 5.1. Tại sao chọn offset và modulo?

- Nhóm F: bước 7 trên vòng 30 ngày, lấy 18 ngày phân biệt.
- Nhóm W: bước 6 trên vòng 30 ngày, lấy 5 ngày cách nhau 6 ngày.
- Nhóm M: lấy 1 ngày trong 30 ngày.
- Offset 0–29 lặp đều bốn lần trong mỗi nhóm nên mỗi ngày nhận **cùng số user active** của nhóm.

**Modulo không phải dự báo hành vi.** Nó chỉ tạo dữ liệu xác định để học kỹ thuật. Ở môi trường thật, không tạo sự kiện hoạt động từ lịch giả định; phải lấy từ tracking source of truth và kiểm tra uniqueness.

## 6. Tính DAU trung bình, MAU tháng và stickiness theo ba nhóm

### 6.1. Đếm theo nhóm

Với 120 người và 30 ngày:

**Nhóm F — thường xuyên:**

\[
\text{user-days}=120\times18=2160.
\]

\[
\overline{DAU}_F=2160/30=\boxed{72}.
\]

\[
MAU_F=120,\qquad
Stickiness_F=72/120=\boxed{60\%}.
\]

**Nhóm W — gần hàng tuần:**

\[
\text{user-days}=120\times5=600.
\]

\[
\overline{DAU}_W=600/30=\boxed{20}.
\]

\[
MAU_W=120,\qquad
Stickiness_W=20/120=\boxed{16{,}67\%}.
\]

**Nhóm M — hàng tháng:**

\[
\text{user-days}=120\times1=120.
\]

\[
\overline{DAU}_M=120/30=\boxed{4}.
\]

\[
MAU_M=120,\qquad
Stickiness_M=4/120=\boxed{3{,}33\%}.
\]

### 6.2. Bảng kết quả theo nhóm

| Chỉ số, tháng 11/2026 | Thường xuyên (F) | Gần hàng tuần (W) | Hàng tháng (M) |
| --- | ---: | ---: | ---: |
| **MAU theo user_id** | **120** | **120** | **120** |
| **Tổng active user-days** | **2.160** | **600** | **120** |
| **DAU trung bình** | **72** | **20** | **4** |
| **Ngày active trung bình / MAU** | **18** | **5** | **1** |
| **DAU trung bình / MAU** | **60,00%** | **16,67%** | **3,33%** |

**Tất cả ba nhóm đều có 120 MAU.** Khác biệt DAU/MAU ở đây xuất phát **hoàn toàn từ số ngày cần và có sử dụng**, không phải việc nhóm M có ít người được phục vụ hơn.

Không được nói “F có chất lượng tốt hơn M **18 lần**” vì \(60/3{,}33\approx18\). Đó chỉ là **tỷ số tần suất ngày active chuẩn hóa**, không phải tỷ số giá trị hoặc mức hài lòng.

### 6.3. Kết quả toàn nền tảng giả lập

Ba nhóm là những tập user_id **không trùng nhau**, nên:

\[
MAU=120+120+120=\boxed{360}.
\]

Tổng số user-days:

\[
2160+600+120=\boxed{2880}.
\]

\[
\overline{DAU}=2880/30=\boxed{96}.
\]

\[
\frac{\overline{DAU}}{MAU}
=\frac{96}{360}
=\boxed{26{,}67\%}.
\]

Số ngày active trung bình của một MAU:

\[
\overline K=\frac{2160+600+120}{360}=\boxed{8\text{ ngày}}.
\]

Kiểm tra công thức:

\[
\frac{\overline K}{30}=\frac8{30}=\boxed{26{,}67\%}.
\]

**Chỉ được cộng MAU của ba nhóm** ở ví dụ này vì mỗi user được gán **một và chỉ một nhóm**. Trong sản phẩm thật, nếu một user tham gia nhiều phân hệ, **tổng MAU từng phân hệ có thể lớn hơn MAU toàn sản phẩm**; phải dùng distinct user_id trên hợp của tập active.

### 6.4. Python đối soát bảng kết quả

~~~python
import numpy as np
import pandas as pd

# nov là bảng tạo ở mục 5.
monthly_active = (
    nov.groupby("segment")["user_id"]
    .nunique()
    .rename("mau")
)

daily_active = (
    nov.groupby(["segment", "event_date_utc"])["user_id"]
    .nunique()
    .rename("dau")
    .reset_index()
)

summary = (
    daily_active.groupby("segment")["dau"]
    .agg(avg_dau="mean", total_userdays="sum")
    .join(monthly_active)
)

summary["active_days_per_mau"] = (
    summary["total_userdays"] / summary["mau"]
)
summary["stickiness"] = (
    summary["avg_dau"] / summary["mau"]
)

print(summary.round(4))

expected = {
    "Thuong_xuyen": (72.0, 120, 18, 0.60),
    "Gan_hang_tuan": (20.0, 120, 5, 5/30),
    "Hang_thang": (4.0, 120, 1, 1/30),
}

for name, (dau, mau, days, ratio) in expected.items():
    row = summary.loc[name]
    assert np.isclose(row["avg_dau"], dau)
    assert int(row["mau"]) == mau
    assert np.isclose(row["active_days_per_mau"], days)
    assert np.isclose(row["stickiness"], ratio)

overall_avg_dau = (
    nov.groupby("event_date_utc")["user_id"]
    .nunique()
    .mean()
)

overall_mau = nov["user_id"].nunique()
overall_stickiness = overall_avg_dau/overall_mau

assert overall_avg_dau == 96
assert overall_mau == 360
assert np.isclose(overall_stickiness, 8/30)

print(
    "Overall: avg_DAU=", overall_avg_dau,
    "MAU=", overall_mau,
    "DAU/MAU=", overall_stickiness,
)
~~~

## 7. Rolling DAU, WAU và MAU: cùng mục đích đo nhưng khác cửa sổ

Để so sánh chỉ số tại **một ngày cụ thể**, dùng:

\[
DAU_d=|\text{active users trong ngày }d|.
\]

\[
WAU_{7,d}=|\text{active users trong }[d-6,d]|.
\]

\[
MAU_{30,d}=|\text{active users trong }[d-29,d]|.
\]

Các cửa sổ phải được hiểu là **ngày lịch UTC bao gồm hai đầu**, không phải lẫn lộn 168/720 giờ ở timezone khác.

### 7.1. Kết quả rolling trong mô phỏng

Vì các pattern lặp lại theo 30 ngày và được rải đều theo offset, **mỗi ngày trong tháng 11** cho:

| Nhóm | DAU một ngày | Rolling WAU 7 ngày | Rolling MAU 30 ngày | DAU/WAU | WAU/MAU |
| --- | ---: | ---: | ---: | ---: | ---: |
| **F** | **72** | **120** | **120** | **60,00%** | **100,00%** |
| **W** | **20** | **120** | **120** | **16,67%** | **100,00%** |
| **M** | **4** | **28** | **120** | **14,29%** | **23,33%** |
| **Toàn bộ** | **96** | **268** | **360** | **35,82%** | **74,44%** |

Đối chiếu:

\[
\frac{DAU}{WAU}=\frac{96}{268}\approx\boxed{35{,}82\%},
\]

\[
\frac{WAU}{MAU}=\frac{268}{360}\approx\boxed{74{,}44\%},
\]

\[
\frac{DAU}{MAU}=\frac{96}{360}\approx\boxed{26{,}67\%}.
\]

Trong cấu trúc mô phỏng này, các tỷ số có đẳng thức số học:

\[
\frac{DAU}{WAU}\times\frac{WAU}{MAU}
=\frac{DAU}{MAU}.
\]

**Chỉ suy ra đẳng thức khi cùng ngày, cùng người dùng, cùng active event và cùng các cửa sổ lồng nhau.** Nếu lấy DAU/WAU của thứ Hai nhưng WAU/MAU của thứ Sáu, tích không nhất thiết bằng DAU/MAU ngày nào cả.

### 7.2. Vì sao nhóm hàng tháng có WAU/MAU chỉ 23,33%?

Mỗi user nhóm M dùng **một ngày trong 30**, và các ngày được rải đều. Trong bất kỳ cửa sổ bảy ngày của mô phỏng:

\[
WAU_{7,M}=7\times4=\boxed{28}.
\]

Trong 30 ngày:

\[
MAU_{30,M}=30\times4=\boxed{120}.
\]

\[
WAU/MAU_M=28/120\approx23{,}33\%.
\]

Đây là **hệ quả cơ học của một công việc một lần mỗi 30 ngày**. Nó không cho biết liệu chứng từ có được hoàn thành đúng hạn hay chưa.

### 7.3. Python: rolling metric không cắt mất tháng trước

~~~python
import pandas as pd
import numpy as np

days = pd.date_range(
    "2026-11-01", "2026-11-30", freq="D", tz="UTC"
)

rolling_rows = []

for day in days:
    # Dữ liệu giả lập xảy ra tại midnight UTC.
    next_day = day + pd.Timedelta(days=1)

    today_events = events.loc[
        (events["event_ts"] >= day)
        & (events["event_ts"] < next_day)
    ]

    last_7_days = events.loc[
        (events["event_ts"] >= day - pd.Timedelta(days=6))
        & (events["event_ts"] < next_day)
    ]

    last_30_days = events.loc[
        (events["event_ts"] >= day - pd.Timedelta(days=29))
        & (events["event_ts"] < next_day)
    ]

    rolling_rows.append({
        "day": day,
        "dau": today_events["user_id"].nunique(),
        "wau_7": last_7_days["user_id"].nunique(),
        "mau_30": last_30_days["user_id"].nunique(),
    })

rolling = pd.DataFrame(rolling_rows)
rolling["dau_mau_30"] = rolling["dau"] / rolling["mau_30"]
rolling["dau_wau_7"] = rolling["dau"] / rolling["wau_7"]
rolling["wau_mau_30"] = rolling["wau_7"] / rolling["mau_30"]

assert len(rolling) == 30
assert rolling["dau"].eq(96).all()
assert rolling["wau_7"].eq(268).all()
assert rolling["mau_30"].eq(360).all()

assert np.allclose(rolling["dau_mau_30"], 96/360)
assert np.allclose(rolling["dau_wau_7"], 96/268)
assert np.allclose(rolling["wau_mau_30"], 268/360)

print(rolling.head().to_string(index=False))
~~~

**Lưu ý sản xuất:** Code dạng lọc cửa sổ trong vòng lặp rất dễ đọc cho dữ liệu nhỏ, nhưng không tối ưu cho hàng tỷ event. Pipeline lớn thường cần **bảng unique user-day**, partition theo thời gian, truy vấn DISTINCT theo khoảng và chiến lược tính gần đúng chỉ khi sai số được kiểm soát và công bố.

## 8. Không được coi ba công thức “DAU/MAU” là một

Một số dashboard cho các con số trông gần nhau nhưng khác ngữ nghĩa:

1. \(\overline{DAU}_{Nov}/MAU_{Nov}\): DAU **trung bình** của 30 ngày chia tập **unique user tháng lịch**.
2. \(DAU_{30/11}/MAU_{Nov}\): DAU **một ngày cuối tháng** chia MAU tháng.
3. \(\frac1{30}\sum_{d\in Nov}[DAU_d/MAU_{30,d}]\): **trung bình các tỷ số rolling daily**.

Trong dữ liệu **đều một cách cố ý** của bài, cả ba có thể **bằng 26,67%**; đây là một đặc điểm của mô phỏng, **không phải đẳng thức tổng quát**.

### 8.1. Ví dụ độc lập chứng minh các cách đo có thể khác

Giả sử một trường hợp **riêng biệt**, không liên quan 360 người ở trên:

- Ngày 1: có 10 user A hoạt động.
- Ngày 2: có 20 user B hoàn toàn mới hoạt động.
- Ngày 3–30: không ai hoạt động.
- Không có event trước ngày 1.
- Tổng MAU của 30 ngày là **30**.

Tổng active user-days = **10+20=30**. Do đó:

\[
\overline{DAU}=30/30=1,
\quad
\overline{DAU}/MAU=1/30=\boxed{3{,}33\%}.
\]

Ở ngày 30:

\[
DAU_{30}/MAU_{month}=0/30=\boxed{0\%}.
\]

Nếu lấy **trung bình tỷ số DAU/rolling30 MAU từng ngày**:

- Ngày 1: \(10/10=100\%\).
- Ngày 2: \(20/30\approx66{,}67\%\).
- Ngày 3–30: \(0/30=0\%\).

Trung bình:

\[
\frac{100\%+66{,}67\%+28(0\%)}{30}
\approx\boxed{5{,}56\%}.
\]

**3,33% ≠ 0% ≠ 5,56%**. Cả ba phép tính đều hợp lệ cho **những câu hỏi khác nhau** nhưng không được trộn trong chuỗi thời gian.

### 8.2. Chọn định nghĩa nào cho báo cáo?

- Nếu muốn một con số **cho cả tháng lịch**, dùng **DAU trung bình tháng / MAU tháng**, ghi tháng và số ngày.
- Nếu theo dõi **mỗi ngày**, dùng **DAU ngày / rolling30 MAU**, không làm MAU tháng “đứng yên” suốt tháng rồi so ngày đầu với ngày cuối một cách thiếu nhất quán.
- Nếu cần đánh giá **nhịp hoạt động trong số người đang active**, thêm phân phối **active_days_per_MAU**, tỷ lệ nhóm dùng 1, 2–4, 5–9, ≥10 ngày.

Không dùng số “stickiness 20%” nếu không thể trả lời được **DAU nào, MAU nào, identity nào và khoảng thời gian nào**.

## 9. Khi nhịp sử dụng khác nhau, DAU/MAU dễ đánh lừa như thế nào?

### 9.1. Nhóm hàng tháng có thể làm đúng công việc dù stickiness thấp

Nếu 120 người cần xuất chứng từ **một lần mỗi 30 ngày** và tất cả hoàn thành đúng hạn trong một lần, dữ liệu có thể cho MAU=120 và \(\overline{DAU}=4\).

\[
DAU/MAU=\frac4{120}\approx3{,}33\%.
\]

**Không thể kết luận** nhóm đó “chỉ 3,33% người dùng hài lòng”. Muốn đánh giá chất lượng cần hỏi:

- Có bao nhiêu **kỳ quyết toán đến hạn**?
- Bao nhiêu kỳ được **hoàn thành đúng hạn**?
- Bao nhiêu người phải thực hiện lại vì lỗi?
- Có cần hỗ trợ thủ công?
- Tỷ lệ quay lại ở **tháng có nhu cầu kế tiếp** là bao nhiêu?

### 9.2. DAU/MAU tăng không nhất thiết là cải thiện

Một quy trình cũ buộc người dùng đăng nhập **10 ngày** để hoàn thành một nhiệm vụ tháng. Quy trình mới gộp thao tác thành **một lần** nhưng vẫn hoàn thành nhiệm vụ đúng hạn.

DAU/MAU có thể **giảm mạnh**, trong khi:

- Thời gian hoàn thành giảm.
- Số thao tác lỗi giảm.
- Giá trị đạt được không giảm.
- Mức hài lòng hoặc retention chu kỳ có thể tăng.

Đây là **tình huống minh họa riêng**, không dùng số liệu của ba nhóm ở mục 4 để chứng minh thay đổi nhân quả.

### 9.3. DAU/MAU thấp cũng có thể là dấu hiệu xấu

Ngược lại, nếu một hệ thống vận hành **phải** cập nhật mỗi ngày mà người dùng chỉ active một ngày trong tháng, mức thấp có thể thể hiện:

- Không đạt adoption.
- Thiếu thói quen sử dụng.
- Hệ thống không đáng tin.
- Người dùng chuyển sang bảng tính ngoài sản phẩm.
- Tracking thiếu event trên một nền tảng.

**Điểm phân biệt là tần suất giá trị được kỳ vọng**, không phải mức số học của tỷ lệ tự nó.

### 9.4. So sản phẩm cùng cadence trước khi so khác cadence

So sánh **cùng loại công việc** thường hữu ích hơn so sản phẩm khác mục đích:

| Loại sản phẩm / công việc | Nhịp nhu cầu | KPI nên đi kèm DAU/MAU |
| --- | --- | --- |
| Quản trị vận hành | Thường xuyên | % ngày có việc được xử lý đúng SLA, completion, crash |
| Báo cáo kinh doanh | Hàng tuần | % tuần có báo cáo đúng hạn, số kỳ được review |
| Quyết toán/chứng từ | Hàng tháng | % kỳ hoàn tất đúng hạn, tỷ lệ lỗi/hoàn tác |
| Đặt dịch vụ thỉnh thoảng | Theo sự kiện nhu cầu | Conversion khi có ý định đặt, tỷ lệ đặt thành công |
| Theo dõi dự án theo mùa | Theo chiến dịch | % milestone hoàn tất, retention theo mùa |

**DAU/MAU là một tín hiệu về nhịp tiếp xúc; KPI kết quả cần gắn với công việc thực sự.**

## 10. Cơ cấu người dùng có thể làm tổng DAU/MAU giảm khi DAU tăng

Đây là một hiệu ứng cơ cấu thường thấy khi sản phẩm mở rộng sang những use case ít dùng hơn.

Tình huống ban đầu trong bài:

- F: 120 MAU, DAU TB 72.
- W: 120 MAU, DAU TB 20.
- M: 120 MAU, DAU TB 4.

Tổng: **MAU 360, DAU TB 96, DAU/MAU 26,67%**.

Giả sử một **kịch bản riêng** có thêm 120 user nhóm M với nhịp vẫn **1 ngày/30 ngày**, không ai trong các nhóm cũ đổi hành vi.

Khi đó:

\[
MAU_{new}=120+120+240=\boxed{480}.
\]

\[
\overline{DAU}_{new}=72+20+8=\boxed{100}.
\]

\[
DAU/MAU_{new}=\frac{100}{480}
\approx\boxed{20{,}83\%}.
\]

| Chỉ số | Ban đầu | Khi tăng người dùng hàng tháng | Thay đổi |
| --- | ---: | ---: | ---: |
| MAU | 360 | 480 | **+120** |
| DAU trung bình | 96 | 100 | **+4** |
| DAU/MAU | 26,67% | 20,83% | **−5,83 pp** |
| Số ngày hoạt động / MAU ở mỗi nhóm | 18 / 5 / 1 | 18 / 5 / 1 | **Không đổi** |

Tỷ lệ gộp **giảm** trong khi **MAU tăng** và **DAU trung bình cũng tăng**. Nguyên nhân trong kịch bản minh họa chỉ là **tỷ trọng nhóm hàng tháng tăng**.

**Không gọi đây là churn hay suy giảm chất lượng nếu chưa phân tích theo nhóm.** Nếu chỉ trình bày đường DAU/MAU tổng giảm, lãnh đạo có thể tưởng người dùng cũ tương tác ít đi dù không ai giảm tần suất.

### 10.1. Một decomposition đơn giản

Khi các nhóm không trùng user, đặt:

\[
w_s=\frac{MAU_s}{\sum_j MAU_j},\qquad
r_s=\frac{\overline{DAU}_s}{MAU_s}.
\]

Khi đó:

\[
\boxed{r_{overall}=\sum_s w_s r_s.}
\]

Một thay đổi của \(r_{overall}\) có thể do:

1. **Within-segment change:** mỗi \(r_s\) đổi.
2. **Mix shift:** trọng số \(w_s\) đổi.
3. **Cả hai** cùng đổi.

Vì vậy một báo cáo tốt nên thể hiện **stickiness theo segment** và **segment MAU share**, không chỉ một con số tổng.

### 10.2. Python tính kịch bản thay đổi cơ cấu

~~~python
import pandas as pd
import numpy as np

mix = pd.DataFrame({
    "segment": [
        "Thuong_xuyen", "Gan_hang_tuan", "Hang_thang"
    ],
    "mau_before": [120, 120, 120],
    "mau_after": [120, 120, 240],
    "active_days": [18, 5, 1],
})

mix["avg_dau_before"] = (
    mix["mau_before"] * mix["active_days"] / 30
)
mix["avg_dau_after"] = (
    mix["mau_after"] * mix["active_days"] / 30
)

r_before = mix["avg_dau_before"].sum()/mix["mau_before"].sum()
r_after = mix["avg_dau_after"].sum()/mix["mau_after"].sum()

print(mix)
print("Before:", r_before)
print("After:", r_after)

assert np.isclose(mix["avg_dau_before"].sum(), 96)
assert np.isclose(mix["avg_dau_after"].sum(), 100)
assert np.isclose(r_before, 96/360)
assert np.isclose(r_after, 100/480)
assert r_after < r_before
~~~

Trong dữ liệu thực tế, các nhóm có thể **chồng lấp** hoặc người dùng **chuyển use case theo thời gian**. Nếu vậy, không thể cộng giản đơn các MAU nhóm để làm MAU tổng. Cần **phân khúc chính có quy tắc độc quyền** hoặc phương pháp phân rã khác được định nghĩa rõ.

## 11. Chọn KPI phù hợp với tần suất cơ hội tạo giá trị

Một KPI hành vi tốt nên phản ánh **cơ hội để người dùng cần sản phẩm**.

### 11.1. Opportunity-adjusted completion

Với một công việc theo lịch, đặt:

\[
CompletionRate
=
\frac{
\#\text{công việc đến hạn được hoàn thành hợp lệ trong SLA}
}{
\#\text{công việc đến hạn đủ điều kiện}
}.
\]

Ví dụ riêng: tháng có **120 công việc quyết toán đến hạn**, trong đó **108 hoàn thành đúng hạn**:

\[
CompletionRate=108/120=\boxed{90\%}.
\]

Đây là **tỷ lệ công việc**, không phải DAU/MAU. Cần xác minh một người có thể có nhiều công việc và một công việc có nhiều người tham gia hay không.

### 11.2. Weekly opportunity coverage

Một công việc rà soát chỉ phát sinh **mỗi tuần**:

\[
WeeklyTaskCoverage
=
\frac{
\#\text{user-week đủ điều kiện có hoàn tất tác vụ đúng hạn}
}{
\#\text{user-week có tác vụ đến hạn}
}.
\]

Nếu một người thuộc cohort được kỳ vọng hoàn thành 4 tuần và thực hiện đủ 4, đó là tín hiệu mạnh cho use case này dù chỉ đăng nhập bốn ngày trong tháng.

### 11.3. Engagement “đủ giá trị” thay vì càng nhiều ngày càng tốt

Có thể định nghĩa các tiêu chí:

- Đạt **first value** sau onboarding.
- Hoàn thành công việc cốt lõi với lỗi thấp.
- Quay lại **đúng khi nhu cầu tiếp theo phát sinh**.
- Khả năng hoàn thành trên một lần truy cập.
- Thời gian tới giá trị (*time to value*).
- Chỉ số hài lòng, hủy, khiếu nại hoặc chi phí hỗ trợ.

**Không tối ưu DAU bằng các thông báo gây phiền hay thao tác lặp vô ích** chỉ vì làm số ngày active tăng.

### 11.4. Không đánh đồng DAU/MAU, activation và retention

| Khái niệm | Câu hỏi | Cần dữ liệu gì? |
| --- | --- | --- |
| **Activation** | Người mới có đạt **giá trị đầu tiên**? | signup/first eligible, first value event, cửa sổ |
| **Engagement frequency** | Người active quay lại **bao nhiêu ngày**? | user-day, DAU/MAU, phân phối active days |
| **Retention** | Cohort có quay lại ở **chu kỳ kỳ vọng**? | cohort ngày bắt đầu, các kỳ sau, hành vi định nghĩa trước |
| **Task success** | Công việc có đạt kết quả mong muốn? | task due, completed, trạng thái hợp lệ, SLA |
| **Monetization** | Giá trị kinh tế tạo ra là bao nhiêu? | booking, doanh thu, contribution, hoàn/hủy |

Ví dụ đã sinh trong mục 5 **không có signup time hoặc bảng task due**, nên **không thể tính activation hoặc task completion rate** từ chính bộ event đó. Muốn đo các đại lượng này phải bổ sung bảng dữ liệu và định nghĩa tương ứng, không suy diễn từ con số DAU/MAU.

## 12. Retention phải ăn khớp với chu kỳ nhu cầu

### 12.1. Daily retention có thể không phù hợp với việc hàng tháng

Với sản phẩm có tác vụ hàng tháng, người dùng làm việc ngày 05/11 rồi quay lại 05/12 có thể **rất đúng nhu cầu**. Nếu chỉ nhìn “D1 retention” hoặc “D7 retention”, họ có thể bị đánh giá thấp.

Nên cân nhắc:

- **Next-cycle retention:** user có hoạt động giá trị trong kỳ nhu cầu tiếp theo không?
- **On-time repeat:** tác vụ tháng sau có hoàn thành trong thời hạn không?
- **Rolling 30-day/60-day retention** nếu phù hợp chu kỳ thật.
- **Cohort-based retention** từ ngày kích hoạt hoặc kỳ đầu hoàn thành.
- **Survival/recurrent-event analysis** cho nhu cầu thưa không đồng đều, với mô hình phù hợp.

### 12.2. Cửa sổ đo phải thống nhất với cơ hội

Nếu công việc chỉ đến hạn ngày cuối tháng, việc một người không active 20 ngày đầu **không tự là churn**.

Ngược lại, nếu người có nhiệm vụ mỗi ngày không active 20 ngày, điều đó có thể nghiêm trọng. Cùng **20 ngày vắng mặt** có ý nghĩa khác nhau khi cơ hội tạo giá trị khác nhau.

### 12.3. Cẩn thận với cohort chưa đủ mature

Giả sử báo cáo retention 30 ngày cho người đăng ký ngày 25/11 vào ngày 30/11. Người này **chưa có đủ 30 ngày theo dõi**. Nếu gán họ không retained là 0, tỷ lệ sẽ thấp giả.

Phải:

- Chọn cohort đã đủ cửa sổ.
- Báo số user/công việc eligible cho kỳ đánh giá.
- Xác định timezone và event lateness.
- Không dùng người chưa đủ maturity như những trường hợp “không quay lại”.

## 13. Bẫy do identity, tracking và định nghĩa active event

### 13.1. Device ID và user ID không thay thế nhau

Một người dùng cả điện thoại và máy tính bảng có thể có hai device IDs. Nếu đếm MAU theo device nhưng DAU theo user_id, **DAU/MAU sai đơn vị**.

Ngược lại, máy dùng chung có thể có nhiều người đăng nhập. Nếu dùng một device_id để đo unique users, nhiều người bị gộp một.

**Quy tắc:** cả DAU, WAU, MAU phải dùng **cùng một định nghĩa actor**, ví dụ authenticated user_id, với chính sách identity stitching nhất quán.

### 13.2. Log “app_open” khác log “value_action”

Giả sử một bản phát hành mới làm client gửi **heartbeat hàng giờ**. Nếu metric đổi từ value_action sang “bất kỳ event”, DAU có thể tăng **chỉ do instrumentation**, không do người dùng tạo thêm giá trị.

Tương tự:

- SDK thiếu event trên App làm App trông ít active hơn.
- Bot hoặc automation có thể phát nhiều event.
- Client retry làm số event tăng nhưng không nên tăng active user-day nếu dedup đúng.
- Event đến muộn có thể thay đổi DAU của ngày cũ sau khi dashboard đã công bố.

Mỗi metric nên có:

- **event_name allowlist**.
- Phiên bản schema và trạng thái event hợp lệ.
- Quy tắc bot/test traffic.
- Rule dedup theo event_id khi cần.
- Timezone và event_ts vs received_at.
- Chính sách sửa lịch sử, snapshot và điều kiện dữ liệu mature.

### 13.3. Sự kiện tự động có được tính active không?

Không có đáp án chung. Với nền tảng cung cấp **giá trị hoàn toàn tự động** mà người dùng không cần đăng nhập, một người nhận kết quả tự động có thể **được phục vụ tốt** dù DAU gần 0.

Vì thế có thể phải tách:

- **Human engagement:** hành động chủ động của người dùng.
- **Value delivered:** công việc tự động hoàn thành và được người dùng hưởng lợi.
- **Account outcome:** trạng thái công việc/booking được hoàn tất.
- **Operational health:** automation thành công, lỗi, latency.

Không ghi event tự động thành “user active” nếu định nghĩa DAU hướng tới **hành vi chủ động của người dùng**.

### 13.4. Account-level vs user-level engagement

Trong tài khoản tổ chức có 10 người, chỉ một quản trị viên cần đăng nhập hàng tháng để chốt hóa đơn:

- **Account active:** tài khoản vẫn nhận được giá trị.
- **User DAU/MAU:** thấp vì phần lớn thành viên không cần tương tác.
- **Booking/account:** có thể tăng mà user active days không tăng.

Đừng dùng user DAU/MAU để thay thế **account health**. Nếu quyết định kinh doanh ở cấp tài khoản, cần thêm **active account rate, account retention và task success**.

### 13.5. Quyền riêng tư và khả năng tái lập

Dữ liệu event cần tuân theo mục đích thu thập, chính sách đồng ý/quyền dữ liệu và thời gian lưu. **Không tự nối người dùng bằng device fingerprint** chỉ để DAU/MAU trông ổn định.

Nếu quy tắc identity resolver thay đổi, cần:

1. Gắn phiên bản vào metric.
2. Đối soát lại lịch sử khi hợp lệ.
3. Ghi rõ trước/sau là **thay đổi đo lường** hay hành vi thật.
4. Tránh so hai khoảng dùng identity unit khác nhau mà không cảnh báo.

## 14. Chuỗi thời gian: seasonality, ngày trong tuần và thời điểm đánh giá

### 14.1. Nhịp sử dụng tạo ra seasonality tự nhiên

Một công cụ kế toán có thể cao vào ngày cuối tháng; một công cụ quản lý ca cao vào ngày làm việc; một hệ thống đặt chỗ có thể tăng cuối tuần.

Nếu chỉ lấy DAU thứ Hai so với DAU Chủ nhật mà không xét lịch sử, có thể nhầm **seasonality** với một vấn đề tăng trưởng.

Những lát nên xem:

- Day of week (thứ trong tuần).
- Week of month, end-of-month.
- Holiday và kỳ cao điểm.
- Vòng đời cohort mới/quay lại.
- Công việc đã tới hạn hay chưa.
- Thiết bị, kênh và địa lý nếu dữ liệu đủ.

### 14.2. Một biểu đồ DAU/MAU gộp không thể thay phân tích phân phối

Hai sản phẩm cùng DAU/MAU=20% có thể khác hẳn:

- Sản phẩm A: mọi MAU dùng đúng 6 ngày/30 ngày.
- Sản phẩm B: một nhóm nhỏ dùng rất nhiều ngày, đa số dùng một lần.

Đẳng thức \(\overline K/30\) cho biết **trung bình**, không cho biết **độ lệch hay bất bình đẳng của phân phối**.

Nên xem:

- Median và P10/P90 **active_days_per_MAU**.
- Phân phối số ngày dùng: 1, 2–4, 5–9, 10–19, 20–30.
- Phân bố theo cohort/segment và thời kỳ.
- Tỷ lệ người có **chu kỳ sử dụng hợp với công việc**.

### 14.3. Ví dụ biểu đồ khám phá thích hợp

- **Line plot**: DAU và rolling MAU theo ngày, cùng với tỷ lệ.
- **Small multiples** theo phân khúc chính, y-axis nhất quán nếu cần so trực tiếp.
- **Histogram/ECDF** của số ngày active mỗi MAU.
- **Heatmap** activity theo day-of-week × week-of-month.
- **Cohort retention chart** theo chu kỳ nhu cầu.
- **Point-range** cho task success theo phân khúc nếu có độ bất định hợp lệ.

Nếu trình bày cho lãnh đạo, tiêu đề nên nêu giới hạn:

> “DAU/MAU khác biệt giữa nhóm thường xuyên và hàng tháng chủ yếu phản ánh nhịp công việc trong mô phỏng”.

Không dùng:

> “Nhóm hàng tháng kém trung thành gấp 18 lần”.

## 15. Python: trực quan hóa cadence và phân phối số ngày hoạt động

Code chạy **sau mục 5 và 6**, dùng Matplotlib và pandas. Nó tạo hai biểu đồ **riêng biệt**: một chart so nhóm và một biểu đồ phân phối, không dùng trục đôi dễ gây hiểu lầm.

~~~python
import matplotlib.pyplot as plt
import pandas as pd

order = ["Thuong_xuyen", "Gan_hang_tuan", "Hang_thang"]

plot_data = summary.loc[order].copy()
plot_data["stickiness_pct"] = 100*plot_data["stickiness"]

fig, ax = plt.subplots(figsize=(9, 4.8))

bars = ax.bar(
    plot_data.index,
    plot_data["stickiness_pct"],
)
ax.bar_label(
    bars, labels=[
        f"{value:.2f}%"
        for value in plot_data["stickiness_pct"]
    ],
    padding=3,
)

ax.set(
    title="Cùng 120 MAU mỗi nhóm, nhịp sử dụng tạo DAU/MAU khác nhau",
    ylabel="DAU trung bình tháng / MAU tháng (%)",
    xlabel="Nhóm công việc",
)
ax.set_ylim(0, 70)
ax.grid(axis="y", alpha=0.2)

fig.text(
    0.1, 0.01,
    "Dữ liệu giả lập | 01–30/11/2026 | "
    "value_action theo user_id UTC | "
    "Không đo mức hài lòng hoặc chất lượng",
    fontsize=8,
)

fig.tight_layout(rect=(0, 0.07, 1, 1))
plt.show()
~~~

### 15.1. Phân phối active days theo người dùng

~~~python
import matplotlib.pyplot as plt
import numpy as np

active_days_per_user = (
    nov.groupby(["segment", "user_id"])["event_date_utc"]
    .nunique()
    .rename("active_days")
    .reset_index()
)

assert len(active_days_per_user) == 360

expected_days = {
    "Thuong_xuyen": 18,
    "Gan_hang_tuan": 5,
    "Hang_thang": 1,
}

for name, days_expected in expected_days.items():
    segment_days = active_days_per_user.loc[
        active_days_per_user["segment"].eq(name),
        "active_days",
    ]
    assert segment_days.eq(days_expected).all()

fig, ax = plt.subplots(figsize=(9, 4.8))
bins = np.arange(0.5, 30.6, 1)

for segment in order:
    values = active_days_per_user.loc[
        active_days_per_user["segment"].eq(segment),
        "active_days",
    ]
    ax.hist(
        values, bins=bins, alpha=0.5,
        label=segment,
    )

ax.set(
    title="Số ngày value_action mỗi MAU, dữ liệu giả lập",
    xlabel="Số ngày hoạt động trong tháng (1–30)",
    ylabel="Số user_id",
)
ax.legend()
ax.grid(axis="y", alpha=0.2)

plt.tight_layout()
plt.show()
~~~

**Nhận xét về dữ liệu mô phỏng:** Histogram chỉ có ba vị trí **1, 5 và 18 ngày** vì mọi người trong cùng nhóm được giả định có cùng tần suất. Trong dữ liệu thật, mỗi nhóm sẽ thường có **phân phối rộng hơn**; không suy diễn sự đồng đều này cho người dùng thực.

## 16. SQL: DAU, MAU và rolling windows mà không đếm trùng event

Ví dụ dùng cú pháp **PostgreSQL** và một bảng nguồn giả định `analytics.events` với các trường:

- `user_id`.
- `event_id`.
- `event_ts` kiểu timestamptz.
- `event_name`.
- `is_test_user`.
- `analytics_allowed`.

Đây là SQL minh họa, **không có bảng sản xuất nào được truy cập trong bài**. Trong hệ thống thật, lọc đủ quyền dữ liệu, bot/test traffic và event hợp lệ phải theo policy chính thức.

### 16.1. Tạo bảng active user-day trước

~~~sql
-- PostgreSQL minh họa.
-- Cần đọc lịch sử từ 02/10 đến hết 30/11 cho rolling30
-- của toàn bộ tháng 11 (các cửa sổ sẽ không thiếu lịch sử).
WITH active_user_day AS (
    SELECT DISTINCT
        e.user_id,
        (e.event_ts AT TIME ZONE 'UTC')::date AS activity_date
    FROM analytics.events AS e
    WHERE e.event_ts >= TIMESTAMPTZ '2026-10-02 00:00:00+00'
      AND e.event_ts <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
      AND e.event_name = 'value_action'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
)
SELECT
    activity_date,
    COUNT(DISTINCT user_id) AS dau
FROM active_user_day
WHERE activity_date >= DATE '2026-11-01'
  AND activity_date <  DATE '2026-12-01'
GROUP BY activity_date
ORDER BY activity_date;
~~~

**Lưu ý** `SELECT DISTINCT user_id, activity_date` đảm bảo mỗi principal được đếm **một lần/ngày** dù có nhiều value_action. Nhưng nếu user_id bị thay đổi bất thường hoặc nhiều principal chia sẻ một user_id, cần kiểm tra identity ở nguồn trước khi tin kết quả.

### 16.2. Calendar-month MAU và DAU trung bình tháng

~~~sql
WITH active_user_day AS (
    SELECT DISTINCT
        e.user_id,
        (e.event_ts AT TIME ZONE 'UTC')::date AS activity_date
    FROM analytics.events AS e
    WHERE e.event_ts >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND e.event_ts <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
      AND e.event_name = 'value_action'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
),
daily AS (
    SELECT activity_date, COUNT(*) AS dau
    FROM active_user_day
    GROUP BY activity_date
),
month_summary AS (
    SELECT COUNT(DISTINCT user_id) AS mau
    FROM active_user_day
),
calendar_days AS (
    SELECT gs::date AS activity_date
    FROM generate_series(
        DATE '2026-11-01',
        DATE '2026-11-30',
        INTERVAL '1 day'
    ) AS gs
)
SELECT
    AVG(COALESCE(d.dau, 0)) AS avg_dau_month,
    ms.mau,
    AVG(COALESCE(d.dau, 0)) / NULLIF(ms.mau, 0)
        AS avg_dau_over_calendar_mau
FROM calendar_days AS cal
LEFT JOIN daily AS d
  ON cal.activity_date = d.activity_date
CROSS JOIN month_summary AS ms
GROUP BY ms.mau;
~~~

**Vì sao có calendar_days?** Nếu một ngày không có người dùng active, `GROUP BY` trên event sẽ **không sinh dòng cho ngày đó**. Tính trung bình trên các ngày “có event” sẽ làm DAU trung bình **cao giả**. Cần tạo đủ số ngày calendar và điền DAU=0 cho ngày không có hoạt động.

### 16.3. Rolling DAU, WAU và MAU tại từng ngày

~~~sql
WITH active_user_day AS (
    SELECT DISTINCT
        e.user_id,
        (e.event_ts AT TIME ZONE 'UTC')::date AS activity_date
    FROM analytics.events AS e
    WHERE e.event_ts >= TIMESTAMPTZ '2026-10-02 00:00:00+00'
      AND e.event_ts <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
      AND e.event_name = 'value_action'
      AND e.user_id IS NOT NULL
      AND e.analytics_allowed IS TRUE
      AND e.is_test_user IS FALSE
),
days AS (
    SELECT gs::date AS asof_date
    FROM generate_series(
        DATE '2026-11-01',
        DATE '2026-11-30',
        INTERVAL '1 day'
    ) AS gs
)
SELECT
    d.asof_date,
    COUNT(DISTINCT a.user_id) FILTER (
        WHERE a.activity_date = d.asof_date
    ) AS dau,
    COUNT(DISTINCT a.user_id) FILTER (
        WHERE a.activity_date >= d.asof_date - 6
    ) AS wau_7,
    COUNT(DISTINCT a.user_id) AS mau_30
FROM days AS d
LEFT JOIN active_user_day AS a
  ON a.activity_date BETWEEN d.asof_date - 29
                         AND d.asof_date
GROUP BY d.asof_date
ORDER BY d.asof_date;
~~~

Trong bộ dữ liệu mô phỏng, truy vấn tương đương phải cho **DAU=96, WAU=268, MAU=360** trên từng ngày tháng 11 khi event đầy đủ và identity đúng.

**Lưu ý kỹ thuật:**

- Tính rolling DISTINCT user_id trên event ngày, **không cộng 7 DAU để gọi WAU**.
- Một user có nhiều ngày hoạt động vẫn chỉ đếm một lần trong WAU/MAU.
- Không dùng **rolling sum of daily distinct counts** để thay rolling distinct users.
- SQL dùng `UTC` theo hợp đồng của bài; nếu đổi timezone cần định nghĩa lại mọi ngày/calendar.
- Với hệ dữ liệu lớn, cần tối ưu bằng bảng user-day, partition và công cụ approximate distinct có báo sai số nếu phù hợp.

## 17. R: tự tạo 60 ngày và kiểm tra DAU/MAU

Khối **base R** sau độc lập với Python và không cần tệp. R và Python cùng tạo **dữ liệu xác định**, nên phải trùng **counts** mặc dù thứ tự dòng có thể khác.

~~~r
origin <- as.Date("2026-10-02")

segments <- data.frame(
  segment = c("Thuong_xuyen", "Gan_hang_tuan", "Hang_thang"),
  prefix = c("F", "W", "M"),
  n_users = c(120L, 120L, 120L),
  n_days = c(18L, 5L, 1L),
  step = c(7L, 6L, 0L),
  stringsAsFactors = FALSE
)

rows <- list()

for (s in seq_len(nrow(segments))) {
  for (i in seq_len(segments$n_users[s])) {
    offset <- (i-1L) %% 30L
    n_days <- segments$n_days[s]
    step <- segments$step[s]

    for (month_block in 0:1) {
      days_in_block <- (offset + step*(0:(n_days-1L))) %% 30L
      day_index <- month_block*30L + days_in_block

      rows[[length(rows)+1L]] <- data.frame(
        user_id = sprintf(
          "%s%03d", segments$prefix[s], i
        ),
        segment = segments$segment[s],
        event_date = origin + day_index,
        event_name = "value_action",
        stringsAsFactors = FALSE
      )
    }
  }
}

events <- do.call(rbind, rows)
row.names(events) <- NULL

stopifnot(
  nrow(events) == 5760,
  length(unique(events$user_id)) == 360,
  !any(duplicated(events[c("user_id", "event_date")])),
  all(events$event_name == "value_action")
)

nov <- subset(
  events,
  event_date >= as.Date("2026-11-01") &
  event_date <  as.Date("2026-12-01")
)

stopifnot(
  nrow(nov) == 2880,
  length(unique(nov$user_id)) == 360,
  length(unique(nov$event_date)) == 30
)

daily <- aggregate(
  user_id ~ segment + event_date,
  data = nov,
  FUN = function(x) length(unique(x))
)
names(daily)[names(daily)=="user_id"] <- "dau"

mean_dau <- aggregate(
  dau ~ segment, data=daily, FUN=mean
)

mau <- aggregate(
  user_id ~ segment, data=nov,
  FUN = function(x) length(unique(x))
)
names(mau)[names(mau)=="user_id"] <- "mau"

summary <- merge(mean_dau, mau, by="segment")
summary$stickiness <- summary$dau / summary$mau
summary$active_days_per_mau <- 30*summary$stickiness

print(summary)

stopifnot(
  summary$dau[summary$segment=="Thuong_xuyen"] == 72,
  summary$dau[summary$segment=="Gan_hang_tuan"] == 20,
  summary$dau[summary$segment=="Hang_thang"] == 4,
  all(summary$mau == 120),
  isTRUE(all.equal(sum(summary$dau), 96))
)
~~~

### 17.1. R tính rolling DAU, WAU, MAU

~~~r
days <- seq.Date(
  as.Date("2026-11-01"),
  as.Date("2026-11-30"),
  by = "day"
)

rolling_rows <- list()

for (j in seq_along(days)) {
  day <- days[j]

  u_d <- unique(
    events$user_id[events$event_date == day]
  )
  u_7 <- unique(
    events$user_id[
      events$event_date >= day-6 &
      events$event_date <= day
    ]
  )
  u_30 <- unique(
    events$user_id[
      events$event_date >= day-29 &
      events$event_date <= day
    ]
  )

  rolling_rows[[j]] <- data.frame(
    day=day,
    dau=length(u_d),
    wau_7=length(u_7),
    mau_30=length(u_30)
  )
}

rolling <- do.call(rbind, rolling_rows)
rolling$dau_mau_30 <- rolling$dau/rolling$mau_30

print(head(rolling))

stopifnot(
  nrow(rolling) == 30,
  all(rolling$dau == 96),
  all(rolling$wau_7 == 268),
  all(rolling$mau_30 == 360),
  isTRUE(all.equal(unique(rolling$dau_mau_30), 96/360))
)
~~~

### 17.2. R minh họa tỷ lệ theo nhóm

~~~r
summary <- summary[order(match(
  summary$segment,
  c("Thuong_xuyen", "Gan_hang_tuan", "Hang_thang")
)), ]

barplot(
  100*summary$stickiness,
  names.arg=c("Thường xuyên", "Gần hàng tuần", "Hàng tháng"),
  ylim=c(0,70),
  ylab="DAU trung bình / MAU tháng (%)",
  main="Cùng 120 MAU/nhóm, khác nhịp sử dụng",
  col=c("#0072B2", "#009E73", "#E69F00")
)

mtext(
  "Dữ liệu giả lập; không phải xếp hạng chất lượng",
  side=1, line=4, cex=0.8
)
~~~

**Không suy ra câu chuyện nhân quả từ các chart này:** code đã đặt sẵn mỗi người nhóm F active 18 ngày, W 5 ngày, M 1 ngày. Biểu đồ chỉ trình bày **hệ quả của giả định đã tạo dữ liệu**.

## 18. DAU/MAU làm KPI A/B test: cần thận trọng với mẫu số

DAU/MAU có thể là **diagnostic metric**, nhưng việc dùng nó làm **primary A/B metric** cần suy nghĩ kỹ.

### 18.1. Tỷ lệ của những người đã active có thể bị thay đổi thành phần

Nếu treatment khiến nhiều người ít dùng lần đầu trở thành MAU, mẫu số MAU tăng. Ngay cả khi DAU cũng tăng, **DAU/MAU có thể giảm** vì phần người mới sử dụng ít ngày.

Ngược lại, nếu treatment khiến những người chỉ ghé một lần rời đi, DAU/MAU trong số MAU còn lại có thể **tăng**, trong khi số người được phục vụ hoặc retention giảm.

Vì vậy:

> “Treatment tăng DAU/MAU” không tự đồng nghĩa “treatment tăng mức tương tác hữu ích của toàn bộ người dùng được randomize”.

### 18.2. Chốt estimand và đơn vị randomization

Một thiết kế tốt cần nêu:

- Randomization unit là **user_id, account_id hay cluster_id**?
- Population là **người đủ điều kiện trước assignment** hay chỉ những MAU phát sinh sau assignment?
- Outcome là **active days trong 30 ngày** hay một ratio của hai tập sau treatment?
- Cửa sổ theo dõi có đủ 30 ngày sau t0 cho tất cả cohort không?
- Có spillover giữa các tài khoản/nhóm không?

Một outcome dễ diễn giải ở cấp user:

\[
Y_i=\text{số ngày có value_action trong 30 ngày sau t0}.
\]

Sau đó so **mean \(Y_i\)** giữa treatment và control **trên toàn bộ đơn vị được randomize hợp lệ**, bao gồm những người có **0 ngày active**. Đó là một đại lượng khác với DAU/MAU của **tập MAU hậu can thiệp**, nhưng thường giúp tránh điều kiện hóa trên “đã active” sau randomization.

Nếu nghiệp vụ cần đo **task completion**, tốt hơn chọn outcome ở cấp công việc hoặc đơn vị được gán và guardrail phù hợp.

### 18.3. Sai số chuẩn cần theo thiết kế

Nếu một user có 30 dòng user-day, **không coi 30 dòng là 30 người độc lập**. Khi randomize theo user, variance nên phản ánh **user-level dependence**; khi randomize theo account, phải xét clustering theo account và cross-account exposure.

Không chạy t-test trên từng event rồi công bố p-value rất nhỏ như có hàng triệu người độc lập.

### 18.4. Không thay cửa sổ vì treatment có kết quả thuận lợi

Vì DAU/MAU phụ thuộc 7/30 ngày và maturity, thay đổi cửa sổ sau khi xem dữ liệu có thể tạo **selection/multiple-testing bias**. Chốt trước:

- Trạng thái đủ điều kiện.
- Loại event active.
- Cửa sổ đo.
- Phân khúc cadence.
- Primary metric và guardrails.
- Quy tắc interim monitoring.

Nếu thiếu 30 ngày maturity, không gán user “chưa active trở lại” thành churn khi họ chưa tới chu kỳ nhu cầu.

## 19. Mẫu dashboard và cách kể chuyện đúng cho người ra quyết định

Một dashboard nên có **hai lớp**.

### 19.1. Lớp tóm tắt

- **MAU, DAU trung bình, DAU/MAU** có ghi rõ cửa sổ và identity.
- **Số ngày active trung bình trên mỗi MAU**.
- **Tỷ lệ người active theo nhịp nhu cầu**: thường xuyên / gần tuần / hàng tháng.
- **Task success** hoặc kết quả tương xứng với từng nhịp.
- **Dữ liệu có đủ maturity/coverage không?**

### 19.2. Lớp chẩn đoán

- DAU/rolling MAU theo ngày.
- DAU/MAU từng phân khúc và biến động cohort mix.
- Phân phối active days/user.
- WAU/MAU và next-cycle retention.
- Theo dõi event logging, phiên bản schema, device/identity, bot traffic.
- Dữ liệu missing hoặc thay đổi định nghĩa có thể gây đứt chuỗi.

### 19.3. Mẫu báo cáo cho ví dụ 360 người

> “Trong bộ dữ liệu giả lập tháng 11/2026, có 360 user_id thực hiện ít nhất một value_action. DAU trung bình là 96 và DAU trung bình/MAU tháng đạt 26,67%, tương đương 8 ngày active trung bình trên mỗi MAU trong tháng 30 ngày. Tuy nhiên, ba nhóm nhu cầu có nhịp sử dụng rất khác nhau: thường xuyên 60,00% (18 ngày), gần hàng tuần 16,67% (5 ngày) và hàng tháng 3,33% (1 ngày). Đây là khác biệt tần suất được đặt vào dữ liệu mô phỏng, **không phải xếp hạng giá trị**. Để đánh giá chất lượng sử dụng, cần thêm tỷ lệ hoàn thành tác vụ đúng hạn, retention đúng chu kỳ nhu cầu và kiểm tra chất lượng tracking trước khi đề xuất can thiệp.”

### 19.4. Checklist khi một người nói “DAU/MAU giảm”

| Câu hỏi kiểm tra | Điều cần xác minh |
| --- | --- |
| **DAU loại nào?** | Một ngày, DAU trung bình tháng hay moving average? |
| **MAU loại nào?** | Rolling30 hay calendar month 28–31 ngày? |
| **Cùng actor?** | user_id, device_id hay account_id? |
| **Cùng active event?** | value_action hay app_open/heartbeat? |
| **Có đủ lịch sử?** | Rolling30 ngày đầu tháng có dữ liệu 29 ngày trước? |
| **Cơ cấu nhóm đổi?** | Nhóm hàng tháng chiếm MAU lớn hơn không? |
| **Seasonality?** | Ngày nghỉ, cuối tháng, chu kỳ nghiệp vụ? |
| **User mới/mất?** | Activation, cohort maturity, reactivation, churn? |
| **Tracking đổi?** | Schema, SDK, consent, event lateness, ID reset? |
| **Nhiệm vụ có hoàn thành?** | Task success và chất lượng dịch vụ? |
| **Có chứng cứ nhân quả?** | Experiment/quasi-experiment hợp lệ hay chỉ tương quan? |

Khi trả lời các câu hỏi đó, DAU/MAU mới trở thành **một tín hiệu diễn giải được** thay vì một con số tự nó ra quyết định.

## 20. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Gọi DAU/MAU là “% user quay lại ngày mai” | Ratio không đo xác suất chuyển ngày | Dùng retention theo cohort/time |
| So sản phẩm hàng tháng với sản phẩm hằng ngày như cùng chuẩn | Tần suất nhu cầu khác | So theo cadence + task success |
| Dùng DAU cuối tháng chia MAU nhưng ghi “DAU trung bình / MAU” | Hai công thức khác | Ghi rõ numerator/time window |
| Lấy trung bình tỷ số rolling gọi tỷ số của trung bình | Trung bình của thương khác thương của trung bình | Công bố công thức và đối soát |
| Cộng 7 DAU thành WAU | Người active nhiều ngày bị đếm trùng | Count distinct user trên 7 ngày |
| Cộng MAU nhóm chồng lấp làm MAU tổng | Một user có nhiều phân hệ | Union distinct user_id |
| Quên MAU=0 | Chia cho 0, KPI sai | NULL/not applicable, cảnh báo |
| Dùng user_id làm DAU, account_id làm MAU | Sai grain | Cùng principal/actor definition |
| Đếm mọi heartbeat là active | Tăng do instrumentation | Value_action allowlist |
| Không loại bot/test khi metric định nghĩa user thật | Tăng MAU/DAU ảo | Filter theo policy |
| Chỉ có dữ liệu từ đầu tháng rồi tính rolling30 | Denominator thấp giả | Đọc đủ lịch sử |
| So tháng 2 với tháng 3 không xét số ngày | DAU/MAU phụ thuộc D | Chuẩn hóa và ghi calendar length |
| Chuyển timezone giữa kỳ | Một event đổi ngày | Giữ timezone nhất quán |
| Tính 30-day retention khi cohort mới có 5 ngày | Immature cohort | Chờ đủ follow-up |
| DAU/MAU giảm rồi gọi churn tăng | Mix shift có thể thay đổi ratio | Theo dõi cohort, mix, retention |
| DAU/MAU tăng rồi gọi sản phẩm tốt hơn | Có thể do nhiều lần retry hoặc người dùng rời đi | Task success, latency, guardrail |
| Vẽ tổng stickiness không theo nhóm | Che nhịp sử dụng khác nhau | Theo cadence và MAU share |
| Không báo số MAU khi tỷ lệ nhỏ | Rate nhỏ với n nhỏ dễ gây hiểu lầm | Luôn báo numerator/denominator |
| Tự kết luận tác động từ biểu đồ trước/sau | Confounding và time trend | Thiết kế nhận dạng |
| Dùng DAU/MAU của MAU hậu treatment làm primary ITT | Denominator là biến hậu phân bổ | Định nghĩa outcome theo randomized unit |
| Coi user-day là đơn vị độc lập khi tính SE | Phụ thuộc cùng user | Phương pháp inference ở đúng unit |
| Tối ưu login frequency bất kể mục tiêu | Khuyến khích thao tác vô ích | Task success/time-to-value |
| Thay định nghĩa active không đánh dấu version | Mất khả năng so trend | Metric contract + version |
| Không phân biệt MAU toàn kỳ với rolling MAU | So sai cửa sổ | Ghi rõ cửa sổ và công thức |

## 21. Bài tập thực hành

Các bài tập sử dụng **dữ liệu giả lập 360 người trong mục 4–7** trừ khi nêu rõ **tình huống độc lập**. Không cộng số liệu của các tình huống độc lập vào bộ dữ liệu chính.

### Bài 1 — Định nghĩa đơn vị

Một người mở app ba lần và thực hiện năm value_action trong cùng ngày.

1. Người đó đóng góp mấy vào DAU theo user_id?
2. Người đó đóng góp mấy vào số event?
3. Khi nào `app_open` không nên là định nghĩa active?

### Bài 2 — Công thức MAU

Phân biệt MAU tháng lịch 11/2026 với rolling MAU 30 ngày tại 15/11. Hai cửa sổ bắt đầu và kết thúc ngày nào?

### Bài 3 — Chứng minh công thức stickiness

Với tháng D ngày, mỗi MAU có \(K_u\) ngày active. Chứng minh:

\[
\overline{DAU}/MAU=\overline K/D.
\]

Nêu điều kiện về user_id và active event.

### Bài 4 — Ba phân khúc

Mỗi nhóm có 120 MAU; F dùng 18 ngày, W dùng 5 ngày, M dùng 1 ngày trên 30 ngày.

Tính user-days, DAU trung bình và DAU/MAU từng nhóm. Vì sao không được gọi M là nhóm có chất lượng kém nhất?

### Bài 5 — Kết quả toàn nền tảng

Tính MAU, tổng user-days, DAU trung bình và DAU/MAU cho ba nhóm không trùng nhau. Tại sao không thể cộng MAU nếu các nhóm chồng lấp user?

### Bài 6 — Rolling WAU

Trong dữ liệu chính, mỗi ngày F có 72 DAU, W có 20, M có 4; rolling 7 ngày tương ứng 120, 120, 28 user. Tính tổng WAU, DAU/WAU và WAU/MAU nếu MAU rolling30=360.

### Bài 7 — Ba loại DAU/MAU

Trong **tình huống độc lập** 30 ngày, ngày 1 có 10 user, ngày 2 có 20 user hoàn toàn mới, ngày 3–30 không ai hoạt động, không có dữ liệu trước đó.

Tính:

1. DAU trung bình tháng / MAU tháng.
2. DAU ngày 30 / MAU tháng.
3. Trung bình 30 tỷ số DAU ngày / rolling30 MAU.

### Bài 8 — Số ngày tháng khác nhau

Một MAU dùng đúng 2 ngày trong tháng **28 ngày** và cũng dùng 2 ngày trong tháng **31 ngày**, nếu mọi MAU có cùng hành vi ấy. Tính stickiness theo từng tháng. Có thay đổi hành vi không?

### Bài 9 — Tác động thay đổi cơ cấu

Giữ nguyên nhóm F120, W120, tăng nhóm M từ 120 lên 240 user, cùng nhịp 1 ngày/30 ngày. Tính MAU, DAU trung bình, stickiness và giải thích vì sao stickiness giảm dù DAU tăng.

### Bài 10 — Hoàn thành công việc theo cơ hội

Một hệ thống quyết toán có 120 công việc đến hạn, 108 hoàn thành đúng hạn. Tính completion rate. Vì sao đây không phải DAU/MAU?

### Bài 11 — Đánh giá activation và retention

Nhóm M chỉ dùng một lần/30 ngày. Một người trở lại vào chu kỳ kế tiếp và hoàn tất chứng từ nhưng không active ngày kế tiếp. Điều này cho biết gì về D1 retention, next-cycle retention và task success? Có đủ dữ liệu từ bộ event ở mục 5 để tính các chỉ số đó không?

### Bài 12 — Chọn chỉ số chính

Đề xuất một metric chính và hai guardrails cho từng sản phẩm:

1. Công cụ vận hành mỗi ngày.
2. Báo cáo gần hàng tuần.
3. Quyết toán hàng tháng.

Giải thích tại sao DAU/MAU có thể là metric hỗ trợ thay vì mục tiêu duy nhất.

### Bài 13 — Tại sao MAU có thể tăng khi stickiness giảm?

Một nhóm khuyến nghị dừng chiến dịch thu hút người dùng hàng tháng vì DAU/MAU gộp giảm từ 26,67% xuống 20,83%. Hãy nêu ít nhất ba kiểm tra trước khi quyết định.

### Bài 14 — Python end-to-end

Chạy các mã mục 5–7:

1. Tạo **5.760 event** qua 60 ngày.
2. Lấy 2.880 event tháng 11 và đối soát 360 user.
3. Tính MAU, DAU trung bình và DAU/MAU theo ba nhóm.
4. Tính rolling DAU, WAU, MAU cho mỗi ngày tháng 11.
5. Kiểm tra 30 ngày đều có tổng **96/268/360**.

### Bài 15 — R end-to-end

Chạy mã mục 17. Đối soát số user, event, nhóm và tỷ lệ. Vì sao không cần set.seed trong ví dụ này?

### Bài 16 — SQL rolling distinct

Một analyst tính WAU bằng tổng DAU của 7 ngày. Vì sao sai nếu một user hoạt động cả 7 ngày? Hãy viết logic đúng bằng distinct user_id trong khoảng ngày.

### Bài 17 — Data quality

Dashboard DAU/MAU bất ngờ tăng từ 20% lên 42% ngay sau thay SDK. Đề xuất sáu kiểm tra để phân biệt thay đổi hành vi với thay đổi tracking/identity.

### Bài 18 — A/B test

Một thử nghiệm randomize theo user_id, nhưng analyst chỉ lấy những user có MAU sau assignment rồi so DAU/MAU giữa hai arm.

Vì sao điều kiện hóa trên MAU sau treatment có thể gây sai? Đề xuất một outcome theo user trên 30 ngày thích hợp hơn.

### Bài 19 — Phân phối bị che bởi trung bình

Hai nhóm có cùng DAU/MAU=20% trên tháng 30 ngày. Một nhóm mọi MAU active 6 ngày; nhóm khác có người active 1 ngày và người active nhiều ngày. Nêu hai biểu đồ và một thước đo bổ sung để phân biệt cấu trúc.

### Bài 20 — Viết kết luận kinh doanh

Viết 5–7 câu trả lời câu hỏi của lãnh đạo:

> “Tại sao nhóm quyết toán chỉ có DAU/MAU 3,33%? Có nên tăng thông báo hằng ngày để kéo chỉ số lên 20%?”

Câu trả lời phải có định nghĩa, nhịp nhu cầu, hạn chế, một KPI theo cơ hội và cách xác nhận giá trị.

### Gợi ý tự đối chiếu

1. **Bài 1:** User đóng góp **1 DAU**, **5 value_action events**; app_open không tự đo giá trị nếu chỉ là mở app/heartbeat hoặc hoạt động không liên quan nhiệm vụ.
2. **Bài 2:** Calendar MAU tháng 11: **01–30/11/2026**. Rolling30 tại **15/11/2026**: **17/10–15/11/2026**, tính cả hai đầu.
3. **Bài 3:** Đổi thứ tự tổng: \(\sum_d DAU_d=\sum_{u\in MAU}K_u\). Chia cho D và MAU suy ra công thức. Yêu cầu cùng định nghĩa user_id/active event, đúng D ngày và không trùng user-day.
4. **Bài 4:** F: **2.160 user-days, DAU 72, 60%**. W: **600, DAU 20, 16,67%**. M: **120, DAU 4, 3,33%**. Tỷ lệ phản ánh nhịp, không đo task success/hài lòng.
5. **Bài 5:** MAU **360**, user-days **2.880**, DAU trung bình **96**, stickiness **96/360=26,67%**. Nếu user thuộc nhiều nhóm, tổng MAU từng nhóm đếm trùng.
6. **Bài 6:** WAU **120+120+28=268**. DAU tổng **96**; DAU/WAU **96/268≈35,82%**; WAU/MAU **268/360≈74,44%**.
7. **Bài 7:** DAU trung bình **1**, MAU **30**, tỷ lệ **3,33%**. DAU cuối **0**, tỷ lệ **0%**. Trung bình daily rolling ratios \(=(100\%+66,67\%)/30\approx\mathbf{5,56\%}\).
8. **Bài 8:** Tháng 28 ngày: \(2/28\approx7,14\%\). Tháng 31 ngày: \(2/31\approx6,45\%\). **Không đổi số ngày hoạt động**, chỉ đổi độ dài tháng.
9. **Bài 9:** MAU **480**, DAU trung bình **100**, DAU/MAU **20,83%**. Giảm tỷ trọng nhóm sử dụng thường xuyên trong MAU gộp, không phải hành vi mỗi nhóm giảm.
10. **Bài 10:** \(108/120=\mathbf{90\%}\). Đây là **% công việc đến hạn thành công**, khác **% ngày active của người dùng**.
11. **Bài 11:** D1 retention có thể bằng 0 mà next-cycle retention và task success cao. Bộ event chính chưa có **task due, signup/first value**, và chỉ mô phỏng hai chu kỳ; không đủ tính mọi metric này theo định nghĩa nghiệp vụ.
12. **Bài 12:** Gợi ý: vận hành dùng **% công việc đúng SLA**, guardrails crash/error; báo cáo tuần dùng **% tuần có review đúng hạn**, guardrails lỗi số liệu/latency; quyết toán dùng **% kỳ hoàn tất đúng hạn**, guardrails tỷ lệ chứng từ sai và thời gian hỗ trợ. DAU/MAU chỉ hỗ trợ đọc nhịp.
13. **Bài 13:** Kiểm tra **MAU share/cadence mix**, **DAU và MAU tuyệt đối**, **within-segment active days**, task completion/retention và instrumentation, chi phí thu hút; không dừng chiến dịch chỉ từ ratio gộp.
14. **Bài 14:** Event 60 ngày **5.760**; tháng 11 **2.880**, **360** user; F **72/120=60%**, W **20/120=16,67%**, M **4/120=3,33%**; rolling tổng **96 DAU, 268 WAU, 360 MAU** mỗi ngày.
15. **Bài 15:** R sinh dữ liệu theo quy tắc offset/modulo **xác định**, không có random sampling nên **không cần seed**; kết quả bằng các count ở bảng.
16. **Bài 16:** Một user hoạt động 7 ngày sẽ bị cộng 7 lần nếu sum DAU. Phải đếm `COUNT(DISTINCT user_id)` trên `activity_date BETWEEN day-6 AND day`.
17. **Bài 17:** Kiểm tra event-name allowlist, schema/SDK, bot/test traffic, device vs user ID, consent state, timezone, event_ts/received_at lag, dedup user-day, MAU denominator và lịch sử rolling, cơ cấu nhóm.
18. **Bài 18:** MAU sau assignment là biến hậu treatment; lọc mẫu theo nó thay đổi quần thể, có thể gây selection. Dùng **số ngày value_action trong 30 ngày trên mỗi user đã randomize**, gồm cả 0 ngày, hoặc task success trên đơn vị phù hợp.
19. **Bài 19:** Histogram hoặc ECDF **active_days_per_MAU**, cohort/segment small multiples; thêm **median, P90 hoặc tỷ lệ chỉ hoạt động một ngày** để xem độ phân tán.
20. **Bài 20:** “DAU/MAU tháng của nhóm quyết toán được hiểu là DAU trung bình tháng chia MAU tháng, với active event có ý nghĩa. Nhóm này có một công việc theo chu kỳ tháng nên 3,33% tương đương một ngày hoạt động mỗi MAU trên tháng 30 ngày; không tự cho thấy ít giá trị. Tăng thông báo hằng ngày có thể làm nhiều lần mở app hơn nhưng không tăng số kỳ quyết toán hoàn thành. Nên theo dõi **tỷ lệ chứng từ đúng hạn, lỗi và nỗ lực thực hiện**, cùng next-cycle retention. Kiểm tra tracking và giả thuyết sản phẩm trước khi can thiệp; nếu thử nghiệm thông báo, bảo vệ guardrails về phiền nhiễu, hủy thông báo và task success.”

## Kết luận

**DAU/MAU là một tỷ lệ về số ngày người dùng hoạt động, không phải điểm số chất lượng chung cho mọi sản phẩm.** Với một tháng D ngày và định nghĩa active thống nhất, **DAU trung bình/MAU = số ngày active trung bình của mỗi MAU chia cho D**. Vì vậy, các use case cần thao tác 18 ngày, 5 ngày hoặc 1 ngày trong tháng 30 ngày tự nhiên tạo stickiness **60%, 16,67% và 3,33%**, dù cùng có 120 MAU.

Đối với DATA_ANALYTICS, hãy bắt đầu từ **nhịp nhu cầu, đơn vị định danh, active event và cửa sổ đo**; tách **within-segment behavior** khỏi **mix shift**; xem cả **DAU, WAU, MAU, active days distribution, activation, retention theo chu kỳ và task success**. Python, R và SQL giúp đối soát các phép đếm, nhưng không thay thế hiểu biết sản phẩm và thiết kế suy luận. Một tỷ lệ thấp không luôn xấu, một tỷ lệ tăng không luôn tốt; chỉ khi gắn số liệu với **cơ hội tạo giá trị và mục tiêu kinh doanh** mới có thể đưa ra **khuyến nghị kinh doanh có căn cứ**.
