# Ràng buộc đầu vào bằng Data Validation và danh sách chọn

> **Chương:** Excel và công thức cơ bản  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của **Data Validation (Xác thực dữ liệu)** trong kiểm soát dữ liệu nhập vào bảng tính Excel phục vụ BI.
- Thiết lập **danh sách chọn (drop-down list)** từ danh mục được quản lý, bao gồm danh mục có thể mở rộng khi thêm mã hợp lệ.
- Ràng buộc **số nguyên, số thập phân, phần trăm, ngày tháng, độ dài văn bản** và quy tắc kiểm tra tùy chỉnh bằng công thức.
- Cấu hình **Input Message**, **Error Alert** và phân biệt kiểu cảnh báo Stop, Warning, Information.
- Thiết kế quy tắc phụ thuộc giữa các cột, phát hiện mã không tồn tại, khóa dòng bị trùng và dữ liệu không đầy đủ.
- Hiểu rõ giới hạn của Data Validation khi **dán dữ liệu, sửa ô liên quan, nhập qua công cụ khác hoặc refresh từ nguồn**.
- Kiểm thử, đối soát dữ liệu đã nhập trước khi sử dụng trong PivotTable, Power BI, Tableau hoặc Looker.

## 2. Data Validation giải quyết vấn đề gì trong BI?

Nhiều bộ dữ liệu bắt đầu từ một file Excel mà nhân viên điền thủ công: doanh số cửa hàng, kế hoạch ngân sách, tồn kho cuối ngày, danh mục sản phẩm hoặc nhật ký kiểm kê. Nếu mỗi người nhập theo một cách, báo cáo sẽ xuất hiện các giá trị như:

- `HCM01`, `hcm01`, `HCM 01` và `HCM01 ` có thể bị hiểu như nhiều cửa hàng khác nhau.
- Trạng thái đơn có cả `COMPLETED`, `Done`, `Hoàn tất` và `OK` nhưng không có quy tắc ánh xạ.
- Chiết khấu được nhập thành `10` trong khi công thức mong đợi `0,10`.
- Số lượng là `-3` hoặc `2,5` dù nghiệp vụ chỉ chấp nhận số nguyên dương.
- Ngày nằm ngoài kỳ báo cáo hoặc được lưu thành chuỗi văn bản thay vì kiểu ngày.
- Một dòng giao dịch bị nhập hai lần, khiến doanh thu tăng giả.

**Data Validation** giúp **hướng dẫn và kiểm soát giá trị được nhập trực tiếp vào ô** theo một quy tắc cho phép. Nó là lớp phòng ngừa sớm, giảm lỗi ngay tại điểm nhập liệu.

Tuy nhiên, Data Validation **không phải cơ chế bảo đảm chất lượng dữ liệu tuyệt đối**. Các thao tác dán, sao chép, liên kết, macro, thay đổi ô liên quan hoặc nhập dữ liệu từ nguồn ngoài có thể dẫn đến dữ liệu không còn hợp lệ mà không bị chặn theo cách người dùng mong đợi. Vì thế cần kết hợp:

1. **Thiết kế đầu vào đúng:** danh mục chuẩn, định dạng đúng, vùng nhập rõ.
2. **Validation khi nhập:** chỉ cho phép giá trị thuộc miền hợp lệ.
3. **Kiểm tra lại dữ liệu toàn bảng:** công thức kiểm lỗi, tìm trùng, đối soát.
4. **Kiểm soát trước khi công bố BI:** chỉ dùng bản đã được xác minh, có thời điểm và nguồn rõ.

### 2.1. Data Validation không làm những việc sau

| Kỳ vọng không phù hợp | Thực tế cần thực hiện |
|---|---|
| Danh sách chọn tự sửa mọi cách viết sai | Chuẩn hóa mã nguồn và quản lý danh mục hợp lệ |
| Chỉ bật Validation là không thể nhập sai | Cần kiểm tra sau dán/refresh và kiểm soát quyền chỉnh sửa |
| Cell format `Percentage` thay thế ràng buộc % | Định dạng chỉ thay cách hiển thị; cần rule giá trị từ 0 đến mức tối đa |
| Lưu dữ liệu ở dạng `Text` tự bảo đảm mã chuẩn | Cần kiểm tra tồn tại mã, độ dài, khoảng trắng hoặc quy tắc nghiệp vụ |
| Validation bắt buộc Excel tự phân bổ sai số và chống trùng | Phải có khóa nghiệp vụ, công thức kiểm duy nhất và đối soát |
| Data Validation là bảo mật hoặc quyền truy cập | Cần bảo vệ sheet/file, phân quyền nguồn và kiểm soát xuất dữ liệu riêng |

## 3. Các loại ràng buộc có sẵn trong Excel

Trong Excel desktop, thường mở bằng **Data → Data Tools → Data Validation** (tên hiển thị có thể là **Dữ liệu → Xác thực dữ liệu** tùy ngôn ngữ giao diện). Trên thẻ **Settings**, lựa chọn `Allow` quyết định cách kiểm tra.

| Allow / kiểu kiểm tra | Ví dụ nghiệp vụ | Quy tắc phù hợp |
|---|---|---|
| **Any value** | Ô ghi chú tự do, không có miền ràng buộc | Không áp dụng kiểm tra cụ thể |
| **Whole number** | Số lượng hàng bán, số kiện | Từ 1 đến 50 |
| **Decimal** | Đơn giá, tỷ lệ chiết khấu lưu dạng số | Giá 0,01–500; chiết khấu 0–0,30 |
| **List** | Mã cửa hàng, mã sản phẩm, trạng thái đơn | Chỉ chọn mã thuộc danh mục chuẩn |
| **Date** | Ngày phát sinh trong kỳ nhập liệu | 01/11–30/11/2026 |
| **Time** | Giờ bàn giao ca hoặc giờ kiểm kê | Trong khung giờ đã quy định |
| **Text length** | Mã đơn hoặc mã phiếu theo giới hạn ký tự | 2–20 ký tự |
| **Custom** | Không trùng khóa, trạng thái phụ thuộc trường khác | Công thức trả TRUE/FALSE |

Các mục `Data` đi kèm có thể là **between**, **not between**, **equal to**, **greater than**, **less than** và các biến thể tương ứng.

**Lưu ý kỹ thuật:** cách nhập công thức trong Excel khác nhau theo phiên bản và thiết lập vùng. Ví dụ có máy dùng dấu **phẩy `,`** để ngăn cách tham số, máy khác dùng **chấm phẩy `;`**. Các ví dụ trong bài dùng tên hàm tiếng Anh và dấu phẩy để minh họa; khi thao tác, cần dùng dấu phân cách mà Excel trên máy đang chấp nhận.

### 3.1. Ba phần của một quy tắc

- **Settings:** giá trị nào hợp lệ, có danh sách chọn trong ô không, có bỏ qua ô trống không.
- **Input Message:** hướng dẫn xuất hiện khi chọn ô, ví dụ “Chọn cửa hàng theo mã đã được cấp”.
- **Error Alert:** nội dung khi giá trị bị từ chối/cảnh báo, ví dụ “Mã cửa hàng không tồn tại trong danh mục được duyệt”.

Định dạng số, tô màu, ô khóa và Data Validation là **các chức năng khác nhau**; cần phối hợp thay vì xem chúng tương đương.

## 4. Bài toán xuyên suốt: file nhập liệu bán hàng

### 4.1. Định nghĩa dữ liệu và phạm vi

Giả sử nhóm BI nhận file Excel từ bộ phận vận hành để nhập **dòng hàng bán** trong **tháng 11/2026**. Đây là dữ liệu **giả lập phục vụ học tập**, không phải dữ liệu thực tế của doanh nghiệp.

Quy định:

- Hệ thống nguồn duy nhất `POS_A`; một dòng biểu diễn **một dòng sản phẩm của một đơn**.
- Khóa nghiệp vụ duy nhất: (`StoreCode`, `OrderID`, `LineNo`). Nếu mở rộng nhiều hệ thống, cần thêm `SourceSystem` vào khóa.
- Ngày nhập phải nằm từ **01/11/2026 đến 30/11/2026**, ngày theo **Asia/Ho_Chi_Minh**.
- Danh mục cửa hàng chuẩn: `HCM01`, `HN01`, `DN01`.
- Danh mục sản phẩm chuẩn: `P001`, `P010`, `P020`.
- Trạng thái chuẩn: `COMPLETED`, `PENDING`, `CANCELLED`.
- Số lượng: **số nguyên từ 1 đến 50**.
- Đơn giá: **lớn hơn 0 và không quá 500 nghìn VND/đơn vị**; ví dụ này giới hạn mức tối thiểu bằng 0,01.
- Giảm giá: **0% đến 30%**, lưu dạng số thập phân từ `0` đến `0,30`.
- Cột giá trị thuần dòng được **tính bằng công thức**, không nhập trực tiếp.
- Trong ví dụ, chỉ các dòng **COMPLETED** được tính vào KPI doanh thu thuần đã hoàn tất; PENDING/CANCELLED vẫn được lưu trong bảng để theo dõi.

### 4.2. Cấu trúc worksheet `NhapLieu`

| Cột | Trường | Người dùng nhập? | Data Validation |
|---|---|---|---|
| A | `SaleDate` | Có | Date: từ 01/11 đến 30/11/2026 |
| B | `StoreCode` | Có | List: mã cửa hàng chuẩn |
| C | `OrderID` | Có | Text length hoặc Custom |
| D | `LineNo` | Có | Whole number 1–99; kiểm thêm khóa duy nhất |
| E | `ProductCode` | Có | List: mã sản phẩm chuẩn |
| F | `Quantity` | Có | Whole number 1–50 |
| G | `UnitPrice_kVND` | Có | Decimal 0,01–500 |
| H | `DiscountRate` | Có | Decimal 0–0,30; hiển thị % |
| I | `Status` | Có | List: ba trạng thái chuẩn |
| J | `Net_kVND` | **Không** | Công thức = lượng × giá × (1 − chiết khấu) |
| K trở đi | `Check...` | **Không** | Công thức kiểm soát sau nhập |

Cột J và các cột kiểm tra là **đầu ra tính toán**, nên khóa/bảo vệ khi chuẩn bị biểu mẫu chính thức; không cần cho người dùng nhập thủ công vào các ô này.

### 4.3. Dữ liệu mẫu đã nhập hợp lệ

| Ngày | Store | OrderID | LineNo | Product | Qty | Giá (nghìn VND) | Discount | Status | Net (nghìn VND) |
|---|---|---|---:|---|---:|---:|---:|---|---:|
| 03/11/2026 | HCM01 | O101 | 1 | P001 | 2 | 100 | 10% | COMPLETED | 180 |
| 03/11/2026 | HCM01 | O101 | 2 | P010 | 1 | 200 | 0% | COMPLETED | 200 |
| 04/11/2026 | DN01 | O102 | 1 | P020 | 3 | 50 | 20% | PENDING | 120 |
| 05/11/2026 | HCM01 | O103 | 1 | P010 | 4 | 80 | 5% | COMPLETED | 304 |
| 06/11/2026 | HN01 | O104 | 1 | P001 | 2 | 120 | 15% | CANCELLED | 204 |

**Đối soát bằng tay:**

- O101/1: `2 × 100 × (1 − 0,10) = 180` nghìn VND.
- O101/2: `1 × 200 × (1 − 0) = 200`.
- O102/1: `3 × 50 × (1 − 0,20) = 120`.
- O103/1: `4 × 80 × (1 − 0,05) = 304`.
- O104/1: `2 × 120 × (1 − 0,15) = 204`.
- **Tổng Net của cả 5 dòng trong bảng: 1.008 nghìn VND**.
- **Doanh thu thuần từ dòng COMPLETED: 180 + 200 + 304 = 684 nghìn VND**.
- **Số dòng COMPLETED = 3**, nhưng **số đơn COMPLETED riêng biệt = 2** (O101, O103).
- **Số lượng bán của dòng COMPLETED = 2 + 1 + 4 = 7 đơn vị**.
- **Gross của dòng COMPLETED = 720**, giảm giá **36**, Net **684** nghìn VND.

Các số này là **kết quả kỳ vọng** dùng để nghiệm thu file. Việc một dòng PENDING có Net tính theo công thức không có nghĩa nó đã là doanh thu được ghi nhận. KPI phải lọc **trạng thái nghiệp vụ** đúng quy định.

## 5. Chuẩn bị danh mục nguồn cho danh sách chọn

### 5.1. Không gõ lại tên trạng thái trong mỗi ô

Tạo worksheet `DanhMuc`, quản lý ít nhất ba bảng danh mục độc lập:

| Bảng Excel đề xuất | Cột mã | Các giá trị hợp lệ |
|---|---|---|
| `tblStore` | `StoreCode` | HCM01, HN01, DN01 |
| `tblProduct` | `ProductCode` | P001, P010, P020 |
| `tblStatus` | `Status` | COMPLETED, PENDING, CANCELLED |

Chọn vùng danh mục rồi sử dụng **Insert → Table** hoặc **Ctrl+T**, xác nhận có tiêu đề cột, sau đó đổi tên bảng ở phần thiết kế bảng. Đặt tên rõ ràng để nguồn danh sách không phụ thuộc vào việc người dùng nhớ `A2:A4` nằm ở đâu.

**Quy tắc quản trị danh mục:**

- Một mã chuẩn chỉ xuất hiện **một lần** trong từng danh mục hiện hành.
- Không để mã trống, không gộp nhiều mã trong một ô.
- Không chứa khoảng trắng đầu/cuối hoặc khác biệt kiểu viết không có chủ đích.
- Mã có số 0 đầu phải lưu dạng **Text**, ví dụ `P001` không được rút thành `P1`.
- Khi cần vô hiệu hóa một mã cũ, nên có trường trạng thái/hiệu lực và chính sách xử lý dữ liệu lịch sử, thay vì xóa mã một cách tùy tiện.
- Phân quyền cho **người quản lý danh mục**; người nhập giao dịch không nên tự ý sửa nguồn danh sách nếu chưa được duyệt.

### 5.2. Tạo Named Range cho Data Validation

Một cách dễ quản trị là tạo **Defined Name** (tên vùng) trong **Formulas → Name Manager**:

| Name | Refers to (ví dụ) | Mục đích |
|---|---|---|
| `DV_StoreCodes` | `=tblStore[StoreCode]` | Danh sách cửa hàng |
| `DV_Products` | `=tblProduct[ProductCode]` | Danh sách sản phẩm |
| `DV_Statuses` | `=tblStatus[Status]` | Danh sách trạng thái |

Trong môi trường Excel hỗ trợ tham chiếu cấu trúc của Table qua defined name, khi thêm mã vào đúng bảng, tên vùng tham chiếu danh sách **có thể mở rộng theo số dòng mới**. Cần kiểm thử trên phiên bản Excel thực tế và xác nhận Data Validation đang trỏ đến **tên vùng**, không phải một vùng cố định cũ.

Nếu Excel không chấp nhận tham chiếu Table trực tiếp trong ô `Source` của Data Validation, hãy sử dụng **Defined Name** như trên; đây cũng là cách thường dùng khi danh mục nằm ở worksheet khác. Không giả định mọi phiên bản đều hỗ trợ cùng cú pháp tham chiếu trực tiếp qua các sheet.

### 5.3. Nguồn danh sách trực tiếp và nguồn quản trị

| Cách cung cấp List Source | Khi nên dùng | Hạn chế |
|---|---|---|
| Nhập trực tiếp `COMPLETED,PENDING,CANCELLED` | Danh sách cực ngắn, ít thay đổi | Dễ sai dấu phân cách theo locale, khó quản lý tập trung |
| Vùng ô cố định, ví dụ `=$M$2:$M$4` | Biểu mẫu nhỏ, nguồn cùng sheet | Thêm mã mới ngoài vùng sẽ không tự cập nhật |
| Defined Name `=DV_Statuses` | Danh mục quản trị tập trung | Cần thiết lập tên vùng đúng và kiểm tra khi refresh |
| Table/nguồn dữ liệu chuẩn qua tên vùng | Danh mục mở rộng thường xuyên | Phụ thuộc phiên bản, quy trình làm mới và quyền sửa danh mục |

Với quy trình BI thường xuyên thay đổi mã, ưu tiên **danh mục chuẩn có người sở hữu** và tránh nhập trạng thái tự do vào mỗi ô.

## 6. Thiết lập danh sách chọn (List) từng bước

Ví dụ cấu hình cột `StoreCode` tại `NhapLieu!B2:B501`.

1. Đảm bảo `tblStore[StoreCode]` đã được chuẩn hóa, không trùng, không rỗng; `DV_StoreCodes` trỏ đúng danh sách.
2. Chọn `B2:B501` (hoặc vùng nhập được thiết kế của Excel Table).
3. Vào **Data → Data Validation**.
4. Trong **Settings**, chọn `Allow: List`.
5. Tại `Source`, nhập `=DV_StoreCodes`.
6. Bật **In-cell dropdown** để hiển thị danh sách chọn trong ô.
7. Tại **Input Message**, đặt tiêu đề `Mã cửa hàng` và nội dung “Chọn mã được cấp từ danh mục, không nhập tên tự do”.
8. Trong **Error Alert**, bật cảnh báo, chọn kiểu **Stop** và viết thông báo “Mã không hợp lệ. Hãy chọn từ danh sách”.
9. Xác nhận rồi thử chọn lần lượt HCM01, HN01, DN01; nhập `HCM99` để xác nhận giá trị sai bị chặn khi nhập trực tiếp.
10. Kiểm tra cả dòng mới khi kéo dài phạm vi hoặc thêm dòng vào Excel Table: quy tắc Validation có được sao chép đúng không?

Lặp lại:

- `NhapLieu!E2:E501`: `Allow: List`, `Source: =DV_Products`.
- `NhapLieu!I2:I501`: `Allow: List`, `Source: =DV_Statuses`.

Không nên cho người nhập chọn `“Hà Nội”` khi hệ thống đích yêu cầu `HN01`. Nếu cần giao diện thân thiện, hãy hiển thị **mã chuẩn + tên mô tả** ở một bảng tra cứu, nhưng dữ liệu xuất đi phải sử dụng **khóa đã thống nhất**.

### 6.1. Ignore blank khác với bắt buộc nhập

Trong Settings, tùy chọn **Ignore blank** thường cho phép ô để trống theo cơ chế của quy tắc. Nó **không phải** công cụ bảo đảm tất cả trường bắt buộc đã được điền trước khi phát hành file.

Ví dụ người nhập để trống `StoreCode` và chỉ điền `Quantity=2`: giá trị số lượng có thể hợp lệ đối với rule của nó, nhưng **dòng giao dịch chưa hoàn chỉnh**. Cần kiểm soát hoàn chỉnh cả dòng ở bước kiểm tra sau nhập.

Khi một trường tùy chọn có thể rỗng, phải ghi rõ “được phép bỏ trống” trong hợp đồng dữ liệu thay vì đánh dấu mọi ô rỗng là lỗi.

### 6.2. Trường hợp danh mục thay đổi

Khi thêm cửa hàng mới `CT01`:

1. Người quản lý xác nhận đây là mã hợp lệ.
2. Thêm vào `tblStore`, giữ định dạng Text.
3. Xác nhận `DV_StoreCodes` nhận mã mới.
4. Thử chọn CT01 ở **một dòng nhập mới**.
5. Đánh giá liệu các bản ghi lịch sử đã được lưu/đã công bố có bị thay đổi ý nghĩa không.
6. Nếu CT01 chỉ có hiệu lực từ một ngày tương lai, một **List chỉ chứa mã** chưa đủ để kiểm tra hiệu lực theo ngày; cần thêm công thức quy tắc hoặc bước đối soát với danh mục hiệu lực.

## 7. Ràng buộc ngày, số nguyên, giá và tỷ lệ chiết khấu

### 7.1. Ngày giao dịch trong tháng 11/2026

Chọn `NhapLieu!A2:A501`:

- `Allow: Date`.
- `Data: between`.
- `Start date: =DATE(2026,11,1)`.
- `End date: =DATE(2026,11,30)`.
- `Error Alert: Stop`, ví dụ “Chỉ nhận ngày trong kỳ 11/2026”.

Excel lưu ngày hợp lệ dưới dạng **giá trị ngày/số sê-ri ngày**, dù ô được định dạng `dd/mm/yyyy`. Nhập chuỗi trông giống ngày không bảo đảm được hiểu là ngày thật, đặc biệt khi nhập qua CSV hoặc khác locale.

**Kiểm tra sau nhập:** dùng `ISNUMBER(A2)` và khoảng ngày để phát hiện ô chứa text thay vì ngày hợp lệ. Trước khi dùng dữ liệu trong BI cần chuẩn hóa múi giờ và ngày nghiệp vụ, không lấy ngày máy tính đang mở file làm mặc định.

### 7.2. Số lượng là số nguyên

Chọn `F2:F501`:

- `Allow: Whole number`.
- `Data: between`, `Minimum: 1`, `Maximum: 50`.
- Thông báo: “Nhập số nguyên từ 1 đến 50”.

Thử nghiệm:

| Nhập thử | Kết quả với Stop | Giải thích |
|---|---|---|
| `2` | Hợp lệ | Số nguyên trong khoảng |
| `50` | Hợp lệ | Giá trị biên trên được phép |
| `0` | Không hợp lệ | Nhỏ hơn 1 |
| `51` | Không hợp lệ | Lớn hơn 50 |
| `2,5` (số thập phân theo locale) | Không hợp lệ | Không phải số nguyên |
| `-3` | Không hợp lệ | Số âm ngoài miền |

Đừng chỉ đặt **Number Format** không có phần thập phân: ô chứa 2,5 có thể hiển thị 3 do định dạng nhưng dữ liệu thật vẫn là 2,5. Ràng buộc phải kiểm tra **giá trị**, không chỉ cách hiển thị.

### 7.3. Đơn giá dạng Decimal

Chọn `G2:G501`:

- `Allow: Decimal`.
- `Data: between`.
- `Minimum: 0.01`, `Maximum: 500` theo dấu thập phân mà Excel chấp nhận.
- `Error Alert: Stop`, ví dụ “Đơn giá phải lớn hơn 0 và không vượt 500 nghìn VND/đơn vị”.

**Đơn vị của cột là nghìn VND**, nên giá `100` nghĩa là **100.000 VND/đơn vị**. Nếu người nhập điền `100000` với ý định đơn vị VND, rule sẽ chặn vì lớn hơn 500 — đây là dấu hiệu cần làm rõ đơn vị thay vì tự tăng giới hạn.

### 7.4. Chiết khấu dạng Decimal và định dạng Percentage

Chọn `H2:H501`:

- `Allow: Decimal`.
- `Data: between`, `Minimum: 0`, `Maximum: 0.30`.
- Định dạng ô thành **Percentage**, ví dụ hiển thị `10%`.
- Thông báo: “Nhập 0%–30%; ví dụ 10%”.

Khi một ô lưu `0,10`, công thức `1 − H2` cho kết quả `0,90`. Không nhập `10` như một giá trị số thô rồi mong công thức hiểu là 10%; cần kiểm tra giá trị ô và cách Excel diễn giải tỷ lệ theo định dạng/locale.

Ví dụ:

- `0%`: hợp lệ.
- `10%`: hợp lệ.
- `30%`: hợp lệ ở biên trên.
- `50%`: không hợp lệ theo chính sách của biểu mẫu.
- Giá trị âm hoặc lớn hơn `1`: không hợp lệ.

**Không nhầm % với điểm phần trăm:** tăng từ 10% lên 12% là tăng **2 điểm phần trăm**, không phải tăng 2% tương đối.

### 7.5. Ràng buộc độ dài OrderID

Nếu mã đơn chưa có trong danh mục trước khi nhập, **không dùng List cố định** cho OrderID. Có thể chọn `C2:C501`:

- `Allow: Text length`.
- `Data: between`, từ **2** đến **20** ký tự.
- Thông báo: “Nhập mã đơn đã phát sinh; từ 2 đến 20 ký tự, không thêm khoảng trắng”.

Text length chỉ kiểm tra **độ dài**, không tự bảo đảm mã có tiền tố, không có khoảng trắng, hay là mã đơn thực sự tồn tại. Nếu cần quy tắc phức tạp, dùng **Custom** và bước kiểm tra ở nguồn nghiệp vụ.

## 8. Custom Validation: ràng buộc theo công thức

### 8.1. Cách hoạt động

Khi `Allow: Custom`, Excel đánh giá một công thức tham chiếu tới ô đang nhập và các ô liên quan. Quy tắc được chấp nhận khi biểu thức cho **TRUE** theo cơ chế kiểm tra của Excel.

Ví dụ với `C2`, muốn giới hạn mã từ 2–20 ký tự và tránh khoảng trắng đầu/cuối, có thể dùng:

~~~excel
=AND(LEN(C2)>=2,LEN(C2)<=20,C2=TRIM(C2))
~~~

Chọn `C2:C501` trước khi đặt công thức ở ô đầu **C2** để tham chiếu tương đối dịch chuyển theo từng dòng. Cần kiểm tra thực tế bằng việc nhập mã có một dấu cách đầu/cuối; `TRIM` không bao quát mọi ký tự khoảng trắng Unicode, nên không thay thế bước chuẩn hóa từ nguồn nhập ngoài.

**Tham chiếu:**

- `C2`: tự dịch theo ô khi áp dụng xuống nhiều dòng.
- `$C2`: cố định cột C, cho phép hàng thay đổi.
- `$C$2`: cố định cả cột và hàng.
- Khi viết công thức cho một vùng, luôn kiểm tra **ô góc trên bên trái** là đúng ô tham chiếu trong công thức.

### 8.2. Kiểm tra khóa dòng không trùng

Trong ví dụ, một dòng được nhận diện bởi (`StoreCode`, `OrderID`, `LineNo`). Nếu đã nhập StoreCode và OrderID trước rồi mới nhập LineNo, có thể đặt **Custom Validation tại D2:D501**:

~~~excel
=AND(
  $B2<>"",
  $C2<>"",
  ISNUMBER(D2),
  D2=INT(D2),
  D2>=1,
  D2<=99,
  COUNTIFS($B$2:$B$501,$B2,
           $C$2:$C$501,$C2,
           $D$2:$D$501,D2)=1
)
~~~

Ý nghĩa:

- `$B2` và `$C2` không được trống.
- `D2` là số nguyên trong khoảng 1–99.
- Cùng cửa hàng + cùng đơn + cùng số dòng chỉ được có **một dòng hiện hành** trong vùng nhập.

Trong bảng mẫu, `HCM01 / O101 / LineNo=1` và `HCM01 / O101 / LineNo=2` đều hợp lệ. Nếu thêm lại `HCM01 / O101 / LineNo=1`, quy tắc sẽ chặn khi **nhập trực tiếp vào ô D** với Error Alert kiểu Stop.

**Giới hạn quan trọng:** nếu người dùng nhập D trước B/C, quy tắc trên có thể từ chối; do đó cần quy định **thứ tự nhập** hoặc chọn thiết kế nhập liệu khác. Ngoài ra, thay đổi StoreCode hoặc OrderID **sau khi** đã nhập LineNo có thể tạo trùng mà Data Validation của D **không tự chạy lại**. Vì vậy, kiểm tra trùng trên **toàn bộ bảng** vẫn bắt buộc trước khi công bố.

Nếu dùng Excel Table có hàng vượt quá 501, phải mở rộng vùng kiểm tra hoặc thay bằng cấu trúc kiểm tra phù hợp. Không tuyên bố khóa duy nhất chỉ dựa vào vùng cố định đã hết phạm vi.

### 8.3. Kiểm tra trạng thái COMPLETED phải có trường bắt buộc

Một ví dụ quy tắc áp dụng ở `I2:I501`, nếu người dùng được phép nhập trực tiếp trạng thái và cần chặn việc chuyển thành COMPLETED khi dữ liệu còn thiếu:

~~~excel
=OR(
  I2<>"COMPLETED",
  AND(ISNUMBER($A2),$B2<>"",$C2<>"",
      ISNUMBER($D2),$E2<>"",
      ISNUMBER($F2),ISNUMBER($G2),ISNUMBER($H2))
)
~~~

Ví dụ này **chỉ minh họa phụ thuộc trường**, không thay thế rule **List** ở cùng ô. Mỗi ô thường được cấu hình **một loại Data Validation** tại một thời điểm. Vì thế, nếu trạng thái phải **vừa thuộc danh mục vừa thỏa điều kiện hoàn chỉnh**, có thể:

- Dùng **Custom** kết hợp `COUNTIF` kiểm trạng thái trong danh mục và kiểm trường bắt buộc; khi đó không có danh sách chọn kiểu List trực tiếp trên cùng rule.
- Hoặc giữ **List** giúp nhập trạng thái dễ dàng, rồi kiểm tra tính hoàn chỉnh bằng **cột audit/pipeline** và chỉ công bố khi PASS.
- Hoặc dùng form/ứng dụng nhập liệu có cơ chế kiểm nhiều điều kiện trước khi lưu.

**Không chồng nhiều rule lên một ô rồi giả định Excel sẽ áp dụng tất cả.** Phải quyết định quy tắc ưu tiên và kiểm tra sau nhập.

### 8.4. Khi công thức Custom không phù hợp

Công thức quá dài, tham chiếu nhiều sheet, phụ thuộc bản ghi khác hoặc cần xử lý dữ liệu theo thời gian có thể khó duy trì. Nếu hệ thống cần ràng buộc nhiều bảng, giao dịch đồng thời và quyền truy cập chặt, Excel có thể chỉ là **giao diện nhập tạm**. Cần cân nhắc dùng cơ sở dữ liệu hoặc ứng dụng nhập liệu có ràng buộc khóa, danh mục và quyền ở phía máy chủ.

## 9. Danh sách chọn phụ thuộc (dependent drop-down)

Một yêu cầu thường gặp: chọn **Cửa hàng** ở B2, sau đó danh sách **Sản phẩm** ở E2 chỉ chứa sản phẩm được phép bán tại cửa hàng đó.

### 9.1. Bảng ánh xạ giả lập

Tạo `tblStoreProduct` trên `DanhMuc`:

| StoreCode | ProductCode |
|---|---|
| HCM01 | P001 |
| HCM01 | P010 |
| HN01 | P001 |
| HN01 | P020 |
| DN01 | P010 |
| DN01 | P020 |

Với bảng này, khi B2 là HCM01, danh sách sản phẩm hợp lệ chỉ là **P001** và **P010**.

Lưu ý: các năm/tháng hoặc cửa hàng khác có thể có **danh sách hiệu lực khác**; bảng này chỉ là một ví dụ tĩnh. Nếu mã sản phẩm được phép theo ngày, bảng ánh xạ phải có ngày hiệu lực và kiểm tra theo `SaleDate`.

### 9.2. Một cách làm trên Excel có dynamic arrays

Ở một khu vực phụ của worksheet `DanhMuc`, dùng công thức tạo danh sách cho **ô nhập B2 hiện tại** (ví dụ `DanhMuc!J2`):

~~~excel
=SORT(UNIQUE(FILTER(tblStoreProduct[ProductCode],
                   tblStoreProduct[StoreCode]=NhapLieu!B2,"")))
~~~

Khi Excel hỗ trợ `FILTER`, `UNIQUE`, `SORT` và spill range, kết quả tại J2 có thể trải xuống nhiều ô. Tạo tên vùng `DV_ProductsForSelectedStore` trỏ đến vùng spill `=DanhMuc!$J$2#`, rồi dùng `Source: =DV_ProductsForSelectedStore` cho **Data Validation List ở E2**.

**Kiểm tra thực tế:**

1. B2 = HCM01 → danh sách P001, P010.
2. B2 = DN01 → danh sách P010, P020.
3. B2 = HN01 → danh sách P001, P020.
4. B2 là mã không hợp lệ → danh sách không được trình bày thành một mã giả hoặc thông báo sai; cần xử lý trạng thái trống.
5. Nếu E2 đang là P010 và đổi B2 từ HCM01 sang HN01, **P010 trở thành không hợp lệ** nhưng giá trị cũ trong E2 có thể vẫn còn; phải kiểm tra và yêu cầu chọn lại.

**Giới hạn:** cấu hình spill trên chỉ dành cho **một dòng nhập tương tác B2/E2**. Nó **không tự áp dụng riêng cho hàng trăm dòng B3/E3, B4/E4…** vì tất cả sẽ tham chiếu cùng vùng helper. Để dùng cho bảng nhập hàng loạt, cần thiết kế helper theo hàng, công thức kiểm sau nhập hoặc một giải pháp form/automation đã được kiểm thử. Không sao chép nguyên `=DV_ProductsForSelectedStore` xuống toàn cột E rồi mặc định mỗi dòng sẽ lọc theo cửa hàng của chính nó.

### 9.3. Cách cũ dùng INDIRECT cần cân nhắc

Một số hướng dẫn sử dụng `INDIRECT` kết hợp các vùng tên theo danh mục cha. Cách đó có thể phù hợp với bộ danh mục nhỏ, ổn định, nhưng dễ hỏng khi tên chứa khoảng trắng/ký tự không hợp lệ, khi danh mục đổi hoặc có quá nhiều mã. `INDIRECT` còn là hàm volatile trong Excel và có thể ảnh hưởng hiệu năng.

Với BI cần danh mục chuẩn và lịch sử, nên ưu tiên **bảng ánh xạ có khóa rõ ràng**, và luôn chạy **kiểm tra tổ hợp StoreCode–ProductCode** sau nhập. Danh sách chọn phụ thuộc là trợ giúp người dùng, không phải bằng chứng duy nhất rằng cặp mã đã được xác thực.

## 10. Input Message và Error Alert: giúp nhập đúng từ đầu

### 10.1. Thông điệp hướng dẫn nên cụ thể

| Cột | Input Message đề xuất | Error Alert đề xuất |
|---|---|---|
| `SaleDate` | “Chỉ nhập ngày giao dịch trong 11/2026” | “Ngày ngoài kỳ hoặc không hợp lệ” |
| `StoreCode` | “Chọn mã cửa hàng từ danh mục” | “Không chấp nhận mã ngoài danh mục” |
| `LineNo` | “Nhập số dòng của đơn, không trùng trong cùng đơn” | “Số dòng không hợp lệ hoặc đã tồn tại” |
| `Quantity` | “Nhập số nguyên từ 1 đến 50” | “Số lượng phải là số nguyên 1–50” |
| `UnitPrice_kVND` | “Đơn vị: nghìn VND, từ 0,01 đến 500” | “Đơn giá ngoài giới hạn” |
| `DiscountRate` | “Nhập từ 0% đến 30%, ví dụ 10%” | “Mức giảm giá vượt chính sách” |
| `Status` | “Chọn COMPLETED/PENDING/CANCELLED” | “Trạng thái không thuộc danh mục chuẩn” |

Các thông điệp nên nói **cần nhập gì và làm thế nào sửa lỗi**, không chỉ ghi “ERROR!”. Khi người dùng thấy lỗi, họ phải biết quay lại danh mục nào hoặc hỏi ai.

### 10.2. Stop, Warning và Information

| Kiểu Error Alert | Hành vi khi nhập trực tiếp sai rule | Dùng cho |
|---|---|---|
| **Stop** | Không chấp nhận giá trị sai theo luồng nhập trực tiếp được kiểm soát | Mã cửa hàng, trạng thái, số lượng, giới hạn chiết khấu |
| **Warning** | Cảnh báo nhưng người dùng có thể quyết định tiếp tục với giá trị không hợp lệ | Trường hợp ngoại lệ được phép, cần lưu dấu và audit |
| **Information** | Thông báo và cho phép người dùng chấp nhận giá trị sai | Hướng dẫn nhẹ, không nên dùng cho kiểm soát bắt buộc |

Nếu chính sách quy định `DiscountRate ≤ 30%` thì **Warning không phải chặn cứng**. Khi cần ngoại lệ được duyệt, nên có quy trình ghi lý do/người phê duyệt và cột kiểm soát ngoại lệ, không chỉ để người dùng bấm bỏ qua cảnh báo.

### 10.3. Chọn màu và bảo vệ ô

- Tô màu nhẹ vùng **người dùng được nhập**, không tô mọi ô quá nhiều màu.
- Khóa ô công thức hoặc danh mục được quản trị, nhưng vẫn để ô nhập liệu mở khóa phù hợp.
- **Protect Sheet** giúp hạn chế sửa rule/công thức ngoài ý muốn, nhưng không thay thế bảo mật hệ thống hoặc kiểm tra dữ liệu.
- Có cột trạng thái **OK / NEED_REVIEW** rõ ràng, không chỉ dựa vào màu đỏ/xanh vì khả năng truy cập.

## 11. Giới hạn khi sao chép, dán và nạp dữ liệu tự động

### 11.1. Data Validation không phải “tường chắn” mọi đường nhập

Data Validation thường hiệu quả khi người dùng **gõ trực tiếp** vào ô đã cấu hình. Tuy nhiên trong thực tế:

- **Copy/Paste** có thể đưa giá trị không hợp lệ vào ô hoặc thay thế cả quy tắc Validation của ô đích, tùy thao tác và phiên bản.
- **Paste Values** không nên được mặc định là luôn kích hoạt đúng toàn bộ cơ chế kiểm nhập như gõ tay; phải kiểm thử.
- **Thay ô tham chiếu** có thể làm dữ liệu đã nhập trước đó trở nên không hợp lệ; ví dụ đổi StoreCode sau khi chọn ProductCode.
- **Power Query, kết nối ngoài, macro hoặc quy trình tự động** có thể làm mới/ghi dữ liệu mà không đi qua hộp cảnh báo nhập tay.
- Một danh mục được sửa hoặc mã bị ngừng hiệu lực có thể khiến các lựa chọn cũ không còn hợp lệ cho giao dịch mới.
- Người nhập có thể xóa Data Validation nếu file hoặc sheet cho phép sửa cấu trúc.

Do đó, người xây file BI cần xác định **đường đi của dữ liệu**: người dùng gõ trực tiếp, dán từ CSV, tải qua Power Query hay có quy trình import riêng.

### 11.2. Kiểm tra lại bằng Circle Invalid Data và công thức

Trên những phiên bản Excel desktop hỗ trợ, có thể dùng **Data → Data Validation → Circle Invalid Data** để tìm các ô đang có giá trị trái với rule. Vị trí menu và mức hỗ trợ phụ thuộc phiên bản; không xem công cụ này là phương pháp thay thế hoàn toàn công thức audit.

Cách đáng tin cậy hơn cho quy trình BI là có **cột kiểm tra tự động** trên tất cả dòng, sau đó chặn phát hành nếu tồn tại lỗi trọng yếu.

### 11.3. Quy trình nhập file ngoài

Khi nhận CSV hoặc file do đối tác cung cấp:

1. Nạp vào một **vùng staging** hoặc dùng Power Query, không dán đè lên danh mục quản trị.
2. Ép **kiểu dữ liệu có chủ đích**: ngày, số lượng, tiền, tỷ lệ; mã giữ dạng Text.
3. Chuẩn hóa khoảng trắng/kiểu mã bằng quy tắc đã duyệt, không tự gộp hai mã khác nhau.
4. Kiểm tra tồn tại mã cửa hàng, sản phẩm, trạng thái và hiệu lực theo kỳ.
5. Kiểm tra trùng khóa, miền giá trị, trường bắt buộc và chênh lệch tổng.
6. Chỉ chuyển sang tập dữ liệu chính thức khi tất cả lỗi bắt buộc đã xử lý hoặc có phê duyệt ngoại lệ.

Data Validation vẫn hữu ích cho **giao diện nhập tay**, nhưng các bước staging và audit mới là phần không thể thiếu cho dữ liệu đi vào mô hình BI.

## 12. Công thức kiểm soát sau nhập

Giả định vùng dữ liệu đã được chuyển thành Excel Table tên `tblInput`, với các tiêu đề cột như mục 4.2. Các công thức dưới đây có thể dùng dạng tham chiếu ô cho dễ theo dõi; khi sử dụng trong Table thật có thể chuyển sang structured references.

### 12.1. Tính Net ở cột J

Tại `J2`:

~~~excel
=IF(COUNTBLANK(A2:I2)>0,"",ROUND(F2*G2*(1-H2),2))
~~~

Kéo xuống các dòng còn lại. Nếu chưa điền đủ A:I, Net được để trống. Trong dữ liệu đã hoàn chỉnh, J2:J6 lần lượt là **180, 200, 120, 304, 204** nghìn VND.

Công thức **không tự loại** PENDING hoặc CANCELLED; nó tính giá trị giả định của dòng. KPI doanh thu thuần đã hoàn tất phải lọc Status = COMPLETED.

**Lưu ý:** nếu dữ liệu dán vào chứa text ở F/G/H, công thức có thể trả lỗi; không nên dùng `IFERROR(...,0)` để làm lỗi âm thầm biến thành doanh thu bằng 0. Nên báo lỗi và sửa dữ liệu nguồn trước khi tính KPI.

### 12.2. Kiểm tra miền ngày

Tại ô kiểm tra bổ sung, ví dụ `K2`:

~~~excel
=IF(AND(ISNUMBER(A2),
        A2>=DATE(2026,11,1),
        A2<=DATE(2026,11,30)),
    "OK","INVALID_DATE")
~~~

Nếu người dùng nhập chuỗi `"03/11/2026"` mà Excel không nhận là ngày thực, `ISNUMBER(A2)` giúp phát hiện trường hợp này.

### 12.3. Kiểm tra mã danh mục

Ví dụ `L2`:

~~~excel
=IF(AND(COUNTIF(tblStore[StoreCode],B2)=1,
        COUNTIF(tblProduct[ProductCode],E2)=1,
        COUNTIF(tblStatus[Status],I2)=1),
    "OK","INVALID_CODE")
~~~

Điều kiện `=1` đồng thời phát hiện **mã không có** (`0`) và **mã trùng trong danh mục** (lớn hơn `1`). Công thức giả định các bảng danh mục có cột được đặt tên đúng.

Nếu bảng danh mục có nhiều phiên bản hiệu lực theo ngày, `COUNTIF` đơn giản chưa đủ; cần kiểm tra **mã + thời gian hiệu lực** và quy tắc duy nhất tại ngày giao dịch.

### 12.4. Kiểm tra khóa dòng duy nhất trên toàn bảng

Ví dụ `M2`:

~~~excel
=IF(OR(B2="",C2="",D2=""),
    "MISSING_KEY",
    IF(COUNTIFS(tblInput[StoreCode],B2,
                tblInput[OrderID],C2,
                tblInput[LineNo],D2)=1,
       "OK","DUPLICATE_KEY"))
~~~

Đây là kiểm tra **sau nhập**, vẫn có tác dụng khi dữ liệu được dán hoặc khi thay StoreCode/OrderID sau khi điền LineNo. Tuy nhiên, nó dựa trên tập dữ liệu **hiện có trong bảng**; nếu dữ liệu thật nằm ngoài `tblInput` hoặc đồng thời có các bản lịch sử, cần điều chỉnh phạm vi và cách xác định phiên bản hiện hành.

### 12.5. Kiểm tra miền số lượng, giá và chiết khấu

Ví dụ `N2`:

~~~excel
=IF(
  IFERROR(
    AND(ISNUMBER(D2),D2=INT(D2),D2>=1,D2<=99,
        ISNUMBER(F2),F2=INT(F2),F2>=1,F2<=50,
        ISNUMBER(G2),G2>=0.01,G2<=500,
        ISNUMBER(H2),H2>=0,H2<=0.30),
    FALSE),
  "OK","INVALID_NUMBER")
~~~

Dùng `IFERROR` ở **cột audit** để giá trị nhập lỗi kiểu không biến thành lỗi công thức không đọc được. Đây là cơ chế **báo lỗi**, không tự sửa dữ liệu thành 0.

### 12.6. Kiểm tra hoàn chỉnh và tổ hợp cửa hàng–sản phẩm

Ví dụ `O2`:

~~~excel
=IF(COUNTBLANK(A2:I2)=0,"OK","INCOMPLETE")
~~~

Nếu sử dụng danh sách phụ thuộc theo mục 9, có thể kiểm tra cặp mã trong `tblStoreProduct`:

~~~excel
=IF(
  COUNTIFS(tblStoreProduct[StoreCode],B2,
           tblStoreProduct[ProductCode],E2)=1,
  "OK","INVALID_STORE_PRODUCT")
~~~

Ví dụ `HCM01/P001` hợp lệ; `HN01/P010` **không hợp lệ trong bảng ánh xạ giả lập**, dù cả `HN01` lẫn `P010` đều là **mã hợp lệ riêng lẻ**. Điều này cho thấy việc có hai drop-down độc lập chưa đủ để bảo đảm **tổ hợp** hợp lệ.

### 12.7. Chỉ công bố dòng đủ điều kiện

Một quy tắc phát hành có thể yêu cầu **mọi cột kiểm tra bắt buộc đều “OK”**. Với quy trình nhập bằng Excel, nên có một cột tổng hợp `RowCheck` trả:

- `OK`: các trường bắt buộc, miền giá trị, mã và khóa đều hợp lệ.
- `NEED_REVIEW`: có ít nhất một quy tắc chưa đạt.

Đừng chỉ đếm số dòng `RowCheck = "OK"`; cần lập danh sách chi tiết các dòng bị loại, nguyên nhân và người xử lý. Nếu số liệu được dùng làm báo cáo chính thức, cần ghi mốc dữ liệu và trạng thái nghiệm thu.

**Đối soát KPI trên dữ liệu mẫu:**

~~~excel
=SUMIFS(tblInput[Net_kVND],
        tblInput[Status],"COMPLETED")
~~~

Kết quả mong đợi: **684 nghìn VND** khi toàn bộ các dòng mẫu hợp lệ. Trong phiên bản Excel có dynamic arrays, số đơn hoàn tất riêng biệt có thể tính bằng:

~~~excel
=IFERROR(
  ROWS(
    UNIQUE(
      FILTER(tblInput[OrderID],
             (tblInput[Status]="COMPLETED")
             *(tblInput[OrderID]<>""))
    )
  ),
  0
)
~~~

Kết quả trên tập mẫu là **2**. Công thức dùng `OrderID` riêng chỉ vì ví dụ có **một nguồn POS_A** và mã đơn không trùng giữa các cửa hàng; với dữ liệu đa nguồn hoặc mã chỉ duy nhất trong cửa hàng, cần tạo **khóa đơn chuẩn đầy đủ**, không đếm distinct chỉ theo chuỗi mã.

## 13. Kiểm thử nghiệm thu biểu mẫu Data Validation

| Mã | Thử nghiệm | Kết quả kỳ vọng |
|---|---|---|
| **AC-01** | Mở danh sách `StoreCode` | Có HCM01, HN01, DN01; không có mã ngoài danh mục |
| **AC-02** | Nhập trực tiếp `HCM99` với Stop | Bị chặn, có thông báo cách sửa |
| **AC-03** | Thêm mã CT01 vào `tblStore` và cập nhật nguồn đúng | Danh sách nhận CT01 sau khi kiểm tra khả năng mở rộng |
| **AC-04** | Nhập ngày 30/11/2026 | Hợp lệ ở ranh giới cuối kỳ |
| **AC-05** | Nhập ngày 01/12/2026 | Bị chặn hoặc audit `INVALID_DATE` |
| **AC-06** | Nhập số lượng 1, 50, 0, 51 và 2,5 | Chỉ 1 và 50 hợp lệ |
| **AC-07** | Nhập giá 100, −10 và 600 nghìn VND | Chỉ 100 hợp lệ theo miền |
| **AC-08** | Nhập discount 0%, 10%, 30%, 50% | 0%, 10%, 30% hợp lệ; 50% bị chặn |
| **AC-09** | Nhập trạng thái `DONE` | Không hợp lệ; phải dùng trạng thái chuẩn |
| **AC-10** | Nhập lại khóa `HCM01/O101/LineNo=1` | Phát hiện trùng qua Custom hoặc audit |
| **AC-11** | Đổi `StoreCode` sau khi nhập `LineNo` làm khóa bị trùng | Cột audit phát hiện, không chỉ trông chờ validation cũ |
| **AC-12** | Dán mã cửa hàng hoặc discount ngoài miền vào vùng nhập | Kiểm tra sau nhập phát hiện lỗi ngay cả khi cảnh báo không bật |
| **AC-13** | Để trống một trường bắt buộc | Cột hoàn chỉnh báo `INCOMPLETE`; không đưa vào báo cáo |
| **AC-14** | Chọn HN01 rồi chọn P010 trong bài toán sản phẩm phụ thuộc | Báo `INVALID_STORE_PRODUCT` |
| **AC-15** | Đổi cửa hàng sau khi chọn ProductCode | Kiểm tra lại cặp mã; yêu cầu chọn lại nếu không hợp lệ |
| **AC-16** | Dữ liệu mẫu 5 dòng | Net tổng 1.008, Net COMPLETED 684, qty COMPLETED 7, đơn COMPLETED duy nhất 2 |
| **AC-17** | Mở file mới/dòng mới hoặc sau khi refresh | Rule, danh mục và công thức vẫn hoạt động đúng phạm vi |
| **AC-18** | Kiểm tra quyền sửa danh mục/công thức | Người nhập chỉ sửa vùng được phép; công thức không bị thay tay |

Những ca nói “bị chặn” là kỳ vọng **khi nhập trực tiếp vào ô đã bật Error Alert Stop và rule hoạt động đúng**. Dữ liệu dán hoặc do hệ thống nạp có thể đi qua con đường khác, nên phải có **kiểm tra sau nhập** riêng.

Mỗi ca cần lưu: phiên bản Excel, dữ liệu nhập thử, cách thao tác (gõ/dán/import), quy tắc, kết quả thực tế, kết quả kỳ vọng và PASS/FAIL. Đối với thay đổi quy tắc, cần chạy lại cả các ca biên.

## 14. Vận hành và quản trị một biểu mẫu nhập liệu BI

### 14.1. Tách người quản lý danh mục và người nhập

| Vai trò | Trách nhiệm |
|---|---|
| **Chủ nghiệp vụ** | Duyệt miền số lượng, giá, giảm giá và cách xử lý ngoại lệ |
| **Người quản lý danh mục** | Tạo/sửa mã cửa hàng, sản phẩm, trạng thái, hiệu lực |
| **Người thiết kế biểu mẫu** | Cấu hình Validation, công thức và kiểm thử |
| **Người nhập dữ liệu** | Chọn đúng mã, nhập theo quy định, phản hồi ngoại lệ |
| **Người kiểm tra BI** | Chạy audit, đối soát và quyết định trạng thái dữ liệu sẵn sàng công bố |

Nếu danh mục được đồng bộ từ hệ thống khác, file Excel nên chỉ là bản **tham chiếu được refresh có kiểm soát**, không tự trở thành nguồn chính thức cho việc cấp mã.

### 14.2. Quy trình phát hành dữ liệu

~~~mermaid
flowchart TD
    A[Danh mục và chính sách nghiệp vụ] --> B[Tạo file Excel với Validation]
    B --> C[Người dùng nhập/chọn dữ liệu]
    C --> D[Kiểm tra lại tất cả dòng và mã nguồn]
    D --> E{Tất cả rule bắt buộc đạt?}
    E -- Không --> F[Danh sách lỗi, người xử lý và kiểm tra lại]
    F --> C
    E -- Có --> G[Đối soát số dòng, khóa và KPI]
    G --> H{Tổng và phạm vi đúng?}
    H -- Không --> F
    H -- Có --> I[Chốt phiên bản dữ liệu nhập]
    I --> J[Đưa vào mô hình BI/Power BI/Tableau/Looker]
~~~

Không cần một bước duyệt thủ công cho mọi ô, nhưng phải có **quy tắc dừng** rõ: dữ liệu chưa đạt những ràng buộc bắt buộc không được âm thầm trở thành số liệu chính thức.

### 14.3. Metadata nên lưu

- `template_version`: phiên bản file và quy tắc Data Validation.
- `catalog_version`: phiên bản danh mục dùng khi nhập.
- `business_period` và `timezone`: kỳ, múi giờ của ngày nghiệp vụ.
- `submitted_by` và `submitted_at`: người và thời điểm nộp.
- `validated_at`, `validation_status`, `error_count`: kết quả kiểm tra.
- `import_batch_id` hoặc `source_file_id`: truy vết khi chuyển sang kho dữ liệu.
- `approved_by`, `approved_at`: khi cần nghiệm thu/phát hành.

Khi danh mục mã thay đổi hoặc quy tắc giảm giá đổi từ 30% sang một mức mới, nên phát hành phiên bản biểu mẫu/biên bản thay đổi; không sửa file cũ rồi không thể giải thích vì sao giao dịch trước đây được chấp nhận.

## 15. Bài tập vận dụng độc lập

Dùng **chính các danh mục và miền quy tắc của bài**:

- Cửa hàng: HCM01, HN01, DN01.
- Sản phẩm: P001, P010, P020.
- Trạng thái: COMPLETED, PENDING, CANCELLED.
- Ngày trong 01–30/11/2026, số lượng nguyên từ 1 đến 50, giá 0,01–500 nghìn VND, giảm giá 0%–30%.
- Mỗi dòng có khóa (`StoreCode`, `OrderID`, `LineNo`), tiền tính bằng **nghìn VND**.
- Bộ dữ liệu dưới đây **độc lập** với bảng mẫu ở mục 4, không cộng dồn hai tập.

**Dữ liệu người học cần nhập:**

| Ngày | StoreCode | OrderID | LineNo | ProductCode | Quantity | UnitPrice_kVND | DiscountRate | Status |
|---|---|---|---:|---|---:|---:|---:|---|
| 11/11/2026 | HCM01 | R201 | 1 | P001 | 3 | 80 | 10% | COMPLETED |
| 11/11/2026 | HCM01 | R201 | 2 | P010 | 1 | 150 | 0% | COMPLETED |
| 12/11/2026 | DN01 | R202 | 1 | P020 | 2 | 60 | 5% | PENDING |

**Các lượt nhập thử không hợp lệ (thực hiện riêng, không ghi vào ba dòng hợp lệ):**

| Lượt thử | Giá trị đề xuất | Vì sao cần kiểm tra |
|---|---|---|
| T1 | `Quantity = 0` | Ngoài khoảng số nguyên 1–50 |
| T2 | `DiscountRate = 40%` | Vượt 30% |
| T3 | `StoreCode = HCM99` | Mã không có trong danh mục |
| T4 | Thêm lại dòng `HCM01/R201/LineNo=1` | Trùng khóa nghiệp vụ |
| T5 | Chọn `HN01` và `P010` | Cặp mã không có trong `tblStoreProduct` của mục 9 |
| T6 | Dán giá trị `DiscountRate = 50%` bằng Paste Values | Thử phát hiện bằng audit dù thao tác dán vượt qua Validation |

**Yêu cầu:**

1. Tạo các danh mục nguồn dưới dạng Excel Table và ba Defined Name cho Store, Product, Status.
2. Thiết lập List cho StoreCode, ProductCode và Status; thiết lập Date, Whole number, Decimal cho các cột còn lại.
3. Thêm Input Message và Error Alert kiểu Stop cho ít nhất ba cột; mô tả một tình huống có thể dùng Warning nếu có ngoại lệ được phê duyệt.
4. Tính Net từng dòng, tổng Net cả ba dòng và Net của các dòng COMPLETED.
5. Tính số dòng COMPLETED và số đơn COMPLETED riêng biệt; giải thích vì sao hai con số có thể khác nhau.
6. Kiểm tra các lượt T1–T6. Với T4 và T6, giải thích vì sao **cột audit** vẫn cần thiết.
7. Nêu hai giới hạn của Data Validation khi file được dùng làm nguồn cho hệ thống BI, và đề xuất hai kiểm tra trước khi công bố.

### Gợi ý tự đối chiếu

- **R201/1:** `3 × 80 × (1 − 0,10) = 216` nghìn VND.
- **R201/2:** `1 × 150 = 150` nghìn VND.
- **R202/1:** `2 × 60 × (1 − 0,05) = 114` nghìn VND.
- **Tổng Net cả ba dòng = 216 + 150 + 114 = 480 nghìn VND**.
- **Net COMPLETED = 216 + 150 = 366 nghìn VND**; PENDING = 114 chưa tính.
- **Số dòng COMPLETED = 2**, **số đơn COMPLETED duy nhất = 1** (R201 có hai dòng).
- **T1/T2/T3** bị từ chối khi gõ trực tiếp với Stop; **T4** được kiểm qua khóa đầy đủ, kể cả sau sửa các cột khóa; **T5** chỉ sai nếu bài toán áp dụng bảng ánh xạ phụ thuộc ở mục 9; **T6** phải bị audit phát hiện kể cả khi không hiện hộp thoại.
- Kiểm thử dữ liệu trước khi công bố phải bao gồm **miền giá trị, tính duy nhất khóa, độ đầy đủ, danh mục hợp lệ và tổng KPI**. Danh sách chọn chỉ là bước kiểm soát đầu vào.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gõ trực tiếp các trạng thái trong mọi rule List | Khó cập nhật, nhiều cách viết | Quản lý một nguồn `tblStatus` và Defined Name |
| Danh mục có mã trùng hoặc khoảng trắng | Danh sách lặp, tra cứu sai | Làm sạch và kiểm tra uniqueness danh mục |
| Mã sản phẩm có số 0 đầu bị đọc thành số | Mất khóa tham chiếu | Lưu và nhập mã ở kiểu Text |
| Chỉ định dạng Percentage nhưng không ràng buộc | 40% hoặc 400% vẫn có thể vào bảng | Decimal 0–0,30 và audit |
| Chỉ format 0 chữ số thập phân cho Quantity | Giá trị 2,5 bị che thành 3 | Whole number 1–50 |
| Dùng một vùng nguồn danh sách cố định | Mã mới không hiện | Defined Name/Table và kiểm tra mở rộng |
| Chọn sản phẩm trước khi chọn cửa hàng | Danh sách phụ thuộc không khớp | Hướng dẫn thứ tự nhập, kiểm lại cặp mã |
| Đổi cửa hàng sau khi chọn ProductCode | Giá trị cũ có thể không còn hợp lệ | Audit tổ hợp Store–Product, yêu cầu chọn lại |
| Giả định một ô có nhiều rule Validation cùng lúc | Một yêu cầu quan trọng không được áp dụng | Custom tích hợp hoặc audit sau nhập |
| Chỉ dựa vào Error Alert Stop | Bị vượt qua bởi dán/import hoặc sửa rule | Audit toàn bảng, bảo vệ vùng cấu hình |
| Kiểm trùng chỉ trong dòng được gõ | Trùng sau khi sửa mã ở cột khác | Công thức COUNTIFS trên toàn bảng |
| Sử dụng `COUNT(*)` để đếm đơn | Đơn nhiều dòng bị tính nhiều lần | Đếm khóa đơn duy nhất ở đúng grain |
| Tính Net cả PENDING như doanh thu đã hoàn tất | KPI bị thổi phồng | Bộ lọc Status và quy tắc công bố |
| Che mọi lỗi bằng `IFERROR(...,0)` | Sai số liệu mà không có cảnh báo | Phân loại lỗi, giữ dòng chờ xử lý |
| Không giữ phiên bản danh mục và biểu mẫu | Không tái hiện được lý do mã được chấp nhận | Lưu catalog/template version và mốc dữ liệu |

## 17. Checklist trước khi sử dụng file Excel làm nguồn BI

| Câu hỏi | Đạt khi… |
|---|---|
| **Phạm vi** | Kỳ, múi giờ, nguồn và định nghĩa KPI được ghi rõ |
| **Grain** | Mỗi dòng là một đơn vị quan sát đã xác định; khóa nghiệp vụ rõ |
| **Danh mục** | Mã chuẩn, không trùng, dạng Text khi cần; có người sở hữu |
| **List** | Nguồn danh sách dùng chung, hiển thị đúng và cập nhật được |
| **Số/ngày** | Có miền hợp lệ, thông báo rõ và kiểm tra giá trị biên |
| **Custom** | Công thức tham chiếu đúng hàng/cột; không vượt phạm vi |
| **Phụ thuộc** | Đổi trường cha thì kiểm tra lại giá trị trường con |
| **Bảo vệ** | Chỉ vùng đầu vào được sửa, công thức và danh mục có kiểm soát |
| **Paste/import** | Có audit sau nhập dù Validation có thể bị vượt qua |
| **Chất lượng** | Không trùng khóa, không thiếu trường bắt buộc, số dòng đủ |
| **Đối soát** | Tổng Net và số đơn khớp định nghĩa; chỉ tính COMPLETED vào KPI |
| **Công bố** | Có template version, catalog version, trạng thái PASS và as-of |

## 18. Ghi nhớ

**Data Validation và danh sách chọn là lớp kiểm soát đầu tiên tại thời điểm nhập Excel**, giúp giảm mã sai, giá trị ngoài miền và lỗi định dạng trước khi dữ liệu đi vào mô hình BI. Hãy quản lý **danh mục nguồn chuẩn**, chọn đúng loại rule cho từng cột, cấu hình thông báo dễ hiểu và dùng công thức Custom khi cần kiểm tra phụ thuộc/khóa.

Nhưng **ràng buộc nhập tay không thay thế kiểm soát toàn bộ dữ liệu**. Dán, sửa ô liên quan và làm mới từ nguồn ngoài có thể đưa dữ liệu chưa hợp lệ vào file. Vì thế, trước khi xuất sang PivotTable, Power BI, Tableau hay Looker, phải **kiểm tra lại mã, khóa, miền số/ngày, độ đầy đủ, quyền và tổng KPI**, đồng thời lưu phiên bản biểu mẫu và danh mục. Một file nhập liệu tốt không chỉ giúp người dùng nhập nhanh mà còn tạo được dữ liệu **nhất quán, có thể đối soát và đủ tin cậy để ra quyết định kinh doanh**.
