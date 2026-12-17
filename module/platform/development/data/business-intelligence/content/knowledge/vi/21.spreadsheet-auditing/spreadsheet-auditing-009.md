# Bảo vệ vùng công thức và xác định quyền truy cập tệp khi chia sẻ

Một workbook báo cáo có thể tính đúng mọi chỉ số nhưng vẫn trở thành nguồn sai lệch nếu người nhập liệu vô tình ghi đè công thức, xóa sheet tính toán hoặc sửa vùng tổng hợp. Ngược lại, một workbook đã bật **Protect Sheet** vẫn có thể để lộ dữ liệu khách hàng nếu được chia sẻ bằng liên kết công khai hoặc chứa sheet ẩn có thông tin nhạy cảm. Vì vậy, kiểm soát bảng tính cần giải quyết đồng thời hai câu hỏi: **ai được sửa phần nào trong workbook** và **ai được mở, xem, tải xuống hoặc chia sẻ tệp**.

Bài thuộc chương **Kiểm toán bảng tính** của module **BUSINESS_INTELLIGENCE**. Mục đích của module là xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với **Excel, Power BI, Tableau hoặc Looker**. Trong bối cảnh đó, bảo vệ công thức và quản trị quyền truy cập là một phần của kiểm soát chất lượng báo cáo: người dùng phải nhập được dữ liệu được giao, công thức phải được giữ nguyên trong thao tác thông thường, và chỉ người phù hợp mới có quyền xem hoặc chỉnh sửa tệp.

Bài dùng workbook và giao dịch **giả định** để thực hành. Tên người dùng, số tiền, đường dẫn chia sẻ và ma trận quyền chỉ là ví dụ; không đại diện cho chính sách bảo mật của một tổ chức cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khóa ô**, **bảo vệ trang tính**, **bảo vệ cấu trúc workbook**, **mã hóa tệp** và **quyền chia sẻ tệp**.
2. Mở khóa vùng nhập liệu, giữ khóa vùng công thức và tùy chọn ẩn công thức trước khi bật Protect Sheet.
3. Thiết kế workbook để người nhập chỉ sửa vùng được giao, còn công thức và trang tổng hợp được bảo vệ trong thao tác thông thường.
4. Xác định quyền **Can view / Can edit**, người nhận cụ thể, nhóm truy cập, liên kết chia sẻ và quyền kế thừa khi dùng OneDrive, SharePoint hoặc thư mục mạng.
5. Đánh giá rủi ro của liên kết “Anyone”, tệp tải xuống, sheet ẩn, dữ liệu cache, mật khẩu và quyền chia sẻ lại.
6. Kiểm tra workbook trước khi gửi, thử quyền bằng tài khoản phù hợp, thu hồi quyền khi hết nhu cầu và lưu bằng chứng kiểm toán.
7. Nhận biết giới hạn của worksheet protection và chọn giải pháp quản trị dữ liệu phù hợp khi cần bảo mật hoặc phân quyền theo dòng.

## 1. Bảo vệ workbook là nhiều lớp kiểm soát

### 1.1. Năm lớp cần phân biệt

| Lớp kiểm soát | Kiểm soát điều gì? | Ví dụ | Không giải quyết được |
|---|---|---|---|
| **Khóa ô (Locked / Unlocked)** | Ô nào có thể sửa khi sheet được bảo vệ | Vùng nhập mở; vùng công thức khóa | Không có tác dụng bảo vệ độc lập nếu chưa Protect Sheet |
| **Protect Sheet** | Hạn chế thao tác sửa trên một trang tính | Chặn sửa công thức H5:I104 | Không ngăn người có quyền xem đọc dữ liệu trong sheet |
| **Protect Workbook Structure** | Hạn chế thay đổi cấu trúc sheet | Không cho xóa, đổi tên, di chuyển hoặc ẩn/hiện sheet theo cách thông thường | Không mã hóa nội dung tệp, không quản lý danh tính người nhận |
| **Mã hóa tệp / mật khẩu mở tệp** | Bảo vệ khả năng mở nội dung của bản tệp được mã hóa | Encrypt with Password | Không thay thế quản lý quyền từng người trên liên kết cloud |
| **Quyền truy cập tệp/thư mục** | Ai được xem, sửa, tải xuống hoặc chia sẻ qua hệ thống lưu trữ | SharePoint: Can view / Can edit | Không tự bảo vệ công thức trong workbook đã được cấp quyền chỉnh sửa |

Các lớp này bổ sung cho nhau. Ví dụ, **Protect Sheet** giúp giảm lỗi sửa nhầm công thức; **Can view** giới hạn thao tác trên tệp được chia sẻ; mã hóa bằng mật khẩu bảo vệ nội dung của bản tệp khi mở. Không nên dùng tên chung “đã khóa Excel” để khẳng định tất cả các lớp đã được thiết lập.

### 1.2. Hai câu hỏi phải được trả lời riêng

- **Trong workbook:** người dùng có thể nhập giao dịch ở vùng nào, có thể sửa công thức hay cấu trúc sheet không?
- **Ở nơi lưu trữ/chia sẻ:** tài khoản nào có thể mở tệp, xem nội dung, sửa, tải xuống, tạo liên kết hoặc chia sẻ tiếp?

Một nhân viên có quyền **Edit** tệp trên OneDrive vẫn có thể bị giới hạn trong thao tác thông thường bởi sheet đã bảo vệ và các ô đã khóa. Tuy nhiên, quyền Edit ở cấp tệp vẫn có nghĩa người đó có thể làm việc với workbook trong phạm vi quyền của nền tảng, tạo bản sao hoặc tải nội dung nếu chính sách cho phép. **Khóa ô không phải là ranh giới bảo mật dữ liệu.**

### 1.3. Nguyên tắc tối thiểu quyền cần thiết

Mỗi người nhận chỉ nên được cấp quyền phù hợp với nhiệm vụ:

- Người nhập dữ liệu cần sửa vùng nhập được giao.
- Người xem báo cáo chỉ cần quyền xem.
- Người quản trị workbook cần quyền sửa cấu trúc và công thức.
- Người duyệt hoặc kiểm toán bên ngoài chỉ nhận quyền và phạm vi đã được phê duyệt, có thời hạn nếu phù hợp.

Không cấp **Can edit** cho cả nhóm chỉ vì một người cần sửa workbook. Xem xét nhóm bảo mật, thư mục riêng, quy trình nhận dữ liệu hoặc biểu mẫu nhập nếu số người và tần suất cập nhật tăng lên.

## 2. Workbook thực hành và vùng công thức cần bảo vệ

### 2.1. Bố cục ví dụ

Tạo workbook giả định **BaoCaoBanHang_2026-11.xlsx** với ba sheet:

| Sheet | Vai trò | Nội dung |
|---|---|---|
| **NhapLieu** | Nhập giao dịch | Cột A:G là dữ liệu do người được giao nhập |
| **TinhToan** | Tính toán hỗ trợ | Công thức trung gian và kiểm tra dữ liệu |
| **BaoCao** | Chỉ số và kết quả | Tổng tiền PAID, số đơn, biểu đồ và ghi chú kỳ |

Trên sheet **NhapLieu**, thiết kế hàng tiêu đề tại dòng 4:

| Cột | Trường | Loại ô | Quy tắc |
|---|---|---|---|
| A | OrderDate | Nhập liệu | Ngày Excel hợp lệ |
| B | OrderID | Nhập liệu | Mã đơn không rỗng, không trùng |
| C | Channel | Nhập liệu | WEB hoặc APP |
| D | Status | Nhập liệu | PAID hoặc CANCELLED |
| E | Quantity | Nhập liệu | Số nguyên dương |
| F | UnitPriceVND | Nhập liệu | Số không âm, đơn vị VND |
| G | DiscountVND | Nhập liệu | Số không âm, theo chính sách |
| H | GrossVND | **Công thức** | Quantity × UnitPriceVND |
| I | NetVND | **Công thức** | GrossVND − DiscountVND |

Trong mẫu này, vùng dữ liệu dự kiến là **A5:I104**. Các ô **A5:G104** là vùng nhập; **H5:I104** là vùng công thức. Người quản trị có thể mở rộng mẫu sau khi kiểm tra công thức và quyền; không giả định hàng mới tự xuất hiện khi sheet đang được bảo vệ.

### 2.2. Bốn dòng dữ liệu minh họa

| OrderDate | OrderID | Channel | Status | Quantity | UnitPriceVND | DiscountVND | GrossVND kỳ vọng | NetVND kỳ vọng |
|---|---|---|---|---:|---:|---:|---:|---:|
| 02/11/2026 | O001 | WEB | PAID | 2 | 200.000 | 20.000 | 400.000 | **380.000** |
| 03/11/2026 | O002 | APP | PAID | 1 | 300.000 | 0 | 300.000 | **300.000** |
| 10/11/2026 | O003 | WEB | PAID | 3 | 100.000 | 30.000 | 300.000 | **270.000** |
| 11/11/2026 | O004 | APP | CANCELLED | 1 | 150.000 | 0 | 150.000 | **150.000** |

Các giá trị H và I là **kết quả kỳ vọng**, không nhập cứng vào cột công thức.

Tại **H5**, công thức:

~~~excel
=E5*F5
~~~

Tại **I5**, công thức:

~~~excel
=H5-G5
~~~

Sao chép công thức xuống các dòng mẫu còn lại. Báo cáo tiền PAID ở sheet BaoCao có thể dùng:

~~~excel
=SUMIFS(NhapLieu!$I$5:$I$104,NhapLieu!$D$5:$D$104,"PAID")
~~~

Kết quả theo bốn dòng là **950.000 VND**. Tổng NetVND của cả bốn dòng là **1.100.000 VND**, bao gồm O004 đã hủy. Sự khác biệt này giúp kiểm tra người dùng có vô tình thay công thức, điều kiện Status hoặc phạm vi tham chiếu hay không.

### 2.3. Chốt vùng nhập và vùng tính

Trước khi bật bảo vệ, người thiết kế cần ghi rõ:

- **A5:G104:** được nhập hoặc cập nhật bởi nhóm nhập liệu.
- **H5:I104:** chỉ chứa công thức, không nhập tay.
- **BaoCao:** chứa KPI, công thức và biểu đồ; người xem chỉ cần đọc.
- **TinhToan:** chứa công thức hỗ trợ; chỉ người quản trị được sửa nếu cần.

Nếu người nhập cần thêm dòng vượt quá 104, hãy quy định người quản trị mở bảo vệ, mở rộng mẫu và kiểm tra công thức/validation rồi bật bảo vệ lại. Khi cần nhập hàng liên tục, có thể thiết kế luồng nhập qua **Microsoft Forms, SharePoint List hoặc hệ thống nguồn được quản trị** để giảm thao tác sửa cấu trúc workbook.

## 3. Hiểu thuộc tính Locked và Hidden của ô

### 3.1. Locked là thuộc tính của ô, không phải nút bảo vệ độc lập

Trong Excel, nhiều ô có thuộc tính **Locked** theo mặc định. Tuy nhiên thuộc tính này chỉ phát huy tác dụng khi trang tính được **Protect Sheet**.

Điều đó có nghĩa:

- Ô A5 đang Locked nhưng sheet chưa bảo vệ: người dùng vẫn có thể sửa A5.
- Ô A5 đã Unlocked và sheet được bảo vệ: người dùng có thể sửa A5.
- Ô H5 vẫn Locked và sheet được bảo vệ: người dùng bị hạn chế sửa H5 trong thao tác thông thường.

Vì vậy thứ tự chuẩn là **mở khóa vùng nhập → giữ khóa vùng công thức → bật Protect Sheet**.

### 3.2. Hidden ẩn công thức khỏi Formula Bar trong điều kiện phù hợp

Thuộc tính **Hidden** có thể làm công thức của ô không hiển thị trên Formula Bar khi sheet đã được bảo vệ. Ví dụ H5 có công thức **=E5*F5**; khi chọn H5, người dùng có thể thấy kết quả nhưng không thấy công thức nếu đã bật Hidden và Protect Sheet.

**Hidden không ẩn kết quả tính toán** và không phải mã hóa dữ liệu. Người có thể xem workbook vẫn có thể đọc giá trị hiển thị, sao chép dữ liệu hoặc tiếp cận nội dung qua cách khác tùy quyền và môi trường. Không dùng Hidden để giữ bí mật công thức kinh doanh hoặc thông tin nhạy cảm.

### 3.3. Phân loại vùng trước khi định dạng

| Vùng | Locked | Hidden | Sheet được bảo vệ? | Kết quả mong muốn |
|---|---|---|---|---|
| A5:G104 — vùng nhập | **Tắt** | Tắt | Có | Nhập liệu được |
| H5:I104 — công thức | **Bật** | Có thể bật | Có | Không sửa công thức trong thao tác thông thường |
| Hàng tiêu đề và hướng dẫn | Bật | Tắt | Có | Giữ nguyên nhãn/hướng dẫn |
| Ô KPI trên BaoCao | Bật | Có thể bật nếu có công thức | Có | Xem kết quả, hạn chế sửa |
| Sheet TinhToan | Bật ở vùng công thức | Có thể bật | Có | Bảo vệ tính toán trung gian |

Không nên mở khóa toàn bộ sheet rồi chỉ khóa vài ô công thức mà bỏ quên vùng tiêu đề, tham số và KPI. Hãy lập bản đồ ô rõ ràng và thử theo từng vai trò.

## 4. Mở khóa vùng nhập liệu và giữ công thức

### 4.1. Các bước trên Excel desktop

Với sheet **NhapLieu**:

1. Mở workbook bằng tài khoản quản trị có quyền sửa.
2. Chọn vùng **A5:G104**.
3. Nhấn **Ctrl + 1** để mở Format Cells.
4. Chọn thẻ **Protection**.
5. Bỏ chọn **Locked**; bảo đảm **Hidden** không được bật cho vùng nhập.
6. Chọn vùng **H5:I104**.
7. Mở Format Cells → Protection, giữ **Locked** được bật.
8. Nếu muốn ẩn công thức khỏi Formula Bar, bật **Hidden** cho H5:I104.
9. Kiểm tra hàng tiêu đề, chú thích và ô khác vẫn được khóa theo thiết kế.
10. Lưu workbook sau khi hoàn tất cấu hình thuộc tính ô.

**Chưa bật Protect Sheet ở bước này thì Locked/Hidden chưa tạo ra hiệu lực bảo vệ mong muốn.**

### 4.2. Kiểm tra thuộc tính trước khi bảo vệ

Chọn thử một ô trong từng vùng và mở Format Cells → Protection:

| Ô thử | Locked | Hidden |
|---|---|---|
| A5 | Không | Không |
| G104 | Không | Không |
| H5 | Có | Có nếu yêu cầu ẩn công thức |
| I104 | Có | Có nếu yêu cầu ẩn công thức |
| A4 — header | Có | Không |

Nếu H5 đang Unlocked, người dùng có thể ghi đè công thức sau khi Protect Sheet. Nếu A5 vẫn Locked, người nhập không thể sửa vùng dữ liệu như dự kiến. Kiểm cả **đầu, giữa và cuối vùng**, không chỉ một ô đầu tiên.

### 4.3. Công thức trong Excel Table và vùng nhập mở rộng

Excel Table có thể tự mở rộng khi thêm dòng, nhưng khi sheet đang được bảo vệ, việc **chèn hàng, mở rộng Table hoặc tự điền calculated column** có thể bị giới hạn bởi các quyền được bật và phiên bản Excel. Không giả định rằng cho phép nhập A5:G104 cũng đồng nghĩa người dùng có thể tự thêm dòng 105 với công thức H/I hoàn chỉnh.

Quy trình an toàn trong mẫu này là:

- Người nhập cập nhật trong phạm vi hàng được mở khóa.
- Khi gần đầy, người quản trị kiểm tra dữ liệu và mở rộng mẫu có kiểm soát.
- Sao chép công thức H/I, kiểm validation và định dạng cho vùng mới.
- Khóa lại vùng công thức, bật Protect Sheet và thử nhập một dòng mới.

Nếu tổ chức cần nhập liên tục, cân nhắc tách **form nhập dữ liệu** khỏi workbook báo cáo, sau đó nạp dữ liệu vào Table/Data Model theo quy trình refresh.

## 5. Bật Protect Sheet và chọn đúng thao tác được phép

### 5.1. Bảo vệ trang tính

Trên Excel desktop, thao tác thường là:

1. Mở sheet **NhapLieu**.
2. Chọn **Review → Protect Sheet**.
3. Đặt mật khẩu bảo vệ trang nếu quy trình yêu cầu; nhập lại để xác nhận.
4. Chọn những thao tác người dùng được phép, ví dụ **Select unlocked cells**.
5. Nếu cần người dùng lọc dữ liệu, xem xét cho phép sử dụng AutoFilter đã tạo sẵn.
6. Chỉ bật các quyền như Format Cells, Insert Rows, Delete Columns hoặc Sort khi có yêu cầu đã kiểm thử.
7. Xác nhận bảo vệ và thử sửa A5, H5, I5.

Tên menu và các lựa chọn có thể khác theo phiên bản Excel hoặc nền tảng. Cần kiểm tra trực tiếp trong phiên bản triển khai, đặc biệt nếu workbook được dùng trên Excel for the web.

### 5.2. Chọn quyền tối thiểu cho người nhập

Trong mẫu này, người nhập chỉ cần:

- Chọn ô đã mở khóa.
- Nhập hoặc sửa giá trị trong A5:G104.
- Dùng bộ lọc có sẵn nếu quy trình cho phép.
- Lưu thay đổi theo quyền file được cấp.

Người nhập **không cần** sửa công thức, đổi định dạng, xóa cột, xóa sheet hoặc thay cấu trúc workbook. Vì vậy không bật các quyền này nếu không có lý do nghiệp vụ.

Nếu bật Sort, Insert Rows hoặc các thao tác trên Table, hãy thử với **bản sao kiểm thử**. Excel có giới hạn nhất định khi sắp xếp vùng có ô khóa và khi thay đổi cấu trúc trên sheet được bảo vệ; một checkbox được bật không đảm bảo mọi thao tác phức tạp đều hoạt động như người dùng mong đợi.

### 5.3. Protect Sheet không chặn đọc dữ liệu

Người dùng có quyền xem sheet vẫn có thể đọc các giá trị được hiển thị. Protect Sheet không phải công cụ để:

- Ẩn dữ liệu khách hàng khỏi người không được phép.
- Phân quyền mỗi người chỉ xem một vùng dòng.
- Ngăn sao chép hoặc chụp nội dung trong mọi tình huống.
- Bảo vệ workbook khỏi mọi công cụ phá khóa.
- Ngăn người có bản sao sửa bản sao của họ.

Nếu một người không được xem dữ liệu trong sheet TinhToan, **không gửi workbook chứa dữ liệu đó rồi chỉ Hide sheet**. Hãy tạo bản chia sẻ không có dữ liệu ấy hoặc dùng nền tảng có kiểm soát truy cập phù hợp.

### 5.4. Allow Edit Ranges khi cần vùng sửa riêng

Một số phiên bản Excel desktop có tính năng **Allow Edit Ranges** trong thẻ Review. Tính năng này cho phép thiết lập các vùng được sửa trong sheet được bảo vệ, có thể gắn mật khẩu riêng hoặc cơ chế xác thực theo môi trường Windows/domain.

Có thể dùng khi:

- Nhóm A chỉ cần sửa vùng nhập A5:G50.
- Nhóm B chỉ cần sửa vùng A51:G104.
- Quy trình quản trị hỗ trợ xác thực phù hợp và đã thử với tài khoản thực.

Khả năng hỗ trợ phụ thuộc phiên bản, nền tảng và cấu hình tổ chức. Không xem Allow Edit Ranges như cơ chế row-level security hoặc bằng chứng dữ liệu trong các vùng khác đã được giữ bí mật.

## 6. Bảo vệ cấu trúc workbook

### 6.1. Protect Workbook Structure

Protect Sheet kiểm soát thao tác trên **một sheet**. **Protect Workbook Structure** giới hạn các thao tác cấu trúc workbook như thêm, xóa, di chuyển, đổi tên, ẩn hoặc hiện sheet theo các lựa chọn Excel hỗ trợ.

Với workbook mẫu:

- Sheet **NhapLieu** được bảo vệ với vùng nhập mở khóa.
- Sheet **TinhToan** được bảo vệ, công thức khóa.
- Sheet **BaoCao** được bảo vệ, chỉ xem KPI và biểu đồ.
- Cấu trúc workbook được bảo vệ để người nhập không tùy tiện xóa/đổi tên sheet.

Thao tác thường nằm ở **Review → Protect Workbook** và chọn **Structure** nếu giao diện cung cấp. Cần kiểm tra lại các sheet và thao tác được phép sau khi bảo vệ.

### 6.2. Ẩn sheet không phải bảo mật

Có thể Hide sheet TinhToan để giảm nhiễu giao diện cho người dùng, nhưng:

- Sheet ẩn vẫn nằm trong workbook.
- Người có quyền và công cụ phù hợp có thể xem hoặc khôi phục sheet.
- Workbook Structure Protection chỉ hạn chế thay đổi cấu trúc trong thao tác thông thường.
- Dữ liệu trong sheet ẩn có thể vẫn tồn tại trong bản tải xuống, công thức, Pivot cache, Data Model hoặc kết nối.

**Ẩn sheet là cách tổ chức giao diện, không phải cách phân quyền dữ liệu.** Nếu người nhận không được phép xem nội dung, hãy loại nội dung đó khỏi bản chia sẻ hoặc dùng hệ thống lưu trữ/phân tích có quyền truy cập phù hợp.

## 7. Phân biệt bảo vệ sheet với quyền truy cập tệp

### 7.1. Quyền tệp quyết định ai được mở và sửa workbook

Khi lưu trên **OneDrive hoặc SharePoint**, quyền thường được cấp cho người dùng/nhóm hoặc thông qua liên kết:

| Quyền | Ý nghĩa tổng quát | Ví dụ sử dụng |
|---|---|---|
| **Can view** | Được mở/xem theo quyền được cấp | Quản lý xem báo cáo đã chốt |
| **Can edit** | Được sửa tệp theo quyền nền tảng | Nhóm nhập liệu hoặc BI owner |
| **Owner / quản trị site hoặc thư viện** | Quản lý tệp, quyền và chia sẻ trong phạm vi được cấp | Chủ workbook hoặc quản trị nội dung |
| **Không có quyền** | Không mở được tệp qua danh tính/đường dẫn đó | Người không thuộc nhóm nhận |

Tên quyền và khả năng cụ thể phụ thuộc nền tảng, chính sách tenant và quyền kế thừa. **Can view không mặc nhiên có nghĩa không tải xuống hoặc không sao chép được.** Nếu cần hạn chế download, chỉ dựa vào tùy chọn tương ứng khi tổ chức có hỗ trợ và đã kiểm chứng.

### 7.2. Các loại liên kết chia sẻ thường gặp

| Loại liên kết | Ai có thể dùng? | Cách đánh giá |
|---|---|---|
| **Specific people** | Những người được chỉ định, thường cần xác thực danh tính | Phù hợp khi cần biết chính xác người nhận |
| **People in your organization** | Người dùng đã xác thực trong tổ chức theo chính sách | Phù hợp cho báo cáo nội bộ |
| **Anyone with the link** | Người có liên kết có thể truy cập theo cấu hình link, có thể chuyển tiếp | Rủi ro cao với dữ liệu nội bộ/khách hàng; chỉ dùng khi được cho phép |
| **Existing access** | Người đã có quyền trước đó | Dùng khi gửi lại đường dẫn cho nhóm đã được cấp quyền |

Tổ chức có thể vô hiệu hóa một hoặc nhiều loại liên kết. Không cố tìm cách vượt chính sách chia sẻ của tenant. Với dữ liệu kinh doanh hoặc dữ liệu khách hàng, ưu tiên **Specific people** hoặc nhóm nội bộ đã được phê duyệt.

### 7.3. Can view vẫn cần xem xét download và bản sao

Một người có quyền xem có thể vẫn tải workbook hoặc tạo bản sao nếu cấu hình cho phép. Khi bản sao rời khỏi thư viện quản lý:

- Quyền link ban đầu không nhất thiết còn kiểm soát bản sao.
- Thu hồi link không tự xóa tệp đã tải xuống.
- Lịch sử phiên bản của bản gốc không ghi lại mọi thao tác trên bản sao.
- Dữ liệu ẩn trong workbook có thể được mở khi người nhận có tệp.

Với dữ liệu nhạy cảm, xem xét **Block download** hoặc kiểm soát tương đương nếu tenant hỗ trợ; đồng thời giảm dữ liệu trong tệp, áp dụng sensitivity label/IRM nếu tổ chức có cấu hình, hoặc sử dụng BI service có xác thực và phân quyền thay cho gửi workbook.

## 8. Cấp quyền OneDrive/SharePoint theo người nhận

### 8.1. Quy trình chia sẻ đề xuất

1. Xác định **tệp chính thức** và thư viện lưu trữ do tổ chức quản lý.
2. Kiểm tra người sở hữu, phân loại dữ liệu và phạm vi thông tin có trong workbook.
3. Chọn **Share** hoặc **Manage Access**.
4. Chọn loại liên kết phù hợp, ưu tiên **Specific people** khi cần giới hạn người nhận.
5. Nhập đúng tài khoản hoặc nhóm đã được xác nhận.
6. Chọn **Can view** hoặc **Can edit** theo nhiệm vụ.
7. Thiết lập thời hạn liên kết hoặc hạn chế download nếu nền tảng và chính sách cho phép.
8. Kiểm tra tùy chọn cho phép người nhận chia sẻ tiếp; tắt nếu không cần và nền tảng hỗ trợ.
9. Gửi liên kết qua kênh được tổ chức phê duyệt.
10. Kiểm tra bằng tài khoản người nhận hoặc một tài khoản kiểm thử có cùng nhóm quyền.
11. Ghi nhận thời điểm, người cấp quyền, người nhận, loại quyền và ngày rà soát lại.

Tên nút/menu có thể thay đổi theo phiên bản Microsoft 365. Quy tắc cốt lõi là **xác định danh tính → cấp đúng quyền → thử quyền thực tế → ghi nhận**.

### 8.2. Kiểm tra Manage Access

Trước khi gửi và trong các lần rà soát định kỳ, kiểm:

- Người dùng được cấp quyền trực tiếp.
- Nhóm bảo mật hoặc Microsoft 365 group có quyền.
- Liên kết chia sẻ đang hoạt động và loại liên kết.
- Quyền kế thừa từ thư mục/site.
- Liên kết cũ còn hiệu lực từ đợt chia sẻ trước.
- Tài khoản ngoài tổ chức hoặc khách mời.
- Người nhận có quyền **Edit** dù nhu cầu chỉ là View hay không.

Xóa một quyền trực tiếp chưa chắc loại bỏ quyền kế thừa từ nhóm hoặc thư mục. Hãy xem **đường cấp quyền thực tế**, không chỉ danh sách tên ở lần chia sẻ gần nhất.

### 8.3. Quyền kế thừa từ thư mục và site

Nếu workbook nằm trong thư mục mà cả phòng ban có quyền Edit, việc chỉ cấp một liên kết View cho quản lý **không tự hạ quyền của những người đã có quyền Edit qua thư mục**. Cần kiểm quyền hiệu lực từ:

- Thư viện/site.
- Thư mục cha.
- Nhóm bảo mật.
- Quyền riêng của tệp.
- Liên kết chia sẻ đang tồn tại.

Đối với thư mục mạng Windows, quyền truy cập có thể chịu đồng thời **Share permissions** và **NTFS permissions**; cần kiểm quyền hiệu lực theo cả hai lớp. Việc thay quyền trên một lớp mà bỏ qua lớp còn lại có thể không cho kết quả mong muốn.

## 9. Ma trận quyền cho workbook báo cáo mẫu

### 9.1. Vai trò và quyền đề xuất

| Vai trò giả định | Nhu cầu | Quyền ở nơi lưu trữ | Bảo vệ trong workbook |
|---|---|---|---|
| **BI Owner** | Sửa công thức, cấu trúc, phát hành | Can edit; quản lý chia sẻ trong phạm vi được giao | Có thể bỏ bảo vệ khi bảo trì |
| **Nhóm nhập liệu** | Nhập A5:G104 | Can edit nếu dùng workbook chung và đã được phê duyệt | Nhập vùng mở khóa; H:I và các sheet khác được bảo vệ |
| **Quản lý kinh doanh** | Xem KPI và biểu đồ | Can view | BaoCao được bảo vệ; không cần sửa |
| **Kiểm toán viên bên ngoài** | Kiểm tra bản báo cáo đã duyệt | Specific people, Can view, thời hạn phù hợp | Gửi bản tối thiểu cần thiết, kiểm dữ liệu trước chia sẻ |
| **Người không thuộc phạm vi** | Không có nhiệm vụ | Không cấp quyền | Không dựa vào Hide Sheet để ngăn xem |

### 9.2. Ví dụ ma trận theo vùng

| Vùng nội dung | BI Owner | Nhóm nhập liệu | Quản lý | Kiểm toán viên ngoài |
|---|---|---|---|---|
| NhapLieu A5:G104 | Sửa | Sửa | Xem | Xem nếu được phê duyệt |
| NhapLieu H5:I104 | Sửa công thức khi bảo trì | Không sửa trong thao tác thông thường | Xem | Xem nếu có trong bản chia sẻ |
| TinhToan | Sửa | Không sửa | Xem kết quả cần thiết | Chỉ xem nếu cần |
| BaoCao | Sửa | Xem | Xem | Xem bản đã duyệt |
| Cấu trúc workbook | Quản lý | Không sửa | Không sửa | Không sửa |
| Quyền chia sẻ tệp | Quản lý theo ủy quyền | Không tự cấp thêm | Không tự cấp thêm | Không tự cấp thêm |

**Lưu ý:** bảng trên mô tả quyền mong muốn trong quy trình, không phải một cơ chế Excel có thể tự phân quyền từng sheet cho từng người khi mọi người dùng chung một workbook. Protect Sheet áp dụng theo cấu hình của sheet, **không tự biết danh tính người đang mở tệp**. Muốn hai nhóm chỉ sửa các vùng khác nhau theo danh tính, phải dùng cơ chế hỗ trợ thực sự như Allow Edit Ranges trong môi trường phù hợp, tách workbook/biểu mẫu hoặc hệ thống nhập liệu có xác thực.

### 9.3. Khi không nên chia sẻ chung một workbook Edit

Nếu nhiều nhóm cần nhập các phần dữ liệu khác nhau, có dữ liệu nhạy cảm hoặc cần audit theo người nhập, hãy cân nhắc:

- Form/SharePoint List có xác thực và trường dữ liệu kiểm soát.
- Nguồn giao dịch tập trung, Excel chỉ đọc kết quả.
- Workbook riêng theo nhóm với quyền thư mục tách biệt.
- Power BI hoặc dịch vụ BI có **Row-Level Security (RLS)** khi mỗi người chỉ được xem tập dòng nhất định.
- Quy trình duyệt trước khi nạp vào mô hình báo cáo.

Worksheet protection không cung cấp **RLS**. Ẩn sheet theo vùng hoặc tạo một tab riêng cho mỗi người không phải giải pháp phân quyền đáng tin.

## 10. Mật khẩu mở tệp, mật khẩu Protect Sheet và mã hóa

### 10.1. Ba loại thông tin xác thực khác nhau

| Loại | Mục đích | Phạm vi |
|---|---|---|
| **Password to open / Encrypt with Password** | Mã hóa workbook để người không có mật khẩu không mở được nội dung | Toàn bộ bản tệp được mã hóa |
| **Protect Sheet password** | Hạn chế sửa nội dung sheet theo cách Excel thông thường | Một trang tính |
| **Protect Workbook Structure password** | Hạn chế thay đổi cấu trúc sheet | Cấu trúc workbook |

Mật khẩu bảo vệ sheet không phải mật khẩu mở tệp. Đặt mật khẩu Protect Sheet **không tự mã hóa** dữ liệu trong workbook. Mã hóa tệp bằng mật khẩu không tự phân quyền riêng cho từng người nhận; người biết mật khẩu có thể mở bản tệp đó.

### 10.2. Mã hóa workbook khi cần bảo vệ bản tệp

Trong Excel desktop, tùy phiên bản, có thể vào:

**File → Info → Protect Workbook → Encrypt with Password**

Nhập mật khẩu mạnh, xác nhận và lưu tệp. Khi mở lại, Excel yêu cầu mật khẩu để giải mã nội dung.

Thực hành an toàn:

- Dùng mật khẩu dài, khó đoán và không tái sử dụng.
- Lưu mật khẩu trong password manager do tổ chức phê duyệt.
- Nếu gửi tệp mã hóa, chuyển mật khẩu qua **kênh riêng** đã được phê duyệt.
- Không đặt mật khẩu ngay trong email chứa tệp/link.
- Có quy trình bàn giao và khôi phục; mất mật khẩu mở tệp có thể khiến dữ liệu không truy cập được.
- Kiểm tra tệp mở lại thành công và các tính năng workbook vẫn hoạt động.

Không dùng mật khẩu sheet yếu để thay thế mã hóa khi cần bảo vệ dữ liệu ở trạng thái lưu trữ.

### 10.3. Mã hóa không thay thế quyền theo danh tính

Một mật khẩu mở tệp thường được nhiều người chia sẻ chung; nó không cho biết chính xác ai đã mở hoặc người nào được quyền sửa. Khi cần quản lý người dùng, thu hồi quyền theo danh tính và audit, dùng hệ thống lưu trữ/định danh được quản trị. Nếu cần bảo vệ tiếp tục sau khi tải xuống, xem xét giải pháp IRM/sensitivity label nếu tổ chức có hỗ trợ và đã cấu hình.

**Thu hồi liên kết OneDrive không thu hồi bản tệp đã tải xuống và không tự thay đổi mật khẩu của bản sao.** Hãy xem vòng đời bản sao như một phần của đánh giá rủi ro.

## 11. Kiểm toán nội dung workbook trước khi chia sẻ

### 11.1. Kiểm cả dữ liệu không nhìn thấy trên màn hình

Trước khi gửi workbook, rà soát:

- Sheet **Hidden** hoặc **Very Hidden**.
- Hàng/cột ẩn, vùng lọc hoặc nhóm dữ liệu không hiển thị.
- Named Ranges và công thức tham chiếu tới dữ liệu cũ.
- PivotTable cache, Data Model và dữ liệu nguồn được lưu trong workbook.
- Power Query, external connections, linked workbook và đường dẫn máy chủ.
- Comment, note, tên tác giả, document properties và metadata.
- Object nhúng, hình ảnh, chart, print area và nội dung ngoài vùng người dùng nhìn thấy.
- Sheet kiểm thử, dữ liệu cá nhân, thông tin khách hàng hoặc khóa truy cập được lưu trong ô.

**Hide Sheet, Hide Row, Hidden Formula hoặc đặt màu chữ trùng nền không xóa dữ liệu.** Người có tệp có thể tiếp cận các nội dung ẩn qua giao diện hoặc công cụ phù hợp.

### 11.2. Tạo bản chia sẻ tối thiểu

Nếu người nhận chỉ cần KPI tháng 11:

1. Tạo bản chia sẻ từ phiên bản đã duyệt.
2. Giữ các KPI, biểu đồ và mô tả định nghĩa cần thiết.
3. Loại bỏ dữ liệu chi tiết khách hàng/đơn hàng nếu người nhận không cần.
4. Kiểm các sheet ẩn, Pivot cache, Data Model và connection; xóa nội dung nhạy cảm khỏi bản chia sẻ theo quy trình.
5. Kiểm tên file, thuộc tính, comment và liên kết ngoài.
6. Mở bản chia sẻ bằng tài khoản kiểm thử và xác nhận chỉ còn nội dung được phép.

Công cụ **Document Inspector** có thể hỗ trợ tìm một số thông tin ẩn hoặc cá nhân, nhưng không thay thế việc rà soát thủ công các Data Model, cache, kết nối và nội dung nghiệp vụ. Không coi thao tác “ẩn sheet” hoặc “xóa tab” là bằng chứng mọi dữ liệu liên quan đã được loại khỏi tệp.

### 11.3. Phân loại dữ liệu trước khi chia sẻ

| Phân loại giả định | Ví dụ | Hướng xử lý |
|---|---|---|
| **Công khai** | Báo cáo đã được duyệt để công bố | Dùng kênh phát hành công khai được phê duyệt |
| **Nội bộ** | KPI tổng hợp không chứa dữ liệu nhạy cảm | Chia sẻ cho nhóm nội bộ cần biết |
| **Bảo mật** | Giao dịch chi tiết, giá/chiết khấu nội bộ | Specific people hoặc nhóm được phê duyệt; hạn chế tải xuống nếu có |
| **Nhạy cảm cao** | Dữ liệu cá nhân, tài chính, thông tin xác thực | Tối thiểu hóa, dùng nền tảng và chính sách bảo vệ chuyên biệt |

Đây chỉ là ví dụ phân loại; phải theo **chính sách dữ liệu của tổ chức**. Nếu chưa xác định được mức phân loại, hỏi chủ dữ liệu trước khi chia sẻ ra ngoài.

## 12. Thu hồi quyền, version history và bằng chứng kiểm toán

### 12.1. Thu hồi khi hết nhu cầu

Khi kết thúc dự án hoặc hết thời hạn kiểm toán:

1. Mở **Manage Access** của tệp/thư mục.
2. Kiểm các liên kết chia sẻ đã tạo.
3. Xóa hoặc thu hồi link không còn cần.
4. Xóa quyền trực tiếp hoặc loại người dùng khỏi nhóm theo quy trình.
5. Kiểm quyền kế thừa từ thư mục/site; nếu quyền đến từ nhóm, xử lý ở đúng nơi quản trị.
6. Kiểm lại bằng tài khoản người nhận hoặc tài khoản thử để xác nhận quyền đã thay đổi.
7. Ghi ngày thu hồi và người thực hiện.

Nếu người nhận đã tải bản sao, việc thu hồi link không xóa bản sao ở thiết bị của họ. Với dữ liệu nhạy cảm, cần quy trình xử lý bản sao và cam kết lưu trữ/xóa theo chính sách.

### 12.2. Version history giúp khôi phục thay đổi

OneDrive/SharePoint có thể cung cấp **Version History** tùy cấu hình thư viện. Tính năng này hữu ích để:

- Xác định phiên bản trước/sau thay đổi.
- Khôi phục workbook khi người dùng ghi đè công thức.
- So sánh thời điểm cập nhật và người chỉnh sửa nếu metadata được ghi nhận.
- Hỗ trợ điều tra thay đổi bất thường.

Version History **không phải bản sao lưu độc lập trong mọi tình huống**, không chứng minh người nhận đã không tải bản sao và không thay thế audit log của hệ thống. Hãy tuân theo chính sách retention/backup và kiểm tra khả năng phục hồi thực tế.

### 12.3. Hồ sơ chia sẻ nên ghi lại

| Trường | Nội dung cần ghi |
|---|---|
| **File ID / vị trí** | Tệp chính thức và thư viện lưu trữ |
| **Owner** | Người chịu trách nhiệm workbook |
| **Classification** | Mức phân loại dữ liệu |
| **Recipients** | Người/nhóm nhận và tổ chức |
| **Permission** | View/Edit, loại link, quyền kế thừa |
| **Purpose** | Lý do cần truy cập |
| **Start / expiry** | Ngày cấp và ngày hết hạn |
| **Restrictions** | Block download, không chia sẻ tiếp, nếu có |
| **Review date** | Ngày rà soát quyền tiếp theo |
| **Revocation** | Thời điểm thu hồi và trạng thái xác minh |

Không lưu mật khẩu mở tệp hoặc thông tin xác thực trong bảng theo dõi chia sẻ. Hồ sơ chỉ cần ghi **có áp dụng cơ chế bảo vệ** và nơi lưu bí mật theo quy trình được phê duyệt.

## 13. Kiểm thử bảo vệ và quyền truy cập

### 13.1. Ma trận thử workbook

Dùng bản sao kiểm thử và thử từng thao tác:

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| **T01 — Ô nhập** | Nhập dữ liệu vào A5 | Được phép |
| **T02 — Công thức Gross** | Gõ đè H5 | Bị chặn khi sheet bảo vệ |
| **T03 — Công thức Net** | Xóa I5 | Bị chặn khi sheet bảo vệ |
| **T04 — Hidden formula** | Chọn H5 trên sheet đã bảo vệ | Công thức không hiện trên Formula Bar nếu đã bật Hidden; kết quả vẫn xem được |
| **T05 — Vùng cuối** | Nhập vào G104 | Được phép |
| **T06 — Ngoài vùng** | Sửa H104 hoặc A105 | Bị chặn theo cấu hình bảo vệ |
| **T07 — Sheet báo cáo** | Sửa KPI trên BaoCao | Bị chặn theo thiết kế |
| **T08 — Cấu trúc** | Đổi tên hoặc xóa sheet | Bị chặn khi Protect Workbook Structure có hiệu lực |
| **T09 — Bộ lọc** | Dùng AutoFilter đã bật | Hoạt động nếu quyền được cho phép |
| **T10 — Thêm dòng** | Chèn dòng 105 | Chỉ hoạt động nếu được cho phép; nếu không, chuyển cho quản trị mở rộng mẫu |
| **T11 — Tính lại** | Sửa input hợp lệ | H/I và KPI cập nhật đúng |
| **T12 — Lưu/mở lại** | Lưu rồi mở workbook | Cấu hình bảo vệ vẫn còn |

Không chỉ kiểm “không sửa được H5”; cần kiểm **công thức vẫn đúng sau khi nhập A:G** và báo cáo vẫn đối soát.

### 13.2. Ma trận thử quyền chia sẻ

| Ca kiểm thử | Tài khoản thử | Kết quả mong đợi |
|---|---|---|
| **P01 — Editor nội bộ** | Thành viên nhóm nhập liệu | Mở file, nhập vùng được giao, không sửa công thức trong thao tác thường |
| **P02 — Viewer nội bộ** | Quản lý | Xem báo cáo; không có quyền chỉnh sửa tệp |
| **P03 — Người không được cấp** | Tài khoản ngoài nhóm | Không mở được qua link Specific people |
| **P04 — Khách ngoài** | Tài khoản external được phê duyệt | Chỉ truy cập đúng quyền, đúng thời hạn |
| **P05 — Link hết hạn** | Tài khoản đã được cấp link tạm thời | Không truy cập được sau khi hết hạn theo cấu hình |
| **P06 — Link thu hồi** | Người từng nhận link | Không truy cập qua link đã thu hồi |
| **P07 — Quyền kế thừa** | Thành viên nhóm thư mục cha | Quyền hiệu lực đúng với thiết kế |
| **P08 — Download** | Viewer | Hành vi tải xuống đúng chính sách thực tế |
| **P09 — Chia sẻ tiếp** | Editor/Viewer | Không có quyền chia sẻ vượt phạm vi nếu chính sách đã tắt và nền tảng hỗ trợ |
| **P10 — Bản sao** | Người đã tải tệp | Đánh giá được nội dung và giới hạn kiểm soát sau tải |

Nếu tài khoản kiểm thử vẫn truy cập được sau khi xóa quyền trực tiếp, hãy kiểm **nhóm, quyền kế thừa và link khác**. Không kết luận thu hồi thất bại hoặc thành công chỉ từ một đường dẫn.

### 13.3. Kiểm tra giá trị trước/sau bảo vệ

Với bốn giao dịch mẫu:

- GrossVND: **400.000 + 300.000 + 300.000 + 150.000 = 1.150.000 VND**.
- DiscountVND: **20.000 + 0 + 30.000 + 0 = 50.000 VND**.
- NetVND: **380.000 + 300.000 + 270.000 + 150.000 = 1.100.000 VND**.
- Paid Net: **380.000 + 300.000 + 270.000 = 950.000 VND**.
- Cancelled Net: **150.000 VND**.

Sau khi bật Protect Sheet và nhập một giao dịch mới trong vùng mở khóa, cần xác nhận công thức vẫn tính, tổng PAID thay đổi đúng và công thức H/I không bị ghi đè. **Bảo vệ thành công nhưng KPI sai vẫn là một workbook chưa đạt nghiệm thu.**

## 14. Lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Đánh dấu Locked nhưng không Protect Sheet | Người dùng vẫn sửa được công thức | Bật Protect Sheet và thử lại |
| Khóa toàn sheet rồi quên mở vùng nhập | Nhân viên không nhập được dữ liệu | Unlocked đúng vùng trước khi bảo vệ |
| Mở khóa cả cột công thức | Người nhập có thể ghi đè H/I | Khóa lại vùng công thức, kiểm nhiều dòng |
| Bật Hidden nhưng không Protect Sheet | Công thức vẫn hiển thị bình thường | Hidden chỉ có hiệu lực theo thiết kế khi sheet được bảo vệ |
| Coi Protect Sheet là bảo mật dữ liệu | Người xem vẫn có thể đọc dữ liệu | Dùng quyền tệp, tối thiểu hóa dữ liệu, mã hóa/IRM khi cần |
| Hide sheet chứa dữ liệu khách | Nội dung vẫn nằm trong workbook | Loại khỏi bản chia sẻ hoặc kiểm soát ở nền tảng |
| Bật mọi thao tác trên Protect Sheet | Người dùng có thể sửa nhiều cấu trúc hơn nhu cầu | Chỉ cấp quyền cần thiết và kiểm thử |
| Không kiểm thêm dòng sau khi bảo vệ | Công thức/validation không mở rộng | Quản trị viên mở rộng mẫu, kiểm và bảo vệ lại |
| Dùng một mật khẩu sheet cho mọi mục đích | Nhầm bảo vệ thao tác với mã hóa | Phân biệt mật khẩu sheet, structure và open-file |
| Gửi mật khẩu trong cùng email với link | Ai nhận email có thể nhận cả hai | Dùng password manager/kênh riêng theo chính sách |
| Chia sẻ link Anyone cho dữ liệu nội bộ | Link có thể bị chuyển tiếp rộng | Dùng Specific people hoặc nhóm nội bộ |
| Coi Can view là không thể tải xuống | Bản sao có thể rời khỏi thư viện | Kiểm Block download và hành vi thực tế |
| Xóa quyền trực tiếp nhưng bỏ qua nhóm | Người dùng vẫn truy cập qua quyền kế thừa | Kiểm Manage Access, group và folder/site |
| Thu hồi link rồi nghĩ bản tải đã mất | Bản sao vẫn có thể tồn tại | Quy trình xử lý bản sao và retention |
| Chỉ kiểm sheet đang hiển thị | Bỏ sót hidden sheet, cache hoặc metadata | Rà workbook toàn diện trước chia sẻ |
| Coi Version History là audit log đầy đủ | Thiếu bằng chứng về chia sẻ/tải bản sao | Dùng audit/retention theo chính sách tổ chức |
| Dùng Protect Sheet để phân quyền theo dòng | Người dùng có thể xem nội dung không được phép | Dùng RLS hoặc hệ thống phân quyền dữ liệu |
| Không thử bằng tài khoản thật | Quyền kế thừa/link hoạt động khác dự kiến | Kiểm bằng tài khoản có cùng nhóm quyền |

## 15. Bài tập thực hành

Sử dụng workbook giả định **BaoCaoBanHang_2026-11.xlsx**, bốn giao dịch O001–O004 và cấu trúc cột A:I ở mục 2.

**Câu 1.** Giải thích sự khác nhau giữa thuộc tính **Locked**, **Protect Sheet**, **Protect Workbook Structure** và **Can edit** ở cấp tệp. Vì sao chỉ chọn Locked không bảo vệ được H5?

**Câu 2.** Người nhập được phép sửa OrderDate, OrderID, Channel, Status, Quantity, UnitPriceVND và DiscountVND; công thức nằm ở GrossVND và NetVND. Xác định chính xác vùng cần Unlocked và vùng cần giữ Locked.

**Câu 3.** Viết hai công thức tại H5 và I5. Sau khi bật Protect Sheet, hãy mô tả hai phép thử để xác nhận công thức được bảo vệ nhưng người nhập vẫn cập nhật được giao dịch.

**Câu 4.** Khi chọn Hidden cho H5:I104, người dùng còn nhìn thấy kết quả GrossVND/NetVND không? Hidden có làm dữ liệu trở thành bí mật không?

**Câu 5.** Một người quản lý chỉ cần đọc KPI, còn nhóm nhập liệu cần sửa A5:G104. Hãy đề xuất quyền file và thiết lập sheet phù hợp cho hai vai trò.

**Câu 6.** Workbook chứa sheet ẩn KhachHang với email và số điện thoại. Người nhận bên ngoài chỉ cần KPI tổng hợp. Có nên chỉ Hide sheet rồi gửi file không? Nêu cách chuẩn bị bản chia sẻ.

**Câu 7.** Một liên kết OneDrive được cấp Can view nhưng người nhận vẫn tải được file. Điều đó có nhất thiết là lỗi không? Cần kiểm soát gì nếu chính sách yêu cầu hạn chế download?

**Câu 8.** Bạn xóa quyền trực tiếp của một người nhưng họ vẫn mở được workbook. Nêu ít nhất ba đường quyền khác cần kiểm tra.

**Câu 9.** Khi cần gửi workbook đã mã hóa bằng mật khẩu, hãy mô tả cách truyền tệp và mật khẩu an toàn theo nguyên tắc kênh riêng. Vì sao mật khẩu Protect Sheet không thay thế mã hóa?

**Câu 10.** Sau khi bật Protect Sheet, người nhập không chèn được dòng 105. Hãy đề xuất quy trình mở rộng vùng dữ liệu mà vẫn giữ công thức và kiểm soát.

**Câu 11.** Workbook có PivotTable, Data Model và Power Query. Vì sao chỉ kiểm các sheet đang hiển thị là chưa đủ trước khi chia sẻ?

**Câu 12.** Một nhóm muốn mỗi quản lý vùng chỉ xem giao dịch thuộc vùng của mình. Protect Sheet và Hide Rows có đáp ứng được yêu cầu này không? Giải thích và đề xuất hướng triển khai.

### Gợi ý tự đối chiếu

1. **Locked** là thuộc tính ô; **Protect Sheet** mới kích hoạt hạn chế sửa; **Protect Workbook Structure** hạn chế thay đổi cấu trúc sheet; **Can edit** là quyền sửa tệp ở nền tảng lưu trữ. Locked không có hiệu lực độc lập khi sheet chưa bảo vệ.
2. **A5:G104 Unlocked**; **H5:I104 Locked**. Header và vùng báo cáo giữ khóa theo thiết kế.
3. H5 **=E5*F5**; I5 **=H5-G5**. Thử nhập A5 hoặc G5 phải được; thử gõ đè/xóa H5 hoặc I5 phải bị chặn.
4. Kết quả tính vẫn có thể nhìn thấy; Hidden chỉ ẩn công thức khỏi Formula Bar khi sheet được bảo vệ. Nó không mã hóa dữ liệu và không phải kiểm soát bảo mật.
5. Nhóm nhập liệu cần **Can edit** nếu dùng chung workbook và được phê duyệt, kết hợp A:G mở khóa, H:I khóa, các sheet khác được bảo vệ. Quản lý dùng **Can view**; kiểm khả năng download theo chính sách.
6. Không. Tạo bản chia sẻ tối thiểu chỉ chứa KPI cần thiết; loại dữ liệu cá nhân khỏi workbook và kiểm hidden sheets, cache, Data Model, query, comments, metadata trước khi gửi.
7. Không nhất thiết. Can view không mặc nhiên chặn download. Kiểm tùy chọn Block download hoặc chính sách tương đương nếu tenant hỗ trợ, thử bằng tài khoản nhận và giảm dữ liệu trong file.
8. Kiểm quyền qua **group**, quyền kế thừa từ **folder/site**, liên kết chia sẻ khác, quyền qua nhóm khách hoặc site; xem Manage Access và quyền hiệu lực.
9. Gửi tệp qua kênh được phê duyệt, chuyển mật khẩu qua kênh riêng hoặc password manager, không để chung trong email/link. Protect Sheet chỉ hạn chế sửa sheet trong Excel; không mã hóa toàn tệp.
10. Người quản trị mở bảo vệ, kiểm dữ liệu cuối, mở rộng vùng nhập, sao chép công thức/validation/format, kiểm tổng, khóa lại công thức và bật Protect Sheet; thử một dòng mới trước khi phát hành.
11. Dữ liệu có thể nằm trong sheet ẩn, Pivot cache, Data Model, kết nối, query, named range, external link và metadata; phải rà soát nội dung thực sự được lưu trong tệp.
12. Không. Protect Sheet không phải RLS; Hide Rows không bảo đảm người khác không truy cập dòng. Dùng BI service với **Row-Level Security**, nguồn dữ liệu có phân quyền hoặc workbook/bản xuất riêng đã được kiểm soát.

### Checklist trước khi bảo vệ và chia sẻ workbook

- [ ] Đã xác định **owner, người nhập, người xem và người nhận bên ngoài**.
- [ ] Có bản đồ sheet, vùng nhập, vùng công thức, KPI và nội dung nhạy cảm.
- [ ] Vùng nhập được **Unlocked**; vùng công thức được **Locked**; Hidden chỉ bật khi có mục đích giao diện phù hợp.
- [ ] Đã bật **Protect Sheet** trên từng sheet cần bảo vệ và chọn đúng thao tác được phép.
- [ ] **Protect Workbook Structure** được bật khi cần giữ cấu trúc sheet.
- [ ] Đã kiểm tra việc thêm dòng, lọc, sắp xếp, tính lại và mở rộng công thức trong phiên bản Excel sử dụng.
- [ ] Giá trị mẫu trước/sau bảo vệ khớp: **Paid Net 950.000 VND**, tổng Net gồm CANCELLED **1.100.000 VND**.
- [ ] Đã phân biệt Protect Sheet, mật khẩu cấu trúc, mã hóa mở tệp và quyền chia sẻ cloud.
- [ ] Tệp chỉ cấp **Can edit** cho người cần sửa; người chỉ xem dùng **Can view**.
- [ ] Loại liên kết, danh tính người nhận, thời hạn, quyền chia sẻ tiếp và download được kiểm theo chính sách.
- [ ] Đã rà quyền trực tiếp, nhóm, thư mục/site và quyền kế thừa.
- [ ] Đã kiểm sheet ẩn, hàng/cột ẩn, Pivot cache, Data Model, query, external links, comments và metadata.
- [ ] Bản chia sẻ chỉ chứa dữ liệu cần thiết; dữ liệu nhạy cảm đã được loại hoặc bảo vệ theo chính sách.
- [ ] Mật khẩu mở tệp được quản lý an toàn và chuyển qua kênh riêng nếu cần.
- [ ] Đã thử quyền bằng tài khoản có cùng vai trò với người nhận.
- [ ] Có quy trình **version history, rà soát quyền, thu hồi link và xử lý bản sao**.
- [ ] Đã ghi người sở hữu, mục đích chia sẻ, ngày cấp, ngày hết hạn và người chịu trách nhiệm rà soát.

**Ghi nhớ:** **Khóa ô và Protect Sheet giúp giữ công thức trong thao tác Excel thông thường; Protect Workbook Structure giữ cấu trúc sheet; quyền tệp quyết định ai được xem hoặc sửa; mã hóa bảo vệ bản tệp khi mở.** Một workbook chỉ sẵn sàng chia sẻ khi cả **công thức, nội dung ẩn, quyền theo danh tính, đường dẫn chia sẻ và quy trình thu hồi** đã được kiểm tra. Đừng dùng bảo vệ trang tính để thay thế kiểm soát truy cập dữ liệu.
