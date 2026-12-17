# Tính tỷ trọng theo hàng, theo cột và trên tổng đã lọc

Một PivotTable có thể hiển thị cùng một ô **400 nghìn VND** nhưng cho ba tỷ trọng khác nhau: **40,0%**, **36,4%** hoặc **17,4%**. Cả ba đều đúng nếu mẫu số lần lượt là **tổng hàng**, **tổng cột** và **tổng toàn PivotTable sau khi lọc**. Sai lầm phổ biến là viết trên dashboard “APP chiếm 40% doanh số” mà không nói **40% của cái gì**.

Trong **BUSINESS_INTELLIGENCE**, xây dựng báo cáo phục vụ quyết định kinh doanh không chỉ là tạo bảng và biểu đồ bằng **Excel, Power BI, Tableau hoặc Looker**. Người thiết kế còn phải chuẩn hóa định nghĩa KPI, hiểu mức chi tiết dữ liệu, chọn bộ lọc, xác minh mẫu số và tổ chức cập nhật số liệu. Bài thuộc chương **PivotTable và PivotChart**; trọng tâm là cách sử dụng **Show Values As** để tính tỷ trọng chính xác trong PivotTable và thể hiện hợp lý qua PivotChart.

Bài sử dụng một bộ giao dịch **giả định** với hai tháng, ba kênh và hai vùng, có cả đơn thanh toán và đơn hủy. Các số liệu, ngày và quy tắc nghiệp vụ chỉ dành cho thực hành; không phải dữ liệu của doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đúng **tử số và mẫu số** của **% of Row Total**, **% of Column Total** và **% of Grand Total**.
2. Tổ chức nguồn bằng **Excel Table**, lập PivotTable với Rows, Columns, Values và Filters hợp lệ.
3. Dùng **Show Values As**, phân biệt phép tính tỷ trọng với chỉ đổi **Number Format** sang Percentage.
4. Giải thích vì sao mẫu số và tỷ trọng **thay đổi khi áp dụng Report Filter, slicer hoặc lọc các trường hàng/cột**.
5. Kiểm tra số liệu, tổng hàng/cột, phần trăm, các tình huống **0, blank, thiếu dữ liệu, trùng khóa** và khác biệt do làm tròn.
6. Chọn kiểu **PivotChart** phù hợp, đặt nhãn mẫu số, và bảo đảm **Refresh** đúng dữ liệu trước khi chia sẻ.
7. Nhận diện các giới hạn khi chuyển logic này sang Data Model, DAX hoặc dashboard BI khác.

## 1. Một ô số, ba câu hỏi tỷ trọng khác nhau

### 1.1. Tỷ trọng là phép chia có ngữ cảnh

Cho một PivotTable với:

- **Rows:** Channel — WEB, APP, PARTNER.
- **Columns:** Region — Bắc, Nam.
- **Values:** SUM của giá trị đơn đã thanh toán.
- **Filters:** tháng 11/2026 và Status = PAID.

Một ô giao nhau **APP × Bắc** có giá trị **400 nghìn VND**. Các câu hỏi có thể là:

| Câu hỏi người dùng | Tỷ trọng cần tính | Mẫu số |
|---|---|---|
| Trong **APP**, Bắc đóng góp bao nhiêu? | **% of Row Total** | Tổng APP ở Bắc và Nam |
| Trong **Bắc**, APP đóng góp bao nhiêu? | **% of Column Total** | Tổng Bắc của WEB, APP, PARTNER |
| Trong **toàn bộ tập đang lọc**, APP × Bắc đóng góp bao nhiêu? | **% of Grand Total** | Tổng mọi kênh và vùng thỏa bộ lọc |

Cùng tử số 400, nhưng mẫu số lần lượt là **1.000**, **1.100** và **2.300 nghìn VND**. Vì vậy:

- **400 / 1.000 = 40,0%**.
- **400 / 1.100 ≈ 36,4%**.
- **400 / 2.300 ≈ 17,4%**.

Một nhãn “**40% doanh số**” không đủ. Nhãn rõ nghĩa hơn là **“Bắc chiếm 40,0% giá trị đơn PAID của kênh APP trong tháng 11/2026”**.

### 1.2. Ba công thức tổng quát

Gọi \(V_{ij}\) là giá trị tại hàng \(i\), cột \(j\), **sau khi áp dụng các bộ lọc của PivotTable**:

\[
\text{Tỷ trọng theo hàng}_{ij}
=\frac{V_{ij}}{\sum_j V_{ij}}\times100\%
\]

\[
\text{Tỷ trọng theo cột}_{ij}
=\frac{V_{ij}}{\sum_i V_{ij}}\times100\%
\]

\[
\text{Tỷ trọng trên tổng đã lọc}_{ij}
=\frac{V_{ij}}{\sum_i\sum_j V_{ij}}\times100\%
\]

Ba công thức trên áp dụng cho ma trận **một cấp Channel × Region**, cùng measure cộng được, các nhóm không chồng lấn, mẫu số khác 0. Khi có nhiều cấp phân cấp, subtotal hoặc measure không cộng được, phải xem **ngữ cảnh tổng tương ứng** thay vì sao chép công thức này một cách máy móc.

### 1.3. Câu hỏi phải chốt trước khi chọn chế độ

Người thiết kế nên trả lời: **“100% là của ai?”**

- 100% **từng hàng** → so cơ cấu vùng trong từng kênh.
- 100% **từng cột** → so cơ cấu kênh trong từng vùng.
- 100% **tập dữ liệu đang được lọc** → so đóng góp của mỗi giao điểm vào tổng.

Đây là ba góc phân tích khác nhau. Không dùng một phần trăm duy nhất để trả lời cả ba.

## 2. Bộ dữ liệu thực hành và quy tắc nghiệp vụ

### 2.1. Cấu trúc và phạm vi

Nguồn **tblOrders** có **một dòng cho một OrderID**, gồm:

| Cột | Ý nghĩa | Kiểm tra bắt buộc |
|---|---|---|
| **OrderID** | Khóa đơn trong nguồn giả định | Không rỗng, không trùng |
| **OrderDate** | Ngày phát sinh đơn | Kiểu Date thực sự của Excel |
| **Channel** | WEB, APP, PARTNER | Mã kênh được chuẩn hóa |
| **Region** | Bắc, Nam | Mỗi đơn thuộc đúng một vùng trong bộ mẫu |
| **Status** | PAID hoặc CANCELLED | Chỉ PAID được tính vào chỉ số |
| **OrderAmountK** | Giá trị đơn, **đơn vị nghìn VND** | Là số, không cộng trùng OrderID |
| **MonthKey** | Tháng phát sinh, định dạng yyyy-mm | Cột tính từ OrderDate |

**Grain:** một dòng/OrderID trong một hệ thống nguồn giả định; không có nhiều dòng hàng, hoàn tiền hoặc nhiều snapshot cho cùng đơn. Nếu dữ liệu thật ở grain dòng hàng hoặc nhiều lần thanh toán, phải chuẩn hóa trước khi dùng SUM và COUNT theo đơn.

Chỉ số trong bài là **Paid Order Amount = tổng OrderAmountK của các đơn Status = PAID**. Đây là giá trị đơn đã thanh toán theo giả định học tập, **không phải doanh thu thuần kế toán**; bộ mẫu không có phí, thuế, chiết khấu hay hoàn tiền.

Quy ước **OrderAmountK = 100** nghĩa là **100 nghìn VND = 100.000 VND**. Vì vậy tổng **2.300** trong bảng thực hành tương đương **2.300.000 VND**. Không thay đổi đơn vị khi chuyển từ bảng sang biểu đồ.

### 2.2. Dữ liệu tháng 11/2026 — 12 đơn PAID

| OrderID | OrderDate | Channel | Region | Status | OrderAmountK |
|---|---|---|---|---|---:|
| O001 | 02/11/2026 | WEB | Bắc | PAID | 100 |
| O002 | 03/11/2026 | WEB | Bắc | PAID | 200 |
| O003 | 04/11/2026 | WEB | Nam | PAID | 200 |
| O004 | 05/11/2026 | WEB | Nam | PAID | 100 |
| O005 | 06/11/2026 | APP | Bắc | PAID | 300 |
| O006 | 07/11/2026 | APP | Bắc | PAID | 100 |
| O007 | 08/11/2026 | APP | Nam | PAID | 200 |
| O008 | 09/11/2026 | APP | Nam | PAID | 400 |
| O009 | 10/11/2026 | PARTNER | Bắc | PAID | 100 |
| O010 | 11/11/2026 | PARTNER | Bắc | PAID | 300 |
| O011 | 12/11/2026 | PARTNER | Nam | PAID | 200 |
| O012 | 13/11/2026 | PARTNER | Nam | PAID | 100 |

### 2.3. Dữ liệu tháng 12/2026 — 6 đơn PAID

| OrderID | OrderDate | Channel | Region | Status | OrderAmountK |
|---|---|---|---|---|---:|
| O013 | 02/12/2026 | WEB | Bắc | PAID | 150 |
| O014 | 03/12/2026 | WEB | Nam | PAID | 350 |
| O015 | 04/12/2026 | APP | Bắc | PAID | 500 |
| O016 | 05/12/2026 | APP | Nam | PAID | 100 |
| O017 | 06/12/2026 | PARTNER | Bắc | PAID | 50 |
| O018 | 07/12/2026 | PARTNER | Nam | PAID | 350 |

### 2.4. Hai đơn CANCELLED — nguồn có nhưng không thuộc KPI

| OrderID | OrderDate | Channel | Region | Status | OrderAmountK |
|---|---|---|---|---|---:|
| O019 | 14/11/2026 | WEB | Bắc | CANCELLED | 500 |
| O020 | 08/12/2026 | PARTNER | Nam | CANCELLED | 700 |

**Tổng 20 dòng:** 18 PAID và 2 CANCELLED. Giá trị OrderAmountK ở dòng CANCELLED là giá trị ghi trên đơn **trước khi hủy**, **không phải tiền đã thanh toán**. Phải lọc Status = PAID để tính đúng chỉ số.

Các ngày chỉ là ngày phát sinh trong mẫu. **Không suy ra cả tháng 12 đã hoàn chỉnh** từ tập dữ liệu này; các phần trăm tính trên **phạm vi nguồn đã cung cấp và bộ lọc đang chọn**.

### 2.5. Các tổng kiểm soát độc lập

| Phạm vi | Bắc (nghìn VND) | Nam (nghìn VND) | Tổng (nghìn VND) |
|---|---:|---:|---:|
| **11/2026, PAID** | **1.100** | **1.200** | **2.300** |
| **12/2026, PAID** | **700** | **800** | **1.500** |
| **Cả hai tháng, PAID** | **1.800** | **2.000** | **3.800** |

Nếu **không** lọc Status, tổng cả 20 dòng sẽ là **3.800 + 500 + 700 = 5.000 nghìn VND**. Đây là lỗi phạm vi KPI, không phải lỗi tính phần trăm của PivotTable.

## 3. Tạo Excel Table nguồn và PivotTable

### 3.1. Tạo tblOrders

1. Tại sheet **Orders**, nhập tiêu đề **OrderID, OrderDate, Channel, Region, Status, OrderAmountK** vào A1:F1.
2. Nhập 20 đơn O001–O020 như mục 2, đảm bảo OrderDate thực sự là **Date**, OrderAmountK là **Number** và OrderID duy nhất.
3. Chọn vùng **A1:F21**, nhấn **Ctrl + T** (hoặc **Insert → Table**) và xác nhận **My table has headers**.
4. Trong **Table Design**, đặt Table Name là **tblOrders**.
5. Thêm cột **MonthKey** trong Table bằng calculated column:

~~~excel
=TEXT([@OrderDate],"yyyy-mm")
~~~

6. Kiểm kết quả MonthKey chỉ gồm **2026-11** và **2026-12**. Nếu dùng Timeline theo ngày, cần dùng **OrderDate kiểu Date**, không dùng MonthKey văn bản.

Table giúp nguồn Pivot có tên ổn định và có thể nới vùng khi thêm giao dịch. Tuy nhiên **Table tự mở rộng không đồng nghĩa PivotTable tự refresh**; đây là hai bước vận hành khác nhau.

### 3.2. Tạo PivotTable đầu tiên

1. Chọn một ô trong **tblOrders**.
2. Chọn **Insert → PivotTable**.
3. Kiểm tra nguồn là **tblOrders** và tạo Pivot ở sheet mới, đặt tên **PivotShare**.
4. Kéo các trường vào vị trí:

| Vùng PivotTable | Trường |
|---|---|
| **Rows** | Channel |
| **Columns** | Region |
| **Values** | OrderAmountK, tổng hợp **Sum** |
| **Filters** | MonthKey; Status |

5. Chọn **MonthKey = 2026-11** và **Status = PAID**.
6. Đổi nhãn measure thành **“Giá trị PAID (nghìn VND)”** hoặc nhãn tương tự, bảo đảm không trùng tên trường nguồn theo quy tắc Excel.
7. Bật **Grand Totals** cho hàng và cột trong PivotTable nếu đang bị ẩn, để dễ kiểm các mẫu số.

**Quan trọng:** Excel có thể tự chọn **Count of OrderAmountK** khi cột chứa số dưới dạng văn bản hoặc có dữ liệu không đồng nhất. Hãy kiểm **Value Field Settings → Summarize Values By → Sum**. Nếu dùng Count, tỷ trọng trả về sẽ là **tỷ trọng số dòng**, không phải **tỷ trọng tiền**.

### 3.3. PivotTable giá trị gốc phải đúng trước khi chia tỷ trọng

Với lọc **2026-11 + PAID**, kết quả kỳ vọng:

| Channel | Bắc | Nam | Grand Total |
|---|---:|---:|---:|
| **WEB** | **300** | **300** | **600** |
| **APP** | **400** | **600** | **1.000** |
| **PARTNER** | **400** | **300** | **700** |
| **Grand Total** | **1.100** | **1.200** | **2.300** |

**Đơn vị toàn bảng: nghìn VND.**

Nếu khác bảng này, **chưa chuyển sang Show Values As**. Hãy kiểm: bộ lọc Status, MonthKey, kiểu số, dữ liệu trùng, tên trường, vùng nguồn và Pivot refresh.

## 4. Tính tỷ trọng theo hàng — % of Row Total

### 4.1. Câu hỏi và công thức

**“Trong từng kênh, Bắc và Nam đóng góp bao nhiêu phần trăm tiền PAID?”**

Với hàng APP:

- Bắc = **400 / 1.000 = 40,0%**.
- Nam = **600 / 1.000 = 60,0%**.
- Tổng hai vùng trong hàng APP = **100,0%**.

Mỗi hàng có **mẫu số riêng**: WEB chia cho 600, APP chia cho 1.000, PARTNER chia cho 700.

### 4.2. Thao tác trong PivotTable

1. Bấm chuột phải một ô giá trị trong Pivot, ví dụ **APP × Bắc = 400**.
2. Chọn **Show Values As → % of Row Total**. Hoặc vào **Value Field Settings → Show Values As**.
3. Đặt định dạng số: **Number Format → Percentage**, một chữ số thập phân; nên đổi caption thành **“% trong kênh”**.
4. Kiểm cả ô APP/Bắc lẫn hàng WEB, PARTNER và tổng hàng.

**Đừng chỉ chọn Percentage ở định dạng ô:** nếu measure vẫn là Sum = 400, định dạng Percentage có thể hiển thị **40.000%** thay vì 40,0%. Phải thay **cách tính** bằng Show Values As trước, sau đó mới định dạng hiển thị.

### 4.3. Kết quả tỷ trọng theo hàng

| Channel | Bắc: % trong kênh | Nam: % trong kênh | Tổng hàng |
|---|---:|---:|---:|
| WEB | **50,0%** | **50,0%** | **100,0%** |
| APP | **40,0%** | **60,0%** | **100,0%** |
| PARTNER | **57,1%** | **42,9%** | **100,0%** |

Một câu kết luận hợp lệ: **“Trong kênh APP của tháng 11, vùng Nam đóng góp 60,0% giá trị đơn PAID của APP.”**

Một câu **sai**: “Nam chiếm 60% doanh số toàn bộ tháng 11.” Vì Nam toàn bộ bằng **1.200/2.300 ≈ 52,2%**, không phải 60,0%.

### 4.4. Ý nghĩa Grand Total trong chế độ theo hàng

Ở phần giao nhau, mỗi **hàng kênh** cộng thành 100%. Nhưng ở **dòng Grand Total**, Bắc và Nam có thể lần lượt là:

- Bắc = **1.100 / 2.300 ≈ 47,8%**.
- Nam = **1.200 / 2.300 ≈ 52,2%**.

Không được cộng **100% + 100% + 100% = 300%** rồi gọi là cơ cấu tổng. Các 100% đó có **mẫu số khác nhau**. Muốn cơ cấu tổng theo vùng, phải chia tổng vùng cho tổng của mọi vùng trong tập được chọn.

## 5. Tính tỷ trọng theo cột — % of Column Total

### 5.1. Câu hỏi và công thức

**“Trong mỗi vùng, kênh nào đóng góp bao nhiêu phần trăm giá trị PAID?”**

Với cột **Bắc**:

- WEB = **300 / 1.100 ≈ 27,3%**.
- APP = **400 / 1.100 ≈ 36,4%**.
- PARTNER = **400 / 1.100 ≈ 36,4%**.

Với cột **Nam**:

- WEB = **300 / 1.200 = 25,0%**.
- APP = **600 / 1.200 = 50,0%**.
- PARTNER = **300 / 1.200 = 25,0%**.

### 5.2. Thao tác

Từ bản Pivot nguồn hoặc từ một bản sao Pivot:

1. Bấm một ô của measure giá trị.
2. Chọn **Show Values As → % of Column Total**.
3. Đặt Number Format là Percentage, 1 chữ số thập phân.
4. Đổi tên thành **“% trong vùng”** và xác nhận Bắc/Nam đều có tổng cột bằng 100%.

### 5.3. Kết quả tỷ trọng theo cột

| Channel | Bắc: % trong vùng | Nam: % trong vùng |
|---|---:|---:|
| WEB | **27,3%** | **25,0%** |
| APP | **36,4%** | **50,0%** |
| PARTNER | **36,4%** | **25,0%** |
| **Tổng cột** | **100,0%** | **100,0%** |

**Câu đọc đúng:** “Trong vùng Nam, APP chiếm **50,0%** giá trị PAID tháng 11 của cả ba kênh.”

**Câu đọc sai:** “Một nửa giá trị của APP nằm ở Nam.” Để trả lời câu ấy phải dùng **% of Row Total**, cho kết quả **60,0%**.

### 5.4. Vì sao phần trăm mỗi cột có thể không cộng đúng 100,0% sau làm tròn?

Ở cột Bắc, **27,3 + 36,4 + 36,4 = 100,1%**. Đây là sai lệch **0,1 điểm phần trăm do làm tròn hiển thị**; các tỷ lệ chính xác là 300/1.100, 400/1.100 và 400/1.100, tổng bằng 100%. Không sửa dữ liệu nguồn hay tự ý giảm 0,1% của một nhóm chỉ để bảng nhìn đẹp hơn.

Nếu chênh lệch lớn hơn mức làm tròn hợp lý, hãy kiểm bộ lọc, dữ liệu thiếu hoặc cách sử dụng subtotal.

## 6. Tính tỷ trọng trên tổng đã lọc — % of Grand Total

### 6.1. Câu hỏi và công thức

**“Mỗi tổ hợp kênh × vùng đóng góp bao nhiêu vào tổng của toàn bộ giao dịch đang được PivotTable chọn?”**

Với lọc **MonthKey = 2026-11, Status = PAID**, mẫu số **2.300 nghìn VND**:

| Channel | Bắc: % tổng lọc | Nam: % tổng lọc | Tổng kênh / tổng lọc |
|---|---:|---:|---:|
| WEB | **13,0%** | **13,0%** | **26,1%** |
| APP | **17,4%** | **26,1%** | **43,5%** |
| PARTNER | **17,4%** | **13,0%** | **30,4%** |
| **Tổng vùng / tổng lọc** | **47,8%** | **52,2%** | **100,0%** |

Các ô phần trăm là tỷ lệ **theo cùng một mẫu số 2.300**, nên về mặt chính xác các ô của sáu tổ hợp cộng thành 100%. Khi hiển thị một chữ số thập phân, tổng các nhãn có thể lệch nhẹ do làm tròn.

### 6.2. Thao tác

1. Tại measure **Sum of OrderAmountK**, chọn **Value Field Settings → Show Values As → % of Grand Total**.
2. Đặt **Number Format → Percentage** và tên measure **“% tổng PAID đang lọc”**.
3. Kiểm **APP × Bắc = 400/2.300 ≈ 17,4%** và ô **Grand Total = 100%**.
4. Hiện bộ lọc tháng và trạng thái trong header của bảng hoặc trang báo cáo.

**Từ “Grand Total” không đồng nghĩa “toàn công ty” hoặc “toàn bộ lịch sử”.** Nó chỉ là tổng giá trị nằm trong **phạm vi các mục đang được PivotTable tính**, sau các bộ lọc có hiệu lực.

### 6.3. Ba tỷ trọng đặt cạnh nhau

| Ô minh họa | Tử số | Mẫu số | Kết quả |
|---|---:|---:|---:|
| APP × Bắc, **% of Row Total** | 400 | APP = 1.000 | **40,0%** |
| APP × Bắc, **% of Column Total** | 400 | Bắc = 1.100 | **36,4%** |
| APP × Bắc, **% of Grand Total** | 400 | Tổng lọc = 2.300 | **17,4%** |

Khi đọc kết quả, nói đầy đủ **tháng, Status, đơn vị, nhóm ở tử số và mẫu số**. Cùng một điểm dữ liệu không mâu thuẫn chỉ vì ba cách chia khác nhau.

## 7. Bộ lọc thay đổi mẫu số như thế nào?

### 7.1. “Tổng đã lọc” là tổng động

Giả sử Pivot ban đầu đã chọn **2026-11 + PAID**, tổng **2.300**. Người dùng đổi Filter tháng thành **2026-12**, cùng Status = PAID. Khi đó:

| Channel | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| WEB | 150 | 350 | **500** |
| APP | 500 | 100 | **600** |
| PARTNER | 50 | 350 | **400** |
| **Grand Total** | **700** | **800** | **1.500** |

Ô **APP × Bắc** lúc này có tử số **500**, nhưng quan trọng hơn là **mẫu số thuộc tập tháng 12**:

| Tỷ trọng APP × Bắc, 12/2026 PAID | Phép chia | Kết quả |
|---|---|---:|
| **% theo hàng** | 500 / 600 | **83,3%** |
| **% theo cột** | 500 / 700 | **71,4%** |
| **% của tổng đã lọc** | 500 / 1.500 | **33,3%** |

Một báo cáo đổi tháng nhưng vẫn ghi “mẫu số 2.300” sẽ gây hiểu lầm ngay cả khi Pivot đã tính đúng phần trăm tháng 12.

### 7.2. Chọn cả hai tháng

Với **2026-11 + 2026-12**, Status vẫn là PAID:

| Channel | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| WEB | **450** | **650** | **1.100** |
| APP | **900** | **700** | **1.600** |
| PARTNER | **450** | **650** | **1.100** |
| **Grand Total** | **1.800** | **2.000** | **3.800** |

APP × Bắc = **900**:

- Theo hàng: **900 / 1.600 = 56,25%**.
- Theo cột: **900 / 1.800 = 50,0%**.
- Theo tổng đã lọc: **900 / 3.800 ≈ 23,7%**.

Đừng cộng **40% của tháng 11** với **83,3% của tháng 12** để suy ra cơ cấu hai tháng. Phải **cộng tử số và mẫu số đúng phạm vi** rồi chia lại.

### 7.3. Chỉ xem vùng Bắc

Nếu lọc **Region = Bắc**, giữ tháng 11 và PAID:

- Tổng được chọn = **1.100**.
- APP × Bắc = **400**.
- Trong **hàng APP đang hiển thị**, chỉ còn cột Bắc nên **% of Row Total = 400/400 = 100%**.
- Trong **cột Bắc**, APP chiếm **400/1.100 ≈ 36,4%**.
- Trên **Grand Total đã lọc**, APP/Bắc cũng là **400/1.100 ≈ 36,4%**.

**100% ở hàng APP không có nghĩa APP bán 100% ở Bắc trong cả bộ dữ liệu gốc.** Nó chỉ nói rằng **100% giá trị APP đang hiển thị sau khi lọc Region = Bắc** nằm ở cột Bắc. Mẫu số đã thay đổi do người dùng loại vùng Nam khỏi phạm vi báo cáo.

Đây là lý do tỷ trọng từ một PivotTable đã lọc **không được sử dụng như tỷ trọng của toàn bộ tổ chức** mà không nói rõ các nhóm bị loại.

### 7.4. Chỉ giữ hai kênh WEB và APP

Lọc Channel chỉ gồm **WEB, APP**, tháng 11 và PAID:

- Tổng đã lọc = **600 + 1.000 = 1.600**.
- Cột Bắc = **300 + 400 = 700**.
- APP/Bắc có giá trị **400**.
- **% theo hàng = 400/1.000 = 40,0%** (không đổi vì hai vùng của APP vẫn còn).
- **% theo cột = 400/700 ≈ 57,1%** (tăng vì PARTNER đã bị loại).
- **% tổng đã lọc = 400/1.600 = 25,0%**.

Một bộ lọc có thể **không ảnh hưởng tỷ trọng theo hàng**, nhưng làm thay đổi tỷ trọng theo cột và Grand Total. Luôn xác định **tầng dữ liệu nào bị lọc**.

### 7.5. Cảnh báo về các loại lọc

- **Report Filter:** ví dụ MonthKey, Status.
- **Slicer:** điều khiển trực quan các trường như Channel, Region hoặc MonthKey.
- **Filter trên Row Labels/Column Labels:** ẩn bớt các nhóm Channel/Region khỏi Pivot.
- **Timeline:** lọc trường ngày đúng kiểu Date trên những phiên bản hỗ trợ.
- **Value Filter / Top N:** chỉ giữ một số nhóm theo giá trị — có thể làm **mẫu số thay đổi theo nhóm được giữ lại**, khiến phần trăm không đại diện toàn bộ tập ban đầu.

Không phải mọi loại filter hoạt động giống nhau trong mọi engine, nhất là khi PivotTable dùng **Data Model/OLAP** và custom measures. Với PivotTable thường trong bài, **Show Values As** lấy ngữ cảnh các mục đang tham gia tổng Pivot. Trong bài toán DAX, tỷ trọng còn phụ thuộc cách measure loại/giữ bộ lọc.

## 8. Dùng slicer và báo cáo tỷ trọng an toàn

### 8.1. Thiết lập slicer

1. Chọn PivotTable, vào **PivotTable Analyze → Insert Slicer** (tên menu có thể khác theo phiên bản).
2. Chọn **MonthKey**, **Channel** hoặc **Region** nếu phù hợp. Có thể giữ Status ở Report Filter và khóa quy trình lọc **PAID**.
3. Đổi tên slicer rõ ràng: **“Tháng dữ liệu”**, **“Kênh được tính”**, **“Vùng được tính”**.
4. Thử chọn lần lượt **2026-11**, **2026-12**, rồi **cả hai**.
5. Kiểm **Grand Total số tiền** theo bảng mục 7 và các phần trăm APP/Bắc tương ứng.
6. Nếu dùng nhiều PivotTable, dùng chức năng **Report Connections / PivotTable Connections** khi cùng Pivot cache/nguồn cho phép, và kiểm những Pivot nào thực sự bị slicer điều khiển.

**Không giả định** một slicer trên trang báo cáo luôn lọc mọi PivotTable và PivotChart. Nếu hai bảng dùng nguồn hoặc cache khác nhau, người dùng có thể thấy **hai mẫu số không nhất quán** dù nhãn trên trang chỉ có một bộ lọc.

### 8.2. Header thông tin dữ liệu nên đi cùng phần trăm

Ví dụ:

~~~text
TỶ TRỌNG GIÁ TRỊ ĐƠN ĐÃ THANH TOÁN
Kỳ: 11/2026 | Status: PAID
Kênh: WEB + APP + PARTNER | Vùng: Bắc + Nam
Mẫu số Grand Total: 2.300 nghìn VND
Đơn vị nguồn: nghìn VND
Ghi chú: dữ liệu giả định; phạm vi là nguồn đã tải, không xác nhận đầy đủ cả kỳ
~~~

Nếu user chọn **Region = Bắc**, header phải cập nhật thành **Vùng: Bắc** và mẫu số **1.100**. Không viết dòng “toàn quốc” cố định khi bộ lọc địa lý thay đổi.

### 8.3. Khi nào cần khóa bộ lọc nghiệp vụ?

Trong ví dụ, **Status = PAID** là một điều kiện của KPI. Nếu người dùng xóa filter và tính thêm CANCELLED, Pivot có thể hiện tổng **5.000** cho cả hai tháng, và toàn bộ phần trăm đã đổi nghĩa. Các cách kiểm soát:

- Ở báo cáo chính thức, tạo nguồn trung gian **đã lọc PAID** hoặc measure có điều kiện được phê duyệt.
- Nếu vẫn cho người dùng đổi Status để phân tích, đổi tên chỉ số rõ: **“Giá trị đơn theo Status được chọn”**, không gọi chung Paid Order Amount.
- Ghi rõ filter đang áp dụng và đối soát kết quả với định nghĩa gốc.

**Bộ lọc giao diện không tự thay thế hợp đồng KPI.**

## 9. Ba bản PivotTable và PivotChart nên được trình bày thế nào?

### 9.1. Tạo nhiều cách nhìn từ cùng một giá trị nguồn

Có hai cách thực hành:

**Cách A — Ba PivotTable riêng:** Sao chép PivotTable đã đối soát rồi đặt mỗi bản ở một vùng/sheet, cùng nguồn và cùng filter. Bản 1 là **% Row**, bản 2 là **% Column**, bản 3 là **% Grand Total**. Ưu điểm: nhãn và mẫu số rõ, ít nhầm lẫn; nhược điểm: phải quản lý kết nối slicer, refresh và đồng nhất filter cho cả ba.

**Cách B — Cùng PivotTable nhiều Values:** Kéo **OrderAmountK** vào Values nhiều lần, rồi đặt từng Value Field thành **Sum**, **% Row**, **% Column** hoặc **% Grand Total**. Excel sẽ thêm vùng/nhãn **Values** vào một trục để hiển thị nhiều measure; bảng có thể rất rộng. Cần đổi tên measure, định dạng và không để các tỷ trọng cạnh nhau mà thiếu mô tả mẫu số.

**Đề xuất cho người mới học:** bắt đầu từ một Pivot giá trị gốc, sao chép thành ba Pivot tỷ trọng và kiểm từng mẫu số. Khi đã quen, có thể gộp các bản nếu giao diện đủ rõ.

### 9.2. Chọn biểu đồ theo câu hỏi

| Câu hỏi | Cách trình bày | Lưu ý |
|---|---|---|
| Trong mỗi kênh, cơ cấu Bắc/Nam ra sao? | **100% stacked bar** theo Channel | Mỗi thanh = 100% trong **hàng kênh** |
| Trong mỗi vùng, cơ cấu WEB/APP/PARTNER ra sao? | **100% stacked column/bar** theo Region | Mỗi cột = 100% trong **vùng** |
| Tổ hợp nào chiếm nhiều nhất trong tổng đã lọc? | Bảng/heatmap có **% Grand Total**, hoặc thanh sắp theo phần trăm | Mỗi ô cùng mẫu số Grand Total |
| Cần cả số tiền và tỷ trọng | Bảng có **AmountK** + cột phần trăm phù hợp | Không thay số tiền bằng phần trăm ở mọi nơi |
| Cần so tỷ trọng qua tháng | Hai Pivot/biểu đồ cùng cách chia và phạm vi có thể so | Mẫu số khác theo kỳ, phải ghi rõ |

**100% stacked bar/column** tự chuẩn hóa từng thanh/cột theo cấu trúc series, nên cần xác minh **đúng hướng 100%** và nguồn dữ liệu. Nếu biểu đồ vẽ cơ cấu theo kênh, đặt Channel làm nhóm thanh và Region làm phần xếp chồng. Nếu muốn cơ cấu theo vùng, đảo vai trò nhóm/series cho đúng.

Một biểu đồ có 100% ở từng thanh **không tự cho biết quy mô tiền**: WEB 600 và APP 1.000 đều thành thanh dài bằng nhau. Có thể đặt thêm **tổng giá trị** cạnh nhãn hoặc cung cấp bảng số để tránh người dùng nhầm cơ cấu với doanh số.

### 9.3. Tạo PivotChart từ Pivot

1. Chọn một PivotTable đã đặt đúng phép tính và filter.
2. Chọn **PivotTable Analyze → PivotChart** hoặc **Insert → PivotChart** theo phiên bản.
3. Dùng biểu đồ thanh/cột thích hợp với tỷ trọng; bật **Data Labels** nếu giúp đọc.
4. Đặt tiêu đề chính xác, ví dụ **“Cơ cấu vùng trong từng kênh — 11/2026, PAID (%)”**.
5. Kiểm trục phần trăm 0–100% và chú giải nhóm.
6. Thử slicer chọn tháng 12: kết quả phải thay đổi theo số đã kiểm, không giữ nhãn 11/2026 cố định.

**PivotChart phản ánh ngữ cảnh PivotTable**, nhưng hiển thị phần trăm có thể khác theo kiểu visual/series. Đọc tooltip và nhãn, so lại bảng Pivot trước khi chia sẻ.

### 9.4. Màu, chú giải và khả năng tiếp cận

- Giữ mã màu **Bắc/Nam** nhất quán khi một hình biểu diễn vùng; hoặc mã màu **WEB/APP/PARTNER** khi một hình biểu diễn kênh. Đừng gán cùng màu cho hai ý nghĩa độc lập trong cùng hình.
- Có **nhãn số, tên nhóm và ký hiệu**, không yêu cầu phân biệt chỉ bằng màu.
- Với % Grand Total, ghi **mẫu số đang lọc** ở tiêu đề phụ hoặc chú thích.
- Với 100% stacked, bật bảng số gốc khi người dùng cần biết quy mô tiền.
- Chú giải không chỉ ghi “Series 1 / Series 2”; cần chỉ rõ kênh/vùng hoặc loại tỷ trọng.

## 10. Các trường hợp dễ gây sai và cách xử lý

### 10.1. Lọc hết dữ liệu hoặc mẫu số bằng 0

Nếu không còn đơn PAID trong phạm vi đang chọn, tỷ trọng \(0/0\) **không xác định**. Không hiển thị **0%** hoặc **100%** như thể đã có dữ liệu để phân chia.

Trong Excel PivotTable, khi không có dòng phù hợp hoặc có lỗi chia, cách hiển thị phụ thuộc thiết lập và nguồn. Nên nêu **“Không có dữ liệu hợp lệ cho bộ lọc hiện tại”**, kiểm các tổng gốc, và đặt quy tắc KPI cho trường hợp mẫu số bằng 0.

### 10.2. Dữ liệu NULL/blank và vùng chưa bao phủ

**Giá trị trống** không đồng nghĩa **0 hợp lệ**:

- 0 đã kiểm chứng: thực sự không có giá trị theo KPI, có thể là một phần tử số học.
- Blank vì không ghi nhận vùng/đơn: có thể bị nhóm vào **(blank)** hoặc bị loại, cần định nghĩa.
- Thiếu nguồn: không được công bố tỷ trọng “chính thức” cho tổng toàn bộ nếu phạm vi chưa đủ.

Nếu APP/Bắc chưa được nạp vì lỗi pipeline, một phần trăm của vùng Bắc có thể vẫn cộng thành **100%** trên các nhóm còn lại, nhưng đó là **100% của tập thiếu**. Kiểm nguồn và **coverage** trước khi tin biểu đồ.

### 10.3. Đếm giao dịch khác cộng giá trị giao dịch

Nếu Values = **Count of OrderID**, thì:

\[
\frac{\text{số đơn APP/Bắc}}{\text{số đơn toàn vùng Bắc}}
\]

là **tỷ trọng số đơn**, không phải tỷ trọng **OrderAmountK**. Trong bộ mẫu, đơn có giá trị khác nhau; không được lấy phần trăm của Count rồi mô tả là phần trăm doanh số.

Nếu một OrderID có nhiều dòng hàng, **Count of OrderID** còn có thể đếm trùng đơn. Khi cần số đơn duy nhất phải chuẩn hóa grain hoặc sử dụng **Distinct Count** trong Data Model nếu cấu hình và môi trường hỗ trợ, với kiểm thử tương ứng.

### 10.4. Subtotal và phân cấp nhiều tầng

Với **Rows = Channel → ProductCategory**, Excel có thể hiện tỷ trọng theo hàng, theo cha hoặc trên tổng tùy cách cấu hình. Cần phân biệt:

- **% of Row Total**: theo tổng hàng tương ứng với chiều cột đang hiển thị.
- **% of Parent Row Total**: tỷ trọng giá trị so với **nhóm cha** trong một phân cấp (chế độ riêng).
- **% of Grand Total**: so với tổng tập dữ liệu được Pivot tính.

Không coi **% of Parent Row Total** và **% of Row Total** là hai tên của cùng một phép tính. Nếu cần “mỗi danh mục sản phẩm chiếm bao nhiêu trong kênh”, hãy chọn đúng kiểu so với parent và kiểm tổng.

### 10.5. Hiển thị Grand Total và phạm vi tính

Ẩn hàng/cột Grand Total để làm giao diện gọn **không làm rõ mẫu số cho người xem**. Nên có ít nhất một chỗ thể hiện tổng làm mẫu số và tiêu đề chỉ ra tập lọc. Nếu subtotal bị ẩn, cần giữ phép đối soát ở sheet **Checks** hoặc một bản Pivot kỹ thuật.

### 10.6. Số phần trăm không được cộng chồng qua kỳ

Ví dụ APP/Bắc có **17,4%** tổng tháng 11 và **33,3%** tổng tháng 12. Không kết luận tỷ trọng hai tháng là **50,7%**. Tỷ trọng hợp nhất đúng là:

\[
\frac{400+500}{2300+1500}
=\frac{900}{3800}\approx23{,}7\%.
\]

Công thức chung cho tỷ trọng gộp là **tổng tử số / tổng mẫu số**. Có thể viết dưới dạng trung bình có trọng số theo mẫu số, nhưng không lấy **trung bình giản đơn** khi hai kỳ có quy mô khác nhau.

## 11. Đối soát bằng Excel, không chỉ tin con số trong Pivot

### 11.1. Công thức kiểm số tiền ngoài Pivot

Giả sử nguồn là **tblOrders**. Đối soát **APP/Bắc, tháng 11, PAID**:

~~~excel
=SUMIFS(
    tblOrders[OrderAmountK],
    tblOrders[Channel],"APP",
    tblOrders[Region],"Bắc",
    tblOrders[Status],"PAID",
    tblOrders[MonthKey],"2026-11"
)
~~~

**Kết quả: 400 nghìn VND.**

Tổng APP, tháng 11, PAID:

~~~excel
=SUMIFS(
    tblOrders[OrderAmountK],
    tblOrders[Channel],"APP",
    tblOrders[Status],"PAID",
    tblOrders[MonthKey],"2026-11"
)
~~~

**Kết quả: 1.000 nghìn VND.**

Tổng Bắc, tháng 11, PAID:

~~~excel
=SUMIFS(
    tblOrders[OrderAmountK],
    tblOrders[Region],"Bắc",
    tblOrders[Status],"PAID",
    tblOrders[MonthKey],"2026-11"
)
~~~

**Kết quả: 1.100 nghìn VND.**

Tổng tất cả, tháng 11, PAID:

~~~excel
=SUMIFS(
    tblOrders[OrderAmountK],
    tblOrders[Status],"PAID",
    tblOrders[MonthKey],"2026-11"
)
~~~

**Kết quả: 2.300 nghìn VND.**

Các công thức dùng **dấu phẩy** để phân cách đối số; một số thiết lập Excel theo ngôn ngữ dùng **dấu chấm phẩy**. Kiểm cột MonthKey đang lưu đúng chuỗi **2026-11**. Các công thức này không tự biết slicer Pivot; chúng dùng **điều kiện được khai báo rõ**, nên là phép kiểm độc lập cho ngữ cảnh filter mẫu.

### 11.2. Kiểm phần trăm từ bốn tổng trên

Trong sheet Checks có thể đặt:

| Chỉ số | Phép tính | Kỳ vọng |
|---|---|---:|
| Ô APP/Bắc | SUMIFS theo APP + Bắc + PAID + 2026-11 | **400** |
| Tổng APP | SUMIFS theo APP + PAID + 2026-11 | **1.000** |
| Tổng Bắc | SUMIFS theo Bắc + PAID + 2026-11 | **1.100** |
| Tổng đang lọc | SUMIFS theo PAID + 2026-11 | **2.300** |
| **% hàng** | 400 / 1.000 | **40,0%** |
| **% cột** | 400 / 1.100 | **36,4%** |
| **% tổng** | 400 / 2.300 | **17,4%** |

Nếu một ô Pivot khác với SUMIFS, hãy kiểm thứ tự: **nguồn và kiểu dữ liệu → grain/khóa → filter → Summarize Values By → Show Values As → refresh**. Không chỉnh một tỷ lệ bằng tay để ép khớp.

### 11.3. Kiểm cả số dòng và trạng thái

Trước khi chuyển sang phần trăm, xác nhận:

- **20 dòng nguồn**, 20 OrderID duy nhất.
- **18 dòng PAID**, **2 dòng CANCELLED**.
- **12 PAID tháng 11**, **6 PAID tháng 12**.
- Tổng PAID **2.300** tháng 11 và **1.500** tháng 12, cộng **3.800 nghìn VND**.
- Không lọc Status sẽ có thêm **1.200 nghìn VND** từ hai dòng hủy, nâng tổng lên **5.000**.

Những kiểm tra này giúp phân biệt lỗi **dữ liệu hoặc phạm vi** với lỗi **tỷ trọng**.

### 11.4. Sai lệch làm tròn

Khi hiển thị phần trăm một chữ số thập phân, tổng nhãn có thể **99,9%** hoặc **100,1%**. Hãy kiểm tỷ trọng **trước khi làm tròn** và giữ số liệu gốc. Chỉ điều chỉnh trình bày (ví dụ thêm chữ “xấp xỉ”) khi cần; **không tự sửa giá trị tính toán** để khớp số 100% hiển thị.

## 12. Refresh, bộ nhớ Pivot và quy trình phát hành

### 12.1. Thêm giao dịch không đồng nghĩa báo cáo đã cập nhật

Một nguồn Excel Table có thể nới thêm dòng mới, nhưng PivotTable dùng **cache**; thông thường người dùng cần **Refresh** để Pivot đọc bản dữ liệu mới. PivotChart và slicer gắn với Pivot cũng cần được kiểm sau refresh.

Nếu dữ liệu đến qua Power Query hoặc kết nối ngoài:

~~~mermaid
flowchart TD
    A["Nguồn giao dịch mới"] --> B["Import / Power Query refresh nếu có"]
    B --> C["tblOrders: dữ liệu và schema đúng"]
    C --> D["Kiểm OrderID, Status, ngày, AmountK"]
    D --> E["Refresh PivotTable / PivotChart"]
    E --> F["Áp dụng bộ lọc và Show Values As"]
    F --> G["Đối soát tổng, mẫu số và tỷ trọng"]
    G --> H["Công bố kỳ, phạm vi, trạng thái và phiên bản"]
~~~

**Refresh All** có thể cập nhật nhiều kết nối/Pivot tùy cấu hình, nhưng không thay bước kiểm kết quả. Nếu các Pivot của cùng dashboard có kết nối slicer khác nhau, một lần refresh cũng không tự sửa sự không nhất quán bộ lọc.

### 12.2. Kiểm tình huống một bản ghi tới muộn

Giả sử sau cuộc họp, nguồn bổ sung một đơn PAID mới cho một kỳ đã báo. Để giữ tính tin cậy:

1. Xác minh khóa, trạng thái, ngày và số tiền của đơn mới.
2. Đảm bảo dòng nằm **trong tblOrders**.
3. Refresh Pivot và cập nhật số thực.
4. Đo lại cả **tử số và mẫu số**: một khoản thêm vào APP/Bắc làm tỷ trọng của **nhiều ô khác** đổi, ngay cả khi tiền của các ô đó không đổi.
5. Nếu kỳ đã công bố chính thức, ghi **revision và lý do điều chỉnh**, không âm thầm thay bản đã gửi.
6. Thông báo người dùng nếu ảnh hưởng tới quyết định đã thực hiện.

Đây là tính chất quan trọng: **tỷ trọng phụ thuộc toàn bộ tập so sánh**, không chỉ nhóm đang được xem.

### 12.3. Hồ sơ bàn giao cần có

| Nội dung | Ví dụ với bài này |
|---|---|
| **Tên KPI** | Paid Order Amount theo Channel × Region |
| **Grain nguồn** | Một dòng/OrderID |
| **Đơn vị** | Nghìn VND |
| **Trạng thái** | PAID, không tính CANCELLED |
| **Kỳ và phạm vi** | 2026-11 hoặc 2026-12; ba kênh, hai vùng |
| **Ngữ nghĩa phần trăm** | % Row / % Column / % Grand Total, ghi mẫu số |
| **Độ mới** | Thời điểm dữ liệu đã tải và lần Refresh thành công |
| **Chất lượng** | Kiểm khóa, số dòng, trạng thái, tổng PAID, các tỷ trọng |
| **Giới hạn** | Nguồn giả định; không phải doanh thu kế toán hoặc toàn bộ doanh nghiệp |
| **Người quản lý** | Người sở hữu nguồn, người quản trị Pivot, người duyệt chỉ số |

**Thời gian lưu workbook không phải thời điểm nguồn hoàn tất**. Nếu cần báo cáo tháng hoàn chỉnh, phải có bằng chứng dữ liệu nguồn đầy đủ đến mốc chốt được phê duyệt.

## 13. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chọn **Percentage** trong Number Format mà không dùng Show Values As | Hiển thị 400 thành 40.000% | Chọn đúng **% of ... Total** rồi mới định dạng |
| Lẫn **% Row** với **% Column** | Nói cơ cấu kênh khi đang đo cơ cấu vùng | Viết mẫu số trong tiêu đề/legend |
| Gọi **% Grand Total** là phần trăm toàn công ty | Phạm vi đã bị lọc hoặc thiếu nguồn | Ghi kỳ, Status, Channel, Region đang chọn |
| Đếm giao dịch thay vì cộng tiền | Tỷ trọng số đơn bị gọi là doanh số | Kiểm **Summarize Values By: Sum** |
| Quên Status = PAID | Cộng giá trị đơn CANCELLED vào KPI | Khóa quy tắc nguồn hoặc measure nghiệp vụ |
| Tính tỷ trọng từ bảng chưa khử trùng | SUM bị nhân khi đơn lặp | Kiểm khóa/grain trước Pivot |
| Lấy trung bình giản đơn phần trăm qua các kỳ | Tỷ trọng gộp sai | Tổng tử số chia tổng mẫu số |
| Chọn chỉ Bắc rồi coi 100% Row là 100% tất cả vùng | Mẫu số thay đổi do filter | Hiện phạm vi lọc và tổng tham chiếu |
| Dùng Top N mà không chú thích | Nhóm còn lại bị loại khỏi mẫu số | Ghi rõ chỉ hiển thị Top N; không gọi là toàn bộ |
| Lọc slicer không liên kết mọi Pivot | Các bảng cùng trang dùng các phạm vi khác | Kiểm Report Connections và từng Pivot |
| Bật quá nhiều Value Fields trên một Pivot không nhãn | Không biết ba tỷ trọng khác nhau thế nào | Đổi tên rõ hoặc tách các Pivot |
| Dùng 100% stacked nhưng không hiển thị số tiền | Các kênh quy mô khác nhau trông bằng nhau | Kèm tổng giá trị hoặc bảng tiền |
| Nhận dữ liệu mới nhưng không Refresh | Tỷ trọng tính từ cache cũ | Refresh và đối soát lại |
| Thay blank hoặc thiếu nguồn thành 0 | Tạo cơ cấu giả | Báo trạng thái thiếu, chặn công bố khi cần |
| Cộng các số % đã làm tròn rồi sửa tay | Sai số hoặc che lỗi nguồn | Đối soát tỷ lệ chính xác trước làm tròn |
| Dùng % of Parent Row như % of Row | Nhầm cấp phân cấp/mẫu số | Kiểm mục đích tính theo cha hay theo hàng |

## 14. Bài tập thực hành

Chỉ sử dụng **20 đơn O001–O020 ở mục 2**, với OrderAmountK tính bằng **nghìn VND**, trong đó Status = PAID là điều kiện KPI. Không tự thêm đơn ngoài bài cho các câu tính toán.

**Câu 1.** Viết định nghĩa cho ba chế độ **% of Row Total**, **% of Column Total**, **% of Grand Total** khi Rows = Channel, Columns = Region, Filter = tháng 11 và Status = PAID.

**Câu 2.** Tính tổng PAID theo từng kênh, vùng và Grand Total cho tháng 11. Nêu cách phát hiện nếu Pivot đang dùng Count thay vì Sum.

**Câu 3.** Tại APP × Bắc, tính cả ba tỷ trọng và mô tả mỗi tỷ trọng bằng **một câu nghiệp vụ đủ mẫu số**.

**Câu 4.** Với tháng 11, APP × Nam là 600. Tính **% Row**, **% Column** và **% Grand Total** của ô này.

**Câu 5.** Chuyển filter sang tháng 12. Tính tổng PAID và ba tỷ trọng của APP × Bắc. Vì sao không dùng mẫu số tháng 11?

**Câu 6.** Chọn **cả hai tháng**, Status = PAID. Tính ba tỷ trọng của APP × Bắc và tổng hai vùng. Giải thích vì sao không lấy trung bình giản đơn tỷ trọng tháng 11 và tháng 12.

**Câu 7.** Chỉ lọc **Region = Bắc**, tháng 11 và PAID. APP/Bắc có **% of Row Total** bằng bao nhiêu? Có được nói 100% giao dịch APP của cả tháng 11 đều nằm tại Bắc không?

**Câu 8.** Lọc bỏ PARTNER, giữ WEB + APP ở tháng 11. Tính tỷ trọng APP/Bắc theo hàng, cột và tổng đã lọc.

**Câu 9.** Một người dùng thêm O019/O020 vào Pivot nhưng bỏ filter Status. Tổng cả hai tháng trở thành bao nhiêu? Đây là lỗi Show Values As hay lỗi định nghĩa/phạm vi?

**Câu 10.** Tại cột Bắc tháng 11, các nhãn phần trăm sau làm tròn là 27,3%, 36,4% và 36,4%. Tổng hiển thị thành 100,1%. Bạn có sửa tay một ô thành 36,3% không? Vì sao?

**Câu 11.** Tạo hai PivotChart: một chart thể hiện **cơ cấu vùng trong từng kênh**, một chart thể hiện **cơ cấu kênh trong từng vùng**. Nêu trục nhóm, chuỗi và mẫu số tương ứng.

**Câu 12.** Sau khi thêm dòng vào tblOrders, Excel Table đã cập nhật nhưng PivotChart vẫn giữ số cũ. Hãy liệt kê thứ tự kiểm tra và thông tin nào cần ghi trước khi phát hành.

### Gợi ý tự đối chiếu

1. **% Row:** ô/tổng kênh hàng; **% Column:** ô/tổng vùng cột; **% Grand:** ô/tổng Pivot đã lọc. Phải ghi kỳ, trạng thái và phạm vi.
2. Tháng 11: WEB 600, APP 1.000, PARTNER 700; Bắc 1.100, Nam 1.200; tổng 2.300 nghìn VND. Nếu Count, các tổng đếm số dòng/đơn chứ không phải nghìn VND.
3. APP/Bắc = 400. **Row 400/1.000 = 40,0%** cơ cấu vùng trong APP; **Column 400/1.100 ≈ 36,4%** cơ cấu kênh tại Bắc; **Grand 400/2.300 ≈ 17,4%** đóng góp giao điểm vào tổng đã lọc.
4. APP/Nam = 600. **Row 600/1.000 = 60,0%**; **Column 600/1.200 = 50,0%**; **Grand 600/2.300 ≈ 26,1%**.
5. Tháng 12: tổng PAID **1.500**; APP/Bắc 500. **Row 500/600 = 83,3%**; **Column 500/700 ≈ 71,4%**; **Grand 500/1.500 = 33,3%**. Bộ lọc đổi phạm vi và mẫu số.
6. Hai tháng: tổng **3.800**, Bắc **1.800**, Nam **2.000**. APP/Bắc **900**: Row **56,25%**, Column **50,0%**, Grand **23,7%**. Phải cộng tiền trước rồi chia, không trung bình các tỷ lệ khác mẫu số.
7. Sau lọc chỉ Bắc, hàng APP còn **400** nên **100% Row**; đó không chứng minh APP ở Nam bằng 0 trong nguồn. Không được diễn giải ra ngoài vùng đang chọn.
8. WEB+APP tháng 11: tổng **1.600**, Bắc **700**, APP tổng **1.000**; APP/Bắc 400 → **Row 40,0%**, **Column 57,1%**, **Grand 25,0%**.
9. Tổng nguồn khi không lọc Status là **5.000 nghìn VND** thay vì **3.800**. Lỗi **định nghĩa KPI/bộ lọc**, không phải thuật toán tính phần trăm.
10. **Không.** Đây là sai lệch do hiển thị một chữ số thập phân; các tỷ trọng chính xác cộng bằng 100%. Không sửa số liệu gốc hoặc nhãn thủ công để ép tổng.
11. Chart 1: Channel là nhóm thanh, Region là phần xếp chồng, mỗi **hàng kênh** = 100%. Chart 2: Region là nhóm thanh/cột, Channel là phần xếp chồng, mỗi **cột vùng** = 100%. Kèm nhãn, legend và số tiền nếu cần.
12. Kiểm dòng đã vào **tblOrders** → kiểu/Status/MonthKey → Refresh PivotTable/cache → kết nối slicer/PivotChart → tổng giá trị và tỷ trọng → kỳ, nguồn, thời điểm refresh, người xác minh trước khi công bố.

### Checklist nghiệm thu tỷ trọng PivotTable/PivotChart

- [ ] Đã xác định **grain nguồn, khóa, trạng thái PAID và đơn vị nghìn VND**.
- [ ] Nguồn Pivot là **tblOrders**, không phải phạm vi ô cố định dễ thiếu dòng.
- [ ] **Values = Sum of OrderAmountK**, không vô tình thành Count.
- [ ] Đã chốt Rows = Channel, Columns = Region và bộ lọc đang hiệu lực.
- [ ] **Show Values As** được đặt đúng loại; không chỉ đổi Number Format sang %.
- [ ] Với APP/Bắc tháng 11, đã đối soát **40,0% Row, 36,4% Column, 17,4% Grand**.
- [ ] Các phần trăm theo hàng/cột có mẫu số đúng và tổng chính xác 100% khi hợp lệ.
- [ ] **Grand Total** phản ánh **tập đã lọc**, không bị gọi nhầm là toàn công ty.
- [ ] Header hoặc chú thích cho biết **tháng, Status, Channel, Region, đơn vị và mẫu số**.
- [ ] Thử lọc 11/2026, 12/2026, hai tháng; thử chỉ Bắc và loại PARTNER.
- [ ] Đã nhận diện **blank, 0, dữ liệu thiếu, mẫu số 0, làm tròn và subtotal/phân cấp**.
- [ ] PivotChart thể hiện đúng 100% theo hàng hoặc cột; kèm bảng số tiền khi cần.
- [ ] Slicer kết nối tới đúng các Pivot; nguồn và cache/PivotChart đã **Refresh** khi cần.
- [ ] Không gộp trung bình phần trăm khác mẫu số, không cộng tỷ trọng qua nhiều kỳ.
- [ ] Có bằng chứng đối soát, ngày dữ liệu, thời điểm refresh và người chịu trách nhiệm công bố.

**Ghi nhớ:** **% of Row Total** trả lời “trong hàng này, từng cột chiếm bao nhiêu”; **% of Column Total** trả lời “trong cột này, từng hàng chiếm bao nhiêu”; **% of Grand Total** trả lời “trong toàn bộ tập đang được PivotTable tính sau khi lọc, mỗi giao điểm chiếm bao nhiêu”. Số phần trăm chỉ đáng tin khi **đúng tử số, mẫu số, định nghĩa KPI, bộ lọc và thời điểm cập nhật**.
