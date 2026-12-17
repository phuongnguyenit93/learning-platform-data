# So sánh SUM với SUBTOTAL khi lọc hoặc ẩn hàng

Trong **Business Intelligence (BI)**, một bảng tính thường vừa là nơi kiểm tra dữ liệu, vừa là báo cáo để người dùng lọc theo cửa hàng, kênh bán, trạng thái đơn hoặc kỳ thời gian. Khi người dùng lọc còn một phần giao dịch, câu hỏi “**Tổng này đang tính tất cả dòng hay chỉ các dòng đang thấy?**” trở nên quan trọng. Hai hàm Excel `SUM` và `SUBTOTAL` có thể trả **các kết quả khác nhau trên cùng một vùng dữ liệu**, dù không có ô số nào bị sửa.

Bài học thuộc chương **Excel và công thức cơ bản** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là giúp bạn chọn hàm đúng với nhu cầu **đối soát tổng dữ liệu, xem nhanh tổng của các dòng còn hiển thị và xây báo cáo phục vụ quyết định**. Những nguyên tắc này cũng quan trọng khi chuyển dữ liệu từ Excel sang Power BI, Tableau hoặc Looker: luôn định nghĩa rõ phạm vi tính toán, bộ lọc và điều kiện nghiệp vụ.

Sau bài học, bạn sẽ:

- Giải thích vì sao `SUM` **không tự đổi theo bộ lọc hàng** trong khi `SUBTOTAL` có thể đổi.
- Phân biệt `SUBTOTAL(9,...)` và `SUBTOTAL(109,...)` khi có **hàng ẩn thủ công**.
- Kiểm tra kết quả với một bộ dữ liệu giả định gồm tám giao dịch và nhiều trạng thái hiển thị.
- Biết khi nào nên dùng `SUMIFS` thay cho tổng phụ thuộc bộ lọc giao diện.
- Tránh tính trùng tổng phụ, nhầm dữ liệu bị ẩn với dữ liệu bị loại khỏi KPI và trình bày sai số trong báo cáo.

## 1. Ba câu hỏi khác nhau đằng sau chữ “tổng”

Giả sử một bảng bán hàng có dòng `PAID` (đã thanh toán) và `CANCELLED` (đã hủy). Người dùng muốn:

1. **Tổng tất cả giá trị đang lưu trong bảng** để đối soát nguồn, bất kể hàng có bị lọc hoặc ẩn hay không.
2. **Tổng các dòng đang hiển thị** sau khi lọc theo trạng thái, kênh bán hoặc người phụ trách.
3. **Doanh số hợp lệ theo quy tắc nghiệp vụ**, ví dụ chỉ lấy dòng `PAID`, không phụ thuộc ai đang bấm bộ lọc Excel.

Ba câu hỏi này **không nên dùng chung một công thức mà không giải thích phạm vi**. `SUM` phù hợp cho câu hỏi 1. `SUBTOTAL` phù hợp cho câu hỏi 2. Với câu hỏi 3, thường cần `SUMIFS`, PivotTable hoặc mô hình dữ liệu có điều kiện KPI rõ ràng.

| Nhu cầu | Công cụ/công thức thường phù hợp | Bản chất kết quả |
|---|---|---|
| Cộng tất cả số trong vùng dữ liệu | `SUM` | Không đổi chỉ vì lọc hoặc ẩn hàng. |
| Cộng các dòng còn được phép hiển thị sau AutoFilter | `SUBTOTAL(9,...)` hoặc `SUBTOTAL(109,...)` | Bỏ qua dòng bị **lọc ra**. |
| Cộng các dòng còn hiện, kể cả loại hàng ẩn thủ công | `SUBTOTAL(109,...)` | Bỏ qua dòng bị **lọc ra** và hàng **ẩn thủ công**. |
| Cộng giao dịch có trạng thái `PAID` một cách nhất quán | `SUMIFS` | Dựa vào điều kiện ghi trong công thức, không dựa vào hàng đang hiện. |

**Điểm mấu chốt:** *Ẩn một dòng trên màn hình* và *loại một giao dịch khỏi định nghĩa doanh số* là hai hành động hoàn toàn khác nhau.

## 2. Hiểu cơ chế cơ bản của `SUM` và `SUBTOTAL`

### 2.1. `SUM`: cộng giá trị số trong vùng tham chiếu

Cú pháp:

```excel
=SUM(number1,[number2],...)
```

Ví dụ:

```excel
=SUM(E2:E9)
```

Excel cộng những giá trị số trong `E2:E9`, **không bỏ qua giá trị chỉ vì hàng bị ẩn thủ công hoặc bị AutoFilter lọc khỏi màn hình**. Hàm cũng không tự áp điều kiện trạng thái đơn hàng. Các ô trống và văn bản nằm trong vùng tham chiếu thông thường không được cộng thành số; nhưng điều này không có nghĩa chuỗi số được nhập sai kiểu là dữ liệu sạch. Ô lỗi có thể làm công thức trả lỗi.

Nếu bạn cần một **tổng đối soát gốc** giữ nguyên khi người dùng thử nhiều bộ lọc, hành vi này thường là điều mong muốn.

### 2.2. `SUBTOTAL`: tổng hợp có xét hàng bị lọc/ẩn

Cú pháp:

```excel
=SUBTOTAL(function_num,ref1,[ref2],...)
```

Trong đó `function_num` chọn phép tổng hợp. Với phép **cộng**, hai mã thường dùng nhất là:

```excel
=SUBTOTAL(9,E2:E9)
=SUBTOTAL(109,E2:E9)
```

| Mã hàm | Phép tính | Hàng bị **AutoFilter lọc ra** | Hàng bị **Hide Row** thủ công |
|---:|---|---|---|
| `9` | `SUM` | **Không tính** | **Vẫn tính** |
| `109` | `SUM` | **Không tính** | **Không tính** |

Với `SUBTOTAL`, **dòng bị loại bởi bộ lọc luôn được bỏ qua**, cho dù bạn dùng mã `9` hay `109`. Sự khác biệt nằm ở **hàng ẩn thủ công**. `SUM` không có cả hai hành vi bỏ qua này.

**Lưu ý về thuật ngữ:** “hàng bị lọc ra” là do AutoFilter/Table Filter làm không hiển thị; “hàng ẩn thủ công” là thao tác Hide Row (hoặc chức năng làm ẩn hàng tương ứng). Cả hai có thể nhìn giống nhau trên màn hình nhưng được `SUBTOTAL` xử lý khác nhau.

### 2.3. Các mã tổng hợp khác

`SUBTOTAL` không chỉ dùng để cộng. Một số mã phổ biến:

| Phép tính | Tính cả hàng ẩn thủ công | Bỏ hàng ẩn thủ công |
|---|---:|---:|
| Trung bình (`AVERAGE`) | `1` | `101` |
| Đếm ô có giá trị (`COUNTA`) | `3` | `103` |
| Đếm ô số (`COUNT`) | `2` | `102` |
| Giá trị lớn nhất (`MAX`) | `4` | `104` |
| Giá trị nhỏ nhất (`MIN`) | `5` | `105` |
| Tổng (`SUM`) | `9` | `109` |

Quy tắc chung: nhóm **1–11** vẫn tính các hàng ẩn **thủ công**; nhóm **101–111** bỏ qua các hàng ẩn thủ công. Cả hai nhóm đều bỏ qua hàng bị **lọc**. Phép tính và phạm vi đối với từng mã vẫn phải phù hợp với câu hỏi báo cáo.

## 3. Dữ liệu thực hành: tám dòng giao dịch

Tất cả dữ liệu sau **được giả định để học**, không phải dữ liệu kinh doanh thực. Trong Excel, tạo worksheet tên `Data` với vùng **A1:E9** như sau. Giá trị cột E tính bằng **nghìn đồng Việt Nam (nghìn VND)**.

| Hàng Excel | A — `order_id` | B — `channel` | C — `store` | D — `status` | E — `amount` (nghìn VND) |
|---:|---|---|---|---|---:|
| **1** | `order_id` | `channel` | `store` | `status` | `amount` |
| **2** | D01 | web | A | PAID | 120 |
| **3** | D02 | store | A | PAID | 80 |
| **4** | D03 | web | B | PAID | 200 |
| **5** | D04 | store | B | PAID | 50 |
| **6** | D05 | web | C | PAID | 150 |
| **7** | D06 | store | C | PAID | 100 |
| **8** | D07 | web | A | **CANCELLED** | **60** |
| **9** | D08 | store | B | PAID | 40 |

`amount` ở đây là **giá trị ghi trên bản ghi nguồn**, chưa tự động đồng nghĩa với *doanh số hợp lệ*. Dòng D07 đã hủy nhưng vẫn có giá trị 60 để minh họa sự khác biệt giữa **tổng mọi bản ghi** và **KPI theo điều kiện**.

Các giá trị cơ sở phải tính tay được:

- Tổng cả tám dòng nguồn: `120 + 80 + 200 + 50 + 150 + 100 + 60 + 40 = 800` nghìn VND.
- Tổng bảy dòng `PAID`: `800 − 60 = 740` nghìn VND.
- Tổng ba dòng vừa `PAID` vừa `web`: `120 + 200 + 150 = 470` nghìn VND.
- Tổng bốn dòng `PAID` và `store`: `80 + 50 + 100 + 40 = 270` nghìn VND.
- Kiểm tra KPI `PAID`: `470 + 270 = 740` nghìn VND.

### 3.1. Nơi đặt công thức

Để các ô kết quả không bị ẩn theo bộ lọc của bảng dữ liệu, tạo worksheet thứ hai tên `Summary`. Đặt các công thức sau trên `Summary`:

**B2 — tổng toàn bộ dữ liệu nguồn:**

```excel
=SUM(Data!$E$2:$E$9)
```

**B3 — tổng theo hàng sau khi lọc (vẫn tính hàng Hide Row thủ công):**

```excel
=SUBTOTAL(9,Data!$E$2:$E$9)
```

**B4 — tổng theo hàng đang hiển thị (bỏ cả hàng Hide Row thủ công):**

```excel
=SUBTOTAL(109,Data!$E$2:$E$9)
```

**B5 — KPI dòng đã thanh toán, không phụ thuộc lọc/ẩn:**

```excel
=SUMIFS(Data!$E$2:$E$9,Data!$D$2:$D$9,"PAID")
```

**B6 — KPI vừa đã thanh toán vừa thuộc kênh web:**

```excel
=SUMIFS(Data!$E$2:$E$9,Data!$D$2:$D$9,"PAID",Data!$B$2:$B$9,"web")
```

Các công thức này viết theo cách phân tách tham số **dấu phẩy `,`**. Một số cấu hình vùng của Excel dùng **dấu chấm phẩy `;`** để phân tách đối số. Khi nhập, hãy dùng dấu mà phiên bản Excel của bạn yêu cầu; không thay đổi bản chất phép tính.

### 3.2. Thiết lập bộ lọc

Chọn `Data!A1:E9`, bật **Data → Filter** (hoặc chuyển vùng thành Excel Table qua **Insert → Table**, xác nhận hàng đầu là tiêu đề). Bộ lọc cần áp đúng phần dữ liệu có tiêu đề; không bao gồm các ô báo cáo khác.

Ở các bước kế tiếp, lần lượt lọc cột `status`, cột `channel` và thử Hide Row. Luôn giữ các công thức trên `Summary` để đọc kết quả cùng lúc.

## 4. So sánh kết quả qua năm tình huống

### Tình huống A — Không lọc, không ẩn hàng

Tất cả tám dòng `Data!2:9` đang hiển thị. Ba công thức `SUM`, `SUBTOTAL(9,...)` và `SUBTOTAL(109,...)` đều trả **800 nghìn VND**. Đây là lý do rất dễ tưởng chúng tương đương khi chỉ thử trên bảng chưa lọc.

Nhưng **KPI `PAID` theo `SUMIFS` luôn là 740**, vì điều kiện nghiệp vụ loại D07 khỏi chỉ số dù D07 vẫn đang hiện trên bảng.

### Tình huống B — Lọc `status = PAID`

Trên worksheet `Data`, dùng mũi tên lọc của cột D và chỉ chọn `PAID`. Dòng D07 (hàng **8**) không còn hiển thị do AutoFilter.

- `SUM` **vẫn 800** vì tham chiếu còn bao gồm cả D07.
- `SUBTOTAL(9,...)` trả **740** vì không tính hàng bị AutoFilter lọc ra.
- `SUBTOTAL(109,...)` cũng trả **740** vì cùng bỏ qua hàng bị AutoFilter lọc ra.
- `SUMIFS(...,"PAID")` là **740** theo điều kiện viết trong công thức.

Ở tình huống này, `SUBTOTAL` và `SUMIFS` có cùng kết quả **do bộ lọc trùng với điều kiện KPI**, không có nghĩa hai hàm thay thế được cho nhau trong mọi trường hợp.

### Tình huống C — Lọc tiếp `channel = web`

Giữ `status = PAID` và chọn thêm `channel = web` ở cột B. Các dòng còn hiện là **D01 (120), D03 (200), D05 (150)**; tổng **470**.

- `SUM = 800`.
- `SUBTOTAL(9,...) = 470`.
- `SUBTOTAL(109,...) = 470`.
- `SUMIFS(...,"PAID") = 740`, vì công thức **không có** điều kiện kênh web.
- `SUMIFS(...,"PAID",...,"web") = 470`.

Đây là điểm khác biệt quan trọng trong BI: một thẻ có tên **“Doanh số PAID toàn bộ”** không nên thay đổi chỉ vì người dùng tình cờ lọc `web`, trừ khi thẻ được **thiết kế rõ là chỉ số theo phạm vi bộ lọc hiện tại**.

### Tình huống D — Vẫn lọc PAID + web, ẩn thủ công một hàng còn hiện

Giữ hai bộ lọc của tình huống C, rồi chọn hàng **4** của `Data` (D03 có `amount = 200`) và dùng **Hide Row** thủ công. Bây giờ, trong tập thỏa bộ lọc, chỉ có D01 (120) và D05 (150) còn hiển thị.

- `SUM = 800`: không quan tâm hàng bị lọc hay bị ẩn.
- `SUBTOTAL(9,...) = 470`: bỏ hàng bị **lọc ra**, nhưng **vẫn tính D03 bị ẩn thủ công**.
- `SUBTOTAL(109,...) = 270`: chỉ cộng hai dòng còn thấy `120 + 150`.
- `SUMIFS(...,"PAID",...,"web") = 470`: điều kiện nghiệp vụ vẫn lấy D03, không quan tâm thao tác ẩn hàng.

**Kết luận:** `SUBTOTAL(9)` và `SUBTOTAL(109)` khác nhau khi có **hàng ẩn thủ công**, không phải vì tính toán doanh số khác nhau. Người dùng thường chọn `109` khi mục đích là *tổng các hàng thực sự đang thấy*, kể cả sau khi tự ẩn bớt dòng.

### Tình huống E — Xóa bộ lọc nhưng vẫn giữ D03 bị ẩn thủ công

Xóa toàn bộ AutoFilter ở cột B/D, **không Unhide hàng 4**. Khi đó tất cả tám dòng đều thuộc phạm vi không lọc, nhưng D03 vẫn bị Hide Row:

- `SUM = 800`.
- `SUBTOTAL(9,...) = 800`: hàng 4 ẩn thủ công **vẫn được tính**.
- `SUBTOTAL(109,...) = 600`: bỏ giá trị 200 của D03.
- `SUMIFS(...,"PAID") = 740`: KPI không đổi.

### 4.1. Bảng đối chiếu toàn bộ

| Trạng thái trên sheet `Data` | `SUM` | `SUBTOTAL(9)` | `SUBTOTAL(109)` | `SUMIFS(PAID)` | `SUMIFS(PAID, web)` |
|---|---:|---:|---:|---:|---:|
| A. Không lọc, không ẩn | **800** | 800 | 800 | **740** | **470** |
| B. Lọc `PAID` | 800 | **740** | **740** | 740 | 470 |
| C. Lọc `PAID` + `web` | 800 | **470** | **470** | 740 | 470 |
| D. Lọc `PAID` + `web`, ẩn D03 | 800 | **470** | **270** | 740 | 470 |
| E. Bỏ lọc, vẫn ẩn D03 | 800 | **800** | **600** | 740 | 470 |

Đơn vị mọi ô: **nghìn VND**. Bảng thể hiện một chuỗi thao tác; nếu dùng Excel mới nhưng không tái tạo đúng trạng thái *lọc* và *ẩn*, kết quả có thể khác. Để quay về A, **Clear Filter** và **Unhide** hàng 4.

## 5. Vì sao `SUBTOTAL` không phải công thức KPI thay thế cho `SUMIFS`?

`SUBTOTAL` phản ánh **trạng thái hiển thị của bảng**; `SUMIFS` phản ánh **điều kiện được ghi trong công thức**.

Ví dụ tại tình huống C, `SUBTOTAL(109)=470` cho ba dòng `PAID` + `web`. Nếu người dùng bỏ chọn bộ lọc `web`, con số tăng lên 740 ngay, dù không có giao dịch nào mới. Nếu người dùng còn ẩn thủ công D03, con số `SUBTOTAL(109)` giảm xuống 270 dù giao dịch D03 vẫn là `PAID` hợp lệ.

Với KPI được công bố như “**Doanh số các đơn đã thanh toán trong kỳ**”, điều kiện `status=PAID`, kỳ thời gian và quy tắc xử lý hoàn/hủy phải được định nghĩa trong mô hình dữ liệu hoặc công thức. **Ẩn hàng không phải thao tác hủy giao dịch.**

### 5.1. `SUMIFS` khi muốn tổng không đổi theo giao diện

Để tính mọi giao dịch `PAID` trong ví dụ:

```excel
=SUMIFS(Data!$E$2:$E$9,Data!$D$2:$D$9,"PAID")
```

Kết quả **740** ở cả năm tình huống. Thêm điều kiện kênh web:

```excel
=SUMIFS(Data!$E$2:$E$9,Data!$D$2:$D$9,"PAID",Data!$B$2:$B$9,"web")
```

Kết quả **470** ở cả năm tình huống. Các vùng `sum_range` và `criteria_range` cần **cùng kích thước và thẳng hàng**; nếu nhập nhầm một vùng dịch xuống một hàng, kết quả có thể sai dù công thức không báo lỗi rõ ràng.

Trong báo cáo thực, có thể bổ sung điều kiện ngày, cửa hàng hoặc sản phẩm. Dùng **khoảng ngày nửa mở** khi cần tính theo ngày giờ từ nguồn, nhưng với cột ngày Excel đã chuẩn hóa, hãy kiểm tra kiểu dữ liệu ngày và ranh giới kỳ. Không tự suy doanh số bằng `SUMIFS(PAID)` nếu doanh nghiệp còn quy tắc ghi nhận doanh thu, hoàn tiền hoặc trạng thái giao hàng khác.

### 5.2. Có thể kết hợp điều kiện KPI với chỉ các dòng đang hiện không?

Có thể, nhưng công thức sẽ phức tạp hơn: cần một **chỉ báo hàng đang hiển thị** hoặc mô hình dữ liệu có định nghĩa cụ thể, thay vì ghép bừa `SUMIFS` vào `SUBTOTAL`. Với bài tập cơ bản này, cách an toàn là **lọc trạng thái hợp lệ trước**, dùng `SUBTOTAL` để xem tổng các dòng đang hiện và dùng `SUMIFS`/bảng đối soát cho KPI độc lập.

Nếu báo cáo nghiệp vụ yêu cầu chỉ số thay đổi theo slicer, nên thiết kế **bộ lọc phân tích có kiểm soát** trong PivotTable/Power Pivot/Power BI, không coi thao tác Hide Row thủ công là tiêu chuẩn bảo mật hay quy tắc loại trừ dữ liệu.

## 6. `SUBTOTAL` tránh đếm trùng tổng phụ lồng nhau

Một bảng báo cáo có thể chứa **tổng theo nhóm** cùng với các dòng chi tiết. Nếu dùng `SUM` trên một vùng bao gồm cả chi tiết lẫn dòng tổng, dữ liệu có thể bị tính **hai lần**.

Ví dụ chỉ để minh họa, sau khi xóa bộ lọc và bỏ ẩn tất cả hàng trong `Data`, đặt:

```excel
E10: =SUBTOTAL(109,E2:E9)
E11: =SUBTOTAL(109,E2:E10)
```

Theo hành vi của `SUBTOTAL`, kết quả `E10 = 800`, và **E11 cũng = 800** vì `SUBTOTAL` **bỏ qua những ô chứa hàm `SUBTOTAL` khác nằm trong vùng tham chiếu**, tránh cộng lại tổng phụ `E10`.

Trái lại, công thức:

```excel
=SUM(E2:E10)
```

trả **1.600** khi mọi dòng đang hiện, vì `SUM` cộng 800 của dữ liệu chi tiết **và** 800 của dòng tổng phụ. Với dữ liệu nghiệp vụ, cần tránh đặt các dòng tổng vào **giữa bảng dữ liệu nguồn**; nên giữ dữ liệu dạng bảng phẳng và đưa phần tổng ra ngoài.

**Lưu ý:** ví dụ `E10`/`E11` là phép thử riêng sau khi bạn đã khôi phục đủ tám hàng. Không đưa `E10` vào vùng lọc của bảng, không tự mở rộng công thức `SUBTOTAL` để tham chiếu đến chính nó (tham chiếu vòng).

## 7. Excel Table và hàng Total Row

Khi quản lý dữ liệu thường xuyên cập nhật, nên chuyển vùng `Data!A1:E9` thành **Excel Table** (Insert → Table) và đặt tên bảng, ví dụ `Sales`. Khi thêm dòng, tham chiếu có cấu trúc dễ mở rộng hơn việc cố định `E2:E9`.

### 7.1. Tổng của các dòng đang hiện

Một công thức kiểu **structured reference**:

```excel
=SUBTOTAL(109,Sales[amount])
```

cho tổng các dòng được phép hiển thị của cột `amount` (không tính dòng bị lọc hoặc hàng ẩn thủ công). **Table Design → Total Row** thường dùng `SUBTOTAL` cho các kiểu tổng hợp, nhờ vậy hàng tổng thay đổi theo AutoFilter. Trong thực hành, kiểm tra mã hàm được Excel đặt thực tế thay vì mặc định rằng mọi workbook đều đang dùng `109`.

### 7.2. Tổng theo điều kiện nghiệp vụ

Trong cùng Table:

```excel
=SUMIFS(Sales[amount],Sales[status],"PAID")
```

vẫn là **740** trên dữ liệu ban đầu, bất kể Table đang lọc theo `channel` hay người dùng đang Hide Row. Nếu dữ liệu mới được thêm vào, giá trị có thể thay đổi vì **tập bản ghi đã thay đổi** — đó là một lý do đúng, khác với thay đổi chỉ do thao tác ẩn/hiện.

Không nên đặt cả `SUM` lẫn `SUBTOTAL` trong chính cột dữ liệu `amount` rồi để Table tự nhận dòng đó là một giao dịch; giữ **Total Row** và vùng nguồn tách biệt.

## 8. Các trường hợp đặc biệt cần biết

### 8.1. Ẩn cột không giống ẩn hàng

`SUBTOTAL(109,...)` điều khiển việc bỏ qua **hàng ẩn thủ công**, không tự loại giá trị chỉ vì bạn ẩn **cột**. Nếu vùng tổng hợp trải nhiều cột và bạn Hide Column, đừng kỳ vọng `109` chỉ cộng những cột còn thấy. Hãy thiết kế phạm vi tổng hợp rõ ràng; với báo cáo BI, một cột số đo thường có ý nghĩa tốt hơn vùng chứa nhiều loại số đo khác nhau.

### 8.2. Hàng được ẩn do nhóm (Outline/Group)

Excel có thể ẩn hàng qua **Data → Group/Outline**. Cách hành xử của `SUBTOTAL` chịu ảnh hưởng việc hàng đó đang bị ẩn như hàng thủ công, không phải chỉ việc nó mang nhãn nhóm. Khi dùng outline, kiểm tra trực tiếp `9` và `109` với một nhóm cụ thể trước khi công bố bảng tổng; không suy từ vẻ ngoài rằng Group và AutoFilter là cùng một cơ chế.

### 8.3. Ô trống, chuỗi số và lỗi công thức

Một ô `amount` rỗng không tự mang nghĩa **doanh số 0 đã xác nhận**. Các hàm tổng có thể bỏ qua ô trống/văn bản trong vùng tham chiếu, nhưng nguồn dữ liệu thiếu phải được xác minh. Chuỗi `'120'` được nhập dưới dạng văn bản có thể khiến giá trị không được cộng như mong đợi. Một ô `#VALUE!` hoặc `#N/A` trong phạm vi có thể làm phép tính báo lỗi. Không sử dụng `IFERROR(...,0)` để che mọi lỗi dữ liệu khi chưa biết nguyên nhân.

### 8.4. Hàng bị lọc vì điều kiện của cột khác

`SUBTOTAL` bỏ qua hàng **bị lọc ra**, bất kể bạn đặt bộ lọc ở cột `channel`, `status`, `store` hay nhiều cột cùng lúc. Nó không “hiểu” ý nghĩa `PAID`; nó chỉ biết **dòng có đang thuộc tập còn hiển thị do bộ lọc hay không**.

### 8.5. SUBTOTAL không thay thế kiểm soát quyền truy cập

Đặt bộ lọc để chỉ thấy cửa hàng A **không bảo vệ dữ liệu cửa hàng B/C** trong workbook. Người nhận có thể bỏ lọc hoặc xem các dòng khác. Với dữ liệu nhạy cảm, phải dùng nguồn và cơ chế phân quyền phù hợp (chẳng hạn RLS/giới hạn dữ liệu xuất), không coi việc ẩn hàng là biện pháp bảo mật.

## 9. Quy trình kiểm tra một workbook dùng cho báo cáo

Khi nhận một file Excel có bảng giao dịch và KPI, kiểm tra theo thứ tự:

1. **Xác định câu hỏi:** tổng nguồn, tổng phần nhìn thấy hay chỉ số theo điều kiện kinh doanh?
2. **Kiểm tra grain:** mỗi dòng đại diện một đơn hay dòng hàng? Có trùng mã giao dịch không? Có dòng tổng xen vào dữ liệu không?
3. **Kiểm tra kiểu dữ liệu:** cột tiền là số, thống nhất đơn vị, không có ô lỗi chưa được xử lý.
4. **Kiểm tra điều kiện KPI:** trạng thái `PAID`/`CANCELLED`, kỳ báo cáo, tiền tệ và các quy tắc loại trừ.
5. **Đặt công thức ngoài vùng lọc:** tránh ẩn chính thẻ KPI khi người dùng lọc bảng nguồn.
6. **Đối chiếu ba trạng thái:** không lọc, lọc một điều kiện, lọc kết hợp rồi thử ẩn thủ công.
7. **Giữ hai số riêng nếu cần:** “tổng nguồn” bằng `SUM` và “tổng dòng đang hiển thị” bằng `SUBTOTAL(109)`, nhãn rõ.
8. **Đối soát KPI chính thức:** `SUMIFS` hoặc công thức mô hình được phê duyệt không được thay đổi vì thao tác Hide Row tùy tiện.
9. **Kiểm tra sau khi thêm dòng:** Table có mở rộng, công thức tham chiếu đúng và điều kiện dữ liệu mới hợp lệ không?
10. **Ghi mốc cập nhật:** workbook lấy dữ liệu đến thời điểm nào, có thiếu kỳ hoặc trùng nguồn không?

Với dữ liệu ví dụ, một bộ kiểm tra đơn giản là `SUM=800`, `SUMIFS(PAID)=740`, `SUMIFS(PAID,web)=470` trên cùng tập tám bản ghi. Sau đó `SUBTOTAL` phải thay đổi **đúng theo bảng tình huống ở mục 4**, không theo phỏng đoán.

## 10. Ứng dụng thực tế trong thiết kế báo cáo BI

### 10.1. Excel: hiển thị rõ hai loại tổng

Trong worksheet `Summary`, có thể hiển thị:

```text
TỔNG GIÁ TRỊ BẢN GHI NGUỒN                  800 nghìn VND
DOANH SỐ ĐÃ THANH TOÁN (PAID)                740 nghìn VND
TỔNG CÁC DÒNG ĐANG HIỂN THỊ                  thay đổi theo lọc/ẩn
KÊNH ĐANG LỌC                                web / store / tất cả
TRẠNG THÁI ĐANG LỌC                          PAID / CANCELLED / tất cả
```

Thẻ “tổng dòng đang hiển thị” phù hợp cho **khám phá dữ liệu**. Thẻ “doanh số PAID” phù hợp cho **quyết định kinh doanh** nếu doanh nghiệp xác nhận đó là định nghĩa KPI. Không đặt nhãn chung “TỔNG DOANH THU” cho số 800 ở ví dụ, vì trong đó có 60 của giao dịch hủy.

### 10.2. PivotTable và Data Model

PivotTable thường tính các số tổng trong **ngữ cảnh bộ lọc của PivotTable**. Hành vi đó gần với mục tiêu xem tổng theo lát cắt, nhưng không đồng nghĩa với việc mọi measure được tính như `SUBTOTAL(109)`. Bảng Data Model/Power Pivot có thể định nghĩa measure cụ thể như tổng các đơn `PAID`, và các slicer được thiết kế để điều khiển phạm vi phân tích.

Nếu PivotTable nhóm doanh số theo cửa hàng, tổng cộng phải đối soát về **740** đối với tập `PAID` và không được biến thành 800 chỉ vì thêm trường kênh hoặc thay bố cục, trừ khi điều kiện doanh số thực sự đã thay đổi.

### 10.3. Power BI, Tableau và Looker

Trên Power BI, `SUM` trong DAX thường được tính theo **filter context** của measure, khác cơ chế `SUM` của Excel trên một vùng ô cố định. Tableau và Looker cũng có hệ thống bộ lọc và lớp ngữ nghĩa riêng. Vì vậy, **không suy rằng “SUM luôn bỏ qua filter” trên mọi công cụ**; đó là mô tả hành vi **Excel worksheet `SUM`** khi hàng bị lọc/ẩn.

Khi chuyển logic sang các công cụ BI, hãy mô tả thành câu nghiệp vụ: “Tổng `amount` của các giao dịch `PAID` trong kỳ, theo cửa hàng/kênh được người xem chọn” hoặc “Tổng toàn bộ bản ghi nguồn để đối soát”, rồi triển khai bằng measure, điều kiện và quyền truy cập đúng. Việc chọn `SUM`/`SUBTOTAL` trong Excel chỉ là một phần của quá trình chuẩn hóa chỉ số.

## 11. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `SUM` rồi cho rằng AutoFilter làm tổng đổi. | Tổng 800 vẫn chứa D07 đã bị lọc ra. | Dùng `SUBTOTAL` nếu cần tổng theo các dòng còn được lọc hiển thị. |
| Dùng `SUBTOTAL(9)` khi cần bỏ hàng ẩn thủ công. | D03 vẫn bị tính, trả 470 thay vì 270 ở tình huống D. | Dùng `SUBTOTAL(109)` và kiểm tra phương thức ẩn. |
| Dùng `SUBTOTAL(109)` làm KPI chính thức không đổi. | KPI thay đổi khi người dùng Hide Row. | Dùng `SUMIFS`/mô hình dữ liệu có điều kiện nghiệp vụ rõ. |
| Đặt điều kiện KPI bằng cách chỉ Hide Row các đơn hủy. | Dễ quên hiển thị lại, không tái lập được định nghĩa. | Lưu `status` và điều kiện trong công thức hoặc semantic layer. |
| Cộng cả dòng chi tiết và dòng tổng phụ bằng `SUM`. | Đếm trùng 800 thành 1.600. | Tách dữ liệu nguồn/tổng; dùng `SUBTOTAL` phù hợp cho báo cáo nhóm. |
| Lọc bỏ dòng `CANCELLED` rồi tuyên bố nguồn chỉ có 740. | Mất phân biệt tổng nguồn 800 và doanh số hợp lệ 740. | Hiển thị rõ phạm vi: tổng dữ liệu nguồn và KPI PAID. |
| Coi chuỗi `'120'` là số chắc chắn đã cộng. | Tổng thấp giả. | Chuẩn hóa kiểu số và kiểm tra lỗi nhập liệu. |
| Coi ô trống là giao dịch 0. | Che dữ liệu thiếu. | Phân loại `NULL`/trống/0 theo quy ước chất lượng. |
| Nghĩ `SUBTOTAL(109)` bỏ cả cột đã ẩn. | Tổng vùng nhiều cột không như kỳ vọng. | Xác định vùng và chiều cần tổng; hiểu chính sách ẩn **hàng**. |
| Dùng Hide Row để che dữ liệu nhạy cảm. | Người nhận có thể Unhide/xem nguồn. | Phân quyền tại nguồn và giới hạn dữ liệu được cấp. |

## 12. Bài tập thực hành

Hãy dùng đúng tám dòng trong `Data!A1:E9`, đơn vị **nghìn VND**, và giả định các ô cột E đều là **số Excel hợp lệ**. Tự trả lời trước khi xem phần đối chiếu.

1. Khi không có bộ lọc và không hàng nào ẩn, `SUM(E2:E9)`, `SUBTOTAL(9,E2:E9)` và `SUBTOTAL(109,E2:E9)` lần lượt là bao nhiêu?
2. Lọc `status=PAID`. Vì sao `SUM` không giảm xuống 740, trong khi hai công thức `SUBTOTAL` giảm?
3. Giữ `PAID`, lọc thêm `channel=web`. Viết các dòng còn hiện và tính `SUBTOTAL(109,E2:E9)`.
4. Trong trạng thái câu 3, Hide Row hàng 4 (D03, 200). Hãy tính lại `SUM`, `SUBTOTAL(9)`, `SUBTOTAL(109)` và `SUMIFS(PAID,web)`.
5. Bỏ mọi AutoFilter nhưng vẫn để hàng 4 ẩn thủ công. Vì sao `SUBTOTAL(9)` và `SUBTOTAL(109)` khác nhau?
6. Viết công thức Excel tính tổng các dòng `PAID` thuộc cửa hàng B, bất kể đang lọc hay ẩn hàng. Kết quả là bao nhiêu?
7. Một người nhập `E10=SUBTOTAL(109,E2:E9)` rồi nhập `E11=SUM(E2:E10)` khi không có lọc/ẩn. Con số ở E11 là bao nhiêu và tại sao sai nếu gọi là tổng dữ liệu nguồn?
8. Nếu E4 chứa giá trị 200 nhưng người dùng chỉ Hide Column E, `SUBTOTAL(109,E2:E9)` có tự bỏ giá trị 200 không? Tại sao?
9. Một ô `amount` của đơn `PAID` bị để trống do chưa đồng bộ. Có nên gọi tổng hiện tại là doanh số 0 bổ sung từ ô đó không? Cần kiểm tra gì?
10. Khi chuyển báo cáo sang Power BI, có đúng là `SUM` trong DAX sẽ luôn giữ tổng 800 bất kể slicer không? Giải thích sự khác nhau với Excel worksheet.

### Đáp án tự đối chiếu

1. Cả ba đều **800** vì tám hàng đều đang hiển thị.
2. `SUM = 800` vì Excel `SUM` không bỏ các dòng chỉ do AutoFilter; hai `SUBTOTAL` đều bỏ D07 đã bị lọc ra nên bằng **740**.
3. D01 (120), D03 (200), D05 (150); `SUBTOTAL(109) = 120+200+150 = 470`.
4. `SUM = 800`, `SUBTOTAL(9) = 470`, `SUBTOTAL(109) = 270`, `SUMIFS(PAID,web) = 470`. Mã `9` vẫn tính hàng 4 ẩn thủ công; mã `109` bỏ hàng 4.
5. `SUBTOTAL(9) = 800` (tính hàng ẩn thủ công), `SUBTOTAL(109) = 600` (không tính E4=200).
6. Công thức: `=SUMIFS(Data!$E$2:$E$9,Data!$D$2:$D$9,"PAID",Data!$C$2:$C$9,"B")`. Cửa hàng B có D03=200, D04=50, D08=40; tổng **290** nghìn VND.
7. `E10 = 800`, nên `SUM(E2:E10) = 800+800 = 1.600`; tổng nguồn đúng chỉ có **800**. Nếu E11 dùng `SUBTOTAL(109,E2:E10)`, nó bỏ qua E10 vì E10 là một `SUBTOTAL` lồng trong tham chiếu.
8. **Không.** `SUBTOTAL(109)` điều chỉnh theo hàng ẩn thủ công, không theo cột ẩn; khi không lọc/ẩn hàng, tổng vẫn **800**.
9. **Không.** Cần kiểm tra bản ghi nguồn đã đủ, kiểu dữ liệu, lý do thiếu và chính sách xử lý `NULL`/trống; không được ngầm hiểu thiếu là số 0 đã xác nhận.
10. **Không đúng.** DAX `SUM` chịu ảnh hưởng **filter context** phù hợp; Excel worksheet `SUM(E2:E9)` vẫn cộng cả những hàng bị AutoFilter lọc khỏi màn hình. Phải kiểm tra measure, quyền và bộ lọc cụ thể trong công cụ sử dụng.

## 13. Checklist dùng trước khi gửi file báo cáo

| Câu hỏi kiểm tra | Dấu hiệu đạt |
|---|---|
| Đang tính **tổng nguồn**, **tổng dòng hiện** hay **KPI nghiệp vụ**? | Tiêu đề/note trên bảng ghi rõ phạm vi. |
| `SUM` có được dùng đúng chỗ không? | Tổng nguồn 800 không đổi khi lọc/ẩn dòng. |
| `SUBTOTAL` có dùng đúng mã 9/109 không? | Bộ lọc luôn bỏ hàng không hiện; Hide Row chỉ làm `109` bỏ hàng. |
| Có ai nhầm Hide Row với loại trừ đơn hủy không? | KPI `PAID` dùng điều kiện thật, không dựa vào thao tác giao diện. |
| Các cột số có đúng kiểu và đơn vị? | Không chứa text số, lỗi ô hoặc giá trị chưa biết bị xem là 0. |
| Có hàng tổng phụ lẫn vào dữ liệu nguồn? | Fact giữ dạng bảng phẳng, không cộng trùng dòng tổng. |
| Bộ lọc có bao phủ toàn bộ bảng dữ liệu không? | Vùng AutoFilter/Table đúng từ hàng tiêu đề tới dòng cuối. |
| Kết quả có đối soát bằng dữ liệu mẫu? | 800 tổng nguồn, 740 PAID, 470 PAID-web, 270 PAID-store. |
| Thêm dòng mới có làm hỏng tham chiếu? | Bảng Table hoặc phạm vi được mở rộng đúng. |
| Người dùng có biết trạng thái lọc/ẩn không? | Có nhãn bộ lọc, kỳ dữ liệu và hướng dẫn reset/unhide. |
| Có dữ liệu nhạy cảm trong workbook? | Đã giới hạn phần dữ liệu xuất; không dựa vào ẩn hàng để bảo mật. |

**Ghi nhớ:** `SUM` trả lời “**có bao nhiêu giá trị số trong vùng tham chiếu**”, bất kể hàng bị lọc hoặc ẩn. `SUBTOTAL(9,...)` bỏ **hàng bị AutoFilter lọc ra** nhưng vẫn tính **hàng ẩn thủ công**; `SUBTOTAL(109,...)` bỏ **cả hai loại hàng**. Khi cần **KPI kinh doanh nhất quán**, hãy dùng điều kiện được định nghĩa rõ như `SUMIFS` thay vì lấy một tổng phụ thuộc trạng thái hiển thị làm sự thật nghiệp vụ.
