# CSV input: kiểm kê và bảo vệ luồng nhập dữ liệu CSV

**CSV (Comma-Separated Values)** là định dạng văn bản dùng để biểu diễn dữ liệu dạng bảng. Mỗi bản ghi thường tương ứng một hàng, các trường được phân tách bằng dấu phân cách như dấu phẩy, và hàng đầu tiên có thể chứa tên cột. CSV được dùng rộng rãi để nhập/xuất dữ liệu giữa ứng dụng, cơ sở dữ liệu, hệ thống nhân sự, nền tảng tài chính, công cụ phân tích và bảng tính.

Trong quản lý bề mặt tấn công, **CSV input** là mọi điểm mà hệ thống nhận, phân tích, lưu trữ hoặc chuyển tiếp dữ liệu CSV. Điểm vào có thể là chức năng tải tệp trên website, API upload, thư mục trao đổi tệp, tác vụ batch, pipeline ETL, connector SaaS hoặc công cụ quản trị. Một tệp CSV nhìn đơn giản nhưng có thể chứa dữ liệu không hợp lệ, trường quá lớn, cấu trúc mơ hồ, nội dung được diễn giải thành công thức trong bảng tính hoặc bản ghi được dùng để thay đổi hàng loạt dữ liệu nghiệp vụ.

Kiểm kê CSV input giúp xác định ai có thể gửi tệp, dữ liệu được đưa vào hệ thống nào, parser nào xử lý, quy tắc kiểm tra nào áp dụng, quyền nào được dùng khi ghi dữ liệu và cách phát hiện lỗi. Phạm vi cũng cần bao gồm CSV export vì dữ liệu được xuất ra có thể bị ứng dụng bảng tính diễn giải thành công thức khi người nhận mở tệp.

## 1. Vì sao CSV là một phần của bề mặt tấn công?

CSV thường được xem là định dạng trao đổi dữ liệu đơn giản, nhưng hệ thống nhận tệp phải xử lý nhiều lớp tin cậy: nội dung văn bản, encoding, dấu phân cách, dấu ngoặc kép, tên cột, kiểu dữ liệu, quyền truy cập và hành động nghiệp vụ. Cùng một tệp có thể được diễn giải khác nhau bởi parser, database loader và ứng dụng bảng tính.

Một luồng CSV có thể tạo ra các rủi ro sau:

- **Parser confusion:** các thành phần hiểu khác nhau về delimiter, quote, newline, encoding hoặc giá trị rỗng.
- **Data validation bypass:** trường sai kiểu, giá trị ngoài phạm vi hoặc bản ghi thiếu trường được chấp nhận do kiểm tra không đầy đủ.
- **CSV/formula injection:** dữ liệu được mở trong spreadsheet có thể bị diễn giải như công thức thay vì văn bản.
- **Bulk data abuse:** một tệp lớn hoặc nhiều bản ghi có thể tạo tải cao, thay đổi dữ liệu hàng loạt hoặc vượt quota.
- **Authorization failure:** người tải tệp có thể nhập dữ liệu vào tenant, tài khoản hoặc bản ghi mà họ không được phép thay đổi.
- **Sensitive data exposure:** tệp tải lên, tệp xuất hoặc thông báo lỗi có thể làm lộ dữ liệu cá nhân, tài chính và bí mật nghiệp vụ.
- **Workflow abuse:** tệp có thể kích hoạt thanh toán, cấp quyền, tạo người dùng hoặc cập nhật trạng thái mà không có bước xác nhận phù hợp.

CSV không tự thực thi mã trên server chỉ vì nó chứa chuỗi giống công thức. Rủi ro formula injection thường xuất hiện khi dữ liệu được mở hoặc xử lý bởi spreadsheet hay phần mềm có khả năng diễn giải công thức. Cần phân biệt nguy cơ tại parser phía server với nguy cơ tại hệ thống tiêu thụ tệp.

## 2. Xác định các luồng CSV cần kiểm kê

Trước tiên, lập danh sách nơi dữ liệu CSV đi vào và đi ra. Không chỉ tìm chức năng có nhãn “Import CSV”; tác vụ nền và tích hợp hệ thống cũng có thể nhận tệp.

| Luồng | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Web upload | Người dùng tải danh sách khách hàng hoặc sản phẩm | Xác thực, phân quyền, CSRF, giới hạn tệp và xác nhận trước khi ghi |
| API upload | Client gửi CSV qua multipart/form-data hoặc request body | Token, scope, kích thước request, quota và tenant |
| Batch import | Tác vụ định kỳ đọc tệp từ thư mục hoặc object storage | Quyền đọc, nguồn gửi, tính toàn vẹn và xử lý tệp lặp |
| SFTP hoặc file exchange | Đối tác chuyển dữ liệu qua vùng trao đổi | Danh tính đối tác, khóa, thư mục, mã hóa và thời hạn lưu |
| ETL/data pipeline | Tệp được nạp vào warehouse hoặc data lake | Schema, lineage, phân loại dữ liệu và quyền ghi |
| Admin bulk operation | Quản trị viên nhập người dùng, quyền hoặc cấu hình | Phê duyệt, giới hạn số bản ghi và audit từng thay đổi |
| CSV export | Người dùng tải báo cáo hoặc danh sách | Phân quyền, lọc dữ liệu, formula injection và cache |
| Downstream handoff | CSV được chuyển sang spreadsheet hoặc SaaS | Cách ứng dụng đích diễn giải dữ liệu và trách nhiệm xử lý |

Với mỗi luồng, xác định nguồn gửi, endpoint hoặc vị trí nhận, loại dữ liệu, hệ thống xử lý, hệ thống đích, owner và môi trường. Nếu một luồng có nhiều parser hoặc nhiều bước chuyển đổi, ghi lại từng ranh giới để có thể so sánh cách diễn giải dữ liệu.

## 3. Định dạng CSV và các điểm mơ hồ khi phân tích

CSV không phải lúc nào cũng tuân theo một dialect duy nhất. RFC 4180 mô tả một định dạng phổ biến với dấu phẩy, dấu ngoặc kép và dòng kết thúc CRLF, nhưng nhiều ứng dụng dùng dấu chấm phẩy, tab hoặc quy tắc riêng theo locale. Vì vậy, hệ thống phải công bố và thực thi một dialect rõ ràng thay vì đoán tùy ý.

### 3.1. Dấu phân cách và dấu ngoặc kép

Trong CSV kiểu phổ biến:

- Dấu phẩy phân tách các trường.
- Dấu ngoặc kép bao quanh trường có dấu phẩy, dấu xuống dòng hoặc ký tự đặc biệt.
- Dấu ngoặc kép bên trong trường được biểu diễn bằng hai dấu ngoặc kép liên tiếp.
- Bản ghi có thể chứa newline bên trong một trường được đặt trong ngoặc kép.

Ví dụ:

```csv
customer_id,customer_name,note
1001,"Nguyen An","Gọi lại vào thứ Hai, buổi sáng"
1002,"Tran Binh","Khách yêu cầu ""không gọi sau 18:00"""
1003,"Le Chi","Ghi chú dòng một
ghi chú dòng hai"
```

Một dòng vật lý trong tệp không nhất thiết là một bản ghi CSV vì trường được quote có thể chứa newline. Không nên dùng `split(',')`, tách theo dòng bằng tay hoặc regex đơn giản để phân tích CSV. Dùng thư viện parser phù hợp và cấu hình dialect rõ ràng.

### 3.2. Không dựa vào heuristic để quyết định dialect

Một số thư viện có chức năng đoán delimiter hoặc quote dựa trên vài dòng đầu. Cách đoán này hữu ích cho công cụ tương tác, nhưng không nên là cơ chế bảo mật quyết định schema. Nếu hệ thống chấp nhận nhiều định dạng, cần khai báo rõ lựa chọn hoặc dùng cấu hình theo từng nguồn đã được phê duyệt. Không để người gửi thay đổi dialect một cách âm thầm để làm lệch cách diễn giải giữa các bước.

### 3.3. Header và tên cột

Header có thể bị trùng, thiếu, sai chính tả hoặc khác nhau về chữ hoa/thường và khoảng trắng. Ví dụ hai cột cùng được chuẩn hóa thành `email` có thể khiến parser ghi đè giá trị hoặc ứng dụng chọn nhầm cột.

Hãy kiểm tra:

- Header có tồn tại và không rỗng.
- Tên cột nằm trong schema được cho phép.
- Không có tên cột trùng sau khi chuẩn hóa theo quy tắc đã công bố.
- Cột bắt buộc có mặt và cột ngoài schema được xử lý rõ ràng.
- Số trường của từng bản ghi khớp với số cột theo hợp đồng.
- Không dùng vị trí cột đơn thuần nếu nguồn có thể thay đổi thứ tự; ưu tiên mapping theo tên đã xác minh.

Không âm thầm bỏ cột lạ hoặc tự gán cột thiếu thành một giá trị đặc quyền. Tùy mục đích, hệ thống có thể từ chối toàn bộ tệp hoặc đưa bản ghi lỗi vào vùng cách ly để owner xem xét.

## 4. Encoding, Unicode và giá trị rỗng

CSV thường được trao đổi dưới dạng UTF-8, nhưng tệp có thể dùng UTF-8 BOM, Windows-1252, UTF-16 hoặc encoding phụ thuộc locale. Nếu parser giải mã sai, tên người, mã định danh hoặc nội dung có thể bị biến dạng; dữ liệu biến dạng đôi khi làm sai quy tắc kiểm tra hoặc ghép tài khoản.

Inventory cần ghi nhận:

- Encoding được chấp nhận và cách phát hiện BOM.
- Quy tắc xử lý byte không hợp lệ: từ chối hay thay thế có kiểm soát.
- Chuẩn hóa Unicode áp dụng cho trường nào và vì mục đích gì.
- Quy tắc trim khoảng trắng, tab và ký tự điều khiển.
- Cách phân biệt chuỗi rỗng, trường bị thiếu và giá trị null.
- Quy ước ngày giờ, timezone, dấu thập phân và dấu phân cách hàng nghìn.

Không chuẩn hóa mọi trường theo cùng một cách. Mã định danh, số tài khoản hoặc mã bưu chính có thể cần giữ số 0 ở đầu và phải được xử lý như chuỗi. Số tiền cần dùng kiểu số chính xác theo quy tắc nghiệp vụ, không dựa vào định dạng hiển thị của spreadsheet. Ngày tháng như `03/04/2026` có thể mang ý nghĩa khác nhau theo locale; hợp đồng nên yêu cầu định dạng rõ ràng, ví dụ ISO 8601 cho ngày.

Việc loại bỏ ký tự điều khiển hoặc chuẩn hóa Unicode cần được thực hiện theo từng trường. Không được âm thầm sửa dữ liệu định danh theo cách có thể làm hai người hoặc hai bản ghi khác nhau bị gộp thành một.

## 5. Kiểm tra schema và dữ liệu phía server

CSV chỉ cung cấp cấu trúc bảng; nó không bảo đảm dữ liệu đúng kiểu hoặc hợp lệ về nghiệp vụ. Mọi dữ liệu nhận từ client phải được xem là không đáng tin cậy và kiểm tra ở server trước khi ghi hoặc kích hoạt hành động.

### 5.1. Kiểm tra cấu trúc

- Giới hạn số cột, số hàng, kích thước trường và kích thước toàn tệp.
- Kiểm tra header, tên cột, trường bắt buộc và thứ tự nếu hợp đồng yêu cầu.
- Từ chối bản ghi thừa hoặc thiếu trường theo chính sách rõ ràng.
- Xử lý quote không đóng, escape sai và newline bất thường bằng parser chuẩn.
- Xác định có cho phép dòng trống hay không.
- Kiểm tra encoding trước khi đưa dữ liệu vào bước nghiệp vụ.

### 5.2. Kiểm tra kiểu và miền giá trị

Mỗi cột cần có kiểu dữ liệu, độ dài, miền giá trị và quy tắc chuyển đổi. Ví dụ, `quantity` phải là số nguyên trong giới hạn; `email` cần được xác thực theo mục đích sử dụng; `status` phải thuộc tập giá trị được phép; ngày phải có định dạng và timezone rõ ràng.

Không chỉ kiểm tra cú pháp. Một `account_id` có thể đúng định dạng nhưng không thuộc tenant của người tải tệp. Một `role` có thể là giá trị hợp lệ trong hệ thống nhưng người gửi không có quyền gán role đó. Validation cần kết hợp schema, quy tắc nghiệp vụ và authorization.

### 5.3. Kiểm tra quan hệ và quyền trên từng bản ghi

Với thao tác bulk, cần xác minh quyền trên từng đối tượng hoặc phạm vi được phép. Không dùng quyền của người tải tệp để mặc nhiên cho phép thay đổi mọi ID trong CSV. Kiểm tra tenant, owner, trạng thái bản ghi, quyền tạo/sửa/xóa và các ràng buộc liên quan.

Nếu tệp chứa danh sách thành viên nhóm hoặc role, cần áp dụng quy tắc cấp quyền như khi thao tác qua giao diện quản trị. Không cho phép một tệp CSV trở thành đường vòng bỏ qua approval hoặc separation of duties.

### 5.4. Xử lý bản ghi lỗi

Xác định rõ import là nguyên tử hay cho phép một phần. Với thao tác nhạy cảm, nên kiểm tra toàn bộ và tạo bản xem trước trước khi commit. Nếu cho phép nhập một phần, báo chính xác số bản ghi thành công/thất bại và cung cấp mã lỗi theo hàng mà không phản hồi dữ liệu nhạy cảm.

Không âm thầm bỏ qua hàng lỗi hoặc tự sửa giá trị theo cách làm thay đổi ý nghĩa. Lưu bản gốc hoặc bằng chứng cần thiết trong vùng được bảo vệ theo chính sách lưu giữ; không để tệp lỗi nằm vô thời hạn trong thư mục tạm.

## 6. CSV formula injection

**CSV formula injection** xảy ra khi dữ liệu trong một trường CSV được mở bằng spreadsheet và phần mềm diễn giải trường đó như công thức. Một giá trị bắt đầu bằng ký tự như `=` có thể bị xử lý như biểu thức thay vì văn bản. Tùy ứng dụng và phiên bản, các tiền tố `+`, `-`, `@` hoặc ký tự trắng/điều khiển đứng trước chúng cũng có thể cần được xem xét.

Ví dụ dữ liệu:

```csv
customer_name,comment
An,="1+1"
Binh,=1+1
Chi,"@SUM(A1:A2)"
```

Khi mở tệp trong spreadsheet có hỗ trợ công thức, giá trị có thể được diễn giải thay vì hiển thị như chuỗi thông thường. Rủi ro đặc biệt đáng chú ý khi ứng dụng xuất dữ liệu do người dùng tạo, chẳng hạn tên, ghi chú, bình luận hoặc trường nhập tự do, rồi nhân viên mở bằng Excel hoặc phần mềm tương tự.

### 6.1. Phân biệt CSV injection với lỗi parser

Quote đúng theo CSV giúp bảo vệ cấu trúc trường: dấu phẩy, dấu quote và newline không làm lệch cột/hàng. Nhưng quote CSV không bảo đảm spreadsheet coi giá trị là văn bản. Ví dụ `"=1+1"` vẫn có thể được spreadsheet diễn giải thành công thức sau khi parse CSV.

Vì vậy, cần hai lớp kiểm soát độc lập:

1. Dùng CSV writer/parser chuẩn để bảo đảm cấu trúc trường.
2. Khi xuất cho người dùng mở bằng spreadsheet, áp dụng chính sách trung hòa công thức phù hợp với phần mềm đích hoặc xuất định dạng có kiểu ô rõ ràng như XLSX với cell được đặt kiểu text.

### 6.2. Bảo vệ tại điểm xuất dữ liệu

Lưu dữ liệu gốc đúng nghĩa trong hệ thống. Khi tạo tệp CSV hướng đến spreadsheet, kiểm tra các trường dạng văn bản có thể bắt đầu bằng ký tự kích hoạt công thức, kể cả sau khoảng trắng hoặc ký tự điều khiển. Một biện pháp thường dùng là thêm dấu nháy đơn ở đầu giá trị nguy hiểm, nhưng cách xử lý phụ thuộc spreadsheet và có thể thay đổi dữ liệu khi người dùng nhập lại.

Không có một cách escape duy nhất được bảo đảm cho mọi spreadsheet và mọi workflow. Cần kiểm thử trên ứng dụng/phiên bản mà tổ chức hỗ trợ, ghi rõ định dạng xuất dành cho spreadsheet và tránh tái sử dụng tệp đã trung hòa làm dữ liệu máy đọc nếu điều đó làm sai nội dung gốc.

Nếu người dùng cần dữ liệu có kiểu rõ ràng, cân nhắc xuất XLSX và đặt các trường không tin cậy thành text cell. Với CSV dành cho hệ thống máy đọc, giữ hợp đồng dữ liệu riêng và không giả định người nhận sẽ mở bằng spreadsheet an toàn.

### 6.3. Bảo vệ tại điểm nhập

CSV parser phía server nên coi mọi trường là dữ liệu, không đánh giá công thức hoặc thực thi nội dung. Nếu hệ thống nhập CSV rồi xuất lại cho spreadsheet, nguy cơ formula injection cần được xử lý tại bước export. Nếu hệ thống chuyển tiếp CSV sang một công cụ có khả năng thực thi công thức, cần xác minh hành vi của công cụ đích và trung hòa theo đúng ngữ cảnh.

Không xóa mọi ký tự `=`, `+`, `-` hoặc `@` một cách máy móc ở dữ liệu gốc: chúng có thể là nội dung hợp lệ, số âm hoặc mã nghiệp vụ. Tách dữ liệu gốc khỏi biểu diễn an toàn cho spreadsheet và ghi nhận chính sách chuyển đổi.

## 7. Bảo vệ quy trình tải tệp và xử lý CSV

Tệp CSV có thể được tải qua trình duyệt, API hoặc kênh batch. Tên tệp, phần mở rộng và MIME type do client cung cấp không đủ để chứng minh nội dung an toàn. Hãy kiểm tra cấu trúc thực tế bằng parser và chính sách của ứng dụng.

Các biện pháp cần xem xét:

- Xác thực người gửi và kiểm tra quyền import cho đúng tenant, chức năng và loại dữ liệu.
- Bảo vệ upload từ trình duyệt trước CSRF theo mô hình session/cookie của ứng dụng.
- Dùng tên tệp nội bộ ngẫu nhiên; không ghép trực tiếp tên người gửi vào đường dẫn lưu.
- Lưu tệp trong vùng tạm riêng, ngoài web root và không cho thực thi.
- Giới hạn kích thước tệp, số hàng, số cột, độ dài trường và thời gian xử lý.
- Dùng parser đã được duy trì, cấu hình dialect rõ ràng và xử lý lỗi có kiểm soát.
- Dùng streaming hoặc xử lý theo lô để tránh nạp toàn bộ tệp lớn vào bộ nhớ.
- Không chạy nội dung CSV qua shell, template engine hoặc bộ thực thi công thức.
- Cách ly tệp lỗi, bảo vệ quyền truy cập và xóa theo thời hạn.
- Ghi audit người tải, thời điểm, loại import, kết quả và mã tham chiếu.

Nếu chấp nhận tệp nén hoặc gói chứa CSV, cần áp dụng thêm giới hạn giải nén, số lượng tệp và tổng kích thước sau giải nén. CSV thuần là văn bản, nhưng một pipeline có thể nhận nhiều định dạng khác nhau; phải xác định rõ loại nào được phép.

### 7.1. Giới hạn tài nguyên

Một tệp không lớn về byte vẫn có thể chứa hàng triệu trường ngắn hoặc một trường rất dài. Parser có thể tiêu tốn CPU, bộ nhớ và thời gian nếu không có giới hạn. Cần đặt ngưỡng cho:

- Tổng byte của tệp.
- Số bản ghi và số cột.
- Kích thước tối đa của mỗi trường.
- Số lỗi validation được thu thập trước khi dừng.
- Thời gian xử lý và số tác vụ import đồng thời.
- Kích thước phản hồi preview và file lỗi được tạo.

Giới hạn phải được thực thi ở cả gateway và ứng dụng. Không chỉ dựa vào giới hạn upload của web server nếu tác vụ batch hoặc API có đường vào khác.

### 7.2. Vùng staging và commit

Với import có ảnh hưởng đến dữ liệu nghiệp vụ, nên tách các bước nhận tệp, parse, validation, preview và commit. Tệp có thể được nạp vào vùng staging trước; người có thẩm quyền xem số hàng, lỗi, phạm vi thay đổi và xác nhận trước khi ghi vào hệ thống chính.

Với dữ liệu nhạy cảm hoặc thay đổi hàng loạt, cân nhắc giao dịch nguyên tử, batch có thể tiếp tục an toàn hoặc cơ chế rollback. Dùng idempotency key hoặc mã import để tránh cùng một tệp bị xử lý lặp ngoài ý muốn.

## 8. Quyền truy cập, tenant và bảo vệ dữ liệu

CSV thường tập hợp nhiều bản ghi trong một tệp nên một lỗi phân quyền có thể ảnh hưởng hàng loạt. Kiểm kê cần ghi nhận quyền ở cấp tệp, cấp import job và từng bản ghi.

Các câu hỏi cần trả lời:

- Ai được tải CSV lên và ai được xem trước kết quả?
- Người tải có được tạo, sửa, xóa hay chỉ cập nhật một số trường?
- Mỗi ID trong tệp có được kiểm tra thuộc tenant hoặc phạm vi người gửi không?
- Có trường nào chỉ quản trị viên mới được thay đổi không?
- Ai có thể tải tệp lỗi, tệp gốc hoặc kết quả import?
- Tệp có chứa dữ liệu cá nhân, tài chính, xác thực hoặc dữ liệu đặc biệt không?
- Tệp tạm, bản sao lưu và log được lưu ở đâu, ai truy cập và bao lâu?

Chỉ thu thập các cột cần thiết. Không yêu cầu người dùng đưa mật khẩu, token hoặc secret vào CSV để cấu hình tài khoản. Nếu dữ liệu nhạy cảm cần được trao đổi, dùng kênh và cơ chế bảo vệ được tổ chức phê duyệt; tránh gửi tệp qua email hoặc thư mục chia sẻ công khai.

Với export, áp dụng authorization giống như xem dữ liệu trong ứng dụng. Bộ lọc tenant, quyền theo đối tượng và giới hạn trường phải được thực hiện phía server. Không dựa vào việc người dùng sửa query parameter hoặc tên tệp để giới hạn dữ liệu. Tệp xuất nên được bảo vệ khi lưu, tải xuống và chia sẻ; URL tải tạm thời cần hết hạn và không thể đoán.

## 9. Tích hợp downstream và các ranh giới diễn giải

CSV có thể đi qua nhiều thành phần sau khi được nhập: parser, database, ETL, data warehouse, spreadsheet, BI tool, CRM hoặc hệ thống kế toán. Mỗi thành phần có thể áp dụng kiểu dữ liệu, quy tắc null, công thức và encoding khác nhau.

Hãy lập bản đồ:

- Nguồn tạo CSV và phiên bản schema.
- Parser và dialect được dùng ở từng bước.
- Quy tắc chuyển kiểu, chuẩn hóa và mapping cột.
- Hệ thống lưu trữ trung gian và quyền truy cập.
- Hệ thống nhận cuối cùng và cách nó diễn giải trường.
- Điểm xuất CSV và chính sách formula neutralization.
- Owner của từng bước và cách xử lý lỗi.

Không dùng cùng một tệp đã được trung hòa cho spreadsheet làm đầu vào máy đọc nếu dấu nháy đơn hoặc thay đổi khác làm sai dữ liệu nghiệp vụ. Có thể cần hai luồng xuất riêng: machine-readable CSV theo hợp đồng dữ liệu và spreadsheet-safe export dành cho người dùng.

## 10. Theo dõi, logging và xử lý sự cố

Log import nên hỗ trợ truy vết nhưng không sao chép toàn bộ nội dung tệp. Những thông tin hữu ích gồm:

- Người hoặc service account khởi tạo import.
- Tenant, nguồn gửi, loại dữ liệu và mã import job.
- Tên schema/phiên bản, dialect và encoding đã áp dụng.
- Kích thước tệp, số hàng/cột và số bản ghi hợp lệ/lỗi.
- Thời gian parse, validation và commit.
- Mã lỗi theo hàng hoặc cột ở dạng không chứa dữ liệu nhạy cảm.
- Hệ thống đích, số bản ghi được tạo/cập nhật/từ chối.
- Trạng thái preview, approval, rollback và kết quả cuối.

Không ghi toàn bộ row, số định danh, thông tin thanh toán, token hoặc dữ liệu cá nhân vào log thông thường. Nếu cần lưu bản gốc để điều tra, lưu trong vùng được phân quyền và mã hóa, có mục đích cùng thời hạn xóa rõ ràng.

Các cảnh báo có thể gồm:

- Import vượt xa số hàng hoặc kích thước thường thấy.
- Nhiều bản ghi bị từ chối hoặc một cột đột ngột đổi kiểu.
- Người dùng cố import trường/role ngoài quyền.
- Số lượng tài khoản, quyền hoặc giao dịch thay đổi bất thường.
- Cùng một tệp hoặc mã import được gửi lặp.
- Parser gặp nhiều lỗi quote, encoding hoặc header.
- Tệp được tải từ nguồn chưa xác minh hoặc ngoài lịch đồng bộ.
- Export có nhiều trường dữ liệu nhạy cảm hoặc được tải hàng loạt bất thường.

Khi xảy ra sự cố, có thể cần dừng job, cách ly tệp, thu hồi quyền connector, đánh giá các bản ghi đã commit và xác định downstream nào đã nhận dữ liệu. Quy trình rollback phải được thiết kế trước cho các import có tác động lớn.

## 11. Ví dụ quy trình xử lý CSV an toàn

Một luồng import danh sách khách hàng có thể gồm:

1. Người dùng được xác thực và được cấp quyền import vào đúng tenant.
2. API nhận tệp với giới hạn byte và lưu vào vùng tạm không công khai bằng tên nội bộ.
3. Parser đọc UTF-8 theo dialect đã công bố, kiểm tra header và giới hạn trường/hàng.
4. Dữ liệu được chuyển vào staging; mỗi trường được kiểm tra kiểu, độ dài và miền giá trị.
5. Server kiểm tra quyền trên từng customer ID và trường được phép thay đổi.
6. Hệ thống tạo preview gồm số hàng hợp lệ, lỗi và tóm tắt thay đổi đã được làm sạch.
7. Người có quyền xác nhận import nếu thay đổi vượt ngưỡng hoặc chạm dữ liệu nhạy cảm.
8. Hệ thống commit theo giao dịch hoặc batch có kiểm soát, dùng mã import để chống xử lý lặp.
9. Audit ghi kết quả và mã tham chiếu; tệp tạm được xóa theo chính sách.
10. Nếu cần xuất lại dữ liệu cho spreadsheet, áp dụng chính sách riêng để trung hòa công thức.

```mermaid
flowchart TD
    A[Upload CSV] --> B[Authentication và authorization]
    B --> C[Quarantine và giới hạn file]
    C --> D[Decode và parse theo dialect]
    D --> E[Validate header, row, field và schema]
    E --> F[Kiểm tra quyền theo tenant và bản ghi]
    F --> G[Staging và preview]
    G --> H{Cần phê duyệt?}
    H -->|Có| I[Owner xác nhận]
    H -->|Không| J[Commit có kiểm soát]
    I --> J
    J --> K[Audit, reconciliation và cleanup]
    E -->|Lỗi| L[Quarantine lỗi và báo mã tham chiếu]
    F -->|Không đủ quyền| L
```

## 12. Ví dụ triển khai parser và export có kiểm soát

Ví dụ Python dưới đây minh họa việc dùng thư viện `csv` chuẩn thay vì tự tách chuỗi. Đây là khung tham khảo; giới hạn, schema và chính sách phải được điều chỉnh theo ứng dụng.

```python
import csv

MAX_ROWS = 100_000
MAX_FIELD_CHARS = 16_384
EXPECTED_HEADERS = ["customer_id", "email", "status"]

csv.field_size_limit(MAX_FIELD_CHARS)

def validate_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, dialect="excel", strict=True)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV header is missing")

        normalized = [name.strip().casefold() for name in headers]
        if len(normalized) != len(set(normalized)):
            raise ValueError("Duplicate CSV headers")

        if normalized != EXPECTED_HEADERS:
            raise ValueError("CSV headers do not match the approved schema")

        for row_number, row in enumerate(reader, start=2):
            if row_number > MAX_ROWS + 1:
                raise ValueError("CSV row limit exceeded")
            if len(row) != len(headers):
                raise ValueError(f"Invalid column count at row {row_number}")

            customer_id, email, status = row
            if not customer_id or len(customer_id) > 64:
                raise ValueError(f"Invalid customer_id at row {row_number}")
            if status not in {"active", "inactive"}:
                raise ValueError(f"Invalid status at row {row_number}")

            # Continue with server-side type, email, tenant,
            # ownership and business-rule validation.
            yield {
                "customer_id": customer_id,
                "email": email,
                "status": status,
            }
```

Trong ứng dụng thực tế, cần xử lý riêng trường thiếu, header có khoảng trắng, schema version và lỗi decode; đồng thời không để thông báo lỗi chứa toàn bộ giá trị đầu vào. `csv.field_size_limit` là giới hạn ở mức tiến trình của thư viện, vì vậy cần cấu hình phù hợp với mô hình worker và kiểm soát tổng byte ở lớp upload.

Khi tạo CSV dành cho người dùng mở bằng spreadsheet, CSV writer sẽ xử lý delimiter, quote và newline; chính sách trung hòa công thức là bước riêng. Ví dụ minh họa dưới đây chỉ phù hợp khi đã kiểm thử với spreadsheet mục tiêu:

```python
import csv

DANGEROUS_PREFIXES = ("=", "+", "-", "@")

def spreadsheet_safe_text(value):
    text = "" if value is None else str(value)
    probe = text.lstrip(" \t\r\n\v\f")
    if probe.startswith(DANGEROUS_PREFIXES):
        return "'" + text
    return text

with open("customer-export.csv", "w", encoding="utf-8", newline="") as output:
    writer = csv.writer(output, dialect="excel")
    writer.writerow(["customer_id", "customer_note"])
    writer.writerow([
        "1001",
        spreadsheet_safe_text("=1+1"),
    ])
```

Ví dụ này không phải bộ lọc phổ quát cho mọi ứng dụng bảng tính. Cần thử các tiền tố, ký tự trắng và cách import của spreadsheet được hỗ trợ. Với số âm hợp lệ, hãy giữ kiểu số và xử lý theo schema thay vì áp dụng hàm dành cho văn bản một cách mù quáng. Nếu cần bảo đảm kiểu text, cân nhắc định dạng XLSX và đặt cell type tường minh.

## 13. Kiểm thử CSV input có phạm vi

Trước khi kiểm thử, xác định endpoint hoặc kênh batch, tenant, loại dữ liệu, giới hạn kích thước, môi trường, người phê duyệt và hành động có thể được kích hoạt. Dùng dữ liệu giả lập và tài khoản thử nghiệm; tránh import vào dữ liệu khách hàng thật nếu chưa có phê duyệt.

Các nhóm kiểm tra phù hợp gồm:

1. **Cấu trúc:** delimiter, quote, escaped quote, newline trong trường, dòng thiếu/thừa cột và header trùng.
2. **Encoding:** UTF-8, BOM, byte không hợp lệ, Unicode và ký tự điều khiển.
3. **Schema:** trường bắt buộc, trường lạ, kiểu dữ liệu, độ dài và miền giá trị.
4. **Quyền:** tenant khác, ID không thuộc người tải, role vượt quyền và thao tác bulk.
5. **Giới hạn:** tệp lớn, nhiều hàng, trường rất dài và số import đồng thời.
6. **Tính toàn vẹn:** bản ghi trùng, tệp gửi lặp, sự kiện lặp và rollback.
7. **Formula injection:** trường bắt đầu bằng ký tự có thể kích hoạt công thức, kể cả sau khoảng trắng/điều khiển; kiểm tra tệp export bằng spreadsheet mục tiêu.
8. **Quyền riêng tư:** dữ liệu nhạy cảm trong preview, lỗi, log, tệp tạm và export.
9. **Downstream:** so sánh cách parser, database, ETL và spreadsheet diễn giải cùng dữ liệu.
10. **Audit:** xác minh người thực hiện, mã import, số hàng và kết quả có thể truy vết.

Không dùng tệp cực lớn để gây cạn kiệt tài nguyên trên production hoặc đưa công thức có tác động bên ngoài vào spreadsheet của người dùng thật. Với kiểm tra giới hạn, dùng môi trường thử nghiệm và ngưỡng được phê duyệt. Ghi lại kết quả cùng parser/version, dialect và cấu hình để có thể tái lập.

## 14. Ưu tiên phát hiện và duy trì vòng đời

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Parser tự tách bằng dấu phẩy hoặc newline | Bản ghi có thể lệch cột, bỏ qua dữ liệu hoặc bị diễn giải khác | Dùng parser CSV chuẩn với dialect xác định |
| Không kiểm tra header trùng hoặc cột lạ | Mapping sai hoặc dữ liệu bị ghi đè | Kiểm tra schema và từ chối cấu trúc không hợp lệ |
| Không giới hạn hàng/trường/kích thước | Tiêu thụ CPU, RAM hoặc hàng đợi quá mức | Đặt giới hạn ở gateway và worker; xử lý streaming |
| Import không kiểm tra quyền từng bản ghi | Sửa dữ liệu ngoài tenant hoặc phạm vi người dùng | Authorization phía server theo đối tượng và tenant |
| Bulk import thay đổi quyền không cần phê duyệt | Tăng quyền hàng loạt | Tách quyền, preview, approval và audit |
| CSV export đưa dữ liệu người dùng vào spreadsheet không trung hòa | Formula injection khi mở tệp | Tách export cho spreadsheet và kiểm thử chính sách neutralization |
| Dùng quote CSV như biện pháp chống formula injection | Spreadsheet vẫn có thể diễn giải trường là công thức | Xử lý formula riêng ở điểm xuất |
| Tệp tạm hoặc log giữ dữ liệu nhạy cảm | Tạo thêm nơi rò rỉ dữ liệu | Mã hóa, phân quyền, redact và xóa theo thời hạn |
| Không kiểm soát encoding hoặc null | Ghép sai danh tính hoặc chuyển đổi dữ liệu không đúng | Công bố encoding, null semantics và quy tắc chuẩn hóa |
| Retry import không idempotent | Tạo bản ghi hoặc giao dịch trùng | Dùng import ID/idempotency và reconciliation |
| Downstream diễn giải khác parser đầu vào | Dữ liệu thay đổi ý nghĩa giữa các bước | Kiểm thử end-to-end và ghi dialect/schema cho từng ranh giới |

CSV input cần được quản lý theo vòng đời: đăng ký luồng, phê duyệt schema, triển khai parser, theo dõi vận hành, rà soát quyền và ngừng endpoint hoặc connector khi không còn cần. Thay đổi schema, delimiter, encoding, cột nhạy cảm, quyền bulk hoặc hệ thống downstream cần được xem xét như thay đổi bảo mật.

Các chỉ số có thể theo dõi gồm:

- Tỷ lệ luồng CSV có owner, schema và dialect được xác nhận.
- Tỷ lệ import có kiểm tra quyền theo tenant và từng bản ghi.
- Số tệp hoặc bản ghi bị từ chối theo nhóm lỗi.
- Số lần vượt giới hạn kích thước, hàng hoặc trường.
- Thời gian từ khi upload đến khi validation và commit hoàn tất.
- Số import bulk có preview/approval theo chính sách.
- Tỷ lệ CSV export dành cho spreadsheet đã được kiểm thử formula neutralization.
- Số phát hiện về dữ liệu nhạy cảm trong log hoặc tệp tạm.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Ví dụ, tỷ lệ luồng CSV có schema chỉ có ý nghĩa khi danh sách web upload, API, batch job và connector đã được kiểm kê đầy đủ.

## 15. Checklist kiểm kê CSV input

- [ ] Đã xác định tất cả web upload, API, batch, SFTP, ETL, admin import và CSV export.
- [ ] Mỗi luồng có owner, nguồn gửi, đích xử lý, tenant và mục đích rõ ràng.
- [ ] Dialect, delimiter, quote, newline và encoding được công bố.
- [ ] Parser CSV chuẩn được dùng; không tự tách bằng dấu phẩy hoặc dòng.
- [ ] Header, cột trùng, cột lạ, số trường và schema được kiểm tra.
- [ ] Có giới hạn byte, số hàng, số cột, độ dài trường và thời gian xử lý.
- [ ] Dữ liệu được kiểm tra kiểu, miền giá trị và quy tắc nghiệp vụ phía server.
- [ ] Quyền được xác minh theo tenant, đối tượng, trường và thao tác bulk.
- [ ] Import nhạy cảm có staging, preview, approval và rollback phù hợp.
- [ ] Xử lý tệp lặp có idempotency hoặc cơ chế chống thao tác trùng.
- [ ] CSV formula injection được xử lý riêng ở điểm export cho spreadsheet.
- [ ] Quote CSV không bị nhầm là biện pháp chống công thức.
- [ ] Tệp tạm, preview, lỗi và log được bảo vệ, redact và xóa theo thời hạn.
- [ ] CSV export áp dụng authorization, data minimization và cache policy.
- [ ] Downstream được kiểm tra về parser, schema, encoding và cách diễn giải công thức.
- [ ] Kiểm thử có phạm vi, dữ liệu giả lập và giới hạn tải rõ ràng.
- [ ] Thay đổi schema, parser, quyền và connector được rà soát định kỳ.

## Kết luận

CSV input là bề mặt tiếp nhận dữ liệu có thể tác động đến nhiều hệ thống và bản ghi cùng lúc. Kiểm kê cần bao phủ upload, API, batch, ETL và cả export; xác định dialect, encoding, schema, parser, quyền và hệ thống downstream. Dùng parser chuẩn, giới hạn tài nguyên, kiểm tra dữ liệu và quyền ở phía server, tách staging khỏi commit và ghi audit giúp giảm lỗi diễn giải cùng thao tác bulk trái phép. Với CSV được mở bằng spreadsheet, cần xử lý formula injection riêng tại điểm xuất và kiểm thử trên ứng dụng mục tiêu vì quote CSV không ngăn công thức được diễn giải. Khi mỗi luồng có owner, bằng chứng và vòng đời rõ ràng, tổ chức có thể duy trì việc trao đổi dữ liệu an toàn và kiểm soát được tác động của tệp không đáng tin cậy.
