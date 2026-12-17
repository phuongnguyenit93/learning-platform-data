# Kiểm tra quyền truy cập giữa bảng nguồn và bảng đích khi dùng IMPORTRANGE

Trong **Business Intelligence (BI)**, Google Sheets thường được dùng để chia sẻ báo cáo lấy dữ liệu từ một bảng tính khác. Hàm `IMPORTRANGE` đưa một vùng dữ liệu từ **bảng nguồn (source spreadsheet)** sang **bảng đích (destination spreadsheet)** mà không phải sao chép thủ công. Tuy nhiên, kết nối này liên quan trực tiếp đến **quyền truy cập dữ liệu**: người tạo công thức cần quyền trên nguồn và quyền chỉnh sửa bảng đích; sau khi kết nối được cấp, những người có quyền chỉnh sửa bảng đích có thể sử dụng kết nối đó để nhập các vùng khác của bảng nguồn.

Vì vậy, kiểm tra quyền không chỉ là xử lý thông báo `#REF!`. Người làm báo cáo phải hiểu **ai được xem nguồn, ai được chỉnh sửa đích, ai có thể cấp kết nối, dữ liệu nào được phép đưa qua và ai sẽ nhìn thấy dữ liệu đã nhập**. Nếu bảng nguồn chứa thêm dữ liệu lương, thông tin khách hàng hoặc dữ liệu vận hành hạn chế, việc chỉ nhập một vùng đã được duyệt không bảo đảm những người chỉnh sửa bảng đích không thể yêu cầu vùng khác sau khi kết nối được cấp.

Bài học thuộc chương **Kết nối và cộng tác Sheets** của module `BUSINESS_INTELLIGENCE`. Sau bài học, bạn có thể:

- Phân biệt quyền trên bảng nguồn, quyền trên bảng đích và quyền kết nối `IMPORTRANGE`.
- Thiết lập kết nối lần đầu bằng **Allow access** và nhận diện lỗi quyền truy cập.
- Giải thích phạm vi ủy quyền giữa một cặp spreadsheet và rủi ro khi chia sẻ bảng đích cho nhiều editor.
- Thiết kế bảng nguồn xuất bản chỉ chứa dữ liệu được phép chia sẻ, áp dụng nguyên tắc **least privilege**.
- Kiểm tra kết quả nhập bằng số dòng, tổng kiểm soát và công thức tổng hợp.
- Xử lý lỗi, thay đổi quyền, cộng tác và quy trình thu hồi quyền mà không làm lộ dữ liệu.

## 1. Ba lớp quyền cần phân biệt

Khi dùng `IMPORTRANGE`, hãy tách ba câu hỏi:

1. **Ai được truy cập file nguồn?** Đây là quyền chia sẻ của spreadsheet chứa dữ liệu gốc.
2. **Ai được truy cập/chỉnh sửa file đích?** Đây là quyền chia sẻ của spreadsheet nhận dữ liệu và chứa công thức.
3. **File đích đã được nguồn cho phép kết nối chưa?** Đây là quyền kết nối giữa hai spreadsheet sau thao tác cấp phép ban đầu.

Ba lớp này có liên quan nhưng không đồng nghĩa:

| Lớp | Quyền thường cần | Ý nghĩa |
|---|---|---|
| **Nguồn** | Người thiết lập kết nối phải có quyền xem hoặc cao hơn trên file nguồn. | Có thể mở nguồn và đọc vùng được phép. Chủ sở hữu/biên tập viên nguồn quản lý việc chia sẻ file. |
| **Đích** | Người tạo hoặc sửa công thức cần quyền **Editor** trên file đích. | Có thể nhập công thức, xử lý kết quả và chia sẻ báo cáo. |
| **Kết nối nguồn–đích** | Người có quyền thiết lập kết nối xác nhận **Allow access** khi được yêu cầu. | Cho phép spreadsheet đích nhập dữ liệu từ spreadsheet nguồn theo cơ chế kết nối của Sheets. |

**Quy tắc cần nhớ:** sau khi kết nối giữa hai spreadsheet được cấp, **bất kỳ editor nào của spreadsheet đích đều có thể dùng kết nối đó để gọi `IMPORTRANGE` tới các vùng khác trong spreadsheet nguồn**. Họ không nhất thiết phải được chia sẻ trực tiếp file nguồn với tư cách từng cá nhân mới có thể sử dụng kết nối đã được cấp.

Người có quyền **Viewer** trên file đích có thể xem dữ liệu đã nhập và được hiển thị trong file đích. Họ không thể sửa công thức nếu chỉ có quyền xem. Vì vậy, việc chia sẻ file đích cũng là quyết định chia sẻ dữ liệu đã được đưa vào đó.

## 2. Tình huống thực hành: báo cáo bán hàng lấy từ bảng nguồn

Toàn bộ tên, dữ liệu và vai trò trong bài là **giả định để học**, không phải thông tin của tổ chức có thật.

Có hai spreadsheet:

- **Sales_Source**: do nhóm dữ liệu quản lý, chứa bảng xuất bán hàng được phép chia sẻ và một tab dữ liệu nội bộ hạn chế.
- **BI_Report**: do nhóm BI quản lý, nhận vùng bán hàng đã được duyệt và tạo báo cáo theo khu vực.

### 2.1. Dữ liệu được phép chia sẻ trong nguồn

Trong file Sales_Source, tạo tab **Approved_Export** với vùng `A1:D5`:

| `order_id` | `sale_date` | `region` | `net_sales_million_vnd` |
|---|---|---|---:|
| ORD-001 | 2026-07-01 | North | 120 |
| ORD-002 | 2026-07-02 | South | 180 |
| ORD-003 | 2026-07-03 | North | 90 |
| ORD-004 | 2026-07-04 | South | 110 |

Số tiền đã là **triệu VND** và là doanh số sau chiết khấu. Tổng kiểm soát của vùng này là:

- **4 đơn**.
- North: `120 + 90 = 210` triệu VND.
- South: `180 + 110 = 290` triệu VND.
- Tổng: `210 + 290 = 500` triệu VND.

### 2.2. Dữ liệu hạn chế trong cùng file nguồn

Giả sử file Sales_Source còn có tab **Payroll_Private** chứa mã nhân viên, mức lương và thông tin thanh toán. Dữ liệu này **không thuộc phạm vi báo cáo bán hàng** và người xem BI_Report không được phép biết.

Việc ẩn tab, bảo vệ vùng hoặc chỉ nhập `Approved_Export!A1:D5` trong công thức hiện tại **không phải ranh giới bảo mật đủ mạnh** đối với các editor của file đích. Sau khi kết nối được cấp, editor của BI_Report có thể sửa công thức để yêu cầu một vùng khác trong Sales_Source.

Nếu các editor báo cáo không được phép xem Payroll_Private, thiết kế an toàn hơn là tạo một spreadsheet nguồn xuất bản riêng, ví dụ **Sales_Approved_Publish**, chỉ chứa những cột và dòng đã được duyệt. Khi đó, kết nối từ BI_Report chỉ trỏ đến file đã được giảm thiểu dữ liệu ngay từ đầu.

### 2.3. Vai trò trong bài tập

| Vai trò | Quyền trên Sales_Source | Quyền trên BI_Report | Trách nhiệm |
|---|---|---|---|
| **Data steward** | Owner hoặc Editor | Có thể không cần quyền | Duyệt dữ liệu xuất bản và quyền nguồn. |
| **BI analyst thiết lập kết nối** | Viewer hoặc cao hơn | Editor | Tạo công thức và thực hiện kết nối lần đầu. |
| **BI analyst cộng tác** | Có thể không được chia sẻ trực tiếp | Editor | Chỉnh sửa công thức và báo cáo; phải được tin cậy với phạm vi dữ liệu mà kết nối cho phép. |
| **Quản lý xem báo cáo** | Không cần quyền nguồn | Viewer | Xem số liệu đã nhập và biểu đồ trong báo cáo đích. |
| **Người ngoài phạm vi** | Không có quyền | Không có quyền | Không được nhận liên kết hoặc dữ liệu. |

Không cấp Editor cho người chỉ cần xem báo cáo. Quyền chỉnh sửa file đích có ý nghĩa đặc biệt vì editor có thể thay đổi công thức và phạm vi dữ liệu được nhập.

## 3. Cách viết công thức IMPORTRANGE

Cú pháp:

```gs
=IMPORTRANGE(spreadsheet_url, range_string)
```

- `spreadsheet_url`: URL của spreadsheet nguồn hoặc khóa spreadsheet hợp lệ.
- `range_string`: chuỗi chỉ rõ tab và vùng cần nhập, ví dụ `Approved_Export!A1:D5`.
- Kết quả là một **mảng dữ liệu** đổ vào các ô bắt đầu tại ô đặt công thức.

Trong BI_Report, đặt URL nguồn vào ô `B1`, ví dụ sao chép URL của Sales_Source từ thanh địa chỉ trình duyệt. Tại tab Imported, ô A1:

```gs
=IMPORTRANGE($B$1,"Approved_Export!A1:D5")
```

Nếu tên tab có dấu cách, đặt tên tab trong dấu nháy đơn **bên trong chuỗi phạm vi**:

```gs
=IMPORTRANGE($B$1,"'Approved Export'!A1:D5")
```

Tên tab phải đúng chính tả, kể cả khoảng trắng. URL trong B1 chỉ là địa chỉ tham chiếu; **không phải mật khẩu hoặc cơ chế vượt quyền**. Người dùng vẫn phải có quyền phù hợp và spreadsheet phải được phép kết nối theo chính sách chia sẻ.

Nếu locale của spreadsheet dùng dấu chấm phẩy để phân tách đối số, có thể cần viết:

```gs
=IMPORTRANGE($B$1;"Approved_Export!A1:D5")
```

Không thay dấu phẩy nằm trong chuỗi văn bản `range_string`.

### 3.1. Kết quả kỳ vọng

Sau khi kết nối thành công, `Imported!A1:D5` có tiêu đề và bốn đơn giống `Approved_Export!A1:D5`. Kiểm tra:

| Kiểm tra | Kết quả |
|---|---:|
| Số đơn (không tính tiêu đề) | **4** |
| North | **210** |
| South | **290** |
| Tổng doanh số | **500 triệu VND** |

Không gõ thêm dữ liệu thủ công vào vùng spill của `IMPORTRANGE`. Nếu ô kết quả bị chặn bởi nội dung có sẵn, xóa vùng cản sau khi xác nhận nội dung đó không cần giữ; nếu không, Sheets có thể báo lỗi mở rộng mảng.

## 4. Cấp quyền kết nối lần đầu bằng Allow access

Để kết nối đúng:

1. **Data steward** xác nhận file nguồn, tab, cột và phạm vi được phép chuyển sang báo cáo.
2. Chia sẻ file nguồn cho tài khoản của **BI analyst thiết lập kết nối** với quyền **Viewer** nếu chỉ cần đọc dữ liệu.
3. Chia sẻ BI_Report cho analyst đó với quyền **Editor** để họ có thể tạo công thức.
4. Trong BI_Report, nhập công thức `IMPORTRANGE` với URL và vùng chính xác.
5. Lần đầu, Sheets có thể hiển thị `#REF!` cùng thông báo yêu cầu kết nối hai spreadsheet. Nhấp **Allow access** nếu đúng nguồn, đúng đích và đúng người có thẩm quyền đã phê duyệt.
6. Chờ dữ liệu tải, kiểm tra tiêu đề, số dòng, tổng doanh số và các nhóm khu vực.
7. Ghi nhận người cấp quyền, thời điểm, spreadsheet nguồn/đích và phạm vi dữ liệu đã duyệt trong quy trình quản lý báo cáo.

**Allow access không phải nút chia sẻ công khai.** Đây là hành động xác nhận kết nối giữa cặp spreadsheet. Không nhấp nếu URL nguồn không rõ, nguồn không thuộc phạm vi công việc hoặc bạn không có thẩm quyền cho phép dữ liệu được đưa sang file đích.

Kết nối thường chỉ cần được cấp **một lần cho một cặp spreadsheet nguồn–đích**. Nếu đã có kết nối được cấp, các công thức `IMPORTRANGE` khác từ cùng nguồn sang cùng đích có thể sử dụng kết nối đó. Việc đổi URL sang một spreadsheet khác là một cặp kết nối khác và có thể yêu cầu cấp quyền riêng.

### 4.1. Điều kiện để người thiết lập kết nối thao tác được

| Kiểm tra | Nếu không đạt |
|---|---|
| Tài khoản đang mở đúng Google account có quyền trên nguồn | Chuyển đúng tài khoản hoặc yêu cầu chủ nguồn chia sẻ đúng tài khoản. |
| Người thao tác có quyền Editor trên file đích | Nhờ owner file đích cấp Editor hoặc người có quyền thực hiện bước thiết lập. |
| Người thao tác có ít nhất quyền xem trên file nguồn | Yêu cầu data steward chia sẻ nguồn phù hợp. |
| URL nguồn và tên tab chính xác | Kiểm tra URL, tab, phạm vi và dấu nháy đơn nếu tên tab có khoảng trắng. |
| Chính sách tổ chức cho phép chia sẻ/kết nối | Liên hệ quản trị viên Google Workspace nếu quy tắc domain chặn. |

Không khắc phục lỗi bằng cách đổi file nguồn thành **Anyone with the link** hoặc công khai trên Internet. Chỉ dùng quyền chia sẻ tối thiểu theo chính sách tổ chức.

## 5. Phạm vi quyền sau khi kết nối được cấp

Đây là phần quan trọng nhất khi thiết kế báo cáo có dữ liệu nhạy cảm.

Khi kết nối Sales_Source → BI_Report đã được cấp:

- **Editor của BI_Report** có thể tạo hoặc sửa công thức `IMPORTRANGE` để nhập các vùng khác trong Sales_Source, không chỉ vùng đã dùng ở công thức ban đầu.
- **Viewer của BI_Report** có thể xem nội dung đã được đưa vào và hiển thị trong BI_Report, dù họ không được chia sẻ trực tiếp file nguồn.
- Việc **ẩn tab hoặc bảo vệ vùng trong file nguồn** không nên được xem là biện pháp ngăn editor của file đích nhập dữ liệu từ vùng đó.
- Người có quyền chia sẻ BI_Report có thể mở rộng đối tượng xem dữ liệu đã được nhập vào đích; vì vậy cần kiểm tra cả quyền của file đích.

Ví dụ, một editor có thể thay công thức trong tab Imported bằng:

```gs
=IMPORTRANGE($B$1,"Payroll_Private!A1:C100")
```

Nếu kết nối cho phép và file nguồn chứa vùng đó, công thức có thể nhập dữ liệu hạn chế vào BI_Report. Việc ví dụ này không nằm trong công thức báo cáo ban đầu **không ngăn được** editor thay công thức.

**Kết luận thiết kế:** chỉ kết nối tới spreadsheet đã được chuẩn bị để chia sẻ cho toàn bộ nhóm editor của file đích. Nếu nguồn có nhiều cấp độ bảo mật, hãy tách thành các spreadsheet xuất bản riêng theo nhóm quyền hoặc dùng một nền tảng có kiểm soát truy cập ở tầng dữ liệu.

## 6. Ma trận chia sẻ an toàn cho source và destination

| Nhu cầu | Nguồn nên chia sẻ thế nào? | Đích nên chia sẻ thế nào? |
|---|---|---|
| Một analyst tạo báo cáo bán hàng | Chia sẻ spreadsheet xuất bản cho analyst quyền Viewer. | Analyst là Editor; quản lý là Viewer. |
| Nhiều analyst cùng chỉnh công thức | Chỉ kết nối với nguồn đã được duyệt cho tất cả editor. | Chỉ thêm những người thật sự cần sửa báo cáo vào nhóm Editor. |
| Nhiều quản lý chỉ xem KPI | Không cần chia sẻ nguồn trực tiếp cho từng quản lý nếu họ chỉ xem đích. | Cấp Viewer theo nhóm quản lý; bảo đảm dữ liệu nhập vào đích được phép cho cả nhóm. |
| Nhà thầu chỉ được xem một số KPI | Tạo nguồn xuất bản riêng chỉ chứa KPI được phép. | Cấp Viewer cho nhà thầu trên file đích đã giảm thiểu dữ liệu. |
| Báo cáo có dữ liệu lương hoặc PII | Không dùng nguồn chung có vùng hạn chế nếu editor đích không được phép xem. | Dùng file đích riêng, nhóm editor riêng và nguồn xuất bản riêng theo quyền. |
| Nhóm ngoài tổ chức | Kiểm tra chính sách chia sẻ ngoài domain và chỉ cấp quyền được phê duyệt. | Chia sẻ có thời hạn/phạm vi nếu tổ chức hỗ trợ; rà soát khi kết thúc hợp đồng. |

### 6.1. Least privilege trong thực tế

Nguyên tắc **least privilege (quyền tối thiểu cần thiết)** gồm:

1. Người chỉ xem báo cáo nhận **Viewer**, không nhận Editor.
2. Người cần tạo công thức nhận Editor trên **file đích đã được duyệt**, không mặc nhiên nhận quyền Editor trên file nguồn.
3. Người thiết lập kết nối nhận quyền nguồn tối thiểu đủ để đọc và cấp phép.
4. File nguồn dùng cho kết nối chỉ chứa cột, hàng và dữ liệu mà mọi editor của đích đều được phép truy cập.
5. Định kỳ rà soát thành viên nhóm, quyền thừa kế từ Drive folder/shared drive và quyền chia sẻ ngoài tổ chức.

**Ẩn tab không phải bảo mật.** Protected ranges chủ yếu kiểm soát sửa đổi, không tạo một ranh giới bí mật để chống người có quyền phù hợp lấy dữ liệu. Nếu một nhóm không được xem cột lương, đừng để cột lương trong spreadsheet đã cấp kết nối cho nhóm đó.

## 7. Tạo báo cáo tổng hợp sau khi nhập

Khi Imported!A1:D5 đã nhận dữ liệu, có thể tạo bảng tổng hợp khu vực tại tab Report.

Ví dụ dùng QUERY:

```gs
=QUERY(
  Imported!A1:D5,
  "select C, sum(D) where A is not null group by C label sum(D) 'Net sales'",
  1
)
```

Kết quả:

| Region | Net sales (triệu VND) |
|---|---:|
| North | **210** |
| South | **290** |

Tổng hai khu vực phải bằng **500 triệu VND**, đúng với tổng kiểm soát ở nguồn.

Không nên dùng một công thức `IMPORTRANGE` riêng cho từng ô hoặc từng KPI nếu có thể nhập một vùng đã duyệt rồi tổng hợp tại đích. Nhập một vùng gọn giúp giảm số kết nối/công thức, dễ đối soát và giảm tải tính toán. Chỉ nhập các cột cần thiết thay vì toàn bộ cột hoặc cả spreadsheet.

### 7.1. Không dùng bộ lọc giao diện như một cơ chế bảo mật

Nếu BI_Report có một tab chứa toàn bộ dữ liệu đã nhập, sau đó dùng filter hoặc slicer để quản lý chỉ nhìn North, người có quyền xem file vẫn có thể có cách xem các dòng khác tùy quyền và thiết kế. Bộ lọc chỉ là **cách trình bày**; không phải quyền truy cập theo hàng.

Nếu người dùng North không được phép xem South, hãy tạo nguồn xuất bản riêng chỉ chứa North hoặc dùng hệ thống báo cáo có row-level security thực sự. Không đưa toàn bộ dữ liệu vào file chung rồi dựa vào bộ lọc để che.

## 8. Kiểm tra kết nối và xử lý lỗi

Các lỗi của `IMPORTRANGE` thường liên quan đến quyền, địa chỉ, phạm vi hoặc tải dữ liệu. Hãy kiểm tra theo thứ tự:

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `#REF!` kèm **You need to connect these sheets** | Cặp nguồn–đích chưa được cấp kết nối. | Xác minh URL, người thao tác, quyền nguồn/đích rồi nhấp **Allow access**. |
| `#REF!` báo không có quyền truy cập | Người thiết lập không có quyền nguồn, kết nối bị thay đổi hoặc chính sách tổ chức chặn. | Xác minh tài khoản, quyền chia sẻ và chính sách Workspace với data steward/admin. |
| `#REF!` báo không tìm thấy vùng/phạm vi | Sai tên tab, sai cú pháp range hoặc tab đã đổi tên/xóa. | Kiểm tra `range_string`, tên tab, dấu nháy đơn và địa chỉ ô. |
| `#VALUE!` hoặc lỗi phân tích công thức | Sai dấu phân cách đối số hoặc tham số công thức. | Kiểm tra locale, dấu `,`/`;` và dấu ngoặc kép. |
| `#N/A` hoặc trạng thái đang tải | Dữ liệu chưa tải xong, công thức nguồn phụ thuộc nhiều bước hoặc lỗi tạm thời. | Chờ tải, kiểm tra kết nối và giảm chuỗi phụ thuộc. |
| Kết quả rỗng | Vùng nguồn trống, sai tab/vùng hoặc dữ liệu bị lọc/đã thay đổi. | Mở nguồn và kiểm tra chính xác vùng được yêu cầu. |
| Kết quả thiếu dòng/cột | Chọn phạm vi quá ngắn hoặc nguồn đã thêm trường. | Đối chiếu header, số dòng và phiên bản schema; cập nhật range đã duyệt. |
| Công thức tải rất chậm | Nhập quá nhiều dữ liệu, nhiều công thức lặp hoặc chuỗi `IMPORTRANGE` lồng nhau. | Giảm phạm vi, nhập một lần vào tab staging, tổng hợp tại đích hoặc chuyển ETL sang công cụ phù hợp. |
| Báo vượt dung lượng dữ liệu | Một yêu cầu nhập quá lớn. | Chỉ nhập các cột/hàng cần thiết, chia theo phạm vi nghiệp vụ được kiểm soát hoặc dùng pipeline dữ liệu. |

### 8.1. Checklist khi gặp #REF!

1. Xác nhận công thức có đúng URL của file nguồn được phê duyệt.
2. Mở file nguồn bằng đúng tài khoản đang thiết lập kết nối.
3. Kiểm tra người thao tác có Editor ở file đích và ít nhất quyền xem ở nguồn.
4. Xác nhận đúng tab và vùng, ví dụ `Approved_Export!A1:D5`.
5. Nếu có thông báo kết nối lần đầu, xác minh nguồn–đích rồi mới chọn **Allow access**.
6. Nếu không có nút cấp quyền, kiểm tra kết nối đã tồn tại hay chưa, quyền file và chính sách chia sẻ domain.
7. Kiểm tra vùng đổ kết quả có ô cản hoặc công thức lỗi khác không.
8. Ghi nhận lỗi, thời điểm và người xử lý nếu báo cáo đang được vận hành chính thức.

**Không nhờ người dùng đổi nguồn thành công khai chỉ để làm biến mất #REF!.** Nếu chính sách tổ chức chặn kết nối, chuyển sang quy trình xuất bản dữ liệu được quản trị hoặc nhờ quản trị viên phê duyệt.

## 9. Thay đổi quyền, thu hồi kết nối và vòng đời báo cáo

Quyền truy cập có thể thay đổi khi nhân viên chuyển nhóm, kết thúc hợp đồng, spreadsheet được chuyển chủ sở hữu hoặc chính sách tổ chức được cập nhật.

Khi cần thu hồi:

1. Xác định spreadsheet nguồn và đích, owner hiện tại, người dùng có quyền Editor/Viewer và các quyền được thừa kế.
2. Nếu người dùng không còn cần sửa báo cáo, hạ từ Editor xuống Viewer hoặc loại khỏi file đích theo quy trình.
3. Nếu cần ngừng việc đích lấy dữ liệu nguồn, data steward kiểm tra cơ chế chia sẻ/kết nối và thay đổi quyền ở nguồn theo khả năng quản trị của tổ chức; sau đó kiểm thử lại công thức và báo cáo.
4. Xem xét tạo nguồn xuất bản mới hoặc đích mới nếu phạm vi người dùng thay đổi đáng kể.
5. Kiểm tra báo cáo, bản sao, bản tải xuống và các hệ thống nhận dữ liệu khác theo chính sách lưu trữ.

Thu hồi quyền có thể khiến công thức không còn cập nhật hoặc hiển thị lỗi. **Không giả định rằng thu hồi kết nối tự xóa mọi bản sao dữ liệu đã được nhập hoặc tải xuống trước đó.** Khi dữ liệu đã nằm trong file đích, người có quyền trên đích có thể đã xem, sao chép hoặc xuất dữ liệu đó; cần quản lý cả vòng đời của các bản sao.

### 9.1. Tách nguồn xuất bản theo đối tượng nhận

Một mô hình có thể quản lý:

| Spreadsheet xuất bản | Nội dung được phép | Đối tượng đích |
|---|---|---|
| Sales_Publish_Managers | Doanh số tổng hợp theo vùng/tháng. | Nhóm quản lý. |
| Sales_Publish_Analysts | Giao dịch đã loại trường nhạy cảm, cần phân tích chi tiết. | Nhóm analyst được duyệt. |
| Sales_Publish_External | Chỉ KPI tổng hợp đã được phép chia sẻ ngoài tổ chức. | Đối tác/nhà thầu được duyệt. |

Mỗi file xuất bản có owner, danh sách người được xem, schema, lịch cập nhật và mục đích rõ. Khi dùng `IMPORTRANGE`, kết nối đến **đúng file xuất bản** cho từng nhóm. Đây là cách giảm thiểu rủi ro do editor đích có khả năng yêu cầu vùng khác trong file nguồn đã kết nối.

## 10. Những giới hạn cần biết khi dùng IMPORTRANGE trong BI

- `IMPORTRANGE` phù hợp để kết nối các bảng tính có phạm vi dữ liệu vừa phải; không phải hệ thống ETL hoặc kho dữ liệu cho mọi quy mô.
- Công thức nhập dữ liệu có thể mất thời gian cập nhật; nhiều tầng `IMPORTRANGE` lồng nhau làm tăng độ trễ và khó truy nguyên lỗi.
- Kết nối không thay thế kiểm tra **chất lượng dữ liệu, khóa duy nhất, tính đầy đủ, quyền theo hàng và phân loại thông tin**.
- Địa chỉ spreadsheet và `range_string` không phải thông tin bí mật; không dùng chúng như cơ chế xác thực.
- Người xem file đích có thể thấy dữ liệu đã được nhập vào đích; việc không chia sẻ trực tiếp nguồn không làm dữ liệu trong đích trở nên riêng tư.
- Nếu báo cáo cần phân quyền theo hàng/người dùng, lịch sử truy cập chi tiết, refresh có SLA hoặc lượng dữ liệu lớn, hãy xem xét cơ sở dữ liệu, pipeline ETL, Looker/Power BI hoặc hệ thống có cơ chế bảo mật phù hợp.

### 10.1. Tối ưu phạm vi nhập

Thay vì:

```gs
=IMPORTRANGE($B$1,"Approved_Export!A:Z")
```

nên chỉ nhập vùng có cột và hàng cần thiết:

```gs
=IMPORTRANGE($B$1,"Approved_Export!A1:D5000")
```

Phạm vi nhỏ giúp giảm dữ liệu truyền, tốc độ xử lý và rủi ro vô tình kéo thêm cột ngoài mục đích. Tuy nhiên, **giới hạn range không phải biện pháp bảo mật với editor của file đích** sau khi kết nối; họ có thể sửa range. Bảo mật phải được thiết kế ở file nguồn xuất bản và quyền chia sẻ.

## 11. Quy trình nghiệm thu trước khi chia sẻ báo cáo

Một quy trình gọn cho nhóm BI:

1. **Phê duyệt dữ liệu:** data steward xác nhận trường nào được chuyển sang báo cáo, mục đích và người nhận.
2. **Chuẩn bị nguồn xuất bản:** chỉ giữ bảng/cột cần thiết, loại dữ liệu nhạy cảm không thuộc phạm vi, kiểm tra dữ liệu trước khi chia sẻ.
3. **Rà soát quyền:** analyst thiết lập có Viewer nguồn và Editor đích; danh sách editor đích chỉ gồm người được tin cậy với dữ liệu trong nguồn xuất bản.
4. **Thiết lập kết nối:** dùng `IMPORTRANGE`, xác minh URL và range, nhấp Allow access sau khi được duyệt.
5. **Kiểm tra dữ liệu:** số dòng, header, tổng tiền, nhóm vùng và ngày dữ liệu mới nhất.
6. **Tạo báo cáo:** QUERY/Pivot/Chart trên tab nhập, ghi rõ đơn vị, kỳ và mốc cập nhật.
7. **Chia sẻ đích:** quản lý/độc giả chỉ nhận Viewer; rà soát quyền tải xuống/chia sẻ theo chính sách.
8. **Giám sát:** theo dõi lỗi, thay đổi schema, người có quyền và lịch refresh.
9. **Thu hồi:** khi hết nhu cầu, cập nhật quyền, đánh giá các bản sao và lưu dấu vết thay đổi.

## 12. Bộ dữ liệu kiểm thử và bài tập thực hành

Dùng đúng tình huống hai file ở mục 2. File nguồn có:

- `Approved_Export!A1:D5`: 4 đơn, tổng **500 triệu VND**.
- `Payroll_Private`: tab dữ liệu hạn chế, không thuộc phạm vi báo cáo bán hàng.

File đích BI_Report có:

- Ô `B1`: URL của Sales_Source hoặc file xuất bản đã được duyệt.
- Tab `Imported`: công thức `IMPORTRANGE` tại `A1`.
- Tab `Report`: tổng hợp theo vùng bằng `QUERY`.

Tự giải trước khi xem đáp án:

1. Analyst cần quyền gì trên nguồn và đích để tạo công thức và thực hiện bước kết nối đầu tiên?
2. Khi xuất hiện `#REF!` kèm yêu cầu kết nối, phải kiểm tra những gì trước khi nhấp **Allow access**?
3. Sau khi kết nối được cấp, tại sao không nên chia sẻ quyền Editor trên BI_Report cho người chỉ cần xem doanh số?
4. Nếu editor đích đổi công thức sang `Payroll_Private!A1:C100`, rủi ro nào phát sinh? Vì sao chỉ giới hạn range trong công thức hiện tại không đủ?
5. Tính tổng North, South và toàn bộ doanh số trong Approved_Export.
6. Viết công thức `IMPORTRANGE` để nhập vùng A1:D5 từ tab Approved_Export, dùng URL đặt tại B1.
7. Viết công thức `QUERY` để cộng net_sales_million_vnd theo region. Kết quả phải khớp tổng kiểm soát nào?
8. Nếu một người có Viewer trên BI_Report nhưng không có quyền trực tiếp trên Sales_Source, họ có thể xem dữ liệu đã nhập trong file đích không?
9. Nếu nguồn đổi tên tab Approved_Export thành Approved Sales, cần kiểm tra và cập nhật gì?
10. Khi kết thúc hợp đồng với một analyst, cần rà soát những quyền và bản sao dữ liệu nào?

### Đáp án tự đối chiếu

1. Người thiết lập cần **Viewer hoặc cao hơn trên nguồn** và **Editor trên đích** để nhập công thức/cấp kết nối. Quyền owner/editor của nguồn vẫn do data steward quản lý.
2. Xác minh đúng tài khoản, URL nguồn, file đích, quyền Viewer nguồn/Editor đích, tên tab/range và chính sách chia sẻ. Chỉ nhấp Allow access khi đúng cặp spreadsheet và được phép chia sẻ dữ liệu.
3. Editor có thể sửa công thức và dùng kết nối đã cấp để yêu cầu các vùng khác trong file nguồn. Quyền Editor vượt quá nhu cầu của người chỉ đọc báo cáo.
4. Có nguy cơ đưa dữ liệu lương vào file báo cáo, nơi các editor và viewer đích có thể nhìn thấy theo quyền của họ. Range ban đầu không phải ranh giới bảo mật; hãy dùng nguồn xuất bản chỉ chứa dữ liệu được phép chia sẻ.
5. North **210**, South **290**, tổng **500 triệu VND**.
6. `=IMPORTRANGE($B$1,"Approved_Export!A1:D5")`.
7. `=QUERY(Imported!A1:D5,"select C, sum(D) where A is not null group by C label sum(D) 'Net sales'",1)`. Kết quả North 210, South 290, tổng 500.
8. **Có thể.** Viewer của đích được xem nội dung đã nhập và hiển thị trong file đích; họ không cần quyền chỉnh sửa công thức để đọc dữ liệu đó.
9. Cập nhật `range_string` thành `'Approved Sales'!A1:D5` (chú ý dấu nháy đơn bên trong chuỗi), kiểm tra công thức, số dòng/cột và kết quả đối soát sau khi tải lại.
10. Rà soát quyền Editor/Viewer ở cả nguồn và đích, quyền nhóm/Drive folder/shared drive, kết nối đang hoạt động, các file xuất bản khác, bản sao/download và quy trình thu hồi; không giả định xóa quyền sẽ xóa các bản sao đã tạo.

## 13. Checklist trước khi đưa IMPORTRANGE vào báo cáo BI

| Hạng mục | Câu hỏi nghiệm thu |
|---|---|
| **Mục đích** | Có lý do rõ để nhập dữ liệu từ spreadsheet nguồn sang đích không? |
| **Nguồn xuất bản** | File nguồn có chỉ chứa những trường/dòng mà mọi editor của đích được phép truy cập không? |
| **Quyền nguồn** | Người thiết lập có quyền đọc phù hợp; nguồn không bị chia sẻ công khai ngoài ý muốn? |
| **Quyền đích** | Editor được giới hạn theo nhu cầu; Viewer chỉ xem báo cáo? |
| **Allow access** | Đúng cặp nguồn–đích, đúng tài khoản, đúng người phê duyệt? |
| **Phạm vi ủy quyền** | Nhóm editor đích được tin cậy với khả năng nhập vùng khác trong nguồn đã kết nối? |
| **Công thức** | URL, tab, range, dấu phân cách đối số và tên hàm chính xác? |
| **Đối soát** | 4 đơn, North 210, South 290, tổng 500 triệu VND? |
| **Bảo mật** | Không dựa vào tab ẩn, protected range hoặc filter để che dữ liệu nhạy cảm? |
| **Hiệu năng** | Chỉ nhập phạm vi cần thiết, tránh công thức lặp và chuỗi IMPORTRANGE nhiều tầng? |
| **Vận hành** | Có owner, lịch refresh, quy trình đổi schema, xử lý lỗi và thu hồi quyền? |
| **Bản sao** | Đã hiểu dữ liệu đã nhập/tải xuống có thể tồn tại sau khi quyền nguồn bị thay đổi? |

**Ghi nhớ:** `IMPORTRANGE` tạo một kết nối dữ liệu giữa **bảng nguồn** và **bảng đích**. Người thiết lập cần quyền đọc nguồn, quyền chỉnh sửa đích và xác nhận **Allow access**. Sau khi kết nối được cấp, editor của đích có thể dùng kết nối để nhập những vùng khác của nguồn; viewer của đích cũng có thể xem dữ liệu đã được đưa vào báo cáo. Vì vậy, hãy kết nối tới **nguồn xuất bản đã giảm thiểu dữ liệu**, giới hạn editor của file đích, đối soát kết quả và quản lý cả vòng đời quyền lẫn các bản sao dữ liệu trước khi chia sẻ báo cáo BI.
