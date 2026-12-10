# Pagination, sorting, filtering và tính ổn định kết quả

API trả về danh sách thường phải hỗ trợ phân trang, sắp xếp và lọc để client có thể truy vấn tập dữ liệu lớn theo cách có kiểm soát. Ba chức năng này liên quan chặt chẽ: bộ lọc xác định tập bản ghi cần xem, sắp xếp xác định thứ tự, còn phân trang chọn một phần của tập đã được sắp xếp. Nếu hợp đồng không xác định rõ thứ tự, cách tính tổng, giới hạn trang hoặc hành vi khi dữ liệu thay đổi, client có thể bỏ sót bản ghi, nhận trùng bản ghi hoặc hiển thị kết quả không nhất quán.

Thiết kế test cho API danh sách vì vậy không chỉ kiểm tra một request có trả về HTTP thành công hay không. Cần xác minh quan hệ giữa các trang, thứ tự bản ghi, tác động của filter, metadata phân trang và khả năng lặp lại kết quả. Những kiểm tra này cần dựa trên hợp đồng API và quy tắc nghiệp vụ, với đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng.

Trong **VALIDATION_TESTING_TEST_DESIGN**, bài viết này trình bày cách thiết kế test cho pagination, sorting, filtering và tính ổn định kết quả; bao gồm offset pagination, cursor/keyset pagination, thứ tự sắp xếp xác định, tổ hợp bộ lọc, dữ liệu biên, thay đổi dữ liệu giữa các lần truy vấn và các trường hợp lỗi.

## 1. Mô hình xử lý của một API danh sách

Một API danh sách thường có thể được hiểu theo thứ tự logic:

1. Xác định phạm vi dữ liệu người gọi được phép xem.
2. Áp dụng các điều kiện lọc.
3. Sắp xếp tập kết quả theo một thứ tự xác định.
4. Chọn trang hoặc đoạn dữ liệu cần trả về.
5. Tạo metadata như total count, next cursor hoặc liên kết trang.

Thứ tự xử lý này rất quan trọng. Nếu phân trang trước rồi mới lọc, một trang có thể trả về ít bản ghi dù các trang sau vẫn có bản ghi phù hợp; tổng số bản ghi cũng có thể sai. Nếu tính total count trước khi áp dụng quyền truy cập hoặc filter, API có thể tiết lộ thông tin ngoài phạm vi được phép.

~~~text
Request
  -> Validate query parameters
  -> Apply authorization / tenant scope
  -> Apply filters
  -> Apply deterministic sorting
  -> Apply pagination
  -> Build response and pagination metadata
~~~

Với mỗi bước, xác định điều kiện đầu vào và kết quả kỳ vọng. Test không nên chỉ kiểm tra danh sách data; cần kiểm tra cả total, page metadata, cursor, links và các trường phụ thuộc hợp đồng.

## 2. Chốt hợp đồng truy vấn trước khi viết test

Các API khác nhau có thể dùng tên tham số và quy ước khác nhau. Ví dụ, một API dùng page bắt đầu từ 1, API khác dùng offset bắt đầu từ 0; một API mặc định sort theo createdAt giảm dần, API khác yêu cầu client truyền sort. Không được suy đoán quy ước từ tên tham số.

Hợp đồng cần xác định ít nhất:

| Thành phần | Câu hỏi cần được trả lời |
|---|---|
| Page / offset | Page bắt đầu từ 0 hay 1? Offset tính theo số bản ghi hay số trang? |
| Page size / limit | Giá trị mặc định và giới hạn tối đa là bao nhiêu? Có cho phép size bằng 0 không? |
| Cursor | Cursor có opaque không? Có hết hạn hoặc gắn với filter/sort context không? |
| Default sort | Nếu client không truyền sort, thứ tự mặc định là gì? |
| Sort fields | Những trường nào được phép sắp xếp? Có hỗ trợ nhiều trường không? |
| Sort direction | Giá trị asc/desc được viết thế nào? Mặc định là gì? |
| Tie-breaker | Khi hai bản ghi có cùng giá trị sort, trường nào xác định thứ tự cuối cùng? |
| Filter syntax | Dùng equality, range, prefix, list hay toán tử nào? |
| Filter combination | Nhiều filter kết hợp bằng AND hay OR? Có nhóm điều kiện không? |
| Null handling | Giá trị null đứng đầu hay cuối khi sort? Filter null được biểu diễn thế nào? |
| Count semantics | total là số bản ghi sau filter hay số bản ghi của toàn bộ resource? |
| Consistency | Các trang có cần cùng một snapshot dữ liệu không? |
| Error behavior | Tham số sai trả status và error schema nào? |

Nếu hợp đồng chưa định nghĩa một điểm ảnh hưởng đến tính đúng đắn, hãy ghi nhận khoảng trống cần làm rõ. Test không nên tự đặt ra expected result cho quy tắc chưa được xác nhận.

## 3. Offset pagination

Offset pagination chọn bản ghi bằng vị trí bắt đầu và số lượng cần lấy. Ví dụ, với page size bằng 20, trang đầu lấy offset 0, trang tiếp theo lấy offset 20.

~~~http
GET /orders?offset=20&limit=20
~~~

Một số API dùng page và size:

~~~http
GET /orders?page=2&size=20
~~~

Phải xác định rõ page bắt đầu từ 0 hay 1 và cách chuyển page thành offset. Với page bắt đầu từ 1, offset thường là (page - 1) * size; với page bắt đầu từ 0, offset thường là page * size.

### 3.1. Trường hợp cơ bản cần kiểm tra

- Trang đầu tiên.
- Trang giữa có đủ số phần tử.
- Trang cuối có ít phần tử hơn page size.
- Trang cuối có đúng page size phần tử.
- Tập kết quả rỗng.
- Offset bằng 0.
- Offset đúng tại vị trí cuối tập dữ liệu.
- Offset vượt quá số bản ghi hiện có.
- Limit bằng giá trị mặc định và bằng giới hạn tối đa.

### 3.2. Ví dụ kiểm tra tập dữ liệu 45 bản ghi

Với limit bằng 20 và dữ liệu đã được sắp xếp ổn định:

| Request | Offset | Số phần tử kỳ vọng |
|---|---:|---:|
| Trang 1 | 0 | 20 |
| Trang 2 | 20 | 20 |
| Trang 3 | 40 | 5 |
| Trang 4 | 60 | 0 |

Nếu API trả total count, giá trị total phải là 45 trong cả bốn response nếu dữ liệu không thay đổi và count được định nghĩa sau filter. Trang 4 vẫn có thể trả metadata page hợp lệ dù danh sách data rỗng.

### 3.3. Giá trị page và limit không hợp lệ

Hãy kiểm tra page âm, limit âm, limit bằng 0, page quá lớn, limit vượt max và giá trị không phải số. Hợp đồng có thể quy định từ chối, dùng giá trị mặc định hoặc clamp về giới hạn. Test phải xác minh chính sách cụ thể.

Không nên âm thầm giả định limit vượt max sẽ tự động bị cắt về max. Nếu API trả lỗi 400, expected result phải xác minh status, error code và không truy vấn dữ liệu ngoài dự kiến. Nếu API clamp, kiểm tra metadata phản ánh limit thực tế đã áp dụng.

## 4. Cursor và keyset pagination

Cursor pagination trả về một token đại diện cho vị trí tiếp tục trong tập đã sắp xếp. Client dùng cursor để lấy trang tiếp theo thay vì tính offset.

~~~http
GET /orders?limit=20
~~~

Response minh họa:

~~~json
{
  "data": [
    { "id": "O-104", "createdAt": "2026-12-01T10:00:00Z" },
    { "id": "O-103", "createdAt": "2026-12-01T09:58:00Z" }
  ],
  "pageInfo": {
    "nextCursor": "opaque-token",
    "hasNextPage": true
  }
}
~~~

Request tiếp theo:

~~~http
GET /orders?limit=20&after=opaque-token
~~~

Trong keyset pagination, cursor thường được xây dựng từ giá trị của trường sort và một tie-breaker duy nhất. Ví dụ, nếu sort theo createdAt giảm dần rồi id giảm dần, điều kiện lấy trang tiếp theo phải tiếp tục sau cặp giá trị của bản ghi cuối trang trước.

### 4.1. Hành vi cursor cần kiểm tra

- Cursor hợp lệ trả đúng đoạn tiếp theo, không lặp bản ghi cuối của trang trước.
- Cursor rỗng hoặc vắng mặt trả trang đầu theo hợp đồng.
- Cursor sai định dạng, bị sửa hoặc không còn hợp lệ được xử lý đúng.
- Cursor được dùng với filter hoặc sort khác có bị từ chối hay không.
- Cursor hết hạn được xử lý theo chính sách.
- Trang cuối trả nextCursor null hoặc hasNextPage false theo hợp đồng.
- Cursor không làm lộ thông tin nội bộ hoặc dữ liệu nhạy cảm.

Cursor thường nên được xem là opaque đối với client. Client không nên phải giải mã hoặc tự tạo token. Nếu cursor được ký hoặc mã hóa, test cần kiểm tra token bị thay đổi không thể tạo ra một vị trí truy vấn tùy ý.

### 4.2. Cursor gắn với filter và sort

Cursor chỉ có ý nghĩa trong ngữ cảnh truy vấn đã tạo ra nó. Nếu cursor được phát hành cho sort theo createdAt và filter status=PAID, dùng lại với sort theo total hoặc filter status=CANCELLED có thể làm kết quả sai hoặc bỏ sót dữ liệu.

Hợp đồng cần xác định cursor có chứa hoặc tham chiếu fingerprint của filter/sort context hay không. Test nên thử dùng cursor cũ với:

- Filter khác.
- Sort field khác.
- Sort direction khác.
- Tenant hoặc phạm vi quyền khác.
- Phiên bản API hoặc schema khác nếu cursor có phụ thuộc.

Expected result có thể là từ chối cursor không tương thích hoặc tạo truy vấn theo quy tắc được tài liệu hóa. Không nên chấp nhận token cũ một cách âm thầm nếu điều đó làm sai thứ tự hoặc phạm vi dữ liệu.

## 5. Sắp xếp xác định và thứ tự ổn định

Một API phân trang cần thứ tự xác định. Nếu nhiều bản ghi có cùng giá trị ở trường sort chính mà không có tie-breaker, database có thể trả chúng theo thứ tự khác nhau giữa các lần truy vấn. Điều này có thể làm bản ghi bị lặp hoặc bị bỏ qua ở ranh giới giữa hai trang.

Ví dụ, sort theo createdAt giảm dần nhưng có 5 đơn cùng timestamp. Thứ tự giữa 5 đơn này không được xác định nếu không có trường phụ.

### 5.1. Dùng tie-breaker duy nhất

Một thứ tự xác định có thể là:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

created_at là khóa sort nghiệp vụ; id là tie-breaker duy nhất. Với cùng tập dữ liệu, thứ tự phải giống nhau qua các lần truy vấn.

Khi thiết kế test:

- Tạo nhiều bản ghi có cùng giá trị ở trường sort chính.
- Chia chúng qua ranh giới trang.
- Gọi lại cùng truy vấn nhiều lần.
- Ghép các trang và xác minh không trùng, không thiếu ID.
- Xác minh thứ tự tie-breaker đúng với chiều đã quy định.

### 5.2. Thứ tự null

Nếu trường sort có thể null, hợp đồng phải xác định null đứng đầu hay cuối. Cách xử lý null có thể khác giữa database hoặc cấu hình sort.

Seed test nên có:

- Bản ghi có giá trị sort null.
- Bản ghi có giá trị nhỏ nhất.
- Bản ghi có giá trị lớn nhất.
- Nhiều bản ghi cùng giá trị.

Sau đó kiểm tra thứ tự tăng và giảm theo chính sách null. Không suy luận rằng đổi từ asc sang desc luôn tự động đảo vị trí null nếu hợp đồng không nói rõ.

### 5.3. Kiểu dữ liệu và collation

Sắp xếp chuỗi có thể phụ thuộc collation, chữ hoa/thường, dấu và locale. Sắp xếp số phải theo giá trị số, không phải thứ tự từ điển. Ngày giờ cần so sánh theo thời điểm hoặc quy tắc múi giờ được xác định.

Ví dụ, chuỗi "2", "10", "100" nếu sort từ điển có thể khác thứ tự số học. Test cần dùng dữ liệu phân biệt được hai cách xử lý và xác minh theo kiểu dữ liệu của trường.

### 5.4. Nhiều trường sort

Nếu API hỗ trợ sort nhiều trường, kiểm tra:

- Thứ tự ưu tiên trường sort.
- Hướng riêng cho từng trường.
- Tie-breaker cuối cùng.
- Trường lặp lại hoặc sort field không hợp lệ.
- Tên trường có ký tự đặc biệt hoặc cố gắng đưa biểu thức không được phép.

Chỉ cho phép sort theo danh sách trường được API công bố. Không nối trực tiếp tên trường client gửi vào câu SQL hoặc biểu thức truy vấn mà không kiểm tra allowlist.

## 6. Filtering và cách kết hợp điều kiện

Filter xác định tập bản ghi được xem trước khi pagination. Mỗi filter cần định nghĩa kiểu so sánh, cách chuẩn hóa, giá trị hợp lệ và cách kết hợp với filter khác.

Ví dụ:

~~~http
GET /orders?status=PAID&customerId=C-100
~~~

Nếu hợp đồng quy định nhiều filter kết hợp bằng AND, kết quả phải thỏa cả status=PAID và customerId=C-100. Nếu hỗ trợ OR hoặc nhóm điều kiện, cú pháp và thứ tự ưu tiên phải được mô tả rõ.

### 6.1. Các dạng filter phổ biến

| Dạng | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Equality | status=PAID | Khớp chính xác enum hoặc giá trị |
| Multi-value | status=PAID,SHIPPED | Quy tắc OR trong cùng trường hoặc cú pháp list |
| Range | createdFrom, createdTo | Bao gồm hay loại trừ hai biên |
| Prefix | nameStartsWith=An | Phân biệt hoa/thường, dấu và collation |
| Contains | descriptionContains=blue | Escape ký tự đặc biệt và hiệu năng |
| Boolean | active=true | Cách parse true/false và giá trị sai |
| Null / exists | ownerIsNull=true | Phân biệt null, vắng mặt và chuỗi rỗng |
| Nested field | address.city=Hanoi | Quy tắc truy cập trường lồng nhau và quyền dữ liệu |

### 6.2. Kết hợp nhiều filter

Với hai điều kiện A và B, nếu hợp đồng là AND thì kết quả phải nằm trong giao của hai tập; nếu OR thì kết quả nằm trong hợp. Test cần tạo dữ liệu sao cho có bản ghi chỉ thỏa A, chỉ thỏa B, thỏa cả hai và không thỏa điều kiện nào.

| Bản ghi | Thỏa A | Thỏa B | Kỳ vọng với AND | Kỳ vọng với OR |
|---|---|---|---|---|
| R1 | Có | Có | Có | Có |
| R2 | Có | Không | Không | Có |
| R3 | Không | Có | Không | Có |
| R4 | Không | Không | Không | Không |

Đây là cách phát hiện lỗi ghép điều kiện sai, ví dụ backend vô tình dùng OR thay cho AND hoặc ngược lại.

### 6.3. Filter range và giá trị biên

Với khoảng thời gian hoặc số tiền, xác định toán tử ở mỗi đầu mút. Ví dụ, createdAt từ T1 đến T2 có thể là khoảng đóng [T1, T2], nửa mở [T1, T2) hoặc quy tắc khác.

Tạo bản ghi:

- Ngay trước T1.
- Đúng tại T1.
- Ngay sau T1.
- Ngay trước T2.
- Đúng tại T2.
- Ngay sau T2.

Expected result phải phù hợp toán tử. Với timestamp có độ chính xác mili giây hoặc micro giây, cần tạo dữ liệu theo độ chính xác được lưu và so sánh.

### 6.4. Filter vắng mặt, null và giá trị rỗng

Ba trạng thái này có thể khác nhau:

- Tham số không được gửi.
- Tham số được gửi nhưng không có giá trị.
- Tham số được gửi với chuỗi rỗng hoặc giá trị null theo encoding.

Hợp đồng cần nêu rõ API bỏ qua filter, lọc theo null hay trả lỗi. Không được mặc định chúng tương đương nhau.

### 6.5. Encoding và ký tự đặc biệt

Test các giá trị có dấu cách, dấu phẩy, dấu cộng, dấu phần trăm, dấu nháy, Unicode và ký tự cần URL encode. Kiểm tra client gửi đúng encoding và server parse thành đúng giá trị. Nếu filter hỗ trợ danh sách phân tách bằng dấu phẩy, cần có cách biểu diễn một giá trị chứa dấu phẩy hoặc quy tắc escape rõ ràng.

## 7. Kết hợp filter, sort và pagination

Một lỗi thường xuất hiện khi từng chức năng hoạt động riêng nhưng kết hợp với nhau lại sai. Ví dụ, API sort đúng khi không phân trang, phân trang đúng khi không filter, nhưng khi dùng cả ba thì thứ tự hoặc total bị sai.

Hãy kiểm tra các quan hệ:

- Filter được áp dụng trước khi tính total và chia trang.
- Sort được áp dụng trước khi chọn đoạn trang.
- Các trang dùng cùng filter và sort context.
- Cursor hoặc page token không bị dùng nhầm với query khác.
- Total count phản ánh đúng tập sau filter và trước pagination nếu hợp đồng định nghĩa như vậy.
- Các trường sort/filter không làm thay đổi phạm vi quyền truy cập.

Ví dụ, dataset có 100 đơn, trong đó 30 đơn PAID. Request lọc PAID với limit 10 phải trả total=30 và tối đa 10 bản ghi. Không được trả total=100 nếu total được định nghĩa là số bản ghi sau filter.

### 7.1. Kiểm tra tổng hợp các trang

Với dataset cố định:

1. Gọi tất cả các trang bằng cùng filter và sort.
2. Ghép các ID theo thứ tự trả về.
3. Xác minh số ID bằng total nếu toàn bộ tập được duyệt.
4. Xác minh không có ID trùng.
5. Xác minh không thiếu ID thuộc tập filter.
6. Xác minh thứ tự toàn cục đúng, không chỉ thứ tự trong từng trang.

Nếu API có cursor, tiếp tục cho tới hasNextPage=false hoặc nextCursor rỗng theo hợp đồng. Có thể đặt giới hạn số vòng trong test để phát hiện lỗi cursor lặp vô hạn.

## 8. Tính ổn định khi dữ liệu thay đổi giữa các trang

Thứ tự xác định không tự bảo đảm các trang ổn định nếu dữ liệu thay đổi giữa hai request. Offset pagination đặc biệt nhạy với insert và delete ở phía trước offset.

Ví dụ, client lấy trang đầu gồm A, B, C với limit=3. Trước khi lấy trang hai, một bản ghi X mới được chèn lên đầu danh sách. Nếu client tiếp tục dùng offset=3, kết quả có thể là C, D, E; bản ghi C bị lặp.

Nếu một bản ghi bị xóa ở trước offset, client có thể bỏ qua một bản ghi mà trước đó lẽ ra thuộc trang hai. Đây không nhất thiết là lỗi nếu hợp đồng cho phép mỗi trang phản ánh trạng thái mới nhất; nhưng phải được xác định và kiểm thử rõ.

### 8.1. Các mô hình consistency

| Mô hình | Ý nghĩa | Kỳ vọng khi dữ liệu thay đổi |
|---|---|---|
| Live / best effort | Mỗi request đọc trạng thái hiện tại | Có thể xuất hiện trùng hoặc thiếu khi duyệt nhiều trang bằng offset; hợp đồng cần mô tả |
| Snapshot pagination | Các trang cùng phản ánh một snapshot | Không trùng/thiếu do insert/delete sau snapshot trong thời hạn snapshot |
| Keyset pagination | Tiếp tục dựa trên khóa sort của bản ghi cuối | Ít bị dịch chuyển do insert trước cursor, nhưng cập nhật sort key vẫn có thể ảnh hưởng |
| Versioned cursor | Cursor chứa snapshot/version hoặc watermark | Tiếp tục theo một phiên bản dữ liệu được xác định nếu hệ thống hỗ trợ |

Không có mô hình nào tự động phù hợp cho mọi API. Chọn theo yêu cầu nghiệp vụ, chi phí lưu snapshot, tần suất cập nhật và mức chấp nhận dữ liệu thay đổi.

### 8.2. Test với insert, delete và update

Thiết kế các tình huống:

- Chèn bản ghi mới đứng trước vị trí offset hiện tại.
- Chèn bản ghi mới đứng sau vị trí hiện tại.
- Xóa một bản ghi ở trang trước.
- Xóa một bản ghi ở trang chưa đọc.
- Cập nhật trường sort khiến bản ghi di chuyển vị trí.
- Cập nhật trường filter khiến bản ghi vào hoặc ra khỏi tập kết quả.

Với snapshot pagination, expected result phải giữ snapshot cũ theo hợp đồng. Với live pagination, expected result cần phản ánh chính sách hiện tại; không nên áp đặt snapshot nếu API không cam kết.

### 8.3. Cursor/keyset khi dữ liệu thay đổi

Keyset pagination thường tránh một số dịch chuyển do insert/delete trước vị trí cursor, nhưng vẫn cần test trường sort có thể cập nhật. Nếu createdAt bất biến và id là tie-breaker, việc thêm bản ghi mới có createdAt sau cursor có thể không ảnh hưởng các trang đã duyệt; nếu sort theo updatedAt, bản ghi có thể di chuyển qua cursor.

Test phải dùng chính trường sort của API và xác minh chính sách với bản ghi thay đổi khóa sort. Không suy luận rằng cursor pagination luôn tạo snapshot nhất quán.

## 9. Quyền truy cập và phạm vi dữ liệu

Filter do client gửi không thay thế phạm vi quyền truy cập. API phải áp dụng tenant, owner, organization hoặc access scope từ danh tính đã xác thực trước khi trả dữ liệu.

Các test quan trọng:

- Người dùng A không thể xem bản ghi của tenant B bằng cách đổi filter.
- total count không tiết lộ số bản ghi ngoài phạm vi.
- Cursor của người dùng hoặc tenant khác không được dùng để truy cập dữ liệu.
- Sort/filter theo trường nhạy cảm chỉ được cho phép nếu hợp đồng và quyền truy cập cho phép.
- Filter lồng nhau không bỏ qua điều kiện phân quyền.
- Export hoặc endpoint danh sách lớn áp dụng cùng phạm vi quyền như endpoint thông thường.

Nếu API hỗ trợ sort theo trường không được phép, cần trả lỗi theo hợp đồng hoặc bỏ qua theo chính sách đã công bố. Không được để tên trường tùy ý dẫn tới truy vấn dữ liệu nhạy cảm hoặc injection.

## 10. Test case mẫu cho pagination, sorting và filtering

Ví dụ dưới đây giả định API danh sách đơn hàng dùng page bắt đầu từ 1, size mặc định 20, tối đa 100; sort mặc định createdAt giảm dần rồi id giảm dần; filter status và customerId kết hợp bằng AND; total là số bản ghi sau filter và trước pagination. Các giả định này cần được thay bằng hợp đồng thật của hệ thống.

| Test ID | Đầu vào / điều kiện | Kết quả kỳ vọng |
|---|---|---|
| API-LIST-001 | Không truyền page/size | Dùng mặc định theo hợp đồng; metadata phản ánh giá trị áp dụng |
| API-LIST-002 | page=1, size=20, có 45 bản ghi | Trả 20 bản ghi đầu |
| API-LIST-003 | page=3, size=20, có 45 bản ghi | Trả 5 bản ghi cuối |
| API-LIST-004 | page=4, size=20, có 45 bản ghi | data rỗng, metadata hợp lệ, total=45 |
| API-LIST-005 | page=0 | Trả lỗi validation theo hợp đồng giả định page bắt đầu từ 1 |
| API-LIST-006 | size=101 | Trả lỗi validation vì vượt max size=100 theo hợp đồng giả định |
| API-SORT-001 | sort=createdAt, direction=desc | Thứ tự thời gian giảm dần |
| API-SORT-002 | Nhiều bản ghi cùng createdAt | id tie-breaker tạo thứ tự ổn định |
| API-SORT-003 | sort field không nằm trong allowlist | Trả lỗi validation theo hợp đồng |
| API-SORT-004 | Trường sort có null | Null đứng đúng vị trí theo hợp đồng |
| API-FILTER-001 | status=PAID | Mọi bản ghi đều có status PAID |
| API-FILTER-002 | status=PAID và customerId=C-100 | Mọi bản ghi thỏa cả hai điều kiện |
| API-FILTER-003 | createdFrom đúng timestamp biên | Bao gồm/loại trừ đúng theo quy tắc khoảng |
| API-FILTER-004 | Filter không có kết quả | data rỗng, total=0 |
| API-COMBO-001 | Filter + sort + pagination | Thứ tự và total đúng trên tập sau filter |
| API-COMBO-002 | Duyệt toàn bộ trang trên dataset cố định | Không trùng, không thiếu, đúng thứ tự toàn cục |
| API-CURSOR-001 | Dùng nextCursor nhận từ trang trước | Tiếp tục đúng sau bản ghi cuối, không lặp |
| API-CURSOR-002 | Dùng cursor với filter khác | Trả lỗi cursor không tương thích vì cursor gắn với filter/sort context |
| API-CURSOR-003 | Cursor sai hoặc bị sửa | Trả lỗi có kiểm soát, không truy cập dữ liệu tùy ý |
| API-CONS-001 | Insert trước offset giữa hai request | Hành vi phù hợp consistency model đã công bố |
| API-CONS-002 | Update sort key của bản ghi chưa đọc | Bản ghi xuất hiện hoặc không xuất hiện theo chính sách đã định |
| API-AUTH-001 | Đổi filter để yêu cầu tenant khác | Không trả dữ liệu ngoài phạm vi; total cũng không rò rỉ |

Mỗi test cần fixture có ID ổn định và expected result cụ thể. Nếu test phụ thuộc thời gian, dùng clock hoặc timestamp cố định. Nếu test kiểm tra consistency khi dữ liệu thay đổi, ghi rõ thứ tự thao tác và trạng thái trước/sau từng request.

## 11. Tạo dữ liệu kiểm thử có khả năng phân biệt lỗi

Dataset test nên được thiết kế để phân biệt được lỗi sort, filter và pagination. Nếu mọi bản ghi có giá trị sort khác nhau và mọi filter chỉ khớp một bản ghi, test có thể bỏ sót tie-breaker hoặc lỗi kết hợp điều kiện.

Nên tạo dữ liệu có:

- Nhiều bản ghi cùng giá trị sort chính.
- Giá trị null nếu trường cho phép.
- Bản ghi nằm ngay hai phía của biên filter.
- Bản ghi thỏa A, thỏa B, thỏa cả hai và không thỏa điều kiện nào.
- Số lượng bản ghi nhỏ hơn, bằng và lớn hơn page size.
- Dữ liệu trải qua nhiều trang và ranh giới trang có giá trị trùng sort key.
- Bản ghi thuộc nhiều tenant/owner để kiểm tra phạm vi quyền.
- Trường sort dạng chuỗi, số và ngày giờ với giá trị dễ phát hiện thứ tự sai.

Tránh dataset quá đơn giản như chỉ có ba bản ghi với timestamp khác nhau. Dataset cần đủ cấu trúc để phơi bày lỗi nhưng vẫn nhỏ để kết quả có thể kiểm tra bằng mắt.

## 12. Kiểm tra metadata và response contract

Ngoài danh sách data, kiểm tra các trường metadata:

| Trường | Nội dung cần xác minh |
|---|---|
| total / totalCount | Đếm đúng tập sau filter và trong phạm vi quyền |
| page / size | Phản ánh giá trị yêu cầu hoặc giá trị đã chuẩn hóa |
| offset / limit | Không nhầm đơn vị và không vượt giới hạn |
| hasNextPage | Đúng với số dữ liệu còn lại theo consistency model |
| nextCursor / previousCursor | Có giá trị đúng khi còn trang; không tạo cursor giả ở trang cuối |
| links | URL tiếp theo giữ nguyên filter và sort cần thiết |
| sort metadata | Phản ánh thứ tự thực tế hoặc quy ước mặc định |
| appliedFilters | Nếu được trả về, phải phản ánh filter đã áp dụng sau chuẩn hóa |

Nếu API trả cả totalPages, xác minh công thức làm tròn lên và trường hợp total=0. Nếu size=0 được cho phép, phải xác định totalPages và hasNextPage; tốt hơn là quy định rõ hành vi để client không phải suy đoán.

## 13. Kiểm tra lỗi và tính an toàn của tham số truy vấn

Query parameter là đầu vào do client kiểm soát. Ngoài validation nghiệp vụ, cần kiểm tra:

- Kiểu dữ liệu sai, giá trị trống và tham số lặp.
- Sort field hoặc filter field không được phép.
- Direction không thuộc enum.
- Cú pháp range sai hoặc from lớn hơn to.
- Giá trị list có phần tử rỗng hoặc trùng.
- Ký tự URL encoding không hợp lệ.
- Chuỗi quá dài hoặc số lượng filter vượt giới hạn.
- Cursor sai định dạng hoặc không thuộc user/tenant hiện tại.
- Tên trường chứa cú pháp truy vấn hoặc ký tự có nguy cơ injection.

API cần từ chối hoặc xử lý theo hợp đồng mà không làm lộ câu truy vấn nội bộ, stack trace, dữ liệu ngoài quyền hoặc thông tin cursor nhạy cảm. Test có thể kiểm tra error code và schema lỗi ổn định, không nên phụ thuộc vào thông báo kỹ thuật chi tiết dễ thay đổi.

## 14. Hiệu năng và giới hạn vận hành

Pagination được thiết kế một phần để kiểm soát kích thước response và chi phí truy vấn. Functional test nên xác minh giới hạn page size và hành vi khi tham số lớn. Performance test riêng có thể đo:

- Thời gian truy vấn ở trang đầu và trang sâu.
- Chi phí offset lớn so với keyset pagination.
- Index có hỗ trợ filter và sort phổ biến không.
- Count query có chi phí đáng kể không.
- Kích thước response và thời gian serialize.
- Tác động của nhiều filter hoặc sort nhiều trường.

Không nên biến một ngưỡng thời gian tùy ý thành expected result của functional test. Nếu có SLA, ghi rõ môi trường, tải, percentile, dataset size và tiêu chí đo. Với page size lớn, test xác minh API không vượt giới hạn công bố và không trả dữ liệu vượt quyền.

## 15. Quy trình thiết kế và thực hiện test

1. **Đọc hợp đồng API:** chốt quy ước page/offset/cursor, sort, filter, total và consistency.
2. **Tạo dataset có chủ đích:** chuẩn bị tie, null, biên, tổ hợp filter, nhiều trang và nhiều tenant.
3. **Thiết kế test riêng cho từng tính năng:** pagination, sorting và filtering.
4. **Thiết kế test kết hợp:** filter trước count, sort trước pagination và cursor context.
5. **Thiết kế test ổn định:** gọi lặp, ghép trang, kiểm tra insert/delete/update giữa các lần gọi.
6. **Thiết kế negative tests:** tham số sai, cursor không hợp lệ, trường sort/filter không cho phép.
7. **Kiểm tra quyền:** xác minh data và metadata đều nằm trong scope.
8. **Chạy và đối chiếu:** so sánh ID, thứ tự, count, metadata và side effect.
9. **Ghi nhận sai lệch:** phân loại lỗi contract, query, dữ liệu, consistency hoặc cấu hình.
10. **Truy vết và duy trì:** liên kết test với requirement, API operation, field và phiên bản contract.

### 15.1. Checklist review

- Page index, offset và limit có quy ước rõ không?
- Default size và max size có được kiểm tra không?
- Sort có thứ tự xác định và tie-breaker duy nhất không?
- Null, collation, timezone và nhiều trường sort có expected result không?
- Filter có định nghĩa AND/OR, range và null semantics không?
- Filter có được áp dụng trước count và pagination không?
- Cursor có gắn với sort/filter context và phạm vi quyền không?
- Dataset có đủ tie, biên, nhiều trang và các tổ hợp điều kiện không?
- Đã xác định consistency model khi dữ liệu thay đổi chưa?
- Test có kiểm tra trùng, thiếu và thứ tự toàn cục khi ghép trang không?
- Metadata có đúng với data trả về không?
- Tham số sai có bị từ chối an toàn không?
- Có kiểm tra tenant/owner scope trên data và total không?
- Kết quả có thể tái lập và truy vết tới hợp đồng không?

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Sort theo trường không duy nhất mà không tie-breaker | Thứ tự không ổn định, trang có thể trùng hoặc thiếu | Thêm khóa phụ duy nhất và test tie |
| Chỉ test từng chức năng riêng | Lỗi xuất hiện khi filter, sort và pagination kết hợp bị bỏ sót | Bổ sung test tích hợp truy vấn |
| Tính total trước khi filter | Metadata không khớp tập dữ liệu | Xác định count sau filter và trong phạm vi quyền |
| Giả định offset ổn định khi có insert/delete | Duyệt nhiều trang có thể trùng hoặc bỏ sót | Chọn consistency model và kiểm thử thay đổi dữ liệu |
| Coi cursor là offset được mã hóa | Bỏ qua sort key, filter context hoặc version | Định nghĩa cursor contract và kiểm tra tương thích |
| So sánh toàn bộ response JSON để kiểm tra sort | Metadata thay đổi làm test fail không liên quan | So sánh projection gồm ID và trường cần thiết |
| Không kiểm tra null/collation | Thứ tự khác giữa môi trường hoặc database | Ghi rõ semantics và tạo fixture phân biệt |
| Cho phép client sort/filter theo trường tùy ý | Rủi ro truy vấn sai hoặc lộ dữ liệu | Dùng allowlist và validation |
| Chỉ kiểm tra data mà bỏ qua total/links/cursor | Client điều hướng trang sai | Kiểm tra đầy đủ response contract |
| Không kiểm tra quyền trong count | Có thể rò rỉ số lượng dữ liệu ngoài scope | Áp dụng authorization trước data và count |

## 17. Kết luận

Pagination, sorting và filtering phải được kiểm thử như một hợp đồng truy vấn thống nhất. Filter xác định tập dữ liệu; sort cần thứ tự xác định, thường có tie-breaker duy nhất; pagination chọn đoạn của tập đã lọc và sắp xếp. Metadata như total, hasNextPage và cursor phải phản ánh đúng cùng một hợp đồng.

Để đánh giá tính ổn định, hãy kiểm tra tie sort key, ghép các trang trên dataset cố định và mô phỏng insert, delete hoặc update giữa các request. Offset pagination có thể dịch chuyển khi dữ liệu thay đổi; cursor/keyset giảm một số vấn đề nhưng không tự tạo snapshot nếu hệ thống không cam kết. Mỗi test cần xác định rõ consistency model, đầu vào, thứ tự thao tác, expected result và phạm vi quyền. Khi đó, bộ test mới phát hiện được lỗi phân trang, thứ tự, filter và tính nhất quán mà người dùng thực sự gặp phải.
