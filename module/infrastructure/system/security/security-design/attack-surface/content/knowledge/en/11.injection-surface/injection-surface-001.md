# SQL injection surface

SQL injection surface (bề mặt có nguy cơ SQL injection) là tập hợp các đường đi mà dữ liệu có thể bị người dùng hoặc hệ thống bên ngoài kiểm soát, sau đó được đưa vào câu lệnh SQL theo cách làm thay đổi cấu trúc hoặc ý nghĩa của truy vấn. Rủi ro có thể xuất hiện trong ứng dụng web, API, tác vụ nền, công cụ báo cáo, quy trình nhập dữ liệu và dịch vụ tích hợp với cơ sở dữ liệu quan hệ.

SQL injection xảy ra khi ứng dụng ghép dữ liệu không đáng tin cậy vào câu lệnh SQL như một phần cú pháp thay vì truyền nó như giá trị dữ liệu. Tùy quyền của tài khoản kết nối và cấu trúc hệ thống, lỗi có thể dẫn đến đọc dữ liệu ngoài phạm vi, sửa hoặc xóa bản ghi, vượt qua kiểm tra đăng nhập, làm lộ thông tin nghiệp vụ hoặc ảnh hưởng tới tính sẵn sàng. Tác động thực tế phụ thuộc vào loại cơ sở dữ liệu, driver, cách truy vấn được thực thi và quyền mà ứng dụng đang có.

Trong quản trị attack surface, cần nhìn SQL injection như một luồng dữ liệu từ nguồn đầu vào tới điểm thực thi truy vấn. Việc chỉ kiểm tra form đăng nhập hoặc các tham số URL là chưa đủ. Dữ liệu có thể đến từ header, cookie, JSON, GraphQL, tệp nhập, message queue, dữ liệu đã lưu trước đó hoặc hệ thống nội bộ. Mục tiêu là nhận diện mọi đường đi có thể tác động tới cấu trúc truy vấn, áp dụng truy vấn tham số hóa và giới hạn quyền cơ sở dữ liệu.

## 1. SQL injection hình thành như thế nào?

Một ứng dụng thường nhận dữ liệu từ client, kiểm tra và chuyển dữ liệu qua các lớp nghiệp vụ trước khi truy cập cơ sở dữ liệu. Nếu dữ liệu được nối trực tiếp vào chuỗi SQL, giá trị đầu vào có thể trở thành một phần cú pháp của câu lệnh.

Ví dụ minh họa về cách xây dựng truy vấn không an toàn:

~~~python
sql = "SELECT id, email FROM users WHERE email = '" + email + "'"
cursor.execute(sql)
~~~

Ở đây, biến email được ghép trực tiếp vào câu SQL. Ứng dụng không giữ được ranh giới rõ ràng giữa cú pháp truy vấn và giá trị do caller cung cấp.

Cách an toàn là dùng parameterized query:

~~~python
sql = "SELECT id, email FROM users WHERE email = ?"
cursor.execute(sql, (email,))
~~~

Placeholder và cú pháp tham số cụ thể phụ thuộc driver. Điều quan trọng là driver truyền giá trị riêng với cấu trúc truy vấn, để nội dung của email được xử lý như dữ liệu.

Quy tắc này cần áp dụng cho mọi thao tác SQL: SELECT, INSERT, UPDATE, DELETE, truy vấn tìm kiếm, bộ lọc, báo cáo và truy vấn trong stored procedure. Một truy vấn chỉ an toàn khi toàn bộ phần dữ liệu không đáng tin cậy được xử lý đúng, kể cả những đoạn truy vấn được tạo ở nhiều lớp khác nhau.

## 2. Xác định nguồn dữ liệu trong SQL injection surface

Nguồn (source) là nơi dữ liệu đi vào ứng dụng hoặc hệ thống xử lý. Không phải mọi source đều nằm trên giao diện web.

| Nguồn dữ liệu | Ví dụ | Câu hỏi cần rà soát |
|---|---|---|
| Query parameter | Từ khóa tìm kiếm, bộ lọc, sort, page | Có được dùng để tạo điều kiện hoặc cấu trúc SQL không? |
| Path parameter | ID tài khoản, đơn hàng hoặc tài liệu | Có được chuyển thẳng vào truy vấn? |
| Request body | JSON, form, XML | Các trường nào ảnh hưởng đến câu truy vấn? |
| HTTP header | Tenant ID, locale, custom filter | Header có được dùng để chọn schema, tenant hoặc điều kiện SQL không? |
| Cookie và session | User ID, lựa chọn lọc đã lưu | Giá trị session có được xác minh trước khi dùng? |
| GraphQL | Arguments, filter object, sort field | Resolver có ghép argument vào truy vấn động không? |
| Tệp nhập | CSV, spreadsheet, bản export | Dữ liệu từng dòng có được dùng trong truy vấn hoặc import job không? |
| Message queue | Event, command, payload tích hợp | Consumer có tin dữ liệu từ producer mà không kiểm tra không? |
| Tác vụ nền | Scheduled job, batch processing | Tham số job có thể do người dùng hoặc hệ thống khác điều khiển không? |
| Dữ liệu đã lưu | Tên, mô tả, cấu hình hoặc nội dung được lưu trước đó | Dữ liệu có được dùng lại trong một truy vấn khác mà không tham số hóa không? |
| Tích hợp bên ngoài | CRM, ERP, đối tác, SaaS | Dữ liệu nhận từ hệ thống khác có được xem là không đáng tin cậy không? |

Dữ liệu nội bộ không mặc nhiên an toàn. Một giá trị được lưu trong database có thể ban đầu đến từ người dùng, một đối tác hoặc một import file. Khi tác vụ khác đọc lại và ghép giá trị đó vào câu SQL, lỗi có thể xuất hiện ở thời điểm sử dụng sau này.

## 3. Xác định điểm thực thi truy vấn (sink)

Sink là nơi dữ liệu được đưa vào thao tác có thể thực thi SQL. Việc rà soát cần tìm cả truy vấn trực tiếp lẫn các lớp trừu tượng có thể tạo SQL phía sau.

Các sink thường gặp:

- Lệnh execute hoặc query của database driver.
- Raw SQL trong ORM hoặc query builder.
- Stored procedure có dynamic SQL.
- Bộ lọc và công cụ tìm kiếm tự chuyển biểu thức thành SQL.
- Báo cáo, export, dashboard và công cụ quản trị.
- Migration, script bảo trì và tác vụ batch.
- Hàm tiện ích dùng chung để tạo WHERE, ORDER BY hoặc tên bảng.
- Truy vấn được tạo từ template hoặc cấu hình.
- Trình tạo truy vấn đa tenant hoặc truy vấn theo schema.

Cần tìm mối liên hệ giữa source và sink. Một tham số có thể đi qua nhiều hàm trước khi tới database; ngược lại, một sink có thể nhận dữ liệu từ nhiều nguồn. Sơ đồ source-to-sink giúp xác định điểm cần tham số hóa, allowlist hoặc loại bỏ đường truyền dữ liệu.

Không nên chỉ tìm từ khóa execute trong mã nguồn rồi kết luận đã bao phủ. ORM có thể tạo SQL tự động, stored procedure có thể gọi truy vấn động bên trong database, và một thư viện có thể thực thi câu lệnh qua lớp wrapper.

## 4. Các dạng SQL injection cần nhận biết

SQL injection có thể xuất hiện theo nhiều cách. Phân loại giúp chọn phương pháp phát hiện và kiểm soát phù hợp.

| Dạng | Đặc điểm | Rủi ro chính |
|---|---|---|
| In-band / error-based | Phản hồi hoặc lỗi ứng dụng làm lộ dấu hiệu truy vấn bị thay đổi | Lộ cấu trúc truy vấn, schema hoặc dữ liệu |
| Union-based | Kết quả từ nhiều truy vấn có thể bị kết hợp trong một response | Đọc dữ liệu ngoài mục đích của endpoint |
| Boolean-based blind | Kết quả thay đổi theo điều kiện logic nhưng không trả lỗi SQL trực tiếp | Suy luận dữ liệu qua khác biệt response |
| Time-based blind | Thời gian xử lý thay đổi theo điều kiện truy vấn | Suy luận thông tin qua timing và gây tải |
| Second-order | Dữ liệu được lưu trước rồi gây ảnh hưởng khi được dùng trong truy vấn sau | Lỗi khó phát hiện ở request ban đầu |
| Dynamic SQL injection | Dữ liệu ảnh hưởng tới chuỗi truy vấn được xây dựng lúc runtime | Thay đổi cấu trúc truy vấn hoặc đối tượng được truy cập |

Không phải mọi hệ quản trị cơ sở dữ liệu hoặc driver đều hỗ trợ cùng hành vi. Khả năng kết hợp nhiều câu lệnh, hàm đặc thù và cách báo lỗi phụ thuộc nền tảng cũng như cấu hình. Không nên suy ra mức tác động chỉ từ tên dạng injection; cần đánh giá quyền của tài khoản database và kiến trúc thực tế.

## 5. Các mẫu code và thiết kế dễ tạo lỗ hổng

Những tình huống sau thường làm tăng SQL injection surface:

- Nối chuỗi dữ liệu request trực tiếp vào câu SQL.
- Dùng template string hoặc string formatting để tạo điều kiện truy vấn.
- Ghép tên cột, bảng, schema hoặc chiều sắp xếp từ dữ liệu client.
- Xây dựng điều kiện WHERE từ một biểu thức tùy ý.
- Dùng raw query trong ORM mà không truyền tham số.
- Tạo SQL động trong stored procedure.
- Cho phép client gửi tên trường hoặc toán tử mà server không kiểm tra allowlist.
- Dùng một hàm escape chung cho nhiều database hoặc nhiều ngữ cảnh.
- Tin rằng dữ liệu đã qua kiểm tra ở giao diện hoặc gateway thì an toàn.
- Đưa dữ liệu đã lưu vào câu SQL khác mà không tham số hóa lại.

Một bộ lọc có thể giới hạn đầu vào thành chuỗi ký tự nhất định nhưng vẫn không thay thế parameterization. Validation kiểm tra giá trị có phù hợp với nghiệp vụ hay không; parameterization bảo vệ ranh giới giữa dữ liệu và cú pháp SQL. Hai kiểm soát bổ sung cho nhau.

## 6. Parameterized query và prepared statement

Parameterized query là biện pháp phòng thủ chính cho giá trị dữ liệu. Câu SQL được xác định với placeholder; giá trị được truyền qua API tham số của driver.

Ví dụ với truy vấn đọc:

~~~python
sql = "SELECT id, email FROM users WHERE email = ?"
cursor.execute(sql, (email,))
~~~

Ví dụ với truy vấn cập nhật:

~~~python
sql = "UPDATE orders SET status = ? WHERE id = ?"
cursor.execute(sql, (new_status, order_id))
~~~

Ví dụ với nhiều điều kiện:

~~~python
sql = """
SELECT id, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
"""
cursor.execute(sql, (tenant_id, status, start_time))
~~~

Các nguyên tắc:

- Dùng placeholder theo đúng driver và database.
- Truyền giá trị qua tham số riêng, không tự nối vào chuỗi SQL.
- Không tự thêm dấu nháy quanh placeholder trừ khi API driver yêu cầu một cú pháp khác.
- Không tạo placeholder bằng cách ghép dữ liệu vào câu truy vấn.
- Dùng parameterization cả với truy vấn trong stored procedure và truy vấn lồng.
- Kiểm tra driver thực sự bind tham số, không chỉ thay chuỗi ở phía ứng dụng.
- Giữ truy vấn và danh sách tham số đồng bộ khi có điều kiện tùy chọn.

Prepared statement có thể được chuẩn bị trước hoặc được driver thực hiện theo cơ chế riêng. Tên gọi API không quan trọng bằng việc giá trị được truyền tách khỏi cú pháp. Cần hiểu cách thư viện đang dùng xử lý tham số để tránh nhầm lẫn giữa parameter binding và string substitution.

## 7. Tên bảng, tên cột và ORDER BY động

Bind parameter thường chỉ áp dụng cho giá trị, không thể dùng để thay thế tên bảng, tên cột, từ khóa hoặc toán tử SQL. Ví dụ, một placeholder không thể an toàn thay cho tên cột trong ORDER BY nếu driver chỉ xem nó là một giá trị.

Nếu client cần chọn trường sắp xếp, hãy ánh xạ lựa chọn công khai sang một tập định danh cố định do server định nghĩa:

~~~python
sort_columns = {
    "created": "created_at",
    "total": "total_amount",
    "status": "status"
}

sort_column = sort_columns.get(sort_input)
if sort_column is None:
    raise ValueError("Unsupported sort field")

sql = "SELECT id, status FROM orders ORDER BY " + sort_column + " DESC"
cursor.execute(sql)
~~~

Trong ví dụ, sort_column chỉ có thể nhận một trong các tên cột đã được ứng dụng cho phép. Giá trị lọc vẫn phải được truyền bằng parameterized query.

Cách làm tương tự áp dụng cho:

- Tên bảng hoặc schema theo tenant.
- Hướng sắp xếp ASC/DESC.
- Tên cột trong báo cáo.
- Toán tử so sánh.
- Nhóm trường hoặc biểu thức được chọn.
- Các mảnh SQL tùy chọn.

Không dùng regex đơn giản để cố xác nhận một chuỗi tùy ý là tên SQL hợp lệ. Allowlist định danh theo chức năng là lựa chọn dễ kiểm soát hơn. Nếu ứng dụng cần chọn schema theo tenant, hãy ánh xạ tenant đã xác minh tới schema nội bộ thay vì dùng trực tiếp giá trị do client gửi.

## 8. ORM và query builder

ORM giúp giảm nhu cầu viết SQL thủ công, nhưng không tự động loại bỏ SQL injection. Nhiều ORM cung cấp API truy vấn có cấu trúc và tự bind giá trị; đồng thời vẫn cho phép raw SQL, dynamic expression hoặc template truy vấn.

Khi dùng ORM:

- Ưu tiên query builder hoặc API filter có tham số.
- Tránh nối chuỗi vào raw SQL.
- Kiểm tra cách ORM xử lý tên trường, sort, filter và relation.
- Dùng allowlist cho trường và toán tử do client lựa chọn.
- Rà soát extension hoặc plugin tạo truy vấn.
- Kiểm tra SQL được sinh ra trong test hoặc môi trường phát triển.
- Theo dõi phiên bản ORM và driver, cập nhật khi có bản vá.

Ví dụ, một ORM có thể an toàn khi gọi filter bằng object hoặc biểu thức tham số hóa, nhưng lại không an toàn nếu nhận một đoạn SQL tùy ý trong hàm raw. Không nên coi việc sử dụng ORM là bằng chứng đủ để đóng finding SQL injection.

## 9. Stored procedure và dynamic SQL

Stored procedure không tự động an toàn. Nếu procedure nhận tham số rồi ghép chúng vào chuỗi dynamic SQL, lỗi vẫn có thể xảy ra trong database.

Cách thiết kế nên ưu tiên:

- Truy vấn tĩnh trong stored procedure khi có thể.
- Tham số đầu vào được bind qua cơ chế parameterized execution của database.
- Allowlist cho tên đối tượng hoặc lựa chọn cấu trúc truy vấn.
- Phân quyền EXECUTE theo nhu cầu và giới hạn quyền của procedure.
- Rà soát procedure, function, trigger và job có tạo SQL động.
- Kiểm tra dữ liệu đã lưu trước khi dùng trong dynamic SQL.

Cần phân biệt parameter truyền vào procedure với cách procedure sử dụng parameter đó. Việc client gọi procedure bằng tham số an toàn không giúp ích nếu procedure bên trong nối chuỗi dữ liệu vào một câu lệnh khác.

## 10. Validation và canonicalization

Validation xác nhận dữ liệu đáp ứng hợp đồng nghiệp vụ. Với tham số dùng trong truy vấn, nên định nghĩa:

- Kiểu dữ liệu và định dạng.
- Độ dài tối thiểu, tối đa.
- Phạm vi số hoặc ngày giờ.
- Tập giá trị enum được hỗ trợ.
- Số lượng phần tử trong danh sách.
- Quy tắc xử lý giá trị rỗng, null và thiếu.
- Quy tắc Unicode, encoding và chuẩn hóa.
- Quyền của caller đối với tài nguyên được tham chiếu.

Ví dụ, page phải là số nguyên dương trong giới hạn; status chỉ nhận các giá trị đã công bố; tenant ID phải lấy từ danh tính hoặc ngữ cảnh đã xác minh; sort field phải ánh xạ qua allowlist.

Canonicalization cần được thực hiện nhất quán trước khi kiểm tra các quy tắc phụ thuộc cách biểu diễn. Tránh giải mã nhiều lần hoặc để gateway và ứng dụng diễn giải một giá trị khác nhau. Tuy nhiên, không nên chuẩn hóa tùy tiện làm thay đổi dữ liệu hợp lệ; quy tắc phải phù hợp với ý nghĩa nghiệp vụ của trường.

Validation không thay thế parameterization. Ngay cả khi đầu vào chỉ chứa chữ và số, việc ghép nó vào SQL vẫn tạo rủi ro nếu dữ liệu có thể thay đổi cấu trúc truy vấn hoặc quy tắc được mở rộng sau này.

## 11. Quyền tối thiểu cho tài khoản database

Parameterization ngăn dữ liệu đầu vào thay đổi cú pháp truy vấn theo cách không mong muốn. Least privilege giới hạn thiệt hại nếu một lỗi vẫn tồn tại.

Tài khoản ứng dụng nên có quyền tối thiểu cho chức năng đang thực hiện:

- Không dùng tài khoản DBA hoặc database owner cho ứng dụng thông thường.
- Tách tài khoản đọc, ghi, migration và tác vụ quản trị khi phù hợp.
- Chỉ cấp quyền trên schema, bảng hoặc view cần thiết.
- Hạn chế quyền DDL nếu ứng dụng không cần tạo hoặc thay đổi cấu trúc.
- Không cấp quyền truy cập hệ thống tệp, shell hoặc extension nguy hiểm nếu không có nhu cầu.
- Tách quyền production khỏi môi trường phát triển và kiểm thử.
- Quản lý credential qua secret manager, xoay vòng và audit.
- Rà soát quyền định kỳ và khi thay đổi chức năng.

Nếu ứng dụng cần đọc dữ liệu, không nên dùng cùng một tài khoản có quyền xóa toàn bộ dữ liệu. Với hệ thống đa tenant, cần kiểm soát tenant ở tầng ứng dụng và database theo kiến trúc phù hợp; không dựa vào một tham số tenant do client gửi.

## 12. Phân quyền dữ liệu và multi-tenancy

SQL injection có thể làm lộ dữ liệu ngoài phạm vi người dùng ngay cả khi truy vấn hợp lệ về mặt cú pháp. Do đó, cần kết hợp chống injection với authorization và kiểm soát tenant.

Các nguyên tắc:

- Lấy user ID, tenant ID và quyền từ ngữ cảnh danh tính đã xác minh.
- Không tin tenant ID hoặc role do request tự khai báo.
- Đưa điều kiện tenant vào mọi truy vấn đọc và ghi cần cách ly dữ liệu.
- Kiểm tra quyền trên từng đối tượng, không chỉ kiểm tra người dùng đã đăng nhập.
- Cân nhắc row-level security hoặc cơ chế cách ly ở database khi phù hợp.
- Kiểm thử các trường hợp truy cập chéo tenant.
- Đảm bảo cache và báo cáo cũng giữ nguyên ranh giới tenant.

Row-level security là một lớp bảo vệ bổ sung, không thay thế việc xây dựng truy vấn an toàn và quản lý quyền kết nối. Cần kiểm tra ngữ cảnh session hoặc role được thiết lập đúng trước mỗi giao dịch, nhất là khi connection pool tái sử dụng kết nối giữa nhiều request.

## 13. Lỗi, logging và giám sát

Lỗi database chi tiết có thể tiết lộ tên bảng, cột, schema, loại database, câu truy vấn hoặc đường dẫn nội bộ. Response cho client nên nhất quán và không chứa chi tiết triển khai.

Nên áp dụng:

- Trả lỗi nghiệp vụ hoặc mã lỗi chung cho client.
- Giữ chi tiết kỹ thuật trong log nội bộ có kiểm soát truy cập.
- Không log toàn bộ câu SQL đã nội suy nếu có thể chứa dữ liệu nhạy cảm.
- Redact mật khẩu, token, dữ liệu cá nhân và giá trị nhạy cảm.
- Gắn request ID hoặc trace ID để liên kết sự kiện.
- Ghi nhận loại thao tác, endpoint, kết quả và database role ở mức cần thiết.
- Giám sát lỗi cú pháp SQL tăng đột biến, truy vấn bất thường và quyền truy cập ngoài mẫu.
- Theo dõi truy vấn chậm, khối lượng đọc/ghi bất thường và lỗi từ driver.

Một lỗi SQL đơn lẻ không đủ kết luận có injection; nó có thể do lỗi ứng dụng hoặc dữ liệu. Cần kết hợp mã nguồn, truy vấn, request metadata và log database để xác định nguyên nhân. Không đưa giá trị đầu vào nguy hiểm nguyên bản vào log nếu nó có thể tạo log injection hoặc chứa dữ liệu nhạy cảm.

## 14. Kiểm tra và phát hiện SQL injection

Cần kết hợp nhiều phương pháp để tìm source-to-sink path và xác minh biện pháp bảo vệ.

| Phương pháp | Mục tiêu | Giới hạn |
|---|---|---|
| Code review | Tìm nối chuỗi, raw SQL, dynamic SQL và đường dữ liệu | Cần hiểu luồng qua nhiều lớp và thư viện |
| Static analysis (SAST) | Phát hiện luồng dữ liệu từ source tới sink | Có thể có false positive hoặc bỏ sót truy vấn sinh động |
| Dependency review | Kiểm tra driver, ORM và thư viện truy vấn | Không phát hiện mọi lỗi trong code nghiệp vụ |
| Dynamic testing (DAST) | Quan sát endpoint trong môi trường kiểm thử | Chỉ bao phủ route và dữ liệu được kiểm tra |
| Integration test | Xác minh parameter binding, quyền và lỗi | Cần dữ liệu kiểm thử đại diện |
| Database audit | Phát hiện truy vấn và quyền truy cập bất thường | Có thể không chỉ ra source trong ứng dụng |
| Threat modeling | Xác định đường đi dữ liệu và tác động | Phụ thuộc chất lượng mô hình và giả định |

Kiểm thử chủ động chỉ nên thực hiện trên tài sản và môi trường được phép. Ưu tiên test tự động với dữ liệu giả lập, kiểm tra phản hồi và xác nhận truy vấn được bind đúng. Tránh thử nghiệm có thể đọc, sửa hoặc xóa dữ liệu thật.

Các tình huống cần kiểm tra:

1. Giá trị chuỗi có ký tự đặc biệt được xử lý như dữ liệu.
2. Tham số số, ngày giờ, enum và giá trị null được kiểm tra đúng kiểu.
3. Tham số lặp hoặc danh sách được xử lý theo hợp đồng.
4. Sort field, column, table và operator chỉ nhận giá trị allowlist.
5. Raw query và stored procedure bind tham số đúng cách.
6. Dữ liệu được lưu rồi dùng lại trong truy vấn sau vẫn được parameterize.
7. Caller không thể truy cập bản ghi của tenant hoặc user khác.
8. Tài khoản database không có quyền vượt nhu cầu.
9. Lỗi trả về không làm lộ SQL hoặc schema.
10. Query timeout và giới hạn tài nguyên ngăn truy vấn tốn kém bất thường.

## 15. WAF và các lớp phòng vệ bổ sung

Web Application Firewall có thể phát hiện một số mẫu request đáng ngờ và chặn một phần hoạt động khai thác SQL injection. Tuy nhiên, WAF không thay thế việc sửa truy vấn.

WAF có thể bỏ sót payload được mã hóa, cách biểu diễn khác nhau, ngữ cảnh truy vấn đặc thù hoặc luồng dữ liệu không đi qua điểm kiểm soát. Nó cũng có thể chặn nhầm request hợp lệ. Vì vậy:

- Dùng WAF như lớp giảm thiểu bổ sung ở biên.
- Theo dõi false positive và false negative qua kiểm thử có kiểm soát.
- Không dùng quy tắc WAF làm bằng chứng rằng code đã an toàn.
- Đảm bảo API nội bộ, job nền và batch process cũng được kiểm soát.
- Sửa source-to-sink path bằng parameterization và allowlist.
- Giữ logging và quy trình xử lý khi rule phát hiện được kích hoạt.

Các lớp phòng vệ cần bổ sung cho nhau: kiểm tra đầu vào, parameterized query, authorization, least privilege, network segmentation, giám sát và quy trình vá lỗi.

## 16. Ví dụ rà soát chức năng tìm kiếm đơn hàng

Một API cho phép tìm kiếm đơn hàng bằng các tham số q, status, sort và limit. Ban đầu, nhóm phát triển dùng q và status làm điều kiện truy vấn, nhưng ghép sort trực tiếp vào ORDER BY. API cũng nhận tenantId từ request.

Rà soát source-to-sink cho thấy ba nhóm vấn đề:

- Giá trị q và status cần được truyền qua placeholder thay vì nối chuỗi.
- sort là định danh cấu trúc nên phải ánh xạ từ allowlist sang tên cột cố định.
- tenantId phải lấy từ context đã xác thực hoặc kiểm tra với quyền của caller, không tin giá trị tùy ý từ request.

Sau khi gia cố:

1. Query sử dụng parameterized statement cho q, status và limit.
2. sort chỉ nhận các lựa chọn được công bố.
3. Tenant được lấy từ danh tính đã xác minh và điều kiện tenant được áp dụng trong truy vấn.
4. Tài khoản database chỉ có quyền cần thiết trên bảng hoặc view liên quan.
5. Lỗi SQL chi tiết chỉ được lưu trong log nội bộ có kiểm soát.
6. Test bao gồm dữ liệu có ký tự đặc biệt, sort không hợp lệ, truy cập chéo tenant và giới hạn truy vấn.
7. Catalog API được cập nhật để ghi nhận các tham số và quy tắc bảo mật.

Ví dụ cho thấy một endpoint có thể có nhiều rủi ro đầu vào cùng lúc. Parameterization xử lý ranh giới dữ liệu/cú pháp; allowlist xử lý lựa chọn cấu trúc; authorization và least privilege bảo vệ phạm vi dữ liệu.

## 17. Quản lý thay đổi và duy trì inventory

SQL injection surface có thể thay đổi khi thêm endpoint, bộ lọc, báo cáo, import job, stored procedure hoặc dependency mới. Cần cập nhật inventory khi:

- Thêm hoặc sửa tham số được dùng trong truy vấn.
- Thay đổi ORM, driver hoặc database engine.
- Thêm raw SQL, stored procedure hoặc dynamic query.
- Thêm nguồn dữ liệu mới như webhook, queue hoặc file import.
- Thay đổi mô hình tenant hoặc quyền database.
- Mở API hoặc báo cáo cho đối tác.
- Thay đổi chức năng tìm kiếm, sort, filter hoặc export.
- Ngừng endpoint hoặc xóa đường truy vấn cũ.

Một hồ sơ inventory nên liên kết endpoint, source, sink, query type, database, owner, quyền kết nối, biện pháp parameterization, test coverage và bằng chứng review. Thay đổi có ảnh hưởng tới cấu trúc truy vấn hoặc phạm vi dữ liệu cần được review trước khi triển khai.

## 18. Chỉ số theo dõi

Các chỉ số có thể dùng để đánh giá chất lượng quản lý SQL injection surface:

- **Tỷ lệ endpoint có truy vấn được kiểm kê:** số endpoint có truy cập database đã được liên kết với owner và nguồn dữ liệu.
- **Tỷ lệ truy vấn động đã được rà soát:** số raw SQL, stored procedure và dynamic query có bằng chứng review.
- **Tỷ lệ truy vấn dùng parameterization:** số truy vấn nhận dữ liệu không tin cậy được bind đúng cách.
- **Số finding SQL injection còn mở:** phân loại theo mức độ rủi ro và môi trường.
- **Tỷ lệ test source-to-sink:** các luồng đầu vào quan trọng có kiểm thử bảo mật.
- **Tỷ lệ tài khoản database theo least privilege:** mức độ quyền thực tế phù hợp với nhu cầu.
- **Thời gian khắc phục:** từ khi xác nhận finding tới khi có bằng chứng sửa lỗi.
- **Số truy vấn hoặc lỗi bất thường:** theo dõi xu hướng và khả năng phát hiện.

Không nên dùng tỷ lệ parameterization đơn lẻ để kết luận hệ thống an toàn. Cần kiểm tra cả dynamic identifier, authorization, quyền database, second-order path và mức độ bao phủ test.

## 19. Sai lầm thường gặp

- **Chỉ lọc ký tự nguy hiểm:** validation hoặc escaping không thay thế parameterized query.
- **Tin ORM mặc định an toàn:** raw query và dynamic expression vẫn có thể dễ bị injection.
- **Bind tên cột như giá trị:** parameter placeholder không thay thế được định danh SQL.
- **Bỏ qua stored procedure:** dynamic SQL bên trong procedure vẫn có rủi ro.
- **Chỉ kiểm tra dữ liệu từ HTTP:** message queue, file import và dữ liệu đã lưu cũng có thể là source.
- **Bỏ qua second-order injection:** dữ liệu chỉ gây lỗi khi được dùng lại ở một tác vụ khác.
- **Dùng tài khoản DBA:** làm tăng đáng kể tác động nếu truy vấn bị khai thác.
- **Tin tenant ID từ client:** có thể dẫn tới truy cập chéo tenant ngay cả khi không có SQL injection.
- **Dựa hoàn toàn vào WAF:** không sửa được nguyên nhân trong code và truy vấn.
- **Trả lỗi SQL chi tiết:** tiết lộ cấu trúc database và hỗ trợ dò tìm.
- **Không kiểm tra truy vấn sinh bởi thư viện:** bỏ sót sink nằm sau lớp trừu tượng.

## 20. Checklist thực hành

Khi thiết kế hoặc rà soát SQL injection surface, hãy kiểm tra:

- [ ] Đã xác định mọi source dữ liệu có thể ảnh hưởng tới truy vấn chưa?
- [ ] Đã xác định sink gồm driver, ORM raw query, stored procedure, report và batch job chưa?
- [ ] Có sơ đồ source-to-sink cho endpoint hoặc luồng dữ liệu quan trọng không?
- [ ] Giá trị đầu vào có được truyền bằng parameterized query/prepared statement không?
- [ ] Tên bảng, cột, sort field và operator động có được ánh xạ qua allowlist không?
- [ ] ORM và query builder có tránh raw SQL không an toàn không?
- [ ] Stored procedure có dùng parameter binding thay vì ghép chuỗi dynamic SQL không?
- [ ] Dữ liệu đã lưu hoặc nhận từ hệ thống khác có được xem là không đáng tin cậy khi dùng lại không?
- [ ] Validation, kiểu dữ liệu, giới hạn và canonicalization có nhất quán không?
- [ ] User, tenant và object authorization được kiểm tra ở phía server không?
- [ ] Tài khoản database có quyền tối thiểu và được tách theo chức năng không?
- [ ] Error response có tránh lộ SQL, schema và thông tin nội bộ không?
- [ ] Log có redaction cho credential và dữ liệu nhạy cảm không?
- [ ] Có SAST, code review, integration test và kiểm thử động trong phạm vi được phép không?
- [ ] WAF chỉ được dùng như lớp bổ sung và có theo dõi hiệu quả không?
- [ ] Thay đổi endpoint, query, ORM hoặc database có kích hoạt review bảo mật không?
- [ ] Finding đã có owner, thời hạn xử lý và bằng chứng xác minh sau khắc phục chưa?

SQL injection surface không chỉ nằm ở một vài tham số của biểu mẫu web. Nó bao gồm mọi đường dữ liệu có thể tác động tới cấu trúc truy vấn trong ứng dụng, tác vụ nền và lớp tích hợp. Khi tổ chức kiểm kê source-to-sink, dùng parameterized query cho giá trị, allowlist cho định danh động, kiểm soát quyền database và xác minh bằng kiểm thử có phạm vi, nguy cơ SQL injection được giảm từ nguyên nhân và tác động có thể được giới hạn tốt hơn.
