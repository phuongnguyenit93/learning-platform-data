# Giới hạn phân trang, kích thước kết quả và lượng dữ liệu truyền

Một trang lịch sử giao dịch chỉ hiển thị 25 dòng, nhưng bảng giao dịch có hàng chục triệu bản ghi. Nếu ứng dụng tải tất cả giao dịch về rồi mới lấy 25 dòng để hiển thị, database, mạng, máy chủ ứng dụng và trình duyệt đều phải xử lý lượng dữ liệu không cần thiết. Nếu ứng dụng chỉ giới hạn số hàng nhưng mỗi hàng chứa một tài liệu JSON nhiều megabyte, phản hồi vẫn có thể rất lớn và chậm.

Khi ứng dụng kết nối cơ sở dữ liệu, hiệu năng phụ thuộc vào toàn bộ đường đi của dữ liệu: **truy vấn chọn bao nhiêu hàng, mỗi hàng có bao nhiêu cột, dữ liệu được đọc và tuần tự hóa ra sao, bao nhiêu byte đi qua mạng, và client tiêu thụ kết quả với tốc độ nào**. Phân trang (pagination), giới hạn kích thước trang (page size), giới hạn kết quả và kiểm soát lượng dữ liệu truyền giúp giữ cho đường đi này có giới hạn rõ ràng.

Bài thuộc chương **Kết nối ứng dụng** của module **DATABASE_FUNDAMENTALS**. Ví dụ dùng PostgreSQL và API web, nhưng nguyên tắc cũng áp dụng cho ứng dụng desktop, dịch vụ nền, báo cáo và các hệ quản trị dữ liệu khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao không nên tải toàn bộ kết quả lớn về ứng dụng.
2. Phân biệt phân trang bằng OFFSET/LIMIT với phân trang theo khóa (keyset/seek pagination).
3. Thiết kế thứ tự sắp xếp ổn định, có khóa phân định duy nhất.
4. Chọn page size và giới hạn tối đa ở phía máy chủ.
5. Phân biệt số hàng trả về với kích thước payload tính theo byte.
6. Giảm dữ liệu truyền bằng cách chỉ chọn cột cần thiết và tránh truy vấn N+1.
7. Hiểu ảnh hưởng của COUNT, JOIN, dữ liệu thay đổi đồng thời và chỉ mục.
8. Phân biệt pagination theo trang với cursor database, streaming và batch processing.
9. Thiết kế cursor token an toàn và giữ nhất quán các bộ lọc giữa các trang.
10. Đo hiệu năng bằng EXPLAIN, thống kê và kích thước phản hồi thực tế.

## 2. Vì sao cần giới hạn kết quả?

Giả sử bảng giao dịch có 8 triệu hàng. Ứng dụng cần hiển thị 25 giao dịch gần nhất của một tài khoản. Nếu câu truy vấn lấy tất cả hàng rồi mới cắt mảng trong ứng dụng, hệ thống phải:

- Đọc và chuyển hàng triệu hàng từ database.
- Giải mã kiểu dữ liệu trong driver.
- Cấp phát bộ nhớ cho các object không cần thiết.
- Tuần tự hóa rồi loại bỏ phần lớn dữ liệu.
- Truyền nhiều byte qua mạng nội bộ.
- Tăng thời gian giữ connection và làm chậm request khác.

Ngay cả khi database có thể đọc nhanh, ứng dụng vẫn phải nhận và xử lý dữ liệu. Điểm nghẽn có thể nằm ở mạng, driver, garbage collection, JSON serialization hoặc client.

### 2.1. Giới hạn kết quả ngay trong SQL

Ví dụ đơn giản:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Database chỉ cần trả tối đa 25 hàng cho truy vấn này. Ứng dụng không phải tải toàn bộ lịch sử rồi tự cắt.

### 2.2. Giới hạn số hàng chưa chắc giới hạn số byte

Hai truy vấn cùng trả 25 hàng nhưng lượng dữ liệu rất khác nhau:

| Kết quả | Số hàng | Dữ liệu mỗi hàng | Tổng payload thô ước tính |
|---|---:|---:|---:|
| Danh sách giao dịch | 25 | 150 byte | 3.750 byte |
| Hồ sơ có tài liệu đính kèm | 25 | 500 KB | 12,5 MB |
| Kết quả chứa JSON lớn | 25 | 2 MB | 50 MB |

Đây là ước lượng minh họa, chưa tính overhead của giao thức, JSON, tên trường và mã hóa. Vì thế, thiết kế cần cả **row limit** và **byte/payload limit**.

### 2.3. Giới hạn bảo vệ nhiều lớp

Một API an toàn nên giới hạn ở nhiều điểm:

- SQL giới hạn số hàng và cột được lấy.
- Backend xác thực page size, filter và sort.
- Driver đọc dữ liệu theo cách có kiểm soát.
- API giới hạn kích thước phản hồi hoặc tách nội dung lớn sang endpoint riêng.
- Reverse proxy/gateway có giới hạn request/response phù hợp.
- Client tải thêm theo nhu cầu, không tự tải vô hạn.

Không nên chỉ dựa vào giao diện để giới hạn kết quả. Client có thể gửi page size rất lớn hoặc gọi API trực tiếp.

## 3. Phân trang bằng OFFSET và LIMIT

Cách phân trang quen thuộc là dùng LIMIT để giới hạn số hàng và OFFSET để bỏ qua các hàng ở trang trước.

### 3.1. Cú pháp cơ bản

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 0;
```

Trang thứ hai:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 25;
```

Trang thứ ba dùng OFFSET 50, và cứ thế tiếp tục.

- LIMIT là số hàng tối đa cần trả.
- OFFSET là số hàng cần bỏ qua trước khi bắt đầu trả kết quả.
- ORDER BY xác định thứ tự kết quả.

### 3.2. Luôn dùng ORDER BY ổn định

Nếu không có ORDER BY, database không cam kết thứ tự hàng. Hai lần chạy cùng câu SELECT có thể trả về thứ tự khác nhau do kế hoạch, vacuum, thay đổi dữ liệu hoặc các yếu tố nội bộ.

Ngay cả khi có ORDER BY trên một cột không duy nhất, thứ tự giữa các hàng có cùng giá trị vẫn chưa xác định hoàn toàn.

Ví dụ chỉ sắp theo thời gian:

```sql
ORDER BY occurred_at DESC
```

Nếu nhiều giao dịch có cùng timestamp, database có thể xếp chúng theo thứ tự khác nhau giữa các request. Nên thêm khóa duy nhất làm tiêu chí phụ:

```sql
ORDER BY occurred_at DESC, transaction_id DESC
```

Khóa phân định này giúp thứ tự toàn phần ổn định hơn, miễn là các giá trị sắp xếp không thay đổi theo cách làm hàng di chuyển trong tập kết quả.

### 3.3. Ưu điểm của OFFSET/LIMIT

- Dễ hiểu và dễ triển khai.
- Phù hợp với giao diện có số trang, nút chuyển trang và nhảy đến trang cụ thể.
- Có thể kết hợp với nhiều bộ lọc.
- Dễ tích hợp với một số thư viện phân trang và báo cáo.
- Trang đầu và các trang nông thường có chi phí chấp nhận được khi có chỉ mục phù hợp.

### 3.4. Nhược điểm khi OFFSET lớn

Giả sử người dùng yêu cầu trang thứ 20.000, page size 25:

```sql
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25 OFFSET 499975;
```

Database vẫn phải xác định và đi qua một lượng lớn hàng đứng trước phần kết quả cần trả. Dù chỉ gửi 25 hàng về ứng dụng, chi phí tìm đến vị trí đó có thể tăng theo OFFSET.

OFFSET lớn có thể gây:

- Đọc hoặc duyệt nhiều mục chỉ để bỏ qua.
- Tăng CPU và I/O.
- Tăng độ trễ trang sâu.
- Làm nhiều request trang sâu tranh chấp tài nguyên.
- Tạo kết quả không ổn định khi dữ liệu được thêm/xóa giữa các lần gọi.

Chỉ mục phù hợp có thể giảm chi phí sắp xếp và tìm kiếm, nhưng không làm cho việc bỏ qua hàng trăm nghìn kết quả trở nên miễn phí.

### 3.5. Dữ liệu thay đổi giữa các trang

Giả sử trang 1 đã trả 25 hàng mới nhất. Trước khi client gọi trang 2, có 5 giao dịch mới được thêm vào đầu danh sách. Khi client gửi OFFSET 25, các hàng mới chiếm 5 vị trí đầu, nên một số hàng đã thấy ở trang 1 có thể xuất hiện lại ở trang 2.

Ngược lại, nếu các hàng trước vị trí OFFSET bị xóa, trang tiếp theo có thể bỏ qua một số hàng mà người dùng chưa xem.

Đây là hệ quả của việc mỗi request thường chạy trong một snapshot khác nhau. Pagination nhiều request không mặc nhiên là một snapshot nhất quán kéo dài.

## 4. Phân trang theo khóa (keyset/seek pagination)

Keyset pagination dùng giá trị của hàng cuối cùng ở trang hiện tại làm mốc để tìm phần tiếp theo. Thay vì yêu cầu database bỏ qua 500.000 hàng, truy vấn yêu cầu tìm các hàng đứng sau một khóa đã biết theo thứ tự sắp xếp.

### 4.1. Ví dụ với hai khóa sắp xếp

Giả sử thứ tự là:

```sql
ORDER BY occurred_at DESC, transaction_id DESC
```

Trang đầu:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Giả sử hàng cuối trang đầu có:

- occurred_at = 2026-12-10 09:30:00+00
- transaction_id = 88001

Trang kế tiếp dùng điều kiện nhỏ hơn cặp khóa đó:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
  AND (occurred_at, transaction_id)
      < (TIMESTAMPTZ '2026-12-10 09:30:00+00', 88001)
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Trong PostgreSQL, so sánh hàng (row comparison) theo cặp giá trị có thể diễn đạt điều kiện tiếp tục cho hai cột không NULL với cùng chiều DESC. Cần điều chỉnh toán tử nếu thứ tự tăng/giảm khác nhau hoặc có quy tắc NULL riêng.

### 4.2. Vì sao keyset thường tốt hơn ở trang sâu?

Truy vấn tìm vùng khóa bắt đầu sau mốc cuối trang trước. Với chỉ mục B-tree khớp điều kiện và thứ tự, database có thể seek đến vùng phù hợp rồi đọc số hàng giới hạn.

Ví dụ chỉ mục:

```sql
CREATE INDEX account_transactions_page_idx
ON account_transactions (
    account_id,
    occurred_at DESC,
    transaction_id DESC
);
```

Chỉ mục bắt đầu bằng account_id để lọc một tài khoản, sau đó có thứ tự thời gian và ID để phục vụ trang. Keyset không đảm bảo truy vấn luôn nhanh: filter khác, thống kê, độ chọn lọc và dữ liệu cần trả vẫn ảnh hưởng. Nhưng nó tránh việc tăng OFFSET tuyến tính theo độ sâu trang trong mẫu truy vấn phù hợp.

### 4.3. Khóa phân trang phải ổn định

Các cột dùng trong cursor nên:

- Có thứ tự rõ ràng và duy nhất khi kết hợp.
- Ít hoặc không thay đổi sau khi bản ghi được tạo.
- Có kiểu dữ liệu và phép so sánh nhất quán.
- Được xử lý rõ ràng nếu có NULL.
- Được hỗ trợ bởi index phù hợp.

Nếu sắp xếp theo updated_at có thể thay đổi khi bản ghi được cập nhật, hàng có thể di chuyển giữa các trang. Nếu nghiệp vụ cần duyệt theo thứ tự tạo, cặp created_at và khóa duy nhất thường ổn định hơn.

### 4.4. Cột NULL và nhiều chiều sắp xếp

Row comparison với NULL có thể cho kết quả UNKNOWN. Nếu cột cursor nullable, cần định nghĩa rõ NULLS FIRST/NULLS LAST và biểu diễn điều kiện tiếp tục tương ứng; không áp dụng máy móc toán tử nhỏ hơn.

Với một cột ASC và một cột DESC, điều kiện tiếp theo cần phản ánh từng chiều. Ví dụ thứ tự priority ASC, created_at DESC, id DESC đòi hỏi predicate phân nhánh hoặc biểu thức phù hợp. Hãy kiểm tra truy vấn và chỉ mục cùng một thứ tự cụ thể.

### 4.5. Keyset không tự tạo snapshot cố định

Keyset giúp tránh nhiều vấn đề do OFFSET khi có insert ở đầu danh sách, nhưng nó không bảo đảm mọi trang là cùng một snapshot.

- Hàng mới có khóa nằm trước cursor thường không xuất hiện trong phần tiếp theo.
- Hàng mới có khóa nằm sau cursor có thể xuất hiện.
- Hàng bị xóa trước khi tới lượt sẽ không còn được trả.
- Hàng thay đổi cột sắp xếp có thể di chuyển qua cursor và có nguy cơ lặp hoặc bị bỏ sót.

Nếu yêu cầu duyệt một tập dữ liệu nhất quán tại một thời điểm, cần thiết kế snapshot/export job hoặc một mốc dữ liệu cố định thay vì kỳ vọng nhiều HTTP request độc lập dùng chung snapshot database.

## 5. Chọn OFFSET hay keyset?

| Tiêu chí | OFFSET/LIMIT | Keyset/seek |
|---|---|---|
| Độ dễ triển khai | Đơn giản | Cần cursor và predicate |
| Nhảy tới trang bất kỳ | Thuận tiện | Khó; thường duyệt tuần tự |
| Trang đầu | Tốt khi truy vấn có index | Tốt khi truy vấn có index |
| Trang sâu | Có thể tốn kém do bỏ qua nhiều hàng | Thường ổn định hơn nếu index phù hợp |
| Dữ liệu thêm/xóa giữa các request | Có thể lặp hoặc bỏ sót do vị trí dịch chuyển | Ít bị ảnh hưởng bởi insert ở đầu, nhưng không phải snapshot |
| Cursor | Không bắt buộc | Cần lưu khóa cuối trang |
| Use case phù hợp | Admin table nhỏ, trang số, dữ liệu ít | Feed, lịch sử, API duyệt dữ liệu lớn |

Không có lựa chọn duy nhất cho mọi màn hình. Nếu người dùng cần nhảy đến trang 347, OFFSET có thể dễ dùng hơn. Nếu người dùng cuộn liên tục qua lịch sử dài, keyset thường phù hợp hơn.

## 6. Chọn page size và giới hạn tối đa

Page size là số hàng tối đa ứng dụng yêu cầu trong một lần. Nó ảnh hưởng trực tiếp tới:

- Số hàng database phải trả.
- Số byte qua mạng.
- Bộ nhớ driver và ứng dụng.
- Thời gian tuần tự hóa.
- Thời gian render ở client.
- Thời gian giữ request và connection.

### 6.1. Page size nhỏ và lớn

| Page size | Ưu điểm | Nhược điểm |
|---:|---|---|
| 10–25 | Phản hồi nhỏ, dễ render | Nhiều lần gọi khi duyệt nhiều dữ liệu |
| 50–100 | Giảm số request, phù hợp bảng quản trị | Payload và thời gian xử lý tăng |
| 500–1.000 | Có thể phù hợp batch nhỏ | Tốn bộ nhớ, dễ chậm và tăng tải |
| Hàng chục nghìn | Hữu ích trong một số job có kiểm soát | Không phù hợp mặc định cho API tương tác |

Đây là dải minh họa, không phải tiêu chuẩn bắt buộc. Page size thích hợp phụ thuộc kích thước hàng, SLA, mạng, driver và khả năng client.

### 6.2. Đặt mặc định và mức tối đa ở backend

Ví dụ API nhận tham số page_size:

```text
DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100

requested = parse_integer(query.page_size, default=DEFAULT_PAGE_SIZE)
page_size = clamp(requested, min=1, max=MAX_PAGE_SIZE)
```

Backend cần:

- Xử lý giá trị thiếu bằng default.
- Từ chối hoặc giới hạn giá trị âm, không hợp lệ.
- Có mức tối đa do server kiểm soát.
- Không tin rằng client đã tuân thủ giới hạn.
- Áp dụng giới hạn riêng cho endpoint trả dữ liệu nặng.
- Ghi nhận request bất thường nếu client liên tục yêu cầu kích thước cực lớn.

Có thể chọn trả HTTP 400 cho giá trị không hợp lệ, hoặc clamp theo hợp đồng API. Điều quan trọng là hành vi phải nhất quán và được tài liệu hóa.

### 6.3. Không để client gửi LIMIT không giới hạn

Tránh các mẫu cho phép client yêu cầu mọi hàng bằng cách gửi page_size rất lớn hoặc bỏ tham số limit. Backend nên luôn có giới hạn, kể cả khi endpoint hỗ trợ export.

Export lớn nên đi qua quy trình riêng có xác thực, giới hạn phạm vi, kiểm soát tải, theo dõi tiến độ và lưu kết quả tạm thời phù hợp.

### 6.4. Giới hạn độ sâu trang

Với OFFSET, có thể đặt max offset hoặc max page number. Nếu người dùng cần dữ liệu sâu hơn, cung cấp tìm kiếm theo bộ lọc, khoảng thời gian hoặc cursor keyset.

Đặt giới hạn trang sâu không chỉ là biện pháp hiệu năng; nó giúp tránh một client vô tình hoặc cố ý tạo truy vấn tốn kém.

## 7. Giới hạn lượng dữ liệu truyền theo byte

Số hàng không phản ánh đầy đủ kích thước phản hồi. Một hàng có thể chứa văn bản dài, JSON, ảnh nhị phân hoặc dữ liệu đính kèm.

### 7.1. Chỉ chọn cột cần thiết

Tránh:

```sql
SELECT *
FROM customer_documents
WHERE customer_id = 501
LIMIT 25;
```

Nếu giao diện chỉ cần ID, ngày tạo và trạng thái, hãy viết:

```sql
SELECT document_id, created_at, document_status
FROM customer_documents
WHERE customer_id = 501
ORDER BY created_at DESC, document_id DESC
LIMIT 25;
```

Lấy SELECT * có thể truyền các cột lớn hoặc nhạy cảm mà client không dùng. Chọn cột cụ thể giúp giảm I/O, lượng dữ liệu qua mạng, chi phí decode và nguy cơ lộ dữ liệu ngoài nhu cầu.

### 7.2. Tách metadata và nội dung lớn

Nếu một hàng có tài liệu PDF hoặc JSON nhiều megabyte, danh sách nên chỉ trả metadata:

```sql
SELECT document_id, file_name, content_type, byte_size, created_at
FROM customer_documents
WHERE customer_id = 501
ORDER BY created_at DESC, document_id DESC
LIMIT 25;
```

Nội dung lớn có thể được lấy qua endpoint riêng theo document ID, có quyền truy cập và giới hạn tải riêng. Với file lớn, cân nhắc object storage và URL có thời hạn thay vì chuyển file qua mọi request danh sách.

### 7.3. Không cắt dữ liệu tùy tiện

Cắt một trường văn bản hoặc JSON giữa chừng có thể làm hỏng định dạng hoặc thay đổi ý nghĩa. Nếu cần preview:

- Tạo trường preview riêng có giới hạn ký tự.
- Trả has_more hoặc content_available.
- Dùng endpoint chi tiết để lấy đầy đủ nội dung.
- Với dữ liệu nhị phân, dùng range request hoặc streaming phù hợp.
- Không cắt dữ liệu định danh, khóa hoặc giá trị cần chính xác.

### 7.4. Giới hạn response body

Backend có thể đặt giới hạn byte cho response. Khi kết quả vượt mức:

- Giảm số hàng ở page size.
- Bỏ trường không cần thiết.
- Tách file lớn sang download endpoint.
- Trả lỗi rõ ràng nếu một bản ghi đơn lẻ vượt chính sách.
- Ghi metric về kích thước phản hồi.

Cần phân biệt giới hạn byte của payload JSON với kích thước dữ liệu đọc từ database. JSON có thể lớn hơn dữ liệu gốc do tên trường, escape ký tự và biểu diễn số/chuỗi.

## 8. Trả thêm một hàng để biết còn trang tiếp theo

Một API thường cần biết có dữ liệu tiếp theo hay không. Cách đơn giản là truy vấn nhiều hơn page size một hàng.

Nếu page size là 25, truy vấn lấy tối đa 26 hàng:

```sql
SELECT transaction_id, occurred_at, amount, status
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 26;
```

Backend xử lý:

```text
has_more = rows.length > page_size
items = rows[0:page_size]

if has_more:
    next_cursor = cursor_from(items[-1])
else:
    next_cursor = null
```

Chỉ trả 25 hàng cho client. Hàng thứ 26 chỉ dùng để xác định còn dữ liệu hay không.

Với keyset, cursor tiếp theo phải được tạo từ **hàng cuối thực sự đã trả**, không phải hàng thừa thứ 26. Nếu lấy cursor từ hàng thứ 26, lần gọi sau sẽ bỏ qua hàng đó.

Với OFFSET, có thể dùng cách tương tự để xác định has_more; cần nhớ chi phí OFFSET lớn vẫn tồn tại.

## 9. COUNT tổng số hàng và ảnh hưởng hiệu năng

Một số giao diện muốn hiển thị “Trang 1 trên 2.340” hoặc “Có 58.421 kết quả”. Để có tổng số chính xác, ứng dụng thường chạy COUNT:

```sql
SELECT COUNT(*)
FROM account_transactions
WHERE account_id = 501;
```

COUNT có thể tốn kém nếu điều kiện lọc phải kiểm tra nhiều hàng. Đối với truy vấn lớn, chi phí đếm toàn bộ có thể lớn hơn chi phí lấy một trang nhỏ.

### 9.1. COUNT(*) OVER()

Có thể lấy tổng cùng kết quả:

```sql
SELECT
    transaction_id,
    occurred_at,
    amount,
    COUNT(*) OVER () AS total_count
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Cách này tiện, nhưng window count có thể cần xử lý toàn bộ tập hàng phù hợp trước khi trả trang. Nó làm mất một phần lợi ích của việc chỉ lấy vài hàng đầu. Nếu tập kết quả lớn, cần đo thay vì mặc định đây là cách rẻ hơn hai truy vấn.

### 9.2. Các lựa chọn thay thế

- Chỉ trả has_more, không trả tổng chính xác.
- Chạy COUNT riêng khi người dùng thật sự cần.
- Cache số lượng trong một khoảng thời gian nếu nghiệp vụ chấp nhận độ trễ.
- Dùng ước lượng thống kê cho báo cáo không cần số chính xác.
- Giới hạn phạm vi tìm kiếm theo thời gian hoặc điều kiện nghiệp vụ.

Không nên tính tổng chính xác cho mọi request danh sách nếu giao diện không cần dùng tới.

## 10. Pagination kết hợp JOIN và dữ liệu một-nhiều

Một lỗi thường gặp là JOIN bảng cha với bảng con rồi LIMIT trực tiếp trên kết quả. Nếu một đơn hàng có nhiều dòng chi tiết, giới hạn 25 hàng có thể chỉ trả một phần của vài đơn hàng.

Ví dụ:

```sql
SELECT o.order_id, o.ordered_at, i.item_id, i.product_name
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 501
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 25;
```

LIMIT 25 ở đây giới hạn **số hàng sau JOIN**, không phải 25 đơn hàng. Một đơn có 10 dòng hàng sẽ chiếm 10 vị trí.

### 10.1. Phân trang bảng cha trước

Một cách là chọn trang order ID trước, rồi lấy các dòng chi tiết cho các đơn đó:

```sql
WITH page_orders AS (
    SELECT order_id, ordered_at
    FROM orders
    WHERE customer_id = 501
    ORDER BY ordered_at DESC, order_id DESC
    LIMIT 25
)
SELECT
    p.order_id,
    p.ordered_at,
    i.item_id,
    i.product_name
FROM page_orders p
LEFT JOIN order_items i ON i.order_id = p.order_id
ORDER BY p.ordered_at DESC, p.order_id DESC, i.item_id;
```

Truy vấn ngoài có thể trả nhiều hơn 25 hàng vì mỗi đơn có nhiều item, nhưng số đơn cha được phân trang vẫn là 25. Nếu cần giới hạn cả payload chi tiết, có thể trả metadata đơn trước và tải items theo endpoint hoặc giới hạn riêng.

### 10.2. Tổng hợp dữ liệu con

Nếu chỉ cần số lượng item hoặc tổng tiền, có thể tổng hợp trước thay vì truyền mọi dòng con:

```sql
SELECT
    o.order_id,
    o.ordered_at,
    COUNT(i.item_id) AS item_count
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 501
GROUP BY o.order_id, o.ordered_at
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 25;
```

Cách viết và kế hoạch phù hợp tùy schema, index và kích thước dữ liệu. Cần kiểm tra kết quả nghiệp vụ để không vô tình thay đổi ý nghĩa của LEFT JOIN hoặc phép tổng hợp.

## 11. Tránh N+1 khi tải từng trang

Giả sử trang có 25 đơn. Ứng dụng chạy một truy vấn lấy đơn, sau đó chạy thêm một truy vấn cho từng đơn để lấy khách hàng hoặc chi tiết. Tổng cộng có thể là 26 lần gọi database cho một trang.

Đây là mẫu **N+1 query**. Nó làm tăng round trip và chiếm connection nhiều lần.

Các hướng xử lý:

- JOIN dữ liệu quan hệ cần thiết trong một truy vấn có kiểm soát.
- Dùng batch query với danh sách ID.
- Dùng eager loading trong ORM nhưng kiểm tra SQL thực tế.
- Tổng hợp hoặc trả dữ liệu con theo trang riêng.
- Tránh JOIN quá rộng làm nhân số hàng hoặc lặp payload lớn.

Một truy vấn JOIN không phải lúc nào cũng tốt hơn nhiều truy vấn; nếu JOIN tạo hàng triệu bản ghi trung gian hoặc lặp các cột lớn, batch query có thể hiệu quả hơn. Đo round trip, số hàng và byte truyền để chọn.

## 12. Cursor trong API và cursor của database

Từ cursor được dùng ở hai tầng khác nhau.

### 12.1. API cursor token

API cursor thường là một token đại diện vị trí tiếp tục trong kết quả, ví dụ:

```json
{
  "last_occurred_at": "2026-12-10T09:30:00Z",
  "last_transaction_id": 88001
}
```

Client nhận token từ response rồi gửi lại ở request tiếp theo. Token có thể được mã hóa hoặc ký để ngăn sửa đổi tùy yêu cầu.

Cursor token nên gắn với:

- Khóa sắp xếp cuối trang.
- Bộ lọc hoặc fingerprint của truy vấn.
- Phiên bản định dạng token.
- Mốc dữ liệu hoặc snapshot boundary nếu có.
- Tenant hoặc phạm vi quyền nếu thiết kế yêu cầu.

Token không nên chứa bí mật hoặc dữ liệu cá nhân không cần thiết. Base64 chỉ là encoding, không phải mã hóa hay bảo vệ chống sửa đổi. Chữ ký HMAC có thể phát hiện token bị thay đổi nhưng không che nội dung.

### 12.2. Cursor database

Một số driver hỗ trợ server-side cursor hoặc fetch size để đọc kết quả theo từng lô thay vì tải toàn bộ vào bộ nhớ ứng dụng. Với PostgreSQL, SQL cursor thường sống trong transaction:

```sql
BEGIN;

DECLARE transaction_cursor NO SCROLL CURSOR FOR
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC;

FETCH FORWARD 100 FROM transaction_cursor;
FETCH FORWARD 100 FROM transaction_cursor;

CLOSE transaction_cursor;

COMMIT;
```

Cursor database hữu ích cho batch processing hoặc export có kiểm soát. Nhưng nó giữ transaction và thường giữ connection trong thời gian đọc. Transaction dài có thể giữ snapshot lâu, làm chậm việc thu hồi phiên bản cũ trong PostgreSQL và chiếm connection pool.

### 12.3. Không nhầm hai loại cursor

| Đặc điểm | API cursor | Database cursor |
|---|---|---|
| Nằm ở đâu | Giao thức API/client | Session database |
| Mục đích | Xác định vị trí trang tiếp theo | Đọc tập kết quả theo từng lần FETCH |
| Có giữ transaction không | Không nhất thiết | Thường có |
| Có thể stateless không | Có, nếu token chứa mốc cần thiết | Không phải cursor SQL thông thường |
| Phù hợp | Feed, API list lớn | Batch/export/streaming trong backend |
| Rủi ro chính | Token giả mạo, filter thay đổi, dữ liệu dịch chuyển | Transaction dài, connection bị giữ |

Với API tương tác, keyset cursor token thường giúp mỗi request dùng một transaction ngắn. Với job xuất dữ liệu lớn, server-side cursor có thể phù hợp nếu quản lý thời gian, cancellation và connection cẩn thận.

## 13. Streaming và backpressure

Streaming gửi dữ liệu theo từng phần khi có thể, thay vì đợi tải toàn bộ kết quả rồi mới trả một response lớn.

### 13.1. Lợi ích

- Giảm bộ nhớ đỉnh ở backend.
- Có thể bắt đầu gửi dữ liệu sớm hơn.
- Hỗ trợ export hoặc xử lý dữ liệu lớn.
- Có thể kết hợp với driver fetch theo lô.

### 13.2. Backpressure

Nếu client nhận chậm hơn tốc độ database trả dữ liệu, backend phải có cơ chế backpressure: tạm dừng đọc thêm hoặc giới hạn buffer. Nếu cứ đọc hết vào RAM rồi mới gửi, streaming chỉ ở lớp HTTP mà không giảm áp lực bộ nhớ.

### 13.3. Rủi ro connection và transaction dài

Streaming trực tiếp từ database tới HTTP client có thể giữ connection trong suốt thời gian người dùng tải. Nếu mạng chậm hoặc client ngắt giữa chừng:

- Connection có thể bị giữ lâu.
- Transaction và snapshot có thể tồn tại lâu.
- Pool cạn nếu nhiều client tải đồng thời.
- Query tiếp tục chạy dù client không còn nhận dữ liệu nếu cancellation không được truyền xuống driver.

Với export rất lớn, có thể chạy job nền tạo file, lưu file ở nơi phù hợp rồi cho client tải riêng. Cách này tách thời gian truy vấn khỏi thời gian tải của người dùng.

## 14. Giữ nhất quán giữa các trang khi dữ liệu thay đổi

Mỗi request trang thường là một transaction riêng. Vì thế, trang 1 và trang 2 có thể nhìn thấy hai trạng thái dữ liệu khác nhau.

### 14.1. Snapshot theo transaction

Trong PostgreSQL, REPEATABLE READ có thể giữ snapshot nhất quán trong cùng transaction. Tuy nhiên, giữ một transaction mở qua nhiều request HTTP hoặc trong lúc người dùng đọc trang là không phù hợp vì connection và snapshot bị giữ lâu.

### 14.2. Mốc dữ liệu cố định

Một lựa chọn là chốt một mốc như created_at <= as_of hoặc ID lớn nhất tại thời điểm bắt đầu:

```sql
SELECT MAX(transaction_id) AS high_watermark
FROM account_transactions
WHERE account_id = 501;
```

Các trang sau giữ điều kiện transaction_id <= high_watermark để loại những bản ghi mới hơn mốc. Cách này chỉ phù hợp nếu khóa tăng đơn điệu và ngữ nghĩa dữ liệu phù hợp. Nó không đóng băng các cập nhật hoặc xóa trên hàng cũ.

### 14.3. Export snapshot

Nếu yêu cầu báo cáo cần tập dữ liệu chính xác tại một thời điểm, hãy thiết kế quy trình snapshot/export có kiểm soát: transaction phù hợp, bảng staging, snapshot database hoặc bản sao dữ liệu được tạo theo quy trình. Cần đánh giá chi phí lưu trữ, thời gian chạy và giới hạn giữ snapshot.

Không hứa với người dùng rằng nhiều trang API là một báo cáo snapshot nhất quán nếu hệ thống chưa có cơ chế bảo đảm điều đó.

## 15. Chỉ mục hỗ trợ phân trang

Pagination chỉ hiệu quả khi điều kiện lọc và thứ tự sắp xếp có đường truy cập phù hợp.

Ví dụ:

```sql
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
  AND (occurred_at, transaction_id)
      < (TIMESTAMPTZ '2026-12-10 09:30:00+00', 88001)
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Chỉ mục ứng viên:

```sql
CREATE INDEX account_transactions_page_idx
ON account_transactions (
    account_id,
    occurred_at DESC,
    transaction_id DESC
);
```

### 15.1. Nguyên tắc thiết kế

- Cột lọc bằng thường đứng trước trong composite B-tree.
- Các cột cursor và sort theo sau theo đúng thứ tự.
- Cột dùng để phân định duy nhất nên có trong thứ tự.
- Chỉ thêm INCLUDE cho các cột trả về thường xuyên và có lợi ích đo được.
- Không tạo một index mới cho mọi biến thể truy vấn nếu index hiện có đã đáp ứng.

### 15.2. Đo kế hoạch thực thi

Dùng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;
```

Xem loại scan, số hàng ước lượng và thực tế, buffer đọc, thời gian, sort và số hàng bị loại. So sánh OFFSET nông, OFFSET sâu và keyset trên dữ liệu đại diện.

Không kết luận chỉ từ tên node Index Scan. Một truy vấn có index scan vẫn có thể đọc nhiều hàng hoặc nhiều trang heap; một sequential scan đôi khi vẫn là lựa chọn tốt hơn.

## 16. Giới hạn truy vấn và bảo vệ tài nguyên

Pagination cũng là một phần của bảo vệ hệ thống trước truy vấn quá lớn hoặc bị lạm dụng.

### 16.1. Kiểm tra filter và sort

- Chỉ cho phép sort key nằm trong danh sách đã định nghĩa.
- Không ghép trực tiếp tên cột do client gửi vào SQL.
- Dùng parameter binding cho giá trị lọc, cursor và limit.
- Giới hạn số filter, độ dài chuỗi tìm kiếm và khoảng thời gian.
- Bắt buộc tenant/account scope từ ngữ cảnh đã xác thực.
- Không để cursor token bỏ qua điều kiện phân quyền.

Tên cột và từ khóa SQL thường không thể bind như giá trị. Hãy ánh xạ sort option của API sang các biểu thức SQL cố định, thay vì nối chuỗi tùy ý.

### 16.2. Timeout và hủy truy vấn

Một request có page size nhỏ vẫn có thể chạy lâu nếu filter không có index hoặc truy vấn JOIN phức tạp. Đặt timeout phù hợp ở các lớp:

- Statement timeout phía database.
- Timeout request ở ứng dụng/gateway.
- Deadline ở service-to-service call.
- Cancellation được truyền xuống driver khi client ngắt.
- Giới hạn số request đồng thời cho export nặng.

Trong PostgreSQL, ví dụ:

```sql
BEGIN;

SET LOCAL statement_timeout = '3s';

SELECT transaction_id, occurred_at, amount
FROM account_transactions
WHERE account_id = 501
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 25;

COMMIT;
```

Ba giây chỉ là giá trị minh họa. Chọn timeout theo SLA và workload, không sao chép máy móc. Nếu statement timeout xảy ra trong transaction tường minh, transaction có thể ở trạng thái lỗi và cần rollback trước khi dùng lại connection.

### 16.3. Rate limit và concurrency limit

Giới hạn số request phân trang liên tục từ một client hoặc một API key có thể bảo vệ database khỏi scraping hoặc client lỗi. Với export, nên có hàng đợi, số worker giới hạn và quota theo tenant.

Không dùng page size lớn để thay thế export workflow. Một endpoint tương tác nên có giới hạn thấp và dự đoán được.

## 17. Mẫu phản hồi API có phân trang

Ví dụ response keyset:

```json
{
  "items": [
    {
      "transaction_id": 88025,
      "occurred_at": "2026-12-10T09:35:00Z",
      "amount": "125000.00",
      "status": "POSTED"
    }
  ],
  "page_size": 25,
  "has_more": true,
  "next_cursor": "eyJ2IjoxLCJ0cyI6Li4ufQ.signature"
}
```

Một hợp đồng API tốt nên nói rõ:

- page_size là số hàng tối đa, không phải cam kết luôn trả đủ.
- has_more cho biết có thể còn dữ liệu.
- next_cursor chỉ dùng với bộ lọc và thứ tự tương ứng.
- Cursor hết hạn hoặc sai chữ ký cần trả lỗi rõ ràng.
- Bộ lọc và sort không được âm thầm thay đổi giữa các trang.
- Nếu dữ liệu thay đổi, kết quả có thể phản ánh trạng thái mới trừ khi API cung cấp snapshot semantics.

Với OFFSET, response có thể có page, page_size và total_count nếu hệ thống thật sự cần số trang. Với keyset, thường không có khái niệm tổng số trang chính xác.

## 18. Kiểm thử phân trang và lượng dữ liệu

Không chỉ kiểm tra rằng API trả đúng số hàng. Cần kiểm tra thứ tự, tính liên tục, payload, tài nguyên và hành vi khi dữ liệu thay đổi.

### 18.1. Kiểm tra thứ tự và ranh giới

- Tạo nhiều hàng có cùng timestamp.
- Xác minh khóa phụ duy nhất phân định thứ tự.
- Duyệt hết các trang và phát hiện hàng lặp hoặc thiếu.
- Kiểm tra page size bằng 1, default, max và vượt max.
- Kiểm tra cursor đầu, cursor cuối, cursor sai định dạng và cursor bị sửa.

### 18.2. Kiểm tra dữ liệu thay đổi

Trong lúc client duyệt trang, thêm và xóa hàng ở session khác. Xác định rõ hành vi mong đợi của API. Keyset giảm một số dịch chuyển do OFFSET nhưng không tạo snapshot bất biến.

### 18.3. Kiểm tra byte và bộ nhớ

Đo:

- Số hàng trả về.
- Kích thước payload JSON thực tế.
- Số byte đọc từ database và gửi qua mạng.
- Bộ nhớ đỉnh của backend.
- Thời gian decode/serialize.
- Thời gian tới byte đầu tiên và tổng thời gian phản hồi.
- Số connection đang được giữ.

Dùng bản ghi có trường lớn trong dữ liệu test để xác nhận byte limit có hiệu lực.

### 18.4. Kiểm tra tải đồng thời

Mô phỏng nhiều người dùng cùng phân trang, trang sâu, filter chọn lọc thấp và export. Quan sát latency percentile, pool saturation, CPU, I/O và số truy vấn timeout.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tải tất cả rồi cắt ở backend | Truyền và cấp phát dữ liệu dư thừa | LIMIT ở SQL và page size server-side |
| Không có ORDER BY | Thứ tự trang không xác định | Sắp xếp rõ ràng |
| ORDER BY trên cột không duy nhất | Hàng đồng hạng có thể đổi vị trí | Thêm khóa duy nhất làm tie-breaker |
| OFFSET rất lớn | Đọc/duyệt nhiều hàng bị bỏ qua | Keyset hoặc giới hạn độ sâu |
| Chỉ giới hạn số hàng | Payload vẫn lớn do cột JSON/BLOB/TEXT | Projection, byte limit, tách nội dung |
| SELECT * | Đọc và lộ cột không cần | Chọn cột cụ thể |
| COUNT chính xác ở mọi request | Có thể quét tập lớn dù chỉ cần một trang | has_more, cache hoặc count riêng |
| LIMIT sau JOIN một-nhiều | Chỉ nhận một phần bản ghi cha | Phân trang cha trước rồi lấy con |
| N+1 query | Nhiều round trip và tải connection | JOIN/batch/eager loading có kiểm soát |
| Streaming giữ transaction lâu | Giữ connection và snapshot | Job export nền hoặc fetch có giới hạn |
| Cursor token không gắn filter | Trang tiếp theo có thể đổi tập dữ liệu | Gắn filter/sort fingerprint |
| Tin client tự giới hạn page size | Client có thể yêu cầu quá lớn | Clamp/validate ở backend |
| Không hủy query khi client ngắt | Database tiếp tục làm việc không cần thiết | Truyền cancellation và deadline |
| Không đo byte phản hồi | Chỉ số row che giấu payload lớn | Theo dõi response size và memory |

## 20. Quy trình thiết kế một API danh sách

### Bước 1. Xác định nhu cầu giao diện

Người dùng cần nhảy trang hay cuộn liên tục? Có cần tổng số chính xác không? Có cần tải toàn bộ dữ liệu hay chỉ preview?

### Bước 2. Xác định tập dữ liệu và thứ tự

Chốt tenant/account filter, điều kiện nghiệp vụ, sort order và tie-breaker duy nhất. Không cho client tùy ý thay đổi phạm vi quyền.

### Bước 3. Chọn kiểu pagination

- OFFSET/LIMIT cho danh sách vừa phải và yêu cầu nhảy trang.
- Keyset cho feed hoặc tập dữ liệu lớn duyệt tuần tự.
- Cursor database hoặc job export cho xử lý batch lớn.

### Bước 4. Chọn page size và byte budget

Đặt default, max, response byte budget và giới hạn riêng cho trường lớn. Có đường dẫn tải chi tiết nếu payload vượt giới hạn danh sách.

### Bước 5. Thiết kế SQL và index

Dùng projection, filter, order và limit ở database. Tạo index dựa trên truy vấn thực tế, sau đó đo bằng EXPLAIN ANALYZE.

### Bước 6. Thiết kế cursor/response contract

Đảm bảo token chứa mốc cuối trang và liên kết với filter/sort. Xác định has_more, lỗi token, hết dữ liệu và hành vi khi dữ liệu thay đổi.

### Bước 7. Đo và giám sát

Theo dõi latency, hàng trả về, byte response, query duration, buffer, pool usage, timeout và lỗi client cancellation. Điều chỉnh theo số liệu thực tế.

## 21. Bài tập tự kiểm tra

### Bài 1. Vì sao không tải toàn bộ dữ liệu?

Một bảng có 2 triệu hàng, giao diện chỉ hiển thị 20 hàng.

**Hỏi:** Vì sao không nên SELECT tất cả rồi dùng slice ở backend?

**Đáp án:** Cách đó buộc database, driver, mạng và backend xử lý dữ liệu không cần thiết. Dùng WHERE, ORDER BY và LIMIT trong SQL để giảm số hàng ngay tại nguồn.

### Bài 2. ORDER BY có tie-breaker

Một truy vấn sắp theo created_at DESC nhưng nhiều hàng có cùng timestamp.

**Hỏi:** Cần bổ sung điều gì để thứ tự phân trang xác định?

**Đáp án:** Thêm khóa duy nhất, ví dụ id DESC, để tạo thứ tự toàn phần giữa các hàng có cùng created_at.

### Bài 3. OFFSET sâu

Trang có page size 50, client yêu cầu trang 10.000.

**Hỏi:** OFFSET/LIMIT có thể gặp vấn đề gì?

**Đáp án:** OFFSET là 499.950. Database phải đi qua nhiều hàng để bỏ qua chúng trước khi trả 50 hàng. Keyset thường phù hợp hơn cho duyệt sâu tuần tự.

### Bài 4. Keyset cursor

Thứ tự là occurred_at DESC, transaction_id DESC. Hàng cuối trang có timestamp T và ID 900.

**Hỏi:** Điều kiện tiếp theo trong PostgreSQL là gì nếu cả hai cột không NULL?

**Đáp án:** Dùng (occurred_at, transaction_id) < (T, 900) cùng ORDER BY và LIMIT tương ứng. Cursor lấy từ hàng cuối thực sự đã trả.

### Bài 5. Page size do client gửi

Client gửi page_size = 1.000.000.

**Hỏi:** Backend cần làm gì?

**Đáp án:** Validate số nguyên và áp dụng mức tối đa do server quy định; có thể từ chối hoặc clamp theo hợp đồng API. Không tin giới hạn phía giao diện.

### Bài 6. Row limit và byte limit

API trả 10 hàng, mỗi hàng có JSON 4 MB.

**Hỏi:** Vì sao page size 10 vẫn có thể gây quá tải?

**Đáp án:** Tổng payload thô đã khoảng 40 MB, chưa tính overhead. Cần chọn cột, preview, giới hạn byte và tách nội dung lớn sang endpoint riêng.

### Bài 7. COUNT(*) OVER()

Một truy vấn chỉ cần 20 hàng nhưng dùng COUNT(*) OVER() để trả tổng số chính xác.

**Hỏi:** Vì sao có thể chậm?

**Đáp án:** Window count có thể phải xử lý toàn bộ tập hàng thỏa filter trước khi trả trang, làm giảm lợi ích của LIMIT. Có thể dùng has_more hoặc count riêng/cached nếu phù hợp.

### Bài 8. JOIN một-nhiều

Một đơn có 8 order_items. Truy vấn JOIN rồi LIMIT 25.

**Hỏi:** LIMIT 25 đang giới hạn cái gì?

**Đáp án:** Nó giới hạn 25 hàng sau JOIN, không phải 25 đơn hàng. Cần phân trang bảng cha trước, rồi lấy các hàng con cho tập đơn đó.

### Bài 9. API cursor và database cursor

Một API trả next_cursor cho client. Có nhất thiết database connection phải được giữ mở giữa hai HTTP request không?

**Đáp án:** Không. API cursor token có thể chứa khóa cuối trang và được dùng trong truy vấn keyset mới ở request tiếp theo. Database cursor là cơ chế khác và thường giữ transaction/connection.

### Bài 10. Streaming

Backend stream kết quả database trực tiếp cho client qua mạng chậm.

**Hỏi:** Rủi ro nào cần theo dõi?

**Đáp án:** Connection và transaction có thể bị giữ lâu, pool cạn, snapshot kéo dài và truy vấn không được hủy khi client ngắt. Cần backpressure, cancellation, timeout hoặc export job nền.

### Bài 11. Dữ liệu thay đổi giữa trang

Client dùng OFFSET. Trong khi duyệt, 5 hàng mới được thêm vào đầu danh sách.

**Hỏi:** Điều gì có thể xảy ra với trang tiếp theo?

**Đáp án:** Vị trí hàng dịch chuyển, khiến một số hàng của trang trước xuất hiện lại. Keyset ít bị ảnh hưởng bởi insert ở đầu nhưng vẫn không tạo snapshot cố định.

### Bài 12. Trắc nghiệm

Phát biểu nào đúng nhất?

A. LIMIT 25 bảo đảm response không quá 25 KB.

B. Keyset pagination luôn tạo snapshot nhất quán qua mọi request.

C. Pagination cần ORDER BY ổn định, giới hạn do backend kiểm soát và cân nhắc kích thước byte của payload.

D. Cursor token Base64 tự động được mã hóa và không thể bị sửa.

**Đáp án:** **C**. A nhầm số hàng với byte; B nhầm keyset với snapshot; D nhầm encoding với mã hóa/chữ ký.

## 22. Tổng kết

Phân trang và giới hạn kết quả giúp ứng dụng chỉ lấy phần dữ liệu cần thiết cho mỗi lần tương tác. Nhưng hiệu quả phụ thuộc vào cả số hàng, kích thước mỗi hàng, cách truy vấn, cách driver đọc kết quả và lượng dữ liệu gửi tới client.

- **OFFSET/LIMIT** dễ triển khai và phù hợp với danh sách vừa phải hoặc giao diện cần nhảy trang, nhưng trang sâu có thể tốn kém và nhạy với dữ liệu thay đổi.
- **Keyset pagination** dùng khóa cuối trang để tìm phần tiếp theo, thường phù hợp với feed và lịch sử lớn khi có thứ tự ổn định và index hỗ trợ.
- **ORDER BY phải xác định rõ**, thường cần thêm khóa duy nhất làm tie-breaker.
- **Page size phải được kiểm soát ở backend** và nên có giới hạn tối đa; giới hạn số hàng không thay thế giới hạn byte.
- **Chỉ chọn cột cần thiết**, tách nội dung lớn, tránh N+1 và cân nhắc COUNT chính xác.
- **Cursor API khác cursor database.** Cursor SQL và streaming có thể giữ transaction/connection lâu; dùng cho batch có kiểm soát và có cancellation.
- **Đo cả truy vấn lẫn truyền dữ liệu.** Theo dõi EXPLAIN, buffer, latency, payload bytes, bộ nhớ và connection pool.

Hãy thiết kế từ nhu cầu thật của client: cần duyệt tuần tự hay nhảy trang, cần tổng số chính xác hay chỉ biết còn dữ liệu, mỗi hàng nặng bao nhiêu và dữ liệu có thể thay đổi trong lúc duyệt ra sao. Từ đó chọn pagination, page size, byte budget, index và hợp đồng API phù hợp để database chỉ làm công việc cần thiết và ứng dụng truyền đúng lượng dữ liệu cần dùng.

