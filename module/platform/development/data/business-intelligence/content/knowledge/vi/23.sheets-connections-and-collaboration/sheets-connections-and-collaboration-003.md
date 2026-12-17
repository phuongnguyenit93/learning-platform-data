# Phục hồi phiên bản cũ và bàn giao quyền sở hữu bảng tính

> **Chương:** Kết nối và cộng tác Sheets  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **lịch sử phiên bản của toàn bộ spreadsheet**, **lịch sử chỉnh sửa của một ô** và **thùng rác Google Drive**.
- Tìm phiên bản phù hợp, kiểm tra thay đổi và chọn giữa **khôi phục toàn file**, **sao chép phiên bản cũ** hoặc phục hồi có chọn lọc một vùng.
- Chuẩn bị bản sao an toàn trước khi rollback để không làm mất các cập nhật hợp lệ của cộng tác viên.
- Đặt tên phiên bản theo kỳ, mốc dữ liệu và trạng thái duyệt để dễ truy vết.
- Bàn giao quyền sở hữu spreadsheet đúng chính sách tài khoản cá nhân, Google Workspace và Shared Drives.
- Kiểm tra quyền Editor/Viewer, protected ranges, kết nối dữ liệu, Apps Script, trigger và người chịu trách nhiệm vận hành sau khi bàn giao.
- Lập biên bản bàn giao, kiểm thử quyền và xác nhận báo cáo vẫn hoạt động sau khi người sở hữu thay đổi.

## 2. Ba khái niệm thường bị nhầm

Khi một báo cáo Google Sheets bị sửa nhầm hoặc người phụ trách nghỉ việc, cần xác định **vấn đề nằm ở phiên bản, một ô hay quyền sở hữu**. Ba cơ chế sau giải quyết ba tình huống khác nhau.

| Cơ chế | Dùng để làm gì? | Phạm vi tác động |
|---|---|---|
| **Version history** (lịch sử phiên bản) | Xem các trạng thái trước của spreadsheet và khôi phục một phiên bản | Toàn bộ tệp Sheets |
| **Show edit history** (lịch sử chỉnh sửa ô) | Xem những thay đổi được ghi nhận của một ô cụ thể | Một ô; không phải nhật ký đầy đủ của workbook |
| **Google Drive Trash** (thùng rác) | Khôi phục tệp đã bị xóa khỏi Drive | Tệp bị xóa, không phải một phiên bản cũ bên trong tệp |

### 2.1. Version history

Lịch sử phiên bản cho biết các trạng thái đã lưu của tài liệu theo thời gian, thường kèm người chỉnh sửa và thời điểm. Người dùng có quyền phù hợp có thể:

- Mở phiên bản trước và xem nội dung tại thời điểm đó.
- Đặt tên phiên bản quan trọng để nhận diện mốc phát hành.
- Khôi phục một phiên bản cũ cho toàn bộ spreadsheet.
- Tạo bản sao từ một phiên bản cũ để so sánh hoặc lấy lại dữ liệu.

Google Sheets có thể **gom một số thay đổi gần nhau thành một phiên bản**; lịch sử không nhất thiết tương ứng từng phím bấm. Đây là lịch sử phiên bản tài liệu, không phải nhật ký kiểm toán bất biến cho mọi hành động.

Khả năng xem và thao tác với lịch sử phụ thuộc quyền trên tệp và chính sách tổ chức; **khôi phục phiên bản cần quyền chỉnh sửa phù hợp**. Viewer/Commenter không thể tự Restore spreadsheet.

### 2.2. Lịch sử chỉnh sửa của một ô

Nhấp chuột phải vào ô cần điều tra và chọn **Show edit history** nếu tùy chọn hiện diện. Có thể xem các thay đổi được ghi nhận cho ô, người chỉnh sửa và thời điểm.

Cơ chế này hữu ích khi muốn biết vì sao một giá trị như `Net_kVND` hoặc `Target` bị đổi. Tuy nhiên, nó **không thay thế Version history**: các thao tác như xóa hàng/cột, định dạng, thay đổi do công thức tính lại hoặc một số thay đổi cấu trúc có thể không xuất hiện như lịch sử chỉnh sửa của từng ô.

### 2.3. Thùng rác Google Drive

Nếu spreadsheet bị xóa khỏi Drive, tìm trong **Drive → Trash** và khôi phục tệp nếu còn trong thời hạn lưu giữ và người dùng có quyền. Khôi phục tệp từ Trash khác với chọn một phiên bản cũ trong Version history.

Nếu tệp đã bị xóa vĩnh viễn hoặc chính sách lưu giữ của tổ chức đã hết hiệu lực, khả năng phục hồi phụ thuộc quản trị viên/chính sách Google Workspace; không hứa rằng Version history có thể khôi phục một tệp đã mất khỏi Drive.

## 3. Tình huống BI xuyên suốt

Một nhóm vận hành báo cáo dùng spreadsheet `BI_Sales_2026-11`. Tệp có các tab:

- `01_Transactions`: dữ liệu POS theo đơn hàng.
- `02_Stores`: danh mục cửa hàng.
- `03_Targets`: mục tiêu đã duyệt.
- `04_Calculations`: công thức và cờ kiểm tra.
- `05_Summary`: Actual, Target, Attainment.
- `06_Dashboard`: KPI và biểu đồ.
- `07_Audit`: đối soát và trạng thái phát hành.

Chủ báo cáo đang chuẩn bị bàn giao cho người phụ trách mới. Trong quá trình cộng tác, một Editor vô tình dán dữ liệu mới đè lên công thức tại `04_Calculations`, sau đó một người khác cập nhật mục tiêu tháng và thêm ghi chú kiểm toán.

Nếu lập tức khôi phục toàn bộ phiên bản trước khi dán nhầm, nhóm có thể lấy lại công thức nhưng **cũng làm mất cập nhật mục tiêu và ghi chú hợp lệ** được thêm sau mốc đó. Vì vậy, cần xác định phạm vi lỗi trước khi chọn thao tác.

### 3.1. Dòng thời gian ví dụ

| Mốc | Thay đổi | Ý nghĩa |
|---|---|---|
| `v1 — Imported source` | Nạp giao dịch POS và danh mục | Mốc nguồn ban đầu |
| `v2 — Formula checked` | Thêm công thức Net, Summary và Audit | Công thức đã kiểm tra |
| `v3 — Target approved` | Cập nhật Target tháng và ghi chú phê duyệt | Thay đổi nghiệp vụ hợp lệ |
| `v4 — Formula overwritten` | Dán nhầm dữ liệu vào vùng công thức | Sự cố cần phục hồi |
| `v5 — Current` | Có thể có thêm chỉnh sửa của các cộng tác viên | Trạng thái đang dùng |

Tên phiên bản là ví dụ minh họa; khi vận hành, dùng tên phản ánh **kỳ, nguồn, trạng thái và người duyệt**, không dùng tên chung như `Final2`.

### 3.2. Xác định phạm vi sự cố

Trước khi phục hồi, trả lời:

1. Tệp có bị xóa khỏi Drive hay vẫn tồn tại?
2. Sai ở một ô, một vùng, một tab hay toàn bộ cấu trúc?
3. Thay đổi bắt đầu từ phiên bản/mốc nào?
4. Sau mốc đó có dữ liệu, Target, ghi chú hoặc công thức hợp lệ nào được thêm?
5. Ai đang mở và chỉnh sửa tệp?
6. Tệp có phải bản báo cáo đã phát hành, có người đang dùng để ra quyết định không?

**Không chọn Restore chỉ vì thấy một phiên bản cũ có công thức đúng.** Cần đánh giá các thay đổi phát sinh sau phiên bản đó.

## 4. Mở và đọc Version history

Trong Google Sheets trên trình duyệt:

1. Mở đúng spreadsheet trong Google Sheets.
2. Chọn **File → Version history → See version history**. Một số giao diện có thể hiển thị thời điểm chỉnh sửa gần nhất ở thanh trạng thái; từ đó cũng có thể mở lịch sử.
3. Xem danh sách phiên bản ở bảng bên cạnh; chọn mốc cần kiểm tra.
4. Đọc tên người chỉnh sửa, thời điểm và nội dung hiển thị của phiên bản.
5. Nếu cần, mở rộng các phiên bản đã được nhóm để xem thêm mốc.
6. So sánh tab và vùng có liên quan: công thức, dữ liệu, Target, ghi chú, định dạng và cấu trúc.
7. Chỉ chọn **Restore this version** sau khi đã đánh giá tác động toàn tệp.

### 4.1. Kiểm tra đúng tệp và đúng mốc

Trước khi thao tác, xác nhận:

- Tên spreadsheet và vị trí Drive.
- Kỳ dữ liệu, ví dụ `2026-11`.
- Chủ sở hữu hiện tại và những Editor đang cộng tác.
- Tên phiên bản hoặc thời điểm thay đổi.
- Các tab và số liệu quan trọng tại mốc được chọn.
- Mốc nào chứa dữ liệu đã được duyệt gần nhất.

Không dựa duy nhất vào tên người chỉnh sửa. Một người có thể vừa cập nhật công thức, vừa thay đổi dữ liệu hợp lệ trong cùng khoảng thời gian; phải xem nội dung phiên bản.

### 4.2. So sánh bằng bản sao

Nếu chưa chắc có nên Restore:

1. Tạo một bản sao của spreadsheet hiện tại trong Drive, đặt tên rõ như `BI_Sales_2026-11_PreRecovery`.
2. Trong Version history, chọn phiên bản nghi ngờ đúng.
3. Dùng tùy chọn **Make a copy** cho phiên bản đó nếu giao diện cung cấp.
4. Đặt bản sao phiên bản cũ trong thư mục kiểm tra có quyền phù hợp.
5. So sánh các tab cần phục hồi với bản hiện tại.
6. Lập danh sách thay đổi cần lấy lại, thay đổi hợp lệ phải giữ và người xác nhận.
7. Chỉ phục hồi trên tệp vận hành sau khi chủ báo cáo chấp thuận phương án.

Bản sao tạo ra là **một tệp Drive riêng**. Không giả định quyền chia sẻ, protected ranges, kết nối và người sở hữu của bản gốc tự động giống hệt bản sao; phải kiểm tra lại.

## 5. Chọn đúng cách phục hồi

| Tình huống | Phương án phù hợp | Kiểm soát cần có |
|---|---|---|
| Vừa thao tác sai và chưa có thay đổi khác | Undo nếu còn trong cùng phiên làm việc | Xác nhận thao tác vừa hoàn tác |
| Sai toàn bộ trạng thái workbook từ một mốc | Restore version sau khi tạo bản sao hiện tại | Đối soát tất cả tab và cập nhật sau mốc |
| Sai một vùng nhưng các tab khác đã có thay đổi hợp lệ | Make a copy của phiên bản cũ, chép chọn lọc vùng cần thiết | So công thức, tham chiếu và validation |
| Sai một giá trị trong một ô | Xem Show edit history, lấy giá trị đúng và kiểm tra nguồn | Không thay toàn workbook |
| Tệp bị xóa khỏi Drive | Khôi phục từ Trash nếu còn khả dụng | Xác minh vị trí, quyền và nội dung sau khôi phục |
| Không rõ phiên bản nào đúng | Tạm dừng phát hành, tạo bản sao và đối chiếu với nguồn chuẩn | Chủ dữ liệu/BI xác nhận |
| Dữ liệu bị sửa trái phép hoặc nghi ngờ xâm phạm | Giữ bằng chứng, hạn chế quyền phù hợp và chuyển quản trị viên/đội bảo mật | Theo chính sách ứng phó sự cố |

### 5.1. Undo không phải kế hoạch khôi phục dài hạn

`Ctrl+Z` hoặc Edit → Undo hữu ích cho thao tác vừa xảy ra trong phiên hiện tại. Nó không thay thế quy trình khôi phục khi:

- Người khác đã tiếp tục chỉnh sửa.
- Tệp đã đóng/mở lại.
- Có nhiều thay đổi đan xen cần giữ.
- Sự cố đã xảy ra từ trước và cần so sánh các mốc.

Không dùng Undo hàng loạt mà không kiểm tra vì có thể hoàn tác cả thay đổi hợp lệ của cộng tác viên.

### 5.2. Restore this version tác động toàn bộ spreadsheet

Khôi phục một phiên bản cũ đưa **toàn bộ spreadsheet** về trạng thái ở mốc đã chọn, không chỉ một ô hoặc một tab. Những thay đổi mới hơn có thể không còn trong trạng thái hiện tại sau khi Restore, dù lịch sử phiên bản vẫn là nơi để xem lại và phục hồi trạng thái khác.

Trước khi Restore:

- Tạo bản sao của trạng thái hiện tại.
- Ghi nhận phiên bản sẽ khôi phục.
- Liệt kê các cập nhật hợp lệ sau mốc đó.
- Thông báo cho cộng tác viên đang làm việc.
- Có người chịu trách nhiệm kiểm thử sau phục hồi.

Nếu chỉ một tab hoặc một vùng bị lỗi, hãy cân nhắc **sao chép có chọn lọc từ bản cũ** để giữ các phần khác.

### 5.3. Phục hồi có chọn lọc

Một cách thực hiện có kiểm soát:

1. Mở bản sao của phiên bản cũ và bản hiện tại cạnh nhau.
2. Xác định vùng lỗi và vùng phụ thuộc: công thức, named ranges, dropdown, biểu đồ hoặc PivotTable.
3. Chép dữ liệu/công thức từ bản cũ sang vùng tương ứng trong bản hiện tại.
4. Kiểm tra tham chiếu tương đối/tuyệt đối, tên tab, vùng dữ liệu và công thức mảng.
5. Nếu chỉ cần giá trị lịch sử, cân nhắc Paste special → Values; nếu cần tính lại, giữ công thức đã kiểm tra.
6. Đối soát số dòng, tổng Net, Target và KPI.
7. Ghi người thực hiện, nguồn phiên bản và người duyệt trong Audit.

Không chép một vùng công thức sang file khác mà không kiểm tra tham chiếu; công thức có thể vẫn trỏ đến sheet, named range hoặc workbook không tồn tại.


## 6. Đặt tên phiên bản và tạo mốc phát hành

Tên phiên bản giúp nhóm tìm đúng trạng thái quan trọng mà không phải mở hàng loạt mốc thời gian. Dùng tên ngắn, có quy ước và phản ánh trạng thái nghiệp vụ.

### 6.1. Quy ước đặt tên

Ví dụ:

| Tên phiên bản | Ý nghĩa |
|---|---|
| `2026-11 — Source imported` | Đã nạp nguồn kỳ 11/2026 |
| `2026-11 — Reconciliation passed` | Đã đối soát dữ liệu |
| `2026-11 — Target approved` | Mục tiêu được duyệt |
| `2026-11 — Published v1` | Bản phát hành lần 1 |
| `Before ownership transfer` | Mốc trước khi bàn giao chủ sở hữu |
| `Before recovery` | Mốc ngay trước khi phục hồi |

Không đặt tên `Final`, `Final2`, `LatestFinal` nếu không có kỳ và trạng thái. Tên phiên bản không thay thế metadata chi tiết trong tab Readme/Audit.

### 6.2. Đặt tên phiên bản trong Google Sheets

1. Mở spreadsheet.
2. Chọn **File → Version history → Name current version** (tên mục có thể thay đổi nhẹ theo giao diện).
3. Nhập tên theo quy ước.
4. Xác nhận tên xuất hiện trong lịch sử phiên bản.
5. Đặt tên tại các mốc quan trọng: sau import, sau đối soát, sau phê duyệt, trước phát hành và trước bàn giao.

Không cần đặt tên cho mọi lần sửa nhỏ. Chỉ tạo mốc có giá trị khi cần **khôi phục, đối chiếu hoặc chứng minh trạng thái đã được duyệt**.

### 6.3. Mốc phiên bản và hồ sơ BI

Một phiên bản báo cáo nên đi kèm:

- Kỳ dữ liệu và múi giờ.
- Nguồn dữ liệu và batch/file ID.
- Thời điểm nạp dữ liệu (`as_of`).
- Định nghĩa KPI và phiên bản mục tiêu.
- Người kiểm tra và người duyệt.
- Trạng thái đối soát.
- Thay đổi quan trọng kể từ bản phát hành trước.

Version history lưu trạng thái tài liệu; các thông tin nghiệp vụ này nên được ghi trong Readme/Audit để người khác có thể hiểu **vì sao phiên bản đó được phát hành**.

## 7. Quy trình khôi phục toàn bộ spreadsheet

Chỉ dùng Restore khi xác định cần quay **toàn bộ tệp** về một trạng thái trước đó.

### 7.1. Trước khi Restore

- Tạm dừng hoặc thông báo cho Editor đang sửa.
- Tạo bản sao của trạng thái hiện tại với tên `BeforeRecovery`.
- Ghi nhận tên/thời điểm phiên bản mục tiêu.
- So sánh các thay đổi sau phiên bản đó; xác định thay đổi nào hợp lệ và cần nhập lại.
- Xác định người chịu trách nhiệm kiểm thử và phê duyệt sau phục hồi.

### 7.2. Các bước Restore

1. Mở spreadsheet cần phục hồi.
2. Chọn **File → Version history → See version history**.
3. Chọn phiên bản đã xác nhận đúng.
4. Xem trước nội dung và xác nhận đó là trạng thái cần đưa về.
5. Chọn **Restore this version**.
6. Xác nhận thao tác nếu giao diện yêu cầu.
7. Mở lại các tab trọng yếu và kiểm tra dữ liệu, công thức, định dạng, biểu đồ, PivotTable và quyền.
8. Tạo tên phiên bản mới ghi rõ đây là trạng thái sau phục hồi, ví dụ `2026-11 — Restored and checked`.

Restore là thay đổi trên tệp đang vận hành. Nếu nhóm đang có nhiều Editor, không thực hiện giữa lúc mọi người cùng sửa mà chưa thông báo; người khác có thể tiếp tục nhập dữ liệu vào trạng thái mới được khôi phục.

### 7.3. Sau khi Restore

Không kết luận phục hồi thành công chỉ vì các công thức cũ xuất hiện trở lại. Phải:

- Kiểm số dòng và khóa giao dịch.
- Kiểm tổng Net, số đơn COMPLETED, Target và tỷ lệ đạt mục tiêu.
- Kiểm công thức ở đầu và cuối vùng dữ liệu.
- Kiểm Data validation, protected ranges và named ranges.
- Kiểm PivotTable, chart, filter view, slicer nếu có.
- Kiểm kết nối IMPORTRANGE, nguồn ngoài, Apps Script và trigger.
- Xác nhận những thay đổi hợp lệ sau phiên bản mục tiêu đã được nhập lại.
- Ghi người kiểm tra, thời điểm và kết quả trong Audit.

Nếu các phép kiểm tra chưa đạt, đánh dấu **NEED_REVIEW** hoặc **NOT_APPROVED**, không phát hành như bản đã phục hồi.

## 8. Phục hồi một vùng hoặc một giá trị mà vẫn giữ thay đổi mới

Khi chỉ một phần bị sai, khôi phục toàn file có thể gây thiệt hại lớn hơn lỗi ban đầu.

### 8.1. Quy trình lấy lại một vùng

1. Tạo bản sao trạng thái hiện tại.
2. Tạo bản sao phiên bản cũ có chứa vùng đúng.
3. Xác định chính xác các ô/hàng/cột cần lấy lại.
4. Kiểm tra vùng đó có công thức tham chiếu đến các tab khác hay không.
5. Chép đúng vùng cần thiết sang bản đang vận hành.
6. Kiểm tra công thức, định dạng, validation, tên vùng và dữ liệu phụ thuộc.
7. So sánh tổng và số dòng trước/sau.
8. Ghi nguồn phục hồi và người duyệt.

### 8.2. Khôi phục giá trị một ô bằng edit history

Ví dụ ô `05_Summary!B2` bị sửa từ 724 thành 7.240:

- Nhấp phải ô B2 → **Show edit history**.
- Xem giá trị cũ, người chỉnh sửa và thời điểm được ghi nhận.
- Đối chiếu giá trị với tab nguồn và Audit.
- Nếu xác nhận 724 là đúng, nhập lại giá trị hoặc công thức tương ứng.
- Ghi nguyên nhân và người xác nhận.

Nếu ô B2 là công thức tổng hợp, không chỉ chép lại con số 724. Phải kiểm tra **công thức đã bị ghi đè hay dữ liệu nguồn đã thay đổi**; khôi phục công thức đúng sẽ giúp các kỳ sau tự tính.

### 8.3. Phân biệt dữ liệu và công thức

| Vùng | Phục hồi nên làm |
|---|---|
| Raw transaction | Đối chiếu nguồn POS gốc rồi nạp lại; không đoán giá trị từ dashboard |
| Danh mục | Lấy mã và hiệu lực từ chủ danh mục |
| Target | Lấy bản kế hoạch được phê duyệt đúng phiên bản |
| Công thức | Lấy công thức chuẩn, kiểm tham chiếu và phạm vi |
| KPI tổng hợp | Tính lại từ nguồn sau khi dữ liệu/measure đã đúng |
| Ghi chú kiểm toán | Giữ nội dung hợp lệ mới hơn, bổ sung ghi chú sự cố và phục hồi |

**Không lấy số đang hiển thị trên Dashboard làm nguồn chuẩn để khôi phục raw data.** Dashboard là kết quả của mô hình, có thể đã chịu filter, cache hoặc công thức sai.

## 9. Khôi phục tệp đã xóa khỏi Drive

Nếu spreadsheet không còn trong danh sách tệp:

1. Mở Google Drive.
2. Chọn **Trash**.
3. Tìm đúng tệp theo tên, chủ sở hữu và thời điểm xóa.
4. Chọn **Restore** nếu tùy chọn còn khả dụng.
5. Kiểm tra vị trí thư mục, quyền chia sẻ và nội dung sau khôi phục.
6. Nếu không tìm thấy hoặc tệp đã bị xóa vĩnh viễn, liên hệ quản trị viên Workspace theo chính sách lưu giữ/khôi phục của tổ chức.

Một tệp trong Shared Drive có thể chịu quy tắc quản lý và xóa khác với tệp thuộc My Drive. Không tự giả định người xóa, thành viên hay quản trị viên đều có cùng quyền phục hồi.

## 10. Bàn giao quyền sở hữu khác với chia sẻ Editor

**Editor không đồng nghĩa Owner.** Editor có thể sửa nội dung theo quyền được cấp, nhưng chủ sở hữu kiểm soát quyền sở hữu tệp và có trách nhiệm cao hơn đối với việc quản trị, chia sẻ và vòng đời tài liệu.

| Quyền/vai trò | Có thể làm gì? | Điều không nên giả định |
|---|---|---|
| Viewer | Xem nội dung | Không thể phục hồi hoặc thay đổi tệp |
| Commenter | Xem và bình luận | Không thể sửa công thức/dữ liệu |
| Editor | Sửa nội dung trong phạm vi quyền | Không tự động trở thành chủ sở hữu |
| Owner | Quản lý quyền sở hữu và chia sẻ theo chính sách | Không có nghĩa mọi kết nối/trigger cá nhân đã được bàn giao |
| Thành viên Shared Drive | Quyền theo vai trò trong Shared Drive | Không có Owner cá nhân cho từng tệp như My Drive |

Trong My Drive, tệp thường thuộc sở hữu của một tài khoản. Trong Shared Drive, nội dung thuộc tổ chức/Shared Drive; việc quản lý dựa trên vai trò thành viên và chính sách tổ chức. Vì vậy, **chuyển file vào Shared Drive** và **chuyển ownership sang một tài khoản cá nhân khác** là hai mô hình khác nhau.

### 10.1. Khi nào nên chuyển Owner, khi nào nên dùng Shared Drive?

| Hoàn cảnh | Phương án nên cân nhắc |
|---|---|
| Một cá nhân bàn giao báo cáo cho người thay thế trong cùng tổ chức | Chuyển ownership nếu chính sách cho phép, hoặc quản trị viên thực hiện |
| Báo cáo là tài sản dùng lâu dài của phòng BI | Lưu trong Shared Drive do tổ chức quản lý |
| Nhân viên nghỉ việc/chuyển bộ phận | Bàn giao tệp, quyền, kết nối và trách nhiệm trước khi tài khoản bị thu hồi |
| Nhà cung cấp ngoài tổ chức tạo file | Kiểm tra chính sách chuyển ownership ngoài tổ chức; có thể cần tạo bản sao trong Drive tổ chức |
| Tệp nằm trong Shared Drive | Quản lý thành viên/vai trò của Shared Drive, không tìm Owner cá nhân để chuyển |

### 10.2. Giới hạn cần kiểm tra trước khi chuyển

Khả năng chuyển ownership phụ thuộc loại tài khoản và chính sách quản trị:

- Với tài khoản Google Workspace của tổ chức, việc chuyển ownership thường bị giới hạn trong **cùng tổ chức/miền** theo chính sách quản trị.
- Chuyển ownership cho người ngoài tổ chức có thể bị chặn; quản trị viên có thể phải can thiệp hoặc yêu cầu quy trình khác.
- Với tài khoản Google cá nhân, các lựa chọn có thể khác; người nhận có thể cần chấp nhận lời mời chuyển quyền.
- Tệp trong Shared Drive do Shared Drive/tổ chức sở hữu, nên không có thao tác chuyển Owner cá nhân giống My Drive.
- Chuyển ownership của **một thư mục** không nên được hiểu là tự động chuyển quyền sở hữu của mọi tệp con; kiểm tra từng tệp quan trọng.
- Chính sách DLP, chia sẻ ngoài miền, quyền của quản trị viên và loại tệp có thể hạn chế thao tác.

Trước khi hứa với người nhận rằng có thể chuyển Owner, thử trên đúng loại tài khoản/tệp hoặc xác nhận với quản trị viên Google Workspace.


## 11. Quy trình chuyển quyền sở hữu trong My Drive

Thao tác chuyển Owner cần thực hiện trên đúng tệp và đúng tài khoản. Giao diện có thể khác theo loại tài khoản và chính sách Google Workspace.

### 11.1. Chuẩn bị trước khi chuyển

1. Xác nhận người nhận là người sẽ chịu trách nhiệm lâu dài cho báo cáo.
2. Cấp quyền Editor cho người nhận trước để họ có thể mở, kiểm tra và phối hợp chuẩn bị.
3. Xác nhận họ có thể truy cập nguồn dữ liệu, danh mục, Target, thư mục liên quan và tài liệu hướng dẫn.
4. Kiểm tra các quyền được cấp trực tiếp và quyền kế thừa từ thư mục.
5. Lập danh sách các phụ thuộc cần chuyển: Apps Script, trigger, IMPORTRANGE, kết nối ngoài, biểu mẫu, thông báo và người nhận cảnh báo.
6. Tạo phiên bản được duyệt và bản sao an toàn trước khi chuyển.
7. Thống nhất thời điểm chuyển để tránh hai người cùng thay đổi quyền hoặc cấu hình.

### 11.2. Thao tác chuyển Owner

Trong trường hợp file thuộc My Drive và chính sách cho phép:

1. Mở spreadsheet hoặc tìm tệp trong Google Drive.
2. Chọn **Share**.
3. Thêm người nhận nếu họ chưa có quyền Editor; đợi họ truy cập được tệp.
4. Mở danh sách vai trò cạnh tên người nhận.
5. Chọn **Transfer ownership** nếu tùy chọn có sẵn.
6. Xác nhận yêu cầu chuyển quyền.
7. Theo dõi trạng thái lời mời/chấp nhận nếu loại tài khoản yêu cầu người nhận xác nhận.
8. Sau khi hoàn tất, kiểm tra chủ sở hữu mới hiển thị trong thông tin chia sẻ/tệp.

Nếu không có tùy chọn Transfer ownership, **không cố vòng qua chính sách bằng cách chia sẻ công khai hoặc tạo bản sao chứa dữ liệu nhạy cảm**. Kiểm tra giới hạn tổ chức, loại tài khoản, vị trí tệp hoặc nhờ quản trị viên.

### 11.3. Điều gì xảy ra với người chuyển quyền?

Tùy loại tài khoản và chính sách, người chuyển quyền có thể vẫn còn quyền Editor sau khi người nhận trở thành Owner. Hãy kiểm tra vai trò thực tế sau khi chuyển.

- Nếu người cũ vẫn cần hỗ trợ, giữ quyền Editor theo thời hạn và phạm vi rõ ràng.
- Nếu người cũ không còn nhiệm vụ, gỡ quyền sau khi người mới xác nhận đã tiếp quản.
- Không xóa tài khoản cũ hoặc thu hồi quyền truy cập nguồn trước khi hoàn tất kiểm tra các kết nối và automation phụ thuộc.
- Kiểm tra quyền ở cả file, thư mục và Shared Drive; gỡ quyền tại một nơi không chắc đã loại bỏ quyền kế thừa ở nơi khác.

**Chuyển ownership không đồng nghĩa thu hồi quyền của người cũ**, và cũng không tự động biến mọi Editor thành Viewer. Rà soát danh sách chia sẻ sau khi hoàn tất.

## 12. Đưa báo cáo vào Shared Drive

Với workbook là tài sản dùng chung của phòng BI, Shared Drive thường phù hợp hơn việc để một cá nhân làm Owner dài hạn. Tệp trong Shared Drive thuộc tổ chức/Shared Drive, giúp giảm phụ thuộc vào tài khoản nhân viên.

### 12.1. Quy trình đưa vào Shared Drive

1. Xác nhận Shared Drive đích và chủ sở hữu nghiệp vụ của báo cáo.
2. Kiểm tra thành viên và vai trò của Shared Drive: ai được quản lý nội dung, ai được chỉnh sửa, ai chỉ xem.
3. Xác nhận chính sách cho phép di chuyển tệp vào Shared Drive; có thể cần quyền Manager hoặc quyền tương ứng.
4. Chuyển tệp theo quy trình tổ chức hoặc tạo bản sao được phê duyệt nếu việc di chuyển không được phép.
5. Kiểm tra tệp có xuất hiện trong Shared Drive và người dùng mục tiêu truy cập được.
6. Kiểm tra lại quyền truy cập, protected ranges, Apps Script, kết nối và các liên kết.
7. Cập nhật đường dẫn chuẩn trong Readme, quy trình và danh mục tài sản BI.
8. Chỉ đóng quyền truy cập vị trí cũ sau khi người dùng xác nhận đường dẫn mới hoạt động.

### 12.2. Vai trò Shared Drive

Các vai trò có thể bao gồm Manager, Content manager, Contributor, Commenter và Viewer; tên/chức năng chính xác tùy cấu hình Google Workspace. Chọn quyền tối thiểu để mỗi nhóm hoàn thành công việc.

| Nhu cầu | Quyền phù hợp để xem xét |
|---|---|
| Quản trị thành viên và cấu trúc Shared Drive | Manager |
| Tổ chức, di chuyển và quản lý nội dung | Content manager |
| Thêm/chỉnh sửa nội dung theo nhiệm vụ | Contributor hoặc vai trò phù hợp |
| Xem và góp ý | Commenter |
| Chỉ xem báo cáo | Viewer |

Không cấp Manager cho mọi Editor. Vai trò Shared Drive có thể cho phép hành động trên nhiều tệp trong ổ dùng chung; phạm vi rộng hơn quyền sửa một vùng trong spreadsheet.

### 12.3. Di chuyển hay tạo bản sao?

| Phương án | Ưu điểm | Rủi ro/điểm cần kiểm |
|---|---|---|
| Move tệp gốc vào Shared Drive | Giữ một tệp chuẩn, tránh nhiều bản song song | Có thể thay đổi quyền kế thừa và vị trí; cần kiểm kết nối |
| Tạo bản sao trong Shared Drive | Có thể giữ bản cũ để đối chiếu và thử nghiệm | Bản sao là tệp mới; quyền, owner, trigger, link và kết nối cần cấu hình lại |
| Giữ ở My Drive và chuyển Owner cá nhân | Phù hợp một số bàn giao cá nhân | Vẫn phụ thuộc tài khoản cá nhân; giới hạn chuyển quyền theo tổ chức |

Không di chuyển tệp đang được dùng trong automation mà chưa kiểm thử. Một số script hoặc hệ thống ngoài có thể dựa trên file ID, URL, vị trí hoặc danh tính người chạy.

## 13. Bàn giao các phụ thuộc ngoài quyền sở hữu file

Một spreadsheet có thể mở bình thường nhưng quy trình cập nhật vẫn hỏng sau khi chủ sở hữu cũ rời đi. Ownership của tệp không tự động bàn giao mọi quyền, thông tin xác thực hoặc lịch chạy.

### 13.1. Apps Script và installable triggers

Apps Script gắn với spreadsheet có thể gồm hàm tùy chỉnh, menu, xử lý form, gửi thông báo hoặc cập nhật dữ liệu. Cần phân biệt:

- **Simple triggers** như `onOpen(e)`/`onEdit(e)` có quy tắc và giới hạn riêng.
- **Installable triggers** được tạo bởi một tài khoản; chúng chạy dưới danh tính của **người tạo trigger**.
- Chuyển Owner spreadsheet không tự chuyển danh tính chạy của installable trigger sang chủ sở hữu mới.

Khi bàn giao:

1. Mở **Extensions → Apps Script** và kiểm kê dự án gắn với file.
2. Ghi tên hàm, mục đích, lịch chạy, sự kiện kích hoạt và dịch vụ được sử dụng.
3. Xác định tài khoản đã tạo từng installable trigger.
4. Người vận hành mới kiểm tra mã và quyền cần thiết.
5. Tạo lại trigger dưới tài khoản/nhóm vận hành phù hợp và cấp quyền theo chính sách.
6. Kiểm thử trong môi trường được phép; kiểm log lần chạy, lỗi và kết quả đầu ra.
7. Xóa trigger cũ hoặc thu hồi quyền cũ theo quy trình sau khi trigger mới hoạt động ổn định.

Không sao chép token, mật khẩu hoặc thông tin xác thực của nhân viên cũ cho người mới. Người mới cần **tự xác thực và cấp quyền** bằng tài khoản của mình hoặc cơ chế dịch vụ do tổ chức quản trị.

### 13.2. IMPORTRANGE và kết nối nguồn

Với công thức IMPORTRANGE, kết nối giữa spreadsheet nguồn và đích có thể phụ thuộc vào quyền truy cập đã được cấp. Sau khi đổi Owner hoặc di chuyển file:

- Mở workbook đích bằng tài khoản vận hành mới.
- Xác nhận tài khoản có quyền xem spreadsheet nguồn.
- Kiểm tra công thức và trạng thái tải dữ liệu.
- Nếu cần, thực hiện lại bước **Allow access** theo luồng xác thực của Sheets.
- Đối soát số dòng và tổng tiền sau khi kết nối hoạt động.

Với connector hoặc nguồn ngoài, kiểm tra tài khoản kết nối, quyền OAuth, chủ sở hữu credential, file ID, URL, phạm vi truy cập và chính sách hết hạn token. Không đưa mật khẩu vào tab Readme để bàn giao.

### 13.3. Biểu mẫu, thông báo và tác vụ liên quan

Kiểm tra các thành phần có thể nằm ngoài spreadsheet:

- Google Forms đang ghi câu trả lời vào file.
- Trigger thông báo email/Chat.
- Scheduled scripts hoặc quy trình Apps Script khác.
- Biểu đồ/báo cáo nhúng hoặc tài liệu liên kết.
- Named ranges, protected ranges, data validation và filter views.
- Quy trình tải file CSV, upload dữ liệu và lưu trữ bản phát hành.
- Kết nối Power BI, Tableau hoặc Looker đang đọc file/nguồn trung gian.

Một số quyền hoặc kết nối có thể không hiển thị ngay trong hộp thoại Share của spreadsheet. Hãy dùng danh sách phụ thuộc của quy trình BI để kiểm tra riêng.

## 14. Bảo mật và nguyên tắc quyền tối thiểu

### 14.1. Kiểm tra danh sách chia sẻ

Sau khi bàn giao, rà soát:

- Owner hoặc vai trò Shared Drive hiện tại.
- Editor còn nhiệm vụ.
- Viewer/Commenter đúng nhóm nhận báo cáo.
- Người ngoài tổ chức và quyền chia sẻ bằng liên kết.
- Quyền kế thừa từ thư mục.
- Protected ranges và người được phép chỉnh sửa.
- Quyền truy cập nguồn ngoài và Apps Script.

Không chỉ nhìn vào danh sách Editor; một người có thể có quyền thông qua nhóm hoặc thư mục cha.

### 14.2. Protected ranges không thay thế quyền xem dữ liệu

Bảo vệ tab công thức chỉ hạn chế **ai được sửa**, không ẩn nội dung khỏi người có quyền xem spreadsheet. Ẩn một tab cũng không phải biện pháp bảo mật.

Nếu bộ phận nhận chỉ được xem KPI tổng, hãy cung cấp một file/tập dữ liệu tổng hợp riêng đã được duyệt. Không chia sẻ raw transactions rồi trông chờ vào protected ranges để che dữ liệu chi tiết.

### 14.3. Quy tắc bàn giao an toàn

- Chỉ chia sẻ với danh tính được xác minh.
- Không dùng tài khoản cá nhân của nhân viên làm điểm phụ thuộc duy nhất cho báo cáo tổ chức.
- Không gửi mật khẩu, token, mã xác thực hoặc bí mật qua ô tính/email thông thường.
- Không chuyển Owner cho người chưa được phê duyệt.
- Không xóa quyền của người cũ trước khi xác nhận người mới có thể refresh, khôi phục và phát hành báo cáo.
- Ghi nhận thay đổi quyền và thời điểm bàn giao theo chính sách của tổ chức.
## 15. Quy trình bàn giao báo cáo cho người phụ trách mới

Bàn giao hoàn tất khi người mới **có quyền phù hợp và tự vận hành được báo cáo**, không chỉ khi tên Owner thay đổi.

### 15.1. Trình tự bàn giao đề xuất

| Giai đoạn | Việc cần làm | Bằng chứng hoàn thành |
|---|---|---|
| 1. Kiểm kê | Liệt kê spreadsheet, thư mục, nguồn, script, kết nối, lịch chạy | Danh mục tài sản và phụ thuộc |
| 2. Chốt phiên bản | Đối soát kỳ, KPI, Target, as-of và đặt tên phiên bản | Phiên bản được duyệt |
| 3. Chuẩn bị quyền | Xác nhận người mới truy cập file và nguồn cần thiết | Người mới mở được file/nguồn |
| 4. Chuyển vị trí/quyền | Transfer Owner hoặc chuyển vào Shared Drive theo chính sách | Owner/vai trò Shared Drive đúng |
| 5. Chuyển vận hành | Kiểm tra và tái tạo trigger, xác thực kết nối, lịch refresh | Người mới chạy được quy trình |
| 6. Kiểm thử | Chạy refresh, đối soát KPI, thử khôi phục trên bản sao | Kết quả PASS có bằng chứng |
| 7. Thu hồi quyền cũ | Gỡ quyền không còn cần thiết sau khi người mới xác nhận | Danh sách chia sẻ sau bàn giao |
| 8. Ghi nhận | Cập nhật Readme, chủ sở hữu, hỗ trợ và đường dẫn chuẩn | Biên bản bàn giao |

### 15.2. Các thông tin bắt buộc trong Readme

- Tên báo cáo, mục đích và nhóm sử dụng.
- Đường dẫn spreadsheet chuẩn và Shared Drive/thư mục lưu trữ.
- Chủ nghiệp vụ, chủ dữ liệu, người vận hành và người hỗ trợ.
- Kỳ báo cáo, timezone, đơn vị, grain và định nghĩa KPI.
- Nguồn POS, nguồn Target, phương thức import/refresh.
- Tên phiên bản phát hành gần nhất và thời điểm `as_of`.
- Danh sách Apps Script/trigger và tài khoản chịu trách nhiệm.
- Kết nối ngoài, quyền nguồn, lịch chạy và cách xử lý lỗi.
- Quy trình rollback và người được phép thực hiện.
- Kết quả kiểm thử sau bàn giao.

Không ghi mật khẩu, token, mã xác thực hoặc bí mật vào Readme. Chỉ ghi **nơi quản lý credential và người chịu trách nhiệm** theo chính sách tổ chức.

### 15.3. Tiêu chí người mới đã tiếp quản

Người nhận cần tự thực hiện được các thao tác được giao:

- Mở spreadsheet và xác định phiên bản phát hành đúng.
- Xem lịch sử, tạo bản sao và giải thích khi nào nên Restore.
- Refresh hoặc nạp dữ liệu mới theo quy trình.
- Kiểm tra các chỉ số và xử lý lỗi dữ liệu thông thường.
- Xác nhận Apps Script/trigger hoặc tác vụ thay thế chạy bằng danh tính phù hợp.
- Quản lý Editor/Viewer và yêu cầu quyền theo quy định.
- Biết nơi báo sự cố và ai có quyền phê duyệt rollback.

Nếu người mới chỉ mở được file nhưng không thể refresh vì thiếu quyền nguồn, bàn giao **chưa hoàn tất**.

## 16. Ví dụ xử lý sự cố và bàn giao

Dùng lại spreadsheet `BI_Sales_2026-11` ở mục 3. Nhóm phát hiện công thức Net bị ghi đè sau phiên bản `v3 — Target approved`. Sau đó có thêm ghi chú đối soát được duyệt.

### 16.1. Chọn phương án phục hồi

**Tình huống A — chỉ công thức trong một vùng bị ghi đè:**

- Tạo bản sao hiện tại.
- Tạo bản sao phiên bản `v3 — Target approved`.
- Lấy lại công thức ở vùng bị ghi đè.
- Giữ Target và ghi chú kiểm toán mới hơn.
- Kiểm tra tham chiếu, vùng công thức, số dòng và tổng KPI.
- Ghi nguồn phục hồi và người duyệt.

**Tình huống B — toàn bộ workbook bị hỏng cấu trúc:**

- Tạo bản sao hiện tại để lưu trạng thái trước phục hồi.
- Chọn mốc cuối cùng đã được xác nhận toàn bộ tab hoạt động đúng.
- Restore toàn bộ spreadsheet chỉ sau khi liệt kê các thay đổi hợp lệ sau mốc đó.
- Nhập lại các thay đổi được duyệt.
- Kiểm thử toàn bộ công thức, PivotTable, biểu đồ, quyền và kết nối trước khi phát hành.

### 16.2. Đối soát sau phục hồi

Với dữ liệu mẫu, các giá trị phải giữ đúng:

| Chỉ tiêu | Kết quả |
|---|---:|
| Số đơn mọi trạng thái | 8 |
| Tổng Net mọi trạng thái | 1.668 nghìn VND |
| Số đơn COMPLETED | 6 |
| Tổng Net COMPLETED | 1.344 nghìn VND |
| HCM01 COMPLETED | 724 nghìn VND |
| HN01 COMPLETED | 470 nghìn VND |
| DN01 COMPLETED | 150 nghìn VND |
| Tổng Target | 1.400 nghìn VND |
| Attainment tổng | 96,00% |

Nếu số tiền khác, không điều chỉnh số hiển thị cho khớp bảng mẫu. Kiểm tra nguồn, Status, Target, công thức và mốc dữ liệu trước.

### 16.3. Bàn giao người vận hành

Sau khi báo cáo đạt kiểm tra:

1. Đưa tệp vào Shared Drive của bộ phận nếu đó là tài sản tổ chức và chính sách cho phép.
2. Cấp vai trò đúng cho người vận hành mới.
3. Tái tạo installable trigger dưới tài khoản vận hành mới nếu cần.
4. Xác nhận IMPORTRANGE/nguồn ngoài có quyền hoạt động.
5. Chạy thử một lần refresh và lưu log/kết quả.
6. Đặt tên phiên bản `2026-11 — Recovery verified and handed over`.
7. Người mới xác nhận đã tiếp quản; sau đó mới thu hồi quyền không còn cần thiết của người cũ.

## 17. Checklist kiểm soát trước và sau khi khôi phục

### 17.1. Trước khôi phục

| Câu hỏi | Điều kiện đạt |
|---|---|
| Đúng tệp? | Tên, URL và thư mục đã xác minh |
| Đúng mốc? | Kỳ, người sửa, thời điểm và nội dung phù hợp |
| Đúng phạm vi? | Biết lỗi ở ô, vùng, tab hay toàn workbook |
| Có bản sao hiện tại? | Có thể quay lại trạng thái trước khi Restore |
| Có thay đổi mới cần giữ? | Đã liệt kê dữ liệu/Target/ghi chú hợp lệ |
| Có người đang sửa? | Đã thông báo và thống nhất thời điểm |
| Có người duyệt? | Chủ nghiệp vụ/BI xác nhận phương án |

### 17.2. Sau khôi phục

| Câu hỏi | Điều kiện đạt |
|---|---|
| Dữ liệu nguồn | Số dòng và khóa khớp nguồn chuẩn |
| Công thức | Vùng đầu/cuối và công thức mảng hoạt động |
| KPI | Actual, Target, Net, Attainment đúng |
| Báo cáo | Pivot, biểu đồ, filter và dashboard hiển thị đúng |
| Kết nối | IMPORTRANGE/nguồn ngoài hoạt động và cập nhật |
| Tự động hóa | Script/trigger chạy dưới tài khoản vận hành phù hợp |
| Quyền | Editor/Viewer/Shared Drive đúng nhóm |
| Phiên bản | Có mốc sau phục hồi và tên rõ ràng |
| Phê duyệt | Audit PASS, người có thẩm quyền xác nhận |

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Mở Version history | Thấy các mốc và thông tin phiên bản phù hợp quyền |
| **AC-02** | Đặt tên phiên bản hiện tại | Tên mốc xuất hiện trong lịch sử |
| **AC-03** | Chọn một phiên bản cũ để xem | Có thể xác định nội dung tại mốc đã chọn |
| **AC-04** | Tạo bản sao phiên bản cũ | Có tệp riêng, quyền và vị trí được kiểm tra lại |
| **AC-05** | Restore trên bản thử nghiệm | Toàn spreadsheet trở về trạng thái đã chọn |
| **AC-06** | Kiểm lịch sử sau Restore | Có thể xem lại trạng thái trước/sau theo lịch sử hiện có |
| **AC-07** | Sửa một ô rồi Show edit history | Xem được thay đổi ô nếu loại thay đổi được ghi nhận |
| **AC-08** | Xóa tệp thử nghiệm vào Trash | Khôi phục được nếu còn trong Trash và có quyền |
| **AC-09** | Phục hồi một vùng chọn lọc | Các tab khác và cập nhật mới được giữ |
| **AC-10** | Đối soát số dòng sau phục hồi | 8 đơn trong dữ liệu mẫu |
| **AC-11** | Đối soát Net mọi trạng thái | 1.668 nghìn VND |
| **AC-12** | Đối soát Net COMPLETED | 1.344 nghìn VND |
| **AC-13** | Đối soát Attainment | 96,00% trên Target 1.400 |
| **AC-14** | Kiểm công thức sau khi lấy lại vùng | Tham chiếu và kết quả đúng |
| **AC-15** | Chuyển Owner trong cùng môi trường được phép | Owner mới hiển thị sau khi hoàn tất |
| **AC-16** | Thử chuyển Owner khác tổ chức | Tuân thủ giới hạn; không vòng qua chính sách |
| **AC-17** | Tệp ở Shared Drive | Quản lý qua vai trò Shared Drive, không giả định Owner cá nhân |
| **AC-18** | Kiểm quyền của Owner cũ | Quyền còn lại đúng chính sách và nhiệm vụ |
| **AC-19** | Kiểm quyền Viewer/Editor | Viewer không sửa; Editor đúng phạm vi |
| **AC-20** | Kiểm protected ranges | Chỉ người được phép chỉnh vùng bảo vệ |
| **AC-21** | Kiểm installable trigger | Xác định tài khoản tạo và người chạy thực tế |
| **AC-22** | Tạo trigger mới dưới tài khoản vận hành | Trigger chạy và ghi log đúng |
| **AC-23** | Kiểm IMPORTRANGE/nguồn ngoài | Người vận hành mới có quyền và dữ liệu được nạp |
| **AC-24** | Kiểm Forms/notification/connector | Luồng liên quan tiếp tục hoạt động |
| **AC-25** | Thu hồi quyền người cũ | Người mới vẫn refresh, kiểm tra và phát hành được |
| **AC-26** | Đóng/mở lại file sau bàn giao | Người mới truy cập đúng file chuẩn và phiên bản đã duyệt |

Với mỗi ca, lưu kết quả **PASS/FAIL**, người thử, thời điểm, tệp/mốc phiên bản và bằng chứng cần thiết. Các kiểm thử chuyển Owner hoặc quyền tổ chức phải được thực hiện trên đúng loại tài khoản/tổ chức; không suy ra kết quả chỉ từ bản sao cá nhân.

## 19. Bài tập thực hành độc lập

Một nhóm BI sử dụng spreadsheet `Retail_KPI_2026-12` để báo cáo doanh thu theo cửa hàng. File đang nằm trong My Drive của người phụ trách cũ, có ba Editor, hai Viewer và một Apps Script gửi thông báo khi báo cáo được duyệt.

Lịch sử phiên bản có các mốc:

| Phiên bản | Nội dung |
|---|---|
| `v1 — Source loaded` | Nạp dữ liệu POS tháng 12 |
| `v2 — KPI formulas checked` | Công thức và Audit đã kiểm tra |
| `v3 — Target approved` | Chủ nghiệp vụ duyệt Target |
| `v4 — Data pasted over formulas` | Dữ liệu mới dán nhầm vào vùng công thức |
| `v5 — Audit note added` | Thêm ghi chú giải thích ngoại lệ sau sự cố |

Người vận hành mới sẽ tiếp nhận báo cáo vào tuần sau. Tổ chức có Shared Drive của phòng BI và chính sách hạn chế chuyển Owner ra ngoài miền.

### Yêu cầu

1. Phân biệt khi nào dùng Version history, Show edit history và Trash.
2. Chọn cách phục hồi nếu chỉ vùng công thức bị ghi đè nhưng Target và Audit note ở `v5` là hợp lệ.
3. Nêu quy trình nếu toàn bộ workbook bị hỏng và phải quay về trạng thái trước `v4`.
4. Đề xuất tên phiên bản trước phục hồi, sau phục hồi và sau bàn giao.
5. Nêu các bước bàn giao Owner hoặc chuyển vào Shared Drive; giải thích vì sao Editor không đồng nghĩa Owner.
6. Xác định ai cần tạo lại installable trigger và cấp quyền cho Apps Script.
7. Liệt kê những quyền/kết nối cần kiểm tra ngoài hộp thoại Share.
8. Đề xuất ít nhất tám ca nghiệm thu trước khi thu hồi quyền người phụ trách cũ.

### Gợi ý tự đối chiếu

- Lỗi một vùng, còn cập nhật hợp lệ ở `v5`: tạo bản sao hiện tại, tạo bản sao `v3`, lấy lại đúng vùng công thức, giữ Target và Audit note từ `v5`, kiểm tham chiếu và KPI.
- Hỏng toàn workbook: sao lưu trạng thái hiện tại, chọn mốc cuối cùng có toàn bộ workbook đúng, Restore toàn file, nhập lại thay đổi hợp lệ đã được duyệt sau mốc đó.
- Version history phục hồi trạng thái spreadsheet; edit history hỗ trợ điều tra một ô; Trash khôi phục tệp đã xóa.
- Đặt tên gợi ý: `2026-12 — Before recovery`, `2026-12 — Recovery verified`, `2026-12 — Ownership handover complete`.
- Người mới cần Editor để chuẩn bị; sau đó chuyển Owner nếu chính sách My Drive cho phép hoặc đưa tài sản vào Shared Drive và phân vai.
- Installable trigger chạy dưới tài khoản người tạo trigger; người vận hành mới phải kiểm tra mã, tạo trigger phù hợp và tự cấp quyền.
- Kiểm thêm IMPORTRANGE, nguồn ngoài, Forms, protected ranges, named ranges, file ID/URL, quyền nhóm và lịch sử phiên bản.
- Chỉ thu hồi quyền cũ sau khi người mới refresh được dữ liệu, kiểm tra KPI, xem lịch sử và xác nhận báo cáo hoạt động.

## 20. Lỗi thường gặp và ghi nhớ

### 20.1. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Restore phiên bản cũ chỉ vì một công thức bị sai | Mất Target/ghi chú hợp lệ mới hơn trong trạng thái hiện tại | Tạo bản sao, so sánh và phục hồi có chọn lọc khi phù hợp |
| Nhầm edit history của ô với version history | Không khôi phục được thay đổi cấu trúc/toàn file | Chọn công cụ theo phạm vi sự cố |
| Không sao lưu trạng thái hiện tại | Khó đối chiếu nếu Restore sai mốc | Tạo bản sao hoặc mốc Before recovery |
| Chỉ nhìn tên người sửa | Chọn nhầm phiên bản có dữ liệu khác | Kiểm nội dung, thời điểm và kỳ |
| Nghĩ Restore chỉ tác động một tab | Các tab khác cũng bị đưa về mốc cũ | Xem Restore là thao tác toàn spreadsheet |
| Dùng Dashboard làm nguồn phục hồi raw data | Sao chép số đã lọc hoặc sai công thức | Lấy lại từ nguồn chuẩn |
| Nghĩ Editor là Owner | Người mới không quản lý được quyền sở hữu | Kiểm Owner thực tế và chính sách |
| Chuyển file nhưng quên Apps Script trigger | Tác vụ tự động ngừng hoặc chạy bằng tài khoản cũ | Kiểm người tạo trigger, tạo lại và cấp quyền |
| Chuyển ownership ra ngoài miền trái chính sách | Thao tác bị chặn hoặc không được phê duyệt | Xác nhận quản trị viên, cân nhắc Shared Drive |
| Nghĩ chuyển thư mục tự chuyển mọi file con | Một số file vẫn do tài khoản khác sở hữu | Kiểm từng tệp quan trọng |
| Chỉ ẩn tab để bảo mật | Người có quyền xem vẫn có thể đọc dữ liệu | Tách file hoặc giới hạn dữ liệu ở nguồn |
| Bảo vệ range nhưng chia sẻ Editor quá rộng | Người dùng sửa vùng ngoài nhiệm vụ | Phân quyền theo nhóm và thử bằng tài khoản thực |
| Không kiểm IMPORTRANGE/connector | Báo cáo hiển thị dữ liệu cũ hoặc lỗi quyền | Thử bằng tài khoản vận hành mới |
| Thu hồi quyền cũ quá sớm | Người mới không refresh/khôi phục được | Chỉ thu hồi sau nghiệm thu |
| Không đặt tên phiên bản | Khó tìm mốc phát hành và rollback | Dùng quy ước kỳ–trạng thái–version |

### 20.2. Checklist bàn giao cuối cùng

| Hạng mục | Điều kiện đạt |
|---|---|
| **Tệp chuẩn** | Đúng spreadsheet và vị trí lưu trữ được phê duyệt |
| **Phiên bản** | Có mốc phát hành, trước phục hồi và sau phục hồi rõ ràng |
| **Phục hồi** | Phạm vi đúng, có bản sao và đối soát sau thao tác |
| **Owner/Shared Drive** | Chủ thể sở hữu hoặc vai trò tổ chức đúng chính sách |
| **Editor/Viewer** | Quyền theo nhiệm vụ, không còn chia sẻ thừa |
| **Protected ranges** | Người mới sửa được vùng cần thiết, người khác không sửa nhầm |
| **Apps Script** | Mã, trigger, quyền và log được bàn giao |
| **Kết nối** | IMPORTRANGE, nguồn ngoài và connector hoạt động |
| **Tài liệu** | Readme, KPI, nguồn, refresh, người hỗ trợ được cập nhật |
| **Nghiệm thu** | Người mới tự vận hành và có bằng chứng PASS |
| **Thu hồi quyền** | Chỉ thực hiện sau xác nhận tiếp quản |

### 20.3. Ghi nhớ

**Version history** giúp xem và khôi phục trạng thái của toàn spreadsheet; **Show edit history** giúp điều tra thay đổi được ghi nhận ở một ô; **Trash** dùng khi tệp đã bị xóa. Trước khi Restore, hãy tạo bản sao, xác định phạm vi lỗi và giữ lại những cập nhật hợp lệ sau mốc cũ. Sau phục hồi, đối soát dữ liệu, công thức, KPI, PivotTable và kết nối.

Bàn giao quyền sở hữu phải bao gồm **tệp, quyền, nguồn dữ liệu, Apps Script, trigger, kết nối và trách nhiệm vận hành**. Với báo cáo là tài sản của tổ chức, cân nhắc Shared Drive để giảm phụ thuộc vào một tài khoản cá nhân. Chỉ kết thúc bàn giao khi người mới có thể tự mở, làm mới, kiểm tra, khôi phục và phát hành báo cáo theo đúng quyền được duyệt.


