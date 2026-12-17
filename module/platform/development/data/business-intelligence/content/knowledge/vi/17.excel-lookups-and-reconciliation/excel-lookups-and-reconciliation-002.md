# Tìm tên và giá sản phẩm bằng XLOOKUP với điều kiện khớp chính xác

Một nhân viên lập báo giá trong Excel thường nhận **mã sản phẩm (SKU)** từ danh sách yêu cầu, rồi cần điền **tên sản phẩm** và **đơn giá** từ danh mục được quản lý chung. Nếu nhập tay từng tên và giá, hai dòng cùng SKU có thể xuất hiện với hai cách viết hoặc hai mức giá khác nhau. Nếu dùng công thức tra cứu với điều kiện gần đúng, hệ thống có thể trả **một sản phẩm khác mã** nhưng vẫn tính ra số tiền trông hợp lý. Đây là rủi ro thực tế đối với báo cáo Business Intelligence (BI).

Hàm **XLOOKUP** cho phép tra một mã trong một cột rồi lấy giá trị ở cột khác. Với **khớp chính xác (*exact match*, match_mode = 0)**, một mã được yêu cầu chỉ hợp lệ khi tìm thấy mã tương ứng trong danh mục. Điều này đặc biệt quan trọng với SKU, mã khách hàng, mã đơn hoặc mã chi nhánh: **P002 và P020 không phải hai cách viết của cùng sản phẩm**.

Bài thuộc chương **Tra cứu và đối chiếu Excel**, trong module **BUSINESS_INTELLIGENCE** — xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**. Bài dùng một ví dụ tự chứa về **danh mục sản phẩm và dòng yêu cầu báo giá**, không giả định giá tham chiếu là doanh thu đã thực hiện.

**Phạm vi dữ liệu:** mọi mã, giá, số lượng, ngày và kết quả trong bài là **giả định học tập**; không phải dữ liệu hay chính sách giá của một doanh nghiệp thực.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Hiểu cú pháp **XLOOKUP**, ý nghĩa của **lookup_value, lookup_array, return_array, if_not_found và match_mode**.
2. Tra **tên** và **đơn giá** bằng **khớp chính xác (0)** từ một danh mục được tổ chức bằng **Excel Table**.
3. Phân biệt mã tìm thấy, mã không tồn tại, mã rỗng, **giá bằng 0 hợp lệ** và mã trùng trong danh mục.
4. Đảm bảo **SKU là khóa tra cứu phù hợp**, các cột cùng chiều dài, kiểu mã nhất quán và không vô tình đổi kết quả khi sắp xếp dữ liệu.
5. Tính tiền theo số lượng chỉ khi giá và đầu vào đã được xác minh; đối soát số dòng, số dòng hợp lệ và tổng tiền.
6. Áp dụng kiểm soát nhập liệu, xử lý lỗi, quản lý phiên bản bảng giá và vận hành cập nhật trên Excel và các công cụ BI khác.

## 1. Tại sao phải tìm bằng mã thay vì tên sản phẩm?

### 1.1. Tên hiển thị không phải khóa đáng tin cậy

Một sản phẩm có thể được viết là **“Bình giữ nhiệt”**, **“Bình giữ nhiệt 500 ml”** hoặc được đổi tên sau một đợt làm mới bao bì. Ngược lại, nhiều sản phẩm khác nhau có thể cùng tên ngắn **“Áo thun”**. Tra bằng tên dễ dẫn đến sai dòng hoặc không tìm thấy vì khác dấu, khoảng trắng hay cách viết.

**SKU** là khóa nghiệp vụ thích hợp hơn nếu hệ thống đã bảo đảm:

- Mỗi SKU xác định **một sản phẩm hoặc biến thể bán cụ thể** trong phạm vi danh mục.
- Cùng một SKU không được dùng cho hai sản phẩm còn hiệu lực trong cùng phạm vi.
- Mã được lưu nhất quán, không tự mất số 0 ở đầu hoặc bị ép kiểu.
- Khi nhiều hệ thống dùng mã có thể trùng nhau, khóa phải bao gồm **mã hệ thống nguồn + SKU**, hoặc một mã hợp nhất có quản trị.

**XLOOKUP giúp tìm đúng dòng theo khóa đã chọn; nó không tự xác nhận khóa nguồn có duy nhất hay đúng nghĩa nghiệp vụ.**

### 1.2. Khớp chính xác khác khớp gần đúng

| Yêu cầu | Cách tra cứu phù hợp | Vì sao |
|---|---|---|
| Tìm đúng SKU **P002** | XLOOKUP với **match_mode = 0** | Không nhận SKU gần giống |
| Tìm đúng Customer ID hoặc Order ID | Khớp chính xác theo khóa đã chuẩn hóa | Tránh gắn sai khách/giao dịch |
| Chọn bậc giá theo một ngưỡng số | Có thể là bài toán gần đúng, **nếu** quy tắc bậc giá đã định nghĩa | Đây là bài toán khác tra mã SKU |
| Tìm tên có chứa một từ | Có thể cần tìm kiếm văn bản/wildcard theo nhu cầu khám phá | Không thay thế tra khóa chính xác |

Một phép “gần đúng” có thể là đúng trong bảng bậc thuế/chiết khấu, nhưng **không nên được dùng để tự đoán mã hàng chưa có trong danh mục**.

## 2. Cú pháp XLOOKUP và sáu đối số

Cú pháp tổng quát trong các phiên bản Excel có hỗ trợ hàm này:

~~~excel
=XLOOKUP(lookup_value,lookup_array,return_array,[if_not_found],[match_mode],[search_mode])
~~~

| Đối số | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| **lookup_value** | Giá trị muốn tìm | SKU **P002** ở dòng báo giá |
| **lookup_array** | Dãy để tìm khóa | **tblProducts[SKU]** |
| **return_array** | Dãy chứa giá trị trả về theo vị trí tương ứng | **tblProducts[ProductName]** hoặc **tblProducts[UnitPriceVND]** |
| **if_not_found** *(tùy chọn)* | Giá trị trả khi không tìm thấy mã | “KHÔNG TÌM THẤY” hoặc **NA()** |
| **match_mode** *(tùy chọn)* | **0 = khớp chính xác**; các chế độ khác phục vụ gần đúng/wildcard | **0** |
| **search_mode** *(tùy chọn)* | Hướng tìm kiếm; mặc định từ đầu đến cuối | Để trống, tương đương **1** |

Trong XLOOKUP, **match_mode mặc định là khớp chính xác (0)**. Tuy nhiên nên ghi rõ **0** trong tài liệu và công thức giảng dạy để người đọc dễ kiểm tra chủ đích.

Ví dụ:

~~~excel
=XLOOKUP("P002",tblProducts[SKU],tblProducts[ProductName],"KHÔNG TÌM THẤY",0)
~~~

**Kết quả:** **Bình giữ nhiệt**, nếu danh mục chứa đúng SKU P002 như bộ mẫu ở phần 3.

### 2.1. Nguyên tắc “cùng vị trí tương ứng”

Nếu P002 nằm ở **dòng dữ liệu thứ hai** của **tblProducts[SKU]**, XLOOKUP sẽ trả phần tử thứ hai của **tblProducts[ProductName]**. Vì vậy:

- **lookup_array** và **return_array** phải có kích thước/chiều phù hợp.
- Cả hai phải tham chiếu **cùng danh mục và cùng thứ tự bản ghi**; không được lấy mã của bảng A rồi lấy giá đã sắp xếp độc lập ở bảng B.
- Không dùng một danh sách SKU đã loại trùng và một danh sách giá chưa loại trùng nếu chúng không còn ánh xạ một-một.

Trong Excel Table, các cột của cùng một Table đi theo **cùng hàng dữ liệu**, giúp giảm rủi ro lệch vị trí khi sắp xếp toàn Table.

### 2.2. Chế độ tìm kiếm không thay cho kiểm tra khóa trùng

Với **search_mode** để trống, XLOOKUP thường trả **lần khớp đầu tiên** từ trên xuống. Có thể chọn tìm từ dưới lên ở một số trường hợp, nhưng **chọn bản đầu/bản cuối không chứng minh dữ liệu đúng** khi một SKU xuất hiện hai lần với hai mức giá.

Nếu danh mục phải có **một dòng/SKU**, cách đúng là **báo lỗi trùng và làm sạch dữ liệu**, không đổi search_mode để che lỗi.

### 2.3. Không nhầm exact match với phân biệt chữ hoa/thường

Tra cứu văn bản bằng XLOOKUP thông thường **không phân biệt chữ hoa và chữ thường**. Vì vậy **P002** và **p002** thường được coi là cùng mã khi tra. Đây là **khớp chính xác theo quy tắc so khớp của hàm**, không phải phép so sánh phân biệt kiểu chữ tuyệt đối.

Nếu hệ thống nguồn coi **P002** khác **p002**, cần thiết kế cơ chế so sánh/khóa phù hợp, không chỉ đặt **match_mode = 0** rồi cho rằng hai mã sẽ được tách biệt. Trong bài, quy ước mã SKU được **viết hoa** và không có cặp chỉ khác chữ hoa/thường.

### 2.4. Hỗ trợ phiên bản và cú pháp địa phương

XLOOKUP có trên các phiên bản Excel mới có hỗ trợ hàm; **một số bản Excel đời cũ không có XLOOKUP**. Nếu mở workbook và gặp **#NAME?**, hãy kiểm tra phiên bản/phần mềm trước khi sửa logic tra cứu. Có thể cần dùng **INDEX/MATCH** hoặc phiên bản Excel hỗ trợ XLOOKUP, nhưng vẫn giữ điều kiện khớp chính xác.

Trong ví dụ, các đối số cách nhau bằng **dấu phẩy (,)**. Một số thiết lập ngôn ngữ dùng **dấu chấm phẩy (;)**; cần thay dấu phân cách theo Excel đang chạy. Định dạng dấu hàng nghìn và dấu thập phân cũng phải nhất quán với locale của workbook.

## 3. Tạo danh mục sản phẩm làm nguồn tra cứu

### 3.1. Grain và thời điểm của giá

Dùng sheet **Products** với **một dòng cho một SKU** tại **bản danh mục giá tham chiếu ngày 15/11/2026, 09:00 UTC+07**. Đơn vị giá là **VND/đơn vị hàng**. Trong bộ mẫu không có SKU trùng và không có mã từ nhiều hệ thống nguồn.

| SKU | ProductName | Category | UnitPriceVND |
|---|---|---|---:|
| **P001** | Áo thun cơ bản | Trang phục | **180.000** |
| **P002** | Bình giữ nhiệt | Phụ kiện | **250.000** |
| **P003** | Sổ tay | Văn phòng phẩm | **60.000** |
| **P004** | Túi vải | Phụ kiện | **90.000** |
| **P005** | Mẫu thử tặng kèm | Khuyến mại | **0** |
| **P006** | Bút bi | Văn phòng phẩm | **15.000** |

Giá **P005 = 0 VND** là **giá hợp lệ theo giả định bài**, không phải lỗi “không tìm thấy”. Cần giữ sự khác biệt giữa **0**, **rỗng** và **#N/A**.

Danh mục này phản ánh **giá tham chiếu tại một thời điểm**, không chứng minh đó là giá khách đã trả ở một giao dịch lịch sử. Nếu sản phẩm được bán với khuyến mại riêng, thuế, hoàn tiền hoặc giá thay đổi, không dùng giá hiện hành từ danh mục để tự tái dựng doanh thu đã ghi nhận.

### 3.2. Tạo Excel Table

1. Nhập bốn tiêu đề **SKU, ProductName, Category, UnitPriceVND** vào A1:D1 của sheet **Products**.
2. Nhập sáu sản phẩm vào A2:D7, kiểm tra cột giá lưu là **số** chứ không phải chuỗi như “250.000 VND”.
3. Chọn A1:D7, nhấn **Ctrl + T** hoặc **Insert → Table**, đánh dấu **My table has headers**.
4. Trong **Table Design**, đặt tên **tblProducts**.
5. Định dạng UnitPriceVND có dấu phân cách hàng nghìn nếu cần, nhưng giữ dữ liệu gốc là **number**.
6. Kiểm tra trong cột SKU có **sáu mã duy nhất**, không rỗng. Nếu thêm sản phẩm sau này, nhập **bên trong Table** hoặc ngay dưới để Table mở rộng đúng.

Từ đây, **tblProducts[SKU]** luôn đề cập tới cột SKU của Table; **tblProducts[ProductName]** và **tblProducts[UnitPriceVND]** là các mảng trả về có cùng số dòng.

### 3.3. Tại sao Excel Table giúp duy trì công thức?

Với tham chiếu cố định, người dùng có thể viết:

~~~excel
=XLOOKUP(B2,$A$2:$A$7,$D$2:$D$7,NA(),0)
~~~

Nhưng khi danh mục bổ sung sản phẩm ở hàng 8, **vùng $A$2:$A$7 và $D$2:$D$7 có thể không bao gồm dòng mới**. Ngoài ra, công thức chỉ đúng nếu A/D là các cột của **cùng danh mục theo vị trí tương ứng**.

Dùng Table giúp tham chiếu theo tên dễ đọc và thường **mở rộng theo số dòng Table**:

~~~excel
=XLOOKUP(B2,tblProducts[SKU],tblProducts[UnitPriceVND],NA(),0)
~~~

Phần này là ví dụ nếu **B2 chứa SKU của dòng yêu cầu**. Ở những phần sau, bài dùng **[@SKU]** khi công thức nằm trong Excel Table yêu cầu báo giá.

## 4. Bộ dòng yêu cầu báo giá để thực hành

Tạo sheet **QuoteLines** với Table tên **tblQuoteLines**. Grain: **một dòng/yêu cầu sản phẩm**; mỗi **LineID** là mã dòng duy nhất trong bộ mẫu. Nguồn chưa xác nhận giao dịch mua, nên số tiền tính ra là **giá trị ước tính theo danh mục tham chiếu**, không phải doanh thu.

Nhập ba cột nguồn đầu tiên:

| LineID | SKU | Qty | ProductName kỳ vọng | UnitPriceVND kỳ vọng | Giá trị dòng kỳ vọng |
|---|---|---:|---|---:|---:|
| **L01** | P001 | **2** | Áo thun cơ bản | 180.000 | **360.000** |
| **L02** | P003 | **3** | Sổ tay | 60.000 | **180.000** |
| **L03** | P002 | **1** | Bình giữ nhiệt | 250.000 | **250.000** |
| **L04** | P005 | **4** | Mẫu thử tặng kèm | **0** | **0** |
| **L05** | P006 | **5** | Bút bi | 15.000 | **75.000** |
| **L06** | **P999** | **2** | **KHÔNG TÌM THẤY** | **#N/A** | **#N/A** |
| **L07** | P004 | **1** | Túi vải | 90.000 | **90.000** |

**P999 không tồn tại trong danh mục**. Đây là một lỗi giả định được đặt có chủ đích để học cách xử lý, **không phải mã cần được đoán gần đúng thành P006 hoặc P004**.

Trong workbook, tạo các cột:

| Tên cột | Vai trò |
|---|---|
| **LineID** | Mã dòng yêu cầu |
| **SKU** | Khóa đầu vào dùng để tra cứu |
| **Qty** | Số lượng yêu cầu |
| **ProductName** | Kết quả XLOOKUP tên |
| **UnitPriceVND** | Kết quả XLOOKUP giá |
| **LookupStatus** | Trạng thái kiểm tra SKU và kiểu giá |
| **EstimatedLineValueVND** | Qty × UnitPriceVND khi hợp lệ |

Trong cột ProductName/UnitPriceVND/LookupStatus/EstimatedLineValueVND, **không gõ cứng các kết quả kỳ vọng** ở bảng trên; hãy nhập các công thức trong các phần tiếp theo.

### 4.1. Tạo Table thứ hai

Nhập bảy tiêu đề trong A1:G1 của **QuoteLines**, nhập L01–L07 vào **A2:C8** và để D2:G8 trống. Chọn A1:G8 rồi **Ctrl + T**, bật headers, đặt tên **tblQuoteLines**. Chỉ sau đó nhập công thức vào các cột D–G để Excel điền thành **calculated columns**.

Nếu ô D2 hoặc E2 chưa tự điền công thức xuống các hàng khác, cần kiểm tùy chọn tự điền calculated column và tính nhất quán của công thức trong cột. Đừng để một vài dòng chứa công thức còn các dòng khác chứa số được gõ tay.

## 5. XLOOKUP tên sản phẩm bằng khớp chính xác

Trong cột **ProductName** của tblQuoteLines, tại ô D2 nhập:

~~~excel
=IF([@SKU]="","",XLOOKUP([@SKU],tblProducts[SKU],tblProducts[ProductName],"KHÔNG TÌM THẤY",0))
~~~

Đọc từ trong ra ngoài:

1. **[@SKU]** là mã sản phẩm trên chính dòng yêu cầu.
2. **tblProducts[SKU]** là cột mã trong danh mục.
3. **tblProducts[ProductName]** là cột tên cùng hàng với mã được tìm.
4. **"KHÔNG TÌM THẤY"** được trả về khi không có SKU trùng khớp.
5. **0** yêu cầu **khớp chính xác**.
6. **IF([@SKU]="","",...)** giúp tránh tra cứu một mã trống; trường hợp rỗng sẽ được cột trạng thái phát hiện riêng.

Trong bảng mẫu:

- L01/P001 → **Áo thun cơ bản**.
- L03/P002 → **Bình giữ nhiệt**.
- L04/P005 → **Mẫu thử tặng kèm**.
- L06/P999 → **KHÔNG TÌM THẤY**.

**Không đổi "KHÔNG TÌM THẤY" thành một tên sản phẩm đoán gần đúng.** Nếu mã đúng nhưng danh mục chưa đồng bộ, cần làm rõ với người sở hữu danh mục.

### 5.1. Có thể tra cứu bằng ô thường

Nếu một SKU được nhập ở ô **B2** ngoài Table, mẫu cơ bản là:

~~~excel
=XLOOKUP(B2,tblProducts[SKU],tblProducts[ProductName],"KHÔNG TÌM THẤY",0)
~~~

Cách này thích hợp cho một ô tìm kiếm tương tác. Còn trong tblQuoteLines, **[@SKU]** thích hợp hơn vì một công thức được áp dụng cho cả cột và dòng mới.

### 5.2. Không dùng wildcard cho bài toán SKU

XLOOKUP có chế độ tìm kiếm wildcard ở **match_mode = 2**, nhưng đây là một bài toán khác. Nếu muốn tìm **P002** theo đúng mã, dùng **0**, không dùng các mẫu như **P0*** để lấy sản phẩm đầu tiên gần giống. Một mẫu khớp nhiều mã có thể trả một tên có vẻ hợp lệ nhưng sai sản phẩm.

## 6. XLOOKUP giá sản phẩm và phân biệt 0 với không tìm thấy

Trong cột **UnitPriceVND**, tại ô E2 nhập:

~~~excel
=IF([@SKU]="",NA(),XLOOKUP([@SKU],tblProducts[SKU],tblProducts[UnitPriceVND],NA(),0))
~~~

Ở đây:

- SKU hợp lệ → trả **giá số**: P002 là **250.000**.
- P005 → trả **0**: đây là giá hợp lệ trong danh mục.
- P999 → trả **#N/A** vì mã không tồn tại.
- SKU rỗng → trả **#N/A** để ngăn báo giá không đầy đủ được coi là đã có giá.

**Vì sao dùng NA() thay vì 0 cho if_not_found?** Nếu điền 0 vào mọi mã không tìm thấy, một báo giá sai có thể được tính thành **món hàng miễn phí**, không còn phân biệt được với P005 có giá 0 thật. Để lỗi tra cứu hiện rõ giúp người lập báo giá phải kiểm tra mã trước khi công bố.

### 6.1. Tại sao không trả chuỗi chữ trong cột giá?

Công thức:

~~~excel
=XLOOKUP([@SKU],tblProducts[SKU],tblProducts[UnitPriceVND],"KHÔNG TÌM THẤY",0)
~~~

là **hợp lệ về cú pháp**, nhưng sẽ làm cột giá lẫn **số và văn bản**. Một số hàm tính tổng có thể bỏ qua văn bản, khiến kết quả trông như đã đủ mà không cảnh báo rõ. Vì thế khi dữ liệu sẽ dùng để **nhân với Qty hoặc SUM**, nên ưu tiên **giá là số hoặc lỗi cần xử lý**, đồng thời có một cột trạng thái bằng chữ thân thiện với người dùng.

Nếu giao diện cần nhãn đẹp hơn, đặt thông báo như **“Chưa xác nhận giá”** ở cột trạng thái hoặc cột hiển thị, **không thay mất dấu hiệu lỗi trong cột số nguồn**.

### 6.2. Định dạng giá hiển thị

Giữ giá ở kiểu **Number**, có thể định dạng hiển thị **#,##0 "VND"** hoặc dùng đơn vị VND trong tiêu đề cột. Các định dạng này không làm thay đổi giá trị số bên trong Excel.

Ví dụ giá **250000** có thể hiển thị **250.000 VND** tùy locale. Nếu nhập trực tiếp văn bản **"250.000 VND"** vào cột UnitPriceVND, phép tính có thể lỗi hoặc yêu cầu chuyển kiểu không mong muốn.

## 7. Kiểm tra SKU duy nhất và trạng thái tra cứu

### 7.1. XLOOKUP chọn bản đầu nếu danh mục trùng

Giả sử người dùng vô tình thêm **P002** lần thứ hai với giá **245.000 VND** vào tblProducts. XLOOKUP mặc định có thể trả **250.000** hoặc **245.000** tùy vị trí bản ghi; sau khi sắp xếp, kết quả có thể đổi. Cả hai đều nguy hiểm nếu hợp đồng danh mục yêu cầu **một SKU một giá tại snapshot**.

Không sửa bằng cách chọn **search_mode = -1** để luôn tìm bản cuối. Phải yêu cầu **danh mục không có khóa trùng** trước khi phát hành bảng giá dùng cho BI.

### 7.2. Kiểm tra khóa trùng tại tblProducts

Thêm cột **SKUCheck** trong tblProducts, nhập công thức calculated column:

~~~excel
=IF([@SKU]="","THIẾU SKU",IF(COUNTIF(tblProducts[SKU],[@SKU])>1,"TRÙNG SKU","OK"))
~~~

Kết quả kỳ vọng của sáu sản phẩm ban đầu: **6 dòng OK**, không có mã trùng hoặc rỗng.

**Lưu ý kỹ thuật:** COUNTIF so sánh văn bản không phân biệt hoa/thường, phù hợp với quy tắc SKU viết hoa của ví dụ. Tuy nhiên các ký tự **\*** và **?** trong tiêu chí COUNTIF có thể được hiểu là wildcard; nếu hệ thống cho phép SKU chứa ký tự đặc biệt, cần chuẩn hóa hoặc dùng cách kiểm khóa phù hợp thay vì giả định COUNTIF luôn là phép so sánh ký tự tuyệt đối. Nếu nhiều hệ nguồn, cần kiểm **khóa ghép SourceSystem + SKU**.

### 7.3. Trạng thái trên từng dòng yêu cầu

Trong cột **LookupStatus** của tblQuoteLines, nhập:

~~~excel
=IF([@SKU]="","THIẾU SKU",
    IF(COUNTIF(tblProducts[SKU],[@SKU])=0,"KHÔNG TÌM THẤY",
        IF(COUNTIF(tblProducts[SKU],[@SKU])>1,"TRÙNG SKU",
            IF(ISNUMBER([@UnitPriceVND]),"OK","GIÁ KHÔNG HỢP LỆ")
        )
    )
)
~~~

Quy tắc theo thứ tự:

- Mã rỗng → **THIẾU SKU**.
- Không có trong danh mục → **KHÔNG TÌM THẤY**.
- Có trên một dòng trong danh mục → **TRÙNG SKU**.
- Có đúng một dòng nhưng giá trả về không phải số → **GIÁ KHÔNG HỢP LỆ**.
- Còn lại → **OK**.

Trong bộ dữ liệu gốc, **L01–L05, L07 = OK**; **L06 = KHÔNG TÌM THẤY**. P005 có giá 0 vẫn **OK** vì ISNUMBER(0) là TRUE.

**LookupStatus không tự kiểm Qty**; số lượng sẽ được kiểm khi tính giá trị dòng ở phần tiếp theo. Cột Status này cũng không thay bước kiểm **giá trị tiền không âm** theo chính sách của danh mục.

### 7.4. Kiểm tra số SKU hợp lệ

Ở sheet **Report**, có thể viết:

~~~excel
=COUNTIF(tblQuoteLines[LookupStatus],"OK")
~~~

Kết quả: **6 dòng tìm thấy mã và giá có kiểu số**.

Tổng số dòng yêu cầu:

~~~excel
=ROWS(tblQuoteLines[LineID])
~~~

Kết quả: **7 dòng**.

Số dòng cần điều tra là **7 − 6 = 1**. Đây là một **quality gate**, không chỉ là một số để trang trí dashboard.

## 8. Tính giá trị theo số lượng mà không che lỗi

### 8.1. Công thức dòng có kiểm tra

Tại cột **EstimatedLineValueVND** của tblQuoteLines:

~~~excel
=IF([@LookupStatus]<>"OK",NA(),
    IF(AND(ISNUMBER([@Qty]),[@Qty]>0),
        [@Qty]*[@UnitPriceVND],
        NA()
    )
)
~~~

Công thức yêu cầu:

1. SKU tìm thấy **duy nhất** và giá có kiểu số.
2. Qty là số và **lớn hơn 0** theo chính sách bộ mẫu.
3. Giá trị dòng = Qty × UnitPriceVND.

Nếu không đạt các điều kiện, trả **#N/A** để báo giá chưa đủ điều kiện sử dụng. Đối với danh mục thực tế, nên kiểm thêm đơn vị tính, giá không âm, giới hạn chính sách giá và giá có hiệu lực cho ngày báo giá.

**Không cần chặn P005 giá 0:** Qty 4 × giá 0 = **0 VND** hợp lệ. Ngược lại, L06 có Qty 2 nhưng SKU không tìm thấy nên vẫn **#N/A**, không được tính 0.

### 8.2. Kết quả dòng để tự đối chiếu

| LineID | SKU | Qty | Giá từ XLOOKUP (VND) | LookupStatus | EstimatedLineValueVND |
|---|---|---:|---:|---|---:|
| L01 | P001 | 2 | **180.000** | OK | **360.000** |
| L02 | P003 | 3 | **60.000** | OK | **180.000** |
| L03 | P002 | 1 | **250.000** | OK | **250.000** |
| L04 | P005 | 4 | **0** | OK | **0** |
| L05 | P006 | 5 | **15.000** | OK | **75.000** |
| L06 | P999 | 2 | **#N/A** | **KHÔNG TÌM THẤY** | **#N/A** |
| L07 | P004 | 1 | **90.000** | OK | **90.000** |

Giá trị sáu dòng được tra hợp lệ cộng được thành:

**360.000 + 180.000 + 250.000 + 0 + 75.000 + 90.000 = 955.000 VND**.

Đây là **tổng phần đã xác minh**, **không phải tổng báo giá hoàn chỉnh của cả bảy dòng**. L06 chưa có giá; không thể kết luận tổng bảy dòng bằng 955.000 VND.

Số lượng hàng ở các dòng hợp lệ là **2 + 3 + 1 + 4 + 5 + 1 = 16 đơn vị**. Tổng Qty được yêu cầu ở cả bảy dòng là **18 đơn vị**, nhưng **2 đơn vị thuộc P999 chưa có giá**.

### 8.3. Tính tổng hoàn chỉnh với cổng kiểm soát

Không nên dùng một công thức đơn giản cộng mọi dòng rồi dùng IFERROR bao ngoài để biến lỗi thành 0:

~~~excel
=IFERROR(SUM(tblQuoteLines[EstimatedLineValueVND]),0)
~~~

**Đây là công thức không nên dùng cho báo cáo chính thức.** Khi L06 có lỗi, kết quả có thể bị biến thành **0**, làm người xem tưởng không có giá trị nào cần báo.

Thay vào đó, tại ô **TotalVerifiedQuoteVND** của Report:

~~~excel
=IF(
    COUNTIF(tblQuoteLines[LookupStatus],"OK")=ROWS(tblQuoteLines[LineID]),
    SUM(tblQuoteLines[EstimatedLineValueVND]),
    NA()
)
~~~

Với bộ mẫu, kết quả là **#N/A** vì còn L06 không khớp. Điều này **cố ý chặn việc sử dụng tổng báo giá như số hoàn chỉnh**. Khi tất cả SKU hợp lệ và Qty đều đúng, SUM cho tổng bằng số; nếu vẫn có lỗi số lượng ở cột giá trị dòng, SUM tiếp tục phát hiện lỗi.

Để giao diện dễ hiểu, có thể hiển thị **“CHƯA HOÀN CHỈNH — 1 dòng cần xử lý”** trong một ô trạng thái riêng. Không cần thay lỗi trong cột tiền thành một con số giả.

### 8.4. Vì sao SUM của các dòng “có vẻ tốt” vẫn chưa phải KPI?

Việc chỉ cộng sáu dòng OK có thể dùng như **báo cáo theo dõi tiến độ xử lý**, nhưng phải ghi nhãn **“Tổng các dòng đã định giá: 955.000 VND; còn 1 dòng chưa định giá”**. Không gọi nó là **“Tổng báo giá”** khi yêu cầu kinh doanh là bao gồm cả bảy dòng.

Trong BI, một phần dữ liệu bị loại do lỗi tra cứu có thể tạo ra **thiếu số tiền**, khiến việc so sánh giữa các sản phẩm hoặc nhóm khách hàng trở nên sai lệch.

## 9. Xử lý lỗi mà không làm mất tín hiệu chất lượng

### 9.1. Những thông báo thường gặp

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra phù hợp |
|---|---|---|
| **#N/A** ở ô giá | SKU không tồn tại, bị trống hoặc công thức chủ động chặn | Kiểm SKU, nguồn, LookupStatus; không đổi sang 0 |
| **"KHÔNG TÌM THẤY"** ở tên | Không có khóa chính xác trong tblProducts | So SKU, hệ nguồn và danh mục hiện hành |
| **#NAME?** | Excel không nhận hàm XLOOKUP/NA hoặc cú pháp không phù hợp | Kiểm phiên bản và tên hàm, dấu phân cách |
| **#VALUE!** | Mảng tra/đầu ra không phù hợp, lỗi kiểu hoặc phép tính | Kiểm kích thước cột, kiểu số và công thức |
| **#REF!** | Tham chiếu tới cột/ô đã bị xóa hoặc đổi cấu trúc không hợp lệ | Kiểm tên Table và các cột |
| **#SPILL!** | Công thức mảng động muốn tràn ra nhiều ô nhưng bị chặn | Kiểm vùng đổ kết quả, đặc biệt ngoài Excel Table |
| **Giá sai nhưng không có lỗi** | SKU trùng, cột giá lệch, dùng bản giá không đúng ngày | Kiểm uniqueness, lineage, snapshot và kết quả mẫu |
| **0 VND** | Có thể là giá 0 hợp lệ hoặc giá lỗi bị ép thành 0 | Kiểm nguồn, status và quy tắc giá |
| **Tên trống** | SKU rỗng, tên nguồn trống hoặc công thức chưa điền | Kiểm hàng đầu vào, nguồn và calculated column |

Không nên dùng **IFERROR(...,0)** cho mọi lỗi. Hãy quyết định theo bản chất đầu ra: ở cột tên, một **thông báo chữ** có thể hữu ích; ở cột giá/tổng, **#N/A** hoặc trạng thái “chưa xác nhận” thường an toàn hơn một số 0 gây hiểu lầm.

### 9.2. Mã nhìn giống nhau nhưng không khớp

Các trường hợp thường gặp:

- **P002** và **P002** có thêm khoảng trắng đầu/cuối.
- SKU có **khoảng trắng không ngắt (non-breaking space)** hoặc ký tự ẩn từ file xuất.
- **0007** được nhập thành **7**, mất số 0 ở đầu.
- Một cột SKU là **number**, cột kia là **text**.
- Mã từ nhiều hệ thống khác nhau cùng là **P002** nhưng chỉ sản phẩm khác nhau.
- Dữ liệu dùng ký tự hoa/thường khác nhau, trong khi quy tắc mã nghiệp vụ có thể coi chúng khác.

Cần chuẩn hóa mã **theo hợp đồng dữ liệu** ở đầu vào, không tự cắt bỏ mọi dấu, dấu cách hay số 0 khi chưa biết chúng có ý nghĩa hay không.

### 9.3. Một phương án chuẩn hóa đơn giản — có kiểm chứng

Nếu chính sách SKU đã xác nhận **không phân biệt hoa/thường** và **không có khoảng trắng đầu/cuối**, có thể tạo cột khóa chuẩn ở cả hai bảng:

~~~excel
=UPPER(TRIM([@SKU]))
~~~

Rồi dùng khóa chuẩn nhất quán trong XLOOKUP. Tuy nhiên **TRIM** trong Excel không xử lý mọi loại khoảng trắng Unicode, đặc biệt non-breaking space. Với nguồn chứa ký tự đó, có thể cần thêm xử lý theo chính sách nguồn (ví dụ thay CHAR(160) khi đúng loại dữ liệu), nhưng **không nên tự động sửa mã hàng sản xuất chỉ để làm công thức tìm được kết quả**.

Sau chuẩn hóa, **phải kiểm tra lại khóa trùng**: hai mã khác nhau trước đó có thể trở thành cùng một mã chuẩn. Ghi rõ mã gốc và mã chuẩn để truy vết.

### 9.4. Không sửa dữ liệu bằng cách “lấy dòng gần nhất”

Nếu mã **P999** không tìm thấy, lựa chọn đúng thường là:

1. Xác nhận người nhập đã chọn đúng SKU chưa.
2. Kiểm tra danh mục có **thiếu bản cập nhật** hay không.
3. Kiểm tra phạm vi nguồn, mã đã ngừng sử dụng và ngày hiệu lực.
4. Đề nghị chủ sở hữu danh mục **xác nhận mã hoặc bổ sung sản phẩm** theo quy trình.
5. Chạy lại tra cứu, kiểm khóa duy nhất và đối soát trước khi cho báo giá thành chính thức.

Không tự đoán P999 là P006 chỉ vì phần lớn ký tự khác nhau ít. Cũng không cho phép XLOOKUP trả giá của SKU ngay trước/sau theo vị trí bảng.

## 10. Giá hiện hành, giá tại giao dịch và lịch sử

### 10.1. Một mức giá có thể thay đổi theo ngày

Danh mục ở phần 3 có **UnitPriceVND** tại snapshot **15/11/2026, 09:00 UTC+07**. Nếu giá P002 được sửa từ **250.000** thành **270.000** hôm sau, công thức XLOOKUP tham chiếu danh mục mới có thể **tính lại những dòng báo giá cũ** theo 270.000, dù người dùng đã gửi báo giá theo 250.000.

Đây không phải lỗi hàm; đây là việc **đang dùng giá hiện tại để tái tính dữ liệu lịch sử**.

Cần phân biệt:

| Nhu cầu | Nguồn giá đúng bản chất | Thiết kế phù hợp |
|---|---|---|
| **Báo giá mới theo danh mục hiện hành** | Giá tham chiếu còn hiệu lực cho thời điểm báo | XLOOKUP từ snapshot danh mục được quản trị |
| **Phân tích giao dịch đã thanh toán** | **Đơn giá thực tế ghi tại giao dịch** và các điều chỉnh | Lưu giá giao dịch trong fact; không tái dựng từ catalog hiện tại |
| **Báo giá đã chốt/gửi khách** | Giá và phiên bản được duyệt lúc chốt | Lưu bản báo giá/snapshot, không để tự đổi âm thầm |
| **Giá theo nhiều thời điểm hiệu lực** | Bảng giá có SKU, effective_from/to, đơn vị, kênh | Tra theo **SKU + ngày hiệu lực** hoặc bảng giá đã chọn đúng phiên bản |
| **Giá theo khách/kênh/tiền tệ** | Quy tắc giá có nhiều chiều | Khóa/điều kiện phải gồm **khách, kênh, đơn vị tiền** thích hợp |

**XLOOKUP khớp chính xác SKU** là đủ trong **bộ mẫu có một giá/SKU ở một snapshot duy nhất**. Nó không đủ cho một danh mục giá có **nhiều dòng/SKU theo ngày, kênh hoặc cấp khách hàng**.

### 10.2. Không dùng “lấy lần khớp cuối” làm giải pháp lịch sử

Nếu bảng giá có nhiều dòng P002 ở các ngày khác nhau, dùng search_mode = -1 chỉ lấy dòng cuối **theo thứ tự bảng**, không bảo đảm đúng **phiên bản có hiệu lực tại ngày báo giá**. Cần định nghĩa khóa gồm các chiều liên quan hoặc lọc bảng giá về đúng snapshot trước khi tra.

Ví dụ một danh mục giá được xử lý thành **một dòng/SKU cho snapshot đã chọn**, khi đó XLOOKUP exact-match mới có thể áp dụng lại đúng cách.

### 10.3. Quản lý phiên bản và bằng chứng công bố

Một workbook báo giá đáng tin nên ghi:

- **Giá tham chiếu theo snapshot nào**, ngày giờ và múi giờ.
- Nguồn danh mục và người chịu trách nhiệm duyệt giá.
- Tình trạng **đã chốt/chưa chốt** của báo giá.
- Thời điểm tạo, làm mới, phát hành và quy tắc khi bảng giá thay đổi.
- Đơn vị tiền, chính sách thuế/giảm giá (nếu có) và giới hạn chỉ số.

Đối với bài tập hiện tại, không có thuế/phí/giảm giá; giá trị theo danh mục chỉ là **Qty × UnitPriceVND**, không khẳng định chính sách báo giá thương mại hoàn chỉnh.

## 11. Mở rộng và làm mới trong Excel/BI

### 11.1. Khi thêm một SKU vào danh mục

Nếu người quản lý thêm **một sản phẩm mới** vào đúng **tblProducts**, vùng **tblProducts[SKU]**, **tblProducts[ProductName]** và **tblProducts[UnitPriceVND]** có thể mở rộng cùng Table. Công thức XLOOKUP của các dòng yêu cầu thường sẽ tính lại để nhận sản phẩm mới.

Cần xác minh:

1. SKU mới **thực sự nằm trong tblProducts**, không chỉ được gõ ngay ngoài đường viền Table.
2. Không trùng SKU hiện có và giá là số hợp lệ.
3. Workbook đang ở chế độ tính toán phù hợp; công thức đã tính lại.
4. Bảng báo giá dùng **đúng snapshot** và không tự đổi báo giá đã được chốt.
5. Các nguồn báo cáo/Pivot/Power Query/BI tiêu thụ dữ liệu được refresh nếu cần.

**Thêm dòng vào Excel Table không đồng nghĩa PivotTable, Power Query hoặc dashboard Power BI/Tableau/Looker đã tự cập nhật.**

### 11.2. Khi danh mục đến từ Power Query hoặc nguồn ngoài

Nếu **tblProducts** được tải từ CSV, ERP, database hoặc Power Query, phải làm mới dữ liệu nguồn theo quy trình; không phải chỉ sửa một ô ở bảng kết quả rồi cho rằng đã cập nhật danh mục chính thức.

Trình tự đề xuất:

~~~mermaid
flowchart TD
    A["Danh mục SKU/giá được chủ nguồn xác nhận"] --> B["Nạp và chuẩn hóa tblProducts"]
    B --> C["Kiểm SKU duy nhất, kiểu giá và snapshot"]
    C --> D["XLOOKUP exact match cho tblQuoteLines"]
    D --> E["Kiểm LookupStatus, Qty và giá trị dòng"]
    E --> F{"Tất cả dòng đạt?"}
    F -->|Không| G["Cách ly lỗi, hỏi chủ danh mục và xử lý"]
    F -->|Có| H["Đối soát và công bố báo giá"]
    H --> I["Refresh Pivot/BI theo quy trình và xác minh"]
~~~

Trong một nhóm BI, đầu ra của XLOOKUP có thể làm bước kiểm tra trước khi tải data mart, nhưng phải phân biệt **tham chiếu giá cho báo giá mới** với **giá giao dịch đã ghi nhận** ở kho dữ liệu.

### 11.3. Nếu dữ liệu lớn dần

Một vài chục hoặc vài nghìn dòng với XLOOKUP trong Excel có thể phù hợp cho nhu cầu vận hành nhỏ. Với số lượng bản ghi lớn hoặc nhiều workbook cùng tham chiếu bảng giá, cần xem:

- Độ chậm khi tính lại nhiều calculated columns.
- Khả năng truy vết phiên bản và kiểm soát đồng thời nhiều người sửa.
- Quyền truy cập theo sản phẩm, đơn vị, khách hàng.
- Nguồn danh mục chuẩn có thể phục vụ Excel lẫn Power BI/Tableau/Looker mà không sao chép logic không kiểm soát.
- Khả năng dùng **Power Query merge** với quan hệ một-một được kiểm thử hoặc xử lý tra cứu ở kho dữ liệu.

Chuyển sang công cụ khác không miễn yêu cầu **khớp chính xác, khóa duy nhất và đối soát kết quả**.

## 12. Đối soát và kiểm thử trường hợp biên

### 12.1. Bảng nghiệm thu trên bộ dữ liệu

| Kiểm tra | Kỳ vọng |
|---|---|
| Số dòng **tblProducts** | **6 sản phẩm** |
| Số SKU trùng/rỗng trong tblProducts | **0** |
| Số dòng **tblQuoteLines** | **7 dòng** |
| Số dòng LookupStatus = OK | **6 dòng** |
| Số dòng cần xử lý | **1 dòng (L06/P999)** |
| Tên P002 từ XLOOKUP | **Bình giữ nhiệt** |
| Giá P002 từ XLOOKUP | **250.000 VND** |
| Tên P005 | **Mẫu thử tặng kèm** |
| Giá P005 | **0 VND, vẫn OK** |
| Giá P999 | **#N/A** |
| Tổng dòng đã định giá | **955.000 VND**, chỉ là phần đã biết |
| Số lượng hàng của sáu dòng hợp lệ | **16 đơn vị** |
| Tổng số lượng yêu cầu gồm P999 | **18 đơn vị** |
| Tổng báo giá hoàn chỉnh cả 7 dòng | **#N/A / CHƯA HOÀN CHỈNH** |

**Tuyệt đối không thay “Tổng báo giá hoàn chỉnh” bằng 955.000 VND** khi còn một dòng chưa có giá. Giá trị 955.000 là thông tin tiến độ và chỉ được dùng với nhãn **“các dòng đã định giá”**.

### 12.2. Bộ ca kiểm thử cần có

| Ca thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| **SKU bình thường** | P002 | Bình giữ nhiệt; 250.000 VND |
| **SKU giá 0** | P005 | Mẫu thử tặng kèm; 0 VND; Status OK |
| **SKU không tồn tại** | P999 | Tên không tìm thấy, giá #N/A, không công bố tổng |
| **SKU rỗng** | Ô SKU rỗng | Status THIẾU SKU, không lấy giá mặc định |
| **SKU sai hoa/thường** | p002 | XLOOKUP thường vẫn khớp P002; áp dụng quy tắc chuẩn mã |
| **SKU thêm khoảng trắng** | " P002 " | Kiểm chuẩn hóa; không tự coi chắc chắn là cùng mã |
| **SKU trùng trong catalog** | P002 xuất hiện hai lần | Báo TRÙNG SKU, chặn việc dùng giá không xác định |
| **Giá là text** | UnitPriceVND lưu chữ "250000" | Status GIÁ KHÔNG HỢP LỆ |
| **Số lượng rỗng/không dương** | Qty rỗng hoặc 0 | Không tính thành một dòng báo giá hợp lệ |
| **Catalog đổi giá sau khi chốt** | P002 250.000 → 270.000 | Phải giữ snapshot báo giá đã chốt hoặc theo chính sách sửa đổi |
| **Thêm SKU mới vào Table** | Một dòng SKU mới được duyệt | Table nới vùng, lookup hoạt động sau kiểm và tính lại |
| **Thêm dòng yêu cầu mới** | Một LineID mới, SKU có sẵn | Calculated columns điền đúng; kiểm tổng và số dòng |

Đây là **ma trận kiểm thử định hướng**, không phải lời khẳng định Excel tự động ngăn tất cả tình huống lỗi. Chức năng Data Validation, công thức trạng thái, quy trình nhập và kiểm soát nguồn cần được sử dụng kết hợp.

### 12.3. Kiểm tra hàng nguồn trước khi thử công thức

Đối với tblProducts, kiểm:

- **SKU** không trống, không trùng, đúng phạm vi.
- **ProductName** không trống với SKU có thể bán/tra cứu.
- **UnitPriceVND** là số phù hợp chính sách, có thể bằng 0 khi được phép.
- **Snapshot giá** và ngày hiệu lực được xác minh.
- Không có ký tự ẩn hoặc sai kiểu mã dẫn đến tìm không thấy.

Đối với tblQuoteLines, kiểm **LineID không trùng**, Qty số dương, SKU có trong catalog và tất cả dòng bắt buộc đều đã được định giá. Nếu chỉ kiểm tên sản phẩm có xuất hiện, vẫn có thể bỏ sót giá hoặc lỗi số lượng.

## 13. Những lỗi thường gặp khi dùng XLOOKUP

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Tra theo tên sản phẩm mơ hồ | Chọn nhầm biến thể hoặc sản phẩm cùng tên | Tra bằng SKU đã quản trị |
| Dùng match_mode gần đúng cho SKU | Trả một mã khác nhưng kết quả trông hợp lý | Chỉ định **0** |
| Dùng 0 làm if_not_found của giá | SKU thiếu bị hiểu như hàng miễn phí | Dùng **NA()** và trạng thái lỗi |
| Coi P005 giá 0 là mã lỗi | Loại sản phẩm giá 0 hợp lệ | Phân biệt 0 với #N/A |
| Danh mục trùng SKU | XLOOKUP lấy bản đầu tùy thứ tự | Kiểm uniqueness trước tra |
| Dùng giá hiện tại cho đơn đã chốt | Sửa số tiền lịch sử khi catalog đổi giá | Ghi giá/snapshot lúc chốt |
| Dùng hai dãy tra/giá không còn cùng thứ tự | Lấy tên và giá của sản phẩm khác | Giữ cột trong cùng Table/bảng liên kết đúng |
| Không kiểm kiểu mã/giữ số 0 đầu | Mã "0007" bị biến thành 7 | Dùng kiểu Text và kiểm import |
| Dùng IFERROR(...,0) cho cả tổng | Giấu dòng lỗi, tạo số tiền sai | Chặn công bố, hiện trạng thái rõ |
| Không kiểm số lượng | Qty rỗng hoặc bằng 0 làm giá trị dòng giả | Kiểm số dương và đơn vị tính |
| Thêm SKU ngoài Table | XLOOKUP không tự thấy dòng mới | Kiểm Table đã nới vùng |
| Cập nhật Excel nhưng quên refresh BI | Dashboard vẫn hiện danh mục/giá cũ | Xác minh từng lớp sau refresh |
| Đổi search_mode để né dữ liệu trùng | Mã trùng vẫn là lỗi nguồn | Sửa catalog theo owner |
| Không ghi thời điểm giá | Không biết XLOOKUP đã dùng version nào | Lưu cutoff/snapshot và lịch sử |
| Cộng tổng các dòng có giá khi còn mã lỗi | Báo giá thiếu dòng nhưng trông hợp lý | Công bố **chưa hoàn chỉnh** cho toàn bộ yêu cầu |

## 14. Bài tập thực hành

Sử dụng **duy nhất danh mục sáu SKU và bảy dòng L01–L07 ở phần 3–4** cho các câu tính toán. Mọi mức giá là giá tham chiếu ngày **15/11/2026, 09:00 UTC+07** theo phạm vi đã nêu.

**Câu 1.** Viết hai công thức XLOOKUP dùng structured references để tra ProductName và UnitPriceVND từ tblProducts cho từng dòng tblQuoteLines. Vì sao nên ghi **match_mode = 0**?

**Câu 2.** Với L03/P002, kết quả tên và giá là gì? Khi đổi SKU đầu vào sang P020 — mã không được cung cấp trong danh mục — công thức đúng phải phản hồi thế nào?

**Câu 3.** Vì sao L04/P005 có UnitPriceVND = 0 vẫn là một dòng hợp lệ, còn L06/P999 không được tự gán giá bằng 0?

**Câu 4.** Tính giá trị từng dòng hợp lệ và tổng **phần đã định giá**. Có được công bố 955.000 VND là tổng báo giá cho cả bảy dòng không?

**Câu 5.** Có bao nhiêu SKU trong danh mục, bao nhiêu dòng yêu cầu, bao nhiêu dòng tra giá OK, bao nhiêu dòng cần xử lý, bao nhiêu đơn vị ở các dòng đã được định giá?

**Câu 6.** Giả sử người nhập thêm **một bản P002 có giá 245.000 VND** vào tblProducts. XLOOKUP mặc định có thể xảy ra điều gì? Viết kiểm tra ngắn cần thiết trước khi tiếp tục dùng catalog.

**Câu 7.** Nếu một mã nguồn có dạng **0007** nhưng Excel tự nhập thành số **7**, vì sao XLOOKUP có thể không tìm thấy? Nêu hai bước phòng ngừa.

**Câu 8.** Một tháng sau, P002 đổi từ **250.000** lên **270.000 VND**. Có thể dùng XLOOKUP tới bảng giá mới để tính lại giá trị của báo giá đã phát hành ngày 15/11 hay không? Giải thích.

**Câu 9.** Làm thế nào để giao diện báo giá hiện thông báo dễ hiểu khi có một SKU lỗi, đồng thời giữ cột tiền ở dạng số hoặc #N/A?

**Câu 10.** Nếu chỉ có Excel đời cũ không hỗ trợ XLOOKUP, bạn cần giữ những quy tắc nào khi chuyển sang phương thức tra cứu khác?

### Gợi ý tự đối chiếu

1. **Tên:** XLOOKUP([@SKU],tblProducts[SKU],tblProducts[ProductName],"KHÔNG TÌM THẤY",0) và bọc IF cho SKU rỗng nếu cần. **Giá:** XLOOKUP([@SKU],tblProducts[SKU],tblProducts[UnitPriceVND],NA(),0). **0** chỉ định khớp chính xác; không tìm mã gần nhất.
2. P002 → **Bình giữ nhiệt**, **250.000 VND**. P020 không có → tên báo không tìm thấy, giá **#N/A**; không tự đoán P002.
3. P005 được danh mục xác nhận **giá 0**, còn P999 **không có mã** nên chưa có bằng chứng giá. Gộp hai trường hợp làm một sẽ làm sai kiểm soát.
4. L01 **360.000**, L02 **180.000**, L03 **250.000**, L04 **0**, L05 **75.000**, L07 **90.000**; tổng đã định giá **955.000 VND**. **Không** công bố là tổng cả bảy dòng vì L06 chưa có giá.
5. Catalog **6 SKU**; yêu cầu **7 dòng**; lookup OK **6**; cần xử lý **1** (L06); Qty của dòng đã định giá **16 đơn vị**; tổng Qty kể cả lỗi là **18**.
6. SKU P002 trùng có thể khiến XLOOKUP trả **bản đầu** và kết quả đổi khi sắp xếp. Kiểm **COUNTIF(tblProducts[SKU],[@SKU])>1** trong cột SKUCheck hoặc kiểm khóa duy nhất bằng công cụ dữ liệu; chặn catalog trùng.
7. **0007** và **7** không cùng định dạng/giá trị khóa như quy ước văn bản; cấu hình cột **Text trước khi nhập**, dùng Power Query với **Text** và giữ các số 0, kiểm khóa sau import.
8. **Không tự tính lại.** Báo giá đã chốt cần lưu giá đã duyệt và snapshot/version, chỉ đổi theo quy trình sửa đổi có phê duyệt.
9. Giữ **UnitPriceVND = #N/A** cho lỗi, thêm **LookupStatus = KHÔNG TÌM THẤY**, tạo banner “Còn 1 dòng chưa có giá, chưa thể chốt báo giá”; không dùng IFERROR(...,0).
10. Dù dùng INDEX/MATCH hay phương thức khác, vẫn phải **khớp chính xác, kiểm khóa duy nhất, phân biệt 0 và không tìm thấy, giữ snapshot giá, kiểm Qty và đối soát trước công bố**.

### Checklist trước khi đưa tra cứu XLOOKUP vào báo cáo BI

- [ ] Bảng **tblProducts** và **tblQuoteLines** có **grain và tên cột** rõ ràng.
- [ ] Dùng **SKU đã chuẩn hóa**, không tra bằng tên sản phẩm mơ hồ.
- [ ] **tblProducts[SKU]** không rỗng, không trùng trong phạm vi snapshot đang dùng.
- [ ] Công thức XLOOKUP đặt **match_mode = 0** và cột trả về thuộc cùng danh mục tương ứng.
- [ ] ProductName được tra đúng tên, UnitPriceVND là số hoặc lỗi cần xử lý.
- [ ] **Giá 0 hợp lệ** không bị đánh đồng với SKU không tồn tại hoặc giá rỗng.
- [ ] Input Qty là số dương và EstimatedLineValueVND không chấp nhận dòng lỗi.
- [ ] L01–L05, L07 hợp lệ; L06/P999 còn **KHÔNG TÌM THẤY** đúng như bộ mẫu.
- [ ] Giá trị dòng hợp lệ **360.000, 180.000, 250.000, 0, 75.000 và 90.000 VND**; tổng phần hợp lệ **955.000 VND**.
- [ ] Tổng báo giá của cả bảy dòng **không được công bố như số hoàn chỉnh** trước khi xử lý L06.
- [ ] Mã có số 0 đầu, khoảng trắng, kiểu text/number và khác hoa/thường đã được kiểm theo chính sách.
- [ ] Nêu rõ **ngày/snapshot giá** và phân biệt giá tham chiếu với giá giao dịch lịch sử.
- [ ] Khi danh mục mở rộng hoặc nguồn Power Query được cập nhật, đã kiểm Table, công thức và các lớp refresh downstream.
- [ ] Tệp Excel/BI có đầu mối xử lý mã lỗi, người duyệt bảng giá và hồ sơ đối soát.

**Ghi nhớ:** Với SKU, **XLOOKUP khớp chính xác (0)** giúp lấy **đúng tên và giá của mã được yêu cầu**, nhưng kết quả chỉ đáng tin khi **khóa duy nhất, cột trả về đúng hàng, giá là số hợp lệ và phiên bản danh mục đúng thời điểm**. **Không tìm thấy phải là tín hiệu cần xử lý, không phải giá 0 hoặc một mã gần giống.** Đó là nền tảng để dùng Excel như một bước kiểm soát dữ liệu đáng tin cậy trong hệ thống BI.
