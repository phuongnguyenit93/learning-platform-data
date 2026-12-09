# ORDER BY, LIMIT và yêu cầu có thứ tự khi lấy một phần kết quả

SQL mô tả tập dòng cần lấy, còn hệ quản trị cơ sở dữ liệu chọn cách thực thi truy vấn. Khi ứng dụng chỉ cần một phần kết quả, hai mệnh đề `ORDER BY` và `LIMIT` thường được dùng cùng nhau. Tuy nhiên, chúng giải quyết hai yêu cầu khác nhau: `ORDER BY` quy định thứ tự dòng; `LIMIT` giới hạn số dòng được trả về.

Nếu chỉ dùng `LIMIT`, cơ sở dữ liệu có thể trả về bất kỳ dòng nào thỏa điều kiện theo kế hoạch thực thi được chọn. Nếu dùng `ORDER BY` nhưng các khóa sắp xếp có giá trị trùng nhau, thứ tự giữa các dòng đồng hạng vẫn chưa được xác định đầy đủ. Muốn lấy đúng “10 đơn hàng mới nhất”, “20 sản phẩm có điểm cao nhất” hoặc “trang tiếp theo” một cách ổn định, cần mô tả cả tiêu chí sắp xếp lẫn quy tắc phân xử.

Chủ đề này thể hiện rõ bản chất khai báo của SQL: người viết nêu tập kết quả và các thuộc tính quan sát được; engine có thể chọn index scan, sort, top-N hoặc kế hoạch khác miễn là đáp ứng hợp đồng. Đặc tả thứ tự càng chính xác, ứng dụng càng tránh phụ thuộc vào thứ tự vật lý hoặc lựa chọn tình cờ của engine.

## 1. ORDER BY và LIMIT giải quyết hai việc khác nhau

`ORDER BY` yêu cầu sắp xếp kết quả theo một hoặc nhiều biểu thức. `LIMIT` yêu cầu trả về không quá một số dòng nhất định. Ví dụ:

```sql
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

Truy vấn này yêu cầu các đơn đã thanh toán được sắp xếp theo thời điểm tạo giảm dần, sau đó theo mã đơn hàng giảm dần, và chỉ lấy tối đa 10 dòng đầu tiên theo thứ tự đó.

Hai mệnh đề không thay thế nhau:

- `ORDER BY` không giới hạn số dòng; nó quy định thứ tự của kết quả.
- `LIMIT` không quy định dòng nào được ưu tiên; nó chỉ giới hạn số dòng trả về.
- Kết hợp cả hai mới biểu đạt yêu cầu “lấy N dòng đầu theo tiêu chí sắp xếp”.

Không có `ORDER BY`, SQL không cam kết thứ tự dòng trả về. Cơ sở dữ liệu có thể thay đổi thứ tự sau khi tạo chỉ mục, cập nhật thống kê, thay đổi dữ liệu, chạy song song hoặc nâng cấp phiên bản. Một lần chạy tình cờ trả về theo thứ tự khóa chính không biến thứ tự đó thành hợp đồng.

## 2. Vì sao LIMIT không có ORDER BY không ổn định?

Xét truy vấn:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

Truy vấn chỉ yêu cầu tối đa 10 dòng phù hợp. Nó không nói 10 đơn hàng nào được ưu tiên. Engine có thể lấy các dòng đầu tiên từ một đường truy cập dữ liệu đang thuận tiện, chẳng hạn một chỉ mục hoặc một phần của bảng. Khi kế hoạch thay đổi, tập 10 dòng được trả về cũng có thể thay đổi.

Điều này không nhất thiết là lỗi của cơ sở dữ liệu. Đặc tả chưa đưa ra tiêu chí lựa chọn. Nếu ứng dụng cần 10 đơn hàng mới nhất, hãy biểu đạt điều đó:

```sql
SELECT order_id, amount, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

Truy vấn đã xác định tiêu chí ưu tiên. `order_id` được thêm làm khóa phân xử để xác định thứ tự giữa các đơn có cùng `created_at`.

## 3. Thứ tự bộ phận và thứ tự toàn phần

Một truy vấn có `ORDER BY` chưa chắc tạo ra thứ tự duy nhất cho mọi dòng. Nếu nhiều dòng có cùng giá trị ở tất cả các biểu thức sắp xếp, chúng thuộc cùng một nhóm đồng hạng (tie/peer group). SQL không yêu cầu một thứ tự cụ thể giữa các dòng trong nhóm đó.

Ví dụ:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC
LIMIT 5;
```

Nếu sản phẩm ở vị trí thứ năm và thứ sáu có cùng `score`, engine có thể chọn một trong hai sản phẩm ở ranh giới. Kết quả có thể thay đổi giữa các lần chạy dù dữ liệu và điểm số không đổi.

### Thêm khóa phân xử (tie-breaker)

Để xác định thứ tự ổn định, thêm một khóa duy nhất hoặc một tổ hợp khóa đủ duy nhất:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC, product_id ASC
LIMIT 5;
```

Hợp đồng lúc này là:

1. Điểm cao hơn đứng trước.
2. Nếu điểm bằng nhau, `product_id` nhỏ hơn đứng trước.

Nếu `product_id` là khóa chính, mỗi dòng có một vị trí duy nhất trong thứ tự. Đây là thứ tự toàn phần trên tập dòng được xét.

Khóa phân xử phải phản ánh quy tắc nghiệp vụ. Không nên thêm một cột tùy ý chỉ để kết quả trông ổn định nếu thứ tự đó không có ý nghĩa. Có thể dùng khóa chính làm tie-breaker khi nghiệp vụ không yêu cầu ưu tiên khác.

### Thứ tự toàn phần không đồng nghĩa với dữ liệu bất biến

Một thứ tự toàn phần bảo đảm cách xếp hạng các dòng trong cùng một tập dữ liệu. Nó không ngăn tập dữ liệu thay đổi giữa hai lần truy vấn. Khi có đơn hàng mới, cập nhật điểm hoặc xóa bản ghi, vị trí của các dòng có thể thay đổi một cách hợp lệ.

Vì vậy, cần phân biệt:

- **Ổn định thứ tự:** các dòng trong cùng một trạng thái dữ liệu có thứ tự xác định.
- **Ổn định tập dữ liệu:** nhiều truy vấn nhìn thấy cùng một phiên bản dữ liệu hoặc cùng một snapshot.

Phân trang nhất quán thường cần cả hai.

## 4. Các chi tiết thứ tự cần đặc tả rõ

### ASC và DESC

Mỗi biểu thức sắp xếp có hướng riêng:

```sql
ORDER BY priority DESC, created_at ASC, order_id ASC
```

Truy vấn ưu tiên `priority` cao, rồi đến thời điểm tạo cũ hơn, sau đó dùng `order_id` để phân xử. Không nên giả định mọi cột trong `ORDER BY` đều có cùng hướng.

### NULLS FIRST và NULLS LAST

Giá trị `NULL` không được so sánh như một giá trị thông thường. Vị trí mặc định của `NULL` trong thứ tự có thể khác giữa các hệ quản trị và phụ thuộc chiều sắp xếp. Nếu vị trí này quan trọng, hãy nêu rõ:

```sql
SELECT product_id, discontinued_at
FROM products
ORDER BY discontinued_at ASC NULLS LAST, product_id ASC;
```

`NULLS FIRST` hoặc `NULLS LAST` được nhiều hệ quản trị hỗ trợ, nhưng cú pháp không đồng nhất ở mọi dialect. Với hệ quản trị không hỗ trợ cú pháp này, có thể biểu đạt thứ tự bằng `CASE`:

```sql
SELECT product_id, discontinued_at
FROM products
ORDER BY
    CASE WHEN discontinued_at IS NULL THEN 1 ELSE 0 END,
    discontinued_at ASC,
    product_id ASC;
```

### Collation và so sánh chuỗi

Thứ tự chuỗi phụ thuộc collation: quy tắc so sánh chữ hoa/thường, dấu, ngôn ngữ và ký tự tương đương. Ví dụ, thứ tự tên tiếng Việt có thể khác khi dùng collation khác hoặc thay phiên bản thư viện collation. Nếu kết quả cần ổn định giữa môi trường, cần xác định collation phù hợp và kiểm thử trên đúng cấu hình triển khai.

Không nên coi thứ tự byte hoặc thứ tự từ điển mặc định là thứ tự ngôn ngữ mà người dùng mong đợi. Với dữ liệu đa ngôn ngữ, collation là một phần của hợp đồng sắp xếp.

### Biểu thức sắp xếp và giá trị tính toán

`ORDER BY` có thể dùng biểu thức, chẳng hạn:

```sql
SELECT product_id, price, discount_rate
FROM products
ORDER BY price * (1 - discount_rate) ASC, product_id ASC;
```

Engine phải tính hoặc khai thác chỉ mục phù hợp cho biểu thức này. Nếu biểu thức phức tạp hoặc dùng hàm không xác định, cần hiểu ngữ nghĩa của hàm và ảnh hưởng đến khả năng tối ưu. Khi yêu cầu kết quả tái lập, các biểu thức sắp xếp nên dựa trên dữ liệu ổn định trong phạm vi truy vấn.

## 5. Lấy N dòng đầu và xử lý các dòng đồng hạng

Thông thường, `LIMIT N` trả tối đa N dòng. Nếu có nhiều dòng đồng hạng tại ranh giới, truy vấn vẫn chỉ trả N dòng và có thể chọn một phần của nhóm đồng hạng.

Trong một số hệ quản trị hỗ trợ cú pháp chuẩn `FETCH FIRST ... WITH TIES`, có thể yêu cầu giữ tất cả dòng đồng hạng với dòng cuối cùng:

```sql
SELECT product_id, score
FROM products
ORDER BY score DESC
FETCH FIRST 5 ROWS WITH TIES;
```

Nếu có ba sản phẩm cùng điểm ở vị trí ranh giới thứ năm, kết quả có thể chứa nhiều hơn năm dòng để không cắt đôi nhóm đồng hạng theo các khóa `ORDER BY`. `WITH TIES` thường dựa trên các biểu thức sắp xếp, nên nếu thêm khóa duy nhất vào `ORDER BY`, các dòng sẽ không còn đồng hạng theo toàn bộ khóa đó.

Các hệ quản trị có cú pháp khác nhau: nhiều hệ hỗ trợ `LIMIT`, một số hỗ trợ `FETCH FIRST`, và SQL Server có cú pháp `TOP`. Cần kiểm tra dialect và phiên bản cơ sở dữ liệu. Không nên sao chép cú pháp phân trang giữa các hệ quản trị mà không xác nhận khả năng hỗ trợ.

### Lấy một dòng đại diện trong mỗi nhóm

Một yêu cầu thường gặp là lấy đơn hàng mới nhất của từng khách hàng. `LIMIT 1` trên toàn truy vấn không giải quyết được yêu cầu theo từng nhóm. Có thể dùng hàm cửa sổ:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT order_id, customer_id, created_at
FROM ranked_orders
WHERE rn = 1;
```

`PARTITION BY` chia dữ liệu thành nhóm khách hàng; `ROW_NUMBER()` đánh số trong mỗi nhóm theo thứ tự đã nêu. Khóa `order_id` giúp phân xử khi nhiều đơn có cùng thời điểm tạo. Nếu nghiệp vụ muốn giữ tất cả đơn đồng hạng mới nhất, có thể cân nhắc `RANK()` hoặc `DENSE_RANK()` rồi lọc hạng 1 thay vì `ROW_NUMBER()`.

## 6. OFFSET pagination

Một cách phân trang phổ biến là dùng `LIMIT` và `OFFSET`:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
```

Truy vấn bỏ qua 40 dòng đầu theo thứ tự rồi lấy tối đa 20 dòng tiếp theo. Đây là cách dễ hiểu và phù hợp với giao diện cần nhảy trực tiếp đến một trang cụ thể.

### Điều kiện để OFFSET pagination đáng tin cậy

- `ORDER BY` cần xác định thứ tự đủ rõ, thường bằng khóa phân xử duy nhất.
- Nếu nhiều trang phải phản ánh cùng một trạng thái dữ liệu, cần một snapshot hoặc transaction isolation thích hợp.
- Ứng dụng cần chấp nhận rằng thay đổi dữ liệu giữa các lần đọc có thể làm vị trí dòng dịch chuyển nếu không có snapshot chung.

Ví dụ, trang đầu được đọc khi có 100 đơn hàng. Trước khi đọc trang thứ hai, một đơn hàng mới được thêm vào đầu danh sách. Với `OFFSET 20`, một dòng có thể bị lặp lại hoặc bị bỏ qua vì vị trí của các dòng cũ đã dịch chuyển.

### Chi phí của OFFSET lớn

Khi `OFFSET` tăng, engine thường vẫn phải tìm hoặc duyệt qua các dòng cần bỏ qua trước khi trả trang tiếp theo. Một số kế hoạch có thể tận dụng chỉ mục, nhưng chi phí vẫn có xu hướng tăng theo vị trí trang. Với dữ liệu lớn và người dùng thường đi tiếp từng trang, keyset pagination thường phù hợp hơn.

## 7. Keyset pagination (seek pagination)

Keyset pagination dùng giá trị của dòng cuối trang hiện tại làm mốc để yêu cầu trang kế tiếp. Thay vì bỏ qua một số lượng dòng, truy vấn tìm các dòng đứng sau khóa mốc trong thứ tự đã định nghĩa.

Giả sử thứ tự là `created_at DESC, order_id DESC`. Trang đầu:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Ứng dụng lưu cặp `(created_at, order_id)` của dòng cuối trang. Trang kế tiếp:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE status = 'PAID'
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Điều kiện so sánh khớp với thứ tự giảm dần của cả hai khóa. Trong hệ quản trị hỗ trợ so sánh tuple theo thứ tự từ điển, điều kiện có thể viết gọn hơn, nhưng cú pháp và cách xử lý `NULL` cần kiểm tra theo dialect.

### Ưu điểm và giới hạn

Ưu điểm:

- Không phải duyệt bỏ qua toàn bộ các trang trước.
- Hiệu quả khi có chỉ mục phù hợp với bộ lọc và khóa sắp xếp.
- Ít bị dịch chuyển vị trí do bản ghi mới được chèn trước mốc hiện tại.

Giới hạn:

- Không hỗ trợ nhảy đến trang bất kỳ dễ dàng như OFFSET.
- Cursor phải chứa đủ các khóa sắp xếp để xác định vị trí tiếp theo.
- Cần xử lý cẩn thận khóa có `NULL`, khóa thay đổi giữa các trang và dữ liệu bị xóa.
- Nếu cần snapshot nhất quán tuyệt đối, keyset vẫn cần chiến lược snapshot hoặc transaction phù hợp.

Keyset pagination không tự bảo đảm snapshot. Nó giúp xác định vị trí tiếp tục trong thứ tự, còn tính nhất quán của dữ liệu phụ thuộc vào mức cô lập và thiết kế ứng dụng.

## 8. Snapshot và cập nhật đồng thời

Ngay cả khi `ORDER BY` xác định một thứ tự toàn phần, hai truy vấn phân trang chạy ở hai thời điểm có thể nhìn thấy hai trạng thái dữ liệu khác nhau. Một dòng được thêm, xóa hoặc cập nhật khóa sắp xếp có thể làm thay đổi tập kết quả hoặc vị trí tương đối.

Nếu nghiệp vụ yêu cầu tất cả trang phản ánh cùng một ảnh chụp dữ liệu, cần xem xét:

- Dùng transaction với mức cô lập phù hợp để các truy vấn đọc cùng snapshot, nếu hệ quản trị và thời lượng transaction cho phép.
- Dùng snapshot hoặc phiên bản dữ liệu được ứng dụng quản lý.
- Giới hạn tập dữ liệu bằng mốc thời gian hoặc khóa phiên bản cố định, nếu điều đó phù hợp với nghiệp vụ.
- Thiết kế cursor có chứa thông tin snapshot hoặc watermark khi hệ thống hỗ trợ.

Không nên giữ transaction đọc mở quá lâu mà không đánh giá tác động đến khóa, vacuum, phiên bản hàng hoặc tài nguyên của hệ quản trị. Cần cân bằng yêu cầu nhất quán với chi phí vận hành.

## 9. ORDER BY ảnh hưởng đến kế hoạch thực thi như thế nào?

SQL là khai báo nên người viết mô tả thứ tự cần có, còn optimizer chọn cách tạo thứ tự đó. Một số chiến lược phổ biến:

- Dùng chỉ mục có thứ tự phù hợp để đọc dữ liệu theo khóa sắp xếp.
- Quét dữ liệu rồi sort trong bộ nhớ.
- Dùng top-N sort để chỉ giữ các ứng viên tốt nhất khi chỉ cần một số dòng đầu.
- Sort theo từng phần hoặc spill ra đĩa khi dữ liệu lớn hơn bộ nhớ.
- Kết hợp bộ lọc, join và sort theo kế hoạch tối ưu tổng thể.

`ORDER BY` có thể tăng chi phí vì engine phải sắp xếp hoặc duy trì thứ tự. Nhưng nếu có chỉ mục phù hợp, truy vấn có thể lấy dữ liệu theo thứ tự mà không cần sort riêng. Chỉ mục ghép cần xem thứ tự cột, chiều ASC/DESC, điều kiện lọc và cách hệ quản trị hỗ trợ.

### Top-N và khả năng dừng sớm

Với truy vấn:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC, order_id ASC
LIMIT 10;
```

Optimizer có thể dùng top-N algorithm hoặc chỉ mục để tránh sắp xếp toàn bộ tập dữ liệu. Nếu phải sort toàn bộ, engine cần xem nhiều hoặc tất cả dòng trước khi biết chính xác 10 dòng đầu. Nếu có đường truy cập phù hợp, engine có thể đọc theo thứ tự và dừng khi đã lấy đủ 10 dòng phù hợp.

Đừng suy đoán kế hoạch chỉ từ câu SQL. Dùng công cụ giải thích kế hoạch của hệ quản trị, chẳng hạn `EXPLAIN`, và đo thời gian thực tế trên dữ liệu gần môi trường triển khai. Kế hoạch có thể thay đổi theo thống kê, phân bố dữ liệu, chỉ mục, tham số và phiên bản engine.

## 10. Kiểm thử yêu cầu thứ tự và lấy một phần kết quả

Kiểm thử cần xác nhận đúng hợp đồng thay vì dựa vào thứ tự tình cờ của một lần chạy.

| Yêu cầu | Cách kiểm thử |
|---|---|
| Chỉ cần tối đa N dòng bất kỳ | Kiểm tra số dòng không vượt N và mọi dòng thỏa bộ lọc |
| Cần N dòng đầu theo thứ tự | Kiểm tra thứ tự đầy đủ và tập N dòng đầu theo tiêu chí |
| Cần thứ tự ổn định khi đồng hạng | Tạo dữ liệu có khóa sắp xếp trùng và xác nhận tie-breaker |
| Cần giữ toàn bộ dòng đồng hạng | Kiểm tra `WITH TIES` hoặc chiến lược ranking tương ứng |
| Phân trang OFFSET | Kiểm tra trang liền kề, thứ tự và hành vi khi dữ liệu thay đổi |
| Phân trang keyset | Kiểm tra cursor ở biên trùng khóa, dòng bị xóa và khóa `NULL` |
| Cần cùng snapshot | Kiểm tra nhiều trang trong cùng transaction hoặc phiên bản dữ liệu |

Các trường hợp biên nên bao gồm:

- Không có dòng nào thỏa điều kiện.
- Số dòng ít hơn N, bằng N và nhiều hơn N.
- Nhiều dòng có cùng khóa sắp xếp tại vị trí ranh giới.
- Khóa sắp xếp chứa `NULL`.
- Chuỗi có khác biệt chữ hoa/thường hoặc dấu theo collation.
- Bản ghi mới được thêm hoặc bản ghi cũ bị xóa giữa hai lần lấy trang.
- Thứ tự sắp xếp gồm nhiều cột với hướng ASC/DESC khác nhau.

Không nên viết kiểm thử mong đợi một thứ tự cụ thể cho truy vấn không có `ORDER BY`. Nếu hợp đồng không yêu cầu thứ tự, so sánh theo tập hoặc đa tập tùy việc bản ghi trùng có ý nghĩa hay không.

## 11. Checklist khi viết truy vấn lấy một phần kết quả

Trước khi đưa truy vấn vào ứng dụng, hãy xác nhận:

1. Truy vấn cần một phần tử bất kỳ, N phần tử bất kỳ hay N phần tử đứng đầu theo tiêu chí cụ thể?
2. Có `ORDER BY` ở truy vấn ngoài cùng chưa?
3. Các khóa sắp xếp có xác định thứ tự đủ duy nhất không? Nếu có đồng hạng, tie-breaker là gì?
4. Vị trí `NULL`, collation và hướng ASC/DESC đã rõ chưa?
5. Có cần giữ tất cả dòng đồng hạng tại ranh giới không?
6. Dùng OFFSET hay keyset? Kích thước dữ liệu và cách người dùng điều hướng phù hợp với lựa chọn nào?
7. Các trang có cần cùng snapshot dữ liệu không?
8. Chỉ mục và kế hoạch thực thi có đáp ứng yêu cầu độ trễ không?
9. Kiểm thử đã bao gồm dữ liệu trùng, khóa đồng hạng và thay đổi đồng thời chưa?

## Kết luận

`ORDER BY` quy định thứ tự, `LIMIT` giới hạn số dòng; chỉ kết hợp chúng với một thứ tự đủ rõ mới mô tả chính xác yêu cầu lấy N dòng đầu. Khóa phân xử, quy tắc `NULL`, collation và snapshot quyết định mức ổn định mà ứng dụng có thể dựa vào. OFFSET thuận tiện cho nhảy trang nhưng có thể tốn kém và nhạy với thay đổi dữ liệu; keyset phù hợp với điều hướng tuần tự trên tập dữ liệu lớn khi có khóa và chỉ mục thích hợp. Hãy đặc tả đúng thứ tự cần thiết, rồi để optimizer chọn kế hoạch thực thi đáp ứng hợp đồng đó.
