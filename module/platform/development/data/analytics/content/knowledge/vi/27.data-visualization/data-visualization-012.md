# Phân biệt biểu đồ khám phá với biểu đồ phục vụ trình bày

## Mục tiêu học tập

Trong chương **Trực quan hóa dữ liệu** của module **DATA_ANALYTICS**, một biểu đồ có thể phục vụ hai mục đích rất khác nhau:

- **Khám phá dữ liệu (exploratory visualization):** giúp người phân tích tìm cấu trúc, ngoại lệ, nhóm khác biệt, chất lượng dữ liệu và giả thuyết cần kiểm tra.
- **Trình bày kết quả (explanatory/presentation visualization):** giúp một người xem cụ thể hiểu một phát hiện đã được đối soát, mức độ bất định của phát hiện, và bước quyết định tiếp theo.

Cả hai đều có giá trị. Sai lầm thường gặp là **lấy nguyên dashboard khám phá nhiều ô đưa vào slide lãnh đạo** rồi hy vọng người xem tự tìm thông điệp; hoặc ngược lại, **vẽ ngay một biểu đồ có thông điệp mạnh trước khi kiểm tra dữ liệu**, khiến câu chuyện đẹp nhưng bằng chứng yếu.

Sau bài học, bạn có thể:

1. Phân biệt **mục tiêu, khán giả, câu hỏi, mức độ hoàn thiện và tính tương tác** của hai loại biểu đồ.
2. Xây dựng **hợp đồng dữ liệu** gồm đơn vị quan sát, mẫu số, kỳ đo, nguồn và giới hạn suy luận trước khi vẽ.
3. Dùng Python hoặc R để tạo **bộ biểu đồ khám phá đa góc nhìn**, sau đó chọn một thông điệp phù hợp để thiết kế **biểu đồ trình bày tập trung**.
4. Chọn chart type theo câu hỏi: **so sánh, xu hướng, phân phối, mối liên hệ, thành phần và bất định**.
5. Đánh giá trung thực **trục, tỷ lệ, màu, thứ tự, chú thích, nhãn, khoảng bất định và mức độ dễ tiếp cận**.
6. Viết **tiêu đề kết luận có điều kiện**, chú thích phát hiện và lời giải thích “được phép nói gì / chưa thể nói gì”.
7. Phân biệt **phát hiện EDA**, **bằng chứng xác nhận**, **liên hệ thống kê** và **kết luận nhân quả**.
8. Bàn giao biểu đồ kèm **nguồn số liệu, phiên bản định nghĩa KPI, code, ngày trích xuất và kiểm tra QA** để có thể tái lập.

> **Dữ liệu trong bài hoàn toàn giả lập** nhằm thực hành trực quan hóa. Những biến động theo tuần không được dùng làm bằng chứng về tác động của một chương trình thật. Các biểu đồ dưới đây chủ yếu mô tả số liệu; muốn đưa ra kết luận thống kê hay nhân quả phải có thiết kế và giả định bổ sung.

## 1. Hai loại biểu đồ khác nhau ở câu hỏi mà chúng phục vụ

### 1.1. Biểu đồ khám phá: “Điều gì đang xảy ra?”

Trong khám phá, người phân tích **chưa biết chính xác** phát hiện sẽ là gì. Quy trình là lặp đi lặp lại:

\[
\text{Câu hỏi mở}
\rightarrow
\text{Vẽ thử}
\rightarrow
\text{Phát hiện mẫu hình}
\rightarrow
\text{Kiểm tra dữ liệu}
\rightarrow
\text{Đào sâu hoặc loại giả thuyết}.
\]

Một hình có thể chứa nhiều đường, nhiều phân nhóm, các điểm bất thường và các phép biến đổi. Thường cần:

- Xem **phân phối đầy đủ**, kể cả outlier và missing.
- So nhiều **mẫu số, nhóm, đơn vị đo và khoảng thời gian**.
- Kiểm tra **số lượng quan sát** trước khi diễn giải tỷ lệ.
- Chuyển đổi giữa histogram, scatter, line plot, facet, box plot.
- Phóng to đoạn nghi vấn, xem tooltip, lọc theo cohort.
- Giữ cả những biểu đồ **không dẫn tới thông điệp đáng kể**, vì chúng phục vụ kiểm tra giả thuyết.

**Thành phẩm quan trọng của EDA không nhất thiết là một slide đẹp**; có thể là nhật ký phát hiện, bảng kiểm chất lượng dữ liệu hoặc danh sách câu hỏi cần xác nhận.

### 1.2. Biểu đồ trình bày: “Người xem cần hiểu điều gì?”

Trong trình bày, câu hỏi đã được làm rõ hơn:

> “Từ dữ liệu đã được kiểm tra, một người ra quyết định cần nhớ phát hiện nào, độ tin cậy đến đâu và nên làm gì tiếp?”

Quy trình thường là:

\[
\text{Phát hiện đã kiểm tra}
\rightarrow
\text{Thông điệp}
\rightarrow
\text{Chọn bằng chứng}
\rightarrow
\text{Thiết kế hình}
\rightarrow
\text{Đọc thử với khán giả}.
\]

Đặc điểm:

- **Một kết luận chính** trên mỗi hình hoặc slide.
- Thông điệp nằm ở **tiêu đề**, không giấu trong phần thuyết minh.
- Những số liệu cần thiết được giữ lại; chi tiết còn lại chuyển thành **phụ lục có thể truy xuất**.
- Ưu tiên **chữ đọc được, nhãn trực tiếp, quy tắc màu nhất quán, chú thích ngắn**.
- Nêu **đại lượng, đơn vị, phạm vi, mẫu số, nguồn và giới hạn**.
- Tránh tiêu đề mạnh hơn điều dữ liệu chứng minh.

### 1.3. Bảng đối chiếu nhanh

| Tiêu chí | Biểu đồ khám phá | Biểu đồ trình bày |
| --- | --- | --- |
| **Người xem chính** | Analyst, data scientist, kỹ sư dữ liệu, chủ sở hữu metric | Product manager, lãnh đạo, khách hàng, nhóm ra quyết định |
| **Câu hỏi** | Mở: “Có điều gì bất thường?” | Hẹp: “Phát hiện nào đáng lưu ý?” |
| **Số lượng biểu đồ** | Nhiều phiên bản, nhiều phân nhóm | Ít hình, mỗi hình một nhiệm vụ |
| **Trình tự** | Thử – sai – kiểm tra – thay câu hỏi | Bằng chứng – diễn giải – quyết định |
| **Màu và ký hiệu** | Phân biệt nhiều biến/nhóm để tìm mẫu hình | Tập trung chú ý vào bằng chứng quan trọng |
| **Nhãn** | Có thể dùng legend, tooltip, tọa độ | Ưu tiên nhãn trực tiếp và tiêu đề đầy đủ |
| **Chi tiết dữ liệu** | Giữ nhiều chi tiết, kể cả ngoại lệ | Giữ đủ để hiểu và kiểm chứng thông điệp |
| **Mức độ hoàn thiện** | Có thể tạm thời và thay đổi nhanh | Phải sẵn sàng chia sẻ, đọc được, tái lập được |
| **Tính tương tác** | Thường có ích để drill down | Chỉ dùng khi làm rõ quyết định, không phải vì đẹp |
| **Tuyên bố nhân quả** | Đặt giả thuyết, chưa khẳng định | Chỉ đưa ra nếu có thiết kế nhận dạng phù hợp |
| **Đầu ra** | Notebook, bảng kiểm, phân tích tiếp | Slide, báo cáo, memo, dashboard thông điệp |

**Khám phá và trình bày không đối lập.** Một phân tích tốt thường **khám phá rộng trước, xác nhận điểm cần thiết, rồi trình bày hẹp và trung thực**. Hai sản phẩm có thể dùng **cùng nguồn dữ liệu** nhưng không nên có cùng mật độ thông tin.

## 2. Ví dụ xuyên suốt: tỷ lệ hoàn tất booking Web và App qua tám tuần

Nhóm vận hành đặt câu hỏi:

> “Tỷ lệ người dùng đủ điều kiện hoàn tất ít nhất một booking trong bảy ngày có thay đổi theo tuần và kênh Web/App không?”

Ta sử dụng dữ liệu **giả lập** theo cohort tuần. Một dòng tương ứng với **một tuần bắt đầu vào thứ Hai × một kênh**.

### 2.1. Hợp đồng dữ liệu trước khi vẽ

| Trường | Định nghĩa trong bài |
| --- | --- |
| **week_start** | Thứ Hai bắt đầu tuần có **lần đủ điều kiện đầu tiên trong tuần** |
| **channel** | **Web/App tại lần đủ điều kiện đầu tiên trong tuần**; một người được gán một kênh cho mỗi tuần |
| **eligible_users** | **Số user_id duy nhất trong cohort tuần × kênh** |
| **converted_7d** | Số user_id trong eligible_users có ≥1 booking hoàn tất trong **7 ngày từ thời điểm đủ điều kiện** |
| **conversion_rate** | \(\text{converted\_7d}/\text{eligible\_users}\), không thứ nguyên |
| **Đơn vị của tỷ lệ hiển thị** | **% số người dùng đủ điều kiện trong cohort tuần** |
| **Kỳ thu thập** | Tám tuần bắt đầu 05/10/2026 đến 23/11/2026 |
| **Ngày chốt snapshot giả lập** | **10/12/2026**, đủ thời gian quan sát cho người cuối cohort tuần 23/11–29/11 |
| **Giới hạn** | Cùng user_id **có thể xuất hiện ở nhiều tuần**, nên không coi tổng mẫu số tám tuần là số user_id duy nhất của toàn kỳ |

**Điểm cốt lõi:** Trong **mỗi tuần**, một user_id chỉ được tính một lần ở một kênh. Khi cộng tám tuần, cùng một người có thể được đếm nhiều lần nếu đủ điều kiện ở nhiều tuần. Do đó, tỷ lệ gộp tám tuần là tỷ lệ trên **các lượt user-cohort-week đủ điều kiện**, **không phải tỷ lệ người dùng duy nhất trên cả tám tuần**.

Nếu muốn tỷ lệ “phần trăm người dùng duy nhất của cả kỳ có booking”, phải xây lại mẫu số và outcome ở **cấp user_id trên kỳ tám tuần**. Không thể suy ra chính xác tỷ lệ đó chỉ từ bảng tổng theo tuần.

### 2.2. Bảng dữ liệu đủ để tự đối soát

| Tuần (bắt đầu) | Web eligible | Web converted | Web rate | App eligible | App converted | App rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 05/10/2026 | 1.000 | 80 | **8,0%** | 700 | 70 | **10,0%** |
| 12/10/2026 | 1.100 | 88 | **8,0%** | 720 | 72 | **10,0%** |
| 19/10/2026 | 1.200 | 90 | **7,5%** | 740 | 74 | **10,0%** |
| 26/10/2026 | 1.150 | 92 | **8,0%** | 760 | 76 | **10,0%** |
| 02/11/2026 | 1.250 | 125 | **10,0%** | 800 | 80 | **10,0%** |
| 09/11/2026 | 1.200 | 96 | **8,0%** | 820 | 82 | **10,0%** |
| 16/11/2026 | 1.300 | 104 | **8,0%** | 840 | 84 | **10,0%** |
| 23/11/2026 | 1.250 | 100 | **8,0%** | 860 | 86 | **10,0%** |
| **Tổng lượt user-week** | **9.450** | **775** | **≈8,20%** | **6.240** | **624** | **10,00%** |

Nhận xét ban đầu từ **bảng giả lập**:

- Ở **tuần thứ năm (02/11)**, tỷ lệ Web là **125/1.250=10,0%**, ngang tỷ lệ App của tuần đó.
- Tuần tiếp theo (09/11), Web trở lại **96/1.200=8,0%**.
- App được tạo có tỷ lệ **10,0% trong cả tám tuần**, nhưng **n eligible thay đổi** từ 700 lên 860.
- Toàn kỳ, **Web có nhiều conversion hơn về số lượng tuyệt đối (775 so 624)** vì mẫu số Web lớn hơn, nhưng **tỷ lệ conversion Web thấp hơn App**.
- **Không biết** từ bảng này liệu mức Web 10% ở tuần thứ năm do chiến dịch, thay đổi thành phần người dùng, lỗi tracking, biến động ngẫu nhiên hay lý do khác.

Đây mới là **các mô tả từ số liệu**, chưa phải giải thích nguyên nhân.

### 2.3. Cách tính gộp đúng

Tỷ lệ Web gộp theo lượt cohort-week:

\[
r_{Web}=\frac{\sum_w converted_{Web,w}}
{\sum_w eligible_{Web,w}}
=\frac{775}{9450}
\approx\boxed{8{,}2011\%}.
\]

Tỷ lệ App:

\[
r_{App}=\frac{624}{6240}
=\boxed{10\%}.
\]

Chênh lệch gộp Web − App:

\[
8{,}2011\%-10\%
=\boxed{-1{,}7989\text{ điểm phần trăm}}.
\]

Chú ý, trung bình giản đơn của **tám tỷ lệ tuần Web** là:

\[
\frac{8+8+7{,}5+8+10+8+8+8}{8}
=\boxed{8{,}1875\%},
\]

**không bằng** tỷ lệ gộp 775/9.450 ≈8,2011%, vì số người đủ điều kiện **khác nhau theo tuần**.

**Quy tắc:** nếu đang hỏi conversion trên toàn bộ các lượt người đủ điều kiện theo tuần, hãy dùng **tổng converted / tổng eligible**. Trung bình không trọng số của tỷ lệ tuần trả lời một câu hỏi khác: trung bình của **tám tuần có trọng số ngang nhau**, bất kể quy mô.

## 3. Tạo bộ dữ liệu giả lập bằng Python

Khối Python này **chạy độc lập**, chỉ cần pandas và NumPy. Nó không đọc dữ liệu nội bộ hay yêu cầu file ngoài.

~~~python
import numpy as np
import pandas as pd

weeks = pd.date_range("2026-10-05", periods=8, freq="W-MON")

web_eligible = [1000, 1100, 1200, 1150, 1250, 1200, 1300, 1250]
web_converted = [80, 88, 90, 92, 125, 96, 104, 100]

app_eligible = [700, 720, 740, 760, 800, 820, 840, 860]
app_converted = [70, 72, 74, 76, 80, 82, 84, 86]

rows = []
for i, week in enumerate(weeks):
    rows.extend([
        {
            "week_start": week,
            "channel": "Web",
            "eligible_users": web_eligible[i],
            "converted_7d": web_converted[i],
        },
        {
            "week_start": week,
            "channel": "App",
            "eligible_users": app_eligible[i],
            "converted_7d": app_converted[i],
        },
    ])

data = pd.DataFrame(rows)
data["conversion_rate"] = (
    data["converted_7d"] / data["eligible_users"]
)

# Kiểm tra hợp đồng của bảng tổng hợp.
assert len(data) == 16
assert not data.duplicated(["week_start", "channel"]).any()
assert data["eligible_users"].gt(0).all()
assert data["converted_7d"].ge(0).all()
assert (
    data["converted_7d"] <= data["eligible_users"]
).all()
assert data["conversion_rate"].between(0, 1).all()
assert set(data["channel"]) == {"Web", "App"}

summary = (
    data.groupby("channel", as_index=False)
    [["eligible_users", "converted_7d"]]
    .sum()
)
summary["conversion_rate"] = (
    summary["converted_7d"] / summary["eligible_users"]
)

print(data.head(6))
print(summary)

assert int(data["eligible_users"].sum()) == 15690
assert int(data["converted_7d"].sum()) == 1399

web = summary.loc[summary["channel"] == "Web"].iloc[0]
app = summary.loc[summary["channel"] == "App"].iloc[0]

assert (int(web["eligible_users"]), int(web["converted_7d"])) == (9450, 775)
assert (int(app["eligible_users"]), int(app["converted_7d"])) == (6240, 624)
assert np.isclose(app["conversion_rate"], 0.10)
assert np.isclose(web["conversion_rate"], 775/9450)
~~~

**Không khẳng định bảng tổng đã xử lý được mọi lỗi user_id.** Vì không có dữ liệu chi tiết theo người, các điều kiện **user duy nhất trong tuần, t0 chính xác và outcome không tính trùng** là **giả định của dữ liệu mô phỏng**. Với dữ liệu thật, cần đối soát trực tiếp từ bảng người dùng/booking.

## 4. Quy trình khám phá: không bắt đầu bằng “chọn biểu đồ đẹp”

Khi vào dữ liệu mới, analyst chưa nên viết sẵn tiêu đề “App tốt hơn Web nhờ thiết kế giao diện”. Hãy hỏi có hệ thống:

1. **Grain của dữ liệu là gì?** Người dùng, phiên, booking, user-week hay cửa hàng?
2. **Cửa sổ đo đủ mature chưa?** Nếu tuần cuối chưa đủ 7 ngày quan sát, tỷ lệ có thể bị thấp giả.
3. **Tỷ lệ và mẫu số đi cùng nhau như thế nào?** Một tỷ lệ tăng vì conversion tăng hay eligible giảm?
4. **Chuỗi thời gian có tuần dị thường không?** W5 ở Web có thực sự khác các tuần khác về dữ liệu hay logic tính không?
5. **Cơ cấu nhóm thay đổi không?** New/Returning, khu vực, thiết bị có dịch chuyển theo tuần?
6. **Có thiếu, trùng, outlier hoặc thay đổi schema không?**
7. **Kết luận phụ thuộc vào phân nhóm và lựa chọn trục thế nào?**
8. **Phát hiện nào đáng kiểm tra bằng dữ liệu độc lập hoặc thử nghiệm?**

Đầu ra một vòng EDA có thể là:

- Bảng các lỗi/chưa rõ trong định nghĩa.
- Danh sách các đặc điểm cần drill down.
- Một loạt biểu đồ bổ sung.
- Một hoặc vài **giả thuyết** kèm cách xác nhận.
- Quyết định **chưa trình bày kết luận** nếu dữ liệu chưa tin cậy.

### 4.1. Các biểu đồ khám phá phù hợp với bảng này

| Câu hỏi khám phá | Biểu đồ đầu tiên nên thử | Tín hiệu cần kiểm tra |
| --- | --- | --- |
| Rate có đổi theo tuần? | Hai đường rate Web/App theo thời gian | W5 ở Web, mức ổn định của App |
| Số eligible có đổi? | Hai đường hoặc cột eligible | Mẫu số tăng/giảm, thay đổi traffic |
| Conversion tuyệt đối tăng không? | Cột/đường converted_7d | Khả năng phục vụ, hiệu theo sản lượng |
| Gap giữa Web/App biến đổi? | Line/point của **Web−App, đơn vị pp** | Các tuần gap gần 0 hoặc rộng hơn |
| Có nhóm hiếm bất thường? | Facet theo lifecycle/region nếu có dữ liệu | N nhỏ, mất cân bằng cơ cấu |
| Có logging gap? | Bảng/đường tỷ lệ sự kiện hợp lệ, missing | Tỷ lệ event thiếu theo kênh |
| Rate và volume cùng tăng? | Scatter eligible với rate, chú thích tuần | Cơ cấu traffic/selection |

Không nhất thiết phải đưa tất cả vào báo cáo cuối. Trong EDA, mục tiêu là **đặt câu hỏi**, không áp đặt một câu trả lời trước.

### 4.2. Hãy giữ cả những “biểu đồ không thú vị”

Giả sử kiểm tra:

- App rate theo tuần: đúng 10% mỗi tuần.
- Web n eligible: thay đổi.
- Web rate: ngoại lệ tuần thứ năm.
- Conversion counts: tăng giảm theo traffic.

Những đường “ít biến động” giúp biết phát hiện W5 có **chỉ ở Web** hay không. Nếu chỉ trình bày W5 mà bỏ bối cảnh, người xem có thể nghĩ cả hệ thống tăng.

**Bằng chứng âm tính về một thay đổi được quan sát** đôi khi cũng có ích để thu hẹp giả thuyết, nhưng không nên nói “không đổi chính xác” cho hiện tượng thật chỉ vì dữ liệu giả lập đặt nó cố định.

## 5. Python: dashboard khám phá bốn góc nhìn

Ví dụ dùng pandas, NumPy và Matplotlib, chạy **sau khối tạo data ở mục 3**. Biểu đồ có bốn ô để analyst so **rate, eligible, gap và số conversion**.

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

rate = (
    data.pivot(
        index="week_start",
        columns="channel",
        values="conversion_rate",
    )
    .sort_index()
)

eligible = (
    data.pivot(
        index="week_start",
        columns="channel",
        values="eligible_users",
    )
    .sort_index()
)

converted = (
    data.pivot(
        index="week_start",
        columns="channel",
        values="converted_7d",
    )
    .sort_index()
)

gap_pp = 100 * (rate["Web"] - rate["App"])

fig, axes = plt.subplots(2, 2, figsize=(13, 9))

# Ô 1: xu hướng conversion rate.
for channel in ["Web", "App"]:
    axes[0, 0].plot(
        rate.index, rate[channel],
        marker="o", label=channel,
    )
axes[0, 0].yaxis.set_major_formatter(PercentFormatter(1))
axes[0, 0].set(
    title="Tỷ lệ chuyển đổi theo cohort tuần",
    ylabel="Converted / eligible",
)
axes[0, 0].legend()

# Ô 2: mẫu số; rate đẹp có thể che volume giảm.
for channel in ["Web", "App"]:
    axes[0, 1].plot(
        eligible.index, eligible[channel],
        marker="s", label=channel,
    )
axes[0, 1].set(
    title="Số người đủ điều kiện theo tuần",
    ylabel="User-week trong cohort",
)
axes[0, 1].legend()

# Ô 3: hiệu rate tuyệt đối theo điểm phần trăm.
axes[1, 0].plot(
    gap_pp.index, gap_pp, marker="D",
)
axes[1, 0].axhline(
    0, linestyle="--", color="gray"
)
axes[1, 0].set(
    title="Web − App, chênh lệch tỷ lệ",
    ylabel="Điểm phần trăm (pp)",
)

# Ô 4: lượng conversion để thấy năng lực và volume.
for channel in ["Web", "App"]:
    axes[1, 1].plot(
        converted.index, converted[channel],
        marker="^", label=channel,
    )
axes[1, 1].set(
    title="Số user chuyển đổi",
    ylabel="Người trong cohort tuần",
)
axes[1, 1].legend()

for ax in axes.ravel():
    ax.grid(alpha=0.2)
    ax.tick_params(axis="x", labelrotation=40)

fig.suptitle(
    "KHÁM PHÁ — Cohort Web/App theo tuần, dữ liệu giả lập",
    fontsize=14,
)
fig.tight_layout()
plt.show()
~~~

**Vì sao hình này thích hợp cho khám phá?**

- Người phân tích có **bốn phép nhìn** tương ứng bốn giả thuyết khác nhau.
- Có thể phát hiện nếu rate biến động cùng với denominator hoặc volume.
- Ô **gap Web−App** dùng đúng đơn vị **pp**, không phải %.
- Chưa ép người xem rút ra một quyết định duy nhất.

**Vì sao chưa tối ưu cho slide lãnh đạo?** Người xem phải nhìn bốn ô, tự xác định câu nào là chính, giải mã nhiều legend, tự ghép dấu hiệu và điều kiện giới hạn. Biểu đồ phục vụ **quá trình suy nghĩ của analyst**, không tự trở thành thông điệp cuối.

## 6. Nhật ký phát hiện: ghi lại điều đã thấy, điều chưa biết

Sau một vòng EDA, analyst nên viết **finding log** trước khi thiết kế slide.

| Finding ID | Quan sát đúng từ dữ liệu giả lập | Câu hỏi chưa trả lời | Việc kiểm tra tiếp |
| --- | --- | --- | --- |
| F01 | Web W5 = **10,0%**, cao hơn Web W4 **8,0%** | Do traffic mix, tracking, chương trình hay biến động? | Kiểm tra schema, campaign calendar, cohort mix |
| F02 | Web W6 quay về **8,0%** | W5 chỉ nhất thời hay bền vững ở phân khúc nhỏ? | Phân tích nhiều kỳ, đối soát theo nhóm |
| F03 | App ở **10,0%** trong mọi tuần | Có quy tắc dữ liệu hoặc làm tròn tạo sự “đẹp” bất thường? | Đối soát event-level, cách làm tròn, t0 |
| F04 | Web có **775** conversion, App **624** | Do quy mô eligible khác nhau? | Xem cả numerator và denominator |
| F05 | Tỷ lệ gộp Web **8,20%**, App **10,00%** | Cơ cấu người dùng hai kênh có khác? | Phân nhóm New/Returning, khu vực, thiết bị |

**Phân biệt các cấp độ phát biểu:**

- **Quan sát:** “Web là 10% vào tuần 02/11”.
- **Giả thuyết:** “Có thể một chiến dịch hoặc một lỗi tracking tác động tới số liệu”.
- **Xác nhận mô tả:** “Sau khi kiểm tra transaction và raw event, định nghĩa metric nhất quán” — chỉ nói khi thật sự đã kiểm tra.
- **Nhân quả:** “Chiến dịch làm Web tăng tỷ lệ” — **không được nói** chỉ từ hình.

Khi có hàng trăm biểu đồ, người phân tích rất dễ chọn phát hiện trông hấp dẫn nhất rồi **HARKing** (*hypothesizing after the results are known*). Muốn kiểm định một giả thuyết chính thức, cần **định trước estimand, quần thể, phương pháp, số phép so sánh**, hoặc dùng dữ liệu xác nhận độc lập.

## 7. Chuyển từ EDA sang biểu đồ trình bày: chọn một câu hỏi

Giả sử khán giả là **product manager phụ trách kênh Web**, cần quyết định có nên tìm hiểu biến động tuần thứ năm trước khi mở một sáng kiến mới.

Thay vì trình bày bốn ô, chọn câu hỏi hẹp:

> “Tỷ lệ chuyển đổi Web chạm 10% ở tuần 02/11 nhưng không duy trì trong tuần tiếp theo; chúng ta cần kiểm tra nguyên nhân gì trước khi hành động?”

Đây là câu hỏi **mô tả và điều tra**, không phải chứng minh tác động của một chính sách.

### 7.1. Khung thông điệp một biểu đồ

Một slide tốt có thể bao gồm:

1. **Headline có thông điệp:** “Web chạm 10% ở tuần 02/11 rồi trở lại 8%”.
2. **Biểu đồ chính:** hai đường Web/App rate theo tuần; App là mốc bối cảnh.
3. **Điểm nhấn:** chú thích trực tiếp tại W5.
4. **Nhãn kết thúc đường:** Web 8%, App 10% ở tuần cuối.
5. **Chân hình:** công thức rate, cohort tuần, kỳ thu thập, ngày snapshot, ghi rõ dữ liệu giả lập.
6. **Giới hạn:** “Chưa xác định nguyên nhân; cần kiểm tra traffic mix, event logging và bối cảnh chiến dịch”.
7. **Next step:** audit dữ liệu và thiết kế phân tích xác nhận; không triển khai quyết định dựa trên đồ thị này.

### 7.2. Tiêu đề đặt câu hỏi hay tiêu đề kết luận?

Một tiêu đề **khám phá** phù hợp:

> “Tỷ lệ conversion theo tuần và kênh”.

Một tiêu đề **trình bày** tập trung hơn:

> “Web đạt 10% ở tuần 02/11 rồi quay về 8%”.

Một tiêu đề **quá mức, cần tránh**:

> “Chiến dịch tháng 11 đã giúp Web tăng conversion 25%”.

Trong dữ liệu không có **biến chiến dịch** và không có thiết kế nhân quả. Ngay cả mức tăng từ 8% lên 10% là **+2 pp** hoặc **+25% tương đối**, nhưng **không được gán nguyên nhân** cho bất kỳ chiến dịch nào.

### 7.3. Những gì nên bỏ hoặc chuyển phụ lục

Từ dashboard 4 ô, slide chính có thể bỏ:

- Hai ô counts nếu audience tập trung vào rate nhưng giữ một dòng về mẫu số.
- Chi tiết mọi phép biến đổi trung gian.
- Các nhóm không liên quan trực tiếp tới quyết định.
- Legend trùng với nhãn trực tiếp ở đường.

**Không được bỏ** những thứ làm thay đổi nghĩa số liệu:

- Định nghĩa “converted trong 7 ngày”.
- Mẫu số “eligible users theo cohort tuần”.
- Kênh Web/App và phạm vi thời gian.
- Thông tin rằng W5 là một **quan sát**, không phải hiệu ứng đã chứng minh.
- Bất kỳ missingness hoặc quality caveat trọng yếu đã phát hiện.

**Đơn giản hóa không có nghĩa che dữ liệu bất lợi.**

## 8. Python: biểu đồ trình bày một thông điệp

Khối sau chạy **sau mục 3**. Nó giữ hai đường rate, làm nổi bật Web và trực tiếp gắn nhãn W5 và điểm cuối.

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd
import numpy as np

rates = (
    data.pivot(
        index="week_start",
        columns="channel",
        values="conversion_rate",
    )
    .sort_index()
)

fig, ax = plt.subplots(figsize=(11, 5.8))

# Màu có độ tương phản, đồng thời khác kiểu đường/marker.
web_color = "#0072B2"
app_color = "#D55E00"

ax.plot(
    rates.index, rates["Web"],
    color=web_color,
    linewidth=3,
    marker="o",
    markersize=6,
    label="Web",
)
ax.plot(
    rates.index, rates["App"],
    color=app_color,
    linewidth=2,
    linestyle="--",
    marker="s",
    markersize=5,
    label="App",
)

ax.set_ylim(0, 0.12)
ax.set_xlim(
    rates.index.min() - pd.Timedelta(days=3),
    rates.index.max() + pd.Timedelta(days=20),
)
ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.set_xlabel("Tuần bắt đầu")
ax.set_ylabel("Converted trong 7 ngày / eligible users")
ax.grid(axis="y", alpha=0.2)

# Chú thích hiện tượng cần điều tra, không gán nguyên nhân.
w5 = pd.Timestamp("2026-11-02")

ax.annotate(
    "02/11: Web = 10%\nChưa xác định nguyên nhân",
    xy=(w5, 0.10),
    xytext=(pd.Timestamp("2026-10-17"), 0.113),
    color=web_color,
    ha="left",
    arrowprops={
        "arrowstyle": "->",
        "color": web_color,
        "lw": 1.2,
    },
)

# Nhãn trực tiếp: giảm phụ thuộc vào legend.
last = rates.index.max()
label_x = last + pd.Timedelta(days=2)

ax.text(
    label_x, rates["App"].iloc[-1],
    "App 10,0%",
    color=app_color,
    va="center", fontsize=10, fontweight="bold",
)
ax.text(
    label_x, rates["Web"].iloc[-1],
    "Web 8,0%",
    color=web_color,
    va="center", fontsize=10, fontweight="bold",
)

ax.set_title(
    "Web chạm 10% vào 02/11 rồi trở lại 8% tuần kế tiếp",
    fontsize=14,
    fontweight="bold",
    loc="left",
    pad=15,
)

fig.text(
    0.12, 0.01,
    "Dữ liệu GIẢ LẬP | Cohort tuần theo kênh tại t0 | "
    "Tỷ lệ = converted_7d / eligible_users | "
    "Snapshot: 10/12/2026",
    fontsize=8.5,
)

fig.autofmt_xdate(rotation=30)
fig.tight_layout(rect=(0, 0.055, 1, 1))
plt.show()

assert np.isclose(
    rates.loc[pd.Timestamp("2026-11-02"), "Web"], 0.10
)
assert np.isclose(
    rates.loc[pd.Timestamp("2026-11-09"), "Web"], 0.08
)
~~~

### 8.1. Vì sao hình này dễ trình bày hơn?

- **Chỉ giữ một câu hỏi:** tỷ lệ Web biến động ở W5 và sau đó thế nào.
- **Có ngữ cảnh App** để thấy không phải mọi kênh đều có cùng mẫu hình.
- **Gắn nhãn trực tiếp ở điểm cuối** thay vì buộc người xem tìm legend.
- **Chú thích W5** với thông tin định lượng và giới hạn suy luận.
- **Trục y hiển thị phần trăm**, thống nhất đơn vị.
- **Thể hiện dữ liệu giả lập và định nghĩa metric** ngay dưới hình.

### 8.2. Có bắt buộc trục y bắt đầu từ 0 không?

Với **biểu đồ cột biểu diễn độ dài**, trục 0 gần như luôn cần để tránh phóng đại tỷ lệ chiều cao.

Với **biểu đồ đường diễn tả biến động theo thời gian**, có thể **zoom trục y** nếu mục tiêu là kiểm tra dao động nhỏ, miễn trục có nhãn rõ và không tạo ấn tượng rằng thay đổi tuyệt đối quá lớn.

Ở ví dụ trình bày, trục được đặt **0–12%** để một audience rộng không bị trục cắt làm mức +2 pp trông như tăng đột biến gấp nhiều lần. Trong notebook khám phá, ta có thể zoom khoảng 7–11% để soi tuần; **phải ghi rõ phạm vi và lý do**.

**Quy tắc không phải “mọi trục đều bắt đầu từ 0”** mà là **hình học của chart phải không gây hiểu nhầm về đại lượng đang so sánh**.

## 9. Một bảng dữ liệu, nhiều cách vẽ đúng hoặc sai

### 9.1. Vẽ số converted thay vì tỷ lệ: đúng khi hỏi về sản lượng

Tổng tám tuần:

- Web: **775** lượt người dùng-cohort chuyển đổi.
- App: **624**.

Biểu đồ cột tuyệt đối trả lời:

> “Kênh nào đóng góp **nhiều conversion theo số lượng** hơn?”

Web cao hơn vì có **9.450** lượt eligible, so với App **6.240**.

Nhưng nếu câu hỏi là:

> “Kênh nào có **hiệu suất conversion** cao hơn trên mỗi lượt người dùng đủ điều kiện?”

phải xem **conversion_rate**, không chọn kênh qua cột counts.

**Hai biểu đồ không mâu thuẫn**. Chúng trả lời **hai KPI khác nhau**. Một lỗi trình bày là dùng biểu đồ counts để chứng minh “Web hiệu quả hơn App”, hoặc dùng rate để suy ra “App tạo ra nhiều booking nhất”.

### 9.2. Vẽ tỷ lệ gộp cả kỳ: đúng khi muốn tổng hợp theo cohort-week

App **10,00%**, Web **8,20%**. Đây là một tóm tắt hợp lệ cho **lượt eligible user-week của tám cohort**.

Nhưng hình gộp sẽ **che W5 ở Web** và mọi biến động theo tuần. Vì vậy:

- Nếu cần báo KPI hiệu suất cả kỳ: **hai cột rate** cùng denominator, nguồn và kỳ đo.
- Nếu cần điều tra biến động: **line chart theo tuần**, có volume hỗ trợ.
- Nếu cần làm kế hoạch nhân sự: counts hoặc tổng workload có thể quan trọng hơn rate.
- Nếu cần đánh giá chiến dịch: phải có thiết kế xác nhận, không đủ từ một biểu đồ quan sát.

### 9.3. Không dùng dual axis để “khớp hình” hai thước đo

Một trục cho conversion_rate (%) và trục thứ hai cho eligible_users có thể khiến hai đường trông cùng tăng hoặc ngược nhau tùy **cách đặt scale**.

Nếu cần thể hiện cả rate và volume:

- Ưu tiên **hai biểu đồ xếp dọc dùng chung thời gian**.
- Hoặc **rate là hình chính**, volume là bảng nhỏ dưới hình.
- Nếu bắt buộc hai trục, giải thích rõ hai đơn vị và tránh gợi ý tương quan bằng hình học tùy chọn.

### 9.4. Không dùng 3D, diện tích hoặc pie chỉ vì bắt mắt

Với hai tỷ lệ chuyển đổi, biểu đồ 3D thêm góc nhìn nhưng **không thêm dữ kiện**. Pie chart cũng khó so hai tỷ lệ vì **Web rate và App rate không phải hai thành phần cộng lại thành 100%**. Một pie chung “Web 8,2%, App 10%” là vô nghĩa vì tổng hai rate không xác định một tổng thể thành phần.

**Loại biểu đồ phải phù hợp cấu trúc mẫu số và quan hệ toán học giữa các đại lượng.**

## 10. Chọn biểu đồ bằng câu hỏi phân tích

| Câu hỏi thực sự | Biểu đồ phù hợp | Cần lưu ý |
| --- | --- | --- |
| Kênh nào có rate cao hơn? | Bar/dot plot hai tỷ lệ cùng kỳ | Mẫu số, CI nếu suy luận |
| Rate biến động theo tuần? | Line chart theo thứ tự thời gian | Không nối các nhóm không liên tục tùy tiện |
| Distribution của giá trị booking? | Histogram/box/violin/ECDF | Bin, outlier, đơn vị, độ lệch |
| Liên hệ giữa distance và phí? | Scatter, jitter khi cần, đường fitted | Correlation ≠ causation |
| Tương quan của hai KPI? | Scatter có phân khúc, facet | Tránh suy từ aggregate tới cá nhân |
| Composition của doanh thu theo kênh? | Stacked bar/100% stacked bar nếu cộng đúng tổng | Dễ che quy mô tuyệt đối |
| Ranking sản phẩm? | Bar ngang sắp theo metric | Denominator và số lượng |
| Quy mô và rate cần đọc cùng lúc? | Small multiples cùng trục x | Không tùy tiện dùng dual axes |
| So effect với độ bất định? | Point-range / forest plot | CI, model/estimand rõ |
| Xem missing theo ngày và nguồn? | Heatmap tỷ lệ missing, kèm số dòng | Tránh dùng màu nóng như định tính khi scale không rõ |
| Các nhóm cùng biến động? | Facets/small multiples, scale nhất quán | Nếu mỗi facet autoscale, nói rõ |
| Quan hệ theo khoảng cách địa lý? | Bản đồ khi tọa độ quan trọng cho quyết định | Chú ý mật độ dân cư và đơn vị vùng |

**Bar vs dot:** Với tỷ lệ rất sát nhau, dot plot hoặc slope chart có thể so sánh tốt mà không cần chiều dài cột; nếu dùng cột, bắt đầu từ 0.

**Histogram vs bar:** Histogram dùng cho biến số liên tục với bin có ý nghĩa; bar dùng category rời rạc. Đừng sort histogram bin theo tần suất làm mất thứ tự số.

**Scatter vs line:** Line thích hợp với thứ tự hoặc một biến liên tục có quan hệ diễn tiến; scatter tốt khi các quan sát độc lập không có đường nối tự nhiên. Không nối hai người dùng khác nhau bằng một đường liên tục để gợi chuỗi.

## 11. Trục, mẫu số, tỷ lệ và độ trung thực của hình

Một biểu đồ đẹp vẫn có thể sai khi dữ liệu đi vào hình không giữ đúng ý nghĩa.

### 11.1. Ba cấp độ đơn vị phải tách

Trong ví dụ:

- **converted_7d**: số **lượt user-cohort-week** chuyển đổi.
- **eligible_users**: số **lượt user-cohort-week** đủ điều kiện.
- **conversion_rate**: converted_7d / eligible_users, không thứ nguyên, hiển thị dạng %.

Không báo rate bằng “người” hoặc báo hiệu tỷ lệ bằng “%” khi thực ra đang nói **điểm phần trăm**.

Nếu Web đi từ 8% lên 10%:

- **Hiệu tuyệt đối:** \(10\%-8\%=+2\) điểm phần trăm.
- **Hiệu tương đối so với 8%:** \((10-8)/8=+25\%\).

**Không được viết “tăng 25 điểm phần trăm”.**

### 11.2. Thứ tự danh mục và thời gian

- Tuần phải theo **thời gian thật**, không sort theo conversion giảm dần khi vẽ line.
- Nhóm sản phẩm xếp hạng có thể sort theo KPI, nhưng phải ghi đây là ranking.
- Ngày/giờ phải có múi giờ và quy ước week_start thống nhất; ngày chốt dữ liệu phải đủ maturity.
- Nếu chuyển cách định nghĩa tuần từ Monday–Sunday sang Sunday–Saturday, so sánh cần đối soát lại.

### 11.3. Hệ quy chiếu phải thống nhất

Nếu làm small multiples theo kênh, dùng **cùng trục y** khi muốn người xem so độ cao trực tiếp. Nếu phải dùng trục riêng vì scale quá khác, ghi rõ:

> “Mỗi panel có y-axis scale riêng; không so chiều cao trực tiếp.”

Không thay scale để một nhóm trông biến động hơn chỉ vì muốn một câu chuyện hấp dẫn.

### 11.4. Không ẩn missing và thay đổi mẫu số

Giả sử W5 Web có n eligible=1.250 nhưng chỉ 1.050 người có conversion outcome đã mature. Việc chia số converted cho **1.250** mà lại coi missing là nonconversion có thể làm rate thấp giả. Ngược lại, chỉ dùng 1.050 đầy đủ có thể gây selection bias.

**Trong bảng gốc của bài, giả định mọi cohort đã mature và không thiếu outcome.** Khi áp dụng thật, phải hiển thị hoặc báo:

- Tổng eligible.
- Đã mature và còn thiếu.
- Quy tắc tính zero.
- Lý do loại dữ liệu.
- Snapshot/phiên bản event.
- So sánh missingness theo arm/kênh/cohort.

### 11.5. Một hình có thể đúng số nhưng sai suy luận

Line chart cho thấy Web tăng ở W5 **không đủ** để khẳng định:

- Có hiệu ứng can thiệp.
- Mọi người dùng Web đều cải thiện.
- Một chiến dịch cụ thể là nguyên nhân.
- Mức tăng sẽ tồn tại tháng sau.
- Chênh lệch đã có ý nghĩa thống kê.

**Bằng chứng nhân quả phụ thuộc thiết kế nhận dạng**, không phụ thuộc mức rõ ràng của đường kẻ.

## 12. Bất định, cỡ mẫu và nguy cơ “nhiều biểu đồ, nhiều phát hiện”

### 12.1. Mỗi điểm cần đi với một mẫu số

W5 Web có 125 conversion từ 1.250 eligible; W5 App có 80 từ 800.

Cùng rate 10% không có nghĩa hai ước lượng có **độ bất định giống nhau** nếu coi các dòng là mẫu từ quần thể lớn: n khác nhau dẫn tới SE khác nhau trong mô hình Bernoulli đơn giản.

**Đừng dùng cỡ chữ, màu hay marker để che sự khác biệt mẫu số.** Ít nhất hãy giữ n trong tooltip, bảng bổ sung hoặc chú thích.

### 12.2. Wilson interval minh họa, không phải “sự thật của từng tuần”

Nếu giả định n lượt eligible trong một cohort là các Bernoulli độc lập với xác suất p chung (một **mô hình suy luận** chứ không phải thuộc tính sẵn có của bảng), ta có thể vẽ **95% Wilson CI** cho tỷ lệ p.

Đặt \(\hat p=y/n\), \(z=1{,}96\):

\[
\text{center}
=\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
\text{halfwidth}
=\frac{
z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}.
\]

Khoảng = center ± halfwidth.

**Cảnh báo:** Nếu cùng người dùng xuất hiện qua các tuần, giả định **độc lập qua toàn bộ user-week** có thể không phù hợp cho so sánh gộp nhiều tuần. Wilson CI cho từng cohort cũng không tự sửa **selection, tracking lỗi hoặc time trend**. Nếu bảng mô tả toàn bộ population hữu hạn đã quan sát mà không suy rộng, CI không phải một yêu cầu tự động.

### 12.3. Python tính Wilson interval để xem độ nhạy

~~~python
import numpy as np
import pandas as pd

def wilson_interval(successes, trials, z=1.96):
    y = np.asarray(successes, dtype=float)
    n = np.asarray(trials, dtype=float)

    if (n <= 0).any() or (y < 0).any() or (y > n).any():
        raise ValueError("Phải có 0 <= y <= n và n > 0")

    p = y / n
    denominator = 1 + z*z/n

    center = (p + z*z/(2*n))/denominator
    half = z*np.sqrt(
        p*(1-p)/n + (z*z)/(4*n*n)
    )/denominator

    return center-half, center+half

data["ci_low"], data["ci_high"] = wilson_interval(
    data["converted_7d"], data["eligible_users"]
)

print(data[[
    "week_start", "channel", "conversion_rate",
    "ci_low", "ci_high",
]])

assert (data["ci_low"] <= data["conversion_rate"]).all()
assert (data["conversion_rate"] <= data["ci_high"]).all()
~~~

Nếu làm slide báo cáo **một kết luận có tính suy luận**, có thể thêm **CI bằng error bars hoặc một panel riêng**. Nhưng phải xác nhận dữ liệu/thiết kế có cho phép diễn giải CI không.

**Không đánh giá sự khác biệt “significant hay không” chỉ bằng việc hai CI 95% có chồng lấp**. Kiểm định chênh lệch cần xem **phương sai của hiệu và cấu trúc phụ thuộc**, không chỉ hai khoảng riêng lẻ.

### 12.4. Multiple comparisons trong quá trình khám phá

Một analyst kiểm tra:

- 8 tuần × 2 kênh.
- 5 nhóm người dùng.
- 10 khu vực.
- 6 thiết bị.
- 15 KPI.

Có thể tạo hàng nghìn lát dữ liệu. Nếu chỉ chọn điểm trông bất thường nhất để kiểm định ở 5% mà **không tính tới quá trình tìm kiếm**, rủi ro phát hiện giả tăng.

**Cách trình bày có trách nhiệm:**

1. Ghi rõ phát hiện đến từ **khám phá sau xem dữ liệu**.
2. Không gọi p-value của lát được chọn là xác nhận độc lập.
3. Đề xuất **holdout mới, preregistration hoặc thí nghiệm hợp lệ** cho giả thuyết quan trọng.
4. Dùng kiểm soát multiple testing nếu kết luận dựa trên nhiều kiểm định theo kế hoạch.
5. Tách **observed anomaly** khỏi **recommendation** cần bằng chứng thêm.

## 13. Từ phát hiện tới câu chuyện: một quy trình bảy bước

Có thể sử dụng quy trình sau trong các nhiệm vụ DATA_ANALYTICS, từ phân tích SQL, bảng tính tới Python/R.

### Bước 1 — Chốt câu hỏi kinh doanh

Không bắt đầu từ lựa chọn “vẽ chart gì”, mà từ câu hỏi:

> “Chúng ta cần điều tra Web W5 hay quyết định tăng ngân sách cho kênh nào?”

Hai quyết định đó cần hai thước đo và hai câu chuyện khác nhau.

### Bước 2 — Xác minh metric và nguồn

Lưu định nghĩa, grain, kỳ, timestamp, điều kiện mature, điểm lọc, numerator/denominator, số dòng gốc, missing, version truy vấn.

Một biến tên **conversion** không đủ để biết đó là conversion theo session, user hay booking.

### Bước 3 — Khám phá rộng

Tạo nhiều hình: rate, counts, volume, gap, phân nhóm, phân phối; so các biến thể hợp lý; ghi phát hiện và dữ liệu cần kiểm tra.

### Bước 4 — Đối soát phát hiện

Đối chiếu:

- Tính toán bằng code và kiểm tra tay vài dòng.
- Trùng user_id/booking.
- Thay đổi tracking/event.
- Campaign/time window.
- Cấu trúc nhóm.
- Độ nhạy với cách đặt denominator.
- Thiếu dữ liệu hoặc cohort chưa mature.

Nếu phát hiện không đứng vững qua kiểm tra chất lượng, **đừng biến nó thành slide kết luận**.

### Bước 5 — Chọn thông điệp cho khán giả

Viết **một câu** có điều kiện:

> “Web chạm 10% ở W5 rồi trở về 8%; cần xác minh nguyên nhân trước khi đổi kế hoạch.”

Không viết một câu mà dữ liệu không hỗ trợ:

> “Gợi ý mới đã làm Web tăng 25% conversion.”

### Bước 6 — Thiết kế hình tối giản nhưng đủ kiểm chứng

Chọn chart type, scale, điểm nhấn, direct labels, source, uncertainty và footnotes. Chuyển chi tiết khám phá vào appendix để người khác có thể kiểm tra.

### Bước 7 — Review trước khi chia sẻ

Cho một người **không tham gia phân tích** xem slide trong ít phút, hỏi:

- Họ hiểu headline là gì?
- Họ có đọc đúng **pp và %**?
- Họ biết số là **giả lập hay thực**?
- Họ có hiểu nguyên nhân **chưa được xác định**?
- Họ biết nên làm gì tiếp?

Nếu người xem diễn giải sai, **chỉnh thiết kế hoặc câu chữ**, không chỉ hướng dẫn họ tự đọc.

## 14. Thực hành R độc lập: tạo dữ liệu và biểu đồ khám phá

Đoạn **base R** sau tự tạo bộ dữ liệu và hình khám phá; không cần chạy Python trước, không cần file bên ngoài.

~~~r
week_start <- as.Date("2026-10-05") + 7*(0:7)

web_eligible <- c(
  1000, 1100, 1200, 1150, 1250, 1200, 1300, 1250
)
web_converted <- c(
  80, 88, 90, 92, 125, 96, 104, 100
)

app_eligible <- c(
  700, 720, 740, 760, 800, 820, 840, 860
)
app_converted <- c(
  70, 72, 74, 76, 80, 82, 84, 86
)

data <- rbind(
  data.frame(
    week_start=week_start,
    channel="Web",
    eligible_users=web_eligible,
    converted_7d=web_converted
  ),
  data.frame(
    week_start=week_start,
    channel="App",
    eligible_users=app_eligible,
    converted_7d=app_converted
  )
)

data$conversion_rate <- (
  data$converted_7d / data$eligible_users
)

stopifnot(
  nrow(data) == 16,
  !any(duplicated(data[c("week_start", "channel")])),
  all(data$eligible_users > 0),
  all(data$converted_7d >= 0),
  all(data$converted_7d <= data$eligible_users),
  sum(data$eligible_users) == 15690,
  sum(data$converted_7d) == 1399
)

web <- data[data$channel == "Web", ]
app <- data[data$channel == "App", ]
web <- web[order(web$week_start), ]
app <- app[order(app$week_start), ]

rate_web <- web$conversion_rate*100
rate_app <- app$conversion_rate*100
gap_pp <- rate_web-rate_app

cat("Web pooled:",
    sum(web$converted_7d)/sum(web$eligible_users), "\n")
cat("App pooled:",
    sum(app$converted_7d)/sum(app$eligible_users), "\n")

old_par <- par(mfrow=c(2,2), mar=c(5,4,3,1))

plot(
  1:8, rate_web,
  type="o", pch=16, col="#0072B2",
  ylim=c(0,12), xlab="Tuần thứ",
  ylab="Conversion (%)",
  main="Khám phá: rate theo tuần"
)
lines(1:8, rate_app, type="o", pch=17, lty=2,
      col="#D55E00")
legend("bottomright", legend=c("Web","App"),
       col=c("#0072B2","#D55E00"),
       pch=c(16,17), lty=c(1,2), bty="n")

plot(
  1:8, web$eligible_users,
  type="o", pch=16, col="#0072B2",
  ylim=c(0,1400), xlab="Tuần thứ",
  ylab="Eligible user-week",
  main="Khám phá: denominator"
)
lines(1:8, app$eligible_users,
      type="o", pch=17, lty=2, col="#D55E00")

plot(
  1:8, gap_pp,
  type="o", pch=16,
  xlab="Tuần thứ", ylab="Web - App (pp)",
  main="Khám phá: gap"
)
abline(h=0, lty=2, col="gray")

plot(
  1:8, web$converted_7d,
  type="o", pch=16, col="#0072B2",
  ylim=c(0,140), xlab="Tuần thứ",
  ylab="Người converted",
  main="Khám phá: converted counts"
)
lines(1:8, app$converted_7d,
      type="o", pch=17, lty=2, col="#D55E00")

par(old_par)

stopifnot(
  isTRUE(all.equal(rate_web[5], 10)),
  isTRUE(all.equal(rate_web[6], 8)),
  isTRUE(all.equal(rate_app, rep(10,8)))
)
~~~

### 14.1. Cách đọc hình R khám phá

Bốn panel thể hiện:

1. Rate Web có điểm W5 cao hơn các tuần lân cận; App giữ 10%.
2. Denominator của hai kênh khác nhau.
3. Gap Web−App thường âm, bằng 0 ở W5.
4. Counts Web có thể cao hơn App ngay cả khi rate thấp hơn.

Đây là **đủ bối cảnh cho analyst đặt câu hỏi**. Nhưng nếu chuyển nguyên bốn panel lên slide cho một quyết định cụ thể, cần bổ sung headline và ưu tiên thị giác.

## 15. R: một biểu đồ trình bày có thông điệp

Đoạn sau chạy **sau mã R mục 14**, dùng base R và cùng dữ liệu.

~~~r
plot(
  1:8, rate_web,
  type="o", pch=16,
  col="#0072B2", lwd=3,
  ylim=c(0,12),
  xlim=c(1,9.4),
  xaxt="n",
  xlab="Tuần bắt đầu",
  ylab="Tỷ lệ hoàn tất booking 7 ngày (%)",
  main="Web chạm 10% ở 02/11 rồi trở lại 8%"
)

axis(
  side=1, at=1:8,
  labels=format(week_start, "%d/%m"),
  las=2, cex.axis=0.8
)

lines(
  1:8, rate_app,
  type="o", pch=17,
  col="#D55E00", lty=2, lwd=2
)

abline(h=c(0,5,10), col="#E0E0E0", lty=3)

text(8.15, 10, "App 10,0%",
     pos=4, col="#D55E00", cex=0.9)
text(8.15, 8, "Web 8,0%",
     pos=4, col="#0072B2", cex=0.9)

points(5, 10, pch=16, cex=1.8, col="#0072B2")
text(5, 11.15, "W5: cần kiểm tra nguyên nhân",
     col="#0072B2", cex=0.85)

mtext(
  "Dữ liệu giả lập | Cohort tuần | "
  , side=1, line=4.4, cex=0.7
)
~~~

**Trong một slide thực tế**, chân hình nên bổ sung cả nguồn, ngày snapshot, định nghĩa converted_7d/eligible và caveat. Base R plot chỉ minh họa thành phần chính; việc canh chữ cuối cùng cần kiểm tra trên kích thước xuất báo cáo thật.

### 15.1. Đừng thay đổi đồ thị để “kể chuyện mượt hơn”

Không nên:

- Xóa tuần 19/10 vì Web=7,5% làm hình khó nhìn.
- Chỉ lấy W4–W5 rồi gọi “xu hướng tăng liên tục”.
- Thêm một đường xu hướng đi lên không được hỗ trợ bởi tám điểm.
- Dùng màu đỏ để gợi sự cố khi chưa biết nguyên nhân.
- Đặt y-axis từ 9,9% đến 10,1% cho một đường nhưng 0–12% cho đường còn lại.
- Chọn một định nghĩa KPI khác cho Web/App.

**Câu chuyện phải đến từ dữ liệu đã kiểm tra**, không phải dữ liệu được chỉnh để khớp câu chuyện.

## 16. Khả năng tiếp cận: biểu đồ phải đọc được với nhiều người

Một biểu đồ tốt cho trình bày cần phục vụ cả người:

- Không tham gia phân tích.
- Có hạn chế phân biệt màu.
- Xem trên màn hình nhỏ.
- In tài liệu đen trắng.
- Dùng công nghệ hỗ trợ hoặc cần phiên bản mô tả bằng lời.

### 16.1. Không chỉ dùng màu để mã hóa

Trong mã ví dụ:

- Web: đường liền + marker tròn.
- App: đường nét đứt + marker vuông/tam giác.
- Nhãn kết thúc đường thể hiện tên kênh bằng chữ.

Vậy nếu in grayscale, vẫn có ít nhất **kiểu đường, marker và nhãn** để phân biệt.

### 16.2. Độ tương phản và kích thước chữ

Không đặt chú thích quan trọng cỡ 6 pt trên slide chiếu ở phòng họp. Kiểm tra thực tế ở kích thước sử dụng:

- Headline đọc được.
- Trục và nhãn không chồng.
- Chú thích W5 không che điểm dữ liệu.
- Footnote đủ rõ để đọc, hoặc được chuyển vào phần ghi chú/thuyết minh có thể truy xuất.
- Màu nhấn không làm mờ dữ liệu đối chứng tới mức người xem hiểu sai.

### 16.3. Alt text mô tả cả phát hiện và giới hạn

Ví dụ **alt text** cho hình trình bày:

> “Biểu đồ đường tỷ lệ hoàn tất booking trong bảy ngày của Web và App ở tám cohort tuần từ 05/10 đến 23/11/2026. App giữ mức 10% ở mọi tuần của dữ liệu giả lập. Web dao động quanh 8%, giảm xuống 7,5% ở tuần 19/10, đạt 10% ở tuần 02/11 và trở lại 8% ở tuần 09/11. Hình không xác định nguyên nhân của dao động.”

Một alt text tốt không chỉ ghi “Biểu đồ Web và App” hay lặp nguyên tiêu đề, mà **cho người không xem được hình biết thông tin chính**.

### 16.4. Luôn có bảng dữ liệu thay thế khi cần

Đối với chart quan trọng, đính kèm hoặc cho phép tải **bảng dữ liệu đã dùng để vẽ**, có đủ:

- week_start.
- channel.
- eligible_users.
- converted_7d.
- conversion_rate.
- source/version nếu là dữ liệu thật.

Như vậy người khác có thể đối chiếu số liệu mà không phải đo độ dài đường bằng mắt.

## 17. Bàn giao và QA biểu đồ trước khi xuất bản

### 17.1. Bảng kiểm kỹ thuật

| Kiểm tra | Lý do |
| --- | --- |
| **Đúng nguồn và snapshot** | Dữ liệu có thể thay đổi theo thời gian |
| **Đúng grain** | Tránh tính trùng user, session, booking |
| **Đúng denominator** | Rate không sai vì mẫu số lệch |
| **Đúng maturity** | Tránh cohort cuối chưa đủ theo dõi |
| **Không mất dòng khi JOIN** | Có thể tạo khác biệt kênh giả |
| **Không bị sai đơn vị** | 0,08 ≠ 0,08%; 8% khác 8 pp |
| **Đúng thứ tự tuần** | Không nối sai thời gian |
| **Số nguồn = số trên chart** | Chống sai do reshape hoặc filter |
| **Nhãn, chú thích, legend nhất quán** | Tránh đọc nhầm đường |
| **Trục trung thực** | Không phóng đại bằng hình học |
| **Không dùng màu duy nhất** | Khả năng tiếp cận |
| **Thông điệp không vượt bằng chứng** | Tránh suy luận nhân quả vô căn cứ |
| **Rõ exploratory hay confirmatory** | Tránh kiểm định sau lựa chọn |
| **Có code/version và owner** | Có thể tái lập/chỉnh sửa |

### 17.2. Kiểm tra tự động trước khi vẽ

Ví dụ Python:

~~~python
import numpy as np

# Chạy sau khi tạo data tại mục 3.
required = {
    "week_start", "channel",
    "eligible_users", "converted_7d",
    "conversion_rate",
}
assert required.issubset(data.columns)
assert data["week_start"].nunique() == 8
assert data["channel"].nunique() == 2
assert not data[["week_start", "channel"]].isna().any().any()
assert not data.duplicated(["week_start", "channel"]).any()

recomputed = data["converted_7d"]/data["eligible_users"]

assert np.allclose(data["conversion_rate"], recomputed)
assert data["eligible_users"].gt(0).all()
assert data["converted_7d"].between(
    0, data["eligible_users"]
).all()

weekly_count = data.groupby("week_start").size()
assert weekly_count.eq(2).all()

# Số ở biểu đồ phải đến từ cùng data.
assert int(data["converted_7d"].sum()) == 1399
assert int(data["eligible_users"].sum()) == 15690

print("BASIC_CHART_DATA_QA=PASS")
~~~

**Bản thân bộ kiểm tra này chưa xác minh được event-level uniqueness hoặc nguồn giao dịch thật**, vì bảng ví dụ không có user_id. Với dữ liệu sản xuất, cần QA ở cấp phát sinh và đối soát chéo nguồn.

### 17.3. Quy trình review nội dung

Một reviewer không chỉ kiểm tra chart chạy được. Họ nên hỏi:

1. Kết luận có được hỗ trợ bởi **số đã tính** không?
2. Có dùng đúng **từ ngữ của KPI** không?
3. Có “điểm dị thường” nào được chọn chỉ vì nổi bật sau nhiều lần khám phá không?
4. Nguồn bất định hoặc data-quality caveat có bị giấu ở appendix mà người xem không thấy không?
5. Có thể hiểu nhầm **Web 775** là conversion rate cao hơn **App 624** không?
6. Có thể hiểu nhầm một xu hướng quan sát thành tác động của can thiệp không?
7. Cần bước xác nhận nào trước khi hành động?

Nếu reviewer không thể tái tạo con số chủ chốt từ bảng dữ liệu hoặc code, **chưa nên công bố hình như bằng chứng chốt**.

## 18. Biểu đồ trình bày cho ba loại khán giả

Cùng dữ liệu, ba quyết định khác nhau có thể cần ba hình khác nhau.

### 18.1. Product manager điều tra W5

**Câu hỏi:** Web vì sao tăng tạm thời?

- **Biểu đồ chính:** hai đường rate Web/App qua tám tuần, chú thích W5.
- **Bảng phụ lục:** eligible, converted, raw event, nguồn dữ liệu.
- **Caveat:** chưa chứng minh nguyên nhân, cần drill down.
- **Hành động:** kiểm tra logging, campaign timeline, cohort mix; chuẩn bị thiết kế xác nhận nếu tìm ra giả thuyết có thể tác động.

### 18.2. Nhóm vận hành lập kế hoạch năng lực

**Câu hỏi:** Cần xử lý bao nhiêu booking từ mỗi kênh?

- **Biểu đồ chính:** số conversion/booking theo tuần, có mức năng lực.
- **Thông điệp:** Web có nhiều converted user-cohort-week hơn do volume lớn hơn trong ví dụ.
- **Caveat:** converted users **không tự bằng số booking** nếu một người có nhiều booking.
- **Hành động:** lấy **booking count thật** và chi phí xử lý nếu kế hoạch là năng lực xử lý đơn.

Không dùng 775 user converted như thể đó chắc chắn là 775 booking.

### 18.3. Lãnh đạo đánh giá hiệu suất theo kênh

**Câu hỏi:** Kênh nào có tỷ lệ chuyển đổi cao hơn trong phạm vi cohort đã đo?

- **Biểu đồ chính:** so tỷ lệ gộp Web **8,20%** và App **10,00%**.
- **Chú thích:** mẫu số 9.450 và 6.240 **user-week**, không phải unique users cả kỳ.
- **Caveat:** các kênh có thể khác cơ cấu người dùng, không suy ra di chuyển người dùng sang App sẽ tạo conversion tăng.
- **Hành động:** phân tích cơ cấu và đánh giá can thiệp cụ thể trước khi phân bổ ngân sách.

### 18.4. “Một biểu đồ cho mọi người” không phải luôn tối ưu

Nếu khán giả và quyết định khác nhau, nên có **các phiên bản thông điệp khác nhau**, nhưng:

- **Số liệu gốc và định nghĩa KPI phải thống nhất**.
- Không chọn một denominator khác chỉ để làm kết quả trông đẹp.
- Không xóa caveat quan trọng ở phiên bản dành cho lãnh đạo.
- Mỗi phiên bản có liên kết tới bảng hoặc notebook đối soát.

## 19. Chuyển phân tích sang khuyến nghị có căn cứ

Một biểu đồ chỉ nên dẫn tới hành động tương xứng với mức bằng chứng.

### 19.1. Từ quan sát tới giả thuyết cần kiểm tra

**Quan sát đúng:**

> “Web đạt 10% conversion ở cohort 02/11, trong khi các tuần lân cận là 8%.”

**Những giả thuyết cần xem xét:**

- Thay đổi thành phần New/Returning trong cohort Web.
- Một chiến dịch hoặc thay đổi giao diện diễn ra gần thời điểm đó.
- Conversion event bị ghi nhận khác.
- Booking được đối soát lại sau kỳ.
- Dao động ngẫu nhiên trong hành vi người dùng.

**Không tự chọn một giả thuyết làm nguyên nhân** chỉ vì nó hợp với kỳ vọng sản phẩm.

### 19.2. Kế hoạch xác nhận phù hợp

1. Kiểm tra lại **truy vấn và tracking** ở cấp user_id/booking.
2. Đối soát **t0 và maturity** của cohort W5 với các tuần khác.
3. Tách cohort theo biến **đã đo trước t0** và ghi số n từng nhóm.
4. Kiểm tra timeline thay đổi sản phẩm/chiến dịch.
5. Chốt một giả thuyết xác nhận **trước khi nhìn dữ liệu mới**.
6. Nếu là can thiệp khả thi, cân nhắc **A/B test** có randomization và guardrail.
7. Nếu không thể randomize, xác định điều kiện của thiết kế causal quan sát (DiD/ITS/RDD nếu phù hợp), không tự suy từ before–after.
8. Báo kết quả cùng **mức bất định, phạm vi áp dụng và chi phí/giá trị kinh doanh**.

### 19.3. Đoạn báo cáo ví dụ

> “Từ bảng dữ liệu giảng dạy giả lập gồm tám cohort tuần, Web có tổng 775 lượt user-week chuyển đổi trên 9.450 lượt eligible (≈8,20%), còn App có 624 trên 6.240 (10,00%). Web đạt 10% tại cohort bắt đầu 02/11 rồi trở về 8% ở tuần sau. Đây là **biến động mô tả**, chưa xác định có phải do chiến dịch, thay đổi sản phẩm, thành phần người dùng hay logging. Nhóm đề xuất đối soát sự kiện và cohort mix của tuần 02/11, rồi xác nhận một giả thuyết cụ thể bằng dữ liệu độc lập hoặc thiết kế thử nghiệm phù hợp trước khi đổi chính sách.”

Đoạn này **không gán nguyên nhân** và **không đổi mẫu số**, đồng thời vẫn giúp một người ra quyết định biết bước tiếp theo.

## 20. Những sai lầm phổ biến và cách sửa

| Sai lầm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Đưa 12 chart EDA lên một slide không có headline | Người xem không biết thông điệp | Một câu hỏi/slide, appendix cho drill-down |
| Vẽ chart trước khi chốt KPI | Có thể chọn mẫu số thuận mắt | Định nghĩa outcome, denominator, grain |
| Kể “W5 tăng do campaign” từ line chart | Quan sát ≠ nhân quả | Ghi rõ giả thuyết, đề xuất xác nhận |
| Lấy số converted để chứng minh hiệu suất conversion | Count bị ảnh hưởng bởi volume | Dùng rate có mẫu số |
| Lấy rate để suy ra tổng workload | Rate không phải số booking | Dùng counts đúng đơn vị nghiệp vụ |
| Trung bình tỷ lệ tuần không trọng số nhưng gọi rate toàn kỳ | Tuần có n khác nhau | Tổng converted / tổng eligible |
| Gộp user-week thành unique users tám tuần | Một người có thể lặp | Xác định lại population và dedup |
| Coi người chưa đủ maturity là chưa conversion | Thời gian quan sát thiếu | Chờ đầy đủ và đối soát outcome |
| Đặt bar từ 9,8% thay vì 0% | Phóng đại chiều dài | Bắt đầu 0 cho bar hoặc dùng dot plot |
| Dùng dual axis để tạo đường tương quan | Hệ trục tùy chọn gây ảo giác | Small multiples/đơn vị riêng |
| Đổi màu của Web giữa các slide | Gây nhầm nhóm | Quy ước palette nhất quán |
| Dùng màu đơn độc cho phân biệt | Người xem khó phân biệt màu | Thêm marker, linetype, nhãn chữ |
| Dùng pie cho hai rate Web và App | Không phải thành phần một tổng | Dot/bar trực tiếp |
| Cắt bỏ W3 vì Web 7,5% | Chọn dữ liệu thuận câu chuyện | Giữ toàn bộ kỳ định trước, giải thích filter |
| Sort tuần theo value | Phá logic thời gian | Sort week_start |
| Xem p-value sau chọn outlier rồi gọi confirmatory | Multiple testing/selection bias | Holdout độc lập, kế hoạch xác nhận |
| Gắn CI không nói giả định | CI có thể bị đọc sai | Ghi method, population, dependence |
| Khẳng định hai CI chồng lấp nghĩa không có khác biệt | Không phải kiểm định hiệu đúng | Tính uncertainty của hiệu theo thiết kế |
| Dùng font nhỏ để nhét footnote quan trọng | Người xem không biết giới hạn | Viết caveat dễ đọc trên hình |
| Có legend nhưng không có đơn vị trên trục | Người xem không biết %/pp | Ghi đơn vị rõ ràng |
| Không lưu ngày snapshot | Không tái lập khi dữ liệu cập nhật | Version code, dữ liệu, định nghĩa |
| Dashboard tương tác không có bản tóm tắt | Lãnh đạo phải tự tìm kết luận | Tạo lớp tường thuật và CTA phù hợp |
| Xem 775 Web và 624 App là số booking | Outcome là user chuyển đổi | Không đổi đơn vị từ user sang booking |
| Kết luận nguyên nhân từ biểu đồ được làm đẹp | Đẹp không tăng bằng chứng | Chốt thiết kế phân tích nhân quả riêng |

## 21. Bài tập thực hành

Các bài tập dùng **bảng giả lập ở mục 2**, trừ khi ghi rõ là một tình huống riêng. **Không tự suy ra dữ liệu ở cấp user_id ngoài các số tổng đã cho.**

### Bài 1 — Phân loại mục tiêu biểu đồ

Một analyst tạo 16 biểu đồ từ các biến conversion, volume, week và channel để xem có gì khác thường. Sau đó họ chọn một hình minh họa phát hiện đáng chú ý để trình bày với product manager.

Phần nào là **khám phá**, phần nào là **trình bày**? Hai phần khác nhau ở điều gì?

### Bài 2 — Xác định grain

Một bảng có 16 dòng, mỗi dòng là một tuần × một kênh, nhưng cùng người dùng có thể xuất hiện ở nhiều tuần.

Tổng eligible của tám tuần có phải số **user_id duy nhất toàn kỳ** không? Vì sao? Đề xuất dữ liệu cần có nếu muốn tính conversion trên người duy nhất tám tuần.

### Bài 3 — Rate từng tuần

Với cohort Web bắt đầu 02/11 có 125 conversion trong 1.250 eligible:

1. Tính tỷ lệ.
2. So với tuần 26/10 có 92/1.150.
3. Chênh lệch tính theo **pp** là bao nhiêu?
4. Mức thay đổi tương đối so với tỷ lệ tuần 26/10 là bao nhiêu?

### Bài 4 — Gộp đúng mẫu số

Tổng Web = 775/9.450, App = 624/6.240.

1. Tính conversion rate mỗi kênh.
2. Tính gap Web−App theo pp.
3. Vì sao không được kết luận Web hiệu quả hơn chỉ vì 775 > 624?

### Bài 5 — Trung bình của rate

Rate Web theo tuần lần lượt là 8%, 8%, 7,5%, 8%, 10%, 8%, 8%, 8%.

1. Tính trung bình đơn giản.
2. So với 775/9.450.
3. Hai giá trị trả lời những câu hỏi gì khác nhau?

### Bài 6 — Chọn chart đúng theo người xem

Ba người hỏi:

- Product manager: “Web có tuần nào khác thường?”
- Operations: “Kênh nào mang nhiều khối lượng xử lý hơn?”
- Lãnh đạo: “Kênh nào có tỷ lệ conversion gộp tốt hơn?”

Hãy chọn chart chính và một chỉ số cần thêm cho mỗi người.

### Bài 7 — Tiêu đề trung thực

Chọn tiêu đề phù hợp hơn với dữ liệu:

A. “Chiến dịch tháng 11 giúp Web tăng conversion 25%”.

B. “Web chạm 10% vào tuần 02/11 rồi trở lại 8%”.

C. “Web đã tăng trưởng bền vững từ tháng 10”.

Giải thích vì sao hai tiêu đề còn lại không được dữ liệu hỗ trợ.

### Bài 8 — Trục y và độ dài

Một người vẽ **biểu đồ cột** Web=8,20% và App=10,00% với trục y từ 8% đến 10,5%, rồi kết luận App “vượt xa” Web.

Phân tích nguy cơ hiểu sai và đề xuất ít nhất hai cách vẽ đúng hơn.

### Bài 9 — Khám phá và kiểm định

Analyst thử hàng trăm lát dữ liệu rồi chọn W5 Web để chạy một phép kiểm định giả thuyết; sau đó họ trình bày p<0,05 như xác nhận đã dự kiến từ đầu.

Sai ở đâu? Cần sửa quy trình ra sao nếu kết luận sẽ ảnh hưởng một quyết định lớn?

### Bài 10 — Maturity và thiếu dữ liệu

Một cohort có eligible=1.000 nhưng chỉ 800 người đã đủ 7 ngày quan sát; trong số 800 có 80 conversion.

Có được chia 80/1.000 và coi đó là conversion rate bảy ngày chính thức không? Có được tự chia 80/800 rồi coi đã hết selection bias không? Cần kiểm tra gì?

### Bài 11 — Màu và khả năng tiếp cận

Một biểu đồ dùng hai đường **đều nét liền**, chỉ khác đỏ/xanh và chú thích bằng legend nhỏ. Đề xuất ít nhất bốn cải tiến để người xem không phụ thuộc hoàn toàn vào màu.

### Bài 12 — Chọn visualization khi có dữ liệu phân phối

Bạn có bảng **giá trị booking trên từng booking**, muốn xem phần đuôi giá trị lớn và median theo channel.

Nên thử những biểu đồ nào trong EDA? Biểu đồ trình bày nào phù hợp nếu kết luận chính là “đuôi App dài hơn”? Cần bổ sung gì về mẫu và kiểm tra bất định?

### Bài 13 — Python: EDA và slide

Dùng code ở mục 3, 5 và 8:

1. Xác nhận 16 dòng và đúng 2 kênh/tuần.
2. Tạo dashboard bốn ô.
3. Tạo chart trình bày một thông điệp về W5.
4. Chỉ ra ít nhất ba chi tiết đã bỏ hoặc đơn giản hóa khi chuyển từ dashboard sang slide.
5. Ghi một câu caveat không gán nguyên nhân.

### Bài 14 — R: tái lập các phép tính

Dùng base R mục 14–15:

1. Tạo 16 dòng dữ liệu.
2. Tính rate Web/App gộp.
3. Vẽ hai đường theo tuần.
4. Đánh dấu W5 và ghi thông điệp.
5. Chỉ ra vì sao cùng seed không cần thiết trong ví dụ này.

### Bài 15 — Bảng QA cho báo cáo

Hãy đề xuất năm assertion hoặc kiểm tra dữ liệu trước khi xuất chart: uniqueness, numerator≤denominator, thứ tự thời gian, maturity, n đủ và/hoặc phiên bản định nghĩa KPI.

### Bài 16 — Không có dữ liệu để kết luận nhân quả

Một người nói:

> “Web tăng từ 8% lên 10% trong W5. Có thể kết luận giao diện mới làm tăng 2 pp không?”

Hãy trả lời bằng 4–5 câu, phân biệt quan sát, giả thuyết và thiết kế xác nhận.

### Bài 17 — Viết caption và alt text

Viết:

1. Một caption tối đa hai câu cho biểu đồ trình bày.
2. Một alt text mô tả Web và App theo tám tuần.
3. Một ghi chú nguồn/mẫu số/ngày snapshot.

Đảm bảo người không xem hình cũng hiểu W5 không phải bằng chứng nhân quả.

### Bài 18 — Trình bày cho ba khán giả

Từ cùng dữ liệu, viết ba câu headline khác nhau cho product manager, operations và lãnh đạo mà **không đổi định nghĩa metric hoặc thổi phồng kết quả**.

### Gợi ý tự đối chiếu

1. **Bài 1:** Vẽ 16 hình để tìm mẫu hình là **EDA**; chọn một phát hiện đã kiểm tra, đặt headline và thiết kế cho PM là **presentation**. Khác mục tiêu, mức chi tiết, người xem, chú thích và mức độ hoàn thiện.
2. **Bài 2:** **Không**. Một user_id có thể thuộc nhiều cohort tuần; tổng là lượt **user-week**. Muốn conversion trên người duy nhất tám tuần cần bản ghi user_id, t0, channel quy định cho kỳ, booking trong cửa sổ và cách dedup toàn kỳ.
3. **Bài 3:** \(125/1250=10\%\); \(92/1150=8\%\). Hiệu **+2 pp**, thay đổi tương đối **(10−8)/8=+25%**. Chưa biết nguyên nhân.
4. **Bài 4:** Web **≈8,2011%**, App **10%**, Web−App **≈−1,7989 pp**. Web có n eligible lớn hơn (9.450 so 6.240), nên converted counts cao hơn không tự nghĩa rate cao hơn.
5. **Bài 5:** Trung bình giản đơn **8,1875%**, tỷ lệ gộp **≈8,2011%**. Đầu tiên cân bằng trọng số **mỗi tuần**; thứ hai cân theo **số lượt eligible trong các tuần**.
6. **Bài 6:** PM dùng **line chart theo tuần**, kèm volume/maturity. Operations dùng **counts theo tuần** nhưng phải xác định muốn booking count hay converted users. Lãnh đạo dùng **dot/bar của rate gộp**, kèm mẫu số và caveat cơ cấu kênh.
7. **Bài 7:** **B**. A gán nguyên nhân chiến dịch không có trong dữ liệu; C nói bền vững khi Web đã trở lại 8%.
8. **Bài 8:** Cột từ 8% phóng đại hình học khác biệt; dùng **bar bắt đầu từ 0** hoặc **dot plot rõ trục**, ghi **8,20% và 10,00%**, cùng mẫu số và đơn vị.
9. **Bài 9:** Đã **chọn lát sau khi xem rất nhiều kết quả**, p-value đơn lẻ có nguy cơ selection/multiple-testing bias. Phải gắn nhãn exploratory, chốt hypothesis và phương pháp trước **holdout mới** hoặc dùng kiểm soát nhiều kiểm định phù hợp.
10. **Bài 10:** Không mặc định gán 200 chưa mature thành nonconversion. Chỉ phân tích 800 đã mature cũng có thể bị selection theo ngày/arm/kênh. Cần chờ cohort đủ theo dõi, xem timestamp, delay, selection và data-quality.
11. **Bài 11:** Dùng **nét liền/nét đứt**, marker tròn/vuông, direct labels, màu có tương phản, font đủ lớn, alt text và bảng dữ liệu thay thế.
12. **Bài 12:** EDA có thể dùng histogram/density, box/violin, ECDF, quantile và kiểm tra top outliers. Presentation có thể dùng **box/quantile point plot** phù hợp, với n, scale cùng đơn vị, uncertainty/độ nhạy outlier; không gọi “đuôi dài hơn” khi không có định nghĩa/phân phối kiểm tra.
13. **Bài 13:** Data có **16 dòng**, 2 channel/tuần; dashboard gồm rate, denominator, gap và counts. Slide giữ hai line + W5 + direct label, bỏ các panel phụ; caveat “chưa xác định nguyên nhân biến động Web W5”.
14. **Bài 14:** Tỷ lệ Web **775/9450**, App **624/6240=10%**; R vẽ W5 Web 10%, W6 Web 8%. Dữ liệu được **gán trực tiếp**, không sinh ngẫu nhiên nên seed không ảnh hưởng.
15. **Bài 15:** Kiểm tra unique (week_start,channel), 0≤converted≤eligible và eligible>0, đúng tám tuần hai kênh, ngày snapshot đủ 7d, denominator có đúng unique user/tuần, dữ liệu nguồn/code có version, đơn vị tỷ lệ hiển thị đúng.
16. **Bài 16:** Chỉ có thể nói Web **quan sát tăng +2 pp** từ tuần 26/10 sang 02/11. Không có biến can thiệp hoặc randomization, nên chưa nhận dạng tác động giao diện. Cần kiểm tra tracking, mix và maturity, rồi thiết kế A/B hoặc nghiên cứu causal có giả định phù hợp nếu muốn quy nguyên nhân.
17. **Bài 17:** Caption ví dụ: “Web đạt 10% ở cohort 02/11 rồi trở lại 8%, App giữ 10% trong dữ liệu giả lập. Biến động chưa có nguyên nhân được xác định.” Alt text nêu tám tuần, 7,5% Web tuần 19/10, W5 Web 10%, W6 Web 8%, App 10% các tuần. Nguồn: bảng giả lập theo user-week, converted_7d/eligible_users, snapshot 10/12/2026.
18. **Bài 18:** PM: “Web W5 chạm 10% nhưng không duy trì; cần kiểm tra nguyên nhân.” Operations: “Web có 775 converted user-week so 624 của App trong tám cohort, song chưa phải số booking.” Lãnh đạo: “Tỷ lệ gộp theo eligible user-week là Web 8,20%, App 10,00%; chênh lệch mô tả không chứng minh tác động kênh.”

## Kết luận

**Biểu đồ khám phá giúp người phân tích phát hiện câu hỏi; biểu đồ trình bày giúp một khán giả hiểu câu trả lời đã được kiểm tra và điều cần làm tiếp.** Một dashboard nhiều hình có thể rất tốt cho EDA nhưng không nên tự động biến thành slide. Ngược lại, một slide ngắn gọn không thể thay thế đối soát mẫu số, nguồn và bất định trước đó.

Trong DATA_ANALYTICS, hãy đi theo chuỗi **câu hỏi kinh doanh → hợp đồng dữ liệu → khám phá nhiều góc nhìn → kiểm tra tính đúng → xác nhận khi cần → chọn một thông điệp → trực quan hóa trung thực → khuyến nghị**. Dù dùng Python hay R, phải giữ đúng **grain, mẫu số, đơn vị %, điểm phần trăm, kỳ và phạm vi kết luận**. Hình ảnh tốt không chỉ dễ nhìn mà còn không nói mạnh hơn bằng chứng, để kết quả phân tích trở thành **khuyến nghị kinh doanh có căn cứ**.
