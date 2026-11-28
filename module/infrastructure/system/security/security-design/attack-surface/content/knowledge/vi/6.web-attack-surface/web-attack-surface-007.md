# Path parameter

Trong một ứng dụng web, URL không chỉ cho biết người dùng đang mở trang nào. Một phần của đường dẫn có thể xác định tài nguyên hoặc hành động mà máy chủ cần xử lý. Ví dụ, trong đường dẫn /api/invoices/INV-2048, đoạn INV-2048 là tham số đường dẫn dùng để xác định hóa đơn. Tương tự, /users/42, /teams/blue/projects/roadmap hoặc /files/report.pdf đều có thể chứa giá trị do client lựa chọn.

**Path parameter (tham số đường dẫn)** là một phần biến đổi của URL path được router hoặc ứng dụng trích xuất để xác định tài nguyên, nhóm tài nguyên hoặc ngữ cảnh xử lý. Giá trị này thường đến từ yêu cầu của client nên phải được xem là dữ liệu không đáng tin cậy. Cách ứng dụng phân tích, chuẩn hóa, tra cứu và sử dụng path parameter có thể tạo ra điểm vào quan trọng trong bề mặt tấn công web.

Quản lý path parameter đòi hỏi nhiều lớp kiểm soát: xác định đúng route, xác thực định dạng, kiểm tra quyền trên tài nguyên, bảo vệ ranh giới tenant, xử lý đường dẫn an toàn và tránh đưa giá trị thô vào các thành phần nhạy cảm như truy vấn cơ sở dữ liệu, hệ thống tệp hoặc lệnh hệ điều hành.

## 1. Cấu trúc URL và vị trí của path parameter

Một URL có thể gồm scheme, host, port, path, query string và fragment. Path parameter nằm trong phần path và thường được router nhận diện theo mẫu route.

Ví dụ:

~~~text
https://shop.example.com/api/orders/ORD-2048/items/3?view=summary
~~~

Trong ví dụ này:

- Scheme là https.
- Host là shop.example.com.
- Path là /api/orders/ORD-2048/items/3.
- Query parameter là view=summary.
- ORD-2048 và 3 là các path parameter nếu route được khai báo tương ứng.

Một route có thể được biểu diễn như /api/orders/{order_id}/items/{item_id}. Router ánh xạ yêu cầu thực tế vào route này rồi cung cấp giá trị order_id và item_id cho handler.

Path parameter khác query parameter ở vị trí và cách ứng dụng thường sử dụng:

| Loại | Ví dụ | Công dụng thường gặp |
|---|---|---|
| Path parameter | /users/42 | Xác định một tài nguyên cụ thể |
| Query parameter | /users?role=admin | Lọc, sắp xếp hoặc điều chỉnh cách truy vấn |
| Header | Accept-Language: vi | Truyền metadata hoặc tùy chọn cho request |
| Request body | JSON chứa thông tin cập nhật | Gửi dữ liệu tạo mới hoặc thay đổi tài nguyên |

Tên gọi không quyết định độ tin cậy. Dù giá trị nằm trong path, query, header hay body, client vẫn có thể tự thay đổi nó. Path parameter không phải bằng chứng về danh tính hoặc quyền truy cập.

## 2. Các loại path parameter thường gặp

Path parameter có thể biểu diễn nhiều loại dữ liệu. Mỗi loại dẫn đến yêu cầu xác minh khác nhau:

| Loại giá trị | Ví dụ route | Điều cần kiểm soát |
|---|---|---|
| Định danh tài nguyên | /invoices/{invoice_id} | Định dạng ID, quyền trên đúng đối tượng |
| Định danh tenant | /tenants/{tenant_id}/users | Membership và quyền trong tenant |
| Slug hoặc tên thân thiện | /articles/{slug} | Chuẩn hóa, ký tự hợp lệ, xử lý trùng tên |
| Phân cấp tài nguyên | /teams/{team_id}/projects/{project_id} | Quan hệ cha-con và quyền trên từng cấp |
| Phiên bản API | /v2/customers/{id} | Chính sách hỗ trợ và kiểm soát phiên bản |
| Tên tệp | /downloads/{filename} | Ngăn truy cập vượt thư mục và kiểm soát loại tệp |
| Ngày hoặc khoảng thời gian | /reports/{year}/{month} | Kiểm tra miền giá trị và giới hạn tài nguyên |
| Ngôn ngữ hoặc khu vực | /vi/products/{slug} | Danh sách giá trị được hỗ trợ |
| Hành động hoặc trạng thái | /jobs/{id}/cancel | Kiểm tra phương thức, trạng thái và quyền thực hiện |

Không nên dùng một quy tắc xác thực chung cho mọi loại parameter. UUID, số nguyên, slug, tên tệp và ngày tháng có cấu trúc khác nhau; cần xác định kiểu dữ liệu và giới hạn phù hợp với từng route.

## 3. Path parameter tạo ra bề mặt tấn công như thế nào?

Mỗi path parameter là một điểm đầu vào. Giá trị của nó có thể ảnh hưởng đến:

- Route hoặc handler được chọn.
- Bản ghi được đọc, sửa hoặc xóa.
- Tenant hoặc workspace được truy cập.
- Đường dẫn tệp mà máy chủ mở.
- Truy vấn cơ sở dữ liệu hoặc thao tác tìm kiếm.
- Dịch vụ nội bộ mà ứng dụng gọi.
- Khóa cache và nội dung được trả về.
- Tài nguyên tính toán cần thiết để xử lý request.

Ví dụ, /api/accounts/{account_id}/statements/{statement_id} có hai tham số. Ứng dụng cần xác minh tài khoản thuộc phạm vi người dùng được phép truy cập và sao kê thực sự thuộc tài khoản đó. Nếu chỉ kiểm tra statement_id tồn tại, người dùng có thể thay ID để yêu cầu một sao kê khác.

Path parameter cũng có thể đi qua nhiều thành phần: CDN, reverse proxy, WAF, API gateway, router, middleware, handler và thư viện xử lý dữ liệu. Nếu các thành phần diễn giải đường dẫn khác nhau, kiểm soát ở lớp trước có thể không khớp với cách lớp sau xử lý.

## 4. Rủi ro phổ biến liên quan đến path parameter

### 4.1. Truy cập đối tượng không đúng quyền (IDOR / BOLA)

Insecure Direct Object Reference (IDOR) và Broken Object Level Authorization (BOLA) xảy ra khi ứng dụng cho phép người dùng thao tác với một đối tượng chỉ bằng cách cung cấp định danh, mà không kiểm tra đầy đủ quyền trên đối tượng đó.

Ví dụ, người dùng A đăng nhập và xem hóa đơn qua /api/invoices/1001. Nếu đổi thành /api/invoices/1002 và máy chủ trả hóa đơn của người dùng B, API đã thiếu kiểm tra quyền ở cấp đối tượng.

Các điểm cần nhớ:

- ID khó đoán không thay thế kiểm soát truy cập.
- Xác thực thành công không đồng nghĩa được truy cập mọi đối tượng.
- Kiểm tra quyền ở giao diện không bảo vệ API khi client gọi trực tiếp.
- Cần xác minh quan hệ giữa đối tượng, chủ sở hữu, tenant và actor ở phía máy chủ.
- Cần áp dụng cho đọc, cập nhật, xóa, tải xuống, export và hành động phụ.

### 4.2. Path traversal

Path traversal xảy ra khi giá trị path parameter được dùng để tạo đường dẫn tệp mà không giới hạn đúng thư mục cho phép. Kẻ tấn công có thể tìm cách đưa thành phần biểu diễn thư mục cha hoặc các biến thể mã hóa vào tên tệp để ứng dụng truy cập ra ngoài vùng dự kiến.

Ví dụ route /download/{filename} có thể gặp rủi ro nếu handler nối trực tiếp filename vào thư mục lưu trữ. Các dạng đường dẫn chứa ../, dấu phân cách được mã hóa hoặc nhiều lớp mã hóa có thể làm sai lệch cách kiểm tra nếu các lớp xử lý không thống nhất.

Biện pháp chính:

- Không coi tên tệp do client gửi là đường dẫn tin cậy.
- Ưu tiên ánh xạ ID tệp sang khóa lưu trữ do máy chủ quản lý.
- Nếu buộc phải nhận tên, giới hạn ký tự và định dạng theo nghiệp vụ.
- Chuẩn hóa đường dẫn theo một quy tắc nhất quán trước khi kiểm tra.
- Sau khi phân giải đường dẫn, xác minh kết quả vẫn nằm trong thư mục gốc được phép.
- Không dựa riêng vào việc loại bỏ chuỗi ../; cần kiểm tra đường dẫn cuối cùng.
- Tài khoản tiến trình chỉ nên có quyền đọc/ghi trong vùng cần thiết.

### 4.3. Sai khác trong giải mã và chuẩn hóa đường dẫn

URL có thể chứa percent-encoding, dấu phân cách, ký tự Unicode và các thành phần đường dẫn đặc biệt. Reverse proxy, WAF, router và framework có thể giải mã hoặc chuẩn hóa ở các thời điểm khác nhau.

Rủi ro xuất hiện khi một lớp kiểm tra chuỗi ở dạng này nhưng lớp sau diễn giải thành dạng khác. Ví dụ, bộ lọc kiểm tra chuỗi trước khi giải mã trong khi router giải mã sau đó; hoặc một thành phần giải mã hai lần còn thành phần khác chỉ giải mã một lần.

Các trường hợp cần xem xét:

- Ký tự / và \ cùng cách xử lý trên từng nền tảng.
- Dấu chấm và các segment biểu diễn thư mục hiện tại hoặc thư mục cha.
- Percent-encoding và dữ liệu được mã hóa nhiều lần.
- Ký tự Unicode tương đương hoặc dạng chuẩn hóa khác nhau.
- Chữ hoa/chữ thường trong route và tên tài nguyên.
- Dấu / ở cuối, dấu phân cách lặp và segment rỗng.
- Quy tắc xử lý dấu chấm phẩy hoặc ký tự đặc biệt của framework.

Ứng dụng cần thống nhất cách phân tích path giữa proxy, gateway và backend. Không nên dựa vào một regex đơn lẻ để thay thế việc chuẩn hóa và xác minh theo quy tắc của framework.

### 4.4. Injection tại nơi sử dụng parameter

Path parameter thường được chuyển đến truy vấn dữ liệu, câu lệnh tìm kiếm, hệ thống tệp, template hoặc công cụ hệ điều hành. Nếu ghép chuỗi trực tiếp vào một biểu thức hoặc lệnh, dữ liệu có thể bị diễn giải như cú pháp thay vì giá trị.

Ví dụ về nơi cần rà soát:

- Truy vấn SQL hoặc truy vấn NoSQL được tạo bằng nối chuỗi.
- Bộ lọc tìm kiếm hoặc biểu thức regular expression.
- Lệnh shell hoặc tiến trình con.
- Đường dẫn tệp và tên archive.
- Template engine hoặc bộ phân tích biểu thức.
- Truy vấn tới dịch vụ khác được tạo từ URL hoặc tên host.

Biện pháp:

- Dùng prepared statement hoặc API truy vấn có tham số.
- Chọn trường và toán tử từ danh sách cho phép thay vì nhận cú pháp tùy ý.
- Tránh đưa parameter trực tiếp vào shell; dùng API thư viện chuyên dụng.
- Giới hạn độ dài và tập ký tự theo kiểu dữ liệu.
- Tách dữ liệu khỏi cú pháp và kiểm tra đầu ra ở đúng lớp tiêu thụ.

Xác thực đầu vào không thay thế cơ chế an toàn tại sink. Một giá trị hợp lệ về định dạng vẫn có thể cần được truyền bằng API có tham số.

### 4.5. Route confusion và truy cập nhầm handler

Một ứng dụng có thể khai báo nhiều route gần giống nhau, route tĩnh và route động, hoặc route có mức ưu tiên khác nhau. Nếu thứ tự khớp route không rõ ràng, một path parameter có thể khiến request đi vào handler ngoài dự kiến.

Ví dụ, route /admin/{section} có thể cạnh tranh với /admin/users tùy cách framework sắp xếp route. Một số proxy và framework cũng có quy tắc khác nhau với dấu gạch chéo, segment rỗng hoặc phần mở rộng.

Nên:

- Khai báo route tĩnh và route động rõ ràng.
- Dùng constraint theo kiểu dữ liệu cho parameter.
- Kiểm tra thứ tự và mức ưu tiên route.
- Đối chiếu route ở gateway với route backend.
- Trả lỗi nhất quán khi route không hợp lệ.
- Kiểm thử các trường hợp trùng, lồng nhau và gần giống nhau.

### 4.6. Lạm dụng tài nguyên và từ chối dịch vụ

Parameter có thể điều khiển độ lớn hoặc chi phí của thao tác. Ví dụ, một route nhận năm, tháng, ID nhóm hoặc tên báo cáo có thể kích hoạt truy vấn rất lớn, tìm kiếm tốn tài nguyên hoặc xử lý biểu thức phức tạp.

Các biện pháp cần cân nhắc:

- Giới hạn độ dài và miền giá trị của parameter.
- Giới hạn số lượng kết quả, thời gian truy vấn và kích thước phản hồi.
- Dùng pagination có giới hạn tối đa.
- Đặt timeout và quota cho thao tác tốn tài nguyên.
- Tránh regex có thể gây backtracking quá mức.
- Theo dõi tần suất lỗi và request tốn tài nguyên theo route.

### 4.7. Rò rỉ qua cache và xử lý đa tenant

Nếu cache key được tạo từ path nhưng bỏ qua tenant, danh tính hoặc quyền, ứng dụng có thể trả dữ liệu của người dùng hoặc tenant khác. Nguy cơ tăng khi nhiều khách hàng dùng chung một endpoint và cùng một ID hoặc slug.

Cache phải được thiết kế theo phạm vi dữ liệu. Cần xác minh quyền trước khi trả dữ liệu nhạy cảm từ cache, đưa các chiều phân tách cần thiết vào cache key và tránh lưu phản hồi cá nhân hóa trong cache dùng chung nếu không có chính sách phù hợp.

## 5. Xác thực và chuẩn hóa path parameter

Xác thực parameter cần thực hiện sớm, theo quy tắc cụ thể của route và kiểu dữ liệu.

### 5.1. Kiểm tra kiểu dữ liệu

Ví dụ:

- ID số nguyên phải nằm trong miền giá trị được hỗ trợ.
- UUID phải đúng cấu trúc mà ứng dụng sử dụng.
- Slug chỉ nên chứa tập ký tự đã quy định.
- Mã khu vực hoặc ngôn ngữ phải thuộc danh sách được hỗ trợ.
- Ngày tháng phải hợp lệ theo định dạng và lịch được chọn.
- Tên tệp cần tuân thủ chính sách tên và phần mở rộng của nghiệp vụ.

Không nên chỉ kiểm tra rằng parameter không rỗng. Cần kiểm tra độ dài tối đa, tập ký tự, kiểu, miền giá trị và quan hệ với tài nguyên khác.

### 5.2. Chuẩn hóa nhất quán

Chuẩn hóa giúp các thành phần diễn giải cùng một giá trị theo một cách. Quy trình nên xác định rõ:

1. Thành phần nào chịu trách nhiệm phân tích URL.
2. Khi nào percent-decoding được thực hiện.
3. Quy tắc Unicode và chữ hoa/chữ thường.
4. Cách xử lý dấu phân cách, segment rỗng và dấu / cuối.
5. Dạng chuẩn được truyền cho các lớp sau.
6. Cách từ chối đầu vào mơ hồ hoặc không hợp lệ.

Tránh giải mã lặp lại hoặc chuẩn hóa khác nhau giữa proxy và ứng dụng. Nếu một giá trị không thể được diễn giải duy nhất theo quy tắc đã định, nên từ chối thay vì đoán ý định.

### 5.3. Ràng buộc ở router

Nhiều framework hỗ trợ route constraint hoặc kiểu parameter. Dùng chúng để giới hạn giá trị ngay tại route, ví dụ ID UUID hoặc số nguyên. Tuy nhiên, route constraint chỉ xác nhận hình dạng dữ liệu; nó không chứng minh actor có quyền truy cập tài nguyên.

### 5.4. Ví dụ kiểm tra parameter

Pseudocode minh họa:

~~~text
route: GET /api/invoices/{invoice_id}

invoice_id = parse_uuid(path.invoice_id)
if invoice_id is invalid:
    return 400

invoice = repository.find(
    id = invoice_id,
    tenant_id = authenticated_context.tenant_id
)

if invoice does not exist in this tenant:
    return 404

if not authorize(user, "invoice:read", invoice):
    return 403

return invoice
~~~

Ví dụ cho thấy việc phân tích ID, giới hạn truy vấn theo tenant và kiểm tra quyền là các bước riêng biệt. Ứng dụng có thể chọn cách trả 403 hoặc 404 theo chính sách chống dò tìm tài nguyên, nhưng phải giữ hành vi nhất quán và tránh làm lộ dữ liệu.

## 6. Kiểm soát quyền trên tài nguyên được xác định bằng path

Path parameter thường chọn một tài nguyên. Vì vậy, kiểm soát truy cập cần gắn với đối tượng cụ thể thay vì chỉ kiểm tra vai trò chung.

Với mỗi request, backend nên xác định:

- Danh tính đã được xác thực là ai?
- Tenant hoặc workspace đang hoạt động là gì?
- Parameter xác định tài nguyên nào?
- Tài nguyên có thuộc tenant hoặc phạm vi của actor không?
- Actor có quyền thực hiện đúng hành động trên tài nguyên đó không?
- Trạng thái tài nguyên có cho phép hành động tại thời điểm này không?

Ví dụ, quyền invoice:read không nhất thiết cho phép invoice:delete. Quyền xem một dự án cũng không tự động cho phép xem mọi dự án con hoặc mọi tệp gắn với dự án.

Với route phân cấp như /teams/{team_id}/projects/{project_id}, cần xác minh project thực sự thuộc team được chỉ ra. Không chỉ kiểm tra riêng lẻ rằng cả hai ID đều tồn tại.

### 6.1. Không dùng ID bí mật làm cơ chế phân quyền

UUID, mã ngẫu nhiên hoặc slug khó đoán có thể giảm khả năng đoán tài nguyên nhưng không thay thế authorization. ID có thể bị lộ qua log, liên kết, email, lịch sử trình duyệt, referrer hoặc dữ liệu chia sẻ.

### 6.2. Kiểm tra cả thao tác phụ

Không chỉ endpoint đọc chính cần kiểm tra quyền. Các route tải tệp, xem trước, export, đếm số lượng, autocomplete, lịch sử, phiên bản và hành động hàng loạt đều có thể làm lộ hoặc thay đổi dữ liệu.

## 7. Xử lý path parameter khi truy cập hệ thống tệp

Route chứa tên tệp hoặc đường dẫn là trường hợp cần thận trọng vì quy tắc đường dẫn khác nhau giữa hệ điều hành, thư viện và filesystem.

Thiết kế ưu tiên:

- Client gửi một file ID ổn định.
- Backend tra cứu metadata tệp và quyền của actor.
- Backend lấy storage key do máy chủ quản lý.
- Storage layer chỉ truy cập vùng được cấu hình.
- Tệp được trả về sau khi xác minh quyền và loại nội dung.

Nếu nghiệp vụ bắt buộc nhận đường dẫn tương đối, cần chuẩn hóa bằng thư viện đường dẫn phù hợp, phân giải đường dẫn cuối cùng và xác minh nó nằm bên trong thư mục gốc được phép. Kiểm tra phải xét symlink và hành vi của filesystem nếu môi trường hỗ trợ chúng.

Không nên:

- Nối chuỗi tên tệp trực tiếp vào thư mục gốc rồi mở.
- Dựa vào việc xóa một vài chuỗi đặc biệt.
- Cho phép client chọn ổ đĩa, thư mục gốc hoặc đường dẫn tuyệt đối.
- Chạy ứng dụng bằng tài khoản có quyền đọc toàn bộ máy chủ.
- Trả về thông báo lỗi chứa đường dẫn nội bộ hoặc cấu trúc filesystem.

## 8. Các lớp trung gian cần thống nhất cách xử lý

Path parameter có thể được xử lý qua nhiều lớp trước khi tới ứng dụng:

~~~mermaid
flowchart LR
  client["Client / URL"] --> cdn["CDN / WAF"]
  cdn --> proxy["Reverse proxy"]
  proxy --> gateway["API gateway"]
  gateway --> router["Application router"]
  router --> middleware["Auth / validation middleware"]
  middleware --> handler["Route handler"]
  handler --> service["Business service"]
  service --> data["Database / storage / service"]
~~~

Mỗi lớp cần thống nhất về:

- Cách giải mã và chuẩn hóa path.
- Quy tắc route và dấu phân cách.
- Giới hạn kích thước URL và số segment.
- Xử lý request bất thường hoặc mơ hồ.
- Truyền identity và tenant context.
- Ghi log an toàn và correlation ID.

WAF có thể chặn một số mẫu đầu vào đáng ngờ nhưng không thay thế kiểm tra quyền trong backend. API gateway có thể xác thực token nhưng không nhất thiết biết tài nguyên cụ thể thuộc tenant nào. Route handler vẫn phải thực thi các kiểm soát thuộc trách nhiệm của nó.

## 9. Xây dựng inventory cho path parameter

Để quản lý bề mặt tấn công, cần lập danh mục route và parameter thay vì chỉ liệt kê hostname hoặc endpoint.

Các trường nên ghi nhận:

| Trường | Mục đích |
|---|---|
| Route pattern | Mẫu route, ví dụ /api/invoices/{invoice_id} |
| HTTP method | GET, POST, PATCH, DELETE hoặc phương thức khác |
| Parameter name | Tên biến, ví dụ invoice_id |
| Data type | UUID, integer, slug, date, filename |
| Source | Client, token context hoặc route lồng nhau |
| Purpose | Tài nguyên hoặc hành động được chọn |
| Authentication | Cơ chế xác thực bắt buộc |
| Authorization | Quyền cần kiểm tra trên đối tượng |
| Tenant scope | Quy tắc ràng buộc tenant/workspace |
| Downstream use | Database, filesystem, search hoặc service |
| Validation | Kiểu, độ dài, allowlist và chuẩn hóa |
| Owner | Nhóm sở hữu endpoint |
| Exposure | Public, partner, internal hoặc admin |
| Evidence / review | Kiểm thử, tài liệu và ngày xác minh |

Ví dụ inventory:

| Route | Parameter | Mục tiêu | Kiểm soát trọng tâm |
|---|---|---|---|
| GET /api/invoices/{invoice_id} | invoice_id UUID | Đọc hóa đơn | Tenant scope và quyền đọc trên invoice |
| PATCH /api/users/{user_id} | user_id UUID | Cập nhật hồ sơ | Quyền sửa đối tượng và trường được phép |
| GET /files/{file_id} | file_id UUID | Tải tệp | Quyền trên tệp và storage key phía máy chủ |
| GET /reports/{year}/{month} | year, month integer | Tạo báo cáo | Miền giá trị, quota và quyền báo cáo |
| POST /teams/{team_id}/projects/{project_id}/archive | Hai ID | Lưu trữ dự án | Quan hệ team-project, vai trò và trạng thái |

Inventory cần phản ánh cả route cũ, route phiên bản mới, endpoint nội bộ và route chỉ dùng cho quản trị. Route không được sử dụng nên được xác minh trước khi gỡ bỏ.

## 10. Kiểm thử path parameter có kiểm soát

Kiểm thử cần được thực hiện trên môi trường và tài khoản được phê duyệt. Dùng dữ liệu thử nghiệm có thể phân biệt rõ chủ sở hữu và tenant để xác minh kết quả.

### 10.1. Ma trận kiểm thử cơ bản

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Kiểu dữ liệu | ID sai định dạng | Từ chối với phản hồi kiểm soát |
| Độ dài | Giá trị vượt giới hạn | Từ chối trước khi xử lý tốn tài nguyên |
| Giá trị biên | Số âm, số quá lớn, ngày không hợp lệ | Từ chối hoặc xử lý theo quy tắc nghiệp vụ |
| Đối tượng | ID thuộc người dùng khác | Không tiết lộ hoặc cho phép truy cập |
| Tenant | ID thuộc tenant khác | Từ chối theo chính sách |
| Quan hệ phân cấp | Project không thuộc team trong path | Từ chối |
| Phương thức | Dùng method không được route hỗ trợ | Trả lỗi method phù hợp |
| Chuẩn hóa | Dấu phân cách hoặc encoding bất thường | Hành vi nhất quán, từ chối đầu vào mơ hồ |
| Tệp | Tên hoặc ID tệp không được phép | Không truy cập ra ngoài vùng lưu trữ |
| Tài nguyên | Parameter kích hoạt truy vấn lớn | Giới hạn kết quả, thời gian và quota |
| Cache | Hai tenant dùng cùng route và ID | Không trả chéo dữ liệu |
| Lỗi | Tài nguyên không tồn tại | Không tiết lộ đường dẫn hoặc thông tin nội bộ |

### 10.2. Kiểm thử quyền trên đối tượng

Chuẩn bị hai người dùng và hai tenant thử nghiệm. Tạo tài nguyên riêng cho từng người dùng, sau đó kiểm tra:

1. Người dùng A truy cập tài nguyên A với quyền phù hợp.
2. Người dùng A thay path parameter bằng ID tài nguyên B.
3. Người dùng A thử các hành động khác nhau như đọc, sửa, xóa và export.
4. Người dùng thuộc nhiều tenant chuyển ngữ cảnh và kiểm tra lại quyền.
5. Người dùng bị thu hồi membership thử sử dụng phiên hoặc token còn hiệu lực theo chính sách.
6. Các endpoint phụ sử dụng cùng ID cũng được kiểm tra.

Ghi lại actor, tenant, route, method, parameter đã che giấu khi cần, đối tượng thử nghiệm, kết quả mong đợi và kết quả thực tế.

### 10.3. Kiểm thử chuẩn hóa và route

Kiểm tra các dạng biểu diễn tương đương hoặc mơ hồ trong môi trường được phép. So sánh cách CDN, WAF, proxy và framework xử lý. Xác minh cùng một request không bị kiểm tra như một route nhưng thực thi ở route khác.

Với route truy cập tệp, dùng bộ dữ liệu kiểm thử trong thư mục cô lập để xác nhận không thể truy cập tệp nằm ngoài vùng cho phép. Không thử trên dữ liệu hoặc filesystem không thuộc phạm vi.

### 10.4. Kiểm thử hồi quy

Khi thay đổi router, framework, reverse proxy, WAF hoặc quy tắc chuẩn hóa, chạy lại bộ kiểm thử path parameter. Một bản cập nhật có thể thay đổi cách giải mã, route matching hoặc xử lý dấu phân cách.

## 11. Giám sát và ghi log

Log hỗ trợ phát hiện hành vi dò tìm tài nguyên và điều tra sự cố. Nên ghi:

- Route pattern và HTTP method.
- Kết quả xác thực và phân quyền.
- Mã lỗi hoặc lý do từ chối ở mức an toàn.
- Actor, tenant context và correlation ID.
- Loại tài nguyên hoặc ID đã được che giấu theo chính sách.
- Thời điểm, nguồn request và số lượng yêu cầu liên quan.

Tránh ghi token, cookie, secret, nội dung dữ liệu nhạy cảm hoặc toàn bộ path chứa thông tin cá nhân nếu không cần thiết. Path có thể chứa email, mã khách hàng hoặc thông tin định danh; cần có quy tắc masking và quyền truy cập log.

Các tín hiệu cần theo dõi:

- Một người dùng thử nhiều ID tài nguyên liên tiếp.
- Nhiều yêu cầu bị từ chối do tenant mismatch hoặc object ownership.
- Tần suất cao với parameter sai định dạng.
- Nhiều request nhắm vào route quản trị hoặc endpoint tải tệp.
- Mẫu truy cập khác thường vào tài nguyên nhạy cảm.
- Request có cách mã hóa hoặc chuẩn hóa bất thường.

Một lần truy cập bị từ chối không nhất thiết là tấn công. Cần tương quan nhiều sự kiện, bối cảnh người dùng và hành vi bình thường để giảm cảnh báo sai.

## 12. Nguyên tắc thiết kế an toàn

Khi thiết kế endpoint mới hoặc rà soát route hiện có, áp dụng các nguyên tắc:

1. Xem mọi path parameter từ client là dữ liệu không tin cậy.
2. Định nghĩa kiểu, độ dài, miền giá trị và tập ký tự cho từng parameter.
3. Dùng route constraint rõ ràng và tránh route mơ hồ.
4. Chuẩn hóa path một cách nhất quán giữa proxy, gateway và ứng dụng.
5. Xác thực danh tính trước khi xử lý hành động cần bảo vệ.
6. Kiểm tra quyền trên đúng đối tượng, tenant và hành động ở backend.
7. Không dùng ID khó đoán làm cơ chế phân quyền.
8. Dùng truy vấn có tham số và API thư viện an toàn tại các thành phần tiêu thụ.
9. Dùng ID tệp và storage key do máy chủ quản lý thay vì tin đường dẫn từ client.
10. Giới hạn thời gian, kích thước, số lượng kết quả và tài nguyên tính toán.
11. Ghi log đủ để điều tra nhưng tránh lưu secret và dữ liệu nhạy cảm.
12. Kiểm thử lại khi thay đổi route, proxy, framework hoặc chính sách truy cập.

## 13. Checklist rà soát endpoint

Trước khi đưa endpoint vào production, hãy kiểm tra:

- [ ] Route pattern và HTTP method được xác định rõ.
- [ ] Mỗi path parameter có kiểu dữ liệu và giới hạn cụ thể.
- [ ] Giá trị được phân tích và chuẩn hóa nhất quán.
- [ ] Route tĩnh và động không xung đột ngoài dự kiến.
- [ ] Backend xác thực danh tính và kiểm tra quyền trên từng đối tượng.
- [ ] Quan hệ tài nguyên cha-con và tenant được xác minh.
- [ ] Parameter không được nối trực tiếp vào SQL, shell hoặc biểu thức không an toàn.
- [ ] Truy cập tệp dùng storage key do máy chủ quản lý hoặc kiểm tra containment.
- [ ] Cache key và dữ liệu trả về được phân tách theo quyền/tenant khi cần.
- [ ] Có giới hạn kích thước, thời gian, pagination và quota.
- [ ] Log không chứa token, secret hoặc thông tin nhạy cảm không cần thiết.
- [ ] Có kiểm thử quyền chéo đối tượng, chéo tenant và kiểm thử hồi quy.
- [ ] Owner và bằng chứng xác minh được cập nhật trong inventory.

## 14. Ví dụ thực hành: rà soát route tải hóa đơn

Giả sử một ứng dụng có endpoint GET /api/invoices/{invoice_id}. Mục tiêu là cho phép người dùng xem hóa đơn thuộc tenant của họ.

Quy trình rà soát:

1. Xác định route, method, kiểu ID và nhóm người dùng được phép.
2. Xác minh middleware xác thực cung cấp danh tính và tenant context đáng tin cậy.
3. Kiểm tra handler phân tích ID theo kiểu đã định.
4. Kiểm tra truy vấn chỉ tìm hóa đơn trong tenant context hiện tại.
5. Xác minh quyền đọc trên hóa đơn và các trường dữ liệu được trả về.
6. Kiểm tra endpoint tải PDF, preview, export và lịch sử có cùng chính sách.
7. Kiểm tra cache không trả phản hồi của tenant khác.
8. Kiểm thử với hai tenant và các vai trò khác nhau.
9. Xem log để bảo đảm sự kiện truy cập và từ chối được ghi nhận an toàn.
10. Ghi kết quả, owner, bằng chứng và ngày rà soát tiếp theo.

Nếu phát hiện API chỉ kiểm tra người dùng đã đăng nhập mà không kiểm tra quyền trên hóa đơn, cần sửa kiểm soát ở backend, bổ sung kiểm thử hồi quy và đánh giá các endpoint khác dùng cùng mô hình truy cập.

## 15. Những sai lầm thường gặp

- **Tin tưởng path parameter:** cho rằng ID hoặc slug do client gửi lên là hợp lệ và được phép truy cập.
- **Chỉ xác thực đăng nhập:** bỏ qua quyền trên đối tượng hoặc quan hệ tenant.
- **Dựa vào ID khó đoán:** xem UUID hoặc mã ngẫu nhiên như một biện pháp authorization.
- **Kiểm tra chuỗi trước khi chuẩn hóa:** bỏ sót cách diễn giải khác ở proxy hoặc framework.
- **Nối parameter vào đường dẫn tệp:** tạo nguy cơ path traversal và truy cập ngoài thư mục.
- **Dùng route động quá rộng:** khiến request đi vào handler không mong muốn.
- **Bỏ qua endpoint phụ:** bảo vệ route đọc chính nhưng quên preview, export, download hoặc bulk action.
- **Cache thiếu phạm vi:** trả dữ liệu giữa người dùng hoặc tenant.
- **Không giới hạn tài nguyên:** cho phép parameter kích hoạt truy vấn hoặc xử lý quá tốn kém.
- **Log toàn bộ URL:** vô tình lưu thông tin cá nhân hoặc định danh nhạy cảm.
- **Không kiểm thử sau thay đổi hạ tầng:** proxy hoặc framework mới có thể làm thay đổi cách xử lý path.

## 16. Tự kiểm tra

1. Path parameter khác query parameter ở vị trí và cách router sử dụng như thế nào?
2. Vì sao kiểm tra định dạng ID không đủ để ngăn IDOR hoặc BOLA?
3. Path traversal có thể xuất hiện khi parameter được dùng để mở tệp ra sao?
4. Vì sao proxy, WAF và backend cần thống nhất cách giải mã và chuẩn hóa path?
5. Với route lồng nhau, cần xác minh những quan hệ nào giữa tài nguyên?
6. Những endpoint phụ nào cần được kiểm thử cùng route chính?

Path parameter là điểm vào quan trọng vì nó thường quyết định tài nguyên và hành động mà ứng dụng thực hiện. Khi route được định nghĩa rõ, dữ liệu được chuẩn hóa nhất quán, quyền được kiểm tra trên đúng đối tượng và mọi thành phần tiêu thụ đều xử lý an toàn, tổ chức có thể giảm nguy cơ truy cập chéo dữ liệu, path traversal và sai lệch trong định tuyến.
