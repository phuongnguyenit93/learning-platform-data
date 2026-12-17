# Tạo biểu đồ xu hướng bằng Matplotlib hoặc Seaborn

## 1. Vì sao trực quan hóa xu hướng là kỹ năng phân tích cốt lõi?

Trong **Data Analytics**, bảng số liệu cho biết giá trị của từng thời điểm, còn **biểu đồ xu hướng** giúp thấy được sự thay đổi của một chỉ số theo thời gian: tăng hay giảm, dao động, có bước nhảy sau phát hành, có chu kỳ ngày trong tuần hoặc có giai đoạn dữ liệu không đáng tin. Đây là bước khám phá quan trọng trước khi kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, lập dự báo và đưa ra khuyến nghị kinh doanh.

Ví dụ, với một nền tảng đặt thuê, quản lý có thể hỏi: “Số lượt đặt thuê thành công hai tuần qua có cải thiện không?” Một biểu đồ đường tốt không chỉ nối các điểm, mà còn nêu rõ **mỗi điểm đại diện cho đơn vị nào**, **ngày nào đã có dữ liệu đầy đủ**, **ngày nào thật sự bằng 0** và **chỉ số nào đang được làm mượt**.

Hai công cụ thường dùng:

- **Matplotlib:** thư viện vẽ nền tảng trong Python, cho phép kiểm soát trực tiếp trục, nhãn, chú thích, đường tham chiếu, bố cục và cách xuất hình.
- **Seaborn:** thư viện trực quan hóa thống kê xây trên Matplotlib, thuận tiện khi biểu đồ so sánh nhiều nhóm và dùng dữ liệu dạng bảng (DataFrame). Seaborn vẫn trả về trục Matplotlib để tùy chỉnh khi cần.

**Mục tiêu học tập:** chuẩn bị chuỗi dữ liệu theo thời gian bằng pandas; tạo biểu đồ đường có ý nghĩa bằng Matplotlib; dùng Seaborn để so sánh phân khúc; phân biệt ngày 0 với ngày chưa có dữ liệu; tính đường trung bình trượt đúng cách; chọn trục, nhãn và chú thích có trách nhiệm; chuyển quan sát từ biểu đồ thành câu hỏi phân tích tiếp theo.

## 2. Bắt đầu từ câu hỏi kinh doanh và hợp đồng chỉ số

Trước khi viết hàm vẽ, cần thống nhất **metric contract**:

| Thuộc tính | Ví dụ trong bài |
| --- | --- |
| Quyết định | Có cần điều tra biến động số lượt đặt thuê thành công trong hai tuần gần nhất không? |
| Metric | Số booking hợp lệ ở trạng thái được xác nhận, tính theo ngày ghi nhận được thống nhất |
| Đơn vị | Lượt đặt thuê duy nhất/ngày, không phải sự kiện nhấn nút hoặc số lần thanh toán thử lại |
| Grain đầu vào | Một dòng cho mỗi ngày sau khi đối soát và tổng hợp theo booking_id |
| Múi giờ | Ngày nghiệp vụ theo Asia/Ho_Chi_Minh (UTC+07:00) |
| Độ đầy đủ | Chỉ công bố số cuối cùng khi pipeline và nguồn đã xác nhận ngày đó COMPLETE |
| Phạm vi | Thị trường, ứng dụng/kênh, loại booking và quy tắc loại giao dịch thử |
| Cách so sánh | Số lượt/ngày; nếu so nhiều nhóm thì giữ cùng định nghĩa và mốc thời gian |

**Điều quan trọng:** một ngày không có bản ghi trong bảng giao dịch chưa chứng minh doanh số bằng 0. Chỉ khi biết ngày có hoạt động, nguồn đã đầy đủ và không có đơn hợp lệ, mới có thể ghi giá trị **0**. Ngày nguồn PARTIAL hay chưa tới hạn phải thể hiện là **chưa biết**, không ép thành 0 để làm đẹp biểu đồ.

Trục thời gian phải tương ứng câu hỏi. Số booking theo **ngày** cho thấy biến động ngắn hạn; theo **tuần** giảm nhiễu nhưng có thể che sự cố một ngày; theo **tháng** phù hợp nhìn tăng trưởng dài hơn nhưng có độ trễ lớn. Khi đổi tần suất, cần xác định nên dùng **tổng**, **trung bình**, **tỷ lệ** hay một chỉ số tổng hợp khác.

## 3. Chọn biểu đồ phù hợp với dữ liệu xu hướng

| Loại biểu đồ | Khi phù hợp | Cẩn trọng |
| --- | --- | --- |
| **Đường (line plot)** | Theo dõi chuỗi thời gian liên tục với các kỳ cách đều hoặc có mốc thật | Đường nối qua điểm thiếu có thể gợi ý có dữ liệu mà thực tế không có |
| **Điểm (scatter plot)** | Thời điểm không đều, ít quan sát hoặc cần thấy các sự kiện riêng lẻ | Không nên nối thành xu hướng trơn nếu khoảng cách thời gian không được hiểu rõ |
| **Cột theo thời gian (bar chart)** | So tổng theo tuần/tháng hoặc các ngày rời rạc | Trục giá trị nên bắt đầu từ 0; không dùng để ám chỉ liên tục khi kỳ khác độ dài |
| **Nhiều đường theo nhóm** | So các phân khúc trên cùng chỉ số và đơn vị | Quá nhiều nhóm khiến biểu đồ rối; tỷ lệ cần có mẫu số |
| **Ô nhỏ (small multiples)** | So nhiều nhóm có biến động khác nhau mà không muốn nhiều đường chồng lên nhau | Giữ cách chuẩn hóa trục nhất quán khi mục tiêu là so độ lớn |
| **Đường trung bình trượt** | Làm giảm nhiễu ngày và thấy xu hướng nền | Không dùng để che dữ liệu thiếu; cho biết cửa sổ và quy tắc quan sát |

Với một KPI đếm theo ngày, biểu đồ đường kèm marker thường là điểm xuất phát tốt. Với hai KPI khác đơn vị, chẳng hạn số booking và tỷ lệ hoàn tất, **không vội ghép hai trục y** vì dễ tạo tương quan thị giác giả. Thường nên đặt ở hai biểu đồ riêng dùng cùng trục thời gian.

## 4. Chuẩn bị dữ liệu: một dòng cho một ngày

Chúng ta dùng **14 ngày giả định từ 01 đến 14/11/2026** của một nền tảng đặt thuê. Đây là dữ liệu học tập, không phải dữ liệu thật.

| Ngày | Booking quan sát được | Trạng thái nạp dữ liệu | Booking được phép công bố |
| --- | ---: | --- | ---: |
| 01/11 | 98 | COMPLETE | 98 |
| 02/11 | 104 | COMPLETE | 104 |
| 03/11 | 108 | COMPLETE | 108 |
| 04/11 | 111 | COMPLETE | 111 |
| 05/11 | 0 | COMPLETE | **0** |
| 06/11 | 120 | COMPLETE | 120 |
| 07/11 | 22 | PARTIAL | **Chưa biết** |
| 08/11 | 113 | COMPLETE | 113 |
| 09/11 | 123 | COMPLETE | 123 |
| 10/11 | 127 | COMPLETE | 127 |
| 11/11 | 130 | COMPLETE | 130 |
| 12/11 | 138 | COMPLETE | 138 |
| 13/11 | 141 | COMPLETE | 141 |
| 14/11 | 145 | COMPLETE | 145 |

Trong tình huống minh họa, **05/11** là ngày có lịch kinh doanh và đã đối soát nguồn đủ; không có booking hợp lệ nên **0 là giá trị thật**. Ngược lại, 07/11 chỉ có 22 booking **đã quan sát được**, chưa phải số cuối cùng. Nếu biểu diễn 22 như một điểm đã chốt, người xem có thể tưởng số lượt đặt thuê giảm đột ngột; nếu điền 0 còn làm sai nặng hơn.

Một bộ dữ liệu sẵn sàng vẽ cần:

1. **Cột thời gian có kiểu date/datetime**, không phải chuỗi được sắp xếp tùy ý.
2. **Một dòng trên mỗi ngày và mỗi phân khúc cần biểu diễn**, không còn trùng do JOIN.
3. **Các ngày thiếu vẫn hiện diện** trong trục thời gian nhờ lịch ngày hoặc date spine.
4. **Thông tin độ đầy đủ**, để xác định giá trị nào có thể công bố.
5. **Đơn vị đo nhất quán** và dữ liệu đã xác nhận không âm nếu là số lượt.

## 5. Ví dụ Matplotlib đầy đủ: vẽ dữ liệu thực, giữ khoảng trống cho ngày chưa biết

Đoạn mã dưới đây sử dụng **pandas** và **Matplotlib**. Có thể chạy trong notebook hoặc một chương trình Python có hai thư viện này; dữ liệu được tạo ngay trong mã, không cần tải file ngoài. Mã minh họa logic, không thực hiện kiểm thử trên hệ thống nghiệp vụ thật.

~~~python
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# 14 ngày liên tiếp; 07/11 chỉ có dữ liệu một phần.
daily = pd.DataFrame({
    "date": pd.date_range("2026-11-01", periods=14, freq="D"),
    "observed_bookings": [
        98, 104, 108, 111, 0, 120, 22,
        113, 123, 127, 130, 138, 141, 145,
    ],
    "load_state": [
        "COMPLETE", "COMPLETE", "COMPLETE", "COMPLETE",
        "COMPLETE", "COMPLETE", "PARTIAL", "COMPLETE",
        "COMPLETE", "COMPLETE", "COMPLETE", "COMPLETE",
        "COMPLETE", "COMPLETE",
    ],
})

daily["date"] = pd.to_datetime(daily["date"])
daily = daily.sort_values("date").reset_index(drop=True)

# Kiểm tra grain, chuỗi ngày và các giá trị đầu vào.
assert daily["date"].is_unique
assert len(daily) == 14
assert (daily["date"].diff().dropna() == pd.Timedelta(days=1)).all()
assert (daily["observed_bookings"] >= 0).all()

# Tuyệt đối không coi số PARTIAL là giá trị đã hoàn tất.
daily["bookings"] = (
    pd.to_numeric(daily["observed_bookings"])
      .where(daily["load_state"].eq("COMPLETE"))
)

# Trung bình trượt 3 ngày, yêu cầu đủ cả 3 giá trị.
# Nếu một ngày trong cửa sổ chưa hoàn chỉnh, kết quả MA3 là NaN.
daily["ma3"] = daily["bookings"].rolling(
    window=3, min_periods=3
).mean()

assert daily.loc[daily["date"].eq("2026-11-05"), "bookings"].iloc[0] == 0
assert pd.isna(
    daily.loc[daily["date"].eq("2026-11-07"), "bookings"].iloc[0]
)
assert daily["bookings"].notna().sum() == 13

fig, ax = plt.subplots(figsize=(11, 5))

ax.plot(
    daily["date"], daily["bookings"],
    marker="o", linewidth=1.8, label="Booking/ngày đã xác minh"
)
ax.plot(
    daily["date"], daily["ma3"],
    linewidth=2.2, linestyle="--",
    label="Trung bình trượt 3 ngày (đủ 3 ngày)"
)

# Đánh dấu ngày chưa được phép công bố số cuối cùng.
missing_day = pd.Timestamp("2026-11-07")
ax.axvline(
    missing_day, linestyle=":", alpha=0.8,
    label="07/11: dữ liệu PARTIAL"
)

ax.annotate(
    "05/11: 0 đã xác minh",
    xy=(pd.Timestamp("2026-11-05"), 0),
    xytext=(pd.Timestamp("2026-11-02"), 35),
    arrowprops={"arrowstyle": "->"},
)

ax.set_title("Xu hướng số lượt đặt thuê đã xác minh, 01–14/11/2026")
ax.set_xlabel("Ngày theo giờ Việt Nam")
ax.set_ylabel("Lượt đặt thuê thành công/ngày")
ax.set_ylim(bottom=0)
ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.grid(axis="y", alpha=0.25)
ax.legend()
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

### Cách đọc hình và các phép kiểm tra

- Có **14 ngày** trên trục thời gian nhưng chỉ **13 ngày có số được xác nhận**.
- Ngày **05/11 bằng 0** nằm đúng trên trục tung vì đã COMPLETE.
- Ngày **07/11 là NaN**, Matplotlib **ngắt nét đường** qua điểm này; đường không tự nối hai ngày có khoảng trống dữ liệu.
- Đường **MA3** xuất hiện khi có đủ ba ngày liên tiếp được xác minh; nó cũng có các đoạn trống quanh ngày PARTIAL.
- Các giá trị 22 booking đã quan sát ngày 07/11 không biến mất khỏi bảng dữ liệu gốc, nhưng **không xuất hiện như một chỉ số đã chốt** trên đường xu hướng.

Theo bộ dữ liệu đã xác minh, tổng booking của **13 ngày COMPLETE** là **1.458 lượt**. Đây là tổng trên tập ngày đủ dữ liệu, **không phải tổng trọn 14 ngày**, vì ngày 07/11 chưa biết.

**Lưu ý:** nếu ngày thiếu không có dòng trong DataFrame, biểu đồ đường có thể nối từ ngày 06 sang 08/11. Vì vậy, cần **tạo đủ lịch ngày trước**, rồi để giá trị thiếu là NaN. Chỉ thay dữ liệu thiếu bằng 0 khi có bằng chứng nguồn đã COMPLETE và ngày đó không phát sinh giao dịch.

## 6. Kiểm soát tần suất: ngày, tuần, tháng và trung bình

Xu hướng có thể thay đổi đáng kể theo cách tổng hợp. Cần chọn toán tử phù hợp với ý nghĩa KPI:

| Metric | Khi gộp ngày thành tuần/tháng | Lý do |
| --- | --- | --- |
| **Số booking, số giao dịch, giá trị đơn gộp** | Thường dùng **SUM** trên kỳ **đủ dữ liệu** | Đây là các đại lượng cộng dồn được theo thời gian |
| **Tỷ lệ chuyển đổi** | Tính lại **tổng tử số / tổng mẫu số** | Không lấy trung bình các tỷ lệ ngày khi mẫu số khác nhau |
| **Giá trị trung bình/đơn** | Tổng giá trị / tổng đơn hợp lệ | Không lấy trung bình không trọng số các bình quân ngày |
| **Người dùng hoạt động duy nhất** | Đếm DISTINCT trên **cả kỳ** | Tổng người dùng duy nhất mỗi ngày sẽ đếm trùng người hoạt động nhiều ngày |
| **Số dư/tồn kho tại một thời điểm** | Dùng trạng thái **cuối kỳ** hoặc quy tắc snapshot | Không thể lấy SUM của số dư từng ngày thành số dư tháng |

### Ví dụ hai khoảng bảy ngày

Chia dữ liệu ví dụ thành hai khoảng **01–07/11** và **08–14/11**:

- **01–07/11:** có sáu ngày COMPLETE, một ngày PARTIAL; tổng **đã quan sát đủ** của sáu ngày đầu là **541**, nhưng **không được gọi 541 là tổng tuần**.
- **08–14/11:** cả bảy ngày COMPLETE, tổng booking là **917**, trung bình **917/7 = 131 lượt/ngày**. Có thể công bố tổng khoảng này theo quy tắc giả định.

Mã tổng hợp minh họa tiếp nối biến daily ở mục trước:

~~~python
daily["period_7d"] = daily["date"].apply(
    lambda d: "01–07/11" if d <= pd.Timestamp("2026-11-07") else "08–14/11"
)
daily["is_complete"] = daily["load_state"].eq("COMPLETE")

periods = (
    daily.groupby("period_7d", sort=False)
         .agg(
             expected_days=("date", "size"),
             complete_days=("is_complete", "sum"),
             sum_of_complete_days=("bookings", "sum"),
         )
         .reset_index()
)

periods["period_complete"] = (
    periods["complete_days"] == periods["expected_days"]
)
periods["published_total"] = periods["sum_of_complete_days"].where(
    periods["period_complete"]
)

print(periods)
assert not periods.loc[0, "period_complete"]
assert pd.isna(periods.loc[0, "published_total"])
assert periods.loc[1, "period_complete"]
assert periods.loc[1, "published_total"] == 917
~~~

Hàm sum của pandas bỏ qua NaN theo mặc định; **nếu không kiểm tra completeness**, nó vẫn trả về 541 cho tuần đầu và dễ khiến analyst công bố số liệu thiếu như một tổng hoàn chỉnh. Cột period_complete và published_total giải quyết đúng vấn đề này.

**So sánh công bằng:** hai kỳ phải có cùng phạm vi, số ngày kinh doanh và chính sách hoàn tất. Nếu kỳ hiện tại chỉ có bốn ngày đã được xác minh, không nên so tổng bốn ngày với tổng bảy ngày của kỳ trước rồi kết luận tốc độ kinh doanh giảm.

## 7. Đường trung bình trượt (moving average): làm mượt nhưng không được bịa điểm

Trung bình trượt \(k\) kỳ của một chuỗi \(x_t\) được viết:

\[
MA_k(t)=\frac{1}{k}\sum_{j=0}^{k-1}x_{t-j},
\]

với điều kiện **tất cả \(k\) giá trị trong cửa sổ đã được quan sát hợp lệ** theo quy tắc bài học.

Với ba ngày 01–03/11:

\[
MA_3(03/11)=\frac{98+104+108}{3}=103{,}33.
\]

Với ba ngày 03–05/11:

\[
MA_3(05/11)=\frac{108+111+0}{3}=73.
\]

Ngày 0 đã xác minh **phải được tính trong trung bình**. Ngày 07/11 chỉ có dữ liệu PARTIAL **không được điền 22 hoặc 0** vào phép tính MA3 đã chốt. Khi dùng window=3 và min_periods=3, các trung bình liên quan điểm thiếu sẽ trở thành NaN.

| Kỹ thuật | Nên dùng khi | Rủi ro |
| --- | --- | --- |
| **Moving average 3 ngày** | Cần giảm nhiễu ngày, giữ khả năng thấy thay đổi tương đối nhanh | Có thể làm mờ biến động xảy ra trong một ngày |
| **Moving average 7 ngày** | Chuỗi hàng ngày có chu kỳ theo thứ trong tuần | Có độ trễ, cần đủ bảy ngày dữ liệu trong cửa sổ |
| **Trung vị trượt** | Dữ liệu có ngoại lệ cực trị cần xem xu hướng điển hình | Che mất đỉnh bất thường có ý nghĩa kinh doanh |
| **Đường làm mượt có mô hình** | Khám phá xu hướng dài hạn với dữ liệu dày | Phụ thuộc giả định và tham số, không phải số liệu quan sát gốc |

**Luôn hiển thị hoặc cho truy cập dữ liệu gốc** khi biểu đồ có đường làm mượt. Một đường trượt có xu hướng lên không chứng minh hiệu ứng của một thay đổi sản phẩm; có thể là mùa vụ, thay đổi cơ cấu khách hàng, quảng cáo, giá hoặc lỗi đo lường.

## 8. Seaborn: so sánh xu hướng giữa các phân khúc

Khi câu hỏi chuyển từ “toàn nền tảng tăng hay giảm?” sang “**App và Web thay đổi tỷ lệ hoàn tất khác nhau không?**”, có thể dùng Seaborn để biểu diễn hai chuỗi theo màu/nhóm.

Ví dụ dưới đây là **bộ dữ liệu giả định độc lập** với 14 ngày booking ở trên. Nó chứa **tổng checkout bắt đầu** và **checkout hoàn tất** trong bốn tuần có dữ liệu đã được xác nhận đầy đủ. Mỗi hàng là một tổ hợp **tuần × kênh**, không phải một checkout cá nhân.

| Tuần bắt đầu | Kênh | Checkout bắt đầu | Checkout hoàn tất | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| 02/11/2026 | App | 1.000 | 210 | 21,00% |
| 02/11/2026 | Web | 800 | 150 | 18,75% |
| 09/11/2026 | App | 1.000 | 220 | 22,00% |
| 09/11/2026 | Web | 840 | 168 | 20,00% |
| 16/11/2026 | App | 1.050 | 231 | 22,00% |
| 16/11/2026 | Web | 870 | 174 | 20,00% |
| 23/11/2026 | App | 1.120 | 252 | 22,50% |
| 23/11/2026 | Web | 875 | 175 | 20,00% |

~~~python
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns

weekly = pd.DataFrame(
    [
        ("2026-11-02", "App", 1000, 210),
        ("2026-11-02", "Web", 800, 150),
        ("2026-11-09", "App", 1000, 220),
        ("2026-11-09", "Web", 840, 168),
        ("2026-11-16", "App", 1050, 231),
        ("2026-11-16", "Web", 870, 174),
        ("2026-11-23", "App", 1120, 252),
        ("2026-11-23", "Web", 875, 175),
    ],
    columns=["week", "channel", "starts", "completions"],
)

weekly["week"] = pd.to_datetime(weekly["week"])
assert not weekly.duplicated(["week", "channel"]).any()
assert (weekly["starts"] > 0).all()
assert (weekly["completions"] <= weekly["starts"]).all()

# Tỷ lệ tính từ tử số và mẫu số, không từ trung bình các phần trăm.
weekly["completion_pct"] = (
    100 * weekly["completions"] / weekly["starts"]
)

fig, ax = plt.subplots(figsize=(10, 5))
sns.lineplot(
    data=weekly.sort_values(["channel", "week"]),
    x="week", y="completion_pct", hue="channel",
    marker="o", ax=ax,
)

ax.set_title("Xu hướng tỷ lệ hoàn tất theo kênh (dữ liệu minh họa)")
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("Tỷ lệ hoàn tất checkout (%)")
ax.set_ylim(bottom=0)
ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.grid(axis="y", alpha=0.25)
ax.legend(title="Kênh")
fig.autofmt_xdate()
fig.tight_layout()
plt.show()
~~~

Nhìn hình có thể đặt giả thuyết: App tăng nhẹ, Web dao động quanh 20%. Nhưng chưa thể kết luận thay đổi của App do một tính năng hay chiến dịch. Chênh lệch tỷ lệ có thể do thành phần người dùng, thời gian, ưu đãi, thiết bị và các yếu tố khác; để nói về tác động cần thiết kế kiểm định hoặc thử nghiệm thích hợp.

**Lưu ý về Seaborn:** khi dữ liệu có nhiều dòng cho cùng một tổ hợp trục x và nhóm, hàm vẽ có thể tự tổng hợp chúng theo mặc định. Hãy **tự tổng hợp đúng grain** trước khi vẽ, đặc biệt với tỷ lệ; bộ dữ liệu ở đây có đúng một hàng mỗi tuần × kênh, nên các điểm thể hiện tỷ lệ đã tính sẵn.

## 9. Vì sao không được lấy trung bình không trọng số các tỷ lệ?

Giả sử một kỳ có hai nhóm checkout:

- Nhóm A: 9 lượt hoàn tất trên 10 lượt bắt đầu, tỷ lệ **90%**.
- Nhóm B: 100 lượt hoàn tất trên 1.000 lượt bắt đầu, tỷ lệ **10%**.

Trung bình cộng hai tỷ lệ là \((90\%+10\%)/2=50\%\), **không phản ánh tỷ lệ chung** khi hai mẫu số rất khác nhau.

Tỷ lệ đúng trên toàn bộ checkout là:

\[
C=\frac{9+100}{10+1000}\times100\%
=\frac{109}{1010}\times100\%
\approx 10{,}79\%.
\]

Để vẽ xu hướng tỷ lệ theo tuần, hãy tính **tổng completions / tổng starts** cho từng tuần và phân khúc. Không vẽ trung bình cộng của các tỷ lệ phiên/người dùng nếu mục tiêu là tỷ lệ trên checkout.

Nguyên tắc tổng quát:

\[
\text{Tỷ lệ toàn bộ}
=\frac{\sum_g \text{tử số}_g}{\sum_g \text{mẫu số}_g},
\]

không phải trung bình không trọng số theo nhóm. Khi tỷ trọng nhóm thay đổi, tỷ lệ toàn bộ cũng có thể đổi dù tỷ lệ trong từng nhóm không đổi (**hiệu ứng cơ cấu**). Biểu đồ phân khúc và số lượng mẫu giúp người xem kiểm tra điều đó.

## 10. Chọn trục, nhãn và chú thích không gây hiểu lầm

Một biểu đồ dùng để ra quyết định cần có:

1. **Tiêu đề trả lời câu hỏi:** “Số booking hợp lệ theo ngày, 01–14/11/2026” tốt hơn “Chart 1”.
2. **Đơn vị trên trục:** lượt/ngày, VND, tỷ lệ %, điểm phần trăm; không dùng chung một trục cho các đại lượng khác nhau.
3. **Mốc thời gian rõ:** ngày sự kiện hay ngày nạp, timezone, ngày/tuần/tháng, khoảng dữ liệu.
4. **Nhãn độ hoàn chỉnh:** ngày chưa nhận đủ, số liệu sơ bộ, kỳ đã khóa, ngày không kinh doanh.
5. **Chú thích đường:** thực đo, trung bình trượt, dự báo, mục tiêu hoặc nhóm so sánh.
6. **Nguồn và ngày làm mới:** để người đọc biết khi nào cần kiểm tra lại.

### Trục y có nhất thiết bắt đầu từ 0?

- Với **biểu đồ cột** biểu diễn độ lớn, trục y không bắt đầu 0 có thể khiến chênh lệch trông phóng đại, nên mặc định bắt đầu 0.
- Với **biểu đồ đường** theo thời gian, có thể dùng phạm vi y hẹp hơn để nhìn biến động nhỏ, **nếu công bố rõ trục và tránh làm sai cảm nhận về độ lớn**. Khi trình bày cho người không chuyên, một biểu đồ so độ lớn có trục 0 thường dễ hiểu hơn.
- Với **tỷ lệ** đang đo bằng phần trăm, nên ghi rõ đơn vị; nếu giới hạn trục không đến 100%, người xem vẫn phải thấy mốc và phạm vi.

Không cắt ngắn phần lớn trục x để tạo ấn tượng xu hướng chỉ đi lên; không chọn duy nhất các ngày tăng trưởng đẹp; không nối đường qua khoảng dữ liệu không tồn tại mà thiếu chú thích. Nếu dùng **hai trục y**, giải thích rõ lý do và cẩn thận vì việc đổi tỷ lệ hai trục có thể làm hai đường nhìn tương quan mạnh dù dữ liệu không chứng minh điều đó.

### Các ghi chú hữu ích nhưng không được thay bằng suy luận nhân quả

Có thể thêm đường đứng tại thời điểm thay đổi giao diện, một vùng tô thể hiện kỳ chưa đủ dữ liệu hoặc đường ngang cho mục tiêu KPI. Chúng giúp định hướng đọc hình. **Trùng thời điểm không chứng minh nguyên nhân**: một thay đổi doanh số sau phát hành vẫn có thể do quảng cáo, lễ tết, xu hướng thị trường hoặc thay đổi tracking.

## 11. Từ biểu đồ mô tả đến phân tích đáng tin

Sau khi vẽ xu hướng, một analyst nên đi theo các câu hỏi kiểm tra:

| Dấu hiệu trên hình | Câu hỏi tiếp theo | Phương pháp hữu ích |
| --- | --- | --- |
| Số booking giảm đột ngột | Ngày đó thực sự có ít booking hay pipeline thiếu dữ liệu? | Đối soát nguồn, load audit, số event đến muộn |
| Đường có xu hướng đi lên | Tăng do nhiều người dùng hơn hay tỷ lệ hoàn tất cao hơn? | Metric tree, phân rã quy mô × tần suất × chuyển đổi |
| Có mẫu lặp theo thứ trong tuần | Tăng trưởng có thực sự khác mùa vụ? | Phân tích theo thứ/ngày, so sánh các kỳ tương ứng |
| App và Web tách nhau | Khác biệt có do cơ cấu người dùng hoặc tỷ trọng nguồn? | Phân khúc, tính lại tỷ lệ có trọng số, khoảng bất định |
| Số ngày gần đây rất thấp | Dữ liệu đã đủ cửa sổ ghi nhận chưa? | Cohort maturity, watermark, trạng thái chốt |
| Xu hướng đổi sau phát hành | Đây là hiệu ứng sản phẩm hay yếu tố đồng thời? | A/B test hoặc thiết kế nhân quả phù hợp |
| Biểu đồ rất nhiễu | Nên thêm cửa sổ làm mượt hay đổi mức tổng hợp? | MA3/MA7, gộp tuần, nhưng giữ dữ liệu gốc và kiểm tra thiếu |

Biểu đồ là **công cụ khám phá và giao tiếp**, không phải một phép kiểm định tự động. Với dự báo, cần chia dữ liệu theo thời gian, đánh giá ngoài mẫu, xem mùa vụ và thể hiện khoảng bất định khi cần. Với thử nghiệm, cần bảo đảm các nhánh được đo bằng cùng sự kiện và đầy đủ như nhau trước khi suy ra tác động.

**Ví dụ kết luận đúng mức:** “Các ngày có dữ liệu COMPLETE từ 08 đến 14/11 có tổng 917 booking; chuỗi được xác minh cho thấy số lượt/ngày tăng từ 113 lên 145 trong giai đoạn đó. Ngày 07/11 vẫn PARTIAL, không được diễn giải là ngày giảm doanh số. Nên đối soát bổ sung 07/11 và phân rã booking theo nguồn người dùng, tỷ lệ hoàn tất trước khi quy thay đổi cho một sáng kiến.”

## 12. Xuất biểu đồ và lưu bối cảnh để tái lập

Một biểu đồ được dán vào slide hoặc báo cáo có thể mất bối cảnh nếu không kèm các thông tin cần thiết. Khi lưu hình, nên giữ:

- Phiên bản truy vấn/logic xử lý dữ liệu, ngày trích xuất, trạng thái chốt và bộ lọc.
- Định nghĩa metric, đơn vị, múi giờ, tần suất và quy tắc làm sạch.
- Phiên bản thư viện/môi trường khi cần tái lập; đường trung bình trượt và tham số.
- Tiêu đề, chú thích, nguồn, ngày làm mới và số lượng điểm hoàn chỉnh/không hoàn chỉnh.
- Dữ liệu tổng hợp làm đầu vào hình (theo quyền truy cập phù hợp), để người kiểm tra đối soát.

Sau khi tạo fig, có thể lưu hình bằng:

~~~python
# Đặt ngay trước plt.show() trong chương trình tạo fig.
fig.savefig("booking_trend_nov_2026.png", dpi=160, bbox_inches="tight")
~~~

Ở đây đường dẫn là **ví dụ khi người học tự chạy**, không phải một file được tạo trong bài học. Với dữ liệu nhạy cảm, cần hạn chế cột và độ chi tiết của dữ liệu đi kèm, không ghi thông tin cá nhân vào nhãn hay metadata công khai.

Một biểu đồ đã được xuất không đồng nghĩa dữ liệu bất biến: nếu pipeline backfill, cần ghi **as_of / phiên bản** của dữ liệu tạo ra hình và, khi cần, phát hành lại kết quả có giải thích.

## 13. Bài tập thực hành

### Đề bài

Một cửa hàng số có dữ liệu **giả định, độc lập với ví dụ chính** sau:

| Ngày | Số đơn quan sát | Load state |
| --- | ---: | --- |
| 01/12 | 20 | COMPLETE |
| 02/12 | 25 | COMPLETE |
| 03/12 | 0 | COMPLETE |
| 04/12 | 8 | PARTIAL |
| 05/12 | 30 | COMPLETE |
| 06/12 | 35 | COMPLETE |
| 07/12 | 40 | COMPLETE |

Hãy tự giải trước khi đọc phần đối chiếu:

1. Khi vẽ biểu đồ đường số đơn đã chốt, những ngày nào có số và ngày nào phải là NaN?
2. Vì sao không được vẽ 04/12 bằng 0 hoặc 8 như số đã xác minh?
3. Tính MA3 **yêu cầu đủ ba ngày liên tiếp** tại 03/12, 05/12, 06/12 và 07/12.
4. Có thể công bố **tổng số đơn của cả bảy ngày** không? Tổng đã xác minh của các ngày COMPLETE là bao nhiêu?
5. Nếu muốn đưa ra khuyến nghị “cửa hàng đang tăng trưởng mạnh”, cần thêm những kiểm tra nào?

### Tự đối chiếu

- Ngày 01, 02, 03, 05, 06, 07/12 có trạng thái COMPLETE, nên giữ nguyên giá trị bao gồm **0 đã xác minh** của 03/12. Ngày 04/12 **PARTIAL**, cần biểu diễn NaN/đứt đường ở chuỗi đã chốt.
- Số 8 ngày 04/12 chỉ là **quan sát chưa hoàn chỉnh**; đổi thành 0 là bịa thiếu thành không bán, còn dùng 8 làm điểm cuối cùng có thể khiến người xem chẩn đoán sai.
- **MA3 tại 03/12:** \((20+25+0)/3=15\). **Tại 05/12** không xác định (cửa sổ 03–05 chứa 04/12 thiếu). **Tại 06/12** không xác định (cửa sổ 04–06 vẫn chứa 04/12 thiếu). **Tại 07/12:** \((30+35+40)/3=35\).
- Tổng trên **sáu ngày COMPLETE** là \(20+25+0+30+35+40=\mathbf{150}\) đơn. **Chưa đủ cơ sở công bố tổng của cả bảy ngày** vì 04/12 chưa hoàn chỉnh.
- Cần xem đủ dữ liệu nguồn và khả năng backfill, lịch kinh doanh, chu kỳ tuần/mùa vụ, định nghĩa đơn hợp lệ, thay đổi cơ cấu người dùng, các nguồn biến động và mức bất định. Một xu hướng ngắn chưa tự chứng minh tăng trưởng bền vững hoặc hiệu quả của can thiệp.

## 14. Checklist tự kiểm trước khi chia sẻ biểu đồ xu hướng

- [ ] Câu hỏi kinh doanh, metric, grain, đơn vị và phạm vi lọc đã rõ.
- [ ] Trục thời gian đúng kiểu datetime/date, timezone và tần suất đã thống nhất.
- [ ] Dữ liệu được tổng hợp một dòng mỗi thời điểm/nhóm; không bị nhân bản do JOIN.
- [ ] Chuỗi thời gian có đủ ngày kỳ vọng từ bảng lịch, kể cả ngày không có dòng giao dịch.
- [ ] Giá trị 0 chỉ xuất hiện khi được xác minh **thật sự bằng 0**; ngày chưa đủ dữ liệu vẫn là NaN/NULL có trạng thái riêng.
- [ ] Các phép SUM/AVG/ratio theo tuần/tháng tính đúng định nghĩa; kiểm tra completeness trước khi công bố tổng.
- [ ] Tỷ lệ tính bằng **tổng tử số / tổng mẫu số**, không lấy trung bình không trọng số của các phần trăm.
- [ ] Đường moving average công bố cửa sổ, min_periods và xử lý ngày thiếu.
- [ ] Trục, nhãn, tiêu đề, chú giải, nguồn và ngày làm mới đủ giúp người khác đọc đúng.
- [ ] Không dùng biểu đồ nhiều trục hoặc trục cắt để tạo cảm nhận chênh lệch bị phóng đại.
- [ ] Phân khúc có cùng định nghĩa metric và các kỳ đều đủ quan sát; mẫu số nhỏ được lưu ý.
- [ ] Đã phân biệt quan sát xu hướng với kết luận nguyên nhân, độ tin cậy thống kê và dự báo.
- [ ] Mã, dữ liệu tổng hợp và phiên bản phù hợp có thể tái lập; không lộ dữ liệu nhạy cảm.

**Ghi nhớ:** Một biểu đồ xu hướng tốt không chỉ **vẽ được đường**. Nó phải tôn trọng **dữ liệu nào đã được xác minh, dữ liệu nào còn thiếu, cách tính metric, mức tổng hợp và giới hạn suy luận**. Matplotlib giúp kiểm soát hình thức, Seaborn giúp so sánh nhóm thuận tiện; chất lượng quyết định vẫn phụ thuộc vào cách chuẩn bị dữ liệu và cách giải thích biểu đồ một cách có căn cứ.
