# Kết hợp FILTER, SORT và UNIQUE để tạo bảng phân tích tự cập nhật

Trong **Business Intelligence (BI)**, người phân tích thường phải tạo một danh sách giao dịch theo điều kiện, sắp xếp theo giá trị hoặc thời gian, rồi rút ra danh sách cửa hàng hay nhóm hàng không trùng lặp. Nếu sao chép kết quả thủ công mỗi tuần, bảng báo cáo dễ bỏ sót dòng mới, giữ lại dữ liệu đã hủy hoặc có thứ tự không nhất quán. **FILTER, SORT và UNIQUE** trong Google Sheets có thể kết hợp để tạo một vùng kết quả tự mở rộng khi dữ liệu nguồn thay đổi.

Bài học thuộc chương **Google Sheets** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng báo cáo hỗ trợ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, tổ chức dữ liệu, kiểm tra số liệu và duy trì cập nhật. Trọng tâm là dùng ba hàm mảng này để tạo **bảng chi tiết có lọc**, **danh sách giá trị duy nhất** và **bảng phân tích có thứ tự ổn định**, sau đó đối soát kết quả trước khi dùng cho dashboard hoặc chia sẻ với người khác.

Sau bài học, người học có thể:

1. Phân biệt vai trò của **FILTER**, **SORT** và **UNIQUE**; hiểu thứ tự kết hợp ảnh hưởng đến kết quả như thế nào.
2. Lọc giao dịch theo nhiều điều kiện như trạng thái, chi nhánh và khoảng ngày.
3. Tạo danh sách cửa hàng/nhóm hàng duy nhất rồi sắp xếp để làm danh mục động.
4. Xây bảng chi tiết hoặc vùng dữ liệu cho biểu đồ bằng một công thức đặt tại ô neo.
5. Xử lý trường hợp không có dòng phù hợp, vùng kết quả bị chặn, mã trùng và dữ liệu sai kiểu.
6. Đối soát số dòng, tổng tiền và phạm vi bộ lọc để bảng tự cập nhật vẫn đáng tin cậy.

## 1. Ba hàm giải quyết ba bước khác nhau

| Hàm | Vai trò | Câu hỏi nó trả lời |
|---|---|---|
| **FILTER** | Trả các dòng/giá trị thỏa điều kiện | Những bản ghi nào phù hợp? |
| **SORT** | Sắp xếp một vùng hoặc mảng theo một hay nhiều cột | Kết quả nên được trình bày theo thứ tự nào? |
| **UNIQUE** | Trả các dòng hoặc giá trị duy nhất, loại bản sao | Có những cửa hàng/nhóm/mã nào? |

Có thể hình dung luồng phổ biến:

~~~text
Dữ liệu nguồn
   |
   v
FILTER: giữ đúng phạm vi và điều kiện
   |
   +-----------------------+
   |                       |
   v                       v
SORT: sắp xếp kết quả   UNIQUE: rút danh sách duy nhất
   |                       |
   v                       v
Bảng chi tiết             Danh mục động
   |                       |
   +-----------+-----------+
               v
       Dashboard / phân tích
~~~

Thứ tự hàm phụ thuộc câu hỏi. Ví dụ:

- **SORT(FILTER(...))**: lọc trước, rồi sắp xếp những dòng còn lại.
- **SORT(UNIQUE(FILTER(...)))**: lọc trước, loại trùng sau, rồi sắp xếp danh sách.
- **UNIQUE(FILTER(...))**: lấy danh sách duy nhất nhưng giữ thứ tự xuất hiện đầu tiên của mỗi giá trị; thứ tự đó có thể thay đổi khi nguồn được sắp xếp khác.

**Ba hàm không thay thế kiểm soát dữ liệu.** FILTER không tự biết giao dịch nào hợp lệ nếu quy tắc Status chưa rõ; UNIQUE không tự xác định khóa nghiệp vụ; SORT không sửa ngày dạng Text hoặc tiền bị lưu sai kiểu.

## 2. Chuẩn bị dữ liệu giao dịch mẫu

Dữ liệu dưới đây là **tình huống giả định dùng cho học tập**. Một chuỗi bán lẻ có ba chi nhánh CN01, CN02, CN03; các giao dịch phát sinh từ **01/11/2026 đến 07/11/2026** theo múi giờ nghiệp vụ **Asia/Ho_Chi_Minh**. Mỗi dòng là **một giao dịch bán** và SaleID duy nhất trong bộ mẫu. AmountVND là số tiền bán sau chiết khấu, chưa trừ hoàn, chưa gồm thuế/phí giao hàng.

**Định nghĩa KPI dùng trong bài:** chỉ cộng giao dịch có **Status = PAID**. Dòng CANCELLED vẫn được giữ trong nguồn để kiểm tra, nhưng không đưa vào doanh thu đã thanh toán. Nếu hệ thống thực tế có REFUNDED, PARTIAL_REFUND, PENDING hoặc nhiều dòng sản phẩm trong một đơn, phải xác định grain và quy tắc doanh thu riêng trước khi sao chép công thức.

### 2.1. Bảng nguồn

Tạo sheet **Raw_Sales** với các cột sau, đặt tiêu đề ở hàng 1:

| SaleID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| S001 | 01/11/2026 | CN01 | Phụ kiện | 120.000 | PAID |
| S002 | 01/11/2026 | CN02 | Gia dụng | 200.000 | PAID |
| S003 | 02/11/2026 | CN01 | Thời trang | 180.000 | PAID |
| S004 | 02/11/2026 | CN02 | Phụ kiện | 90.000 | PAID |
| S005 | 03/11/2026 | CN03 | Gia dụng | 250.000 | PAID |
| S006 | 03/11/2026 | CN01 | Phụ kiện | 80.000 | CANCELLED |
| S007 | 04/11/2026 | CN02 | Thời trang | 160.000 | PAID |
| S008 | 05/11/2026 | CN03 | Phụ kiện | 110.000 | PAID |
| S009 | 05/11/2026 | CN01 | Gia dụng | 140.000 | PAID |
| S010 | 06/11/2026 | CN02 | Gia dụng | 130.000 | PAID |
| S011 | 06/11/2026 | CN03 | Thời trang | 210.000 | PAID |
| S012 | 07/11/2026 | CN01 | Phụ kiện | 100.000 | PAID |

Trong Google Sheets, dữ liệu nằm ở **A1:F13**. Hãy giữ tên cột và kiểu dữ liệu ổn định:

- **SaleID, StoreID, Category, Status** là văn bản.
- **BusinessDate** là giá trị ngày thực của Google Sheets, không phải chuỗi chỉ có hình thức dd/mm/yyyy.
- **AmountVND** là số, không nhập chuỗi có ký hiệu VND trong từng ô.
- SaleID là khóa dòng trong bộ mẫu; không dùng Category hoặc StoreID làm khóa giao dịch.

Đặt tên tab **Raw_Sales**. Khi dữ liệu đến từ CSV, kiểm tra locale và định dạng ngày trước khi áp dụng công thức. Nếu Google Sheets nhận **01/11/2026** thành ngày 11 tháng 1 thay vì 1 tháng 11, mọi phép lọc kỳ sẽ sai dù FILTER chạy bình thường.

### 2.2. Đối soát nguồn trước khi viết công thức

| Chỉ tiêu | Kết quả cần đạt |
|---|---:|
| Tổng số dòng giao dịch | **12** |
| Số giao dịch PAID | **11** |
| Số giao dịch CANCELLED | **1** |
| Tổng tiền tất cả trạng thái | **1.770.000 VND** |
| Doanh thu PAID | **1.690.000 VND** |
| Tiền CANCELLED | **80.000 VND** |

Theo chi nhánh, chỉ tính PAID:

| StoreID | Số giao dịch PAID | Doanh thu PAID |
|---|---:|---:|
| CN01 | 4 | **540.000 VND** |
| CN02 | 4 | **580.000 VND** |
| CN03 | 3 | **570.000 VND** |
| **Tổng** | **11** | **1.690.000 VND** |

Theo nhóm hàng:

| Category | Doanh thu PAID |
|---|---:|
| Phụ kiện | **420.000 VND** |
| Gia dụng | **720.000 VND** |
| Thời trang | **550.000 VND** |
| **Tổng** | **1.690.000 VND** |

Phép kiểm tra quan trọng:

- 540.000 + 580.000 + 570.000 = **1.690.000 VND**.
- 420.000 + 720.000 + 550.000 = **1.690.000 VND**.
- 1.770.000 − 80.000 = **1.690.000 VND**.

Nếu kết quả FILTER hoặc bảng tổng hợp không khớp các mốc này, cần kiểm tra điều kiện Status, phạm vi dữ liệu, kiểu tiền và các dòng bị bỏ sót.

## 3. FILTER: lấy đúng các dòng cần phân tích

Cú pháp cơ bản trong Google Sheets:

~~~gs
=FILTER(range, condition1, [condition2, ...])
~~~

- **range** là vùng cần trả về.
- Mỗi **condition** là một mảng TRUE/FALSE có số hàng hoặc số cột tương ứng với range.
- Nhiều điều kiện trong FILTER được kết hợp theo **AND**: dòng phải thỏa tất cả điều kiện.
- Nếu không có dòng phù hợp, FILTER trả **#N/A** với thông báo không có kết quả phù hợp.

### 3.1. Lọc giao dịch PAID

Tạo tab **Analysis**. Tại ô **A2**, nhập:

~~~gs
=FILTER(Raw_Sales!A2:F, Raw_Sales!F2:F="PAID")
~~~

Kết quả là **11 dòng và 6 cột**, không có S006. Công thức chỉ nằm ở ô A2; kết quả tự mở rộng xuống các hàng và sang các cột cần thiết.

Nếu nguồn có thêm dòng PAID ở hàng 14, công thức dùng phạm vi mở A2:F và F2:F có thể đưa dòng mới vào kết quả. Điều này phụ thuộc dữ liệu mới được ghi vào đúng tab/cột và các cột nguồn giữ nguyên cấu trúc.

**Không thêm tiêu đề thủ công vào vùng kết quả đang mở rộng** nếu công thức đã đặt ở hàng 2 và hàng 1 có tiêu đề. Nếu nhập nội dung vào bất kỳ ô nào trong vùng kết quả cần mở rộng, Google Sheets có thể báo **#REF!** vì không thể mở rộng mảng.

### 3.2. Lọc theo một chi nhánh

Để lấy giao dịch PAID của **CN01**:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!F2:F="PAID",
  Raw_Sales!C2:C="CN01"
)
~~~

Kết quả có **4 dòng**:

| SaleID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| S001 | 01/11/2026 | CN01 | Phụ kiện | 120.000 | PAID |
| S003 | 02/11/2026 | CN01 | Thời trang | 180.000 | PAID |
| S009 | 05/11/2026 | CN01 | Gia dụng | 140.000 | PAID |
| S012 | 07/11/2026 | CN01 | Phụ kiện | 100.000 | PAID |

Tổng tiền của tập kết quả là **540.000 VND**. Dòng S006 bị loại vì Status = CANCELLED dù đúng chi nhánh CN01.

### 3.3. Lọc theo nhiều điều kiện

Ví dụ lấy giao dịch **PAID tại CN02 trong ngày 02–06/11/2026**:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!F2:F="PAID",
  Raw_Sales!C2:C="CN02",
  Raw_Sales!B2:B>=DATE(2026,11,2),
  Raw_Sales!B2:B<DATE(2026,11,7)
)
~~~

Điều kiện ngày sử dụng khoảng **[02/11, 07/11)**: bao gồm ngày 02, 03, 04, 05, 06 và loại trừ ngày 07/11. Trong bộ mẫu, kết quả gồm:

- S004: 02/11, CN02, Phụ kiện, **90.000 VND**.
- S007: 04/11, CN02, Thời trang, **160.000 VND**.
- S010: 06/11, CN02, Gia dụng, **130.000 VND**.

Tổng = **380.000 VND**.

Cách dùng ngày đầu **>=** và ngày cuối **< ngày kế tiếp** đặc biệt hữu ích khi nguồn có timestamp. Nếu BusinessDate có cả giờ, lọc nhỏ hơn ngày 07/11 vẫn giữ toàn bộ ngày 06/11 và không vô tình bỏ giao dịch lúc 23:59:59. Tuy nhiên timestamp phải được quy về **múi giờ nghiệp vụ** trước khi lọc.

### 3.4. Điều kiện OR

Nhiều điều kiện đối số của FILTER là AND. Nếu muốn lấy giao dịch PAID ở **CN01 hoặc CN03**, có thể cộng hai mảng điều kiện rồi kiểm tra lớn hơn 0:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!F2:F="PAID",
  ((Raw_Sales!C2:C="CN01")+(Raw_Sales!C2:C="CN03"))>0
)
~~~

Dấu cộng biểu thị **OR**. So sánh lớn hơn 0 chuyển mảng số về TRUE/FALSE rõ ràng. Không viết điều kiện kiểu **StoreID="CN01" + "CN03"**; cần tạo hai phép so sánh riêng rồi kết hợp.

### 3.5. Lọc nhưng chỉ trả những cột cần thiết

Nếu báo cáo chỉ cần **SaleID, chi nhánh và số tiền**, có thể lọc các cột liên tiếp bằng một vùng phụ hoặc ghép các cột cần dùng trước khi lọc. Với người mới, cách dễ kiểm tra nhất là tạo một bảng phụ có các cột được chọn và dùng FILTER trên vùng đó; với workbook lớn, nên cân nhắc bố trí lại nguồn hoặc dùng QUERY/CHOOSECOLS nếu tài khoản hỗ trợ.

Không trả cả sáu cột cho một bảng chỉ cần ba cột nếu dashboard có nhiều vùng kết quả lớn. Vùng đầu ra gọn hơn giúp người xem hiểu đúng mục tiêu và giảm việc tính toán không cần thiết.

### 3.6. Xử lý không có dòng phù hợp

Nếu lọc chi nhánh **CN99** không tồn tại trong nguồn, FILTER trả **#N/A**. Để hiển thị trạng thái dễ hiểu:

~~~gs
=IFNA(
  FILTER(
    Raw_Sales!A2:F,
    Raw_Sales!F2:F="PAID",
    Raw_Sales!C2:C="CN99"
  ),
  "Không có giao dịch phù hợp"
)
~~~

IFNA chỉ xử lý trường hợp không có kết quả mà FILTER báo #N/A. Không nên thay mọi lỗi bằng IFERROR(...,"") nếu mục tiêu là phát hiện lỗi tham chiếu, lỗi kiểu dữ liệu hoặc lỗi công thức khác.

**Không có giao dịch** khác với **có giao dịch nhưng tổng tiền bằng 0**. Nếu KPI tiền cần trả về số, hãy kiểm tra số dòng phù hợp bằng COUNTIFS hoặc COUNTA trên khóa trước khi hiển thị 0. Khi chưa có dòng, thông điệp “Không có giao dịch” thường rõ hơn số 0 không giải thích.

## 4. SORT: sắp xếp kết quả theo quy tắc ổn định

Cú pháp cơ bản:

~~~gs
=SORT(range, sort_column, is_ascending, [sort_column2, is_ascending2, ...])
~~~

- **range** là vùng hoặc mảng cần sắp xếp.
- **sort_column** là chỉ số cột trong chính vùng range, bắt đầu từ 1.
- **is_ascending = TRUE** là tăng dần; **FALSE** là giảm dần.
- Có thể thêm các cặp cột/thứ tự để xử lý trường hợp nhiều dòng bằng nhau.

SORT trả một mảng đã sắp xếp; nó không sửa thứ tự của dữ liệu nguồn.

### 4.1. Sắp xếp giao dịch PAID theo ngày tăng dần

~~~gs
=SORT(
  FILTER(Raw_Sales!A2:F,Raw_Sales!F2:F="PAID"),
  2,TRUE
)
~~~

Cột thứ 2 trong vùng A:F là **BusinessDate**. Kết quả hiển thị giao dịch theo ngày tăng dần; những giao dịch cùng ngày vẫn có thể giữ thứ tự theo dữ liệu nguồn nếu không khai báo tiêu chí phụ.

### 4.2. Sắp xếp theo số tiền giảm dần

~~~gs
=SORT(
  FILTER(Raw_Sales!A2:F,Raw_Sales!F2:F="PAID"),
  5,FALSE
)
~~~

Cột thứ 5 của vùng A:F là **AmountVND**. Dòng có số tiền lớn nhất sẽ lên đầu. Theo bộ mẫu, các giao dịch đầu bảng là:

| SaleID | StoreID | AmountVND |
|---|---|---:|
| S005 | CN03 | **250.000** |
| S011 | CN03 | **210.000** |
| S002 | CN02 | **200.000** |
| S003 | CN01 | **180.000** |

### 4.3. Dùng tiêu chí phụ để thứ tự không thay đổi tùy ý

Khi hai giao dịch cùng số tiền, chỉ SORT theo AmountVND sẽ không cho biết cần ưu tiên dòng nào. Thêm **BusinessDate tăng dần** làm tiêu chí phụ:

~~~gs
=SORT(
  FILTER(Raw_Sales!A2:F,Raw_Sales!F2:F="PAID"),
  5,FALSE,
  2,TRUE,
  1,TRUE
)
~~~

Thứ tự được ưu tiên:

1. AmountVND giảm dần.
2. Nếu bằng tiền, BusinessDate tăng dần.
3. Nếu cùng tiền và ngày, SaleID tăng dần.

Một thứ tự phụ ổn định giúp người xem so sánh hai lần refresh dễ hơn. Không dùng số thứ tự hàng làm khóa vì thứ tự nguồn có thể thay đổi khi nạp dữ liệu mới.

### 4.4. SORT trên mảng đã lọc: chỉ số cột tính từ vùng kết quả

Giả sử vùng FILTER chỉ trả **B:D** (BusinessDate, StoreID, Category), thì **StoreID là cột thứ 2 của vùng kết quả**, không phải cột C hay cột thứ 3 trong sheet gốc. Luôn tính sort_column từ **range được truyền vào SORT**, tránh sắp nhầm cột khi đã chọn bớt trường.

## 5. UNIQUE: tạo danh sách giá trị không trùng

Cú pháp:

~~~gs
=UNIQUE(range, [by_column], [exactly_once])
~~~

- **range** là vùng cần tìm các giá trị/dòng duy nhất.
- **by_column** mặc định FALSE: so sánh theo hàng; TRUE: so sánh theo cột.
- **exactly_once** mặc định FALSE: trả các giá trị duy nhất sau khi loại bản sao; TRUE: chỉ trả giá trị xuất hiện đúng một lần.

Trong báo cáo BI thông thường, khi cần danh sách cửa hàng hoặc nhóm hàng, ta muốn **loại bản sao**, nên thường để exactly_once mặc định FALSE.

### 5.1. Danh sách chi nhánh duy nhất

~~~gs
=UNIQUE(Raw_Sales!C2:C)
~~~

Kết quả theo thứ tự xuất hiện trong nguồn: **CN01, CN02, CN03**. Nếu dữ liệu nguồn được sắp xếp lại, thứ tự lần đầu xuất hiện có thể đổi.

### 5.2. Danh sách nhóm hàng duy nhất chỉ từ giao dịch PAID

~~~gs
=UNIQUE(
  FILTER(
    Raw_Sales!D2:D,
    Raw_Sales!F2:F="PAID",
    Raw_Sales!D2:D<>""
  )
)
~~~

Kết quả gồm ba nhóm **Phụ kiện, Gia dụng, Thời trang**, theo thứ tự xuất hiện đầu tiên trong dữ liệu đã lọc. Điều kiện D khác rỗng loại ô trống khỏi danh mục; nếu bỏ điều kiện này, một giá trị rỗng có thể xuất hiện trong danh sách.

### 5.3. Sắp xếp danh sách duy nhất

Để có thứ tự dễ đọc và nhất quán:

~~~gs
=SORT(
  UNIQUE(
    FILTER(
      Raw_Sales!D2:D,
      Raw_Sales!F2:F="PAID",
      Raw_Sales!D2:D<>""
    )
  ),
  1,TRUE
)
~~~

Kết quả theo thứ tự tăng dần: **Gia dụng, Phụ kiện, Thời trang**.

Đây là mẫu kết hợp phổ biến:

**SORT(UNIQUE(FILTER(vùng, điều kiện)), 1, TRUE)**

- FILTER giới hạn dữ liệu đúng trạng thái.
- UNIQUE loại danh mục lặp.
- SORT sắp danh mục theo thứ tự dễ tìm.

### 5.4. exactly_once khác với loại bản sao thông thường

~~~gs
=UNIQUE(Raw_Sales!C2:C,FALSE,TRUE)
~~~

Công thức chỉ trả giá trị chi nhánh xuất hiện **đúng một lần** trong vùng. Trong bộ mẫu, mỗi chi nhánh xuất hiện nhiều dòng nên kết quả sẽ không có CN01, CN02, CN03. Đây không phải công thức tạo danh sách chi nhánh duy nhất theo nghĩa thông thường.

### 5.5. UNIQUE theo nhiều cột

Nếu áp dụng UNIQUE lên **A2:F**, Sheets so sánh **toàn bộ hàng**. Hai dòng chỉ được coi là trùng nếu tất cả các cột trong hàng giống nhau. Điều đó không tương đương với “SaleID duy nhất” hoặc “mỗi đơn một lần”.

Nếu muốn danh sách SaleID, áp dụng UNIQUE riêng trên cột A; nếu muốn đếm đơn, phải xác định khóa đơn phù hợp với grain và phạm vi nguồn. Không loại bản ghi giao dịch chỉ vì hai dòng có cùng chi nhánh, ngày và tiền.

## 6. Kết hợp FILTER, SORT và UNIQUE thành bảng phân tích

Đây là mẫu thường dùng khi muốn **danh sách nhóm hàng có doanh thu PAID**, không trùng lặp và theo thứ tự dễ đọc:

~~~gs
=IFNA(
  SORT(
    UNIQUE(
      FILTER(
        Raw_Sales!D2:D,
        Raw_Sales!F2:F="PAID",
        Raw_Sales!D2:D<>""
      )
    ),
    1,TRUE
  ),
  "Không có danh mục"
)
~~~

Công thức đặt tại một ô trống, ví dụ **Analysis!H2**. Kết quả là ba dòng:

1. Gia dụng
2. Phụ kiện
3. Thời trang

Khi thêm một giao dịch PAID thuộc danh mục mới, danh mục đó sẽ xuất hiện sau khi nguồn được cập nhật. Nếu giao dịch mới thuộc nhóm đã có, danh sách vẫn có ba giá trị, không nhân bản nhóm.

### 6.1. Tạo bảng chi tiết PAID đã sắp xếp

Tại **Analysis!A2**:

~~~gs
=IFNA(
  SORT(
    FILTER(
      Raw_Sales!A2:F,
      Raw_Sales!F2:F="PAID"
    ),
    5,FALSE,
    2,TRUE,
    1,TRUE
  ),
  "Không có giao dịch"
)
~~~

Bảng trả về toàn bộ sáu cột, sắp theo **AmountVND giảm dần**, rồi **BusinessDate tăng dần**, rồi **SaleID tăng dần**. Bảng sẽ tự mở rộng khi có thêm dòng phù hợp trong nguồn.

Đặt tiêu đề ở hàng 1 của vùng đầu ra, không đặt công thức khác vào vùng mảng cần tràn. Nếu cần ghi chú hoặc KPI ở bên cạnh, đặt ngoài phạm vi kết quả dự kiến.

### 6.2. Lọc theo tham số ngày và chi nhánh

Trên tab **Analysis**, tạo ba ô tham số:

| Ô | Ý nghĩa | Giá trị mẫu |
|---|---|---|
| B2 | Ngày bắt đầu | 01/11/2026 |
| C2 | Ngày kết thúc, bao gồm | 07/11/2026 |
| B3 | Chi nhánh | Tất cả |

Đảm bảo B2 và C2 là Date thật; B3 là một mã chi nhánh hoặc chữ **Tất cả**. Có thể tạo danh sách thả xuống cho B3 từ danh sách chi nhánh duy nhất.

Công thức chi tiết:

~~~gs
=IFNA(
  SORT(
    FILTER(
      Raw_Sales!A2:F,
      Raw_Sales!F2:F="PAID",
      Raw_Sales!B2:B>=$B$2,
      Raw_Sales!B2:B<$C$2+1,
      IF(
        $B$3="Tất cả",
        Raw_Sales!C2:C<>"",
        Raw_Sales!C2:C=$B$3
      )
    ),
    2,TRUE,
    5,FALSE
  ),
  "Không có giao dịch phù hợp"
)
~~~

Công thức có các bước:

- Giữ giao dịch PAID.
- Giữ ngày từ B2 đến hết C2 bằng khoảng **[B2, C2 + 1 ngày)**.
- Nếu B3 là Tất cả, lấy các dòng có StoreID; nếu không, chỉ lấy đúng chi nhánh được chọn.
- Sắp xếp theo ngày tăng dần, rồi số tiền giảm dần trong cùng ngày.
- Nếu không có dòng phù hợp, hiển thị thông báo.

Kết quả khi B2 = 01/11, C2 = 07/11:

| B3 | Số dòng | Tổng AmountVND |
|---|---:|---:|
| Tất cả | **11** | **1.690.000 VND** |
| CN01 | **4** | **540.000 VND** |
| CN02 | **4** | **580.000 VND** |
| CN03 | **3** | **570.000 VND** |

Khi chọn CN02 và ngày 02–06/11, kết quả còn **3 dòng, 380.000 VND** như mục 3.3.

### 6.3. Danh mục duy nhất theo tham số

Muốn tạo danh sách Category chỉ trong phạm vi đang chọn, dùng cùng điều kiện kỳ/chi nhánh:

~~~gs
=IFNA(
  SORT(
    UNIQUE(
      FILTER(
        Raw_Sales!D2:D,
        Raw_Sales!F2:F="PAID",
        Raw_Sales!B2:B>=$B$2,
        Raw_Sales!B2:B<$C$2+1,
        IF(
          $B$3="Tất cả",
          Raw_Sales!C2:C<>"",
          Raw_Sales!C2:C=$B$3
        ),
        Raw_Sales!D2:D<>""
      )
    ),
    1,TRUE
  ),
  "Không có danh mục phù hợp"
)
~~~

Danh sách này thay đổi theo tham số. Nếu chọn CN01 trong toàn kỳ, kết quả vẫn có ba nhóm: **Gia dụng, Phụ kiện, Thời trang**. Nếu chọn CN02 trong khoảng 02–06/11, danh mục gồm **Gia dụng, Phụ kiện, Thời trang** theo ba giao dịch S004, S007, S010.

### 6.4. Dùng danh sách động làm tiêu chí cho báo cáo

Danh sách từ UNIQUE có thể dùng làm nguồn cho:

- Data validation để người dùng chọn một danh mục.
- Bảng tổng hợp theo nhóm.
- Danh sách cửa hàng có giao dịch trong kỳ.
- Bộ lọc chi tiết cho một bảng phân tích.
- Danh mục trục hoặc series cho biểu đồ.

Tuy nhiên, vùng kết quả mảng động là **đầu ra tính toán**, không phải danh mục chủ quản. Nếu cần một danh mục cửa hàng chính thức kể cả cửa hàng chưa phát sinh giao dịch, nên lấy từ **bảng master Store**; UNIQUE từ giao dịch chỉ trả cửa hàng xuất hiện trong tập dữ liệu đang lọc.

## 7. Từ danh sách UNIQUE đến bảng tổng hợp doanh thu

Sau khi tạo danh sách Category duy nhất tại **H2:H**, cần tính tổng PAID theo từng nhóm. Có thể dùng SUMIFS theo từng dòng, với điều kiện danh sách Category đã được kiểm soát.

Ví dụ, tại **I2**:

~~~gs
=SUMIFS(
  Raw_Sales!E:E,
  Raw_Sales!D:D,H2,
  Raw_Sales!F:F,"PAID",
  Raw_Sales!B:B,">="&$B$2,
  Raw_Sales!B:B,"<"&($C$2+1)
)
~~~

Sao chép công thức xuống các hàng danh mục. Nếu H2:H thay đổi số dòng theo kỳ, bảo đảm công thức ở cột I được điền đủ cho danh sách hiện tại; không giả định một công thức đơn ở I2 tự mở rộng chỉ vì H2 là mảng tràn.

Ở bộ dữ liệu đầy đủ 01–07/11, kết quả cần có:

| Category | PAID AmountVND |
|---|---:|
| Gia dụng | **720.000 VND** |
| Phụ kiện | **420.000 VND** |
| Thời trang | **550.000 VND** |
| **Tổng** | **1.690.000 VND** |

### 7.1. Tạo danh sách tổng hợp bằng MAP nếu tài khoản hỗ trợ

Trong các tài khoản Google Sheets có hỗ trợ **MAP và LAMBDA**, có thể tính toàn bộ cột tổng hợp theo danh sách động bằng một công thức:

~~~gs
=MAP(
  H2:H4,
  LAMBDA(category,
    IF(
      category="",
      ,
      SUMIFS(
        Raw_Sales!E:E,
        Raw_Sales!D:D,category,
        Raw_Sales!F:F,"PAID",
        Raw_Sales!B:B,">="&$B$2,
        Raw_Sales!B:B,"<"&($C$2+1)
      )
    )
  )
)
~~~

Ví dụ trên dùng H2:H4 vì bộ mẫu có ba nhóm. Nếu danh mục tăng, cần mở rộng phạm vi MAP hoặc xây công thức theo vùng động được kiểm tra; không chọn cả cột vô hạn một cách máy móc vì MAP/SUMIFS có thể gây tính toán nặng.

**MAP/LAMBDA là phần mở rộng tùy chọn.** Nếu tài khoản hoặc quy trình chưa hỗ trợ, dùng SUMIFS sao chép theo từng dòng, Pivot Table hoặc QUERY. Không để bài toán phụ thuộc vào một hàm mới mà người nhận báo cáo không có.

### 7.2. Tổng hợp bằng Pivot Table hoặc QUERY

FILTER, SORT, UNIQUE thích hợp để tạo danh sách và bảng chi tiết động. Khi cần tổng hợp nhiều chiều với hàng trăm nghìn bản ghi, Pivot Table hoặc QUERY có thể dễ quản lý hơn.

Ví dụ QUERY để tổng doanh thu PAID theo Category:

~~~gs
=QUERY(
  Raw_Sales!A1:F,
  "select D, sum(E) where F = 'PAID' group by D order by D label sum(E) 'Doanh thu PAID'",
  1
)
~~~

QUERY có cú pháp riêng và cần kiểm tra tên cột, header count và locale. Dùng nó khi phù hợp; không thay một phép lọc đơn giản bằng QUERY chỉ để công thức trông phức tạp.

## 8. Vùng kết quả tự mở rộng và lỗi thường gặp

Google Sheets tự mở rộng kết quả mảng từ ô đặt công thức. Không cần bọc FILTER/SORT/UNIQUE bằng ARRAYFORMULA trong các mẫu cơ bản ở bài này.

### 8.1. Lỗi #REF! do vùng kết quả bị chặn

Nếu công thức tại A2 trả 11 dòng và sáu cột, nhưng ô D5 có ghi chú, mảng không thể mở rộng qua ô đó và Google Sheets có thể báo **#REF!** với thông báo kết quả mảng không được mở rộng vì sẽ ghi đè dữ liệu.

Cách xử lý:

1. Chọn ô công thức đang báo lỗi.
2. Đọc thông báo để xác định ô cản.
3. Kiểm tra nội dung ô cản có phải dữ liệu cần giữ không.
4. Nếu là dữ liệu cần giữ, chuyển công thức hoặc vùng ghi chú sang vị trí khác.
5. Nếu ô cản là nội dung thừa và được xác nhận có thể xóa, dọn vùng rồi kiểm tra lại kích thước kết quả.

Không xóa hàng loạt ô trong vùng tràn nếu chưa xác minh chúng không chứa dữ liệu thủ công.

### 8.2. #N/A vì không có dòng phù hợp

FILTER trả #N/A khi không có bản ghi thỏa điều kiện. Đây có thể là **trạng thái hợp lệ** nếu người dùng chọn CN99 hoặc một kỳ không có giao dịch. Dùng IFNA để hiển thị thông báo, nhưng vẫn giữ khả năng nhận diện các lỗi khác.

### 8.3. Kích thước điều kiện không khớp

Ví dụ FILTER range là A2:F100 nhưng condition là F2:F50. Hai vùng có số hàng khác nhau nên công thức không hợp lệ. Luôn bảo đảm tất cả mảng điều kiện có **cùng số hàng hoặc cột** với vùng trả về.

Nếu dùng phạm vi mở, hãy bắt đầu cùng hàng dữ liệu:

- Range: A2:F
- Điều kiện ngày: B2:B
- Điều kiện chi nhánh: C2:C
- Điều kiện trạng thái: F2:F

Không để một vùng bắt đầu ở hàng 2 và vùng khác bắt đầu ở hàng 3.

### 8.4. Dòng trống và vùng mở toàn cột

Dùng A2:F hoặc D2:D tiện cho dữ liệu tăng thêm, nhưng phạm vi mở có thể bao gồm hàng trống ở cuối. Với danh mục, thêm điều kiện cột không rỗng; với bảng giao dịch, yêu cầu SaleID có giá trị:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!A2:A<>"",
  Raw_Sales!F2:F="PAID"
)
~~~

Trong workbook lớn, cân nhắc phạm vi giới hạn hợp lý hoặc vùng nguồn được quản trị. Dùng toàn cột trong nhiều công thức mảng có thể làm tính toán chậm; không phải cứ mở toàn cột là tối ưu.

### 8.5. Dữ liệu ngày hoặc số bị lưu thành văn bản

Nếu BusinessDate là Text, điều kiện ngày có thể không lọc đúng. Nếu AmountVND là Text, SUMIFS có thể không cộng như kỳ vọng. Hãy chuẩn hóa kiểu ở bước nhập, kiểm tra ngày bằng định dạng và phép so sánh, kiểm tra tiền bằng SUM/ISNUMBER hoặc quy trình kiểm tra dữ liệu.

Không dùng VALUE hoặc DATEVALUE để ép mọi dòng một cách mù quáng; phải xác định locale và định dạng nguồn trước, nhất là khi ngày 01/11 có thể bị hiểu khác giữa dd/mm và mm/dd.

## 9. Chuẩn hóa văn bản và kiểm soát trùng trước khi tạo danh sách

FILTER, SORT và UNIQUE chỉ xử lý giá trị đang có. Nếu một chi nhánh xuất hiện dưới các dạng **CN01**, **CN01 ** và **cn01**, danh sách có thể có các mục nhìn gần giống nhau nhưng không đồng nhất theo quy tắc dữ liệu của tổ chức.

### 9.1. Chuẩn hóa khoảng trắng và mã

Có thể tạo cột phụ để chuẩn hóa mã trước khi dùng làm tiêu chí:

~~~gs
=TRIM(CLEAN(C2))
~~~

- TRIM loại khoảng trắng đầu/cuối và khoảng trắng lặp theo hành vi của hàm.
- CLEAN loại một số ký tự không in được.
- Nếu nguồn chứa dấu cách không ngắt dòng, có thể cần thay CHAR(160) trước khi TRIM.

Ví dụ:

~~~gs
=TRIM(SUBSTITUTE(C2,CHAR(160)," "))
~~~

Không ghi đè cột mã nguồn bằng giá trị đã làm sạch nếu cần truy vết. Giữ **StoreID_Raw** và tạo **StoreID_Normalized** trong lớp xử lý; quy tắc chuẩn hóa phải được xác nhận với danh mục chi nhánh.

### 9.2. Danh sách UNIQUE không phải kiểm tra khóa duy nhất

UNIQUE có thể tạo danh sách nhóm hàng không trùng, nhưng không chứng minh SaleID duy nhất. Để kiểm tra SaleID lặp:

~~~gs
=COUNTIF(Raw_Sales!A$2:A,A2)>1
~~~

Kết quả TRUE cho biết SaleID tại A2 xuất hiện nhiều hơn một lần trong cột. Có thể lọc các dòng TRUE để điều tra; không tự xóa bản ghi trùng khi chưa xác định đây là nạp lặp hay giao dịch hợp lệ có khóa chưa đủ phạm vi.

Đếm số SaleID PAID phân biệt trong bộ mẫu:

~~~gs
=COUNTA(
  UNIQUE(
    FILTER(
      Raw_Sales!A2:A,
      Raw_Sales!F2:F="PAID",
      Raw_Sales!A2:A<>""
    )
  )
)
~~~

Kết quả là **11**. Trong bài, SaleID đã được giả định duy nhất; dữ liệu thật cần kiểm tra cả phạm vi khóa như SourceSystem, StoreID hoặc OrderID nếu mã chỉ duy nhất trong từng hệ thống.

### 9.3. Dòng trống và giá trị không được ánh xạ

Một danh sách UNIQUE từ giao dịch chỉ phản ánh giá trị có trong dữ liệu. Nếu Category bị trống hoặc ghi sai tên, danh mục động có thể xuất hiện dòng trống hoặc hai nhóm trông giống nhau.

Trước khi tạo danh sách, xác định:

- Trường nào bắt buộc có giá trị.
- Mã nào được phép tồn tại trong danh mục.
- Có cần mapping tên hiển thị về mã chuẩn hay không.
- Dòng thiếu mã có được giữ ở bảng ngoại lệ hay phải chặn phát hành.

Không dùng UNIQUE để âm thầm loại lỗi danh mục khỏi nguồn rồi kết luận dữ liệu sạch.

## 10. Dùng danh sách động trong dashboard Google Sheets

Một dashboard đơn giản có thể dùng các vùng đầu ra từ FILTER, SORT, UNIQUE để trình bày giao dịch, nhóm hàng và chi nhánh theo kỳ.

### 10.1. Bố cục gợi ý

~~~text
Raw_Sales
  A:F = dữ liệu nhận, giữ nguyên và có kiểm soát

Analysis
  B2 = Ngày bắt đầu
  C2 = Ngày kết thúc
  B3 = Chi nhánh (Tất cả / CN01 / CN02 / CN03)

  A6:F6 = tiêu đề bảng giao dịch
  A7 = FILTER + SORT: chi tiết PAID theo tham số

  H2:H = UNIQUE + SORT: danh sách Category
  I2:I = tổng PAID theo Category

  K2:K = UNIQUE + SORT: danh sách StoreID
  L2:L = tổng PAID theo StoreID

Dashboard
  KPI tổng PAID
  Biểu đồ theo Category và StoreID
  Bảng ngoại lệ và metadata
~~~

Các vùng đầu ra mảng cần có khoảng trống đủ rộng để mở rộng. Không đặt ghi chú, công thức độc lập hoặc dữ liệu nhập tay vào các ô dự kiến thuộc vùng tràn.

### 10.2. Danh sách chi nhánh làm nguồn cho dropdown

Tại một vùng phụ, ví dụ **K2**, tạo danh sách:

~~~gs
=SORT(UNIQUE(FILTER(Raw_Sales!C2:C,Raw_Sales!C2:C<>"")),1,TRUE)
~~~

Danh sách có CN01, CN02, CN03. Có thể cấu hình **Data → Data validation** cho ô B3 để lấy danh sách từ vùng K2:K; thêm mục **Tất cả** bằng một ô riêng trong danh sách trợ giúp nếu cần.

Nếu dùng danh mục cửa hàng chính thức, hãy lấy danh sách từ **bảng master** thay vì giao dịch. Một chi nhánh chưa phát sinh bán trong kỳ vẫn có thể phải xuất hiện trên dashboard để người quản lý nhận biết không có dữ liệu.

### 10.3. Bảng tổng theo danh mục và biểu đồ

Với danh sách Category ở H2:H4, công thức I2 theo từng hàng:

~~~gs
=SUMIFS(
  Raw_Sales!E:E,
  Raw_Sales!D:D,H2,
  Raw_Sales!F:F,"PAID",
  Raw_Sales!B:B,">="&$B$2,
  Raw_Sales!B:B,"<"&($C$2+1)
)
~~~

Sao chép xuống theo số danh mục hiện có. Với bộ mẫu đầy đủ, tổng theo nhóm là:

- Gia dụng: **720.000 VND**.
- Phụ kiện: **420.000 VND**.
- Thời trang: **550.000 VND**.

Chọn vùng H1:I4 rồi dùng **Insert → Chart**. Một biểu đồ cột hoặc thanh ngang phù hợp để so sánh ba nhóm. Tiêu đề nên ghi rõ **“Doanh thu PAID theo nhóm hàng · 01–07/11/2026 · VND”**. Trục tiền nên bắt đầu từ 0 khi so độ lớn; không để màu hoặc nhãn làm người xem hiểu nhầm đây là tỷ trọng nếu đang hiển thị số tiền tuyệt đối.

Nếu Category mới được thêm, danh sách UNIQUE có thể mở rộng. Kiểm tra lại **data range của biểu đồ** để chắc chắn hàng mới được đưa vào; không giả định mọi cấu hình biểu đồ tự mở rộng đúng với mọi vùng tràn.

### 10.4. Bộ lọc trực quan và công thức có tham số

Google Sheets có **slicer** cho một số bảng, Pivot Table và biểu đồ. Slicer không nhất thiết điều khiển các công thức FILTER độc lập trên mọi sheet. Nếu bảng chi tiết được tạo bởi công thức, cách rõ ràng là để công thức đọc trực tiếp các ô tham số B2, C2, B3 như mục 6.2.

Trên dashboard, ghi rõ:

- Bộ lọc nào điều khiển bảng chi tiết.
- Biểu đồ nào dùng dữ liệu từ vùng tổng hợp.
- KPI nào là tổng toàn chuỗi, KPI nào theo chi nhánh đang chọn.
- Thời gian và phạm vi đang được xem.

Không để người dùng nghĩ slicer đã lọc toàn bộ trang khi thực tế nó chỉ tác động lên một số biểu đồ/Pivot.

### 10.5. Tổng KPI và trạng thái không có dữ liệu

Tổng doanh thu PAID trong kỳ có thể dùng SUMIFS:

~~~gs
=SUMIFS(
  Raw_Sales!E:E,
  Raw_Sales!F:F,"PAID",
  Raw_Sales!B:B,">="&$B$2,
  Raw_Sales!B:B,"<"&($C$2+1)
)
~~~

Nếu muốn phân biệt kỳ không có giao dịch với doanh thu thực bằng 0, kiểm tra số dòng trước:

~~~gs
=IF(
  COUNTIFS(
    Raw_Sales!F:F,"PAID",
    Raw_Sales!B:B,">="&$B$2,
    Raw_Sales!B:B,"<"&($C$2+1)
  )=0,
  "Không có giao dịch",
  SUMIFS(
    Raw_Sales!E:E,
    Raw_Sales!F:F,"PAID",
    Raw_Sales!B:B,">="&$B$2,
    Raw_Sales!B:B,"<"&($C$2+1)
  )
)
~~~

Nếu nguồn chưa được xác nhận đầy đủ cho kỳ, trạng thái nên là **Chưa đủ dữ liệu** chứ không phải “Không có giao dịch”. Hai trạng thái này cần một trường kiểm tra coverage hoặc xác nhận nguồn riêng.

## 11. Cập nhật nguồn và kiểm toán kết quả động

### 11.1. Tự mở rộng không đồng nghĩa tự xác minh

Khi thêm dòng mới vào Raw_Sales, công thức FILTER/UNIQUE/SORT có thể tự tính lại. Điều đó chỉ chứng minh công thức nhìn thấy dữ liệu mới trong phạm vi tham chiếu; nó không chứng minh:

- File nguồn mới đã được tải đầy đủ.
- Tất cả chi nhánh đã gửi dữ liệu.
- Trạng thái giao dịch được chuẩn hóa.
- Khoản hoàn/hủy đã được cập nhật.
- Kỳ báo cáo đã chốt.
- Dashboard và biểu đồ đang dùng cùng một phạm vi.

Nếu dữ liệu được nhập từ một nguồn ngoài, hãy ghi **source file/version, thời điểm nguồn bao phủ, lần nạp thành công và số dòng**. Nếu sử dụng IMPORTRANGE hoặc kết nối ngoài, kiểm tra quyền truy cập, URL, dải nguồn và độ mới của dữ liệu được nhập; không lấy thời điểm mở Google Sheets làm bằng chứng dữ liệu vừa được cập nhật.

### 11.2. Kiểm thử thêm một giao dịch

Giả sử nguồn bổ sung một dòng PAID hợp lệ:

| SaleID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| S013 | 07/11/2026 | CN03 | Gia dụng | 50.000 | PAID |

Nếu dòng mới được thêm đúng vào Raw_Sales và mọi kiểm tra nguồn đạt:

| Chỉ tiêu | Trước S013 | Sau S013 |
|---|---:|---:|
| Dòng nguồn | 12 | **13** |
| PAID | 11 | **12** |
| CANCELLED | 1 | **1** |
| Tổng tiền mọi trạng thái | 1.770.000 | **1.820.000 VND** |
| Tổng doanh thu PAID | 1.690.000 | **1.740.000 VND** |
| CN03 PAID | 570.000 | **620.000 VND** |
| Gia dụng PAID | 720.000 | **770.000 VND** |

Danh sách Category duy nhất vẫn gồm **Gia dụng, Phụ kiện, Thời trang** vì S013 thuộc nhóm đã có. Danh sách chi nhánh vẫn gồm ba chi nhánh. Bảng chi tiết PAID tăng thêm một dòng và tổng tiền tăng **50.000 VND**.

Nếu công thức ở Analysis không đổi, kiểm tra:

1. Dòng S013 có thực sự nằm trong Raw_Sales không?
2. SaleID có bị trống hoặc lỗi kiểu không?
3. Công thức có dùng vùng mở rộng đủ hàng và cùng kích thước điều kiện không?
4. Status có đúng chính tả PAID không?
5. Ngày và số tiền có đúng kiểu không?
6. Ô nào đang chặn vùng kết quả mở rộng?
7. Biểu đồ có bao gồm vùng đầu ra mới không?

### 11.3. Kiểm tra tính nhất quán giữa các cách tổng hợp

Sau khi thêm S013, các phép tính phải cùng cho tổng PAID **1.740.000 VND**:

- Tổng theo chi nhánh: CN01 **540.000**, CN02 **580.000**, CN03 **620.000**.
- Tổng theo Category: Gia dụng **770.000**, Phụ kiện **420.000**, Thời trang **550.000**.
- Tổng theo ngày: 01/11 **320.000**, 02/11 **270.000**, 03/11 **250.000**, 04/11 **160.000**, 05/11 **250.000**, 06/11 **340.000**, 07/11 **150.000 VND**.

Nếu một cách phân nhóm không bằng grand total, kiểm tra điều kiện FILTER/SUMIFS, giá trị trống, mã chưa ánh xạ và dữ liệu bị nhân hoặc bỏ. Không sửa số trên Dashboard để làm hai tổng trông bằng nhau.

### 11.4. Bảo vệ nguồn và vùng công thức

- Giới hạn quyền chỉnh sửa Raw_Sales cho người có trách nhiệm nhập dữ liệu.
- Đánh dấu vùng công thức FILTER/SORT/UNIQUE là vùng đầu ra, tránh nhập tay.
- Dùng protected ranges nếu cần giảm sửa nhầm; đây không thay thế quyền truy cập và quản trị dữ liệu.
- Ghi phiên bản định nghĩa KPI, nguồn và kỳ được công bố.
- Khi sửa dữ liệu nguồn đã phát hành, lưu dấu vết và đánh giá có cần phát hành lại báo cáo không.

## 12. Khác biệt locale và giới hạn hiệu năng

### 12.1. Dấu phân cách công thức

Các công thức trong bài dùng dấu phẩy để ngăn cách đối số. Tùy locale của bảng tính, Google Sheets có thể yêu cầu **dấu chấm phẩy**. Hãy giữ nguyên logic và đổi dấu phân cách theo thiết lập vùng; không thay dấu phân cách hàng nghìn trong số hiển thị thành dấu thập phân của giá trị số.

Tên hàm có thể được hiển thị theo thiết lập ngôn ngữ của bảng tính. Nếu người dùng nhập công thức bằng tên hàm tiếng Anh mà môi trường yêu cầu tên khác, kiểm tra tùy chọn tên hàm trong spreadsheet settings.

### 12.2. Phạm vi mở và hiệu năng

Tham chiếu A2:F tiện cho dữ liệu tăng thêm nhưng nhiều công thức trên toàn cột có thể làm bảng tính chậm khi có hàng trăm nghìn dòng. Nên:

- Giữ nguồn ở các tab rõ ràng và tránh nhiều công thức quét lặp cùng một vùng.
- Chỉ trả các cột cần thiết.
- Lọc theo kỳ sớm nếu nghiệp vụ cho phép.
- Dùng QUERY, Pivot Table hoặc bảng tổng hợp khi cần nhóm nhiều chiều thường xuyên.
- Cân nhắc BigQuery/warehouse hoặc công cụ BI khi dữ liệu vượt khả năng vận hành của một spreadsheet.

FILTER/SORT/UNIQUE phù hợp cho danh sách và bảng phân tích linh hoạt. Chúng không thay thế data warehouse, quản trị quyền, lịch sử dữ liệu hay định nghĩa KPI tập trung.

## 13. Quy trình triển khai một bảng phân tích tự cập nhật

Có thể áp dụng quy trình sau cho báo cáo bán hàng theo ngày hoặc theo chi nhánh:

1. **Chốt câu hỏi:** cần xem giao dịch PAID, danh sách nhóm hàng hay Top giao dịch?
2. **Xác định grain:** một dòng là giao dịch, dòng sản phẩm, đơn hàng hay sự kiện hoàn?
3. **Chuẩn bị nguồn:** giữ cột khóa, ngày, mã, tiền và trạng thái; kiểm tra kiểu dữ liệu.
4. **Xác định điều kiện:** kỳ, chi nhánh, trạng thái và trường bắt buộc.
5. **Dùng FILTER:** lấy đúng tập bản ghi; kiểm tra số dòng.
6. **Dùng UNIQUE:** tạo danh sách cửa hàng/nhóm/mã trong phạm vi; loại dòng trống nếu cần.
7. **Dùng SORT:** chọn thứ tự chính và tiêu chí phụ để kết quả ổn định.
8. **Tổng hợp:** dùng SUMIFS, QUERY hoặc Pivot Table theo đúng grain.
9. **Đối soát:** so tổng theo chi nhánh, nhóm hàng, ngày và grand total.
10. **Thử dữ liệu mới:** thêm một dòng hợp lệ, một dòng CANCELLED và một mã chưa ánh xạ trong môi trường thử.
11. **Kiểm tra dashboard:** vùng mảng có chỗ mở rộng, biểu đồ có đúng vùng dữ liệu, nhãn ghi đúng kỳ và đơn vị.
12. **Phát hành:** ghi nguồn, mốc bao phủ, lần cập nhật thành công, trạng thái chất lượng và phiên bản báo cáo.

### Checklist trước khi chia sẻ

| Hạng mục | Câu hỏi kiểm tra | Kết quả mong đợi trong bài |
|---|---|---|
| Grain | Một dòng là gì? | Một giao dịch, SaleID duy nhất |
| Trạng thái | Có loại CANCELLED không? | S006 bị loại khỏi doanh thu PAID |
| Kiểu dữ liệu | Ngày/tiền có đúng kiểu? | Date và Number thật |
| FILTER | Các điều kiện có cùng kích thước? | Cùng bắt đầu ở hàng 2 |
| UNIQUE | Đang loại trùng theo trường nào? | Category/StoreID, không nhầm với SaleID |
| SORT | sort_column tính từ vùng nào? | Từ mảng truyền vào SORT |
| Mảng kết quả | Có ô nào chắn vùng mở rộng? | Không có ô cản |
| Không có dữ liệu | Có trạng thái dễ hiểu? | IFNA/kiểm tra số dòng |
| Tổng theo chiều | Các nhóm có cộng đúng? | **1.690.000 VND** trước S013 |
| Dòng mới | Công thức có thấy dòng mới? | S013 được đưa vào sau khi nạp |
| Biểu đồ | Phạm vi chart có cập nhật? | Có cả danh mục mới nếu phát sinh |
| Metadata | Kỳ, đơn vị, nguồn và refresh? | Hiển thị rõ và có bằng chứng |

## 14. Bài tập thực hành

Dùng dữ liệu ở mục 2. Các bài độc lập, trừ khi đề bài nói rõ đang sử dụng tình huống bổ sung S013 ở mục 11.

### Bài 1 — Lọc giao dịch PAID

1. Viết công thức FILTER trả về toàn bộ giao dịch PAID.
2. Có bao nhiêu dòng kết quả?
3. Tổng AmountVND của tập này là bao nhiêu?
4. Vì sao không xóa dòng CANCELLED khỏi Raw_Sales?

### Bài 2 — Lọc nhiều điều kiện và ngày

Tạo bảng giao dịch PAID tại CN02 từ ngày 02/11 đến hết ngày 06/11/2026.

1. Viết công thức FILTER với Status, StoreID và khoảng ngày.
2. Liệt kê SaleID trong kết quả.
3. Tính tổng AmountVND.
4. Giải thích vì sao điều kiện ngày kết thúc dùng nhỏ hơn 07/11 thay vì nhỏ hơn hoặc bằng 06/11.

### Bài 3 — Điều kiện OR

Lọc các giao dịch PAID của CN01 hoặc CN03.

1. Viết công thức FILTER kết hợp hai điều kiện chi nhánh bằng phép cộng.
2. Tổng doanh thu của hai chi nhánh là bao nhiêu?
3. Nếu chỉ dùng hai điều kiện FILTER riêng biệt, kết quả sẽ mang nghĩa AND hay OR?

### Bài 4 — Sắp xếp bảng chi tiết

1. Viết công thức SORT(FILTER(...)) để sắp xếp giao dịch PAID theo AmountVND giảm dần.
2. Nêu bốn giao dịch có số tiền cao nhất.
3. Thêm tiêu chí phụ BusinessDate tăng dần và SaleID tăng dần. Vì sao thứ tự phụ có ích?

### Bài 5 — Danh mục duy nhất

1. Viết công thức tạo danh sách Category chỉ từ giao dịch PAID, loại ô trống và sắp xếp tăng dần.
2. Kết quả gồm những nhóm nào?
3. Viết công thức tạo danh sách StoreID duy nhất.
4. Giải thích khác biệt giữa UNIQUE mặc định và exactly_once = TRUE.

### Bài 6 — Bảng phân tích theo tham số

Trên Analysis, B2 = 01/11/2026, C2 = 07/11/2026, B3 = CN02.

1. Viết công thức FILTER + SORT trả bảng chi tiết PAID theo tham số.
2. Kết quả có bao nhiêu dòng và tổng tiền là bao nhiêu?
3. Đổi B3 thành Tất cả. Kết quả thay đổi thế nào?
4. Nếu đổi B3 thành CN99, cần hiển thị điều gì?

### Bài 7 — Kiểm tra khóa và dữ liệu trùng

1. Viết công thức COUNTIF kiểm tra SaleID tại A2 có xuất hiện nhiều hơn một lần.
2. Viết công thức đếm số SaleID PAID phân biệt.
3. Vì sao UNIQUE trên toàn bộ A:F không tương đương với kiểm tra SaleID duy nhất?
4. Nếu hai dòng có cùng SaleID nhưng số tiền khác nhau, nên làm gì trước khi xóa?

### Bài 8 — Tạo bảng tổng hợp theo Category

1. Dùng danh sách UNIQUE tại H2:H để lập tổng doanh thu PAID theo Category bằng SUMIFS.
2. Tính tổng của ba nhóm.
3. Nếu một nhóm mới được thêm, điều gì cần làm để công thức tổng và biểu đồ cũng nhận nhóm đó?
4. Khi nào nên dùng QUERY hoặc Pivot Table thay cho nhiều công thức riêng?

### Bài 9 — Kiểm thử thêm S013

Thêm giao dịch PAID ngày 07/11/2026 tại CN03, Gia dụng, 50.000 VND.

1. Tính lại tổng PAID.
2. Tính lại doanh thu CN03 và nhóm Gia dụng.
3. Danh sách UNIQUE Category có tăng số nhóm không?
4. Vì sao một bảng kết quả FILTER không tăng số dòng nếu dữ liệu mới có Status = CANCELLED?

### Bài 10 — Kiểm tra dashboard và chất lượng

Một dashboard có các vấn đề:

- Bảng chi tiết lọc PAID, bảng tổng hợp không lọc Status.
- Danh sách UNIQUE lấy toàn bộ Category kể cả ô trống.
- Công thức FILTER bị chặn bởi một ghi chú trong vùng kết quả.
- Biểu đồ chỉ tham chiếu ba dòng danh mục cố định.
- Người dùng hiểu thời điểm mở file là lúc nguồn đã cập nhật.

Hãy nêu ít nhất năm lỗi, rủi ro và cách sửa trước khi chia sẻ báo cáo.

## 15. Gợi ý tự đối chiếu

### Bài 1

Công thức:

~~~gs
=FILTER(Raw_Sales!A2:F,Raw_Sales!F2:F="PAID")
~~~

Kết quả **11 dòng**, tổng **1.690.000 VND**. Giữ S006 trong Raw để bảo toàn lịch sử và có thể giải thích chênh giữa tổng mọi trạng thái **1.770.000** với tổng PAID.

### Bài 2

Công thức:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!F2:F="PAID",
  Raw_Sales!C2:C="CN02",
  Raw_Sales!B2:B>=DATE(2026,11,2),
  Raw_Sales!B2:B<DATE(2026,11,7)
)
~~~

Kết quả là **S004, S007, S010**, tổng **380.000 VND**. Điều kiện nhỏ hơn 07/11 giúp bao gồm trọn ngày 06/11 khi dữ liệu có thời gian.

### Bài 3

Công thức:

~~~gs
=FILTER(
  Raw_Sales!A2:F,
  Raw_Sales!F2:F="PAID",
  ((Raw_Sales!C2:C="CN01")+(Raw_Sales!C2:C="CN03"))>0
)
~~~

CN01 + CN03 = **540.000 + 570.000 = 1.110.000 VND**. Hai điều kiện riêng của FILTER kết hợp AND; dùng phép cộng Boolean để tạo OR.

### Bài 4

Công thức:

~~~gs
=SORT(
  FILTER(Raw_Sales!A2:F,Raw_Sales!F2:F="PAID"),
  5,FALSE,
  2,TRUE,
  1,TRUE
)
~~~

Bốn giao dịch đầu: **S005 250.000**, **S011 210.000**, **S002 200.000**, **S003 180.000 VND**. Tiêu chí phụ giúp thứ tự ổn định khi các giao dịch có cùng số tiền.

### Bài 5

Công thức:

~~~gs
=SORT(
  UNIQUE(
    FILTER(
      Raw_Sales!D2:D,
      Raw_Sales!F2:F="PAID",
      Raw_Sales!D2:D<>""
    )
  ),
  1,TRUE
)
~~~

Danh mục: **Gia dụng, Phụ kiện, Thời trang**. Danh sách StoreID: **CN01, CN02, CN03**. UNIQUE mặc định loại các bản sao và giữ một giá trị đại diện; exactly_once = TRUE chỉ giữ giá trị xuất hiện đúng một lần.

### Bài 6

Dùng công thức ở mục 6.2. Với CN02, có **4 dòng** và **580.000 VND** cho toàn kỳ 01–07/11. Với Tất cả, có **11 dòng** và **1.690.000 VND**. Với CN99, FILTER không có kết quả; dùng IFNA để hiện **“Không có giao dịch phù hợp”**.

### Bài 7

Công thức kiểm tra:

~~~gs
=COUNTIF(Raw_Sales!A$2:A,A2)>1
~~~

Đếm SaleID PAID phân biệt:

~~~gs
=COUNTA(
  UNIQUE(
    FILTER(
      Raw_Sales!A2:A,
      Raw_Sales!F2:F="PAID",
      Raw_Sales!A2:A<>""
    )
  )
)
~~~

Kết quả **11**. UNIQUE toàn A:F chỉ loại các hàng giống hoàn toàn; hai dòng cùng SaleID nhưng khác tiền hoặc ngày vẫn là hai hàng khác nhau. Cần điều tra khóa, nguồn và batch nạp trước khi loại.

### Bài 8

Dùng SUMIFS tại I2 theo H2 và sao chép xuống các dòng danh mục. Kết quả: Gia dụng **720.000**, Phụ kiện **420.000**, Thời trang **550.000 VND**; tổng **1.690.000 VND**. Khi danh mục tăng, mở rộng công thức tổng hoặc dùng MAP/LAMBDA đã kiểm tra, đồng thời kiểm tra chart range. QUERY/Pivot phù hợp khi cần nhiều chiều, nhiều chỉ số hoặc dữ liệu lớn.

### Bài 9

Sau S013:

- Tổng PAID = **1.740.000 VND**.
- CN03 = **620.000 VND**.
- Gia dụng = **770.000 VND**.
- Danh sách Category vẫn có **3 nhóm** vì S013 thuộc nhóm Gia dụng đã tồn tại.
- Nếu dòng mới là CANCELLED, nó không thỏa điều kiện Status = PAID nên không xuất hiện trong bảng chi tiết PAID và không làm tổng PAID tăng.

### Bài 10

- Hai bảng dùng Status khác nhau nên không thể đối soát cùng một grand total; thống nhất điều kiện PAID.
- Danh mục có ô trống; thêm điều kiện Category khác rỗng.
- Vùng tràn bị chặn; chuyển ghi chú hoặc công thức sang vùng khác sau khi xác minh dữ liệu.
- Biểu đồ có phạm vi cố định; mở rộng data range hoặc dùng vùng tổng hợp có quản lý và kiểm tra sau khi danh mục tăng.
- Thời điểm mở file không chứng minh nguồn đã cập nhật; dùng mốc coverage, lần nạp thành công và metadata từ nguồn.

**Ghi nhớ:** Kết hợp **FILTER → UNIQUE → SORT** giúp Google Sheets tạo bảng phân tích tự cập nhật theo đúng trạng thái, kỳ và chi nhánh. FILTER xác định tập bản ghi; UNIQUE tạo danh mục không trùng; SORT làm thứ tự rõ ràng. Để báo cáo BI đáng tin, phải xác định đúng grain, chuẩn hóa mã/ngày/tiền, xử lý trường hợp không có kết quả, dành vùng mở rộng cho mảng và đối soát số dòng cùng tổng tiền trước khi dùng kết quả cho dashboard hoặc quyết định kinh doanh.







