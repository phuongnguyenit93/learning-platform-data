# Phân biệt quyền chia sẻ Sheets với bảo vệ vùng và ẩn tab

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **quyền truy cập tệp Google Sheets** (Viewer, Commenter, Editor) với **bảo vệ trang/vùng dữ liệu** và thao tác **ẩn tab**.
2. Chọn quyền chia sẻ theo vai trò, phạm vi công việc và nguyên tắc **chỉ cấp quyền tối thiểu cần thiết** khi cộng tác làm báo cáo BI.
3. Thiết lập bảo vệ sheet hoặc range để giới hạn người được sửa công thức, mục tiêu và vùng dữ liệu đã chốt; phân biệt cảnh báo với hạn chế chỉnh sửa thực sự.
4. Giải thích vì sao ẩn tab và bảo vệ vùng **không phải biện pháp bảo mật dữ liệu**, không thay thế quyền chia sẻ tệp hoặc kiểm soát truy cập theo từng người.
5. Đánh giá rủi ro khi dùng `IMPORTRANGE` và tệp trung gian; xây dựng quy trình chia sẻ, rà soát quyền, kiểm thử và thu hồi quyền phù hợp cho **BUSINESS_INTELLIGENCE**.

## 1. Ba lớp điều khiển thường bị nhầm lẫn

Một workbook Google Sheets có thể chứa dữ liệu giao dịch, KPI, kế hoạch, công thức, bảng tổng hợp và các tab phục vụ nhiều nhóm. Khi chia sẻ, người tạo thường gặp ba thao tác có tên gần nhau nhưng giải quyết ba mục đích khác nhau:

| Cơ chế | Câu hỏi mà nó trả lời | Ví dụ | Không giải quyết được |
|---|---|---|---|
| **Chia sẻ tệp (Share)** | Ai có thể mở tệp và họ có thể xem, bình luận hay chỉnh sửa? | Quản lý vùng chỉ xem báo cáo; nhóm BI được chỉnh sửa | Không tự giới hạn người xem chỉ thấy một vài dòng trong cùng tệp |
| **Bảo vệ sheet/range (Protect sheets and ranges)** | Trong số những người đã có quyền chỉnh sửa tệp, ai được sửa vùng hoặc trang cụ thể? | Chỉ nhóm BI được sửa công thức KPI; nhóm vận hành nhập dữ liệu ở vùng đầu vào | Không giấu dữ liệu khỏi người đã có quyền xem tệp; không thay thế quyền truy cập tệp |
| **Ẩn tab (Hide sheet)** | Tab nào được hiển thị trên thanh điều hướng để giao diện gọn hơn? | Ẩn tab danh mục kỹ thuật ít dùng khỏi giao diện hằng ngày | Không tạo quyền riêng tư; không bảo đảm dữ liệu trong tab được giữ bí mật |

**Quy tắc cần nhớ:** quyền chia sẻ kiểm soát **ai được vào tệp**; bảo vệ vùng kiểm soát **ai được sửa một phần tệp**; ẩn tab chỉ thay đổi **cách hiển thị tab**. Không dùng hai thao tác sau để thay cho việc giới hạn quyền truy cập dữ liệu.

Trong công việc **BUSINESS_INTELLIGENCE**, nếu báo cáo doanh thu toàn công ty được chia sẻ cho quản lý vùng, việc khóa công thức và ẩn tab nguồn không làm cho dữ liệu của vùng khác biến mất khỏi tệp. Nếu người dùng không được phép xem dữ liệu đó, phải thiết kế quyền truy cập và phạm vi tệp ngay từ đầu.

## 2. Quyền chia sẻ tệp Google Sheets

### 2.1. Các vai trò cơ bản

| Vai trò | Có thể làm gì? | Phù hợp với |
|---|---|---|
| **Viewer (Người xem)** | Xem nội dung tệp; không sửa ô hoặc cấu trúc trang tính | Lãnh đạo, quản lý chỉ cần đọc báo cáo |
| **Commenter (Người nhận xét)** | Xem và thêm nhận xét; không sửa trực tiếp giá trị ô | Người rà soát, chủ sở hữu nghiệp vụ cần phản hồi |
| **Editor (Người chỉnh sửa)** | Sửa dữ liệu và nội dung được phép trong tệp; có thể làm việc với công thức, tab và cấu trúc tùy bảo vệ/quyền | Nhóm BI, người nhập liệu được phân quyền |
| **Owner (Chủ sở hữu)** | Quản lý tệp và quyền chia sẻ; có thể chuyển quyền sở hữu theo chính sách | Chủ sở hữu báo cáo hoặc tổ chức quản trị tệp |

Trong môi trường Google Workspace, quản trị viên có thể áp dụng chính sách bổ sung về chia sẻ ngoài tổ chức, chuyển quyền sở hữu và tải xuống. Một số tùy chọn giao diện cũng phụ thuộc loại tài khoản và cấu hình tổ chức. Hãy kiểm tra chính sách thực tế trước khi thiết kế quy trình.

**Đừng cấp Editor chỉ vì người dùng cần lọc hoặc xem báo cáo.** Người xem có thể sử dụng bộ lọc hoặc filter view theo khả năng được hỗ trợ mà không cần quyền sửa dữ liệu nguồn. Nếu chỉ cần phản hồi, Commenter thường phù hợp hơn Editor.

### 2.2. Phạm vi truy cập chung (General access)

Trong hộp thoại **Share**, tệp thường có lựa chọn phạm vi truy cập chung:

- **Restricted (Bị hạn chế):** chỉ những người hoặc nhóm đã được cấp quyền mới mở được tệp.
- **Anyone with the link (Bất kỳ ai có đường liên kết):** người có liên kết có thể truy cập theo vai trò được chọn, nếu chính sách tổ chức cho phép.

Với báo cáo kinh doanh có dữ liệu nội bộ, mặc định nên bắt đầu từ **Restricted**, sau đó cấp cho đúng người hoặc nhóm. Chỉ dùng chia sẻ bằng liên kết rộng khi dữ liệu được phê duyệt để chia sẻ theo phạm vi đó.

Một đường liên kết không tự làm nội dung trở thành an toàn. Nếu quyền là **Editor**, người nhận có thể thay đổi dữ liệu trong phạm vi được phép; nếu quyền là Viewer, họ vẫn có thể xem toàn bộ nội dung tệp mà vai trò Viewer được phép thấy.

### 2.3. Cấp quyền trực tiếp cho người hoặc nhóm

Quy trình thông thường:

1. Mở tệp và nhấn **Share**.
2. Nhập địa chỉ tài khoản hoặc nhóm được phép truy cập.
3. Chọn vai trò **Viewer**, **Commenter** hoặc **Editor** theo nhiệm vụ thực tế.
4. Ghi lời nhắn ngắn về mục đích chia sẻ nếu cần.
5. Gửi lời mời hoặc áp dụng thay đổi theo giao diện.
6. Kiểm tra danh sách người có quyền sau khi cấp; rà soát các quyền cũ và liên kết chung.

Nếu tổ chức có nhóm Google Groups, cấp quyền cho **nhóm công việc** thường dễ quản lý hơn thêm từng người thủ công. Khi nhân sự chuyển nhóm, quản trị viên cập nhật thành viên nhóm theo quy trình; quyền trên tệp có thể tiếp tục theo nhóm đã cấp.

Không gửi tệp cho cả danh sách người nhận rộng chỉ vì một người trong nhóm cần chỉnh sửa. Tách nhóm Viewer, Commenter và Editor theo trách nhiệm sẽ giảm nguy cơ thay đổi ngoài ý muốn.

### 2.4. Quyền chia sẻ lại và tải xuống

Chủ sở hữu có thể kiểm tra cài đặt chia sẻ để quyết định Editor có được **thay đổi quyền và chia sẻ tệp** hay không. Với người xem/người nhận xét, có thể có tùy chọn hạn chế **tải xuống, in và sao chép** trong giao diện chia sẻ, tùy chính sách và loại tài khoản.

Các cài đặt này giúp giảm một số đường sao chép nội dung nhưng **không bảo đảm ngăn mọi hình thức trích xuất**: người có quyền xem vẫn có thể ghi lại thông tin theo cách khác, chẳng hạn chụp màn hình hoặc nhập lại dữ liệu. Không dùng tùy chọn này như cam kết bảo mật tuyệt đối.

Nếu dữ liệu nhạy cảm, giải pháp chính là **không đưa dữ liệu đó vào tệp chia sẻ cho nhóm không được phép xem**. Cần tách tệp, thu hẹp trường dữ liệu, hoặc dùng nền tảng có kiểm soát truy cập phù hợp.

## 3. Bảo vệ trang tính và vùng dữ liệu

### 3.1. Protect sheets and ranges dùng để làm gì?

Trong Google Sheets, mục **Data → Protect sheets and ranges** cho phép thiết lập:

- Bảo vệ **toàn bộ sheet**, có thể cho phép một số vùng được chỉnh sửa.
- Bảo vệ **một range** cụ thể, chẳng hạn cột công thức hoặc vùng tổng hợp.
- Chọn cách xử lý: **Show a warning when editing this range** hoặc **Restrict who can edit this range**.

Ví dụ workbook báo cáo doanh thu:

- Nhóm vận hành được phép nhập dữ liệu ở `Transactions!A2:G`.
- Nhóm BI chịu trách nhiệm sửa công thức ở `Transactions!H2:J`.
- Các ô KPI tổng hợp trên tab `Dashboard` chỉ do nhóm BI duy trì.
- Người dùng quản lý vùng có quyền Viewer nên không sửa ô nào, dù các vùng có được bảo vệ hay không.

### 3.2. Cảnh báo khác với hạn chế chỉnh sửa

| Tùy chọn | Hành vi | Khi nào dùng |
|---|---|---|
| **Show a warning when editing this range** | Hiển thị cảnh báo trước khi người dùng sửa; người có quyền Editor vẫn có thể tiếp tục chỉnh sửa | Vùng dễ gây nhầm lẫn nhưng vẫn cần cho phép sửa linh hoạt |
| **Restrict who can edit this range** | Chỉ những người được phép theo cấu hình mới chỉnh sửa vùng được bảo vệ | Công thức, cấu trúc, bảng mục tiêu hoặc vùng đã chốt cần giới hạn người sửa |

**Warning không phải khóa.** Nếu cần ngăn người dùng sửa công thức, chọn cơ chế hạn chế người được chỉnh sửa và thử bằng tài khoản Editor khác để xác nhận hành vi.

### 3.3. Bảo vệ một vùng công thức

Ví dụ trên tab `Transactions`:

| Cột | Trường | Người được phép sửa |
|---|---|---|
| A:G | Ngày, mã giao dịch, cửa hàng, sản phẩm, số lượng, đơn giá, chiết khấu | Nhóm nhập liệu được phân công |
| H | Doanh thu thuần tính bằng công thức | Nhóm BI |
| I | Giá vốn tính bằng công thức | Nhóm BI |
| J | Lợi nhuận gộp tính bằng công thức | Nhóm BI |

Các bước:

1. Chọn vùng công thức, ví dụ `H2:J1000`.
2. Vào **Data → Protect sheets and ranges**.
3. Chọn **Add a sheet or range** và kiểm tra đúng tên sheet, địa chỉ range.
4. Đặt mô tả dễ hiểu, ví dụ **“Cột tính KPI — chỉ nhóm BI được sửa”**.
5. Chọn **Set permissions**.
6. Chọn **Restrict who can edit this range**; chỉ định người/nhóm được phép sửa theo vai trò.
7. Lưu thiết lập và thử bằng một tài khoản Editor không nằm trong danh sách được phép.

Nếu dùng Excel-like formula trong cột H:J, việc bảo vệ chỉ hạn chế thao tác sửa; **người có quyền xem tệp vẫn nhìn thấy công thức/kết quả và dữ liệu mà tệp hiển thị**. Bảo vệ vùng không làm công thức thành bí mật.

### 3.4. Bảo vệ toàn bộ sheet nhưng cho phép vùng nhập

Giả sử tab `Targets` chứa mục tiêu theo cửa hàng:

- Các ô mục tiêu do quản lý tài chính nhập ở `B2:B20`.
- Công thức chênh lệch và tỷ lệ đạt kế hoạch ở `C2:D20` do BI quản lý.
- Tiêu đề, chú giải và cấu trúc bảng cần được giữ ổn định.

Có thể bảo vệ toàn sheet, sau đó khai báo vùng nhập được phép. Cần kiểm thử rằng:

- Nhóm được giao nhập mục tiêu có thể sửa đúng ô được phép.
- Họ không thể sửa công thức ở C:D hoặc tiêu đề nếu không được cấp quyền.
- Nhóm BI được phép chỉnh sửa các vùng quản trị theo quy trình.
- Người dùng Viewer/Commenter vẫn có quyền tương ứng ở cấp tệp, không bị biến thành Editor chỉ vì range có danh sách cho phép.

Quyền truy cập tệp và quyền sửa vùng là hai lớp độc lập. **Bảo vệ range không thể cấp quyền mở tệp cho người chưa được chia sẻ.**

### 3.5. Giới hạn của bảo vệ range

- Bảo vệ vùng **không ẩn giá trị** khỏi người có quyền xem tệp.
- Nó không thay thế việc chia sẻ tệp với đúng người; người không có quyền tệp không thể được cấp quyền chỉ bằng danh sách bảo vệ range.
- Nó không phải cơ chế mật khẩu để mã hóa hoặc giữ bí mật nội dung.
- Người có quyền thích hợp vẫn có thể tạo bản sao, thay đổi bản sao của họ hoặc truy cập nội dung theo các quyền tải/copy được áp dụng.
- Chủ sở hữu và người có quyền quản trị phù hợp có thể thay đổi cấu hình bảo vệ.
- Một số thao tác nhập, dán, tự động hóa hoặc tích hợp cần được kiểm tra trong môi trường thực tế; đừng giả định mọi quy trình đều bị chặn theo cùng một cách.

Vì thế, **Protect sheets and ranges là kiểm soát toàn vẹn dữ liệu/chỉnh sửa**, không phải kiểm soát bảo mật truy cập nội dung.

## 4. Ẩn tab: tổ chức giao diện, không giấu dữ liệu

### 4.1. Ẩn và hiện sheet

Google Sheets cho phép ẩn một tab để thanh tab gọn hơn:

1. Nhấn mũi tên hoặc menu của tab cần ẩn.
2. Chọn **Hide sheet**.
3. Để hiện lại, mở menu **View → Hidden sheets** (nhãn/menu có thể thay đổi theo giao diện) và chọn sheet muốn hiện.

Ví dụ workbook có các tab:

- `Dashboard`: trang tổng hợp cho quản lý.
- `Transactions`: dữ liệu giao dịch.
- `Targets`: kế hoạch theo cửa hàng.
- `ProductMap`: bảng ánh xạ mã sản phẩm.
- `ReadMe`: hướng dẫn sử dụng.

Có thể ẩn `ProductMap` để người dùng thường xuyên mở file tập trung vào Dashboard. Đây là **quyết định trình bày**, không phải quyết định ai được phép xem dữ liệu trong ProductMap.

### 4.2. Người có quyền chỉnh sửa có thể hiện lại tab

Ẩn tab không xóa sheet, không xóa dữ liệu và không tạo một ranh giới quyền riêng. Người có quyền chỉnh sửa tệp thường có thể **hiện lại tab ẩn** và thay đổi cấu trúc workbook.

Với người chỉ xem hoặc nhận xét, giao diện chia sẻ thông thường không cho họ chỉnh sửa cấu trúc như Editor. Tuy nhiên, không nên dựa vào việc họ không thấy tab trên thanh điều hướng để khẳng định nội dung tab là bí mật. Nếu chính sách cho phép tạo bản sao/tải xuống hoặc có đường kết nối khác, nội dung ẩn có thể được tiếp cận qua bản sao hoặc cách trích xuất khác.

**Nếu dữ liệu không được phép xem, hãy loại dữ liệu đó khỏi tệp chia sẻ hoặc đặt trong tệp riêng có quyền Restricted.** Không đặt dữ liệu lương, thông tin cá nhân, giá hợp đồng hoặc dữ liệu khách hàng nhạy cảm trong một tab rồi chỉ Hide sheet.

### 4.3. Ẩn tab và bảo vệ tab là hai thao tác khác nhau

| Tình huống | Hide sheet | Protect sheet |
|---|---|---|
| Tab không xuất hiện trên thanh điều hướng thông thường | Có | Không |
| Giới hạn người được sửa nội dung | Không | Có thể, tùy cấu hình |
| Giữ nội dung bí mật khỏi người xem tệp | Không bảo đảm | Không |
| Giúp giao diện báo cáo gọn hơn | Có | Không |
| Ngăn Editor hiện lại tab | Không | Không nên coi là cơ chế ngăn hiện tab |
| Ngăn Editor sửa công thức trên sheet | Không | Có thể, tùy quyền bảo vệ |

Có thể **vừa ẩn vừa bảo vệ** một sheet để tránh sửa nhầm và giảm nhiễu giao diện, nhưng hai thao tác vẫn không tạo ra bảo mật nội dung.

## 5. Ví dụ thiết kế quyền cho workbook BI

Giả sử doanh nghiệp có workbook `BI_Sales_Monthly` với dữ liệu tháng 11/2026:

| Tab | Nội dung | Phân loại |
|---|---|---|
| `Dashboard` | Doanh thu, mức đạt kế hoạch, cảnh báo theo cửa hàng | Báo cáo nội bộ |
| `Transactions` | Mã giao dịch, ngày, cửa hàng, sản phẩm, số tiền | Dữ liệu giao dịch nội bộ |
| `Targets` | Kế hoạch theo cửa hàng và kỳ | Dữ liệu quản trị |
| `ProductMap` | Mã sản phẩm và nhóm sản phẩm | Danh mục dùng chung |
| `StaffCost` | Chi phí nhân sự chi tiết theo cá nhân | Dữ liệu nhạy cảm, giới hạn người xem |

### 5.1. Ma trận vai trò đề xuất

| Nhóm vai trò | Quyền trên workbook báo cáo | Quyền sửa range | Ghi chú |
|---|---|---|---|
| Ban điều hành | Viewer | Không cần | Xem KPI và trang tổng hợp |
| Quản lý vùng | Viewer | Không cần | Xem workbook theo phạm vi đã được phép |
| Nhóm BI | Editor | Sửa công thức, mô hình và nội dung được giao | Chủ trì kiểm soát chất lượng |
| Nhóm nhập liệu | Editor nếu cần nhập trực tiếp | Chỉ sửa vùng đầu vào được bảo vệ ngoại lệ | Không sửa công thức |
| Người rà soát nghiệp vụ | Commenter | Không cần | Gửi nhận xét, yêu cầu làm rõ |
| Đối tác ngoài tổ chức | Không cấp mặc định | Không có | Chỉ chia sẻ nếu có phê duyệt và phạm vi dữ liệu phù hợp |

**Quan trọng về phạm vi theo vùng:** Google Sheets chia sẻ tệp theo quyền ở cấp tệp; filter view hoặc ẩn tab không phải row-level security. Nếu quản lý vùng Bắc chỉ được phép xem dữ liệu Bắc, nhưng workbook chứa cả Bắc và Nam, cấp Viewer trên cùng workbook có thể khiến họ xem được cả hai vùng. Khi cần giới hạn dữ liệu theo người dùng, nên tạo **tệp đầu ra riêng đã lọc và kiểm tra**, hoặc sử dụng nền tảng BI có cơ chế bảo mật cấp dòng phù hợp.

### 5.2. Dữ liệu nhạy cảm nên tách riêng

Tab `StaffCost` chứa chi phí nhân sự theo cá nhân. Nếu ban điều hành hoặc quản lý vùng không được phép xem chi tiết này:

1. Không đưa tab đó vào workbook `BI_Sales_Monthly` được chia sẻ rộng.
2. Lưu dữ liệu trong một tệp riêng, phạm vi **Restricted** và chỉ cấp quyền cho nhóm có thẩm quyền.
3. Nếu dashboard cần một chỉ số tổng hợp chi phí, chỉ xuất **số tổng đã được phê duyệt**, không mang theo các trường cá nhân không cần thiết.
4. Kiểm tra công thức, liên kết và các vùng xuất dữ liệu để chắc chắn tệp báo cáo không vô tình sao chép dữ liệu nhạy cảm.

Ẩn `StaffCost` hoặc bảo vệ tab không phải phương án thay thế cho bốn bước trên.

## 6. Cộng tác an toàn khi dùng IMPORTRANGE

### 6.1. IMPORTRANGE kết nối hai spreadsheet

Google Sheets có thể lấy dữ liệu từ một spreadsheet khác bằng `IMPORTRANGE`:

~~~gs
=IMPORTRANGE("spreadsheet_url_or_id","Transactions!A1:G1000")
~~~

Khi kết nối lần đầu, người dùng có quyền phù hợp thường cần **Allow access** để cho spreadsheet đích truy cập spreadsheet nguồn. Sau khi kết nối được cấp, các Editor của spreadsheet đích có thể dùng kết nối đó để nhập những vùng khác của spreadsheet nguồn theo cơ chế được Google Sheets hỗ trợ.

Điều này tạo ra một rủi ro cộng tác quan trọng:

- Spreadsheet nguồn có thể chỉ được chia sẻ với nhóm BI.
- Một Editor được cấp quyền trên spreadsheet đích có thể khai thác kết nối đã được cho phép để tạo truy vấn `IMPORTRANGE` khác.
- Người có quyền xem spreadsheet đích có thể xem **kết quả đã được đưa vào tệp đích**, dù họ không được cấp quyền trực tiếp trên tệp nguồn.

Do đó, **cấp quyền kết nối nguồn–đích là một quyết định chia sẻ dữ liệu**, không chỉ là thao tác để công thức hết lỗi `#REF!`.

### 6.2. Thiết kế luồng kết nối có kiểm soát

Ví dụ:

~~~mermaid
flowchart TD
    A["Nguồn giao dịch chi tiết — Restricted"] --> B["Tệp trung gian BI — chỉ nhóm BI/ETL"]
    B --> C["Bảng tổng hợp đã phê duyệt"]
    C --> D["Workbook Dashboard — chia sẻ Viewer cho quản lý"]
    A -.->|"Không kết nối trực tiếp vào tệp chia sẻ rộng"| D
~~~

Quy trình đề xuất:

1. Tệp nguồn chứa dữ liệu chi tiết chỉ chia sẻ cho người hoặc dịch vụ có nhiệm vụ xử lý.
2. Tệp trung gian chỉ lấy những cột và phạm vi cần thiết; loại bỏ trường không được phép công bố.
3. Chủ sở hữu dữ liệu kiểm tra và phê duyệt bảng tổng hợp.
4. Workbook dashboard nhận **đầu ra đã được phép chia sẻ**, không tự kéo mọi cột từ nguồn nhạy cảm.
5. Rà soát Editor của tệp đích vì họ có thể tạo công thức mới dựa trên kết nối đã được cấp.

Không dùng `IMPORTRANGE` như cơ chế phân quyền từng dòng. Nó nhập dữ liệu vào tệp đích; **quyền trên tệp đích quyết định ai nhìn thấy dữ liệu đã nhập**.

### 6.3. Những lỗi kết nối thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `#REF!` và yêu cầu kết nối | Chưa cấp quyền truy cập nguồn cho đích | Xác nhận đúng nguồn, đúng chủ sở hữu và chỉ nhấn Allow access khi được phép |
| Không tìm thấy range | Sai tên tab hoặc địa chỉ vùng | Kiểm tra chuỗi range, tên sheet và dấu nháy khi tên có khoảng trắng |
| Người xem thấy dữ liệu không mong muốn | Tệp đích đã nhập trường quá rộng hoặc quá nhạy cảm | Gỡ dữ liệu khỏi tệp đích, thu hẹp nguồn và rà soát quyền |
| Editor tệp đích tạo được công thức nhập thêm vùng nguồn | Kết nối nguồn–đích đã được cho phép | Chỉ cấp Editor cho nhóm tin cậy; dùng tệp trung gian chỉ chứa dữ liệu được phép |
| Dữ liệu không cập nhật như mong đợi | Nguồn chưa thay đổi, công thức/chính sách làm mới hoặc giới hạn kết nối | Kiểm tra thời điểm nguồn, công thức và trạng thái cập nhật |

## 7. Quy trình chia sẻ và bảo vệ workbook theo vai trò

### Bước 1 — Phân loại nội dung

Liệt kê từng tab, cột và trường nhạy cảm:

- Dữ liệu có thể chia sẻ rộng trong nội bộ.
- Dữ liệu chỉ nhóm nghiệp vụ được phép xem.
- Dữ liệu cá nhân, tài chính hoặc hợp đồng cần giới hạn chặt.
- Vùng công thức và mục tiêu cần kiểm soát sửa.

Không chỉ phân loại theo tên tab. Một tab Dashboard có thể vô tình hiển thị mã khách hàng hoặc thông tin nhạy cảm qua chú giải, biểu đồ, ghi chú hoặc công thức.

### Bước 2 — Xác định ai cần xem và ai cần sửa

Với mỗi nhóm, hỏi:

1. Họ có cần mở workbook không?
2. Họ chỉ đọc, nhận xét hay phải nhập/sửa dữ liệu?
3. Họ có được phép xem **toàn bộ dữ liệu trong file** không?
4. Họ có cần chia sẻ lại cho người khác không?
5. Quyền có thời hạn hoặc cần rà soát theo kỳ không?

Chọn Viewer/Commenter/Editor và phạm vi Restricted hoặc liên kết chung sau khi trả lời các câu hỏi này.

### Bước 3 — Tách dữ liệu trước khi chia sẻ

Nếu hai nhóm không được phép xem cùng một tập dữ liệu, hãy tạo **hai đầu ra khác nhau** với quyền riêng. Không dựa vào:

- Filter view chỉ hiển thị một khu vực.
- Bộ lọc đang chọn một cửa hàng.
- Tab khác đã bị ẩn.
- Range có khóa chỉnh sửa.

Các thao tác này không làm cho dữ liệu ngoài phạm vi biến mất khỏi tệp.

### Bước 4 — Bảo vệ vùng cần giữ nguyên

Thiết lập range/sheet protection cho công thức, tiêu đề, mục tiêu đã duyệt hoặc vùng dữ liệu đã chốt. Dùng **Restrict who can edit** nếu cần chặn chỉnh sửa; dùng cảnh báo nếu chỉ muốn nhắc người dùng.

### Bước 5 — Kiểm tra kết nối và công thức

Rà soát `IMPORTRANGE`, công thức mảng, QUERY, các vùng tổng hợp và tệp trung gian. Đảm bảo tệp chia sẻ chỉ chứa dữ liệu người nhận được phép xem, kể cả dữ liệu nhập từ spreadsheet nguồn.

### Bước 6 — Kiểm thử bằng vai trò thực

Dùng tài khoản thử hoặc nhờ người đại diện vai trò kiểm tra:

- Viewer có mở được đúng tệp và nhìn thấy đúng nội dung không?
- Commenter có thể nhận xét nhưng không sửa ô không?
- Editor nhập được vùng được phép và bị chặn ở vùng công thức không?
- Editor có thể chia sẻ lại tệp không; thiết lập có đúng chính sách không?
- Người xem vùng Bắc có nhìn thấy dữ liệu Nam trong workbook không?
- Tab ẩn có bị hiểu nhầm là dữ liệu bí mật không?
- Tệp đích có lộ dữ liệu ngoài phạm vi qua `IMPORTRANGE` không?

### Bước 7 — Rà soát và thu hồi quyền

Sau mỗi kỳ báo cáo hoặc thay đổi nhân sự:

- Kiểm tra người và nhóm đang có quyền.
- Xóa người không còn nhiệm vụ; cập nhật thành viên nhóm.
- Xem lại quyền Editor, quyền chia sẻ lại và General access.
- Kiểm tra liên kết nguồn–đích và các tệp trung gian.
- Ghi lại người phê duyệt, ngày rà soát và thay đổi đã thực hiện.

## 8. Tình huống: workbook doanh thu có nhiều nhóm cộng tác

Doanh nghiệp giả định có một workbook `BI_Sales_Monthly` với bốn nhóm:

- **Ban điều hành:** cần xem tổng doanh thu, mức đạt kế hoạch và xu hướng.
- **Quản lý vùng:** cần xem báo cáo cho phạm vi vùng được phép.
- **Nhóm nhập liệu:** cần thêm giao dịch và cập nhật mục tiêu theo quy trình.
- **Nhóm BI:** duy trì công thức, kết nối nguồn, bảng tổng hợp và dashboard.

### 8.1. Thiết kế đề xuất

| Thành phần | Cách thiết kế |
|---|---|
| Tệp tổng hợp toàn công ty | Restricted, chia sẻ Viewer cho ban điều hành và nhóm được phê duyệt |
| Báo cáo vùng Bắc | Tệp riêng chỉ chứa dữ liệu Bắc đã lọc và kiểm tra; chia sẻ cho nhóm Bắc |
| Báo cáo vùng Nam | Tệp riêng chỉ chứa dữ liệu Nam đã lọc và kiểm tra; chia sẻ cho nhóm Nam |
| Tệp staging giao dịch | Chỉ nhóm BI và người xử lý dữ liệu được quyền |
| Công thức KPI | Bảo vệ vùng, chỉ nhóm BI được chỉnh |
| Vùng nhập liệu | Chỉ nhóm nhập liệu được chỉnh; kiểm tra dữ liệu trước khi đưa vào KPI |
| Tab hướng dẫn | Có thể để hiện để người dùng biết cách đọc báo cáo |
| Tab mapping kỹ thuật | Có thể ẩn để giao diện gọn; vẫn không coi là bí mật |

### 8.2. Kiểm thử cụ thể

1. Ban điều hành mở tệp tổng hợp và chỉ thấy các trường đã được phê duyệt.
2. Quản lý Bắc mở tệp Bắc; thử thay filter, hiện tab ẩn và tạo bản sao nếu được phép. Tệp không được chứa dữ liệu Nam ngay từ đầu.
3. Nhóm nhập liệu thử nhập vào vùng được giao; không thể sửa cột công thức bị bảo vệ.
4. Nhóm BI có thể cập nhật công thức và bảng tổng hợp theo quyền quản trị.
5. Nếu tệp báo cáo vùng dùng `IMPORTRANGE`, kiểm tra người Editor ở tệp đích không thể lấy thêm dữ liệu ngoài phạm vi đã được phép; giải pháp an toàn là chỉ kết nối tới **nguồn trung gian đã thu hẹp dữ liệu**.

### 8.3. Vì sao không dùng một workbook duy nhất với filter view?

Filter view hữu ích để mỗi người xem một cách sắp xếp/lọc mà không làm thay đổi chế độ xem của người khác. Tuy nhiên, nó **không giới hạn quyền xem theo dòng**. Nếu workbook chứa cả Bắc và Nam, một Viewer được chia sẻ workbook vẫn có thể xem dữ liệu mà tệp cung cấp; filter view chỉ thay đổi góc nhìn hiển thị.

## 9. Những hiểu nhầm và rủi ro thường gặp

| Hiểu nhầm | Thực tế | Cách làm đúng |
|---|---|---|
| Ẩn tab nghĩa là người khác không xem được dữ liệu | Ẩn chỉ thay đổi thanh tab; nội dung vẫn nằm trong tệp | Loại dữ liệu nhạy cảm khỏi file hoặc tách file |
| Protect range khiến dữ liệu bí mật | Nó giới hạn chỉnh sửa, không giấu giá trị khỏi người xem | Chọn quyền tệp và thiết kế phạm vi dữ liệu đúng |
| Cho mọi quản lý Editor để họ lọc báo cáo | Editor có thể sửa nội dung và cấu trúc trong phạm vi quyền | Cấp Viewer nếu chỉ cần xem |
| Warning on edit là khóa cứng | Người dùng vẫn có thể tiếp tục sửa sau cảnh báo | Dùng Restrict who can edit khi cần giới hạn |
| Filter view là row-level security | Người xem vẫn có thể truy cập dữ liệu khác trong cùng file | Tách báo cáo theo phạm vi hoặc dùng BI có RLS |
| IMPORTRANGE chỉ cho phép lấy đúng range đã nhập lần đầu | Kết nối đã được cấp có thể được Editor tệp đích dùng để nhập vùng khác từ nguồn | Chỉ kết nối tới nguồn trung gian đã được thu hẹp |
| Tắt download/print/copy bảo đảm không ai trích xuất | Không ngăn được mọi cách ghi nhận thông tin | Giảm dữ liệu được chia sẻ; kiểm soát quyền và chính sách |
| Bảo vệ tab thay thế phân quyền người dùng | Người được xem tệp vẫn có thể đọc dữ liệu; người có quyền phù hợp có thể thay đổi cấu hình | Quản lý quyền ở cấp tệp và tổ chức |
| Chỉ cần kiểm tra quyền khi tạo file | Thành viên nhóm, nhân sự và phạm vi dữ liệu thay đổi | Rà soát định kỳ và thu hồi quyền |

## 10. Bảng kiểm trước khi chia sẻ báo cáo BI

### Kiểm soát quyền truy cập

- [ ] Đã xác định người nhận và mục đích truy cập.
- [ ] General access đặt Restricted hoặc phạm vi được phê duyệt.
- [ ] Vai trò Viewer/Commenter/Editor phù hợp nhiệm vụ.
- [ ] Quyền Editor chia sẻ lại được bật/tắt theo chính sách.
- [ ] Chia sẻ ngoài tổ chức đã được phê duyệt nếu có.
- [ ] Đã rà soát nhóm, người cũ và quyền không còn cần thiết.

### Kiểm soát chỉnh sửa

- [ ] Các công thức và vùng KPI cần bảo vệ đã được xác định.
- [ ] Đã chọn đúng Warning hoặc Restrict who can edit.
- [ ] Đã xác định vùng nhập liệu được phép.
- [ ] Đã thử bằng một tài khoản Editor khác người tạo.
- [ ] Đã ghi nhận ngoại lệ chỉnh sửa có chủ đích.

### Kiểm soát nội dung và dữ liệu

- [ ] Tab ẩn không chứa dữ liệu được coi là bí mật với người nhận.
- [ ] Filter view không bị dùng nhầm làm kiểm soát quyền theo dòng.
- [ ] Dữ liệu nhạy cảm đã được tách khỏi tệp chia sẻ rộng.
- [ ] `IMPORTRANGE` và nguồn kết nối đã được rà soát.
- [ ] Tệp đích chỉ chứa trường và phạm vi đã được phê duyệt.
- [ ] Dashboard không hiển thị dữ liệu cá nhân qua biểu đồ, chú giải hoặc ghi chú.

### Kiểm tra vận hành

- [ ] Viewer/Commenter/Editor được thử với vai trò thực tế.
- [ ] Quy trình nhập, cập nhật và refresh vẫn hoạt động.
- [ ] Có người sở hữu tệp và người phụ trách rà soát quyền.
- [ ] Có ngày rà soát tiếp theo và cách thu hồi quyền.

## 11. Bài thực hành: thiết kế quyền cho báo cáo vùng

Một công ty giả định có workbook Google Sheets tên `Sales_Company_2026` gồm các tab:

| Tab | Nội dung |
|---|---|
| `Dashboard` | Doanh thu, lợi nhuận gộp và mức đạt kế hoạch toàn công ty |
| `Transactions` | Giao dịch chi tiết của cả Bắc và Nam |
| `Targets` | Kế hoạch doanh thu theo vùng |
| `Mapping` | Mã sản phẩm và nhóm hàng |
| `Payroll` | Chi phí nhân sự theo từng cá nhân |

Những nhóm sử dụng:

1. **Ban điều hành:** xem dashboard toàn công ty.
2. **Quản lý Bắc:** chỉ được phép xem dữ liệu vùng Bắc.
3. **Quản lý Nam:** chỉ được phép xem dữ liệu vùng Nam.
4. **Nhóm nhập liệu:** thêm giao dịch và cập nhật dữ liệu theo hướng dẫn.
5. **Nhóm BI:** quản lý công thức, kết nối và cấu trúc báo cáo.
6. **Nhóm nhân sự:** xem và cập nhật dữ liệu Payroll theo phân quyền riêng.

**Yêu cầu:**

1. Chọn vai trò Share phù hợp cho từng nhóm trên từng tệp; nêu nhóm nào cần Viewer, Commenter hoặc Editor.
2. Đề xuất cách bảo vệ cột công thức trên Transactions và vùng mục tiêu đã duyệt; phân biệt khi nào dùng Warning và khi nào dùng Restrict who can edit.
3. Có nên ẩn tab Payroll để quản lý vùng không thấy lương nhân viên? Giải thích.
4. Quản lý Bắc và Nam có thể cùng dùng một workbook toàn công ty nếu tạo hai filter view khác nhau không? Đề xuất thiết kế bảo đảm phạm vi dữ liệu.
5. Một workbook vùng dùng `IMPORTRANGE` từ workbook công ty. Nêu rủi ro khi Editor của workbook vùng có thể tạo thêm công thức nhập dữ liệu từ nguồn.
6. Viết ít nhất năm phép thử bằng vai trò thực tế trước khi phát hành.
7. Đề xuất một lịch rà soát quyền và các sự kiện cần thu hồi quyền.

### Gợi ý tự đối chiếu

- **Ban điều hành:** Viewer trên dashboard toàn công ty đã phê duyệt. Nếu cần góp ý, có thể dùng Commenter ở tệp phản hồi riêng hoặc cấp Commenter khi thật sự cần.
- **Quản lý Bắc/Nam:** Viewer trên **tệp riêng đã chỉ chứa dữ liệu vùng tương ứng**. Không chia sẻ workbook có cả hai vùng rồi trông chờ filter view giới hạn dữ liệu.
- **Nhóm nhập liệu:** Editor chỉ khi phải nhập trực tiếp; bảo vệ cột công thức và chỉ mở vùng đầu vào được giao. Dùng Restrict who can edit nếu phải chặn sửa công thức; Warning chỉ nhắc nhở.
- **Nhóm BI:** Editor trên workbook quản trị/staging; quyền chia sẻ lại và truy cập nguồn được kiểm soát theo chính sách.
- **Nhóm nhân sự:** quyền riêng trên tệp Payroll Restricted; không đưa tab Payroll vào workbook chia sẻ cho quản lý vùng. Hide tab không giữ bí mật dữ liệu.
- Khi dùng IMPORTRANGE, chỉ kết nối tới một **nguồn trung gian đã loại Payroll và dữ liệu vùng ngoài phạm vi**. Kiểm tra Editor ở đích có thể dùng kết nối để nhập thêm range; không đưa nguồn toàn công ty vào đích chia sẻ rộng.
- Phép thử: Viewer không sửa được ô; Commenter nhận xét được nhưng không sửa giá trị; Editor nhập được vùng cho phép nhưng không sửa công thức; quản lý Bắc không truy cập được dữ liệu Nam; tab ẩn không bị coi là bảo mật; công thức IMPORTRANGE không đưa trường Payroll sang tệp vùng; quyền General access đúng chính sách.
- Rà soát tối thiểu theo mỗi kỳ báo cáo và khi nhân sự chuyển vai trò, kết thúc hợp đồng, đổi chủ sở hữu, thay đổi nhóm hoặc thay đổi phạm vi dữ liệu. Thu hồi cả quyền trực tiếp, quyền qua nhóm và các liên kết chung.

## Ghi nhớ

**Chia sẻ tệp quyết định ai được truy cập; bảo vệ sheet/range quyết định ai được sửa; ẩn tab chỉ làm giao diện gọn hơn.** Bảo vệ vùng và ẩn tab không giữ bí mật dữ liệu khỏi người có quyền xem tệp, cũng không tạo row-level security. Với báo cáo BI, hãy cấp quyền tối thiểu, tách dữ liệu theo phạm vi người dùng, bảo vệ công thức, kiểm tra các kết nối `IMPORTRANGE` và thử bằng vai trò thực tế. Chỉ công bố workbook khi người nhận nhìn thấy đúng dữ liệu được phê duyệt, người nhập liệu sửa đúng vùng và quyền truy cập được rà soát có trách nhiệm.
