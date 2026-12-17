# So sánh hai danh sách để tìm giao dịch thiếu, thừa và lệch giá trị

> **Chương:** Tra cứu và đối chiếu Excel  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế quy trình **đối chiếu hai danh sách giao dịch** có cùng phạm vi nghiệp vụ, xác định đúng khóa, grain, đơn vị tiền, kỳ và mốc dữ liệu.
- Phân loại giao dịch thành **khớp đúng (MATCH)**, **chỉ có bên A**, **chỉ có bên B**, **lệch giá trị (AMOUNT_DIFF)** và **trùng khóa/không thể đối chiếu an toàn**.
- Sử dụng **COUNTIF/COUNTIFS**, **XLOOKUP**, **SUMIF/SUMIFS**, **FILTER**, **UNIQUE** và các công cụ Excel liên quan theo đúng tình huống.
- Tạo danh sách khóa hợp nhất để phát hiện **cả hai chiều thiếu/thừa**; không chỉ kiểm tra một danh sách có xuất hiện trong danh sách kia hay không.
- Đối chiếu **số dòng, số khóa duy nhất, tổng tiền, chênh lệch ròng và tổng sai lệch tuyệt đối**; phát hiện trường hợp các khoản sai triệt tiêu nhau.
- Chọn **Power Query Full Outer / Anti Join** khi dữ liệu lớn hoặc cần làm mới lặp lại, đồng thời tránh nhân bản do khóa trùng.
- Thiết lập bảng ngoại lệ, nguyên nhân, người xử lý và kiểm thử trước khi công bố số liệu qua Excel, Power BI, Tableau hoặc Looker.

## 2. Tại sao phải đối chiếu hai danh sách?

Một doanh nghiệp có thể nhận hai tập ghi chép về cùng hoạt động: **giao dịch tại POS** và **xác nhận thanh toán từ cổng thanh toán**; **đơn đặt hàng** và **hóa đơn**; **sổ nội bộ** và **bảng kê đối tác**; hoặc **danh sách đơn hoàn tất** và **giao dịch đã ghi vào kho dữ liệu**.

Nếu số liệu khác nhau, có bốn câu hỏi riêng:

1. **Thiếu:** giao dịch nào xuất hiện ở A nhưng chưa thấy ở B?
2. **Thừa:** giao dịch nào xuất hiện ở B nhưng chưa có trong A?
3. **Lệch:** giao dịch có ở cả hai nhưng giá trị, ngày, trạng thái hoặc thuộc tính quan trọng khác không khớp?
4. **Trùng/không rõ khóa:** một mã khớp nhiều dòng ở một phía, nên chưa thể kết luận đây là một giao dịch duy nhất?

Một thao tác tra cứu chỉ trả `#N/A` hoặc `Found` chưa đủ để kết luận đối soát đạt: giao dịch **có tồn tại** nhưng **sai số tiền**, hoặc có **hai bản sao**, vẫn gây sai lệch KPI.

### 2.1. Phân biệt “thiếu” với “đến muộn”

Nếu một giao dịch có ở POS vào ngày 05/11 nhưng chưa xuất hiện ở cổng thanh toán tại thời điểm 08:00 hôm sau, có thể đó là:

- Giao dịch thực sự chưa được gửi hoặc đã bị lỗi.
- Giao dịch đang chờ xử lý, dự kiến xuất hiện sau.
- Khác biệt về mốc thời gian ghi nhận hoặc kỳ khóa sổ.
- Sai khóa ánh xạ, khiến giao dịch có trong cả hai nguồn nhưng không tìm thấy nhau.

Vì vậy, **ONLY_POS** là **trạng thái đối chiếu tại một snapshot**, không tự chứng minh rằng đối tác làm mất tiền hoặc rằng hai nguồn sai. Nhóm cần kiểm tra nguyên nhân và thời hạn SLA trước khi gắn nhãn lỗi cuối cùng.

### 2.2. Hai nghĩa của “thừa”

Trong bài này:

- **ONLY_GW:** một khóa chỉ có ở danh sách cổng thanh toán, không có ở POS. Đây là “thừa so với danh sách POS” theo nghĩa **đối chiếu**, chưa khẳng định giao dịch không hợp lệ.
- **DUPLICATE:** cùng khóa nghiệp vụ xuất hiện hơn một lần **trong một danh sách**. Đây là vấn đề **độ duy nhất**, khác với việc một khóa hợp lệ chỉ có ở một nguồn.

Nếu không phân biệt, đội vận hành có thể xóa nhầm giao dịch có thật hoặc tưởng tổng bị thổi phồng là do một khoản “thừa” trong khi thực chất là bản ghi trùng.

## 3. Chốt hợp đồng đối chiếu trước khi mở Excel

Hai danh sách chỉ nên được so sánh khi chúng cùng mô tả một tập nghiệp vụ có thể đối chiếu.

| Nội dung | Phải xác định | Ví dụ của bài |
|---|---|---|
| **Phạm vi giao dịch** | Những trạng thái nào đủ điều kiện | Giao dịch thanh toán thành công đã xác nhận |
| **Grain** | Mỗi dòng của A và B là gì | Một giao dịch có mã `TxnID` duy nhất trong mỗi nguồn |
| **Khóa khớp** | Những cột nào xác định cùng giao dịch | `TxnID` trong bối cảnh một nhà cung cấp/nguồn |
| **Kỳ nghiệp vụ** | Theo ngày tạo, hoàn tất, xử lý hay đối soát | Kỳ đối chiếu 05/11/2026 |
| **Múi giờ** | Cách cắt ngày và quy đổi thời điểm | `Asia/Ho_Chi_Minh` |
| **Mốc dữ liệu** | Hai tệp được trích xuất đến khi nào | Cùng cut-off được thống nhất |
| **Đơn vị** | VND, nghìn VND, ngoại tệ, số đã gồm phí/thuế | **Nghìn VND** |
| **Cơ sở số tiền** | Gross, net, đã trừ phí hay refund | Số tiền giao dịch trước phí thanh toán |
| **Quy tắc làm tròn** | Số chữ số và sai số chấp nhận | Khớp chính xác trên dữ liệu mẫu |
| **Quyền và chủ sở hữu** | Ai được xem/điều chỉnh và xử lý ngoại lệ | Chủ nghiệp vụ thanh toán và nhóm BI |

**Không so tổng tiền POS trước phí với tiền ngân hàng đã trừ phí** rồi gọi phần lệch là giao dịch sai. Cần thống nhất loại số tiền trước khi thực hiện tra cứu.

### 3.1. Grain và khóa cần đi cùng nhau

Một mã `TxnID` chỉ là khóa duy nhất khi đã được xác nhận **không tái sử dụng** trong phạm vi được đối chiếu.

- Nếu hai cổng thanh toán có thể cùng dùng `T1001`, phải xét khóa (`Provider`, `TxnID`).
- Nếu cùng ID chỉ duy nhất trong một công ty/tenant, cần thêm `TenantID`.
- Nếu một giao dịch gốc có nhiều lần capture hoặc nhiều hoàn tiền, grain B có thể là **một sự kiện thanh toán**, không phải một giao dịch gốc; khi đó cần quyết định **tổng hợp theo giao dịch**, **tách trạng thái** hoặc **đối chiếu ở grain sự kiện**, thay vì coi các dòng là duplicate.
- Không tự đưa **ngày giao dịch** vào khóa chỉ để làm `COUNTIFS` hết trùng. Nếu B ghi ngày xử lý khác A, thêm ngày vào khóa có thể làm một giao dịch thật bị xếp thành hai dòng thiếu/thừa.

**Quy trình đúng:** phát biểu “một dòng là gì”, kiểm tra khóa có thực sự duy nhất, rồi mới dùng tra cứu.

## 4. Bộ dữ liệu xuyên suốt: POS và cổng thanh toán

### 4.1. Giả định

Một doanh nghiệp đối chiếu giao dịch của **ngày nghiệp vụ 05/11/2026**, theo giờ Việt Nam. Tất cả số liệu là **giả lập phục vụ học tập**.

- Danh sách **A = POS**, biểu diễn giao dịch đã đủ điều kiện đối chiếu theo POS.
- Danh sách **B = Gateway (GW)**, biểu diễn xác nhận giao dịch từ cổng thanh toán.
- Mỗi danh sách chứa **một dòng cho mỗi TxnID**, không có hoàn tiền hoặc thanh toán nhiều lần trong bộ ví dụ này.
- `TxnID` là chuỗi mã duy nhất trong cùng nhà cung cấp, không phân biệt nguồn phụ khác vì bài giả định chỉ có một kênh.
- Hai danh sách cùng đơn vị **nghìn VND**, cùng cơ sở số tiền **trước phí**, kỳ và cut-off đã được thống nhất.
- Thời điểm trích xuất đã được giữ cố định, không có dòng đến muộn trong lúc làm ví dụ.
- Bản ghi thiếu ở một nguồn được giữ trạng thái **chưa xác minh nguyên nhân** cho đến khi đội nghiệp vụ kiểm tra.

### 4.2. Danh sách A — POS

| TxnID | BusinessDate | StoreCode | Amount_kVND |
|---|---|---|---:|
| T1001 | 05/11/2026 | HCM01 | 1.200 |
| T1002 | 05/11/2026 | HCM01 | 800 |
| T1003 | 05/11/2026 | HN01 | 1.500 |
| T1004 | 05/11/2026 | HN01 | 600 |
| T1005 | 05/11/2026 | DN01 | 750 |
| T1006 | 05/11/2026 | HCM01 | 950 |
| T1007 | 05/11/2026 | DN01 | 400 |
| T1008 | 05/11/2026 | HN01 | 500 |
| **Tổng** | | **8 giao dịch** | **6.700** |

### 4.3. Danh sách B — Gateway

| TxnID | ProcessDate | Amount_kVND |
|---|---|---:|
| T1001 | 05/11/2026 | 1.200 |
| T1002 | 05/11/2026 | 800 |
| T1003 | 05/11/2026 | 1.480 |
| T1004 | 05/11/2026 | 600 |
| T1005 | 05/11/2026 | 750 |
| T1006 | 05/11/2026 | 970 |
| T1008 | 05/11/2026 | 500 |
| T1009 | 05/11/2026 | 300 |
| **Tổng** | | **8 giao dịch** | **6.600** |

### 4.4. Định nghĩa dấu chênh lệch

Trong toàn bài, dùng:

**`Delta = Amount_GW − Amount_POS`**, nếu mã **có đúng một dòng ở mỗi bên**.

- Delta **dương**: số B lớn hơn số A.
- Delta **âm**: số B nhỏ hơn số A.
- **Chỉ có một bên:** Delta của cặp **không tính được**, vì chưa có giao dịch đối ứng; giữ trống/NULL, không tự coi số tiền thiếu là một giá trị 0 của bên còn lại.
- **Khớp giá trị:** Delta = 0 trên dữ liệu mẫu.
- **Trùng khóa:** tạm dừng việc so giá trị đơn cho đến khi xác nhận grain hoặc quy tắc tổng hợp.

Không dùng `A − B` ở vài trang rồi `B − A` ở trang khác: dấu chênh trái ngược sẽ khiến người dùng hiểu sai mức thiếu/thừa.

## 5. Kết quả đối chiếu bằng tay

### 5.1. Danh sách khóa hợp nhất

Tập khóa từ POS là T1001–T1008. Tập khóa từ GW là T1001–T1006, T1008, T1009. **Hợp của hai tập gồm 9 khóa**.

| TxnID | POS (nghìn VND) | GW (nghìn VND) | Delta GW − POS | Phân loại |
|---|---:|---:|---:|---|
| T1001 | 1.200 | 1.200 | 0 | **MATCH** |
| T1002 | 800 | 800 | 0 | **MATCH** |
| T1003 | 1.500 | 1.480 | −20 | **AMOUNT_DIFF** |
| T1004 | 600 | 600 | 0 | **MATCH** |
| T1005 | 750 | 750 | 0 | **MATCH** |
| T1006 | 950 | 970 | +20 | **AMOUNT_DIFF** |
| T1007 | 400 | *Không có* | *Không tính* | **ONLY_POS** |
| T1008 | 500 | 500 | 0 | **MATCH** |
| T1009 | *Không có* | 300 | *Không tính* | **ONLY_GW** |

**Đếm trạng thái:**

- **MATCH:** 5 mã (T1001, T1002, T1004, T1005, T1008).
- **AMOUNT_DIFF:** 2 mã (T1003, T1006).
- **ONLY_POS:** 1 mã (T1007).
- **ONLY_GW:** 1 mã (T1009).
- **Tổng khóa hợp nhất:** `5 + 2 + 1 + 1 = 9` mã.

Trong dữ liệu gốc **không có mã bị trùng**, nên chưa có trạng thái DUPLICATE. Đây là điều kiện đã được kiểm tra trước khi dùng lookup một–một.

### 5.2. Vì sao chỉ so tổng là chưa đủ?

Tổng POS = **6.700** nghìn VND, tổng GW = **6.600** nghìn VND:

`Delta tổng = 6.600 − 6.700 = −100` nghìn VND.

Nhưng hai giao dịch **cùng tồn tại ở cả hai bên và lệch tiền** là:

- T1003: `1.480 − 1.500 = −20`.
- T1006: `970 − 950 = +20`.

**Chênh ròng của hai mã lệch = −20 + 20 = 0**, nhưng **tổng độ lệch tuyệt đối = 20 + 20 = 40** nghìn VND. Nếu chỉ xét tổng chung hoặc tổng của các mã khớp, hai lỗi này **triệt tiêu nhau**.

Chênh tổng −100 thực ra có thể giải thích bằng:

`(−20 + 20) + (300 ONLY_GW) − (400 ONLY_POS) = −100`.

Vì vậy phải kiểm **cả hai**:

1. **Chênh tổng tiền** sau khi chuẩn hóa phạm vi.
2. **Ngoại lệ ở cấp khóa**: thiếu/thừa, lệch và trùng.

### 5.3. Chỉ số độ phủ cần hiểu đúng

- POS có **8 khóa duy nhất**; trong đó **7 khóa tìm thấy ở GW** ⇒ độ phủ theo khóa POS = `7/8 = 87,5%`.
- GW có **8 khóa duy nhất**; trong đó **7 khóa tìm thấy ở POS** ⇒ độ phủ theo khóa GW = `7/8 = 87,5%`.
- Trong **7 khóa có ở cả hai**, **5 khớp giá trị** ⇒ tỷ lệ khớp giá trị trên khóa chung = `5/7 ≈ 71,43%`.
- Trên **9 khóa hợp nhất**, 5 mã MATCH ⇒ tỷ lệ MATCH của hợp tập = `5/9 ≈ 55,56%`.

Các tỷ lệ sử dụng **mẫu số khác nhau**. Không được hiển thị “tỷ lệ đối chiếu đạt 87,5%” mà không giải thích đó là **độ phủ khóa một phía** hay **khớp toàn bộ điều kiện**.

## 6. Chuẩn bị hai danh sách trong Excel

### 6.1. Tạo hai Excel Table

Tạo ba worksheet:

- `POS`: các cột `TxnID`, `BusinessDate`, `StoreCode`, `Amount_kVND`; chuyển vùng thành Excel Table tên **`tblPOS`**.
- `Gateway`: các cột `TxnID`, `ProcessDate`, `Amount_kVND`; chuyển thành Table tên **`tblGW`**.
- `Recon`: bảng kết quả đối chiếu, không chỉnh sửa số liệu gốc.

Chọn dữ liệu có tiêu đề rồi vào **Insert → Table** hoặc `Ctrl+T`. Đặt tên Table ở phần Table Design, và xác nhận dòng tổng **không được coi là một giao dịch**. Ví dụ bảng tổng ở mục 4 chỉ để đọc, không dán dòng “Tổng” thành dữ liệu trong Table.

### 6.2. Chuẩn hóa kiểu dữ liệu trước khi tra cứu

| Trường | Kiểu nên dùng | Rủi ro |
|---|---|---|
| `TxnID` | **Text** | Mất số 0 đầu hoặc nhập mã dưới dạng số |
| `BusinessDate` / `ProcessDate` | Date (hoặc DateTime được quy về kỳ nghiệp vụ) | Chuỗi ngày sai locale, lệch múi giờ/cut-off |
| `StoreCode` | Text theo danh mục chuẩn | Khoảng trắng, mã cũ, mã ở hệ thống khác |
| `Amount_kVND` | Số, thống nhất đơn vị và độ chính xác | Giá trị như `"1.200"` có thể là text hoặc 1,2 tùy locale |
| `Source/Provider` (khi có) | Text | Mã TxnID trùng giữa nhà cung cấp |

**Giữ mã nguồn gốc** ở cột riêng khi làm sạch. Ví dụ bản nhập có `" T1001 "`: chỉ `TRIM` khi chính sách cho phép loại khoảng trắng ngoài mã; không âm thầm xóa ký tự có ý nghĩa nghiệp vụ.

Mã như `"000123"` phải được nhập/lưu dưới dạng **Text trước khi Excel tự chuyển thành 123**. Sau khi đã mất số 0 đầu, định dạng lại ô thành Text **không tự khôi phục** mã chính xác; phải lấy lại từ tệp nguồn.

### 6.3. Tiêu chí chặn trước lookup

Kiểm tra cả hai Table:

1. Mỗi `TxnID` không rỗng.
2. `TxnID` duy nhất trong từng Table theo grain đã quy định.
3. `Amount_kVND` là số hợp lệ; không bị bỏ qua vì chứa text.
4. Không có dòng “Tổng”, ghi chú hoặc header lặp trong data Table.
5. Cùng kỳ, cùng cut-off, trạng thái và cơ sở số tiền.
6. Ngày, mã, số tiền được chuẩn hóa theo cùng quy ước.

Nếu có hai dòng cùng `TxnID` trong `tblGW`, **không nên cho XLOOKUP chọn bản đầu tiên rồi gọi kết quả là đúng**. Phải phát hiện DUPLICATE hoặc xác minh đây là **hai sự kiện thanh toán hợp lệ** ở grain chi tiết khác.

## 7. Cách nhanh trong Excel: COUNTIF/COUNTIFS và XLOOKUP

Cách này phù hợp để kiểm tra sơ bộ số lượng vừa phải khi danh sách đã sạch và khóa duy nhất.

### 7.1. Kiểm tra POS có xuất hiện ở GW không

Thêm cột `GW_Count` vào `tblPOS`:

~~~excel
=COUNTIF(tblGW[TxnID],[@TxnID])
~~~

Diễn giải:

- **0:** TxnID bên POS không tìm thấy ở GW.
- **1:** TxnID có **đúng một** dòng GW; có thể so số tiền.
- **Lớn hơn 1:** có nhiều dòng GW cùng mã; **cần xử lý grain/trùng** trước khi so một–một.

Trong ví dụ: T1001–T1006 và T1008 trả **1**; T1007 trả **0**.

### 7.2. Kiểm tra chiều ngược lại

Thêm `POS_Count` vào `tblGW`:

~~~excel
=COUNTIF(tblPOS[TxnID],[@TxnID])
~~~

T1009 sẽ trả **0**. Đây chính là giao dịch **ONLY_GW**, không thể phát hiện bằng cách chỉ kiểm từ POS sang GW.

Có thể tạo cột trạng thái ở từng Table:

~~~excel
=IF([@GW_Count]=0,"ONLY_POS",
   IF([@GW_Count]=1,"FOUND","CHECK_DUPLICATE_GW"))
~~~

Ở `tblGW` đổi logic sang `[@POS_Count]` và nhãn `ONLY_GW`.

**Đừng kết luận `FOUND = MATCH`**: tìm thấy khóa chưa chứng minh giá trị tiền bằng nhau.

### 7.3. Tra cứu số tiền bằng XLOOKUP

Ví dụ `tblPOS` có `TxnID` và muốn lấy số tiền GW:

~~~excel
=XLOOKUP([@TxnID],tblGW[TxnID],tblGW[Amount_kVND],"NOT_FOUND",0)
~~~

- Đối số cuối `0` yêu cầu **khớp chính xác**.
- `"NOT_FOUND"` là nhãn báo thiếu mã, **khác số tiền 0**.
- `XLOOKUP` trả về **một kết quả**, không tự báo mọi bản trùng của khóa.

Do đó nên dùng **COUNTIF kiểm số bản khớp trước**, chỉ dùng `XLOOKUP` khi cả hai nguồn có đúng một dòng theo khóa. Không dùng `IFERROR(XLOOKUP(...),0)` để biến mọi lỗi không tìm thấy thành giao dịch có số tiền bằng 0.

Nếu bản Excel không hỗ trợ XLOOKUP, có thể dùng **INDEX/MATCH với khớp chính xác** hoặc Power Query, nhưng vẫn phải kiểm độ duy nhất và hai chiều thiếu/thừa.

### 7.4. Khóa ghép với COUNTIFS

Khi mã giao dịch chỉ duy nhất trong từng Provider:

~~~excel
=COUNTIFS(tblGW[Provider],[@Provider],
          tblGW[TxnID],[@TxnID])
~~~

Công thức chỉ minh họa khi cả hai Table thật sự có cột `Provider`; **bộ dữ liệu mục 4 không có cột này** vì chỉ có một nhà cung cấp. Phải bổ sung cột từ nguồn được duyệt trước khi áp dụng.

Không ghép tùy tiện `Provider & TxnID` không có phân cách: `AB + 12` có thể va với `A + B12`. Nếu cần khóa chuỗi, phải chọn quy tắc mã hóa **không mơ hồ**, hoặc giữ các cột riêng và dùng `COUNTIFS`.

### 7.5. Phân biệt chữ hoa/thường và chuẩn hóa mã

`COUNTIF`/các hàm tra cứu thông dụng thường xử lý văn bản **không phân biệt chữ hoa–thường**. Nếu `t1001` và `T1001` được nghiệp vụ xem là **cùng mã**, chuẩn hóa theo quy tắc được duyệt sẽ hữu ích. Nhưng nếu ID của hệ thống nguồn **phân biệt hoa–thường**, cần phương pháp kiểm tra **case-sensitive** như so từng chuỗi với `EXACT` sau khi đã có khóa/đánh chỉ mục phù hợp; không tự làm `UPPER`.

Cũng không nên bỏ tất cả dấu gạch hoặc dấu cách bên trong mã nếu chúng có thể tạo ra hai giao dịch khác nhau.

## 8. Bảng đối chiếu hai chiều bằng danh sách khóa hợp nhất

Tra cứu trên `tblPOS` rồi kiểm ngược ở `tblGW` phù hợp để phát hiện ngoại lệ. Khi cần **một bảng báo cáo thống nhất**, tạo trang `Recon` có **mỗi khóa hợp nhất một dòng**.

### 8.1. Tạo danh sách khóa hợp nhất

Với **Excel Microsoft 365 hỗ trợ VSTACK, FILTER, UNIQUE và SORT**, nhập tại `Recon!A2`:

~~~excel
=LET(
    k,VSTACK(tblPOS[TxnID],tblGW[TxnID]),
    SORT(UNIQUE(FILTER(k,k<>"")))
)
~~~

Kết quả tràn (spill) xuống **9 ô**, từ T1001 đến T1009 trong bộ mẫu.

**Chú ý:**

- Để các ô phía dưới A2 trống để công thức spill hoạt động.
- Không đặt công thức spill **bên trong Excel Table**; đặt ở vùng ô thường.
- Tính năng này không có ở mọi phiên bản Excel. Nếu không hỗ trợ, dùng **Power Query: Append hai danh sách khóa → Remove Duplicates** hoặc tạo danh sách hợp theo quy trình kiểm soát.
- **Remove Duplicates chỉ áp dụng cho danh sách khóa dùng làm chỉ mục hợp tập**; không được tùy tiện dùng trên bảng giao dịch gốc để “xử lý” nghiệp vụ trùng.

### 8.2. Cấu trúc bảng Recon

| Cột | Tiêu đề | Nội dung |
|---|---|---|
| A | `TxnID` | Khóa hợp nhất |
| B | `POS_Count` | Số dòng POS khớp khóa |
| C | `GW_Count` | Số dòng GW khớp khóa |
| D | `POS_Amount` | Giá trị POS nếu có đúng 1 dòng |
| E | `GW_Amount` | Giá trị GW nếu có đúng 1 dòng |
| F | `Delta_GW_minus_POS` | Chênh khi có 1:1 |
| G | `Recon_Status` | MATCH, AMOUNT_DIFF, ONLY_POS, ONLY_GW, DUPLICATE |
| H | `Abs_Diff` | Giá trị tuyệt đối của sai lệch các cặp có đủ hai phía |

Với A2 là T1001, nhập công thức sau tại **B2:H2** và sao chép xuống hết danh sách khóa.

**B2 — đếm ở POS:**

~~~excel
=COUNTIF(tblPOS[TxnID],A2)
~~~

**C2 — đếm ở GW:**

~~~excel
=COUNTIF(tblGW[TxnID],A2)
~~~

**D2 — giá trị POS nếu duy nhất:**

~~~excel
=IF(B2=1,SUMIFS(tblPOS[Amount_kVND],tblPOS[TxnID],A2),"")
~~~

**E2 — giá trị GW nếu duy nhất:**

~~~excel
=IF(C2=1,SUMIFS(tblGW[Amount_kVND],tblGW[TxnID],A2),"")
~~~

**F2 — chênh của cặp giao dịch 1:1:**

~~~excel
=IF(AND(B2=1,C2=1),E2-D2,"")
~~~

**G2 — trạng thái:**

~~~excel
=IF(
    OR(B2>1,C2>1),"DUPLICATE",
    IF(AND(B2=1,C2=0),"ONLY_POS",
      IF(AND(B2=0,C2=1),"ONLY_GW",
        IF(AND(B2=1,C2=1),
           IF(ABS(F2)<=0,"MATCH","AMOUNT_DIFF"),
           "INVALID_KEY"
        )
      )
    )
)
~~~

**H2 — độ lệch tuyệt đối ở những cặp đủ dữ liệu:**

~~~excel
=IF(G2="AMOUNT_DIFF",ABS(F2),0)
~~~

`ABS(F2)<=0` trong ví dụ nghĩa là **khớp chính xác**. Với số tiền thập phân và chính sách cho phép dung sai, thay `0` bằng **ô tham số dung sai được duyệt** (xem mục 10). Không tự cho phép lệch tiền chỉ để làm tăng tỷ lệ MATCH.

### 8.3. Tại sao dùng SUMIFS trong cột D/E thay cho LOOKUP?

Với `B2=1` hoặc `C2=1`, `SUMIFS` trả về đúng số tiền của **dòng duy nhất**, đồng thời thao tác hoàn toàn dựa trên dữ liệu Table. Điều kiện đếm 1:1 **ngăn việc dùng SUMIFS để vô tình cộng nhiều dòng trùng khóa**.

Nếu bỏ điều kiện đếm và có hai bản T1002 ở GW, `SUMIFS` cộng 800 + 800 = 1.600. Khi đó người sử dụng có thể nghĩ B thực sự thu 1.600, trong khi cần điều tra bản ghi trùng hoặc sự kiện thanh toán khác grain.

**Bảo đảm dữ liệu số hợp lệ** trước khi chạy: nếu số tiền bị nhập dạng text, tổng số có thể bỏ qua chúng và tạo ra “0 giả”. Thêm kiểm tra kiểu dữ liệu riêng, không chỉ tin rằng SUMIFS chạy không báo lỗi.

### 8.4. Kết quả kỳ vọng của Recon

Sau khi sao chép công thức:

| TxnID | POS_Count | GW_Count | POS_Amount | GW_Amount | Delta | Status | Abs_Diff |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1001 | 1 | 1 | 1.200 | 1.200 | 0 | MATCH | 0 |
| T1002 | 1 | 1 | 800 | 800 | 0 | MATCH | 0 |
| T1003 | 1 | 1 | 1.500 | 1.480 | −20 | AMOUNT_DIFF | 20 |
| T1004 | 1 | 1 | 600 | 600 | 0 | MATCH | 0 |
| T1005 | 1 | 1 | 750 | 750 | 0 | MATCH | 0 |
| T1006 | 1 | 1 | 950 | 970 | +20 | AMOUNT_DIFF | 20 |
| T1007 | 1 | 0 | 400 | *Trống* | *Trống* | ONLY_POS | 0 |
| T1008 | 1 | 1 | 500 | 500 | 0 | MATCH | 0 |
| T1009 | 0 | 1 | *Trống* | 300 | *Trống* | ONLY_GW | 0 |

**Các ô trống trong cột số tiền và Delta không phải bằng 0.** Chúng diễn tả **thiếu bản ghi đối ứng**, cần giữ ngoại lệ và không diễn giải thành số tiền không thu.

## 9. Tổng hợp kết quả, phân tích sai lệch và chứng minh chênh tổng

### 9.1. Đếm trạng thái

Giả sử danh sách hợp tập gồm `A2:A10` và trạng thái ở `G2:G10`:

~~~excel
=COUNTIF(G2:G10,"MATCH")
~~~

Kết quả **5**.

~~~excel
=COUNTIF(G2:G10,"AMOUNT_DIFF")
~~~

Kết quả **2**.

~~~excel
=COUNTIF(G2:G10,"ONLY_POS")
~~~

Kết quả **1**.

~~~excel
=COUNTIF(G2:G10,"ONLY_GW")
~~~

Kết quả **1**.

~~~excel
=COUNTIF(G2:G10,"DUPLICATE")
~~~

Kết quả **0**.

Khi nguồn có thể thêm/bớt giao dịch, phải cập nhật phạm vi công thức hoặc dùng giải pháp bảng kết quả làm mới tự động; **không cố định G2:G10** nếu hợp tập có thể dài hơn 9 dòng.

### 9.2. Đối chiếu số lượng

~~~excel
=ROWS(tblPOS[TxnID])
~~~

Kỳ vọng **8**; tương tự `=ROWS(tblGW[TxnID])` = **8**.

Các kiểm tra khác:

- `COUNTIF(G2:G10,"MATCH")+COUNTIF(G2:G10,"AMOUNT_DIFF") = 7` mã hiện diện cả hai bên.
- `COUNTIF(G2:G10,"MATCH")+COUNTIF(G2:G10,"AMOUNT_DIFF")+COUNTIF(G2:G10,"ONLY_POS")+COUNTIF(G2:G10,"ONLY_GW") = 9`.
- `5 + 2 + 1 = 8` khóa của POS.
- `5 + 2 + 1 = 8` khóa của GW, trong đó `ONLY_GW` thay cho `ONLY_POS`.

Khi có DUPLICATE, những đẳng thức về **số dòng** phải được viết lại theo grain; **không dùng số khóa hợp nhất để giả định số dòng gốc**.

### 9.3. Đối chiếu tổng tiền

~~~excel
=SUM(tblPOS[Amount_kVND])
~~~

Kỳ vọng **6.700** nghìn VND.

~~~excel
=SUM(tblGW[Amount_kVND])
~~~

Kỳ vọng **6.600** nghìn VND.

~~~excel
=SUM(tblGW[Amount_kVND])-SUM(tblPOS[Amount_kVND])
~~~

Kỳ vọng **−100** nghìn VND.

### 9.4. Bóc tách nguyên nhân của chênh tổng

Một phép kiểm tra đáng có là **đối chiếu độc lập chênh ròng** bằng các nhóm ngoại lệ:

~~~excel
=SUMIFS(F2:F10,G2:G10,"AMOUNT_DIFF")
 +SUMIFS(E2:E10,G2:G10,"ONLY_GW")
 -SUMIFS(D2:D10,G2:G10,"ONLY_POS")
~~~

Kết quả:

`(−20 + 20) + 300 − 400 = −100` nghìn VND.

Nếu bảng có các trạng thái chưa giải quyết như `DUPLICATE` hoặc `INVALID_KEY`, công thức phân rã trên **chưa đủ để đối soát toàn bộ**; phải ngăn trạng thái PASS, xử lý ngoại lệ trước và đo lại.

### 9.5. Tổng sai lệch tuyệt đối

~~~excel
=SUM(H2:H10)
~~~

Kết quả **40** nghìn VND, chỉ từ hai cặp **AMOUNT_DIFF**.

Tổng sai lệch tuyệt đối **không bằng** chênh ròng: `|−20| + |+20| = 40`, trong khi `−20 + 20 = 0`. Hai số trả lời hai câu hỏi:

- **Chênh ròng:** hai nguồn lệch nhau bao nhiêu sau khi các khoản trái dấu bù trừ?
- **Sai lệch tuyệt đối của cặp đã ghép:** có bao nhiêu giá trị không nhất quán ở cấp giao dịch?

Số tiền gắn với `ONLY_POS` và `ONLY_GW` phải được báo cáo **riêng**, không cộng vào `Abs_Diff` ở cột H rồi gọi đó là sai lệch tiền của các cặp đã đối chiếu.

## 10. Dung sai, làm tròn và cách phân loại ngoại lệ

### 10.1. Không dùng một dung sai chung cho mọi giao dịch

Một số quy trình cho phép chênh rất nhỏ do quy đổi hoặc làm tròn. Nhưng dung sai phải được **người sở hữu quy tắc đối chiếu** xác nhận.

Ví dụ:

- Với bộ dữ liệu học tập dùng **nghìn VND nguyên**, dung sai = **0**.
- Nếu doanh nghiệp cho phép lệch tối đa **0,01 nghìn VND** (tương đương **10 VND**) cho một cặp theo chính sách, có thể đặt ở `Settings!B2`.
- Với ngoại tệ hoặc khoản phí cần phân tách, **không tự đặt dung sai % lớn** để nuốt phần chênh chưa được giải thích.

Công thức trạng thái khi đã có ô tham số:

~~~excel
=IF(
    OR(B2>1,C2>1),"DUPLICATE",
    IF(AND(B2=1,C2=0),"ONLY_POS",
      IF(AND(B2=0,C2=1),"ONLY_GW",
        IF(AND(B2=1,C2=1),
           IF(ABS(F2)<=Settings!$B$2,
              "MATCH","AMOUNT_DIFF"),
           "INVALID_KEY"
        )
      )
    )
)
~~~

Nếu dùng dung sai, nên phân biệt **MATCH_EXACT** và **MATCH_TOLERANCE** trong báo cáo nếu nghiệp vụ cần biết bao nhiêu khoản khớp nhờ dung sai. Một cặp có Delta 0,009 nghìn VND không nên bị trình bày như **Delta = 0**; giữ cả giá trị gốc, Delta và trạng thái chấp nhận.

### 10.2. Tiền và kiểu số

Trong Excel, giá trị số thường dùng cơ chế dấu phẩy động. Với nghiệp vụ cần chính xác tới đồng/cent, nên:

- Giữ dữ liệu gốc theo **đơn vị tiền nhỏ nhất** dưới dạng số nguyên nếu khả thi.
- Hoặc chuẩn hóa quy tắc làm tròn trên cùng grain, ví dụ từng dòng hay tổng giao dịch.
- Không làm tròn **bên A theo giao dịch** nhưng **bên B theo tổng ngày** rồi áp điều kiện khớp chính xác mà không xét cơ chế tính.
- Không ghi phép so sánh dựa trên **giá trị được hiển thị** đã làm tròn, trong khi giá trị lưu thật vẫn khác.

Với tiền tệ khác nhau, **quy đổi theo tỷ giá và thời điểm quy định** trước khi so. Không so `1.000 USD` với `1.000 VND` vì trùng số hiển thị.

### 10.3. Không lấy tổng để che lỗi ngược dấu

Ở dữ liệu mẫu, hai lỗi tiền `−20` và `+20` triệt tiêu. Nếu đặt ngưỡng “tổng chênh của các mã đã khớp = 0” thì bước kiểm tra **sẽ cho PASS sai**.

Tiêu chí đối chiếu nên gồm **ít nhất**:

- Không có bản ghi trùng/khóa không rõ.
- Tỷ lệ thiếu/thừa trong ngưỡng đã phê duyệt.
- Số cặp lệch tiền và tổng sai lệch tuyệt đối trong ngưỡng.
- Chênh tổng được giải thích bằng các ngoại lệ đã phân loại.
- Những ngoại lệ quan trọng đã có chủ sở hữu, trạng thái và phương án xử lý.

## 11. Power Query: đối chiếu lặp lại bằng Full Outer và Anti Join

Với hàng nghìn giao dịch hoặc dữ liệu nhập hàng ngày, **Power Query** thường dễ quản trị hơn việc sao chép công thức thủ công vào từng dòng.

### 11.1. Quy trình chuẩn

1. Từ `tblPOS` và `tblGW`, vào **Data → Get Data / From Table/Range** để tạo hai query.
2. Đặt `TxnID` ở kiểu **Text**, ngày là Date/DateTime có quy tắc, tiền là số thích hợp.
3. Dùng bước xử lý mã **chỉ theo chính sách được duyệt**; giữ mã gốc để truy vết.
4. Kiểm tra trùng `TxnID` trong từng query bằng **Group By / Count Rows**, đưa trường hợp `Count > 1` vào bảng ngoại lệ.
5. Với các khóa có grain 1:1 đã hợp lệ, thực hiện **Merge Queries** theo `TxnID`.
6. Chọn kiểu **Full Outer (all rows from both)** để giữ cả giao dịch chỉ có ở POS hoặc chỉ có ở GW.
7. Expand các cột số tiền và khóa, tạo cột **CanonicalTxnID = khóa của bên có giá trị**.
8. Tạo `Recon_Status` theo logic MATCH, ONLY_POS, ONLY_GW, AMOUNT_DIFF.
9. Tạo các báo cáo: số lượng theo trạng thái, số tiền theo nguồn, danh sách ngoại lệ.
10. **Refresh** và đối soát lại mỗi lần nhận dữ liệu mới; lưu thời gian, nguồn và phiên bản.

Power Query không tự bảo đảm khóa duy nhất. Nếu ghép POS có **2 dòng cùng mã** với GW có **3 dòng cùng mã**, phép nối theo mã có thể tạo **2 × 3 = 6 dòng**. Luôn kiểm tra uniqueness **trước** khi Merge.

### 11.2. Left Anti để tìm thiếu và thừa

Có thể dùng hai phép anti join:

- **POS LEFT ANTI GW:** lấy những dòng POS **không tìm thấy** khóa trong GW ⇒ ONLY_POS.
- **GW LEFT ANTI POS:** đổi vị trí, lấy những dòng GW **không tìm thấy** khóa trong POS ⇒ ONLY_GW.

Kết quả từ dữ liệu mẫu:

- POS LEFT ANTI GW ⇒ **T1007 / 400**.
- GW LEFT ANTI POS ⇒ **T1009 / 300**.

Các anti join này giúp tìm **khóa không có mặt**, **không** phát hiện tiền lệch của khóa hiện diện ở hai bên. Cần thêm phép Merge 1:1 và so số tiền để tìm T1003, T1006.

### 11.3. Khi nào nên dùng Append?

**Append** là ghép thêm dòng của hai bảng theo cột, khác với Merge/Join theo khóa.

Có thể tạo một danh sách khóa hợp nhất bằng cách:

1. Chỉ lấy cột `TxnID` của cả hai query.
2. **Append** hai danh sách khóa.
3. **Remove Duplicates** trên **bảng khóa phụ** để được hợp tập.
4. Merge ngược hai nguồn theo từng khóa.

Không được Append rồi `SUM(Amount)` của hai nguồn và gọi đó là doanh thu: lúc ấy các giao dịch hiện diện cả hai bên bị cộng **hai lần**.

### 11.4. Điểm cần kiểm sau refresh

| Kiểm tra | Kết quả kỳ vọng mẫu |
|---|---|
| Số dòng POS | 8 |
| Số dòng GW | 8 |
| Số khóa hợp nhất | 9 |
| Số MATCH | 5 |
| Số AMOUNT_DIFF | 2 |
| Số ONLY_POS | 1 |
| Số ONLY_GW | 1 |
| Số DUPLICATE | 0 |
| Tổng POS / GW | 6.700 / 6.600 nghìn VND |
| Chênh tổng | −100 nghìn VND |

Nếu refresh trả 10 khóa thay vì 9, trước khi sửa phép Merge hãy kiểm tra **nguồn thêm giao dịch, định dạng khóa, trùng hoặc sai phạm vi ngày**.

## 12. Các trường hợp biên cần hiểu trước khi “sửa lệch”

### 12.1. Nhiều giao dịch B ứng với một mã A

Giả sử T1002 có một dòng POS 800 nhưng GW có **hai dòng 500 và 300**, mỗi dòng là một lần thanh toán hợp lệ. B lúc này có grain **một lần thanh toán**, không phải một giao dịch POS.

Không được:

- Dùng XLOOKUP lấy 500 rồi kết luận thiếu 300.
- Xóa một bản GW như duplicate.
- SUM bừa tất cả khoản nếu một khoản là hoàn trả hoặc phí.

Phải xác nhận **mã giao dịch gốc** và **sự kiện thanh toán**; nếu hai lần thu đều hợp lệ, có thể tổng hợp GW về **TxnID** sau khi lọc trạng thái phù hợp. Nếu có hoàn tiền, định nghĩa dòng tiền cần dấu âm và quy tắc riêng.

### 12.2. Bản sao do nhập tệp hai lần

Một ví dụ khác: GW có hai dòng **T1002=800** giống hệt vì import cùng tệp hai lần. Trường hợp này có thể là **bản sao kỹ thuật**, cần truy vết `source_file_id`, `batch_id` và `event_id` trước khi loại.

Cả hai trường hợp trên đều có `COUNTIF(T1002)=2`, nhưng cách xử lý **khác nhau**. Quy tắc nghiệp vụ và grain mới quyết định xử lý.

### 12.3. Ngày xử lý lệch ngày nghiệp vụ

POS hoàn tất lúc **23:58 ngày 05/11** tại giờ Việt Nam, nhưng GW ghi nhận vào **00:02 ngày 06/11**. Nếu đối chiếu theo **ngày của từng nguồn** mà không có cut-off/chu kỳ chuyển sổ, giao dịch có thể bị xếp sai thành ONLY_POS và ONLY_GW của hai kỳ.

Cần biết:

- Nguồn nào định nghĩa **ngày nghiệp vụ để đối chiếu**.
- Dữ liệu có SLA đến muộn bao lâu.
- Múi giờ được lưu UTC hay local.
- Có cần cửa sổ đối chiếu bắc qua ngày, dựa trên **TxnID** và mốc thời gian thực tế không.

Không tự đổi ngày nguồn để làm biến mất ngoại lệ; hãy lưu dấu vết và quy tắc phê duyệt.

### 12.4. Mã có số 0 đầu, ký tự đặc biệt hoặc khoảng trắng

Một nguồn ghi `"000123"`, nguồn kia là `123`. Nếu hệ thống quy định `000123` là mã có ý nghĩa, hai giá trị **không tự động tương đương**. Cần xác minh dữ liệu nguồn có bị Excel làm mất số 0 đầu hay không. `TEXT(123,"000000")` chỉ là cách tái dựng **khi quy tắc độ dài cố định đã được xác minh**.

Ngoài ra, `TRIM` không luôn xử lý hết các ký tự khoảng trắng đặc biệt như nonbreaking space; kiểm tra bản ghi gốc trước khi quy mọi lỗi sang mã không khớp.

### 12.5. Một giao dịch có thay đổi/điều chỉnh

Nếu POS đã sửa giá trị từ 1.500 thành 1.480 sau khi GW trích xuất, việc so hai bản tại **hai mốc khác nhau** gây lệch. Khi đó cần đối chiếu cùng `as_of` hoặc sử dụng lịch sử thay đổi/phiên bản giao dịch.

**Đối soát là quy trình theo thời điểm**, không chỉ là một công thức. Trên kỳ chưa khóa, ngoại lệ có thể xuất hiện rồi biến mất sau khi các nguồn đồng bộ; phải phân biệt **đã xử lý**, **tạm chấp nhận** và **chưa giải quyết**.

### 12.6. Những lỗi bị tổng hợp che khuất

| Tình huống | Dấu hiệu tổng | Nguy cơ |
|---|---|---|
| Hai giao dịch lệch +20 và −20 | Tổng lệch 0 | Hai lỗi tiền vẫn tồn tại |
| Một giao dịch ONLY_POS 400, một ONLY_GW 400 | Tổng lệch 0 | Hai khóa vẫn chưa đối ứng |
| Trùng một dòng POS, thiếu một dòng khác cùng tiền | Tổng có thể đúng | Số giao dịch và khách hàng bị sai |
| Đổi mã giao dịch đúng tiền nhưng sai cửa hàng | Tổng toàn công ty đúng | KPI theo cửa hàng sai |
| Bỏ qua text money trong SUM | Tổng sai nhưng không có lỗi công thức | Dữ liệu kiểu số chưa chuẩn |

Vì vậy hãy luôn **kiểm tới mức khóa và chiều phân tích**, kể cả khi tổng hai nguồn đã khớp.

## 13. SQL minh họa: FULL OUTER JOIN và phân loại giao dịch

Nếu nguồn đã được đưa vào kho dữ liệu để cung cấp Excel/BI, logic có thể được kiểm bằng SQL. Truy vấn sau dùng **PostgreSQL** và toàn bộ dữ liệu ví dụ ở mục 4, **không đọc hoặc sửa bảng sản xuất**.

~~~sql
WITH pos (txn_id, store_code, amount_kvnd) AS (
    VALUES
        ('T1001','HCM01',1200::numeric),
        ('T1002','HCM01', 800::numeric),
        ('T1003','HN01',1500::numeric),
        ('T1004','HN01', 600::numeric),
        ('T1005','DN01', 750::numeric),
        ('T1006','HCM01', 950::numeric),
        ('T1007','DN01', 400::numeric),
        ('T1008','HN01', 500::numeric)
),
gw (txn_id, amount_kvnd) AS (
    VALUES
        ('T1001',1200::numeric),
        ('T1002', 800::numeric),
        ('T1003',1480::numeric),
        ('T1004', 600::numeric),
        ('T1005', 750::numeric),
        ('T1006', 970::numeric),
        ('T1008', 500::numeric),
        ('T1009', 300::numeric)
)
SELECT
    COALESCE(p.txn_id, g.txn_id) AS txn_id,
    p.store_code,
    p.amount_kvnd AS pos_amount_kvnd,
    g.amount_kvnd AS gw_amount_kvnd,
    CASE
      WHEN p.txn_id IS NOT NULL AND g.txn_id IS NOT NULL
      THEN g.amount_kvnd - p.amount_kvnd
      ELSE NULL
    END AS delta_gw_minus_pos,
    CASE
      WHEN p.txn_id IS NULL THEN 'ONLY_GW'
      WHEN g.txn_id IS NULL THEN 'ONLY_POS'
      WHEN g.amount_kvnd = p.amount_kvnd THEN 'MATCH'
      ELSE 'AMOUNT_DIFF'
    END AS recon_status
FROM pos AS p
FULL OUTER JOIN gw AS g
  ON g.txn_id = p.txn_id
ORDER BY txn_id;
~~~

**Kỳ vọng:** 9 dòng, gồm 5 MATCH, 2 AMOUNT_DIFF, 1 ONLY_POS và 1 ONLY_GW; Delta lần lượt có giá trị **−20** ở T1003 và **+20** ở T1006.

**Điều kiện tiên quyết:** trước khi chạy kiểu truy vấn này trên dữ liệu thật phải xác nhận **khóa không NULL và duy nhất ở từng phía**. SQL `FULL OUTER JOIN` không tự chống việc nhiều dòng cùng khóa tạo fan-out. Khi grain là event hoặc có nhiều bản lịch sử, cần lọc phiên bản và tổng hợp theo quy tắc nghiệp vụ trước khi so.

Trong SQL PostgreSQL, có thể kiểm tra trùng trên mỗi nguồn:

~~~sql
SELECT txn_id, COUNT(*) AS row_count
FROM pos_transactions
GROUP BY txn_id
HAVING txn_id IS NULL OR COUNT(*) > 1;
~~~

`pos_transactions` là **tên bảng giả định của hệ thống triển khai**, không phải CTE ở truy vấn trước. Với dữ liệu từ nhiều nhà cung cấp/tenant, nhóm theo **khóa ghép đầy đủ**, không chỉ TxnID.

### 13.1. Kết quả nào có thể đưa vào dashboard?

Một bảng kết quả đối chiếu được quản trị có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `recon_run_id` | Mỗi lần đối chiếu/snapshot |
| `business_period`, `as_of_at` | Kỳ nghiệp vụ và mốc dữ liệu |
| `txn_key` | Khóa giao dịch đã chuẩn hóa |
| `pos_amount`, `gw_amount` | Hai giá trị gốc được so |
| `delta` | Chênh của cặp có ở cả hai bên |
| `status` | MATCH, AMOUNT_DIFF, ONLY_POS, ONLY_GW, DUPLICATE |
| `exception_reason` | Lý do điều tra, không suy diễn tự động |
| `owner`, `resolution_status` | Đơn vị xử lý và trạng thái |
| `resolved_at`, `evidence_ref` | Thời điểm và bằng chứng xử lý |

Không ghi đè kết quả cũ không có lịch sử: một ngoại lệ T1007 có thể chuyển từ ONLY_POS thành MATCH sau khi GW nhận dữ liệu bổ sung, và nhóm BI cần giải thích **tại thời điểm nào** nó thay đổi.

## 14. Trình bày kết quả đối chiếu trong báo cáo BI

### 14.1. Các KPI cần hiển thị

Một trang tổng quan đối chiếu nên có:

| KPI | Kết quả mẫu | Cách hiểu |
|---|---:|---|
| Giao dịch POS | 8 | Số dòng hợp lệ trong nguồn POS |
| Giao dịch GW | 8 | Số dòng hợp lệ trong nguồn GW |
| Khóa hợp nhất | 9 | Số mã riêng biệt trên hai nguồn |
| MATCH | 5 | Có một dòng mỗi bên và đúng tiền |
| AMOUNT_DIFF | 2 | Có một dòng mỗi bên nhưng lệch tiền |
| ONLY_POS | 1 | T1007, 400 nghìn VND |
| ONLY_GW | 1 | T1009, 300 nghìn VND |
| Chênh tổng GW − POS | −100 nghìn VND | Chênh ròng trên toàn bộ nguồn |
| Tổng sai lệch tuyệt đối của các cặp lệch | 40 nghìn VND | Không bù trừ dấu |

Không cộng **5 + 2 + 1 + 1 = 9** rồi gọi 9 là số giao dịch POS; đó là **số khóa hợp nhất**. Cũng không cộng dòng MATCH ở hai phía thành 10 giao dịch khác nhau.

### 14.2. Thiết kế đường dẫn điều tra

Một dashboard có thể có:

~~~text
+-------------------------------------------------------------------+
| ĐỐI CHIẾU GIAO DỊCH POS ↔ GATEWAY | Kỳ 05/11/2026 | As-of [...]  |
+-------------------------------------------------------------------+
| POS 8 | GW 8 | MATCH 5 | ONLY_POS 1 | ONLY_GW 1 | DIFF 2        |
+------------------------------------+------------------------------+
| Chênh tổng: -100 nghìn VND          | Absolute mismatch: 40       |
+------------------------------------+------------------------------+
| Bộ lọc: Trạng thái / Cửa hàng / Kỳ / Nguyên nhân                    |
+-------------------------------------------------------------------+
| Bảng ngoại lệ: TxnID, POS, GW, Delta, Status, Owner, SLA          |
+-------------------------------------------------------------------+
| Chọn TxnID → trang so sánh hai bản gốc và lịch sử xử lý            |
+-------------------------------------------------------------------+
~~~

Với `ONLY_GW`, nếu GW chưa có `StoreCode`, **không tự gán cửa hàng** để lọc/nhóm; có thể hiển thị “Chưa ánh xạ cửa hàng” và đội nghiệp vụ xử lý sau.

### 14.3. Excel, Power BI, Tableau và Looker

- **Excel:** `Recon`, Table/PivotTable, conditional formatting chỉ để nhận diện trạng thái; nguồn chuẩn vẫn là công thức/Power Query, không phải màu.
- **Power BI:** dùng bảng reconciliation đã kiểm tra, tạo measure `COUNTROWS` theo trạng thái và `SUM(Abs_Diff)`; thiết lập drill-through vào `TxnID`, ngày và run ID; tránh quan hệ N:M làm nhân ngoại lệ.
- **Tableau:** dùng cột Status làm dimension, Delta/Abs_Diff làm measure; tạo bộ lọc và bảng chi tiết; kiểm tra tổng nếu dữ liệu nguồn còn nhiều dòng cho cùng khóa.
- **Looker:** khai báo khóa dòng reconciliation, các measure và filter theo trạng thái trong mô hình; kiểm soát quyền và khóa JOIN khi nối sang POS/GW. **Looker và Looker Studio** có cơ chế mô hình khác nhau, không mặc định mọi tính năng của LookML áp dụng cho Looker Studio.

**Điều quan trọng không phụ thuộc công cụ:** cùng một `recon_run_id` và cùng tập dữ liệu đã chuẩn hóa phải cho ra **cùng số MATCH/DIFF/ONLY** trên các báo cáo. Không so hai dashboard dùng hai kỳ refresh khác nhau rồi kết luận công thức mâu thuẫn.

## 15. Quy trình xử lý ngoại lệ sau đối chiếu

### 15.1. Phân công xử lý theo loại

| Trạng thái | Bước điều tra đầu tiên | Không nên làm |
|---|---|---|
| **ONLY_POS** | Kiểm tra việc gửi sang GW, trạng thái và SLA đến muộn | Tự xóa giao dịch POS |
| **ONLY_GW** | Kiểm tra nguồn POS, ID nhà cung cấp, tệp thiếu và phạm vi ngày | Tự tạo doanh thu POS từ tiền GW nếu chưa xác minh |
| **AMOUNT_DIFF** | So hai bản gốc, dấu, phí/giảm giá/refund, phiên bản và đơn vị | Sửa số một phía chỉ để bằng phía kia |
| **DUPLICATE** | Xác định duplicate kỹ thuật hay nhiều event hợp lệ | Remove Duplicates hàng loạt không truy vết |
| **INVALID_KEY** | Kiểm tra mã rỗng, chuẩn hóa, khóa ghép và ánh xạ | Gán cùng mã cho hai sự kiện chưa chứng minh |
| **MATCH** | Giữ bằng chứng phiên bản, kỳ và điều kiện so | Gộp thành “không có rủi ro” cho mọi chiều khác |

### 15.2. Bảng theo dõi ngoại lệ

Thêm các cột quản trị ngoài cột kết quả:

- `IssueID`: mã vấn đề duy nhất.
- `TxnID`, `ReconRunID`: liên kết về giao dịch và snapshot.
- `IssueType` và `ObservedDelta`: trạng thái và giá trị quan sát.
- `Owner`: người/nhóm chịu trách nhiệm.
- `DueAt`: hạn xử lý dựa trên SLA.
- `InvestigationNote`: nguyên nhân được xác minh và bằng chứng.
- `ResolutionStatus`: OPEN / IN_REVIEW / RESOLVED / APPROVED_EXCEPTION.
- `ResolvedAt` và `ApprovedBy`: thời điểm, người duyệt.

Không biến cột `Recon_Status` thành “đã xử lý” chỉ vì ai đó đánh dấu vấn đề **RESOLVED**. Trạng thái đối chiếu là **kết quả số học tại snapshot**; trạng thái xử lý là **quy trình vận hành**. Một giao dịch có thể ở AMOUNT_DIFF nhưng được **phê duyệt ngoại lệ** với lý do được lưu lại.

### 15.3. Quy trình khép kín

~~~mermaid
flowchart TD
    A[Nhận 2 danh sách và metadata] --> B[Chốt scope, khóa, grain, tiền và cut-off]
    B --> C[Kiểm tra kiểu dữ liệu và khóa trùng]
    C --> D{Khóa và grain hợp lệ?}
    D -- Không --> E[Điều tra duplicate / mapping / event]
    E --> C
    D -- Có --> F[Full Outer / hợp tập khóa và tra cứu 1:1]
    F --> G[Phân loại MATCH / ONLY / DIFF]
    G --> H[Đối soát số dòng, tổng tiền, độ lệch tuyệt đối]
    H --> I{Tiêu chí phát hành đạt?}
    I -- Không --> J[Ghi issue, owner, SLA và điều tra]
    J --> B
    I -- Có --> K[Chốt recon_run_id và phát hành báo cáo]
    K --> L[Giám sát thay đổi nguồn và tái đối chiếu]
~~~

Không cần chờ **mọi ngoại lệ** giải quyết xong mới được xem dashboard nội bộ; nhưng nếu số liệu được dùng làm báo cáo chính thức, cần **nêu rõ trạng thái, ngưỡng chấp nhận và ai duyệt**. Không gắn nhãn “đã khớp” khi vẫn có lỗi chưa giải thích.

## 16. Tiêu chí kiểm thử chấp nhận

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Số bản ghi nguồn | POS **8**, GW **8** |
| **AC-02** | Kiểm tra duy nhất `TxnID` ở từng nguồn | Không có trùng, không có khóa rỗng |
| **AC-03** | Danh sách hợp tập bằng VSTACK/Power Query | **9 khóa** T1001–T1009 |
| **AC-04** | COUNTIF hai chiều | T1007 chỉ POS; T1009 chỉ GW |
| **AC-05** | Mã có ở cả hai và tiền giống | 5 mã **MATCH** |
| **AC-06** | T1003 | Delta `1.480−1.500 = −20`, AMOUNT_DIFF |
| **AC-07** | T1006 | Delta `970−950 = +20`, AMOUNT_DIFF |
| **AC-08** | Tổng theo nguồn | POS **6.700**, GW **6.600** nghìn VND |
| **AC-09** | Chênh tổng và phân rã ngoại lệ | `−100 = (−20 + 20) + 300 − 400` |
| **AC-10** | Sai lệch tuyệt đối của cặp có đủ hai phía | **40** nghìn VND, không bằng chênh ròng |
| **AC-11** | Tỷ lệ khớp trong 7 mã có ở cả hai | `5/7 ≈ 71,43%` |
| **AC-12** | Tạo một bản T1002 trùng ở GW | Phát hiện **DUPLICATE** trước khi dùng lookup 1:1 |
| **AC-13** | Đổi một mã thành số có mất số 0 đầu | Phát hiện sai kiểu/khóa, không tự đoán mã |
| **AC-14** | Dán tiền như chuỗi text | Audit phát hiện, không để SUMIFS cho 0 giả |
| **AC-15** | Khác ngày xử lý nhưng cùng giao dịch gốc | Kiểm tra cut-off và mốc thời gian, không tự coi là hai giao dịch |
| **AC-16** | Refresh/query lại kỳ đã chốt | Có `recon_run_id`, as-of và kết quả tái hiện được |
| **AC-17** | Người dùng lọc trạng thái và mở chi tiết | Các số KPI/ngoại lệ đúng khóa; quyền không bị vượt |
| **AC-18** | Cùng snapshot mở Excel và công cụ BI khác | Số trạng thái, tổng và delta khớp trong quy tắc làm tròn |

Các kiểm thử cần lưu **dữ liệu đầu vào, thao tác, phiên bản công cụ, mốc trích xuất, số kỳ vọng, số thực tế, PASS/FAIL**. Với dữ liệu có khóa ghép hoặc nhiều sự kiện thanh toán, phải thay các ca kiểm đơn một mã bằng **khóa và grain nghiệp vụ thật**.

## 17. Bài tập thực hành độc lập

Một đội BI đối chiếu hai danh sách giao dịch của **06/11/2026**, cùng nhà cung cấp và cùng cut-off theo giờ Việt Nam. Tiền tính bằng **nghìn VND**. Hai danh sách chỉ có giao dịch đủ điều kiện, mỗi `TxnID` xuất hiện nhiều nhất một lần trong mỗi nguồn, không có phí hoặc hoàn tiền. Đây là **bộ dữ liệu độc lập**, không cộng với dữ liệu ở mục 4.

**Danh sách A — POS:**

| TxnID | Amount_kVND |
|---|---:|
| R01 | 500 |
| R02 | 700 |
| R03 | 300 |
| R04 | 450 |
| R05 | 900 |
| R06 | 200 |

**Danh sách B — GW:**

| TxnID | Amount_kVND |
|---|---:|
| R01 | 500 |
| R02 | 680 |
| R03 | 300 |
| R04 | 470 |
| R05 | 900 |
| R07 | 100 |

**Yêu cầu:**

1. Xác định grain, khóa và định nghĩa `Delta` cho cặp 1:1.
2. Tạo hai Excel Table, lập danh sách khóa hợp nhất bằng công thức phù hợp hoặc Power Query.
3. Phân loại tất cả khóa thành MATCH, AMOUNT_DIFF, ONLY_POS và ONLY_GW.
4. Tính tổng tiền POS, tổng tiền GW và Delta tổng.
5. Tính tổng chênh ròng **chỉ trên các mã có ở cả hai** và **tổng sai lệch tuyệt đối** của cặp lệch; giải thích vì sao hai chỉ số khác nhau.
6. Tính số khóa của hợp tập, giao và số khớp giá trị chính xác.
7. Giả sử GW có thêm một dòng **R02=680** do nhập tệp lần hai: làm thế nào phát hiện, và vì sao không dùng XLOOKUP đơn giản hoặc xóa ngay một dòng?
8. Nêu ít nhất ba kiểm tra để bảo đảm số liệu sau refresh vẫn đúng và có thể truy vết.

### Gợi ý tự đối chiếu

- **Tổng POS:** `500+700+300+450+900+200 = 3.050` nghìn VND.
- **Tổng GW:** `500+680+300+470+900+100 = 2.950` nghìn VND.
- **Hợp tập:** R01–R07 gồm **7 mã**; giao hai bên có **5 mã** R01–R05.
- **MATCH:** R01, R03, R05 ⇒ **3 mã**.
- **AMOUNT_DIFF:** R02 = `680−700 = −20`; R04 = `470−450 = +20`.
- **ONLY_POS:** R06 = **200**. **ONLY_GW:** R07 = **100**.
- **Delta tổng:** `2.950 − 3.050 = −100` nghìn VND.
- **Delta ròng của mã chung:** `−20 + 20 = 0`; **tổng sai lệch tuyệt đối = 20 + 20 = 40** nghìn VND.
- **Phân rã:** `0 + 100 − 200 = −100` khớp chênh tổng.
- **R02 xuất hiện hai lần ở GW:** `GW_Count=2` ⇒ DUPLICATE/chờ xác minh grain. Nếu là nhập tệp trùng, cần bằng chứng `batch_id`/`event_id` trước khi loại; nếu là hai sự kiện thanh toán thật, cần định nghĩa grain/aggregation riêng. XLOOKUP có thể chỉ trả bản đầu tiên và che mất bản thứ hai.

## 18. Những lỗi thường gặp và cách phòng ngừa

| Lỗi | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Chỉ XLOOKUP từ A sang B | Không thấy giao dịch chỉ có ở B | Kiểm hai chiều hoặc hợp tập khóa |
| Gọi FOUND là MATCH | Có mã nhưng tiền vẫn lệch | So số tiền, trạng thái và trường nghiệp vụ |
| Không kiểm trùng trước XLOOKUP | Lookup trả dòng đầu, bỏ qua bản trùng | COUNTIF/Group By theo khóa và grain |
| SUMIF nhiều dòng trùng như một giao dịch | Tổng tiền bị thay đổi sai | Chỉ tổng hợp khi nghiệp vụ xác nhận |
| Đổi mã có số 0 đầu thành số | Mất khóa và tạo ONLY giả | Đặt kiểu Text ngay từ lúc nhập |
| Tự sửa chữ hoa/dấu cách trong ID | Có thể gộp hai mã khác nhau | Chuẩn hóa theo đặc tả nguồn, giữ raw key |
| Dùng trục ngày khác nhau | Cùng giao dịch xuất hiện ở hai kỳ | Chuẩn hóa cut-off, timezone và SLA |
| So gross POS với net GW sau phí | Lệch số tiền có hệ thống | Chốt cùng cơ sở tiền trước khi đối chiếu |
| Đổi NOT_FOUND thành số 0 | Che giao dịch thiếu và sai chênh lệch | Giữ trạng thái ONLY, Delta trống |
| Chỉ nhìn Delta tổng = 0 | Lỗi +20 và −20 triệt tiêu | Đếm số DIFF, tổng sai lệch tuyệt đối |
| Làm tròn hai nguồn khác grain | Xuất hiện lệch giả | Thống nhất quy tắc tính/làm tròn |
| Xóa duplicate không có audit | Mất sự kiện hợp lệ hoặc không truy vết | Kiểm loại trùng kỹ thuật với bằng chứng |
| Phạm vi công thức cố định khi dữ liệu tăng | Bỏ sót giao dịch mới | Excel Table, dynamic range hoặc Power Query |
| Không lưu snapshot/phiên bản | Không tái hiện được kết quả kỳ trước | Lưu recon_run_id, as-of và nguồn |
| Dashboard JOIN hai fact ở grain khác nhau | Nhân dòng và KPI sai | Giữ bảng recon 1 dòng/khóa hoặc mô hình quan hệ đúng |

## 19. Checklist trước khi công bố đối chiếu

| Câu hỏi | Đạt khi… |
|---|---|
| **Đúng phạm vi** | Hai nguồn cùng trạng thái, ngày, cut-off và loại số tiền |
| **Khóa có nghĩa** | TxnID/khóa ghép xác định đúng một giao dịch ở grain cần so |
| **Kiểu dữ liệu** | Mã Text, tiền Numeric, ngày đã chuẩn hóa |
| **Số dòng nguồn** | Đếm được A và B, không lẫn hàng tổng/ghi chú |
| **Trùng và khóa rỗng** | Có bước phát hiện và xử lý, không lặng lẽ lookup |
| **Hai chiều** | Có ONLY_POS và ONLY_GW, không chỉ một chiều |
| **Khớp giá trị** | MATCH yêu cầu đủ khóa và số tiền theo chính sách |
| **Ngoại lệ** | DIFF/ONLY/DUPLICATE có danh sách, owner và tình trạng |
| **Chênh tổng** | Delta toàn nguồn bằng phân rã ngoại lệ khi không còn khóa bất định |
| **Sai lệch tuyệt đối** | Được theo dõi riêng, không để bù trừ che lỗi |
| **Khả năng làm mới** | Công thức/Power Query xử lý dữ liệu tăng và giữ cùng quy tắc |
| **Nguồn gốc** | Có kỳ, as-of, batch, catalog và phiên bản điều kiện đối chiếu |
| **Phân quyền** | Giao dịch chi tiết và bằng chứng chỉ hiện cho người được phép |
| **Nghiệm thu** | Số kiểm thử PASS/FAIL và ngoại lệ được duyệt rõ trước phát hành |

## 20. Ghi nhớ

Đối chiếu hai danh sách không chỉ là tìm một mã bằng `XLOOKUP`. Cần **thống nhất grain, khóa, kỳ, mốc dữ liệu, đơn vị tiền và trạng thái nghiệp vụ**, rồi kiểm **hai chiều** để phát hiện mã chỉ có ở A hoặc chỉ có ở B. Đối với mã có ở cả hai, phải so **giá trị** và kiểm tra **số bản ghi khớp**, không chấp nhận trùng hoặc nhân dòng một cách âm thầm.

Hãy lập **hợp tập khóa**, phân loại MATCH / AMOUNT_DIFF / ONLY_POS / ONLY_GW / DUPLICATE, đối chiếu **tổng tiền và chênh tuyệt đối**, lưu ngoại lệ có chủ sở hữu và phiên bản. Dù dùng Excel, Power Query, Power BI, Tableau hay Looker, một kết quả đối chiếu đáng tin cậy phải **truy vết được từ số tổng đến từng giao dịch và giải thích được vì sao hai nguồn khác nhau**.
