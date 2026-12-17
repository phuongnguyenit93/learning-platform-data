# Chọn tham chiếu tương đối, tuyệt đối và hỗn hợp khi sao chép công thức

> **Chương:** Excel và công thức cơ bản  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, xây dựng bảng tính và báo cáo, đối soát số liệu, cập nhật dữ liệu và bàn giao cho Excel, Power BI, Tableau hoặc Looker.

Một bảng doanh thu có thể tính đúng ở dòng đầu nhưng **sai hàng trăm dòng bên dưới** chỉ vì người lập bảng kéo công thức mà không khóa ô chứa tỷ lệ phí. Ở dòng 5, `=F5*J2` cho kết quả đúng. Sau khi sao chép xuống dòng 6, Excel chuyển thành `=F6*J3`: công thức vẫn hợp lệ về cú pháp, nhưng ô J3 có thể trống, chứa tỷ lệ khác hoặc ghi chú. Sai số này dễ lọt vào PivotTable và báo cáo BI nếu không kiểm tra.

Để sao chép công thức an toàn, cần hiểu **phần nào của địa chỉ phải di chuyển cùng vị trí công thức và phần nào phải được giữ cố định**. Excel hỗ trợ ba kiểu: tham chiếu **tương đối**, **tuyệt đối** và **hỗn hợp**. Dấu `$` không có nghĩa “ô chứa tiền”; nó là ký hiệu cố định **cột** hoặc **hàng** khi sao chép công thức.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chính xác `A1`, `$A$1`, `$A1`, `A$1` và dự đoán địa chỉ sau khi sao chép theo hàng/cột.
2. Chọn tham chiếu phù hợp cho phép tính **theo từng dòng**, tham số dùng chung và ma trận có hai chiều.
3. Viết công thức doanh thu, chiết khấu và phí ước tính có thể kéo xuống mà không làm lệch ô tham số.
4. Viết `SUMIFS` dùng dải nguồn cố định và tiêu chí theo **cửa hàng/hàng** cùng **tháng/cột**.
5. Phân biệt tham chiếu A1 với **Excel Table, structured reference, named range**, liên kết sheet và giá trị đã dán.
6. Kiểm tra bằng số liệu độc lập, lần theo công thức lỗi và bảo vệ ý nghĩa KPI trước khi đưa kết quả sang PivotTable hoặc dashboard.

## 2. Một tham chiếu Excel gồm hai phần có thể di chuyển

Ở kiểu địa chỉ A1, `C7` gồm **cột C** và **hàng 7**. Khi sao chép ô có công thức, Excel điều chỉnh các địa chỉ **tương đối** theo độ lệch giữa vị trí cũ và vị trí mới.

| Cách viết | Cột | Hàng | Ý nghĩa khi sao chép |
|---|---|---|---|
| `C7` | Tương đối | Tương đối | Cột và hàng đều dịch theo công thức |
| `$C$7` | Tuyệt đối | Tuyệt đối | Cả cột C lẫn hàng 7 đều giữ nguyên |
| `$C7` | **Cột cố định** | Hàng tương đối | Luôn lấy cột C, nhưng hàng có thể thay đổi |
| `C$7` | Cột tương đối | **Hàng cố định** | Cột có thể thay đổi, luôn lấy hàng 7 |

**Dấu `$` đứng trước thành phần nào thì cố định thành phần đó:**

- `$C7`: dấu `$` đứng **trước C**, nên **cột C** được giữ nguyên; hàng 7 không bị khóa.
- `C$7`: dấu `$` đứng **trước 7**, nên **hàng 7** được giữ nguyên; cột C không bị khóa.
- `$C$7`: cả hai thành phần đều cố định.
- `C7`: không cố định thành phần nào.

Tham chiếu tuyệt đối là **cố định địa chỉ khi sao chép**, không phải khóa quyền chỉnh sửa ô, không đóng băng giá trị, và không biến ô thành một hằng số. Nếu người dùng đổi giá trị ở C7, công thức `=$C$7` vẫn tính theo **giá trị mới** của C7.

### 2.1. Một công thức có thể chứa nhiều loại tham chiếu

Ví dụ ô E5 chứa:

~~~excel
=B5*$C$2+$D5+E$2
~~~

Các thành phần có mục đích khác nhau:

- `B5`: số liệu nằm **cùng hàng**, di chuyển theo cả hai chiều.
- `$C$2`: tham số chung đặt **đúng một ô**, giữ nguyên khi kéo.
- `$D5`: luôn nhìn về **cột D**, nhưng phải đi theo hàng hiện hành.
- `E$2`: luôn nhìn về **hàng 2**, nhưng phải đi theo cột hiện hành.

Không phải cứ nhìn thấy `$` là công thức đúng. Cần xem **bố cục và mục đích** của từng thành phần để chọn khóa.

## 3. Quy tắc dịch công thức: tính theo độ lệch nguồn–đích

Giả sử ta **sao chép** công thức từ E5 sang G8. Vị trí mới cách chỗ cũ:

- **+2 cột**: E → G.
- **+3 hàng**: 5 → 8.

Excel áp dụng độ lệch cho từng phần *không bị cố định*:

| Tham chiếu trong E5 | Sau khi sao chép sang G8 | Lý do |
|---|---|---|
| `B5` | `D8` | Cột B dịch +2; hàng 5 dịch +3 |
| `$C$2` | `$C$2` | Cả cột C và hàng 2 cố định |
| `$D5` | `$D8` | Cột D cố định; hàng +3 |
| `E$2` | `G$2` | Cột +2; hàng 2 cố định |

Vì vậy công thức tại G8 trở thành:

~~~excel
=D8*$C$2+$D8+G$2
~~~

Đây là quy tắc dự đoán được, không phụ thuộc con số hiện nằm trong các ô. Nếu B5 là số lượng và D8 là cột ghi chú, việc **sao chép sang vùng khác cấu trúc** có thể tạo logic vô nghĩa dù Excel dịch địa chỉ hoàn toàn đúng. Phải xác định **vùng được phép sao chép** trước khi kéo công thức.

### 3.1. Bốn lần sao chép dễ nhớ

Giả sử công thức ở F6 lần lượt chỉ chứa một địa chỉ:

| Trong F6 | Sao chép xuống F7 | Sao chép sang G6 | Sao chép chéo sang H9 |
|---|---|---|---|
| `=C6` | `=C7` | `=D6` | `=E9` |
| `=$C$6` | `=$C$6` | `=$C$6` | `=$C$6` |
| `=$C6` | `=$C7` | `=$C6` | `=$C9` |
| `=C$6` | `=C$6` | `=D$6` | `=E$6` |

**Nhớ bằng câu hỏi:** “Khi kéo **xuống**, có cần giữ hàng không? Khi kéo **ngang**, có cần giữ cột không?” Khóa đúng thành phần, không khóa cả hai theo thói quen.

## 4. Ví dụ xuyên suốt: sao chép công thức doanh thu theo đơn

**Dữ liệu minh họa độc lập**, không phải dữ liệu doanh nghiệp thật. Một nhóm BI dùng Excel để kiểm tra giá trị đơn hàng trước khi xuất báo cáo. Sheet `Orders` có một dòng cho mỗi đơn; mọi số tiền là **VND**. Tỷ lệ chiết khấu được lưu dạng số phần trăm thực (ví dụ 5% tương đương 0,05), không phải chuỗi văn bản.

Định nghĩa các cột trên sheet `Orders`:

| Cột | Nội dung | Hạt/đơn vị |
|---|---|---|
| A | `order_id` | Một dòng / đơn |
| B | `qty` | Số lượng |
| C | `unit_price_vnd` | VND/đơn vị sản phẩm |
| D | `discount_pct` | Tỷ lệ chiết khấu của đơn |
| E | `gross_vnd` | VND, tính bằng lượng × đơn giá |
| F | `net_vnd` | VND, gross sau chiết khấu |
| G | `estimated_handling_fee_vnd` | VND, phí ước tính để phân tích |
| J2 | `fee_rate` | **2%** = 0,02, tham số chung |

Trong bài này, `estimated_handling_fee_vnd` chỉ là **phí mô phỏng phục vụ phân tích**, không phải thuế VAT, khoản ghi nhận kế toán hay lợi nhuận chính thức. Muốn đưa vào KPI tài chính cần chủ sở hữu xác nhận phạm vi, nguồn và chính sách.

**Dữ liệu nhập ở A5:D8**:

| Hàng | order_id (A) | qty (B) | unit_price_vnd (C) | discount_pct (D) |
|---|---|---:|---:|---:|
| 5 | O-A | 10 | 120.000 | 5% |
| 6 | O-B | 5 | 200.000 | 10% |
| 7 | O-C | 8 | 75.000 | 0% |
| 8 | O-D | 2 | 300.000 | 5% |

### 4.1. Công thức theo hàng: dùng tham chiếu tương đối

Ô **E5** tính tổng tiền hàng:

~~~excel
=B5*C5
~~~

Ô **F5** tính tiền sau chiết khấu:

~~~excel
=E5*(1-D5)
~~~

Khi sao chép E5:F5 xuống hàng 8:

| Vị trí | Công thức sau sao chép | Ý nghĩa |
|---|---|---|
| E6 | `=B6*C6` | Số lượng và giá của O-B |
| E8 | `=B8*C8` | Số lượng và giá của O-D |
| F6 | `=E6*(1-D6)` | Gross và chiết khấu của O-B |
| F8 | `=E8*(1-D8)` | Gross và chiết khấu của O-D |

Không cần khóa cột B, C, D hoặc E khi **chỉ kéo xuống trong bảng cùng cấu trúc**: mỗi dòng phải tự tham chiếu số liệu của **chính đơn đó**.

### 4.2. Tham số dùng chung: dùng tham chiếu tuyệt đối

Ô `J2` chứa **2%**. Ô **G5** phải lấy `net_vnd` của cùng hàng, nhân với tỷ lệ phí cố định tại J2:

~~~excel
=F5*$J$2
~~~

Sao chép xuống:

| Vị trí | Công thức đúng |
|---|---|
| G5 | `=F5*$J$2` |
| G6 | `=F6*$J$2` |
| G7 | `=F7*$J$2` |
| G8 | `=F8*$J$2` |

Nếu viết `=F5*J2`, khi sao chép xuống G8 công thức sẽ thành `=F8*J5`, **không còn dùng ô J2**. Nếu J5 trống, phép nhân có thể cho **0** mà không tạo lỗi rõ ràng. Đây là tình huống đặc biệt nguy hiểm: không có lỗi `#REF!` nhưng KPI sai.

### 4.3. Kết quả đối soát độc lập

| Đơn | Gross (E) | Net (F) | Phí 2% (G) |
|---|---:|---:|---:|
| O-A | 1.200.000 | 1.140.000 | 22.800 |
| O-B | 1.000.000 | 900.000 | 18.000 |
| O-C | 600.000 | 600.000 | 12.000 |
| O-D | 600.000 | 570.000 | 11.400 |
| **Tổng** | **3.400.000** | **3.210.000** | **64.200** |

Các phép kiểm tra:

\[
\text{Gross}=1.200.000+1.000.000+600.000+600.000
=3.400.000\ \text{VND}
\]

\[
\text{Discount}=60.000+100.000+0+30.000=190.000\ \text{VND}
\]

\[
\text{Net}=3.400.000-190.000=\boxed{3.210.000\ \text{VND}}
\]

\[
\text{Phí ước tính}=3.210.000\times 2\%=\boxed{64.200\ \text{VND}}
\]

Trong ô tổng (ví dụ hàng 9, bên ngoài vùng dữ liệu), có thể dùng:

~~~excel
=SUM(E5:E8)
=SUM(F5:F8)
=SUM(G5:G8)
~~~

Ba công thức trên đặt ở **ba ô E9, F9, G9 tương ứng**; đây là các công thức riêng, không phải ba dòng cùng nhập một ô. Không tính hàng tổng vào vùng sao chép của từng đơn để tránh cộng vòng hoặc nhân bản tổng.

## 5. Khi nào cần tham chiếu hỗn hợp?

Tham chiếu hỗn hợp đặc biệt hữu ích khi **một công thức được sao chép cả xuống hàng và sang cột**. Ví dụ xây bảng kế hoạch doanh thu theo **cửa hàng × tháng**, trong đó:

- **Mỗi cửa hàng có một mức kế hoạch cơ sở**, đặt ở cột B.
- **Mỗi tháng có hệ số điều chỉnh**, đặt ở hàng 4.
- Ô giao giữa cửa hàng và tháng = **kế hoạch cơ sở × hệ số tháng**.

**Dữ liệu giả lập theo triệu VND:** ô B5 = 100, B6 = 80, B7 = 60; ô C4 = 90%, D4 = 100%, E4 = 110%.

| Hàng | A: Cửa hàng | B: Kế hoạch cơ sở (triệu VND) | C: Tháng 01 (90%) | D: Tháng 02 (100%) | E: Tháng 03 (110%) |
|---|---|---:|---:|---:|---:|
| 4 | Tiêu đề hệ số | — | **90%** | **100%** | **110%** |
| 5 | CH-BAC | **100** | 90 | 100 | 110 |
| 6 | CH-NAM | **80** | 72 | 80 | 88 |
| 7 | CH-TAY | **60** | 54 | 60 | 66 |

Đặt công thức duy nhất ở **C5**:

~~~excel
=$B5*C$4
~~~

Sao chép **ngang tới E5**, sau đó **xuống tới E7**. Excel tự biến đổi:

| Ô đích | Công thức | Kết quả (triệu VND) |
|---|---|---:|
| C5 | `=$B5*C$4` | 100 × 90% = **90** |
| D5 | `=$B5*D$4` | 100 × 100% = **100** |
| E5 | `=$B5*E$4` | 100 × 110% = **110** |
| C6 | `=$B6*C$4` | 80 × 90% = **72** |
| D6 | `=$B6*D$4` | 80 × 100% = **80** |
| E7 | `=$B7*E$4` | 60 × 110% = **66** |

Giải thích **hai dấu `$` khác nhau**:

- `$B5`: **khóa cột B** vì kế hoạch cơ sở luôn nằm ở cột B; **không khóa hàng** vì mỗi cửa hàng có kế hoạch khác nhau.
- `C$4`: **khóa hàng 4** vì hệ số tháng luôn nằm trên hàng 4; **không khóa cột** vì mỗi tháng dùng hệ số riêng.

Nếu dùng `=$B$5*C$4`, mọi cửa hàng sẽ lấy kế hoạch cơ sở **100 của CH-BAC**, khiến CH-NAM và CH-TAY bị tính thừa. Nếu dùng `=$B5*$C$4`, cả ba tháng đều lấy hệ số **90%** và kết quả không thay đổi theo tháng.

**Đối soát bảng:** tổng CH-BAC = 90+100+110 = **300**; CH-NAM = 72+80+88 = **240**; CH-TAY = 54+60+66 = **180** triệu VND. Tổng của cả ma trận là:

\[
300+240+180=\boxed{720\ \text{triệu VND}}
\]

Tổng theo tháng lần lượt **216, 240 và 264 triệu VND**. Hai cách cộng (theo hàng và theo cột) phải cho cùng **720 triệu VND**.

## 6. Công thức chọn kiểu tham chiếu: bốn câu hỏi thực tế

Khi nhìn một địa chỉ trong công thức, đừng bắt đầu bằng cách nhấn F4 liên tục. Hãy hỏi:

| Mục đích của giá trị được tham chiếu | Khi kéo xuống? | Khi kéo ngang? | Kiểu phù hợp |
|---|---|---|---|
| Dữ liệu của **dòng hiện tại** ở vị trí tương ứng | Đi xuống theo dòng | Nếu sao ngang có cấu trúc tương ứng, đi theo cột | `B5` — tương đối |
| **Một ô tham số duy nhất** như `J2` | Không đổi | Không đổi | `$J$2` — tuyệt đối |
| **Cột thông tin của từng dòng**, như kế hoạch cơ sở cột B | Hàng đổi | Cột B giữ | `$B5` — khóa cột |
| **Hàng hệ số từng cột**, như tháng ở hàng 4 | Hàng 4 giữ | Cột đổi | `C$4` — khóa hàng |

Nếu bạn chỉ kéo xuống, đôi khi `B5` và `$B5` cho **cùng kết quả**. Khác biệt lộ ra khi sao chép **ngang**. Vì vậy nên chọn kiểu tham chiếu theo **hướng sao chép dự kiến và khả năng bảo trì**, không chỉ theo lần kéo thử đầu tiên.

## 7. SUMIFS cho báo cáo BI: cố định dải nguồn, di chuyển tiêu chí

Bảng đối soát doanh thu thường có **cửa hàng ở hàng**, **tháng ở cột** và số liệu nguồn ở bảng giao dịch. `SUMIFS` là ví dụ điển hình cần **phối hợp ba kiểu tham chiếu trong một công thức**.

Giả sử sheet `Data` chứa dữ liệu đã kiểm tra, một dòng/đơn đủ điều kiện ghi nhận, không trùng; các cột:

- `Data!A`: `store_id`.
- `Data!B`: `completed_date_local` kiểu ngày/giờ Excel hợp lệ.
- `Data!D`: `net_vnd` kiểu số VND.

Bộ dữ liệu độc lập:

| Hàng trên Data | A: Cửa hàng | B: Ngày hoàn tất (giờ VN) | D: Net (VND) |
|---|---|---|---:|
| 5 | CH-BAC | 2026-11-03 | 500.000 |
| 6 | CH-BAC | 2026-11-22 | 250.000 |
| 7 | CH-NAM | 2026-11-15 | 300.000 |
| 8 | CH-BAC | 2026-12-02 | 400.000 |
| 9 | CH-NAM | 2026-12-11 | 100.000 |
| 10 | CH-NAM | 2026-10-31 | 999.999 |

Sheet `Summary`:

- `A5` = `CH-BAC`, `A6` = `CH-NAM`.
- `B4` là **ngày thực** `2026-11-01` (định dạng hiển thị “11/2026”).
- `C4` là **ngày thực** `2026-12-01` (định dạng hiển thị “12/2026”).
- Ô giao **B5** cần tổng doanh thu CH-BAC trong tháng 11.

### 7.1. Công thức có thể sao chép hai chiều

~~~excel
=SUMIFS(Data!$D$5:$D$1000,Data!$A$5:$A$1000,$A5,Data!$B$5:$B$1000,">="&B$4,Data!$B$5:$B$1000,"<"&EDATE(B$4,1))
~~~

**Đọc công thức theo từng mảnh:**

| Thành phần | Vì sao viết như vậy? |
|---|---|
| `Data!$D$5:$D$1000` | Dải cộng net ở sheet Data **không đổi** khi kéo |
| `Data!$A$5:$A$1000` | Dải so mã cửa hàng cố định |
| `$A5` | Tiêu chí cửa hàng **đổi theo hàng** (CH-BAC → CH-NAM), cột A giữ |
| `Data!$B$5:$B$1000` | Dải so ngày cố định, xuất hiện hai lần để đặt hai điều kiện |
| `">="&B$4` | Ngày hoàn tất từ **đầu tháng** ở hàng 4, cột đổi khi kéo ngang |
| `"<"&EDATE(B$4,1)` | Ngày trước **đầu tháng kế tiếp**, tránh sót giao dịch có giờ trong ngày cuối tháng |

Lưu ý `"!="` không phải toán tử dùng trong công thức này; chuỗi điều kiện Excel là `">="` và `"<"`, nối với **ô ngày thực** bằng `&`. Nếu B4 chỉ là chuỗi văn bản “11/2026” chứ không phải ngày hợp lệ, công thức có thể sai hoặc phụ thuộc thiết lập địa phương. `EDATE` phải nhận giá trị ngày Excel hợp lệ.

Sao chép B5 sang C5:

~~~excel
=SUMIFS(Data!$D$5:$D$1000,Data!$A$5:$A$1000,$A5,Data!$B$5:$B$1000,">="&C$4,Data!$B$5:$B$1000,"<"&EDATE(C$4,1))
~~~

Sao chép B5 xuống B6: các dải `Data!$` giữ nguyên, ngày `B$4` giữ nguyên, nhưng **`$A5` trở thành `$A6`**.

### 7.2. Đáp án đối soát cho Summary

| Summary | Tháng 11/2026 (B) | Tháng 12/2026 (C) | Tổng |
|---|---:|---:|---:|
| CH-BAC (hàng 5) | **750.000** | **400.000** | 1.150.000 |
| CH-NAM (hàng 6) | **300.000** | **100.000** | 400.000 |
| **Tổng** | **1.050.000** | **500.000** | **1.550.000** |

Đơn ngày **31/10** trị giá **999.999 VND** không thuộc tháng 11 hay 12, nên không xuất hiện trong bảng Summary này. Không tự chỉnh công thức để làm tổng Summary bằng tổng **toàn bộ dữ liệu nguồn 2.549.999 VND**, vì **phạm vi kỳ khác nhau**.

**Phạm vi nguồn:** dải cố định đến hàng 1000 chỉ hợp lệ khi dữ liệu thực luôn nằm trong dải đó. Nếu nguồn được bổ sung tới hàng 1001, công thức sẽ bỏ sót. Với báo cáo cập nhật thường xuyên, nên chuyển vùng nguồn thành **Excel Table** và dùng tham chiếu có cấu trúc, hoặc dùng Power Query/Data Model; phải kiểm tra kết quả sau refresh.

## 8. Tham chiếu giữa các sheet và phạm vi workbook

Không bắt buộc ô tham số nằm trên cùng sheet với dữ liệu. Chẳng hạn sheet `Config` có `B2 = 2%` và sheet `Orders` dùng tham số ấy:

~~~excel
=F5*Config!$B$2
~~~

Nếu tên sheet có dấu cách hoặc ký tự cần bảo vệ trong công thức, đặt tên sheet trong dấu nháy đơn:

~~~excel
=F5*'Cấu hình'!$B$2
~~~

Dấu `$` vẫn chỉ khóa **cột B** và **hàng 2**; tên sheet xác định nơi lấy tham số. Khi công thức ở **G5** được sao chép xuống **G6**, nó trở thành `=F6*Config!$B$2`, dùng đúng giá trị của dòng hiện tại nhân cùng một ô Config.

**Lưu ý:**

- Nếu đổi tên sheet bằng chức năng Excel, công thức tham chiếu thường được cập nhật theo tên mới; vẫn phải kiểm tra sau tái cấu trúc workbook hoặc xuất/nhập dữ liệu.
- Sao chép giữa các workbook có thể tạo **liên kết ngoài** (external link) khác mong đợi; một file báo cáo gửi cho người khác không nhất thiết tự cập nhật đúng nếu thiếu file nguồn, quyền hoặc đường dẫn.
- Cố định địa chỉ `$B$2` **không** cố định phiên bản tham số. Nếu phí thay đổi từ 2% sang 3%, toàn bộ công thức trỏ tới ô đó có thể đổi kết quả; muốn tái lập số liệu đã công bố, cần ghi mốc hiệu lực, phiên bản và snapshot.
- Không sử dụng ô tỷ lệ chung khi doanh nghiệp có **tỷ lệ khác nhau theo thời gian hoặc sản phẩm**; lúc đó cần bảng quy tắc theo khóa/kỳ chứ không khóa một ô duy nhất.

## 9. Tên vùng và Excel Table: giảm phụ thuộc vào tọa độ ô

### 9.1. Named range cho một tham số kinh doanh

Có thể đặt tên `HandlingFeeRate` cho ô `Config!$B$2`. Khi ấy:

~~~excel
=F5*HandlingFeeRate
~~~

Tên dễ đọc và tái sử dụng hơn `$B$2`. Nhưng **đặt tên không tự bảo đảm tham số đúng**: cần kiểm tra phạm vi tên (*scope* workbook hay sheet), ô mà tên đang trỏ tới, phiên bản quy tắc và ai được phép sửa.

Tên `HandlingFeeRate` trong ví dụ là **một tham số**, không phải tỷ lệ pháp lý được áp dụng mặc định cho mọi đơn.

### 9.2. Excel Table và structured references

Nếu chuyển vùng dữ liệu thành một **Excel Table** tên `tblOrders`, Excel hỗ trợ công thức dùng tên cột:

~~~excel
=[@qty]*[@unit_price_vnd]
~~~

Trong cột `gross_vnd`, `[@qty]` và `[@unit_price_vnd]` chỉ **giá trị của hàng đang tính trong bảng**. Cột `net_vnd` có thể dùng:

~~~excel
=[@gross_vnd]*(1-[@discount_pct])
~~~

Cột phí ước tính:

~~~excel
=[@net_vnd]*HandlingFeeRate
~~~

Tổng net của toàn bảng:

~~~excel
=SUM(tblOrders[net_vnd])
~~~

**Lợi ích:** tên cột bền hơn khi chèn cột giữa bảng; công thức cột tính toán có thể được điền vào các hàng mới của Table; dải `tblOrders[net_vnd]` mở rộng khi thêm dòng hợp lệ vào Table.

**Giới hạn:** structured references có **quy tắc copy/fill riêng**, không hoàn toàn giống A1 với dấu `$`. Khi kéo công thức **ngang** giữa các cột Table, tham chiếu cột có thể thay đổi theo thao tác và phiên bản Excel; phải thử ở workbook thực. Không dùng việc “tôi đã đặt tên cột” như lý do bỏ qua kiểm tra sau khi sao chép.

### 9.3. Khi nào không nên dùng cả vùng A1 cố định?

Nếu báo cáo cần xử lý hàng chục nghìn đơn hoặc cập nhật mỗi ngày, một dải `$D$5:$D$1000` có thể lỗi do **nguồn tăng thêm hàng**. Nên cân nhắc:

- Excel Table có kiểm tra dữ liệu phát sinh.
- Power Query để chuẩn hóa và làm mới nguồn.
- Data Model/Power Pivot hoặc truy vấn từ dữ liệu đã chứng nhận khi cần quan hệ và hạt phức tạp.

**Quy tắc tham chiếu vẫn cần biết:** kể cả khi dùng Table, bạn vẫn phải phân biệt giá trị **của hàng hiện hành**, giá trị **tham số chung** và giá trị **hàng tiêu đề/cột tham chiếu**.

## 10. Sao chép, điền công thức và di chuyển ô không giống nhau

Những thao tác thường gây nhầm:

| Thao tác | Điều gì cần hiểu? | Kiểm tra thực tế |
|---|---|---|
| **Copy/Paste công thức** | Tham chiếu tương đối dịch theo vị trí đích | Dán E5 sang E6: `=B5*C5` → `=B6*C6` |
| **Fill Down/Fill Right** | Thường áp dụng quy tắc sao chép theo hướng điền | Kiểm tra ô đầu, giữa, cuối vùng điền |
| **Cắt (Cut) rồi dán sang vị trí khác** | Thường là **di chuyển** ô/công thức, không phải sao chép một bản mới | Không dùng quy tắc “+số hàng/cột” của Copy để đoán; thử trực tiếp |
| **Chèn/xóa hàng hoặc cột** | Excel có thể **cập nhật địa chỉ** để giữ tham chiếu tới vùng dữ liệu ban đầu | Đối soát lại phạm vi `SUM`, `SUMIFS`, tham số và lỗi `#REF!` |
| **Paste Special → Values** | Chỉ dán **kết quả hiện tại**, không mang công thức động | Không chờ giá trị tự cập nhật khi tham số đổi |
| **Copy giữa các workbook** | Có thể mang theo liên kết hoặc công thức tham chiếu nguồn ngoài | Kiểm tra đường dẫn, quyền truy cập, nguồn dữ liệu sau mở lại |
| **Thêm hàng vào Excel Table** | Có thể tự áp dụng công thức cột được tính | Kiểm tra dữ liệu mới đã có công thức/kiểu đúng |

### 10.1. Phím F4 và chỉnh công thức

Trong nhiều phiên bản Excel trên Windows, khi đang **chỉnh sửa một tham chiếu trong công thức**, chọn hoặc đặt con trỏ vào địa chỉ rồi nhấn **F4** để lần lượt đổi:

~~~text
A1 -> $A$1 -> A$1 -> $A1 -> A1
~~~

Với một số bàn phím/laptop hoặc Excel trên macOS, có thể cần tổ hợp phím/chế độ chức năng khác. Điều quan trọng là nhìn thấy **địa chỉ trong Formula Bar** đổi đúng kiểu; không mặc định phím F4 có cùng hành vi trên mọi máy.

### 10.2. Dấu `$` không phải khóa chỉnh sửa ô

Khóa tham chiếu `$J$2` **không ngăn** người dùng sửa giá trị ở J2. Muốn ngăn sửa ngoài quy trình, có thể dùng:

- **Data Validation** giới hạn giá trị hợp lệ của tham số.
- **Cell Protection/Protect Sheet** hoặc phân quyền tệp để hạn chế chỉnh sửa, tùy yêu cầu.
- **Version/snapshot** để lưu trạng thái được duyệt khi phát hành báo cáo.

Các biện pháp này phục vụ **quản trị dữ liệu**, khác chức năng của dấu `$`.

## 11. Các lỗi sao chép công thức phổ biến

| Cách viết hoặc thao tác | Lỗi dễ phát sinh | Cách sửa |
|---|---|---|
| `=F5*J2` kéo từ G5 xuống G8 | Tham số J2 trượt thành J5 | `=F5*$J$2` |
| `=F$5*$J$2` kéo xuống | Cả bốn dòng đều dùng **net của dòng 5** | `=F5*$J$2` |
| `=$B$5*C$4` kéo trong ma trận | Mọi cửa hàng dùng cơ sở của CH-BAC | `=$B5*C$4` |
| `=$B5*$C$4` kéo ngang | Mọi tháng dùng hệ số tháng 01 | `=$B5*C$4` |
| `=B5*C5` kéo sang hàng tổng | Tính tiếp một dòng không phải đơn | Giới hạn vùng sao chép; dùng `SUM` ở hàng tổng |
| `SUMIFS` dùng `Data!D5:D1000` tương đối | Dải nguồn tự trượt khi sao chép matrix | Khóa dải nguồn `Data!$D$5:$D$1000` hoặc dùng Table |
| Cột ngày chứa text “11/2026” | So ngày bằng `SUMIFS` không ổn định | Dùng ngày Excel thực (ví dụ 01/11/2026), format hiển thị tháng |
| Dải nguồn đến hàng 1000 nhưng có dữ liệu tới 1200 | Mất 200 dòng ở kỳ mới | Chuyển nguồn sang Table/Power Query và có kiểm tra completeness |
| Tham chiếu đến ô đã bị xóa | Lỗi `#REF!` | Kiểm tra lại cấu trúc và vùng tham chiếu |
| Một phần tử chiết khấu lưu là chuỗi `"5%"` | Công thức/đối soát có thể lỗi hoặc tính không nhất quán | Chuẩn hóa thành tỷ lệ số, kiểm tra kiểu dữ liệu |
| Ô `J2` trống hoặc chứa 200 thay vì 2% | Phí có thể bằng 0 hoặc tăng đột biến | Validation: `J2` là số trong khoảng được duyệt, ví dụ 0–1 |
| Sao chép công thức rồi chỉ nhìn tổng | Một số dòng sai nhưng tổng có thể vô tình khớp | Kiểm tra từng dòng mẫu, cực trị và cột phụ |

**Không dùng `IFERROR(formula,0)` như cách khắc phục chung** khi chưa biết lỗi từ đâu: nó có thể biến lỗi nguồn hoặc tham chiếu thành **số 0 có vẻ hợp lệ**. Chỉ dùng giá trị thay thế nếu có quy tắc nghiệp vụ về dữ liệu thiếu đã được phê duyệt.

## 12. Quy trình kiểm tra công thức khi làm báo cáo

Một quy trình thực dụng cho sheet nhiều dòng:

1. **Viết đặc tả hạt:** mỗi dòng là một đơn, một SKU-ngày hay một cửa hàng-tháng? Kiểm tra khóa để không cộng lặp.
2. **Đánh dấu nguồn và tham số:** cột nào thay theo dòng, ô nào là quy tắc dùng chung, hàng nào là tiêu đề tháng.
3. **Viết một ô công thức đầu tiên:** giải thích được từng tham chiếu; không copy hàng loạt ngay.
4. **Tự tính tay/độc lập hai trường hợp:** một dòng đầu và một dòng có chiết khấu hoặc điều kiện khác.
5. **Sao chép xuống, ngang hoặc chéo theo phạm vi thiết kế.**
6. **Kiểm tra công thức ở bốn góc:** đầu trái, đầu phải, cuối trái, cuối phải; theo dõi `$` và địa chỉ trong Formula Bar.
7. **Kiểm tra tổng và cột thành phần:** gross, discount, net, phí; với ma trận, tổng theo hàng phải bằng tổng theo cột.
8. **Thử thay tham số có kiểm soát:** đổi J2 từ 2% sang 3% trên bản kiểm thử, kiểm tra **tất cả dòng** cùng thay; khôi phục phiên bản được duyệt.
9. **Thử thêm dòng/tháng và refresh:** các công thức/cột Table/range có mở rộng đúng, không bỏ sót không?
10. **Ghi phạm vi và bằng chứng:** tên file, worksheet, snapshot, phiên bản quy tắc, công thức, người kiểm tra và kết quả.

### 12.1. Công cụ Excel giúp truy lỗi

- **Show Formulas**: bật chế độ hiển thị công thức để tìm ô có `J3` thay vì `$J$2`.
- **Formula Bar**: xem địa chỉ chính xác khi chọn ô; đặc biệt quan trọng cho tham chiếu hỗn hợp.
- **Trace Precedents/Dependents**: theo dõi ô nào cấp dữ liệu và ô nào dùng kết quả.
- **Evaluate Formula**: xem từng bước tính toán để phát hiện lỗi `NULL`/text hoặc dải bị trượt.
- **Conditional Formatting**: làm nổi bật giá trị không hợp lệ, sai biệt vượt dung sai.
- **Data Validation**: buộc tham số tỉ lệ nằm trong phạm vi cho phép.
- **Find & Replace** (có kiểm soát): tìm `J2` hoặc công thức bị sao chép sai; không thay chuỗi hàng loạt mà thiếu kiểm thử.

Các tên chức năng có thể khác theo phiên bản/ngôn ngữ Excel. Dù dùng lệnh nào, **đối soát số liệu là điều kiện nghiệm thu**, không chỉ nhìn công thức có vẻ đúng.

## 13. Tham chiếu đúng chưa đủ: đối soát KPI và phạm vi dữ liệu BI

Việc `=SUM(F5:F8)` cho **3.210.000 VND** không tự chứng minh báo cáo doanh thu chính thức đúng nếu nguồn chứa:

- Nhiều dòng cho cùng `order_id` do nạp lặp.
- Đơn `CANCELLED` hoặc `PENDING` đang bị tính nhầm.
- Hoàn tiền phát sinh sau khi xuất số.
- Nhiều tiền tệ nhưng không có quy đổi.
- Cột `F` khác nghĩa KPI đã phê duyệt (ví dụ net chỉ trừ chiết khấu, chưa trừ refund).

**Dấu `$` chỉ giúp giữ đúng vị trí của tham chiếu trong công thức.** Nó không bảo đảm tính duy nhất của khóa, trạng thái đơn, hợp lệ tài chính hoặc quyền xem dữ liệu.

Khi Excel làm nguồn cho Power BI hoặc được so với Tableau/Looker:

- Chuẩn hóa **metric contract**: hạt, trường tiền, trạng thái, ngày ghi nhận, tiền tệ, bộ lọc.
- Đối soát **tổng của cùng snapshot/cùng phạm vi**, không so bản Excel tuần trước với dashboard mới nhất mà không gắn nhãn.
- Cần phân quyền nguồn và tệp xuất; công thức tham chiếu đúng **không thay thế bảo mật**.
- Tách **phí ước tính vận hành** khỏi KPI doanh thu thuần hoặc lợi nhuận chính thức.
- Nếu người dùng được tùy chọn tỷ lệ, phải ghi rõ đây là **mô phỏng kịch bản**, không tự ghi đè dữ liệu đã chốt.

### 13.1. Công thức tự thay đổi khi thêm dòng cũng là một phần của kiểm soát

Giả sử người dùng thêm O-E vào cuối bảng. Nếu họ đặt công thức thành dải `F5:F8` cố định, hàng mới có thể bị bỏ sót. Không chỉ kiểm tra `$` mà còn phải xác định **dải dữ liệu có bao phủ kỳ hiện tại không**. Excel Table và Power Query có thể giúp, nhưng vẫn cần xác minh số dòng và khóa sau refresh.

## 14. Tiêu chí chấp nhận cho bài toán sao chép công thức

Dùng bộ dữ liệu ở mục 4, 5 và 7. Mỗi AC nên lưu công thức thực tế, ô đích, đáp án độc lập và ảnh/bảng đối soát.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Sao chép tham chiếu `=C6` từ F6 sang G6, F7 và H9 | Lần lượt thành `=D6`, `=C7`, `=E9` |
| **AC-02** | Sao chép `=$C$6` từ F6 sang H9 | Vẫn tham chiếu `$C$6` |
| **AC-03** | Sao chép `=$C6` và `=C$6` từ F6 sang H9 | Lần lượt `=$C9` và `=E$6` |
| **AC-04** | Sao chép E5/F5 xuống E8/F8 | E8 = `B8*C8`; F8 = `E8*(1-D8)` |
| **AC-05** | Sao chép G5 tới G8 khi J2 = 2% | Mọi dòng đều dùng `$J$2`; G8 = **11.400 VND** |
| **AC-06** | Đối soát bốn đơn hàng | Gross **3.400.000**, discount **190.000**, net **3.210.000**, phí **64.200 VND** |
| **AC-07** | Đặt J2 = 3% trên bản thử | Phí toàn bộ = **96.300 VND**; khi khôi phục J2 = 2%, trở lại **64.200 VND** |
| **AC-08** | Sao chép `=$B5*C$4` từ C5 sang E7 | E7 = `$B7*E$4` = **66 triệu VND** |
| **AC-09** | Đối soát ma trận cửa hàng × tháng | Tổng hàng **300/240/180**, tổng cột **216/240/264**, tổng chung **720 triệu VND** |
| **AC-10** | Sao chép `SUMIFS` từ Summary B5 sang C6 | Dải Data không trượt; tiêu chí lấy `$A6` và `C$4`; kết quả **100.000 VND** |
| **AC-11** | Đối soát Summary tháng 11–12/2026 | CH-BAC **750.000/400.000**, CH-NAM **300.000/100.000**, tổng **1.550.000 VND** |
| **AC-12** | Dữ liệu Data có thêm một dòng mới ngoài `$D$5:$D$1000` | Kiểm tra completeness phát hiện thiếu; chuyển sang Table/nguồn động hoặc mở phạm vi đã duyệt |
| **AC-13** | J2 bị để trống hoặc nhập văn bản không phải tỷ lệ | Cảnh báo dữ liệu tham số, không công bố phí **0** như số hợp lệ |
| **AC-14** | Chèn một cột, đổi tên sheet hoặc sao chép sang workbook khác | Kiểm tra lại địa chỉ, liên kết ngoài, kết quả và mã phiên bản; không phát sinh `#REF!` hay lệch số |
| **AC-15** | Gửi bảng Excel cho người chỉ có quyền một cửa hàng | Tệp không chứa dữ liệu cửa hàng ngoài quyền, kể cả sheet ẩn/bản export/đường link |
| **AC-16** | Làm mới và chạy lại trên cùng snapshot, cùng tham số và cùng công thức | Số dòng, tổng, chiết khấu, net, phí và kết quả từng cửa hàng/tháng **không đổi** |

**Chú ý AC-12:** Đây là kiểm thử âm (*negative test*). Một công thức `SUMIFS` vẫn cho kết quả có vẻ bình thường khi dải nguồn không chứa dòng mới; điều kiện PASS là **phát hiện nguy cơ bỏ sót và xử lý**, không phải chấp nhận số thấp hơn.

## 15. Bài tập thực hành: chọn loại tham chiếu cho hai tình huống

Đây là **bộ dữ liệu giả lập độc lập**, không được cộng với các số ở mục 4 hoặc mục 7. Thực hiện bằng Excel hoặc tự ghi địa chỉ công thức trước khi nhập.

### 15.1. Tình huống A — Phí xử lý đơn

Trên sheet `Practice`:

- `J3` chứa tỷ lệ phí chung **3%**.
- Các cột A:G lần lượt là `order_id`, `qty`, `unit_price_vnd`, `discount_pct`, `gross_vnd`, `net_vnd`, `fee_vnd`.
- Các hàng **7–10** là dữ liệu đơn, một dòng/đơn:

| Hàng | order_id (A) | qty (B) | unit_price_vnd (C) | discount_pct (D) |
|---|---|---:|---:|---:|
| 7 | P-01 | 4 | 150.000 | 10% |
| 8 | P-02 | 2 | 250.000 | 0% |
| 9 | P-03 | 5 | 80.000 | 5% |
| 10 | P-04 | 1 | 300.000 | 0% |

**Yêu cầu A:**

1. Viết công thức tại E7, F7 và G7, kéo xuống tới hàng 10.
2. Ghi **công thức chính xác tại G10 sau sao chép**; chỉ ra thành phần nào được giữ cố định.
3. Tính gross, discount, net và phí cho bốn đơn; đối soát tổng.
4. Nếu G7 bị viết `=F7*J3` rồi kéo xuống, G10 sẽ trỏ ô nào? Vì sao có thể cho kết quả **0** mà không hiện thông báo lỗi?

### 15.2. Tình huống B — Ma trận kế hoạch 3 tháng

Cùng sheet nhưng dùng vùng khác:

- `B15` = **50**, `B16` = **75** (kế hoạch cơ sở, **triệu VND**).
- `A15` = `K1`, `A16` = `K2`.
- `C13` = **80%**, `D13` = **100%**, `E13` = **120%**; các cột C:E lần lượt đại diện cho tháng 01, 02, 03.
- Các ô cần tính là **C15:E16**.

**Yêu cầu B:**

1. Viết **một công thức ở C15** có thể sao chép ngang và xuống mà vẫn đúng.
2. Ghi công thức và giá trị ở `D15`, `C16` và `E16`.
3. Tính tổng theo K1, K2, theo ba tháng và toàn ma trận.
4. Thử sai `=$B$15*C$13` và `=$B15*$C$13`: mỗi công thức sẽ làm hỏng chiều nào?

### 15.3. Gợi ý tự đối chiếu và lời giải

**Tình huống A:**

Trong các khối công thức ở phần lời giải, nhãn như `E7:`, `F7:` hoặc `C15:` chỉ **địa chỉ ô cần nhập**; khi thực hành, chỉ nhập phần công thức bắt đầu bằng dấu `=` vào ô đó.

~~~excel
E7: =B7*C7
F7: =E7*(1-D7)
G7: =F7*$J$3
~~~

Kéo xuống đến G10 tạo `=F10*$J$3`. **Chỉ ô tham số J3 là tuyệt đối**, còn số tiền net phải đi theo dòng.

| Đơn | Gross (VND) | Discount (VND) | Net (VND) | Phí 3% (VND) |
|---|---:|---:|---:|---:|
| P-01 | 600.000 | 60.000 | 540.000 | 16.200 |
| P-02 | 500.000 | 0 | 500.000 | 15.000 |
| P-03 | 400.000 | 20.000 | 380.000 | 11.400 |
| P-04 | 300.000 | 0 | 300.000 | 9.000 |
| **Tổng** | **1.800.000** | **80.000** | **1.720.000** | **51.600** |

Nếu viết `=F7*J3`, sau khi kéo xuống G10 Excel sẽ dùng **`=F10*J6`**, không còn là J3. Nếu J6 trống, ô G10 có thể hiển thị 0; đó là lỗi logic, không phải phí được xác nhận bằng 0.

**Tình huống B:**

~~~excel
C15: =$B15*C$13
D15: =$B15*D$13
C16: =$B16*C$13
E16: =$B16*E$13
~~~

| Cửa hàng | Tháng 01 (80%) | Tháng 02 (100%) | Tháng 03 (120%) | Tổng (triệu VND) |
|---|---:|---:|---:|---:|
| K1 (50) | **40** | **50** | **60** | **150** |
| K2 (75) | **60** | **75** | **90** | **225** |
| **Tổng** | **100** | **125** | **150** | **375** |

`$B15` giữ **cột kế hoạch B** nhưng cho phép đổi hàng từ K1 sang K2. `C$13` giữ **hàng hệ số 13** nhưng cho phép đổi tháng từ C sang E. `=$B$15*C$13` dùng sai kế hoạch K1 cho cả K2; `=$B15*$C$13` dùng sai hệ số 80% cho cả ba tháng.

## 16. Checklist trước khi kéo công thức và bàn giao file BI

- [ ] Đã nêu **mỗi dòng/mỗi ô giao hàng–cột biểu diễn gì**?
- [ ] Mỗi địa chỉ trong công thức được phân loại: **theo dòng, theo cột, tham số chung hay dải nguồn**?
- [ ] Dấu `$` đã đặt **trước đúng thành phần phải cố định**, không dùng theo thói quen?
- [ ] Đã kiểm tra công thức sau khi sao chép **xuống, ngang và chéo** nếu có?
- [ ] Với ma trận, đã dùng `$B5` cho giá trị cố định cột và `C$4` cho giá trị cố định hàng?
- [ ] Các dải `SUMIFS` nguồn được cố định đúng; tiêu chí cửa hàng/tháng di chuyển đúng?
- [ ] Ngày tháng là dữ liệu ngày Excel thật; khoảng kỳ dùng **đầu kỳ bao gồm/cuối kỳ loại trừ** khi có giờ?
- [ ] Dải công thức có mở rộng khi thêm dữ liệu mới, hoặc được chuyển sang Excel Table/nguồn động?
- [ ] Tham số phần trăm được lưu như số, có validation và phiên bản được duyệt?
- [ ] Có đối soát dòng mẫu, dòng cuối, tổng theo hàng/cột và tổng toàn kỳ từ đáp án độc lập?
- [ ] Đã kiểm tra công thức bị `#REF!`, `#VALUE!`, `#DIV/0!` hoặc **sai nhưng không báo lỗi**?
- [ ] Đã phân biệt **cố định tham chiếu** với bảo vệ ô, dán giá trị, version/snapshot?
- [ ] Các sheet/đường liên kết ngoài, quyền chia sẻ và phạm vi dữ liệu xuất đã được kiểm soát?
- [ ] KPI dùng trong Excel có cùng **grain, kỳ, nguồn và định nghĩa** với Power BI/Tableau/Looker khi đối soát?
- [ ] Có thể tái lập kết quả từ file, snapshot, tham số, công thức và bằng chứng nghiệm thu?

**Nguyên tắc quan trọng nhất:** **tham chiếu tương đối đi theo vị trí, tuyệt đối giữ nguyên địa chỉ, còn hỗn hợp chỉ khóa đúng một chiều**. Hãy chọn kiểu tham chiếu theo **vai trò của dữ liệu và hướng sao chép**, không phải theo việc công thức ở ô đầu tiên có cho ra con số hợp lý hay không. Khi kiểm thử cả công thức lẫn kết quả, bảng tính mới đủ tin cậy để trở thành đầu vào hoặc công cụ đối soát của hệ thống Business Intelligence.
