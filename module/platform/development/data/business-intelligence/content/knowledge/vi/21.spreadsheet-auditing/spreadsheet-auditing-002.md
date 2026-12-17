# Lần theo ô tham chiếu và ô phụ thuộc bằng công cụ Formula Auditing

## 1. Vì sao cần lần theo công thức trong bảng tính BI?

Một dashboard Excel báo cáo doanh thu thuần **3.090.000 VND**, đạt **103% kế hoạch**. Người quản lý hỏi: “Con số này lấy từ ô nào? Có trừ khoản hoàn tiền chưa? Nếu thay mục tiêu kinh doanh, những chỉ số nào sẽ đổi?” Đọc mỗi kết quả ở ô dashboard không đủ để trả lời. Ta cần lần theo **chuỗi tham chiếu công thức** từ đầu vào tới chỉ số cuối cùng.

Excel có nhóm công cụ **Formula Auditing** trên tab **Formulas**, giúp người kiểm tra trực quan hóa quan hệ giữa ô đang chọn và các ô liên quan. Trong hệ thống **BUSINESS_INTELLIGENCE**, thao tác này hỗ trợ chuẩn hóa, đối soát KPI, tìm nguyên nhân lệch giữa báo cáo, kiểm tra bảng tính trước khi chuyển kết quả sang Power BI, Tableau hoặc Looker. Nó đặc biệt hữu ích khi workbook có nhiều sheet, công thức lồng nhau, người dùng sao chép công thức hoặc bảng nguồn thay đổi định kỳ.

**Mục tiêu học tập:**

1. Phân biệt **ô tham chiếu đầu vào (*precedent*)** với **ô phụ thuộc đầu ra (*dependent*)** của một công thức.
2. Dùng **Trace Precedents**, **Trace Dependents** và **Remove Arrows** đúng hướng.
3. Kết hợp **Show Formulas**, **Evaluate Formula**, **Error Checking**, **Watch Window** với việc đối soát số liệu.
4. Xác định lỗi chọn nhầm ô mục tiêu, bỏ sót thành phần doanh thu, phạm vi công thức không đủ dòng và sai tham chiếu tương đối/tuyệt đối.
5. Giải thích giới hạn của mũi tên Formula Auditing: nó thể hiện **quan hệ tham chiếu** chứ không bảo đảm logic nghiệp vụ hoặc nguồn dữ liệu là đúng.
6. Tạo hồ sơ kiểm tra có thể lặp lại: đầu vào, kỳ, công thức, tác động, bằng chứng, cách sửa, phép kiểm thử và người phê duyệt.

## 2. Hai hướng truy vết: ngược về đầu vào và xuôi tới kết quả

Giả sử ô `Report!B2` có công thức:

```excel
=SUM(Sales!G2:G7)
```

Hàm đọc các giá trị doanh thu trong `Sales!G2:G7`. Vì vậy:

- **Precedents của `Report!B2`:** vùng `Sales!G2:G7` mà công thức **đọc vào**. Đây là hướng hỏi **“KPI này được tính từ đâu?”**.
- **Dependents của `Sales!G3`:** các ô có công thức **dùng kết quả ở `G3`**, trực tiếp hoặc gián tiếp. Đây là hướng hỏi **“Nếu sửa dòng bán này, chỉ số/báo cáo nào có thể bị ảnh hưởng?”**.

| Công cụ | Bắt đầu từ | Hướng tìm | Câu hỏi được trả lời |
| --- | --- | --- | --- |
| **Trace Precedents** | Ô đang chứa công thức | Từ ô kết quả về ô/vùng được đọc | “Kết quả này phụ thuộc vào đâu?” |
| **Trace Dependents** | Ô đầu vào hoặc ô trung gian | Từ ô đang chọn tới ô công thức sử dụng nó | “Sửa ô này có thể ảnh hưởng công thức nào?” |
| **Remove Arrows** | Worksheet đang hiển thị dấu truy vết | Xóa mũi tên hiển thị | “Dọn sơ đồ sau khi đã quan sát/chụp bằng chứng” |
| **Show Formulas** | Worksheet | Hiện công thức thay vì kết quả | “Có dòng nào bị hard-code, khác vùng hoặc khác cấu trúc?” |
| **Evaluate Formula** | Một ô công thức | Xem từng bước đánh giá biểu thức theo hỗ trợ của Excel | “Bước tính nào tạo ra giá trị/lỗi này?” |
| **Error Checking** | Workbook hoặc ô có công thức | Phát hiện các dạng lỗi/cảnh báo được Excel hỗ trợ | “Có tham chiếu lỗi, công thức bất thường hoặc vòng lặp?” |
| **Watch Window** | Những ô được người kiểm tra chọn | Quan sát giá trị/công thức ở nơi khác khi thao tác | “Khi thử một thay đổi, các KPI theo dõi đổi thế nào?” |

**Không nhầm chiều mũi tên:** ở trường hợp cùng sheet, mũi tên của **Trace Precedents** thường trỏ **từ nguồn tới ô kết quả**; **Trace Dependents** trỏ **từ ô đang chọn tới những công thức phụ thuộc**. Số bậc truy vết có thể mở rộng khi gọi lệnh nhiều lần.

### 2.1. Tham chiếu trực tiếp và phụ thuộc gián tiếp

Ví dụ:

```text
Inputs!B2  →  Report!B3  →  Report!B4
    Mục tiêu      Chỉ số mục tiêu    Tỷ lệ hoàn thành

Sales!F3   →  Sales!G3   →  Report!B2  →  Report!B4
   Hoàn tiền    Thuần theo đơn   Tổng thực tế   Tỷ lệ hoàn thành
```

Ở đây `Sales!F3` không được ghi trực tiếp trong công thức ở `Report!B4`, nhưng vẫn ảnh hưởng **gián tiếp** thông qua `Sales!G3` và `Report!B2`. Khi truy vết một cấp không đủ, người kiểm tra phải mở rộng cấp hoặc chuyển sang ô trung gian để tiếp tục.

### 2.2. Mũi tên không phải sơ đồ dòng dữ liệu toàn hệ thống

Formula Auditing giỏi chỉ ra **tham chiếu trong công thức Excel**. Nó không tự biết file CSV được xuất từ hệ thống nào, chính sách hoàn tiền nào đã được phê duyệt, hay một Power Query đã nhân bản ghi ở bước Merge nào. Nếu dữ liệu nhập đã sai, các mũi tên vẫn có thể “đúng” về mặt công thức. Vì vậy truy vết là **một lớp kiểm tra** trong công tác kiểm toán bảng tính, không thay thế **data lineage nguồn–đích** và đối soát độc lập.

## 3. Tạo workbook thực hành gồm Sales, Inputs và Report

**Tình huống hoàn toàn giả định**, không phải số liệu doanh nghiệp thật. Một đơn vị bán lẻ xem doanh thu thuần **tháng 11/2026**, đơn vị **VND**, chưa VAT; mỗi dòng là **một đơn hoàn tất duy nhất**, không có khóa trùng. Để đơn giản, doanh thu thuần của mỗi đơn bằng **doanh thu trước giảm trừ − chiết khấu − hoàn tiền**; không có thuế, phí hoặc bút toán điều chỉnh khác. Kỳ đã đối soát đủ theo giả định bài học.

### 3.1. Sheet Sales: giá trị đầu vào và cột công thức

Tạo worksheet tên **`Sales`**, đặt tiêu đề ở hàng 1 và dữ liệu ở hàng **2–7**:

| Hàng | A – OrderID | B – Region | C – Channel | D – GrossVND | E – DiscountVND | F – ReturnVND | G – NetVND |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: |
| 2 | L01 | Bắc | WEB | 500.000 | 50.000 | 0 | **450.000** |
| 3 | L02 | Bắc | STORE | 800.000 | 0 | 100.000 | **700.000** |
| 4 | L03 | Nam | WEB | 600.000 | 60.000 | 0 | **540.000** |
| 5 | L04 | Nam | STORE | 700.000 | 0 | 0 | **700.000** |
| 6 | L05 | Bắc | WEB | 400.000 | 0 | 0 | **400.000** |
| 7 | L06 | Nam | STORE | 300.000 | 0 | 0 | **300.000** |

Nhập số thật ở cột D, E, F, không nhập dấu phân cách hàng nghìn thành text nếu Excel chưa nhận đúng kiểu. Ở **`Sales!G2`**, nhập:

```excel
=D2-E2-F2
```

Sao chép xuống **G7**; tại mỗi dòng, công thức phải tham chiếu đúng **D, E, F của chính dòng đó**. Ví dụ ở `G3` phải là `=D3-E3-F3`, nghĩa là `800.000−0−100.000=700.000` VND.

**Số kiểm soát Sales độc lập với sheet Report:**

| Khoản mục | Công thức kiểm soát | Kết quả |
| --- | --- | ---: |
| Tổng trước giảm trừ | `=SUM(D2:D7)` | **3.300.000** |
| Tổng chiết khấu | `=SUM(E2:E7)` | **110.000** |
| Tổng hoàn tiền | `=SUM(F2:F7)` | **100.000** |
| Tổng doanh thu thuần | `=SUM(G2:G7)` | **3.090.000** |
| Đối chiếu từ cột gốc | `=SUM(D2:D7)-SUM(E2:E7)-SUM(F2:F7)` | **3.090.000** |

Vì `3.300.000−110.000−100.000=3.090.000`, ta có một **phép tái tính từ các cột gốc** để so với tổng của G. Đây là kiểm tra độc lập theo **đường công thức**, nhưng vẫn dùng cùng bảng nguồn Sales; nếu bản thân Sales đã thiếu đơn hoặc có đơn bị nạp hai lần, cần đối soát thêm với nguồn nghiệp vụ.

### 3.2. Sheet Inputs: các mục tiêu khác kỳ, không được nhầm

Tạo worksheet **`Inputs`**:

| Ô | Nhãn/giá trị | Mục đích |
| --- | --- | --- |
| `A2` | Mục tiêu doanh thu **11/2026** | Tên chỉ số mục tiêu của kỳ đang báo cáo |
| `B2` | **3.000.000** | Mục tiêu đúng, dùng cho báo cáo tháng 11 |
| `A3` | Mục tiêu doanh thu **10/2026** | Mục tiêu của kỳ khác |
| `B3` | **3.300.000** | Chỉ dùng cho tháng 10, **không dùng trong kết quả tháng 11** |

Hai mục tiêu có giá trị khá gần nhau nhưng tạo kết luận khác. **Tự chọn ô gần nhất** hoặc sao chép tham chiếu sai dòng là lỗi nghiệp vụ nghiêm trọng. Khi dùng file thật, mục tiêu cần có thêm năm/tháng, phiên bản được duyệt, đơn vị tiền và người phê duyệt.

### 3.3. Sheet Report: các ô KPI, công thức và kết quả đúng

Tạo worksheet **`Report`**. Đặt nhãn chỉ số ở cột A, công thức ở cột B:

| Ô | Tên KPI/kiểm soát | Công thức tại cột B | Kết quả đúng |
| --- | --- | --- | ---: |
| `B2` | Doanh thu thuần thực tế | `=SUM(Sales!$G$2:$G$7)` | **3.090.000** |
| `B3` | Mục tiêu tháng 11 | `=Inputs!$B$2` | **3.000.000** |
| `B4` | Hoàn thành mục tiêu | `=IF(B3>0,B2/B3,NA())` | **103%** |
| `B5` | Chênh mục tiêu | `=B2-B3` | **+90.000** |
| `B6` | Doanh thu WEB | `=SUMIFS(Sales!$G$2:$G$7,Sales!$C$2:$C$7,"WEB")` | **1.390.000** |
| `B7` | Doanh thu STORE | `=SUMIFS(Sales!$G$2:$G$7,Sales!$C$2:$C$7,"STORE")` | **1.700.000** |
| `B8` | Lệch tổng và phân kênh | `=B2-SUM(B6:B7)` | **0** |
| `B9` | Tổng tái tính từ cột gốc | `=SUM(Sales!$D$2:$D$7)-SUM(Sales!$E$2:$E$7)-SUM(Sales!$F$2:$F$7)` | **3.090.000** |
| `B10` | Lệch tổng và nguồn thành phần | `=B2-B9` | **0** |
| `B11` | Cờ kiểm tra/kế hoạch | `=IF(OR(B8<>0,B10<>0),"CẦN ĐỐI SOÁT",IF(B4>=1,"ĐẠT MỤC TIÊU","CHƯA ĐẠT"))` | **ĐẠT MỤC TIÊU** |

Làm rõ định nghĩa:

- `B4` hiển thị **103%**, không phải “tăng trưởng 103%”. Nó là **tỷ lệ hoàn thành so với mục tiêu tháng 11**.
- `B8` và `B10` là **hai phép đối soát khác mục đích**. `B8` kiểm tra phân kênh có cộng đủ tổng hay không; `B10` kiểm tra các công thức thuần theo đơn có trừ đúng chiết khấu/hoàn tiền hay không.
- `B11` chỉ biểu diễn logic kiểm tra minh họa. Nếu thiếu nguồn, mục tiêu không được duyệt hoặc có dòng lỗi chưa chốt, cần **cờ chất lượng nguồn riêng** chứ không dựa vào hai phép cộng để phát hành.
- Khi mục tiêu `B3` bằng 0 hoặc không hợp lệ, `NA()` làm tỷ lệ không thể diễn giải; **không chuyển về 0% đạt kế hoạch**.

Trong Excel dùng ký hiệu phân cách đối số `;` tùy thiết lập vùng, có thể phải đổi dấu phẩy `,` trong công thức sang dấu chấm phẩy `;`. Phép tính và vị trí ô không đổi.

## 4. Thực hành Trace Precedents: từ KPI ngược về nguồn

### 4.1. Đi từ Report!B4 về B2 và B3

1. Mở sheet `Report`, chọn **B4** (tỷ lệ hoàn thành).
2. Trên ribbon, chọn **Formulas → Formula Auditing → Trace Precedents**.
3. Quan sát các mũi tên dẫn từ **B2** (doanh thu thực tế) và **B3** (mục tiêu) tới B4. Mô hình phép chia được hiển thị trực quan.
4. Bấm **Trace Precedents lần nữa** hoặc chuyển sang B2/B3 để xem thêm một cấp. Các tham chiếu nằm ở sheet khác có thể hiện bằng **mũi tên nét đứt kèm biểu tượng worksheet** tùy phiên bản Excel.
5. Khi cần đi qua sheet khác, có thể **nhấp đúp mũi tên nét đứt** để mở hộp thoại **Go To** liệt kê tham chiếu liên quan; chọn tham chiếu để tới ô nguồn. Nếu giao diện/version không hỗ trợ thao tác mong muốn, đọc thanh công thức và điều hướng tới sheet/cell được ghi trong tham chiếu.

Điều phải chứng minh:

- B2 đọc đúng `Sales!G2:G7`, không thiếu hàng 7 và không dùng doanh thu gộp ở cột D.
- B3 đọc **`Inputs!B2` – mục tiêu tháng 11**, không lấy B3 của tháng 10.
- B4 là `B2/B3`, không đảo phép chia và không lấy mẫu số từ một trường KPI khác.

**Mẹo:** hãy ghi lại **địa chỉ nguồn thật** tìm được, không chỉ chụp các mũi tên. Đường vẽ có thể khó đọc khi nhiều ô hoặc sheet được tham chiếu.

### 4.2. Đi sâu từ doanh thu tổng đến từng dòng bán

Chọn **`Report!B2`**, chạy **Trace Precedents**. Nguồn trực tiếp là **`Sales!G2:G7`**. Tiếp tục trên sheet Sales bằng cách chọn **`G3`** và chạy Trace Precedents. Với công thức đúng `=D3-E3-F3`, ba ô **D3, E3, F3** đều là đầu vào trực tiếp.

Điểm kiểm toán quan trọng là **không chỉ xác nhận công thức có số**, mà phải xác nhận nó chứa **đủ thành phần nghiệp vụ**: khoản hoàn tiền ở F3 phải được trừ khỏi doanh thu của đơn L02.

### 4.3. Các cấp độ truy vết

| Mức | Ô đang xem | Có thể phát hiện |
| --- | --- | --- |
| **KPI cuối** | `Report!B4` | Công thức tỷ lệ có lấy đúng thực tế và mục tiêu không |
| **Tổng trung gian** | `Report!B2` | Có tổng đúng vùng NetVND, đủ dòng và đơn vị không |
| **Công thức dòng** | `Sales!G3` | Có trừ đủ Gross, Discount, Return đúng dòng không |
| **Giá trị gốc** | `Sales!F3` | Khoản hoàn 100.000 có thực, hợp lệ và khớp nguồn không |

Mũi tên dừng ở ô nhập tay **không có nghĩa là giá trị nhập tay đã được xác minh**. Nếu F3 chứa 100.000 nhưng hóa đơn hoàn là 150.000, Formula Auditing không tự phát hiện được. Cần truy vết hóa đơn hoặc chứng từ ở ngoài workbook.

## 5. Thực hành Trace Dependents: từ một ô xem tác động đi đâu

### 5.1. Từ Inputs!B2 tới chỉ số hoàn thành

Giả sử bộ phận kế hoạch điều chỉnh mục tiêu tháng 11; trước khi sửa **`Inputs!B2`**, người kiểm toán phải biết những chỉ số nào có thể đổi.

1. Chọn **`Inputs!B2`**.
2. Vào **Formulas → Formula Auditing → Trace Dependents**.
3. Excel cho biết ô `Report!B3` đang tham chiếu mục tiêu này (có thể dùng mũi tên nét đứt khi khác sheet).
4. Đi tiếp từ **`Report!B3`**: các ô **B4** (tỷ lệ hoàn thành) và **B5** (chênh kế hoạch) phụ thuộc vào B3; B11 phụ thuộc gián tiếp qua B4.
5. Ghi lại các ô đầu ra cần thử sau khi điều chỉnh mục tiêu và các tác động dự kiến.

Nếu mục tiêu thay đổi, **doanh thu thực tế B2 và các tổng phân kênh B6/B7 không được đổi**, vì chúng không đọc mục tiêu. Một thay đổi sai những ô đó cho thấy có công thức liên kết kỳ lạ hoặc thao tác sửa ngoài phạm vi.

### 5.2. Từ Sales!F3 tới doanh thu và cảnh báo

Nếu khoản hoàn tiền đơn L02 thay đổi, đường tác động đúng là:

```text
Sales!F3 (ReturnVND)
   → Sales!G3 (NetVND của L02)
       → Report!B2 (doanh thu thuần tổng)
           → Report!B4 (tỷ lệ đạt)
           → Report!B5 (chênh mục tiêu)
           → Report!B8 (đối soát phân kênh)
           → Report!B10 (đối soát các cột gốc)
           → Report!B11 (cảnh báo / trạng thái)
       → Report!B7 (doanh thu STORE)
           → Report!B8 (đối soát phân kênh)
Sales!F3 → Report!B9 (tính lại trực tiếp từ cột gốc)
             → Report!B10
```

Một ô có thể có **nhiều đường dẫn phụ thuộc**; danh sách trên thể hiện quan hệ khả dĩ theo công thức mẫu, không phải trật tự tính toán duy nhất của Excel.

**Lưu ý về đối soát:** khi chỉ thay giá trị hoàn tiền đúng cách, cả G3 và phép tái tính B9 đều đổi tương ứng, nên **B10 tiếp tục bằng 0**. Điều đó là đúng: đối soát kiểm tra **tính nhất quán công thức**, không tự đánh giá thay đổi nghiệp vụ có hợp lý hay không.

### 5.3. Khi nào Trace Dependents có ích nhất?

- Trước khi **xóa một cột hoặc đổi tên sheet** để tránh làm hỏng báo cáo.
- Khi sửa **giả định đầu vào hoặc mục tiêu**, để xác định KPI cần kiểm thử lại.
- Khi thay công thức trong một sheet trung gian, để biết vùng báo cáo nào **bị ảnh hưởng theo công thức**.
- Khi bàn giao workbook, để viết tài liệu về nơi sử dụng các đầu vào quan trọng.

Nếu không thấy dependents, **đừng vội kết luận ô không được sử dụng**: có thể có tham chiếu động qua `INDIRECT`, công thức tên được định nghĩa, VBA, Power Query, chart, nguồn ngoài workbook hoặc một công cụ BI khác. Formula Auditing không bảo đảm bao phủ mọi cơ chế phụ thuộc trong một hệ thống rộng hơn.

## 6. Ba lỗi thực hành: sai tham chiếu, bỏ sót thành phần, thiếu dòng

Hãy lưu một **bản sao thực hành** trước khi cố ý thay công thức; không sửa dữ liệu đã chốt trong file làm việc thật. Mỗi lỗi dưới đây là **một kịch bản độc lập**, bắt đầu từ dữ liệu và công thức đúng của phần 3. Không cộng gộp hậu quả của các lỗi vào một số duy nhất.

### 6.1. Lỗi A — chọn mục tiêu tháng khác

**Giả lập:** đổi `Report!B3` từ:

```excel
=Inputs!$B$2
```

thành:

```excel
=Inputs!$B$3
```

Khi đó `B3=3.300.000` (mục tiêu tháng 10), trong khi doanh thu thực tế tháng 11 vẫn `B2=3.090.000`.

| Chỉ tiêu | Trước lỗi | Sau lỗi A |
| --- | ---: | ---: |
| Mục tiêu đang dùng | **3.000.000** | **3.300.000** (sai kỳ) |
| Doanh thu thực tế | 3.090.000 | 3.090.000 |
| Hoàn thành mục tiêu `B4` | **103%** | **≈93,64%** |
| Chênh mục tiêu `B5` | **+90.000** | **−210.000** |
| Trạng thái `B11` | **ĐẠT MỤC TIÊU** | **CHƯA ĐẠT** |

**Cách phát hiện:** chọn `Report!B3` → **Trace Precedents**. Mũi tên chỉ về `Inputs!B3` thay vì **`Inputs!B2`**. Xác minh **nhãn kỳ của ô nguồn**, sửa về B2 rồi kiểm tra B4, B5 và B11. Cả hai mục tiêu đều là số hợp lệ nên Excel **không nhất thiết báo lỗi công thức**.

### 6.2. Lỗi B — công thức doanh thu của một đơn bỏ qua hoàn tiền

**Giả lập:** tại `Sales!G3`, sửa công thức từ `=D3-E3-F3` thành:

```excel
=D3-E3
```

Khi đó dòng L02 là **800.000** thay vì **700.000**; doanh thu tổng bị ghi cao thêm **100.000 VND**.

| Chỉ tiêu | Đúng | Sai sau lỗi B |
| --- | ---: | ---: |
| `Sales!G3` | 700.000 | **800.000** |
| `Report!B2` | 3.090.000 | **3.190.000** |
| `Report!B7`, STORE | 1.700.000 | **1.800.000** |
| `Report!B8`, tổng so với kênh | **0** | **0** |
| `Report!B9`, tái tính các cột gốc | **3.090.000** | **3.090.000** |
| `Report!B10`, lệch cột gốc | **0** | **+100.000** |
| `Report!B11` | ĐẠT MỤC TIÊU | **CẦN ĐỐI SOÁT** |

**Vì sao B8 không bắt lỗi?** B2 và B7 đều đọc cùng cột G đã sai, nên tổng các kênh vẫn khớp tổng doanh thu. Kiểm tra **cùng đường tính** không bảo đảm logic của từng dòng.

**Cách tìm lỗi:** từ `Report!B10` dùng **Trace Precedents** để thấy B2 và B9; từ B2 tới vùng `Sales!G2:G7`. So công thức G3 với các dòng còn lại bằng **Show Formulas** hoặc chọn G3 → **Trace Precedents**: công thức sai **không có đường tham chiếu từ F3 tới G3**. Sửa lại `=D3-E3-F3` và kiểm tra B10 về 0.

**Vì sao B9 có ích?** B9 tái tính từ các cột Gross/Discount/Return thay vì chỉ tổng cột Net. Tuy nhiên nếu chính cột F nguồn thiếu giao dịch hoàn tiền, cả B2 và B9 vẫn có thể khớp; phải đối soát thêm với nguồn tài chính/ERP.

### 6.3. Lỗi C — phạm vi SUMIFS thiếu một dòng WEB

**Giả lập:** tại `Report!B6`, nhập công thức chỉ bao gồm hàng 2–5:

```excel
=SUMIFS(Sales!$G$2:$G$5,Sales!$C$2:$C$5,"WEB")
```

Hàng **6** chứa đơn **L05, WEB, 400.000 VND**, bị bỏ khỏi phạm vi B6; đây là lỗi do sử dụng dải cố định quá ngắn.

| Chỉ tiêu | Đúng | Sai sau lỗi C |
| --- | ---: | ---: |
| Doanh thu WEB `B6` | **1.390.000** | **990.000** |
| Doanh thu STORE `B7` | **1.700.000** | **1.700.000** |
| Doanh thu tổng `B2` | **3.090.000** | **3.090.000** |
| Đối soát phân kênh `B8` | **0** | **+400.000** |
| Đối soát từ cột gốc `B10` | **0** | **0** |
| Trạng thái `B11` | ĐẠT MỤC TIÊU | **CẦN ĐỐI SOÁT** |

**Cách tìm lỗi:** từ B8 lần ngược về B2, B6 và B7. Chọn B6 → **Trace Precedents**, đọc **chính xác phạm vi `G2:G5` và `C2:C5`** trong thanh công thức, so với B7 và số dòng nguồn. Sửa về `G2:G7` và `C2:C7`; B8 trở lại 0.

**Lưu ý:** nếu một dải `SUMIFS` có kích thước không tương thích với dải tiêu chí, Excel có thể báo lỗi hoặc tính không như dự kiến. Trong lỗi C, **hai dải cùng ngắn nên công thức chạy bình thường** — đây chính là nguyên nhân dễ bỏ sót. Với dữ liệu nạp thêm định kỳ, **Excel Table và structured references** giúp vùng tự mở rộng hơn so với địa chỉ cố định, nhưng vẫn phải kiểm tra filter, kiểu dữ liệu và grain.

## 7. Các công cụ Formula Auditing nên dùng phối hợp

### 7.1. Show Formulas: đối chiếu cả dải công thức

Vào **Formulas → Show Formulas**, hoặc dùng phím tắt **Ctrl + `** trên bố cục bàn phím hỗ trợ. Excel chuyển hiển thị từ kết quả sang công thức trên worksheet; chạy lại lệnh để về chế độ hiển thị kết quả.

**Tình huống phù hợp:**

- So sánh `Sales!G2:G7` để phát hiện G3 là `=D3-E3` thay vì công thức `=D3-E3-F3`.
- Phát hiện một ô lẽ ra có công thức nhưng lại được **gõ số cứng** (hard-code).
- Nhìn thấy dải `SUMIFS` của một vùng báo cáo khác biệt với các dòng/kênh tương đương.

Khi công thức quá dài, đọc ô trong **Formula Bar** hoặc dùng bản sao workbook để ghi chú; không chỉ dựa vào chiều rộng cột đang hiển thị.

### 7.2. Evaluate Formula: tìm bước tính gây ra kết quả

Chọn `Report!B4` rồi vào **Formulas → Evaluate Formula**. Công cụ cho phép quan sát cách Excel đánh giá các phần của công thức **`=IF(B3>0,B2/B3,NA())`** theo từng bước trong khả năng hỗ trợ của phiên bản Excel.

Người kiểm tra cần xác nhận:

- B3 đang đọc mục tiêu hợp lệ và **lớn hơn 0**.
- B2 và B3 có cùng **đơn vị VND**, cùng **kỳ/phạm vi**.
- Phép chia `3.090.000/3.000.000` tạo giá trị **1,03**, định dạng **103%**.

**Evaluate Formula** có thể hỗ trợ xác định các bước trung gian của công thức lồng nhau, nhưng **không thay thế kiểm tra kết quả nghiệp vụ**. Một tham chiếu sai `Inputs!B3` vẫn trả số hợp lệ và vẫn có thể được đánh giá “thành công” về mặt cú pháp.

### 7.3. Error Checking: tìm lỗi rõ ràng và tham chiếu hỏng

Trên tab **Formulas → Error Checking**, Excel có thể hỗ trợ tìm công thức chứa `#REF!`, `#DIV/0!`, các lỗi tính khác, hoặc một số cấu trúc công thức không nhất quán tùy thiết lập.

Nếu xóa một cột được tham chiếu, `#REF!` có thể xuất hiện. Nếu công thức chia cho mục tiêu bằng 0 mà không kiểm tra, có thể xuất hiện `#DIV/0!`. Tuy nhiên **lỗi A, B, C ở phần 6 đều có thể trả giá trị số bình thường**: không được coi “Error Checking không báo gì” là bằng chứng đạt yêu cầu BI.

### 7.4. Watch Window: theo dõi nhiều KPI ở các sheet khác nhau

Chọn các ô muốn giám sát, dùng **Formulas → Watch Window → Add Watch**, ví dụ:

- `Sales!G3` – doanh thu thuần đơn L02;
- `Report!B2` – doanh thu thuần tổng;
- `Report!B4` – tỷ lệ hoàn thành mục tiêu;
- `Report!B8` – lệch phân kênh;
- `Report!B10` – lệch với thành phần nguồn;
- `Report!B11` – trạng thái kiểm tra.

Khi làm việc trên **bản sao thực hành**, nếu giả lập lỗi ở G3 hoặc mục tiêu, Watch Window giúp thấy những giá trị thay đổi mà không phải chuyển qua lại quá nhiều sheet. Nó vẫn dựa trên **kết quả tính hiện hành**: nếu workbook đặt **Manual Calculation**, cần tính lại hoặc kiểm tra chế độ tính để tránh xem số cũ rồi hiểu nhầm thay đổi không ảnh hưởng.

### 7.5. Remove Arrows: dọn sơ đồ nhưng giữ bằng chứng kiểm toán

Sau khi đã ghi địa chỉ ô, công thức gốc và ảnh chụp cần thiết, dùng **Formulas → Remove Arrows** để xóa các mũi tên truy vết hiển thị. Các tùy chọn có thể hỗ trợ xóa riêng precedents/dependents trong một số bản Excel.

**Remove Arrows không xóa công thức, không sửa dữ liệu và không giải quyết lỗi.** Đây chỉ là thao tác dọn các dấu vẽ trên worksheet. Muốn kiểm tra lại, chọn ô và chạy Trace Precedents/Dependents từ đầu.

## 8. Lưu ý về tham chiếu tương đối, tuyệt đối và cấu trúc workbook

### 8.1. Dấu $ không xác nhận giá trị đúng kỳ

Ví dụ:

| Công thức | Ý nghĩa khi sao chép | Rủi ro |
| --- | --- | --- |
| `=D2-E2-F2` | Tương đối: xuống dòng thành `=D3-E3-F3` | Nếu một dòng bị sửa riêng, dễ thiếu thành phần |
| `=Inputs!$B$2` | Tuyệt đối cột B/dòng 2 | Vẫn có thể **sai nghiệp vụ** nếu B2 không phải mục tiêu cần dùng |
| `=SUM(Sales!$G$2:$G$7)` | Dải cố định khi sao chép công thức | Khi thêm dòng mới ngoài dải, có thể bỏ sót |
| `=SUMIFS(Sales!$G$2:$G$7,Sales!$C$2:$C$7,"WEB")` | Hai dải cùng chiều dài được cố định | Phải kiểm tra cả điều kiện và phạm vi |

Nếu workbook có nhiều kỳ, việc cố định mục tiêu bằng `$B$2` là phù hợp khi **mọi báo cáo đang xét cùng kỳ 11/2026**. Khi chạy báo cáo nhiều kỳ tự động, nên có bảng mục tiêu với khóa **tháng–đơn vị–phiên bản**, chứ không phụ thuộc vào việc ai đó đổi ô B2 bằng tay.

### 8.2. Liên kết giữa sheet và workbook khác

Khi công thức tham chiếu sheet khác, Formula Auditing có thể dùng **mũi tên nét đứt/biểu tượng worksheet**. Khi tham chiếu tới **workbook ngoài**, việc theo dõi có thể phụ thuộc đường dẫn, trạng thái mở/đóng của file, quyền truy cập và tính năng Excel đang dùng.

Không nên coi một đường link tới `[Budget.xlsx]Plan!B2` là một nguồn đã được chứng nhận chỉ vì Excel đọc được số. Cần kiểm tra:

- Tên file, đường dẫn và **phiên bản** có thuộc nguồn được duyệt không.
- File ngoài có đổi nội dung, thay sheet hoặc di chuyển khiến link cũ trỏ sai không.
- Workbook hiện tại đã cập nhật các **external links** theo chính sách bảo mật và refresh chưa.
- Khi chia sẻ file, người nhận có quyền truy cập đúng nguồn hay chỉ nhìn thấy **giá trị cache cũ**.

Đôi khi phải dùng chức năng **Workbook Links/Edit Links** tùy phiên bản Excel để quản lý nguồn ngoài. Những công cụ này bổ sung cho Formula Auditing chứ không thay thế phép kiểm tra KPI.

### 8.3. Excel Table, structured references và named ranges

Thay vì dải cố định, một Excel Table tên `tblSales` có thể dùng công thức như:

```excel
=SUM(tblSales[NetVND])
```

hoặc:

```excel
=SUMIFS(tblSales[NetVND],tblSales[Channel],"WEB")
```

Excel Table giúp công thức tham chiếu theo **tên trường** và thường mở rộng khi thêm dòng đúng vào Table. Nhưng bản thân Table không phát hiện **dòng trùng, thiếu nguồn, sai phân loại hay trường đổi ý nghĩa**. Nếu chuyển dữ liệu mẫu thành Table, phải cập nhật toàn bộ công thức và **đối chiếu cùng kết quả 3.090.000 VND** trước khi coi là tương đương.

Với **named ranges** và công thức **LET**, sơ đồ mũi tên có thể khó đọc hơn địa chỉ trực tiếp. Hãy phối hợp **Name Manager**, Formula Bar và hồ sơ định nghĩa để xác định tên đang trỏ tới vùng nào. Công thức động như `INDIRECT` có thể làm các công cụ truy vết không cho thấy đầy đủ đường phụ thuộc; trường hợp này cần kiểm tra biểu thức và thực tế giá trị tham chiếu.

### 8.4. Mảng động, công thức trong Power Query và giới hạn đường mũi tên

Trong Excel có `FILTER`, `VSTACK` hoặc công thức spill (`A1#`), một công thức có thể sinh nhiều kết quả ở các ô kế cận. Cần kiểm tra **ô neo chứa công thức gốc**, kích thước vùng tràn và các tham chiếu tới vùng spill. Không coi một ô hiển thị kết quả trong vùng tràn là một công thức độc lập nếu nó chỉ nhận kết quả từ ô neo.

Nếu dữ liệu đã được biến đổi trong **Power Query** trước khi tải vào worksheet, Trace Precedents từ một công thức worksheet **không tự diễn giải từng bước M code**. Hãy kiểm tra riêng **Applied Steps**, nguồn, Merge, Append, quy tắc kiểu dữ liệu và số dòng; sau đó kiểm tra các công thức Excel trên kết quả đã tải.

### 8.5. Vòng tham chiếu và tính toán lặp

Một **circular reference** xảy ra khi một ô phụ thuộc lại trực tiếp hoặc gián tiếp vào chính nó, chẳng hạn `B2=B3+1` trong khi `B3=B2+1`. Excel có thể cảnh báo hoặc cho thấy vị trí dưới **Formulas → Error Checking → Circular References**.

Không bật **Iterative Calculation** chỉ để làm mất cảnh báo nếu quy trình nghiệp vụ không được thiết kế tính lặp. Cần xác định vòng lặp là lỗi cấu trúc hay thuật toán tính lặp **được chủ mô hình phê duyệt**, kèm điều kiện dừng, độ chính xác và kiểm thử.

## 9. Sơ đồ phụ thuộc và quy trình kiểm toán theo nguyên nhân

Sơ đồ sau diễn giải **đường tính chính** của workbook mẫu:

```mermaid
flowchart TD
    A["Sales!D2:F7: Gross, Discount, Return"] --> B["Sales!G2:G7: Net per order"]
    B --> C["Report!B2: Total net revenue"]
    B --> D["Report!B6/B7: Revenue by channel"]
    D --> E["Report!B8: Channel reconciliation"]
    C --> E
    A --> F["Report!B9: Independent formula path"]
    C --> G["Report!B10: Gross/discount/return reconciliation"]
    F --> G
    H["Inputs!B2: Approved monthly target"] --> I["Report!B3: Target"]
    C --> J["Report!B4/B5: Attainment and gap"]
    I --> J
    E --> K["Report!B11: Review status"]
    G --> K
    J --> K
```

Đọc sơ đồ theo hai chiều:

- **Cần hiểu KPI hoàn thành:** đi ngược từ B4 qua B2/B3, rồi tới Sales/Inputs.
- **Sắp sửa một ô hoàn tiền:** đi xuôi từ F3 qua G3 tới các ô tổng, kiểm soát và báo cáo.

**Lưu ý:** biểu đồ trên là mô hình khái niệm để học. Mũi tên của Excel thường thể hiện quan hệ **giữa ô/vùng tham chiếu**, không được kỳ vọng dựng ra sơ đồ Mermaid này tự động hoặc hiển thị đầy đủ toàn workbook trong một lần bấm.

### 9.1. Quy trình sáu bước từ nghi vấn tới kết luận

1. **Chốt vấn đề:** KPI nào sai hoặc đổi bất thường? Ghi ô, sheet, kỳ, bộ lọc, đơn vị và kết quả đúng kỳ vọng.
2. **Tái hiện:** mở đúng phiên bản workbook, ghi chế độ Calculation, thời điểm refresh, nguồn ngoài và quyền truy cập. Nếu cần, làm trên bản sao để bảo toàn chứng cứ.
3. **Truy ngược bằng Trace Precedents:** từ KPI tới phép tính trung gian và nguồn; đọc chính xác địa chỉ, điều kiện và mẫu số.
4. **Truy xuôi bằng Trace Dependents:** từ ô nghi vấn kiểm tra những kết quả có thể đổi; so với phạm vi ảnh hưởng nghiệp vụ dự kiến.
5. **Đối soát độc lập:** kiểm tra tổng, đếm khóa, các chiều phân tích, dữ liệu thiếu và công thức tái tính qua một đường khác hoặc nguồn được phê duyệt.
6. **Khắc phục và kiểm thử hồi quy:** ghi lỗi gốc, sửa công thức hoặc dữ liệu đúng nơi có thẩm quyền, refresh/recalculate, xác nhận cả kết quả và các ô phụ thuộc, lưu dấu phiên bản.

### 9.2. Mẫu nhật ký phát hiện

| Trường nhật ký | Ví dụ lỗi B |
| --- | --- |
| `audit_id` | AUD-2026-11-01 |
| Workbook/sheet/cell | `Sales!G3` |
| Kỳ và đơn vị | 11/2026, VND chưa VAT |
| Công thức sai | `=D3-E3` |
| Công thức được duyệt | `=D3-E3-F3` |
| Phát hiện qua | `Report!B10 = +100.000` và Trace Precedents |
| Tác động | `Report!B2` và doanh thu STORE cao hơn 100.000 |
| Cách sửa | Khôi phục tham chiếu tới `Sales!F3` |
| Kết quả sau sửa | `B2=3.090.000`, `B8=0`, `B10=0` |
| Chủ sở hữu/phê duyệt | Analyst và chủ KPI xác nhận, lưu phiên bản |

Việc **lưu công thức trước/sau và ảnh hưởng số** giúp người nhận bàn giao tái hiện nguyên nhân, tránh lặp lại một lỗi sau khi công thức được sao chép sang sheet hoặc tháng mới.

## 10. Checklist nghiệm thu workbook trước khi công bố BI

| Nhóm kiểm tra | Tiêu chí đạt |
| --- | --- |
| **Phạm vi/KPI** | Đúng kỳ, tiền tệ, gross/discount/return, trạng thái đơn và mức chi tiết |
| **Nguồn tham chiếu** | Trace Precedents chỉ tới đúng sheet/vùng/mục tiêu được phê duyệt |
| **Tác động downstream** | Trace Dependents xác nhận những KPI cần kiểm thử khi nguồn hoặc công thức đổi |
| **Tính nhất quán dòng** | Công thức G2:G7 không bỏ sót ReturnVND hoặc tham chiếu sang dòng khác |
| **Dải tổng hợp** | `SUM` và `SUMIFS` bao phủ đủ kỳ/dòng, kích thước dải tương ứng đúng |
| **Đối soát phân loại** | Tổng WEB + STORE = doanh thu tổng nếu hai nhóm loại trừ nhau và bao phủ đủ |
| **Đối soát thành phần** | Gross − Discount − Return = Net, cả dòng và toàn kỳ |
| **Mục tiêu** | Tham chiếu đúng `Inputs!B2` của 11/2026, không lấy B3 tháng khác |
| **Xử lý lỗi** | Không ép `#REF!`, `#DIV/0!`, `#N/A` hoặc thiếu dữ liệu thành 0 tùy tiện |
| **Kiểu dữ liệu** | Số tiền là số, mã là khóa đúng, ngày/kỳ theo cùng quy ước |
| **Khóa và dữ liệu thiếu** | Không nhân đơn, không bỏ dòng, kỳ nguồn được kiểm soát đầy đủ |
| **Tính toán/refresh** | Đúng Automatic/Manual Calculation, Power Query/external links và trạng thái cập nhật |
| **Bảo mật và truy cập** | Không công bố dữ liệu hoặc file nguồn ngoài phạm vi người nhận được phép xem |
| **Hồ sơ sửa lỗi** | Có bản sao, công thức cũ/mới, số chênh, ngày kiểm tra và người xác nhận |

### 10.1. Một bài kiểm tra “đảo chiều” rất hữu ích

Trước khi sửa workbook, hỏi hai điều:

- **Nếu mục tiêu tháng 11 tăng**, doanh thu thuần thực tế **không nên đổi**, nhưng tỷ lệ đạt mục tiêu/chênh kế hoạch **nên đổi**.
- **Nếu khoản hoàn của L02 tăng**, doanh thu thuần L02, STORE và toàn công ty **nên giảm**; mục tiêu tháng 11 không nên đổi.

Đây là kiểm tra **mối quan hệ nhân quả trong mô hình công thức**, chưa phải bằng chứng nguyên nhân kinh doanh của biến động thực tế. Nếu một ô ngoài phạm vi dự kiến đổi, có thể tồn tại tham chiếu không đúng hoặc logic trung gian chưa được hiểu rõ.

### 10.2. Khi nào cần phương pháp kiểm toán bổ sung?

Formula Auditing không đủ để xử lý mọi vấn đề:

- Khi **join làm nhân dòng**, cần kiểm tra Power Query/SQL, khóa và số dòng.
- Khi **ô nhập tay sai nhưng công thức đúng**, cần đối soát với hệ thống nguồn hoặc chứng từ được duyệt.
- Khi **hai KPI khác định nghĩa**, cần metric catalog và chủ chỉ số xác nhận, không chỉ kiểm tra chúng tham chiếu nhau.
- Khi **dữ liệu chưa đủ kỳ**, cần nguồn kiểm soát completeness, không lấy một công thức SUM đang trả số làm bằng chứng kỳ đã chốt.
- Khi **macro, VBA, add-in, liên kết ngoài hoặc hệ thống BI** tham gia, cần kiểm tra các luồng tác động không nằm hoàn toàn trong mũi tên công thức của worksheet.
- Khi **tham chiếu động như INDIRECT/OFFSET** hoặc công thức mảng phức tạp, nên xem các nhánh công thức, tên vùng và kết quả thực tế theo những trường hợp kiểm thử.

## 11. Bài thực hành độc lập: kiểm toán chi phí theo bộ phận

**Tình huống độc lập** với dữ liệu Sales/Report phía trên. Một doanh nghiệp theo dõi **chi phí thuần tháng 09/2026**, đơn vị **VND**, mỗi dòng một chứng từ duy nhất. Chi phí thuần = chi phí trước hoàn trả − số tiền được hoàn trả. Hai bộ phận là `Marketing` và `Ops`; tất cả dòng đã được đối soát trong ví dụ.

### 11.1. Dữ liệu để tự xây workbook

Sheet **`Expenses`**, dữ liệu từ hàng 2–6:

| Hàng | A – ExpenseID | B – Department | C – GrossCostVND | D – ReimbursementVND | E – NetCostVND |
| ---: | --- | --- | ---: | ---: | ---: |
| 2 | E01 | Marketing | 900.000 | 100.000 | **800.000** |
| 3 | E02 | Ops | 700.000 | 0 | **700.000** |
| 4 | E03 | Marketing | 500.000 | 50.000 | **450.000** |
| 5 | E04 | Ops | 400.000 | 0 | **400.000** |
| 6 | E05 | Marketing | 300.000 | 0 | **300.000** |

Ở `Expenses!E2`, công thức chuẩn là `=C2-D2`, sao chép tới E6.

Sheet **`Budget`**:

| Ô | Nội dung |
| --- | --- |
| `A2` | Ngân sách tháng 09/2026 |
| `B2` | **2.600.000** |
| `A3` | Ngân sách tháng 08/2026 |
| `B3` | **2.900.000** |

Sheet **`Summary`**:

| Ô | KPI hoặc kiểm soát | Công thức cần xây |
| --- | --- | --- |
| `B2` | Tổng chi phí thuần | `=SUM(Expenses!E2:E6)` |
| `B3` | Ngân sách đúng kỳ | `=Budget!B2` |
| `B4` | Chênh ngân sách (dương = vượt) | `=B2-B3` |
| `B5` | Chi phí Marketing | `=SUMIFS(Expenses!E2:E6,Expenses!B2:B6,"Marketing")` |
| `B6` | Chi phí Ops | `=SUMIFS(Expenses!E2:E6,Expenses!B2:B6,"Ops")` |
| `B7` | Lệch phân nhóm | `=B2-SUM(B5:B6)` |
| `B8` | Tái tính từ nguồn | `=SUM(Expenses!C2:C6)-SUM(Expenses!D2:D6)` |
| `B9` | Lệch nguồn | `=B2-B8` |
| `B10` | Cờ kết quả | `=IF(OR(B7<>0,B9<>0),"CẦN ĐỐI SOÁT",IF(B4>0,"VƯỢT NGÂN SÁCH","TRONG NGÂN SÁCH"))` |

### 11.2. Yêu cầu

1. Tính tổng chi phí trước hoàn trả, tiền hoàn trả, chi phí thuần và chi phí từng bộ phận. Đối soát B7, B9 và xác nhận trạng thái B10.
2. Trên `Summary!B4`, dùng **Trace Precedents** để chỉ ra hai ô tham chiếu trực tiếp; tiếp tục về sheet Expenses và Budget để xác định các nguồn gốc.
3. Trên `Expenses!D2`, dùng **Trace Dependents** để xác định các ô kết quả thay đổi nếu khoản hoàn trả E01 đổi.
4. Trên **bản sao** workbook, sửa riêng `Expenses!E2` thành `=C2` (bỏ `D2`). Tính lại **B2, B5, B7, B8, B9, B10**. Giải thích vì sao một phép đối soát vẫn bằng 0 và phép kia báo lệch.
5. Khôi phục dữ liệu đúng. Trên bản sao khác, đổi `Summary!B3` từ `=Budget!B2` thành `=Budget!B3`. Tính lại B4 và B10; dùng Trace Precedents chứng minh lỗi lấy sai kỳ.
6. Ghi một dòng nhật ký kiểm toán: ô lỗi, công thức sai, công thức đúng, tác động tiền, đường truy vết, trạng thái sau sửa và kiểm thử hồi quy.
7. Nêu hai vấn đề quan trọng **Formula Auditing không tự phát hiện** khi dữ liệu gốc bị nạp trùng chứng từ hoặc được gắn sai bộ phận.

### 11.3. Phần tự đối chiếu

**Kết quả gốc:**

- Tổng chi phí trước hoàn trả `900.000+700.000+500.000+400.000+300.000=2.800.000 VND`.
- Tổng hoàn trả `100.000+50.000=150.000 VND`; chi phí thuần `2.800.000−150.000=2.650.000 VND`.
- Marketing `800.000+450.000+300.000=1.550.000 VND`; Ops `700.000+400.000=1.100.000 VND`; hai nhóm cộng đúng 2.650.000.
- Ngân sách đúng kỳ `2.600.000`; `Summary!B4=+50.000` (**vượt ngân sách**). Cả **B7=0**, **B9=0**; B10 = **VƯỢT NGÂN SÁCH**.

**Lỗi bỏ hoàn trả tại Expenses!E2:**

- E2 bị tính `900.000` thay vì `800.000`; **chi phí thuần tổng B2 = 2.750.000 VND**.
- Marketing B5 = **1.650.000**; Ops B6 vẫn **1.100.000**.
- `B7=2.750.000−(1.650.000+1.100.000)=0` vì phép phân nhóm và tổng cùng đọc **cột E sai**.
- B8 vẫn tái tính từ nguồn `2.800.000−150.000=2.650.000`; `B9=+100.000`, B10 = **CẦN ĐỐI SOÁT**.
- **Trace Precedents từ E2** lộ ra công thức thiếu D2; **Trace Dependents từ D2** không còn đường trực tiếp tới E2, dù D2 vẫn có thể ảnh hưởng B8 qua công thức tái tính.

**Lỗi mục tiêu sai kỳ:**

- Nếu B3 đọc `Budget!B3` thì ngân sách dùng là **2.900.000 VND**, chi phí thuần vẫn **2.650.000 VND**, B4 = **−250.000** và B10 = **TRONG NGÂN SÁCH**.
- Kết luận “trong ngân sách” là **sai vì mục tiêu lấy tháng khác**, không phải do phép trừ sai. Truy vết `Summary!B3` dẫn về `Budget!B3` thay vì B2.

**Ngoài Formula Auditing:** nếu một chứng từ bị nhập hai lần, các công thức SUM có thể vẫn đối soát nhất quán trên nguồn đã sai; cần kiểm tra tính duy nhất của `ExpenseID` và đối soát ERP/kế toán. Nếu chứng từ Marketing bị gắn nhầm Ops, tổng chi phí không đổi nhưng phân nhóm sai; cần xác minh nguồn và danh mục bộ phận, không thể chỉ dựa vào các mũi tên.

**Ghi nhớ:** **Trace Precedents** giúp đi **từ KPI về các ô đầu vào**, còn **Trace Dependents** giúp đi **từ ô đang xét tới công thức chịu ảnh hưởng**. Kết hợp chúng với **Show Formulas, Evaluate Formula, Watch Window, kiểm tra kỳ/đơn vị và các phép đối soát độc lập** sẽ giúp phát hiện những lỗi tham chiếu âm thầm nhưng có thể đảo ngược quyết định kinh doanh. Sơ đồ công thức là bằng chứng về **đường tính trong Excel**, không phải bảo đảm toàn bộ dữ liệu nguồn hay quy tắc nghiệp vụ đã đúng.
