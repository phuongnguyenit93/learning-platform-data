# Chọn biểu đồ theo câu hỏi so sánh, phân phối, quan hệ hoặc thay đổi

Một nhóm kinh doanh của nền tảng cho thuê thiết bị hỏi: **“Hoạt động đặt thuê có tốt lên không, kênh nào đang đóng góp nhiều, các đơn hàng có giá trị như thế nào và ngân sách quảng cáo liên quan ra sao đến số đơn?”** Nếu đặt bốn câu hỏi đó lên cùng một biểu đồ cột, hoặc chọn loại biểu đồ chỉ vì trông đẹp, rất dễ đánh mất ý nghĩa của dữ liệu. **Câu hỏi phân tích phải quyết định hình thức biểu đồ**, không phải ngược lại.

Ví dụ:

- Để **so sánh** số lượt xác nhận giữa app và web, cần nhìn các **nhóm danh mục**.
- Để hiểu **phân phối** giá trị đơn thuê, cần nhìn **toàn bộ độ trải, trung vị, đuôi và điểm bất thường**, không chỉ giá trị trung bình.
- Để tìm **mối quan hệ** giữa ngân sách marketing và số đơn theo tuần, cần nhìn **từng cặp quan sát**, không chỉ tổng của mỗi biến.
- Để xem **thay đổi** số lượt xác nhận qua 28 ngày, cần giữ **trục thời gian theo thứ tự**; biểu đồ cột sắp xếp giảm dần có thể phá mất xu hướng.

Bài **“Chọn biểu đồ theo câu hỏi so sánh, phân phối, quan hệ hoặc thay đổi”** thuộc chương **Trực quan hóa dữ liệu** của học phần **DATA_ANALYTICS**. Học phần hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

Trọng tâm bài này là **phương pháp chọn biểu đồ**, kiểm tra dữ liệu trước khi vẽ, diễn giải đúng điều biểu đồ cho thấy và tránh biến tương quan thành kết luận nhân quả. Bài có các ví dụ **Python/pandas/Matplotlib**, bộ dữ liệu minh họa tự tạo, câu hỏi thực hành và phần tự đối chiếu. Mọi con số bên dưới là **dữ liệu giả định dành cho học tập**, không phải chỉ số vận hành thực tế của Rental App.

**Quy tắc ghi nhớ:** xác định trước **câu hỏi – đơn vị quan sát – biến trên mỗi trục – mẫu số – kỳ thời gian – thông điệp cần kiểm chứng**, sau đó mới chọn **cột/chấm/histogram/boxplot/scatter/đường**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân loại một câu hỏi phân tích thành **so sánh**, **phân phối**, **quan hệ** hoặc **thay đổi theo thời gian**; nhận ra câu hỏi có thể cần **hơn một biểu đồ**.
2. Chọn biểu đồ cột, thanh ngang, chấm, nhóm cột hoặc slope chart theo số danh mục và mục đích so sánh.
3. Chọn histogram, boxplot, violin plot hoặc ECDF theo câu hỏi về **dạng phân phối, trung vị, phân vị, đuôi và ngoại lệ**.
4. Chọn scatter plot, biểu đồ mật độ/hexbin và cách mã hóa màu/kích thước khi xem quan hệ giữa **hai biến định lượng**.
5. Chọn line chart, step chart, area chart hoặc heatmap thời gian để xem **xu hướng, chu kỳ, điểm gãy và thay đổi thành phần**.
6. Phân biệt **số đếm, tỷ lệ, phần trăm, điểm phần trăm, trung bình và tổng**, cùng đơn vị và mẫu số phù hợp.
7. Chuẩn bị dữ liệu đúng **grain**, xử lý ngày giờ, thiếu ngày, trùng dòng, giá trị 0 và phép tổng hợp có trọng số trước khi vẽ.
8. Nhận diện những biểu đồ dễ gây hiểu nhầm: **cột không bắt đầu từ 0**, trục kép không có quan hệ rõ, cột 3D, màu nhấn sai, biểu đồ tròn quá nhiều mục, lược bỏ nhóm nhỏ và “làm mượt” che biến động.
9. Tạo các biểu đồ cơ bản bằng pandas và Matplotlib, đặt tên trục, đơn vị, chú thích, phạm vi thời gian, quy tắc lọc và nguồn dữ liệu.
10. Viết một **chart specification** để người khác kiểm tra được thông điệp, phép tổng hợp và giới hạn suy luận.

## 2. Bắt đầu từ câu hỏi, không bắt đầu từ thư viện vẽ

### 2.1. Bốn họ câu hỏi

| Câu hỏi cần trả lời | Đối tượng được so | Biểu đồ ứng viên | Cảnh báo chính |
|---|---|---|---|
| **So sánh** | Nhóm, danh mục, kênh, khu vực | Bar/column, dot plot, grouped bar, slope chart | Phải cùng đơn vị, kỳ, mẫu số |
| **Phân phối** | Nhiều quan sát của **một biến** | Histogram, boxplot, violin, ECDF | Không giấu đuôi, outlier, kích thước mẫu |
| **Quan hệ** | Cặp biến X–Y trên **cùng đơn vị** | Scatter, hexbin, bubble (thận trọng), heatmap tương quan | Tương quan không phải tác động nhân quả |
| **Thay đổi** | Một chỉ số qua những mốc **có thứ tự thời gian** | Line, step, area, calendar heatmap | Trục thời gian, thiếu ngày, seasonality, đổi định nghĩa |

Một câu hỏi có thể giao nhiều họ. Ví dụ **“kênh nào tăng nhanh nhất theo tháng?”** cần **thay đổi qua thời gian** *và* **so sánh giữa kênh**. Khi đó line chart nhiều đường với số nhóm nhỏ hoặc small multiples thường hợp lý hơn một bảng xếp hạng tổng cả năm.

### 2.2. Trước khi mở Matplotlib, hỏi sáu điều

1. **Đối tượng là gì?** Một người dùng, một lượt truy cập, một đơn, một điểm nhận/trả, một ngày hay một tháng?
2. **Câu hỏi cần loại quan hệ nào?** So sánh nhóm, hình dạng phân phối, đồng biến giữa X/Y hay diễn biến theo thời gian?
3. **Chỉ số là số tuyệt đối hay tỷ lệ?** `confirmed_sessions` và `confirmed_sessions / eligible_sessions` trả lời những câu khác nhau.
4. **Biến có loại gì?** Category không có thứ tự, thứ bậc, số liên tục hay timestamp?
5. **Kỳ và quần thể có đồng nhất không?** Tuần có cùng số ngày, nhóm có cùng mức exposure, nguồn có missing không?
6. **Người xem cần đưa ra quyết định gì?** So chi phí kênh, phát hiện bất thường, chẩn đoán phân phối, lập dự báo hay kiểm định một giả thuyết?

**Không phải mọi câu hỏi đều cần biểu đồ.** Nếu chỉ muốn nói “tổng số đơn xác nhận hôm qua là 257”, một con số có nhãn và so với mục tiêu có thể rõ hơn một biểu đồ chiếm nhiều diện tích. Nếu cần chính xác từng giá trị của nhiều dòng, bảng có thể phù hợp hơn.

### 2.3. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    Q["Câu hỏi kinh doanh và đối tượng phân tích"] --> A{"Trục thông tin chính là gì?"}
    A -- "Danh mục" --> B["So sánh: bar/dot/grouped bar"]
    A -- "Giá trị của một biến" --> C["Phân phối: histogram/box/ECDF"]
    A -- "Hai biến trên từng quan sát" --> D["Quan hệ: scatter/hexbin"]
    A -- "Thời điểm có thứ tự" --> E["Thay đổi: line/step/area"]
    B --> F["Kiểm tra đơn vị, mẫu số và sắp xếp"]
    C --> G["Kiểm tra n, bin, phân vị, ngoại lệ"]
    D --> H["Kiểm tra confounding, trùng điểm và thang"]
    E --> I["Kiểm tra grain thời gian, gap, seasonality"]
    F --> J["Thiết kế thang/màu/nhãn và diễn giải"]
    G --> J
    H --> J
    I --> J
~~~

**Không tự động suy chart chỉ từ dtype.** Một cột ngày có thể dùng để **so số lượng theo thứ** (bar chart), để xem **xu hướng 28 ngày** (line chart) hoặc để xem **phân phối giờ tạo đơn** (histogram/circular chart). Câu hỏi và cách tổng hợp mới quyết định.

## 3. Hợp đồng dữ liệu trước khi chọn biểu đồ

Để tránh nhầm đơn vị, ta dùng bộ dữ liệu mô phỏng gồm **28 ngày liên tiếp** và **hai kênh**.

| Thuộc tính | Quy tắc giả định |
|---|---|
| **Grain bảng chính** | Một hàng = **một kênh trong một ngày địa phương** |
| **Khóa của hàng** | `(date_local, channel)` |
| **Khoảng thời gian** | 02/11–29/11/2026, **28 ngày**, bốn tuần thứ Hai–Chủ nhật |
| **Timezone** | `Asia/Ho_Chi_Minh`; ngày được xác định theo giờ địa phương |
| **Kênh** | `app`, `web` |
| **`eligible_sessions`** | Số phiên truy cập đủ điều kiện ở kênh/ngày |
| **`confirmed_sessions`** | Số phiên trong đó có ít nhất một đơn được xác nhận theo định nghĩa giả định |
| **Tỷ lệ theo phiên** | `confirmed_sessions / eligible_sessions` |
| **Phạm vi kết luận** | Mô tả phiên truy cập trong các ngày được tạo, **không phải** user-level A/B test |
| **Dữ liệu bổ trợ** | Danh sách giá trị đơn hư cấu và tám tuần marketing để minh họa hai họ biểu đồ khác, **không cộng dồn** với bảng 28 ngày |

**Phân biệt phiên và người dùng:** một người có thể quay lại nhiều phiên. Tỷ lệ ở đây là **theo phiên** và không tự chuyển thành xác suất trên một người duy nhất. Nếu muốn phân tích ở cấp khách, phải làm bảng user-grain và quy tắc dedup rõ ràng.

### 3.1. Tạo bộ dữ liệu chính bằng pandas

Code không cần CSV hay truy cập hệ thống. Dữ liệu được dựng theo quy tắc cố định để người học có thể kiểm lại tổng số.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

dates = pd.date_range(
    "2026-11-02",
    periods=28,
    freq="D",
    tz="Asia/Ho_Chi_Minh",
)

records = []

for i, date in enumerate(dates):
    week_index = i // 7
    is_weekend = date.weekday() >= 5

    # Mọi con số sau là GIẢ ĐỊNH cho thực hành.
    app_sessions = (
        160 + 10 * week_index + (40 if is_weekend else 0)
    )
    web_sessions = (
        120 + 6 * week_index + (25 if is_weekend else 0)
    )
    app_confirmed = (
        20 + 2 * week_index + (8 if is_weekend else 0)
    )
    web_confirmed = (
        13 + week_index + (5 if is_weekend else 0)
    )

    records.extend([
        {
            "date_local": date,
            "week_index": week_index + 1,
            "channel": "app",
            "eligible_sessions": app_sessions,
            "confirmed_sessions": app_confirmed,
        },
        {
            "date_local": date,
            "week_index": week_index + 1,
            "channel": "web",
            "eligible_sessions": web_sessions,
            "confirmed_sessions": web_confirmed,
        },
    ])

df = pd.DataFrame(records)

assert df.shape == (56, 5)
assert not df.duplicated(
    ["date_local", "channel"]
).any()
assert (df["eligible_sessions"] > 0).all()
assert (
    df["confirmed_sessions"] <= df["eligible_sessions"]
).all()
assert df["date_local"].nunique() == 28
assert set(df["channel"]) == {"app", "web"}

df["session_conversion_rate"] = (
    df["confirmed_sessions"] / df["eligible_sessions"]
)

print(df.head(6).to_string(index=False))
~~~

Vì có 28 ngày × 2 kênh, bảng có **56 hàng**. Cột `session_conversion_rate` là **tỷ số**; nếu biểu diễn dưới dạng %, nhân 100 chỉ khi gắn nhãn hoặc format trục. **Không nhân 100 rồi lại format bằng phần trăm tự động thêm lần nữa.**

### 3.2. Đối soát dữ liệu trước khi vẽ

~~~python
channel_summary = (
    df.groupby("channel", as_index=False)
      .agg(
          eligible_sessions=("eligible_sessions", "sum"),
          confirmed_sessions=("confirmed_sessions", "sum"),
      )
)

channel_summary["conversion_rate"] = (
    channel_summary["confirmed_sessions"]
    / channel_summary["eligible_sessions"]
)

assert (
    channel_summary.set_index("channel")
                   .loc["app", "eligible_sessions"]
) == 5220
assert (
    channel_summary.set_index("channel")
                   .loc["app", "confirmed_sessions"]
) == 708
assert (
    channel_summary.set_index("channel")
                   .loc["web", "eligible_sessions"]
) == 3812
assert (
    channel_summary.set_index("channel")
                   .loc["web", "confirmed_sessions"]
) == 446

assert int(df["eligible_sessions"].sum()) == 9032
assert int(df["confirmed_sessions"].sum()) == 1154

overall_rate = (
    df["confirmed_sessions"].sum()
    / df["eligible_sessions"].sum()
)

print(channel_summary.to_string(index=False))
print("Tỷ lệ chung theo phiên:", round(100*overall_rate, 2), "%")
~~~

| Kênh | Phiên đủ điều kiện | Phiên có xác nhận | Tỷ lệ theo phiên |
|---|---:|---:|---:|
| **app** | **5.220** | **708** | **13,56%** |
| **web** | **3.812** | **446** | **11,70%** |
| **Tổng** | **9.032** | **1.154** | **12,78%** |

**Đây là phép đếm mô phỏng, không phải tác động nhân quả của kênh.** Các phiên app và web có thể thuộc những nhóm khách khác nhau; không kết luận “chuyển một người từ web sang app làm tỷ lệ tăng 1,86 điểm” chỉ từ bảng này.

## 4. Họ câu hỏi thứ nhất: **so sánh** giữa các danh mục

### 4.1. Khi nào dùng bar hoặc horizontal bar?

**Bar chart** phù hợp nếu trục danh mục có một số nhóm và muốn so độ lớn bằng **độ dài từ gốc 0**. Có thể dùng:

- **Cột đứng:** số ít nhóm, tên ngắn, thứ tự tự nhiên như tuần 1–4.
- **Thanh ngang:** tên nhóm dài, nhiều danh mục cần xếp hạng.
- **Dot plot:** so sánh giá trị giữa nhiều nhóm trên trục chung, đặc biệt khi chênh lệch nhỏ.
- **Grouped bar:** hai hoặc vài series đặt cạnh nhau trên mỗi danh mục, nếu số nhóm không quá nhiều.
- **Slope chart:** hai mốc thời gian cho cùng danh mục, muốn nhấn **hướng thay đổi** hơn tổng giá trị.

**Bar chart phải bắt đầu trục độ dài ở 0** nếu dùng chiều dài cột để mã hóa đại lượng. Một cột từ 11% đến 14% nhưng trục cắt từ 10% sẽ làm chênh lệch trông cực lớn nếu người xem tưởng độ dài tượng trưng toàn giá trị.

### 4.2. Câu hỏi A: kênh nào có nhiều lượt xác nhận hơn?

Ở cùng khoảng 28 ngày:

- App: **708 phiên có xác nhận**.
- Web: **446 phiên có xác nhận**.

Biểu đồ thanh ngang theo **số lượng phiên** trả lời trực tiếp câu hỏi về đóng góp số tuyệt đối.

~~~python
bars_count = (
    channel_summary.sort_values("confirmed_sessions")
)

fig, ax = plt.subplots(figsize=(7, 3.4))

ax.barh(
    bars_count["channel"],
    bars_count["confirmed_sessions"],
)

ax.set_xlim(left=0)
ax.set_xlabel("Phiên có ít nhất một đơn xác nhận (phiên)")
ax.set_ylabel("Kênh")
ax.set_title(
    "App có nhiều phiên xác nhận hơn web trong 28 ngày giả định"
)

for row_idx, row in enumerate(bars_count.itertuples()):
    ax.text(
        row.confirmed_sessions + 8,
        row_idx,
        f"{row.confirmed_sessions:,.0f}",
        va="center",
    )

ax.set_xlim(
    0, bars_count["confirmed_sessions"].max() * 1.22
)
plt.tight_layout()
plt.show()
~~~

**Thông điệp được phép nói:** trong 28 ngày mô phỏng, app có **nhiều phiên xác nhận hơn**. Chưa thể nói app “hiệu quả hơn” vì app cũng có **nhiều phiên đủ điều kiện hơn**.

### 4.3. Câu hỏi B: kênh nào có tỷ lệ xác nhận theo phiên cao hơn?

Nếu quyết định là **cải thiện hiệu quả phễu**, so tỷ lệ với mẫu số rõ ràng:

\[
r_c=\frac{\sum_d\mathrm{confirmed}_{c,d}}
{\sum_d\mathrm{eligible}_{c,d}}.
\]

Ở đây app khoảng **13,56%**, web **11,70%**. Nên biểu diễn trên trục **điểm phần trăm**, kèm **n** mỗi kênh.

~~~python
rate_table = (
    channel_summary.sort_values("conversion_rate")
)

fig, ax = plt.subplots(figsize=(7.5, 3.5))

bars_rate = ax.barh(
    rate_table["channel"],
    100 * rate_table["conversion_rate"],
)

ax.set_xlim(
    0,
    100 * rate_table["conversion_rate"].max() * 1.52
)

ax.set_xlabel("Phiên có xác nhận / phiên đủ điều kiện (%)")
ax.set_ylabel("Kênh")
ax.set_title(
    "Tỷ lệ theo phiên: app 13,56%, web 11,70% (dữ liệu giả định)"
)

for bar, row in zip(bars_rate, rate_table.itertuples()):
    ax.text(
        bar.get_width() + 0.25,
        bar.get_y() + bar.get_height() / 2,
        f"{100*row.conversion_rate:.2f}%"
        f"  (n={row.eligible_sessions:,})",
        va="center",
    )

plt.tight_layout()
plt.show()
~~~

Hai cách nhìn **số lượng** và **tỷ lệ** có thể kể hai câu chuyện khác nhau. Nếu một kênh có nhiều phiên mà tỷ lệ thấp, bài toán có thể là **tối ưu phễu**, không chỉ tăng traffic. Không đưa hai đại lượng có **đơn vị khác nhau** lên hai trục tung của cùng một hình nếu người xem dễ đọc nhầm.

### 4.4. Dot plot khi chỉ muốn thấy khoảng cách nhỏ

Khi có 10–20 nhóm với tỷ lệ gần nhau, các chấm trên **trục % chung** có thể dễ so hơn cột dài từ 0. Với dot plot, có thể dùng phạm vi trục hẹp hơn để thấy chi tiết, **nhưng phải ghi rõ thang** và không thay chấm bằng cột “bị cắt gốc”.

~~~python
fig, ax = plt.subplots(figsize=(7, 3.2))

ordered = rate_table.reset_index(drop=True)
y_pos = np.arange(len(ordered))

ax.scatter(
    100 * ordered["conversion_rate"],
    y_pos,
    s=70,
)

ax.set_yticks(y_pos, ordered["channel"])
ax.set_xlabel("Tỷ lệ xác nhận theo phiên (%)")
ax.set_title("So sánh tỷ lệ bằng chấm, không dùng chiều dài cột")

# Trục hẹp ở dot plot là lựa chọn có chủ đích;
# luôn hiển thị tick rõ ràng, không làm như cột từ 0.
ax.set_xlim(10, 15.5)
ax.grid(axis="x", alpha=0.25)

plt.tight_layout()
plt.show()
~~~

**Chênh lệch 13,56% − 11,70% ≈ 1,86 điểm phần trăm** chỉ là **mô tả**. Biểu đồ không tự cho CI, kiểm định hay điều chỉnh khác biệt cơ cấu người dùng.

### 4.5. Khi nào nên dùng stacked bar hoặc 100% stacked bar?

- **Stacked bar theo số lượng:** so **tổng quy mô** và **thành phần** một cách tổng quát.
- **100% stacked bar:** so **tỷ trọng thành phần** giữa các nhóm, cố ý loại thông tin về tổng quy mô ra khỏi chiều cao.
- Nếu cần so sánh chính xác một thành phần **không nằm sát trục gốc**, stacked bar khó đọc vì từng đoạn có điểm bắt đầu khác nhau.
- Nếu nhiều thành phần nhỏ, thường nên chuyển thành **grouped bar, dot plot hoặc bảng**.

Ví dụ tỷ lệ **có/không xác nhận** là hai phần của một tập phiên đủ điều kiện. 100% stacked bar cho thấy cơ cấu; nhưng hai tỷ lệ xác nhận 11–14% khá gần nhau, dot plot có nhãn sẽ rõ hơn nếu câu hỏi chính là **chênh lệch 1,86 điểm phần trăm**.

## 5. Họ thứ hai: **phân phối** của một biến

### 5.1. Vì sao trung bình không đủ?

Giả sử đội vận hành muốn hiểu **giá trị một đơn thuê**. Một trung bình duy nhất có thể che:

- Khách thuê phần lớn đơn nhỏ nhưng có vài đơn rất lớn.
- Phân phối **lệch phải**.
- Hai nhóm có cùng trung bình nhưng độ trải khác.
- Nhiều giá trị 0 do hoàn/hủy hoặc thiếu log.
- Phần đuôi cao gây rủi ro vận hành hoặc là nhóm khách có giá trị cao.

**Phân phối trả lời:** “Đa số quan sát ở khoảng nào? Trung vị bao nhiêu? 90% quan sát thấp hơn mức nào? Có hai cụm không? Giá trị cực đại có thật không?”

### 5.2. Dữ liệu đơn thuê giả định cho riêng ví dụ phân phối

Danh sách sau gồm **16 đơn thuê giả định**, giá trị tính bằng **nghìn VND/đơn**:

\[
80,\ 90,\ 100,\ 100,\ 110,\ 120,\ 120,\ 130,\
140,\ 150,\ 150,\ 160,\ 180,\ 200,\ 220,\ 550.
\]

Đây là **bộ số riêng phục vụ minh họa phân phối**, không được cộng trực tiếp vào **1.154 phiên xác nhận** của bảng kênh/ngày vì không có khóa liên kết và không cùng đối tượng.

~~~python
order_values_thousand_vnd = pd.Series(
    [80, 90, 100, 100, 110, 120, 120, 130,
     140, 150, 150, 160, 180, 200, 220, 550],
    name="order_value_thousand_vnd",
    dtype="float64",
)

q1 = order_values_thousand_vnd.quantile(.25)
median = order_values_thousand_vnd.median()
q3 = order_values_thousand_vnd.quantile(.75)
iqr = q3 - q1
mean = order_values_thousand_vnd.mean()
upper_fence = q3 + 1.5*iqr

print("n:", order_values_thousand_vnd.count())
print("Mean:", mean)
print("Median:", median)
print("Q1, Q3, IQR:", q1, q3, iqr)
print("Tukey upper fence:", upper_fence)

assert len(order_values_thousand_vnd) == 16
assert np.isclose(mean, 162.5)
assert np.isclose(median, 135.0)
assert np.isclose(q1, 107.5)
assert np.isclose(q3, 165.0)
assert np.isclose(upper_fence, 251.25)
~~~

| Thống kê | Giá trị | Diễn giải |
|---|---:|---|
| Số đơn trong bộ minh họa | **16** | Cỡ mẫu phân phối |
| Trung bình | **162,5 nghìn VND** | Bị kéo lên bởi đơn lớn |
| Trung vị | **135 nghìn VND** | Một nửa đơn thấp hơn hoặc bằng mức này theo thứ tự |
| Q1 (25%) | **107,5 nghìn VND** | Phân vị tính theo quy ước nội suy pandas |
| Q3 (75%) | **165 nghìn VND** | Phân vị tính theo cùng quy ước |
| IQR | **57,5 nghìn VND** | Khoảng giữa Q3 và Q1 |
| Max | **550 nghìn VND** | Quan sát giá trị lớn |
| Ngưỡng Tukey Q3 + 1,5 IQR | **251,25 nghìn VND** | Cờ gợi ý kiểm tra ngoại lệ, không phải ngưỡng xóa dữ liệu |

**Một điểm trên ngưỡng Tukey không chắc là lỗi.** Đơn 550 nghìn VND có thể là giao dịch thuê cao cấp hợp lệ. Cần kiểm loại thiết bị, số ngày, chính sách giá và nguồn ghi nhận trước khi quyết định xử lý.

### 5.3. Histogram: câu hỏi “bao nhiêu đơn nằm trong từng khoảng?”

Histogram chia trục giá trị liên tục thành các **bin** và đếm số đơn trong mỗi bin. Phù hợp khi muốn nhìn:

- Mức phổ biến và mức trải.
- Độ lệch trái/phải.
- Một hay nhiều đỉnh.
- Điểm xa đám đông hoặc khoảng trống.

~~~python
fig, ax = plt.subplots(figsize=(8, 4))

ax.hist(
    order_values_thousand_vnd,
    bins=[0, 100, 200, 300, 400, 600],
    edgecolor="black",
)

ax.set_xlim(left=0)
ax.set_xlabel("Giá trị đơn (nghìn VND/đơn)")
ax.set_ylabel("Số đơn trong bin")
ax.set_title(
    "Phân phối 16 giá trị đơn giả định: có đuôi phải"
)

plt.tight_layout()
plt.show()
~~~

**Độ rộng bin ảnh hưởng hình dạng biểu đồ.** Trong ví dụ, bin cuối rộng **200 nghìn** trong khi nhiều bin khác rộng **100 nghìn**, nên so trực tiếp **chiều cao cột là số đếm** giữa bin khác độ rộng có thể gây hiểu nhầm về mật độ.

Muốn so **mật độ xác suất** giữa các khoảng **khác độ rộng**, có thể dùng `density=True` (diện tích dưới histogram được chuẩn hóa) hoặc chọn **bin đồng độ rộng**. Đừng coi bin rộng gấp đôi có “mật độ thấp” chỉ vì đếm người ít hơn.

### 5.4. Histogram bin đồng đều để so tần suất

~~~python
fig, ax = plt.subplots(figsize=(8, 4))

ax.hist(
    order_values_thousand_vnd,
    bins=np.arange(0, 601, 50),
    edgecolor="black",
)

ax.set_xlabel("Giá trị đơn (nghìn VND/đơn)")
ax.set_ylabel("Số đơn / bin 50 nghìn VND")
ax.set_title("Histogram với bin đồng độ rộng 50 nghìn VND")
ax.set_xlim(0, 600)

plt.tight_layout()
plt.show()
~~~

Nếu cỡ mẫu lớn hơn nhiều, quy tắc chọn bin như Freedman–Diaconis hoặc Scott có thể là điểm bắt đầu; **không có số bin duy nhất đúng cho mọi câu hỏi**. Với 16 quan sát, nên biểu diễn thêm điểm hoặc boxplot và **ghi cỡ mẫu** để người đọc không tưởng đây là hình dạng phân phối vững chắc của toàn bộ thị trường.

### 5.5. Boxplot: câu hỏi “trung vị, IQR và điểm xa nằm ở đâu?”

Boxplot thường mã hóa:

- Đường trong hộp: **trung vị**.
- Hai cạnh hộp: **Q1 và Q3**.
- Râu: theo quy ước thư viện, thường tới quan sát nằm trong phạm vi **1,5×IQR**, không phải luôn là giá trị min/max.
- Các chấm ngoài râu: **fliers/outliers theo quy tắc hình học**, không tự là dữ liệu sai.

~~~python
fig, ax = plt.subplots(figsize=(8, 2.8))

ax.boxplot(
    order_values_thousand_vnd,
    vert=False,
    showmeans=True,
)

ax.set_yticks([1], ["Giá trị đơn"])
ax.set_xlabel("Nghìn VND/đơn")
ax.set_title(
    "Boxplot: trung vị khác trung bình do đuôi phải"
)
ax.grid(axis="x", alpha=0.25)

plt.tight_layout()
plt.show()
~~~

**Boxplot che hình dạng cụ thể bên trong hộp.** Hai phân phối một đỉnh và hai đỉnh có thể có boxplot tương tự. Nếu cần nhận diện **hai cụm** hoặc hình dạng hỗn hợp, bổ sung histogram/violin/strip plot phù hợp.

### 5.6. ECDF: câu hỏi “bao nhiêu phần trăm đơn không quá một mức?”

**Empirical cumulative distribution function (ECDF)** biểu diễn tỷ lệ quan sát \(\le x\). Phù hợp khi người quản lý muốn biết:

- Bao nhiêu phần trăm đơn \(\le 200\) nghìn?
- 90% đơn nằm dưới mức nào?
- Phân phối giữa các kênh dịch về trái/phải hay có giao nhau?

~~~python
values_sorted = np.sort(
    order_values_thousand_vnd.to_numpy()
)
cdf = (
    np.arange(1, len(values_sorted)+1)
    / len(values_sorted)
)

fig, ax = plt.subplots(figsize=(8, 4))

ax.step(values_sorted, cdf, where="post")
ax.set_xlabel("Giá trị đơn (nghìn VND/đơn)")
ax.set_ylabel("Tỷ lệ tích lũy của 16 đơn")
ax.set_ylim(0, 1.02)
ax.set_xlim(left=0)
ax.set_title("ECDF: tỷ lệ đơn có giá trị ≤ ngưỡng")

plt.tight_layout()
plt.show()

share_at_most_200 = (
    order_values_thousand_vnd.le(200).mean()
)
print("Tỷ lệ đơn <=200 nghìn:", share_at_most_200)
assert np.isclose(share_at_most_200, 14/16)
~~~

Có **14/16 = 87,5%** đơn trong bộ minh họa có giá trị **không quá 200 nghìn VND**. Điều đó là **thống kê mẫu 16 đơn giả định**, không phải tỷ lệ khách hàng toàn nền tảng.

### 5.7. Khi nào dùng violin plot?

Violin plot ước lượng **mật độ làm mượt** để thể hiện hình dạng phân phối giữa nhiều nhóm, thường kết hợp median/quartile hoặc điểm quan sát. Nó có thể hữu ích cho dữ liệu nhiều quan sát nhưng **không nên dùng mặc định cho mỗi nhóm chỉ có 5–10 điểm**: đường cong làm mượt có thể gợi một hình dạng mượt mà hơn mức dữ liệu hỗ trợ.

Nếu cần so phân phối giá trị đơn theo kênh, phải có **cột kênh thực sự gắn từng đơn**. Không suy ra kênh của 16 số giá trị từ bảng tổng kênh/ngày rồi vẽ violin như thể đã có dữ liệu liên kết.

## 6. Họ thứ ba: **quan hệ** giữa hai biến

### 6.1. Scatter plot dùng cho loại câu hỏi nào?

Nếu mỗi dòng là một quan sát có cả `X` và `Y`, scatter plot giúp hỏi:

- Khi X lớn hơn, Y có xu hướng tăng/giảm?
- Mối quan hệ có tuyến tính hay có **ngưỡng/bão hòa**?
- Có **nhóm con** hoặc outlier?
- Phân tán của Y có tăng theo X (heteroscedasticity)?
- Quan hệ chung có đổi khi **tách theo kênh/khu vực/thời gian**?

Điều kiện quan trọng: mỗi chấm phải đại diện cho **cùng một đơn vị đo X/Y**, ví dụ **mỗi tuần** hoặc **mỗi hub**, không gán tổng ngân sách tháng vào từng đơn rồi coi mỗi đơn là quan sát độc lập.

### 6.2. Ví dụ riêng: ngân sách marketing và số đơn theo tám tuần

Đây là **tám tuần mô phỏng khác**, chỉ để minh họa quan hệ; không cộng số đơn này với bảng 28 ngày ở mục 3.

| Tuần | Ngân sách đã lên kế hoạch (triệu VND) | Đơn được xác nhận (đơn/tuần) |
|---|---:|---:|
| 1 | 8 | 95 |
| 2 | 10 | 103 |
| 3 | 9 | 102 |
| 4 | 12 | 116 |
| 5 | 14 | 126 |
| 6 | 13 | 118 |
| 7 | 16 | 134 |
| 8 | 15 | 129 |

**Grain:** một tuần = một chấm, dữ liệu giả định; không có thông tin ngẫu nhiên hóa ngân sách hoặc chi phí trên mỗi đơn.

~~~python
weekly_marketing = pd.DataFrame({
    "week_start": pd.date_range(
        "2026-09-07",
        periods=8,
        freq="W-MON",
        tz="Asia/Ho_Chi_Minh",
    ),
    "planned_ad_budget_million_vnd": [
        8, 10, 9, 12, 14, 13, 16, 15
    ],
    "confirmed_bookings": [
        95, 103, 102, 116, 126, 118, 134, 129
    ],
})

assert len(weekly_marketing) == 8
assert weekly_marketing["week_start"].is_unique

fig, ax = plt.subplots(figsize=(7.5, 4.5))

ax.scatter(
    weekly_marketing["planned_ad_budget_million_vnd"],
    weekly_marketing["confirmed_bookings"],
    s=70,
)

ax.set_xlabel("Ngân sách marketing dự kiến (triệu VND/tuần)")
ax.set_ylabel("Đơn được xác nhận (đơn/tuần)")
ax.set_title(
    "Mối liên hệ ngân sách và đơn trong 8 tuần giả định"
)
ax.grid(alpha=0.25)

plt.tight_layout()
plt.show()
~~~

Biểu đồ có vẻ thể hiện **đồng biến**. Nhưng có thể đồng thời:

- Nhu cầu toàn thị trường tăng qua thời gian.
- Ngân sách được tăng **vì doanh nghiệp dự báo nhu cầu tăng**.
- Có khuyến mãi hoặc thay đổi nguồn cung.
- Các tuần có số ngày hoạt động khác hoặc sai lệch log.
- Quan hệ không giữ được khi ngân sách tăng gấp đôi.

**Tương quan không tự chứng minh** tăng ngân sách **gây ra** tăng đơn. Muốn đánh giá tác động nhân quả cần thiết kế thử nghiệm, điều kiện nhận dạng hoặc phương pháp phù hợp.

### 6.3. Tương quan Pearson chỉ đo một khía cạnh của quan hệ

~~~python
pearson_r = weekly_marketing[
    "planned_ad_budget_million_vnd"
].corr(
    weekly_marketing["confirmed_bookings"],
    method="pearson",
)

spearman_r = weekly_marketing[
    "planned_ad_budget_million_vnd"
].corr(
    weekly_marketing["confirmed_bookings"],
    method="spearman",
)

print("Pearson r:", pearson_r)
print("Spearman rho:", spearman_r)
~~~

- **Pearson** tóm tắt mức độ **liên hệ tuyến tính** giữa hai biến định lượng.
- **Spearman** dựa trên thứ hạng, hữu ích khi quan hệ đơn điệu và ít muốn bị chi phối bởi thang đo, nhưng không miễn nhiễm mọi vấn đề.
- Hệ số **gần 0 không loại trừ quan hệ phi tuyến** như dạng chữ U.
- Hệ số **gần 1 không chứng minh nhân quả** hay khả năng dự báo ổn định khi cơ chế thay đổi.
- Chỉ có **8 tuần**: mức bất định lớn, không đủ để kết luận cơ chế marketing.

Không hiển thị `r` mà bỏ biểu đồ scatter: một outlier có thể chi phối correlation và che phần lớn điểm còn lại.

### 6.4. Khi nào cần màu, hình dạng hoặc facet?

Với nhiều kênh hoặc thị trường, có thể:

- Dùng **màu** cho biến phân loại có vài mức (ví dụ app/web).
- Dùng **hình dạng điểm** nếu cần phân biệt khi in đen trắng.
- Dùng **small multiples/facet** mỗi kênh một biểu đồ nhưng **giữ cùng trục** để so.
- Dùng **kích thước điểm** cho biến thứ ba nếu thực sự có ý nghĩa và có legend rõ; kích thước cần mã hóa bằng **diện tích**, không phải tăng bán kính tuyến tính một cách tùy ý.
- Chọn **hexbin/2D histogram** cho hàng chục nghìn điểm chồng nhau.

Không dùng bảy màu tương tự nhau cho bảy nhóm nhỏ khó đọc. Nếu đồ thị cần tám biến giải thích cùng lúc, có thể nên tách thành một loạt hình hoặc bảng phân tích thay vì gói mọi thứ vào một scatter.

### 6.5. Overplotting và quy mô lớn

Khi có 50.000 điểm, nhiều điểm có thể nằm đúng cùng tọa độ, tạo một mảng đậm gây hiểu lầm. Các phương án:

- Giảm kích thước marker và dùng `alpha` để thấy chồng điểm.
- Dùng **hexbin** hoặc 2D histogram để biểu diễn mật độ.
- Lấy mẫu ngẫu nhiên **có quy tắc được công bố** nếu dữ liệu quá lớn, giữ đủ các nhóm hiếm quan trọng.
- Bổ sung xu hướng điều kiện hoặc bin summary nhưng không che các ngoại lệ đáng chú ý.

~~~python
# Minh họa cú pháp cho dữ liệu rất nhiều cặp quan sát:
# Chỉ chạy khi x và y chứa nhiều điểm thật.
#
# fig, ax = plt.subplots()
# ax.hexbin(x, y, gridsize=30, mincnt=1)
# ax.set_xlabel("X (đơn vị)")
# ax.set_ylabel("Y (đơn vị)")
# plt.show()
~~~

**Chọn scatter hay hexbin theo số điểm và mức chồng lấn**, không theo sở thích thẩm mỹ. Heatmap tương quan nhiều biến cũng không thay scatter khi câu hỏi là “các điểm thật phân bố ra sao”.

## 7. Họ thứ tư: **thay đổi theo thời gian**

### 7.1. Line chart: vì sao giữ thứ tự thời gian?

Một đường nối các giá trị theo thứ tự ngày phản ánh diễn biến: tăng/giảm, chu kỳ cuối tuần, điểm rơi, sự kiện bất thường.

Nếu lấy ngày làm category rồi **sắp xếp theo số lượng giảm dần**, người xem chỉ thấy bảng xếp hạng ngày, không còn thấy **xu hướng theo thời gian**. Khi mục tiêu là “trong 28 ngày vừa qua chỉ số biến đổi thế nào?”, phải sắp xếp theo **timestamp**.

### 7.2. Gom hai kênh thành số lượt xác nhận mỗi ngày

~~~python
daily = (
    df.groupby("date_local", as_index=False)
      .agg(
          eligible_sessions=("eligible_sessions", "sum"),
          confirmed_sessions=("confirmed_sessions", "sum"),
      )
      .sort_values("date_local")
)

daily["conversion_rate"] = (
    daily["confirmed_sessions"]
    / daily["eligible_sessions"]
)

# Chỉ sử dụng 7 ngày HIỆN TẠI và 6 ngày trước:
# trailing average không nhìn tương lai.
daily["trailing_7d_avg_confirmed"] = (
    daily["confirmed_sessions"]
    .rolling(window=7, min_periods=7)
    .mean()
)

assert len(daily) == 28
assert daily["date_local"].is_monotonic_increasing
assert daily["confirmed_sessions"].sum() == 1154
assert pd.isna(
    daily["trailing_7d_avg_confirmed"].iloc[0]
)
~~~

Tại sáu ngày đầu, rolling average bảy ngày là `NaN`: **chưa đủ bảy quan sát**. Không tự điền `0` vì đó không phải bằng chứng số xác nhận trung bình bằng 0.

### 7.3. Vẽ trend và đường trung bình trượt bảy ngày

~~~python
fig, ax = plt.subplots(figsize=(10, 4.5))

ax.plot(
    daily["date_local"],
    daily["confirmed_sessions"],
    marker="o",
    markersize=3,
    label="Số phiên xác nhận/ngày",
)

ax.plot(
    daily["date_local"],
    daily["trailing_7d_avg_confirmed"],
    linewidth=2.5,
    label="Trung bình trượt 7 ngày (trailing)",
)

ax.set_ylabel("Phiên có xác nhận (phiên/ngày)")
ax.set_xlabel("Ngày, giờ Việt Nam")
ax.set_title(
    "Số phiên xác nhận thay đổi trong 28 ngày mô phỏng"
)
ax.legend()
ax.grid(alpha=0.25)

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
~~~

**Đường làm mượt không phải dữ liệu thô.** Đường trung bình trượt có thể che biến động mạnh trong từng ngày, gây lệch pha với sự kiện và tạo **tự tương quan** giữa các điểm trượt. Luôn ghi **window** và dùng nó để mô tả xu hướng, không tự coi như thêm 22 quan sát độc lập.

### 7.4. Nhìn theo tuần để tách quy mô khỏi tỷ lệ

~~~python
weekly = (
    df.groupby("week_index", as_index=False)
      .agg(
          eligible_sessions=("eligible_sessions", "sum"),
          confirmed_sessions=("confirmed_sessions", "sum"),
      )
)
weekly["conversion_rate"] = (
    weekly["confirmed_sessions"]
    / weekly["eligible_sessions"]
)

assert weekly["eligible_sessions"].tolist() == [
    2090, 2202, 2314, 2426
]
assert weekly["confirmed_sessions"].tolist() == [
    257, 278, 299, 320
]

print(weekly.to_string(index=False))
~~~

| Tuần thứ Hai–Chủ nhật | Phiên đủ điều kiện | Phiên xác nhận | Tỷ lệ theo phiên |
|---|---:|---:|---:|
| 1 | **2.090** | **257** | **12,30%** |
| 2 | **2.202** | **278** | **12,62%** |
| 3 | **2.314** | **299** | **12,92%** |
| 4 | **2.426** | **320** | **13,19%** |

**Số phiên xác nhận tăng từ 257 lên 320**, nhưng **tổng phiên đủ điều kiện cũng tăng**. Vì vậy cần xem cả:

- **Count trend:** năng lực xử lý hoặc quy mô hoạt động.
- **Rate trend:** hiệu suất chuyển đổi trên mẫu số.
- **Mix trend:** tỷ lệ app/web và weekday/weekend có đổi không.

Hai đường cùng tăng **không tự có quan hệ nhân quả**, và với bốn tuần mô phỏng không đủ cơ sở dự báo tháng sau chắc chắn tăng tiếp.

### 7.5. Một đường cho mỗi kênh hay một đường tổng?

Nếu muốn trả lời “kênh nào góp phần vào mức tăng?”, vẽ hai đường cho app và web với trục Y **cùng đơn vị phiên/ngày**:

~~~python
pivot_daily = (
    df.pivot(
        index="date_local",
        columns="channel",
        values="confirmed_sessions",
    )
    .sort_index()
)

fig, ax = plt.subplots(figsize=(10, 4.5))

for channel in pivot_daily.columns:
    ax.plot(
        pivot_daily.index,
        pivot_daily[channel],
        label=channel,
        linewidth=2,
    )

ax.set_title("Diễn biến phiên xác nhận theo kênh")
ax.set_ylabel("Phiên có xác nhận (phiên/ngày)")
ax.set_xlabel("Ngày địa phương")
ax.legend(title="Kênh")
ax.grid(alpha=0.25)

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
~~~

Nếu có **25 kênh**, đặt 25 đường chồng nhau thành “spaghetti chart” thường khó đọc. Dùng **small multiples**, lọc theo tiêu chí đã chốt, hoặc heatmap kênh × tuần với bảng chú giải rõ ràng.

### 7.6. Step chart, area chart và khi không nên dùng

- **Step chart:** một đại lượng **giữ nguyên giữa các mốc đổi**, ví dụ giá niêm yết có hiệu lực từ ngày X tới trước ngày Y. Không nên dùng step chart cho các điểm chỉ là tổng số đơn theo ngày nếu không muốn gợi sai tính liên tục.
- **Area chart:** nhấn **khối lượng tích lũy hoặc thành phần trên nền 0**; phù hợp với ít series không âm. Stacked area khiến khó so chính xác series ở giữa.
- **100% stacked area:** nhấn **tỷ trọng thành phần theo thời gian**, nhưng che tổng quy mô; khi traffic tăng mạnh, cùng tỷ trọng không có nghĩa cùng số lượng.
- **Calendar heatmap:** hữu ích cho hoạt động ngày/giờ lặp lại hoặc outlier; cần không gian cho cả ngày thiếu và ngày 0.

Đối với một chỉ số đơn giản qua 28 ngày, **line chart thường là lựa chọn đầu tiên**, không cần hiệu ứng 3D hay hình nền trang trí.

## 8. Khi câu hỏi có nhiều lớp: hai biểu đồ tốt hơn một biểu đồ rối

### 8.1. “Kênh nào đóng góp tăng trưởng?”

Câu hỏi này có ít nhất ba phần:

1. **Tổng lượng theo kênh**: bar chart cho tổng số phiên có xác nhận trong 28 ngày.
2. **Xu hướng theo kênh**: line chart cho xác nhận theo từng ngày hoặc tuần.
3. **Tỷ lệ theo kênh**: dot plot cho `confirmed/eligible`.

Cùng một dữ liệu, ba hình trả lời **ba estimand mô tả khác nhau**. Cố đưa lên một hình với hai trục tung (phiên và %) dễ dẫn tới ngộ nhận rằng hai đại lượng có cùng thang hoặc chuyển động song song.

### 8.2. “Giá trị đơn có tăng theo thời gian và phân phối có đổi không?”

Một đường **giá trị đơn trung bình mỗi tuần** có thể tăng do một vài giao dịch cực lớn, ngay khi giá trị điển hình không đổi. Cần:

- Line chart **median** và có thể thêm mean theo tuần.
- Boxplot hoặc ECDF **cho từng kỳ** để xem toàn bộ phân phối.
- Báo **số đơn mỗi tuần**; phân vị trên nhóm có 5 đơn rất bất ổn.
- Nếu chính sách giá đổi, phân biệt thành phần sản phẩm, số ngày thuê và nhóm khách.

Không chọn một đồ thị đường mean rồi kết luận “mọi đơn đều có giá trị cao hơn”.

### 8.3. “Marketing có đi cùng tăng trưởng không?”

- Scatter mô tả **quan hệ giữa ngân sách và số đơn qua nhiều tuần**.
- Line chart đặt các series theo **thời gian** giúp thấy xu hướng hoặc chiến dịch cùng lúc.
- Bar chart theo chiến dịch nếu muốn so **tổng kỳ**.
- Nhưng không biểu đồ nào **tự loại confounding**; cần kiểm thử nghiệm hoặc thiết kế nhân quả để nói tăng ngân sách gây tăng đơn.

**Chọn biểu đồ giúp thấy câu hỏi**, không thay thế kiểm định hoặc thiết kế nghiên cứu.

## 9. Mẫu số, trọng số và nguy cơ Simpson's paradox

### 9.1. Tỷ lệ tổng không bằng trung bình tỷ lệ con một cách mặc định

Nếu một ngày có 100 phiên và ngày khác có 1.000 phiên:

\[
r_{\mathrm{toàn\ kỳ}}
=\frac{\sum_d\mathrm{confirmed}_d}
{\sum_d\mathrm{eligible}_d}
\]

chứ **không mặc định** là:

\[
\frac1D\sum_d
\frac{\mathrm{confirmed}_d}{\mathrm{eligible}_d}.
\]

Hai cách tính trả lời hai câu hỏi:

- **Tỷ lệ toàn kỳ theo phiên:** mỗi phiên có cùng trọng số.
- **Trung bình tỷ lệ theo ngày:** mỗi ngày có cùng trọng số.

Ví dụ ngày A có **5/10 = 50%**, ngày B **100/1000 = 10%**:

- Tổng theo phiên: \((5+100)/(10+1000)=105/1010≈10,40\%\).
- Trung bình hai tỷ lệ ngày: \((50\%+10\%)/2=30\%\).

**30% không phải tỷ lệ trên toàn bộ 1.010 phiên.** Trước khi vẽ, cần đặt câu hỏi về **đơn vị mục tiêu và mẫu số**, không chỉ chọn `groupby().mean()` cho thuận tay.

### 9.2. Simpson's paradox: cả hai nhóm cải thiện nhưng tỷ lệ gộp giảm

Một bảng hoàn toàn **giả định khác**:

| Kỳ | Phân khúc | Xác nhận/đủ điều kiện | Tỷ lệ |
|---|---|---:|---:|
| Trước | Nhu cầu cao | 90/100 | **90%** |
| Trước | Nhu cầu thấp | 1/10 | **10%** |
| Sau | Nhu cầu cao | 19/20 | **95%** |
| Sau | Nhu cầu thấp | 3/20 | **15%** |

Trong **mỗi phân khúc**, tỷ lệ tăng **5 điểm phần trăm**. Nhưng tỷ lệ gộp:

- Trước: \((90+1)/(100+10)=91/110≈82,73\%\).
- Sau: \((19+3)/(20+20)=22/40=55\%\).

Tỷ lệ chung **giảm** vì cơ cấu quan sát chuyển mạnh sang nhóm nhu cầu thấp.

Bài học thiết kế biểu đồ:

- Line chart chỉ vẽ tỷ lệ gộp có thể cho câu chuyện rất khác line chart **theo phân khúc**.
- Bar chart so các kỳ nên có **n** và tỷ trọng nhóm.
- Nếu mục tiêu là so sự thay đổi **sau khi chuẩn hóa cơ cấu**, phải chốt quần thể/trọng số chuẩn hóa; không tự gọi đó là tác động nhân quả.
- **Phân rã thành phần** và cách đo phải được giải thích bên cạnh hình.

### 9.3. Đừng chuẩn hóa tới mức đánh mất điều cần quyết định

Nếu câu hỏi là **năng lực phục vụ** (bao nhiêu đơn/ngày), dùng số tuyệt đối. Nếu câu hỏi là **hiệu quả phễu** (trên mỗi phiên đủ điều kiện), dùng tỷ lệ. Nếu câu hỏi là **rủi ro trên mỗi giao dịch**, cần mẫu số giao dịch. Không thay mẫu số vì một biểu đồ có tỷ lệ đẹp hơn.

## 10. Trục, mốc 0 và thang đo: những lựa chọn có thể đổi câu chuyện

### 10.1. Bar chart: chiều dài phải đo từ 0

Một bar có giá trị 12% và bar khác 14%, nếu trục bắt đầu ở 11%, chiều dài nhìn thấy có tỷ lệ **1:3** thay vì phản ánh 12:14. Người xem dễ hiểu sai mức khác biệt.

**Quy tắc:** với cột/thanh dùng chiều dài để biểu diễn một giá trị không âm, nên **bắt đầu từ 0**. Khi cần nhấn thay đổi nhỏ, dùng dot plot/slope chart với tick rõ hoặc biểu diễn trực tiếp **chênh lệch B−A** và CI quanh 0.

### 10.2. Line chart: có được cắt trục không?

Đường thể hiện **vị trí điểm theo trục Y**, không phải chiều dài từ 0, nên có trường hợp trục không cần bắt đầu từ 0 để nhìn biến động nhỏ. Nhưng phải:

- Giữ nhãn tick, phạm vi và đơn vị rõ.
- Không lược thông tin về mức nền khi nó quan trọng.
- Không khiến người xem suy chênh lệch nhỏ là sụp đổ nghiêm trọng.
- So các nhóm/small multiples trên **cùng phạm vi** nếu mục tiêu là so tương đối.

**Cột và đường có quy tắc thang khác vì mã thị giác khác.**

### 10.3. Log scale: khi nào nên dùng?

Thang log có thể hữu ích khi:

- Giá trị dương trải qua **nhiều bậc độ lớn**.
- Người xem quan tâm **tỷ lệ nhân** (gấp đôi, gấp ba) hơn chênh số tuyệt đối.
- Một vài giá trị lớn làm phần đông bị nén không thấy.

Nhưng:

- \(\log 0\) không xác định. Không loại 0 im lặng để vẽ log.
- Giá trị âm cần xử lý/thang khác với lý do rõ.
- Tick log không cách nhau tuyến tính theo số tiền/số lượng.
- So tỷ lệ tăng giữa hai nhóm cần ghi rõ đây là thang log, tránh người xem coi khoảng cách bằng nhau là chênh số tuyệt đối bằng nhau.

Không dùng log scale chỉ để “làm đẹp” một phân phối có tail rồi che giá trị 0/âm.

### 10.4. Trục đôi (*dual axis*)

Đặt **ngân sách marketing (triệu VND)** và **số đơn (đơn)** trên hai trục Y của cùng hình có thể tạo cảm giác hai đường trùng hoặc tương quan mạnh chỉ bằng cách đổi độ cao/phạm vi trục.

Ưu tiên:

- Hai biểu đồ xếp trên/dưới dùng **chung trục thời gian**, có nhãn riêng.
- Chuẩn hóa cùng gốc nếu câu hỏi thật sự là **so mức tăng tương đối**, nhưng phải nói rõ đã chuẩn hóa và tránh suy tác động.
- Scatter theo tuần nếu quan tâm quan hệ X–Y.

Dual axis chỉ nên dùng khi có lý do cụ thể, ký hiệu rõ và người xem đủ hiểu giới hạn.

## 11. Màu sắc, hình dạng và nhãn

### 11.1. Màu là công cụ mã hóa, không chỉ trang trí

Các kiểu biến yêu cầu quy tắc màu khác nhau:

| Dữ liệu | Kiểu màu hợp lý | Ví dụ |
|---|---|---|
| **Danh mục không thứ tự** | Bảng màu phân biệt ít nhóm | App vs web |
| **Giá trị thấp→cao** | Thang màu **tuần tự (sequential)** | Số yêu cầu theo hub |
| **Chênh lệch âm/dương quanh 0** | Thang màu **hai phía (diverging)** | B−A, biến động so baseline |
| **Nhóm cần nhấn** | Màu trung tính cho phần còn lại và một màu nhấn | Nhóm rủi ro đã định nghĩa |
| **Missing/không áp dụng** | Mã riêng, không gộp với 0 | Ngày mất log |

**Không mã hóa đồng thời một nhóm bằng ba sắc độ gần nhau** nếu không có ý nghĩa ordinal. Ưu tiên bảng màu có thể phân biệt khi bị mù màu phổ biến và kiểm tra tương phản khi in hoặc chiếu màn hình.

### 11.2. Không chỉ dựa vào màu

Nếu biểu đồ có hai đường app/web:

- Dùng **legend** gắn nhãn rõ.
- Có thể kết hợp nét liền/nét đứt hoặc marker khác.
- Đặt nhãn trực tiếp gần cuối đường khi đủ chỗ.
- Tránh màu đỏ/xanh để gợi “xấu/tốt” cho các **nhóm danh mục** không mang ý nghĩa đó.

Một biểu đồ tốt vẫn đọc được khi xuất sang ảnh xám hoặc dùng màn hình nhỏ.

### 11.3. Tiêu đề nên nói rõ câu hỏi hoặc phát hiện có căn cứ

So:

- Mơ hồ: **“Biểu đồ conversion”**.
- Cụ thể: **“Tỷ lệ xác nhận theo phiên cao hơn ở app so với web trong 28 ngày giả định”**.

Nếu phát hiện chưa được xác minh thống kê hoặc chưa kiểm nguyên nhân, tránh tiêu đề mang hàm ý nhân quả như **“App giúp tăng conversion 16%”**. Tiêu đề nên phân biệt **đã quan sát** với **đã kiểm chứng**.

### 11.4. Nhãn phải có đủ bốn thành phần

Ít nhất:

1. **Tên metric**: phiên xác nhận, số đơn, giá trị đơn, số khách.
2. **Đơn vị**: %, điểm %, nghìn VND, triệu VND/tuần, phiên/ngày.
3. **Thời gian**: 02–29/11/2026, giờ Việt Nam hoặc UTC.
4. **Phạm vi/mẫu số**: app/web, eligible sessions, user unique, n.

Có thể thêm **nguồn dữ liệu và thời điểm trích xuất** đối với dữ liệu thực tế. Với ví dụ này, ghi “dữ liệu mô phỏng” để không tạo ấn tượng kết quả vận hành có thật.

## 12. Dữ liệu thời gian: thiếu ngày, trùng ngày và đổi múi giờ

### 12.1. Ngày không có bản ghi không mặc định là 0

Giả sử bảng giao dịch không có hàng cho ngày 15/11. Có hai khả năng:

- **Thực sự không có giao dịch**: nếu logging đầy đủ, có thể là **0**.
- **Không có dữ liệu vì đường truyền/ingestion lỗi**: giá trị **missing**, không được tự điền 0.

Trước khi vẽ line chart cần đối soát độ phủ với lịch hệ thống. Một đường rơi về 0 do `fillna(0)` trên ngày mất log có thể gây cảnh báo vận hành giả.

### 12.2. Kiểm chuỗi ngày và khóa duy nhất

~~~python
# Bộ ví dụ có đủ 28 ngày và đúng 2 kênh/ngày.
coverage = (
    df.groupby("date_local")["channel"].nunique()
)

assert coverage.index.nunique() == 28
assert (coverage == 2).all()

assert not df.duplicated(
    ["date_local", "channel"]
).any()

expected_dates = pd.date_range(
    df["date_local"].min(),
    df["date_local"].max(),
    freq="D",
    tz="Asia/Ho_Chi_Minh",
)

assert len(expected_dates) == 28
assert set(expected_dates) == set(coverage.index)
~~~

Các assertion chỉ chứng minh **tính đầy đủ theo bộ sinh dữ liệu giả định**, không xác minh nguồn dữ liệu thật không thất thoát. Với nguồn thực, phải có data contract, kiểm sự kiện nguồn và lịch cập nhật.

### 12.3. Timezone và ranh giới ngày

Một giao dịch lúc `2026-11-02 00:30` tại Việt Nam tương ứng tối hôm trước theo UTC. Nếu nhóm so traffic theo **ngày Việt Nam** nhưng số đơn theo **ngày UTC**, biểu đồ có thể tạo đỉnh/lõm giả quanh nửa đêm.

Hãy:

- Chọn timezone có ý nghĩa với **câu hỏi kinh doanh**, không chỉ timezone mặc định của database.
- Chuyển timestamp sang timezone đó **trước khi lấy ngày**.
- Lưu timezone và granularity trong chart specification.
- Với hệ thống nhiều thị trường, ghi rõ mỗi ngày theo **local market time** hay một mốc UTC chung.

Đối với các chuỗi thời gian có DST tại các khu vực khác, số giờ trong ngày có thể không luôn bằng 24; bài giả định Việt Nam nên không có vấn đề DST nội địa.

## 13. Quan hệ thống kê và bất định: khi nào thêm error bar/CI?

### 13.1. Biểu đồ mô tả khác biểu đồ suy luận

Tổng 708 phiên xác nhận của app là **đếm từ bộ dữ liệu**, không cần CI để nói “trong dữ liệu này có 708”. Nhưng nếu muốn suy rộng ra **quần thể hoặc một tương lai ngẫu nhiên**, cần mô hình bất định.

Với A/B test ngẫu nhiên, nếu vẽ hiệu \(\widehat\delta\), nên cân nhắc:

- **Chấm** tại ước lượng hiệu.
- **Thanh khoảng** ở CI theo phương pháp phù hợp.
- **Đường tham chiếu 0** cho khác biệt.
- **Biên quyết định** nếu có MDE, non-inferiority hoặc guardrail.
- Ghi phương pháp CI, số đơn vị randomization, horizon.

**Không tự vẽ CI 95% iid** cho các phiên trong bảng này rồi suy nhân quả của kênh. Một người có thể lặp session và kênh không được phân ngẫu nhiên.

### 13.2. Đừng kiểm ý nghĩa bằng việc nhìn hai CI có chồng nhau

Hai nhóm có CI riêng **chồng lên nhau** không tự có nghĩa hiệu giữa hai nhóm không có ý nghĩa, và ngược lại. Muốn đánh giá **chênh lệch B−A**, cần ước lượng **CI trực tiếp cho hiệu**, xử lý cấu trúc phụ thuộc và phương pháp kiểm định phù hợp.

### 13.3. Cần thể hiện cỡ mẫu

Một điểm 15% trên **20 người** khác hẳn 15% trên **20.000 người** về độ chính xác. Khi vẽ tỷ lệ theo nhóm:

- Hiển thị **n đủ điều kiện**.
- Tránh chỉ hiển thị tỷ lệ mà không có mẫu số.
- Cân nhắc ẩn/gộp nhóm quá nhỏ theo chính sách bảo mật hoặc độ tin cậy.
- Không kết luận “0 sự cố = an toàn” trong nhóm có vài quan sát.

Mức chi tiết biểu đồ phải phù hợp quyền riêng tư và quy định tiết lộ số liệu của tổ chức.

## 14. Những biểu đồ phổ biến nhưng không nên dùng máy móc

| Lựa chọn dễ gây nhầm | Vì sao? | Thay thế |
|---|---|---|
| **Pie chart có 15 lát** | Khó so góc/diện tích, nhãn chen nhau | Sorted bar hoặc bảng |
| **3D bar/pie** | Phối cảnh làm sai nhận thức về độ lớn | Bar/line 2D |
| **Bar có trục bắt đầu ở 11%** | Phóng đại chênh lệch chiều dài | Bar từ 0 hoặc dot plot rõ trục |
| **Stacked bar quá nhiều phần** | Các đoạn giữa khó so chính xác | Small multiples/grouped bars |
| **Dual-axis line không giải thích** | Có thể làm hai đường trùng giả | Hai hình chung thời gian hoặc scatter |
| **Line nối category không thứ tự** | Gợi xu hướng giữa các nhóm không liên tục | Bar/dot plot |
| **Bar sắp theo giá trị cho chuỗi ngày** | Phá thứ tự thời gian | Line/bar theo date tăng dần |
| **Histogram bin tùy ý để tạo một đỉnh** | Bin ảnh hưởng hình dạng | Kiểm nhiều bin hợp lý, ECDF |
| **Boxplot không kèm n** | Che mẫu rất nhỏ và đa đỉnh | Boxplot + n/strip/hist |
| **Bubble scale theo bán kính không rõ** | Diện tích gây nhận thức sai | Mã hóa diện tích đúng và legend |
| **Scatter 50.000 điểm đè kín** | Không nhìn được mật độ | Hexbin/alpha/sampling minh bạch |
| **Heatmap dùng màu cầu vồng vô nghĩa** | Bước màu không đều, khó đọc | Sequential/diverging phù hợp |
| **Line nối qua ngày mất log như dữ liệu thật** | Che missing/đứt chuỗi | Để gap hoặc chú thích missing |
| **Biểu đồ conversion nhưng thiếu denominator** | Có thể gộp khác exposure | Nêu tử số, mẫu số và grain |
| **“Tương quan = tác động” trong tiêu đề** | Suy nhân quả không có thiết kế | Diễn giải “cùng biến động/liên quan” |
| **Chỉ báo metric tốt, bỏ guardrail xấu** | Kết luận thiên lệch | Scorecard đủ primary/guardrail/cost |
| **So % khi kích cỡ nhóm quá khác** | Che quy mô và bất định | Thêm n, count và CI phù hợp |
| **Đổi thang/đổi nhóm sau khi thấy kết quả** | Chọn hình chỉ để ủng hộ câu chuyện | Ghi quy tắc và báo phân tích độ nhạy |

Không có “biểu đồ xấu trong mọi hoàn cảnh”: một pie chart với **hai tỷ phần rõ ràng** có thể hữu ích, và một biểu đồ dual-axis có thể hợp lý với quy ước chuyên ngành. Nhưng khi mục tiêu là **so sánh chính xác, dễ kiểm toán và không gây hiểu lầm**, các lựa chọn đơn giản thường đáng ưu tiên.

## 15. Từ exploratory visualization tới báo cáo ra quyết định

### 15.1. Exploratory chart khác explanatory chart

**Exploratory visualization** nhằm **tìm vấn đề và giả thuyết**:

- Thử nhiều loại bin, phân nhóm, scatter và phân vị.
- Tìm ngày dị thường, dữ liệu lỗi hoặc phân khúc bất thường.
- Đặt câu hỏi tiếp theo về cơ chế.

**Explanatory visualization** nhằm **truyền đạt một kết quả đã kiểm tra**:

- Mỗi hình tập trung vào một thông điệp.
- Có chú thích, định nghĩa metric, kỳ thời gian, phạm vi và mức bất định phù hợp.
- Không che kết quả bất lợi hoặc giới hạn.
- Diễn giải đúng điều được quan sát, tránh suy causal khi chưa thiết kế causal.

Một hình exploratory có thể là nguồn phát hiện cần phân tích tiếp, nhưng **không tự là bằng chứng xác nhận** nếu bạn đã thử hàng trăm hình rồi chỉ chọn hình “đẹp nhất”.

### 15.2. Cấu trúc ba hình cho câu hỏi tăng trưởng đặt thuê

Nếu stakeholder hỏi “Hoạt động đặt thuê có tăng không?”, một cách trình bày súc tích:

**Hình 1 — Quy mô:** line chart phiên có xác nhận/ngày, có đường 7-day trailing average. Cho biết **khi nào** và **mức bao nhiêu**.

**Hình 2 — Hiệu suất:** dot plot tỷ lệ xác nhận theo kênh, kèm **n**. Cho biết mức khác biệt **theo mẫu số**.

**Hình 3 — Chẩn đoán:** nếu có dữ liệu phù hợp, phân phối giá trị đơn hoặc scatter ngân sách–đơn với ghi chú **không suy nhân quả**. Cho biết **hướng phân tích tiếp theo**, không khẳng định nguyên nhân.

Kết luận mẫu:

> “Trong 28 ngày **mô phỏng**, số phiên có xác nhận theo tuần tăng từ **257 lên 320**, đồng thời tổng phiên đủ điều kiện tăng từ **2.090 lên 2.426**. Tỷ lệ theo phiên tăng từ khoảng **12,30% lên 13,19%**. App có **708/5.220≈13,56%**, web **446/3.812≈11,70%** trong toàn kỳ. Đây là mô tả, chưa có thiết kế để quy khác biệt cho bản thân kênh hoặc một thay đổi sản phẩm. Cần kiểm cơ cấu nguồn traffic, tính nhất quán logging và các chu kỳ dài hơn trước khi đưa ra quyết định.”

Không nên viết “nhờ app mà tỷ lệ tăng” khi dữ liệu không có randomization hoặc điều kiện nhận dạng phù hợp.

### 15.3. Một chart specification ngắn nhưng hữu dụng

| Thuộc tính | Đặc tả |
|---|---|
| **Câu hỏi** | Số phiên có xác nhận mỗi ngày thay đổi ra sao? |
| **Chart** | Line chart; đường số thô + trung bình trượt 7 ngày |
| **Grain đầu vào** | Một `date_local × channel` |
| **Grain sau tổng hợp** | Một `date_local` |
| **Tử số** | Tổng `confirmed_sessions` hai kênh/ngày |
| **Đơn vị Y** | Phiên/ngày |
| **Thời gian X** | Ngày địa phương Việt Nam, 02–29/11/2026 |
| **Missing** | Không tự điền 0 cho ngày thiếu log |
| **Yêu cầu QA** | Khóa duy nhất, 28 ngày, đủ hai kênh, số xác nhận không vượt số đủ điều kiện |
| **Thông điệp** | Có xu hướng tăng theo tuần trong bộ dữ liệu mô phỏng, kèm chu kỳ cuối tuần |
| **Giới hạn** | Không suy nhân quả, mùa vụ, dự báo hay quần thể ngoài 28 ngày |

**Chart specification giúp chống “đổi câu hỏi ngầm”** trong quá trình vẽ: nếu người xem hỏi tỷ lệ theo người thay vì theo phiên, phải thiết kế lại nguồn và metric, không chỉ sửa tên trục.

## 16. Quy trình kiểm thử biểu đồ và cách trình bày

### Bước 1 — Viết một câu hỏi cụ thể

Không viết “biểu đồ doanh thu”; viết “giá trị đơn thuê **trung vị** thay đổi thế nào theo **tuần**, cho các đơn hoàn tất đủ kỳ, tính bằng **nghìn VND/đơn**?”.

### Bước 2 — Xác định đối tượng và trường dữ liệu

Một dòng **đơn** khác một dòng **khách/ngày**. Chốt khóa, phép join, cửa sổ, đơn vị và timestamp.

### Bước 3 — Tính bảng kết quả **trước khi vẽ**

Kiểm số bằng bảng:

~~~python
qa_table = (
    df.groupby("channel")
    .agg(
        n_rows=("date_local", "size"),
        eligible=("eligible_sessions", "sum"),
        confirmed=("confirmed_sessions", "sum"),
    )
)

qa_table["rate"] = (
    qa_table["confirmed"] / qa_table["eligible"]
)

assert qa_table.loc["app", "n_rows"] == 28
assert qa_table.loc["web", "n_rows"] == 28
assert qa_table["confirmed"].sum() == 1154

print(qa_table)
~~~

Nếu bảng còn sai mẫu số, chỉnh font/màu không cứu được kết luận.

### Bước 4 — Chọn họ biểu đồ theo câu hỏi

- Danh mục cần so → bar/dot.
- Giá trị riêng lẻ cần hiểu độ trải → histogram/box/ECDF.
- Cặp biến định lượng → scatter/hexbin.
- Thời gian liên tục → line/step.

Nếu thiếu điều kiện (ví dụ chưa có X và Y theo cùng một đơn vị), **không vẽ scatter “giả”** bằng hai tổng độc lập.

### Bước 5 — Thiết kế thang, nhãn và mốc tham chiếu

Ghi đơn vị và mốc 0 khi phù hợp. Không dùng cột thiếu gốc; không ẩn trục log. Đặt legend bên ngoài nếu bị che điểm. Đường benchmark chỉ được vẽ khi ngưỡng có ý nghĩa nghiệp vụ hoặc thống kê, không bịa một đường “mục tiêu” ngẫu nhiên.

### Bước 6 — Kiểm lại với ít nhất ba câu hỏi phản biện

1. “Nếu người xem chỉ nhìn hình trong năm giây, họ có hiểu **đúng đơn vị và phạm vi** không?”
2. “Nếu đổi cách tổng hợp, nhóm hoặc cửa sổ thời gian hợp lý, thông điệp có biến mất không?”
3. “Có đặc điểm nào bị che (missing, outlier, bất định, nhóm rất nhỏ, Simpson's paradox) làm câu chuyện sai không?”

### Bước 7 — Ghi kết luận theo cấp độ bằng chứng

- **Mô tả:** “trong dữ liệu này, giá trị tăng/giảm”.
- **Liên hệ:** “hai biến đồng biến/đi ngược nhau”.
- **Dự báo:** “mô hình ước lượng giá trị tương lai với sai số ngoài mẫu”.
- **Nhân quả:** “ước lượng tác động dưới giả định và thiết kế xác định”.

Không dùng một biểu đồ đơn thuần để nâng từ **mô tả** lên **nhân quả**.

## 17. Bài tập thực hành

### Đề bài

Dùng bảng **56 hàng kênh–ngày** từ mục 3, danh sách **16 giá trị đơn** ở mục 5 và bảng **8 tuần marketing** ở mục 6. Đây là **ba bộ ví dụ có grain khác nhau**; không gộp hoặc cộng tổng giữa chúng nếu không có khóa liên kết. Có thể giải bằng Python/pandas/Matplotlib và lập luận; không cần tải file bên ngoài.

1. Câu hỏi “app và web có bao nhiêu phiên xác nhận trong toàn kỳ?” thuộc họ nào và chọn chart nào?
2. Câu hỏi “giá trị đơn thuê thường nằm ở khoảng nào?” thuộc họ nào và vì sao một bar tổng theo thiết bị không trả lời được?
3. Câu hỏi “ngân sách marketing có đồng biến với số đơn tuần không?” dùng chart nào và mỗi chấm đại diện gì?
4. Câu hỏi “số phiên xác nhận từng ngày biến động thế nào?” dùng chart nào, và vì sao **không sort ngày theo số phiên**?
5. Trong bảng chính, grain và khóa duy nhất là gì? Có bao nhiêu ngày, kênh và hàng?
6. Tính số phiên đủ điều kiện, xác nhận và tỷ lệ toàn kỳ cho app/web. Vì sao phải tính tỷ lệ bằng **tổng tử số/tổng mẫu số**?
7. Tính chênh lệch tỷ lệ app−web theo **điểm phần trăm**. Có thể kết luận dùng app gây tăng conversion không?
8. Vẽ barh cho **số phiên xác nhận**. Vì sao trục độ dài phải bắt đầu ở 0?
9. Khi so hai **tỷ lệ khá gần nhau**, vì sao dot plot có thể dễ đọc hơn bar chart cắt gốc?
10. Tính số phiên xác nhận theo **bốn tuần** và nhận xét xu hướng. Dữ liệu có đủ để dự báo chắc chắn tuần 5 không?
11. Tính tỷ lệ theo phiên của từng tuần. Vì sao số lượng tăng **không chứng minh** hiệu suất tăng?
12. Với 16 giá trị đơn, tính **mean, median, Q1, Q3 và IQR**. Giải thích ảnh hưởng của giá trị 550.
13. Với quy tắc Tukey `Q3+1.5 IQR`, quan sát 550 có bị cờ ngoại lệ không? Có được xóa ngay không?
14. Đối với câu hỏi “bao nhiêu phần trăm đơn ≤200 nghìn VND?”, chọn histogram hay ECDF; tính kết quả đúng trên bộ 16 đơn.
15. Vì sao histogram có **bin rộng không bằng nhau** nhưng dùng chiều cao đếm đơn có thể làm sai trực giác về mật độ?
16. Nếu muốn so **dạng phân phối** giữa app và web, cần dữ liệu gì thêm so với bảng kênh–ngày?
17. Với bảng tám tuần marketing, Pearson r cao có chứng minh tăng ngân sách gây tăng số đơn không? Kể ít nhất hai confounder.
18. Nếu scatter của 100.000 phiên bị chồng điểm dày đặc, có những lựa chọn nào giúp đọc hình rõ hơn?
19. Cột ngày bị thiếu do hệ thống không ingest thì nên để missing hay `fillna(0)`? Khi nào 0 hợp lệ?
20. Trong ví dụ Simpson ở mục 9, vì sao tỷ lệ gộp giảm trong khi cả hai segment đều cải thiện?
21. Thiết kế **ba hình** cho báo cáo “hoạt động xác nhận đơn có cải thiện không?”, ghi metric, grain, unit, chart, giới hạn mỗi hình.
22. Viết kết luận bốn đến sáu câu từ bảng 28 ngày: có **số liệu đúng**, nêu được **sự khác nhau giữa số lượng và tỷ lệ**, một cảnh báo về **grain/mẫu số**, và tránh kết luận nhân quả.

### Gợi ý tự đối chiếu

1. **So sánh**; bar/barh theo kênh với đơn vị **phiên có xác nhận**.
2. **Phân phối**; histogram/boxplot/ECDF trên từng **giá trị đơn**, không phải tổng theo danh mục.
3. **Quan hệ**; scatter với một chấm = **một tuần**, X là triệu VND ngân sách/tuần, Y là đơn xác nhận/tuần.
4. **Thay đổi**; line chart theo ngày tăng dần. Sort theo số phiên biến timeline thành bảng xếp hạng, mất ý nghĩa xu hướng.
5. Grain `date_local × channel`, khóa cặp đó; **28 ngày × 2 kênh = 56 hàng**.
6. App **5.220 eligible, 708 confirmed, ≈13,56%**; web **3.812, 446, ≈11,70%**. Tỷ lệ trên toàn bộ phiên yêu cầu `sum(confirmed)/sum(eligible)`, không lấy trung bình tỷ lệ ngày vô trọng số.
7. Chênh **≈+1,86 điểm phần trăm** về mô tả. Không: app/web không được phân ngẫu nhiên, cơ cấu traffic khác.
8. Vì chiều dài bar mã hóa **độ lớn tuyệt đối từ 0**; cắt gốc phóng đại tương quan độ dài.
9. Chấm mã hóa **vị trí** trên trục chung thay vì chiều dài; trục hẹp có tick rõ giúp so khác biệt nhỏ mà không tạo “cột bị cắt gốc”.
10. Tuần 1–4 lần lượt **257, 278, 299, 320 phiên xác nhận**. Đó là xu hướng trong dữ liệu dựng, **không bảo đảm tuần 5**.
11. Rate từng tuần ≈**12,30%, 12,62%, 12,92%, 13,19%**. Count tăng có thể chỉ do **mẫu số traffic tăng**; phải xem rate.
12. Mean **162,5**, median **135**, Q1 **107,5**, Q3 **165**, IQR **57,5** (đều nghìn VND). 550 kéo mean lên và làm đuôi phải.
13. Upper fence `165+1.5×57.5=251.25` nghìn VND; 550 **vượt ngưỡng**. Chỉ là cờ kiểm tra nguồn/chính sách, không mặc định xóa.
14. **ECDF** trả lời trực tiếp tỷ lệ tích lũy; `14/16=87,5%` đơn ≤200 nghìn. Histogram cũng hỗ trợ nhưng phải cộng đúng các bin và chú ý biên.
15. Một bin rộng có thể chứa nhiều quan sát chỉ vì phạm vi rộng; để so mật độ, dùng bin đồng rộng hoặc histogram **density** và giải thích diện tích.
16. Cần **mỗi đơn** có `order_id`, kênh và giá trị đơn, đơn vị tiền/kỳ nhất quán; bảng tổng phiên theo kênh/ngày không đủ.
17. **Không.** Nhu cầu mùa vụ, khuyến mãi, tồn kho, tăng traffic và chính sách ngân sách theo kỳ có thể gây confounding/reverse causation.
18. Dùng `alpha`/marker nhỏ, **hexbin**, 2D histogram, hoặc sampling công khai với chú ý nhóm hiếm.
19. Nếu mất log, để **NA/gap** và đánh dấu; điền 0 chỉ nếu xác nhận ngày đó thực sự có **0 sự kiện** trong nguồn đầy đủ.
20. Tỷ trọng chuyển sang phân khúc có rate thấp; tỷ lệ gộp phụ thuộc **cơ cấu trọng số**, nên không bằng diễn biến từng nhóm.
21. Ví dụ: (i) line số phiên xác nhận theo ngày; (ii) dot rate theo kênh với n; (iii) histogram giá trị đơn **nếu có dữ liệu đơn liên kết hợp lệ** hoặc line rate theo tuần. Đều nêu timezone, đơn vị, giới hạn mô tả.
22. Ví dụ: “Trong 28 ngày mô phỏng, số phiên có xác nhận tăng theo tuần từ **257 lên 320**, nhưng tổng phiên đủ điều kiện cũng tăng từ **2.090 lên 2.426**. Tỷ lệ xác nhận theo phiên tăng từ khoảng **12,30% lên 13,19%**. App có **708/5.220≈13,56%**, web **446/3.812≈11,70%**; đây là tỷ lệ theo **phiên**, không phải theo user. Dữ liệu mô phỏng không cho phép kết luận kênh hoặc thay đổi giao diện gây ra chênh lệch. Cần kiểm cơ cấu nguồn traffic, dữ liệu nhiều kỳ và thiết kế phù hợp trước khi quyết định sản phẩm.”

## 18. Checklist chọn và kiểm biểu đồ trước khi công bố

- [ ] Đã viết câu hỏi thành **so sánh, phân phối, quan hệ hoặc thay đổi**; nếu nhiều câu hỏi, đã cân nhắc nhiều hình.
- [ ] **Đơn vị quan sát** và khóa dòng được xác định trước phép tổng hợp.
- [ ] Đã kiểm `missing`, trùng dòng, giá trị 0, đơn vị đo, timezone và cửa sổ dữ liệu.
- [ ] Biểu đồ so sánh dùng **cùng định nghĩa metric và thời kỳ** cho các nhóm.
- [ ] Đếm phiên không bị gọi nhầm là **đếm user** hoặc **đếm đơn**.
- [ ] Tỷ lệ được tính bằng **đúng tổng tử số/tổng mẫu số**, không trung bình vô trọng số khi câu hỏi theo phiên.
- [ ] Bar chart dùng **trục từ 0**, hoặc đã chuyển sang dot plot nếu cần nhấn chênh nhỏ.
- [ ] Category được sắp theo **ý nghĩa câu hỏi**, thời gian giữ thứ tự thời gian.
- [ ] Histogram có **bin** hợp lý; nếu bin khác độ rộng, đã xét mật độ/diện tích.
- [ ] Phân phối có thông tin về **n, median, IQR, tail và ngoại lệ** khi cần.
- [ ] Outlier được kiểm nghĩa nghiệp vụ, không xóa chỉ vì khác số đông.
- [ ] Scatter dùng X/Y trên **cùng grain**, không gán tổng nhóm vào nhiều dòng giả.
- [ ] Không gọi correlation là causal effect; đã nêu confounding nếu phù hợp.
- [ ] Với nhiều điểm chồng nhau, có chiến lược **alpha/hexbin/sampling** và minh bạch.
- [ ] Time series có trục ngày đúng timezone và **không nối giả qua ngày mất log**.
- [ ] Rolling average ghi rõ cửa sổ và không dùng để thay dữ liệu gốc.
- [ ] Khi so theo thời gian, đã xét **seasonality, chu kỳ tuần, mẫu số và thay đổi cơ cấu**.
- [ ] Không dùng màu cầu vồng, 3D hay dual axis làm méo nhận thức độ lớn.
- [ ] Màu cho category, thang liên tục, số âm/dương và missing có quy tắc phù hợp.
- [ ] Hình có tên trục, **đơn vị**, khoảng thời gian, legend và n/mẫu số khi cần.
- [ ] Nếu có CI, phương pháp ước lượng và **đơn vị độc lập** là đúng.
- [ ] Không suy kiểm định từ **hai CI chồng nhau/không chồng nhau**.
- [ ] Đã kiểm **Simpson's paradox, phân khúc nhỏ và thành phần mẫu** khi tổng và nhóm cho kết quả khác.
- [ ] Tiêu đề/kết luận không dùng từ nhân quả nếu thiết kế chỉ mô tả/liên hệ.
- [ ] Số liệu mô phỏng được ghi rõ **không phải dữ liệu kinh doanh thật**.
- [ ] Có thể tái tạo hình từ **chart specification và code**, không thay metric âm thầm.
- [ ] Nếu hình phục vụ quyết định, kết luận nêu **phát hiện, giới hạn và bước kiểm chứng tiếp theo**.

**Ghi nhớ:** chọn biểu đồ là một quyết định phân tích, không phải một thao tác trang trí. **So sánh** cần biểu đồ làm rõ khác biệt giữa nhóm; **phân phối** cần giữ hình dạng và độ trải của quan sát; **quan hệ** cần nhìn các cặp X–Y đúng grain; **thay đổi** cần giữ thứ tự và bối cảnh thời gian. Dù dùng Matplotlib, một dashboard hay báo cáo tĩnh, người phân tích phải kiểm **đơn vị, mẫu số, thang đo, nguồn, thời điểm và giới hạn suy luận** trước khi biến một hình vẽ thành khuyến nghị kinh doanh có căn cứ.
