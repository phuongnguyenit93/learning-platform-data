# Sử dụng màu có chủ đích và bảo đảm khả năng tiếp cận

Một nhóm phân tích ở nền tảng cho thuê thiết bị muốn gửi báo cáo về số đơn thuê được xác nhận theo kênh và theo tuần. Trong biểu đồ thứ nhất, **app màu xanh**, **web màu cam**, **đối tác màu tím**. Ở trang tiếp theo, người thiết kế đổi **app thành tím**, còn cam lại được dùng để biểu thị “nguy hiểm”. Biểu đồ xu hướng chỉ phân biệt ba đường bằng màu; khi in trắng đen, các đường gần như giống nhau. Một heatmap dùng màu xám nhạt cho cả **giá trị bằng 0** và **dữ liệu bị thiếu**. Người nhận báo cáo không thể biết đâu là thay đổi thực, đâu là lỗi đo.

Đây không chỉ là vấn đề thẩm mỹ. **Màu sắc đang mã hóa thông tin**: nhóm nào, cao hay thấp, tăng hay giảm, đã đạt hay chưa đạt một ngưỡng. Nếu mã hóa thiếu nhất quán hoặc khó nhìn, thông điệp phân tích bị biến dạng, làm tăng nguy cơ ra quyết định sai.

Bài **“Sử dụng màu có chủ đích và bảo đảm khả năng tiếp cận”** thuộc chương **Trực quan hóa dữ liệu** của học phần **DATA_ANALYTICS**. Phạm vi học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong bài này, màu sắc được xem là **một phép mã hóa dữ liệu có thể kiểm tra**, bên cạnh nhãn, hình dạng, nét vẽ, vị trí và bảng số liệu.

Nội dung tập trung vào **màu cho danh mục, thang màu tuần tự, thang màu phân kỳ, màu trạng thái, độ tương phản, người có khó khăn phân biệt màu, đọc bằng công nghệ hỗ trợ, chú thích và kiểm thử khả năng tiếp cận**. Có ví dụ pandas/Matplotlib, một bộ dữ liệu **mô phỏng tự chứa** và bài tập tự kiểm tra. **Mọi số lượng, ngày, tình huống và quy tắc kinh doanh trong phần thực hành là giả định**, không phải dữ liệu hay ngưỡng vận hành thực tế của Rental App.

**Quy tắc cốt lõi:** sử dụng màu để **bổ trợ**, không bao giờ là con đường duy nhất để biết một giá trị, danh mục hoặc trạng thái quan trọng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **màu là mã hóa dữ liệu**, không chỉ để trang trí.
2. Chọn **bảng màu phân loại (qualitative/categorical)** cho nhóm danh mục và duy trì ý nghĩa màu qua các hình.
3. Chọn **bảng màu tuần tự (sequential)** cho đại lượng có thứ tự thấp–cao, xác định đầu thang, ngưỡng và xử lý giá trị thiếu.
4. Chọn **bảng màu phân kỳ (diverging)** khi có mốc tham chiếu thực sự có nghĩa, như `0` trong chênh lệch B−A hoặc chênh so mục tiêu.
5. Phân biệt **dấu tăng/giảm** với **tốt/xấu**; tránh mặc định mọi giá trị dương đều tốt.
6. Tính **relative luminance** và **contrast ratio** cho màu chữ/nền theo công thức sRGB, hiểu phạm vi áp dụng các ngưỡng tương phản phổ biến.
7. Dùng **nhãn trực tiếp, ký hiệu, kiểu nét, hatching, chú thích và bảng dữ liệu** để không truyền thông tin chỉ bằng màu.
8. Thiết kế biểu đồ dễ hiểu hơn cho người có **khó khăn phân biệt màu**, người thị lực kém, người xem trên màn hình nhỏ và người in trắng đen.
9. Viết **alternative text**, mô tả dài hoặc bảng dữ liệu tương đương cho nội dung cần đọc bằng công nghệ hỗ trợ.
10. Tạo và kiểm tra một hệ màu Matplotlib có thể tái sử dụng, biết các giới hạn của việc chỉ kiểm tra bằng mã.
11. Nhận diện lỗi thường gặp: màu cầu vồng, legend không khớp, heatmap thiếu thang, “0 = missing”, độ tương phản yếu và dùng màu cảnh báo quá mức.
12. Lập một checklist bàn giao biểu đồ có **mục đích, thang màu, nhãn, mô tả, dữ liệu nguồn và kết quả kiểm thử**.

## 2. Chọn màu theo loại thông tin, không theo sở thích

Màu hiệu quả nhất khi **vai trò của nó rõ ràng và ổn định**.

| Câu hỏi | Loại biến cần mã hóa | Loại màu nên thử | Ví dụ | Tránh |
|---|---|---|---|---|
| “Ba kênh nào đóng góp bao nhiêu?” | Danh mục **không có thứ tự** | **Qualitative**: màu khác sắc độ, số lượng vừa phải | app, web, đối tác | Dùng màu đậm/nhạt tạo ấn tượng có xếp hạng |
| “Hub nào có nhiều đơn hơn?” | Định lượng **0→cao** | **Sequential**: một hướng tăng sáng/tối hoặc chroma | 0–80 đơn/tuần | Dùng nhiều màu không có thứ tự trực giác |
| “Khu vực nào trên/dưới mục tiêu?” | Chênh lệch quanh mốc `0` | **Diverging**: hai phía và tâm trung tính | −10%, 0%, +10% | Dùng thang không có mốc 0 hoặc tâm sai |
| “Có vượt ngưỡng rủi ro chưa?” | Trạng thái và mức độ ưu tiên | Màu trạng thái **cùng chữ/ký hiệu** | “Đạt”, “Cảnh báo”, “Chặn” | Chỉ dùng chấm xanh/đỏ |
| “Ô nào không có dữ liệu?” | Tính đầy đủ của dữ liệu | Nền riêng + **NA, hatch hoặc ký hiệu** | Thiếu log tuần 6 | Coi missing là 0 hay màu nhạt nhất |
| “Nhấn một nhóm có liên quan?” | Focus và bối cảnh | Một màu nhấn, còn lại trung tính | Hub cần kiểm tra | Nhuộm mọi mục bằng màu nổi |

**Không có quy tắc màu duy nhất cho tất cả loại dữ liệu.** Ví dụ ba kênh trong line chart là **category**, nhưng ba mức cảnh báo là **status**; bảng màu của hai trường hợp không nên bị trộn mà không có legend hoặc thông điệp.

### 2.1. Một sắc màu không có nghĩa cố định trong mọi bối cảnh

- **Xanh** có thể được dùng để mã hóa app trong một biểu đồ danh mục.
- **Xanh** cũng thường được dùng để gợi ý “thành công”, nhưng không nên tự suy **app là tốt** chỉ vì được tô xanh.
- **Cam** có thể là màu kênh web, không nhất thiết là cảnh báo.
- Nếu nhiều biểu đồ trong cùng báo cáo dùng cam vừa là **web**, vừa là **rủi ro**, nên thay cách mã hóa hoặc làm rõ ngữ cảnh để tránh hiểu nhầm.

**Kỷ luật của thiết kế hệ màu:** phân biệt bảng màu theo **dữ liệu danh mục**, **độ lớn**, **chênh lệch** và **trạng thái**. Các biểu đồ cùng mã hóa một biến nên giữ mapping nhất quán.

### 2.2. Màu không được đảo nghĩa giữa các trang

Nếu kênh app dùng xanh teal ở hình 1 thì hình 2, hình 3 cũng nên dùng teal khi cùng mã hóa `channel=app`. Đừng dựa vào thứ tự `groupby`/legend tự sinh vì có thể thay đổi khi một kênh bị thiếu.

Ví dụ, đặt mapping **tường minh**:

~~~python
CHANNEL_COLORS = {
    "app": "#006D77",      # teal đậm
    "web": "#663399",      # tím đậm
    "partner": "#A64B00",  # cam nâu đậm
}
~~~

Màu được chọn để có **độ tương phản khá cao với nền trắng** trong bộ minh họa; điều đó **không bảo đảm mọi cặp màu đều phân biệt được với mọi người**. Cần bổ sung marker, kiểu đường, nhãn và kiểm bằng nhiều cách hiển thị.

## 3. Phương pháp “một màu, một nhiệm vụ”

Trước khi vẽ, lập một **color encoding contract**:

1. **Biến được tô màu:** `channel`, `confirmed_count`, `change_pp`, hay `risk_status`?
2. **Vai trò biến:** categorical / ordinal / quantitative / signed difference / status?
3. **Miền giá trị:** các danh mục có những mức nào; số thấp–cao ra sao; mốc 0 hay ngưỡng nằm ở đâu?
4. **Quy tắc ánh xạ:** `app→teal`, `web→violet`; `0→sáng`, `80→đậm`; hay `âm→cam`, `dương→teal`?
5. **Người xem biết ánh xạ bằng cách nào khác?** Nhãn, số, legend, ký hiệu, đường tham chiếu.
6. **Thiếu dữ liệu:** được biểu diễn ra sao? Có thể phân biệt với 0?
7. **Bối cảnh:** màu trên nền trắng, xám, dark mode, trình chiếu, in giấy?
8. **Kiểm thử:** chữ, nét quan trọng, marker, tình huống grayscale và công nghệ hỗ trợ đã kiểm chưa?

Một hợp đồng mẫu:

| Thành phần | Quy tắc giả định |
|---|---|
| Màu danh mục | app teal, web tím, partner cam nâu |
| Bối cảnh | Hình nền trắng, chữ xanh navy đậm |
| Nét đường | app liền và marker tròn; web gạch và marker vuông; partner chấm và tam giác |
| Heatmap số đơn | Thang **sequential** `Blues`, cố định `vmin=0`, `vmax=80` trong các panel cần so |
| Thiếu dữ liệu | Nền xám nhạt có hatch chéo, in **NA** |
| Chênh lệch metric | Vị trí theo B−A, marker + nhãn “Cải thiện/Bất lợi”, màu không phải tín hiệu duy nhất |
| Text trong ô | Chọn chữ sáng/tối dựa trên contrast với màu nền |
| Alt text | Nói rõ đối tượng, đơn vị, mẫu số, giá trị nổi bật và giới hạn |
| Data table | Có bảng giá trị dạng text ngay cạnh/bên dưới khi xuất báo cáo |

## 4. Bộ dữ liệu giả định xuyên suốt: tám tuần, ba kênh

Tình huống minh họa: đội vận hành muốn xem **số đơn thuê được xác nhận** theo kênh từ **05/10 tới 23/11/2026**. Bảng có **một dòng trên mỗi cặp tuần–kênh**, không phải dữ liệu ở cấp người dùng hoặc cấp đơn.

| Thuộc tính | Quy tắc |
|---|---|
| Grain | `week_start × channel` |
| Khóa | Cặp `(week_start, channel)` duy nhất |
| Tuần | Thứ Hai, theo giờ `Asia/Ho_Chi_Minh` |
| Dữ liệu | **8 tuần × 3 kênh = 24 dòng** |
| Chỉ số | `confirmed_bookings`, số đơn được xác nhận trên tuần/kênh |
| Quần thể | Ba kênh **mô phỏng**; không có thông tin user/session hoặc ngẫu nhiên hóa |
| Quy tắc màu danh mục | Mapping được chốt ở mục 2 |
| Diễn giải hợp lệ | Mô tả số đơn trong bộ dữ liệu giả định, **không xác nhận tác động của kênh** |

### 4.1. Dữ liệu minh họa

| Tuần | App | Web | Đối tác | Tổng |
|---|---:|---:|---:|---:|
| 05/10 | 52 | 42 | 22 | **116** |
| 12/10 | 55 | 44 | 23 | **122** |
| 19/10 | 57 | 45 | 21 | **123** |
| 26/10 | 61 | 46 | 24 | **131** |
| 02/11 | 59 | 43 | 24 | **126** |
| 09/11 | 64 | 47 | 25 | **136** |
| 16/11 | 68 | 49 | 26 | **143** |
| 23/11 | 71 | 50 | 27 | **148** |
| **Tổng** | **487** | **366** | **192** | **1.045** |

- App chiếm \(487/1045\approx46,60\%\) số đơn được xác nhận trong tập giả định.
- Web chiếm khoảng **35,02%**.
- Đối tác chiếm khoảng **18,37%**.
- Tổng số đơn tuần đầu **116**, tuần cuối **148**, chênh **+32 đơn/tuần** hay khoảng **+27,6% tương đối**.

Các con số được thiết kế để dễ đối soát. Chúng **không phải dự báo**, không có CI suy luận hoặc thông tin về chất lượng trải nghiệm, và không dùng để đưa ra kết luận kênh nào gây ra đơn thuê.

### 4.2. Tạo DataFrame bằng Python

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

weeks = pd.date_range(
    "2026-10-05",
    periods=8,
    freq="W-MON",
    tz="Asia/Ho_Chi_Minh",
)

wide = pd.DataFrame({
    "week_start": weeks,
    "app": [52, 55, 57, 61, 59, 64, 68, 71],
    "web": [42, 44, 45, 46, 43, 47, 49, 50],
    "partner": [22, 23, 21, 24, 24, 25, 26, 27],
})

df = wide.melt(
    id_vars="week_start",
    value_vars=["app", "web", "partner"],
    var_name="channel",
    value_name="confirmed_bookings",
)

channel_order = ["app", "web", "partner"]

assert len(df) == 24
assert df["week_start"].nunique() == 8
assert set(df["channel"]) == set(channel_order)
assert not df.duplicated(
    ["week_start", "channel"]
).any()
assert df["confirmed_bookings"].notna().all()
assert (df["confirmed_bookings"] >= 0).all()

by_channel = (
    df.groupby("channel")["confirmed_bookings"]
      .sum()
      .reindex(channel_order)
)

by_week = (
    df.groupby("week_start")["confirmed_bookings"]
      .sum()
      .sort_index()
)

assert by_channel.to_dict() == {
    "app": 487, "web": 366, "partner": 192
}
assert by_week.tolist() == [
    116, 122, 123, 131, 126, 136, 143, 148
]
assert int(by_channel.sum()) == 1045

print(by_channel)
print(by_week)
~~~

**Quan trọng:** dùng một bảng dữ liệu thống nhất cho các hình về danh mục, thời gian và heatmap; nhưng **màu có vai trò khác nhau theo hình**, nên cần ghi mục đích của thang màu ở mỗi hình.

## 5. Màu danh mục: nhất quán và có mã phụ

### 5.1. Ba màu nhưng không chỉ ba màu

Ví dụ mapping giả định:

| Danh mục | Màu | Mã phụ độc lập với màu | Nhãn |
|---|---|---|---|
| App | Teal đậm `#006D77` | Nét liền, điểm **●** | “app” |
| Web | Tím đậm `#663399` | Nét đứt, điểm **■** | “web” |
| Đối tác | Cam nâu `#A64B00` | Nét chấm, điểm **▲** | “partner” |

Bảng màu này chọn **ít nhóm** và có mức đậm đủ tốt trên nền trắng. Tuy nhiên, nếu chỉ nhìn một biểu đồ cột đơn thì **độ dài cột và nhãn** mới là thông tin chính; màu đóng vai trò giúp liên kết danh mục giữa các hình.

### 5.2. Biểu đồ thanh ngang: tổng đơn theo kênh

~~~python
CHANNEL_COLORS = {
    "app": "#006D77",
    "web": "#663399",
    "partner": "#A64B00",
}

ranked = by_channel.sort_values()

fig, ax = plt.subplots(figsize=(7.8, 3.8))

bars = ax.barh(
    ranked.index,
    ranked.values,
    color=[CHANNEL_COLORS[c] for c in ranked.index],
)

ax.set_xlim(0, float(ranked.max()) * 1.28)
ax.set_xlabel("Đơn được xác nhận trong 8 tuần (đơn)")
ax.set_ylabel("Kênh")
ax.set_title("Tổng đơn theo kênh — dữ liệu mô phỏng")

for bar, value in zip(bars, ranked.values):
    ax.text(
        bar.get_width() + 7,
        bar.get_y() + bar.get_height()/2,
        f"{value:,.0f}",
        va="center",
        color="#123B5D",
    )

plt.tight_layout()
plt.show()
~~~

Đọc hình: các **độ dài cột** cho thấy thứ tự app (**487**) > web (**366**) > partner (**192**). Người không phân biệt màu vẫn có thể đọc được nhờ **vị trí, nhãn kênh và số in trên cột**. Trục số lượng bắt đầu từ **0**, không phóng đại chênh lệch.

**Không viết “app hiệu quả hơn”** nếu chỉ có tổng số đơn: số người vào từng kênh, mẫu số hay cơ cấu khách có thể khác nhau.

### 5.3. Biểu đồ đường: giữ màu và thêm kiểu nét/marker

~~~python
LINE_STYLES = {
    "app": {
        "color": "#006D77",
        "linestyle": "-",
        "marker": "o",
    },
    "web": {
        "color": "#663399",
        "linestyle": "--",
        "marker": "s",
    },
    "partner": {
        "color": "#A64B00",
        "linestyle": ":",
        "marker": "^",
    },
}

pivot = (
    df.pivot(
        index="week_start",
        columns="channel",
        values="confirmed_bookings",
    )
    .sort_index()
    .reindex(columns=channel_order)
)

fig, ax = plt.subplots(figsize=(9.5, 4.8))

for channel in channel_order:
    style = LINE_STYLES[channel]
    ax.plot(
        pivot.index,
        pivot[channel],
        label=channel,
        color=style["color"],
        linestyle=style["linestyle"],
        marker=style["marker"],
        linewidth=2.2,
        markersize=5,
    )

ax.set_xlabel("Tuần bắt đầu (giờ Việt Nam)")
ax.set_ylabel("Đơn xác nhận (đơn/tuần)")
ax.set_title("Diễn biến số đơn theo kênh — 8 tuần giả định")
ax.legend(title="Kênh (có kiểu nét/marker riêng)")
ax.grid(axis="y", alpha=0.25)

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
~~~

Khi xuất ảnh đen trắng:

- App vẫn nhận ra nhờ **nét liền + tròn**.
- Web là **nét đứt + vuông**.
- Đối tác là **nét chấm + tam giác**.

Với vài đường, có thể ghi **nhãn trực tiếp ở điểm cuối** để giảm phụ thuộc vào legend. Khi dán vào một slide nhỏ, kiểm nhãn có bị đè lên nhau không; nếu có, dùng nhãn cách nhau hoặc small multiples.

### 5.4. Màu chỉ là một kênh bổ sung

Một biểu đồ line có thể truyền cùng thông tin bằng:

- **Vị trí của điểm** trên trục Y.
- **Nét liền/đứt/chấm**.
- **Marker tròn/vuông/tam giác**.
- **Nhãn trực tiếp và legend**.
- **Bảng số liệu đi kèm**.

Đây là **redundant encoding** có chủ đích: người xem vẫn có cách đọc khi không thấy màu, khi độ tương phản màn hình kém hoặc khi một đường bị che bởi đường khác.

## 6. Bảng màu tuần tự: màu phải phản ánh thứ tự của số

### 6.1. Khi nào dùng sequential?

Một **heatmap số đơn theo kênh và tuần** hỏi: “ô nào thấp hơn/cao hơn?” Giá trị `confirmed_bookings` không âm, từ **21 đến 71** trong bảng này. Thang màu từ sáng tới đậm nên thể hiện **mức thấp→cao có thứ tự**, không thay đổi hue lung tung khiến người xem thấy những ranh giới giả.

Thang sequential thường phù hợp với:

- Số đơn theo hub/tuần.
- Tỷ lệ chậm giao nhận theo khu vực.
- Chi phí hỗ trợ trên khách.
- Thời lượng xử lý.
- Mức độ hoạt động sau khi đã chuẩn hóa mẫu số.

**Nhưng cần cân nhắc chiều “tốt/xấu” riêng**. Số lỗi cao là xấu; số đơn cao có thể tốt; cùng một thang đậm biểu thị **nhiều hơn**, không mặc định **tốt hơn**.

### 6.2. Chốt vmin/vmax khi so nhiều panel

Nếu hình A dùng `vmin=20,vmax=50` còn hình B dùng `vmin=40,vmax=80`, cùng một ô giá trị `45` có thể xuất hiện màu rất khác. Khi hai panel cần so sánh trực tiếp, nên giữ **cùng giới hạn** hoặc ghi thật rõ mỗi hình dùng thang riêng.

Trong ví dụ, dùng `0..80` cho **mọi kênh/tuần**, có colorbar và giá trị in trên ô. Việc lấy gốc 0 giúp diễn giải “không đơn”, dù các số thực đều trên 20.

### 6.3. Missing là một trạng thái khác hẳn 0

Giả sử riêng biểu đồ heatmap, ta tạo **một bản sao** và mô phỏng mất log ở `partner` tuần 09/11. Số gốc của ô ấy là 25, nhưng bản sao đặt thành `NaN` để dạy cách mã hóa **không biết**. **Không sửa bảng df gốc** và không coi thiếu log là 0 đơn.

Với ô thiếu:

- Tô **nền xám trung tính**.
- Đặt **NA** rõ.
- Có thể thêm hatch chéo.
- Chú thích “NA = thiếu log, không bằng 0”.
- Giữ bảng số liệu gốc để đối soát và làm rõ đây chỉ là **một giả lập lỗi**.

### 6.4. Heatmap sequential với ô thiếu có hatch và nhãn

Đoạn code dưới đây dùng hàm `contrast_ratio` ở mục 9 để chọn màu chữ trên từng ô. Hãy chạy phần hàm tương phản đó trước khi chạy đoạn heatmap.

~~~python
from matplotlib.patches import Rectangle

heat = pivot.T.copy()
heat.iloc[2, 5] = np.nan  # Cố ý mô phỏng thiếu log.

matrix = heat.to_numpy(dtype=float)
masked = np.ma.masked_invalid(matrix)

cmap = plt.get_cmap("Blues").copy()
cmap.set_bad(color="#E5E7EB")

fig, ax = plt.subplots(figsize=(10.5, 4.2))

im = ax.imshow(
    masked,
    cmap=cmap,
    vmin=0,
    vmax=80,
    aspect="auto",
)

ax.set_yticks(
    range(len(channel_order)),
    channel_order,
)
ax.set_xticks(
    range(len(weeks)),
    [w.strftime("%d/%m") for w in weeks],
)
ax.set_xlabel("Tuần bắt đầu (giờ Việt Nam)")
ax.set_ylabel("Kênh")
ax.set_title(
    "Số đơn theo tuần: tuần/ô; NA = thiếu log giả lập"
)

for row_idx in range(matrix.shape[0]):
    for col_idx in range(matrix.shape[1]):
        value = matrix[row_idx, col_idx]

        if np.isnan(value):
            ax.add_patch(Rectangle(
                (col_idx-0.5, row_idx-0.5),
                1, 1,
                hatch="////",
                facecolor="none",
                edgecolor="#123B5D",
                linewidth=0.6,
            ))
            text_value = "NA"
            text_color = "#123B5D"
        else:
            rgba = im.cmap(im.norm(value))
            rgb_hex = "#" + "".join(
                f"{int(round(component*255)):02X}"
                for component in rgba[:3]
            )
            text_color = (
                "#123B5D"
                if contrast_ratio("#123B5D", rgb_hex) >=
                   contrast_ratio("#FFFFFF", rgb_hex)
                else "#FFFFFF"
            )
            text_value = str(int(value))

        ax.text(
            col_idx, row_idx, text_value,
            ha="center", va="center",
            color=text_color,
            fontsize=10,
            fontweight="bold",
        )

cbar = fig.colorbar(im, ax=ax)
cbar.set_label("Đơn được xác nhận/tuần (0–80)")

plt.tight_layout()
plt.show()
~~~

**Lưu ý kỹ thuật:** ô màu và chữ trong biểu đồ được chuyển thành ảnh khi xuất PNG; trình đọc màn hình **không tự trích được 24 con số** từ hình. Cần bảng HTML/Markdown/dữ liệu tương đương hoặc mô tả kết quả trong báo cáo. Thang màu tự nó không được xem là đủ cho mọi người dùng.

### 6.5. Khi nào không nên dùng rainbow/jet?

Các bảng màu cầu vồng đổi hue theo nhiều bước có thể:

- Tạo ranh giới thị giác **không có trong dữ liệu**.
- Có đoạn thay đổi độ sáng không đều: mức liền nhau có vẻ khác rất nhiều hoặc rất ít.
- Khó đọc cho người có các dạng khó phân biệt màu.
- Gây sai trực giác về thứ tự khi chuyển thành ảnh xám.

Với dữ liệu tăng dần, ưu tiên một **sequential perceptually uniform** phù hợp (ví dụ `viridis` hoặc bảng đơn sắc có kiểm thang). `viridis` được thiết kế hướng tới sự đồng đều cảm nhận tốt hơn nhiều bản rainbow truyền thống, **nhưng vẫn cần kiểm tương phản, nhãn và ngữ cảnh hiển thị**; không có colormap nào tự làm biểu đồ hoàn toàn accessible.

## 7. Bảng màu phân kỳ: chỉ dùng khi tâm có ý nghĩa

### 7.1. Mốc trung tính khác với mức thấp

Với \(\Delta = B-A\), **0** thường có nghĩa “không chênh lệch”. Hai phía âm và dương có thể dùng bảng màu diverging đối xứng quanh **0**.

Nhưng với **số đơn từ 0 tới 80**, nếu không có mốc “bình thường” nào khác, sequential thường hợp lý hơn. Không đưa thang đỏ–xanh có trung tâm ở `40` chỉ vì đẹp: điều đó khiến người xem ngầm hiểu `40` là ngưỡng tốt/xấu dù không có căn cứ.

Một vài trường hợp phù hợp:

- Chênh lệch **so với 0**: B−A, tăng/giảm so kỳ trước.
- Độ lệch **so với KPI mục tiêu** được định nghĩa: thực tế trừ mục tiêu.
- Sai số dự báo **actual−forecast**: âm/dương có nghĩa khác.
- Nhiệt độ cao/thấp so chuẩn với mốc chuẩn có cơ sở.

### 7.2. Dấu số không giống giá trị kinh doanh tốt/xấu

Xét **một ví dụ A/B riêng**, độc lập với bảng 24 dòng:

| Metric | Chênh B−A | Đơn vị | Chiều “tốt hơn” | Diễn giải điểm |
|---|---:|---|---|---|
| Tỷ lệ đơn được xác nhận | **+1,5** | Điểm phần trăm | Tăng | Cải thiện |
| Tỷ lệ người gặp lỗi thanh toán | **+0,4** | Điểm phần trăm | **Giảm** | Bất lợi |
| Tỷ lệ hủy đơn | **−0,3** | Điểm phần trăm | **Giảm** | Cải thiện |

Cả ba chênh đều dùng **điểm phần trăm** nên có thể chung trục chênh lệch, nhưng đây là **ba outcome khác nhau**, chưa có CI và chưa cho kết luận về ý nghĩa thống kê. **Không cộng +1,5 +0,4 −0,3 thành “lợi ích ròng +1,6”**.

Ở đây nếu **tô mọi điểm dương màu xanh lá và mọi điểm âm màu đỏ**, ta sẽ mã hóa sai lỗi thanh toán tăng thành “tốt”. Cần **tách định hướng con số** khỏi **ý nghĩa kinh doanh**.

### 7.3. Chênh lệch có nhãn trạng thái và ký hiệu độc lập với màu

~~~python
outcomes = pd.DataFrame({
    "metric": [
        "Xác nhận đơn",
        "Lỗi thanh toán",
        "Hủy đơn",
    ],
    "delta_pp": [1.5, 0.4, -0.3],
    "higher_is_better": [True, False, False],
})

def classify_change(row):
    d = row["delta_pp"]
    if d == 0:
        return "Không đổi"
    return (
        "Cải thiện"
        if (d > 0) == row["higher_is_better"]
        else "Bất lợi"
    )

outcomes["status"] = outcomes.apply(
    classify_change, axis=1
)

STATUS_STYLE = {
    "Cải thiện": {
        "color": "#006D77",
        "marker": "o",
    },
    "Bất lợi": {
        "color": "#A64B00",
        "marker": "X",
    },
    "Không đổi": {
        "color": "#4B5563",
        "marker": "s",
    },
}

fig, ax = plt.subplots(figsize=(10, 4.2))
ax.axvline(
    0, color="#4B5563",
    linewidth=1, linestyle="--",
)

for y, row in enumerate(outcomes.itertuples()):
    style = STATUS_STYLE[row.status]
    ax.scatter(
        row.delta_pp, y,
        s=120,
        color=style["color"],
        marker=style["marker"],
        zorder=3,
    )
    ax.text(
        row.delta_pp + 0.12,
        y,
        f"{row.delta_pp:+.1f} pp — {row.status}",
        va="center",
        color="#123B5D",
    )

ax.set_yticks(
    range(len(outcomes)), outcomes["metric"]
)
ax.set_xlim(-0.8, 3.0)
ax.set_xlabel("Chênh lệch B−A (điểm phần trăm)")
ax.set_title(
    "Dấu tăng/giảm ≠ tốt/xấu (số liệu giả định)"
)
ax.grid(axis="x", alpha=0.2)

plt.tight_layout()
plt.show()
~~~

Điểm cải thiện dùng **●** cùng nhãn “Cải thiện”; điểm bất lợi dùng **X** cùng nhãn “Bất lợi”. Màu là phụ trợ, không là kênh duy nhất. Nếu một tài liệu khác dùng teal cho app, màu teal trong **đồ thị trạng thái riêng** phải được giải thích rõ, tránh xem teal luôn đồng nghĩa app.

**Không vẽ 95% CI giả** quanh những giá trị `delta_pp` này. Dữ liệu minh họa chỉ có các chênh điểm, không có tử số/mẫu số và thiết kế lấy mẫu đủ để ước lượng bất định.

### 7.4. Diverging palette đúng về toán học

Nếu dùng colorbar phân kỳ, cần:

- Ghi rõ thang là **B−A** hoặc **actual−target**.
- Có tâm `0` hoặc mốc có căn cứ, không tự đặt tâm theo median nếu câu hỏi không phải so median.
- Hai phía nên có khoảng thang tương xứng khi trực tiếp so độ lớn âm/dương.
- Dùng **đường 0**, dấu `+`/`−`, nhãn chữ, không chỉ đỏ/xanh.
- Thận trọng khi phạm vi âm/dương mất cân đối; nếu dùng `TwoSlopeNorm(vcenter=0)`, cần công khai giới hạn mỗi phía.

Ví dụ cách xác định chuẩn hóa cho chênh lệch:

~~~python
from matplotlib.colors import TwoSlopeNorm

norm = TwoSlopeNorm(
    vmin=-2.0,
    vcenter=0.0,
    vmax=2.0,
)

# Áp dụng cho các giá trị chênh lệch CÙNG ĐƠN VỊ,
# khi -2..+2 có ý nghĩa so sánh giữa các panel.
# Không dùng norm này cho confirmed_bookings >= 0.
~~~

## 8. Độ tương phản: điều kiện cần cho chữ và dấu hiệu thị giác

### 8.1. Contrast ratio là gì?

Tỷ số tương phản so **độ chói tương đối** giữa hai màu:

\[
\mathrm{Contrast}(L_1,L_2)
=\frac{L_{\mathrm{lighter}}+0.05}
{L_{\mathrm{darker}}+0.05}.
\]

Kết quả từ **1:1** (hai màu cùng độ chói) tới **21:1** (đen và trắng theo mô hình sRGB). Một màu xanh và một màu cam có thể khác hue rõ nhưng độ sáng gần nhau; người nhìn kém khả năng phân biệt sắc độ sẽ không phân biệt được dễ dàng.

### 8.2. Các ngưỡng WCAG thường dùng khi thiết kế nội dung

Với tiêu chí **WCAG 2.x mức AA**, các ngưỡng được sử dụng rộng rãi gồm:

| Trường hợp | Tỷ số tham chiếu | Cần hiểu đúng |
|---|---:|---|
| **Chữ thông thường** so nền | **≥ 4,5:1** | Áp cho text và text trong ảnh thuộc phạm vi tiêu chí tương phản |
| **Chữ lớn** so nền | **≥ 3:1** | Thường hiểu là ≥18 pt thường hoặc ≥14 pt đậm theo ngưỡng liên quan |
| **Đồ họa thiết yếu / thành phần UI** | **≥ 3:1** so màu liền kề thích hợp | Chỉ các phần thiết yếu để hiểu nội dung/trạng thái; quy định có ngoại lệ |
| **Không dùng màu như tín hiệu duy nhất** | **Không phải tỷ số** | Phải có chữ, hình dạng, vị trí hoặc chỉ dấu bổ sung |

**Những ngưỡng này không có nghĩa** mọi cặp màu danh mục phải đạt 4,5:1 với **nhau** hoặc một heatmap gradient phải có từng ô liền nhau khác ≥3:1. Cần kiểm phần **text/graphical object thiết yếu với nền liền kề và ngữ cảnh thực tế**, đồng thời cung cấp cách đọc không dựa vào màu. Đừng khẳng định “đạt WCAG toàn trang” chỉ vì ba mã hex vượt một kiểm tra.

**Thực hành thận trọng:** với nhãn số nhỏ trên biểu đồ, đặt mục tiêu **≥4,5:1** cho chữ thông thường. Với đường dữ liệu hoặc marker thiết yếu, xem điều kiện tương phản **≥3:1 với nền** và dùng nét/ký hiệu đủ rõ.

### 8.3. Một số màu minh họa trên nền trắng

Bộ màu dưới đây cho **tỷ lệ xấp xỉ** khi đặt trực tiếp trên `#FFFFFF` theo công thức sRGB:

| Màu | Hex | Contrast với trắng (xấp xỉ) | Đánh giá với chữ thường |
|---|---|---:|---|
| Navy đậm | `#123B5D` | **11,61:1** | Vượt 4,5:1 |
| Teal đậm | `#006D77` | **6,08:1** | Vượt 4,5:1 |
| Tím đậm | `#663399` | **8,41:1** | Vượt 4,5:1 |
| Cam nâu | `#A64B00` | **5,79:1** | Vượt 4,5:1 |
| Xám chữ | `#4B5563` | **7,56:1** | Vượt 4,5:1 |
| Xám trung tính nhạt | `#E5E7EB` | **1,24:1** | **Không dùng làm chữ trên trắng** |

Nếu đặt chữ trắng **trên nền xám nhạt** `#E5E7EB`, contrast chỉ khoảng **1,24:1**, quá thấp cho nhãn quan trọng. Trên nền nhạt nên dùng chữ **navy/đen đậm**; còn màu nền sáng có thể dùng để làm **vùng không nổi bật**, không thay cho nhãn.

**Lưu ý:** các tỷ số này chỉ đúng cho **màu sRGB đặc và nền cụ thể**. Khi áp `alpha=0.35`, gradient, anti-aliasing, nền khác, dark mode hoặc xuất ảnh, độ tương phản thực có thể thay đổi. Phải kiểm **hình đã render**.

## 9. Tự kiểm contrast bằng Python

Để không đánh giá chỉ bằng mắt, ta viết hàm tính luminance và contrast ratio từ mã hex 6 chữ số. Công thức chuyển kênh sRGB về tuyến tính:

\[
c_{\mathrm{linear}}=
\begin{cases}
c/12.92, & c\le0.04045,\\
((c+0.055)/1.055)^{2.4}, & c>0.04045.
\end{cases}
\]

Trong đó \(c\) đã được chuẩn hóa về \([0,1]\). Relative luminance:

\[
L=0.2126R_{\mathrm{lin}}
+0.7152G_{\mathrm{lin}}
+0.0722B_{\mathrm{lin}}.
\]

### 9.1. Hàm kiểm tra màu hex

~~~python
def hex_to_rgb01(color: str):
    """Nhận #RRGGBB, trả tuple 3 kênh trong [0,1]."""
    value = color.lstrip("#")
    if len(value) != 6:
        raise ValueError("Chỉ hỗ trợ màu #RRGGBB")
    try:
        return tuple(
            int(value[i:i+2], 16)/255.0
            for i in (0, 2, 4)
        )
    except ValueError as exc:
        raise ValueError("Hex không hợp lệ") from exc


def relative_luminance(color: str) -> float:
    channels = hex_to_rgb01(color)
    linear = [
        c/12.92 if c <= 0.04045
        else ((c+0.055)/1.055)**2.4
        for c in channels
    ]
    return (
        0.2126*linear[0]
        + 0.7152*linear[1]
        + 0.0722*linear[2]
    )


def contrast_ratio(color_a: str, color_b: str) -> float:
    a = relative_luminance(color_a)
    b = relative_luminance(color_b)
    top, bottom = max(a, b), min(a, b)
    return (top+0.05)/(bottom+0.05)


WHITE = "#FFFFFF"
NAVY = "#123B5D"

for name, hex_color in CHANNEL_COLORS.items():
    ratio = contrast_ratio(hex_color, WHITE)
    print(name, hex_color, round(ratio, 2))
    assert ratio >= 4.5

assert contrast_ratio("#E5E7EB", WHITE) < 3
assert contrast_ratio(NAVY, WHITE) > 11
~~~

**Giới hạn hàm:** không kiểm hình ảnh có alpha transparency, bóng đổ, gradient, text anti-alias, ảnh nền, khoảng cách giữa đường, font quá nhỏ, đọc bằng trình đọc màn hình hoặc khả năng tương tác bằng bàn phím. Đây là **kiểm tra số học cho một cặp màu đặc**, không là chứng nhận khả năng tiếp cận.

### 9.2. Vì sao một màu vừa sáng vừa “đẹp” có thể không phù hợp cho text?

Màu pastel rất dễ được chọn để làm nền nhấn. Nhưng nếu chữ cũng sáng, contrast thấp. Hãy tách:

- **Fill/background:** có thể dùng màu nhẹ.
- **Chữ/nhãn:** màu đậm theo contrast.
- **Đường biên/marker:** kiểm riêng với nền xung quanh.
- **Trạng thái:** dùng chữ và biểu tượng, không chỉ tô nền.

Ví dụ nền ô thông tin `#DBEAFE` với chữ `#123B5D` thường rõ, nhưng **chữ trắng trên nền ấy** rất nhạt. Khi đổi từ light sang dark theme phải kiểm lại từng cặp.

## 10. Thiết kế cho người khó phân biệt màu

### 10.1. Color vision deficiency không có một dạng duy nhất

Một số người gặp khó khăn phân biệt các vùng **đỏ–lục**, một số dạng khác ảnh hưởng xanh–vàng hoặc khả năng cảm nhận màu nói chung. Không có palette nào đảm bảo phù hợp **mọi dạng thị giác trong mọi điều kiện**.

Đặc biệt nên tránh dùng:

- Đỏ và xanh lục **cùng độ sáng** để phân biệt hai nhóm mà không có chữ.
- Hai đường chỉ khác hue nhưng cùng nét và đè lên nhau.
- Màu nhạt trên nền trắng, đường mảnh, marker quá nhỏ.
- Một heatmap nhiều hue nhưng không có thang số.

### 10.2. Redundant encoding

Dùng ít nhất **một tín hiệu độc lập với màu** cho nội dung quan trọng:

| Loại chart | Tín hiệu thứ hai có thể dùng |
|---|---|
| Line | Nét liền/đứt/chấm, marker, nhãn cuối đường |
| Scatter | Marker tròn/vuông/tam giác, chú thích cụm |
| Bar | Nhãn danh mục và số, có thể hatch khi cần |
| Heatmap | Số in ô, legend, hatch + “NA” cho thiếu |
| Status | Chữ “Đạt/Cảnh báo/Chặn”, icon và vị trí |
| Chênh lệch | Dấu `+`/`−`, zero line, CI/threshold rõ |

**Đừng giải quyết mọi biểu đồ bằng cách tăng thêm quá nhiều mã.** Năm loại marker, năm loại nét và 12 màu có thể trở nên rối. Nếu nhóm quá nhiều, **small multiples** và nhãn trực tiếp thường tốt hơn.

### 10.3. Kiểm ảnh trắng đen và giả lập khiếm khuyết màu

Một quy trình kiểm thực tế:

1. Xuất biểu đồ ở kích thước người dùng sẽ xem.
2. Chuyển sang **grayscale** để xem các nhóm có còn phân biệt bằng nét, ký hiệu và nhãn không.
3. Dùng công cụ mô phỏng các dạng khó phân biệt màu nếu có.
4. Xem trên màn hình nhỏ và nền sáng/tối dự kiến.
5. Đọc **text/alt text/bảng số** mà không nhìn biểu đồ: ý chính còn nguyên không?
6. Nếu hệ thống cho phép, kiểm bằng công nghệ hỗ trợ và với người dùng thực.

**Giả lập CVD là công cụ hỗ trợ, không tương đương đánh giá bởi tất cả người có trải nghiệm thị giác khác nhau.** Không tuyên bố “chắc chắn thân thiện với người mù màu” chỉ vì ảnh mô phỏng trông ổn.

### 10.4. Hatch để phân biệt trạng thái

Hatching (kẻ sọc/chéo) có ích khi:

- Xuất **trắng đen**.
- Cần phân biệt **thiếu dữ liệu**.
- Hai nhóm gần màu nhau hoặc cùng dùng một màu trung tính.
- Thể hiện **trạng thái không chắc chắn/không áp dụng**.

Tuy nhiên, hatch quá dày trên hàng trăm ô nhỏ có thể gây nhiễu. Ưu tiên **NA** hoặc nhãn chữ, kết hợp hatch cho những ô quan trọng.

## 11. Tiếp cận không chỉ là màu: nhãn, chữ và bố cục

### 11.1. Cỡ chữ và độ rõ

Biểu đồ có legend 6 pt hoặc nhãn trục xoay 90° dày đặc có thể rất khó đọc, dù tỷ số tương phản đạt.

Cần kiểm:

- Chữ có đủ lớn ở **kích thước hiển thị thực**?
- Khi thu nhỏ từ slide sang điện thoại, nhãn có bị biến thành điểm mờ không?
- Tiêu đề có quá dài, legend có che dữ liệu không?
- Số có quá nhiều chữ số thập phân không cần thiết?
- Đơn vị có xuất hiện trong trục hoặc nhãn không?

Có thể để kích thước font của Matplotlib theo style thống nhất và kiểm qua ảnh đã export, không tin chỉ vào thiết lập `figsize` và `dpi`.

### 11.2. Nhãn trực tiếp giảm gánh nặng tìm legend

Nếu chỉ có ba đường, ghi `app`, `web`, `partner` ở gần điểm cuối giúp người đọc **ít phải đảo mắt** giữa legend và đường. Khi hai đường gặp nhau, nhãn vẫn cần được bố trí tránh chồng lấn. Nếu dùng leader line, màu và nét phải tương ứng đúng.

### 11.3. Không mã hóa thay đổi quan trọng bằng màu nhạt

Trong dashboard, một người có thể:

- Xem ngoài trời, độ sáng màn hình thấp.
- Sử dụng chế độ tăng tương phản.
- In giấy đen trắng.
- Không nhìn rõ một nhóm màu.
- Dùng trình đọc màn hình, không thể “đọc” hue.

Vì thế trạng thái **“tăng lỗi thanh toán vượt biên”** nên có **chữ rõ, số, đơn vị, mức ngưỡng, dấu hiệu cảnh báo**. Một nền hồng nhạt không đủ để truyền tải tính nghiêm trọng.

## 12. Accessibility cho trình đọc màn hình và tài liệu xuất bản

### 12.1. Alt text không phải chỉ ghi “biểu đồ”

Alt text tốt cần trả lời:

- Đây là **loại biểu đồ** gì?
- **Dữ liệu gì**, đơn vị và thời gian nào?
- **Mức nổi bật** hoặc so sánh quan trọng là gì?
- Nếu thông tin không thể tóm bằng một câu, **bảng dữ liệu/mô tả dài** ở đâu?

Alt text không cần liệt kê toàn bộ 24 số khi đã có **bảng truy cập được** ngay cạnh. Ngược lại, alt text “bar chart với màu xanh, tím, cam” gần như vô ích vì chỉ tả hình thức.

### 12.2. Ví dụ alt text cho biểu đồ tổng theo kênh

> **Biểu đồ thanh ngang** cho số đơn được xác nhận theo kênh trong 8 tuần giả định từ 05/10 đến 23/11/2026. App có **487 đơn**, web **366 đơn**, đối tác **192 đơn**, tổng **1.045 đơn**. Đây là số lượng mô tả; không có mẫu số truy cập để so tỷ lệ chuyển đổi hay kết luận nhân quả.

Câu này cung cấp **loại hình, đơn vị, kỳ, mức quan trọng và giới hạn**. Nó không nói màu nào là app vì người dùng không cần nhận biết màu để biết con số.

### 12.3. Ví dụ alt text cho biểu đồ xu hướng

> **Biểu đồ đường** số đơn xác nhận/tuần của ba kênh trong 8 tuần giả định. App tăng từ **52 lên 71**, web từ **42 lên 50**, đối tác từ **22 lên 27**. Tổng ba kênh tăng từ **116 lên 148 đơn/tuần**, nhưng có tuần giảm so với tuần liền trước. Không có dữ liệu để quy tăng trưởng cho một thay đổi sản phẩm cụ thể.

Nếu cần người nghe **đọc chính xác mọi tuần**, cung cấp bảng số tại mục 4 thay vì cố ép toàn bộ vào một đoạn alt text rất dài.

### 12.4. Bảng dữ liệu tương đương

Trong báo cáo web:

- Dùng bảng thật với **tiêu đề cột/hàng**, không chỉ chụp ảnh của bảng.
- Có thứ tự đọc hợp lý; không ép trình đọc màn hình đi qua hàng chục cell rỗng không giải thích.
- Có chú thích đơn vị, nguồn và phạm vi.
- Nếu chart tương tác, dữ liệu quan trọng cũng phải có **phương án không cần chuột/hover**.
- Có thể cung cấp tệp CSV hoặc bảng gọn khi người xem cần tự lọc và kiểm.

Trong PDF/slide tĩnh, cần chú ý **tagging/reading order/alternative text** của hệ thống tạo tài liệu. Xuất một biểu đồ đẹp thành ảnh PNG **không tự tạo cấu trúc semantic** cho trình đọc màn hình.

### 12.5. Tooltip và keyboard

Một dashboard tương tác có thể cung cấp thông tin bằng tooltip khi hover, nhưng người dùng bàn phím hoặc màn hình chạm có thể không truy cập được. Cần kiểm:

- Có thể **focus** vào điểm/nhóm bằng bàn phím, hoặc có bảng dữ liệu tương đương?
- Tooltip xuất hiện khi focus và có nội dung có thể đọc?
- Focus indicator có nhìn rõ, không chỉ đổi màu mờ?
- Người dùng có thể tắt/chọn nhóm mà không cần khả năng nhận diện hue?
- Thông tin có tồn tại khi không hover hoặc khi xuất PDF?

Những điều này là **yêu cầu tương tác/accessibility của sản phẩm**, không được kiểm chứng chỉ bằng palette Matplotlib.

## 13. Màu trong A/B test, guardrail và biểu đồ bất định

### 13.1. Không tô màu chỉ theo p-value

Một A/B test có thể có:

- Primary uplift **+1,5 điểm phần trăm**, nhưng CI rất rộng.
- Guardrail lỗi tăng **+0,4 điểm**, cần xem biên rủi ro.
- Kết quả chưa đủ thời gian trưởng thành.

Không nên tô tất cả metric có `p<0.05` thành xanh rồi gọi chúng là “tốt”: một lỗi thanh toán tăng đáng kể là **đáng lo**, không phải chiến thắng.

### 13.2. Forest/dot-and-whisker plot nên có gì?

Với nhiều ước lượng cùng **đơn vị chênh lệch**:

- **Chấm** = ước lượng điểm.
- **Đường ngang** = CI/uncertainty interval đúng phương pháp.
- **Đường dọc 0** = không khác biệt.
- **Vùng ngưỡng** = biên MDE/guardrail nếu có căn cứ và đã chốt.
- **Nhãn chữ** = metric, `n`, đơn vị, kết luận có điều kiện.
- **Màu trạng thái** = phụ trợ cho chữ và vị trí.

**Không tô vùng CI thành màu “đạt” nếu CI vẫn cắt qua biên rủi ro**. Biểu đồ dễ nhìn có thể che mức bất định nếu người phân tích chỉ nhấn màu của ước lượng điểm.

### 13.3. Tách dấu, mục tiêu và severity

Nếu metric tăng là **tốt** (conversion) thì `+1 pp` có thể có lợi. Nếu metric tăng là **xấu** (error rate) thì `+1 pp` là rủi ro. Nếu metric giảm có thể làm **xấu** (retention), hãy chú thích chiều.

Một scorecard tối thiểu:

| Metric | B−A | Chiều mong muốn | Trạng thái mô tả |
|---|---:|---|---|
| Tỷ lệ xác nhận | +1,5 pp | Tăng | Cải thiện ở ước lượng điểm |
| Tỷ lệ lỗi | +0,4 pp | Giảm | Bất lợi ở ước lượng điểm |
| Tỷ lệ hủy | −0,3 pp | Giảm | Cải thiện ở ước lượng điểm |

Không có CI và ngưỡng, **chưa thể đánh giá đạt điều kiện rollout**. Màu thông báo “đạt” chỉ hợp lý khi **quy tắc quyết định** được định nghĩa rõ; màu không được thay kiểm định thống kê.

## 14. Bảng màu và sự nhất quán trong cả báo cáo

### 14.1. Ưu tiên ít màu có nhiệm vụ rõ

Một báo cáo với bốn trang không cần bốn bảng màu hoàn toàn khác nhau.

Gợi ý cấu trúc:

- **Base:** nền trắng hoặc rất nhạt, chữ navy/xám đậm, lưới nhẹ.
- **Danh mục:** mapping app/web/partner cố định.
- **Sequential:** một palette dùng cho định lượng không âm.
- **Diverging:** một palette có trung tâm 0 cho các hiệu số cùng đơn vị.
- **Status:** mapping “cải thiện”, “bất lợi”, “chưa đủ dữ liệu”, kèm chữ.
- **Missing:** luôn dùng `NA`/hatch không lẫn với 0.

Không nhất thiết mọi hình đều phải có ba màu thương hiệu: một **bar chart đơn** có thể dùng một màu trung tính cho tất cả cột, còn **nhấn** một cột chỉ khi câu hỏi có lý do để nhấn.

### 14.2. Màu thương hiệu và khả năng tiếp cận

Màu thương hiệu đôi khi sáng trên nền trắng. Có thể:

- Dùng màu thương hiệu làm **accent nhỏ** nếu không mang thông tin quan trọng.
- Chọn phiên bản **đậm hơn** cho chữ và đường đồ thị.
- Dùng màu nền nhạt + chữ đậm trong callout có thông tin.
- Giữ logo/identity theo quy định nhưng không áp một màu sáng cho mọi nhãn số.

Điều quan trọng là **khả năng đọc** và **ý nghĩa dữ liệu**, không phải dùng toàn bộ màu thương hiệu trong mỗi chart.

### 14.3. Theme sáng và tối

Chuyển sang dark mode không thể chỉ đổi nền trắng thành `#111111` rồi giữ nguyên tất cả nhãn và đường. Một màu đậm có thể **tương phản kém** trên nền tối; cần bảng màu cho dark theme và kiểm lại.

Với Matplotlib, một cách tiếp cận:

1. Xác định trước **background, foreground, grid, text và categorical palette** theo theme.
2. Tính contrast các cặp màu chính.
3. Render và kiểm hình thật; không suy từ chỉ tên màu “blue/orange”.
4. Giữ **mapping ý nghĩa danh mục** nhất quán nhưng cho phép điều chỉnh lightness để dễ nhìn.
5. Kiểm export PNG, SVG/PDF hoặc slide có giữ đúng màu và text không.

Không giả định màu đạt contrast trong light theme cũng đạt trong dark theme.

## 15. Kiểm thử trên bản xuất thực tế

### 15.1. Thử trên cả màu và không màu

Trước khi gửi một hình tới người ra quyết định:

1. **Render thật** ở kích thước màn hình/mẫu slide dự định.
2. Kiểm **màu chữ/nền**, marker, đường, điểm 0 và chú thích.
3. Xem ở **grayscale** hoặc in đen trắng.
4. Kiểm giả lập các kiểu khó phân biệt màu nếu có công cụ.
5. Thu nhỏ hình như khi xem trên điện thoại; xem legend và nhãn còn đọc được không.
6. Đọc **alt text và bảng số** mà không nhìn hình.
7. Với dashboard, thử **tab/keyboard/focus**, không chỉ chuột.
8. Kiểm có cặp metric nào bị tô cùng màu nhưng **ý nghĩa ngược nhau** không.
9. Xác minh dữ liệu/đơn vị/mốc thời gian **không đổi** khi đổi layout.
10. Ghi nhận **bằng chứng kiểm thử** và những giới hạn chưa khắc phục.

### 15.2. Grayscale kiểm được gì, không kiểm được gì?

Grayscale giúp phát hiện đường chỉ khác hue mà cùng độ sáng; nhưng:

- Không mô phỏng đầy đủ mọi dạng color vision deficiency.
- Không phát hiện lỗi đọc bằng trình đọc màn hình.
- Không cho biết keyboard focus hoạt động.
- Không bảo đảm font nhỏ nhìn rõ khi phóng to.
- Không kiểm đủ ngưỡng contrast của text nếu chỉ xem ảnh bằng mắt.

Đây là **một bước trong QA**, không phải xác nhận đầy đủ accessibility.

### 15.3. Công thức kiểm thử bằng câu hỏi

Hỏi người chưa xem dữ liệu trước đó:

- “Bạn có đọc được kênh app ở cả bar và line mà **không nhìn legend** không?”
- “Bạn biết ô nào thiếu log khác với 0 không?”
- “Bạn có thể nói rõ số đơn tuần cuối và chênh so tuần đầu không?”
- “Bạn hiểu chấm bên phải 0 biểu thị **tăng**, nhưng không tự hiểu đó là **tốt** chứ?”
- “Nếu không nhìn màu, bạn biết đâu là trạng thái bất lợi không?”

Nếu người xem trả lời sai, vấn đề có thể nằm ở **cách mã hóa, nhãn, thứ tự, câu chữ hoặc độ tương phản**, không chỉ ở lựa chọn màu.

## 16. Các lỗi thiết kế màu thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Thay màu kênh giữa các hình | Người xem phải học lại, dễ gán sai nhóm | Mapping danh mục tường minh, kiểm toàn báo cáo |
| Chỉ dùng đỏ/xanh lục phân biệt A/B | Một số người không đọc được nhóm | Dùng nhãn, marker/nét/hatch, màu dễ phân biệt hơn |
| Chữ trắng trên nền pastel | Khó đọc dù hình “sáng” | Chọn chữ đậm đạt contrast |
| Màu xám nhạt để báo thiếu log và 0 | Missing bị đọc thành 0 | `NA`, hatch riêng, ghi chú |
| Rainbow/jet cho số đơn | Gợi ranh giới giả, không tuần tự perceptual | Sequential phù hợp, colorbar có tick |
| Diverging cho số đếm toàn dương không có mốc trung tâm | Ám chỉ ngưỡng không tồn tại | Sequential từ 0 |
| Lấy midpoint theo median mà gọi là 0 | Chênh lệch âm/dương bị hiểu sai | Dùng `vcenter=0` khi 0 có nghĩa |
| Giữ mỗi màu để biểu diễn hàng chục kênh | Legend khó đọc và nhóm khó phân biệt | Small multiples, lọc minh bạch, nhãn |
| “Xanh = tăng” trong mọi metric | Lỗi tăng cũng thành tốt | Mã hóa status theo hướng metric |
| Tô p-value nhỏ thành “tốt” | Ý nghĩa thống kê bị nhầm với lợi ích | Báo hiệu ứng, CI, guardrail và ngưỡng |
| Dùng màu quá đậm khắp dashboard | Không còn thứ tự thị giác | Trung tính cho bối cảnh, màu nhấn có lý do |
| Chỉ tô status không in chữ | Người mù màu/screen reader mất thông tin | “Đạt/Cảnh báo/Chặn” bằng text |
| Heatmap không có colorbar | Không biết màu tương ứng số nào | Legend/tick/đơn vị rõ |
| Mỗi panel tự scale màu mà không ghi | Hai giá trị bằng nhau hiện màu khác nhau | Cố định norm hoặc chú thích phạm vi |
| Marker nhỏ, đường mảnh và gần màu nền | Không thấy dữ liệu | Tăng kích thước/nét, kiểm contrast |
| Bar nổi bật nhưng trục bị cắt gốc | Phóng đại chênh lệch | Bar từ 0 hoặc dot plot đúng nhãn |
| Ẩn subgroup ít người dưới cùng một màu | Rủi ro của nhóm hiếm bị mất | Có bảng n/nhóm, xem CI và nguyên tắc bảo mật |
| Tooltip chỉ trên hover | Người dùng bàn phím/chạm không đọc được | Focus/keyboard hoặc bảng tương đương |
| Alt text “hình có ba đường nhiều màu” | Không truyền dữ liệu | Tóm loại hình, số/đơn vị, xu hướng, giới hạn |
| Chỉ chạy script kiểm hex và tuyên bố “đạt WCAG” | Bỏ font, render, tương tác, reading order | Kiểm thành phẩm trong môi trường sử dụng |
| Dùng một palette cho mọi theme | Dark mode có thể thiếu contrast | Palette riêng theo nền và kiểm lại |
| Gắn 0 màu “tốt” ở metric lỗi hiếm | 0 quan sát không chứng minh không rủi ro | Nêu n, khoảng bất định, guardrail |

## 17. Quy trình thiết kế và bàn giao một biểu đồ có thể tiếp cận

### Bước 1 — Chốt câu hỏi và đối tượng

Ví dụ: “Trong tám tuần giả định, kênh nào có **tổng số đơn được xác nhận nhiều nhất**?” Không đổi từ tổng đơn sang conversion rate khi thiếu mẫu số.

### Bước 2 — Phân loại biến màu

Với `channel`, chọn màu **categorical**. Với `confirmed_bookings`, chọn **sequential**. Với `delta_pp`, chọn **diverging** nếu tâm 0 có nghĩa, hoặc mã status **tốt/xấu** riêng.

### Bước 3 — Kiểm dữ liệu trước khi vẽ

Xác minh **grain, khóa duy nhất, đơn vị, thời gian, missing và tổng đối soát**. Với ví dụ chính, kỳ vọng **24 hàng, 8 tuần, 3 kênh, 1.045 đơn**.

### Bước 4 — Định nghĩa mapping có kiểm soát

Dùng dictionary cho category, ngưỡng rõ cho status, `norm` và colorbar rõ cho quantitative. Không để thư viện tự đảo thứ tự màu khi thiếu nhóm.

### Bước 5 — Thêm ít nhất một mã hóa không màu

Nhãn, marker, nét, hatch, số hoặc đường 0. Người không thấy màu vẫn đọc được kết luận chính.

### Bước 6 — Kiểm tương phản

Dùng công thức hoặc công cụ để kiểm **text vs nền**, phần đồ họa thiết yếu vs nền, và trạng thái tương tác nếu có. Kiểm **ảnh thực tế**, không chỉ mã hex.

### Bước 7 — Viết mô tả thay thế và bảng giá trị

Alt text tóm tắt thông điệp; bảng số giúp truy xuất chính xác các giá trị. Đừng yêu cầu người dùng “hãy nhìn vùng màu xanh bên phải”.

### Bước 8 — Kiểm nhiều môi trường hiển thị

Màn hình nhỏ, phóng to, grayscale, dark/light theme, slide/PDF, bàn phím và trình đọc màn hình khi có thể. Ghi kết quả và sửa nếu thông điệp bị mất.

### Bước 9 — Chốt giới hạn suy luận

Biểu đồ màu đẹp không biến so sánh mô tả thành **kiểm định, dự báo hay ước lượng nhân quả**. Nêu rõ thời gian, đơn vị, bộ dữ liệu và giả định.

## 18. Bài tập thực hành

### Đề bài

Sử dụng **bảng mô phỏng 24 dòng** tại mục 4 và **ví dụ ba metric B−A độc lập** tại mục 7. Không cần tải dữ liệu ngoài, không được suy số liệu mô phỏng thành chỉ số thực. Các câu hỏi về code dùng pandas/Matplotlib và hàm contrast tại mục 9.

1. Với câu hỏi “kênh nào có nhiều đơn xác nhận nhất?”, màu phải mã hóa **category** hay **quantitative**? Chọn hình nào ngoài màu?
2. Tính tổng đơn app, web, partner và toàn bộ 8 tuần. Nếu màu bị tắt, hình vẫn cần cung cấp thông tin nào?
3. Tính tỷ trọng đơn của app trong 1.045 đơn, giải thích vì sao đây **không phải tỷ lệ chuyển đổi theo user**.
4. Vì sao cùng một kênh không nên đổi màu từ bar chart sang line chart nếu hai hình nằm trong cùng báo cáo?
5. Dựng biểu đồ line theo tuần với nét liền/dashed/dotted và marker tròn/vuông/tam giác. Nếu in xám, còn phân biệt được nhóm không?
6. Với heatmap số đơn 21–71, chọn **sequential** hay **diverging**? Có cần colorbar không?
7. Nếu panel A tự scale 0–50 và panel B scale 0–80, tại sao không thể so độ đậm trực tiếp?
8. Ô `partner` tuần 09/11 bị mất log. Có thể tô bằng màu của giá trị 0 không? Hãy nêu ba tín hiệu khác cho missing.
9. Nêu khác biệt giữa `0` đơn và `NaN` trong báo cáo.
10. Với ví dụ `B−A` gồm `+1,5 pp` xác nhận, `+0,4 pp` lỗi, `−0,3 pp` hủy, metric nào cải thiện ở ước lượng điểm?
11. Vì sao một điểm ở phía dương trục chênh lệch không được tự tô màu “thắng”?
12. Màu có contrast `1,24:1` với trắng có phù hợp làm **chữ thông thường trên nền trắng** không? Vì sao?
13. Nhắc lại các ngưỡng tương phản thường dùng cho **chữ thường**, **chữ lớn** và **đồ họa thiết yếu** ở WCAG mức AA, cùng một giới hạn của việc dùng con số đó.
14. Viết Python kiểm `contrast_ratio("#006D77", "#FFFFFF")`. Giá trị xấp xỉ bao nhiêu?
15. Nếu dùng marker riêng và nhãn cho ba đường, đó là chiến lược accessibility nào?
16. Kể ba cách khác nhau để kiểm một hình có thể đọc khi người xem không phân biệt màu tốt.
17. Vì sao **alt text** chỉ nói “biểu đồ có ba đường nhiều màu” là không đủ?
18. Viết alt text 2–4 câu cho chart tổng đơn theo kênh, gồm **kỳ, đơn vị, ba số tổng và giới hạn suy luận**.
19. Một dashboard chỉ có tooltip khi rê chuột. Người dùng bàn phím có nguy cơ gì và cần phương án nào?
20. Với scorecard A/B, vì sao không thể lấy màu `p<0.05` làm quyết định “tốt” khi guardrail là tỷ lệ lỗi?
21. Nêu hai điểm cần kiểm khi chuyển palette từ light mode sang dark mode.
22. Xây một **color encoding contract** cho biểu đồ chênh lệch doanh thu thực tế so mục tiêu theo hub, có mốc 0, legend, alt text, số liệu thiếu và rule kiểm tương phản.
23. Nêu một trường hợp **màu rất khác nhau vẫn không đủ** để truy cập thông tin trong hình.
24. Viết đoạn kết luận 4–6 câu cho bản báo cáo mô phỏng: mô tả tổng đơn ba kênh, thay đổi tuần đầu/cuối, quy tắc màu, ít nhất một biện pháp không màu và cảnh báo không suy nhân quả.

### Gợi ý tự đối chiếu

1. `channel` là biến **categorical**; dùng bar/barh với **tên kênh và số trên cột**, không chỉ màu.
2. App **487**, web **366**, partner **192**, tổng **1.045**. Hình cần nhãn và số/đơn vị, hoặc bảng thay thế.
3. `487/1045≈46,60%` tỷ trọng **số đơn** trong bảng mô phỏng; không biết mẫu số user để tính conversion.
4. Đổi màu làm ánh xạ group→color không ổn định, người xem dễ gán sai ý nghĩa khi đi qua các trang.
5. Có thể phân biệt bằng **nét liền + tròn**, **nét đứt + vuông**, **nét chấm + tam giác**, kèm legend/nhãn; cần kiểm bản render thật.
6. **Sequential** cho lượng đơn không âm; cần colorbar, nhãn đơn/tuần, và thang cố định nếu so panel.
7. Cùng giá trị số có thể ra màu khác do `norm` khác nhau; cần thống nhất `vmin/vmax` hoặc ghi rõ thang riêng.
8. **Không.** Dùng `NA`, hatch/chéo, nền trung tính riêng và chú thích “không phải 0”.
9. `0` là **đã đo, không có đơn**; `NaN` là **chưa biết/không có dữ liệu đủ tin**. Hành động vận hành có thể khác nhau.
10. Xác nhận **+1,5 pp** và hủy **−0,3 pp** là cải thiện điểm ước lượng; lỗi **+0,4 pp** là bất lợi. Chưa có CI để kết luận chắc chắn.
11. Dấu `+` chỉ nói B lớn hơn A; với lỗi/chi phí tăng thì có thể xấu. Cần `higher_is_better` hoặc định nghĩa metric.
12. **Không.** Chữ thường thường cần contrast **≥4,5:1**, còn 1,24:1 rất thấp.
13. Chữ thường **≥4,5:1**, chữ lớn **≥3:1**, đồ họa thiết yếu **≥3:1** với màu liền kề thích hợp theo điều kiện tiêu chí. Ngưỡng không tự đánh giá font, tương tác, alt text, reading order hay mọi gradient.
14. Khoảng **6,08:1** theo sRGB cho teal `#006D77` trên trắng `#FFFFFF`.
15. **Redundant encoding**: tín hiệu nhận diện bằng kiểu đường/shape/text chứ không chỉ hue.
16. Ví dụ: grayscale, mô phỏng CVD, kiểm kích thước điện thoại, xem bằng screen reader/alt text, nhờ người dùng thực đọc hình.
17. Không nêu **đại lượng, đơn vị, phạm vi hay xu hướng**; người không thấy ảnh không tiếp nhận được nội dung.
18. Ví dụ: “Biểu đồ thanh ngang số đơn xác nhận theo kênh trong 8 tuần giả định từ 05/10 tới 23/11/2026. App 487, web 366, partner 192, tổng 1.045 đơn. Đây là so sánh số đếm, không có dữ liệu để suy tỷ lệ chuyển đổi hoặc tác động nhân quả.”
19. Hover không nhất thiết dùng được bằng bàn phím; thêm focus/keyboard interaction và bảng số tương đương có thể truy cập.
20. Một lỗi tăng có thể vừa **có ý nghĩa thống kê** vừa **bất lợi**; màu trạng thái phải dựa trên quy tắc guardrail, biên rủi ro và chiều metric.
21. Kiểm **contrast của text/đường với nền tối** và phân biệt giữa nhóm khi màu đã đổi lightness; còn cần xem marker/legend, không chỉ mã hex.
22. Chọn thang **diverging centered at 0** (chênh thực tế−mục tiêu), dải hai phía có căn cứ; ghi số và dấu `+`/`−`, colorbar đơn vị tiền, `NA`/hatch cho missing, alt text tóm hub cao/thấp, kiểm contrast bản render.
23. Ví dụ biểu đồ có màu rõ nhưng chỉ xuất ảnh PNG không có **alt text/bảng dữ liệu**, người dùng screen reader vẫn không lấy được số.
24. Ví dụ: “Trong 8 tuần dữ liệu giả định, app có **487** đơn xác nhận, web **366**, đối tác **192**, tổng **1.045**. Tổng ba kênh tăng từ **116** đơn ở tuần đầu lên **148** ở tuần cuối, tương đương **+32 đơn/tuần**. Các kênh giữ mapping màu riêng, đồng thời có **nét/marker và nhãn trực tiếp** để người xem không phụ thuộc màu. Biểu đồ cần kèm bảng số hoặc alt text, và ô thiếu log phải hiện **NA** chứ không thành 0. Đây là mô tả số đếm; không chứng minh kênh nào gây tăng trưởng.”

## 19. Checklist trước khi công bố biểu đồ dùng màu

- [ ] Đã định nghĩa **câu hỏi, grain, metric, đơn vị và thời gian**.
- [ ] Màu được chọn theo **category/sequential/diverging/status**, không tùy ý.
- [ ] Tên và vai trò màu được ghi trong **color encoding contract**.
- [ ] Nhóm danh mục giữ màu nhất quán giữa các hình cần so.
- [ ] Màu không tự gợi thứ hạng nếu dữ liệu chỉ là category.
- [ ] Thang sequential có thứ tự sáng/tối dễ đọc, colorbar và đơn vị.
- [ ] Thang diverging chỉ dùng khi có **mốc trung tính có ý nghĩa**.
- [ ] Không nhầm **dấu tăng** với **tốt/xấu** của metric.
- [ ] Dữ liệu **thiếu (NA)** phân biệt được với **giá trị 0**.
- [ ] Mọi tín hiệu quan trọng có **chữ, vị trí, marker, nét hoặc hatch** bên cạnh màu.
- [ ] Không chỉ dùng cặp đỏ/xanh lục để phân biệt trạng thái.
- [ ] Có legend hoặc nhãn trực tiếp dễ hiểu, không buộc người dùng ghi nhớ hue.
- [ ] Text/nhãn thường được kiểm tương phản phù hợp với nền.
- [ ] Các thành phần đồ họa **thiết yếu** được kiểm contrast theo ngữ cảnh.
- [ ] Đã kiểm **font-size, nét, marker, vị trí nhãn** ở kích thước hiển thị thực.
- [ ] Không dùng rainbow/jet mặc định nếu nó gây thứ tự cảm nhận sai.
- [ ] Không dùng thang màu khác nhau ở những panel cần so trực tiếp mà không giải thích.
- [ ] Có bảng số/đường tick đủ để hiểu giá trị, không chỉ dải màu.
- [ ] Đã thử **grayscale** hoặc in đen trắng.
- [ ] Đã thử mô phỏng khó phân biệt màu khi có điều kiện.
- [ ] Đã xem biểu đồ trên **màn hình nhỏ, light/dark mode** phù hợp.
- [ ] Với chart tương tác, có phương án bàn phím/focus hoặc bảng dữ liệu tương đương.
- [ ] Có **alt text/mô tả dài** nói rõ số, đơn vị, mốc thời gian và giới hạn.
- [ ] Tài liệu xuất PDF/slide/web có **reading order/semantic structure** phù hợp.
- [ ] Không kết luận “đã đạt WCAG” chỉ vì một phép tính hai mã hex.
- [ ] Không dùng màu để che nhóm ít dữ liệu, biến động bất lợi hoặc uncertainty.
- [ ] Không dùng hiệu ứng thống kê hay color status thay cho quyết định guardrail có căn cứ.
- [ ] Người không thấy màu vẫn có thể trả lời câu hỏi chính từ nhãn và dữ liệu.
- [ ] Đã nêu dữ liệu bài là **mô phỏng**, không phải số liệu sản phẩm thực tế.
- [ ] Kết luận tách mô tả, liên hệ, dự báo và nhân quả đúng mức bằng chứng.

**Ghi nhớ:** màu tốt **giúp người xem hiểu dữ liệu**, chứ không buộc người xem phải nhận ra một sắc hue để đọc. Hãy dùng màu **danh mục** khi phân biệt nhóm, **tuần tự** khi biểu diễn mức thấp–cao, **phân kỳ** khi có mốc trung tính, và **trạng thái** khi có quy tắc quyết định rõ. Bảo đảm ý nghĩa còn đọc được qua **nhãn, hình dạng, nét, vị trí, độ tương phản, bảng số và mô tả thay thế**. Một hình vừa rõ vừa có thể tiếp cận mới đủ tin cậy để hỗ trợ phân tích và khuyến nghị kinh doanh.
