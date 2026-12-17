# Xuất biểu đồ có chất lượng và tái tạo được bằng mã

> **Chương:** Trực quan hóa dữ liệu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** thiết kế một biểu đồ đúng chỉ số và đối tượng; tạo lại cùng biểu đồ từ dữ liệu, mã và môi trường xác định; lựa chọn đúng định dạng PNG, SVG hoặc PDF, kích thước và độ phân giải; kiểm tra chữ, màu, trục, chú thích, tính dễ đọc và tính tiếp cận; lưu dấu nguồn dữ liệu, phiên bản mã và tiêu chuẩn nghiệm thu trước khi chia sẻ.

## 1. Biểu đồ tốt phải đúng, đọc được và tái tạo được

Một nhóm phân tích muốn báo cáo **tỷ lệ hoàn tất thanh toán theo tuần và thiết bị**. Trong buổi họp, họ cần nhìn biểu đồ để biết Mobile và Desktop đang thay đổi ra sao. Trong báo cáo PDF, biểu đồ cần đủ nét; trong slide trình chiếu, chữ không quá nhỏ; trong pipeline dữ liệu, nếu chạy lại với cùng đầu vào và phiên bản thư viện, người khác phải tái tạo được **cùng con số và cùng ý nghĩa trực quan**.

Một ảnh chụp màn hình từ notebook có thể trông đúng nhưng dễ mắc các vấn đề:

- Trục bị cắt hoặc đơn vị tỷ lệ không rõ, khiến mức thay đổi trông lớn hơn thực tế.
- Đường được tính từ **trung bình các tỷ lệ** thay vì **tổng tử số chia tổng mẫu số**.
- Legend và màu khó phân biệt khi in trắng đen.
- Chữ mờ khi dán vào slide hoặc vỡ bố cục khi đưa vào tài liệu.
- Không biết dữ liệu lấy từ đâu, mã nào tạo ra ảnh, đang dùng phiên bản thư viện nào.
- Khi chạy lại một tháng sau, đường màu, font, thứ tự nhóm hoặc tên file đã thay đổi mà không ai để ý.

Vì vậy cần tách **bốn tầng chất lượng**:

| Tầng | Câu hỏi kiểm tra | Ví dụ trong bài |
|:--|:--|:--|
| **Đúng dữ liệu** | Chỉ số, mẫu số, grain, kỳ đo có nhất quán? | `completed_sessions/sessions` theo tuần và thiết bị. |
| **Đúng thông điệp** | Loại biểu đồ và thang đo có giúp trả lời câu hỏi? | Đồ thị đường theo thời gian cho hai nhóm, không gán quan hệ nhân quả. |
| **Đúng kỹ thuật xuất** | File có mở được, đủ kích thước/độ nét và font hiển thị? | PNG 2.400×1.350 px ở 8×4,5 inch, 300 dpi; SVG/PDF cho vector. |
| **Tái tạo được** | Có dữ liệu, mã, công thức, môi trường và thông tin xuất? | Bảng đầu vào, phiên bản thư viện, tên file, hàm dựng biểu đồ, kiểm tra tự động. |

**Đích của bài không phải “làm hình đẹp nhất”, mà là tạo một hình đáng tin để ra quyết định.** Thẩm mỹ chỉ hữu ích khi **không che mất thông tin** và khi người nhận có thể xác minh kết luận.

## 2. Ví dụ xuyên suốt: dữ liệu chuyển đổi bốn tuần

**Dữ liệu dưới đây là giả định phục vụ học tập, không phải số liệu của một công ty thật.**

Giả sử mỗi lượt bắt đầu thanh toán được ghi đúng một lần trong thiết bị tương ứng. Biến `sessions` là **số lượt bắt đầu thanh toán đủ điều kiện** của tuần; `completed` là **số lượt hoàn tất hợp lệ từ các lượt đó** trong cửa sổ đo đã chốt. Mỗi lượt chỉ nằm trong một nhóm tuần–thiết bị. Không dùng dữ liệu trùng lượt, không đếm nhiều trạng thái của cùng đơn, không có dữ liệu chưa chín trong ví dụ.

| Tuần bắt đầu (thứ Hai) | Thiết bị | Lượt đủ điều kiện `sessions` | Lượt hoàn tất `completed` | Tỷ lệ `completed/sessions` |
|:--|:--|--:|--:|--:|
| 2026-11-02 | **Mobile** | **2.000** | **180** | **9,00%** |
| 2026-11-02 | **Desktop** | **1.000** | **130** | **13,00%** |
| 2026-11-09 | Mobile | **2.200** | **220** | **10,00%** |
| 2026-11-09 | Desktop | **1.100** | **154** | **14,00%** |
| 2026-11-16 | Mobile | **2.400** | **264** | **11,00%** |
| 2026-11-16 | Desktop | **1.200** | **180** | **15,00%** |
| 2026-11-23 | Mobile | **2.600** | **312** | **12,00%** |
| 2026-11-23 | Desktop | **1.300** | **208** | **16,00%** |

**Hợp đồng tính chỉ số**:

\[
\text{Conversion rate}_{w,d}
=\frac{\text{completed}_{w,d}}{\text{sessions}_{w,d}},
\]

với `w` là tuần bắt đầu, `d` là thiết bị. Đây là **tỷ lệ theo lượt**, không phải “tỷ lệ khách hàng duy nhất”. Nếu cùng người có nhiều lượt trong nhiều tuần, chúng có thể phụ thuộc về hành vi; biểu đồ mô tả không được coi là một kiểm định nhân quả theo người.

### 2.1. Đối soát trước khi vẽ

```text
Mobile:
  sessions = 2.000 + 2.200 + 2.400 + 2.600 = 9.200.
  completed = 180 + 220 + 264 + 312 = 976.
  tỷ lệ toàn kỳ = 976/9.200 ≈ 10,61%.

Desktop:
  sessions = 1.000 + 1.100 + 1.200 + 1.300 = 4.600.
  completed = 130 + 154 + 180 + 208 = 672.
  tỷ lệ toàn kỳ = 672/4.600 ≈ 14,61%.

Tổng:
  sessions = 9.200 + 4.600 = 13.800.
  completed = 976 + 672 = 1.648.
  tỷ lệ chung = 1.648/13.800 ≈ 11,94%.
```

Theo từng tuần, khi gộp Mobile và Desktop **đúng theo mẫu số**:

| Tuần | Tổng lượt | Tổng hoàn tất | Tỷ lệ chung |
|:--|--:|--:|--:|
| 02/11 | **3.000** | **310** | **10,33%** |
| 09/11 | **3.300** | **374** | **11,33%** |
| 16/11 | **3.600** | **444** | **12,33%** |
| 23/11 | **3.900** | **520** | **13,33%** |

**Cạm bẫy về mẫu số:** tỷ lệ toàn kỳ phải tính `1.648/13.800`, không dùng trung bình đơn giản của bốn tỷ lệ tuần rồi gọi là tỷ lệ chung. Các tuần có lượng lượt khác nhau; tỷ lệ gộp phải **có trọng số theo số lượt**.

### 2.2. Thông điệp thống kê được phép nói

- Mobile tăng **9% → 12%**, tức **+3 điểm phần trăm (pp)** giữa tuần đầu và tuần cuối.
- Desktop tăng **13% → 16%**, cũng **+3 pp** giữa tuần đầu và tuần cuối.
- Desktop cao hơn Mobile **4 pp ở từng tuần** trong bộ dữ liệu học tập.
- Tỷ lệ chung tăng từ khoảng **10,33% → 13,33%** theo tuần.

**Không được kết luận** “thay đổi thiết kế đã gây ra +3 pp” chỉ từ biểu đồ mô tả: không có thiết kế ngẫu nhiên, đối chứng, kiểm soát mùa vụ hoặc phân tích nhân quả. Đồ thị giúp phát hiện xu hướng, nhưng **không tự xác định nguyên nhân**.

## 3. Thiết kế biểu đồ trước khi viết lệnh xuất

### 3.1. Viết một “hợp đồng biểu đồ”

| Thuộc tính | Quyết định cho ví dụ |
|:--|:--|
| **Câu hỏi** | Tỷ lệ hoàn tất có thay đổi qua bốn tuần và khác nhau giữa Mobile/Desktop không? |
| **Loại** | Line chart có marker, hai đường. |
| **X** | Tuần bắt đầu: 02/11, 09/11, 16/11, 23/11. |
| **Y** | `completed/sessions`, hiển thị dưới dạng **%**. |
| **Phân nhóm** | Mobile và Desktop; giữ thứ tự cố định. |
| **Thang Y** | Từ **0% đến 20%** trong ví dụ để không cắt sát mức biến thiên và đủ chứa tất cả điểm. |
| **Màu/ký hiệu** | Mobile xanh dương + đường liền + tròn; Desktop cam + đường đứt + vuông. |
| **Nguồn/chú thích** | “Dữ liệu giả định; mỗi điểm = lượt hoàn tất/lượt đủ điều kiện”. |
| **Định dạng** | PNG cho slide/web, PDF/SVG cho nơi hỗ trợ vector. |
| **Tệp đích** | Cùng tiền tố tên và cùng nội dung qua các định dạng. |

**Vì sao chọn đường?** Vì tuần là một thứ tự thời gian, mục tiêu là đọc **xu hướng**. Nếu câu hỏi là so chính xác hai tỷ lệ ở **một** tuần, dot plot hoặc bar chart cũng có thể phù hợp. Nếu nhóm là các danh mục **không có thứ tự**, nối chúng bằng đường dễ gây hiểu sai liên tục.

### 3.2. Loại biểu đồ theo mục đích

| Câu hỏi | Biểu đồ thường phù hợp | Rủi ro |
|:--|:--|:--|
| So mức giữa danh mục | Bar chart, dot plot có thang rõ | Sắp xếp hỗn loạn; trục bar bị cắt từ 20 thay vì 0. |
| Theo xu hướng thời gian | Line chart, điểm theo kỳ | Khoảng thời gian không đều nhưng trục đặt đều; dùng đường nối cho dữ liệu thiếu. |
| Phân bố biến số | Histogram, boxplot, violin | Mất phân bố khi chỉ báo trung bình; số bin không nhất quán. |
| Quan hệ hai đại lượng | Scatterplot | Kết luận tương quan thành nhân quả, đếm trùng quan sát. |
| Tỷ trọng trong tổng | Stacked bar, 100% stacked bar | Mẫu số thay đổi, xếp chồng quá nhiều nhóm khó đọc. |
| Ước lượng và bất định | Point + CI/error bar | CI không rõ phương pháp, vẽ SE thành CI, che không chắc chắn. |

**Chọn hình từ câu hỏi, không chọn từ danh sách chart đẹp có sẵn.** Một biểu đồ “ấn tượng” nhưng thiếu mẫu số, kỳ đo và phạm vi suy luận không hỗ trợ quyết định DATA_ANALYTICS.

## 4. Chọn đúng định dạng: PNG, SVG và PDF

### 4.1. Raster và vector khác nhau ở đâu?

**Raster** lưu ảnh như một lưới pixel. **Vector** lưu đường, điểm, hình và thường cả văn bản theo các đối tượng có thể vẽ lại ở nhiều kích thước.

| Định dạng | Cơ chế | Nên dùng khi | Điểm phải kiểm tra |
|:--|:--|:--|:--|
| **PNG** | Raster, nén không mất dữ liệu | Slide, email, ứng dụng web, nơi cần ảnh ổn định | Kích thước pixel, DPI khi in, chữ có đủ lớn ở kích thước hiển thị. |
| **SVG** | Vector dựa trên XML | Web, tài liệu kỹ thuật, icon/biểu đồ cần phóng lớn | Font có bị thay thế, text có còn là text, khả năng tương thích của công cụ đích. |
| **PDF** | Tài liệu có thể chứa vector/text và cả raster | Báo cáo, in ấn, đưa vào tài liệu PDF khác | Font, Unicode tiếng Việt, khả năng mở trên thiết bị và việc có bị raster hóa khi nhúng. |
| **JPEG/JPG** | Raster nén mất dữ liệu | Ảnh chụp/phông ảnh, không phải lựa chọn đầu tiên cho chart nhiều chữ | Chữ và đường mảnh có thể xuất hiện nhiễu nén. |

**Không có một định dạng tốt nhất cho mọi kênh**. Ví dụ, PNG có thể dễ nhúng vào PowerPoint hoặc chat; SVG lý tưởng khi muốn phóng lớn nhưng một số ứng dụng/biên tập viên có thể xử lý font và vector không như mong đợi. Một file PDF được xuất từ biểu đồ vector thường giữ đường sắc nét, nhưng nếu nó đã chứa ảnh raster thì đổi phần mở rộng thành PDF **không biến pixel thành vector thật**.

### 4.2. Kích thước vật lý, DPI và số pixel

Với raster, số pixel lý thuyết ở mỗi chiều:

\[
\text{pixels}=\text{inches}\times\text{dpi}.
\]

Giả sử biểu đồ rộng **8 inch**, cao **4,5 inch**, xuất ở **300 dpi**:

```text
Chiều rộng = 8 × 300 = 2.400 px.
Chiều cao  = 4,5 × 300 = 1.350 px.
Tỷ lệ khung hình = 8:4,5 = 16:9.
```

PNG **2.400×1.350 px** có đủ pixel hơn PNG **800×450 px** khi đặt cùng kích thước trình bày. **Thay metadata DPI của file 800×450 thành 300 không tự tạo thêm chi tiết** nếu không render lại hình từ dữ liệu và lệnh vẽ.

**DPI không quyết định mọi thứ:** chất lượng còn phụ thuộc kích cỡ chữ theo **điểm (pt)**, độ dày đường, độ tương phản và kích thước thực tế trên trang/slide. Một ảnh 300 dpi với tiêu đề 6 pt vẫn khó đọc.

### 4.3. Vì sao `bbox_inches="tight"` có thể làm khác số pixel?

Trong Matplotlib, một lựa chọn phổ biến là `bbox_inches="tight"` để cắt khoảng trắng thừa. Điều này tiện khi xuất biểu đồ cho web, nhưng có thể **thay đổi kích thước pixel đầu ra** so với `figsize×dpi`. Nếu quy trình yêu cầu **đúng 2.400×1.350 px**, hãy:

1. Cố định `figsize=(8,4.5)` và `dpi=300`.
2. Tự bố trí lề tiêu đề, trục và chú thích **nằm trong khung**.
3. Xuất với `bbox_inches=None`, không tự động cắt lại.
4. Mở file và kiểm tra kích thước pixel thực tế.

Nếu ưu tiên cắt mép trắng thay vì pixel cố định, có thể dùng `bbox_inches="tight"` nhưng phải **cập nhật hợp đồng xuất** và kiểm tra lại bản thu được. Đừng vừa yêu cầu kích thước pixel chính xác vừa dùng bộ cắt thay đổi khung mà không đo kết quả.

## 5. Quy tắc thiết kế để hình đọc tốt và không đánh lừa

### 5.1. Trục, đơn vị và mẫu số

- Ghi trục Y là **“Tỷ lệ hoàn tất (%)”**, không ghi “Đơn hàng” nếu đang vẽ tỷ lệ.
- Nếu dữ liệu gốc là `0,09`, nhãn “9%” phải dùng **đúng một lần chuyển đổi ×100**. Không in “0,09%” hoặc “900%”.
- Ghi trục X là **tuần bắt đầu** theo quy ước thời gian; ngày phải sắp xếp tăng dần.
- Trục thời gian không được đặt khoảng cách đều nếu những điểm thời gian thực **không cách đều** mà điều đó có ý nghĩa.
- Nếu biểu đồ dùng bar, chiều dài thanh thường cần mốc **0** để không phóng đại mức khác biệt; với line chart, trục không nhất thiết luôn bắt đầu từ 0, nhưng phải có thang minh bạch, nhãn đầy đủ và không cắt sát gây ngộ nhận.
- Nếu có hai thang Y, cần lý do đặc biệt và kiểm tra nguy cơ tạo tương quan thị giác giả; thường có thể dùng hai biểu đồ nhỏ hơn.

Trong ví dụ, thang **0–20%** bao được tất cả điểm 9–16%, có nhãn 0%, 5%, 10%, 15%, 20%. Thang 8,9–16,1% vẫn mô tả được biến động nhưng có thể khiến chênh nhỏ trông **rất lớn**; phải dùng có chủ đích và nói rõ.

### 5.2. Màu không được là kênh duy nhất

Bài chọn hai màu có độ phân biệt tốt:

- **Mobile:** xanh dương `#0072B2`, đường **liền**, marker **tròn**.
- **Desktop:** cam sẫm `#D55E00`, đường **đứt**, marker **vuông**.

Khi ảnh được in trắng đen, người xem vẫn có thể nhận biết bằng **kiểu đường và ký hiệu**. Nếu một chart dùng bảy nhóm, đừng chỉ tăng thêm bảy sắc gần giống; cân nhắc **small multiples**, chỉ giữ nhóm quan trọng hoặc thay cách mã hóa.

Màu đỏ/xanh lục không nên là tín hiệu duy nhất cho “tốt/xấu”. Với biểu đồ cho người dùng đa dạng về khả năng phân biệt màu, cần thử ở kích thước nhỏ, độ tương phản và bản in không màu.

### 5.3. Chữ, lưới và bố cục

Thông số thực hành gợi ý:

| Thành phần | Giá trị khởi đầu | Lý do |
|:--|:--|:--|
| Khung | **8×4,5 inch** | Dễ dùng trong slide 16:9, vẫn tùy chỉnh khi nhúng. |
| Tiêu đề | Khoảng **14–16 pt** | Đủ đọc trên slide, không chiếm hết vùng dữ liệu. |
| Nhãn trục/tick | Khoảng **10–11 pt** | Tránh chữ quá bé khi thu nhỏ. |
| Nét đường | Khoảng **2 pt** | Rõ ở màn hình và khi in. |
| Marker | Khoảng **6–7 pt** | Dễ phân biệt ở các điểm đo. |
| Nền | **Trắng/ít trang trí** | Tránh màu nền cạnh tranh với dữ liệu. |
| Lưới ngang | Màu nhạt, nét mảnh | Hỗ trợ đọc tỷ lệ, không lấn đường dữ liệu. |
| Chú thích nguồn | Trong vùng xuất, khoảng **8–9 pt** | Nguồn và định nghĩa KPI không bị cắt. |

Các giá trị không phải quy chuẩn bất biến. **Hãy kiểm tra trên thiết bị và kích thước thật của người nhận** — một biểu đồ hoàn hảo khi phóng to trong notebook có thể không đọc được trong slide bốn biểu đồ.

### 5.4. Tiêu đề phải giúp hiểu mà không suy diễn nguyên nhân

Tiêu đề hợp lệ: **“Tỷ lệ hoàn tất thanh toán theo tuần và thiết bị”**.

Tiêu đề chưa có căn cứ: **“Chiến dịch tháng 11 giúp tăng chuyển đổi của cả hai thiết bị”** — vì bảng không cho biết chiến dịch, thời điểm bắt đầu, đối chứng hoặc thiết kế nhân quả.

Một câu đi kèm nên có:

> Dữ liệu minh họa cho thấy Mobile tăng từ 9% lên 12% và Desktop từ 13% lên 16% giữa tuần đầu và tuần cuối; cả hai tăng **3 điểm phần trăm**. Xu hướng này **không tự chứng minh nguyên nhân**.

## 6. Python: dựng một biểu đồ và xuất PNG, SVG, PDF bằng mã

Đoạn mã sau là **một kịch bản tự chứa**: xây bảng tám dòng đúng ví dụ, đối soát, tính tỷ lệ, vẽ qua Matplotlib, xuất các định dạng và tạo **manifest** để lưu phiên bản môi trường cùng dấu vân tay dữ liệu. Các file bên dưới là **đầu ra dự kiến khi người học tự chạy**, không phải file đã tạo trong quá trình biên soạn bài.

**Yêu cầu môi trường:** Python 3, `pandas`, `numpy`, `matplotlib`; `Pillow` là tùy chọn cho kiểm tra kích thước ảnh sau xuất. Có thể dùng môi trường khóa phiên bản và lưu lại danh sách package.

```python
from pathlib import Path
import hashlib
import json
import platform
import sys

import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# -----------------------------------------
# 1. Tạo dữ liệu giả định có thứ tự cố định.
# -----------------------------------------
rows = [
    # week, device, sessions, completed
    ("2026-11-02", "Mobile",  2000, 180),
    ("2026-11-02", "Desktop", 1000, 130),
    ("2026-11-09", "Mobile",  2200, 220),
    ("2026-11-09", "Desktop", 1100, 154),
    ("2026-11-16", "Mobile",  2400, 264),
    ("2026-11-16", "Desktop", 1200, 180),
    ("2026-11-23", "Mobile",  2600, 312),
    ("2026-11-23", "Desktop", 1300, 208),
]
df = pd.DataFrame(
    rows, columns=["week", "device", "sessions", "completed"]
)

# Không vẽ nếu hợp đồng dữ liệu chưa đạt.
assert len(df) == 8
assert not df.duplicated(["week", "device"]).any()
assert set(df["device"]) == {"Mobile", "Desktop"}
assert df["sessions"].gt(0).all()
assert df["completed"].ge(0).all()
assert df["completed"].le(df["sessions"]).all()
assert df["sessions"].sum() == 13_800
assert df["completed"].sum() == 1_648

df["rate"] = df["completed"] / df["sessions"]
assert np.isclose(
    df["completed"].sum() / df["sessions"].sum(),
    1648 / 13800
)

# -----------------------------------------
# 2. Chuẩn hóa bảng vẽ, màu và thứ tự.
# -----------------------------------------
weeks = sorted(df["week"].unique().tolist())
order = ["Mobile", "Desktop"]
rates = df.pivot(
    index="week", columns="device", values="rate"
).loc[weeks, order]

assert np.allclose(rates["Mobile"], [0.09, 0.10, 0.11, 0.12])
assert np.allclose(rates["Desktop"], [0.13, 0.14, 0.15, 0.16])

palette = {
    "Mobile": "#0072B2",
    "Desktop": "#D55E00",
}
linestyles = {"Mobile": "-", "Desktop": "--"}
markers = {"Mobile": "o", "Desktop": "s"}
x = np.arange(len(weeks))
x_labels = [
    pd.Timestamp(w).strftime("%d/%m") for w in weeks
]

# -----------------------------------------
# 3. Render bằng API object-oriented.
#    Context cục bộ, không thay global style
#    của các biểu đồ khác trong notebook.
# -----------------------------------------
out = Path("outputs")
out.mkdir(parents=True, exist_ok=True)
stem = "checkout_conversion_weekly_2026-11"

with mpl.rc_context({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.unicode_minus": False,
    "pdf.fonttype": 42,       # Ưu tiên TrueType khi xuất PDF.
    "svg.fonttype": "none",   # Giữ chữ SVG là text.
    "svg.hashsalt": stem,     # Cố định id vector theo tên bài.
    "savefig.facecolor": "white",
}):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    # Dùng lề rõ ràng và KHÔNG bbox_inches='tight',
    # để PNG 8×300 x 4,5×300 pixel.
    fig.subplots_adjust(
        left=0.11, right=0.97,
        top=0.83, bottom=0.25
    )

    for device in order:
        ax.plot(
            x,
            rates[device].to_numpy(),
            label=device,
            color=palette[device],
            linestyle=linestyles[device],
            marker=markers[device],
            linewidth=2.2,
            markersize=6.5,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(x_labels)
    ax.set_xlim(-0.1, len(x) - 0.9)
    ax.set_ylim(0, 0.20)
    ax.set_yticks(np.arange(0, 0.201, 0.05))
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda y, _: f"{y*100:.0f}%")
    )

    ax.set_xlabel("Tuần bắt đầu")
    ax.set_ylabel("Tỷ lệ hoàn tất (%)")
    ax.set_title(
        "Tỷ lệ hoàn tất thanh toán theo tuần và thiết bị",
        loc="left",
        fontsize=14, fontweight="bold", pad=15
    )
    ax.yaxis.grid(
        True, color="#D8DEE5", linewidth=0.65
    )
    ax.xaxis.grid(False)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="upper left", frameon=False,
        ncol=2, fontsize=10
    )

    fig.text(
        0.11, 0.075,
        "Nguồn: dữ liệu giả định. Tỷ lệ = lượt hoàn tất / lượt đủ điều kiện.",
        fontsize=8.5, color="#46505A",
    )
    fig.text(
        0.11, 0.038,
        "Mỗi điểm là một tuần bắt đầu vào thứ Hai; mô tả, không suy ra nhân quả.",
        fontsize=8.5, color="#46505A",
    )

    # -------------------------------------
    # 4. Một figure, nhiều định dạng.
    # -------------------------------------
    png = out / f"{stem}.png"
    svg = out / f"{stem}.svg"
    pdf = out / f"{stem}.pdf"

    fig.savefig(
        png, format="png", dpi=300,
        facecolor="white", bbox_inches=None
    )
    fig.savefig(
        svg, format="svg",
        facecolor="white", bbox_inches=None
    )
    fig.savefig(
        pdf, format="pdf",
        facecolor="white", bbox_inches=None
    )
    plt.close(fig)   # Tránh giữ figure dư trong batch.

# -----------------------------------------
# 5. Dấu vân tay dữ liệu + môi trường.
# -----------------------------------------
serialized_rows = json.dumps(
    rows,
    ensure_ascii=False,
    sort_keys=False,
    separators=(",", ":")
).encode("utf-8")
data_sha256 = hashlib.sha256(serialized_rows).hexdigest()

manifest = {
    "chart_id": stem,
    "source": "synthetic_example_in_this_script",
    "metric": "completed/sessions",
    "grain": "week_start_x_device",
    "date_range": "2026-11-02_to_2026-11-23",
    "device_order": order,
    "data_sha256": data_sha256,
    "python": sys.version.split()[0],
    "platform": platform.platform(),
    "pandas": pd.__version__,
    "numpy": np.__version__,
    "matplotlib": mpl.__version__,
    "figure_inches": [8, 4.5],
    "png_dpi": 300,
    "planned_png_pixels": [2400, 1350],
    "outputs": [p.name for p in (png, svg, pdf)],
}

manifest_path = out / f"{stem}.manifest.json"
manifest_path.write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

for file in (png, svg, pdf, manifest_path):
    assert file.exists() and file.stat().st_size > 0
    print(file.as_posix(), file.stat().st_size, "bytes")

print("SHA256 dữ liệu nguồn:", data_sha256)
```

**Những điều đoạn mã bảo đảm theo thiết kế (khi tự chạy thành công):**

1. **Dữ liệu đầu vào cố định** và có kiểm tra tổng: 13.800 lượt, 1.648 lượt hoàn tất.
2. **Thứ tự tuần và thiết bị cố định**, tránh phụ thuộc thứ tự xuất hiện trong `groupby` hay ngôn ngữ/môi trường.
3. Màu, marker, kiểu đường, kích cỡ, ticks, font được **đặt bằng mã**, không dựa vào theme phiên notebook.
4. Dùng **cùng một figure** để xuất PNG, SVG, PDF. Không vẽ lại ba lần bằng ba code path khác nhau.
5. PNG được thiết kế **8×4,5 inch, 300 dpi**, tương ứng 2.400×1.350 px khi không có crop.
6. `manifest.json` lưu **mã định danh, công thức, grain, kỳ dữ liệu, SHA-256 trên các dòng nguồn, môi trường và thông số xuất**.

**Những điều mã chưa tự bảo đảm:** rằng font tiếng Việt chắc chắn tồn tại và giống nhau trên máy khác; ảnh trông đẹp trên mọi ứng dụng; PDF/SVG giữ nguyên toàn bộ thuộc tính khi nhúng; dữ liệu thật không bị lệch; **hai file xuất trên hai hệ điều hành luôn giống từng byte**.

### 6.1. Dấu vân tay dữ liệu không thay thế lưu snapshot

`data_sha256` giúp phát hiện dữ liệu đầu vào khác đi **khi dùng cùng quy tắc serialization**. Nhưng một hash **không cho phép dựng lại dữ liệu nếu mất bảng gốc**. Đối với báo cáo thực tế, cần lưu snapshot hoặc vị trí snapshot có quyền truy cập kiểm soát, ID truy vấn/version của bảng, định nghĩa KPI, bộ lọc, timezone và ngày khóa dữ liệu.

**Ngoài ra**, hash của bảng nguồn **không tự là hash của mã nguồn**. Một thay đổi logic dựng trục hoặc tiêu đề có thể cho hình khác với **cùng data hash**. Cần quản lý phiên bản code (ví dụ Git commit), cấu hình vẽ và thư viện cùng manifest; không chỉ dựa vào một chuỗi SHA.

### 6.2. Muốn tái tạo đúng nội dung khác tái tạo đúng byte

Có nhiều mức tái tạo:

- **Số học:** cùng input và định nghĩa `completed/sessions` cho cùng tỷ lệ.
- **Ngữ nghĩa hình:** cùng vị trí điểm, trục, đơn vị, nhóm và thông điệp.
- **Giao diện:** cùng bố cục, màu, font, đường nét trong dung sai chấp nhận.
- **Byte-for-byte:** file ảnh/PDF/SVG có cùng từng byte.

Tầng cuối **khó hơn nhiều** vì renderer, metadata thời gian, subset font, anti-aliasing, OS hoặc phiên bản thư viện có thể khác. Trong phần lớn báo cáo DATA_ANALYTICS, cần ưu tiên **số học/ý nghĩa giống nhau và giao diện trong chuẩn nghiệm thu**, thay vì hứa mọi PDF phải có hash byte giống hệt trên mọi máy.

## 7. Kiểm tra file xuất bằng mã và bằng mắt

### 7.1. Kiểm tra tự động: có file chưa đủ

Kiểm tra file tồn tại và kích thước lớn hơn 0 là **bước đầu**, không xác nhận được file thật sự là PNG hợp lệ, không bị cắt chữ hoặc có đúng nội dung.

Nếu cài thêm thư viện `Pillow`, có thể kiểm tra pixel của PNG:

```python
from pathlib import Path
from PIL import Image

path = Path(
    "outputs/checkout_conversion_weekly_2026-11.png"
)
with Image.open(path) as im:
    assert im.format == "PNG"
    assert im.size == (2400, 1350)
    assert im.mode in {"RGB", "RGBA", "P"}
    print("PNG format, size, mode:", im.format, im.size, im.mode)
```

Kiểm tra tối thiểu có thể bổ sung cho các file khác:

- **SVG:** ứng dụng đích thực sự mở được, tất cả đường/nét/nhãn vẫn hiện; nếu xem nội dung XML, phải xử lý an toàn và không tin file SVG không rõ nguồn.
- **PDF:** mở ở tỉ lệ 100%, 200% và khi in; kiểm tra chữ tiếng Việt, font và nét line có sắc không.
- **Batch nhiều biểu đồ:** kiểm tra đủ số file và tên file không ghi đè sai đối tượng, dùng script tạo tên từ các khóa an toàn/đã chốt.

**Không được dùng phần mở rộng file để suy ra nội dung hợp lệ.** Một file đặt tên `.png` nhưng được lưu sai định dạng hoặc bị cắt/trống vẫn cần bị phát hiện.

### 7.2. Kiểm tra thị giác là bước bắt buộc

Một quy trình kiểm tra chất lượng nên mở **bản PNG, bản vector và bản đã nhúng vào slide/báo cáo**:

1. Tiêu đề và dòng nguồn còn nguyên, không bị cắt tại mép?
2. Các dấu tiếng Việt như **“Tỷ lệ”, “hoàn tất”, “thiết bị”, “đủ điều kiện”** có hiển thị đúng không?
3. Trục Y có 0%, 5%, 10%, 15%, 20% và mọi điểm 9–16% nằm đúng vị trí?
4. Điểm đầu/cuối của Mobile là 9%/12%, Desktop là 13%/16%?
5. Màu và marker còn phân biệt ở bản **đen trắng** hoặc màn hình nhỏ?
6. Chú giải đúng nhóm, không nhầm nhãn Mobile và Desktop?
7. Lưới có quá đậm, che marker hoặc đè lên chữ?
8. Khi phóng lớn bản PNG có vỡ nét không; khi phóng PDF/SVG, có lỗi font không?
9. Bản sau **copy/paste vào ứng dụng đích** có tự co giãn, cắt mép hay raster hóa?
10. Có vô tình lộ dữ liệu cá nhân, token, đường dẫn nội bộ hoặc trường thông tin nhạy cảm trong hình/metadata?

**QA bằng mắt và QA bằng mã bổ trợ nhau:** số liệu có thể đúng nhưng chú thích bị cắt; biểu đồ có thể đẹp nhưng công thức rate sai. Cần kiểm cả hai.

### 7.3. Visual regression có thể hữu ích nhưng phải có dung sai

Với dashboard sinh hàng trăm hình, có thể giữ **ảnh chuẩn đã duyệt** và so hình mới với hình chuẩn. Nhưng anti-aliasing, font rasterization hoặc renderer khác có thể tạo sai khác pixel nhỏ **không ảnh hưởng ý nghĩa**.

Do đó nên:

- Cố định môi trường và kích thước xuất càng nhiều càng tốt.
- Kiểm tra **số học và nhãn** bằng assert trước khi so pixel.
- Dùng mức dung sai theo pixel/độ tương tự hoặc kiểm tra đặc trưng đáng kể khi phù hợp.
- Mở trực quan các hình vượt ngưỡng so sánh trước khi kết luận lỗi.
- Không âm thầm cập nhật “golden image” chỉ để test xanh sau một thay đổi chưa kiểm tra.

## 8. R: tạo cùng câu chuyện biểu đồ bằng ggplot2

Nếu quy trình phân tích sử dụng R, có thể xuất cùng dataset và thông điệp bằng `ggplot2`. Đoạn mã dưới **tự chứa**, tái tạo chính xác tám dòng giả định.

**Môi trường thực hành:** R và gói `ggplot2`. Gói `svglite` là **tùy chọn** để xuất SVG; `ragg` là lựa chọn giúp render PNG nhất quán hơn giữa môi trường khi được cài đúng, nhưng không bắt buộc cho ví dụ cơ bản. **Mã chưa được thực thi trong quá trình biên soạn.**

```r
library(ggplot2)

# 1. Dataset giả định 4 tuần × 2 thiết bị.
df <- data.frame(
  week = as.Date(rep(c(
    "2026-11-02", "2026-11-09",
    "2026-11-16", "2026-11-23"
  ), each = 2)),
  device = rep(c("Mobile", "Desktop"), 4),
  sessions = c(
    2000, 1000,
    2200, 1100,
    2400, 1200,
    2600, 1300
  ),
  completed = c(
    180, 130,
    220, 154,
    264, 180,
    312, 208
  )
)

# 2. Data contract.
stopifnot(
  nrow(df) == 8,
  !anyDuplicated(df[c("week", "device")]),
  all(df$sessions > 0),
  all(df$completed >= 0),
  all(df$completed <= df$sessions),
  sum(df$sessions) == 13800,
  sum(df$completed) == 1648
)

df$rate <- df$completed / df$sessions
df$device <- factor(
  df$device, levels = c("Mobile", "Desktop")
)
stopifnot(
  all(abs(df$rate[df$device == "Mobile"] -
          c(0.09, 0.10, 0.11, 0.12)) < 1e-12),
  all(abs(df$rate[df$device == "Desktop"] -
          c(0.13, 0.14, 0.15, 0.16)) < 1e-12)
)

# 3. Biểu đồ ghi rõ mã màu, đường, marker và kích cỡ.
p <- ggplot(
  df, aes(
    x = week, y = rate,
    color = device, linetype = device,
    shape = device, group = device
  )
) +
  geom_line(linewidth = 1.0) +
  geom_point(size = 2.6) +
  scale_color_manual(values = c(
    Mobile = "#0072B2", Desktop = "#D55E00"
  )) +
  scale_linetype_manual(values = c(
    Mobile = "solid", Desktop = "dashed"
  )) +
  scale_shape_manual(values = c(
    Mobile = 16, Desktop = 15
  )) +
  scale_x_date(
    date_breaks = "1 week",
    date_labels = "%d/%m"
  ) +
  scale_y_continuous(
    limits = c(0, 0.20),
    breaks = seq(0, 0.20, by = 0.05),
    labels = function(x) sprintf("%d%%", round(x * 100))
  ) +
  labs(
    title = "Tỷ lệ hoàn tất thanh toán theo tuần và thiết bị",
    x = "Tuần bắt đầu",
    y = "Tỷ lệ hoàn tất (%)",
    color = "Thiết bị",
    linetype = "Thiết bị",
    shape = "Thiết bị",
    caption = paste(
      "Nguồn: dữ liệu giả định.",
      "Tỷ lệ = lượt hoàn tất / lượt đủ điều kiện.",
      "Mô tả, không suy ra nhân quả."
    )
  ) +
  theme_minimal(base_size = 11) +
  theme(
    legend.position = "top",
    plot.title.position = "plot",
    plot.caption.position = "plot",
    plot.title = element_text(face = "bold", size = 14),
    plot.caption = element_text(size = 8, hjust = 0),
    panel.grid.minor = element_blank(),
    panel.grid.major.x = element_blank()
  )

# 4. Xuất cùng một plot vào thư mục do người chạy tạo.
dir.create("outputs", showWarnings = FALSE, recursive = TRUE)
stem <- "checkout_conversion_weekly_2026-11"

# PNG: 8×4,5 inch @300 dpi.
ggsave(
  filename = file.path("outputs", paste0(stem, ".png")),
  plot = p,
  device = "png",
  width = 8, height = 4.5,
  units = "in", dpi = 300, bg = "white"
)

# PDF vector. Cairo có thể giúp Unicode/font khi hệ thống hỗ trợ;
# nếu không, dùng PDF device mặc định rồi kiểm tra dấu tiếng Việt.
pdf_device <- if (capabilities("cairo")) {
  grDevices::cairo_pdf
} else {
  "pdf"
}
ggsave(
  filename = file.path("outputs", paste0(stem, ".pdf")),
  plot = p,
  device = pdf_device,
  width = 8, height = 4.5,
  units = "in", bg = "white"
)

# SVG chỉ khi đã cài gói hỗ trợ.
if (requireNamespace("svglite", quietly = TRUE)) {
  ggsave(
    filename = file.path("outputs", paste0(stem, ".svg")),
    plot = p,
    device = svglite::svglite,
    width = 8, height = 4.5,
    units = "in", bg = "white"
  )
}

print(sessionInfo())  # Lưu lại phiên bản R/gói khi tái lập.
```

**Chú ý về khả năng tái tạo giữa Python và R:** hai ngôn ngữ dùng renderer, font và hệ thống tick/legend khác nhau, nên **không cần** kết quả từng pixel giống hệt. Điều quan trọng là **cùng hợp đồng dữ liệu, cùng tỷ lệ 9–16%, cùng thứ tự nhóm và thang 0–20%**, và cùng thông điệp không suy diễn nhân quả.

**Vấn đề R/ggplot2 thường gặp:**

- `ggsave()` dùng **plot gần nhất** nếu không truyền rõ `plot=p`; trong batch có thể xuất nhầm hình. Ở đây luôn truyền `plot`.
- Nếu `device` không được chỉ định rõ, hệ thống và gói cài sẵn có thể chọn backend khác; nên định nghĩa khi cần khả năng tái tạo cao.
- Font sans có thể khác theo OS, nhất là với tiếng Việt; phải mở bản xuất và kiểm tra glyph.
- Với `scale_y_continuous(limits=...)`, điểm nằm ngoài giới hạn có thể bị **loại khỏi phép vẽ**. Trong bài không có điểm ngoài [0,0,20], nhưng với dữ liệu thật cần kiểm tra trước, hoặc dùng `coord_cartesian(ylim=c(0,0.20))` khi chỉ muốn thay khung nhìn mà không loại điểm khỏi thống kê/vẽ.
- Hãy dùng phiên bản ggplot2 hỗ trợ `linewidth` cho `geom_line`, hoặc điều chỉnh mã theo phiên bản đã khóa.

## 9. Tái tạo được cần một quy trình, không chỉ một file script

Một tổ chức có thể có hàng trăm biểu đồ được cập nhật mỗi tuần. Chỉ có một notebook với ảnh đã render sẵn vẫn chưa đủ. Quy trình tái tạo nên có các bước:

```mermaid
flowchart LR
    A["Snapshot / truy vấn đã version"] --> B["Kiểm tra grain, mẫu số, missing"]
    B --> C["Tính metric có assertion"]
    C --> D["Chart specification: loại, trục, màu, đơn vị"]
    D --> E["Render qua Python hoặc R"]
    E --> F["Xuất PNG / SVG / PDF"]
    F --> G["QA tự động + QA thị giác"]
    G --> H["Lưu manifest + phát hành"]
```

### 9.1. Những thứ phải lưu kèm đầu ra

| Thành phần | Ví dụ giá trị | Lý do |
|:--|:--|:--|
| **Định nghĩa KPI** | `completed/sessions`, một lượt thanh toán đủ điều kiện | Tránh hai người dùng cùng tên chỉ số nhưng khác mẫu số. |
| **Nguồn dữ liệu** | Snapshot ID, đường dẫn hợp lệ hoặc version truy vấn | Biết input nào đã tạo hình. |
| **Thời gian khóa dữ liệu** | Các tuần bắt đầu 02/11–23/11/2026 | Có thể phát hiện dữ liệu bổ sung hoặc đến muộn. |
| **Quy tắc biến đổi** | Dedup, timezone, nhóm thiết bị, missing | Bảo đảm tỷ lệ tính lại nhất quán. |
| **Code version** | Git commit hoặc phiên bản script | Biết logic vẽ và tính toán. |
| **Dependencies** | Python/R, pandas, matplotlib/ggplot2, backend | Giảm sai khác do cập nhật thư viện. |
| **Chart spec** | 8×4,5 inch, 300 dpi, màu, trục 0–20%, thứ tự nhóm | Hình giống thông điệp và bố cục. |
| **Output manifest** | File names, hash dữ liệu, ngày phát hành/phiên bản | Kiểm toán và đối chiếu bản đã chia sẻ. |
| **QA result** | Checks PASS/WARN/FAIL, người duyệt nếu cần | Không phát hành file chỉ vì script không lỗi. |

**Lưu ý quyền riêng tư:** metadata/hình có thể tiết lộ dữ liệu nhạy cảm qua tên nhóm, đường dẫn, chú thích hoặc thông số chưa ẩn danh. Chỉ đưa vào manifest những trường đủ phục vụ tái lập trong **phạm vi truy cập được cấp**, không tự công khai dữ liệu hoặc ID nội bộ.

### 9.2. Tách dữ liệu thật khỏi mã vẽ

Khi áp dụng với dữ liệu sản xuất:

1. **Truy vấn hoặc pipeline riêng** tạo bảng chuẩn ở grain tuần–thiết bị và lưu snapshot.
2. **Hàm tính KPI** đọc bảng có schema `week, device, sessions, completed`, chạy kiểm tra.
3. **Hàm vẽ** nhận dữ liệu đã xác minh, không tự gọi truy vấn hoặc thay dữ liệu ngầm.
4. **Hàm xuất** nhận `figure/plot`, danh sách định dạng, kích cỡ, DPI, đường dẫn và metadata.
5. **Bước QA** kiểm tra mọi hình trước khi gửi cho người nhận.

Cách tách này cho phép **thử mã vẽ trên dữ liệu giả**, kiểm soát phiên bản công thức và thay đổi định dạng xuất **mà không thay dữ liệu hay kết quả thống kê**.

### 9.3. Mẫu tên file không mập mờ

Tên minh họa:

```text
checkout_conversion_weekly_2026-11.png
checkout_conversion_weekly_2026-11.svg
checkout_conversion_weekly_2026-11.pdf
checkout_conversion_weekly_2026-11.manifest.json
```

Tên cần phản ánh **metric + phân đoạn/chủ đề + kỳ**, tránh chỉ `chart_final.png` hay `final_final2.png`. Nếu một chart được cập nhật nhiều lần trong cùng kỳ, thêm **data snapshot ID hoặc version phát hành** đã chốt; không ngầm ghi đè bản đã gửi cho hội đồng khi cần kiểm toán.

### 9.4. Khi có yếu tố ngẫu nhiên

Biểu đồ scatter với jitter, bootstrap CI, subsampling hoặc thuật toán bố trí có thể phụ thuộc ngẫu nhiên. Nếu dùng ngẫu nhiên:

- Đặt **seed cục bộ**, ghi seed trong manifest;
- Ghi phiên bản thuật toán/thư viện;
- Không đặt seed chung một cách làm thay đổi luồng mô phỏng của các bước khác ngoài ý muốn;
- Phân biệt **độ bất định thống kê** của CI với **nhiễu để trang trí** như jitter.

Bộ dữ liệu đường của bài không cần random seed vì không có thao tác ngẫu nhiên. **Không cần thêm `np.random.seed` chỉ để biểu đồ có vẻ “khoa học”**.

## 10. Chất lượng học thuật và khả năng tiếp cận

### 10.1. Không được giấu bất định khi biểu đồ dùng để quyết định

Biểu đồ tỷ lệ theo tuần ở đây chỉ là **mô tả số liệu giả định**. Nó không có confidence interval và **không ngụ ý sự khác biệt chắc chắn có ý nghĩa thống kê**. Nếu mục đích là kết luận A/B, cần:

- Định nghĩa **đơn vị ngẫu nhiên hóa** và mẫu số theo assignment;
- Tính **ước lượng hiệu ứng** và CI/SE phù hợp (theo người, cụm, thiết kế tuần tự...);
- Vẽ **point estimate + uncertainty interval** và ghi rõ CI 95%, khoảng khả tín Bayes hay error bar khác;
- Không dùng “thanh lỗi” không ghi phương pháp khiến người đọc tưởng đó là 95% CI;
- Phân biệt **chuyển đổi quan sát** với **tác động nhân quả**.

Nếu biểu đồ vẽ CI nhưng số nhóm quá nhỏ hoặc phụ thuộc theo cụm, các CI tính từ công thức độc lập có thể quá hẹp. **Xuất SVG 4K không làm suy luận thống kê chính xác hơn**; đúng dữ liệu và phương pháp luôn đứng trước độ nét.

### 10.2. Viết mô tả thay thế (alt text)

Khi xuất bản vào web, tài liệu hoặc slide có hỗ trợ khả năng tiếp cận, thêm **mô tả hình** ngoài chính file:

> Biểu đồ đường về tỷ lệ hoàn tất thanh toán trong bốn tuần tháng 11/2026. Mobile tăng từ 9% lên 12%; Desktop tăng từ 13% lên 16%. Desktop cao hơn Mobile 4 điểm phần trăm ở cả bốn tuần. Dữ liệu minh họa, không kết luận nguyên nhân.

Alt text nên mô tả **quan hệ và thông điệp chính**, không cần đọc lại mọi tick hoặc từng nét trang trí. Với chart phức tạp, cung cấp **bảng dữ liệu đi kèm** để người dùng có thể tiếp cận con số chính xác.

**Không coi ghi một câu alt text vào Markdown là đủ:** khi nhúng PNG vào PowerPoint, Google Slides hoặc CMS, phải nhập nội dung tương đương vào **trường alt text của đối tượng ảnh** nếu công cụ đích hỗ trợ.

### 10.3. Biểu đồ dễ bị dùng sai sau khi xuất

Khi dán hình vào slide, người nhận có thể:

- **Kéo giãn không giữ tỷ lệ**, làm dốc đường trông khác;
- Cắt bỏ chú thích dữ liệu và trục, khiến hình mất ngữ cảnh;
- Đặt vào một ô rất nhỏ, làm chữ 8 pt trở nên không đọc được;
- Thay nền màu tối làm màu nét/chữ giảm tương phản;
- Tự đổi tiêu đề thành một khẳng định nhân quả chưa kiểm chứng.

Vì vậy cần duyệt **bản trình bày cuối cùng**, không chỉ duyệt file `.png` nguyên bản.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách làm đúng |
|:--|:--|:--|
| Dùng screenshot từ notebook | Mờ hoặc chứa giao diện thừa, khó tái tạo. | Xuất trực tiếp từ figure/plot qua `savefig` hoặc `ggsave`. |
| Đổi metadata DPI nhưng không render lại | Không có thêm chi tiết pixel thật. | Cố định inch và dpi khi xuất từ mã vẽ. |
| Dùng `bbox_inches="tight"` nhưng kiểm pixel cố định | Kích thước thực có thể khác `figsize×dpi`. | Chọn layout cố định hoặc cập nhật kiểm tra pixel. |
| Chỉ xuất JPEG cho chart chữ nhỏ | Nén mất dữ liệu gây nhiễu chữ/đường. | Ưu tiên PNG cho raster, PDF/SVG khi vector phù hợp. |
| Dùng font không có trên máy nhận | Tiếng Việt mất dấu, dòng bị tràn hoặc thay glyph. | Chọn font hỗ trợ Unicode, kiểm tra trên hệ đích và PDF. |
| Dùng màu duy nhất để phân biệt nhóm | Người xem in đen trắng hoặc khó phân biệt màu không đọc được. | Kết hợp màu với line style, marker, nhãn. |
| Quên đơn vị % | `0,12` có thể bị hiểu là 0,12% thay vì 12%. | Format tick và nhãn trục thống nhất. |
| Tính trung bình đơn giản các tỷ lệ có mẫu số khác nhau | Tỷ lệ gộp sai. | Tổng tử số / tổng mẫu số theo grain đúng. |
| Trục bar bắt đầu ở 90% để phóng đại chênh | Chiều dài thanh gây ngộ nhận. | Với bar chart, dùng baseline 0 trừ khi có lý do và cách biểu diễn khác. |
| Dùng hai trục Y không giải thích | Tạo ấn tượng quan hệ tăng/giảm giả. | Chia chart hoặc chuyển về thang đo có ý nghĩa. |
| Đường nối qua tuần bị thiếu | Tạo xu hướng liên tục không có dữ liệu. | Hiển thị khoảng trống/missing và giải thích. |
| Quên khóa thứ tự nhóm | Legend và màu đổi giữa các lần chạy. | Đặt order/palette/linestyle bằng mã. |
| Xuất `plt.savefig` sau khi đã đóng figure | Hình trắng/rỗng hoặc nhầm figure khác. | Xuất trên đúng `fig` trước khi `plt.close(fig)`. |
| Dùng `ggsave()` không chỉ rõ `plot` | Có thể lưu nhầm biểu đồ gần nhất. | Truyền `plot=p` và file đích rõ ràng. |
| Chỉ test file tồn tại | Chưa phát hiện hình bị cắt nhãn hoặc lỗi font. | Kiểm định dạng/pixel và review thị giác. |
| Không lưu nguồn và phiên bản môi trường | Không biết tại sao biểu đồ khác sau cập nhật. | Lưu snapshot/code version/dependencies/manifest. |
| Coi PDF có nghĩa luôn vector | PDF có thể chứa ảnh raster. | Kiểm tra kết quả phóng lớn và công cụ xuất. |
| Khẳng định “trend gây ra cải thiện” | Diễn giải nhân quả không được dữ liệu hỗ trợ. | Ghi rõ chart mô tả, chỉ kết luận nhân quả khi có thiết kế phù hợp. |

## 12. Quy trình kiểm tra và phát hành một bộ biểu đồ

1. **Khóa câu hỏi kinh doanh:** người nhận cần biết gì để quyết định; chart có thật sự trả lời?
2. **Khóa hợp đồng dữ liệu:** grain, tử số, mẫu số, kỳ đo, các nhóm, nguồn và thời điểm hoàn tất.
3. **Tạo bảng plotting-ready:** tách phép tính KPI khỏi trang trí hình; đối soát và xử lý missing.
4. **Chọn thiết kế hình:** chart type, thứ tự trục, đơn vị, giới hạn và ký hiệu trực quan.
5. **Cố định cấu hình render:** kích cỡ, dpi, màu, font, line/marker, backend và tên file.
6. **Xuất nhiều định dạng nếu cần:** PNG cho kênh raster, SVG/PDF cho nơi hỗ trợ vector.
7. **Chạy kiểm tra tự động:** file tồn tại, kích thước, dữ liệu, range, định dạng, số nhóm và các giá trị trọng tâm.
8. **Kiểm tra bằng mắt:** hình thật ở 100%, khi thu nhỏ, in đen trắng, font Unicode và chú thích nguồn.
9. **Duyệt bản nhúng:** mở slide/báo cáo/web để bảo đảm không cắt, kéo giãn hoặc đổi nghĩa.
10. **Lưu provenance:** snapshot input, mã, commit, môi trường, manifest, kết quả QA và phiên bản phát hành.

**Điểm dừng phát hành hợp lý:** nếu biểu đồ có số liệu sai hoặc trục/nhãn gây hiểu nhầm, **không phát hành** dù hình rất nét; nếu vector lỗi font, chọn backend/font hoặc định dạng phù hợp rồi kiểm tra lại.

## 13. Bài tập tự kiểm tra

**Tình huống độc lập với ví dụ Mobile/Desktop:** đội kinh doanh muốn xuất biểu đồ tỷ lệ **đơn hàng hoàn tất trên số lượt đủ điều kiện** theo **kênh Online/Offline** trong ba tháng 09, 10 và 11/2026.

| Tháng | Kênh | Lượt đủ điều kiện | Lượt hoàn tất |
|:--|:--|--:|--:|
| 2026-09 | **Online** | **5.000** | **350** |
| 2026-09 | **Offline** | **2.500** | **250** |
| 2026-10 | Online | **5.500** | **440** |
| 2026-10 | Offline | **3.000** | **330** |
| 2026-11 | Online | **6.000** | **540** |
| 2026-11 | Offline | **3.500** | **420** |

Giả định mọi lượt đủ điều kiện nằm trong đúng một tháng/kênh, đã theo dõi đủ kết quả và không có bản ghi trùng.

**Yêu cầu — tự làm trước khi xem đáp án:**

1. Tính tỷ lệ hoàn tất cho **sáu** tổ hợp tháng–kênh.
2. Tính tổng lượt đủ điều kiện, hoàn tất và tỷ lệ **toàn kỳ** cho Online, Offline và toàn bộ dữ liệu. Giải thích vì sao không lấy trung bình giản đơn của ba tỷ lệ tháng để báo tỷ lệ chung.
3. Thiết kế **một biểu đồ hai đường**, ghi rõ trục, nhãn, màu, ký hiệu, phạm vi Y và chú thích nguồn. Nên chọn chart gì?
4. Tính thay đổi tuyệt đối theo **điểm phần trăm** của mỗi kênh từ tháng 09 sang tháng 11. Có thể gọi đó là tác động nhân quả của một chiến dịch không?
5. Nếu người nhận cần PNG **1.800×1.200 px** từ khung **6×4 inch**, phải xuất ở DPI nào? Nếu dùng `bbox_inches="tight"`, có chắc pixel đúng không?
6. Khi gửi chart cho website và báo cáo in, nên chọn định dạng gì? Nêu một kiểm tra cần làm với mỗi loại.
7. Nêu ít nhất **năm** thành phần phải lưu để có thể tái tạo biểu đồ ba tháng sau.
8. Viết hai `assert` để kiểm tra dữ liệu không có khóa tháng–kênh trùng và không có `completed>sessions`.

### 13.1. Đáp án tự đối chiếu

**1. Tỷ lệ của từng nhóm:**

```text
Online:
  09/2026 = 350/5.000 = 7%.
  10/2026 = 440/5.500 = 8%.
  11/2026 = 540/6.000 = 9%.

Offline:
  09/2026 = 250/2.500 = 10%.
  10/2026 = 330/3.000 = 11%.
  11/2026 = 420/3.500 = 12%.
```

**2. Tỷ lệ toàn kỳ (phải chia tổng tử số/tổng mẫu số):**

```text
Online:
  sessions = 5.000 + 5.500 + 6.000 = 16.500.
  completed = 350 + 440 + 540 = 1.330.
  rate = 1.330/16.500 ≈ 8,06%.

Offline:
  sessions = 2.500 + 3.000 + 3.500 = 9.000.
  completed = 250 + 330 + 420 = 1.000.
  rate = 1.000/9.000 ≈ 11,11%.

Toàn bộ:
  sessions = 16.500 + 9.000 = 25.500.
  completed = 1.330 + 1.000 = 2.330.
  rate = 2.330/25.500 ≈ 9,14%.
```

Trung bình tỷ lệ tháng của Online là 8%, **không đúng** bằng tỷ lệ gộp 8,06% vì lượng lượt tăng theo tháng; tỷ lệ chung phải dùng trọng số theo số lượt, không phải các tháng có trọng số bằng nhau.

**3. Thiết kế:** line chart hai đường với trục X = 09/2026, 10/2026, 11/2026; Y = “Tỷ lệ hoàn tất (%)”; phạm vi **0–15%** (bao hết 7–12%). Có thể chọn Online xanh dương–tròn–liền và Offline cam–vuông–đứt; chú thích “Dữ liệu giả định, completed/sessions theo tháng và kênh; không suy ra nhân quả”.

**4. Thay đổi tuyệt đối:** Online **7%→9% = +2 pp**; Offline **10%→12% = +2 pp**. Chỉ có xu hướng mô tả, **không thể quy kết chiến dịch** nếu không có thiết kế nhân quả phù hợp.

**5. Pixel và DPI:**

```text
Chiều rộng: 1.800 px / 6 inch = 300 dpi.
Chiều cao:  1.200 px / 4 inch = 300 dpi.
→ Dùng 300 dpi.
```

Nếu `bbox_inches="tight"` làm thay đổi khung, ảnh có thể **không còn chính xác 1.800×1.200 px**; phải kiểm tra file xuất hoặc dùng bố cục cố định không crop.

**6. Định dạng:** PNG phù hợp cho web nếu CMS cần raster (kiểm tra tải, chữ, kích thước ở viewport), SVG phù hợp cho web có hỗ trợ vector (kiểm tra font/khả năng tương thích); PDF thường phù hợp báo cáo in (kiểm tra font tiếng Việt, phóng lớn và chất lượng khi in). **Đừng mặc định website nào cũng hỗ trợ hoặc xử lý SVG an toàn như nhau**.

**7. Provenance:** định nghĩa metric và grain, snapshot/nguồn dữ liệu, khoảng tháng và timezone, code version, phiên bản môi trường/thư viện, chart spec (màu/trục/kích thước/DPI), tên file, kết quả QA và manifest/hash. Ít nhất năm mục đã đúng nếu bao gồm thông tin tái tạo số và hình.

**8. Assertions:** xem đoạn mã sau.

### 13.2. Python ngắn để đối chiếu bài tập

```python
import numpy as np
import pandas as pd

data = pd.DataFrame(
    [
        ("2026-09", "Online",  5000, 350),
        ("2026-09", "Offline", 2500, 250),
        ("2026-10", "Online",  5500, 440),
        ("2026-10", "Offline", 3000, 330),
        ("2026-11", "Online",  6000, 540),
        ("2026-11", "Offline", 3500, 420),
    ],
    columns=["month", "channel", "sessions", "completed"]
)

# Hai assertions được yêu cầu trong đề.
assert not data.duplicated(["month", "channel"]).any()
assert data["completed"].le(data["sessions"]).all()

# Kiểm tra bổ sung để tránh mẫu số 0 và số âm.
assert data["sessions"].gt(0).all()
assert data["completed"].ge(0).all()
assert data["sessions"].sum() == 25_500
assert data["completed"].sum() == 2_330

data["rate"] = data["completed"] / data["sessions"]
pivot = data.pivot(
    index="month", columns="channel", values="rate"
).loc[
    ["2026-09", "2026-10", "2026-11"],
    ["Online", "Offline"]
]

assert np.allclose(pivot["Online"], [0.07, 0.08, 0.09])
assert np.allclose(pivot["Offline"], [0.10, 0.11, 0.12])

totals = data.groupby("channel")[["sessions", "completed"]].sum()
totals["rate"] = totals["completed"] / totals["sessions"]
assert np.isclose(totals.loc["Online", "rate"], 1330/16500)
assert np.isclose(totals.loc["Offline", "rate"], 1000/9000)
assert np.isclose(2330/25500, 0.09137254901960784)

print("Tỷ lệ tháng:", pivot)
print("Tỷ lệ toàn kỳ:", totals["rate"])
print("Kích thước PNG mục tiêu: 1800×1200 px @300 dpi")
```

**Bài tập nâng cao tùy chọn:** biến đoạn mã trên thành hàm `plot_rate(data, x_col, group_col, numerator, denominator, output_stem)`, nhưng **chỉ cho phép tên cột hợp lệ**, có kiểm tra dữ liệu và hợp đồng định dạng trước khi lưu. Sau đó xuất PNG/SVG/PDF và tự đánh giá theo checklist ở mục 14. Không dùng một hàm tổng quát để lặng lẽ bỏ qua dòng thiếu dữ liệu.

## 14. Checklist trước khi phát hành biểu đồ

- [ ] Câu hỏi kinh doanh, người nhận và thông điệp của chart đã rõ; không gán nhân quả khi dữ liệu chỉ mô tả.
- [ ] **Grain, tử số, mẫu số, thời gian, timezone, nhóm và xử lý missing** đã được kiểm tra.
- [ ] Các phép gộp tỷ lệ dùng **tổng tử số/tổng mẫu số**, không trung bình tỷ lệ có mẫu số khác nhau mà không giải thích.
- [ ] Đã chọn **loại biểu đồ phù hợp** với danh mục, xu hướng, phân bố hoặc độ bất định.
- [ ] Trục có đơn vị, thang rõ, không cắt gây hiểu sai; legend/trật tự nhóm ổn định.
- [ ] Màu kết hợp **linestyle/marker/nhãn**, đủ tương phản và đọc được khi in trắng đen.
- [ ] Font có hỗ trợ **tiếng Việt/Unicode**, tiêu đề, tick, nguồn, chú thích không bị cắt.
- [ ] File raster có **pixel thực đúng yêu cầu**, đã tính `inches×dpi` và kiểm tra sau xuất.
- [ ] Đã chọn **PNG/SVG/PDF** theo công cụ đích; kiểm tra vector/font và khả năng nhúng thực tế.
- [ ] **Code tạo chart và export** được lưu, cùng môi trường và các phiên bản thư viện/backend quan trọng.
- [ ] Có snapshot hoặc nguồn dữ liệu versioned, định nghĩa KPI, **manifest/hash** và tên file không mập mờ.
- [ ] Biểu đồ đã được **kiểm tra bằng mã và bằng mắt** ở cỡ thật; nếu có CI/error bar phải ghi đúng phương pháp.
- [ ] Bản được **nhúng trong slide/báo cáo/web** đã được duyệt riêng, không kéo giãn hoặc mất nguồn.
- [ ] Alt text hoặc bảng dữ liệu đi kèm đã được chuẩn bị khi công cụ đích hỗ trợ.
- [ ] Không chứa dữ liệu cá nhân, token, URL nội bộ nhạy cảm hay metadata vượt phạm vi được chia sẻ.

**Ghi nhớ:** Một biểu đồ trong DATA_ANALYTICS chỉ đáng tin khi **đúng chỉ số và mẫu số**, **được thiết kế rõ ràng**, **xuất ở định dạng/kích thước phù hợp** và **có đủ dữ liệu, mã, phiên bản môi trường để tái tạo**. PNG giúp dễ nhúng, SVG/PDF giúp giữ nét vector khi được hỗ trợ; nhưng độ nét không thay thế độ chính xác. Hãy kiểm tra cả **số học, khả năng đọc, định dạng file và bản trình bày cuối** trước khi đưa hình vào quyết định kinh doanh.
