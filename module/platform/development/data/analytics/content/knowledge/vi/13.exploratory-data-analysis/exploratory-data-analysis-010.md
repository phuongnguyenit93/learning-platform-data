# Kết hợp bảng và biểu đồ để kiểm chứng phát hiện

## 1. Từ một hình ảnh đáng chú ý đến một phát hiện có thể kiểm tra

Trong **khám phá dữ liệu (Exploratory Data Analysis – EDA)**, biểu đồ rất hữu ích để nhìn nhanh xu hướng, khác biệt giữa nhóm, phân phối, điểm bất thường và các mối liên hệ. Nhưng **thấy một hình dạng trên biểu đồ chưa đủ để khẳng định có một phát hiện kinh doanh**. Biểu đồ có thể chịu ảnh hưởng bởi cách tính mẫu số, độ rộng khoảng thời gian, dữ liệu thiếu, nhóm bị gộp, thang trục hoặc vài quan sát cực trị.

**Bảng số liệu** giúp kiểm chứng điều biểu đồ gợi ý: đọc chính xác số lượng, tử số, mẫu số, đơn vị, mức độ thiếu, quy mô của từng nhóm và số liệu trước/sau biến đổi. Kết hợp cả hai giúp analyst tránh hai thái cực:

- Chỉ nhìn bảng dài, bỏ lỡ mẫu hình hoặc sự thay đổi về cấu trúc.
- Chỉ nhìn đường/cột đẹp, đưa ra diễn giải không được hỗ trợ bởi dữ liệu gốc.

Ví dụ, biểu đồ tỷ lệ hoàn tất checkout toàn nền tảng có thể giảm từ **26% xuống 25%**, khiến quản lý nghĩ trải nghiệm sản phẩm xấu đi. Nhưng khi xem bảng theo kênh, tỷ lệ của **cả App và Web đều tăng**; tỷ lệ chung giảm vì cơ cấu lưu lượng thay đổi. Một biểu đồ duy nhất khó thể hiện đầy đủ câu chuyện ấy.

Mục tiêu của bài học là xây **chu trình kiểm chứng có thể tái lập**: đặt câu hỏi → dựng bảng kiểm soát → trực quan hóa → phát hiện dấu hiệu → quay lại bảng phân rã → kiểm tra giả thuyết thay thế → kết luận đúng mức độ chắc chắn. Kỹ năng này phục vụ phân khúc, kiểm định giả thuyết, phân tích thử nghiệm, dự báo và khuyến nghị kinh doanh có căn cứ trong **Data Analytics**.

Sau bài học, bạn có thể:

1. Chọn các loại bảng và biểu đồ phù hợp với câu hỏi EDA.
2. Đối chiếu **tử số, mẫu số, kích thước nhóm và độ đầy đủ** khi nhìn thấy một biến động.
3. Dùng pandas và Matplotlib tạo cùng một nguồn số liệu cho bảng và biểu đồ.
4. Nhận diện hiệu ứng thay đổi cơ cấu nhóm, các giá trị 0/thiếu và vấn đề tổng hợp.
5. Viết kết luận phân biệt **điều đã quan sát**, **giải thích có thể có** và **điều cần kiểm chứng thêm**.

## 2. Bảng và biểu đồ bổ sung cho nhau như thế nào?

| Câu hỏi | Bảng giúp kiểm tra | Biểu đồ giúp nhìn |
| --- | --- | --- |
| Chỉ số tăng hay giảm? | Giá trị chính xác từng kỳ, thay đổi tuyệt đối và phần trăm | Xu hướng, đổi chiều, đột biến |
| Nhóm nào khác biệt? | Tử số, mẫu số, tỷ lệ và số mẫu của từng nhóm | Độ lớn và đường đi giữa các nhóm |
| Có dữ liệu thiếu không? | Số NULL, số ngày chưa chốt, tỷ lệ thiếu theo kỳ | Khoảng trống, điểm bị ngắt, bất thường của coverage |
| Có điểm ngoại lệ không? | Quan sát cụ thể, min/max, median, quantile | Boxplot, histogram, scatter |
| Tỷ lệ chung thay đổi do đâu? | Trọng số nhóm, tỷ lệ nội nhóm, phân rã số học | Biểu đồ thành phần và đường tỷ lệ nội nhóm |
| Kết quả có đáng tin không? | Cỡ mẫu, số dòng trùng, kiểm tra đối soát | Trực quan hóa độ biến thiên và khoảng bất định khi phù hợp |

**Quy tắc thực hành:** vẽ từ **cùng một bảng số liệu đã được kiểm tra** dùng để công bố KPI. Không lấy bảng từ một truy vấn còn biểu đồ từ một truy vấn khác chưa đối soát. Khi chúng không khớp, dừng diễn giải để tìm khác biệt về phạm vi, đơn vị, khóa và thời điểm chốt.

Một “phát hiện” EDA nên được ghi ở dạng có thể kiểm chứng:

> “Trong các tuần đã nhận đủ dữ liệu, tỷ lệ checkout hoàn tất toàn nền tảng từ 26% xuống 25% giữa hai tuần cuối. Tuy nhiên, tỷ lệ nội bộ App và Web cùng tăng 2 điểm phần trăm. Cần kiểm tra thay đổi cơ cấu checkout giữa hai kênh trước khi kết luận hiệu suất từng kênh giảm.”

Phát biểu như vậy tách **quan sát** khỏi **suy đoán nguyên nhân** và xác định bước kiểm chứng tiếp theo.

## 3. Định nghĩa dữ liệu và chỉ số trước khi khám phá

Tình huống: một nền tảng đặt thuê theo dõi **tỷ lệ checkout hoàn tất trong vòng 24 giờ** để tìm cơ hội cải thiện trải nghiệm.

**Hợp đồng phân tích cho ví dụ giả định:**

| Thành phần | Quy ước |
| --- | --- |
| Đơn vị quan sát | Một checkout hợp lệ, xác định bằng checkout_id duy nhất |
| Thời điểm phân nhóm | Tuần bắt đầu checkout, tính theo giờ Việt Nam |
| Tử số | Số checkout được xác nhận trong vòng 24 giờ kể từ khi bắt đầu |
| Mẫu số | Số checkout hợp lệ bắt đầu trong tuần **và đã có đủ 24 giờ quan sát** |
| Kênh | App hoặc Web, xác định tại lúc checkout bắt đầu |
| Tình trạng dữ liệu | COMPLETE khi dữ liệu checkout và xác nhận đã nạp/đối soát đầy đủ |
| Mốc xem | 04/12/2026 10:00 UTC+07:00 |
| Đơn vị tỷ lệ | Phần trăm; chênh lệch hai tỷ lệ viết theo **điểm phần trăm (đpt)** |

Phạm vi chỉ có hai kênh App và Web, không có checkout trùng xuyên kênh trong bộ giả định. Số liệu dưới đây đã được tổng hợp **một dòng cho mỗi tuần × kênh** từ bảng checkout đạt hợp đồng chất lượng; dữ liệu chi tiết và kiểm chứng nguồn trong thực tế vẫn phải được giữ để truy vết.

Đối với một tuần chưa kết thúc hoặc chưa có xác nhận COMPLETE ở cả hai kênh, **không được tính tỷ lệ chung cuối cùng**. Những con số quan sát được lúc ấy chỉ mang tính sơ bộ.

## 4. Dữ liệu ví dụ: bốn tuần đầy đủ và một tuần chưa chốt

Đây là **số liệu học tập giả định**, không phải dữ liệu thực của doanh nghiệp.

| Tuần bắt đầu | Kênh | Checkout bắt đầu | Hoàn tất ≤24 giờ | Trạng thái dữ liệu |
| --- | --- | ---: | ---: | --- |
| 02/11/2026 | App | 100 | 20 | COMPLETE |
| 02/11/2026 | Web | 200 | 30 | COMPLETE |
| 09/11/2026 | App | 200 | 50 | COMPLETE |
| 09/11/2026 | Web | 100 | 18 | COMPLETE |
| 16/11/2026 | App | 300 | 84 | COMPLETE |
| 16/11/2026 | Web | 100 | 20 | COMPLETE |
| 23/11/2026 | App | 150 | 45 | COMPLETE |
| 23/11/2026 | Web | 250 | 55 | COMPLETE |
| 30/11/2026 | App | 80 | 30 | PARTIAL |
| 30/11/2026 | Web | 50 | 8 | PARTIAL |

Hai dòng của tuần **30/11** là quan sát sơ bộ khi tuần đang diễn ra, **không phải số cuối**. Chúng được giữ lại để minh họa kiểm soát độ đầy đủ, nhưng phải **bị loại khỏi bảng KPI đã chốt và biểu đồ chính**.

Trong mọi dòng, số checkout hoàn tất không vượt số checkout bắt đầu. Tuy nhiên, kiểm tra bất đẳng thức này chỉ là một điều kiện cần: muốn tin số liệu, còn phải kiểm tra khóa checkout duy nhất, xác nhận đến muộn, định nghĩa “hoàn tất”, hành vi thử lại và mức độ đầy đủ của nguồn.

### Các tỷ lệ nội nhóm từ bốn tuần COMPLETE

| Tuần | App | Web | Ghi chú |
| --- | --- | --- | --- |
| 02/11 | 20/100 = **20%** | 30/200 = **15%** | Web chiếm phần lớn checkout |
| 09/11 | 50/200 = **25%** | 18/100 = **18%** | App chiếm phần lớn checkout |
| 16/11 | 84/300 = **28%** | 20/100 = **20%** | App chiếm 75% checkout |
| 23/11 | 45/150 = **30%** | 55/250 = **22%** | App chỉ còn 37,5% checkout |

Nhìn riêng từng kênh, tỷ lệ đều tăng từ 16/11 sang 23/11. Điều cần kiểm chứng tiếp theo là **tỷ lệ toàn nền tảng có cùng chiều thay đổi không**.

## 5. Bước kiểm chứng thứ nhất: lập bảng KPI toàn bộ và tính lại mẫu số

Công thức tỷ lệ cho tuần \(t\):

\[
R_t=\frac{\sum_g C_{t,g}}{\sum_g N_{t,g}}\times100\%,
\]

trong đó \(C_{t,g}\) là checkout hoàn tất trong 24 giờ và \(N_{t,g}\) là checkout đủ điều kiện của kênh \(g\).

Không lấy **trung bình cộng đơn giản** của tỷ lệ App và Web, vì hai kênh có quy mô checkout khác nhau.

| Tuần | Tổng checkout đủ điều kiện | Tổng checkout hoàn tất | Tỷ lệ toàn nền tảng |
| --- | ---: | ---: | ---: |
| 02/11 | 300 | 50 | **16,67%** |
| 09/11 | 300 | 68 | **22,67%** |
| 16/11 | 400 | 104 | **26,00%** |
| 23/11 | 400 | 100 | **25,00%** |
| **Bốn tuần COMPLETE** | **1.400** | **322** | **23,00%** |

**Kiểm tra đối soát:** tổng số checkout trong từng tuần từ bảng kênh phải khớp bảng tuần, ví dụ 23/11 có \(150+250=400\) checkout và \(45+55=100\) checkout hoàn tất.

Nếu tính trung bình đơn giản tỷ lệ hai kênh ở 23/11, ta được \((30\%+22\%)/2=26\%\), trong khi tỷ lệ chung thật là \(100/400=25\%\). **Chênh lệch này là dấu hiệu mẫu số và trọng số nhóm rất quan trọng.**

Từ bảng KPI có thể ghi nhận một biến động: tỷ lệ chung giảm từ **26% xuống 25%**, tương đương **−1 điểm phần trăm**. Nhưng bảng theo kênh lại chỉ ra **App tăng 28% → 30%, Web tăng 20% → 22%**. Đó là lý do không nên dừng ở một biểu đồ chung.

## 6. Bước kiểm chứng thứ hai: biểu đồ xu hướng chung và theo kênh

Biểu đồ đường là lựa chọn hữu ích để nhìn biến động theo tuần. Nên đưa **App, Web và toàn nền tảng** lên cùng một trục **tỷ lệ %** để kiểm tra ba đường có cùng chiều chuyển động hay không.

Khi biểu đồ cho thấy đường chung giảm còn hai đường phân khúc tăng, đừng sửa dữ liệu để “cho các đường nhất quán”. Hãy quay lại bảng mẫu số, kiểm tra số checkout của từng kênh và cách tính tỷ lệ chung.

### Python tự chứa: tạo bảng, kiểm tra và tính tỷ lệ

Khối code dưới đây tạo dữ liệu giả định của mục 4, loại **tuần không đủ dữ liệu** rồi tổng hợp về đúng grain. Người học có thể chạy với **pandas** và **Matplotlib** trong một notebook; tài liệu không giả định mã đã được chạy trên dữ liệu thật.

~~~python
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

rows = [
    ("2026-11-02", "App", 100, 20, "COMPLETE"),
    ("2026-11-02", "Web", 200, 30, "COMPLETE"),
    ("2026-11-09", "App", 200, 50, "COMPLETE"),
    ("2026-11-09", "Web", 100, 18, "COMPLETE"),
    ("2026-11-16", "App", 300, 84, "COMPLETE"),
    ("2026-11-16", "Web", 100, 20, "COMPLETE"),
    ("2026-11-23", "App", 150, 45, "COMPLETE"),
    ("2026-11-23", "Web", 250, 55, "COMPLETE"),
    ("2026-11-30", "App", 80, 30, "PARTIAL"),
    ("2026-11-30", "Web", 50, 8, "PARTIAL"),
]
data = pd.DataFrame(
    rows,
    columns=["week_start", "channel", "starts", "completed", "load_state"],
)
data["week_start"] = pd.to_datetime(data["week_start"])

# Gate 0: kiểm tra một dòng trên mỗi tuần x kênh và miền giá trị.
assert len(data) == 10
assert not data.duplicated(["week_start", "channel"]).any()
assert data["starts"].gt(0).all()
assert data["completed"].ge(0).all()
assert data["completed"].le(data["starts"]).all()
assert set(data["load_state"]) == {"COMPLETE", "PARTIAL"}

# Gate 1: chỉ công bố tuần có ĐỦ hai kênh và cả hai COMPLETE.
expected_channels = {"App", "Web"}
quality = data.groupby("week_start").agg(
    n_rows=("channel", "size"),
    all_complete=("load_state", lambda s: s.eq("COMPLETE").all()),
)
quality["channels_ok"] = (
    data.groupby("week_start")["channel"]
    .agg(lambda s: set(s.tolist()) == expected_channels)
)
quality["publishable"] = (
    quality["all_complete"]
    & quality["channels_ok"]
    & quality["n_rows"].eq(2)
)

ready_weeks = quality.index[quality["publishable"]]
assert len(ready_weeks) == 4
assert pd.Timestamp("2026-11-30") not in ready_weeks

complete = data.loc[data["week_start"].isin(ready_weeks)].copy()
complete["rate_pct"] = (
    100 * complete["completed"] / complete["starts"]
)

# Bảng theo tuần: tổng tử số / tổng mẫu số.
weekly = (
    complete.groupby("week_start", as_index=False)
    .agg(
        starts=("starts", "sum"),
        completed=("completed", "sum"),
    )
)
weekly["rate_pct"] = (
    100 * weekly["completed"] / weekly["starts"]
)

assert weekly["starts"].tolist() == [300, 300, 400, 400]
assert weekly["completed"].tolist() == [50, 68, 104, 100]
assert round(weekly["rate_pct"].iloc[2], 2) == 26.00
assert round(weekly["rate_pct"].iloc[3], 2) == 25.00
assert complete["starts"].sum() == 1400
assert complete["completed"].sum() == 322
assert round(100 * 322 / 1400, 2) == 23.00

print("Chất lượng theo tuần:")
print(quality)
print("KPI theo tuần:")
print(weekly.round(2))
print("Tỷ lệ theo kênh:")
print(
    complete.pivot(
        index="week_start", columns="channel", values="rate_pct"
    ).round(2)
)
~~~

**Đối chiếu:** code phải tạo bốn tuần đủ điều kiện và một tuần PARTIAL; bảng tuần có mẫu số lần lượt 300, 300, 400, 400; tử số 50, 68, 104, 100. Nếu số liệu thực không khớp các invariant này thì cần kiểm tra nguồn, không tự thay đáp án để tiếp tục.

### Vẽ biểu đồ từ cùng đối tượng dữ liệu đã kiểm tra

~~~python
fig, ax = plt.subplots(figsize=(11, 5))

# Hai chuỗi phân khúc dùng dữ liệu COMPLETE.
for channel, subset in complete.groupby("channel"):
    ax.plot(
        subset["week_start"],
        subset["rate_pct"],
        marker="o",
        linewidth=1.8,
        label=f"{channel} (mẫu theo từng kênh)",
    )

# Một chuỗi tổng từ đúng tử/mẫu sau khi cộng các kênh.
ax.plot(
    weekly["week_start"],
    weekly["rate_pct"],
    marker="s",
    linewidth=2.5,
    linestyle="--",
    label="Toàn nền tảng (có trọng số)",
)

ax.set_title("Tỷ lệ hoàn tất checkout 24 giờ, các tuần đã chốt")
ax.set_xlabel("Tuần bắt đầu theo giờ Việt Nam")
ax.set_ylabel("Tỷ lệ hoàn tất (%)")
ax.set_ylim(0, 40)
ax.xaxis.set_major_locator(
    mdates.WeekdayLocator(byweekday=mdates.MO, interval=1)
)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.grid(axis="y", alpha=0.25)
ax.legend()
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

Hình dự kiến cho thấy:

- Đường **App** tăng từ 20% → 25% → 28% → 30%.
- Đường **Web** tăng từ 15% → 18% → 20% → 22%.
- Đường **toàn nền tảng** tăng từ 16,67% lên 26%, rồi **giảm còn 25%**.
- Tuần 30/11 **không xuất hiện** dưới dạng giá trị cuối cùng vì chưa đủ dữ liệu.

Một biểu đồ chỉ có đường toàn nền tảng sẽ gợi ý vấn đề ở tuần cuối. Một bảng chỉ có tỷ lệ theo kênh lại có thể khiến người xem nghĩ hiệu suất tổng thể cũng tăng. **Chính sự đối chiếu giữa hai góc nhìn** mới làm lộ câu hỏi cần giải thích.

## 7. Bước kiểm chứng thứ ba: biểu đồ cơ cấu mẫu số

Tỷ lệ chung là **trung bình có trọng số** của các tỷ lệ theo kênh, trong đó trọng số là tỷ trọng checkout đủ điều kiện:

\[
R_t=\sum_g w_{t,g}r_{t,g},
\qquad
w_{t,g}=\frac{N_{t,g}}{\sum_h N_{t,h}}.
\]

Các trọng số trong ví dụ:

| Tuần | Tỷ trọng checkout App | Tỷ trọng checkout Web | Tổng |
| --- | ---: | ---: | ---: |
| 02/11 | 33,33% | 66,67% | 100% |
| 09/11 | 66,67% | 33,33% | 100% |
| 16/11 | **75,00%** | **25,00%** | 100% |
| 23/11 | **37,50%** | **62,50%** | 100% |

Tuần 16/11, App có tỷ lệ hoàn tất cao hơn Web và chiếm **75%** checkout; đến tuần 23/11, tỷ trọng App giảm còn **37,5%**. Dù mỗi kênh cải thiện 2 điểm phần trăm, trọng số của kênh có tỷ lệ cao lại giảm mạnh.

### Vẽ cột chồng 100% để nhìn thành phần lưu lượng

~~~python
starts_wide = complete.pivot(
    index="week_start", columns="channel", values="starts"
).sort_index()
shares = starts_wide.div(starts_wide.sum(axis=1), axis=0) * 100

assert round(shares.loc[pd.Timestamp("2026-11-16"), "App"], 2) == 75.0
assert round(shares.loc[pd.Timestamp("2026-11-23"), "App"], 2) == 37.5

fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(
    shares.index, shares["App"], width=5,
    label="App: % checkout"
)
ax.bar(
    shares.index, shares["Web"], width=5,
    bottom=shares["App"], label="Web: % checkout"
)

ax.set_title("Cơ cấu checkout theo kênh, các tuần đã chốt")
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("Tỷ trọng checkout đủ điều kiện (%)")
ax.set_ylim(0, 100)
ax.xaxis.set_major_locator(
    mdates.WeekdayLocator(byweekday=mdates.MO, interval=1)
)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.legend()
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

**Đọc bảng cùng biểu đồ:** hình cột chồng giúp thấy nhanh mức đổi cơ cấu; bảng chỉ rõ số **75% → 37,5%**. Nếu cần đánh giá **quy mô tuyệt đối**, bổ sung số checkout 300/100 so với 150/250; biểu đồ 100% chỉ thể hiện tỷ trọng và có thể che biến động tổng lượng.

Không nên kết luận ngay rằng “App mất người dùng” chỉ vì tỷ trọng App giảm: trong tuần 16/11 App có 300 checkout, tuần 23/11 có 150, nhưng cần đối chiếu thời gian, nguồn truy cập, lịch chiến dịch, định nghĩa và độ đầy đủ để giải thích mức giảm tuyệt đối ấy.

## 8. Bước kiểm chứng thứ tư: chuẩn hóa cơ cấu để tách hai thành phần

Có thể giữ cố định cơ cấu của tuần 16/11 để xem **nếu tuần 23/11 có cùng trọng số kênh** thì tỷ lệ chung là bao nhiêu:

\[
\begin{aligned}
R_{16/11} &= 0{,}75\times28\%+0{,}25\times20\%=26\%,\\
R_{23/11} &= 0{,}375\times30\%+0{,}625\times22\%=25\%,\\
R_{23/11}^{\text{chuẩn hóa theo cơ cấu 16/11}}
&=0{,}75\times30\%+0{,}25\times22\%=28\%.
\end{aligned}
\]

Với **thứ tự phân rã đã chọn**:

- **Thành phần thay đổi tỷ lệ nội nhóm:** 28% − 26% = **+2 điểm phần trăm** khi giữ cơ cấu tuần 16/11.
- **Thành phần thay đổi cơ cấu:** 25% − 28% = **−3 điểm phần trăm** khi chuyển sang cơ cấu tuần 23/11, giữ tỷ lệ nội nhóm tuần 23/11.
- Tổng hai thành phần: **+2 − 3 = −1 điểm phần trăm**, khớp biến động tỷ lệ chung.

Đây là một **phân rã số học theo mốc tham chiếu**, không phải bằng chứng rằng một chính sách cụ thể đã **gây ra** thay đổi cơ cấu. Nếu chọn cách phân rã đối xứng hoặc đổi thứ tự thay đổi trọng số/tỷ lệ, giá trị gán cho từng thành phần có thể khác; kết luận chính vẫn là **cơ cấu ảnh hưởng mạnh đến tỷ lệ tổng**.

~~~python
rates = complete.pivot(
    index="week_start", columns="channel", values="rate_pct"
) / 100
weights = starts_wide.div(starts_wide.sum(axis=1), axis=0)

w3 = pd.Timestamp("2026-11-16")
w4 = pd.Timestamp("2026-11-23")
observed_w3 = (weights.loc[w3] * rates.loc[w3]).sum()
observed_w4 = (weights.loc[w4] * rates.loc[w4]).sum()
standardized_w4 = (weights.loc[w3] * rates.loc[w4]).sum()

within_group_pp = 100 * (standardized_w4 - observed_w3)
mix_pp = 100 * (observed_w4 - standardized_w4)
overall_pp = 100 * (observed_w4 - observed_w3)

assert abs(observed_w3 - 0.26) < 1e-12
assert abs(observed_w4 - 0.25) < 1e-12
assert abs(standardized_w4 - 0.28) < 1e-12
assert abs(within_group_pp - 2.0) < 1e-10
assert abs(mix_pp + 3.0) < 1e-10
assert abs((within_group_pp + mix_pp) - overall_pp) < 1e-10

print("Nội nhóm (đpt):", round(within_group_pp, 2))
print("Cơ cấu (đpt):", round(mix_pp, 2))
print("Thay đổi toàn bộ (đpt):", round(overall_pp, 2))
~~~

Trong thống kê mô tả, hiện tượng hướng của chỉ số tổng **khác** hướng thay đổi trong các nhóm có thể liên quan đến **nghịch lý Simpson**. Không phải mọi chênh lệch tổng/nhóm đều là nghịch lý Simpson; cần kiểm tra định nghĩa, trọng số và cùng phạm vi trước khi dùng tên gọi.

## 9. Bảng kiểm chứng đi cùng một biểu đồ nên có gì?

Một bảng kiểm chứng không nhất thiết hiển thị mọi cột của dữ liệu gốc. Hãy chọn các cột cho phép **thử bác bỏ** điều mắt thấy trên hình.

| Biểu đồ | Các cột cần trong bảng đối chiếu | Phép kiểm tra quan trọng |
| --- | --- | --- |
| Đường tỷ lệ chuyển đổi | date, segment, numerator, denominator, rate, data_status | Tổng nhóm có khớp tổng; mẫu số có đủ thời gian? |
| Cột tổng giá trị | date, currency, gross/net, coverage, row_count | Có nhân dòng do JOIN? Ngày thiếu có bị thành 0? |
| Histogram phân phối | n, missing_count, min, median, quantile, max | Bin width có che cụm giá trị/outlier? |
| Boxplot theo nhóm | n mỗi nhóm, Q1, median, Q3, outlier_count | Nhóm nhỏ có làm hình trông khác thường? |
| Scatter hai biến | n, số NA ở hai trục, phạm vi, nhóm | Quan hệ có do một vài outlier hoặc nhóm lẫn không? |
| Heatmap tỷ lệ thiếu | n theo kỳ/nhóm, số thiếu, tỷ lệ thiếu | Mẫu số của ô heatmap có đúng? |
| Đường trung bình trượt | số ngày đủ dữ liệu, raw_value, smoothed_value, window | Đường có vượt qua khoảng ngày thiếu không? |

Một bảng số liệu đủ tốt nên giúp người khác **tính lại bằng tay một hoặc hai điểm trên biểu đồ**. Nếu không thể tìm ra phép chia tạo ra điểm 25% trên đường chung, quá trình EDA chưa đủ truy vết.

### Lưu ý về biểu đồ tỷ lệ

**Mẫu số nhỏ** tạo tỷ lệ dễ biến động. Ví dụ, nhóm 1/2 = 50% không có độ chắc chắn như nhóm 500/1.000 = 50%. Trên báo cáo, nên hiển thị tử số và mẫu số, cân nhắc khoảng bất định hoặc giới hạn hiển thị nhóm có n quá nhỏ. Không nên gắn nhãn “giảm đáng kể về thống kê” chỉ từ độ dốc trên hình.

## 10. Kiểm tra dữ liệu thiếu và mức độ bao phủ trước khi đọc xu hướng

Trong ví dụ, tuần 30/11 có số quan sát sơ bộ:

| Tuần | App | Web | Vì sao không công bố tỷ lệ chung? |
| --- | --- | --- | --- |
| 30/11 | 30/80 được nhìn thấy | 8/50 được nhìn thấy | Cả hai nguồn còn PARTIAL; kỳ chưa kết thúc và checkout cuối kỳ chưa đủ 24 giờ |

Từ đó có thể **tính được một tỷ lệ sơ bộ** \(38/130\approx29{,}23\%\), nhưng **không có cơ sở gọi nó là tỷ lệ cuối tuần**. Khi các checkout mới, xác nhận đến muộn hoặc các điều chỉnh được nhận đủ, cả tử số lẫn mẫu số có thể thay đổi.

Một bảng chất lượng nên bao gồm:

- **expected_partitions:** số kênh/partition phải có trong kỳ, theo phạm vi nghiệp vụ.
- **complete_partitions:** số kênh đã đối soát và chốt theo metric.
- **observed_rows:** số dữ liệu nhìn thấy tới thời điểm truy vấn.
- **data_as_of / watermark:** dữ liệu đã được xác nhận đầy đủ đến đâu.
- **coverage:** tỷ lệ nguồn/kỳ đã hoàn tất, trên **mẫu số kỳ kỳ vọng**, không chỉ những kỳ đã có dòng.
- **quality_status:** COMPLETE, PARTIAL, LATE, NOT_APPLICABLE hoặc mã có định nghĩa tương đương.

**Ngày không có đơn** cũng cần phân biệt ngày **không phát sinh** với ngày **chưa nhận dữ liệu**. Nếu một kỳ không có dòng nào, chỉ sử dụng calendar spine là chưa đủ để kết luận doanh số bằng 0; cần có xác nhận nguồn đã hoàn tất.

### Một biểu đồ có thể tạo tín hiệu giả như thế nào?

Nếu thêm tuần PARTIAL vào đường chung và xem 29,23% là tỷ lệ cuối tuần, hình có thể gợi ý tỷ lệ tăng trở lại rất mạnh sau mức 25%. Nếu chỉ có phần đầu tuần với kênh App được ghi nhận sớm hơn, tỷ lệ này còn bị lệch cơ cấu. **Không dùng các điểm sơ bộ làm bằng chứng xu hướng cuối kỳ**, trừ khi tách đường, nhãn, phạm vi và chính sách ước tính rất rõ.

## 11. Phát hiện bất thường: đối chiếu bảng mô tả và biểu đồ phân phối

Không phải mọi EDA đều là chuỗi thời gian. Với **giá trị đơn hàng**, một boxplot có thể cho thấy nhiều điểm ngoại lệ, nhưng trước khi xóa chúng cần kiểm tra bảng phân phối:

| Thống kê | Công dụng | Rủi ro nếu xem riêng |
| --- | --- | --- |
| Count quan sát | Cho biết số giá trị thực có mặt | Không thấy bao nhiêu dòng bị thiếu nếu không đối chiếu size |
| Median | Mức điển hình ít bị ngoại lệ ảnh hưởng | Không phản ánh tổng giá trị kinh doanh |
| Mean | Giá trị trung bình nhạy với đuôi phân phối | Bị kéo mạnh bởi một số giao dịch lớn |
| Q1, Q3, IQR | Mô tả 50% giá trị trung tâm | Điểm ngoài 1,5×IQR không tự động là lỗi |
| P90/P95/P99 | Cho thấy phân vị của đuôi lớn | Với n nhỏ, phân vị cao có thể không ổn định |
| Min/max | Kiểm tra miền, đơn vị và sự kiện cực trị | Không giải thích nguyên nhân ngoại lệ |

Một quy trình cho bảng giao dịch thực tế:

1. Ghi **grain và quy tắc hợp lệ** (gross amount khác net revenue; hoàn tiền âm có thể thuộc bảng riêng).
2. Tổng hợp **count, missing, min, Q1, median, Q3, P95, max** theo kênh hoặc tháng.
3. Vẽ histogram/boxplot/scatter với đúng phạm vi.
4. Chọn các nhóm/giá trị bất thường và **truy lại nguồn**; kiểm tra trùng thanh toán, đơn vị nghìn đồng, tiền tệ hoặc hoàn tiền.
5. So sánh kết quả có/không có các trường hợp được xác minh là lỗi, **không tự xóa mọi outlier**.

Biểu đồ gợi ý nơi cần điều tra; bảng giúp đo **mức độ ảnh hưởng**. Việc xóa 1% đơn có giá trị cao nhất có thể làm thay đổi đáng kể tổng giá trị gộp mà chưa chắc cải thiện độ đúng.

## 12. Tương quan trên scatter không phải quan hệ nhân quả

Khi một scatter plot cho thấy số lần xem sản phẩm tăng cùng xác suất đặt thuê, cần đọc thêm bảng theo nhóm:

- **Số quan sát** trong mỗi nhóm số lần xem là bao nhiêu?
- Có một vài khách rất tích cực tạo nhiều dòng làm điểm dữ liệu bị nhân không?
- Mối liên hệ có còn khi tách **App/Web, khách mới/cũ, ngày thường/cuối tuần** không?
- Chỉ số “số lần xem” được ghi **trước** thời điểm dự báo hay đã bao gồm hành vi sau checkout?
- Giá trị 0 và NULL có được phân biệt; có dữ liệu đến muộn không?

**Tương quan** có thể phản ánh tự chọn, yếu tố gây nhiễu hoặc thay đổi thành phần mẫu. Nó **không chứng minh** rằng ép khách xem thêm trang sẽ làm họ mua nhiều hơn. Nếu cần quyết định tác động của một can thiệp, hãy chuyển từ EDA sang thiết kế kiểm định hoặc thử nghiệm phù hợp.

### Nên kiểm tra một phát hiện theo nhiều góc

| Bước | Câu hỏi kiểm tra | Bằng chứng cần |
| --- | --- | --- |
| Quan sát | Hình có cho thấy mô hình hoặc biến động nào? | Hình, nguồn và quy tắc tổng hợp |
| Định lượng | Chênh lệch cụ thể là bao nhiêu? | Bảng điểm/nhóm, tử số, mẫu số |
| Tính hợp lệ | Có mất dữ liệu, nhân dòng hay đổi định nghĩa? | Audit, uniqueness, coverage, snapshot |
| Phân rã | Kết quả có còn trong các phân khúc? | Bảng/biểu đồ từng nhóm |
| Độ ổn định | Có phụ thuộc một kỳ, điểm ngoại lệ, thang trục? | So kỳ tương ứng, thử độ nhạy |
| Diễn giải | Giải thích nào còn phù hợp với bằng chứng? | Giả thuyết thay thế và giới hạn |
| Hành động | Cần thử nghiệm, điều tra hay theo dõi gì tiếp? | Đề xuất bước kế tiếp có người phụ trách |

## 13. Kiểm tra biểu đồ có đang tạo ấn tượng sai không

Một hình có thể đúng phép tính nhưng vẫn dễ làm người xem hiểu sai.

**Với trục giá trị:**

- Biểu đồ **cột** thể hiện độ lớn nên thường bắt đầu trục y từ 0 để tránh phóng đại chênh lệch.
- Biểu đồ **đường** có thể thu hẹp trục y để thấy thay đổi nhỏ, nhưng phải ghi rõ thang đo; không để biến động 1 điểm phần trăm trông như giảm một nửa.
- Đường tỷ lệ % phải có nhãn đơn vị; thay đổi **26% → 25% là −1 điểm phần trăm**, còn biến động tương đối là khoảng \(−1/26\approx−3{,}85\%\).

**Với thời gian và khoảng trống:**

- Các mốc được xếp theo datetime thật, không phải thứ tự chuỗi.
- Không nối đường đi qua kỳ **chưa nhận dữ liệu** rồi coi đó là quan sát đã xác minh.
- Không so bảy ngày đã chốt với ba ngày đầu của tuần hiện tại như hai kỳ đồng đều.
- Ghi rõ ngày theo múi giờ nào; số giao dịch gần nửa đêm có thể vào ngày khác theo UTC.

**Với phân khúc và màu sắc:**

- Giữ cùng màu/chú thích cho cùng kênh trên các hình để tiện so.
- Tránh quá nhiều đường cùng một trục; dùng hai hình riêng hoặc small multiples nếu cần.
- Với tỷ lệ, công bố cả **mẫu số**. Một đường 100% của nhóm có 1 checkout không tương đương nhóm có hàng nghìn checkout.
- Không đặt hai đại lượng khác đơn vị trên hai trục y mà không giải thích nguy cơ tạo tương quan thị giác giả.

## 14. Viết một báo cáo EDA ngắn nhưng đủ bằng chứng

Khi báo cho quản lý, một phát hiện nên có cấu trúc **Quan sát → Đối soát → Diễn giải → Giới hạn → Hành động**.

### Mẫu kết luận cho ví dụ checkout

**Quan sát.** Tỷ lệ checkout hoàn tất 24 giờ toàn nền tảng trong tuần 16/11 là **104/400 = 26%**, tuần 23/11 là **100/400 = 25%**, giảm **1 điểm phần trăm**.

**Đối soát.** Tỷ lệ App tăng **84/300 = 28%** lên **45/150 = 30%**; Web tăng **20/100 = 20%** lên **55/250 = 22%**. Cả hai tuần có trạng thái nguồn COMPLETE và đủ App/Web. Tỷ trọng checkout App giảm **75% xuống 37,5%**. Khi cố định cơ cấu tuần 16/11, tỷ lệ chuẩn hóa của tuần 23/11 đạt **28%**.

**Diễn giải.** Sự giảm của tỷ lệ chung **không thể được diễn giải** là cả App và Web cùng hoạt động kém đi; thay đổi cơ cấu giải thích phần chênh lệch trong phép phân rã số học đã chọn.

**Giới hạn.** Bảng tổng hợp chưa cho biết **vì sao** checkout chuyển giữa kênh, liệu có thay đổi thành phần khách, chiến dịch hoặc tracking, và biến động nội nhóm có vượt nhiễu thống kê hay không. Không rút ra kết luận nhân quả.

**Hành động kế tiếp.** Kiểm tra nguồn truy cập, khách mới/cũ, thay đổi chiến dịch theo tuần và số checkout được xác nhận đầy đủ. Theo dõi thêm các tuần đã chốt; nếu cần đánh giá một tính năng, thiết kế thử nghiệm hoặc phân tích nhân quả phù hợp.

Một báo cáo như vậy có **số liệu kiểm tra được**, có **giới hạn**, và chỉ đề xuất hành động tương xứng với mức bằng chứng.

## 15. Nếu chỉ có hình mà không có bảng, chuyện gì có thể sai?

| Tình huống | Ấn tượng từ hình | Bảng kiểm chứng phát hiện |
| --- | --- | --- |
| Một kênh có tỷ lệ 50%, kênh kia 45% | “Kênh 1 chắc chắn tốt hơn” | Kênh 1 chỉ 1/2, kênh 2 là 450/1.000; chưa đủ chắc |
| Tỷ lệ tổng giảm | “Các nhóm đều xấu đi” | Tỷ lệ nội nhóm tăng nhưng tỷ trọng dịch chuyển |
| Doanh thu ngày gần đây giảm về 0 | “Không có đơn” | Partition chưa nhận đủ, cần giữ NULL |
| Giá trị trung bình tăng | “Khách điển hình chi nhiều hơn” | Median không đổi, một số đơn rất lớn kéo mean |
| Scatter có đường dốc | “X gây Y” | Cùng chiều nhưng có thể do phân khúc, outlier hoặc yếu tố gây nhiễu |
| Đường làm mượt tăng liên tục | “KPI luôn tăng” | Chuỗi gốc có đợt giảm và điểm thiếu bị che |

Vì vậy, các hình EDA nên có một **bảng số liệu nền** và **metadata**: câu hỏi, nguồn, snapshot/as_of, grain, bộ lọc, đơn vị, timezone, mức độ đầy đủ và cách tính.

## 16. Thực hành bằng R: bảng và hình đi từ cùng phép tổng hợp

Nếu nhóm dùng R thay Python, tư duy kiểm chứng **không thay đổi**. Đoạn minh họa sau độc lập với các biến Python, dùng **dplyr** và **ggplot2** để tính lại bốn tuần COMPLETE. Dữ liệu đầu vào được khai báo ngay trong mã.

~~~r
library(dplyr)
library(ggplot2)
library(tibble)

weekly_channel <- tribble(
  ~week_start, ~channel, ~starts, ~completed,
  "2026-11-02", "App", 100L, 20L,
  "2026-11-02", "Web", 200L, 30L,
  "2026-11-09", "App", 200L, 50L,
  "2026-11-09", "Web", 100L, 18L,
  "2026-11-16", "App", 300L, 84L,
  "2026-11-16", "Web", 100L, 20L,
  "2026-11-23", "App", 150L, 45L,
  "2026-11-23", "Web", 250L, 55L
) %>%
  mutate(
    week_start = as.Date(week_start),
    rate_pct = 100 * completed / starts
  )

weekly_total <- weekly_channel %>%
  group_by(week_start) %>%
  summarise(
    starts = sum(starts),
    completed = sum(completed),
    rate_pct = 100 * completed / starts,
    .groups = "drop"
  )

stopifnot(
  nrow(weekly_total) == 4L,
  sum(weekly_total$starts) == 1400L,
  sum(weekly_total$completed) == 322L,
  identical(round(weekly_total$rate_pct[3:4], 2), c(26, 25))
)

# Bảng cho kiểm tra số liệu:
print(weekly_total)

# Hình mô tả các tỷ lệ từ cùng bảng đã kiểm tra:
ggplot(weekly_channel, aes(week_start, rate_pct, color = channel)) +
  geom_line(linewidth = 1) +
  geom_point(size = 2) +
  geom_line(
    data = weekly_total,
    aes(week_start, rate_pct, color = "Toàn nền tảng"),
    linewidth = 1.2,
    linetype = "dashed",
    inherit.aes = FALSE
  ) +
  geom_point(
    data = weekly_total,
    aes(week_start, rate_pct, color = "Toàn nền tảng"),
    size = 2, inherit.aes = FALSE
  ) +
  labs(
    title = "Tỷ lệ checkout hoàn tất 24 giờ, các tuần COMPLETE",
    x = "Tuần bắt đầu", y = "Tỷ lệ (%)", color = "Kênh"
  ) +
  scale_y_continuous(limits = c(0, 40)) +
  theme_minimal()
~~~

Trong code R, bảng **weekly_total** được tính bằng **tổng completed / tổng starts**, không phải trung bình các tỷ lệ kênh. Để làm báo cáo có kỳ PARTIAL, bổ sung audit cho từng tuần/kênh và lọc **chỉ các tuần được xác nhận đầy đủ** trước khi tổng hợp, như ví dụ pandas chính.

## 17. Quy trình EDA có điểm kiểm chứng sau từng bước

~~~mermaid
flowchart TD
    A["Đặt câu hỏi và định nghĩa metric"] --> B["Kiểm tra nguồn, grain, khóa, kỳ và completeness"]
    B --> C["Lập bảng tổng hợp có tử số/mẫu số"]
    C --> D["Vẽ hình từ đúng bảng đã kiểm tra"]
    D --> E{"Hình gợi ý phát hiện bất thường?"}
    E -->|"Không"| F["Ghi rõ chưa thấy tín hiệu và phạm vi kiểm tra"]
    E -->|"Có"| G["Quay lại bảng, kiểm tra nhóm, mẫu số và điểm cực trị"]
    G --> H["Kiểm tra dữ liệu thiếu, trọng số nhóm và cách tổng hợp"]
    H --> I{"Phát hiện còn đứng vững?"}
    I -->|"Không"| J["Chỉnh cách diễn giải, ghi nguyên nhân kỹ thuật"]
    I -->|"Có"| K["Báo quan sát, mức độ bất định và giả thuyết tiếp theo"]
    J --> K
    F --> K
    K --> L["Lưu hình, bảng, phiên bản dữ liệu và kết luận"]
~~~

Một pipeline EDA tốt không cố “chứng minh” ý tưởng ban đầu. Nó tạo điều kiện để **bác bỏ một diễn giải kém chắc chắn** trước khi kết quả được chuyển đến người ra quyết định.

### Những kiểm tra tự động nên giữ bên cạnh biểu đồ

- **Định danh và grain:** một dòng mỗi kỳ × phân khúc trong bảng tổng; không trùng do JOIN.
- **Miền giá trị:** tử số không âm và không vượt mẫu số; tỷ lệ nằm trong 0–100% nếu là xác suất/tỷ lệ thành công.
- **Độ đầy đủ:** có đủ tất cả phân khúc bắt buộc; kỳ PARTIAL/LATE không bị gộp thành số đã chốt.
- **Đối soát:** tổng tử số và mẫu số của từng kênh khớp tổng tuần; tổng các tuần khớp tổng kỳ cùng phạm vi.
- **Mẫu số:** tính từ đối tượng đủ điều kiện, không bỏ im lặng bản ghi có NULL ở biến phân khúc.
- **Trọng số:** tỷ lệ toàn bộ được tính lại từ tổng tử/mẫu, không lấy trung bình các phần trăm.
- **Thời gian:** kỳ so sánh có độ dài và trạng thái quan sát tương đương; timezone nhất quán.
- **Thang biểu đồ:** trục, nhãn đơn vị và chú thích không làm sai cảm nhận.
- **Khả năng tái lập:** bảng, hình, source snapshot, thời điểm chốt và phiên bản logic được lưu cùng nhau.

## 18. Những lỗi diễn giải cần tránh

| Lỗi | Vì sao nguy hiểm | Cách tự kiểm |
| --- | --- | --- |
| Kết luận từ một đường tổng | Che thay đổi trọng số phân khúc | Vẽ đường nội nhóm và bảng cơ cấu |
| Công bố tỷ lệ nhóm không ghi n | Không biết nhóm có ít quan sát | Hiển thị tử số/mẫu số và số thiếu |
| Điền mọi giá trị thiếu bằng 0 | Tạo sụt giảm giả | Đối soát dữ liệu nguồn, phân biệt COMPLETE/PARTIAL |
| Xem 26% → 25% là giảm 1% | Nhầm thay đổi tuyệt đối và tương đối | Dùng **−1 đpt**, hoặc biến động tương đối khoảng −3,85% |
| Trung bình tỷ lệ các nhóm không trọng số | Nhầm tỷ lệ chung | Cộng tử số/mẫu số trước khi chia |
| Xóa outlier chỉ vì nó nổi trên boxplot | Loại giá trị kinh doanh thật | Kiểm tra dữ liệu nguồn, miền nghiệp vụ và độ nhạy |
| JOIN fact giao dịch với nhiều event | Nhân dòng, làm phồng mẫu số/tổng tiền | Kiểm tra khóa và cardinality |
| So tuần đang mở với tuần đã chốt | Khác độ dài và mức độ hoàn tất | So kỳ có độ bao phủ đồng nhất |
| Gọi tương quan là tác động | Không kiểm soát gây nhiễu | Tách giả thuyết và thiết kế kiểm định/thử nghiệm |
| Tối ưu hình để kể một câu chuyện định trước | Thiên lệch xác nhận | Kiểm tra giải thích thay thế và ghi kết quả không thuận |

## 19. Bài tập thực hành độc lập

### Đề bài

Một dịch vụ thương mại số đo tỷ lệ hoàn tất checkout theo hai kênh. Dữ liệu dưới đây **độc lập với ví dụ tháng 11**, không được cộng vào kết quả trước đó:

| Kỳ | Kênh | Checkout đủ điều kiện | Checkout hoàn tất | Trạng thái nguồn |
| --- | --- | ---: | ---: | --- |
| A | App | 80 | 32 | COMPLETE |
| A | Web | 120 | 24 | COMPLETE |
| B | App | 20 | 9 | COMPLETE |
| B | Web | 180 | 45 | COMPLETE |
| C | App | 10 | 5 | PARTIAL |
| C | Web | 30 | 2 | PARTIAL |

**Yêu cầu:**

1. Lập bảng tỷ lệ theo kênh và tỷ lệ toàn bộ cho A và B; ghi đầy đủ tử số, mẫu số.
2. Xem tổng và từng kênh có cùng chiều thay đổi không. Chênh lệch tính theo **điểm phần trăm**.
3. Tính tỷ trọng checkout của App và Web ở A, B. Đề xuất **hai biểu đồ** bổ sung nhau để kiểm tra giải thích.
4. Giữ cơ cấu kỳ A rồi tính tỷ lệ chuẩn hóa cho kỳ B. Phân rã thay đổi toàn bộ theo thứ tự “đổi tỷ lệ nội nhóm trước, đổi cơ cấu sau”.
5. Có thể đưa kỳ C vào bảng tỷ lệ cuối cùng không? Nếu không, cần thêm bằng chứng gì?
6. Viết 2–3 câu báo cáo có **quan sát, giới hạn và đề xuất kiểm tra tiếp**. Có được khẳng định thay đổi cơ cấu do một chiến dịch cụ thể không?

### Tự đối chiếu

- **Kỳ A:** App = 32/80 = **40%**, Web = 24/120 = **20%**; toàn bộ = 56/200 = **28%**.
- **Kỳ B:** App = 9/20 = **45%**, Web = 45/180 = **25%**; toàn bộ = 54/200 = **27%**.
- App và Web cùng tăng **5 điểm phần trăm**, nhưng tỷ lệ chung **giảm 1 điểm phần trăm**.
- **Tỷ trọng App** giảm **40% → 10%**; Web tăng **60% → 90%**. Biểu đồ đường theo kênh và tổng + biểu đồ cột chồng 100% theo cơ cấu là hai hình hữu ích; bảng phải ghi cả số checkout.
- **Kỳ B chuẩn hóa theo cơ cấu A:** \(0{,}40\times45\%+0{,}60\times25\%=\mathbf{33\%}\). Thành phần nội nhóm **+5 đpt** (33% − 28%), thành phần cơ cấu **−6 đpt** (27% − 33%), tổng **−1 đpt**.
- **Kỳ C PARTIAL:** không có cơ sở công bố tỷ lệ cuối cùng. Cần xác nhận đầy đủ dữ liệu các kênh, kết quả checkout đã qua cửa sổ đo và nguồn/manifest đã đối soát.
- Báo cáo nên nêu tỷ lệ chung giảm nhưng tỷ lệ từng kênh tăng, gắn với thay đổi tỷ trọng theo phép phân rã; **không** coi đó là bằng chứng chiến dịch gây ra dịch chuyển. Cần kiểm tra chiến dịch, cơ cấu khách, thiết bị, mùa vụ, tracking và kết quả kỳ tiếp theo đã chốt.

## 20. Checklist khi kết hợp bảng và biểu đồ trong EDA

- [ ] Câu hỏi kinh doanh, định nghĩa chỉ số, đơn vị, grain và đối tượng đủ điều kiện đã rõ.
- [ ] Bảng số liệu và biểu đồ dùng **cùng nguồn, snapshot, bộ lọc và thời điểm chốt**.
- [ ] Bảng có tử số, mẫu số và số nhóm/kỳ, không chỉ mỗi phần trăm.
- [ ] Bảng tổng và bảng phân khúc đối soát được sau khi chọn đúng đơn vị phân tích.
- [ ] Tôi đã kiểm tra dữ liệu thiếu, trùng, mức độ đầy đủ và sự thay đổi schema.
- [ ] Không biến ngày/kỳ PARTIAL thành số 0 hoặc số cuối cùng một cách tùy ý.
- [ ] Tôi đã kiểm tra cơ cấu nhóm thay đổi khi biểu đồ chung và biểu đồ nội nhóm khác chiều.
- [ ] Tỷ lệ tổng được tính từ **tổng tử số/tổng mẫu số**, không lấy trung bình đơn giản các tỷ lệ.
- [ ] Tôi biết đang nói về **điểm phần trăm** hay thay đổi tương đối.
- [ ] Trục, đơn vị, loại hình và chú thích phù hợp với dữ liệu; không làm phóng đại biến động.
- [ ] Với histogram/boxplot/scatter, có bảng phân phối và số mẫu để kiểm chứng.
- [ ] Tôi đã kiểm tra điểm bất thường với nguồn, không xóa chỉ để hình “đẹp”.
- [ ] Có ít nhất một giả thuyết/giải thích khác được xem xét trước khi công bố.
- [ ] Nhóm mẫu nhỏ, độ bất định và giới hạn quan sát được nêu rõ.
- [ ] Kết luận phân biệt quan sát/tương quan với tác động nhân quả.
- [ ] Đã lưu bảng, hình, mã, dữ liệu/snapshot và nhật ký quyết định đủ để kiểm tra lại.

**Ghi nhớ:** Biểu đồ giúp **nhìn thấy điều đáng hỏi**, bảng giúp **kiểm tra con số và điều kiện đằng sau hình ảnh**. Kết hợp cả hai theo một chu trình đối soát sẽ giảm nguy cơ nhầm mẫu số, bỏ sót dữ liệu, hiểu sai cơ cấu và vội kết luận nguyên nhân. EDA có giá trị nhất khi nó dẫn đến những giả thuyết rõ ràng, kiểm tra tiếp được và những quyết định kinh doanh tương xứng với bằng chứng.
