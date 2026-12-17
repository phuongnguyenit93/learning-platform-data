# Sửa lỗi IMPORTRANGE kết hợp QUERY khi nguồn đổi tên, mất quyền hoặc chưa cập nhật

Một bảng tính tổng hợp có thể báo lỗi ngay khi kết nối, nhưng cũng có thể trả về những con số trông hợp lý dù đang đọc **nhầm tệp, nhầm tab, thiếu quyền hoặc dữ liệu của kỳ trước**. Khi kết hợp **IMPORTRANGE** và **QUERY** trong Google Sheets, người làm BI cần kiểm tra cả đường truyền dữ liệu, quyền chia sẻ, cấu trúc cột, điều kiện truy vấn và thời điểm nguồn được xác nhận đầy đủ.

Bài học thuộc chương **Kết nối và cộng tác Sheets** của mô-đun **BUSINESS_INTELLIGENCE**. Mục tiêu là sửa lỗi có kiểm soát khi tên tệp hoặc tên tab thay đổi, người dùng mất quyền truy cập, nguồn chưa được làm mới hoặc câu lệnh QUERY không còn khớp với cấu trúc dữ liệu. Người học sẽ xây dựng một luồng từ bảng nguồn đến bảng phân tích, nhận diện từng nhóm lỗi và đối soát kết quả trước khi chia sẻ báo cáo.

Sau bài học, người học có thể:

1. Phân biệt địa chỉ tệp Google Sheets với tên tab và phạm vi được truyền cho IMPORTRANGE.
2. Cấp và kiểm tra quyền kết nối giữa bảng tính nguồn và bảng tính đích.
3. Kết hợp IMPORTRANGE với QUERY để lọc, chọn cột, sắp xếp và giới hạn kỳ.
4. Chẩn đoán lỗi #REF!, #N/A, lỗi cú pháp QUERY, sai kiểu dữ liệu và kết quả cũ.
5. Thiết kế một vùng nhập trung gian để dễ kiểm tra dữ liệu trước khi tổng hợp.
6. Xác minh số dòng, tổng tiền, mốc bao phủ dữ liệu và quyền cộng tác trước khi công bố.

## 1. Hiểu luồng dữ liệu IMPORTRANGE và QUERY

**IMPORTRANGE** lấy dữ liệu từ một Google Sheets khác. **QUERY** truy vấn một vùng dữ liệu theo cú pháp của Google Visualization API Query Language để chọn cột, lọc hàng, nhóm, sắp xếp hoặc tổng hợp.

Luồng cơ bản:

~~~text
Google Sheets nguồn
  ├─ Tệp có ID ổn định
  ├─ Tab nguồn và vùng dữ liệu
  ├─ Chủ sở hữu / quyền xem
  └─ Dữ liệu + metadata kỳ
          |
          v
IMPORTRANGE
  ├─ URL hoặc ID của tệp nguồn
  ├─ Tên tab!vùng ô
  └─ Kết nối đã được cho phép
          |
          v
Vùng nhập trung gian trong tệp đích
          |
          v
QUERY
  ├─ Chọn cột
  ├─ Lọc trạng thái / ngày / chi nhánh
  └─ Sắp xếp hoặc tổng hợp
          |
          v
Bảng phân tích / Dashboard
~~~

Có thể lồng hai hàm trong một công thức, nhưng khi cần xử lý sự cố và vận hành định kỳ, nên tách **vùng nhập trung gian** và **vùng phân tích**. Cách này cho phép nhìn riêng dữ liệu đã nhập từ nguồn trước khi kết luận QUERY sai.

### 1.1. Cú pháp hai hàm

Cú pháp IMPORTRANGE:

~~~gs
=IMPORTRANGE(spreadsheet_url, range_string)
~~~

- **spreadsheet_url** là URL hoặc ID của Google Sheets nguồn.
- **range_string** là chuỗi chỉ tên tab và phạm vi, ví dụ **Raw_Sales!A1:F5000**.
- Kết quả là một mảng dữ liệu được nhập vào bảng tính đích.

Cú pháp QUERY:

~~~gs
=QUERY(data, query, [headers])
~~~

- **data** là vùng hoặc mảng cần truy vấn.
- **query** là câu lệnh chọn, lọc, nhóm, sắp xếp hoặc tổng hợp.
- **headers** là số hàng tiêu đề ở đầu vùng dữ liệu; nếu bỏ qua, Sheets tự suy đoán. Nên chỉ định rõ khi cấu trúc đã biết.

Ví dụ một bước:

~~~gs
=QUERY(
  IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000"),
  "select Col1, Col2, Col3, Col4, Col5, Col6 where Col6 = 'PAID' order by Col2 asc",
  1
)
~~~

Ở đây QUERY nhận mảng từ IMPORTRANGE, nên các cột được gọi là **Col1, Col2, ...** theo vị trí trong mảng. Tham số **1** cho biết hàng đầu tiên là tiêu đề.

### 1.2. Tệp, tab và phạm vi là ba thứ khác nhau

| Thành phần | Ví dụ | Điều gì xảy ra khi thay đổi? |
|---|---|---|
| **Tệp Google Sheets** | Sales_Source | Đổi tên tệp thường không đổi ID của tệp |
| **ID tệp** | Chuỗi nằm trong URL sau /d/ | Nếu xóa rồi tạo bản sao mới, ID mới; liên kết cũ không tự trỏ sang bản sao |
| **Tên tab** | Raw_Sales | Nếu đổi thành Sales_2026, range_string cũ có thể không tìm thấy tab |
| **Phạm vi** | A1:F5000 | Nếu dữ liệu vượt quá hàng 5000, dòng mới nằm ngoài vùng nhập |

Đây là điểm quan trọng khi xử lý yêu cầu “nguồn đổi tên”:

- Nếu người dùng **chỉ đổi tên tệp** nhưng vẫn là cùng một Google Sheets có cùng ID, URL/ID cũ thường vẫn truy cập đúng tệp.
- Nếu người dùng **đổi tên tab**, chuỗi phạm vi như Raw_Sales!A1:F5000 phải được cập nhật theo tên tab mới.
- Nếu người dùng **xóa tệp cũ và tạo tệp mới cùng tên**, ID đã đổi; IMPORTRANGE vẫn trỏ đến tệp cũ hoặc báo không truy cập được.
- Nếu tệp được **di chuyển sang thư mục khác**, ID không đổi, nhưng quyền kế thừa từ thư mục có thể thay đổi; cần kiểm tra quyền thực tế.

Không sửa URL chỉ vì tên tệp hiển thị thay đổi. Trước tiên hãy xác định **ID tệp và tên tab**.

## 2. Bộ dữ liệu thực hành

Dữ liệu dưới đây là **tình huống giả định dùng cho học tập**. Một chuỗi bán lẻ có ba chi nhánh và dữ liệu bán hàng từ ngày **01 đến 05/11/2026**, theo múi giờ nghiệp vụ **Asia/Ho_Chi_Minh**. Mỗi dòng là một giao dịch, SaleID duy nhất trong bộ mẫu. AmountVND là số tiền sau chiết khấu, chưa trừ hoàn, không gồm thuế và phí giao hàng.

**Định nghĩa KPI:** chỉ tính giao dịch có Status = PAID. Giao dịch CANCELLED vẫn giữ trong nguồn để đối soát nhưng không được cộng vào doanh thu đã thanh toán.

### 2.1. Bảng nguồn Raw_Sales

Tạo một Google Sheets nguồn với tab **Raw_Sales** và các cột:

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

Định dạng dữ liệu:

- SaleID, StoreID, Category, Status: văn bản.
- BusinessDate: ngày thật của Google Sheets, không phải chuỗi.
- AmountVND: số, không lưu ký hiệu tiền trong giá trị.
- Hàng đầu tiên là tiêu đề, dữ liệu bắt đầu ở hàng 2.

### 2.2. Các tổng kiểm soát của nguồn

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng dữ liệu | **8** |
| Số giao dịch PAID | **7** |
| Số giao dịch CANCELLED | **1** |
| Tổng tiền mọi trạng thái | **1.190.000 VND** |
| Doanh thu PAID | **1.110.000 VND** |
| Tiền CANCELLED | **80.000 VND** |

Theo chi nhánh, chỉ tính PAID:

| StoreID | Số dòng PAID | PaidVND |
|---|---:|---:|
| CN01 | 2 | **300.000** |
| CN02 | 3 | **450.000** |
| CN03 | 2 | **360.000** |
| **Tổng** | **7** | **1.110.000** |

Theo ngày:

| BusinessDate | PaidVND |
|---|---:|
| 01/11/2026 | **320.000** |
| 02/11/2026 | **270.000** |
| 03/11/2026 | **250.000** |
| 04/11/2026 | **160.000** |
| 05/11/2026 | **110.000** |
| **Tổng** | **1.110.000** |

Các tổng này là mốc kiểm tra cho mọi công thức nhập và truy vấn. Nếu kết quả khác, cần kiểm tra điều kiện Status, phạm vi nguồn, kiểu ngày và việc dữ liệu có bị nhân hoặc bỏ dòng.

## 3. Thiết lập tệp đích và kết nối ban đầu

Giả sử có hai tệp:

- **Sales_Source**: tệp nguồn chứa Raw_Sales.
- **BI_Report**: tệp đích chứa công thức nhập và báo cáo.

Trong BI_Report, tạo các tab:

~~~text
Config
01_Import
02_Analysis
03_Dashboard
04_Audit
~~~

### 3.1. Lưu URL nguồn ở một ô cấu hình

Trong **Config!B2**, đặt URL của tệp nguồn. Ví dụ cấu trúc URL:

~~~text
https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit
~~~

Thay SPREADSHEET_ID bằng ID thật của tệp nguồn được chủ dữ liệu cung cấp. Không tự tạo ID hoặc dùng tên tệp làm ID.

Có thể ghi thêm:

| Ô | Nội dung |
|---|---|
| A2 | SourceSpreadsheetURL |
| B2 | URL/ID tệp nguồn |
| A3 | SourceTab |
| B3 | Raw_Sales |
| A4 | SourceRange |
| B4 | A1:F5000 |
| A5 | ExpectedPeriod |
| B5 | 01–05/11/2026 |
| A6 | ExpectedStatus |
| B6 | PAID |

Đây là cấu hình phục vụ kiểm toán. Nếu đổi tab hoặc phạm vi, người vận hành có thể sửa giá trị ở đây rồi kiểm tra công thức tương ứng.

### 3.2. Tạo kết nối lần đầu bằng IMPORTRANGE

Tại **01_Import!A1**, nhập:

~~~gs
=IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000")
~~~

Lần đầu kết nối hai tệp, Google Sheets thường hiển thị **#REF!** kèm nút **Allow access / Cho phép truy cập**. Người dùng có quyền cần chọn nút đó để cho phép tệp đích nhập dữ liệu từ nguồn.

Sau khi cho phép, vùng nhập phải hiển thị tiêu đề và tám dòng dữ liệu của bộ mẫu. Không nhập ghi chú hoặc công thức khác vào vùng dự kiến được IMPORTRANGE mở rộng.

Nếu công thức báo lỗi, đừng chuyển ngay sang QUERY. Hãy kiểm tra kết nối và vùng nhập trước.

### 3.3. Kết hợp QUERY trên vùng nhập trung gian

Tại **02_Analysis!A1**, nhập:

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select A, B, C, D, E, F where F = 'PAID' order by B asc, E desc",
  1
)
~~~

Kết quả gồm bảy dòng PAID, theo ngày tăng dần và tiền giảm dần trong cùng ngày. Tổng PaidVND vẫn là **1.110.000 VND**.

Cách tách vùng có lợi:

- **01_Import** trả lời: dữ liệu từ nguồn đã vào chưa, có đủ cột và hàng không?
- **02_Analysis** trả lời: QUERY đã lọc và sắp xếp đúng chưa?
- **03_Dashboard** trả lời: KPI/biểu đồ có trình bày đúng kết quả không?

Nếu QUERY lỗi nhưng 01_Import vẫn có dữ liệu, hãy kiểm tra câu truy vấn. Nếu 01_Import lỗi, xử lý IMPORTRANGE trước.

## 4. Xử lý lỗi quyền truy cập và kết nối IMPORTRANGE

### 4.1. #REF! yêu cầu kết nối hai bảng tính

Dấu hiệu thường gặp:

- Ô công thức hiển thị **#REF!**.
- Thông báo cho biết cần kết nối hai bảng tính.
- Có nút **Allow access / Cho phép truy cập**.

Cách xử lý:

1. Mở đúng tệp đích BI_Report bằng tài khoản có quyền chỉnh sửa.
2. Xác nhận URL trong Config!B2 là tệp nguồn được chủ dữ liệu cung cấp.
3. Mở tệp nguồn bằng cùng tài khoản và xác minh có quyền xem.
4. Quay lại ô IMPORTRANGE trong BI_Report.
5. Chọn **Allow access** khi Google Sheets hiển thị yêu cầu.
6. Chờ dữ liệu nạp; kiểm tra tiêu đề, số dòng và tổng tiền.

Nút Allow access là thao tác cấp quyền kết nối giữa hai bảng tính. Nếu không có quyền xem nguồn, việc bấm nút hoặc sửa công thức không thể thay thế quyền truy cập hợp lệ.

### 4.2. #REF! do không có quyền xem nguồn

Nếu thông báo cho biết người dùng không có quyền truy cập nguồn:

- Kiểm tra đang đăng nhập đúng tài khoản Google.
- Xác minh nguồn có được chia sẻ với tài khoản đó hay không.
- Nếu nguồn nằm trong Shared Drive hoặc thư mục tổ chức, kiểm tra quyền và chính sách chia sẻ tương ứng.
- Yêu cầu chủ nguồn cấp quyền tối thiểu cần thiết, thường là quyền xem để đọc dữ liệu.
- Sau khi quyền được cấp, mở lại tệp đích và kiểm tra kết nối.

Không yêu cầu chủ nguồn bật chia sẻ công khai chỉ để công thức chạy. Chia sẻ theo đúng nhóm hoặc tài khoản được phép sẽ an toàn hơn.

### 4.3. Ý nghĩa bảo mật sau khi kết nối được cho phép

Khi kết nối IMPORTRANGE đã được cấp, **người chỉnh sửa tệp đích có thể dùng IMPORTRANGE để nhập các phần khác của tệp nguồn** trong phạm vi kết nối được Google Sheets cho phép. Vì vậy, trước khi cho phép một tệp đích kết nối tới nguồn có dữ liệu nhạy cảm, cần kiểm tra ai có quyền chỉnh sửa tệp đích.

Ví dụ: Sales_Source có cả bảng bán hàng và tab chứa thông tin chiết khấu nội bộ. Nếu BI_Report được chia sẻ quyền chỉnh sửa cho một nhóm rộng, những người đó có thể tạo thêm công thức nhập từ các vùng khác của nguồn sau khi kết nối được cấp. Hãy:

- Chỉ kết nối nguồn phù hợp với mục đích báo cáo.
- Dùng tệp nguồn đã lọc/ẩn danh nếu người nhận không cần dữ liệu chi tiết.
- Hạn chế editor của tệp đích.
- Bảo vệ vùng công thức và vùng cấu hình.
- Không xem tab ẩn là cơ chế bảo mật; ẩn tab không ngăn người có quyền truy cập dữ liệu khỏi việc nhập vùng khác.

### 4.4. Khi nguồn bị thu hồi quyền sau khi đã kết nối

Nếu chủ nguồn thu hồi quyền hoặc chính sách tổ chức thay đổi, công thức có thể bắt đầu trả lỗi dù trước đó chạy bình thường. Hãy:

1. Ghi nhận thời điểm và nội dung lỗi.
2. Xác nhận tệp nguồn còn tồn tại và ID có đúng không.
3. Kiểm tra quyền của tài khoản đang mở tệp đích.
4. Xác minh việc thu hồi là thay đổi có chủ ý hay sự cố chia sẻ.
5. Chỉ yêu cầu cấp lại quyền sau khi chủ dữ liệu xác nhận.
6. Ghi rõ báo cáo đang không thể cập nhật và mốc dữ liệu thành công cuối.

Không sao chép dữ liệu cũ sang một file mới để giả lập kết nối đã phục hồi. Nếu cần snapshot tạm thời, phải gắn nhãn **bản lưu gần nhất**, ngày bao phủ và trạng thái chưa cập nhật.

## 5. Sửa lỗi khi tệp hoặc tab nguồn đổi tên

### 5.1. Đổi tên tệp Google Sheets nhưng giữ nguyên ID

URL Google Sheets chứa một ID tệp. Nếu chủ nguồn chỉ đổi tên hiển thị từ **Sales_Source** thành **Sales_November_Final**, nhưng vẫn là cùng một tệp có cùng ID, công thức dùng URL/ID cũ thường tiếp tục hoạt động.

Không cần thay URL chỉ vì tên tệp hiển thị khác đi. Để xác minh:

1. So sánh ID trong URL nguồn mới với ID được lưu ở Config!B2.
2. Mở URL/ID đó và kiểm tra đúng nội dung nguồn.
3. Kiểm tra quyền xem của tài khoản.
4. Xác minh tab và phạm vi vẫn tồn tại.
5. Đối chiếu số dòng và tổng tiền.

### 5.2. Đổi tên tab nguồn

Nếu tab Raw_Sales được đổi tên thành Sales_2026, công thức:

~~~gs
=IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000")
~~~

có thể báo lỗi vì không còn tab Raw_Sales. Cần cập nhật range_string:

~~~gs
=IMPORTRANGE(Config!B2,"Sales_2026!A1:F5000")
~~~

Sau khi sửa, kiểm tra:

- Tab mới có đúng cấu trúc cột không?
- Header còn nằm ở hàng 1 không?
- Dữ liệu bắt đầu từ hàng 2 hay đã thay đổi?
- Phạm vi 5000 hàng có đủ không?
- Tổng số dòng và PaidVND có khớp không?

Không chỉ thay tên tab theo thông báo lỗi rồi kết luận hoàn tất. Chủ nguồn có thể đã đổi cấu trúc hoặc chuyển dữ liệu sang tab mới có ý nghĩa khác.

### 5.3. Tệp nguồn bị thay bằng bản sao cùng tên

Trường hợp này khác đổi tên tệp. Nếu Sales_Source cũ bị xóa hoặc không còn dùng, sau đó một tệp mới cũng đặt tên Sales_Source được tạo ra, tệp mới có **ID khác**. Công thức cũ vẫn tham chiếu ID cũ.

Cách xử lý:

1. Xin URL/ID của tệp mới từ chủ dữ liệu.
2. Xác minh tệp mới đúng chủ sở hữu, kỳ, schema và phiên bản.
3. Cập nhật Config!B2 hoặc công thức IMPORTRANGE theo quy trình.
4. Cấp lại quyền kết nối nếu Google Sheets yêu cầu.
5. Kiểm tra vùng nhập và QUERY.
6. Đối soát tổng trước khi thay bản báo cáo chính thức.

Tên tệp giống nhau không chứng minh hai tệp có cùng nội dung, cùng quyền hoặc cùng lịch sử.

### 5.4. Di chuyển tệp sang thư mục khác

Di chuyển một Google Sheets thường không làm đổi ID. Tuy nhiên, quyền kế thừa từ thư mục cũ có thể khác thư mục mới. Nếu sau khi di chuyển công thức báo mất quyền, hãy kiểm tra:

- Quyền trực tiếp trên tệp.
- Quyền kế thừa từ thư mục/Shared Drive.
- Chính sách chia sẻ của tổ chức.
- Tài khoản người đang chạy báo cáo.

Không tạo liên kết công khai để khắc phục một thay đổi quyền thư mục nếu nguồn chứa dữ liệu nội bộ.

## 6. Sửa lỗi tên vùng, phạm vi và cấu trúc cột

### 6.1. Không tìm thấy tab hoặc vùng

Một số nguyên nhân:

- Tên tab viết sai dấu gạch dưới hoặc khoảng trắng.
- Tab bị đổi tên hoặc xóa.
- Chuỗi range_string thiếu dấu nháy đơn khi tên tab có khoảng trắng/ký tự đặc biệt.
- Vùng tham chiếu không đúng hoặc vượt quá cấu trúc nguồn.
- Công thức dùng tên tab mới nhưng chưa được cấp quyền.

Ví dụ tab tên **Sales November**, chuỗi vùng nên đặt tên tab trong dấu nháy đơn:

~~~gs
=IMPORTRANGE(Config!B2,"'Sales November'!A1:F5000")
~~~

Dấu nháy đơn ở đây thuộc chuỗi range_string, không phải dấu nháy bao quanh công thức.

### 6.2. Phạm vi bị giới hạn quá ngắn

Nếu công thức nhập:

~~~gs
=IMPORTRANGE(Config!B2,"Raw_Sales!A1:F8")
~~~

thì khi nguồn thêm dòng 9, dòng đó nằm ngoài phạm vi nhập. Công thức vẫn có thể chạy và không báo lỗi, nhưng bảng phân tích thiếu dữ liệu.

Có thể mở rộng thành:

~~~gs
=IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000")
~~~

hoặc một vùng rộng phù hợp với quy mô. Phải cân nhắc hiệu năng và theo dõi số dòng. Nếu dùng toàn cột A:F, lượng dữ liệu phải nhập có thể lớn, làm chậm tính toán; nếu dùng giới hạn 5000, cần cảnh báo khi nguồn vượt giới hạn.

Một phép kiểm tra đơn giản là so sánh **số dòng nguồn đã xác nhận** với **số dòng nhập thực tế**. Không dùng số dòng hiện tại của kết quả QUERY để suy ra số dòng nguồn đầy đủ, vì QUERY có thể loại nhiều trạng thái hoặc kỳ.

### 6.3. Cột bị đổi thứ tự làm QUERY trả nhầm dữ liệu

QUERY trên mảng IMPORTRANGE thường dùng Col1, Col2... theo **vị trí cột**. Giả sử nguồn thay thứ tự từ:

~~~text
SaleID | BusinessDate | StoreID | Category | AmountVND | Status
~~~

thành:

~~~text
SaleID | StoreID | BusinessDate | Category | Status | AmountVND
~~~

Câu QUERY cũ:

~~~gs
=QUERY(
  IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000"),
  "select Col1, Col2, Col3, Col4, Col5, Col6 where Col6 = 'PAID'",
  1
)
~~~

giờ lọc Col6 theo PAID nhưng Col6 là AmountVND; không còn đúng logic. Có thể trả kết quả rỗng hoặc sai mà không nhất thiết báo lỗi.

Khi schema đổi:

1. Kiểm tra header thực tế sau IMPORTRANGE.
2. Lập mapping tên trường sang cột mới.
3. Sửa cả SELECT, WHERE, ORDER BY và GROUP BY.
4. Kiểm tra kiểu dữ liệu từng cột.
5. Đối soát các dòng và tổng trước khi phát hành.

Không chỉ sửa điều kiện WHERE; mọi ColN liên quan phải được rà soát.

### 6.4. Dùng header count đúng

QUERY có tham số headers. Trong vùng A1:F5000 có một hàng tiêu đề, dùng:

~~~gs
=QUERY('01_Import'!A:F,"select A, B, C, D, E, F where F = 'PAID'",1)
~~~

Nếu nhập vùng bắt đầu ở hàng 2, không có tiêu đề, headers có thể là 0:

~~~gs
=QUERY('01_Import'!A2:F,"select A, B, C, D, E, F where F = 'PAID'",0)
~~~

Nếu headers sai, QUERY có thể coi một dòng dữ liệu là tiêu đề hoặc coi tiêu đề như dữ liệu. Hãy xác nhận hàng đầu của vùng thực sự chứa gì.

## 7. Viết QUERY đúng điều kiện và đúng kiểu dữ liệu

### 7.1. Lọc giao dịch PAID theo ngày

Giả sử trong **02_Analysis**:

- B2 là ngày bắt đầu, ví dụ 01/11/2026.
- C2 là ngày kết thúc bao gồm, ví dụ 05/11/2026.

Công thức:

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select A, B, C, D, E, F where F = 'PAID' and B >= date '"&TEXT($B$2,"yyyy-mm-dd")&"' and B < date '"&TEXT($C$2+1,"yyyy-mm-dd")&"' order by B asc, E desc",
  1
)
~~~

Câu lệnh truy vấn:

- Chọn sáu trường A–F.
- Giữ Status bằng PAID.
- Giữ ngày từ B2 đến trước ngày kế tiếp của C2.
- Sắp xếp BusinessDate tăng dần, AmountVND giảm dần trong cùng ngày.
- Dùng một hàng tiêu đề.

Với B2 = 01/11 và C2 = 05/11, kết quả có **7 dòng, 1.110.000 VND**. Khoảng ngày dạng **[ngày đầu, ngày cuối + 1)** giúp lấy trọn ngày kết thúc khi cột ngày có cả thời gian, miễn là timestamp đã được chuẩn hóa về múi giờ nghiệp vụ.

### 7.2. Lọc thêm chi nhánh bằng tham số

Giả sử B3 là mã chi nhánh hoặc chữ **Tất cả**. Có thể thêm điều kiện tùy chọn:

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select A, B, C, D, E, F where F = 'PAID' and B >= date '"&TEXT($B$2,"yyyy-mm-dd")&"' and B < date '"&TEXT($C$2+1,"yyyy-mm-dd")&"'"&IF($B$3="Tất cả",""," and C = '"&$B$3&"'")&" order by B asc, E desc",
  1
)
~~~

Khi B3 = Tất cả, công thức không thêm điều kiện chi nhánh. Khi B3 = CN02, thêm điều kiện C = CN02.

Nên tạo dropdown cho B3 lấy từ danh mục StoreID đã được kiểm soát. Điều này giảm lỗi gõ mã và tránh người dùng nhập chuỗi không đúng cú pháp QUERY. Nếu trường văn bản có thể chứa dấu nháy đơn, cần xử lý/escape giá trị trước khi ghép vào query string; tốt nhất dùng mã chuẩn từ danh mục, không nhận văn bản tự do.

### 7.3. Tổng doanh thu theo chi nhánh

Để tổng hợp doanh thu PAID theo StoreID:

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select C, sum(E) where F = 'PAID' group by C order by sum(E) desc label sum(E) 'Doanh thu PAID'",
  1
)
~~~

Kết quả:

| StoreID | Doanh thu PAID |
|---|---:|
| CN02 | **450.000 VND** |
| CN03 | **360.000 VND** |
| CN01 | **300.000 VND** |
| **Tổng** | **1.110.000 VND** |

QUERY không nhất thiết tự tạo dòng Grand Total theo cách người dùng mong muốn cho mọi câu lệnh. Có thể tính tổng kiểm soát riêng bằng SUM trên vùng kết quả hoặc SUMIFS trên dữ liệu nhập; đừng cộng lại hàng tổng nếu QUERY đã có tổng trong output.

### 7.4. Tổng theo nhóm hàng

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select D, sum(E) where F = 'PAID' group by D order by D label sum(E) 'PaidVND'",
  1
)
~~~

Kết quả:

| Category | PaidVND |
|---|---:|
| Gia dụng | **450.000** |
| Phụ kiện | **320.000** |
| Thời trang | **340.000** |
| **Tổng** | **1.110.000** |

Tổng theo chi nhánh và tổng theo nhóm phải bằng nhau nếu cùng nguồn, cùng kỳ và cùng điều kiện Status.

### 7.5. Xử lý truy vấn không có kết quả

Nếu người dùng chọn một kỳ chưa có giao dịch, QUERY có thể trả **#N/A** vì kết quả truy vấn rỗng. Dùng IFNA để trình bày:

~~~gs
=IFNA(
  QUERY(
    '01_Import'!A:F,
    "select A, B, C, D, E, F where F = 'PAID' and C = 'CN99'",
    1
  ),
  "Không có giao dịch phù hợp"
)
~~~

IFNA xử lý trường hợp QUERY hoàn tất nhưng không có hàng phù hợp. Không bọc toàn bộ công thức bằng IFERROR để biến mọi lỗi cú pháp, lỗi tham chiếu hoặc lỗi kết nối thành một ô trống. Lỗi kết nối cần được nhìn thấy và xử lý riêng.

### 7.6. Cẩn thận với cột có kiểu dữ liệu hỗn hợp

QUERY suy luận kiểu dữ liệu của mỗi cột. Nếu một cột chủ yếu là số nhưng có một số giá trị văn bản, kiểu chiếm đa số có thể được dùng; các giá trị thuộc kiểu thiểu số có thể bị coi như null trong kết quả truy vấn.

Ví dụ cột AmountVND có bảy số nhưng một dòng chứa văn bản **"chưa xác định"**. QUERY có thể không xử lý dòng văn bản như một số tiền bình thường. Cách đúng là chuẩn hóa kiểu dữ liệu ở nguồn, tách cột lỗi/ngoại lệ và giữ lại dòng để điều tra.

Không dùng VALUE hoặc TO_TEXT một cách mù quáng trong QUERY để che dữ liệu không đồng nhất. Phải xác định quy tắc nhập liệu và cách xử lý lỗi trước khi công bố tổng tiền.

### 7.7. Cú pháp và dấu phân cách

Các công thức ví dụ dùng dấu phẩy giữa đối số. Tùy locale của bảng tính, Google Sheets có thể yêu cầu dấu chấm phẩy. Câu truy vấn bên trong chuỗi vẫn dùng cú pháp QUERY; dấu phân cách đối số của công thức bên ngoài không phải dấu phân cách trường trong câu query.

Khi gặp lỗi phân tích cú pháp:

- Kiểm tra dấu ngoặc kép bao quanh query string.
- Kiểm tra dấu nháy đơn quanh giá trị văn bản như PAID.
- Kiểm tra tên trường/cột.
- Kiểm tra dấu phẩy và từ khóa WHERE, GROUP BY, ORDER BY.
- Kiểm tra ngày có dùng cú pháp date 'yyyy-mm-dd' và trường nguồn có phải Date.
- Kiểm tra số hàng tiêu đề.

Thử truy vấn đơn giản trước, ví dụ select A, B limit 5, sau đó thêm WHERE, GROUP BY và ORDER BY từng bước.

## 8. Phân biệt lỗi kết nối với dữ liệu chưa cập nhật

Một trong những lỗi khó phát hiện nhất là công thức **không báo lỗi nhưng đang hiển thị dữ liệu cũ**. Người vận hành cần xác minh ít nhất ba yếu tố: đúng tệp/ID, đúng phạm vi dữ liệu và đúng mốc bao phủ.

### 8.1. Bảng điều khiển nguồn

Trong tệp nguồn, tạo tab **Source_Control** có cấu trúc gợi ý:

| Field | Giá trị ví dụ |
|---|---|
| SourceName | POS Campaign Sales |
| SourceBatchID | POS-20261105-01 |
| SourceFileVersion | 1.0 |
| SourceCoveredFrom | 01/11/2026 |
| SourceCoveredThrough | 05/11/2026 |
| SourceRowCount | 8 |
| SourcePaidCount | 7 |
| SourcePaidVND | 1.110.000 |
| SourceUpdatedAt | 06/11/2026 07:30 +07:00 |
| BusinessTimezone | Asia/Ho_Chi_Minh |

Các giá trị là **dữ liệu mẫu giả định**. Khi triển khai, SourceCoveredThrough phải được chủ nguồn xác nhận đủ dữ liệu đến thời điểm đó; SourceUpdatedAt là thời điểm hệ thống nguồn tạo/cập nhật snapshot, không tự động là thời điểm đầy đủ dữ liệu.

Có thể nhập vùng kiểm soát vào tệp đích ở **01_Import!H1**:

~~~gs
=IMPORTRANGE(Config!B2,"Source_Control!A1:B11")
~~~

Như vậy người vận hành có thể xem cả dữ liệu và metadata của cùng tệp nguồn. Nếu tệp nguồn chưa có Source_Control, cần thỏa thuận cách lấy watermark/manifest từ hệ thống gốc; không tự tạo timestamp bằng NOW() ở tệp đích rồi gọi đó là mốc nguồn.

### 8.2. Ba thời điểm không được đánh đồng

| Mốc | Ý nghĩa |
|---|---|
| **SourceUpdatedAt** | Snapshot hoặc nguồn được cập nhật lúc nào |
| **SourceCoveredThrough** | Dữ liệu được xác nhận đầy đủ đến ngày/giờ nghiệp vụ nào |
| **DestinationCheckedAt** | Người vận hành kiểm tra bảng tính đích lúc nào |

Có thể thêm **ImportObservedAt** hoặc log chạy để ghi nhận lúc dữ liệu được quan sát sau khi nhập, nếu hệ thống có bằng chứng. Không suy ra **SourceCoveredThrough** từ thời gian hiện tại, ngày lớn nhất trong bảng hoặc thời điểm mở tệp.

Ví dụ: tệp nguồn được cập nhật lúc 07:30 nhưng chỉ xác nhận đủ giao dịch đến hết ngày 04/11; báo cáo cần hết ngày 05/11. Công thức nhập đã chạy sau 07:30 vẫn chưa đủ điều kiện công bố kỳ 01–05/11.

### 8.3. Kiểm tra tổng kiểm soát giữa nguồn và đích

Đối chiếu các trường:

- SourceRowCount = **8**.
- SourcePaidCount = **7**.
- SourcePaidVND = **1.110.000**.
- Vùng nhập 01_Import có **8 dòng dữ liệu** và đúng sáu cột.
- QUERY PAID trả **7 dòng**.
- Tổng PaidVND từ QUERY hoặc SUMIFS trên vùng nhập = **1.110.000**.

Nếu số dòng nhập chỉ có 7 nhưng SourceRowCount = 8, có thể vùng IMPORTRANGE quá ngắn, nguồn chưa đồng bộ hoặc một dòng bị thiếu. Nếu dòng đủ nhưng QUERY chỉ trả 6, hãy kiểm tra Status, kiểu dữ liệu và điều kiện ngày.

### 8.4. Nguồn không cập nhật có phải lúc nào cũng là lỗi?

Không. Nếu báo cáo là snapshot của kỳ đã chốt, nguồn ngừng thay đổi có thể là đúng thiết kế. Điều cần biết:

- Kỳ báo cáo nào được bao phủ?
- Nguồn đã được chốt chưa?
- Có giao dịch đến muộn hoặc điều chỉnh hồi tố không?
- Lịch làm mới theo giờ, ngày hay theo lần đóng kỳ?
- Ai chịu trách nhiệm xác nhận snapshot?

Báo cáo lịch sử không cần thay đổi liên tục, nhưng phải giữ version và mốc bao phủ. Dashboard vận hành trong ngày cần SLA khác với báo cáo tháng đã khóa sổ.

### 8.5. Trễ cập nhật do phụ thuộc nhiều lớp

Nếu nguồn được cập nhật nhưng tệp đích chưa đổi, kiểm tra theo chuỗi:

1. Dữ liệu đã được ghi vào đúng tab nguồn chưa?
2. Source_Control có cập nhật batch/coverage không?
3. IMPORTRANGE đã hiển thị dữ liệu mới chưa?
4. QUERY có đang đọc đúng vùng nhập không?
5. Biểu đồ có tham chiếu vùng kết quả hiện tại không?
6. Bộ lọc kỳ/trạng thái có loại dòng mới không?


IMPORTRANGE là kết nối bảng tính, không phải cam kết truyền dữ liệu tức thời. Tránh thiết kế nhiều tầng IMPORTRANGE nối tiếp; độ trễ và số lần tính toán có thể tăng. Khi cần vận hành ổn định, nhập một lần vào vùng staging rồi dùng QUERY nội bộ trên vùng đó.

## 9. Bảng chẩn đoán nhanh theo triệu chứng

Không sửa ngẫu nhiên nhiều phần cùng lúc. Hãy xác định lỗi nằm ở **địa chỉ nguồn, quyền, range_string, dữ liệu nhập, QUERY hay mốc cập nhật**.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra | Hướng xử lý |
|---|---|---|---|
| **#REF! – cần kết nối bảng tính** | Kết nối chưa được cho phép | Mở công thức IMPORTRANGE và xem thông báo | Chọn Allow access khi có quyền hợp lệ |
| **#REF! – không có quyền** | Tài khoản mất quyền xem nguồn hoặc policy chặn | Mở URL nguồn bằng đúng tài khoản | Nhờ chủ nguồn cấp quyền phù hợp |
| **#REF! – không tìm thấy vùng/tab** | Tab đổi tên, bị xóa hoặc range_string sai | Kiểm tra tên tab và phạm vi thực tế | Sửa chuỗi tab!range sau khi xác nhận schema |
| **#N/A – không có kết quả** | QUERY/FILTER không tìm thấy dòng thỏa điều kiện | Chạy truy vấn rộng hơn, bỏ từng điều kiện | Sửa điều kiện hoặc hiển thị trạng thái không có dữ liệu bằng IFNA |
| **Lỗi phân tích QUERY** | Sai cú pháp, tên cột, dấu nháy, kiểu ngày hoặc headers | Thử select đơn giản, thêm điều kiện từng bước | Sửa query string và tham số headers |
| **QUERY trả ít dòng hơn nguồn** | WHERE lọc quá mức, kiểu dữ liệu không đồng nhất, nguồn thiếu | So header, số dòng, trạng thái và kiểu cột | Chuẩn hóa nguồn, kiểm tra từng điều kiện |
| **QUERY trả đúng số dòng nhưng sai tổng** | Nhầm cột tiền, cột đổi vị trí, dòng bị nhân ở bước khác | Đối chiếu SaleID và sum theo nhóm | Cập nhật mapping cột, loại trừ duplicate đúng quy tắc |
| **Không có lỗi nhưng số liệu cũ** | Nguồn cũ, vùng nhập chưa cập nhật, tệp đích chưa quan sát được dữ liệu mới | Kiểm tra batch ID, coverage, tổng kiểm soát | Làm mới đúng nguồn và ghi mốc thành công |
| **Dòng mới không xuất hiện** | Range giới hạn, dòng nằm ngoài tab/range, Status không khớp | Kiểm tra dòng mới ở nguồn và phạm vi nhập | Mở rộng range hoặc sửa điều kiện |
| **Công thức chạy chậm** | Import quá nhiều cột/dòng, nhiều IMPORTRANGE lặp, nhiều tầng kết nối | Kiểm tra kích thước range và số công thức import | Thu hẹp vùng, nhập một lần vào staging, tổng hợp gần nguồn |
| **Người khác thấy #REF!** | Họ không có quyền nguồn, kết nối chưa được cấp hoặc tài khoản khác | Kiểm tra tài khoản và chia sẻ hai tệp | Cấp quyền đúng đối tượng, xác minh kết nối |
| **Biểu đồ không đổi dù QUERY đổi** | Chart range cố định hoặc đang tham chiếu vùng khác | Kiểm tra data range và ô neo của QUERY | Sửa vùng biểu đồ, thử thêm dòng mới |

### 9.1. Cách cô lập lỗi theo từng lớp

**Bước A — Kiểm tra URL/ID và quyền.** Mở trực tiếp URL trong Config!B2 bằng tài khoản đang dùng. Nếu không mở được nguồn, chưa cần điều tra QUERY.

**Bước B — Kiểm tra range_string.** Thử nhập một phạm vi nhỏ, ví dụ tiêu đề và hai dòng đầu. Nếu lỗi, kiểm tra tên tab, dấu nháy và địa chỉ vùng.

~~~gs
=IMPORTRANGE(Config!B2,"Raw_Sales!A1:F3")
~~~

**Bước C — Kiểm tra vùng staging.** Khi dữ liệu đã nhập, so sánh header, số dòng, khóa và kiểu cột với nguồn.

**Bước D — Thử QUERY tối thiểu.**

~~~gs
=QUERY('01_Import'!A:F,"select A, B limit 5",1)
~~~

Nếu truy vấn tối thiểu chạy, thêm điều kiện PAID, ngày, chi nhánh, GROUP BY và ORDER BY lần lượt.

**Bước E — Đối soát kết quả.** Kiểm tra 7 dòng PAID và 1.110.000 VND, sau đó mới xem biểu đồ hoặc KPI.

### 9.2. Không dùng IFERROR để che lỗi kết nối

Công thức:

~~~gs
=IFERROR(
  QUERY(
    IMPORTRANGE(Config!B2,"Raw_Sales!A1:F5000"),
    "select Col1, Col2, Col5 where Col6 = 'PAID'",
    1
  ),
  "Không có dữ liệu"
)
~~~

có thể biến cả lỗi kết nối, quyền hoặc cú pháp thành câu **Không có dữ liệu**. Người xem sẽ không phân biệt được nguồn thực sự không có giao dịch hay công thức không đọc được nguồn.

Chỉ dùng **IFNA** khi muốn xử lý trường hợp truy vấn hoàn tất nhưng kết quả rỗng. Các lỗi #REF!, lỗi phân tích cú pháp hoặc lỗi kết nối phải được hiển thị và điều tra riêng.

## 10. Cộng tác an toàn giữa tệp nguồn và tệp đích

### 10.1. Chia sẻ theo vai trò

| Vai trò | Tệp nguồn | Tệp đích |
|---|---|---|
| Chủ dữ liệu | Quản lý schema, dữ liệu và quyền | Có thể xem kết quả |
| Người nhập dữ liệu | Sửa vùng nguồn theo quy trình | Không nhất thiết có quyền sửa công thức |
| BI analyst | Xem nguồn; đề nghị thay đổi schema qua chủ nguồn | Sửa công thức, QUERY và dashboard |
| Người xem báo cáo | Chỉ xem nếu được phép | Xem kết quả đã công bố |
| Người cộng tác bên ngoài | Quyền tối thiểu theo nhu cầu | Chỉ được chia sẻ bản phù hợp |

Không cấp quyền Editor cho mọi người chỉ để họ xem biểu đồ. Tệp đích có thể chứa công thức và kết nối tới vùng dữ liệu mà người nhận không cần được phép truy cập.

### 10.2. Bảo vệ vùng nhập và vùng công thức

Trong BI_Report:

- Bảo vệ vùng công thức IMPORTRANGE tại 01_Import.
- Hạn chế sửa Config!B2/B3/B4 cho người có trách nhiệm quản lý nguồn.
- Bảo vệ vùng QUERY tại 02_Analysis.
- Chỉ mở vùng tham số chọn kỳ/chi nhánh cho người dùng dashboard.
- Ghi chú rõ vùng nào là dữ liệu nhập, vùng nào là kết quả công thức.

Protected ranges giúp giảm sửa nhầm, nhưng không phải cơ chế bảo mật tuyệt đối cho dữ liệu. Người có quyền đủ cao hoặc quyền chỉnh sửa vẫn có thể thay đổi cấu trúc; cần quản lý quyền chia sẻ ở cấp tệp và tài khoản.

### 10.3. Quản lý thay đổi schema

Chủ nguồn nên thông báo trước khi:

- Đổi tên tab.
- Đổi tên hoặc thứ tự cột.
- Chèn hàng tiêu đề phụ.
- Thay định dạng ngày hoặc kiểu tiền.
- Chuyển tệp sang vị trí có chính sách quyền khác.
- Tạo bản sao mới hoặc thay tệp nguồn.
- Thay định nghĩa Status hoặc grain dữ liệu.

BI analyst cần duy trì **hợp đồng dữ liệu** tối thiểu: tên tab, tên cột, kiểu, khóa, trạng thái hợp lệ, kỳ và người sở hữu. Nếu schema thay đổi, kiểm tra QUERY và dashboard trên bản thử trước khi áp dụng.

### 10.4. Lịch sử phiên bản và bình luận

Google Sheets hỗ trợ lịch sử phiên bản và khả năng xem ai đã sửa nội dung trong những điều kiện phù hợp. Khi có lỗi:

1. Xem lịch sử phiên bản để xác định thay đổi gần nhất.
2. Tìm thời điểm đổi tên tab, đổi cấu trúc, sửa quyền hoặc thay công thức.
3. Dùng bình luận/ghi chú để gắn người chịu trách nhiệm và lý do.
4. Nếu khôi phục phiên bản, kiểm tra xem dữ liệu mới hợp lệ có bị mất không.
5. Lưu một bản phát hành có mã version sau khi đối soát.

Không khôi phục toàn bộ tệp chỉ vì một công thức lỗi nếu việc đó có thể ghi đè dữ liệu mới của người khác. Khôi phục cần có phạm vi và người phê duyệt.

### 10.5. Tài liệu hóa nguồn trong dashboard

Trên Dashboard nên có các trường:

| Trường | Ví dụ |
|---|---|
| SourceSpreadsheet | Sales_Source |
| SourceTab | Raw_Sales |
| SourceBatchID | POS-20261105-01 |
| ReportPeriod | 01–05/11/2026 |
| SourceCoveredThrough | Hết ngày 05/11/2026, nếu được xác nhận |
| LastSuccessfulImport | Lấy từ log/metadata thực tế |
| KPIStatus | PASS / PROVISIONAL / BLOCK |
| Owner | Nhóm quản trị nguồn |
| ReportVersion | v1.0 |

Các giá trị chỉ là ví dụ. Không dùng NOW() ở Dashboard để tự tạo LastSuccessfulImport; thời điểm hiển thị phải đến từ một log hoặc cơ chế xác nhận thực tế.

## 11. Quy trình khôi phục từ lỗi đến phát hành

### Bước 1 — Ghi nhận lỗi

Ghi lại:

- Tệp nguồn và ID/URL đang dùng.
- Tab và range_string.
- Công thức IMPORTRANGE và QUERY.
- Tài khoản đang truy cập.
- Thông báo lỗi nguyên văn.
- Lần cuối dữ liệu được xác nhận đúng.
- KPI và người dùng bị ảnh hưởng.

### Bước 2 — Xác minh nguồn được phép sử dụng

Liên hệ chủ dữ liệu hoặc kiểm tra hồ sơ nguồn để xác nhận:

- Tệp/ID chính xác.
- Tab nguồn và schema hiện hành.
- Quyền truy cập hợp lệ.
- Phiên bản dữ liệu và kỳ bao phủ.
- Nguồn có thay thế hoặc được chuyển vị trí hay không.

### Bước 3 — Khôi phục IMPORTRANGE

- Cập nhật URL/ID nếu nguồn thực sự được thay bằng tệp khác.
- Cập nhật tên tab/range_string nếu tab đã đổi.
- Xin quyền xem hoặc kết nối lại nếu quyền bị thu hồi.
- Kiểm tra vùng staging có header và số dòng đúng.

### Bước 4 — Khôi phục QUERY

- Xác nhận cột A–F đúng thứ tự và kiểu dữ liệu.
- Chọn đúng headers.
- Thử query đơn giản.
- Thêm WHERE theo Status và ngày.
- Thêm ORDER BY hoặc GROUP BY sau khi lọc đã đúng.
- Đối chiếu kết quả với tổng kiểm soát.

### Bước 5 — Kiểm tra dữ liệu mới

So sánh Source_Control với vùng nhập:

- SourceRowCount.
- SourcePaidCount.
- SourcePaidVND.
- SourceCoveredThrough.
- SourceBatchID/SourceFileVersion.

Nếu metadata không khớp, đánh dấu **UNVERIFIED** hoặc **STALE**, chưa gắn nhãn PASS.

### Bước 6 — Kiểm tra dashboard

- KPI dùng đúng vùng QUERY.
- Biểu đồ bao gồm đủ dòng và danh mục.
- Bộ lọc kỳ/chi nhánh có tác dụng đúng.
- Không có dữ liệu cũ còn sót ở một visual khác.
- Đơn vị, timezone và kỳ hiển thị chính xác.

### Bước 7 — Phát hành có phiên bản

Nếu số đã công bố thay đổi do sửa nguồn hoặc điều kiện, phát hành version mới, ghi lý do và phạm vi ảnh hưởng. Không âm thầm sửa số trên một báo cáo đã gửi mà không lưu lịch sử.

## 12. Tiêu chí PASS, PROVISIONAL và BLOCK

| Trạng thái | Điều kiện | Cách hiển thị |
|---|---|---|
| **PASS** | Đúng tệp/ID, đúng tab/range, quyền hợp lệ, đủ kỳ, QUERY đúng, tổng đối soát | Có thể phát hành theo quy trình |
| **PROVISIONAL** | Kết nối hoạt động nhưng một nguồn chưa xác nhận đủ kỳ hoặc còn chậm trong giới hạn được cho phép | Gắn nhãn sơ bộ, mốc coverage và giá trị chưa xác minh |
| **BLOCK** | Mất quyền, sai nguồn, sai schema, không đối soát, hoặc KPI trọng yếu có thể sai | Không công bố như số chính thức; xử lý trước |

Không được đặt PASS chỉ vì ô IMPORTRANGE không còn #REF!. Một kết nối thành công nhưng trỏ sai tệp hoặc có dữ liệu cũ vẫn không đạt.

## 13. Bài tập thực hành

Dùng bộ dữ liệu ở mục 2. Các bài dưới đây độc lập, trừ khi đề bài nói rõ đang xét một tình huống lỗi cụ thể.

### Bài 1 — Phân biệt tệp, ID, tab và phạm vi

Một người vận hành:

1. Đổi tên tệp Sales_Source thành Sales_Final nhưng giữ nguyên tệp.
2. Đổi tên tab Raw_Sales thành Sales_2026.
3. Xóa tệp nguồn cũ và tạo bản sao mới cũng tên Sales_Final.
4. Thêm dữ liệu vào hàng 5001 trong khi range_string chỉ nhập A1:F5000.

Với từng thay đổi, hãy cho biết phần nào của IMPORTRANGE cần kiểm tra và vì sao.

### Bài 2 — Cấp quyền kết nối

Một công thức IMPORTRANGE trả #REF! và nút Allow access không xuất hiện.

1. Nêu các nguyên nhân có thể.
2. Kiểm tra tài khoản và quyền nào trước?
3. Khi nào chủ nguồn cần chia sẻ quyền xem?
4. Vì sao không nên yêu cầu chia sẻ công khai?
5. Khi đã kết nối, rủi ro nào xuất hiện nếu nhiều người có quyền Editor ở tệp đích?

### Bài 3 — Viết QUERY theo kỳ và trạng thái

Trong 01_Import, dữ liệu có tiêu đề ở hàng 1 và cột:

A SaleID, B BusinessDate, C StoreID, D Category, E AmountVND, F Status.

1. Viết QUERY lấy các giao dịch PAID từ 01/11 đến hết 05/11/2026.
2. Sắp xếp theo ngày tăng dần, số tiền giảm dần trong cùng ngày.
3. Chọn đúng số hàng tiêu đề.
4. Kết quả có bao nhiêu dòng và tổng PaidVND là bao nhiêu?

### Bài 4 — Chẩn đoán đổi tên tab và đổi tên tệp

Công thức dùng URL/ID cũ và range_string Raw_Sales!A1:F5000. Chủ nguồn nói đã đổi tên tệp và tab.

1. Nếu chỉ đổi tên tệp, ID không đổi, cần sửa URL không?
2. Nếu đổi tên tab thành Sales_2026, cần sửa phần nào?
3. Nếu thay bằng bản sao có ID mới, cần xác minh những gì trước khi cập nhật Config!B2?
4. Vì sao không nên chỉ tìm tệp có tên gần giống nhất trong Drive?

### Bài 5 — Dữ liệu cũ nhưng công thức không lỗi

Tệp nguồn hiển thị SourceCoveredThrough = 04/11/2026; báo cáo yêu cầu đủ dữ liệu đến hết 05/11/2026. Query refresh được quan sát vào sáng 06/11.

1. Báo cáo có đủ điều kiện PASS không?
2. Vì sao thời điểm refresh mới hơn không chứng minh coverage đủ?
3. Cần hỏi chủ nguồn hoặc kiểm tra trường nào?
4. Nên gắn trạng thái gì nếu dữ liệu vẫn dùng được cho xem sơ bộ nhưng chưa đủ kỳ?

### Bài 6 — Kiểm tra schema và QUERY

Nguồn thay thứ tự cột, chuyển Status từ Col6 sang Col5, AmountVND từ Col5 sang Col6.

1. Vì sao câu QUERY cũ lọc Col6 = 'PAID' không còn đúng?
2. Viết lại SELECT và WHERE theo thứ tự cột mới.
3. Nêu thêm hai điểm phải kiểm tra ngoài WHERE.
4. Nếu cột AmountVND có cả số và chữ, rủi ro khi QUERY là gì?

### Bài 7 — Đối soát theo nhiều chiều

1. Tính tổng PaidVND theo CN01, CN02, CN03.
2. Tính tổng theo ngày 01–05/11.
3. Tổng theo chi nhánh và tổng theo ngày có bằng nhau không?
4. Nếu QUERY trả đủ 7 dòng nhưng tổng chỉ 1.030.000 VND, cần kiểm tra gì?

### Bài 8 — Quyền và cộng tác

Một BI_Report có 20 editor, kết nối tới Sales_Source có cả dữ liệu bán và một tab thông tin chiết khấu nhạy cảm.

1. Rủi ro của kết nối IMPORTRANGE đã được cấp là gì?
2. Đề xuất cách giảm phạm vi dữ liệu có thể bị nhập.
3. Nêu cách phân vai chủ nguồn, BI analyst và người xem.
4. Protected ranges có thay thế được quyền chia sẻ cấp tệp không?

## 14. Gợi ý tự đối chiếu

### Bài 1

- Đổi tên tệp nhưng giữ nguyên ID: URL/ID thường vẫn trỏ đúng tệp; xác minh quyền và nội dung.
- Đổi tên tab: sửa range_string từ Raw_Sales sang Sales_2026.
- Tạo bản sao mới: ID khác, cập nhật URL/ID sau khi xác minh chủ nguồn, kỳ, schema và quyền.
- Dòng 5001 nằm ngoài vùng A1:F5000; mở rộng phạm vi hoặc có cơ chế kiểm soát giới hạn hàng.

### Bài 2

Có thể người dùng đang đăng nhập tài khoản sai, chưa có quyền xem nguồn, nguồn thuộc Shared Drive có chính sách khác, kết nối chưa được cấp hoặc tổ chức chặn chia sẻ. Kiểm tra mở trực tiếp URL nguồn bằng đúng tài khoản, sau đó xác minh quyền xem và quyền chỉnh sửa tệp đích để cấp kết nối. Không chia sẻ công khai nếu dữ liệu nội bộ. Editor của tệp đích có thể dùng kết nối đã được cấp để nhập những vùng khác của nguồn; cần giới hạn editor và nguồn dữ liệu.

### Bài 3

Công thức:

~~~gs
=QUERY(
  '01_Import'!A:F,
  "select A, B, C, D, E, F where F = 'PAID' and B >= date '2026-11-01' and B < date '2026-11-06' order by B asc, E desc",
  1
)
~~~

Kết quả **7 dòng**, tổng **1.110.000 VND**. Ngày cuối dùng 06/11 loại trừ để bao gồm toàn bộ ngày 05/11.

### Bài 4

Chỉ đổi tên tệp giữ ID thì thường không cần sửa URL. Đổi tên tab cần sửa range_string. Bản sao mới cần ID mới, xác minh chủ sở hữu, nguồn có thẩm quyền, kỳ bao phủ, cấu trúc cột, quyền và tổng kiểm soát. Tên gần giống không chứng minh đúng phiên bản hoặc đúng chiến dịch.

### Bài 5

Không đạt PASS vì coverage mới tới 04/11 trong khi kỳ yêu cầu tới 05/11. Refresh lúc 06/11 chỉ là thời điểm tệp đích quan sát/nạp dữ liệu, không chứng minh nguồn có đủ dữ liệu nghiệp vụ. Kiểm tra SourceCoveredThrough, SourceBatchID, SourceRowCount, SourcePaidCount, SourcePaidVND và xác nhận đóng kỳ. Có thể là **PROVISIONAL** nếu chính sách cho phép xem sơ bộ, phải ghi rõ thiếu ngày 05/11.

### Bài 6

Sau đổi thứ tự, Col5 là Status và Col6 là AmountVND. Query phải dùng **WHERE Col5 = 'PAID'** và SELECT các cột theo mapping mới. Kiểm tra SELECT, ORDER BY, GROUP BY, kiểu dữ liệu, header count và mọi biểu đồ phụ thuộc. Cột tiền có kiểu hỗn hợp có thể làm giá trị thiểu số bị QUERY coi như null; chuẩn hóa trước khi tính tổng.

### Bài 7

- CN01 = **300.000 VND**.
- CN02 = **450.000 VND**.
- CN03 = **360.000 VND**.
- Theo ngày: **320.000, 270.000, 250.000, 160.000, 110.000 VND**.
- Cả hai cách tổng hợp đều bằng **1.110.000 VND**.
- Nếu QUERY đủ 7 dòng nhưng tổng thiếu 80.000, kiểm tra dòng CANCELLED có bị đưa nhầm/loại đúng, cột AmountVND có đúng vị trí/kiểu, dữ liệu có bị rỗng/null hoặc sai số do cột nguồn đổi thứ tự. Trong mẫu, tổng đúng là 1.110.000.

### Bài 8

Editor của tệp đích có thể sử dụng kết nối đã cấp để nhập các phần khác của tệp nguồn. Hãy tạo một nguồn báo cáo đã lọc chỉ chứa các trường được phép, hạn chế editor, cấp quyền theo nhóm và phân vai. Protected ranges chỉ hạn chế sửa vùng; không thay thế quyền xem/chỉnh sửa ở cấp tệp.

**Ghi nhớ:** Khi kết hợp **IMPORTRANGE và QUERY**, hãy kiểm tra theo thứ tự **ID tệp → quyền truy cập → tên tab và phạm vi → dữ liệu nhập → schema và kiểu cột → câu QUERY → mốc bao phủ → đối soát**. Đổi tên tệp không nhất thiết làm đổi ID, đổi tên tab thường ảnh hưởng range_string, và kết nối thành công không chứng minh dữ liệu mới. Chỉ phát hành khi nguồn được phép, đúng phiên bản, đủ kỳ, truy vấn đúng và tổng kiểm soát khớp; nếu chưa đủ bằng chứng, phải ghi rõ PROVISIONAL hoặc BLOCK.








